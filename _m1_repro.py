# -*- coding: utf-8 -*-
r"""M-1 · 裁斷機六組後製工序【實際人數】—— ★存進去之後,★換一條路讀回來還在不在。

★為什麼不是再跑一次 `s3_verify.py`(RUN19 4-5 已寫明):
  ★`s3_verify` 是【同一次流程裡存了再讀】—— ★寫與讀若在同一條路上,
  ★Jim 說的【寫進 A 讀 B】照定義就照不出來 ⇒ ★那個 0 可能是【沒走到那條路】。
★∴ 本支存一次、★換四條路各讀一次,★並直接查庫看那六個值到底落在哪一張表。
"""
import json
import os
import sqlite3
import sys

import sim7_env as E
import s3_verify as S3

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))

SEG, ZONE, EOLR = 'cutting', '裁斷機', 120
# ★六組各給【不同的】值 —— 對錯位置一眼看得出來(全填 1 就分不出來)
PA = {'印线/画线': 11, '削皮': 12, '贴补强': 13, '涂边': 14, '热压': 15, '打磨': 16}
PS = {'印线/画线': 12, '削皮': 14, '贴补强': 16, '涂边': 18, '热压': 20, '打磨': 22}
BASE_FILL = {'mat_cat': 'PU', 'part_name': '鞋面A', 'process_name': '工序A',
             'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
             'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 3}


def read_pa(pg):
    """★讀畫面上那六格【實際人數】(★evaluate 只用來讀)。"""
    z = S3.read_zone(pg, ZONE)
    if not z:
        return None
    rows = [r for r in z['rows'] if not r['isnew']]
    if not rows:
        return {}
    cells = {}
    for c in rows[0]['cells']:
        cells[c['cls'].split()[0]] = c
    out = {}
    for grp, col in S3.POST_GRP.items():
        c = cells.get('pa-' + col)
        out[grp] = None if c is None else (c['val'] or '')
    return out


def db_probe():
    """★那六個值到底落在哪一張表(★寫進 A 讀 B 的 A 與 B 各查一次)。"""
    con = sqlite3.connect(E.DB)
    con.row_factory = sqlite3.Row
    out = {}
    rs = con.execute("SELECT id, eolr, stage_id, seq, "
                     + ', '.join(c + '_actual' for c in S3.POST_GRP.values()) +
                     " FROM model_ie_process WHERE segment=? AND zone=? ORDER BY id",
                     (SEG, ZONE)).fetchall()
    out['model_ie_process(舊六欄)'] = [dict(r) for r in rs]
    try:
        rs = con.execute('SELECT row_id, post_op_id, legacy_key, eolr, act '
                         'FROM model_ie_post_actual ORDER BY row_id, legacy_key').fetchall()
        out['model_ie_post_actual(每版表)'] = [dict(r) for r in rs]
    except Exception as ex:
        out['model_ie_post_actual(每版表)'] = '★查不到:%s' % ex
    try:
        rs = con.execute('SELECT row_id, post_op_id, std, act '
                         'FROM model_ie_post_value ORDER BY row_id, post_op_id').fetchall()
        out['model_ie_post_value(長表)'] = [dict(r) for r in rs]
    except Exception as ex:
        out['model_ie_post_value(長表)'] = '★查不到:%s' % ex
    try:
        rs = con.execute('SELECT id, model_id, segment, zone, legacy_key, seq, name_zh '
                         'FROM model_ie_post_op ORDER BY id').fetchall()
        out['model_ie_post_op(工序清單)'] = [dict(r) for r in rs]
    except Exception as ex:
        out['model_ie_post_op(工序清單)'] = '★查不到:%s' % ex
    con.close()
    return out


def url(mid, eolr=EOLR, stage=None):
    u = '%s/ie-edit?model_id=%s&eolr=%d&segment=%s' % (E.BASE, mid, eolr, SEG)
    if stage:
        u += '&stage_id=%s' % stage
    return u


def main():
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-800:])
        return 2
    print('★隔離庫種子:%s' % kv)
    srv = E.start_server()
    report = {}
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                print('★真畫面建好 Model:%s' % mid)
                c = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg = c.new_page()
                E.login(pg, 'editor')
                pg.goto(url(mid), wait_until='networkidle')
                pg.wait_for_timeout(900)

                # ── ★填(★真點真打)─────────────────────────────────────────
                z0 = S3.read_zone(pg, ZONE)
                newrow = [r for r in z0['rows'] if r['isnew']]
                seq = newrow[-1]['seq'] if newrow else None
                print('★要填的那一列 seq=%s' % seq)
                bad = []
                for k, v in BASE_FILL.items():
                    cls = S3.SRC_CLASS.get(k, 's-' + k)
                    ok, why = S3.type_cell(pg, ZONE, seq, cls, v)
                    if not ok:
                        bad.append((k, why))
                for grp, col in S3.POST_GRP.items():
                    ok, why = S3.type_cell(pg, ZONE, seq, 'ps-' + col, PS[grp])
                    if not ok:
                        bad.append((grp + '_標時', why))
                    ok, why = S3.type_cell(pg, ZONE, seq, 'pa-' + col, PA[grp])
                    if not ok:
                        bad.append((grp + '_實際', why))
                print('★打不進去的格 %d %s' % (len(bad), bad[:6]))
                report['打不進去'] = bad
                # ★存檔前先看畫面上那六格現在是什麼(★沒存之前就是空的話,問題在填不在存)
                report['A_存檔前畫面'] = read_pa(pg)
                pg.locator('#btn-save').click()
                pg.wait_for_timeout(2000)
                try:
                    report['存檔訊息'] = pg.locator('#msg').inner_text().strip()[:200]
                except Exception:
                    report['存檔訊息'] = '(讀不到)'
                print('★存檔訊息:%s' % report['存檔訊息'])
                report['B_存完當下'] = read_pa(pg)
                E.shot(pg, 'M1_B_存完當下')

                # ── ★路 1:同一頁重整 ──────────────────────────────────────
                pg.reload(wait_until='networkidle')
                pg.wait_for_timeout(1200)
                report['C_重整'] = read_pa(pg)
                E.shot(pg, 'M1_C_重整')

                # ── ★路 2:切到 60 再切回 120 ─────────────────────────────
                pg.goto(url(mid, 60), wait_until='networkidle')
                pg.wait_for_timeout(1200)
                report['D_切到60'] = read_pa(pg)
                E.shot(pg, 'M1_D_切到60')
                pg.goto(url(mid, 120), wait_until='networkidle')
                pg.wait_for_timeout(1200)
                report['E_切回120'] = read_pa(pg)
                E.shot(pg, 'M1_E_切回120')

                # ── ★路 3:換一個 session 重新登入 ────────────────────────
                c2 = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg2 = c2.new_page()
                E.login(pg2, 'editor')
                pg2.goto(url(mid), wait_until='networkidle')
                pg2.wait_for_timeout(1200)
                report['F_換session重登'] = read_pa(pg2)
                E.shot(pg2, 'M1_F_換session重登')

                # ── ★路 4:版本下拉有幾版、切過去讀 ──────────────────────
                try:
                    opts = pg2.evaluate(
                        """() => Array.from(document.querySelectorAll('#sel-stage option'))
                                 .map(o => ({v:o.value, t:(o.innerText||'').trim()}))""")
                except Exception:
                    opts = []
                report['版本下拉'] = opts
                if len(opts) > 1:
                    pg2.goto(url(mid, EOLR, opts[-1]['v']), wait_until='networkidle')
                    pg2.wait_for_timeout(1200)
                    report['G_切版本'] = read_pa(pg2)
                    E.shot(pg2, 'M1_G_切版本')

                # ── ★API 那一頭回什麼(★畫面與 API 不一致的話要分得出來)──
                try:
                    st, js = E.api_as('editor', 'GET',
                                      '/api/model/%s/ie?eolr=%d&segment=%s'
                                      % (mid, EOLR, SEG))
                    report['API_status'] = st
                    zs = [z for z in (js or {}).get('zones', []) if z.get('zone') == ZONE]
                    if zs:
                        rr = [r for r in zs[0]['rows']][:1]
                        report['API_六格'] = {g: (rr[0].get(c + '_act') if rr else None)
                                              for g, c in S3.POST_GRP.items()}
                        report['API_post_source'] = zs[0].get('post_source')
                except Exception as ex:
                    report['API_status'] = '★打不到:%s' % ex
                c.close()
                c2.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)

    report['庫'] = db_probe()
    out = os.path.join(E.ORD, 'M1_repro_%s.json' % E.RUN_DATE)
    json.dump(report, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('\n' + '=' * 90)
    for k in ('A_存檔前畫面', 'B_存完當下', 'C_重整', 'D_切到60', 'E_切回120',
              'F_換session重登', 'G_切版本', 'API_六格'):
        if k in report:
            print('★%-14s %s' % (k, report[k]))
    print('★API_post_source = %s' % report.get('API_post_source'))
    print('★版本下拉 = %s' % report.get('版本下拉'))
    for t, v in report['庫'].items():
        print('★庫 %s:%s' % (t, json.dumps(v, ensure_ascii=False)[:600]))
    print('★落檔 %s' % out)
    want = {g: str(v) for g, v in PA.items()}
    ok = all(report.get(k) == want for k in ('C_重整', 'E_切回120', 'F_換session重登'))
    print('★★三條讀回路徑都拿到原值 = %s(★期望 %s)' % (ok, want))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
