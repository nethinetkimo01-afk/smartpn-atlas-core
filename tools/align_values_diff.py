# -*- coding: utf-8 -*-
"""規格書修正單_20261009_表格對齊基準 驗收 (f):改前改後逐格比【值】,差異必須 0。
做法:同一頁、同一資料、同一登入,各開兩次 —— 一次把 /atlas_table.js 擋掉(=改前的樣子),一次照常載入(=改後)。
逐格(表序、列、欄)比:
  數字格 → 轉成數值比,必須相等(7 與 7.0 數值相同,算「值相同,只補了零」,另列計數)
  文字格 → 必須逐字相同
  輸入框 → 比 value
  格數、列數、表數也要一樣(不增刪欄、不增刪列)
只讀(登入與瀏覽),不寫庫。用法: python tools\\align_values_diff.py [--base URL]"""
import sys, re, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from align_check import login

DUMP = r"""
() => Array.from(document.querySelectorAll('table')).map(tb => Array.from(tb.rows).map(tr => Array.from(tr.cells).map(c => {
  const i = c.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select');
  return i ? 'IN:' + i.value : c.textContent.trim();
})));
"""
NUM = re.compile(r'^[-+]?[\d,]*\.?\d+%?$')


def cmp(name, a, b, tot):
    bad = 0; cells = 0; padded = 0
    if len(a) != len(b):
        print('✗ %s 表數不同 %d vs %d' % (name, len(a), len(b))); tot['bad'] += 1; return
    for ti, (ta, tb) in enumerate(zip(a, b)):
        if len(ta) != len(tb):
            print('✗ %s 表%d 列數不同 %d vs %d' % (name, ti, len(ta), len(tb))); bad += 1; continue
        for ri, (ra, rb) in enumerate(zip(ta, tb)):
            if len(ra) != len(rb):
                print('✗ %s 表%d 列%d 欄數不同' % (name, ti, ri)); bad += 1; continue
            for ci, (x, y) in enumerate(zip(ra, rb)):
                cells += 1
                if x == y: continue
                xa, ya = x.replace(',', ''), y.replace(',', '')
                if NUM.match(xa) and NUM.match(ya) and not xa.endswith('%') and not ya.endswith('%'):
                    try:
                        if abs(float(xa) - float(ya)) < 1e-12:
                            padded += 1; continue
                    except ValueError:
                        pass
                bad += 1
                if bad <= 5: print('   ✗ 表%d 列%d 欄%d: 前「%s」後「%s」' % (ti, ri, ci, x[:30], y[:30]))
    print(('✓' if not bad else '✗') + ' %-30s 格 %-6d 值不同 %d(只補零、數值相同 %d)' % (name, cells, bad, padded))
    tot['bad'] += bad; tot['cells'] += cells; tot['padded'] += padded


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default=None); a = ap.parse_args()
    from _live_guard import resolve_base
    a.base = resolve_base(a.base)
    tot = {'bad': 0, 'cells': 0, 'padded': 0}
    with sync_playwright() as p:
        br = p.chromium.launch()
        for who in ('manager', 'editor'):
            ctxs = {}
            for mode in ('before', 'after'):
                c = br.new_context(viewport={'width': 1600, 'height': 1000})
                if mode == 'before':
                    c.route('**/atlas_table.js*', lambda r: r.abort())
                pg = c.new_page(); login(pg, a.base, who); ctxs[mode] = pg
            def both(name, fn):
                out = {}
                for m, pg in ctxs.items():
                    fn(pg); pg.wait_for_timeout(2800); out[m] = pg.evaluate(DUMP)
                cmp(who + ':' + name, out['before'], out['after'], tot)
            if who == 'manager':
                for i, tn in enumerate(['人數', 'PPH', '標時', '效率對比', '鞋型資訊']):
                    def f(pg, i=i):
                        pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr', timeout=20000)
                        pg.locator('[data-tab],.gtab,#tabs button').nth(i).click()
                    both('總表_' + tn, f)
                both('審核記錄', lambda pg: (pg.goto(a.base + '/ie/reviews'), pg.wait_for_timeout(1500), pg.evaluate("()=>document.querySelectorAll('button,a,div,span').forEach(e=>{if((e.textContent||'').trim().startsWith('審核記錄')&&e.children.length<=1)e.click()})")))
                both('編制表', lambda pg: pg.goto(a.base + '/bianche'))
                both('DS-04', lambda pg: (pg.goto(a.base + '/ds04'), pg.wait_for_timeout(1500), pg.evaluate("()=>{for(let k=0;k<4;k++)document.querySelectorAll('*').forEach(e=>{if(e.children.length<=3&&/^[▶►▸]/.test((e.textContent||'').trim())&&e.offsetParent)e.click()})}")))
            else:
                # ★夜間工單 20261012 第三項:Model id 從系統讀(取前三個),不寫死舊測試鞋型
                _pgm = ctxs['after']
                _ms = _pgm.evaluate("async()=>{const r=await fetch('/api/ie_model_list');const j=await r.json();return (j.models||[]).slice(0,3).map(m=>[m.model_id,m.shoe||('M'+m.model_id)])}")
                for mid, nm in _ms:
                    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                        both('編輯頁_%s_%s' % (nm, seg), lambda pg, mid=mid, seg=seg: pg.goto(a.base + '/ie-edit?model_id=%s&eolr=60&segment=%s' % (mid, seg)))
        br.close()
    print('\n合計 格 %d,值不同 %d,只補零 %d' % (tot['cells'], tot['bad'], tot['padded']))
    sys.exit(1 if tot['bad'] else 0)


if __name__ == '__main__':
    main()
