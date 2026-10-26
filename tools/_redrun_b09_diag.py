# -*- coding: utf-8 -*-
"""第 9 批診斷(只量、不判):
  A  第 81 條 ①② 那一刀(th 固定定位蓋頁首)為什麼沒造上去:樹複本 + 那條 CSS,沙盒站 editor 真瀏覽器,
     量選擇器命中幾顆 th、computed position / z-index / rect、#btn-back 中心點打到誰、th 的祖先誰成了堆疊脈絡
  B  第 82 條 q2 基線為什麼沒走到 R9-5a:HEAD 樹複本 test_q2_five.py 原樣跑(環境同 probe seg_q2),印含 R9 的每一行
落檔 / 站 / 樹全在 沙盒\\redrun\\b09\\diag\\。用法:python tools\\_redrun_b09_diag.py <A|B>
"""
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R   # noqa: E402
import redrun_b09 as T      # noqa: E402
import acc_032_recheck_b13_probe as P13   # noqa: E402

D = T.box('diag')
os.makedirs(D, exist_ok=True)
P13.BOX = D
ST = json.load(io.open(os.path.join(T.box('seed_base'), 'b13_state.json'), encoding='utf-8'))

JS = r"""(sel)=>{
  const ths=[...document.querySelectorAll(sel)];
  const z=e=>getComputedStyle(e).zIndex;
  const anc=e=>{const o=[]; let p=e.parentElement; while(p){const c=getComputedStyle(p); if(c.zIndex!=='auto'||c.transform!=='none'||c.contain!=='none'||c.isolation==='isolate'||parseFloat(c.opacity)<1||c.willChange!=='auto'||c.filter!=='none') o.push(p.tagName+'#'+p.id+'.'+p.className+' z='+c.zIndex+' pos='+c.position+' tf='+c.transform+' ct='+c.contain); p=p.parentElement;} return o;};
  const b=document.getElementById('btn-back'); const r=b.getBoundingClientRect(); const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);
  return {命中th數:ths.length, 前三:ths.slice(0,3).map(t=>{const c=getComputedStyle(t), q=t.getBoundingClientRect(); return {cls:t.className, text:(t.textContent||'').slice(0,12), pos:c.position, z:c.zIndex, disp:c.display, rect:[q.left,q.top,q.width,q.height], 堆疊祖先:anc(t)};}),
          btnBack:[r.left,r.top,r.width,r.height], 打中:hit?(hit.tagName+'.'+hit.className):null, topH:getComputedStyle(document.documentElement).getPropertyValue('--top-h'),
          樣式表含那條:[...document.querySelectorAll('style')].some(s=>s.textContent.indexOf('th:first-child{position:fixed')>=0)};}"""


def part_a():
    t = R.tree('b09_diag_a')
    T.css(T.TH_BTN)(t)
    srv = P13.Srv(t, 6091, 'diagA', src=ST['seed_db'])
    try:
        mid, sid = ST['nm']
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(6000)
            r = pg.evaluate(JS, '#grid table.zt thead tr:first-child th:first-child')
            print(json.dumps(r, ensure_ascii=False, indent=1))
            for sel in ('#grid table.zt', '#grid table.zt thead', '#grid table.zt thead tr', '#grid table.zt thead th',
                        '#grid table.zt thead tr.hdr1 th', '#grid table.zt thead tr.hdr2 th.frz-1', '#grid table.zt thead tr > th:first-child'):
                print(sel, pg.evaluate('(s)=>document.querySelectorAll(s).length', sel))
            print(pg.evaluate("()=>{const t=document.querySelector('#grid table.zt thead'); return t?t.innerHTML.slice(0,400):null;}"))
            br.close()
    finally:
        srv.stop()
        T.cleanup(t)


def part_b():
    t = R.tree('b09_diag_b')
    tmp = os.path.join(D, 'q2_tmp')
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, TEMP=tmp, TMP=tmp, SMARTPN_TEST_OUT=tmp, ATLAS_TEST_PORT='6004', PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    env.pop('ATLAS_DB', None)
    r = subprocess.run([sys.executable, os.path.join(t, 'flask_backend', 'tests', 'test_q2_five.py')], cwd=os.path.join(t, 'flask_backend'),
                       env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=1500)
    txt = r.stdout + r.stderr
    print('rc', r.returncode)
    for ln in txt.split('\n'):
        if 'R9' in ln or 'Error' in ln or 'Traceback' in ln:
            print(ln[:400])
    T.cleanup(t)


if __name__ == '__main__':
    {'A': part_a, 'B': part_b}[sys.argv[1]]()
