# -*- coding: utf-8 -*-
"""把 tools/perm_entry_matrix.py 存的 raw.json 整成報告(權限總表第三節 第三層:入口節點數)。只讀 raw.json,只寫結果.md。
判定:節點的「寫入端點」對某角色全部回 401/403(來自 tools/_write_endpoints.json 的動態探測)= 該角色「不可」;
不可角色的該節點數必須為 0(n=在 DOM 的數量;vis=其中看得見且可操作)。"""
import json
import os
import sys
from collections import OrderedDict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = os.environ.get('PERM_OUT') or r'D:\smartpn-datacenter\DC\5_產出\更新包\權限第三層_入口節點_20261014'
RAW = json.load(open(os.path.join(OUT, 'raw.json'), encoding='utf-8'))
GATE = RAW['gate']
RES = RAW['result']
ROLES = ['admin', 'manager', 'editor', 'viewer', 'agent']
PAGES = ['ds04', 'bianche', 'ds03', 'ie_detail', 'models', 'ie_interface', 'eolr_settings', 'ie_cell_detail', 'ie_list']
NL = chr(10)


def verdict(node, role):
    eps = node['sure']
    st = [GATE.get(e, {}).get(role) for e in eps]
    if st and all(x is True for x in st):
        return 'denied'
    if any(x is False for x in st):
        return 'allowed'
    return 'unknown'


def clean(t, n=40):
    return str(t).replace('|', '／').replace(NL, ' ')[:n]


summary = {}
bad = []
for p in PAGES:
    for r in ROLES:
        d = RES.get(p, {}).get(r)
        if d is None:
            summary[(p, r)] = None
            continue
        c = {'denied': [0, 0], 'allowed': [0, 0], 'unknown': [0, 0]}
        for nd in d['nodes']:
            v = verdict(nd, r)
            usable = nd['vis'] and not nd['dis']
            c[v][0] += 1
            c[v][1] += 1 if usable else 0
            if v == 'denied':
                bad.append((p, r, nd))
        summary[(p, r)] = {'c': c, 'status': d['status'], 'final': d['final']}

L = []
w = L.append
w('# 權限總表 第三節「通則」第三層:入口節點數 · 九頁 × 五角色實測(2026-10-14 夜)')
w('')
w('> 做法:演練複本(5140 的唯讀備份複本,不碰 5140/129)+ 真瀏覽器(Playwright Chromium)逐角色真登入、逐頁開啟、等 networkidle 後 2.5 秒;'
  '列舉頁面上「會觸發寫入端點」的節點(事件屬性、addEventListener、委派監聽、函式呼叫鏈解出 /api/ 字面量且附近帶 POST/PUT/DELETE/PATCH 方法,對照全寫入端點表 `tools/_write_endpoints.json` 的各角色閘結果);'
  '每頁每角色截圖存在本資料夾(`<頁>_<角色>.png`)。原始資料 `raw.json`。**本輪只列清單,沒有改任何程式。**')
w('> 「不可」= 該節點的寫入端點對該角色回 401/403(五個角色真登入、每支端點一組全新目標、空 body 實打);「可」= 至少一個端點沒被擋。**n** = 節點在 DOM 裡的數量(標準:從 DOM 拿掉,不是 display:none);**vis** = 其中看得見且可操作(非隱藏、非 disabled/readonly)。')
w('')
w('## 一、九頁 × 五角色總表(每格:不可節點 n/vis ‖ 可節點 n/vis ‖ 無法判定 n;❌ = 不可的角色仍有入口節點)')
w('')
w('| 頁面 | ' + ' | '.join(ROLES) + ' |')
w('|---|' + '---|' * len(ROLES))
for p in PAGES:
    row = []
    for r in ROLES:
        s = summary[(p, r)]
        if s is None:
            row.append('(沒跑)')
            continue
        c = s['c']
        flag = '' if c['denied'][0] == 0 else ' ❌'
        row.append('%d/%d ‖ %d/%d ‖ %d%s' % (c['denied'][0], c['denied'][1], c['allowed'][0], c['allowed'][1], c['unknown'][0], flag))
    w('| %s | %s |' % (p, ' | '.join(row)))
w('')
w('## 二、頁面本身(HTTP 狀態;最後網址與要求不同才列)')
w('')
w('| 頁面 | ' + ' | '.join(ROLES) + ' |')
w('|---|' + '---|' * len(ROLES))
for p in PAGES:
    row = []
    for r in ROLES:
        s = summary[(p, r)]
        row.append('—' if s is None else str(s['status']) + (' → ' + s['final'] if s['final'].count('/') > 2 or s['final'].startswith('/login') else ''))
    w('| %s | %s |' % (p, ' | '.join(row)))
w('')
w('## 三、不符清單(「不可」的角色在該頁仍有對應入口節點)')
w('')
G = OrderedDict()
for p, r, nd in bad:
    k = (p, r, nd['tag'], nd['id'], nd['cls'], tuple(nd['sure']))
    g = G.setdefault(k, {'n': 0, 'vis': 0, 'ex': nd['text'], 'on': nd.get('on', '')})
    g['n'] += 1
    g['vis'] += 1 if (nd['vis'] and not nd['dis']) else 0
if not bad:
    w('無。')
else:
    w('共 %d 個節點,歸成 %d 組(同頁同角色同標籤/id/class/端點者併成一組;n=組內節點數,vis=其中看得見且可操作)。' % (len(bad), len(G)))
    hard = [(k, g) for k, g in G.items() if g['vis'] > 0]
    soft = [(k, g) for k, g in G.items() if g['vis'] == 0]
    for title, items in (('(甲)硬不符:「不可」的角色看得見、點得到(vis>0)——真的是入口', hard),
                         ('(乙)軟不符:節點留在 DOM 但隱藏或停用(vis=0)——依「從 DOM 拿掉」的嚴格標準算沒過;依「點得到」標準不算入口', soft)):
        w('')
        w('### ' + title + '(%d 組,%d 個節點)' % (len(items), sum(g['n'] for _, g in items)))
        w('')
        w('| # | 頁 | 角色 | 節點(tag#id.class) | 例字 | 事件碼(前 110 字) | n | vis | 對應寫入端點(該角色被擋) |')
        w('|---|---|---|---|---|---|---|---|---|')
        for i, (k, g) in enumerate(items, 1):
            p, r, tag, id_, cls, eps = k
            w('| %d | %s | %s | %s#%s.%s | %s | %s | %d | %d | %s |' % (i, p, r, tag, id_, cls, clean(g['ex'], 30), clean(g['on'], 110), g['n'], g['vis'], '、'.join(eps)))
w('')
w('## 四、對照組(同一輪「可」的角色有沒有出現同樣的入口)')
w('')
w('| 頁 | 有「不可」節點的端點組 | 不符角色 | 「可」的角色與其節點數 |')
w('|---|---|---|---|')
seen = set()
for p, r, nd in bad:
    key = (p, tuple(nd['sure']))
    if key in seen:
        continue
    seen.add(key)
    ctrl = []
    for r2 in ROLES:
        d2 = RES.get(p, {}).get(r2)
        if not d2:
            continue
        n2 = sum(1 for x in d2['nodes'] if tuple(x['sure']) == tuple(nd['sure']) and verdict(x, r2) == 'allowed')
        if n2:
            ctrl.append('%s:%d' % (r2, n2))
    rs = sorted({rr for pp, rr, n in bad if pp == p and tuple(n['sure']) == tuple(nd['sure'])})
    w('| %s | %s | %s | %s |' % (p, '、'.join(nd['sure']), '、'.join(rs), '、'.join(ctrl) or '★沒有任何「可」的角色出現同樣節點(對照組缺)'))
w('')
ROWS = os.path.join(OUT, 'rows.json')
if os.path.exists(ROWS):
    rr = json.load(open(ROWS, encoding='utf-8'))
    w('## 五、逐列版(固定 id 選擇器;期望值取自權限總表的列)')
    w('')
    w('> 補上面「事件碼掃描法」抓不到的:按鈕只負責開對話框、寫入發生在對話框裡的頁(`ie_list`、`models`、`ie_interface`)。選擇器取自頁面實際存在的 id;格內 n/vis = 該 id 在 DOM 的節點數 / 其中看得見的數。**〔可〕= 該列「可」的角色(對照組),必須 n ≥ 1;其餘角色必須 n = 0。**')
    w('')
    w('| 頁 | 入口(id) | 權限總表 | ' + ' | '.join(ROLES) + ' |')
    w('|---|---|---|' + '---|' * len(ROLES))
    keyed = OrderedDict()
    for x in rr:
        keyed.setdefault((x['page'], x['sel'], x['what'], x['row']), {})[x['role']] = x
    nbad = nvis = nmiss = 0
    for (pg, sel, what, row), d in keyed.items():
        cells = []
        for r in ROLES:
            x = d[r]
            mark = ''
            if x['allowed']:
                mark = '〔可〕'
                if x['n'] == 0:
                    mark += '⚠對照組缺'
                    nmiss += 1
            elif x['n'] > 0:
                mark = ' ❌' + ('(看得見)' if x['vis'] > 0 else '(隱藏)')
                nbad += 1
                nvis += 1 if x['vis'] > 0 else 0
            cells.append('%d/%d%s' % (x['n'], x['vis'], mark))
        w('| %s | `%s` %s | %s | %s |' % (pg, sel, what, row, ' | '.join(cells)))
    w('')
    w('逐列版統計:「不可」的角色仍有節點 **%d** 格(其中看得見 **%d** 格、隱藏於 DOM **%d** 格);「可」的角色沒有節點(對照組失效)**%d** 格。' % (nbad, nvis, nbad - nvis, nmiss))
    w('')
    w('## 六、人眼複核結論(對第三節「硬不符」22 組逐組讀了處理函式)')
    w('')
    w('- **真的入口(要處理,不是我改)**:')
    w('  1. `ds04` 版本下拉 `#selVersion`(`onVersionChange()` → POST `/api/ds04/version/set_current`,後端只有 manager):admin、editor、viewer、agent 四個角色畫面上都看得見、點得動。ds04.html 檔內註解自己寫了「同一列的改名/刪版也沒有做前端角色隱藏」。對照組:manager 有同一節點。')
    w('  2. `bianche` 手填輸入格(`.bz-inp`,寫入 `/api/bianzhi/unit_manual`、`monthly_manual`,後端只有 manager):**admin** 畫面上看得見且可輸入(49 + 5 格);editor/viewer/agent 的同一批格子是停用(vis=0,屬軟不符)。對照組:manager 有同樣 49 + 5 格。')
    w('  3. 逐列版:`ie_interface`(`/ie` 舊總表頁)對 **admin** 看得見「審核佇列」(權限總表第 22 列只有 manager)與「裁斷重算」(第 40 列上線期間封閉,五角色都不可)。')
    w('- **看起來是假陽性(處理函式只是讀取/重新載入,寫入呼叫只是在同一支函式附近)**:`ds04` 月份下拉 `onMonthChange()`(只 GET 鎖定狀態)、`models` 的「↻ 重新整理」`loadAll()`、`eolr_settings` 的年份鈕 `switchYear()`(只 GET)。共 16 組。**這三類我是讀碼判的,沒有逐一真點驗證**。')
    w('- **軟不符**(在 DOM、但隱藏或停用):51 組 / 1186 個節點(多數是 `bianche` 停用的手填格 `.bz-inp` 共 277 格、`ie_interface` 的隱藏管理鈕、`ds03` 的「Add」、`ie_cell_detail` 的「送審」「取消審核」)。依 `tools/entry_check.py` 用過的嚴格標準「從 DOM 拿掉、不是 display:none」,這些算沒過;若標準改成「點得到」就不算。**用哪一個標準,規格(8-4-12【四】)寫的是「入口節點數 0」,沒說停用格算不算——這是語意待裁,不由我決定。**')
    w('- `ie_cell_detail`(舊 header 路頁)的「送審」「取消審核」:這一輪五個角色(含「可」的 editor 與 manager)都是隱藏,**對照組缺**,無法對這兩顆下結論;原因是演練複本的 `ie_process` 為 0 列、頁面沒有可送審的版本狀態。')
    w('')
    w('## 七、本次量測的限制(據實)')
else:
    w('## 五、本次量測的限制(據實)')
w('')
w('- 演練複本裡 `ie_process`(舊 header 路的工序表)為 0 列,所以 `ie_cell_detail` 頁只有「新增列」類入口,沒有逐列的編輯格/刪除鈕;新世代編輯頁(`/ie-edit`)不在工單指定的九頁內,沒有量。')
w('- 入口節點的判定是「事件碼裡能解出寫入端點」;只靠前綴字面量(如 `/api/ie/`+變數)組出的端點無法精確判定,列為「無法判定」(表格第三個數字),**不算通過**,也沒列入不符。')
w('- 事件碼靜態解析**看不到執行時的條件**:節點的處理函式裡若有 `if(!canWrite) return` 之類執行時守門,本報告仍會把它算成入口(寧可多列、不漏列);所以不符清單是「需要人眼複核的候選」,不是已判定的缺陷。')
w('- 「不可」以 API 實際閘結果為準(`_write_endpoints.json`);與權限總表文字的逐列對照另見該表第 20~40 列,本報告沒有逐列重判。')
open(os.path.join(OUT, '結果.md'), 'w', encoding='utf-8', newline=NL).write(NL.join(L) + NL)
print('不符節點', len(bad), '組', len(G), '→', os.path.join(OUT, '結果.md'))
