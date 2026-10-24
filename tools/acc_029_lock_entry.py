# -*- coding: utf-8 -*-
"""往來 029 第一項 · `2-03` 條 1 驗收(補後):凡是看得到 Model 列的頁,逐頁量【設為鎖定版】/【解鎖】/ 右鍵【鎖定】/【解鎖】節點數 = 0。

★真畫面(playwright):manager、admin 各登一次;三頁 `/ie-list`(右鍵開選單後量)、`/ie-edit`、`/ie/<id>/detail` 逐頁量。
★C-961 口徑:人看不到、也按不到 ⇒ 量的是【節點數】(display:none 還在 DOM 也算 1)。
★先斷言前提真的發生:清單頁有 Model 列、右鍵選單真的打開且有項目;編輯頁 / 舊頁真的載入。
★沙盒:station.db 線上複本 + 另一埠(lc_acceptance.Srv;沙盒內自建帳號、備份指暫存夾);5140 本體不動。
  暫存跟著 TEMP / TMP(跑之前導到 DC\\9_待刪\\)。
紅向(029 第一項第 3 點):
  RL-1 程式複本把 `#ctx-lock` / `#ctx-unlock` 加回 ie_list.html 右鍵選單 ⇒ 補後的驗收(三頁)必須在 /ie-list 翻紅
  RL-2 同一份 RL-1 程式複本、量測範圍改回兩頁(/ie-edit、/ie/<id>/detail)⇒ 必須不紅(證明是範圍在起作用;原驗收漏的證據)
用法:python tools/acc_029_lock_entry.py --out <結果.json>
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lc_acceptance as LA          # noqa: E402  Srv / USERS / PW
import c9_acceptance as C9          # noqa: E402  code_copy / login

ROLES = ('manager', 'admin')
NEW_SCOPE = ('/ie-list', '/ie-edit', '/ie/<id>/detail')     # 029 補後:凡是看得到 Model 列的頁
OLD_SCOPE = ('/ie-edit', '/ie/<id>/detail')                 # 原驗收只點名兩頁
RESULTS = []

# 節點:固定 id(歷來的四顆 + 右鍵兩項)+ 可點元素上的字面(設為鎖定版 / 解鎖 / 右鍵鎖定那一句)
COUNT = r"""
() => {
  const ids = ['ctx-lock','ctx-unlock','btn-approve-stage','btn-unlock-stage','btn-lock','btn-unlock'];
  const hit = new Set();
  ids.forEach(i => { const e = document.getElementById(i); if (e) hit.add(e); });
  const pat = [/設為鎖定版/, /^[\W\s]*解鎖[\W\s]*$/, /鎖定（設為 trusted source）/];
  document.querySelectorAll('button, a, [onclick], .it, [role=menuitem]').forEach(e => {
    const t = (e.textContent || '').trim();
    if (t && t.length <= 40 && pat.some(p => p.test(t))) hit.add(e);
  });
  return [...hit].map(e => (e.id ? '#' + e.id : e.tagName.toLowerCase()) + '「' + (e.textContent || '').trim().slice(0, 30) + '」');
}
"""


def rec(fid, ok, got, phase):
    RESULTS.append({'id': fid, 'ok': bool(ok), 'got': got, 'phase': phase})
    print('%s %s %s' % ('✓' if ok else '✗', fid, got), flush=True)
    return bool(ok)


def pick(db):
    c = sqlite3.connect(db)
    r = c.execute('SELECT a.model_id, a.header_id FROM ob_articles a JOIN model m ON m.id=a.model_id '
                  'WHERE a.header_id IS NOT NULL ORDER BY a.model_id, a.header_id LIMIT 1').fetchone()
    c.close()
    return r


def measure(srv, scope, phase):
    """回 {(角色, 頁): 節點清單};前提不成立的頁回 None(記一筆前提紅,不當成 0)。"""
    from playwright.sync_api import sync_playwright
    mid, hid = pick(srv.db)
    rec('前提:沙盒複本取得一個有 ART 的 Model', bool(mid and hid), 'model_id=%s header_id=%s' % (mid, hid), phase)
    out = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        try:
            for role in ROLES:
                ctx, pg = C9.login(b, srv, role)
                me = pg.evaluate("async()=>{const r=await fetch('/api/me');return r.ok?(await r.json()):null}")
                got_role = (me or {}).get('role') or ((me or {}).get('user') or {}).get('role')
                rec('前提:%s 登入成功' % role, got_role == LA.USERS[role][1], '/api/me role=%s' % got_role, phase)
                for page in scope:
                    if page == '/ie-list':
                        pg.goto(srv.base + '/ie-list')
                        pg.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
                        tr = pg.locator('#grid tbody tr.mrow[data-model]').first
                        tr.click(button='right')
                        pg.wait_for_timeout(300)
                        menu = pg.evaluate("()=>{const c=document.getElementById('ctx');"
                                           "return c?{shown:c.style.display==='block',items:[...c.querySelectorAll('[id]')].map(e=>e.id)}:null}")
                        ok = bool(menu and menu['shown'] and menu['items'])
                        rec('前提:%s /ie-list 右鍵選單真的打開' % role, ok, menu, phase)
                    elif page == '/ie-edit':
                        pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid)
                        pg.wait_for_load_state('networkidle', timeout=30000)
                        ok = pg.evaluate("()=>document.readyState==='complete' && !!document.body && document.body.innerText.length>50")
                        rec('前提:%s /ie-edit 載入' % role, ok, pg.url.replace(srv.base, ''), phase)
                    else:
                        pg.goto(srv.base + '/ie/%d/detail' % hid)
                        pg.wait_for_load_state('networkidle', timeout=30000)
                        try:
                            # 同列工具鈕會依角色被拿掉(節點數 0),不能拿來當載入前提;改看頁標題 + 內文
                            pg.wait_for_function("()=>document.title.indexOf('IE 細表')>=0 && "
                                                 "document.body && document.body.innerText.indexOf('返回列表')>=0", timeout=15000)
                            ok = True
                        except Exception:                      # noqa: BLE001
                            ok = False
                        why = pg.url.replace(srv.base, '') + ('' if ok else ' 標題=%r 內文=%r' % (
                            pg.title(), pg.evaluate("()=>document.body?document.body.innerText.slice(0,120):''")))
                        rec('前提:%s /ie/<id>/detail 載入(標題 IE 細表、有返回列表)' % role, ok, why, phase)
                    out[(role, page)] = pg.evaluate(COUNT) if ok else None
                ctx.close()
        finally:
            b.close()
    return out


def judge(res, phase):
    """每個(角色, 頁)一格:節點數 = 0 才過;前提不成立 ⇒ 不過(不當成 0)。回 {格: 過不過}。"""
    v = {}
    for (role, page), nodes in sorted(res.items()):
        fid = '%s %s' % (role, page)
        ok = nodes is not None and len(nodes) == 0
        v[fid] = ok
        rec('節點數 = 0:' + fid, ok, '前提不成立' if nodes is None else '%d 個 %s' % (len(nodes), nodes), phase)
    return v


RL1_EDIT = ('ie_list.html', "  if(!body) body=item('ctx-view',",
            "  if(mid) body+=item('ctx-lock',AtlasI18n.t('ctx.lock'),'ctxLock('+mid+')')+"
            "item('ctx-unlock',AtlasI18n.t('ctx.unlock'),'ctxUnlock('+mid+')');\n  if(!body) body=item('ctx-view',")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix='acc029_')
    summary = {}
    try:
        srv = LA.Srv(ROOT, 5884, tmp)
        try:
            base = judge(measure(srv, NEW_SCOPE, '正向'), '正向')
        finally:
            srv.stop()
        summary['正向'] = all(base.values()) and len(base) == len(ROLES) * len(NEW_SCOPE)
        rec('正向:三頁 × 兩角色 節點數全 = 0', summary['正向'], '%d 格' % len(base), '判定')

        root = C9.code_copy(tmp, 'RL1', [RL1_EDIT])
        srv = LA.Srv(root, 5885, tmp)
        try:
            r1 = judge(measure(srv, NEW_SCOPE, '紅向 RL-1'), '紅向 RL-1')
            r2 = judge(measure(srv, OLD_SCOPE, '紅向 RL-2'), '紅向 RL-2')
        finally:
            srv.stop()
        red_list = [k for k, ok in r1.items() if not ok]
        summary['RL-1'] = sorted(red_list) == sorted('%s /ie-list' % r for r in ROLES)
        rec('RL-1 翻紅(加回 #ctx-lock,三頁範圍)', summary['RL-1'],
            '應翻紅 %s;實際翻紅 %s' % (['%s /ie-list' % r for r in ROLES], red_list), '判定')
        summary['RL-2'] = all(r2.values()) and len(r2) == len(ROLES) * len(OLD_SCOPE)
        rec('RL-2 不紅(同一份程式、範圍改回兩頁)', summary['RL-2'],
            '兩頁 × 兩角色 %d 格全過 = %s(原驗收看不到 RL-1 的洞)' % (len(r2), all(r2.values())), '判定')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    res = {'summary': summary, 'results': RESULTS}
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = all(summary.get(k) for k in ('正向', 'RL-1', 'RL-2'))
    print('判定:正向 %s / RL-1 %s / RL-2 %s' % (summary.get('正向'), summary.get('RL-1'), summary.get('RL-2')))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
