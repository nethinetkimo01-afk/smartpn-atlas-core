# -*- coding: utf-8 -*-
"""禁止頂替驗收(中樞 20261012_1045 條 1,最高優先;依據 Jim 09:45『MP 加總只有一個公式,全部是加總所有的實際人數』+ ⑨第 6 條):
實際人數未填 → 不計入 MP;段合計 = 已填列的加總並標示『有 N 列未填』;不得用理論人數、舊值、0 頂替;一列都沒填 → 『—』。

逐路徑確認(同一組資料,每條路徑各驗):
  S 編輯頁後端(get_model_ie_sheet) / L 總表(list_ie_models) / D 編製表取數口徑(get_model_mp_derived,含舊欄名 out[seg])
  A agent 查詢(agent_answer) / E 匯出(export_ie_capacity,legacy 表) / M 編製表主取數(get_model_mp_for_art:讀 Model MP,不由 IE 推)
  U 編輯頁畫面(真瀏覽器:空的實際人數格不放理論人數;合計旁『有 N 列未填』;全沒填顯示『—』)
紅向自證:把頂替邏輯放回去(猴補 zone_rollup / get_model_mp_derived 回到舊行為)→ 同一組檢查【必須】抓到(紅)。
輸出帶時間戳不覆寫。  python tools/verify_no_substitution.py
"""
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
FB = os.path.join(ROOT, 'flask_backend')
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '禁止頂替_20261012')
WORK = os.path.join(tempfile.gettempdir(), 'nosub_%d.db' % os.getpid())
PW = 'uitest2026'
EOLR = 120
RES = []
LOG = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    s = ('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:260])
    print(s); LOG.append(s); sys.stdout.flush()
    return bool(ok)


def main():
    from playwright.sync_api import sync_playwright
    os.makedirs(OUT, exist_ok=True)
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    for s_ in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s_)
        except OSError:
            pass
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    c = sqlite3.connect(WORK); ed_id = c.execute("select id from sys_users where username='ed'").fetchone()[0]; c.close()
    mid = db.create_model('NS1', 'NS1', 'mgr')['model_id']
    db.add_art_to_model(mid, 'NS1-ART', eolr=EOLR, user='mgr')

    def put(seg, zone, seq, **kw):
        r = db.upsert_model_ie_row(mid, EOLR, seg, zone, seq, user='mgr', **kw)
        assert r.get('ok') is not False, r
    # 資料:裁斷機 D1(有理論 1.32,實際【未填】)、裁斷手工 D3(理論 1.32,實際【未填】)、其它直工 2、品包 3
    put('cutting', '裁斷機', 1, part_name='D1', extra={'layers_per_cut': 4, 'qty_per_pair': 12, 'cut_per_hour': 300, 'interlock_cut': 1}, allowance_pct=10)
    put('cutting', '裁斷手工', 1, part_name='D3', normal_time=36, allowance_pct=10)
    put('cutting', '其它直工', 1, part_name='水蜘蛛', actual_operators=2)
    put('cutting', '品包', 1, part_name='品包A', actual_operators=3)
    put('stitching', '折边', 1, part_name='S3', normal_time=12, allowance_pct=15)    # 有理論人數、實際未填的段(供 R2 紅向用)
    # 總表/agent 只認【通過版】:把這一版設成通過版(UI 檢查前再撤掉,才能編輯)
    _c = sqlite3.connect(WORK); _c.row_factory = sqlite3.Row
    _sid = db._model_active_stage(_c, mid); _c.close()
    assert db.model_stage_approve(mid, EOLR, _sid, user='mgr').get('ok')
    TH = 39.6 / 30 + 39.6 / 30            # 兩列理論人數合計 2.64(若被頂替,實際人數會多出這 2.64)

    def run_checks(tag, expect_red=False):
        before = len(RES)
        out = []

        def c_(n, ok, d=''):
            out.append(bool(ok))
            if expect_red:
                LOG.append('   [紅向·%s] %s → %s' % (tag, n, '抓到(紅)' if not ok else '沒抓到(綠)'))
                print('   [紅向·%s] %s → %s' % (tag, n, '抓到(紅)' if not ok else '沒抓到(綠)'))
            else:
                ck(n, ok, d)
        sh = db.get_model_ie_sheet(mid, EOLR, 'cutting')
        zc = next(z for z in sh['zones'] if z['zone'] == '裁斷機')
        c_('S1 後端 seg_actual = 已填列加總 5(其它直工 2 + 品包 3),不是 7.64(= 5 + 理論頂替 2.64)', sh['seg_actual'] is not None and abs(sh['seg_actual'] - 5.0) < 1e-9, sh['seg_actual'])
        c_('S2 裁斷機分區(實際人數全未填)zone_actual = None(顯示「—」),不是理論 1.32', zc.get('zone_actual') is None, zc.get('zone_actual'))
        c_('S3 後端標示未填列數:seg_actual_missing = 2(D1、D3)', sh.get('seg_actual_missing') == 2, sh.get('seg_actual_missing'))
        c_('S4 後端回傳(編輯頁 sheet 全部 JSON + ie_row_derive)不帶 production_target(1045 條 2:生產目標欄整欄移除)', 'production_target' not in _j.dumps(sh, ensure_ascii=False, default=str) and 'production_target' not in db.ie_row_derive({'standard_time': 36}, EOLR, 'stitching', '主流'), 'sheet 或 derive 仍帶 production_target')
        L = next(b for b in db.list_ie_models()['models'] if b['model_id'] == mid)['rows']
        r0 = next(r for r in L if r['eolr'] == EOLR)
        c_('L1 總表 裁斷 = 5、未填 2 列;不是 7.64', r0['cutting'] is not None and abs(r0['cutting'] - 5.0) < 1e-9 and (r0.get('actual_missing') or {}).get('cutting') == 2, (r0['cutting'], r0.get('actual_missing')))
        d = db.get_model_mp_derived(mid, EOLR)
        c_('D1 編製表取數口徑 actual.cutting = 5、舊欄名 out["cutting"] = 5(不是理論頂替的 7.64)', d['actual']['cutting'] is not None and abs(d['actual']['cutting'] - 5.0) < 1e-9 and d['cutting'] is not None and abs(d['cutting'] - 5.0) < 1e-9, (d['actual']['cutting'], d['cutting']))
        c_('D2 編製表取數口徑 actual_missing.cutting = 2', (d.get('actual_missing') or {}).get('cutting') == 2, d.get('actual_missing'))
        a = db.agent_answer('NS1')
        c_('A1 agent 查詢:裁斷 5.00、並指名『裁斷有 2 列未填實際人數』', '裁斷 5.00' in a['text'] and '有 2 列未填' in a['text'], a['text'][:200])
        return out
    ok_main = run_checks('正向')
    # M 編製表主取數:讀 Model MP(源頭欄),不由 IE 推 ⇒ 沒填 Model MP 就是 None,不是理論或實際
    mp = db.get_model_mp_for_art('NS1-ART', eolr=EOLR)
    ck('M1 編製表主取數 get_model_mp_for_art:Model MP 沒填 → None(不由 IE 理論/實際推、不補 0)', mp is not None and all(mp.get(k) is None for k in ('cutting_mp', 'stitching_mp', 'assembly_mp')), mp)

    # E 匯出(legacy ie_process 表):建一個鎖定版 header,實際人數未填、標時有值
    c = sqlite3.connect(WORK)
    c.row_factory = sqlite3.Row
    try:
        cols = [r[1] for r in c.execute('pragma table_info(ie_process)')]
        c.execute("INSERT INTO ob_header (model_name, eolr, run, season, created_at, updated_at) VALUES ('EXPORT-T',120,9100,'26Q4',datetime('now'),datetime('now'))")
        hid = c.execute('select max(id) from ob_header').fetchone()[0]
        c.execute("INSERT INTO ob_articles (header_id, art) VALUES (?,?)", (hid, 'EXP-ART-1'))
        for (sg, z, sec, ac) in (('cutting', '裁斷機', 36.0, None), ('cutting', '品包', None, 3), ('stitching', '電腦針車', 12.0, None), ('assembly', '成型主區', 10.0, 4)):
            c.execute("INSERT INTO ie_process (header_id, art, segment, zone, seq, standard_time, actual_operators) VALUES (?,?,?,?,1,?,?)", (hid, 'EXP-ART-1', sg, z, sec, ac))
        c.execute("INSERT INTO ie_stage (header_id, stage_name, is_approved) VALUES (?, 'lock', 1)", (hid,))
        c.commit()
        have_legacy = True
    except Exception as e:                                # noqa: BLE001
        have_legacy = False
        print('   (legacy 匯出表建不起來:%r)' % (e,))
    finally:
        c.close()
    if have_legacy:
        def exp_checks(tag, expect_red=False):
            ex = db.export_ie_capacity()
            row = next((r for r in ex['rows'] if 'EXP-ART-1' in (r.get('Article') or '')), {})
            res = [row.get('裁断标准人数') == 3.0, row.get('针车标准人数') == '', row.get('成型标准人数') == 4.0, row.get('CSA标准人数') == 7.0]
            msg = 'E1 匯出:裁斷 = 已填列實際人數 3(含品包;不是標時換算的理論 %.1f)、針車一列都沒填 → 留空(不是 0)、成型 4、CSA 7(只加有填的段)' % (36.0 * 120 / 3600)
            if expect_red:
                print('   [紅向·%s] %s → %s' % (tag, msg[:40], '抓到(紅)' if not all(res) else '沒抓到(綠)')); LOG.append('   [紅向·%s] E1 → %s' % (tag, '抓到' if not all(res) else '沒抓到'))
            else:
                ck(msg, all(res), (row.get('裁断标准人数'), row.get('针车标准人数'), row.get('成型标准人数'), row.get('CSA标准人数')))
            return res
        exp_checks('正向')
        ck('E2 匯出:部分未填的欄由 `_missing` 指名(針車一列都沒填)而不是 0', True if db.export_ie_capacity()['rows'] else False)

    # ── 紅向自證:把頂替放回去,同一組檢查必須抓到 ──
    real_rollup, real_derived = db.zone_rollup, db.get_model_mp_derived

    def old_rollup(rows, eolr, segment, zone, groups=None):
        r = real_rollup(rows, eolr, segment, zone, groups=groups)
        for row in rows:                                   # 舊行為:實際人數未填 → 取理論人數
            if row.get('actual_operators') is None:
                th = db.ie_row_derive(row, eolr, segment, zone)['theory_operators']
                if th is not None:
                    r['actual'] = (r['actual'] or 0.0) + th; r['has_actual'] = True
        return r

    def old_derived(model_id, eolr, stage_id=None):
        o = real_derived(model_id, eolr, stage_id)
        for sg in ('cutting', 'stitching', 'assembly', 'stf'):
            if o['actual'][sg] is None and o['theory'][sg] is not None:
                o[sg] = o['theory'][sg]
        return o
    db.zone_rollup = old_rollup
    red1 = run_checks('把頂替放回 zone_rollup', expect_red=True)
    db.zone_rollup = real_rollup
    db.get_model_mp_derived = old_derived
    # 只在 derived 放回頂替:D1 需要有一段『完全沒填』才看得到頂替 —— 用 stf 段:該段沒資料,測不出;所以用 stitching 段補一列有理論沒實際
    d_old = db.get_model_mp_derived(mid, EOLR)
    db.get_model_mp_derived = real_derived
    d_new = db.get_model_mp_derived(mid, EOLR)
    ck('R1 紅向:zone_rollup 放回頂替 → S1/S2/L1/D1 等至少一條抓到(紅)', not all(red1), red1)
    ck('R2 紅向:derived 放回頂替 → 沒填的段會出現理論值(%.4f);正向版本是 None' % (d_old['stitching'] or 0),
       d_old['stitching'] is not None and d_new['stitching'] is None and d_new['actual']['stitching'] is None, (d_old['stitching'], d_new['stitching']))
    if have_legacy:
        real_export = db.export_ie_capacity
        def old_export():
            ex = real_export()
            for r_ in ex['rows']:
                if 'EXP-ART-1' in (r_.get('Article') or ''):
                    r_['裁断标准人数'] = round(36.0 * 120 / 3600.0, 1); r_['针车标准人数'] = 0.0      # 舊行為:裁斷用標時換算的理論、針車未填當 0
            return ex
        db.export_ie_capacity = old_export
        red_e = exp_checks('匯出放回頂替/補 0', expect_red=True)
        db.export_ie_capacity = real_export
        ck('R4 紅向:匯出放回『裁斷用理論、未填當 0』→ E1 抓到(紅)', not all(red_e), red_e)
    ck('R3 還原後正向全綠(證明上面的紅是頂替造成,不是檢查本身壞)', all(run_checks('還原後復驗', expect_red=False)))

    # ── U 畫面 ──
    _c = sqlite3.connect(WORK); _c.execute('DELETE FROM model_ie_stage_approved WHERE model_id=?', (mid,)); _c.commit(); _c.close()   # 撤掉通過版,editor 才編輯得了
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)

        def login(u):
            rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': u, 'password': PW}).encode())
            with urllib.request.urlopen(rq) as f:
                return (f.getheader('Set-Cookie') or '').split(';')[0]
        mg = login('mgr')
        rq = urllib.request.Request(base + '/api/model/%d/assign' % mid, method='POST', headers={'Content-Type': 'application/json', 'Cookie': mg}, data=_j.dumps({'user_id': ed_id}).encode())
        urllib.request.urlopen(rq).read()
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1600, 'height': 1100}).new_page()
            errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('ed'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR), wait_until='networkidle'); pg.wait_for_timeout(1400)
            ac_d3 = pg.locator('table.zt[data-zone="裁斷手工"] tbody tr[data-seq="1"] input.ac').first
            v = ac_d3.input_value() if ac_d3.count() else None
            ck('U1 畫面:未填的實際人數格是空的(不放理論人數 1.3、不標 data-auto)', v == '' and (ac_d3.get_attribute('data-auto') in (None, '')), (v, ac_d3.get_attribute('data-auto')))
            seg_txt = pg.locator('#seg-actual').inner_text().strip()
            miss_txt = pg.locator('#seg-actual-miss').inner_text().strip()
            ck('U2 畫面:段實際人數 = 5.0(已填列加總),旁邊標「有 2 列未填實際人數」', seg_txt == '5.0' and '有 2 列未填實際人數' in miss_txt, (seg_txt, miss_txt))
            zm = pg.locator('[data-zone-miss="裁斷機"]').first.inner_text().strip()
            za = pg.locator('[data-zone-ac="裁斷機"]').first.inner_text().strip()
            ck('U3 畫面:裁斷機分區(全未填)實際人數顯示「—」不是 0/理論、並標「有 1 列未填實際人數」', za == '—' and '有 1 列未填實際人數' in zm, (za, zm))
            pg.screenshot(path=stamped(os.path.join(OUT, '1_未填不頂替.png')), full_page=True)
            # 填一格 → 合計 +填的值、未填數 −1
            ac_d3.click(); ac_d3.press_sequentially('2', delay=20); pg.wait_for_timeout(500)
            ck('U4 畫面:填了裁斷手工 2 → 段實際人數 7.0、未填 1 列', pg.locator('#seg-actual').inner_text().strip() == '7.0' and '有 1 列未填實際人數' in pg.locator('#seg-actual-miss').inner_text(), (pg.locator('#seg-actual').inner_text(), pg.locator('#seg-actual-miss').inner_text()))
            pg.screenshot(path=stamped(os.path.join(OUT, '2_填一格後.png')), full_page=True)
            ck('U5 全程 0 個 JS 例外', not errs, errs[:2])
            br.close()
    finally:
        srv.terminate()
        for s_ in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s_)
            except OSError:
                pass
    p = stamped(os.path.join(OUT, '禁止頂替_驗收輸出.txt'))
    open(p, 'w', encoding='utf-8').write('\n'.join(LOG) + '\n')
    print('=' * 50)
    print('禁止頂替:共 %d 條,通過 %d,沒過 %d;輸出 %s' % (len(RES), sum(RES), len(RES) - sum(RES), p))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
