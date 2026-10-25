# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 16 批(第 226~240 條)量測工具。沿用第 13 批那支的沙盒站 / 重灌母體。

本批:10_SPEC 45-4 / 46-1 / 47-8 / 47-9 / 47-10 / 47-11 / 47-12 / 47-13 / 47-14 / 47-15 / 49-1 / 49-2 / 49-3 / 49-6 / 49-9。
分段(類 4,真瀏覽器):
  c11  `_c1112_verify.py` / `_c1112_judge.py` / `_c1113_red.py` / `_c1117_red.py` 複本在沙盒原樣跑
       (只改指沙盒的常數與落檔位置;judge 那支的 47-2 八條行號改成照字找,判準行一個字不動)
  ui   47-11 ~ 47-15、49-1 ~ 49-9 的真畫面量測(沙盒站 + 重灌樣本 model 98)
  mgrb 46-1 ③:`_c991_step12_mgr_b.py` 複本把樣本指回已經有檔的資料夾,看開場斷言叫不叫(不開瀏覽器、不碰 5140)
落檔 `b16_<段>.json`。不截圖;只量重灌樣本(不量真資料)。
"""
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B16唯讀', 'read_only')
SRC_TOOLS = os.path.join(DC, '3_過程', '工具')
C11 = os.path.join(BOX, 'b16_c11')
SEGS = ['cutting', 'stitching', 'assembly', 'stf']


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]


def dbstamp(p):
    st = os.stat(p)
    return {'bytes': st.st_size, 'mtime': st.st_mtime, 'sha16': fsha(p)}


def patch(src, dst, pairs):
    s = io.open(src, encoding='utf-8', newline='').read()
    for a, b in pairs:
        n = s.count(a)
        assert n == 1, (os.path.basename(src), a[:60], n)
        s = s.replace(a, b)
    io.open(dst, 'w', encoding='utf-8', newline='').write(s)


# ══ 段 c11 ════════════════════════════════════════════════════════════════════
def mk_c11():
    if os.path.isdir(C11):
        shutil.rmtree(C11)
    os.makedirs(C11)
    V = [('BASE = "http://127.0.0.1:5140"', 'BASE = os.environ["B16_BASE"]'),
         ('PW = "〔密碼不記錄 · 往來041〕"', 'PW = os.environ["B16_PW"]'),
         ('MODEL_ID = 4', 'MODEL_ID = int(os.environ["B16_MID"])')]
    for nm, shot, out in (('_c1112_verify.py', 'shots_20260919_C1112', '_c1112_verify_out.json'),
                          ('_c1113_verify.py', None, None), ('_c1117_verify.py', None, None)):
        s = io.open(os.path.join(SRC_TOOLS, nm), encoding='utf-8').read()
        pairs = list(V)
        so = re.search(r'^SHOT = .*$', s, re.M).group(0)
        oo = re.search(r'^OUT = .*$', s, re.M).group(0)
        pairs += [(so, 'SHOT = os.path.join(os.environ["B16_C11"], "shots_%s")' % nm[:6]),
                  (oo, 'OUT = os.path.join(os.environ["B16_C11"], "%s_out.json")' % nm[:-3])]
        patch(os.path.join(SRC_TOOLS, nm), os.path.join(C11, nm), pairs)
    src = io.open(os.path.join(SRC_TOOLS, '_c1112_judge.py'), encoding='utf-8').read()
    old_map = re.search(r'\[\(1, 15462\), \(2, 15463\), \(3, 15464\), \(4, 15465\),\s*\(5, 15466\), \(6, 15467\), \(7, 15468\), \(8, 15469\)\]', src).group(0)
    patch(os.path.join(SRC_TOOLS, '_c1112_judge.py'), os.path.join(C11, '_c1112_judge.py'), [
        ('SRC = "DC/1_規格/M1_IE/10_SPEC.md"', 'SRC = r"%s"' % os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')),
        ('IN = "DC/3_過程/工具/_c1112_verify_out.json"', 'IN = os.path.join(os.environ["B16_C11"], "_c1112_verify_out.json")'),
        ('OUT = "DC/3_過程/工具/_c1112_judge_out.json"', 'OUT = os.path.join(os.environ["B16_C11"], "_c1112_judge_out.json")'),
        ('import io, sys, json, codecs', 'import io, os, sys, json, codecs'),
        (old_map, '[(_k, _B16_L1 + _k - 1) for _k in range(1, 9)]'),
        ('src = io.open(SRC, encoding="utf-8", newline="").read().split("\\n")',
         'src = io.open(SRC, encoding="utf-8", newline="").read().split("\\n")\n'
         '_B16_L1 = next(_i for _i, _l in enumerate(src, 1) if _l.startswith("1. 表頭:黑底白字"))   # b16:行號照字找(原 15462)')])
    patch(os.path.join(SRC_TOOLS, '_c1113_red.py'), os.path.join(C11, '_c1113_red.py'), [
        ('RED = "DC/9_待刪/20260919_C1113_RED"', 'RED = os.path.join(os.environ["B16_C11"], "red1113")'),
        ('sys.path.insert(0, os.path.abspath("DC/3_過程/工具"))', 'sys.path.insert(0, os.environ["B16_C11"])'),
        ("C1112 = json.load(io.open('DC/3_過程/工具/_c1112_judge_out.json', encoding='utf-8'))",
         "C1112 = json.load(io.open(r'%s', encoding='utf-8'))" % os.path.join(SRC_TOOLS, '_c1112_judge_out.json')),
        ("io.open('DC/3_過程/工具/c1113_red_實得.json', 'w', encoding='utf-8', newline='')",
         "io.open(os.path.join(os.environ['B16_C11'], 'c1113_red_實得_copy.json'), 'w', encoding='utf-8', newline='')")])
    patch(os.path.join(SRC_TOOLS, '_c1117_red.py'), os.path.join(C11, '_c1117_red.py'), [
        ('RED = "DC/9_待刪/20260920_C1117_RED"', 'RED = os.path.join(os.environ["B16_C11"], "red1117")'),
        ('sys.path.insert(0, os.path.abspath("DC/3_過程/工具"))', 'sys.path.insert(0, os.environ["B16_C11"])'),
        ('BEF = json.load(io.open("DC/3_過程/工具/_c1117_judge_BEFORE.json", encoding="utf-8"))',
         'BEF = json.load(io.open(r"%s", encoding="utf-8"))' % os.path.join(SRC_TOOLS, '_c1117_judge_BEFORE.json'))])


def seg_c11():
    P13.seg_banner(1, 1, 'c11')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    mk_c11()
    srv = Srv(stt['root'], 5991, 'b16c11', src=stt['seed_db'])
    try:
        nm = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(srv.db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % nm[0], {'user_id': ed})[0]
        out['庫 開場'] = dbstamp(srv.db)
        env = dict(os.environ, B16_BASE=srv.base, B16_PW=P13.PW, B16_MID=str(nm[0]), B16_C11=C11,
                   PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
        runs = {}
        for nmx, args in (('_c1112_verify.py', []), ('_c1112_judge.py', []), ('_c1113_red.py', []), ('_c1117_red.py', [])):
            t0 = time.time()
            r = subprocess.run([sys.executable, nmx] + args, cwd=C11, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=3000)
            runs[nmx] = {'rc': r.returncode, 'sec': round(time.time() - t0, 1), 'tail': (r.stdout + r.stderr)[-2500:]}
            print(nmx, r.returncode, flush=True)
        out['跑'] = runs
        for k, p in (('verify', '_c1112_verify_out.json'), ('judge', '_c1112_judge_out.json'),
                     ('red1113', os.path.join('red1113', 'c1113_red_實得.json')), ('red1117', os.path.join('red1117', '_c1117_red.json'))):
            fp = os.path.join(C11, p)
            out[k] = json.load(io.open(fp, encoding='utf-8')) if os.path.exists(fp) else None
        out['庫 收尾'] = dbstamp(srv.db)
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b16_c11.json', out)
    return 0


# ══ 段 ui ═════════════════════════════════════════════════════════════════════
def goto_edit(pg, srv, mid, seg, eolr=60):
    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (mid, eolr, seg), wait_until='domcontentloaded')
    try:
        pg.wait_for_selector('#grid table.zt thead th', timeout=25000, state='attached')
    except Exception:
        pass
    pg.wait_for_timeout(1200)


JS_ROWS = r"""()=>{
  const out={rows:0, frz1_btn0:0, frz1_digit:0, last_ins1_del1:0, newrow:0, newrow_lastcell:0, newrow_btn0:0, bad:[]};
  document.querySelectorAll('#grid table.zt tbody tr[data-zone]').forEach(tr=>{
    const tds=[...tr.children]; if(!tds.length) return;
    const nr=tr.hasAttribute('data-newrow');
    const last=tds[tds.length-1];
    const ni=last.querySelectorAll('.btn-ins').length, nd=last.querySelectorAll('.btn-del').length;
    if(nr){ out.newrow++; if(last) out.newrow_lastcell++; if(ni===0&&nd===0) out.newrow_btn0++; return; }
    if(!tr.hasAttribute('data-seq')) return;
    out.rows++;
    const f=tr.querySelector('td.frz-1');
    if(f && f.querySelectorAll('button').length===0) out.frz1_btn0++;
    if(f && /^\d+$/.test((f.textContent||'').trim())) out.frz1_digit++; else if(out.bad.length<4) out.bad.push((f?f.textContent:'(無 frz-1)').trim().slice(0,20));
    if(ni===1 && nd===1) out.last_ins1_del1++;
  });
  return out;}"""

JS_COLS = r"""()=>{
  const res=[];
  document.querySelectorAll('#grid table.zt').forEach(t=>{
    const h2=t.querySelectorAll('thead tr.hdr2 th').length;
    let cs=0; t.querySelectorAll('thead tr.hdr1 th').forEach(th=>cs+=(+th.getAttribute('colspan')||1));
    const hasH1=t.querySelectorAll('thead tr.hdr1').length>0;
    const rows=[...t.querySelectorAll('tbody tr')].filter(tr=>tr.hasAttribute('data-zone'));
    const span=new Array(rows.length+5).fill(0);
    const widths=[];
    rows.forEach((tr,i)=>{
      let w=span[i]||0;
      [...tr.children].forEach(td=>{const c=+td.getAttribute('colspan')||1; w+=c;
        const rs=+td.getAttribute('rowspan')||1; for(let k=1;k<rs;k++) span[i+k]=(span[i+k]||0)+c;});
      widths.push(w);
    });
    res.push({zone:t.getAttribute('data-zone'), h2:h2, h1_colspan:hasH1?cs:null, row_tds:[...new Set(widths)], nrows:rows.length});
  });
  return res;}"""

JS_BTNVIS = r"""()=>{
  let n=0, vis=0, hit=0;
  document.querySelectorAll('#grid table.zt tbody .btn-ins, #grid table.zt tbody .btn-del').forEach(b=>{
    n++; const r=b.getBoundingClientRect();
    const inv=r.width>0&&r.height>0&&r.top>=0&&r.left>=0&&r.bottom<=innerHeight&&r.right<=innerWidth;
    if(inv) vis++;
    if(inv){const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2); if(e&&(e===b||b.contains(e))) hit++;}
  });
  return {n:n, 在視窗內:vis, 命中自己:hit};}"""

JS_BTN_SCROLLED = r"""async ()=>{
  const out=[]; const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  for(const w of document.querySelectorAll('#grid .ztwrap')){
    const over=w.scrollWidth-w.clientWidth;
    for(const pos of [w.scrollWidth,0]){
      w.scrollLeft=pos; await sleep(120);
      const bs=[...w.querySelectorAll('tbody .btn-ins, tbody .btn-del')];
      let ok=0, tot=0;
      for(const b of bs){
        b.scrollIntoView({block:'center',inline:'nearest'}); await sleep(5);
        const r=b.getBoundingClientRect(); tot++;
        const inv=r.width>0&&r.height>0&&r.top>=0&&r.left>=0&&r.bottom<=innerHeight&&r.right<=innerWidth;
        const e=inv?document.elementFromPoint(r.left+r.width/2,r.top+r.height/2):null;
        if(inv&&e&&(e===b||b.contains(e))) ok++;
      }
      out.push({over:over, pos:pos?'右':'左', 鈕:tot, 合:ok});
    }
  }
  return out;}"""

JS_HSCROLL = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const ws=[...document.querySelectorAll('#grid .ztwrap')];
  const ov=ws.map(w=>w.scrollWidth-w.clientWidth);
  const res={wraps:ws.length, over:ov};
  if(!a.steps) return res;
  let wi=ov.indexOf(Math.max(...ov)); const w=ws[wi]; res.pick=wi; res.sw=w.scrollWidth; res.cw=w.clientWidth;
  const tr=w.querySelector('tbody tr[data-seq]');
  const c1=tr.querySelector('td.frz-1'), c2=tr.querySelector('td.frz-2'), c3=tr.children[2];
  const pts=[];
  for(const s of [0,100,300,600,w.scrollWidth]){
    w.scrollLeft=s; await sleep(150);
    pts.push({sl:w.scrollLeft, l1:c1.getBoundingClientRect().left, l2:c2?c2.getBoundingClientRect().left:null, l3:c3.getBoundingClientRect().left, c3cls:c3.className});
  }
  w.scrollLeft=0; res.pts=pts; return res;}"""

JS_SCROLLBOTTOM = r"""async ()=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  window.scrollTo(0, document.documentElement.scrollHeight); await sleep(400);
  const tabs=document.getElementById('tabs'); const tr=tabs.getBoundingClientRect();
  const btns=[...tabs.querySelectorAll('button')];
  const b=btns.map(x=>{const r=x.getBoundingClientRect(); const inv=r.top>=0&&r.bottom<=innerHeight&&r.width>0;
     const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2); return {inv:inv, hit:!!(e&&(e===x||x.contains(e)))};});
  const h2=[...document.querySelectorAll('#grid table.zt thead tr.hdr2')].map(r=>{const th=r.querySelector('th'); return th?Math.round(th.getBoundingClientRect().y*10)/10:null;});
  return {scrollY:window.scrollY, tabsBottom:Math.round(tr.bottom*10)/10, 頁籤:b, hdr2_y:h2, 頁籤數:btns.length};}"""

JS_GEO = r"""()=>{
  const top=document.querySelector('.top'), tabs=document.getElementById('tabs');
  const tr=tabs.getBoundingClientRect(), pr=top.getBoundingClientRect();
  let area=0, nI=0, zmax=-1;
  const inter=(a,b)=>Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top))*Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left));
  document.querySelectorAll('#grid th').forEach(th=>{const r=th.getBoundingClientRect(); const a=inter(r,tr); if(a>0){area+=a;nI++; const z=parseInt(getComputedStyle(th).zIndex)||0; if(z>zmax) zmax=z;}});
  const btns=[...tabs.querySelectorAll('button')];
  let hit=0; btns.forEach(x=>{const r=x.getBoundingClientRect(); const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2); if(e&&(e===x||x.contains(e))) hit++;});
  return {scrollY:window.scrollY, topH:top.offsetHeight, topRectTop:Math.round(pr.top*10)/10, topBottom:Math.round(pr.bottom*10)/10,
          tabsTop:Math.round(tr.top*10)/10, tabsH:Math.round(tr.height*10)/10, tabsBottom:Math.round(tr.bottom*10)/10,
          tabsInView:tr.top>=0&&tr.bottom<=innerHeight, gap:Math.round((tr.top-pr.bottom)*10)/10,
          thInter:nI, thArea:Math.round(area), thZmax:zmax, tabsZ:parseInt(getComputedStyle(tabs).zIndex)||0, hit:hit, n:btns.length};}"""


def zone_set(pg):
    return sorted(set(pg.evaluate("()=>[...document.querySelectorAll('#grid tbody tr[data-zone]')].map(t=>t.getAttribute('data-zone'))")))


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 5992, 'b16ui', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        out['model'] = {'id': mid, 'stage': sid}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            me = pg.evaluate("async ()=>{const r=await fetch('/api/me'); return await r.json();}")
            models = pg.evaluate("async ()=>{const r=await fetch('/api/models'); return await r.json();}")
            ml = models if isinstance(models, list) else (models.get('models') or models.get('items') or [])
            m98 = [m for m in ml if isinstance(m, dict) and m.get('id') == mid]
            out['47-15 /api/models 那一顆'] = {k: m98[0].get(k) for k in ('id', 'display_name', 'model_key')} if m98 else None
            out['me editor'] = {k: (me.get('user') or me).get(k) for k in ('username', 'display_name', 'role')} if isinstance(me, dict) else me
            # ── 47-12 / 47-11 / 47-14 / 49-9 / 49-1 逐段 ──
            seg_res = {}
            stamp0 = dbstamp(db)
            for sg in SEGS:
                goto_edit(pg, srv, mid, sg)
                r = {}
                r['hscroll'] = pg.evaluate(JS_HSCROLL, {'steps': sg == 'cutting'})
                r['rows'] = pg.evaluate(JS_ROWS)
                r['cols'] = pg.evaluate(JS_COLS)
                r['btn 原地'] = pg.evaluate(JS_BTNVIS)
                r['tr 同 data-zone+seq 最多幾個'] = pg.evaluate("()=>{const m={}; document.querySelectorAll('#grid tbody tr[data-zone][data-seq]').forEach(t=>{const k=t.getAttribute('data-zone')+'|'+t.getAttribute('data-seq'); m[k]=(m[k]||0)+1;}); return Math.max(0,...Object.values(m));}")
                r['表數'] = pg.evaluate("()=>document.querySelectorAll('#grid table.zt').length")
                r['49-9'] = pg.evaluate("""()=>{const w=document.querySelector('.wrap'); const o=document.querySelector('.offbar'); const td=document.querySelector('#grid .zt tbody td');
                    return {wrapOverflowY:w?getComputedStyle(w).overflowY:null, docScrollable:document.documentElement.scrollHeight>document.documentElement.clientHeight,
                            offbarTop:o?getComputedStyle(o).top:null, tdScrollMarginTop:td?getComputedStyle(td).scrollMarginTop:null};}""")
                txt = pg.evaluate("()=>document.body.innerText")
                r['標時來源'] = {k: txt.replace(':', '：').count('標時來源：' + k) for k in ('？', '?', '待定', '刀數公式', '手填', '正常×(1+寬放)', '機器切割時間÷層數×片數')}
                r['btn 橫捲後'] = pg.evaluate(JS_BTN_SCROLLED)
                seg_res[sg] = r
                print('ui', sg, r['表數'], r['rows'], flush=True)
            out['逐段'] = seg_res
            # 49-1 ② 人看得到 / ④ 陰性對照
            goto_edit(pg, srv, mid, 'cutting')
            out['49-1 待定可見'] = pg.evaluate("""()=>{let n=0,v=0; document.querySelectorAll('#grid tr.zone-h td').forEach(td=>{const t=(td.innerText||'').replace(/:/g,'：'); if(t.indexOf('標時來源：待定')>=0){n++; const r=td.getBoundingClientRect(), c=getComputedStyle(td); if(r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden') v++;}}); return {n:n, 可見:v};}""")
            out['49-1 ④ 把 std.unknown 寫回？'] = pg.evaluate("""async ()=>{const o=AtlasI18n.t; AtlasI18n.t=(k,v)=>k==='std.unknown'?'？':o(k,v); await load(); await new Promise(r=>setTimeout(r,800));
                    const t=document.body.innerText.replace(/:/g,'：'); return {'標時來源：？':t.split('標時來源：？').length-1, '標時來源：待定':t.split('標時來源：待定').length-1};}""")
            # ── 47-13 ──
            r13 = {}
            for sg in SEGS:
                goto_edit(pg, srv, mid, sg)
                r13[sg] = pg.evaluate(JS_SCROLLBOTTOM)
            goto_edit(pg, srv, mid, 'cutting')
            pg.evaluate("()=>window.scrollTo(0, document.documentElement.scrollHeight)")
            pg.wait_for_timeout(300)
            z0, on0 = zone_set(pg), pg.evaluate("()=>{const b=document.querySelector('#tabs button.on'); return b?b.textContent:null;}")
            btn = pg.query_selector_all('#tabs button')
            if len(btn) > 1:
                btn[1].click()
                pg.wait_for_timeout(1500)
            z1, on1 = zone_set(pg), pg.evaluate("()=>{const b=document.querySelector('#tabs button.on'); return b?b.textContent:null;}")
            r13['④ 捲到底後按另一顆'] = {'on 前': on0, 'on 後': on1, '分區集合換過': z0 != z1, '前': len(z0), '後': len(z1)}
            goto_edit(pg, srv, mid, 'cutting')
            pg.add_style_tag(content='#tabs{position:static !important}')
            pg.wait_for_timeout(200)
            r13['⑤ #tabs 壓回 static'] = pg.evaluate(JS_SCROLLBOTTOM)
            out['47-13'] = r13
            # ── 49-3 / 49-6:四個頁籤 × 三個時點 ──
            g = {}
            for sg in SEGS:
                goto_edit(pg, srv, mid, sg)
                pts = []
                for frac in (0, 0.5, 1):
                    pg.evaluate("(f)=>window.scrollTo(0, Math.round((document.documentElement.scrollHeight-innerHeight)*f))", frac)
                    pg.wait_for_timeout(300)
                    pts.append(pg.evaluate(JS_GEO))
                g[sg] = pts
            goto_edit(pg, srv, mid, 'cutting')
            zs = []
            for i in range(4):
                b = pg.query_selector_all('#tabs button')
                b[i].click()
                pg.wait_for_timeout(1500)
                zs.append(tuple(zone_set(pg)))
            g['⑤ 四顆逐顆按 分區集合'] = [len(x) for x in zs]
            g['⑤ 逐次不同'] = len(set(zs)) == 4
            neg = {}
            for nmx, css in (('z-index 壓低', '#tabs{z-index:1 !important}'), ('top 調成 0', '#tabs{top:0 !important}')):
                goto_edit(pg, srv, mid, 'cutting')
                pg.add_style_tag(content=css)
                pts = []
                for frac in (0, 0.5, 1):
                    pg.evaluate("(f)=>window.scrollTo(0, Math.round((document.documentElement.scrollHeight-innerHeight)*f))", frac)
                    pg.wait_for_timeout(300)
                    pts.append(pg.evaluate(JS_GEO))
                neg[nmx] = pts
            g['⑥ 陰性對照'] = neg
            out['49-3/49-6'] = g
            # ── 47-14 ③ 真的按 / ⑦ ──
            goto_edit(pg, srv, mid, 'cutting')
            api_rows = "async (a)=>{const r=await fetch('/api/model/'+a.m+'/ie?eolr=60&segment='+a.s+'&stage_id='+a.st); const j=await r.json(); return j;}"
            before = {sg: pg.evaluate(api_rows, {'m': mid, 's': sg, 'st': sid}) for sg in SEGS}
            first = pg.evaluate("()=>{const tr=document.querySelector('#grid table.zt tbody tr[data-seq]:not([data-newrow])'); return tr?{z:tr.getAttribute('data-zone'), s:tr.getAttribute('data-seq'), n:document.querySelectorAll('#grid table.zt[data-zone=\"'+tr.closest('table').getAttribute('data-zone')+'\"] tbody tr[data-seq]:not([data-newrow])').length, tz:tr.closest('table').getAttribute('data-zone')}:null;}")
            r14 = {'第一列': first}
            if first:
                pg.click('#grid table.zt[data-zone="%s"] tbody tr[data-seq="%s"] .btn-ins' % (first['tz'], first['s']))
                pg.wait_for_timeout(2500)
                r14['按插之後'] = pg.evaluate("(a)=>{const rows=[...document.querySelectorAll('#grid table.zt[data-zone=\"'+a.tz+'\"] tbody tr[data-seq]:not([data-newrow])')]; return {n:rows.length, seqs:rows.map(r=>r.getAttribute('data-seq'))};}", first)
                pg.click('#grid table.zt[data-zone="%s"] tbody tr[data-seq="%d"] .btn-del' % (first['tz'], int(first['s']) + 1))
                pg.wait_for_timeout(2500)
                r14['按刪之後'] = pg.evaluate("(a)=>document.querySelectorAll('#grid table.zt[data-zone=\"'+a.tz+'\"] tbody tr[data-seq]:not([data-newrow])').length", first)
                goto_edit(pg, srv, mid, 'cutting')
                r14['重整後'] = pg.evaluate("(a)=>document.querySelectorAll('#grid table.zt[data-zone=\"'+a.tz+'\"] tbody tr[data-seq]:not([data-newrow])').length", first)
            after = {sg: pg.evaluate(api_rows, {'m': mid, 's': sg, 'st': sid}) for sg in SEGS}

            def strip(j):
                if isinstance(j, dict):
                    return {k: strip(v) for k, v in j.items() if k not in ('updated_at', 'created_at', 'saved_at', 'ts', 'now')}
                if isinstance(j, list):
                    return [strip(v) for v in j]
                return j
            r14['⑦-b/c 各段 API 整份逐格相同'] = {sg: strip(before[sg]) == strip(after[sg]) for sg in SEGS}
            r14['⑤ 陰性對照 鈕搬回序號格'] = pg.evaluate("""()=>{document.querySelectorAll('#grid table.zt tbody tr[data-seq]').forEach(tr=>{const f=tr.querySelector('td.frz-1'); tr.querySelectorAll('.btn-ins,.btn-del').forEach(b=>f&&f.appendChild(b));}); return null;}""")
            r14['⑤ 搬之後 rows'] = pg.evaluate(JS_ROWS)
            out['47-14'] = r14
            out['庫 47-14 前後'] = [stamp0, dbstamp(db)]
            # ── 47-15 ──
            r15 = {}
            stA = dbstamp(db)
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            JS15 = r"""(mk)=>{const vis=e=>{const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
                const back=[...document.querySelectorAll('a,button')].filter(e=>(e.textContent||'').indexOf('返回')>=0 && vis(e)).length;
                const t=document.body.innerText; const top=document.querySelector('.top');
                return {ttl:(document.getElementById('ttl')||{}).textContent||null, topHasKey:mk?((top?top.innerText:'').split(mk).length-1):null,
                        back:back, '目前位置':t.split('目前位置').length-1, 'ie-edit':t.split('ie-edit').length-1};}"""
            mk = (out['47-15 /api/models 那一顆'] or {}).get('model_key') or ''
            r15['口徑一'] = pg.evaluate(JS15, mk)
            pg.goto(srv.base + '/app#ie', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            pg.evaluate("(u)=>{document.getElementById('frame-ie').src=u;}", '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid)
            pg.wait_for_timeout(4000)
            fr = [f for f in pg.frames if f.name == 'frame-ie']
            shell = pg.evaluate(JS15, mk)
            inner = fr[0].evaluate(JS15, mk) if fr else None
            r15['口徑二 殼'] = shell
            r15['口徑二 iframe'] = inner
            r15['口徑二 返回鈕 殼+iframe'] = (shell['back'] + (inner['back'] if inner else 0))
            # ⑥ 陰性對照(只改屬性/文字)
            neg = {}
            if fr:
                fr[0].evaluate("(a)=>{document.getElementById('ttl').textContent=a.d+' · '+a.k;}", {'d': (out['47-15 /api/models 那一顆'] or {}).get('display_name') or '', 'k': mk})
                neg['⑥-a ttl 寫回帶 model_key'] = fr[0].evaluate(JS15, mk)
                fr[0].evaluate("()=>{const b=document.getElementById('btn-back'); if(b) b.style.display='inline-block';}")
                neg['⑥-b btn-back 寫回可見 殼+iframe'] = pg.evaluate(JS15, mk)['back'] + fr[0].evaluate(JS15, mk)['back']
            pg.evaluate("()=>{const s=document.getElementById('srb-path'); if(s) s.textContent='目前位置：/ie-edit';}")
            neg['⑥-c srb-path 寫回'] = pg.evaluate(JS15, mk)
            r15['⑥'] = neg
            pg.goto(srv.base + '/app#ie', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            pg.evaluate("(u)=>{document.getElementById('frame-ie').src=u;}", '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid)
            pg.wait_for_timeout(4000)
            bar0 = pg.evaluate("()=>getComputedStyle(document.getElementById('shell-return-bar')).display")
            pg.click('#srb-btn')
            pg.wait_for_timeout(3500)
            r15['⑤ 按殼的返回'] = {'返回列 按前': bar0, 'frame pathname': pg.evaluate("()=>document.getElementById('frame-ie').contentWindow.location.pathname"),
                                 '返回列 按後': pg.evaluate("()=>getComputedStyle(document.getElementById('shell-return-bar')).display")}
            # ⑦ 另一個自己沒有返回鈕的深入頁
            pg.evaluate("()=>{document.getElementById('frame-ie').src='/models';}")
            pg.wait_for_timeout(3500)
            fr = [f for f in pg.frames if f.name == 'frame-ie']
            own = fr[0].evaluate("()=>[...document.querySelectorAll('a,button')].filter(e=>(e.textContent||'').indexOf('返回')>=0).length") if fr else None
            barm = pg.evaluate("()=>getComputedStyle(document.getElementById('shell-return-bar')).display")
            pg.click('#srb-btn')
            pg.wait_for_timeout(3000)
            r15['⑦ /models 走殼'] = {'自己的返回鈕': own, '殼返回列': barm, '按了之後 frame': pg.evaluate("()=>document.getElementById('frame-ie').contentWindow.location.pathname")}
            r15['⑧ 庫'] = [stA, dbstamp(db)]
            ctx.close()
            # ── 47-14 ⑥ viewer ──
            ctxv, pv = P13.login_pg(br, srv, 'viewer')
            goto_edit(pv, srv, mid, 'cutting')
            out['47-14 ⑥ viewer'] = pv.evaluate("()=>({ins:document.querySelectorAll('.btn-ins').length, del:document.querySelectorAll('.btn-del').length, tr:document.querySelectorAll('#grid tbody tr[data-seq]').length})")
            ctxv.close()
            # ── 49-2:三支頁 × 四角色 ──
            r2 = {}
            for role in ('editor', 'manager', 'viewer', 'admin'):
                c2, p2 = P13.login_pg(br, srv, role)
                mm = p2.evaluate("async ()=>{const r=await fetch('/api/me'); return await r.json();}")
                dn = (mm.get('user') or mm).get('display_name') if isinstance(mm, dict) else None
                rr = {'display_name': dn}
                for path in ('/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, '/ie-list', '/models'):
                    p2.goto(srv.base + path, wait_until='domcontentloaded')
                    p2.wait_for_timeout(2500)
                    rr[path.split('?')[0]] = p2.evaluate("""()=>{const e=document.getElementById('who'); if(!e) return {節點:0};
                        const t=e.textContent, r=e.getBoundingClientRect(), c=getComputedStyle(e);
                        return {節點:1, text:t, '(':t.split('(').length-1, ')':t.split(')').length-1, '_':t.split('_').length-1, 可見:r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden'};}""")
                r2[role] = rr
                if role == 'editor':
                    p2.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                    p2.wait_for_timeout(2000)
                    p2.evaluate("()=>{const e=document.getElementById('who'); if(e) e.textContent=e.textContent+'(data_entry)';}")
                    r2['④ 陰性對照 ie-list 寫回帶 role'] = p2.evaluate("()=>{const t=(document.getElementById('who')||{}).textContent||''; return {'(':t.split('(').length-1, '_':t.split('_').length-1};}")
                c2.close()
            out['49-2'] = r2
            br.close()
        # ⑨ 站吃到新碼
        import urllib.request
        nine = {}
        for path, fn in (('/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, 'ie_model_edit.html'), ('/app', 'app_shell.html'), ('/login', 'login.html')):
            c = Client(srv, 'editor')
            req = urllib.request.Request(srv.base + path)
            raw = c.op.open(req, timeout=60).read()
            disk = open(os.path.join(stt['root'], fn), 'rb').read()
            nine[path.split('?')[0]] = {'bytes': len(raw), 'sha16': hashlib.sha256(raw).hexdigest()[:16], '磁碟 bytes': len(disk), '磁碟 sha16': hashlib.sha256(disk).hexdigest()[:16]}
        out['47-15 ⑨'] = nine
        out['47-15'] = r15
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b16_ui.json', out)
    return 0


# ══ 段 ui2(補量:47-15 ② 換一個顯示名不含 model_key 的樣本 / ⑨ 站回的與磁碟差在哪 /
#        47-12 用會橫捲的那一顆(只記數字)/ 47-9 打字與切頁籤兩條路 / 47-9 二③ class 掛 input)═══
def seg_ui2():
    P13.seg_banner(1, 1, 'ui2')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 5993, 'b16ui2', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        c = sqlite3.connect(db)
        c.execute("UPDATE model SET display_name=? WHERE id=?", ('B16 型體甲', mid))
        c.commit()
        c.close()
        out['沙盒改顯示名'] = 'B16 型體甲'
        # 寬表那一顆:裁斷 hdr2 欄數最多的(只記 id 與數字)
        cand = q(db, "SELECT model_id, stage_id, COUNT(*) n FROM model_ie_process WHERE segment='cutting' AND zone='裁斷機' GROUP BY model_id, stage_id ORDER BY n DESC LIMIT 6")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            models = pg.evaluate("async ()=>{const r=await fetch('/api/models'); return await r.json();}")
            ml = models if isinstance(models, list) else (models.get('models') or models.get('items') or [])
            m98 = [m for m in ml if isinstance(m, dict) and m.get('id') == mid][0]
            dn, mk = m98.get('display_name'), m98.get('model_key')
            out['47-15 API'] = {'display_name': dn, 'model_key': mk}
            JS = r"""(mk)=>{const top=document.querySelector('.top'); const t=(document.getElementById('ttl')||{}).textContent||null;
                     return {ttl:t, 含點:t?t.indexOf(' · ')>=0:null, topKey:(top?top.innerText:'').split(mk).length-1};}"""
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            out['47-15 ② 口徑一'] = pg.evaluate(JS, mk)
            pg.goto(srv.base + '/app#ie', wait_until='domcontentloaded')
            pg.wait_for_timeout(2500)
            pg.evaluate("(u)=>{document.getElementById('frame-ie').src=u;}", '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid)
            pg.wait_for_timeout(4000)
            fr = [f for f in pg.frames if f.name == 'frame-ie'][0]
            out['47-15 ② 口徑二 iframe'] = fr.evaluate(JS, mk)
            out['47-15 ② 口徑二 殼 topKey'] = pg.evaluate("(mk)=>document.body.innerText.split(mk).length-1", mk)
            fr.evaluate("(a)=>{document.getElementById('ttl').textContent=a[0]+' · '+a[1];}", [dn, mk])
            out['47-15 ⑥-a 之後'] = fr.evaluate(JS, mk)
            # 47-9 二② 三條路
            r9 = {}
            goto_edit(pg, srv, mid, 'cutting')
            r9['初繪 cutting 零值格'] = pg.evaluate("()=>[...document.querySelectorAll('#grid td.zero-v')].map(td=>{const i=td.querySelector('input'); return getComputedStyle(i||td).color;})")
            goto_edit(pg, srv, mid, 'stitching')
            r9['打字之前 stitching 零值格'] = pg.evaluate("()=>document.querySelectorAll('#grid td.zero-v').length")
            r9['打一個 0'] = pg.evaluate("""()=>{const i=[...document.querySelectorAll('#grid tbody tr[data-seq] input.num-in')].find(x=>!x.disabled && x.value && x.value.trim()!=='0');
                if(!i) return null; i.value='0'; i.dispatchEvent(new Event('input',{bubbles:true}));
                const td=i.closest('td'); return {zeroV:td.classList.contains('zero-v'), color:getComputedStyle(i).color, tdColor:getComputedStyle(td).color};}""")
            btn = pg.query_selector_all('#tabs button')
            btn[0].click()
            pg.wait_for_timeout(1800)
            r9['切頁籤回 cutting 零值格'] = pg.evaluate("()=>[...document.querySelectorAll('#grid td.zero-v')].map(td=>{const i=td.querySelector('input'); return getComputedStyle(i||td).color;})")
            r9['二③ class 掛 input'] = pg.evaluate("""()=>{const s1=snapshotInputs(); const i=document.querySelector('#grid tr[data-zone][data-seq] input'); if(!i) return null;
                const tr=i.closest('tr'); const k1=tr.dataset.zone+'\\0'+tr.dataset.seq+'\\0'+i.className; i.classList.add('zero-v');
                const s2=snapshotInputs(); const k2=tr.dataset.zone+'\\0'+tr.dataset.seq+'\\0'+i.className; i.classList.remove('zero-v');
                return {舊鍵在新快照:(k1 in s2), 新鍵在舊快照:(k2 in s1), 鍵變了:k1!==k2};}""")
            out['47-9 二②③'] = r9
            ctx.close()
            # 47-12:會橫捲的那一顆(admin 看;只記數字)
            ctxa, pa = P13.login_pg(br, srv, 'admin')
            w12 = []
            for row in cand:
                pa.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting&stage_id=%d' % (row['model_id'], row['stage_id']), wait_until='domcontentloaded')
                try:
                    pa.wait_for_selector('#grid table.zt thead th', timeout=25000, state='attached')
                except Exception:
                    pass
                pa.wait_for_timeout(1500)
                h = pa.evaluate(JS_HSCROLL, {'steps': False})
                w12.append({'model_id': row['model_id'], 'stage_id': row['stage_id'], '裁斷機列數': row['n'], 'max over': max(h['over']) if h['over'] else None})
                if h['over'] and max(h['over']) > 0:
                    full = pa.evaluate(JS_HSCROLL, {'steps': True})
                    pa.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=stitching&stage_id=%d' % (row['model_id'], row['stage_id']), wait_until='domcontentloaded')
                    pa.wait_for_timeout(2500)
                    st = pa.evaluate(JS_HSCROLL, {'steps': False})
                    out['47-12 寬表那一顆'] = {'model_id': row['model_id'], 'stage_id': row['stage_id'],
                                         'cutting': {k: full.get(k) for k in ('over', 'pick', 'sw', 'cw')},
                                         'pts': [{k: x[k] for k in ('sl', 'l1', 'l2', 'l3')} for x in full['pts']],
                                         'stitching over': st['over']}
                    break
            out['47-12 候選'] = w12
            ctxa.close()
            br.close()
        import difflib
        import urllib.request
        cl = Client(srv, 'editor')
        raw = cl.op.open(urllib.request.Request(srv.base + '/login'), timeout=60).read().decode('utf-8', 'replace')
        disk = io.open(os.path.join(stt['root'], 'login.html'), encoding='utf-8', newline='').read()
        dl = [x for x in difflib.unified_diff(disk.splitlines(), raw.splitlines(), lineterm='', n=0) if x[:1] in '+-' and not x.startswith(('+++', '---'))]
        out['47-15 ⑨ /login 站回的 vs 磁碟 差異行'] = dl[:12]
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b16_ui2.json', out)
    return 0


# ══ 段 mgrb(46-1 ③)═══════════════════════════════════════════════════════════
WRAP = r'''
import os, sys, json, importlib.util
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('mgrb', os.environ['B16_TOOL'])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.DB = os.environ['B16_DB'].replace('\\', '/')
m.OUT = os.path.join(os.environ['B16_C11'], 'mgrb_out.json')
m.SHOT = os.path.join(os.environ['B16_C11'], 'mgrb_shots')
m.BASE = 'http://127.0.0.1:9'          # 永遠連不到;不會碰 5140
m.MODEL_ID = int(os.environ['B16_MID']); m.STAGE_ID = int(os.environ['B16_SID'])
m.OFFDIR = os.environ['B16_OFFDIR']
class Reached(Exception): pass
def _no(*a, **k): raise Reached('走到瀏覽器那一步了(開場斷言沒叫)')
m.sync_playwright = _no
try:
    m.main(); print('RESULT', json.dumps({'結果': 'main 正常結束'}, ensure_ascii=False))
except m.Bad as e:
    print('RESULT', json.dumps({'結果': 'Bad', '訊息': str(e)}, ensure_ascii=False))
except Reached as e:
    print('RESULT', json.dumps({'結果': 'Reached', '訊息': str(e)}, ensure_ascii=False))
'''


def seg_mgrb():
    P13.seg_banner(1, 1, 'mgrb')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    os.makedirs(C11, exist_ok=True)
    tool = os.path.join(SRC_TOOLS, '_c991_step12_mgr_b.py')
    cp = os.path.join(C11, '_c991_step12_mgr_b.py')
    shutil.copyfile(tool, cp)
    wp = os.path.join(C11, 'mgrb_wrap.py')
    io.open(wp, 'w', encoding='utf-8').write(WRAP)
    sbx = os.path.join(C11, 'mgrb_sbx.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % stt['seed_db'].replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    pair = q(sbx, 'SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id ORDER BY model_id LIMIT 1')[0]
    empty = os.path.join(C11, 'mgrb_empty_%s' % time.strftime('%H%M%S'))
    full = r'D:\smartpn-station\bk_c991_mgr'
    out['舊資料夾 bk_c991_mgr 現有檔數'] = len(os.listdir(full)) if os.path.isdir(full) else None
    runs = {}
    for tag, mid, sid, off in (('原樣本 model 5 stage 15', 5, 15, full), ('換到庫裡有列的一組 + 指回已有檔的資料夾', pair['model_id'], pair['stage_id'], full),
                               ('對照組:同一組 + 本趟新的空資料夾', pair['model_id'], pair['stage_id'], empty)):
        env = dict(os.environ, B16_TOOL=cp, B16_DB=sbx, B16_C11=C11, B16_MID=str(mid), B16_SID=str(sid), B16_OFFDIR=off, PYTHONIOENCODING='utf-8')
        r = subprocess.run([sys.executable, wp], env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=300)
        m = re.search(r'^RESULT (.*)$', r.stdout, re.M)
        runs[tag] = dict(json.loads(m.group(1)) if m else {'結果': '沒有 RESULT', 'tail': (r.stdout + r.stderr)[-800:]}, model=mid, stage=sid, OFFDIR=off)
    out['跑'] = runs
    out['舊資料夾 跑完檔數'] = len(os.listdir(full)) if os.path.isdir(full) else None
    out['5140 sha 收尾'] = P13.live_sha()
    save('b16_mgrb.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'c11': seg_c11, 'ui': seg_ui, 'ui2': seg_ui2, 'mgrb': seg_mgrb}[sys.argv[1]]())
