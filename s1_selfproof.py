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
import os
import re
import subprocess
import sys

import openpyxl

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

XLSX = r'D:\smartpn-datacenter\DC\M1_IE\IE規格書_Jim版.xlsx'
SHEET, ROW, COL = '針車', 13, 10        # 針車主流 的欄名列 · 第 10 欄 = 「備註」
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

                old = set_header(NEWNAME)
                print('★只改 Excel 一格:%s!R%dC%d 「%s」→「%s」(★沒有重啟 server)'
                      % (SHEET, ROW, COL, old, NEWNAME))
                after = zone_headers(pg, mid, 'stitching', '針車主流')
                E.shot(pg, 'S1_自證_改Excel後')
                print('★改之後  針車主流 欄名 = %s' % after)

                gs = git('status', '--porcelain')
                gd = git('diff', '--stat')
                print('★git status --porcelain(工作樹) 實得 %d 列'
                      % len([x for x in gs.splitlines() if x.strip()]))
                print('★git diff --stat 實得 %d 列'
                      % len([x for x in gd.splitlines() if x.strip()]))

                set_header(old)
                back = zone_headers(pg, mid, 'stitching', '針車主流')
                print('★改回去後 針車主流 欄名 = %s' % back)

                ok_change = (before != after) and (NEWNAME in (after or []))
                ok_back = (before == back)
                ok_dom = (len(bad_lines) == 0)
                print()
                print('=' * 90)
                print('★① 改 Excel 一格 → 畫面跟著變      = %s' % ('過' if ok_change else '不過'))
                print('★② 改回去 → 畫面也回去             = %s' % ('過' if ok_back else '不過'))
                print('★③ DOM 禁字樣命中 = %d(必須 0)     = %s'
                      % (len(bad_lines), '過' if ok_dom else '不過'))
                rc = 0 if (ok_change and ok_back and ok_dom) else 1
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
