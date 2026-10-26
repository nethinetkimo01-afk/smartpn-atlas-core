# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 13 批(第 181~195 條)判定工具。

判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
輸入:量測落檔 `9_待刪\\032_recheck\\b13_{seed,ui33,ui36,api36,pure}.json`(`tools\\acc_032_recheck_b13_probe.py`)
     ＋ 當場現撈:10_SPEC 原文、產品碼(HEAD)、DC 的那一刻落檔(`3_過程\\封存\\落檔_202609\\`、08_CHANGE_LOG 封存檔)、DC git、排程與本機群組。
輸出:每條一段 append 進 `第13批_結果.jsonl`;stdout 印表格列。
用法:python tools/acc_032_recheck_b13.py [--redo]
"""
import io
import json
import os
import re
import subprocess
import sys
import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
RESDIR = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(RESDIR, '第13批_清單.json')
JSONL = os.path.join(RESDIR, '第13批_結果.jsonl')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
ARC = os.path.join(DC, '3_過程', '封存', '落檔_202609')
CLOG9 = os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG_2026-09.md')
TOOLS = os.path.join(DC, '3_過程', '工具')
EDIT = os.path.join(ROOT, 'ie_model_edit.html')
DBPY = os.path.join(ROOT, 'flask_backend', 'database.py')
MIG = os.path.join(ROOT, 'flask_backend', 'migrate.py')
TODAY = '2026-10-25'


def rd(p):
    return io.open(p, encoding='utf-8', newline='').read()


def J(name):
    return json.load(io.open(os.path.join(BOX, name), encoding='utf-8'))


def JA(name):
    return json.load(io.open(os.path.join(ARC, name), encoding='utf-8'))


def git(*a, cwd=ROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, encoding='utf-8', errors='replace')
    return r.stdout.strip()


SEED, UI33, UI36, API36, PURE = J('b13_seed.json'), J('b13_ui33.json'), J('b13_ui36.json'), J('b13_api36.json'), J('b13_pure.json')
SP = rd(SPEC)
ED = rd(EDIT)
DB = rd(DBPY)


def S(name, res, got):
    return {'項': name, '結果': res, 'got': got}


# ── 181 §32-4 ───────────────────────────────────────────────────────────────
def i181():
    c = SEED['--compare']
    g = SEED['GET ie 回應']['第一列帶的四個計算欄']
    cur =json.load(io.open(os.path.join(DC, '3_過程', '_c879_cells.json'), encoding='utf-8'))
    s_cur = json.dumps(cur, ensure_ascii=False)
    f4 = ('normal_time_calc', 'standard_time_calc', 'theory_operators', 'production_target')
    one = S('① 落檔留得下那一趟回應原文、四個計算欄逐欄點得出來', '不合',
            '量表 cell_compare.py --compare 今天沙盒重跑(b13_seed.json):落檔 `_c879_cells.json` %d b、鍵 %s,四欄在落檔裡出現次數 %s'
            '(落檔只有 N / S / D、tally、不同那幾格,沒有回應原文);3_過程 現存那一份(10-05,N 454 / S 454 / D 0)四欄出現 %s;'
            '而同一條路 GET /api/model/<id>/ie 今天第一列帶的四欄 = %s(production_target 已在 2026-10-12 C-505 那一刀從回應拿掉)'
            % (c['落檔 bytes'], c['落檔鍵'], c['四個計算欄在落檔裡出現次數'], {f: s_cur.count(f) for f in f4}, g))
    cl = rd(CLOG9)
    i = cl.index('## C-879 . 2026-09-03')
    seg = cl[i:i + 6000]
    two_ok = ('本圈沒有量' in seg.replace('**', '').replace('★', '')) and ('7-5' in seg)
    two = S('② 後端 / 畫面兩格分開記;畫面那一格據實寫本圈 0 趟', '過' if two_ok else '不合',
            '08_CHANGE_LOG C-879 那一條:「比的是後端那一份;畫面 recalc() 是第二份實作,本圈沒有量 ⇒ 小項 7-5 仍 ⬜」(現撈命中 %s)' % two_ok)
    r = UI36['_c901_screen']
    three = S('③ 畫面那一格走真畫面(人看得到、按得下去、按了有變),API 通不算', '過' if r['rc'] in (0, 1) and UI36.get('_c901 合計') else '跑不了',
              '畫面那一份由 `_c901_screen.py` 量(Playwright 真登入表單、開 /ie-edit 四頁、對源頭格發 input 事件觸發 recalc());今天沙盒原樣跑一趟 %.1f 秒,'
              '甲 / 乙 N %d、乙趟活性證明 4 頁都把弄壞的衍生格寫回(%s)' % (r['sec'], UI36['_c901 合計']['甲']['N'],
                                                     [x['活性'] for x in UI36['_c901 乙趟觸發 / 活性']]))
    return [one, two, three]


# ── 182 §33-3 ───────────────────────────────────────────────────────────────
def i182():
    o = UI33['落檔']
    m = {x['條'][:1]: x for x in o['判準']}
    pre = ('母體:5140 現庫沒有 C879-STD(model 4 / stage 7 不在)⇒ 照 32-2 走 API 在沙盒重灌一顆 C879-STD(model %d / stage %d;'
           '裁斷機 post 兩組先建、legacy_key 沙盒直寫補上,見 b13_seed.json),`_c894_repro.py` 原樣跑(只改指沙盒、不截圖)' % tuple(SEED['C879-STD ids']))
    out = []
    names = {'①': '① 打錯那一次 API 非 200', '②': '② 打錯之後那一格 className 含 bad', '③': '③ 改對那一次 API 200',
             '④': '④ 改對那一次 payload 那一列有 layers_per_cut', '⑤': '⑤ 改對之後庫裡的值 = 改對的值(sqlite)'}
    for k in ('①', '②', '③', '④', '⑤'):
        x = m[k]
        got = x['實得']
        if k == '④':
            got = {kk: got.get(kk) for kk in ('zone', 'seq', 'layers_per_cut')} if isinstance(got, dict) else got
        out.append(S(names[k], '過' if x['合'] else '不合', '%s;實得 %s' % (pre if k == '①' else '同一趟', json.dumps(got, ensure_ascii=False))))
    out[2]['got'] += ';畫面訊息「%s」' % o['第二刀_改對']['訊息']['msg']
    out[4]['got'] += ';重整後那一格 %s' % o['第二刀_改對']['重載後那一格']['value']
    return out


# ── 183 §34-2 ───────────────────────────────────────────────────────────────
def i183():
    a = [SEED['C879-STD 灌完']['該版 post_actual'], SEED['seed C879-STD 第3次']['數']['該版 post_actual'], SEED['seed C879-STD 第4次']['數']['該版 post_actual']]
    tot = [SEED['C879-STD 灌完']['model_ie_post_actual 全表'], SEED['seed C879-STD 第3次']['數']['model_ie_post_actual 全表'], SEED['seed C879-STD 第4次']['數']['model_ie_post_actual 全表']]
    sent = [SEED['seed C879-STD']['第二次']['seed落檔']['post實際人數送出格數'], SEED['seed C879-STD 第3次']['seed落檔']['post實際人數送出格數'], SEED['seed C879-STD 第4次']['seed落檔']['post實際人數送出格數']]
    one = S('① 時序:清完之後再存、再數 ⇒ 沒長回來', '過' if a[0] >= 1 and len(set(a)) == 1 and len(set(tot)) == 1 and min(sent) >= 1 else '不合',
            '沙盒庫(5140 複本,M046 已跑過:post_actual 開場 %d 列、NULL %d)同一顆 C879-STD 走 PUT ie_row 連存三次(每次 post 實際人數送出 %s 格):'
            '該版 post_actual %s、全表 %s、post_op_id NULL %s' % (SEED['開場']['model_ie_post_actual 全表'], SEED['開場']['post_actual post_op_id NULL'], sent, a, tot,
                                                         SEED['seed C879-STD 第4次']['數']['post_actual post_op_id NULL']))
    two = S('② 表級閂:故意寫一列 NULL ⇒ 必須被擋', '過' if SEED['34-2 ② NULL 寫入'].startswith('IntegrityError') and SEED['34-2 ② 對照組 0 寫入'].startswith('INSERT 成功') else '不合',
            '沙盒庫直寫 post_op_id = NULL ⇒ %s;對照組 post_op_id = 0 ⇒ %s(寫完刪掉)' % (SEED['34-2 ② NULL 寫入'], SEED['34-2 ② 對照組 0 寫入']))
    reader = 'k = r[1] if r[1] else (r[2] or \'\')'
    rc, diff = git('show', '3e63911', '--', 'flask_backend/database.py')
    changed = [ln for ln in diff.splitlines() if ln[:1] in '+-' and reader in ln and not ln[1:].strip().startswith(('★', '#'))
               and '`' not in ln]
    mp = SEED['34-2 ③ model_post_op']
    three_ok = (reader in DB) and not changed and mp['min_id'] >= 1 and mp['DDL 有 AUTOINCREMENT']
    three = S('③ 讀取端一行都不必改(現查沒動)+ 真值是 AUTOINCREMENT 正整數(現查最小值)', '過' if three_ok else '不合',
              '產品碼 database.py 讀取端那一句現在還在(%s);M046 那一刀 commit 3e63911 對它的 +/- 程式行 %d 行(只在註解裡提到);'
              'model_post_op DDL AUTOINCREMENT %s、最小 id %s(沙盒庫 %s 列)' % (reader in DB, len(changed), mp['DDL 有 AUTOINCREMENT'], mp['min_id'], mp['n']))
    rc2, _ = git('merge-base', '--is-ancestor', '3e63911', 'HEAD')
    mig = "'id': 'M046'" in rd(MIG)
    four = S('④ M046 在版本線上(不是某台機器手改)', '過' if (rc2 == 0 and mig and SEED['34-2 ④ 沙盒庫 schema_migrations M046']) else '不合',
             'migrate.py 有 M046:%s;引入它的 commit 3e63911(2026-09-04 09:12)是 HEAD 的祖先:%s;5140 複本 schema_migrations 有 %s'
             % (mig, rc2 == 0, SEED['34-2 ④ 沙盒庫 schema_migrations M046']))
    return [one, two, three, four]


# ── 184 §第36部(驗收欄 = 35-5 那三句)─────────────────────────────────────
def i184():
    uid = ps("(Get-ScheduledTask -TaskName 'SMARTPN_KEEPER').Principal.UserId")
    lvl = ps("(Get-ScheduledTask -TaskName 'SMARTPN_KEEPER').Principal.RunLevel")
    state = ps("(Get-ScheduledTask -TaskName 'SMARTPN_KEEPER').State")
    trg = ps("(Get-ScheduledTask -TaskName 'SMARTPN_KEEPER').Triggers | ForEach-Object { $_.Repetition.Interval }")
    adm = ps("(net localgroup Administrators) -join '|'")
    jim_admin = 'jim' in [x.strip().lower() for x in adm.split('|')]
    one = S('① 現查 KEEPER 的 principal 與本節這一格相同 + jim 在不在 Administrators(證「改不了」不是藉口)', '不合' if jim_admin else '過',
            '本節逐字「沒有動 SMARTPN_KEEPER 的 principal(jim 不在 Administrators,改不了)」;今天實查 principal UserId=%s / RunLevel=%s / 排程狀態 %s;'
            '本機 Administrators 成員裡有 jim:%s ⇒「jim 不在 Administrators,改不了」那一句現在不成立' % (uid, lvl, state, jim_admin))
    un = rd(os.path.join(DC, '3_過程', '未解清單.md'))
    on_list = any(w in un for w in ('5 分鐘縮短', '看門狗自己死', '最壞仍是 5 分鐘'))
    gap = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    on_gap = any(w in gap for w in ('5 分鐘縮短', '看門狗自己死了', '最壞仍是 5 分鐘'))
    two = S('② KEEPER 觸發間隔仍是 5 分鐘 + 它在未解清單上還在', '過' if ('PT5M' in trg and on_list) else '不合',
            '觸發間隔 %s(PT5M = 5 分鐘);`3_過程\\未解清單.md`(%d 行)查「5 分鐘縮短 / 看門狗自己死 / 最壞仍是 5 分鐘」命中 %s、07_GAP 命中 %s'
            '(全 DC 只有 10_SPEC 35-5 自己那一句)' % (trg.replace('\n', ','), un.count('\n'), on_list, on_gap))
    i = SP.index('## 35-5 ')
    still = '沒有★證明【真的當掉時它會偵測到並重起】' in SP[i:i + 800]
    three = S('③ 要說【看門狗自己死了】解掉了,必須真的殺看門狗再量;沒做就據實記本圈 0 趟', '過' if still else '不合',
              '本輪 0 趟(殺看門狗要在真 5140 上動作,不碰);10_SPEC 35-5 ③「沒有證明真的當掉時它會偵測到並重起」原文仍在:%s,沒有任何一處寫成已解' % still)
    return [one, two, three]


# ── 185 §36-1 ───────────────────────────────────────────────────────────────
def i185():
    w = UI36['_c901 落檔字樣']
    n2 = UI36['_c901 落檔逐格留兩層字面的格數']
    arc = JA('C1016_畫面逐格_世界二_NOMERGE.json')
    s_arc = json.dumps(arc, ensure_ascii=False)
    one = S('① 落檔留得下那一格是從 DOM 撈的(選擇器 + 撈到的字面)', '不合',
            '畫面量表 `_c901_screen.py` 的落檔只記每頁 N / S / D / 量不到,逐格只留不同與量不到那幾格;今天沙盒重跑那一份(C901_out.json)'
            '「selector / 選擇器 / querySelector」字樣 %s,帶 value + full 兩層字面的只有乙趟活性證明 %d 格(母體 %d 格);'
            '那一刻落檔 C1016_畫面逐格_世界二_NOMERGE.json「selector / 選擇器」%d / %d' % (w, n2, UI36['_c901 合計']['甲']['N'], s_arc.count('selector'), s_arc.count('選擇器')))
    cl = rd(CLOG9)
    i = cl.index('## C-901 . 2026-09-04')
    seg = cl[i:i + 6000]
    ok2 = ('甲趟 N = 460 / S = 441 / D = 19' in seg) and ('460 / 460 / 0' in rd(CLOG9))
    two = S('② 後端 / 畫面兩格分開記(後端過了只准寫後端過)', '過' if ok2 else '不合',
            'C-901 那一條只記畫面那一份(甲 / 乙 460 / 441 / 19,小項 7-5 的證據格指 C901 落檔);後端 460 / 460 / 0 記在 C-879 與後端那一支,沒有拿後端的數字寫畫面(現撈命中 %s)' % ok2)
    cc = UI36['_c901 對照組']
    seed_diff_cells = SEED['--compare']['N/S/D']
    ok3 = all(x['中'] for x in cc)
    three = S('③ 造一格後端對而畫面錯 ⇒ 兩格一綠一紅', '過' if ok3 else '不合',
              '今天沙盒:畫面量表對照組在 4 頁各注入一格 data-full(只動 DOM,後端庫沒動)⇒ 4 頁全中(%s);後端那一支同一顆樣本 N/S/D %s,'
              '注入的那幾格(裁斷機 seq 1 正常時間 / 針車主流 / 成型主流 / 打粗 seq 1 標準時間)不在後端 12 格不同裡 ⇒ 那一格後端綠、畫面紅' % ([x['why'] for x in cc], seed_diff_cells))
    return [one, two, three]


# ── 186 §36-3 ───────────────────────────────────────────────────────────────
def i186():
    n2 = UI36['_c901 落檔逐格留兩層字面的格數']
    one = S('① 落檔逐格留兩個字面(顯示那一層 + 完整精度那一層)', '不合',
            '畫面量表落檔(今天沙盒重跑 + 那一刻 C1016 / C901 兩份)只有乙趟活性證明每頁 1 格留 value + full(今天 %d 格,例 %s);'
            '其餘 %d 格公式欄只留計數' % (n2, UI36['_c901 乙趟觸發 / 活性'][0]['活性'], UI36['_c901 合計']['甲']['逐欄性']['公式']['N']))
    m = re.search(r'//\s*寫回一個衍生格：(.*)\n', ED)
    code = m.group(1).strip() if m else None
    spec_q = '`data-full` 留完整精度、`value` 照 Excel 小數位'
    beh = "el.setAttribute('data-full', (v===null||v===undefined)?'':String(v));" in ED
    two = S('② 從產品碼現撈 putVal() 那一句,與本節比', '過' if (code and beh) else '不合',
            '產品碼 ie_model_edit.html putVal() 上方逐字「%s」;本節引的是「%s」—— 差一個「的」字;未被取代那半句(data-full 留完整精度)'
            '碼上 setAttribute(\'data-full\', String(v)) 在:%s;value 那半句已被 2026-09-05 第 40 部取代(一位小數)' % (code, spec_q, beh))
    d = UI36['36-3 ③ 顯示層比一次']
    th = [x['顯示層 逐欄 D / 該欄母體格'].get('理論人數') for x in d]
    ok3 = all(v and v[0] == v[1] and v[1] > 0 for v in th) and all(x['完整精度那一層 公式欄 D'] < x['顯示那一層 公式欄 D'] for x in d)
    three = S('③ 拿顯示那一層去比一次 ⇒ 整欄翻紅', '過' if ok3 else '不合',
              '今天沙盒 NOMERGE 四頁,同一支 compare()、同一份 DOM,把衍生格的 data-full 換成 value 再比:公式欄 D 完整精度 %s → 顯示層 %s;'
              '理論人數那一欄逐頁 %s(不同 / 該欄格數,整欄紅);標準時間 / 正常時間欄 0 格紅(那幾格本來就只有一位小數)'
              % ([x['完整精度那一層 公式欄 D'] for x in d], [x['顯示那一層 公式欄 D'] for x in d], th))
    return [one, two, three]


# ── 187 §36-4 ───────────────────────────────────────────────────────────────
def i187():
    p = PURE
    a, b = p['36-4 ① 破折號'], p['36-4 ① 空格']
    ok1 = a['「—」對 null'] and not a['「—」對 0'] and b['空格 對 null'] and not b['空格 對 0'] and not b['畫面空格 對 Excel 0']
    one = S('① 破折號 ≡ null、空格 ≡ null 而空格與 0 是兩件事(各配一組對照)', '過' if ok1 else '不合',
            '畫面量表 `_c901_screen.py` 的 scr_val / xl_val / same 原樣餵:%s;%s' % (a, b))
    c = p['36-4 ② 相對誤差']
    ok2 = c['只差末位 0.1+0.2 對 0.3'] and not c['差在第三位 1.23 對 1.24']
    two = S('② 相對誤差 <= 1e-9:只差末位判相同、差在第三位判不同', '過' if ok2 else '不合', '同一支 same():%s' % c)
    d = p['36-4 ③ 顯示不一致不併進 D']
    tot = UI36['_c901 合計']['甲']
    ok3 = d['顯示錯而值對']['D'] == 0 and d['顯示錯而值對']['顯示不一致'] == 1 and d['對照(顯示對)']['顯示不一致'] == 0
    three = S('③ 顯示字面另記一格,【顯示不一致】不併進 D', '過' if ok3 else '不合',
              '最小母體餵 compare():%s;今天沙盒真畫面那一趟 甲 D %d、顯示不一致 %d(兩個數字分開)' % (d, tot['D'], tot['顯示不一致']))
    return [one, two, three]


# ── 188 §36-10-2 ────────────────────────────────────────────────────────────
def i188():
    sets = len(re.findall(r"setAttribute\('data-auto'\s*,\s*'1'\)|data-auto=\"1\"'\s*\+|' data-auto=\"1\"'", ED))
    repl = '禁止頂替——實際人數未填就是空格(placeholder『人工判斷』),不放理論人數、不標 data-auto' in ED
    autos = [x['data-auto="1" 節點數'] for x in UI36['36-3 ③ 顯示層比一次']]
    one = S('① 從產品碼現撈 L1236~1239 那一段,與本節比', '不合' if (repl or sets == 0) else '過',
            'C-620 那四行註解(null ⇒ 先放理論人數並標 data-auto="1"…)還在 ie_model_edit.html,但緊接著 2026-10-12(中樞 20261012_1045 條 1)'
            '那一行逐字「禁止頂替——實際人數未填就是空格…不放理論人數、不標 data-auto」(命中 %s);全檔設 data-auto="1" 的寫法 %d 處;'
            '今天沙盒真畫面四頁 data-auto="1" 節點 %s ⇒ 本節「畫面帶 data-auto="1"」那一個性質現在不成立(規格與碼打架)' % (repl, sets, autos))
    t = SEED['36-10-2 ② 那 18 格']
    ok2 = t['非 NULL'] == 0 and t['撈不到'] == 0 and t['NULL'] >= 18
    two = S('② 那 18 格逐格印 NULL / 非 NULL / 撈不到', '過' if ok2 else '不合',
            '5140 現庫沒有 C879-STD(model 4 / stage 7);沙盒重灌那一顆 seq 2、Excel 實際人數空白的分區 %d 格(18 格 + C-995 刪掉的 STF 其它直工 seq 2 那 1 格):'
            'NULL %d / 非 NULL %d / 撈不到 %d;那一刻落檔 C1010_item10_DB核對_實得.json(model 4)18 / 0 / 0'
            % (t['格數(Excel seq2 實際人數空白)'], t['NULL'], t['非 NULL'], t['撈不到']))
    b = PURE['36-10-2 ③ 造一格算錯的自動值']
    ok3 = b['算錯(1.72 vs 理論 0.22)']['條三盲區'] == 1 and b['對照(0.22 = 理論)']['條三盲區'] == 0
    three = S('③ 造一格真的算錯的自動值 ⇒ 必須翻紅', '過' if ok3 else '不合',
              '畫面量表 compare() 原樣餵:%s(C-1011 案 F 的同一形狀:由條三盲區那把尺看見);註:verdict() 只看 D / 量不到 / N / 對照組,盲區不進總判(%s)'
              % (b, PURE['36-10-2 ③ verdict() 對盲區那一格']))
    return [one, two, three]


# ── 189 §36-11 ──────────────────────────────────────────────────────────────
def i189():
    return [S('驗收欄 = 驗收缺(執行端補 · 要 Jim 裁);本條本身沒有可驗的判準', '規格缺', 'v3 驗收方式欄逐字「驗收缺 … 要 Jim 裁 —— 本條條文只有掃描輸出 … 裁定寫在 36-11-2;本條本身沒有可驗的判準,不另立」')]


# ── 190 §36-11-1 ────────────────────────────────────────────────────────────
def i190():
    g = UI36['36-11-1 ① 真畫面']
    code = 'if(gi.pos>0) return;' in ED
    rows = g.get('逐道(群內)') or {}
    ok1 = code and rows and all(v and v['ac'] == 0 for v in rows.values()) and g['群首那一格 class'] == ['ghc'] and g['群外各道 input.ac 合計'] > 0
    one = S('① 站沒錯:現撈 if(gi.pos>0) return + 真畫面上那幾格都沒有 ac', '過' if ok1 else '不合',
            '產品碼那一句在:%s;今天沙盒真畫面(5140 複本裡的真合併群 id %s,model %s / stage %s / 裁斷機,群內 %s 道)逐道 input.ac %s、群首 class %s;'
            '對照:同頁群外 %d 道 input.ac 合計 %d' % (code, g.get('群 id'), g.get('model_id'), g.get('stage_id'), len(rows),
                                             {k: v['ac'] for k, v in rows.items()}, g['群首那一格 class'], g['群外道數'], g['群外各道 input.ac 合計']))
    u = PURE['36-11-1 ② 選擇器命中 0']
    ok2 = u['量不到'] == 1 and u['S+D+量不到'] == u['N']
    two = S('② 尺沒錯:報【量不到】而不是【相同】', '過' if ok2 else '不合', '畫面量表 compare() 原樣餵一格選擇器命中 0:%s' % u)
    i = SP.index('### 36-11-2 ')
    ok3 = '合併群內各道的那一格 ★★**仍在母體裡**' in SP[i:i + 3000]
    three = S('③ 母體定義有沒有寫【被合併掉的那幾格】算不算', '過' if ok3 else '不合',
              '10_SPEC 36-11-2 裁定條一逐字「合併群內各道的那一格仍在母體裡(Excel 那一側有那一格)⇒ 不得從母體排除」(現撈命中 %s);條二「畫面命中 0 ⇒ 據實記量不到」' % ok3)
    return [one, two, three]


# ── 191 §36-11-6(驗收欄是執行端自立)──────────────────────────────────────
RULE_PAT = re.compile(r'chk\(|raise Bad\(|assert |pull\(|TOL =')


def i191():
    tools = ('cell_compare.py', '_c901_screen.py', '_c999_item10_duizhaobiao.py')
    dflt = {}
    for f in tools:
        s = rd(os.path.join(TOOLS, f))
        m = re.search(r"MODEL_KEY = os\.environ\.get\('DC_SAMPLE_MODEL_KEY'\) or (.+)", s)
        dflt[f] = m.group(1).strip() if m else None
    yb = rd(os.path.join(TOOLS, 'c1016_yangben.py'))
    nm = re.search(r"SAMPLE_NOMERGE = \('([^']+)'", yb).group(1)
    one = S('① 三支不帶環境變數 ⇒ 樣本 = C879-STD;帶了 ⇒ 樣本 = 帶的值', '不合',
            '三支現在的預設 = %s,c1016_yangben.SAMPLE_NOMERGE = %s(C-1016 / 36-13 條一把預設改成無合併群那一顆)⇒ 不帶時是 %s,不是 C879-STD;'
            '帶了 ⇒ 帶的值:今天沙盒 DC_SAMPLE_MODEL_KEY=C879-STD 那一趟 seed 真的建在 C879-STD(model %s)' % (dflt, nm, nm, SEED['C879-STD ids'][0]))
    miss = {}
    for f in tools:
        rc, old = git('show', 'dca2b5a0:DC/3_過程/工具/%s' % f, cwd=r'D:\smartpn-datacenter')
        now = rd(os.path.join(TOOLS, f))
        ol = [ln.rstrip('\r') for ln in old.splitlines() if RULE_PAT.search(ln)]
        nl = set(ln.rstrip('\r') for ln in now.splitlines())
        miss[f] = {'C-1013 前判準面行數': len(ol), '今天逐位元還在': sum(1 for ln in ol if ln in nl), '不在': len([ln for ln in ol if ln not in nl])}
    ok2 = all(v['不在'] == 0 for v in miss.values())
    two = S('② 判準面原有那些行逐支逐行逐位元相同、少 0 改 0(口徑乙)', '過' if ok2 else '不合',
            '對 DC git dca2b5a0(C-1013 開場那一顆)的三支逐行比(chk( / raise Bad( / assert / pull( / TOL =):%s' % miss)
    three = S('③ 新樣本前提 N1~N4 當場 assert,合 4 不合 0', '跑不了',
              '那一刻的新樣本 C1013-NOMERGE-0908022633 與 N3 對照組 C879-STD 群 41 今天都不在 5140(seed 段實查 model_key 命中 %s、group id 41 命中 %d);'
              '沙盒重灌的 C879-STD 沒有合併群 ⇒ N3「同一把尺在 C879-STD 上數得到 1 個(id 41)」母體查不到' % (SEED['5140 現庫樣本'], SEED['5140 現庫 group id 41']))
    four = S('④ 第 10 項 9 條判準合 9 不合 0、量不到 0', '跑不了',
             '`_c999_item10_duizhaobiao.py` 的母體要 C879-STD(群 41)與那一刻的 NOMERGE 兩顆同時在;5140 現庫兩顆都不在(同上)⇒ 母體查不到;本輪沒有重造群 41')
    five = S('⑤ C879-STD 合併群 id 41 一個字沒動', '不合',
             '5140 現庫 model_key=C879-STD 命中 %d、model_ie_process_group id=41 命中 %d ⇒ 那一個群(連同那一顆 Model)今天不在了'
             % (SEED['5140 現庫樣本']['C879-STD'], SEED['5140 現庫 group id 41']))
    return [one, two, three, four, five]


# ── 192 §36-11-7 ────────────────────────────────────────────────────────────
def i192():
    m = re.search(r'\nMODEL_EOLR = \(([^)]*)\)', DB)
    me = m.group(1) if m else None
    co = 'def coerce_model_eolr(' in DB
    pre, aft = SEED['36-11-7 前(第一刀之前)']['第二次']['seed落檔'], SEED['seed C879-STD']['第二次']['seed落檔']
    pre_stf = sum(1 for x in pre['refused'] if '60／120' in str(x['resp'].get('error', '')))
    ok1 = co and me and pre_stf == 10 and len(aft['refused']) == 0
    one = S('① 現撈 coerce_model_eolr() 與它准的那組值 + 寫成功 / 被拒前後', '過' if ok1 else '不合',
            '產品碼 database.py coerce_model_eolr() 在:%s、MODEL_EOLR = (%s);今天沙盒同一份母體:C-1013 第一刀之前的寫法(版本鍵送製程層 190)寫成功 %d / 被拒 %d'
            '(其中 STF 段 %d 列 HTTP 400「EOLR 版本只有 60／120(實得 190)」)→ 現在的寫法 寫成功 %d / 被拒 %d(與本節 37 / 10 → 47 / 0 相同)'
            % (co, me, pre['wrote'], len(pre['refused']), pre_stf, aft['wrote'], len(aft['refused'])))
    n = aft['post實際人數送出格數']
    pp = SEED['36-11-7 第二刀之前的放行條件']['run']
    stop ='post 實際人數】一格都沒送出去' in pp['tail'] and pp['rc'] != 0
    two = S('② post實際人數送出格數 印得出來且不是 0;是 0 ⇒ 當場停', '過' if (n and n > 0 and stop) else '不合',
            '今天沙盒 seed 落檔 post實際人數送出格數 = %s;對照:把放行條件換回 C-1013 第二刀之前(沒有 post:: 那一段)⇒ 量表當場停(rc %s,「post 實際人數一格都沒送出去 ⇒ 母體不成立」)'
            % (n, pp['rc']))
    rc, lg = git('log', '--all', '--format=%h|%ad|%cd', '--date=short')
    n0908 = sum(1 for ln in lg.splitlines() if ln.split('|')[1:] and ('2026-09-08' in ln.split('|')[1:]))
    q3 = [x for x in JA('C1013_探針_post實際人數_實得.json')['判準'] if x['號'] == 'Q3'][0]
    ok3 = n0908 == 0 and q3['過']
    three = S('③ 該圈產品碼 numstat 0 位元 + 對照組證過站兩個名字都收', '過' if ok3 else '不合',
              'C-1013 那一圈 = DC commit dca2b5a0(09-08 02:03)→ df70c291(02:42);產品 repo 全部分支 2026-09-08 的 commit %d 個 ⇒ 該圈產品碼 0 位元;'
              '對照組 C1013_探針_post實際人數_實得.json Q3:%s' % (n0908, q3['實得']))
    return [one, two, three]


# ── 193 §36-12-1 ────────────────────────────────────────────────────────────
def i193():
    L = JA('C1014_群層合計_實得.json')
    s = json.dumps(L, ensure_ascii=False)
    gs = []
    for v in (L.get('實得') or {}).values():
        if isinstance(v, dict):
            for kk, vv in v.items():
                if '群格' in str(kk) or (isinstance(vv, dict) and '群格' in vv):
                    gs.append(kk)
    ok1 = s.count('群格') > 0 and s.count('input.ghc') > 0 and '"gid"' in s
    one = S('① 落檔留得下群首那一格是從 data-ghc 撈的(選擇器 + 撈到的字面)', '過' if ok1 else '不合',
            '那一刻落檔 C1014_群層合計_實得.json:「群格」%d 筆(每筆 gid / value / display;gid = 那一格 data-ghc 屬性的值,三顆 41 / 14 / 40 各三趟),'
            '選擇器 input.ghc 寫在判準 D2 / E6 那幾條裡 %d 處;「data-ghc」這個屬性名本身 %d 處(量表碼 JS_READ 是 input.ghc + getAttribute(\'data-ghc\'))'
            % (s.count('群格'), s.count('input.ghc'), s.count('data-ghc')))
    b1 = [x for x in L['判準'] if x['條'].startswith('B1@')]
    two = S('② 兩側抬完各印一個數字 + 印出抬的那一步用了哪一條(3-4 / 38-3-1-b)', '不合',
            '同一份落檔:B1 三顆 乙 / 丙 各印一個數字(%s);而「3-4」「38-3-1-b」字樣 %d / %d ⇒ 條文出處只在量表碼開頭的註解裡,落檔點不出來'
            % ([(x['實得']['乙'], x['實得']['丙']) for x in b1], s.count('3-4'), s.count('38-3-1-b')))
    q1 = '同群組小計【只計一次】(讀 ie_process_group.headcount);未入群的照自己的' in SP
    q2 = '12 合併後小計 ★段層 ＋ 群組 ⇒ ★母體改指規格 3-4【同群組小計只計一次】那一條' in SP
    three = S('③ 這一節沒有出現一條不在那兩節裡的規則', '過' if (q1 and q2) else '不合',
              '36-12-1 的三句:群首格 = 群層合計(事實)、Excel = 列層實際人數(事實)、兩者抬到分區小計再比(引 3-4 / 38-3-1-b);'
              '3-4 那一句在 10_SPEC 原文:%s;38-3-1-b 第 12 種那一句:%s;「不得直接比」引的是 36-11-2 條二(既有裁定)' % (q1, q2))
    return [one, two, three]


# ── 194 §36-12-2 ────────────────────────────────────────────────────────────
def i194():
    a = API36['36-12-2 逐顆']
    h = API36['36-12-2 一顆例子(有群外 NULL 道)']
    ok1 = a['算得出來顆數'] > 0 and a['重複計 != 乙'] > 0
    one = S('① 等式右邊兩個總和各印一格 + 群內各道也加進去必須翻紅', '過' if ok1 else '不合',
            '今天沙盒(5140 複本裡的真合併群)量表 recompute() 原樣算 %d 顆:每顆印 Σ未入群 ac_eff / Σheadcount(例 %s / %s);群內各道也加進去那個數 ≠ 後端 %d 顆'
            '(其餘 %d 顆群內各道 ac_eff 加總 = 0,重複計 = 後端,這幾顆反面數量不出來)' %(a['算得出來顆數'], h['Σ未入群 ac_eff'] if h else None, h['Σheadcount'] if h else None,
                                          a['重複計 != 乙'], a['算得出來顆數'] - a['重複計 != 乙']))
    ok2 = bool(h) and abs(h['乙 後端'] - h['丙 量表(NULL 取理論人數)']) <= 1e-9 and abs(h['乙 後端'] - h['丙0(NULL 取 0)']) > 1e-9
    two = S('② ac_eff 為 NULL 時取理論人數:逐道印值 / 取代成什麼;取成 0 必須翻紅', '過' if ok2 else '不合',
            '逐道兩格印得出來(落檔「逐道」);但 %d 顆裡唯一一顆有群外道實際人數 NULL 而理論人數有值的(model %s / stage %s):後端 zone_actual %s、'
            '照本節(NULL 取理論人數)%s ≠ 後端,取成 0 反而 = 後端 %s ⇒ 取成 0 沒有翻紅、條 A 等式在這一顆不成立;後端 2026-10-12(中樞 20261012_1045 條 1)'
            '起「實際人數未填不頂替、不計入」(zone_actual_missing %s)' % (a['算得出來顆數'], h and h['model_id'], h and h['stage_id'], h and h['乙 後端'],
                                                                   h and round(h['丙 量表(NULL 取理論人數)'], 6), h and h['丙0(NULL 取 0)'], h and h['zone_actual_missing']))
    r3 = API36['36-12-2 ③ 沒有群']
    three = S('③ 餵一顆沒有群的 Model ⇒ 必須丟例外', '過' if r3.startswith('Bad') else '不合',
              '沙盒 NOMERGE 那一顆(groups %d)的真回應餵 recompute() ⇒ %s' % (API36['36-12-2 ③ 那一顆 groups 長度'], r3))
    return [one, two, three]


# ── 195 §36-12-5 ────────────────────────────────────────────────────────────
def i195():
    x = API36['36-12-5']
    src = rd(os.path.join(TOOLS, '_c1014_qunceng_heji.py'))
    full = "gs = sqall('select g.*, m.model_key from model_ie_process_group g'" in src
    ok1 = full and x['工具現數 群數(全庫機械枚舉)'] == x['直接 COUNT(*)']
    one = S('① 母體從 model_ie_process_group 全庫現撈並印出列數', '過' if ok1 else '不合',
            '量表 mudi() 那一句是全表 select(%s);今天沙盒(5140 複本)工具現數 %d 群 = 直接 COUNT(*) %d,併成 %d 顆' % (full, x['工具現數 群數(全庫機械枚舉)'], x['直接 COUNT(*)'], x['顆數']))
    L = JA('C1014_群層合計_實得.json')
    tags = sorted((L.get('實得') or {}).keys())
    ok2 = set(tags) >= {'@41', '@14', '@40'} and 'C914-FILL' in json.dumps(L['母體'], ensure_ascii=False)
    two = S('② 逐顆各一份實得(含 C914-FILL 那兩個群),第一顆過了不替別顆背書', '過' if ok2 else '不合',
            '那一刻落檔 C1014_群層合計_實得.json(2026-09-11):實得逐顆 %s、判準逐顆各 17~18 條、@14 / @40 = C914-FILL 兩個群;'
            '今天 5140 現庫三個群都不在(C914-FILL 命中 %d),母體已變成 %d 群' % (tags, SEED['5140 現庫樣本']['C914-FILL'], x['直接 COUNT(*)']))
    ok3 = x['M1 判'] is False and 'M1' in x['NG']
    three = S('③ 規格這張表 == 工具現數;新開一個群之後必須當場叫', '過' if ok3 else '不合',
              '今天沙盒:規格那張表 %s vs 工具現數 %d 群 ⇒ 量表自己那一條 M1 判不合(NG %s)⇒ 當場叫了' % (x['規格那張表'], x['工具現數 群數(全庫機械枚舉)'], x['NG']))
    return [one, two, three]


FN = {181: i181, 182: i182, 183: i183, 184: i184, 185: i185, 186: i186, 187: i187, 188: i188, 189: i189, 190: i190,
      191: i191, 192: i192, 193: i193, 194: i194, 195: i195}


def verdict(subs):
    rs = [x['結果'] for x in subs]
    if any(r == '不合' for r in rs):
        return '未實作'
    if any(r == '跑不了' for r in rs) or any(r == '規格缺' for r in rs):
        return '規格缺'
    return '已實作'


def main():
    redo = '--redo' in sys.argv
    lst = json.load(io.open(LIST, encoding='utf-8'))
    head = git('rev-parse', '--short', 'HEAD')[1].strip()
    tally = {'已實作': 0, '未實作': 0, '規格缺': 0, '已移除': 0}
    with io.open(os.devnull if '--dry' in sys.argv else JSONL, 'a', encoding='utf-8') as fo:
        for k, it in enumerate(lst['items']):
            n = it['n']
            print('第 %d 段 / 共 %d 段:第 %d 條 %s' % (k + 1, len(lst['items']), n, it['id']), flush=True)
            subs = FN[n]()
            v = verdict(subs)
            tally[v] += 1
            rec = {'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': subs, 'HEAD': head,
                   '量測落檔': ['b13_seed.json', 'b13_ui33.json', 'b13_ui36.json', 'b13_api36.json', 'b13_pure.json'],
                   'at': datetime.datetime.now().isoformat(timespec='seconds'), 'redo': redo}
            fo.write(json.dumps(rec, ensure_ascii=False) + '\n')
            print('   %s  %s' % (v, ' / '.join('%s %s' % (x['項'][:2], x['結果']) for x in subs)), flush=True)
    print('合計', tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
