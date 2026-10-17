# -*- coding: utf-8 -*-
"""§9-2 第二幕期望值 ↔ 系統實算:兩條路各算一次(中樞 20261012_0850 條 2;C-1403)。

基準 = Jim 的 Excel 資料頁籤(C-505 + BT-18);⑪欄位明細非基準。輸入全部是資料頁籤『裁斷/針車/成型/STF』頁籤的輸入欄。
  路 1:本檔 EXP(照規格書 §9-2 表格逐列手算的期望值,不從系統反推)
  路 2:隔離系統(臨時庫 + 隔離 serve.py + ie_row 真寫入 + /api/model/<id>/ie 真讀)實算
逐列(標時、理論人數)+ 逐區(IE 秒、理論人數)+ 逐段(合計)+ CSA/C2B MP + 總標時 + PPH 全對。
輸出帶時間戳不覆寫。  python tools/verify_spec92.py
"""
import json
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
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), 'spec92_對帳_20261012')
WORK = os.path.join(tempfile.gettempdir(), 'spec92_%d.db' % os.getpid())
PW = 'uitest2026'
EOLR = 120
DIV = 3600.0 / EOLR           # 30
DIV_ROW190 = 3600.0 / 190     # 成型UV、STF 的逐列 EOLR 預設 190(資料頁籤『默認190』)
RES = []
LINES = []


def ck(n, ok, d=''):
    RES.append(bool(ok))
    s = ('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300])
    print(s); LINES.append(s); sys.stdout.flush()


# ── 輸入(資料頁籤輸入欄)與 §9-2 逐列期望 ────────────────────────────────
# (段, 分區, 道, {輸入欄: 值}, 標時期望, 該列理論人數的除數)
POST7 = [('印线', 'post_marking', 120.0), ('磨皮', 'post_polish', 80.0), ('强式片皮', None, 60.0),
         ('削皮', 'post_skiving', 50.0), ('擦膠', 'post_heat', 40.0), ('贴补强', 'post_attach', 30.0),
         ('涂边', 'post_edge', 20.0)]
# ★2026-10-12(中樞 20261012_1045 條 4):測試輸入值【一律取資料頁籤的範例值,不自創】,逐案註明取自哪一頁籤哪一列(SRC)。
#   裁斷機 層4 片2 寬放10(裁斷!r11);ATOM/EMMA/Laser/YINGHUI 層4 片2 寬放12(裁斷!r28/r36/r44/r52);其餘分區寬放 10;
#   成型UV、STF 四區逐列 EOLR 190(資料頁籤『默認190』)。post 七組 120/80/60/50/40/30/20 沿用 C-041(資料頁籤沒有對應的七組範例)。
def _cut_std(lay, qty, cph, il, ap):          # 裁斷機標時 = (3600÷刀數÷層數÷連刀)×片數 ×(1+寬放)(資料頁籤 裁斷!I11 / J11)
    return (3600.0 / cph / lay / il) * qty * (1 + ap / 100.0)


def _mach_std(cut_t, lay, qty, ap):           # ATOM 類標時 = 切割時間÷層數×片數 ×(1+寬放)(裁斷!G28 / I28)
    return cut_t / lay * qty * (1 + ap / 100.0)


SRC = {
    'D1': '裁斷!r11', 'D2': '裁斷!r12', 'D3': '裁斷!r20', 'D4': '裁斷!r28', 'D5': '裁斷!r36', 'D6': '裁斷!r44', 'D7': '裁斷!r52',
    'D8': '裁斷!r60', 'D9': '裁斷!r68', 'S1': '針車!r11', 'S2': '針車!r18', 'S3': '針車!r25', 'S4': '針車!r32',
    'A1': '成型!r11', 'A2': '成型!r25', 'T1': 'STF!r10', 'T2': 'STF!r17', 'T3': 'STF!r24', 'T4': 'STF!r30',
}
ROWS = [
    ('cutting', '裁斷機', 'D1', {'part_name': 'D1', 'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 1, 'allowance_pct': 10}, _cut_std(4, 2, 300, 1, 10), DIV),
    ('cutting', '裁斷機', 'D2', {'part_name': 'D2', 'layers_per_cut': 2, 'qty_per_pair': 1, 'cut_per_hour': 180, 'interlock_cut': 2, 'allowance_pct': 10}, _cut_std(2, 1, 180, 2, 10), DIV),
    ('cutting', '裁斷手工', 'D3', {'process_name': 'D3', 'normal_time': 10, 'allowance_pct': 10}, 10 * 1.10, DIV),
    ('cutting', 'ATOM', 'D4', {'part_name': 'D4', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12}, _mach_std(30, 4, 2, 12), DIV),
    ('cutting', 'EMMA', 'D5', {'part_name': 'D5', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12}, _mach_std(30, 4, 2, 12), DIV),
    ('cutting', 'Laser', 'D6', {'part_name': 'D6', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12}, _mach_std(30, 4, 2, 12), DIV),
    ('cutting', 'YINGHUI', 'D7', {'part_name': 'D7', 'layers_per_cut': 4, 'machine_speed': 2000, 'qty_per_pair': 2, 'machine_cut_time': 30, 'allowance_pct': 12}, _mach_std(30, 4, 2, 12), DIV),
    ('cutting', '移印', 'D8', {'process_name': 'D8', 'normal_time': 10, 'allowance_pct': 10}, 10 * 1.10, DIV),
    ('cutting', '轉印', 'D9', {'process_name': 'D9', 'normal_time': 10, 'allowance_pct': 10}, 10 * 1.10, DIV),
    ('stitching', '針車主流', 'S1', {'process_name': 'S1', 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV),
    ('stitching', '針車支流', 'S2', {'process_name': 'S2', 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV),
    ('stitching', '折边', 'S3', {'process_name': 'S3', 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV),
    # 電腦針車(針車!r32):換線芯 4 手工 60 換夾板 8 機器 76 寬放 10;正常 =IF((C+E+F)>D,(C+E+F)-D,…) = (4+8+76)−60 = 28;標時 28×1.10
    ('stitching', '電腦針車', 'S4', {'process_name': 'S4', 'bobbin_change_time': 4, 'manual_time': 60, 'clamp_change_time': 8, 'machine_time': 76, 'allowance_pct': 10}, (4 + 8 + 76 - 60) * 1.10, DIV),
    ('assembly', '成型主流', 'A1', {'process_name': 'A1', 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV),
    # 成型UV(成型!r25):逐列 EOLR 190(『默認190』)→ 理論人數 = 標時 ÷ (3600÷190)
    ('assembly', '成型UV', 'A2', {'process_name': 'A2', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV_ROW190),
    ('stf', '打粗', 'T1', {'process_name': 'T1', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV_ROW190),
    ('stf', '水洗', 'T2', {'process_name': 'T2', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV_ROW190),
    ('stf', '照射', 'T3', {'process_name': 'T3', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV_ROW190),
    ('stf', '貼底', 'T4', {'process_name': 'T4', 'row_eolr': 190, 'normal_time': 10, 'allowance_pct': 10}, 11.0, DIV_ROW190),
]
# 水蜘蛛(資料頁籤『其它直工』分區):只有【實際人數】欄,沒有標時、沒有理論人數 → 理論人數合計不含它(資料頁籤 C6 公式只加各分區理論小計,
#   不含 C78);實際人數合計才含(D6 含 C78)。⑪/F-105 的『水蜘蛛理論=實際』非基準。
SPIDER = {'cutting': 2, 'stitching': 2, 'assembly': 2, 'stf': 2}      # 資料頁籤 其它直工 水蜘蛛 實際人數:裁斷!C76、針車!C39、成型!C32、STF!C37 皆為 2
SEGDIV = {'cutting': DIV, 'stitching': DIV, 'assembly': DIV, 'stf': DIV_ROW190}


RW_D1, RW_D2 = ROWS[0][4], ROWS[1][4]


def side_calc():
    """路 1:逐列加總(不從系統反推)。回 {段: 標時合計}、{段: 理論人數合計(不含水蜘蛛)}、CSA、C2B、總標時、PPH"""
    seg_sec, seg_th = {}, {}
    for seg, zone, _d, _i, sec, dv in ROWS:
        seg_sec[seg] = seg_sec.get(seg, 0) + sec
        seg_th[seg] = seg_th.get(seg, 0) + sec / dv
    post = sum(v for _n, _k, v in POST7)
    seg_sec['cutting'] += post
    seg_th['cutting'] += post / DIV
    csa = seg_th['cutting'] + seg_th['stitching'] + seg_th['assembly']
    c2b = csa + seg_th['stf']
    tot = sum(seg_sec.values())
    return seg_sec, seg_th, csa, c2b, tot, 120.0 / c2b


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def main():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import migrate
    for s_ in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s_)
        except OSError:
            pass
    db.init_db()
    c = sqlite3.connect(WORK); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', 'm', 'manager', PW)
    db.create_user('ed', 'e', 'data_entry', PW)
    c = sqlite3.connect(WORK); ed_id = c.execute("select id from sys_users where username='ed'").fetchone()[0]; c.close()
    mid = db.create_model('S92', 'S92', 'mgr')['model_id']
    db.add_art_to_model(mid, 'S92-ART', eolr=EOLR, user='mgr')
    c = sqlite3.connect(WORK)
    for i, (nm, lk, _v) in enumerate(POST7, start=1):
        c.execute("INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)", (mid, 'cutting', '裁斷機', i, nm, lk))
    c.commit()
    ops = {r[0]: r[1] for r in c.execute("select name_zh,id from model_post_op where model_id=?", (mid,))}
    c.close()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        up = False
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); up = True; break
            except Exception:
                time.sleep(0.5)
        ck('隔離 serve.py 起得來', up)

        def login(u):
            rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=json.dumps({'username': u, 'password': PW}).encode())
            with urllib.request.urlopen(rq) as f:
                return (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(path, ck_, method='GET', body=None):
            rq = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None, headers={'Content-Type': 'application/json', 'Cookie': ck_})
            try:
                with urllib.request.urlopen(rq) as f:
                    return json.loads(f.read().decode())
            except urllib.error.HTTPError as e:
                return {'ok': False, 'http': e.code, 'raw': e.read().decode()[:300]}
        mg = login('mgr'); call('/api/model/%d/assign' % mid, mg, 'POST', {'user_id': ed_id}); ed = login('ed')
        seqs = {}
        bad = []
        for seg, zone, d, inp, _s, _dv in ROWS:
            seqs[(seg, zone)] = seqs.get((seg, zone), 0) + 1
            b = {'eolr': EOLR, 'segment': seg, 'zone': zone, 'seq': seqs[(seg, zone)]}
            b.update(inp)
            if (seg, zone) == ('cutting', '裁斷機') and d == 'D1':
                b['post_values'] = [{'op_id': ops[n], 'std': v} for n, _k, v in POST7]
            r = call('/api/model/%d/ie_row' % mid, ed, 'PUT', b)
            if r.get('ok') is False:
                bad.append((d, r))
        for seg, n in SPIDER.items():
            r = call('/api/model/%d/ie_row' % mid, ed, 'PUT', {'eolr': EOLR, 'segment': seg, 'zone': '其它直工', 'seq': 1, 'process_name': '水蜘蛛', 'actual_operators': n})
            if r.get('ok') is False:
                bad.append((seg + '水蜘蛛', r))
        ck('前提:全部列寫得進去(20 列 + 4 水蜘蛛)', not bad, bad[:3])
        sheets = {seg: call('/api/model/%d/ie?eolr=%d&segment=%s' % (mid, EOLR, seg), ed) for seg in ('cutting', 'stitching', 'assembly', 'stf')}

        def row_of(seg, zone, d):
            z = next((z for z in sheets[seg].get('zones', []) if z['zone'] == zone), {})
            return next((r for r in z.get('rows', []) if (r.get('part_name') or r.get('process_name')) == d), {})
        print('\n-- 逐列(標時 / 理論人數)--')
        for seg, zone, d, inp, sec, dv in ROWS:
            r = row_of(seg, zone, d)
            st = r.get('standard_time'); th = r.get('theory_operators')
            # 裁斷機列不回逐列標時(標時在分區層加總),該區標時改由下面『分區合計』驗;其餘分區逐列標時 + 理論都驗
            if st is None and zone != '裁斷機':      # 該區只有這一列 → 逐列標時不回時用分區標時(= 這一列)
                st = next((z for z in sheets[seg]['zones'] if z['zone'] == zone), {}).get('zone_ie_sec')
            ok_st = True if (zone == '裁斷機') else (st is not None and abs(float(st) - sec) < 1e-6)
            ck('%s %s 標時 = %.6g、理論 = %.6g' % (zone, d, sec, sec / dv),
               ok_st and th is not None and abs(float(th) - sec / dv) < 1e-6, (st, th))
        zc = next((z for z in sheets['cutting']['zones'] if z['zone'] == '裁斷機'), {})
        exp_zc = RW_D1 + RW_D2 + sum(v for _n, _k, v in POST7)
        ck('裁斷機 分區 IE 秒 = D1 %.3f + D2 %.3f + post 七組 Σ400 = %.3f' % (RW_D1, RW_D2, exp_zc), abs(float(zc.get('zone_ie_sec')) - exp_zc) < 1e-6, zc.get('zone_ie_sec'))
        for seg_, n_ in SPIDER.items():
            zs_ = next((z for z in sheets[seg_]['zones'] if z['zone'] == '其它直工'), {})
            act_ = [r.get('actual_operators') for r in zs_.get('rows', [])]
            ck('%s 水蜘蛛(其它直工)實際人數 = %d,且沒有標時/理論人數(不進理論合計)' % (seg_, n_),
               act_ and abs(float(act_[0]) - n_) < 1e-9 and float(zs_.get('zone_ie_sec') or 0) == 0.0 and float(zs_.get('zone_theory') or 0) == 0.0, (act_, zs_.get('zone_ie_sec'), zs_.get('zone_theory')))
        print('\n-- 逐段 / CSA / C2B / 總標時 / PPH --')
        seg_sec, seg_th, csa, c2b, tot, pph = side_calc()
        for seg in ('cutting', 'stitching', 'assembly', 'stf'):
            sh = sheets[seg]
            ck('%s 頁籤:標時 %.6g、理論人數 %.6f(不含水蜘蛛)' % (seg, seg_sec[seg], seg_th[seg]),
               abs(float(sh.get('seg_ie_sec')) - seg_sec[seg]) < 1e-6 and abs(float(sh.get('seg_mp')) - seg_th[seg]) < 1e-6, (sh.get('seg_ie_sec'), sh.get('seg_mp')))
        sys_csa = sum(float(sheets[s]['seg_mp']) for s in ('cutting', 'stitching', 'assembly'))
        sys_c2b = sys_csa + float(sheets['stf']['seg_mp'])
        sys_tot = sum(float(sheets[s]['seg_ie_sec']) for s in sheets)
        ck('CSA MP = %.6f(兩條路)' % csa, abs(sys_csa - csa) < 1e-6, (sys_csa, csa))
        ck('C2B MP = %.6f(兩條路)' % c2b, abs(sys_c2b - c2b) < 1e-6, (sys_c2b, c2b))
        ck('總標時 = %.3f 秒/雙(兩條路,標時零誤差)' % tot, abs(sys_tot - tot) < 1e-9, (sys_tot, tot))
        ck('C2B PPH = 120 ÷ %.6f = %.6f(兩條路)' % (c2b, pph), abs(120.0 / sys_c2b - pph) < 1e-6, (120.0 / sys_c2b, pph))
        print('\n路 1(手算)= 裁斷 %.3f/%.6f 針車 %.3f/%.6f 成型 %.3f/%.6f STF %.3f/%.6f CSA %.6f C2B %.6f 總標時 %.3f PPH %.6f' % (
            seg_sec['cutting'], seg_th['cutting'], seg_sec['stitching'], seg_th['stitching'], seg_sec['assembly'], seg_th['assembly'], seg_sec['stf'], seg_th['stf'], csa, c2b, tot, pph))
    finally:
        srv.terminate()
        for s_ in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s_)
            except OSError:
                pass
    os.makedirs(OUT, exist_ok=True)
    p = stamped(os.path.join(OUT, 'spec92_對帳.txt'))
    open(p, 'w', encoding='utf-8').write('\n'.join(LINES) + '\n')
    print('=' * 50)
    print('§9-2 兩條路對帳:共 %d 條,通過 %d,沒過 %d;輸出 %s' % (len(RES), sum(RES), len(RES) - sum(RES), p))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
