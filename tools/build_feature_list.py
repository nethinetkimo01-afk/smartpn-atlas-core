# -*- coding: utf-8 -*-
"""★本工具只產程式面盤點,不得覆寫 既有功能清單.md。(2026-10-15 工單〈真檔移出repo與規格回寫〉第二項;見 build_feature_list_README.md)
   輸出改為 DC\\1_規格\\M1_IE\\程式面盤點_<日期>.md(新檔名;同名已存在就停手,不覆寫)。
   原說明(舊用途,留作紀錄):產生 DC\\1_規格\\M1_IE\\既有功能清單.md:
   ① 元素來自 tools\\scan_interactive.py 的畫面掃描(inventory.json),「誰看得到」逐角色實測;
   ② 出處:用關鍵字去 10_SPEC.md / 各修正單 / IE分批驗收表.md 找,命中就記【檔 行號 最近的標題】,找不到標【出處待查】;
   ③ 自檢欄:對到 tools\\edit_page_selfcheck.py 的條號(沒有 = 尚無自動自檢)。
"""
import io, json, re, sys, glob, os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
INV = json.load(open(r'C:\Users\jim\AppData\Local\Temp\claude\D--smartpn-mp-model-wt\cc8448e8-ad98-458f-a4ac-d548dab6fd21\scratchpad\inventory.json', encoding='utf-8'))
SPEC_DIR = r'D:\smartpn-datacenter\DC\1_規格'
SRC = {}
SRC['10_SPEC.md'] = io.open(SPEC_DIR + r'\M1_IE\10_SPEC.md', encoding='utf-8', errors='replace').read().split('\n')
for f in sorted(glob.glob(SPEC_DIR + r'\M1_IE\歷史修正單\規格書修正單_*.md')):   # 2026-10-14 夜間工單第六項:修正單已搬到 歷史修正單\
    SRC[os.path.basename(f).replace('規格書修正單_', '修正單_')] = io.open(f, encoding='utf-8', errors='replace').read().split('\n')
for _n in ('權限總表', '錯誤處理', '資料保存期限', '日誌', '故障應變'):
    SRC['修正單_' + _n + '.md'] = io.open(os.path.join(SPEC_DIR, 'M1_IE', _n + '.md'), encoding='utf-8', errors='replace').read().split('\n')
SRC['IE分批驗收表.md'] = io.open(SPEC_DIR + r'\IE分批驗收表.md', encoding='utf-8', errors='replace').read().split('\n')
SRC['IE交接說明.md'] = io.open(SPEC_DIR + r'\IE交接說明.md', encoding='utf-8', errors='replace').read().split('\n')

def heading_before(lines, i):
    for k in range(i, -1, -1):
        if re.match(r'^#{1,4} ', lines[k]):
            return re.sub(r'[★\*`]', '', lines[k]).strip()[:36]
    return ''

def find_src(keys):
    """回 [出處字串];每個檔最多取第一個命中。"""
    out = []
    for name in ('IE分批驗收表.md', '10_SPEC.md', 'IE交接說明.md') + tuple(k for k in SRC if k.startswith('修正單_')):
        lines = SRC[name]
        for key in keys:
            hit = next((i for i, l in enumerate(lines) if key in l), None)
            if hit is not None:
                if name == 'IE分批驗收表.md':
                    m = re.match(r'^\|\s*(\d+)\s*\|', lines[hit])
                    # 往上找該列的批號
                    b = None
                    for k in range(hit, -1, -1):
                        m = re.match(r'^\|\s*(\d+)\s*\|', lines[k])
                        if m: b = m.group(1); break
                    out.append('驗收表 第 %s 批' % (b or '?'))
                else:
                    h = heading_before(lines, hit)
                    out.append('%s 行%d%s' % (name, hit + 1, ('〈' + h + '〉') if h else ''))
                break
    return out

def who(page_key_fmt, pred):
    roles = []
    for r in ('editor', 'manager', 'admin', 'viewer'):
        k = page_key_fmt % r
        els = INV.get(k)
        if isinstance(els, list) and any(pred(e) for e in els): roles.append(r)
    return '、'.join({'editor': 'editor', 'manager': 'manager', 'admin': 'admin', 'viewer': 'viewer'}[r] for r in roles) or '—'

ROWS = []   # (id, 頁, 元素, 位置, 行為, 誰, keys, selfcheck)
def add(i, page, el, pos, beh, who_, keys, sc=''):
    ROWS.append((i, page, el, pos, beh, who_, keys, sc))

LST = 'ie-list|%s'
def lid(idv): return lambda e: e['id'] == idv

# ───────────────── IE 總表(/ie-list)─────────────────
P = 'IE 總表'
add('L01', P, '語言切換 中文/English/Tiếng Việt', '頁頂右', '切換介面語言並重畫表格;選擇存在瀏覽器', who(LST, lid('lang-zh')), ['三語', '語言切換器'])
add('L02', P, '搜尋框「搜尋 鞋名 / Model / ART…」', '工具列左', '輸入即篩列(鞋名、Model、ART)', who(LST, lid('q')), ['搜尋 鞋名', 'list.search'])
add('L03', P, '＋ 新增鞋型 鈕', '工具列', '輸入鞋名;要建了第一個 Model 鞋型才真的存在', who(LST, lid('btn-new-shoe')), ['新增鞋型'])
add('L04', P, '重新載入 鈕', '工具列', '重抓清單', who(LST, lid('btn-reload')), ['重新載入'])
add('L05', P, '產能導出 鈕', '工具列', '下載 IE 產能彙總表(2026-10-07 起四個角色都有,含 viewer、agent;匯出一律留日誌)', who(LST, lid('btn-export')), ['產能導出'])
add('L06', P, '🗂 審核佇列 鈕', '工具列', '進送審審核頁(待審佇列)', who(LST, lid('btn-review-queue')), ['審核佇列'])
add('L07', P, '📜 審核記錄 鈕', '工具列', '進送審審核頁的【審核記錄】頁籤', who(LST, lid('btn-review-hist')), ['審核記錄'])
add('L08', P, '機器名稱 鈕', '工具列', '進機器名稱維護畫面(manager/admin 可改,其餘唯讀)', who(LST, lid('btn-machine-admin')), ['機器名稱維護', '機器名稱'])
add('L09', P, '更新 鈕 + 一句狀態(目前版本/可更新)', '工具列右', '有新版才亮;按下去自動備份→換程式→重啟→檢查→失敗退回', who(LST, lid('btn-update')), ['更新鍵', '129 取包'])
add('L10', P, 'Model 格(雙擊)', '表格 Model 欄', '雙擊進該 Model 的編輯頁;鞋名、ART 格雙擊不進', '全角色', ['雙擊 Model', '雙擊進入編輯'], '')
add('L11', P, '鞋名合併格', '表格鞋名欄', '同一鞋名的 Model 列合併顯示(rowspan = Model 列數)', '全角色', ['鞋名合併格', 'rowspan'])
add('L12', P, '欄序:我的/鞋名/Model/ART/EOLR/裁斷/針車/成型', '表格表頭', 'editor、viewer 八欄;manager、admin 七欄(沒有「我的」)', '全角色', ['欄序', '我的 / 鞋名'])
add('L13', P, '裁斷/針車/成型 三欄人數', '表格右三欄', '只顯示審核通過(鎖定版)的實際人數;沒核准的整格空白', '全角色', ['三欄只顯示審核通過', '審核通過版本的實際人數'])
add('L14', P, '「分派給我 / 非我維護」標記', '表格第一欄', 'editor 看自己被分派的;manager/admin 沒有這欄', 'editor、viewer', ['分派給我', '非我維護'])
for nm, kk in (('Model', 'ie-list-右鍵Model|%s'), ):
    for r in ('editor', 'manager', 'viewer'):
        items = INV.get(kk % r) or []
        labs = '、'.join('【%s】' % x['label'] for x in items)
        add('L15-' + r, P, '右鍵選單(Model / 鞋名 / ART 格)', '表格內右鍵', labs, r, ['右鍵選單', '批次移轉 ART', 'Model 管理', '分派給編輯者'])

# ───────────────── 編輯頁(/ie-edit)─────────────────
P = '編輯頁'
ED = 'ie-edit|%s|未鎖定|cutting'
LK = 'ie-edit|%s|鎖定版|cutting'
def eid(idv): return lambda e: e['id'] == idv
def ecls(c): return lambda e: e['cls'] == c
add('E01', P, '← 返回 鈕', '頁頂左', '回 IE 總表', who(LK, eid('btn-back')), ['返回鈕', '返回/型體名'], 'F01')
add('E02', P, 'EOLR 60 / 120 切換 鈕', '頁頂', '切 EOLR(工序資料共用一份,理論人數/實際人數隨 EOLR 換算)', who(LK, eid('eolr-60')), ['EOLR 60', '修正單 2c', '工序資料兩個 EOLR 共用'], 'F02')
add('E03', P, '版本下拉', '頁頂', '切版本;標 ✅通過/曾通過/草稿', who(LK, eid('stage-sel')), ['版本下拉', '版本切換'], 'F03')
add('E04', P, '另存新版 鈕', '頁頂', '用目前畫面的內容建新草稿(鎖定版也能按,鎖定版本身不動)', who(LK, eid('btn-save-as')), ['另存新版', '另存新檔'], 'F04')
add('E05', P, '刪除這一版 鈕', '頁頂', '刪草稿版(鎖定版不能刪)', who(ED, eid('btn-del-stage')), ['刪除這一版', '刪版本'])
add('E06', P, '儲存 鈕', '頁頂', '整頁存檔;鎖定版灰掉按不下去', who(ED, eid('btn-save')), ['儲存鈕', '批次存檔'], 'F06')
add('E07', P, '送審 鈕', '頁頂', '把目前版本送審(整個 Model 的所有 ART 一起送)', who(ED, eid('btn-submit-review')), ['送審'], 'F07')
add('E08', P, '取消審核 鈕', '頁頂(待審時才出現)', '撤回送審', who(ED, eid('btn-withdraw-review')), ['取消審核', '撤回送審'])
add('E09', P, '語言切換 三顆', '頁頂右', '中文/English/Tiếng Việt', who(LK, eid('lang-zh')), ['三語', '語言切換器'], 'F09')
add('E10', P, '頁籤 裁斷/針車/成型/STF', '頁頂下', '切段;分區各自一塊', who(LK, eid('tab-cutting')), ['裁斷、針車、成型、STF', '四個頁籤'], 'F10')
add('E11', P, '鎖定橫幅「本版已核准鎖定,修改請用另存新版」', '頁頂下', '鎖定版才出現;四角色同一句', '全角色', ['本版已核准鎖定,修改請用另存新版'], 'F12')
add('E12', P, '待審 / 駁回橫幅', '頁頂下', '待審:四角色不能改;已駁回:顯示駁回原因', '全角色', ['駁回原因', '待審版'])
add('E13', P, '重新連線 鈕(離線橫幅)', '頁面中上', '斷線時出現;平常不可見', '全角色', ['重新連線', '離線'], 'F11')
add('E20', P, '分區標題列(▼ 分區名)', '每個分區頂', '點一下收合/展開該分區;橫的一行', '全角色', ['區段標題列', '收合'], 'F22/F23')
add('E21', P, '分區小計(IE 秒 / 理論人數 / 實際人數)', '分區標題列右', '隨資料即時重算', '全角色', ['分區小計', '分區 IE 秒'], 'F24')
add('E22', P, '分區外框 + 區間空隙 + 淺藍底標題', '每個分區', '一個分區一塊:細框、區間 22px 空隙、標題淺藍底', '全角色', ['一個分區一塊', '47-2'], 'F21')
add('E23', P, '＋工序組 鈕', '裁斷機分區標題列', '新增一組後製工序欄(印线/削皮…)。鎖定版上 editor 也看得到、按得動:改動先寫進隱藏暫存版,只有「另存新版」才存下(原鎖定版不變、儲存鈕仍灰);新組在畫面上不顯示(C-512 只顯示 Excel 組,既有限制)', who(ED, ecls('btn-addpost')), ['＋工序組', '工序組匯入'], 'F41')
add('E24', P, '匯入 鈕(每個分區各一)', '分區標題列', '從別的版本匯入這個分區的工序列。鎖定版上 editor 看得到、按得動(同＋工序組:寫暫存版、另存新版才落地)', who(ED, ecls('btn-import')), ['分區匯入', '匯入'], 'F42')
add('E25', P, 'post 徽章(印线/削皮/贴补强/涂边/热压/打磨)', '裁斷機表頭第一層', '點一下展開/收合該後製工序的 標時/理論/實際 三欄', who(ED, ecls('pbadge')), ['後製', 'post 徽章'], 'F40')
add('E26', P, '⊞ 展開全部 後製欄', '裁斷機表頭', '一次展開全部 post 欄', who(ED, ecls('pbadge')), ['展開全部', 'expandAllPosts'], 'F40')
add('E27', P, '× 刪除工序組(標題列上的小叉)', '裁斷機分區標題列', '刪掉一組後製工序欄', who(ED, ecls('btn-delpost')), ['刪除工序組'])
add('E30', P, '序號欄(只有數字,固定在左)', '每列最左', '顯示道序;橫捲時固定不動', '全角色', ['序號欄只有數字', '序號、部件固定'], 'F30/F46')
add('E31', P, '插 鈕', '序號欄(數字右側)', '在這一列下方插入一道;鎖定版上只改畫面,另存新版時才寫入', who(LK, ecls('btn-ins')), ['插入/刪除', '插入道'], 'F30/F44c')
add('E32', P, '× 鈕(刪除這一道)', '序號欄', '直接刪、不跳對話框;鎖定版同上', who(LK, ecls('btn-del')), ['刪除道', '不跳對話框'], 'F30/F44c')
add('E33', P, '序號格(點一下)', '序號欄', '選取這一道,準備合併實際人數', '可編輯者', ['合併選取', '合併實際人數'], 'F31')
add('E34', P, '合 鈕', '實際人數格內', '把這一道與已選的道合併成一組實際人數;解除在合併徽章內。鎖定版上 editor 看得到、按得動(寫暫存版、另存新版才落地)', who(ED, ecls('btn-merge-row')), ['合併實際人數', '合併'], 'F32')
add('E35', P, '資料列拖拉換位', '整列', '拖拉換列順序', '可編輯者', ['拖拉'], 'F43')
add('E36', P, '常駐空白新增列', '每個分區最後一列', '直接打字就新增一道;不給插/×/合鈕', '可編輯者', ['空白列直接打字', '新增道'], 'F34')
add('E37', P, '合併群組格(合計人數黃格 + 解除鈕)', '實際人數欄(合併後)', '改合計人數就地改;解除只刪群與人數,各道原值不動', '可編輯者', ['解除合併', '改合計人數'])
# 欄位(逐分區逐欄,來自畫面掃描)
SEGN = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}
for seg in ('cutting', 'stitching', 'assembly', 'stf'):
    for z in INV['ie-edit-欄位|%s' % seg]:
        cols = [c for c in z['cols'] if not c.startswith('→')]
        fill = [c.split('→')[0] for c in cols if '(填)' in c]
        lock = [c.split('→')[0] for c in cols if '(鎖)' in c]
        sel = [c.split('→')[0] for c in cols if c.startswith(('連刀', '所用工具')) or 'select' in c]
        add('E4-%s-%s' % (SEGN[seg], z['zone']), P, '欄位:%s 頁「%s」分區(%d 欄)' % (SEGN[seg], z['zone'], len(z['cols'])),
            '該分區表格', '手填欄:%s;灰底鎖死(公式)欄:%s;下拉:%s' % ('、'.join(fill[:14]) or '—', '、'.join(lock[:8]) or '—', '、'.join(sel) or '—'),
            '全角色(editor 才可填)', [z['zone'], '分區:' + z['zone']], 'F20/F35' )
add('E50', P, '連刀欄(下拉 1/2/4/6/8/16,鍵盤打字無效)', '裁斷機/裁斷手工 資料格', '只能從下拉選;不接受鍵盤輸入', '可編輯者', ['連刀固定 1/2/4/6/8/16', '連刀'], 'F36')
add('E51', P, '所用工具/機器名稱(兩個下拉)', '針車/成型/STF 資料格', '第一層選段(預設本頁那一段,可切別段)、第二層選該段啟用機器;切段時不屬於新段的機器清空;裁斷頁沒有', 'editor 可選', ['二層選單', '機器名稱'], 'F37/F44')
add('E52', P, '正常時間/標準時間/理論人數(灰底鎖死)', '每個分區資料格', '公式欄,不可手改;ATOM 類 30/4/2/12 → 15/16.8', '全角色(只讀)', ['公式欄', '灰底鎖死'], 'F35/F39')
add('E53', P, '實際人數(預設 = 理論人數,可改、可合併)', '每分區最右資料格', '沒動過就跟理論人數走(不存);打字後變已覆寫', 'editor 可改', ['實際人數預設', '預設 ＝ 理論人數'])
add('E54', P, '其它直工(水蜘蛛/配色員):流程名 + 實際人數', '每頁最後一區', '只有流程名與實際人數兩欄', 'editor 可填', ['其它直工', '水蜘蛛'])
add('E60', P, '鎖定版:欄位照常可改、儲存灰掉、另存新版在', '整頁', 'editor 開鎖定版 → 改一格 → 儲存按不下去 → 另存新版', 'editor', ['鎖定版打開', '另存新版'], 'F44b')
add('E61', P, '鎖定版:插入/刪除鈕照常可用', '序號欄', '只改畫面,另存新版時照順序在新草稿重做', 'editor', ['所有會改內容的工具鈕一律照常顯示'], 'F44c')
add('E63', P, '版本下拉 + 狀態標籤(已核准版／草稿)', '頁頂版本下拉旁', '預設開最新的草稿版(該 EOLR 的通過版不算);下拉每版帶「✅ 已核准／曾通過／草稿」徽章,旁邊小標籤標目前這版是已核准還是草稿;總表只認通過版', '全角色看得到(viewer 只有通過版)', ['預設開最新的草稿版', '標明「已核准」'])
add('L20', 'IE 總表', '右鍵選單(對沒派給自己的列)', '表格 Model 格', 'editor 對【非我維護】的列按右鍵 → 只有一句「此型體未分派給你」;viewer / agent 才是「唯讀帳號沒有可改的動作」(兩句分角色,不共用)', 'editor(對非我維護列);viewer、agent(唯讀句)', ['此型體未分派給你'], 'tools\batch4_check.py E5')
add('L21', 'IE 總表', '標「分派給我 / 非我維護」', '表格最左欄', 'editor 看得到全部列;派給他的標「分派給我」可進去改,沒派給他的標「非我維護」進去改不動(後端也擋,直打存檔 API 回 403)', 'editor', ['非我維護'], 'tools\batch4_check.py E1~E4')
add('A01', '帳號管理', '建帳入口(依角色)', '/admin/users 頁頂右', 'admin 只看得到「建主管」「建agent」;manager 只看得到「建編輯員」「建唯讀」;直打 API 越權一律 403', 'admin、manager', ['admin 只能建、停用 manager'], 'tools\account_check.py a1~b4')
add('A02', '帳號管理', '停用 / 重新啟用 / 重設密碼 鈕(沒有刪除鈕)', '/admin/users 帳號列', '帳號只停用不刪除;停用後登不進去、已登入的連線也立刻失效、過去記錄照原樣保留;重設密碼只能設暫時密碼,看不到別人的密碼', 'admin(管 manager、agent)、manager(管 editor、viewer)', ['帳號不得刪除,只能停用'], 'tools\account_check.py e1~e6, f8~f9')
add('A03', '帳號管理', '首次登入強制改密碼頁', '/change-password', '新建或被重設密碼的帳號登入後只能先改密碼;太好猜的(如 sim2026)被拒', '被建立/被重設的帳號', ['首次登入強制修改'], 'tools\account_check.py f1~f7')
add('A04', '帳號管理', '帳號操作記錄', '/admin/users 下方', '誰、何時、建了誰 / 停用誰 / 重設誰的密碼;admin 看全部,manager 只看自己權責內', 'admin、manager', ['帳號操作一律留記錄'], 'tools\account_check.py g1~g3')
add('G01', 'agent', 'agent 角色(權限等同 viewer)', '全系統', '全部頁面可讀、全部改不動、沒有任何送審/核准/儲存鈕、不開任何寫入接口;只有 admin 能建、能用', 'agent(唯讀)', ['新增第五個角色 `agent`'], 'tools\agent_check.py s1~s3, s6')
add('G02', 'agent', 'agent 查詢記錄頁 + 問 agent 框', '/agent-log', '每次查詢記一筆(何時/誰觸發/問什麼/讀了哪些資料/回答摘要);manager、admin 看得到;只有 admin 有「問 agent」的框;雛形不接 API', 'admin(查詢+看)、manager(看)', ['查詢記錄'], 'tools\agent_check.py s5')
add('G03', 'agent', '「來源」欄', '審核記錄表', '人做的寫帳號名、agent 做的寫 agent;資料列同樣有來源欄(觸發器自動填)', '全角色(審核記錄)', ['來源'], 'tools\agent_check.py s4')
add('S01', '登入', '免密碼登入路徑全部移除', '全系統', '沒有「輸入帳號名即登入」、沒有寫死金鑰、程式原始碼與資料庫不能不登入就下載;tongcai/dianno/dacu 三帳號已刪', '全角色', ['不得存在任何不需要密碼即可登入的路徑'], 'tools\no_password_scan.py')
add('X01', '日誌', '日誌頁(/activity-log)', '帳號管理頁頂的「日誌」連結', '時間 / 誰 / 做了什麼 / 對象 / 成功或失敗;admin 看全部,manager 看權責內;保存 90 天自動刪', 'admin、manager', ['日誌'], 'tools\spec5_check.py L1~L5, S1')
add('X02', '編輯頁', '頂端紅帶「連線中斷,請稍候」', '頁頂', '連不上伺服器時出現,自動每 4 秒重試,連上自動消失;不跳視窗、畫面上的資料不動', '全角色', ['連線中斷'], 'tools\spec5_check.py E2')
add('X03', '編輯頁', '存檔失敗 / 兩人同改 / 其他錯誤的訊息', '頁頂訊息列', '存檔失敗:一句白話、資料留在畫面可重試;同改被擋:「這一版已被 XXX 在 X 分前改過,請重整」;其他錯誤:白話一句加錯誤編號(細節寫日誌)', 'editor', ['錯誤編號'], 'tools\spec5_check.py E1, E3, E4')
add('X04', '安裝', '129 一次性上線包(INSTALL_129.bat)', '包資料夾', '雙擊 → 裝環境、裝程式、建庫、設排程與防火牆、起站、健康檢查;失敗自動還原;畫面全程 ASCII', '現場安裝者', ['129 一次性上線包'], 'tools\drill_install.py(預演)')
add('E62', P, 'manager / admin / viewer:整頁唯讀', '整頁', '可輸入格 0;插/×/合/匯入/＋工序組 都不出現;沒有儲存/另存/送審', 'manager、admin、viewer', ['manager 永遠不能編輯', '唯讀'], 'F50')
add('E63', P, 'viewer 只看得到鎖定版', '整頁', '沒有鎖定版的 Model → 403', 'viewer', ['唯讀帳號只看得到鎖定版', '只能看鎖定版'], 'F51')

# ───────────────── 輸出 ─────────────────
out = []
out.append('# 既有功能清單 · 編輯頁 + IE 總表(2026-10-07 建立)\n')
out.append('**用途:每次改完程式,照這份清單逐條自檢,沒過不准交。** 自動自檢 = `D:\\smartpn-mp-model-wt\\tools\\edit_page_selfcheck.py`(只讀,不存檔);沒有自動自檢的條,交付前要人工在真畫面看一次並截圖。\n')
out.append('清單怎麼來:`tools\\scan_interactive.py` 逐頁掃畫面上所有可互動元素(editor / manager / admin / viewer 四個角色各掃一遍,「誰看得到」是實測),再對 `10_SPEC.md`、各修正單、`IE分批驗收表.md`、`IE交接說明.md` 用關鍵字找出處;找不到的標【出處待查】。出處是「關鍵字第一次命中的行 + 最近的標題」,是找得到的依據,不是逐條人工核過的條文,有疑問以規格原文為準。\n')
n_todo = sum(1 for r in ROWS if not find_src(r[6]))
out.append('| 編號 | 頁 | 元素 | 位置 | 行為 | 誰看得到 | 出處 | 自動自檢 |')
out.append('|---|---|---|---|---|---|---|---|')
todo = []
for (i, page, el, pos, beh, who_, keys, sc) in ROWS:
    src = find_src(keys)
    srcs = ';'.join(src[:3]) if src else '【出處待查】'
    if not src: todo.append(i)
    out.append('| %s | %s | %s | %s | %s | %s | %s | %s |' % (i, page, el, pos, beh.replace('|', '/'), who_, srcs.replace('|', '/'), sc or '(無,人工)'))
out.append('')
out.append('**共 %d 條;其中【出處待查】%d 條;有自動自檢對應的 %d 條。**' % (len(ROWS), len(todo), sum(1 for r in ROWS if r[7])))
if todo: out.append('\n【出處待查】:' + '、'.join(todo))
out.append('\n## 怎麼用\n1. 改完 `ie_model_edit.html` / `ie_list.html` / 相關後端 → 跑 `python tools\\edit_page_selfcheck.py`,全綠才能交。\n2. 新增或改掉一個功能 → 先改這份清單(加一列或改一列,寫出處),再動程式。\n3. 清單裡「(無,人工)」的條:改到相關區塊時要人工截圖看。\n4. 跑自檢要有紅向實證:`python tools\\edit_page_selfcheck.py --red` 會故意把合併鈕、＋工序組、匯入鈕從畫面上拿掉,F32 / F41 / F42 必須變紅(2026-10-07 實測 3 條皆紅)。\n')
# ★本工具只產程式面盤點,不得覆寫 既有功能清單.md(那份是人工維護的功能清單;2026-10-15 重產一次把 10-08 後人工補的 8 列蓋掉)。
import time as _time
_OUTP = SPEC_DIR + r'\M1_IE\程式面盤點_%s.md' % _time.strftime('%Y%m%d')
if os.path.exists(_OUTP):
    raise SystemExit('★%s 已存在 —— 產出檔不得原地覆寫(00_中樞必讀 四 · 規格書規矩),停手。' % _OUTP)
io.open(_OUTP, 'x', encoding='utf-8').write('\n'.join(out) + '\n')
print('輸出', _OUTP)
print('條數', len(ROWS), '出處待查', len(todo), todo[:40], '有自動自檢', sum(1 for r in ROWS if r[7]))
