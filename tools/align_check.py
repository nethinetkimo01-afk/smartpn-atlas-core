# -*- coding: utf-8 -*-
"""★2026-10-20:本支的判準(數字欄靠右、表頭與內容同向)已被 10_SPEC §47-2-A 取代(往來 016;表頭一律置中、數字置中)——
  跑它會照舊判準報紅,那是預期的;對齊驗收改用 repo 根目錄 c9_acceptance.py。本支保留不刪(舊判準的證據)。
規格書修正單_20261009_表格對齊基準 驗收 (a)(b)(c)(d):在 5140 真登入、真開頁,逐表逐欄量【算出來的對齊】。
判準(獨立於 atlas_table.js 的分類,從畫面上看到的內容另判一次):
  頭身同向:同一欄的表頭與其底下所有格,算出來的 text-align 同向
  數字欄(內容全是數字/百分比/佔位字)→ 靠右;文字欄 → 靠左;操作欄(勾選框/按鈕/序號)→ 置中
  同欄小數位數一致(只看純文字格)
用法: python tools\align_check.py [--base http://127.0.0.1:5140] [--shots DIR] [--json OUT]
不寫庫(只登入與瀏覽)。"""
import sys, os, re, json, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright

MEASURE = r"""
() => {
  const PH = new Set(['', '—', '-', '無IE資料', '(尚未掛)', '–', 'N/A']);
  const NUM = /^[-+]?[\d,]*\.?\d+%?$/;
  const dirOf = (el) => { const a = getComputedStyle(el).textAlign;
    return (a === 'right' || a === 'end') ? 'right' : (a === 'center') ? 'center' : 'left'; };
  const vis = (el) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const out = [];
  document.querySelectorAll('table').forEach((tb, ti) => {
    if (!vis(tb)) return;
    const rows = Array.from(tb.rows);
    const occ = [];               // 佔位表(處理 rowspan/colspan)
    const cellsByCol = {};        // col -> {heads:[], body:[]}
    rows.forEach((tr, r) => {
      occ[r] = occ[r] || [];
      let c = 0;
      Array.from(tr.cells).forEach(cell => {
        while (occ[r][c]) c++;
        const cs = cell.colSpan || 1, rs = cell.rowSpan || 1;
        for (let i = 0; i < rs; i++) for (let j = 0; j < cs; j++) { (occ[r + i] = occ[r + i] || [])[c + j] = true; }
        if (cs === 1 && vis(cell)) {
          const isHead = cell.tagName === 'TH';
          (cellsByCol[c] = cellsByCol[c] || {heads: [], body: []})[isHead ? 'heads' : 'body'].push(cell);
        }
        c += cs;
      });
    });
    Object.keys(cellsByCol).forEach(k => {
      const {heads, body} = cellsByCol[k];
      if (!heads.length || body.length < 1) return;
      const vals = [];
      let act = 0, inputs = 0;
      body.forEach(td => {
        const cb = td.querySelector('input[type=checkbox],input[type=radio],button,.btn');
        const inp = td.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select');
        if (cb && !inp) { act++; return; }
        vals.push((inp ? (inp.value || '') : td.textContent).trim());
        if (inp) inputs++;
      });
      const nonph = vals.filter(v => !PH.has(v));
      let kind;
      const h0 = heads[0].textContent.trim();
      if (act && act >= body.length * 0.8) kind = 'act';
      // ★2026-10-13(BT-38/C-861 移除 post 徽章與「⊞ 展開全部」鈕):序號欄第一層表頭原本是 ⊞,現為空殼;
      //   ⇒ 辨認「序號/狀態/是否類置中」不再只看第一格表頭,改看該欄任一層表頭(第二層本來就寫「序號」)。判準(這類欄必須置中)一字未動。
      else if (heads.some(h => /^(#|⊞|序號|序|STT|狀態|是否|操作|外包鞋面)$/.test(h.textContent.trim()))) kind = 'act';   // 規格條 3:序號、狀態、是否類置中
      else if (nonph.length && nonph.every(v => NUM.test(v))) kind = 'num';
      else if (!nonph.length) kind = 'ph';
      else kind = 'txt';
      const hd = heads.map(dirOf), bd = body.map(td => {
        const inp = td.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden])');
        return inp ? dirOf(inp) : dirOf(td); });
      const hset = Array.from(new Set(hd)), bset = Array.from(new Set(bd));
      const same = hset.length === 1 && bset.length === 1 && hset[0] === bset[0];
      const want = kind === 'num' ? 'right' : kind === 'txt' ? 'left' : kind === 'act' ? 'center' : null;
      const wantOK = want === null ? true : (bset.length === 1 && bset[0] === want);
      // 小數位數:只看純文字(無 input)的數字格
      const decs = new Set();
      if (kind === 'num') body.forEach(td => { if (td.querySelector('input,select')) return;
        const t = td.textContent.trim(); if (NUM.test(t)) decs.add((t.split('.')[1] || '').replace('%', '').length); });
      out.push({t: ti, col: +k, head: heads[0].textContent.trim().slice(0, 14), hkey: heads.map(h => h.textContent.trim()).join('|'), kind, hd: hset, bd: bset, same, wantOK,
                decs: Array.from(decs).sort(), n: body.length, vmid: heads.every(h => ['middle', 'center'].includes(getComputedStyle(h).verticalAlign) || h.rowSpan === 1)});
    });
  });
  // 空白欄跟同名表頭的有內容欄同向
  // ★2026-10-13:『同名』改比整欄各層表頭(hkey)而非只比第一層——BT-38/C-861 移除「⊞」後,序號欄第一層成空白,
  //   只比第一層會讓『材料』欄(第一層也空白)誤向序號欄借『置中』。比得更具體,判準本身(空白欄與同名表頭的有內容欄同向)未動。
  const byT = {};
  out.forEach(r => { (byT[r.t] = byT[r.t] || []).push(r); });
  out.forEach(r => { if (r.kind === 'ph') { const peer = (byT[r.t] || []).find(q => q !== r && q.hkey === r.hkey && q.kind !== 'ph'); if (peer) { r.kind = peer.kind; r.wantOK = (r.bd.length === 1 && r.bd[0] === (peer.kind === 'num' ? 'right' : peer.kind === 'txt' ? 'left' : 'center')); } } });
  return out;
}
"""


def login(pg, base, who):
    pg.goto(base + '/login')
    pg.locator('#username').fill(who)
    pg.locator('#password').fill('sim2026')
    pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|ie-list|change-password|$)'), timeout=20000)


def report(name, rows, res):
    bad = [r for r in rows if not (r['same'] and r['wantOK']) or len(r['decs']) > 1]
    res.append((name, len(rows), len(bad)))
    print(('✓' if not bad else '✗') + ' %-34s 欄 %-4d 不合 %d' % (name, len(rows), len(bad)))
    for r in bad[:12]:
        why = []
        if not r['same']: why.append('頭%s 身%s' % (r['hd'], r['bd']))
        if not r['wantOK']: why.append('%s欄應 %s' % (r['kind'], {'num': '右', 'txt': '左', 'act': '中'}.get(r['kind'])))
        if len(r['decs']) > 1: why.append('小數位數不一 %s' % r['decs'])
        print('     表%d 欄%d 「%s」 %s' % (r['t'], r['col'], r['head'], '; '.join(why)))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=None)
    ap.add_argument('--shots', default='')
    ap.add_argument('--json', default='')
    a = ap.parse_args()
    from _live_guard import resolve_base      # 回歸不得跑在活的 5140 上:沒給 --base ⇒ 自動起隔離複本
    a.base = resolve_base(a.base)
    res, allbad = [], {}
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
        pg = ctx.new_page()
        login(pg, a.base, 'manager')
        shot = (lambda n: pg.screenshot(path=os.path.join(a.shots, n + '.png'), full_page=False)) if a.shots else (lambda n: None)
        if a.shots: os.makedirs(a.shots, exist_ok=True)

        def meas(name):
            rows = pg.evaluate(MEASURE)
            allbad[name] = report(name, rows, res)
            shot(name)

        # 總表五頁簽
        pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr', timeout=20000); pg.wait_for_timeout(600)
        tabs = pg.locator('[data-tab],.gtab,#tabs button')
        n = tabs.count()
        names = ['人數', 'PPH', '標時', '效率對比', '鞋型資訊']
        for i in range(min(n, 5)):
            tabs.nth(i).click(); pg.wait_for_timeout(400)
            meas('總表_' + names[i])
        # 匯入預覽視窗(只預覽,不寫庫:preview 不寫、不按確認)
        try:
            import openpyxl, tempfile
            wb = openpyxl.Workbook(); ws = wb.active
            ws.append(['Model', 'ART', '季度', '材料類', 'Category', '顏色', '中碼數', '大底碼', '編制人數_CS', '編制人數_Assembly', '編制人數_Stockfitting', 'Labor count'])
            # ★夜間工單 20261012 第三項:預覽用的 Model / ART 從系統裡現有的列讀(不寫死舊測試鞋型);再加一列肯定對不上的
            _pair = pg.evaluate("async()=>{const r=await fetch('/api/ie_summary');const j=await r.json();return (j.rows||[]).slice(0,2).map(x=>[x.model_key||'',x.art||''])}") or []
            _pair = (_pair + [['PREVIEW-M', 'PREVIEW-A']] * 2)[:2]
            ws.append([_pair[0][0], _pair[0][1], '2026Q4', 'Leather', 'Run', 'Black', '7', 'M1', 31.4, 14.25, 7, '59'])
            ws.append([_pair[1][0], _pair[1][1], '2026Q4', 'Mesh', 'Court', 'White', '7.5', 'M2', 12, 8.5, 3.25, '58'])
            ws.append(['NOPE-M9', 'X-1', '2026Q4', 'x', 'x', 'x', '8', 'x', 1, 1, 1, '1'])
            fp = os.path.join(tempfile.gettempdir(), 'align_imp_preview.xlsx'); wb.save(fp)
            pg.goto(a.base + '/ie-list'); pg.wait_for_selector('#grid tbody tr', timeout=20000); pg.wait_for_timeout(500)
            pg.click('#btn-summary-import'); pg.wait_for_selector('#imp-file', timeout=8000)
            pg.set_input_files('#imp-file', fp); pg.click('#imp-go'); pg.wait_for_selector('#imp-out table', timeout=15000); pg.wait_for_timeout(500)
            rows = pg.evaluate(MEASURE)
            rows = [r for r in rows]    # 視窗開著時背後的總表也在,只看視窗內的表
            inw = pg.evaluate("()=>Array.from(document.querySelectorAll('table')).findIndex(t=>t.closest('#imp-out'))")
            rows = [r for r in rows if r['t'] == inw]
            allbad['匯入預覽視窗'] = report('匯入預覽視窗(總表導入表)', rows, res)
            if a.shots: pg.screenshot(path=os.path.join(a.shots, '匯入預覽視窗.png'))
        except Exception as e:
            print('✗ 匯入預覽視窗 沒量到:', repr(e)[:200]); res.append(('匯入預覽視窗', 0, 1))
        # 模型 id
        mids = pg.evaluate("async()=>{const r=await fetch('/api/ie_model_list');const j=await r.json();return (j.models||[]).map(m=>[m.model_id,m.model_key])}")
        print('models', mids[:12])
        ctx2 = br.new_context(viewport={'width': 1600, 'height': 1000})
        pe = ctx2.new_page(); login(pe, a.base, 'editor')
        for mid, nm in mids[:3]:                 # 取系統裡現有的前三個 Model(不寫死舊測試鞋型名)
            nm = nm or ('M%s' % mid)             # Model 編號可能是空的(Model 欄匯空值)
            if True:
                for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                    pe.goto(a.base + '/ie-edit?model_id=%s&eolr=60&segment=%s' % (mid, seg)); pe.wait_for_timeout(3000)
                    rows = pe.evaluate(MEASURE)
                    nmx = '編輯頁_%s_%s' % (nm, seg)
                    allbad[nmx] = report(nmx, rows, res)
                    if a.shots: pe.screenshot(path=os.path.join(a.shots, nmx + '.png'))
        EXPAND = """()=>{let n=0;for(let k=0;k<4;k++){document.querySelectorAll('*').forEach(e=>{
            if(e.children.length<=3 && /^[▶►▸]/.test((e.textContent||'').trim()) && e.offsetParent){e.click();n++}});}return n}"""
        for url, nm, pre in (('/ie/reviews', '審核記錄頁', "document.querySelectorAll('button,a,div,span').forEach(e=>{if((e.textContent||'').trim().startsWith('審核記錄')&&e.children.length<=1)e.click()})"),
                             ('/bianche', '編制表', None), ('/allocation', '勾選表', None), ('/ds04', 'DS-04', EXPAND)):
            pg.goto(a.base + url); pg.wait_for_timeout(2500)
            if pre:
                pg.evaluate("()=>{%s}" % pre if not pre.startswith('()') else pre); pg.wait_for_timeout(1200)
            meas(nm)
        br.close()
    tot = sum(r[2] for r in res)
    print('\n合計 頁面 %d 個,不合欄數 %d' % (len(res), tot))
    if a.json:
        json.dump({k: v for k, v in allbad.items()}, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(1 if tot else 0)


if __name__ == '__main__':
    main()
