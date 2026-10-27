# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 9 批(第 121~135 條 / 共 225)判定。判法 = `判法_先寫死_20261027.md`(一字不改)。

讀量表落檔(`D:\\smartpn-station\\沙盒\\p225\\b09\\b09_*.json`,`tools\\pending_225_b09_probe.py` 五段),
逐條拆子項記 過 / 不合 / 跑不了 → 判定;寫 `第09批_結果.jsonl`;另跑量表自檢紅向(記憶體複本,不動任何檔)。
121 / 122 的 (a)~(i) 判準行照抄第 8 批 `pending_225_b08.py` 第 120 條那一段(資料來源換成本輪重跑的落檔)。
133 的 (a)(b)(e)(f)(g) 判準行照抄「查 · 已實作退回」第 20 批 `acc_032_recheck_b20.py` 第 289 條那一段。
用法:python tools/pending_225_b09.py [--show]
"""
import copy
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第09批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b09')
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
DAY = '2026-10-27'
P, F, X = '過', '不合', '跑不了'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
SELF_AUTH = {123, 124, 125}          # v3 驗收欄是「執行端補 · 執行端自立 · 待中樞追認」的


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:900]


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def load():
    D = {k: jl(os.path.join(BOX, 'b09_%s.json' % k)) for k in ('pure', 'api', 'ui', 'tree')}
    D['acct'] = jl(os.path.join(BOX, 'b09_acct_from_b08_api.json'))
    D['a289'] = jl(os.path.join(BOX, 'b09_from_b20_api289.json'))
    D['src'] = jl(os.path.join(BOX, 'b09_from_b20_src289.json'))
    # 120 (i) 程式碼那一層:verify_login 原文(第 8 批 pure 段同一個量法:看 HEAD 的 database.py)
    t = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8', errors='replace').read()
    m = re.search(r'def verify_login\(.*?(?=\ndef )', t, re.S)
    D['verify_login'] = m.group(0) if m else ''
    # 133 (c)(d):第 20 批 base 段同一個量法(受影響 header 清單第三節、原始夾)
    lst = io.open(os.path.join(OLD, '受影響header清單_60_120_20261009.md'), encoding='utf-8').read()
    sec3 = lst.split('## 三', 1)[1] if '## 三' in lst else ''
    hdrs = [int(x.group(1)) for x in re.finditer(r'^\|[^|]+\|\s*(\d+)\s*\|\s*(?:60|120)\s*\|', sec3, re.M)]
    D['289cd'] = {'第三節 header 數': len(hdrs), '原始夾都在': all(os.path.isdir(os.path.join(OLD, 'raw', 'header_%d' % h)) for h in hdrs),
                  '不在的': [h for h in hdrs if not os.path.isdir(os.path.join(OLD, 'raw', 'header_%d' % h))]}
    return D


def judge(D):
    o = {}
    pu, ap, ui, A = D['pure'], D['api'], D['ui'], D['acct']
    # ── 121 / 122 · 帳號管理 §二 §三(驗收節 (a)~(i),與第 8 批第 120 條同一份)──
    a2 = A['120 · 帳號管理']
    U2 = ui['121 / 122 自寫 ui(第 8 批迴圈)']

    def btns(r):
        return (U2.get(r, {}).get('/admin/users') or {}).get('新增鈕字')
    acc = [('(a) admin 看得到建 manager、看不到建 editor / viewer;建一個 manager 成功',
            P if (a2['(a) admin can_create'] == ['manager', 'agent'] and a2['(a) admin 建 manager']['ok'] and
                  a2['(a) admin 直打建 data_entry']['HTTP'] == 403 and a2['(a) admin 直打建 read_only']['HTTP'] == 403 and
                  btns('admin') and not any(('編輯' in b or '唯讀' in b) for b in btns('admin'))) else F,
            J('can_create', a2['(a) admin can_create'], '畫面新增鈕', btns('admin'), a2['(a) admin 建 manager'],
              a2['(a) admin 直打建 data_entry'], a2['(a) admin 直打建 read_only'])),
           ('(b) manager 建 editor、viewer 成功;沒有建 manager 的入口,直打 API 403',
            P if (a2['(b) manager 建 data_entry']['ok'] and a2['(b) manager 建 read_only']['ok'] and
                  a2['(b) manager 直打建 manager']['HTTP'] == 403 and 'manager' not in (a2['(b) manager can_create'] or []) and
                  btns('manager') is not None and not any('主管' in b or 'manager' in b.lower() for b in btns('manager'))) else F,
            J('can_create', a2['(b) manager can_create'], '畫面新增鈕', btns('manager'), a2['(b) manager 建 data_entry'],
              a2['(b) manager 建 read_only'], a2['(b) manager 直打建 manager'])),
           ('(c) editor、viewer 完全沒有帳號管理入口,直打 API 403',
            P if all(a2['(c) %s 直打' % k]['GET /api/users'] == 403 and a2['(c) %s 直打' % k]['POST /api/users'] == 403 and
                     all((v.get('看得到的帳號管理入口') or 0) == 0 for v in U2.get(k, {}).values()) for k in ('editor', 'viewer')) else F,
            J({k: a2['(c) %s 直打' % k] for k in ('editor', 'viewer')}, '畫面上看得到的帳號管理入口(逐頁)',
              {k: {p: v.get('看得到的帳號管理入口') for p, v in U2.get(k, {}).items()} for k in ('editor', 'viewer')})),
           ('(d) agent 只有 admin 建得出來、用得了;manager 直打 API 403',
            P if (a2['(d) admin 建 agent']['ok'] and a2['(d) manager 直打建 agent']['HTTP'] == 403 and
                  a2['(d) /api/agent/query 逐角色'] == {'admin': 200, 'manager': 403, 'editor': 403, 'viewer': 403, 'agent': 403}) else F,
            J(a2['(d) admin 建 agent'], a2['(d) manager 直打建 agent'], a2['(d) /api/agent/query 逐角色'])),
           ('(e) 停用一個 editor → 登不進去;先前送審、編輯的記錄照原樣還在',
            P if (a2['(e)'].get('停用前登入') == 200 and a2['(e)'].get('停用後登入') == 401 and
                  all(v[0] == v[1] for v in a2['(e)'].get('記錄筆數 停用前 / 停用後', {}).values()) and
                  a2['(e)'].get('記錄筆數 停用前 / 停用後', {}).get('ie_review.submitted_by', [0])[0] > 0) else F, J(a2['(e)'])),
           ('(f) 新帳號首次登入被強制改密碼;admin / manager 畫面上任何地方都看不到別人的密碼',
            P if (a2['(f) 新帳號首次登入']['must_change_password'] and a2['(f) 新帳號首次登入']['接著打 /api/ie_model_list'] == 403 and
                  all(not v['回應裡出現本趟密碼字串'] and v['含 password / hash 字樣的鍵'] == ['must_change_password'] for v in a2['(f) /api/users 回應'].values()) and
                  all(not (U2.get(r, {}).get('/admin/users') or {}).get('body 含本趟密碼', True) for r in ('admin', 'manager'))) else F,
            J(a2['(f) 新帳號首次登入'], {k: (v['含 password / hash 字樣的鍵'], v['回應裡出現本趟密碼字串']) for k, v in a2['(f) /api/users 回應'].items()},
              '畫面 body 含本趟密碼', {r: (U2.get(r, {}).get('/admin/users') or {}).get('body 含本趟密碼') for r in ('admin', 'manager')})),
           ('(g) 帳號操作記錄查得到:誰建了誰、誰停用了誰、誰重設了誰的密碼',
            P if all({'create', 'disable', 'reset_password'} <= set(x['action'] for x in a2['(g) /api/account_log'][k]['本趟的(前 8)'])
                     for k in ('admin', 'manager')) else F,
            J({k: [(x['action'], x['actor'], x['target']) for x in v['本趟的(前 8)']] for k, v in a2['(g) /api/account_log'].items()})),
           ('(h) 上線清理後庫裡只有 Jim 的 admin 一個帳號,四個測試帳號全部登不進去', X,
            J('「上線清理後」那顆庫 = 129 上線那一刻(不碰 129);另記 5140 唯讀現撈依角色帳號數', a2['(h) 另記:5140 唯讀現撈帳號數(依角色)'])),
           ('(i) tongcai / dianno / dacu 已刪;只給帳號名一律登不進去;全系統沒有免密碼登入路徑',
            P if (all(v['沙盒庫裡筆數'] == 0 and v['帳號名 + 空密碼 登入'] == 401 and v['只給帳號名 登入'] == 401 for v in a2['(i)'].values()) and
                  all(v == 0 for v in a2['(i) 5140 唯讀現撈三個帳號筆數'].values()) and
                  'if not _check_pw(password' in D['verify_login']) else F,
            J(a2['(i)'], '5140 唯讀', a2['(i) 5140 唯讀現撈三個帳號筆數'], 'verify_login 驗密碼那一行在', 'if not _check_pw(password' in D['verify_login']))]
    o[121] = acc
    o[122] = copy.deepcopy(acc)
    # ── 123 · 正式站與上線順序 §一(驗收欄自立,4 條)──
    h3 = pu['123 ③ repo 指名 129 的程式檔']
    o[123] = [('1 員工網址指向 129,129 服務 24 小時在跑(關機重開後自起)', X, '要碰 129(不碰 129)'),
              ('2 129 由 manager 按更新鍵更新,129 上沒有其他換程式的路', X, '要碰 129(不碰 129)'),
              ('3 沒有任何工具或流程拿機器 B 的資料與 129 對帳、或把機器 B 的資料寫進 129', P,
               J('repo 指名 129 的程式檔數', h3['檔數'], '其中含寫入字樣的(人工逐支看:打包 / 安裝 / 接手 / 撈舊系統 / 測試,出包與接手打包都排除 .db)',
                 len(h3['含寫入字樣的']), '另量:takeover.py 打包跳過 .db / .db-wal / .db-shm;build_129_pack.py 不含 .db 字樣')),
              ('4 Jim 在 129 用 admin 登入、與其他人同一個入口;開發站沒有給廠內使用者用的帳號', X, '要碰 129(不碰 129)')]
    # ── 124 · 正式站與上線順序 §二(驗收欄自立,5~9 條;條文狀態矛盾待裁 C2)──
    b9 = pu['124 ⑨ 備份與還原.md']
    o[124] = [('5 129 每日自動備份,一天後 129 本機與共享各多一份', X, '要碰 129(不碰 129)'),
              ('6 共享連不上時本機照備、記一筆、服務不中斷,恢復後共享補到', X, '要碰 129(不碰 129)'),
              ('7 兩端超過 30 天的自動刪、30 天內不刪', X, '要碰 129(不碰 129)'),
              ('8 按更新鍵前的那份備份兩地各一份', X, '要碰 129(不碰 129)'),
              ('9 備份與還原.md 寫的對象是 129(不是機器 B),含 admin 忘記密碼的緊急程序',
               P if (b9['在'] and b9['前 6 行'][0].startswith('# 備份與還原(以 129 為對象') and b9['含「忘記密碼」的行']) else F,
               J('第 1 行', b9['前 6 行'][0], '機器 B 那一句', b9['前 6 行'][4], '忘記密碼節', b9['含「忘記密碼」的行']))]
    # ── 125 · 正式站與上線順序 §三(驗收欄自立,六項逐項有完成證據才准上線)──
    five = pu['125 ③ 五份規格']
    fv_ok = all(len(v) == 1 for v in five.values())
    a1 = A['118 · agent §一']
    pg = a1['① 頁面']
    ag_no_in = [p for p, v in pg.items() if v['agent']['HTTP'] != 200 or v['agent']['轉去登入頁']]
    o[125] = [('1 第 4 批(manager 建 Model + ART、指派 editor)有更新包且驗過', F,
               '`1_規格\\IE分批驗收表.md`「驗收批 4」那一列狀態欄:「10-05 真畫面自測過(C-1306)· 等中樞看圖」—— 沒有「驗過」的紀錄;'
               '129 已在跑新版(`00_現在狀態.md` 第 4 節)'),
              ('2 三個免密碼帳號在庫裡 0 筆、該機制入口 0',
               P if (pu['125 ② 5140 庫三個帳號筆數'] == 0 and all(v == 0 for v in a2['(i) 5140 唯讀現撈三個帳號筆數'].values()) and
                     acc[8][1] == P) else F,
               J('5140 唯讀 3 個帳號筆數', pu['125 ② 5140 庫三個帳號筆數'], '同 121 (i)', acc[8][1])),
              ('3 權限總表 / 錯誤處理通則 / 資料保存期限 / 日誌 / 系統故障應變 五份 Jim 裁過', P if fv_ok else F,
               J({k: [x['檔'] for x in v] for k, v in five.items()}, '五份第 3 行都是「2026-10-07 · Jim 已裁定照中樞建議」(本輪逐份看檔頭)')),
              ('4 agent 角色程式做了且驗過', P if not ag_no_in else F,
               J('本輪重跑第 8 批 agent §一 ①:agent 進不去的頁(HTTP)', {p: pg[p]['agent']['HTTP'] for p in ag_no_in}, '母體頁數', len(pg))),
              ('5 上線包自包裹、零網路零登入、失敗自動還原、鏡像演練全綠', X,
               '這一項要的是「129 那一包」的證據;包 A2 在共享資料夾、未核准、未裝(`00_任務順序.md` C 線),演練全綠的是 v2r8 那一包 —— 判準沒寫明是哪一包'),
              ('6 上線當天 Jim 在 129 設 admin 密碼、測試帳號 0、建第一個 manager', X, '要碰 129(不碰 129)')]
    # ── 126~128 · 20261008 總表頁簽與總結欄位(驗收節 (a)~(n))──
    L = ui['126~128 列表頁(第 19 批 JS_LIST)']
    tabs_ok = all(v['頁簽'] == ['人數', 'PPH', '標時', '效率對比', '鞋型資訊'] for v in L.values())
    h_ok = all(v['沒鎖定版列 值格數'] > 0 and v['沒鎖定版列 不是—的格數'] == 0 for v in L.values())
    i_non = {r: v['(i) 不是—的格數'] for r, v in L.items()}
    m_api = ap['126~128 (m) 直打']
    m_ok = (all(L[r]['#btn-summary-import'] == 0 for r in ('editor', 'viewer')) and L['manager']['#btn-summary-import'] == 1 and
            all(all(s == 403 for s in m_api[r].values()) for r in ('editor', 'viewer')))
    s08 = [('(a) 總表上方五個頁簽', P if tabs_ok else F, J({r: v['頁簽'] for r, v in L.items()})),
           ('(h) 沒有鎖定版的列:Eff 兩欄與五個頁簽全部「—」', P if h_ok else F,
            J({r: (v['沒鎖定版列數'], v['沒鎖定版列 值格數'], v['沒鎖定版列 不是—的格數']) for r, v in L.items()})),
           ('(i) 未導入前:編制人數 / E-PPH / Diff / Eff / 鞋型資訊 / 季度 / Labor count 全部「—」', P if all(x == 0 for x in i_non.values()) else F,
            J('匯入記錄筆數', ui['126~128 (l) summary_import_log 筆數'], '(i) 格數 / 不是—的格數(逐角色)',
              {r: (v['(i) 格數'], v['(i) 不是—的格數']) for r, v in L.items()}, '樣本', L['manager']['(i) 不是—的樣本(class|g)'])),
           ('(m) editor、viewer 看不到匯入入口,直打 API 403', P if m_ok else F,
            J('匯入鈕節點', {r: v['#btn-summary-import'] for r, v in L.items()}, '直打', m_api)),
           ('(b)(c)(d)(e)(f)(g)(j)(k)(l)(n)', '沒跑(判定已定)', '')]
    for n in (126, 127, 128):
        o[n] = copy.deepcopy(s08)
    # ── 129~131 · 20261008b 總表頁簽補正(驗收節 (o)~(s))──
    O = ui['129~131 (o) 固定區']
    o_ok = (O['editor']['固定區欄數'] == 9 and O['editor']['含mine'] and
            all(O[r]['固定區欄數'] == 8 and not O[r]['含mine'] and O[r]['mine 節點數'] == 0 for r in ('manager', 'admin', 'viewer')))
    qq = ap['129~131 (q)']
    R = ui['129~131 (r)']
    r_ok = all(R[l]['對話框']['開了'] and R[l]['對話框']['可見'] and R[l]['對話框']['raw key(imp.)'] == 0 for l in R) and \
        R['en']['對話框']['中文字數'] <= len(''.join(qq['規格那一行'])) and R['vi']['對話框']['越文字母數'] > 0 and \
        len({R[l]['對話框']['範本鈕字'] for l in R}) == 3 and len({R[l]['入口鈕']['字'] for l in R}) == 3
    s08b = [('(o) editor 固定 9 欄;manager、admin、viewer 8 欄(無「我的」)', P if o_ok else F,
             J({r: (v['固定區欄數'], v['tabfix colspan'], v['含mine']) for r, v in O.items()})),
            ('(p)(以 20261008c 驗收 (p) 為準)60 與 120:裁斷+針車 PPH、四段標時相同;成型 / STF / CSA / C2B PPH 不同;人數比例', X,
             '判準指向的母體沒寫明:08c 那一次量的是 SIM-M1「不帶人工實際人數」,現行人數頁簽取鎖定版各頁實際人數合計(人填);'
             '沙盒庫(5140 複本)有鎖定版的列 %d —— 沒有一個 Model 的 60 與 120 都有鎖定版可比' % L['manager']['有鎖定版列數']),
            ('(q) 匯入畫面可下載空白範本,第一列欄名與規格一致', P if (qq['status'] == 200 and qq['逐字相同'] and qq['列數'] == 1) else F,
             J('第一列', qq['第一列'], '規格(20261008 第六節那一行)逐字相同', qq['逐字相同'], '列數', qq['列數'])),
            ('(r) 匯入畫面切三語皆正常', P if r_ok else F,
             J({l: {'入口鈕': R[l]['入口鈕']['字'], '範本鈕': R[l]['對話框']['範本鈕字'], '上傳鈕': R[l]['對話框']['上傳鈕字'],
                    'raw key': R[l]['對話框']['raw key(imp.)'], '中文字數': R[l]['對話框']['中文字數'], '越文字母': R[l]['對話框']['越文字母數']}
                for l in R}, 'en / vi 的中文字全在欄名清單那一行(欄名固定,照規格不翻)')),
            ('(s) 演練埠按順序裝第 1~6 段頁簽更新包,未裝的不出現、裝壞自動退回', X,
             J('判準指向的東西查不到:六個頁簽段更新包', 'DC\\5_產出 與 D:\\smartpn-station 名稱含「頁簽」且含 段 / 批 / 包 的', pu['129~131 (s) 名稱含「頁簽」且含 段 / 批 / 包 的檔或夾']))]
    for n in (129, 130, 131):
        o[n] = copy.deepcopy(s08b)
    # ── 132 · 129台帳與可見性 §一(驗收節 (a)~(g))──
    Dd = ui['132 (d)']
    corner_ok = any(v['右上角含「批」'] and v['右上角含「版本」或版本碼'] for v in Dd.values())
    st = pu['132 (c) 129狀態_最新.json']
    hh = st.get('health') or {}
    o[132] = [('(a) 跑一次台帳腳本 → 八類全部有內容', X,
               J('判準指向的東西查不到:129台帳.md 在', pu['132 (a)(b) 129台帳.md 在'], 'DC\\5_產出 檔名含台帳', pu['132 (a)(b) DC\\5_產出 檔名含「台帳」'],
                 'repo 檔名含 台帳 / ledger', pu['132 (a)(b) repo 檔名含 台帳 / ledger'])),
              ('(b) 台帳裡掃不到密碼、金鑰、雜湊', X, '台帳本體查不到(同上)'),
              ('(c) 區網另一台打 129 /api/health 不登入看得到批次與版本',
               P if (st.get('reachable') and hh.get('batch') not in (None, '') and (hh.get('release_version') or hh.get('version'))) else F,
               J('本輪開工 129狀態.bat 那一個 GET(CLAUDE.md 規定,沒有另打)', {k: st.get(k) for k in ('checked_at', 'reachable', 'http_status')},
                 'batch', hh.get('batch'), 'version / release_version', hh.get('version'), hh.get('release_version'))),
              ('(d) 任一畫面右上角看得到批次與版本', P if corner_ok else F,
               J('沙盒站 manager 5 頁', {p: (v['右上角含「批」'], v['右上角含「版本」或版本碼'], v['橫幅']) for p, v in Dd.items()},
                 '沙盒 /api/health', ui['132 (d) 沙盒 /api/health'])),
              ('(e)(f)(g) 舊資料夾改名 / 重開機 5000 新版與自檢記錄 / 動過 129 後台帳新版', X, '要碰 129(不碰 129)')]
    # ── 133 · 60_120取版與標時處置 §二(驗收節 (a)~(g);第 20 批 289 判準行)──
    a289, src, cd = D['a289'], D['src'], D['289cd']
    yc = a289['YINGHUI 列計數']
    zs = a289['YINGHUI 分區合計']
    std = src['逐格合計(欄 → 數)']['標時 standard_time_calc 對 原始 standard_time']
    cls = std['分類(類 → 分區 → 格數)']
    lost = sum(cls['原始有值、系統空'].values())
    dif = sum(cls['兩邊有值、不同'].values())
    o[133] = [('(a) 同時有 60 與 120 ⇒ 工序取自 120', P if src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數'] else F,
               '%d 顆 Model(60 / 120 都有 %d 顆)每段每分區工序列數 = 應取 EOLR 那一個 header' % (src['Model 數'], src['同時有 60 與 120 的 Model 數'])),
              ('(b) 只有 60 ⇒ 取自 60', P if src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數'] else F, '只有 60 的 %d 顆' % src['只有 60 的 Model 數']),
              ('(c) 60 多出來的列不在新系統、原始撈回檔還在', P if (cd['原始夾都在'] and src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數']) else F,
               J('16 個 header 原始夾都在', cd['原始夾都在'], '不在的', cd['不在的'])),
              ('(d) 受影響的 16 個 header 有清單', P if cd['第三節 header 數'] == 16 else F, J('`受影響header清單_60_120_20261009.md` 第三節 header 數', cd['第三節 header 數'])),
              ('(e) YINGHUI 算不出來的標時是空的,不是 0', P if (yc['standard_time_calc 空'] == yc['列數'] and yc['= 0'] == 0) else F,
               'API %d 列 standard_time_calc 空 %d、= 0 %d' % (yc['列數'], yc['standard_time_calc 空'], yc['= 0'])),
              ('(f) 區合計 / 段合計沒有把空的當 0 加', P if all(z['zone_ie_sec'] == 0 for z in zs) else F,
               'YINGHUI %d 顆分區合計標時都是 0.0(本區只有算不出來的列)' % len(zs)),
              ('(g) 其餘各區標時照常匯入,逐格與來源相同', P if (lost == 0 and dif == 0) else F,
               '比 %d 格(YINGHUI 除外):原始有值、系統空 %d 格 %s;兩邊有值、不同 %d 格 %s(差最大 %.1f)'
               % (std['比的格'], lost, cls['原始有值、系統空'], dif, cls['兩邊有值、不同'], std['兩邊有值不同 差的絕對值最大']))]
    # ── 134 / 135 · ART一對多Model的處置(驗收節 (a)~(f))──
    ab, cc, dd, ee, ff = ap['134 / 135 (a)(b)'], pu['134 / 135 (c)'], pu['134 / 135 (d) 待補清單'], pu['134 / 135 (e) 匯入報告'], ap['134 / 135 (f)']
    sA = [('(a) 那 10 個 ART 在新系統一個都不存在', P if (ab['清單 ART 數'] == 10 and ab['ob_articles 命中列數'] == 0 and
                                                   ab['ob_articles 命中列數(去空白、不分大小寫)'] == 0 and ab['GET /api/arts']['清單 ART 出現數'] == 0) else F,
           J({k: ab[k] for k in ('清單 ART 數', 'ob_articles 命中列數', 'ob_articles 命中列數(去空白、不分大小寫)', 'GET /api/arts')})),
          ('(b) 它們的工序資料也不在新系統', P if (all(v == 0 for v in ab['5 個整個不匯入的 header 在 ob_header'].values()) and
                                              ab['那 5 個 header 底下 ob_articles 列數'] == 0) else F,
           J('整個不匯入的 5 個 header 在 ob_header(含 +100000)', ab['5 個整個不匯入的 header 在 ob_header'], '工序掛 Model 層、表上沒有 art 欄',
             not ab['model_ie_process 有 art 欄'])),
          ('(c) 原始撈回的檔案裡這些資料還在', P if (cc['raw\\arts.json 裡找得到的 ART 數'] == cc['清單 ART 數'] == 10 and
                                                 all(v['夾在'] and v['檔數'] > 0 for v in cc['8 個 header 原始夾'].values())) else F, J(cc)),
          ('(d) 待補清單存在、看得懂、三語', P if (dd['表格列數'] == 10 and dd['清單 ART 逐一在表內'] == 10 and dd['含 中文 段'] and
                                               dd['含 Tiếng Việt 段'] and dd['含 English 段'] and dd['欄頭三語(ART / 原掛 Model / 鞋型名 / 有無工序 / EOLR)']) else F, J(dd)),
          ('(e) 匯入報告寫明跳過的數量與清單位置', P if (ee['ART一對多跳過 報告:含「跳過的 ART | **10 個**」'] and ee['ART一對多跳過 報告:含清單位置(ART待補清單_三語)'] and
                                                    ee['舊系統IE 匯入報告:寫跳過 ART 數與清單位置的行數'] >= 1) else F, J(ee)),
          ('(f) 把其中一個 ART 新增到某個 Model → 成功;再新增到第二個 → 被擋,訊息指名它現在掛在哪一個',
           P if (ff['加到甲']['status'] == 200 and ff['加到甲']['ok'] and ff['加到甲之後掛在甲'] == 1 and
                 ff['加到乙']['status'] == 409 and not ff['加到乙']['ok'] and ff['加到乙之後掛在乙'] == 0 and
                 (ff['擋下訊息含甲的 display_name'] or ff['擋下訊息含甲的 model_key']) and not ff['擋下訊息含乙的 model_key(對照)']) else F,
           J({k: ff[k] for k in ('加到甲', '加到甲之後掛在甲', '加到乙', '加到乙之後掛在乙', '擋下訊息含甲的 display_name', '擋下訊息含甲的 model_key', '擋下訊息鍵')},
             'editor 帳號、沙盒庫(5140 複本)'))]
    o[134] = sA
    o[135] = copy.deepcopy(sA)
    return o


def verdict(n, subs):
    if any(s[1] == F for s in subs):
        return '未實作'
    if any(s[1] == X for s in subs):
        return '規格缺'
    return '已實作'


def selfcheck(D):
    base = judge(D)
    res = []

    def flip(tag, mut, n, idx, want):
        d2 = copy.deepcopy(D)
        mut(d2)
        got = judge(d2)[n][idx][1]
        res.append((tag, n, base[n][idx][1], got, got == want))

    def r1(d):
        d['acct']['120 · 帳號管理']['(i)']['dacu']['帳號名 + 空密碼 登入'] = 200
    flip('R1 dacu 空密碼 200', r1, 121, 8, F)

    def r2(d):
        d['ui']['126~128 列表頁(第 19 批 JS_LIST)']['manager']['(i) 不是—的格數'] = 0
        for v in d['ui']['126~128 列表頁(第 19 批 JS_LIST)'].values():
            v['(i) 不是—的格數'] = 0
    flip('R2 季度 96 格改成 0', r2, 126, 2, P)

    def r3(d):
        d['ui']['129~131 (o) 固定區']['manager']['含mine'] = True
    flip('R3 manager 看到「我的」', r3, 129, 0, F)

    def r4(d):
        d['api']['129~131 (q)']['逐字相同'] = False
    flip('R4 範本欄名不同', r4, 130, 2, F)

    def r5(d):
        d['ui']['129~131 (r)']['vi']['對話框']['raw key(imp.)'] = 2
    flip('R5 越文對話框出現 raw key', r5, 131, 3, F)

    def r6(d):
        d['ui']['132 (d)']['/ie-list'].update({'右上角含「批」': True, '右上角含「版本」或版本碼': True})
    flip('R6 右上角有批與版本', r6, 132, 3, P)

    def r7(d):
        d['pure']['132 (c) 129狀態_最新.json']['health']['batch'] = 17
    flip('R7 129 health batch 有值', r7, 132, 2, P)

    def r8(d):
        d['api']['134 / 135 (f)']['加到乙'] = {'status': 200, 'ok': True, 'code': None}
    flip('R8 第二個 Model 也加得上', r8, 134, 5, F)

    def r9(d):
        d['api']['134 / 135 (a)(b)']['ob_articles 命中列數'] = 1
    flip('R9 一個 ART 還在', r9, 135, 0, F)

    def r10(d):
        d['acct']['118 · agent §一']['① 頁面'] = {p: dict(v, agent=dict(v['agent'], HTTP=200, 轉去登入頁=False))
                                                  for p, v in d['acct']['118 · agent §一']['① 頁面'].items()}
    flip('R10 agent 每頁都 200', r10, 125, 3, P)

    def r11(d):
        d['pure']['124 ⑨ 備份與還原.md']['含「忘記密碼」的行'] = []
    flip('R11 備份與還原沒有忘記密碼節', r11, 124, 4, F)

    def r12(d):
        d['src']['逐格合計(欄 → 數)']['標時 standard_time_calc 對 原始 standard_time']['分類(類 → 分區 → 格數)']['原始有值、系統空'] = {}
        d['src']['逐格合計(欄 → 數)']['標時 standard_time_calc 對 原始 standard_time']['分類(類 → 分區 → 格數)']['兩邊有值、不同'] = {}
    flip('R12 289 (g) 遺失與不同都 0', r12, 133, 6, P)
    return res


def main():
    D = load()
    assert not D['tree']['去掉行尾差仍不同'] and not D['tree']['樹裡缺'], '沙盒樹 ≠ HEAD'
    o = judge(D)
    sc = selfcheck(D)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ 第 %d 條:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    rows = []
    tally = {}
    for it in LIST['items']:
        n = it['n']
        v = verdict(n, o[n])
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in o[n]},
                     '量表落檔': '沙盒 p225\\b09\\b09_<pure|api|ui|acct_from_b08_api|from_b20_api289|from_b20_src289|tree>.json'
                                 '(tools\\pending_225_b09_probe.py、pending_225_b09_tree.py)',
                     '自立驗收欄': n in SELF_AUTH, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-40s %s  %s' % (n, it['id'][-40:], v, ' / '.join('%s' % s[1] for s in o[n])))
    print('合計', tally)
    if '--show' in sys.argv:
        for r in rows:
            print(json.dumps(r, ensure_ascii=False)[:3000])
        return 0
    p = os.path.join(OUTD, '第09批_結果.jsonl')
    if os.path.exists(p):
        os.remove(p)
    with io.open(p, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(os.path.join(BOX, 'selfcheck.json'), 'w', encoding='utf-8').write(json.dumps({'自檢': sc}, ensure_ascii=False, indent=1, default=str))
    print('落檔', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
