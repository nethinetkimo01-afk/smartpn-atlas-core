# -*- coding: utf-8 -*-
"""逐頁掃描畫面上所有可互動元素 → JSON(給 既有功能清單.md 用)。只讀,不按任何會寫資料的鈕。"""
# ★【作廢 2026-10-12】夜間工單 20261012 第三項:本檔依附 2026-10-08『5140 模擬資料』(GD-M3 / GD-M4 / SIM-* 與固定 model_id、版本號);
#   該批模擬資料已依清單清掉、5140 已清空重匯(Model 欄全空、無 GD-/SIM- 鞋型)⇒ 前提不存在,不是缺陷。
#   預設不跑(印 [作廢]、不計綠紅);不刪檔、斷言一字未改。要看舊行為:環境變數 ATLAS_LEGACY_SIMDATA=1(需先自行放回模擬資料)。
import os as _os, sys as _sys
if _os.environ.get('ATLAS_LEGACY_SIMDATA') != '1':
    print('[作廢] %s:依附已清掉的 2026-10-08 模擬資料(GD-/SIM- 鞋型與固定 id),不跑、不計綠紅。' % _os.path.basename(__file__))
    _sys.exit(0)
import re, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
from _live_guard import resolve_base      # 回歸不得跑在活的 5140 上:自動起隔離複本
BASE = resolve_base(None)

JS_ELEMS = r"""
() => {
  const out = [];
  const regionOf = (e) => {
    if (e.closest('#lockbar')) return '鎖定橫幅';
    if (e.closest('tr.zone-h')) return '分區標題列';
    if (e.closest('thead')) return '表頭';
    const td = e.closest('td'); const tr = e.closest('tr[data-zone]');
    if (td && tr) {
      if (td === tr.children[0]) return '序號欄';
      const ac = td.querySelector('input.ac'); if (ac) return '實際人數欄';
      return '資料格';
    }
    if (e.closest('#atlas-dlg')) return '對話框';
    if (e.closest('.topbar,header,#hdr,body > div:first-child')) return '頁頂';
    return '頁面其他處';
  };
  const seen = new Set();
  const sel = 'button,a[href],input,select,textarea,[onclick],[draggable="true"],[ondblclick],[role="button"],summary';
  document.querySelectorAll(sel).forEach(e => {
    if (!e.offsetParent && e.tagName !== 'INPUT') return;
    const cls = (e.className && e.className.baseVal === undefined ? String(e.className) : '').split(' ')[0];
    const onclick = (e.getAttribute('onclick') || '').split('(')[0].replace(/^if$/, '');
    const label = (e.innerText || e.value || e.placeholder || e.title || '').trim().replace(/\s+/g, ' ').slice(0, 30);
    const key = [e.tagName, e.id, cls, onclick, regionOf(e), e.type || '', e.tagName === 'INPUT' || e.tagName === 'SELECT' ? '' : label].join('|');
    if (seen.has(key)) return; seen.add(key);
    out.push({tag: e.tagName.toLowerCase(), type: e.type || '', id: e.id || '', cls, onclick, label,
              region: regionOf(e), disabled: !!e.disabled, readonly: !!e.readOnly,
              dbl: !!e.getAttribute('ondblclick'), drag: e.getAttribute('draggable') === 'true',
              zone: (e.closest('tr[data-zone]') || {dataset: {}}).dataset.zone || ''});
  });
  return out;
}
"""

def login(br, user, w=1500, h=900):
    pg = br.new_page(viewport={'width': w, 'height': h})
    pg.on('dialog', lambda d: d.accept())
    pg.goto(BASE + '/login'); pg.locator('#username').fill(user); pg.locator('#password').fill('sim2026'); pg.keyboard.press('Enter')
    pg.wait_for_url(re.compile(r'/(app|allocation)'), timeout=20000); pg.wait_for_load_state('networkidle')
    return pg

res = {}
with sync_playwright() as p:
    br = p.chromium.launch()
    for role in ('editor', 'manager', 'admin', 'viewer'):
        pg = login(br, role)
        pg.goto(BASE + '/ie-list'); pg.wait_for_timeout(3000)
        res['ie-list|%s' % role] = pg.evaluate(JS_ELEMS)
        # 右鍵選單(IE 總表):對 Model 格右鍵看出現哪些項
        try:
            pg.locator('td.mk').first.click(button='right'); pg.wait_for_timeout(500)
            res['ie-list-右鍵Model|%s' % role] = pg.evaluate("[...document.querySelectorAll('[id^=ctx-]')].filter(e=>e.offsetParent).map(e=>({id:e.id,label:e.innerText.trim()}))")
            pg.keyboard.press('Escape')
            pg.locator('td.shoe').first.click(button='right'); pg.wait_for_timeout(500)
            res['ie-list-右鍵鞋名|%s' % role] = pg.evaluate("[...document.querySelectorAll('[id^=ctx-]')].filter(e=>e.offsetParent).map(e=>({id:e.id,label:e.innerText.trim()}))")
            pg.keyboard.press('Escape')
            pg.locator('td.arts-cell').first.click(button='right'); pg.wait_for_timeout(500)
            res['ie-list-右鍵ART|%s' % role] = pg.evaluate("[...document.querySelectorAll('[id^=ctx-]')].filter(e=>e.offsetParent).map(e=>({id:e.id,label:e.innerText.trim()}))")
        except Exception as ex:
            res['ie-list-右鍵|%s' % role] = 'ERR ' + str(ex)[:80]
        pg.close()
    # 編輯頁:editor 未鎖定(GD-M3 版6)四頁、鎖定版(GD-M4 版53)、manager/viewer 鎖定版
    ed = login(br, 'editor')
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        ed.goto('%s/ie-edit?model_id=3&eolr=60&segment=%s' % (BASE, seg)); ed.wait_for_timeout(2200)
        ed.select_option('#stage-sel', '6'); ed.wait_for_timeout(2200)
        res['ie-edit|editor|未鎖定|%s' % seg] = ed.evaluate(JS_ELEMS)
        # 欄位清單(每個分區每一欄:表頭字 + 輸入類型)
        res['ie-edit-欄位|%s' % seg] = ed.evaluate("""()=>[...document.querySelectorAll('.ztwrap table.zt')].map(t=>{
          const th=[...t.querySelector('thead tr:last-child').children].map(x=>x.innerText.replace(/\\s+/g,''));
          const r=t.querySelector('tbody tr:not([data-newrow])')||t.querySelector('tbody tr');
          const kinds=[...r.children].map(td=>{const i=td.querySelector('input,select');if(!i)return td.className.includes('frz-1')?'序號':'空';return i.tagName.toLowerCase()+(i.disabled||i.readOnly?'(鎖)':'(填)')+':'+i.className.split(' ')[0]});
          return {zone:t.dataset.zone,cols:th.map((h,k)=>h+'→'+kinds[k])}})""")
    ed.goto('%s/ie-edit?model_id=30&eolr=60&segment=cutting' % BASE); ed.wait_for_timeout(2200); ed.select_option('#stage-sel', '53'); ed.wait_for_timeout(2200)
    res['ie-edit|editor|鎖定版|cutting'] = ed.evaluate(JS_ELEMS)
    for role in ('manager', 'viewer'):
        pg = login(br, role)
        pg.goto('%s/ie-edit?model_id=30&eolr=60&segment=cutting' % BASE); pg.wait_for_timeout(2200)
        res['ie-edit|%s|鎖定版|cutting' % role] = pg.evaluate(JS_ELEMS)
        pg.close()
    br.close()
json.dump(res, open(r'C:\Users\jim\AppData\Local\Temp\claude\D--smartpn-mp-model-wt\cc8448e8-ad98-458f-a4ac-d548dab6fd21\scratchpad\inventory.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for k, v in res.items():
    print(k, len(v) if isinstance(v, list) else v)
