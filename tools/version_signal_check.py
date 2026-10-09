# -*- coding: utf-8 -*-
"""關掉假的更新訊號(規格 20261009_129台帳與可見性 / 工具列按鈕與更新鈕 條 11)自驗。
  /api/system/version_status 不再走 GitHub:
    ① 共享連得到、有新包      → can_update=True、up_to_date=False
    ② 共享連得到、沒有新包    → can_update=False、up_to_date=True
    ③ 共享連不到 / 認證被拒   → reachable=False、up_to_date=None(★不是 False)、can_update=False
    ④ 真的指向一個不存在的 UNC → 走真實 scan():reachable=False
    ⑤ 三個舊頁(ds03 / ie_interface / ie_cell_detail)的前端判斷:無法判斷 ⇒ 不再顯示「有新版本」(靜態讀碼 + 在瀏覽器裡實跑)
  只讀、不寫庫、不連 GitHub;④ 只對一個不存在的位址做連線嘗試。"""
import os, sys, json, tempfile, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
os.environ.setdefault('ATLAS_DB', os.path.join(tempfile.gettempdir(), '_vs_check.db'))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
RES = []


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:300]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:300]))


import update_key  # noqa: E402
import app as A  # noqa: E402


def call_with(status):
    old = update_key.status
    update_key.status = lambda: status
    oldreq = A._require_manager
    A._require_manager = lambda: None
    try:
        with A.app.test_request_context('/api/system/version_status'):
            r = A.system_version_status()
            return r.get_json()
    finally:
        update_key.status = old
        A._require_manager = oldreq


base = {'ok': True, 'current': 11, 'running': False, 'latest': None}
j = call_with(dict(base, reachable=True, reach_code=None, available={'batch': 12}))
ck('V1', '共享有新包 → can_update=True、up_to_date=False(真的有新版)', j['can_update'] is True and j['up_to_date'] is False, j)
j = call_with(dict(base, reachable=True, reach_code=None, available=None))
ck('V2', '共享沒有新包 → can_update=False、up_to_date=True', j['can_update'] is False and j['up_to_date'] is True, j)
for code in ('E-UPD-01', 'E-UPD-02'):
    j = call_with(dict(base, reachable=False, reach_code=code, available=None))
    ck('V3-' + code, '共享連不到(%s)→ reachable=False、up_to_date=None(不是 False)、can_update=False、訊息「連不到更新路徑」' % code,
       j['reachable'] is False and j['up_to_date'] is None and j['can_update'] is False and j['message'] == '連不到更新路徑', j)
# ④ 真實 scan():設定檔指向不存在的 UNC
tmp = os.path.join(tempfile.gettempdir(), '_vs_conf.json')
json.dump({'unc': '\\\\127.0.0.1\\no_such_share_xyz\\IE_update'}, open(tmp, 'w'))
oc = update_key.CONF
update_key.CONF = tmp
try:
    st = update_key.status()
finally:
    update_key.CONF = oc
ck('V4', '真的指向不存在的 UNC:status() reachable=False、available=None、reach_code 為 E-UPD-01 或 E-UPD-02', st['reachable'] is False and st['available'] is None and st['reach_code'] in ('E-UPD-01', 'E-UPD-02'), st)
# ⑤ 舊頁前端
bad = []
for f in ('ds03_ob_interface.html', 'ie_interface.html', 'ie_cell_detail.html'):
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    m = re.search(r"async function checkVersionStatus\(\)\{.*?\n\}\n", t, re.S)
    body = m.group(0) if m else ''
    if 'd.up_to_date)' in body or "else {\n      btn.textContent = '有新版本" in body.replace('\r', ''):
        bad.append(f)
    if "d.reachable===false" not in body or "d.can_update===true" not in body:
        bad.append(f + '(沒有新判斷)')
ck('V5', '三個舊頁:不再有「if(up_to_date) … else 有新版本」,改成 reachable / can_update 判斷', not bad, bad)
# ⑤b 在 Node 之類沒有;用 Playwright 實跑函式本體(各狀態 → 按鈕長相)
try:
    from playwright.sync_api import sync_playwright
    body = re.search(r"async function checkVersionStatus\(\)\{.*?\n\}\n", open(os.path.join(ROOT, 'ie_interface.html'), encoding='utf-8').read(), re.S).group(0)
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content('<button id="btn-update" style="display:none"></button>')
        out = {}
        for nm, d in (('連不到', {'ok': True, 'reachable': False, 'up_to_date': None, 'can_update': False}),
                      ('有新版', {'ok': True, 'reachable': True, 'up_to_date': False, 'can_update': True}),
                      ('最新', {'ok': True, 'reachable': True, 'up_to_date': True, 'can_update': False}),
                      ('欄位缺(舊後端/讀不到)', {'ok': True})):
            pg.evaluate("d=>{window.fetch=()=>Promise.resolve({json:()=>Promise.resolve(d)})}", d)
            pg.evaluate("()=>{const b=document.getElementById('btn-update');b.style.display='none';b.textContent='';b.disabled=false}")
            pg.evaluate("async()=>{" + body.replace('async function checkVersionStatus(){', '', 1).rsplit('}', 1)[0] + "}")
            out[nm] = pg.evaluate("()=>{const b=document.getElementById('btn-update');return [b.style.display,b.textContent,b.disabled]}")
        b.close()
    ck('V5b', '實跑:連不到 → 灰且 disabled「連不到更新路徑」;有新版 → 橘;最新 → 灰;★欄位缺 → 鈕藏起來,不顯示有新版本',
       out['連不到'][2] is True and '連不到' in out['連不到'][1] and '有新版本' in out['有新版'][1] and out['最新'][1] == '已是最新' and out['欄位缺(舊後端/讀不到)'][0] == 'none' and '有新版本' not in out['欄位缺(舊後端/讀不到)'][1], out)
except Exception as e:
    ck('V5b', '實跑舊頁判斷', False, repr(e)[:200])
bad = [r for r in RES if not r[2]]
print('\n假更新訊號自驗:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
