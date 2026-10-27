# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 11 批(第 151~165 條 / 共 225)量表。

15 條 = 修正單 20261009_更新流程驗收與逾時 §四 §五 / 舊系統封存與關閉入口 (1) §一~§五 /
        舊系統遷移範圍與帳號 §六 / 表格對齊基準 §零 §一 §二 §四 / 頁簽位置 §二 / 驗收要在上線版上做 §一 §二。
沙盒樹沿用第 9 批那一棵(tree_4e71533;產品碼 4e71533 → HEAD 0 檔變,pure 段現量)。
庫 = 5140 真庫的線上複本(sqlite backup,唯讀開)。
借既有量表原樣重跑(只改落檔夾,判準行不動):
  「查 · 已實作退回」第 21 批 `acc_032_recheck_b21_probe.py` base 段 → 158(同一份驗收節 (a)~(n),301 那一組)
  「查 · 已實作退回」第 20 批 base 段 300 (j) 那幾行 → 153~157 (j)(原樣抄進 pure 段)
  第 20 批 JS_CORNER → 152 第 4 步、164 / 165 (c)
分段(每段一份落檔 `b11_<段>.json`,在 D:\\smartpn-station\\沙盒\\p225\\b11\\):
  pure   不開站:5140 指紋;產品碼 4e71533 → HEAD;151 引第 10 批 upd 段;153~157 (j);164 / 165 (a);
         158 = 第 21 批 base 段原樣重跑(另存 b11_from_b21_base.json)
  ui     (類 4,經 heavy.py)沙盒站真瀏覽器 manager:159~162 (a)(b)(c)(d)(/ie-list、/ie-edit);
         163 (a)~(f)(/ie-list 頁簽);152 第 4 步 + 164 / 165 (c)(JS_CORNER 5 頁)
不截圖;落檔只記數字、布林、欄名(表頭字)。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/pending_225_b11_probe.py <pure|ui>
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b11')
STATE = os.path.join(MYBOX, 'state.json')
B09_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b09', 'state.json')
os.makedirs(MYBOX, exist_ok=True)
if not os.path.exists(STATE):
    io.open(STATE, 'w', encoding='utf-8').write(io.open(B09_STATE, encoding='utf-8').read())
import acc_032_recheck_b13_probe as P13     # noqa: E402
P13.BOX = MYBOX
P13.STATE = STATE
import acc_032_recheck_b18_probe as P18     # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
OUT5 = os.path.join(DC, '5_產出')
PACKS = os.path.join(OUT5, '更新包')
B10_JSONL = os.path.join(OUT5, '031_往來', '查狀態待查', '第10批_結果.jsonl')
q, one, Client, Srv = P13.q, P13.one, P13.Client, P13.Srv
fp5140 = P18.fp5140
P13.USERS.update({'manager': ('manager', 'B11經理', 'manager')})


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def git(*a, cwd=ROOT):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


# ══ pure ══════════════════════════════════════════════════════════════════
def acc_tables():
    """第 10 批 136 (a) 同一個母體:`5_產出\\更新包` 走到第 3 層、檔名含「驗收」(包內 program 不看)。"""
    out = []
    for dp, dns, fns in os.walk(PACKS):
        depth = os.path.relpath(dp, PACKS).count(os.sep) + (0 if dp == PACKS else 1)
        dns[:] = [d for d in dns if d.lower() != 'program' and depth < 3]
        for f in fns:
            if '驗收' in f and f.lower().endswith(('.md', '.html', '.txt', '.csv')):
                out.append(os.path.join(dp, f))
    return sorted(out)


def seg_pure():
    P13.seg_banner(1, 2, 'pure')
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', '4e71533', 'HEAD', '--', '.', ':!tools')
    out['產品碼 4e71533(第 9、10 批沙盒樹)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
    rc, st0 = git('status', '--porcelain', '--', '.', ':!tools')
    out['本工作樹產品碼未提交改動'] = [x for x in st0.splitlines() if not x.startswith('??')]
    # ── 151:驗收節與第 10 批 149 / 150 同一份 (a)~(g) ⇒ 引第 10 批 149 那一筆(同一棵沙盒樹量的)──
    b10 = [json.loads(l) for l in io.open(B10_JSONL, encoding='utf-8') if l.strip()]
    r149 = next((r for r in b10 if r.get('n') == 149), None)
    out['151 引第 10 批 149'] = r149
    # ── 153~157 (j):第 20 批 base 段 300 (j) 那幾行原樣 ──
    cl = [os.path.join(DC, '3_過程', '08_CHANGE_LOG.md')] + [os.path.join(DC, '3_過程', '封存', f) for f in os.listdir(os.path.join(DC, '3_過程', '封存')) if f.startswith('08_CHANGE_LOG')]
    hit = []
    for p in cl:
        for i, l in enumerate(rd(p).splitlines()):
            if l.startswith('## ') and ('舊系統' in l or '封存' in l and '129' in l):
                hit.append([os.path.basename(p), i + 1, l[:120]])
    out['153~157 (j) CHANGE_LOG 份數'] = len(cl)
    out['153~157 (j) CHANGE_LOG 標題列含 舊系統 / 129 封存'] = hit
    out['153~157 (j) 08_CHANGE_LOG 含「白名單」且含「新埠 / 5001」的行'] = sum(1 for l in rd(cl[0]).splitlines() if '白名單' in l and ('新埠' in l or '5001' in l))
    # ── 164 / 165 (a):每一批的驗收表上寫明 5140 第幾批 / 129 第幾批 / 差哪幾批 / 這一批 129 會不會有 ──
    T = []
    for p in acc_tables():
        t = rd(p)
        T.append({'檔': os.path.relpath(p, OUT5),
                  '5140 第N批': bool(re.search(r'5140\s*(?:上)?\s*(?:是)?\s*第\s*\d+\s*批', t)),
                  '129 第N批': bool(re.search(r'129\s*(?:上)?\s*(?:是)?\s*第\s*\d+\s*批', t)),
                  '差哪幾批': ('差' in t and '批' in t and bool(re.search(r'差\s*(?:哪|第|\d)', t))),
                  '129 會不會有': bool(re.search(r'129\s*會不會有|129\s*(?:會有|不會有)', t))})
    out['164 / 165 (a) 驗收表'] = T
    out['164 / 165 (a) 驗收表數'] = len(T)
    out['164 / 165 (a) 四項都寫的份數'] = sum(1 for x in T if x['5140 第N批'] and x['129 第N批'] and x['差哪幾批'] and x['129 會不會有'])
    for k in ('5140 第N批', '129 第N批', '差哪幾批', '129 會不會有'):
        out['164 / 165 (a) 含「%s」的份數' % k] = sum(1 for x in T if x[k])
    # ── 158:第 21 批 base 段原樣重跑(落檔改名 b11_from_b21_base.json)──
    import acc_032_recheck_b21_probe as B21
    B21.BOX = MYBOX
    B21.save = lambda name, obj: save(name.replace('b21_', 'b11_from_b21_'), obj)
    rc21 = B21.seg_base()
    P13.BOX = MYBOX
    P13.STATE = STATE
    out['158 第 21 批 base 段 rc'] = rc21
    out['5140 收尾'] = fp5140()
    save('b11_pure.json', out)
    return 0


# ══ ui(類 4)════════════════════════════════════════════════════════════════
# 159~162 (a)(b)(c)(d):表頭與其底下的值同向。欄 = 表頭那一格;底下的值 = tbody 裡左緣與表頭左緣差 ≤ 2px 的格(rowspan 也對得上)。
# 欄性質:表頭宣告 data-kind="n",或該欄非空值全是數字 / —(至少一個數字)⇒ 數字欄;該欄有任何一格含字母或中文 ⇒ 文字欄。
JS_ALIGN = r"""(sel)=>{
  const tbs=[...document.querySelectorAll(sel)].filter(t=>t.getBoundingClientRect().width>0);
  if(!tbs.length) return {有表:false};
  const tb=tbs.sort((a,b)=>b.querySelectorAll('tbody tr').length-a.querySelectorAll('tbody tr').length)[0];
  const A=s=>s==='start'?'left':(s==='end'?'right':s);
  const hr=[...tb.querySelectorAll('thead tr')].filter(r=>!r.classList.contains('tabrow')).pop();
  if(!hr) return {有表:true, 有表頭:false};
  const ths=[...hr.querySelectorAll('th')].filter(th=>th.getBoundingClientRect().width>0);
  const rows=[...tb.querySelectorAll('tbody tr')].slice(0,40);
  const tds=[]; rows.forEach(r=>[...r.children].forEach(td=>{const rc=td.getBoundingClientRect(); if(rc.width>0) tds.push([td,rc]);}));
  const NUM=/^[-+]?[\d,]+(\.\d+)?%?$/, DASH=/^[—\-–]$/;
  const cols=ths.map(th=>{
    const r=th.getBoundingClientRect(); const mine=tds.filter(([td,rc])=>Math.abs(rc.left-r.left)<=2&&Math.abs(rc.right-r.right)<=2).map(x=>x[0]);
    const vals=mine.map(td=>(td.innerText||'').trim());
    const hasCtrl=mine.some(td=>td.querySelector('input[type=checkbox],button'));
    const nNum=vals.filter(v=>NUM.test(v)).length, nDash=vals.filter(v=>DASH.test(v)).length;
    const nTxt=vals.filter(v=>v&&!NUM.test(v)&&!DASH.test(v)&&/[A-Za-z\u4e00-\u9fff]/.test(v)).length;
    const kind=hasCtrl?'操作':(th.getAttribute('data-kind')==='n'||(nNum>0&&nTxt===0)?'數字':(nTxt>0?'文字':'空'));
    const tdAl=[...new Set(mine.map(td=>A(getComputedStyle(td).textAlign)))];
    const dashAl=[...new Set(mine.filter(td=>DASH.test((td.innerText||'').trim())).map(td=>A(getComputedStyle(td).textAlign)))];
    const tab=[...new Set(mine.filter(td=>NUM.test((td.innerText||'').trim())).map(td=>getComputedStyle(td).fontVariantNumeric))];
    return {表頭:(th.innerText||'').trim().slice(0,24), 性質:kind, 表頭對齊:A(getComputedStyle(th).textAlign), 值對齊:tdAl, 格數:mine.length,
            數字格:nNum, '—格':nDash, '—格對齊':dashAl, '數字格 font-variant-numeric':tab};
  });
  const bad=(c,w)=>c.表頭對齊!==w||c.值對齊.some(a=>a!==w);
  const T=cols.filter(c=>c.性質==='文字'), N=cols.filter(c=>c.性質==='數字'), O=cols.filter(c=>c.性質==='操作');
  return {有表:true, 有表頭:true, 欄數:cols.length, 列數:rows.length, 欄:cols,
          '(a) 文字欄數':T.length, '(a) 文字欄頭身不是都靠左':T.filter(c=>bad(c,'left')).length,
          '(a) 數字欄數':N.length, '(a) 數字欄頭身不是都靠右':N.filter(c=>bad(c,'right')).length,
          '(a) 數字欄表頭對齊分布':N.reduce((m,c)=>(m[c.表頭對齊]=(m[c.表頭對齊]||0)+1,m),{}),
          '(a) 數字欄值對齊分布':N.reduce((m,c)=>(c.值對齊.forEach(a=>m[a]=(m[a]||0)+1),m),{}),
          '(b) 數字欄有數字格、不是 tabular-nums':N.filter(c=>c['數字格 font-variant-numeric'].length&&c['數字格 font-variant-numeric'].some(v=>!v.includes('tabular-nums'))).length,
          '(c) 有「—」的數字欄':N.filter(c=>c['—格']>0).length, '(c) 「—」不是靠右的數字欄':N.filter(c=>c['—格']>0&&c['—格對齊'].some(a=>a!=='right')).length,
          '(d) 操作欄數':O.length, '(d) 操作欄頭身不是都置中':O.filter(c=>bad(c,'center')).length}; }"""

# 163 頁簽位置 (a)~(f)
JS_TABS = r"""()=>{
  const gt=document.getElementById('gtabs'); if(!gt) return {有頁簽列:false};
  const btn=[...gt.querySelectorAll('button.gtab')];
  const fv=document.querySelector('#grid thead tr.hdr th[data-gcol]');
  const fix=document.querySelector('#grid thead tr.tabrow th.tabfix');
  const hdr0=document.querySelector('#grid thead tr.hdr th');
  const on=btn.find(b=>b.classList.contains('on'));
  const lines=b=>{const rg=document.createRange(); rg.selectNodeContents(b); return new Set([...rg.getClientRects()].filter(r=>r.width>0).map(r=>Math.round(r.top))).size;};
  const g=gt.getBoundingClientRect(), f=fv?fv.getBoundingClientRect():null, o=on?on.getBoundingClientRect():null;
  const fvth=fv?fv.getBoundingClientRect():null;
  return {有頁簽列:true, 頁簽數:btn.length, 頁簽字:btn.map(b=>b.textContent.trim()),
          '頁簽列左緣':Math.round(g.left*10)/10, '第一個變動欄左緣':f?Math.round(f.left*10)/10:null,
          '固定區上方那一格的字':fix?(fix.innerText||'').trim():null, '固定區上方那一格子節點數':fix?fix.children.length:null,
          '每個頁簽的行數':btn.map(lines),
          '選中頁簽底色':on?getComputedStyle(on).backgroundColor:null, '表頭底色':hdr0?getComputedStyle(hdr0).backgroundColor:null,
          '沒選中頁簽底色':btn.filter(b=>b!==on).map(b=>getComputedStyle(b).backgroundColor),
          '選中頁簽字色':on?getComputedStyle(on).color:null, '沒選中頁簽字色':btn.filter(b=>b!==on).map(b=>getComputedStyle(b).color),
          '選中頁簽下緣 − 表頭上緣':(o&&fvth)?Math.round((fvth.top-o.bottom)*10)/10:null}; }"""

JS_VIS = r"""()=>{
  const gt=document.getElementById('gtabs'); const r=gt.getBoundingClientRect(); const wr=document.querySelector('.wrap'); const w=wr.getBoundingClientRect();
  const cx=r.left+Math.min(20,r.width/2), cy=r.top+r.height/2; const el=document.elementFromPoint(cx,cy);
  return {頁簽列top:Math.round(r.top), 頁簽列left:Math.round(r.left*10)/10, 容器top:Math.round(w.top), 容器bottom:Math.round(w.bottom),
          在容器可見範圍內:r.top>=w.top-1&&r.bottom<=w.bottom+1, 該點最上層是頁簽:!!(el&&gt.contains(el)),
          scrollTop:wr.scrollTop, scrollLeft:wr.scrollLeft}; }"""

JS_ROWS = r"""()=>[...document.querySelectorAll('#grid tbody tr.mrow')].slice(0,60).map(r=>{const c=r.querySelector('td.mk')||r.querySelector('td'); return (c&&c.innerText||'').trim().slice(0,30)+'|'+(r.getAttribute('data-model-id')||r.getAttribute('data-mid')||'');})"""


def seg_ui():
    P13.seg_banner(2, 2, 'ui')
    stt = json.load(io.open(STATE, encoding='utf-8'))
    out = {'5140 開場': fp5140(), '沙盒樹': stt['root']}
    import acc_032_recheck_b20_probe as B20
    srv = Srv(stt['root'], 6111, 'b11ui')
    try:
        db = srv.db
        mgr = Client(srv, 'manager')
        mid = one(db, 'SELECT MIN(model_id) FROM model_ie_process')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.set_viewport_size({'width': 1600, 'height': 900})
            # ── 159~162:/ie-list(五個頁簽各量一次)+ /ie-edit 四段 ──
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=60000)
            pg.wait_for_timeout(2500)
            AL = {}
            tabs = pg.evaluate("()=>[...document.querySelectorAll('#gtabs button.gtab')].map(b=>b.getAttribute('data-gtab'))")
            for t in tabs:
                pg.click('#gtabs button.gtab[data-gtab="%s"]' % t)
                pg.wait_for_timeout(1200)
                AL['/ie-list 頁簽 ' + t] = pg.evaluate(JS_ALIGN, '#grid')
            for seg in ('cutting', 'stitching', 'assembly', 'stf'):
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (mid, seg), wait_until='domcontentloaded')
                try:
                    pg.wait_for_load_state('networkidle', timeout=20000)
                except Exception:
                    pass
                pg.wait_for_timeout(3000)
                AL['/ie-edit ' + seg] = pg.evaluate(JS_ALIGN, 'table')
            out['159~162 對齊'] = AL
            # ── 163 頁簽位置 ──
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=60000)
            pg.wait_for_timeout(2500)
            S = {'(a)(d)(e) 開頁': pg.evaluate(JS_TABS), '開頁可見': pg.evaluate(JS_VIS)}
            nrow = pg.evaluate("()=>document.querySelectorAll('#grid tbody tr.mrow').length")
            S['列數'] = nrow
            if nrow >= 100:
                pg.evaluate("()=>document.querySelectorAll('#grid tbody tr.mrow')[99].scrollIntoView({block:'center'})")
            else:
                pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollTop=w.scrollHeight;}")
            pg.wait_for_timeout(800)
            S['(b) 捲到第 100 列(不足 100 列則捲到底)'] = pg.evaluate(JS_VIS)
            pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollTop=0; w.scrollLeft=0;}")
            pg.wait_for_timeout(500)
            v0 = pg.evaluate(JS_VIS)
            pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollLeft=400;}")
            pg.wait_for_timeout(800)
            v1 = pg.evaluate(JS_VIS)
            S['(c) 往右捲前 / 後'] = [v0, v1]
            S['(c) 容器真的捲了'] = v1['scrollLeft'] > 0
            pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollLeft=0;}")
            r0 = pg.evaluate(JS_ROWS)
            F = {}
            for t in tabs:
                pg.click('#gtabs button.gtab[data-gtab="%s"]' % t)
                pg.wait_for_timeout(1200)
                F[t] = pg.evaluate(JS_ROWS) == r0
            S['(f) 切每個頁簽後列順序與開頁相同'] = F
            S['(f) 比的列數'] = len(r0)
            out['163'] = S
            # ── 152 第 4 步、164 / 165 (c):右上角批次與版本(第 20 批 JS_CORNER,manager 5 頁)──
            D = {}
            for path in ('/ie-list', '/bianche', '/ie/reviews', '/admin/users', '/ie-edit?model_id=%d&eolr=120&segment=stitching' % mid):
                pg.goto(srv.base + path, wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
                D[path.split('?')[0]] = pg.evaluate(B20.JS_CORNER)
            out['152 / 164 (c) 右上角'] = D
            st, hj = mgr.call('GET', '/api/health')
            out['164 (c) 沙盒 /api/health'] = {'status': st, '鍵': sorted(hj.keys()) if isinstance(hj, dict) else None,
                                              'batch': hj.get('batch') if isinstance(hj, dict) else None,
                                              'release_version': hj.get('release_version') if isinstance(hj, dict) else None,
                                              'version': hj.get('version') if isinstance(hj, dict) else None}
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b11_ui.json', out)
    return 0


def seg_ui2():
    """163 (c) 補量:ui 段 1600 寬時容器沒有橫向可捲(scrollLeft 設 400 後仍 0),(c) 沒量到 ⇒ 窄視窗 1000 / 900 再量一次。"""
    P13.seg_banner(3, 3, 'ui2')
    stt = json.load(io.open(STATE, encoding='utf-8'))
    out = {'5140 開場': fp5140(), '沙盒樹': stt['root']}
    srv = Srv(stt['root'], 6112, 'b11ui2')
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'manager')
            for w in (1000, 900):
                pg.set_viewport_size({'width': w, 'height': 900})
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=60000)
                pg.wait_for_timeout(2500)
                S = {'容器 scrollWidth / clientWidth': pg.evaluate("()=>{const w=document.querySelector('.wrap'); return [w.scrollWidth, w.clientWidth];}"),
                     '開頁': pg.evaluate(JS_TABS)}
                v0 = pg.evaluate(JS_VIS)
                pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollLeft=400;}")
                pg.wait_for_timeout(800)
                v1 = pg.evaluate(JS_VIS)
                pg.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollLeft=w.scrollWidth;}")
                pg.wait_for_timeout(800)
                v2 = pg.evaluate(JS_VIS)
                S['(c) 捲前 / 捲 400 / 捲到最右'] = [v0, v1, v2]
                S['(c) 容器真的捲了'] = v1['scrollLeft'] > 0
                S['(c) 頁簽列左緣三次都相同'] = v0['頁簽列left'] == v1['頁簽列left'] == v2['頁簽列left']
                out['寬 %d' % w] = S
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b11_ui2.json', out)
    return 0


if __name__ == '__main__':
    seg = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'pure': seg_pure, 'ui': seg_ui, 'ui2': seg_ui2}[seg]())
