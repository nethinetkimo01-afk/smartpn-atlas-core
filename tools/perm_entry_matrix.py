# -*- coding: utf-8 -*-
"""權限總表第三節·第三層「入口節點數」逐頁逐角色實測(中樞 2026-10-14 夜)。
九頁 × 五角色(admin / manager / editor / viewer / agent),在【演練複本】上開真瀏覽器逐一登入,
列舉頁面上所有「會觸發寫入端點」的節點(從事件屬性、addEventListener、委派監聽、函式呼叫鏈解出 /api/ 字面量,
再對照全寫入端點表 tools/_write_endpoints.json 的角色閘動態結果),逐列數:
  n   = 節點在 DOM 裡的數量(「從 DOM 拿掉」的標準,見 tools/entry_check.py)
  vis = 其中看得見且可操作(非 display:none、非 disabled/readonly)的數量
「不可」的角色(該端點對該角色回 403)n 必須為 0;同頁同端點要有至少一個「可」的角色 n>0 當對照組。
不符一律列清單,本腳本不改任何程式。截圖逐頁逐角色存證。
用法:python tools\\perm_entry_matrix.py
"""
import json
import os
import re
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = os.environ.get('PERM_OUT') or r'D:\smartpn-datacenter\DC\5_產出\更新包\權限第三層_入口節點_20261014'
os.makedirs(OUT, exist_ok=True)
PW = 'sim2026'
NEWPW = 'Perm-Own-2026x'
AGPW = 'sim2026xx'
ROLES = [('admin', 'admin'), ('manager', 'manager'), ('editor', 'data_entry'), ('viewer', 'read_only'), ('agent', 'agent')]
JKEY = {'admin': 'adm', 'manager': 'mgr', 'editor': 'ed', 'viewer': 'vw', 'agent': 'ag'}
PAGES = [('ds04', '/ds04'), ('bianche', '/bianche'), ('ds03', '/ds03'), ('ie_detail', '/ie/{H}'), ('models', '/models'),
         ('ie_interface', '/ie'), ('eolr_settings', '/eolr-settings'), ('ie_cell_detail', '/ie/{H}/detail'), ('ie_list', '/ie-list')]

INIT = r"""
(()=>{const o=EventTarget.prototype.addEventListener;
EventTarget.prototype.addEventListener=function(t,f,op){try{if(typeof f==='function'){(this.__hs=this.__hs||[]).push(String(f));}
else if(f&&typeof f.handleEvent==='function'){(this.__hs=this.__hs||[]).push(String(f.handleEvent));}}catch(e){}return o.call(this,t,f,op);};})();
"""

ENUM = r"""
(routes)=>{
 const rx=routes.map(([rule,meths])=>[rule,new RegExp('^'+rule.replace(/[.+*?^$()|\\]/g,'\\$&').replace(/<[^>]+>/g,'[^/]+')+'$'),meths.includes('GET')]);
 const WM=/method\s*[:=]\s*['"`](?:POST|PUT|DELETE|PATCH)|\(\s*['"`](?:POST|PUT|DELETE|PATCH)['"`]/i;
 const scripts=[...document.scripts].filter(s=>!s.src).map(s=>s.textContent).join('\n');
 // 函式本體表(含 const f = ()=>{} 與 function f(){}):大括號配對取本體
 const defs=Object.create(null);
 const re=/(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\s*)?\([^)]*\)\s*(?:=>)?\s*\{|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?[A-Za-z_$][\w$]*\s*=>\s*\{/g;
 let m;
 while((m=re.exec(scripts))){const name=m[1]||m[2]||m[3];let i=re.lastIndex,d=1;
   while(i<scripts.length&&d>0){const ch=scripts[i++];if(ch==='{')d++;else if(ch==='}')d--;}
   if(!defs[name])defs[name]=scripts.slice(m.index,i);}
 function lits(src){const out=[];const r=/\/api\/[^'"`\s)]*/g;let x;while((x=r.exec(src))){let w=src.slice(x.index,x.index+420);const k=w.indexOf('/api/',6);if(k>0)w=w.slice(0,k);out.push([x[0],w]);}return out;}
 function match(lit,win){const sure=[],unsure=[];
   let l=lit.replace(/\?.*$/,'').replace(/\$\{[^}]*\}/g,'x');
   const wm=WM.test(win);
   for(const [rule,r,hasGet] of rx){if(r.test(l)&&(!hasGet||wm))sure.push(rule);}
   if(!sure.length&&(l.endsWith('/')||/[^\/]$/.test(l))&&wm){for(const [rule] of rx){if(rule.startsWith(l.replace(/x$/,'')))unsure.push(rule);}}
   return [sure,unsure];}
 const memo=Object.create(null);
 function fnSet(name,seen){ // 名稱 → {sure:Set,unsure:Set}
   if(memo[name])return memo[name]; if(seen.has(name))return {sure:new Set(),unsure:new Set()};
   seen.add(name); const res={sure:new Set(),unsure:new Set()};
   const body=defs[name]|| (Object.prototype.hasOwnProperty.call(window,name)&&typeof window[name]==='function'&&String(window[name]).indexOf('[native code]')<0?String(window[name]):'');
   addSrc(body,res,seen,name); memo[name]=res; return res;}
 function addSrc(src,res,seen,self){
   for(const [l,wn] of lits(src)){const [s,u]=match(l,wn);s.forEach(v=>res.sure.add(v));u.forEach(v=>res.unsure.add(v));}
   const nsrc=src.replace(/'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`/g,'""');   // 掃呼叫時略過字串/範本內容(HTML 範本裡的 onclick="fn()" 不是這支函式在呼叫)
   const cr=/\b([A-Za-z_$][\w$]*)\s*\(/g;let c;const names=new Set();
   while((c=cr.exec(nsrc))){if(c[1]!==self&&(defs[c[1]]||(Object.prototype.hasOwnProperty.call(window,c[1])&&typeof window[c[1]]==='function')))names.add(c[1]);}
   for(const n of names){const r=fnSet(n,seen);r.sure.forEach(v=>res.sure.add(v));r.unsure.forEach(v=>res.unsure.add(v));}}
 const pageSrc=(el)=>{let s='';for(const a of el.attributes){if(/^on/i.test(a.name))s+=' '+a.value;}
   if(el.__hs)s+=' '+el.__hs.join(' ');for(const p of ['onclick','onchange','oninput','onsubmit','ondblclick']){if(typeof el[p]==='function')s+=' '+String(el[p]);}return s;};
 const out=[];
 const all=[...document.querySelectorAll('*')];
 const tokens=(el)=>{const t=[];if(el.id)t.push(el.id);el.classList.forEach(c=>t.push(c));for(const k in el.dataset){t.push(String(el.dataset[k]));}return t.filter(x=>x&&x.length>1);};
 for(const el of all){
   let src=pageSrc(el); let deleg='';
   // 委派:祖先(含 document/window)的監聽碼若提到本節點的 id/class/data 值
   const tk=tokens(el); if(tk.length||['BUTTON','A','INPUT','SELECT','TEXTAREA'].includes(el.tagName)){
     let a=el.parentElement;const anc=[];while(a){anc.push(a);a=a.parentElement;}anc.push(document,window);
     for(const x of anc){if(x.__hs){const hs=x.__hs.join(' ');if(tk.some(t=>hs.includes(t)))deleg+=' '+hs;}}
     const f=el.closest('form');if(f)deleg+=' '+pageSrc(f);}
   src+=deleg; if(!src.trim())continue;
   const res={sure:new Set(),unsure:new Set()};addSrc(src,res,new Set(),'');
   if(!res.sure.size&&!res.unsure.size)continue;
   const cs=getComputedStyle(el),rc=el.getBoundingClientRect();
   const vis=el.isConnected&&cs.visibility!=='hidden'&&cs.display!=='none'&&rc.width>0&&rc.height>0;
   const dis=!!(el.disabled||el.readOnly||el.getAttribute('aria-disabled')==='true');
   out.push({tag:el.tagName,id:el.id||'',cls:[...el.classList].slice(0,3).join('.'),text:(el.innerText||el.value||el.title||'').trim().slice(0,30),
             vis:vis,dis:dis,on:(el.getAttribute('onclick')||el.getAttribute('onchange')||el.getAttribute('oninput')||el.getAttribute('ondblclick')||'').slice(0,110),sure:[...res.sure],unsure:[...res.unsure].slice(0,12)});
   if(out.length>6000)break;
 }
 return out;
}
"""


def write_routes():
    code = ("import sys,os,json;sys.path.insert(0,%r);os.environ['ATLAS_DB']=%r;from app import app;"
            "print('@@'+json.dumps([[str(r.rule),sorted(r.methods)] for r in app.url_map.iter_rules() if r.methods&{'POST','PUT','DELETE','PATCH'}]))")
    return code


def main():
    ep = json.load(open(os.path.join(HERE, '_write_endpoints.json'), encoding='utf-8'))
    # 端點 → 各角色是否被角色閘擋(dynamic 結果:全部為 401/403 = 不可;SKIPPED 字串 = 未實打)
    gate = {}
    for e in ep:
        d = e.get('dynamic')
        if isinstance(d, dict):
            gate[e['path']] = {r: (all(x in (401, 403) for x in d[JKEY[r]]) if isinstance(d.get(JKEY[r]), list) else None) for r, _ in ROLES}
        else:
            gate[e['path']] = {r: None for r, _ in ROLES}
    with Rehearsal() as rh, sync_playwright() as p:
        base = rh.base
        # 取全寫入端點(Flask 實際路由,對照 json 是否同步)
        rr = subprocess.run([sys.executable, '-c', write_routes() % (os.path.join(ROOT, 'flask_backend'), rh.db)], capture_output=True, encoding='utf-8', errors='replace', timeout=120)
        routes = json.loads([l for l in rr.stdout.splitlines() if l.startswith('@@')][-1][2:])
        rules = sorted({r[0] for r in routes})
        missing = [r for r in rules if r not in gate]
        print('Flask 寫入路由 %d 條;json 動態表 %d 條;json 缺 %d 條:%s' % (len(rules), len(gate), len(missing), missing[:10]))
        import sqlite3
        c = sqlite3.connect(rh.db)
        hid = c.execute("SELECT a.header_id FROM ie_assignments a JOIN sys_users u ON u.id=a.user_id WHERE u.username='editor' ORDER BY a.header_id LIMIT 1").fetchone()[0]
        c.close()
        br = p.chromium.launch()

        def login(user, pw):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.dismiss())
            pg.add_init_script(INIT)
            pg.goto(base + '/login')
            pg.locator('#username').fill(user)
            pg.locator('#password').fill(pw)
            pg.keyboard.press('Enter')
            pg.wait_for_function("()=>!location.pathname.startsWith('/login')", timeout=30000)
            pg.wait_for_load_state('networkidle')
            return pg

        def api(pg, m, path, body=None):
            return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
              let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [m, path, body])
        # agent 帳號(admin 建)
        pa = login('admin', PW)
        if '/change-password' in pa.url:
            api(pa, 'POST', '/api/me/password', {'old_password': PW, 'new_password': NEWPW})
        pw_of = {'admin': PW, 'manager': PW, 'editor': PW, 'viewer': PW}
        ra = api(pa, 'POST', '/api/users', {'username': 'agent', 'display_name': 'PermAgent', 'role': 'agent', 'password': AGPW})
        print('建 agent:', ra['s'], str(ra['j'])[:120])
        # 把所有帳號的強制改密旗標清掉(只在演練複本),才能直接登入看頁面
        c = sqlite3.connect(rh.db)
        c.execute('UPDATE sys_users SET must_change_password=0')
        c.commit()
        c.close()
        pa.close()
        pw_of['agent'] = AGPW
        result = {}
        for role, _ in ROLES:
            pg = login(role, pw_of[role])
            me = api(pg, 'GET', '/api/me')
            real = (me['j'] or {}).get('user', {}).get('role')
            for name, path in PAGES:
                url = base + path.replace('{H}', str(hid))
                pg.unsubscribe = None
                resp = pg.goto(url, wait_until='domcontentloaded')
                try:
                    pg.wait_for_load_state('networkidle', timeout=15000)
                except Exception:
                    pass
                pg.wait_for_timeout(2500)
                st = resp.status if resp else None
                final = pg.url.replace(base, '')
                try:
                    nodes = pg.evaluate(ENUM, routes)
                except Exception as e:
                    nodes = []
                    print('!! 列舉失敗', role, name, str(e)[:200])
                shot = os.path.join(OUT, '%s_%s.png' % (name, role))
                pg.screenshot(path=shot, full_page=False)
                body = ''
                try:
                    body = pg.inner_text('body')[:60].replace('\n', ' ')
                except Exception:
                    pass
                result.setdefault(name, {})[role] = {'status': st, 'final': final, 'real_role': real, 'body': body, 'nodes': nodes}
                print('  %-14s %-8s HTTP %s → %s  寫入入口候選節點 %d' % (name, role, st, final, len(nodes)))
            pg.close()
        br.close()
        rh_hid = hid
    json.dump({'hid': rh_hid, 'gate': gate, 'result': result}, open(os.path.join(OUT, 'raw.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('raw.json 已存;分析請跑 tools\\perm_entry_report.py')


if __name__ == '__main__':
    main()
