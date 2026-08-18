# -*- coding: utf-8 -*-
r"""★S1 自證:★改 Excel 一格 → ★畫面跟著變,★★程式碼一行都不必動。

★做法
  ① 起 server、真畫面開一個分區 → ★截圖(改之前)+ 讀該欄欄名
  ② ★只改 Excel 一格(某欄的欄名)—— ★不重啟 server、★不改任何一行程式碼
  ③ ★重整畫面 → ★截圖(改之後)+ 再讀一次欄名
  ④ ★`git diff` / `git status` 實得(★工作樹要乾淨,證明沒有改碼)
  ⑤ ★把 Excel 改回去,★複驗畫面也回去了

★同一支順便掃 DOM:★「★」「備註:」「刻意」「datalist」★命中必須 0。
"""
import hashlib
import os
import re
import subprocess
import sys

import openpyxl

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

XLSX = r'D:\smartpn-datacenter\DC\M1_IE\IE規格書_Jim版.xlsx'
# ★★C-612（D6，★本 session 第三次量測工具自己壞掉）：
#   ★原本寫 ROW=13 —— ★而 `針車!R13` 是【分區合計】那一列，★不是欄名列；
#   ★R13C10 實得是 `None` ⇒ ★改的是一個空格 ⇒ ★畫面當然不會變
#   ⇒ ★判準①「改 Excel 一格 → 畫面跟著變」★恆為【不過】，
#      ★而它看起來像是【系統沒有把 Excel 當來源】—— ★兩件完全不同的事。
#   ★實得（openpyxl 逐列印）：針車主流 欄名列 = ★R10；R10C10 = 「備註」。
SHEET, ROW, COL = '針車', 10, 10        # 針車主流 的欄名列 · 第 10 欄 = 「備註」
NEWNAME = '備註欄改名測試'
BAD = re.compile('|'.join([r'★', r'備註[:：]', r'刻意', r'datalist',
                           r'模擬網頁版', r'含水蜘蛛']))

SCAN_JS = """() => {
  const t = document.body ? (document.body.innerText || '') : '';
  const attrs = [];
  document.querySelectorAll('[title],[placeholder]').forEach(e => {
     const a = e.getAttribute('title'); const b = e.getAttribute('placeholder');
     if (a) attrs.push(a); if (b) attrs.push(b);
  });
  return {text: t, attrs: attrs};
}"""


def set_header(name):
    wb = openpyxl.load_workbook(XLSX, data_only=False)
    ws = wb[SHEET]
    old = ws.cell(ROW, COL).value
    ws.cell(ROW, COL).value = name
    wb.save(XLSX)
    return old


def zone_headers(pg, mid, seg, zone):
    pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, mid, seg),
            wait_until='networkidle')
    pg.wait_for_timeout(1000)
    return pg.evaluate("""(z) => {
        const t = document.querySelector('table.zt[data-zone="' + CSS.escape(z) + '"]');
        if (!t) return null;
        const h = t.querySelector('thead tr.hdr2');
        return h ? Array.from(h.querySelectorAll('th')).map(x =>
                     (x.innerText||'').replace(/\\s+/g,' ').trim()) : null;
    }""", zone)


def git(*args):
    return subprocess.run(['git'] + list(args), cwd=os.path.dirname(os.path.abspath(__file__)),
                          capture_output=True, encoding='utf-8', errors='replace').stdout


def main():
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-1200:])
        return 2
    srv = E.start_server()
    rc = 1
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv, slow_mo=0)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _a, _b = A1.run_act1(br)
                c = br.new_context(viewport={'width': 1900, 'height': 1050})
                pg = c.new_page()
                E.login(pg, 'editor')

                before = zone_headers(pg, mid, 'stitching', '針車主流')
                E.shot(pg, 'S1_自證_改Excel前')
                print('★改之前  針車主流 欄名 = %s' % before)

                # ★DOM 掃描(★禁字樣)
                d = pg.evaluate(SCAN_JS)
                hits = [x for x in ([d['text']] + d['attrs']) if BAD.search(x or '')]
                bad_lines = []
                for h in hits:
                    for ln in str(h).splitlines():
                        if BAD.search(ln):
                            bad_lines.append(ln.strip()[:120])
                print('★DOM 掃「★／備註:／刻意／datalist」→ ★命中 %d 行' % len(bad_lines))
                for ln in bad_lines[:20]:
                    print('     %s' % ln)

                # ══════════════════════════════════════════════════════════════
                # ★★① 改 Excel 一格 → 畫面跟著變
                #   ★★C-612 之二:★原本這一步是把欄名【改成另一個名字】——
                #     ★而系統的欄名是【對照到系統欄的鍵】,★改成系統沒有的名字
                #     ★不是「改名」,是【規格檔錯了】⇒ ★系統照 S1 fail-loud(見 ④)。
                #   ⇒ ★那個判準量的根本不是「畫面會不會跟著變」。
                #   ★改成:★把那一格【清空】—— ★Excel 少一欄,★畫面就要少一欄。
                #     ★這是【系統設計上會反映】的那種一格變動,★而它一樣只動一格。
                # ══════════════════════════════════════════════════════════════
                # ★★「git diff 為空」★要量的是【改 Excel 之後有沒有動到碼】——
                #   ★不是【工作樹乾不乾淨】(★樹上本來就有別輪留下的未提交變更)。
                #   ⇒ ★改之前先照一張 git 快照,★改之後再照一張,★兩張逐位元相同才算。
                g0 = hashlib.sha256((git('status', '--porcelain') + '---GITSEP---'
                                     + git('diff')).encode('utf-8', 'replace')).hexdigest()
                old = set_header(None)
                print('★① 只改 Excel 一格:%s!R%dC%d 「%s」→ ★清空(★沒有重啟 server)'
                      % (SHEET, ROW, COL, old))
                after = zone_headers(pg, mid, 'stitching', '針車主流')
                E.shot(pg, 'S1_自證_改Excel後')
                print('★改之後  針車主流 欄名 = %s' % after)
                print('★欄數 %s → %s' % (len(before or []), len(after or [])))

                g1 = hashlib.sha256((git('status', '--porcelain') + '---GITSEP---'
                                     + git('diff')).encode('utf-8', 'replace')).hexdigest()
                ok_nocode = (g0 == g1)
                print('★git 快照(status+diff) 改前 %s' % g0[:16])
                print('★git 快照(status+diff) 改後 %s' % g1[:16])
                print('★★改 Excel 之後【一行碼都沒有動】= %s' % ok_nocode)

                set_header(old)
                back = zone_headers(pg, mid, 'stitching', '針車主流')
                print('★② 改回去後 針車主流 欄名 = %s' % back)

                # ══════════════════════════════════════════════════════════════
                # ★★④ S1 逐字:「讀不到 → ★fail-loud,★不得回退舊定義」
                #   ★做法:★把欄名改成一個【系統沒有的名字】——
                #   ★★要看到的是【那一句話】,★不是【安靜地少一個分區】,
                #     ★更不是【回退成舊的欄位定義照樣畫得出來】。
                # ══════════════════════════════════════════════════════════════
                _o2 = set_header(NEWNAME)
                pg.goto('%s/ie-edit?model_id=%s&eolr=120&segment=stitching' % (E.BASE, mid),
                        wait_until='networkidle')
                pg.wait_for_timeout(1200)
                loud = pg.evaluate("() => (document.body.innerText || '')")
                E.shot(pg, 'S1_自證_規格檔錯_fail_loud')
                said = [ln.strip() for ln in loud.splitlines()
                        if ('沒有對應的系統欄' in ln or '規格檔' in ln)]
                nz = pg.evaluate("() => document.querySelectorAll('table.zt[data-zone]').length")
                print('★④ 改成系統沒有的欄名 → ★畫面說的話 = %s' % (said[:3] or '(★一句話都沒有)'))
                print('★④ 此時畫面上的分區表數 = %d(★回退舊定義的話這裡會 > 0)' % nz)
                set_header(_o2)

                ok_change = (before != after) and (before is not None) and (after is not None)                     and ('備註' in before) and ('備註' not in after)                     and (len(after) == len(before) - 1)
                ok_loud = (len(said) > 0) and (nz == 0)
                ok_back = (before == back)
                ok_dom = (len(bad_lines) == 0)
                print()
                print('=' * 90)
                print('★① 改 Excel 一格(清空欄名)→ 畫面少那一欄 = %s' % ('過' if ok_change else '不過'))
                print('★② 改回去 → 畫面逐格回去               = %s' % ('過' if ok_back else '不過'))
                print('★③ DOM 禁字樣命中 = %d(必須 0)         = %s'
                      % (len(bad_lines), '過' if ok_dom else '不過'))
                print('★④ 規格檔錯 → fail-loud 且不回退舊定義 = %s' % ('過' if ok_loud else '不過'))
                print('★⑤ 改 Excel 之後一行碼都沒動(git 快照相同) = %s'
                      % ('過' if ok_nocode else '不過'))
                rc = 0 if (ok_change and ok_back and ok_dom and ok_loud and ok_nocode) else 1
                c.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)
    return rc


if __name__ == '__main__':
    sys.exit(main())
