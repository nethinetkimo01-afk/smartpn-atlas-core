# -*- coding: utf-8 -*-
"""往來 016 第一項 驗收 C9-a~C9-g + 紅向 RC-1~RC-3(10_SPEC §47-2-A:表頭一律置中、數字置中、文字靠左、操作欄置中)。

★真畫面量 computed style 的 text-align(01_JIM做事邏輯 八 D1),不看原始碼字串;做法沿用 LC 查詢表驗收 8(逐格量、印出不合的格)。
★欄的性質由本支【從畫面內容另判一次】(不讀 atlas_table.js 的 class):
    操作欄 = 八成以上的格只有勾選框 / 按鈕,或表頭是序號 / 狀態 / 是否類;
    數字欄 = 非佔位字的值全是數字(含百分比);整欄都是佔位字(「—」、空白)⇒ 看表頭是不是 2-27 條 2 那份數字欄名單;
    其餘 = 文字欄。格裡有輸入框 ⇒ 量輸入框(畫面上的字在輸入框裡)。
★沙盒:station.db 線上複本 + 另一個埠(備份 / 共享備份指暫存夾;沙盒內自建五角色帳號,同 lc_acceptance.py);5140 本體不動。
用法:python c9_acceptance.py --out <結果.json> [--shots <截圖夾>]
"""
import argparse
import glob
import json
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lc_acceptance as LA          # noqa: E402  Srv / USERS / PW(沙盒起站與自建帳號同一套)

RESULTS = []
LC_TEXT = 4                         # LC 表 A~D 文字欄、E~L 數字欄(欄序照原檔,lc_acceptance.FIELD)


def rec(fid, ok, got, phase='正向'):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return ok


MEASURE = r"""
(arg) => {
  // arg = 選擇器字串,或 {sel, numTab}。numTab = 這一頁簽是 IE 總表的人數 / PPH / 標時 / 效率對比(規格 1-1 頁簽順序前四個;
  //   2-27 條 2:人數、PPH、標時、Eff、E-PPH、Diff 都是數字欄)⇒ 固定區以外、整欄都是佔位字的欄判數字(B-A 第四批補;不讀程式給的 class)
  const sel = (arg && typeof arg === 'object') ? arg.sel : arg;
  const numTab = !!(arg && typeof arg === 'object' && arg.numTab);
  const PH = new Set(['', '—', '-', '–', '無IE資料', '(尚未掛)', 'N/A']);
  const NUM = /^[-+]?[\d,]*\.?\d+%?$/;
  const HEAD_NUM = /(人數|PPH|標時|Eff|E-PPH|Diff|編制|EOLR|訂單量|數量|CT|ST|寬放率|層數|片數|刀數|碼數|連刀|Interlock|Ghép dao|Dao liên|Labor|直工|間工|直間比|上月|本月|合計|小計|工時|時間|时间|速度|夾板|夹板|換梭|换梭|%)/i;   // 2-27 條 2 名單 + 簡體欄名(編輯頁針車段表頭是簡體)
  const HEAD_ACT = /^(#|⊞|No\.?|序號|序|STT|狀態|Status|操作|選|勾選|外移|移出|鎖定|外包鞋面|是否)$/i;
  const ta = el => { const a = getComputedStyle(el).textAlign; return a === 'end' ? 'right' : a === 'start' ? 'left' : a; };
  const vis = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
  const inpOf = td => td.querySelector('input:not([type=checkbox]):not([type=radio]):not([type=hidden]),select');
  const heads = [], cols = [];
  document.querySelectorAll(sel || 'table').forEach((tb, ti) => {
    if (!vis(tb) || tb.hasAttribute('data-no-align')) return;
    const occ = [], byCol = {};
    const tr0 = tb.querySelector('tr.tabrow');
    const nfix = tr0 && tr0.cells.length ? (tr0.cells[0].colSpan || 1) : Infinity;   // 頁簽列第一格跨的欄數 = 固定區欄數
    Array.from(tb.rows).forEach((tr, r) => {
      occ[r] = occ[r] || [];
      let c = 0;
      Array.from(tr.cells).forEach(cell => {
        while (occ[r][c]) c++;
        const cs = cell.colSpan || 1, rs = cell.rowSpan || 1;
        for (let i = 0; i < rs; i++) for (let j = 0; j < cs; j++) (occ[r + i] = occ[r + i] || [])[c + j] = true;
        if (vis(cell)) {
          if (cell.tagName === 'TH') {
            if (!tr.classList.contains('tabrow')) heads.push({t: ti, c, text: cell.textContent.trim().slice(0, 20), ta: ta(cell)});
            if (cs === 1) (byCol[c] = byCol[c] || {h: [], b: []}).h.push(cell);
          } else if (cs === 1) (byCol[c] = byCol[c] || {h: [], b: []}).b.push(cell);
        }
        c += cs;
      });
    });
    Object.keys(byCol).forEach(k => {
      const o = byCol[k];
      if (!o.b.length) return;
      const htxt = o.h.map(h => h.textContent.trim()).join('|');
      let act = 0; const vals = [];
      o.b.forEach(td => { const inp = inpOf(td);
        if (!inp && td.querySelector('input[type=checkbox],input[type=radio],button,.btn')) { act++; return; }
        vals.push((inp ? (inp.value || '') : td.textContent).trim()); });
      const real = vals.filter(v => !PH.has(v));
      let kind;
      if (act >= o.b.length * 0.8 || o.h.some(h => HEAD_ACT.test(h.textContent.trim()))) kind = 'act';
      else if (real.length) kind = real.every(v => NUM.test(v)) ? 'num' : 'txt';
      else kind = (numTab && +k >= nfix) || HEAD_NUM.test(htxt) ? 'num' : 'txt';
      const cells = o.b.map(td => { const inp = inpOf(td); const v = (inp ? (inp.value || '') : td.textContent).trim();
        return {v: v.slice(0, 16), ta: ta(inp || td), ph: PH.has(v), btn: !inp && !!td.querySelector('button,.btn,input[type=checkbox]')}; });
      cols.push({t: ti, c: +k, head: htxt.slice(0, 30), kind, cells});
    });
  });
  return {heads, cols};
}
"""
WANT = {'num': 'center', 'txt': 'left', 'act': 'center'}


def body_bad(cols):
    return [(c['t'], c['c'], c['head'], c['kind'], x['v'], x['ta']) for c in cols for x in c['cells'] if x['ta'] != WANT[c['kind']]]


def bad_cols(bb):
    """不合的格收成「哪一頁 / 哪一表 / 哪一欄」,每欄印一次(逐格數另外算)。"""
    seen = []
    for x in bb:
        k = (x[0], x[1], x[2], x[3], x[4], x[6])
        if k not in seen:
            seen.append(k)
    return seen


def summarize(m):
    """每欄 → (表頭, 欄型, 該欄內容出現過的對齊)—— C9-g 用來比切頁簽前後。"""
    return sorted((c['t'], c['c'], c['head'], c['kind'], tuple(sorted(set(x['ta'] for x in c['cells'])))) for c in m['cols'])


def login(b, srv, role='admin'):
    ctx = b.new_context(viewport={'width': 1600, 'height': 1000})
    pg = ctx.new_page()
    pg.goto(srv.base + '/login')
    pg.evaluate("""async (a)=>{ await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); }""",
                [LA.USERS[role][0], LA.PW])
    return ctx, pg


def measure_all(srv, shots=None, tag='正向'):
    """回 {'list': [每個頁簽的量測], 'list2': 第二輪切頁簽, 'edit': [...], 'lc': {...}}"""
    from playwright.sync_api import sync_playwright
    out = {'list': [], 'list2': [], 'edit': [], 'lc': None}
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx, pg = login(b, srv)
        pg.goto(srv.base + '/ie-list')
        pg.wait_for_selector('#grid tbody tr td.a-n', timeout=30000)
        pg.wait_for_timeout(500)
        tabs = pg.locator('#gtabs button.gtab')
        names = [tabs.nth(i).inner_text().strip() for i in range(tabs.count())]
        for rnd in ('list', 'list2'):
            for i in range(len(names)):
                pg.locator('#gtabs button.gtab').nth(i).click()
                pg.wait_for_timeout(450)
                m = pg.evaluate(MEASURE, {'sel': '#grid', 'numTab': i < 4})      # 頁簽順序固定(規格 1-1):前四個是數字頁簽
                m['tab'] = names[i]
                out[rnd].append(m)
                if shots and rnd == 'list':
                    pg.screenshot(path=os.path.join(shots, '%s_總表_%d.png' % (tag, i)))
        mids = pg.evaluate("async()=>{const r=await fetch('/api/ie_model_list');const j=await r.json();return (j.models||[]).map(m=>m.model_id)}")
        out['n_models'] = len(mids)
        for mid in mids[:2]:
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                pg.goto(srv.base + '/ie-edit?model_id=%s&eolr=60&segment=%s' % (mid, seg))
                pg.wait_for_timeout(3000)
                m = pg.evaluate(MEASURE, None)
                m['page'] = '%s/%s' % (mid, seg)
                out['edit'].append(m)
                if shots:
                    pg.screenshot(path=os.path.join(shots, '%s_編輯頁_%s_%s.png' % (tag, mid, seg)))
        pg.goto(srv.base + '/lc')
        pg.wait_for_function("document.querySelectorAll('#grid-body tr').length>10", timeout=30000)
        out['lc'] = pg.evaluate("""()=>({th:[...document.querySelectorAll('#grid-head th')].map(h=>getComputedStyle(h).textAlign),
            td:[...document.querySelectorAll('#grid-body tr')].slice(0,60).map(r=>[...r.cells].map(td=>[td.textContent.trim().slice(0,12),getComputedStyle(td).textAlign]))})""")
        if shots:
            pg.screenshot(path=os.path.join(shots, '%s_LC.png' % tag))
        ctx.close()
        b.close()
    return out


def judge(out, phase='正向'):
    """把一次量測判成 C9-a~C9-g。回 {id: ok}。"""
    ok = {}
    L, E = out['list'], out['edit']
    hl = [h for m in L for h in m['heads']]
    badh = [(m['tab'], h['text'], h['ta']) for m in L for h in m['heads'] if h['ta'] != 'center']
    ok['C9-a'] = rec('C9-a IE 總表表頭(固定區 + 五個頁簽)', len(L) == 5 and hl and not badh,
                     '頁簽 %d 個、表頭格 %d 格量過,不合 %d 格 %s' % (len(L), len(hl), len(badh), badh[:4]), phase)
    cl = [c for m in L for c in m['cols']]
    bb = [(m['tab'],) + x for m in L for x in body_bad(m['cols'])]
    nn = sum(len(c['cells']) for c in cl if c['kind'] == 'num')
    nt = sum(len(c['cells']) for c in cl if c['kind'] == 'txt')
    ok['C9-b'] = rec('C9-b IE 總表內容(數字欄 center、文字欄 left)', nn > 0 and nt > 0 and not bb,
                     '數字格 %d、文字格 %d、操作格 %d 量過,不合 %d 格 %s' % (nn, nt, sum(len(c['cells']) for c in cl if c['kind'] == 'act'), len(bb), bad_cols(bb)[:8]), phase)
    eff = [x for m in L for c in m['cols'] if 'Eff CSA' in c['head'] for x in c['cells'] if x['v'] == '—']
    effbad = [x for x in eff if x['ta'] != 'center']
    ok['C9-c'] = rec('C9-c 空值不例外(Eff CSA「—」仍 center)', len(eff) > 0 and not effbad,
                     'Eff CSA 顯示「—」的格 %d 格(前提 > 0),不是 center 的 %d 格 %s' % (len(eff), len(effbad), effbad[:3]), phase)
    lc = out['lc']
    lth_bad = [(i, a) for i, a in enumerate(lc['th']) if a != 'center']
    ltd_bad = [(r, i, v, a) for r, row in enumerate(lc['td']) for i, (v, a) in enumerate(row) if a != ('left' if i < LC_TEXT else 'center')]
    ok['C9-d'] = rec('C9-d LC 成本表(表頭 12 center;內容 4 文字 left、8 數字 center)',
                     len(lc['th']) == 12 and not lth_bad and len(lc['td']) >= 10 and all(len(r) == 12 for r in lc['td']) and not ltd_bad,
                     '表頭 %d 欄 %s 不合 %s;內容 %d 列 × 12 = %d 格,不合 %d 格 %s' % (len(lc['th']), sorted(set(lc['th'])), lth_bad, len(lc['td']),
                                                                     sum(len(r) for r in lc['td']), len(ltd_bad), ltd_bad[:4]), phase)
    eh = [h for m in E for h in m['heads']]
    ehb = [(m['page'], h['text'], h['ta']) for m in E for h in m['heads'] if h['ta'] != 'center']
    ec = [c for m in E for c in m['cols']]
    ebb = [(m['page'],) + x for m in E for x in body_bad(m['cols'])]
    en = sum(len(c['cells']) for c in ec if c['kind'] == 'num')
    et = sum(len(c['cells']) for c in ec if c['kind'] == 'txt')
    ok['C9-e'] = rec('C9-e IE 編輯頁(同 a、b)', len(E) >= 4 and eh and en > 0 and et > 0 and not ehb and not ebb,
                     '%d 頁(Model × 工段)、表頭格 %d 不合 %d %s;數字格 %d、文字格 %d,不合 %d 格 %s' % (len(E), len(eh), len(ehb), ehb[:3], en, et, len(ebb), bad_cols(ebb)[:8]), phase)
    btn = [x for m in L + E for c in m['cols'] if c['kind'] == 'act' for x in c['cells'] if x['btn']]
    bbad = [x for x in btn if x['ta'] != 'center']
    ok['C9-f'] = rec('C9-f 操作欄(按鈕欄仍 center)', len(btn) > 0 and not bbad,
                     '有按鈕 / 勾選框的操作格 %d 格(前提 > 0),不是 center 的 %d 格' % (len(btn), len(bbad)), phase)
    s1 = [summarize(m) for m in L]
    s2 = [summarize(m) for m in out['list2']]
    fixed = {}
    for m in L:                    # 固定區的欄在每個頁簽都在:同一欄在五個頁簽對齊相同
        for c in m['cols']:
            fixed.setdefault((c['c'], c['head']), set()).add(tuple(sorted(set(x['ta'] for x in c['cells']))))
    drift = [k for k, v in fixed.items() if len(v) > 1]
    ok['C9-g'] = rec('C9-g 切頁簽不變', len(s1) == 5 and s1 == s2 and not drift,
                     '五個頁簽各點兩輪,兩輪逐欄相同:%s;同一欄在不同頁簽對齊不同 %d 欄 %s' % (s1 == s2, len(drift), drift[:3]), phase)
    return ok


def code_copy(tmp, name, edits):
    root = os.path.join(tmp, 'code_' + name)
    shutil.copytree(os.path.join(HERE, 'flask_backend'), os.path.join(root, 'flask_backend'),
                    ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backup_target.json'))
    os.makedirs(os.path.join(root, 'flask_backend', 'data'))
    for f in glob.glob(os.path.join(HERE, '*')):
        if os.path.isfile(f) and f.lower().endswith(('.html', '.js', '.css', '.png', '.svg', '.ico', '.json')):
            shutil.copyfile(f, os.path.join(root, os.path.basename(f)))
    for rel, old, new in edits:
        p = os.path.join(root, rel)
        s = open(p, encoding='utf-8').read()
        assert s.count(old) == 1, (name, rel, old[:60])
        s = s.replace(old, new)
        open(p, 'w', encoding='utf-8').write(s)
    return root


RED = [
    ('RC-1', '把數字欄改回 right', ['C9-b', 'C9-d'], [
        ('atlas_table.js', "'.a-n{text-align:center !important;", "'.a-n{text-align:right !important;"),
        ('atlas_table.js', "'.a-n input:not([type=checkbox]):not([type=radio]):not([type=hidden]){text-align:center !important;",
         "'.a-n input:not([type=checkbox]):not([type=radio]):not([type=hidden]){text-align:right !important;"),
        ('lc_query.html', '  .lc-n{text-align:center;', '  .lc-n{text-align:right;'),
    ]),
    ('RC-2', '把表頭改成跟內容同對齊', ['C9-a'], [
        ('atlas_table.js', "    'table:not([data-no-align]) th{text-align:center !important}',\n", ''),
        ('lc_query.html', '  #grid th{text-align:center}\n', ''),
    ]),
    ('RC-3', '把「—」的格改判成文字欄', ['C9-c'], [
        ('atlas_table.js', '      o.body.forEach(function (td) { setCls(td, kind); });',
         "      o.body.forEach(function (td) { setCls(td, PH[cellText(td)] ? 't' : kind); });"),
    ]),
    # B-A 第四批(2026-10-24)補:整欄都是「—」的數字欄靠「表頭宣告」與「名單」判,拿掉就要紅
    ('RC-4', '拿掉 IE 總表人數 / PPH / 標時 / 效率對比表頭的 data-kind 宣告', ['C9-b'], [
        ('ie_list.html', "+(g!=='info'?' data-kind=\"n\"':'')", ''),
    ]),
    ('RC-5', 'atlas_table.js 名單拿掉「連刀」', ['C9-e'], [
        ('atlas_table.js', '碼數|連刀|Interlock|Ghép dao|Dao liên|', '碼數|'),
    ]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--shots')
    a = ap.parse_args()
    if a.shots:
        os.makedirs(a.shots, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix='c9_acc_')
    reds = []
    srv = LA.Srv(HERE, 5876, tmp)
    try:
        out = measure_all(srv, a.shots, '正向')
    finally:
        srv.stop()
    rec('前提:沙盒裡有 Model 可開編輯頁', out['n_models'] >= 2, '%d 個 Model' % out['n_models'])
    base = judge(out)
    for key, what, want, edits in RED:
        root = code_copy(tmp, key, edits)
        srv = LA.Srv(root, 5877, tmp)
        try:
            ro = measure_all(srv, None, key)
        finally:
            srv.stop()
        n0 = len(RESULTS)
        r = judge(ro, '紅向 %s:%s' % (key, what))
        flipped = [k for k in want if not r[k]]
        reds.append({'key': key, 'what': what, 'want_red': want, 'flipped': flipped, 'ok': flipped == want, 'checks': RESULTS[n0:]})
        rec('%s 翻紅(%s)' % (key, what), flipped == want, '應翻紅 %s;實際翻紅 %s;其他也紅的 %s' % (want, flipped, [k for k, v in r.items() if not v and k not in want]), '紅向')
    shutil.rmtree(tmp, ignore_errors=True)
    pos = [x for x in RESULTS if x['phase'] in ('正向', '紅向')]
    res = {'pass': sum(x['ok'] for x in pos), 'total': len(pos), 'positive': base, 'reds': reds, 'results': RESULTS}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('正向 + 紅向判定 %d / %d 過' % (res['pass'], res['total']))
    return 0 if res['pass'] == res['total'] else 1


if __name__ == '__main__':
    sys.exit(main())
