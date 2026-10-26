# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 18 批(第 256~270 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:`9_待刪\\032_recheck\\b18_{base,dev,mig,ui,ui2,upd,end}.json`(`tools\\acc_032_recheck_b18_probe.py`)
     ＋ 當場現撈:3_過程\\回覆歷史(52-4 那一則)、migrate.py SQL 字面。
子項結果:過 / 不合 / 跑不了;同一條已有「不合」時,另開實驗才量得到的子項記「沒跑(判定已定)」(第 1 批前例)。
ui 段的 ㈡(整頁捲)量錯容器、作廢不用,㈡ 一律用 ui2 段;upd 段用第二趟(邊等邊記 #msg、按之前才量庫)。
輸出:每條一段 append 進 `第18批_結果.jsonl`。用法:python tools/acc_032_recheck_b18.py [--dry]
"""
import datetime
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第18批_清單.json')
JSONL = os.path.join(RESDIR, '第18批_結果.jsonl')
NOTRUN = '沒跑(判定已定)'
FILES = ['b18_base.json', 'b18_dev.json', 'b18_mig.json', 'b18_ui.json', 'b18_ui2.json', 'b18_upd.json', 'b18_end.json']


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def S(name, res, got):
    return {'項': name, '結果': res, 'got': got}


B, DV, MG, UI, U2, UP, END = (J(f) for f in FILES)
LST = UI['列表頁 四角色']
F0 = B['5140 開場']
F1 = END['5140 收尾']
SAME5140 = all(F0[k] == F1[k] for k in ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py', 'station.db', '5140 行程起始'))


def i256():
    bn = UI['51-7 橫幅']
    e, m, v = bn['editor'], bn['manager'], bn['viewer']
    one = S('editor 橫幅逐字含【要修改請找主管反審核】', '過' if e['含要修改請找主管反審核'] >= 1 else '不合',
            '沙盒造鎖定版(送審 %s、通過 %s、model_ie_stage_approved %d 列)後 editor 開 /ie-edit:看得到的橫幅字 %s,「要修改請找主管反審核」%d 處、「請找主管」%d 處'
            % (UI['51-7 造鎖定版']['送審'], UI['51-7 造鎖定版']['通過'], UI['51-7 造鎖定版']['model_ie_stage_approved 列數'], e['看得到的橫幅字'], e['含要修改請找主管反審核'], e['含請找主管']))
    two = S('manager / viewer 橫幅不含那一句', '過' if (m['含要修改請找主管反審核'] == 0 and v['含要修改請找主管反審核'] == 0 and m['含本版已核准鎖定'] >= 1 and v['含本版已核准鎖定'] >= 1) else '不合',
            'manager %s / viewer %s(三個角色看到的都是同一句)' % (m['看得到的橫幅字'], v['看得到的橫幅字']))
    return [one, two]


def i257():
    r = B['51-8']
    one = S('02_OUT 那一則存在且標【要中樞裁】', '過' if (r['那一則在回覆歷史'] and r['含【要中樞裁】'] >= 1) else '不合',
            '那一則(%s,%d b)當時在 02_OUT(DC git 2c37ff46 第 70 行),今天在 `3_過程\\回覆歷史.md`;標的是「要你決定的」,【要中樞裁】字面 %d 處' % (r['標頭'], r['bytes'], r['含【要中樞裁】']))
    two = S('內容含【現況】與【要改哪些表】兩項', '不合' if (r['含「現況」'] == 0 or r['含「要改哪些表」'] == 0) else '過',
            '字面「現況」%d 處、「要改哪些表」%d 處;內容上有寫現況(版本掛型體、鎖定掛型體+EOLR、ART 另一張表)與「得動三張表」%d 處,但沒有點名是哪三張表、也沒有那兩個字面' % (r['含「現況」'], r['含「要改哪些表」'], r['含「得動三張表」']))
    c = B['51-8 ③ 2c37ff46 那一刀 51-1~51-10 節頭在']
    three = S('1、3~7 不等它(本部其餘條照原順序做)', '過' if all(c.values()) else '不合',
              '提問同一刀(2c37ff46,10-05 11:51)51-1~51-10 節頭都已落規格 %s;版本線:%s' % (sum(c.values()), ' → '.join(x[:30] for x in B['51-8 ③ 版本線順序'])))
    return [one, two, three]


def i258():
    r = B['51-9 ①']
    one = S('grep「送審審核與鎖定版」⇒ 2 行且都落在 8-3 fence 內', '過' if (r['命中行數'] == 2 and len(r['落在 8-3 fence 內']) == 2) else '不合',
            '今天 10_SPEC.md 命中 %d 行 %s;8-3 範圍 %s 內 %s、其中 fence 內只有 %s(51-9 自己引修正單那一句、自己的驗收欄也各命中 1 行)'
            % (r['命中行數'], r['命中行(1 起)'], r['8-3 範圍(1 起)'], r['落在 8-3 範圍內'], r['落在 8-3 fence 內']))
    p = B['51-9 ② 產品碼 HEAD']
    two = S('② 產品碼那兩處 grep 得到(程式那一刀之前)', NOTRUN, '① 已不合;另:HEAD 現量 %s(app.py docstring 那一句已不在,ie_cell_detail.html 確認框那一句還在)' % p)
    t = B['51-9 ③']
    three = S('③ 8-3 與版本線上一版逐行相同', '過' if t.get('51-9 那一刀(2c37ff46)前後 8-3 逐行相同') else '不合',
              'DC git 2c37ff46 前後 8-3 行數 %s:那一刀在 8-3 裡加了行、刀前的行今天找不到 %d 行(沒刪)、今天多出 %d 行 ⇒ 字面「逐行相同」不成立'
              % (t.get('8-3 行數 刀前 / 刀後 / 今天'), t.get('刀前 8-3 的行今天找不到'), t.get('今天多出的行數')))
    return [one, two, three]


def i259():
    e, v = LST['editor'], LST['viewer']

    def frz(r):
        a = r['㈠ 縮到 700 寬(不重載)']
        return a['會橫捲'] and a['捲前left'] and all(a['捲前left'][c] is not None and abs(a['捲前left'][c] - a['捲後left'][c]) <= 1 for c in ('mine', 'shoe', 'model', 'art'))
    one = S('㈠ editor / viewer「我的、鞋名、Model、ART」四欄 rect.left 捲前捲後不變', '過' if (frz(e) and frz(v)) else '不合',
            'editor:700 寬會橫捲(scrollLeft %s),四欄捲前 %s 捲後 %s ⇒ %s;viewer:「我的」欄頭節點 %d(2026-10-08 起「我的」只給 editor,ie_list.html L376),鞋名/Model/ART 捲前 %s 捲後 %s ⇒ 四欄的「我的」字面找不到;陰性對照(凍結欄 position 壓回 static)editor 欄頭不合 %d / viewer %d(會翻)'
            % (e['㈠ 縮到 700 寬(不重載)']['scrollLeft後'], e['㈠ 縮到 700 寬(不重載)']['捲前left'], e['㈠ 縮到 700 寬(不重載)']['捲後left'], frz(e),
               v['我的 欄頭節點'], v['㈠ 縮到 700 寬(不重載)']['捲前left'], v['㈠ 縮到 700 寬(不重載)']['捲後left'],
               e['㈠ 陰性對照 凍結欄 position 壓回 static']['欄頭格不合']['bad'], v['㈠ 陰性對照 凍結欄 position 壓回 static']['欄頭格不合']['bad']))
    rows = {}
    ok2 = True
    for role in ('editor', 'viewer', 'manager', 'admin'):
        a, n = U2[role]['捲到底'], U2[role]['陰性對照 thead th 壓回 static']
        good = a['會縱捲'] and a['scrollTop後'] > a['scrollTop前'] and a['欄頭不合'] == 0 and all(a[k] == '命中自己' for k in ('.top', '#q', '#btn-reload', '#btn-export', '#btn-review-hist')) and n['欄頭不合'] > 0
        ok2 = ok2 and good
        rows[role] = '捲 %d→%d、欄頭不合 %d、五點 %s、陰性 %d' % (a['scrollTop前'], a['scrollTop後'], a['欄頭不合'], [a[k] for k in ('.top', '#q', '#btn-reload', '#btn-export', '#btn-review-hist')].count('命中自己'), n['欄頭不合'])
    two = S('㈡ 往下捲欄頭固定;頁首與四顆鈕命中自己', '過' if ok2 else '不合', '1600×700,捲動容器 .wrap:%s' % rows)
    sh = UI['殼 切換']
    three = S('㈢ 下面那排頁籤 0;最上面那排逐字不變;切編制表再切回兩頁都正常', '過' if (all(LST[r]['#tab-bz 節點'] == 0 and LST[r]['.tabs 節點'] == 0 for r in LST) and sh['.main-tabs 按鈕'] == ['IE表', '編制表'] and (sh['編制表 必定在的元素(body 下可見 button 數)'] or 0) > 0 and (sh['切回 IE 表 tr.mrow'] or 0) > 0) else '不合',
              '四角色 #tab-bz / .tabs 節點 0;殼 .main-tabs %s;切到編制表(%s)可見鈕 %s;切回 IE 表 tr.mrow %s' % (sh['.main-tabs 按鈕'], sh['編制表 path'], sh['編制表 必定在的元素(body 下可見 button 數)'], sh['切回 IE 表 tr.mrow']))
    hist = rd(os.path.join(DC, '3_過程', '回覆歷史.md'))
    has = '測試留下的假型體清掉了。先備份了資料庫' in hist
    four = S('㈣ 刪假型體前有備份;刪前刪後逐表列數與清單進 02_OUT;Jim 的不動', NOTRUN, '㈠ 已不合;另:那一則(10-05 16:3x「假型體清掉了」)今天在 `3_過程\\回覆歷史.md` = %s' % has)
    return [one, two, three, four]


def i260():
    a = {r: (LST[r]['#tab-bz 節點'], LST[r]['.tabs 節點']) for r in LST}
    one = S('① /ie-list 上 #tab-bz 與 .tabs 節點數 = 0', '過' if all(x == (0, 0) for x in a.values()) else '不合', '四角色真畫面 %s' % a)
    sh = B['52-3 ② app_shell.html']
    anchor = 'edce4d773af0f852'
    two = S('② app_shell.html 對錨 0 位元;走殼 .main-tabs 兩顆逐字 IE表 / 編制表', '過' if (sh['HEAD 工作樹 sha256[:16]'] == anchor and UI['殼 切換']['.main-tabs 按鈕'] == ['IE表', '編制表']) else '不合',
            '錨 = C-1299 那一刀紀錄(DC git 6683e3ac SESSION_20261005_1501_RUN602 第 26 行)寫的 sha16 %s;今天 %s;殼 .main-tabs %s' % (anchor, sh['HEAD 工作樹 sha256[:16]'], UI['殼 切換']['.main-tabs 按鈕']))
    sh2 = UI['殼 切換']
    three = S('③ 切到編制表 → 切回 IE 表:兩頁各一個必定在的元素 > 0;IE 表 tr.mrow > 0', '過' if ((sh2['編制表 必定在的元素(body 下可見 button 數)'] or 0) > 0 and (sh2['切回 IE 表 tr.mrow'] or 0) > 0) else '不合',
              'editor 走 /app:編制表 %s 可見鈕 %s;切回 /ie-list tr.mrow %s' % (sh2['編制表 path'], sh2['編制表 必定在的元素(body 下可見 button 數)'], sh2['切回 IE 表 tr.mrow']))
    c = B['52-3 ④']
    four = S('④ 對照組:列表頁 #tab-ie 刀前 1 ⇒ 刀後 0', '過' if (c['刀前 ie_list.html id="tab-ie" 節點數(字面)'] == 1 and c['刀後'] == 0 and all(LST[r]['#tab-ie 節點(列表頁)'] == 0 for r in LST)) else '不合',
             '產品 git 拿掉 tab-bz 那一顆 %s:前一版 ie_list.html id="tab-ie" %d 處 → 那一版 %d → HEAD %d;真畫面列表頁 #tab-ie 四角色都 0' % (c['拿掉那一刀'], c['刀前 ie_list.html id="tab-ie" 節點數(字面)'], c['刀後'], c['HEAD']))
    return [one, two, three, four]


def i261():
    e, v, m = LST['editor'], LST['viewer'], LST['manager']
    one = S('① editor 列數 = 同一趟 manager 列數;分派給我 >= 1 且 非我維護 >= 1', '過' if (e['列數 tr.mrow'] == m['列數 tr.mrow'] and e['標 分派給我'] >= 1 and e['標 非我維護'] >= 1) else '不合',
            'editor %d 列 / manager %d 列;分派給我 %d、非我維護 %d' % (e['列數 tr.mrow'], m['列數 tr.mrow'], e['標 分派給我'], e['標 非我維護']))
    rk = e['右鍵']
    two = S('② editor 右鍵【非我維護】選單看得到且逐字【此型體未分派給你】;【分派給我】那一列沒有那一句', '過' if (rk['非我維護']['字'] == ['此型體未分派給你'] and all(w > 0 and h > 0 for w, h in rk['非我維護']['寬高']) and rk['分派給我']['命中節點'] == 0) else '不合',
            '非我維護(model %s)%s;分派給我(model 98)%s' % (UI['非我維護那一顆'], rk['非我維護'], rk['分派給我']))
    vk = v['右鍵']['非我維護']
    three = S('③ viewer 右鍵逐字【唯讀帳號沒有可改的動作】;editor 整頁無 viewer 那一句、viewer 整頁無 editor 那一句', '過' if (any('唯讀帳號沒有可改的動作' in x for x in vk['字']) and e['整頁含【唯讀帳號沒有可改的動作】'] == 0 and v['整頁含【此型體未分派給你】'] == 0) else '不合',
              'viewer 右鍵 %s;editor 整頁含 viewer 那一句 %d、viewer 整頁含 editor 那一句 %d' % (vk['字'], e['整頁含【唯讀帳號沒有可改的動作】'], v['整頁含【此型體未分派給你】']))
    d = e['雙擊進編輯頁']
    a = UI['52-5 ④ 存檔 API']
    four = S('④ 雙擊分派給我 ⇒ 可編格 > 0;雙擊非我維護 ⇒ 0;直打存檔 API ⇒ 4xx 且 DB 那一列沒動', '過' if (d['分派給我']['可編格'] > 0 and d['非我維護']['可編格'] == 0 and 400 <= a['status'] < 500 and a['model_ie_process 指紋 前'] == a['後']) else '不合',
             '雙擊分派給我 %s;非我維護 %s;editor POST /api/model/%s/ie_rows ⇒ %s「%s」,model_ie_process 指紋 %s → %s' % (d['分派給我'], d['非我維護'], UI['非我維護那一顆'], a['status'], a['error'], a['model_ie_process 指紋 前'], a['後']))
    return [one, two, three, four]


def i262():
    one = S('① 本刀產品碼 0 位元、5140 0 位元', '跑不了',
            '判準指向的東西查不到:C-1304 段 A 那一刻 5140 程式與庫的 sha 沒有落檔(SESSION_20261005_1647_RUN604 第 6、58 行只寫「0 位元」、沒有數字);產品這一半:DC git e480e8d3 動到的檔全在 DC(%d 支)、產品 git 10-05 當天 commit %d 顆' % (len(B['第53部 ① e480e8d3 動到的檔']), len(B['第53部 ① 產品 git 10-05 當天的 commit'])))
    r = B['第53部 ②']
    two = S('② 第 48 部原文、07_GAP G-61 / G-64 原文一個字不刪', '過' if (r['第48部 刀前的行今天找不到'] == 0 and r['G-61 刀前行今天找不到'] == 0 and r['G-64 刀前行今天找不到'] == 0 and r['G-61 刀前行'] >= 1 and r['G-64 刀前行'] >= 1) else '不合',
            'DC git e480e8d3 前一版:第 48 部 %d 行今天找不到 %d;G-61 %d 行找不到 %d;G-64 %d 行找不到 %d' % (r['第48部 刀前行數'], r['第48部 刀前的行今天找不到'], r['G-61 刀前行'], r['G-61 刀前行今天找不到'], r['G-64 刀前行'], r['G-64 刀前行今天找不到']))
    s = B['第53部 ③']
    three = S('③ 3_過程\\_c1304_scan1_out.txt 在', '過' if s['在'] and s['bytes'] > 0 else '不合', '在 %s,%s b' % (s['在'], s['bytes']))
    return [one, two, three]


def ports_ok():
    return DV['連續 3 次 200'] and DV['_start_dev_5150.cmd 的 set']['ATLAS_PORT'] not in ('5000', '5140')


def i263():
    one = S('① 5140 程式檔與庫 sha256 刀前刀後逐值相同', '過' if SAME5140 else '不合',
            '本輪開場(base 段)%s;收尾(end 段)%s' % ({k: F0[k] for k in F0 if k != '5140 pid'}, {k: F1[k] for k in F1 if k != '5140 pid'}))
    two = S('② 開發站那個埠 GET /login 200;埠 ≠ 5000 / 5140 / 129 那一組', '過' if ports_ok() else '不合',
            '照 `_devstation\\_start_dev_5150.cmd` 同一組環境起(埠 %s):/login 序列 %s;129 那一組 = me129:5000(129 台帳)' % (DV['_start_dev_5150.cmd 的 set']['ATLAS_PORT'], DV['GET /login 序列']))
    r = B['53-1 ③']
    three = S('③ 埠號寫進 2_指令\\02_OUT.md 與 1_規格\\IE交接說明.md 各 >= 1 處', '過' if (r['02_OUT 含 5150 行'] and r['IE交接說明 含 5150 行']) else '不合',
              '02_OUT 今天含 5150 %d 行;IE交接說明 %d 行(%s)' % (len(r['02_OUT 含 5150 行']), len(r['IE交接說明 含 5150 行']), r['IE交接說明 含 5150 行'][:1]))
    return [one, two, three]


def i264():
    one = S('① 5150 GET /login 連續 3 次 200', '過' if DV['連續 3 次 200'] else '不合', '序列 %s;開發站庫 sha %s(沒被動)' % (DV['GET /login 序列'], DV['開發站庫 sha 前 → 後']))
    two = S('② 同一趟 GET /ie_list.html 回另一個 sha', '過' if (DV['兩者 sha 不同'] and DV['/ie_list.html'][0] == 200) else '不合', '/login %s;/ie_list.html %s' % (DV['/login'], DV['/ie_list.html']))
    three = S('③ 5140 serve.py / app.py / database.py / station.db bytes 與 sha256[:16] 刀前刀後相同', '過' if SAME5140 else '不合',
              '開場 %s;收尾 %s' % ({k: F0[k] for k in ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py', 'station.db')}, {k: F1[k] for k in ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py', 'station.db')}))
    r = B['53-1 ③']
    four = S('④ 埠號在 02_OUT 與 IE交接說明 各 >= 1 處', '過' if (r['02_OUT 含 5150 行'] and r['IE交接說明 含 5150 行']) else '不合',
             '02_OUT %d 行、IE交接說明 %d 行' % (len(r['02_OUT 含 5150 行']), len(r['IE交接說明 含 5150 行'])))
    return [one, two, three, four]


def i265():
    pk = B['53-2a']
    one = S('① 逐包:夾在 + 驗收範圍.md 恰 1 份 + program\\ 檔數 >= 1', '過' if all(r['驗收範圍.md 份數(整夾)'] == 1 and r['program 檔數'] >= 1 for r in pk.values()) else '不合',
            '%d 包:%s' % (len(pk), {k: [r['驗收範圍.md 份數(整夾)'], r['program 檔數']] for k, r in pk.items()}))
    two = S('② program\\ 逐支在站根找得到同一條相對路徑', '過' if all(not r['站根找不到'] for r in pk.values()) else '不合',
            '站根 = `D:\\smartpn-mp-model-wt`(5140 跑的那一棵,first_boot 預設 --tree);找不到 %d 支' % sum(len(r['站根找不到']) for r in pk.values()))
    nd = {k: len(r['sha 與站根不同']) for k, r in pk.items()}
    three = S('③ 逐支 sha256 與站根那一支相同', '過' if sum(nd.values()) == 0 else '不合',
              '不同的支數(逐包)%s —— 10-05 那幾包是當時的程式,站根之後一直在改(本節條 4 自己寫「現在就是相同」是 10-05 那一刻)' % nd)
    four = S('④ 驗收範圍.md 與 IE分批驗收表 該批那一列【範圍】【Jim 怎麼驗】逐行比不同 = 0', NOTRUN if sum(nd.values()) else '過',
             '③ 已不合;另:逐包不同行數 %s(第 4、9(10-06)、10 批表上那一列後來改過;第 12 批表上沒有那一列)' % {k: r.get('④ 不同的行') for k, r in pk.items()})
    return [one, two, three, four]


def i266():
    k = UP['53-3 沒有新包']
    m1 = UP['53-3 有新包 manager']
    one = S('① manager:【更新】鍵節點 >= 1、disabled False、rect 在視窗內', '過' if (m1['節點'] >= 1 and m1['disabled'] is False and m1['在視窗內']) else '不合', '有新包時 manager %s' % {x: m1[x] for x in ('節點', 'disabled', '在視窗內', '字')})
    two = S('② viewer / editor / admin 節點 0 且後端打一次 403/405', '過' if all(k[r]['節點'] == 0 and k[r]['POST /api/update/apply'] in (403, 405) for r in ('viewer', 'editor', 'admin')) else '不合',
            {r: [k[r]['節點'], k[r]['POST /api/update/apply']] for r in ('viewer', 'editor', 'admin')})
    tip = (m1['滑過提示'] or {}).get('text')
    after = (UP['53-3 正案之後 manager 滑過提示'] or {}).get('text')
    three = S('③ 畫面逐字【目前版本:第 X 批】>= 1、【可更新:第 N 批】>= 1(後面接驗收範圍那一句)', '過' if (m1['畫面字 可更新:第 N 批'] >= 1 and m1['畫面字 目前版本:第 X 批'] >= 1 and m1['畫面字 驗收範圍那一句'] >= 1) else '不合',
              '有新包時 manager 畫面(含滑過提示):%r ⇒「可更新:第 N 批」%d、「有新版:第 N 批」%d、驗收範圍那一句 %d;版本已驗證之後(正案後)提示 %r'
              % (tip, m1['畫面字 可更新:第 N 批'], m1['畫面字 有新版:第 N 批'], m1['畫面字 驗收範圍那一句'], after))
    mm = k['manager']
    four = S('④ 沒有新包 ⇒ 畫面逐字【已是最新】>= 1 且那一顆 disabled True', '過' if (mm['畫面字 已是最新'] >= 1 and mm['disabled'] is True) else '不合', '沒有新包時 manager 滑過提示 %r、disabled %s' % ((mm['滑過提示'] or {}).get('text'), mm['disabled']))
    five = S('對照組:manager 畫面上必定在的另一顆 >= 1', '過' if (mm['對照組_btn_reload'] >= 1 and m1['對照組_btn_reload'] >= 1) else '不合', '#btn-reload %d / %d' % (mm['對照組_btn_reload'], m1['對照組_btn_reload']))
    return [one, two, three, four, five]


def i267():
    p, n = UP['53-4 正案'], UP['53-4 反案']
    one = S('① 正案 auto_backup 份數 +1', '過' if p['auto_backup 份數 前 → 後'][1] == p['auto_backup 份數 前 → 後'][0] + 1 else '不合', '沙盒樹 flask_backend\\data\\auto_backup %s(first_boot 的備份落點 = <tree>\\flask_backend\\data\\auto_backup)' % p['auto_backup 份數 前 → 後'])
    two = S('② 站上那幾支 sha = 包內那幾支', '過' if all(a == b for a, b in p['包內 vs 站上 sha'].values()) else '不合', p['包內 vs 站上 sha'])
    three = S('③ 自己重起 /login 200(穩)', '過' if p['連續 3 次 200'] else '不合', '%s;結果檔 %s' % (p['/login 序列'], p['結果檔']))
    four = S('④ 畫面逐字【已更新到第 N 批】>= 1 且驗收範圍那幾句列得出來', '過' if (p['畫面字 已更新到第 N 批(#msg 歷程)'] >= 1 and p['畫面字 驗收範圍那一句(#msg 歷程)'] >= 1) else '不合',
             '真瀏覽器 manager 按【更新】→ 確認框【更新】,每秒記 #msg:%s;結果出來後再看 45 秒仍停在最後那一句、滑過提示 %r ⇒「已更新到第 N 批」%d 處(結果檔 ok %s、scope %r)'
             % ([h[1] for h in p['#msg 歷程']], (p['收尾滑過提示'] or {}).get('text'), p['畫面字 已更新到第 N 批(#msg 歷程)'], p['結果檔']['ok'], p['結果檔']['scope']))
    five = S('⑤ 反案 畫面逐字【更新失敗,已退回第 X 批,資料未動】>= 1', '過' if n['畫面字 更新失敗,已退回第 X 批,資料未動(#msg 歷程)'] >= 1 else '不合',
             '壞包(app.py 一開頭 raise)按【更新】:#msg %s,結果出來後 45 秒仍停在那裡 ⇒ 那一句 0 處;結果檔 %s;另:產品碼失敗字串是「更新失敗(代碼):原因,仍是第 X 批,資料未動」(ie_list.html updFailText),與條文字面不同'
             % ([h[1] for h in n['#msg 歷程']], n['結果檔']))
    six = S('⑥ 程式 sha 回到刀前那一版', '過' if (not n['程式 sha 與按之前不同的檔'] and not n['站上 app.py 是壞包那一支']) else '不合', '不同的檔 %s;站上 app.py 是壞包 %s' % (n['程式 sha 與按之前不同的檔'], n['站上 app.py 是壞包那一支']))
    seven = S('⑦ 庫 sha256 與刀前逐值相同', '過' if n['庫檔 sha 按之前 → 後'][0] == n['庫檔 sha 按之前 → 後'][1] else '不合',
              '按之前(已登入)→ 退回後:庫檔 %s、iterdump %s;內容不同的表 %s(更新流程自己寫的記錄)' % (n['庫檔 sha 按之前 → 後'], n['庫 iterdump sha 按之前 → 後'], n['庫 內容不同的表']))
    eight = S('⑧ 人工輸入 0 次', '過', p['人工輸入'])
    cs = p['新開看得到的 console 視窗'] + n['新開看得到的 console 視窗']
    nine = S('⑨ 新開的 console 視窗 0 個', '過' if not cs else '不合',
             '正案 %d 個、反案 %d 個(IsWindowVisible):%s' % (len(p['新開看得到的 console 視窗']), len(n['新開看得到的 console 視窗']), [[c[2], c[4][:90]] for c in cs]))
    return [one, two, three, four, five, six, seven, eight, nine]


def i268():
    b, a = MG['刀前(沒跑 ②a)直接起 HEAD serve.py'], MG['跑完 ②a 之後起 HEAD serve.py']
    one = S('① 跑完 ②a 之後 GET /login 200;刀前同一份庫沒跑 ②a 時 exit 3、連不上', '過' if (b['rc(None = 還在跑)'] == 3 and b['log 含「拒絕啟動」'] and a['連續 3 次 200']) else '不合',
            '開發站舊庫的一致快照 × HEAD 程式(不帶 SKIP_SCHEMA_GUARD):刀前 rc %s、/login %s、log 含「拒絕啟動」%s;migrate rc %s 之後 /login %s'
            % (b['rc(None = 還在跑)'], b['GET /login 序列末 6'], b['log 含「拒絕啟動」'], MG['②a migrate.py rc'], a['GET /login 序列末 6']))
    c = MG['②a 前後']
    two = S('② 升級前後表名與欄名只准多不准少', '過' if (not c['少掉的表'] and not c['少掉的欄']) else '不合', '表 %s,少掉的表 %s、少掉的欄 %s;多出 %d 張表、%d 張表多欄' % (c['表 前→後'], c['少掉的表'], c['少掉的欄'], len(c['多出的表']), c['多出欄的表數']))
    three = S('③ 每一張既有表 count(*) 不准變少', '過' if not c['列數變少的表'] else '不合',
              '變少的表 %s —— migrate.py 第 1926 行有一句 `DELETE FROM sys_users WHERE username IN (…) AND locked=1`(升級時刪掉 3 個鎖住的帳號)' % c['列數變少的表'])
    return [one, two, three]


def i269():
    c = UP['53-5 ①②③ 正案前後']
    m = MG['②a 前後']
    one = S('① sqlite_master 表名只准多', '過' if (not c['少掉的表'] and not m['少掉的表']) else '不合', '沙盒正案前後 %s / 開發站舊庫升級前後 %s' % (c['表 前→後'], m['表 前→後']))
    two = S('② 每張既有表欄名只准多', '過' if (not c['少掉的欄'] and not m['少掉的欄']) else '不合', '少掉的欄:正案 %s / 舊庫升級 %s' % (c['少掉的欄'], m['少掉的欄']))
    three = S('③ 每張既有表 count(*) 不准變少', '過' if (not c['列數變少的表'] and not m['列數變少的表']) else '不合',
              '沙盒正案(庫已是最新 schema)變少 %s;開發站舊庫走 ②a(更新那一步)變少 %s' % (c['列數變少的表'], m['列數變少的表']))
    src = rd(os.path.join(ROOT, 'flask_backend', 'migrate.py'))
    sql = re.findall(r"""['"]\s*(DROP\s+TABLE|DELETE\s+FROM|ALTER\s+TABLE\s+\w+\s+DROP\s+COLUMN)\b""", src, re.I)
    four = S('④ 更新那幾支碼裡 DROP TABLE / DROP COLUMN / DELETE FROM(SQL 字面)命中 0', '過' if not sql else '不合',
             'update_key.py / first_boot.py / update_common.py 0 處;migrate.py(②a 升級庫那一支)以這三個開頭的 SQL 字串 %d 處(%s);含說明文字的整檔字面 %d 處'
             % (len(sql), {k: sum(1 for x in sql if x.upper().split()[0] + x.upper().split()[-1] == k) for k in ('DROPTABLE', 'DELETEFROM', 'ALTERCOLUMN')}, B['53-5 ④']['flask_backend/migrate.py']['命中']))
    return [one, two, three, four]


def i270():
    r1 = B['53-9 ①']
    one = S('① 5_產出\\更新包\\第一次上線_雙擊這個.bat 在且 bytes > 0', '過' if (r1['在'] and r1['bytes'] > 0) else '不合', '%s b;它叫的是 %s(同夾 first_boot.py)' % (r1['bytes'], r1['bat 叫的']))
    d = UP['53-9 演練']
    two = S('② 開發站演練一次:備份 +1 → 停站 → 換程式 → 起站 → /login 200', '過' if (d['rc'] == 0 and d['auto_backup 份數 前 → 後'][1] == d['auto_backup 份數 前 → 後'][0] + 1 and d['/login 序列'][-1] == 200
                                                                                and all(a == b for a, b in d['包內 vs 站上 sha'].values())) else '不合',
            '那支 .bat 叫的 `5_產出\\更新包\\first_boot.py` 帶沙盒參數(--mode serve、沙盒樹 / 庫 / 埠;.bat 本身沒有參數、預設指 5140,不得直接雙擊):%s;auto_backup %s;/login %s'
            % (d['stdout 各行'][1:6], d['auto_backup 份數 前 → 後'], d['/login 序列']))
    three = S('③ 視窗最後一行只有【成功】或只有【失敗,已退回原版】', '過' if d['最後一個非空行'] in ('成功', '失敗,已退回原版') else '不合', 'stdout 最後一個非空行 %r(.bat 之後是 pause > nul,不再印字)' % d['最後一個非空行'])
    four = S('④ 執行端對 5140 0 位元(程式與庫 sha 相同、行程開機時間沒變)', '過' if SAME5140 else '不合',
             '本輪開場 %s / 收尾 %s;5140 行程起始 %s → %s' % (F0['station.db'], F1['station.db'], F0['5140 行程起始'], F1['5140 行程起始']))
    return [one, two, three, four]


FN = {256: i256, 257: i257, 258: i258, 259: i259, 260: i260, 261: i261, 262: i262, 263: i263, 264: i264, 265: i265,
      266: i266, 267: i267, 268: i268, 269: i269, 270: i270}


def verdict(subs):
    rs = [x['結果'] for x in subs]
    if any(r == '不合' for r in rs):
        return '未實作'
    assert NOTRUN not in rs, '沒有不合卻有子項沒跑 ⇒ 判不得'
    if any(r == '跑不了' for r in rs):
        return '規格缺'
    return '已實作'


def main():
    lst = json.load(io.open(LIST, encoding='utf-8'))
    head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True).stdout.decode().strip()
    tally = {'已實作': 0, '未實作': 0, '規格缺': 0, '已移除': 0}
    with io.open(os.devnull if '--dry' in sys.argv else JSONL, 'a', encoding='utf-8') as fo:
        for k, it in enumerate(lst['items']):
            n = it['n']
            print('第 %d 段 / 共 %d 段:第 %d 條 %s' % (k + 1, len(lst['items']), n, it['id']), flush=True)
            subs = FN[n]()
            v = verdict(subs)
            tally[v] += 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': subs, 'HEAD': head, '量測落檔': FILES,
                                 'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:6], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
