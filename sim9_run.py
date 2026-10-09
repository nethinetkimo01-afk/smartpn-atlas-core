# -*- coding: utf-8 -*-
r"""S9 總驅動(`ORDERS_20260817_2000`)· ★一次開機、一個隔離庫、★一顆 headed 瀏覽器。

S9-1 用 Excel 上 Jim 填的值逐格輸入 → 系統算出的值與 Excel 逐格相同(完整精度)
S9-2 合併實際人數 七步 + 五條紅向(★另存 K > 0)   ← 走第八幕
S9-3 審查六步 + 權限落地 + 鎖定版四道擋            ← 走第五幕
S9-4 備份三判準 + 還原演練                        ← 另一支(不需要瀏覽器)
S9-5 129 規劃書                                   ← 文件

用法 python sim9_run.py [--headless] [--hold]
  ★`--hold` = ★跑完★不關 server(S9 出口第 6 項要求 server 保持執行)
★依 SKILL 第八節:D1 真畫面 / D2 三層驗 / D3 紅向 / D4 基準值 / D5 截圖 sha / D6 工具先驗
"""
import hashlib
import json
import os
import sys
import time

import sim7_env as E

PORT_CHK = E.PORT

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def shot_dedup():
    """★D5:同輪截圖 sha256 相同張數★必須為 0。"""
    if not os.path.isdir(E.SHOT):
        return 0, 0, {}
    h = {}
    for f in sorted(os.listdir(E.SHOT)):
        if not f.endswith('.png'):
            continue
        d = hashlib.sha256(open(os.path.join(E.SHOT, f), 'rb').read()).hexdigest()
        h.setdefault(d, []).append(f)
    dup = {k: v for k, v in h.items() if len(v) > 1}
    return sum(len(v) for v in h.values()), sum(len(v) for v in dup.values()), dup


def _port_busy(port):
    """★5140 現在有人在聽嗎(★只探測,不連庫)。"""
    import socket
    s = socket.socket()
    s.settimeout(0.6)
    try:
        return s.connect_ex(('127.0.0.1', int(port))) == 0
    finally:
        s.close()


def main():
    # ★★C-324(2026-08-18 實得):★開跑前先確認 5140 沒人在聽 —— ★有人在聽就★停,不硬跑。
    #   ★★為什麼(★真的踩到了,★不是預防性寫法):
    #     前一趟被外部 timeout 砍掉,★`E.stop_server()` 沒跑到 ⇒ ★舊 server 還在 5140,
    #     ★而它手上是【上一趟的舊庫】(裡面有一個被鎖定的 Model)。
    #     ★本趟 `E.seed()` 砍掉舊庫檔、建了新庫(輸出 models=0/rows=0,★看起來完全正常),
    #     ★但 `wait_health()` 探到的是【舊 server】⇒ ★★瀏覽器整趟都在跟舊庫講話。
    #   ★★症狀離根因很遠:S9-1 存檔回「這是**鎖定版**,不能改」——
    #     ★而新庫裡連一個 Model 都還沒有,★根本不可能有鎖定版。
    #   ★∴ 這是「量測環境不是我以為的那個」——★與 D6(工具先驗)同一族,
    #     ★只是壞掉的不是腳本,是【它連到的東西】。
    #   ★fail-loud:★印出來就停,★不要「順便重用」——重用會讓整趟結果無效而看不出來。
    if _port_busy(PORT_CHK):
        print('★★停:port %s ★已經有人在聽 —— ★可能是前一趟沒收掉的 server。' % PORT_CHK)
        print('   ★本趟【不跑】:硬跑會連到舊庫,★整趟結果無效而且看不出來。')
        print('   ★處置:先收掉那個行程(它持有 %s),再重跑。' % E.DB)
        return 2
    kv, log = E.seed()
    if kv is None:
        print('★S9-1 失敗:種不了帳號\n' + log[-1500:])
        return 2
    print('★隔離庫種子:★只建四個帳號 → %s(★model=0 / IE 列=0 ⇒ 沒種資料)' % kv)
    srv = E.start_server()
    REC = E.Rec()
    s91_rows = []
    filled = 0
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        headless = '--headless' in sys.argv
        with sync_playwright() as p:
            br = p.chromium.launch(headless=headless, slow_mo=0 if headless else 12)
            try:
                # ── S9-1 ①② 結構:★真畫面建(第一幕),★不種資料 ──────────────
                import sim7_act1 as A1
                A1.REC = REC
                mid, mid2, mid3 = A1.run_act1(br)
                print('\n──── S9-1①② 結構建好(真畫面):GD-M1=%s GD-M2=%s GD-M3=%s ────\n'
                      % (mid, mid2, mid3))

                def page(role='editor'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1050})
                    pg = c.new_page()
                    E.login(pg, role)
                    return c, pg

                # ── S9-1 ③ 逐格輸入 Jim 的值 ───────────────────────────────
                import sim9_s91 as S91
                c, pg = page('editor')
                s91_rows, filled = S91.run(pg, mid, REC)
                E.shot(pg, 'S9-1_填完Jim的值_裁斷')
                diff = [r for r in s91_rows if r[6] != '相同']
                print('\n★★S9-1 逐格:比對 %d 格 / ★差異 %d;真打進 %d 格\n'
                      % (len(s91_rows), len(diff), filled))
                c.close()

                # ★★C-322(2026-08-18):★第五幕在前、第八幕在後 —— ★與 `sim7_run.py` 原序一致。
                #   ★本輪實得:我原本把第八幕排在前面,★而 8-8 為了驗「鎖定後擋改」
                #     會把版本推到【送審中】⇒ ★第五幕 5-1「送審鈕可見」就變成 False。
                #   ★★兩件事都要做,缺一不可:①還原(8-8 已補)②★順序回到原序。
                #   ★只做①仍有風險:任何一步中途失敗,還原就跑不到。★順序是結構性的保護。
                # ── S9-3 審查(第五幕)───────────────────────────────────────
                if '--skip5' not in sys.argv:
                    import sim7_act5 as A5
                    A5.REC = REC
                    try:
                        A5.run(br, mid, REC, mid2, mid3)
                    except Exception as ex:
                        REC.add('S9-3', '審查整段', '不過', '★腳本例外:%s' % str(ex)[:200],
                                '待查', '')

                # ── S1 · 機器名稱兩層下拉(Jim 2026-08-18《所用工具》原檔)────────
                if '--skipmt' not in sys.argv:
                    import sim9_mt as MT
                    c, pg = page('editor')
                    try:
                        MT.run(pg, mid, REC)
                    except Exception as ex:
                        REC.add('S1-下拉', '整段', '不過', '★腳本例外:%s' % str(ex)[:200],
                                '待查', '')
                    c.close()

                # ── S9-2 合併(第八幕 9 步 + 紅向)────────────────────────────
                if '--skip8' not in sys.argv:
                    import sim7_act8 as A8
                    A8.REC = REC
                    try:
                        A8.run(br, mid, REC, mid2, mid3)
                    except Exception as ex:
                        REC.add('S9-2', '合併整段', '不過', '★腳本例外:%s' % str(ex)[:200],
                                '待查', '')

                # ── 出口 ───────────────────────────────────────────────────
                tot, dup, dupmap = shot_dedup()
                REC.add('S9-出口', '截圖 sha256 去重(D5)',
                        '過' if dup == 0 else '不過',
                        '同輪 %d 張;★sha256 相同 %d 張 %s'
                        % (tot, dup, list(dupmap.values())[:3]),
                        '' if dup == 0 else '該步證據作廢', E.SHOT)
                rowp = os.path.join(E.ORD, 'SIM9_rows_%s.json' % E.RUN_DATE)
                REC.dump(rowp)
                json.dump(s91_rows, open(os.path.join(E.ORD, 'SIM9_s91_逐格_%s.json'
                                                      % E.RUN_DATE), 'w', encoding='utf-8'),
                          ensure_ascii=False, indent=1)
                ok = sum(1 for r in REC.rows if r['verdict'] == '過')
                ng = sum(1 for r in REC.rows if r['verdict'] != '過')
                print('\n' + '=' * 92)
                print('★★S9 合計:過 %d ／ 不過 %d' % (ok, ng))
                print('★★S9-1 逐格差異 = %d(★0 才算過)' % len(diff))
                for r in REC.rows:
                    if r['verdict'] != '過':
                        print('   ★不過 [%s] %s — %s' % (r['act'], r['step'], str(r['actual'])[:120]))
                print('★落檔 %s' % rowp)
                if '--hold' in sys.argv:
                    print('\n' + '=' * 92)
                    print('★★S9 出口第 6 項 · server 保持執行')
                    print('   網址      %s/        與 %s/ie-edit?model_id=%s&eolr=120&segment=cutting'
                          % (E.BASE, E.BASE, mid))
                    print('   ★測試帳號 editor  = %s / %s' % (E.USERS['editor'], E.PW))
                    print('   ★測試帳號 manager = %s / %s' % (E.USERS['manager'], E.PW))
                    print('   ★Model 名稱 = GD-M1(鞋型 GD-SHOE-1;ART A-101 / A-102)')
                    print('   ★server PID = %d;隔離庫 %s' % (srv.pid, E.DB))
                    print('=' * 92)
                    while True:
                        time.sleep(60)
                return 0 if ng == 0 and not diff else 1
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        if '--hold' not in sys.argv:
            E.stop_server(srv)


if __name__ == '__main__':
    sys.exit(main())
