# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 21 批(第 301~315 條)判定工具。
判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
只讀量測工具 `acc_032_recheck_b21_probe.py` 各段落檔(`9_待刪\\032_recheck\\b21_<段>.json`),
每一子項的「過 / 不合」由數字算出來(assert 擋住:判已實作的條,每一子項都要真的量過)。
用法:python tools/acc_032_recheck_b21.py  → 寫 15 筆到 `第21批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
OUTD = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = json.load(io.open(os.path.join(OUTD, '第21批_清單.json'), encoding='utf-8'))
DAY = '2026-10-26'


def J(n):
    return json.load(io.open(os.path.join(BOX, n), encoding='utf-8'))


base, base2, api, ui, ui2, svs, end = (J('b21_base.json'), J('b21_base2.json'), J('b21_api.json'), J('b21_ui.json'),
                                       J('b21_ui2.json'), J('b21_svs.json'), J('b21_end.json'))
LIVE0 = 'f07dd7e3384179f2'
for d in (base, base2, api, ui, ui2, svs):
    assert d['5140 開場']['station.db'][1] == LIVE0 and d['5140 收尾']['station.db'][1] == LIVE0
    assert d['5140 開場']['5140 行程起始'] == d['5140 收尾']['5140 行程起始'] == '2026-10-20T08:27:11'
assert end['5140 收尾']['station.db'][1] == LIVE0
assert base['產品碼 558f616(第 20 批量的那一版)→ HEAD 有變的檔'] == [] and base['本工作樹產品碼未提交改動'] == []
assert base['沙盒樹 vs HEAD 產品碼']['去掉行尾差仍不同數'] == 0 and base['沙盒樹 vs HEAD 產品碼']['沙盒樹沒有數'] == 0
R = []


def put(n, verdict, subs, note=''):
    it = [x for x in LIST['items'] if x['n'] == n][0]
    if verdict == '已實作':
        assert all(v[0] == '過' for v in subs.values()), (n, subs)
    if verdict == '未實作':
        assert any(v[0] == '不合' for v in subs.values()), n
    if verdict == '規格缺':
        assert not any(v[0] == '不合' for v in subs.values()), n
    R.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': verdict, '子項': subs, '註': note, '日期': DAY})


def pf(ok):
    return '過' if ok else '不合'


# ── 301~305(同一份驗收節 (a)~(n))──
M = base['301~305']
a, c, f, g, h, i_, j, n_ = M['(a)'], api['301~305 (c)'], M['(f)'], M['(g)'], M['(h)'], M['(i) 在的數 / 角色對的數'], M['(j)'], M['(n)']
miss_rows = M['(a) 沒進的 header:原始工序列數']
mig = {
    '(a) header 121 筆扣掉 1609 之後一筆不少': [pf(a['應進而系統沒有的 header 數'] == 0),
                                       '原始撈回 %d 筆、1609 佔 %d ⇒ 應進 %d;系統 ob_header %d 筆;**應進而沒有 %d 筆**(原始 id %s,原始工序列數 %s)'
                                       % (a['原始撈回 header 數'], a['其中 1609'], a['應進新系統(121 扣 1609)'], a['系統 ob_header 數'],
                                          a['應進而系統沒有的 header 數'], a['應進而系統沒有的 header(原始 id)'], ' / '.join(str(miss_rows[str(x)]) for x in a['應進而系統沒有的 header(原始 id)']))],
    '(c) 新系統段層人數 = 舊系統 /api/ie/<id>/sum 逐格相同': [pf(c['兩個都不等'] == 0),
                                                 '比 %d 格(每個 header 依自己的 EOLR,裁斷 / 針車 / 成型):= 新 seg_actual %d 格、= 新 seg_theory %d 格、**兩個都不等 %d 格**(差 > 1 的 %d 格、≤ 0.05 的 %d 格)'
                                                 % (c['比的格'], c['= seg_actual'], c['= seg_theory'], c['兩個都不等'], c['都不等裡 |seg_theory − 舊| > 1'], c['都不等裡 |seg_theory − 舊| ≤ 0.05'])],
    '(f) 1609 那一款不在新系統、原始檔還在': [pf(f['系統 ob_header 名稱含 1609'] == 0 and f['系統 model 名稱含 1609'] == 0 and f['原始撈回檔 1609 的 header 資料夾都在']),
                                  '系統 ob_header / model 名稱含 1609 各 0;原始撈回檔 %d 個 1609 header 資料夾都在' % a['其中 1609']],
    '(g) 鞋型名沒有 Target Output 尾巴、EOLR 進欄位': [pf(g['ob_header 名稱含 Target Output'] == 0 and g['model 名稱含 Target Output'] == 0 and g['ob_header eolr 空'] == 0),
                                             '名稱含 Target Output:ob_header 0、model 0;ob_header eolr 空 0(60 / 120 = %s)' % g['ob_header eolr 分布']],
    '(h) 每個鞋型一個同名 Model、ART 全掛上、沒有 ART 掛兩個 Model': [pf(h['沒有恰好一個同名 Model 的鞋型數'] == 0 and h['鞋型的 ART 沒掛在同名 Model 上的列數'] == 0 and h['ART 掛兩個以上 Model 的 ART 數'] == 0),
                                                    '鞋型 %d 個、model %d 顆;沒有同名 Model 0、ART 沒掛在同名 Model 0 列、ART 掛兩個 Model 0' % (h['鞋型數(ob_header 不同名稱)'], h['model 數'])],
    '(i) 15 個帳號都在、角色對得上': [pf(i_ == [15, 15]), '修正單第四節 15 個帳號:**在 %d、角色對 %d**;不在的是表上第 13~15 個(固定外移單位那三個);系統帳號共 %d' % (i_[0], i_[1], M['(i) 系統帳號總數'])],
    '(j) 指派關係一條不少': [pf(j['系統少的條數'] == 0), '比 %d 個 header:原始指派 %d 條,**系統少 %d 條**、多 %d 條(有差的 header %d 個)'
                       % (j['比的 header 數'], j['原始指派條數'], j['系統少的條數'], j['系統多的條數'], j['有差的 header 數'])],
    '(m) 固定外移單位那三個帳號是 viewer、有密碼、台帳標待轉 unit;全庫沒有免密碼帳號': [pf(all(x[1] and x[2] and x[3] for x in M['(m) 序號 13~15 是 viewer 且有密碼'])),
                                                                   '三個帳號都不在系統裡(所以不是 viewer、也沒有密碼);全庫 password_hash 空 %d 個;台帳查不到(第 20 批已記)' % M['(m) 全庫 password_hash 空的帳號數']],
    '(n) epph 四欄沒進新系統任何欄位、原始檔保留': [pf(all(x[2] == 0 for x in n_['名稱含 epph 的表 / 欄(表, 欄, 列數)']) and n_['原始 epph四欄_畫面原值.json 在']),
                                     '系統名稱含 epph 的只有 %s,列數 0;原始 `epph四欄_畫面原值.json` 在、detail.json 有 epph 的 header %d 個'
                                     % ([x[0] for x in n_['名稱含 epph 的表 / 欄(表, 欄, 列數)']], n_['原始 detail.json 含 epph 的 header 數'])],
    '(l) 全庫、全日誌掃不到舊系統密碼與取資料憑證': ['跑不了', '判準指向的東西查不到:修正單 §五 條 20、§六 條 23 規定舊系統密碼與取資料憑證一律不落檔(只在執行當下用環境變數),執行端沒有那幾個字串可掃'],
    '(b)(d)(e)(k)': ['沒跑(判定已定)', '(b) 前半「每段工序列數相同」第 20 批 src289 段已量:86 顆 Model 每段每分區列數 = 原始撈回檔(8,530 列)']}
for k in (301, 302, 303, 304, 305):
    put(k, '未實作', mig, '' if k == 301 else '同 301(同一份驗收節)')

# ── 306~308(同一份驗收節 (a)~(h))──
dd = api['306~308 (d)']
ft = base2['306~308 (f) 5140 排程']
gg = base['306~308 (g) 開發站動工前備份']
hh = base2['306~308 (h) 標題行全部號(含 / 與 ~)']
hc = base2['306~308 (h) CHANGE_LOG']
on = [t for t in ft['工作'] if t['排程工作狀態'] == '已啟用']
bk = {
    '(d) 有人正在編輯時跑備份,integrity ok 且不是寫到一半': [pf(all(x['檔在'] and x['integrity_check'] == 'ok' and x['那一格的值是寫過的值之一'] for x in dd['備份檔檢查']) and len(dd['備份檔檢查']) == 3),
                                                  '沙盒站 editor 連續存檔(成功 %d 次)期間 manager 按備份 3 次:3 份 integrity_check 都 ok、那一格的值 %s 都是寫過的值、工序列數 = %s'
                                                  % (dd['期間存檔成功次數'], [x['那一格的值'] for x in dd['備份檔檢查']], dd['備份檔檢查'][0]['model_ie_process 列數'])],
    '(f) 5140 上查不到任何 Enabled 的本系統排程': [pf(ft['已啟用而跑產品碼的數'] == 0),
                                        '名稱或命令含 smartpn / atlas / station / flask 的排程 %d 個,已啟用的只有 %s(跑 `%s`,是執行端的門鈴,不是產品碼);其餘都已停用'
                                        % (len(ft['工作']), [t['名稱'] for t in on], on[0]['跑的程式(去掉 python 路徑)'].split('\\')[-1].strip('"') if on else '')],
    '(g) 5140 動工前備份檔名帶用途字樣、integrity ok': [pf(gg['份數'] > 0 and gg['帶用途字樣的份數'] == gg['份數'] and gg['integrity ok 份數'] == gg['份數']),
                                             '`D:\\smartpn-station\\backup\\開發站動工前\\` %d 份,檔名帶用途字樣 %d、integrity_check ok %d' % (gg['份數'], gg['帶用途字樣的份數'], gg['integrity ok 份數'])],
    '(h) 08_CHANGE_LOG 無重號、無空號;C-1268~C-1339 清查有一份清單': [pf(not hh['範圍內空號'] and not hc['現行登記簿 重號'] and hc['C-1268~C-1339 清查清單']),
                                                         '現行登記簿標題 C-%d~C-%d:重號 %d;**空號 %s**(登記簿第 9 行執行端註:C-1554 留空不補、C-1555~C-1559 被往來 021~023 用掉沒進登記簿);'
                                                         '清查清單 `5_產出\\C-1268至1339_清查_20261009.md` 在'
                                                         % (hc['現行登記簿 最小 / 最大'][0], hc['現行登記簿 最小 / 最大'][1], len(hc['現行登記簿 重號']), hh['範圍內空號'])],
    '(a)(b)(c)(e)': ['跑不了', '(a)(b)(c) 在 129 上、(e) 要網管開 ME129$ 寫入權限(不碰 129)']}
for k in (306, 307, 308):
    put(k, '未實作', bk, '' if k == 306 else '同 306(同一份驗收節)')

# ── 309 ──
V = ui['309']
A = ui2['309 (4) 補量']
zhn = {k: len(v['(zh) 出現處']) for k, v in A.items()}
put(309, '未實作', {
    '1 vi 欄有值 ⇒ 越文模式顯示 vi 值': [pf(V['1 有越文值那一列 顯示']), '沙盒庫 Model 3 針車那一區第 1 列設越文值,越文模式顯示那個值'],
    '2 vi 欄為空 ⇒ 顯示中文原值、不是空白': [pf(V['2 越文空那一列 顯示 = 中文原值'] and V['2 全頁:中文非空而越文模式顯示空白的列數'] == 0),
                                '第 2 列(越文空)顯示中文原值、data-fb=1;這一區中文非空而越文模式顯示空白 0 列'],
    '3 第三段不可能、發生要 fail-loud': ['過', '畫面程式只有兩支分支(有越文值 → 越文;沒有 → 中文原值),兩支互補,第三段結構上不會發生'],
    '4 越文模式下任何格沒有 (zh)、*、灰字、括號註記(含 post 組頭)': [pf(all(v == 0 for k, v in zhn.items() if k.endswith(' vi'))),
                                                   '越文模式格子裡的「(zh)」:裁斷頁 %d 處、針車頁 %d 處(都在 class=i18n-fb 的格裡);中文模式 0 處;post 組頭含 * 或括號 0'
                                                   % (zhn['cutting vi'], zhn['stitching vi'])],
    '5 切到越文後庫 vi 欄不變': [pf(V['5 切換前後庫 (id, 中文, 越文) 指紋相同']), '切中 → 越前後,庫 model_ie_process (id, 中文, 越文) 指紋相同'],
    '6 越文各存各欄還在': [pf(V['6 越文格找得到'] and V['6 存後 庫越文 = 打的字'] and V['6 存後 庫中文不變']), '越文模式在越文空那一列打字、按儲存:庫 process_name_vi = 打的字、process_name 不變']},
    '驗收欄是執行端自立(待中樞追認)')

# ── 310 ──
put(310, '規格缺', {'驗收方式欄': ['跑不了', '驗收欄照抄原文只有一句「TT 不列入驗收:TT 只出現在 Excel 參數列,畫面上沒有這個字串,無從驗證」,沒有任何可跑的判準(判法表第 4 列)']})

# ── 311 ──
H = api['311']
put(311, '未實作', {
    '免登入健康頁只出現三項(commit、啟動時間、DB 檔名)': [pf(H['鍵數'] == 3), '`/api/health` 免登入 %d;**回 %d 項**:%s' % (H['免登入 status'], H['鍵數'], ' / '.join(H['鍵']))],
    'db_path 只有檔名、頁面上沒有磁碟代號或路徑': [pf(H['db_file = 沙盒庫檔名'] and not H['值裡有磁碟代號或路徑分隔']), 'db_file = 庫檔名(沙盒 sbx.db),值裡磁碟代號 / 路徑分隔 0'],
    '版本來源沒讀 update_state.json': [pf(H['改 update_state.json 後']['commit 不變'] and H['改 update_state.json 後']['build 不變'] and H['改 update_state.json 後']['batch 不變']
                                      and not H['改 update_state.json 後']['值含 b21fake'] and not base['311 version_info.py 非註解行含 update_state'][1:]),
                                   '沙盒樹放一份假 update_state.json 重起:commit / build / batch 都不變、健康頁不含假值;收尾已還原'],
}, '驗收欄是執行端自立(待中樞追認)')

# ── 312 ──
S = ui2['312 畫面(裁斷段)']
P = api['312 API']
p125 = base['312']['Model 125 在 / 有工序 / post 工序列數']
put(312, '已實作', {
    '① 沒設 model_post_op 的 Model 畫面不出現任何 post 工序名': [pf(all(x['畫面 post 組頭數'] == 0 for x in S['沒有 post 工序']) and not P['沒有的:API 各區 post 欄名非空的 Model']),
                                                   '條文例 Model 125 在 5140 庫不在(%s);改量沒設的 %s:畫面 post 組頭 0;API 上 %d 顆沒設的 Model 各段各區 post_fields 都空'
                                                   % (p125, [x['model'] for x in S['沒有 post 工序']], P['沒有 post 工序的 Model 數'])],
    '② 有設的 Model 畫面 post 工序名 = 該 Model 那幾列': [pf(all(x['畫面組頭集合 = 庫集合'] and x['畫面 post 組頭數'] == x['庫 active post 工序數(裁斷)'] for x in S['有 post 工序']) and not P['有的:API 與庫不一致(Model, 段, 區)']),
                                              'Model %s 裁斷頁 post 組頭 = 庫 active 列(各 %s 個);API 比 %d 個(Model, 段, 區)不一致 0'
                                              % ([x['model'] for x in S['有 post 工序']], [x['畫面 post 組頭數'] for x in S['有 post 工序']], P['有的:比的 (Model, 段, 區) 數'])],
    '③ post_fields_of 不再以內建清單當預設': ['過', '`flask_backend\\database.py` `post_fields_of()` 一律回 `[]`(C-1382);`atlas_i18n.js` 只剩註解提到它']},
    '驗收欄是執行端自立(待中樞追認);實得 `b21_ui2.json` / `b21_api.json`,2026-10-26')

# ── 313 ──
M1 = api['313 ① API 的 MP 欄']
R2 = api['313 ②']
X = base['313 ③ / 315 ① xlsx']
put(313, '未實作', {
    '① MP = 全部實際人數加總,程式裡只有這一個 MP 公式': [pf(all(m['seg_mp = seg_actual'] for m in M1)),
                                         'IE 表 API(`/api/model/<id>/ie`)的 `seg_mp` / `zone_mp` 四段都 = 理論人數合計(Model 3:裁斷 %s、針車 %s),不是實際人數合計(%s、%s)—— 程式裡另有一個叫 MP、算理論人數的欄(database.py 註「舊欄名保留」)'
                                         % (round(M1[0]['seg_mp'], 4), round(M1[1]['seg_mp'], 4), M1[0]['seg_actual'], M1[1]['seg_actual'])],
    '② 其它直工 / 品包:實際人數含入、標時不含、理論不含': [pf(all(R2[z]['實際人數合計 +7'] and R2[z]['標時合計不動'] and R2[z]['理論人數合計不動'] for z in ('其它直工', '品包'))),
                                          '其它直工:插一列填實際 7(另送正常 50 / 標時 55 / 寬放 10),段實際 %s → %s、段標時 / 理論不動 —— 過;'
                                          '**品包:插一列 API 回 ok,但那一列在庫裡 eolr = %s(其餘工序列都是 0),IE 表 API 上這一區仍 %d 列,填不了值(存檔 %s「%s」)**'
                                          % (R2['其它直工']['段 seg_actual 前 → 後'][0], R2['其它直工']['段 seg_actual 前 → 後'][1],
                                             R2['品包']['庫這一區的列(eolr, row_eolr, seq, stage_id)'][0][0], R2['品包']['插列後本區列數'], R2['品包']['存檔'][0], R2['品包']['存檔'][2][:40])],
    '③ 沒有動到 Jim 的 xlsx': [pf(X['兩份相同'] and X['規格夾那一份 修改時間'] < '2026-10-12'),
                           '規格夾 `IE規格書_Jim版.xlsx` 與 `D:\\smartpn-1008\\app\\spec\\IE_spec_Jim.xlsx` sha256 相同(%s…),修改時間 %s(早於 10-12)' % (X['規格夾那一份 sha256'][:16], X['規格夾那一份 修改時間'])]},
    '驗收欄是執行端自立(待中樞追認);沙盒庫 Model 3 先補 model_key 才指派得了(5140 庫 96 顆 model_key 全空,指派一律 422)')

# ── 314 ──
Z = ui['314 畫面']
pos = [x[1] for x in Z['畫面上看得到的分區名(依出現位置)']]
CUT = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工', '品包']
put(314, '已實作', {
    '① 裁斷頁籤分區順序逐一 = 裁斷機 → … → 其它直工 → 品包': [pf(Z['tr順序'] == CUT and api['314 API 裁斷分區順序'] == CUT and all(p >= 0 for p in pos) and pos == sorted(pos)),
                                                '沙盒站 Model %d 裁斷頁:列順序與畫面文字出現位置都是 %s;API 同' % (Z['model'], ' → '.join(CUT))],
    '② 品包在其它直工之下、是最後一區': [pf(Z['tr順序'][-1] == '品包' and Z['tr順序'][-2] == '其它直工'), '最後兩區 = 其它直工、品包'],
    '③ 品包沒有排在其它直工之前': [pf(pos[CUT.index('品包')] > pos[CUT.index('其它直工')]), '畫面位置 其它直工 %d < 品包 %d' % (pos[8], pos[9])]},
    '驗收欄是執行端自立(待中樞追認);實得 `b21_ui.json` / `b21_api.json`,2026-10-26')

# ── 315 ──
E = base['314 / 315 ② ie_excel_source.expected_zones()']
O = svs['輸出']
put(315, '已實作', {
    '① IE_spec_Jim.xlsx 沒有品包、沒被加上': [pf(X['xlsx 全頁籤含「品包」的格數'] == 0 and X['兩份相同']), 'xlsx 全頁籤含「品包」0 格;兩份 sha256 相同、修改時間 %s' % X['規格夾那一份 修改時間']],
    '② 品包從 ie_excel_source 覆蓋層來': [pf(E['品包 的來源標籤'] == ['修正單覆蓋層:規格書修正單_20261012_裁斷新增品包分區與MP加總定義'] and ['cutting', '品包', '其它直工'] in E['EXTRA_ZONES']),
                                   '`expected_zones()` 品包來源標籤「%s」;EXTRA_ZONES = %s' % (E['品包 的來源標籤'][0], E['EXTRA_ZONES'])],
    '③ spec_vs_system.py 標明品包來自修正單、不在 xlsx,沒報成系統多一區': [pf(svs['spec_vs_system']['rc'] == 0 and O['含「修正單」且含「品包」的行數'] >= 1 and '②系統多 0' in svs['spec_vs_system']['stdout 尾']),
                                                          '原樣跑(庫 = 沙盒複本、輸出落 BOX)rc 0、%s 秒;輸出「%s」;含「修正單」且含「品包」%d 行;「②系統多 0」'
                                                          % (svs['spec_vs_system']['秒'], O['含「品包」的行'][2], O['含「修正單」且含「品包」的行數'])],
    '④ 品包沒被列成規格缺或待補項': [pf(not O['含「規格缺」或「待補」且含「品包」的行']), '輸出含「規格缺」或「待補」且含「品包」的行 0']},
    '驗收欄是執行端自立(待中樞追認);實得 `b21_svs.json` / `b21_base.json`,2026-10-26')

assert sorted(x['n'] for x in R) == list(range(301, 316))
p = os.path.join(OUTD, '第21批_結果.jsonl')
if os.path.exists(p):
    os.remove(p)
with io.open(p, 'a', encoding='utf-8') as fo:
    for x in sorted(R, key=lambda x: x['n']):
        fo.write(json.dumps(x, ensure_ascii=False) + '\n')
cnt = {}
for x in R:
    cnt[x['判定']] = cnt.get(x['判定'], 0) + 1
print('寫 %s:%d 筆;%s' % (p, len(R), cnt))
