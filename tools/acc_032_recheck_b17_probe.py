# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 17 批(第 241~255 條)量測工具。沿用第 13 批那支的沙盒站 / 重灌樣本(model 98 / stage 88)。

本批:10_SPEC 49-10 / 49-11 / 49-12 / 49-13 / 49-14 / 第50部 / 50-1 / 50-4 / 50-6 / 51-1 / 51-2 / 51-2a / 51-2b / 51-2d / 51-6。
分段(類 4,真瀏覽器;每段一份落檔 `b17_<段>.json`,在 BOX):
  uiA  editor · /ie-edit · 四個頁籤 × 三個時點:頁首五顆鈕 / 頁首帶五點 / .top 與 th 的 z-index / 頁籤 / #who;
       組頭被凍結欄蓋多少;浮動欄頭(短表、瀏覽器端 cloneNode 長表、拿掉 #floathead 對照組);戊 / 丙′ 注入
  uiR  四個角色 × 四支頁(/ie-edit /ie-list /models /ie/reviews)頁首那一格;陰性對照只動瀏覽器那一份;
       51-1 三頁鎖定 / 解鎖節點(manager / admin);51-2d 提示那一行;51-2b 兩個 ART 那一行各進一次
  uiV  沙盒庫走 API 造審核記錄(駁回 / 撤回 / 通過),manager 真畫面:51-1 核准後畫面是不是鎖定版、
       51-6 按【反審核】、49-14 審核記錄四顆標籤的行數(Range)+ 陰性對照
  q2   產品樹 `flask_backend\\tests\\test_q2_five.py` 原樣跑(它自己建暫存庫與站;TEMP / 產物都指沙盒)
不截圖;只量沙盒庫(5140 真庫唯讀開、前後量 sha);落檔只記數字、布林、我自己建的名字與值。
用法:python tools/acc_032_recheck_b17_probe.py <uiA|uiR|uiV|q2>
"""
import io
import json
import os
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
P13.USERS['viewer'] = ('viewer', 'B17唯讀', 'read_only')
SEGS = ['cutting', 'stitching', 'assembly', 'stf']
EOLR = 60
BTN5 = ['btn-back', 'ttl', 'btn-save', 'btn-submit-review', 'langbox']


def goto_edit(pg, srv, mid, seg, eolr=EOLR):
    pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=%s' % (mid, eolr, seg), wait_until='domcontentloaded')
    try:
        pg.wait_for_selector('#grid table.zt thead th', timeout=25000, state='attached')
    except Exception:
        pass
    pg.wait_for_timeout(1200)


JS_TOP = r"""(a)=>{
  const top=document.querySelector('.top'), tabs=document.getElementById('tabs');
  const pr=top.getBoundingClientRect(), tr=tabs.getBoundingClientRect();
  const z=e=>{const v=parseInt(getComputedStyle(e).zIndex); return isNaN(v)?0:v;};
  const hit2=(a,b)=>Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>0 && Math.min(a.right,b.right)-Math.max(a.left,b.left)>0;
  let thTop=0, thTopZ=-1, thTabs=0, thTabsZ=-1;
  document.querySelectorAll('th').forEach(th=>{const r=th.getBoundingClientRect(); if(r.width<=0||r.height<=0) return;
     if(hit2(r,pr)){thTop++; thTopZ=Math.max(thTopZ,z(th));} if(hit2(r,tr)){thTabs++; thTabsZ=Math.max(thTabsZ,z(th));}});
  const btn={}; let bh=0;
  a.ids.forEach(id=>{const e=document.getElementById(id); if(!e){btn[id]='無節點'; return;}
     const r=e.getBoundingClientRect(); if(!(r.width>0&&r.height>0)){btn[id]='看不到(w/h=0)'; return;}
     const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); const ok=!!(x&&(x===e||e.contains(x)));
     if(ok) bh++; btn[id]=ok?'命中自己':('命中 '+(x?(x.tagName+'.'+(x.className||'')).slice(0,40):'null'));});
  let ph=0; const pts=[];
  for(let i=1;i<=5;i++){const x=innerWidth*i/6, y=pr.top+pr.height/2; const e=document.elementFromPoint(x,y);
     const ok=!!(e&&top.contains(e)); if(ok) ph++; pts.push(ok?1:(e?(e.tagName+'.'+(e.className||'')).slice(0,30):'null'));}
  let tabHit=0; const tb=[...tabs.querySelectorAll('button')];
  tb.forEach(x=>{const r=x.getBoundingClientRect(); const e=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2); if(e&&(e===x||x.contains(e))) tabHit++;});
  const who=document.getElementById('who');
  const t0=document.querySelector('.ztwrap > table.zt'); const hd=t0?t0.querySelector('thead'):null;
  return {scrollY:Math.round(window.scrollY), topZ:z(top), tabsZ:z(tabs), topRectTop:Math.round(pr.top*10)/10, tabsRectTop:Math.round(tr.top*10)/10,
          thTop:thTop, thTopZmax:thTopZ, thTabs:thTabs, thTabsZmax:thTabsZ, 五顆鈕:btn, 五顆命中:bh, 五點:pts, 五點命中:ph,
          頁籤數:tb.length, 頁籤命中:tabHit, who節點:who?1:0, whoText:who?who.textContent:null,
          headTop:hd?Math.round(hd.getBoundingClientRect().top*10)/10:null, band:Math.round(tr.bottom*10)/10};}"""

JS_GRP = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const NAMES=['印线/画线','削皮','贴补强','涂边','热压','打磨'];
  const out={wraps:[]};
  for(const w of document.querySelectorAll('#grid .ztwrap')){
    const t=w.querySelector('table.zt'); if(!t) continue;
    const h1=[...t.querySelectorAll('thead tr.hdr1 th')].filter(th=>NAMES.some(n=>(th.textContent||'').indexOf(n)>=0));
    if(!h1.length) continue;
    w.scrollLeft=w.scrollWidth; w.dispatchEvent(new Event('scroll')); await sleep(250);
    let frzR=-1e9; t.querySelectorAll('thead th.frz').forEach(f=>{const r=f.getBoundingClientRect(); if(r.width>0) frzR=Math.max(frzR,r.right);});
    const g=h1.map(th=>{const nm=NAMES.find(n=>(th.textContent||'').indexOf(n)>=0); const r=th.getBoundingClientRect();
       const lb=th.querySelector('.plabel')||th.querySelector('.pbadge'); const lr=lb?lb.getBoundingClientRect():null;
       const covTh=Math.max(0,Math.min(r.right,frzR)-r.left); const covLb=lr?Math.max(0,Math.min(lr.right,frzR)-lr.left):null;
       let hitLb=null; if(lr&&lr.width>0){const e=document.elementFromPoint(lr.left+lr.width/2, lr.top+lr.height/2); hitLb=!!(e&&(e===lb||lb.contains(e)));}
       const e8=document.elementFromPoint(r.left+8, r.top+r.height/2);
       return {組:nm, thLeft:Math.round(r.left*10)/10, thW:Math.round(r.width*10)/10, 組頭被蓋px:Math.round(covTh*10)/10,
               徽章:lb?lb.className:null, 徽章Left:lr?Math.round(lr.left*10)/10:null, 徽章被蓋px:covLb===null?null:Math.round(covLb*10)/10, 打徽章中心命中自己:hitLb,
               打組頭左8px:e8?(e8===th||th.contains(e8)?'命中組頭自己':(e8.tagName+'.'+(e8.className||'')).slice(0,40)):'null'};});
    const c1=[...t.querySelectorAll('thead tr.hdr1 th')].reduce((s,th)=>s+(+th.getAttribute('colspan')||1),0);
    const c2=t.querySelectorAll('thead tr.hdr2 th').length;
    out.wraps.push({over:w.scrollWidth-w.clientWidth, scrollLeft:w.scrollLeft, 凍結區右緣:Math.round(frzR*10)/10, 組:g, hdr1_colspan:c1, hdr2_th:c2});
    w.scrollLeft=0;
  }
  return out;}"""

JS_FH = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const tables=()=>[...document.querySelectorAll('.ztwrap > table.zt')];
  if(a.clone){ const t=tables()[0]; const tb=t.tBodies[0]; const src=[...tb.querySelectorAll('tr[data-seq]')];
    let i=0; while(tb.querySelectorAll('tr[data-seq]').length<a.clone){ tb.appendChild(src[i%src.length].cloneNode(true)); i++; }
    window.dispatchEvent(new Event('resize')); await sleep(400); }
  if(a.kill){ const f=document.getElementById('floathead'); if(f) f.remove(); }
  if(a.css){ const s=document.createElement('style'); s.textContent=a.css; document.head.appendChild(s); await sleep(300); }
  window.scrollTo(0,0); await sleep(200);
  const max=document.documentElement.scrollHeight-innerHeight;
  const ys=[]; for(let y=0;y<max;y+=a.step) ys.push(y); ys.push(max); (a.extra||[]).forEach(y=>{if(y<=max) ys.push(y);});
  const res=[];
  for(const y of ys){
    window.scrollTo(0,y); window.dispatchEvent(new Event('scroll')); await sleep(90);
    const B=document.getElementById('tabs').getBoundingClientRect().bottom;
    const T=tables(); let cross=-1; let rec={y:Math.round(window.scrollY), band:Math.round(B*10)/10};
    for(let i=0;i<T.length;i++){const r=T[i].getBoundingClientRect(); if(r.top<B && r.bottom>B){cross=i; break;}}
    rec.cross=cross;
    if(cross>=0){ const t=T[cross]; const r=t.getBoundingClientRect(); const hd=t.querySelector('thead'); const hh=hd.getBoundingClientRect().height;
      const avail=r.bottom-B, shift=Math.max(0,hh-avail);
      const vis=[...t.tBodies[0].rows].filter(tr=>{const q=tr.getBoundingClientRect(); return q.bottom>B+0.5 && q.top<innerHeight;}).length;
      rec.hh=Math.round(hh*10)/10; rec.shift=Math.round(shift*10)/10; rec.exp=Math.round((B-shift)*10)/10; rec.visRows=vis;
      rec.headTop=Math.round(hd.getBoundingClientRect().top*10)/10; rec.本尊黏住=Math.abs(hd.getBoundingClientRect().top-B)<=2.5;
      rec.受害=vis>0 && (B-hd.getBoundingClientRect().top)>0; }
    const fh=document.getElementById('floathead');
    if(fh){ const cs=getComputedStyle(fh), fr=fh.getBoundingClientRect(); rec.fhDisp=cs.display; rec.fhTop=Math.round(fr.top*10)/10; rec.fhSrc=fh.dataset.srcI;
      rec.fhPE=cs.pointerEvents;
      if(cross>=0 && cs.display!=='none'){ const own=[...T[cross].querySelectorAll('thead tr:last-child th')], cp=[...fh.querySelectorAll('thead tr:last-child th')];
        let worst=0; const n=Math.min(own.length,cp.length);
        for(let i=0;i<n;i++){const p=own[i].getBoundingClientRect(), c=cp[i].getBoundingClientRect(); worst=Math.max(worst,Math.abs(p.left-c.left),Math.abs(p.width-c.width));}
        rec.欄數=[own.length,cp.length]; rec.欄最差px=Math.round(worst*100)/100; } }
    else { rec.fhDisp='無節點'; }
    // 49-3 條 1 那把尺:資料格中心點 elementFromPoint
    let n=0, hit=0, fhInt=0; const who={};
    document.querySelectorAll('.ztwrap > table.zt tbody td').forEach(td=>{const q=td.getBoundingClientRect(); if(q.width<=0||q.height<=0) return;
      const cx=q.left+q.width/2, cy=q.top+q.height/2; if(cx<0||cy<0||cx>innerWidth||cy>innerHeight) return; n++;
      const e=document.elementFromPoint(cx,cy); if(e&&(e===td||td.contains(e))){hit++; return;}
      if(e&&e.closest&&e.closest('#floathead')) fhInt++; const k=e?(e.tagName+'.'+(e.className||'')).slice(0,30):'null'; who[k]=(who[k]||0)+1;});
    rec.格=n; rec.格命中=hit; rec.攔截floathead=fhInt; rec.攔截者=who;
    res.push(rec);
  }
  window.scrollTo(0,0);
  return {max:max, steps:res, 表數:tables().length, 第一張列數:tables()[0]?tables()[0].querySelectorAll('tbody tr[data-seq]').length:null,
          ztwrap會捲:tables()[0]?(tables()[0].parentElement.scrollHeight>tables()[0].parentElement.clientHeight):null};}"""

JS_OVF = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const w=document.querySelector('#grid .ztwrap'); const s=document.createElement('style'); s.textContent=a.css; document.head.appendChild(s); await sleep(200);
  const cs=getComputedStyle(w); const r={overflowX:cs.overflowX, overflowY:cs.overflowY}; s.remove(); return r;}"""

JS_SPREAD = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  if(a.css){const s=document.createElement('style'); s.textContent=a.css; document.head.appendChild(s); await sleep(300);}
  const t=document.querySelector('.ztwrap > table.zt'); const tr=t.querySelector('tbody tr[data-seq]'); const c2=tr.querySelector('td.frz-2'), c3=tr.children[2];
  const w=t.parentElement; const pts=[];
  for(const s of [0,200,400,800,5000]){ window.scrollTo(s, window.scrollY); w.scrollLeft=s; window.dispatchEvent(new Event('scroll')); await sleep(150);
    pts.push({docX:Math.round(window.scrollX), wrapX:Math.round(w.scrollLeft), 名稱left:Math.round(c2.getBoundingClientRect().left*10)/10, 第3格left:Math.round(c3.getBoundingClientRect().left*10)/10}); }
  window.scrollTo(0,0); w.scrollLeft=0;
  const L=pts.map(p=>p.名稱left); return {pts:pts, 名稱散度:Math.round((Math.max(...L)-Math.min(...L))*10)/10,
     docScrollW:document.documentElement.scrollWidth, clientW:document.documentElement.clientWidth};}"""


def seg_uiA():
    P13.seg_banner(1, 1, 'uiA')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6001, 'b17uiA', src=stt['seed_db'])
    try:
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(srv.db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        out['model'] = {'id': mid, 'stage': sid, 'eolr': EOLR}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            top = {}
            for sg in SEGS:
                goto_edit(pg, srv, mid, sg)
                pts = []
                for frac in (0, 0.5, 1):
                    pg.evaluate("(f)=>window.scrollTo(0, Math.round((document.documentElement.scrollHeight-innerHeight)*f))", frac)
                    pg.wait_for_timeout(350)
                    pts.append(pg.evaluate(JS_TOP, {'ids': BTN5}))
                top[sg] = pts
                print('uiA top', sg, [x['五顆命中'] for x in pts], flush=True)
            out['頁首 四頁籤×三時點'] = top
            neg = {}
            for sg in SEGS:
                goto_edit(pg, srv, mid, sg)
                pg.add_style_tag(content='.top{z-index:5 !important}')
                pts = []
                for frac in (0, 0.5, 1):
                    pg.evaluate("(f)=>window.scrollTo(0, Math.round((document.documentElement.scrollHeight-innerHeight)*f))", frac)
                    pg.wait_for_timeout(350)
                    pts.append(pg.evaluate(JS_TOP, {'ids': BTN5}))
                neg[sg] = pts
            out['頁首 陰性對照 .top z-index 壓回 5'] = neg
            goto_edit(pg, srv, mid, 'cutting')
            out['組頭 1600'] = pg.evaluate(JS_GRP, {})
            # 補量:視窗窄到裁斷頁真的會橫捲(1600 那一趟若不捲,組頭那幾條是空的過)
            pg.set_viewport_size({'width': 1100, 'height': 1000})
            goto_edit(pg, srv, mid, 'cutting')
            out['組頭 1100 補量'] = pg.evaluate(JS_GRP, {})
            pg.set_viewport_size({'width': 1600, 'height': 1000})
            # 50-6 浮動欄頭
            fh = {}
            goto_edit(pg, srv, mid, 'cutting')
            fh['短表'] = pg.evaluate(JS_FH, {'step': 15, 'extra': [120, 153]})
            goto_edit(pg, srv, mid, 'cutting')
            fh['短表 拿掉 #floathead'] = pg.evaluate(JS_FH, {'step': 15, 'kill': True, 'extra': [120, 153]})
            for n in (3, 10, 30):
                goto_edit(pg, srv, mid, 'cutting')
                fh['長表 %d 列' % n] = pg.evaluate(JS_FH, {'step': 40, 'clone': n})
            goto_edit(pg, srv, mid, 'cutting')
            fh['長表 30 列 拿掉 #floathead'] = pg.evaluate(JS_FH, {'step': 40, 'clone': 30, 'kill': True})
            for sg in ('stitching', 'assembly', 'stf'):
                goto_edit(pg, srv, mid, sg)
                fh['harm ' + sg] = pg.evaluate("""()=>({maxScrollY:document.documentElement.scrollHeight-innerHeight,
                    表高:[...document.querySelectorAll('.ztwrap > table.zt')].map(t=>Math.round(t.getBoundingClientRect().height))})""")
            goto_edit(pg, srv, mid, 'cutting')
            fh['harm cutting'] = pg.evaluate("""()=>({maxScrollY:document.documentElement.scrollHeight-innerHeight,
                    表高:[...document.querySelectorAll('.ztwrap > table.zt')].map(t=>Math.round(t.getBoundingClientRect().height))})""")
            out['浮動欄頭'] = fh
            goto_edit(pg, srv, mid, 'cutting')
            out['戊 x auto / y clip'] = pg.evaluate(JS_OVF, {'css': '.ztwrap{overflow-x:auto !important;overflow-y:clip !important}'})
            out['戊 選別度 x clip / y clip'] = pg.evaluate(JS_OVF, {'css': '.ztwrap{overflow-x:clip !important;overflow-y:clip !important}'})
            goto_edit(pg, srv, mid, 'cutting')
            out['丙′ 對照組(不注入)'] = pg.evaluate(JS_SPREAD, {})
            goto_edit(pg, srv, mid, 'cutting')
            out['丙′ 注入 .ztwrap overflow visible'] = pg.evaluate(JS_SPREAD, {'css': '.ztwrap{overflow:visible !important}'})
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_uiA.json', out)
    return 0


JS_HEAD = r"""(a)=>{
  const vis=e=>{const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const res={};
  for(const id of ['who','whoami']){ const e=document.getElementById(id); if(!e){res[id]={節點:0}; continue;}
    const t=e.textContent; res[id]={節點:1, text:t, '(':t.split('(').length-1, ')':t.split(')').length-1, '（':t.split('（').length-1, '）':t.split('）').length-1,
      '_':t.split('_').length-1, role字面:['data_entry','read_only','manager','admin'].filter(k=>t.indexOf(k)>=0), 可見:vis(e)}; }
  const top=document.querySelector('.top')||document.querySelector('header')||document.querySelector('.hdr');
  res.頁首innerText含display_name = top&&a.dn ? (top.innerText.indexOf(a.dn)>=0) : null;
  res.頁首節點 = top?(top.tagName+'.'+top.className):null;
  return res;}"""

JS_LOCKNODES = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect(), c=getComputedStyle(e); return r.width>0&&r.height>0&&c.display!=='none'&&c.visibility!=='hidden';};
  const re=/設為鎖定版|^\W*解鎖\W*$|^\W*鎖定\W*$/;
  const all=[...document.querySelectorAll('button,a,li,[role=menuitem],[onclick],div,span')].filter(e=>{
     const t=(e.textContent||'').trim(); if(!re.test(t)) return false; return ![...e.children].some(c=>re.test((c.textContent||'').trim()));});
  return {節點:all.length, 看得到:all.filter(vis).length, 字:[...new Set(all.map(e=>(e.textContent||'').trim().slice(0,20)))],
          看得到的字:[...new Set(all.filter(vis).map(e=>(e.textContent||'').trim().slice(0,20)))]};}"""


def seg_uiR():
    P13.seg_banner(1, 1, 'uiR')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6002, 'b17uiR', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        hid = one(db, 'SELECT header_id FROM ob_articles WHERE model_id=? ORDER BY id LIMIT 1', mid)
        out['header_id'] = hid
        two = q(db, """SELECT o.model_id FROM ob_articles o JOIN model_ie_stage s ON s.model_id=o.model_id
                       JOIN model_ie_process p ON p.stage_id=s.id WHERE o.model_id IS NOT NULL
                       GROUP BY o.model_id HAVING COUNT(DISTINCT o.art)=2 ORDER BY o.model_id LIMIT 1""")
        m2 = list(two[0].values())[0] if two else None
        out['兩個 ART 的 model'] = m2
        if m2:
            out['分派 editor m2'] = mgr.call('POST', '/api/model/%d/assign' % m2, {'user_id': ed})[0]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            heads = {}
            for role in ('editor', 'manager', 'viewer', 'admin'):
                c2, p2 = P13.login_pg(br, srv, role)
                mm = p2.evaluate("async ()=>{const r=await fetch('/api/me'); return await r.json();}")
                dn = (mm.get('user') or mm).get('display_name') if isinstance(mm, dict) else None
                rr = {'display_name': dn}
                for path in ('/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR), '/ie-list', '/models', '/ie/reviews'):
                    p2.goto(srv.base + path, wait_until='domcontentloaded')
                    p2.wait_for_timeout(2500)
                    rr[path.split('?')[0]] = p2.evaluate(JS_HEAD, {'dn': dn})
                    if path.startswith('/ie-edit'):
                        p2.evaluate("""(dn)=>{const t=document.querySelector('.top'); if(t){const s=document.createElement('span'); s.id='who'; s.textContent='· '+dn; t.appendChild(s);}}""", dn)
                        rr['50-4 ④ 陰性對照 #who 寫回'] = p2.evaluate(JS_HEAD, {'dn': dn})
                    if path == '/ie/reviews':
                        p2.evaluate("(r)=>{const e=document.getElementById('whoami'); if(e) e.textContent=e.textContent+'（'+r+'）';}", (mm.get('user') or mm).get('role'))
                        rr['49-13 ④ 陰性對照 #whoami 寫回帶 role'] = p2.evaluate(JS_HEAD, {'dn': dn})
                if role in ('manager', 'admin'):
                    lk = {}
                    p2.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                    p2.wait_for_timeout(3000)
                    lk['/ie-list'] = p2.evaluate(JS_LOCKNODES)
                    cell = p2.locator('tr.mrow[data-model="%d"] td.mk' % mid)
                    if cell.count():
                        cell.first.click(button='right')
                        p2.wait_for_timeout(800)
                        lk['/ie-list 右鍵'] = p2.evaluate(JS_LOCKNODES)
                        lk['/ie-list 右鍵選單字'] = p2.evaluate("""()=>[...document.querySelectorAll('[class*=ctx] *, [id*=ctx] *, .menu *')].filter(e=>!e.children.length&&e.getBoundingClientRect().width>0).map(e=>(e.textContent||'').trim()).filter(Boolean).slice(0,30)""")
                    else:
                        lk['/ie-list 右鍵'] = '找不到 model %d 那一列' % mid
                    goto_edit(p2, srv, mid, 'cutting')
                    lk['/ie-edit'] = p2.evaluate(JS_LOCKNODES)
                    p2.goto(srv.base + '/ie/%d/detail' % hid, wait_until='domcontentloaded')
                    p2.wait_for_timeout(3500)
                    lk['/ie/<id>/detail'] = p2.evaluate(JS_LOCKNODES)
                    lk['/ie/<id>/detail 狀態'] = p2.evaluate("()=>({path:location.pathname, title:document.title})")
                    rr['51-1 鎖定節點'] = lk
                heads[role] = rr
                c2.close()
            out['頁首 四角色×四頁'] = heads
            # 51-2d / 51-2b(editor)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            r2d = {}
            if m2:
                goto_edit(pg, srv, m2, 'cutting')
                r2d['兩個 ART 的 model 編輯頁 含「共用這份 IE」'] = pg.evaluate("()=>document.body.innerText.split('共用這份 IE').length-1")
                r2d['兩個 ART 的 model 編輯頁 含「另有」'] = pg.evaluate("()=>document.body.innerText.split('另有').length-1")
            goto_edit(pg, srv, mid, 'cutting')
            r2d['一個 ART 的 model 編輯頁 含「共用這份 IE」'] = pg.evaluate("()=>document.body.innerText.split('共用這份 IE').length-1")
            out['51-2d'] = r2d
            r2b = {}
            if m2:
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_timeout(3500)
                r2b['ie-list 該 model 的 tr.mrow 數'] = pg.evaluate("(m)=>document.querySelectorAll('tr.mrow[data-model=\"'+m+'\"]').length", m2)
                r2b['ie-list 該 model 的 ART 格'] = pg.evaluate("(m)=>[...document.querySelectorAll('tr.mrow[data-model=\"'+m+'\"] td.arts-cell')].map(td=>(td.innerText||'').split(/\\s+/).filter(Boolean).length)", m2)
                vals = []
                n = r2b['ie-list 該 model 的 tr.mrow 數']
                for i in range(min(n, 2)):
                    pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                    pg.wait_for_timeout(3500)
                    pg.locator('tr.mrow[data-model="%d"] td.mk' % m2).nth(i).dblclick()
                    pg.wait_for_timeout(4000)
                    vals.append({'url': pg.evaluate("()=>location.search"),
                                 'cells': pg.evaluate("()=>[...document.querySelectorAll('#grid input, #grid select')].map(e=>e.value)")})
                r2b['逐列進編輯頁'] = [{'url': v['url'], '格數': len(v['cells'])} for v in vals]
                r2b['兩次同一格逐格相同'] = (len(vals) == 2 and vals[0]['cells'] == vals[1]['cells']) if len(vals) == 2 else None
            out['51-2b'] = r2b
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_uiR.json', out)
    return 0


JS_RANGE = r"""()=>{
  const res={};
  const labs=[...document.querySelectorAll('#panel-hist table.hist .st')]; const btns=[...document.querySelectorAll('#panel-hist table.hist td button')].filter(b=>(b.textContent||'').trim()==='反審核');
  const lines=e=>{let mx=0; e.childNodes.forEach(n=>{if(n.nodeType===3&&n.textContent.trim()){const r=document.createRange(); r.selectNodeContents(n); mx=Math.max(mx,r.getClientRects().length);}}); return mx;};
  const g={};
  labs.forEach(e=>{const k=(e.textContent||'').trim(); (g[k]=g[k]||[]).push(e);});
  g['反審核(鈕)']=btns;
  for(const k of Object.keys(g)){ const es=g[k]; res[k]={出現:es.length, 行數:[...new Set(es.map(lines))], 溢出:es.filter(e=>e.scrollWidth>e.clientWidth).length,
     寬:es.length?Math.round(es[0].getBoundingClientRect().width*10)/10:null}; }
  const t=document.querySelector('#panel-hist table.hist'); const c=t?t.parentElement:null;
  res.表寬=t?Math.round(t.getBoundingClientRect().width):null; res.容器寬=c?Math.round(c.clientWidth):null;
  res.doc橫捲=document.documentElement.scrollWidth>document.documentElement.clientWidth;
  res.列數=t?t.querySelectorAll('tbody tr').length:null;
  return res;}"""


def seg_uiV():
    P13.seg_banner(1, 1, 'uiV')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6003, 'b17uiV', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr, ce = Client(srv, 'manager'), None
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor'] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        ce = Client(srv, 'editor')
        R = 'B17駁回原因' + P13.PW[:4]
        log = {}

        def submit(tag):
            st, j = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
            log[tag + ' 送審'] = [st, (j or {}).get('ok'), (j or {}).get('error')]
            st, qj = mgr.call('GET', '/api/ie/review/queue')
            ids = [rv.get('id') for rv in (qj.get('reviews') or []) if str(rv.get('model_stage_id')) == str(sid)]
            return ids

        ids = submit('1')
        log['1 駁回'] = [mgr.call('POST', '/api/ie/review/%s/reject' % i, {'reason': R})[0] for i in ids]
        ids = submit('2')
        st, j = ce.call('POST', '/api/model/%d/review/withdraw' % mid, {})
        log['2 撤回'] = [st, (j or {}).get('ok')]
        ids = submit('3')
        log['3 通過'] = [(lambda r: [r[0], (r[1] or {}).get('ok'), (r[1] or {}).get('need_lock_confirm')])(mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})) for i in ids]
        out['造審核記錄'] = log
        out['庫 通過後'] = {'is_approved': one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', sid),
                          'approved 列': q(db, 'SELECT eolr, stage_id, art IS NOT NULL FROM model_ie_stage_approved WHERE model_id=?', mid),
                          'ie_review 狀態': q(db, 'SELECT status, COUNT(*) FROM ie_review WHERE model_stage_id=? GROUP BY status', sid)}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'manager')
            goto_edit(pg, srv, mid, 'cutting')
            out['51-1 manager 核准後 /ie-edit'] = pg.evaluate("""()=>{const t=document.body.innerText; return {'已核准鎖定':t.split('已核准鎖定').length-1, '鎖定版':t.split('鎖定版').length-1,
                 banner:[...document.querySelectorAll('[id*=lock],[class*=lock],[id*=banner],[class*=banner]')].filter(e=>e.getBoundingClientRect().width>0).map(e=>(e.innerText||'').trim().slice(0,40)).filter(Boolean).slice(0,5)};}""")
            P = P13.Client  # noqa
            pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            pg.click('#tab-hist')
            pg.wait_for_timeout(1500)
            out['49-14 第一趟(三種標籤 + 反審核鈕)'] = pg.evaluate(JS_RANGE)
            # 51-6 真畫面按【反審核】
            rid = q(db, "SELECT id FROM ie_review WHERE model_stage_id=? AND status='approved' ORDER BY id DESC", sid)
            rid = list(rid[0].values())[0] if rid else None
            r6 = {'rid': rid, '按之前 is_approved': one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', sid),
                  '按之前 approved 列數': one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)}
            b = pg.locator('#btn-unapprove-%s' % rid) if rid else None
            if b is not None and b.count():
                b.first.click()
                pg.wait_for_selector('#atlas-dlg-ok', timeout=15000)
                pg.click('#atlas-dlg-ok')
                pg.wait_for_timeout(3000)
                for _ in range(2):
                    if pg.locator('#atlas-dlg-ok').count():
                        pg.click('#atlas-dlg-ok')
                        pg.wait_for_timeout(1500)
                r6['按了'] = True
            else:
                r6['按了'] = '找不到 #btn-unapprove-%s' % rid
            r6['按之後 is_approved'] = one(db, 'SELECT is_approved FROM model_ie_stage WHERE id=?', sid)
            r6['按之後 approved 列數'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
            r6['按之後 ie_review 狀態'] = q(db, 'SELECT status, COUNT(*) FROM ie_review WHERE model_stage_id=? GROUP BY status', sid)
            goto_edit(pg, srv, mid, 'cutting')
            r6['按之後 /ie-edit 已核准鎖定'] = pg.evaluate("()=>document.body.innerText.split('已核准鎖定').length-1")
            out['51-6'] = r6
            # 再送一筆、再核准 ⇒ 審核記錄四種都有
            ids = submit('4')
            log['4 通過'] = [mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})[0] for i in ids]
            pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            pg.click('#tab-hist')
            pg.wait_for_timeout(1500)
            out['49-14 ① ② ③'] = pg.evaluate(JS_RANGE)
            out['49-14 ③ 駁回原因看得到'] = pg.evaluate("(r)=>{const td=[...document.querySelectorAll('#panel-hist table.hist td')].find(t=>(t.textContent||'').indexOf(r)>=0); return td?{原文在:true, 寬:Math.round(td.getBoundingClientRect().width)}:{原文在:false};}", R)
            pg.add_style_tag(content='.st{white-space:normal !important} table.hist td button{white-space:normal !important}')
            pg.wait_for_timeout(500)
            out['49-14 ④⑤ 注入 white-space normal(兩條都改回)'] = pg.evaluate(JS_RANGE)
            pg.goto(srv.base + '/ie/reviews', wait_until='networkidle')
            pg.wait_for_timeout(1500)
            pg.click('#tab-hist')
            pg.wait_for_timeout(1500)
            pg.add_style_tag(content='.st{white-space:normal !important}')
            pg.wait_for_timeout(500)
            out['49-14 ⑤ 只改 .st'] = pg.evaluate(JS_RANGE)
            ctx.close()
            br.close()
        out['造審核記錄'] = log
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_uiV.json', out)
    return 0


def seg_q2():
    P13.seg_banner(1, 1, 'q2')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    tmp = os.path.join(BOX, 'b17_q2_tmp')
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, TEMP=tmp, TMP=tmp, SMARTPN_TEST_OUT=tmp, ATLAS_TEST_PORT='6004', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    env.pop('ATLAS_DB', None)
    t0 = time.time()
    r = subprocess.run([sys.executable, os.path.join(stt['root'], 'flask_backend', 'tests', 'test_q2_five.py')], cwd=os.path.join(stt['root'], 'flask_backend'),
                       env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=1500)
    txt = r.stdout + r.stderr
    out['rc'] = r.returncode
    out['sec'] = round(time.time() - t0, 1)
    out['R9-5a 那幾行'] = [ln for ln in txt.split('\n') if 'R9-5a' in ln][:6]
    out['tail'] = txt[-3000:]
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_q2.json', out)
    return 0


def seg_api6():
    """51-6 沿用功能 34【驗收】①:按【反審核】⇒ 200 且 unlocked 1 / unapproved_review_id → ie_stage.is_approved → 0(不開瀏覽器)。"""
    P13.seg_banner(1, 1, 'api6')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6005, 'b17api6', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        ce = Client(srv, 'editor')
        hids = [list(r.values())[0] for r in q(db, 'SELECT header_id FROM ob_articles WHERE model_id=?', mid)]
        out['送審'] = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})[0]
        ids = [rv.get('id') for rv in (mgr.call('GET', '/api/ie/review/queue')[1].get('reviews') or []) if str(rv.get('model_stage_id')) == str(sid)]
        out['通過'] = [(lambda r: [r[0], {k: (r[1] or {}).get(k) for k in ('ok', 'locked', 'review_id', 'stage_id', 'eolrs')}])(mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})) for i in ids]
        qm = ','.join('?' * len(hids)) or 'NULL'
        out['通過後 ie_stage.is_approved'] = q(db, 'SELECT header_id, is_approved FROM ie_stage WHERE header_id IN (%s)' % qm, *hids)
        out['通過後 model_ie_stage_approved'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
        rid = ids[0] if ids else None
        st, j = mgr.call('POST', '/api/ie/review/%s/unapprove' % rid, {}) if rid else (None, {})
        out['反審核'] = [st, {k: (j or {}).get(k) for k in ('ok', 'unlocked', 'unapproved_review_id', 'error')}, sorted((j or {}).keys())]
        out['反審核後 ie_stage.is_approved'] = q(db, 'SELECT header_id, is_approved FROM ie_stage WHERE header_id IN (%s)' % qm, *hids)
        out['反審核後 model_ie_stage_approved'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
        out['反審核後 ie_review 狀態'] = q(db, 'SELECT status, COUNT(*) n FROM ie_review WHERE model_stage_id=? GROUP BY status', sid)
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_api6.json', out)
    return 0


def seg_c2():
    """補量 50-6 二 丙′:1600 寬裁斷表不橫捲(doc 寬 = 視窗寬)⇒ 散度恆 0、量不到;改 1100 寬(那一張 .ztwrap 會橫捲 384 px)各量一次。"""
    P13.seg_banner(1, 1, 'c2')
    stt = P13.state()
    out = {'5140 sha 開場': P13.live_sha()}
    srv = Srv(stt['root'], 6006, 'b17c2', src=stt['seed_db'])
    try:
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(srv.db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.set_viewport_size({'width': 1100, 'height': 1000})
            goto_edit(pg, srv, mid, 'cutting')
            out['1100 丙′ 對照組(不注入)'] = pg.evaluate(JS_SPREAD, {})
            goto_edit(pg, srv, mid, 'cutting')
            out['1100 丙′ 注入 .ztwrap overflow visible'] = pg.evaluate(JS_SPREAD, {'css': '.ztwrap{overflow:visible !important}'})
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b17_c2.json', out)
    return 0


if __name__ == '__main__':
    sys.exit({'uiA': seg_uiA, 'uiR': seg_uiR, 'uiV': seg_uiV, 'q2': seg_q2, 'api6': seg_api6, 'c2': seg_c2}[sys.argv[1]]())
