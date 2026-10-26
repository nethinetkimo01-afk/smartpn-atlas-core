# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 22 批(第 316~326 條,最後一批)判定工具。
判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
只讀量測工具 `acc_032_recheck_b22_probe.py` 各段落檔(`9_待刪\\032_recheck\\b22_<段>.json`),
每一子項的「過 / 不合」由數字算出來(assert 擋住:判已實作的條,每一子項都要真的量過)。
用法:python tools/acc_032_recheck_b22.py  → 寫 11 筆到 `第22批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
OUTD = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = json.load(io.open(os.path.join(OUTD, '第22批_清單.json'), encoding='utf-8'))
DAY = '2026-10-26'


def J(n):
    return json.load(io.open(os.path.join(BOX, n), encoding='utf-8'))


base, api, ui, tst, end = J('b22_base.json'), J('b22_api.json'), J('b22_ui.json'), J('b22_tst.json'), J('b22_end.json')
LIVE0 = 'f07dd7e3384179f2'
for d in (base, api, ui, tst):
    assert d['5140 開場']['station.db'][1] == LIVE0 and d['5140 收尾']['station.db'][1] == LIVE0
    assert d['5140 開場']['5140 行程起始'] == d['5140 收尾']['5140 行程起始'] == '2026-10-20T08:27:11'
assert end['5140 收尾']['station.db'][1] == LIVE0
assert base['產品碼 1423895(第 21 批量的那一版)→ HEAD 有變的檔'] == [] and base['本工作樹產品碼未提交改動'] == []
assert base['沙盒樹 vs HEAD 產品碼']['去掉行尾差仍不同數'] == 0 and base['沙盒樹 vs HEAD 產品碼']['沙盒樹沒有數'] == 0
R = []


def put(n, verdict, subs, note=''):
    it = [x for x in LIST['items'] if x['n'] == n][0]
    if verdict == '已實作':
        assert all(v[0] == '過' for v in subs.values()), (n, subs)
    if verdict == '未實作':
        assert any(v[0] == '不合' for v in subs.values()), n
    if verdict == '規格缺':
        assert not any(v[0] == '不合' for v in subs.values()) and any(v[0] == '跑不了' for v in subs.values()), n
    R.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': verdict, '子項': subs, '註': note, '日期': DAY})


def pf(ok):
    return '過' if ok else '不合'


W = api['316 / 318 插列填值']
T = ui['316 / 318 各段分區表(中文)']
PB = ui['316 ③④⑤ 品包打字儲存']
CUT = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工', '品包']
THREE = ['序號', '流程', '實際人數']
pb_t = [z for z in T['cutting'] if z['name'] == '品包'][0]
VL = ui['316 ⑥ 越文:最後一個分區']
f = lambda x: float(x or 0)

# ── 316 ──
put(316, '未實作', {
    '① 品包在其它直工之下、最後一區': [pf(ui['316 ① 裁斷分區順序'] == CUT), '沙盒站真瀏覽器 Model %d 裁斷頁分區順序:%s' % (ui['樣本']['model'], ' → '.join(ui['316 ① 裁斷分區順序']))],
    '② 三欄 序號 / 流程 / 實際人數,沒有第四欄': [pf(pb_t['hdr2_nonempty'] == THREE), '品包表頭第二層有字的欄 = %s' % ' / '.join(pb_t['hdr2_nonempty'])],
    '③ 流程與實際人數可輸入、序號自動編號': [pf(PB['存前 新增列可填欄(class)'] == ['pn', 'ac'] and PB['存前 新增列的序號格'] == '1' and PB['存後 API 品包列(seq, 流程, 實際)'][:1] == [[1, 'B22品包二', 2.0]]),
                              '空的品包分區有一列常駐新增列,可填欄只有流程(pn)與實際人數(ac)、序號格自己顯示 1;打字按儲存、重載後 API 品包 = %s' % PB['存後 API 品包列(seq, 流程, 實際)']],
    '④ 填值後實際人數合計增加該值、標時與理論人數合計不變': [pf(abs(f(PB['④ 段實際 前 → 後'][1]) - f(PB['④ 段實際 前 → 後'][0]) - 2) < 1e-9 and PB['④ 段標時 前 → 後'][0] == PB['④ 段標時 前 → 後'][1] and PB['④ 段理論 前 → 後'][0] == PB['④ 段理論 前 → 後'][1]),
                                       '畫面填 2:段實際 %s → %s、段標時 %s 不動、段理論 %s 不動;API 另插一列填 3 也是 +3(%s → %s)'
                                       % (PB['④ 段實際 前 → 後'][0], PB['④ 段實際 前 → 後'][1], round(PB['④ 段標時 前 → 後'][0], 4), round(PB['④ 段理論 前 → 後'][0], 4),
                                          W['cutting/品包']['段實際 前 → 後'][0], W['cutting/品包']['段實際 前 → 後'][1])],
    '⑥ 切越文:欄名 STT / Công đoạn / Số người thực tế、分區名仍是「品包」': [pf(VL['hdr2_nonempty'] == ['STT', 'Công đoạn', 'Số người thực tế'] and VL['name'] == '品包'),
                                                                 '越文模式欄名 = %s(過);**分區名顯示「%s」,不是「品包」**(其它直工同樣顯示「%s」)'
                                                                 % (' / '.join(VL['hdr2_nonempty']), VL['name'], ui['316 ⑥ 越文:裁斷各分區名'][-2])],
    '⑨ 空的品包分區不讓合計變 0 或錯誤,顯示「待填/—」': [pf('實際人數 —' in pb_t['zone_h'] and '理論人數 —' in pb_t['zone_h']),
                                         '空的品包分區標題列:分區 IE 秒「—」、理論人數「—」、實際人數「—」(不是 0)'],
    '⑤ 某列實際人數留空的標示': ['沒跑(判定已定)', '本輪工具打第二列時打進同一列常駐新增列(新增列沒有多長一列),量不到「留空」那一列;判定已由 ⑥ 定'],
    '⑦ spec_vs_system 基準 24 區、品包逐欄差異 0、標明來源': ['沒跑(判定已定)', '第 21 批 315 ③ 已原樣跑過一次(rc 0、品包標明來自修正單、②系統多 0),本批沒重跑'],
    '⑧ 編製表裁斷段人力變動量 = 品包實際人數加總': ['沒跑(判定已定)', '']},
    '驗收欄是執行端自立(待中樞追認);沙盒庫 Model 3 先補 model_key 才指派得了。另記:API 對空的品包插一列,寫進庫的那一列 eolr = 120(其餘工序列都是 0),IE 表 API / 畫面都看不到它;要另送一次帶 seq 的存檔才長出 eolr 0 那一列,eolr 120 那一列留著(見 b22_api.json)')

# ── 317 ──
M = base['317']
g2 = [g for g in M['報告逐組'] if g['保留 header(原始 id)'] == 3][0]
g4 = [g for g in M['報告逐組'] if g['保留 header(原始 id)'] == 8][0]
rows_of = lambda g: [x[1] for m in g['保留 header 掛的 Model 與列數'] for x in m['各版列數(stage_id, 列)']]
put(317, '規格缺', {
    '① 唯一值重複留 id 升冪較早那套,不是兩套都不匯': [pf(all(g['保留 id < 不匯 id(升冪先到先留)'] and rows_of(g) == [g['報告保留列 / 不匯列'][0]] for g in M['報告逐組'])),
                                       '報告 6 組逐組:保留 id 都 < 不匯 id;5140 線上複本每組保留 header 掛的 Model 只有一版、列數 = 報告保留列數(%s);不匯那一套的列沒進(不匯 header 本身在 ob_header 裡,列不在)'
                                       % ' / '.join(str(rows_of(g)[0]) for g in M['報告逐組'])],
    '② 不採 8707、8166 當應搬數': [pf(not M['報告含 8707 或 8166 當應搬'] and M['報告的應搬總列數'] == 8530), '匯入報告應搬總列數 %d,含 8707 / 8166 當應搬 0 處' % M['報告的應搬總列數']],
    '③ 條文那兩款保留 30 列(丟 133)、27 列(丟 100)': [pf(rows_of(g2) == [30] and g2['報告保留列 / 不匯列'] == [30, 133] and rows_of(g4) == [27] and g4['報告保留列 / 不匯列'] == [27, 100]),
                                            '第 1 款(保留 header 3):系統 Model %d 列數 %s、報告 30 / 133;第 2 款(保留 header 8):系統 Model %d 列數 %s、報告 27 / 100'
                                            % (g2['保留 header 掛的 Model 與列數'][0]['model'], rows_of(g2)[0], g4['保留 header 掛的 Model 與列數'][0]['model'], rows_of(g4)[0])],
    '⑤ 匯入報告逐組列出保留哪一個 header、不匯哪一個、各幾列': [pf(M['報告組數'] == 6 and M['報告逐組欄名'] == ['| 鞋型 | 保留 header | 保留列數 | 不匯 header | 不匯列數 |']),
                                             '`舊系統資料_20261009\\匯入報告_清空重匯_20261012.md` 第二節 6 組,欄 = 鞋型 / 保留 header / 保留列數 / 不匯 header / 不匯列數'],
    '④ 原始資料留著(匯入前後逐位元相同)': ['跑不了', '判準指向的「匯入前」那一份查不到:`舊系統資料_20261009\\` 底下 .json / .md 含 sha 字樣的只有 `129切換作業清單_待Jim排時間.md`(不是原始檔指紋),沒有匯入前的逐位元紀錄可比']},
    '驗收欄是執行端自立(待中樞追認);「= 8530」照驗收欄不驗(待中樞裁第 55 筆),5140 線上複本工序列數另記 %d' % M['5140 線上複本 model_ie_process 列數'])

# ── 318 ──
segs = ('cutting', 'stitching', 'assembly', 'stf')
qz = ['%s/其它直工' % s for s in segs] + ['cutting/品包']
put(318, '已實作', {
    '① 四個資料頁籤各加一道水蜘蛛 N:實際人數合計增加 N': [pf(all(W[k]['① 實際人數合計 +3'] for k in qz)), '沙盒站 API,Model 3:四段其它直工 + 裁斷品包各插一列填 3,段實際 %s'
                                        % ';'.join('%s %s → %s' % (k, W[k]['段實際 前 → 後'][0], W[k]['段實際 前 → 後'][1]) for k in qz)],
    '② 標時合計不變': [pf(all(W[k]['② 標時合計不動'] for k in qz)), '五處段標時前後相同'],
    '③ 理論人數合計不變': [pf(all(W[k]['③ 理論人數合計不動'] for k in qz)), '五處段理論前後相同'],
    '④ 其它直工只有 序號 / 流程 / 實際人數 三欄,沒有理論人數欄': [pf(all([z for z in T[s] if z['name'] == '其它直工'][0]['hdr2_nonempty'] == THREE for s in segs)),
                                              '沙盒站真瀏覽器四段其它直工表頭第二層有字的欄都 = 序號 / 流程 / 實際人數(API 欄定義 = process_name / actual_operators)']},
    '驗收欄是執行端自立(待中樞追認);品包那一處是先另送一次帶 seq 的存檔才看得到(見 316 註)')

# ── 319 ──
X = api['319']
mr = X['② manager 直打 Model 路刪版']
ar = X['② admin 直打 Model 路刪版']
put(319, '未實作', {
    '① editor(data_entry)刪得了版本': [pf(X['① editor 刪甲'][0] == 200 and X['① 甲刪後還在庫'] == 0), 'editor 另存一版再刪:200、庫裡那一版不在了'],
    '② manager、admin 直打刪版 API 回 403「需要編輯員權限(刪版)」': [pf(all(X['② %s 直打 %s 路刪版' % (w, r)][0] == 403 and X['② %s 直打 %s 路刪版' % (w, r)][1].replace('（', '(').replace('）', ')') == '需要編輯員權限(刪版)'
                                                          for w in ('manager', 'admin') for r in ('Model', 'header'))),
                                                     'header 路 `POST /api/ie/stages/<h>/<s>/delete`:manager / admin 都 403「%s」(過;括號是全形);**Model 路 `DELETE /api/model/<id>/ie_stages/<sid>`(編輯頁「刪除這一版」走的這一支)**:manager 403「%s」、admin 403「%s」,**字面不是「需要編輯員權限(刪版)」**;兩角色直打前後庫指紋相同、那一版還在'
                                                     % (X['② manager 直打 header 路刪版'][1], mr[1], ar[1])],
    '③ _require_stage_deleter 只放 data_entry': [pf(base['319 ③ 放行條件只認 data_entry']), "程式(去註解):`if not u or u['role'] != 'data_entry': return 403`,沒有其他角色字樣"]},
    '驗收欄是執行端自立(待中樞追認);若中樞認為「刪版 API」只指 `_require_stage_deleter` 守的 header 路,② 會變成過、本條變已實作')

# ── 320 ──
D = ui['320 / 322 / 324 刪道']
d0, d1 = D['沒合併'], D['合併']
nodlg = lambda d: (not d['頁內對話框'].get('there') or not d['頁內對話框'].get('vis')) and not d['原生對話框']
put(320, '已實作', {
    '① 按工序旁的「×」不跳對話框': [pf(nodlg(d0) and nodlg(d1)), '沙盒站真瀏覽器 editor:沒合併、合併各按一次,#atlas-dlg 不在、原生對話框 0'],
    '② 按完列數真的減一': [pf(d0['畫面列數 前 → 後'][1] == d0['畫面列數 前 → 後'][0] - 1 and d0['庫列數 前 → 後'][1] == d0['庫列數 前 → 後'][0] - 1
                           and d1['畫面列數 前 → 後'][1] == d1['畫面列數 前 → 後'][0] - 1 and d1['庫列數 前 → 後'][1] == d1['庫列數 前 → 後'][0] - 1),
                    '沒合併:畫面 %s、庫 %s;合併:畫面 %s、庫 %s' % (d0['畫面列數 前 → 後'], d0['庫列數 前 → 後'], d1['畫面列數 前 → 後'], d1['庫列數 前 → 後'])],
    '③ 有合併、沒合併兩種各驗一次': [pf(nodlg(d0) and nodlg(d1) and d1['被按那一道(row id)已刪']), '兩種都量了,結果同 ①②']},
    '驗收欄是執行端自立(待中樞追認);實得 `b22_ui.json`,2026-10-26')

# ── 321 ──
S = ui['321 刪版']
put(321, '已實作', {
    '① 刪版本跳對話框': [pf(S['① 按刪版:頁內對話框'].get('vis') is True), '按「刪除這一版」:#atlas-dlg 出現且可見,標題「%s」' % S['① 按刪版:頁內對話框']['title']],
    '② 框內指名刪哪一版、影響幾列、不可復原': [pf(S['② 框內有版本名'] and S['② 框內列數 = 丙在庫的列數'] and S['② 框內有不可復原']),
                                '框內「%s」;那一版在庫 %d 列' % (S['① 按刪版:頁內對話框']['msg'].replace('\n', ' '), S['丙在庫的列數'])],
    '③ 按取消:版本數與資料不動': [pf(S['③ 取消後 丙還在'] == 1 and S['③ 取消後 庫指紋相同']), '取消後那一版還在、該 Model 版本與工序指紋前後相同'],
    '④ 按確定才刪': [pf(S['④ 第二次對話框可見'] and S['④ 確定後 丙還在'] == 0 and S['④ 確定後 丙的列數'] == 0), '再按一次、按確定:那一版與它的 %d 列都不在了' % S['丙在庫的列數']]},
    '驗收欄是執行端自立(待中樞追認);實得 `b22_ui.json`,2026-10-26')

# ── 322 ──
C = base['323']
put(322, '已實作', {
    '① 刪合併群組內的一道不跳框': [pf(nodlg(d1)), '#atlas-dlg 不在、原生對話框 0'],
    '② 同一交易內該群兩表列被刪、該群消失': [pf(d1['群兩表該群列數(刪後)'] == [0, 0] and C['② commit 次數'] == 1 and C['② 含 _dissolve_group(同交易解除合併)']),
                                '群 %s(headcount %s)刪後 model_ie_process_group / model_ie_group_headcount 該群各 0 列;`delete_model_ie_row` 解除合併、刪道在同一個交易(commit 1 次)'
                                % (d1['群(刪前)'], d1['headcount(刪前)'])],
    '③ 剩餘各道實際人數逐格 = 合併前原值': [pf(d1['剩餘各道實際人數逐格相同']), '剩餘 %d 道逐格前後相同(先填過 1.5 / 3.5 / 4.5 的那幾道仍是原值)' % len(d1['剩餘各道實際人數 前 = 後'])],
    '④ 被按的那一道被刪': [pf(d1['被按那一道(row id)已刪']), '那一道的 row id 不在庫裡了'],
    '⑤ 訊息列「已解除合併群 Gn,各道恢復原本的實際人數」,不是對話框': [pf(bool(re.search(r'已解除合併群 G\d+[,，]各道恢復原本的實際人數', d1['訊息列'])) and nodlg(d1)), '訊息列「%s」' % d1['訊息列']],
    '⑥ 沒有自動重算人數、沒有殘缺的群、沒有靜默解除': [pf(d1['其他群 seqs / headcount 有變的數'] == [0, 0] and d1['剩下只有部分成員的群(zb)'] == 0 and d1['剩餘各道實際人數逐格相同'] and '已解除合併群' in d1['訊息列']),
                                   '其他群 seqs / headcount 變動 0;該分區剩下的群 0;剩餘各道實際人數不動;訊息列有說']},
    '驗收欄是執行端自立(待中樞追認)。驗收欄寫的表名是 `ie_process_group` / `ie_group_headcount`(header 層,5140 庫各 %d / %d 列,刪前刪後不變);Model 頁刪道動的是 `model_ie_process_group` / `model_ie_group_headcount`,本條照後者判'
    % tuple(d1['header 層 ie_process_group / ie_group_headcount 列數 前 → 後'][0]))

# ── 323 ──
TC, TG = tst['test_confirm_delete_ui.py'], tst['test_group_shift.py']
tc_ok = TC['rc'] == 0 and not TC['失敗行']
tg_ok = TG['rc'] == 0 and not TG['失敗行']
lines = '\n'.join(TC['含「不跳」的行'] + TC['含「列數」或「減一」的行'] + TC['含「原值」的行'] + TC['含「取消」的行'])
has = lambda *ks: all(any(k in l for l in lines.splitlines()) for k in ks)
put(323, '已實作' if (tc_ok and tg_ok and has('C616-1', 'C616-2', 'G-1', 'G-4', 'V-3')) else '未實作', {
    '① deleteRowAt 不再呼叫 AtlasDialog.confirm': [pf(not C['① deleteRowAt(去註解)含 AtlasDialog.confirm'] and not C['① deleteRowAt(去註解)含 confirm(']), '`deleteRowAt` 去掉註解後沒有 confirm 呼叫'],
    '② delete_model_ie_row 沒有 group_confirm 與 409,改成同交易解除合併 + 刪道': [pf(not C['② delete_model_ie_row(去註解)含 group_confirm'] and not C['② 含 409'] and C['② 含 _dissolve_group(同交易解除合併)'] and C['② commit 次數'] == 1),
                                                                 '去註解後 group_confirm 0、409 0;有 `_dissolve_group`、commit 1 次'],
    '③ delStage 保留確認框、內容照條 2': [pf(C['③ delStage(去註解)含 AtlasDialog.confirm'] and all(k in C['③ 確認框字面(ask.delstage zh)'] for k in ('{name}', '{k}', '不可復原'))),
                                 '`delStage` 有 AtlasDialog.confirm;字面「%s」' % C['③ 確認框字面(ask.delstage zh)'].replace('\\n', ' ')],
    '④ test_confirm_delete_ui / test_group_shift 已改成三種驗法': [pf(tc_ok and tg_ok and has('C616-1', 'C616-2', 'G-1', 'G-4', 'V-3')),
                                                       '兩支原樣跑(沙盒樹、TEMP 在沙盒):test_confirm_delete_ui rc %s、%s 秒、✗ 行 %d;test_group_shift rc %s、%s 秒、✗ 行 %d;刪道不跳框且列數減一(C616-1 / C616-2)、刪群內的道不跳框且群消失且剩餘人數逐格 = 原值(G-1 / G-3 / G-4)、刪版本跳框且取消後版本數不變(V-1 / V-3)都在輸出裡'
                                                       % (TC['rc'], TC['秒'], len(TC['失敗行']), TG['rc'], TG['秒'], len(TG['失敗行']))]},
    '驗收欄 = 條文第 4 點;實得 `b22_base.json` / `b22_tst.json`,2026-10-26')

# ── 324 ──
put(324, '規格缺', {
    '① 刪道(含合併群組內的道)沒有任何確認框或防呆': [pf(nodlg(d0) and nodlg(d1)), '同 320 ①'],
    '② 刪版本仍有確認框': [pf(S['① 按刪版:頁內對話框'].get('vis') is True), '同 321 ①'],
    '③ 刪道後沒有自動重算人數': [pf(d1['其他群 seqs / headcount 有變的數'] == [0, 0] and d1['剩餘各道實際人數逐格相同']), '同 322 ⑥'],
    '④ 刪道驗收有驗「列數真的減一」': [pf(tc_ok and has('C616-2', 'G-2')),'test_confirm_delete_ui 的 C616-2「列數真的減一」、G-2「列數真的減一」在輸出裡、過'],
    '第 4 點「不得在中樞未取得 Jim 明示時,裁示取代 Jim 的既有裁定」': ['跑不了', '驗收欄自己寫:管的是中樞,不是系統行為,從系統驗不到,要中樞裁怎麼驗(判準指向的東西沒有寫明)']},
    '驗收欄是執行端自立(待中樞追認);系統行為四點都過,只差第 4 點那一句')

# ── 325 ──
G = api['325']
O = ui['325 ② zc 顯示順序']
B3 = base['325 ③']
put(325, '已實作', {
    '① 群組成員 per EOLR:60、120 各有自己的群組': [pf(G['① 庫裡這一區的群(eolr, seqs)'] == [[60, '[1, 2]']] and G['① API 120 本區群相關鍵']['groups'] == [] and len(G['① API 60 本區群相關鍵']['groups']) == 1),
                                        '只在 60 建 [1,2]:庫裡那一區只有 60 那一群;API 60 有一群、120 0 群'],
    '② 不相鄰合併 [1,3] 顯示 1、3、2、4、5…,切 EOLR 跟著該版群組變': [pf(O['120(有 [1,3] 群)'][:5] == [1, 3, 2, 4, 5] and O['60(沒有群)'][:5] == [1, 2, 3, 4, 5]),
                                                       '沙盒站真瀏覽器:120(有 [1,3] 群)顯示 %s…;切 60(沒有群)顯示 %s…' % (O['120(有 [1,3] 群)'][:6], O['60(沒有群)'][:6])],
    '③ model_ie_process.seq 仍只存一份,沒有 per-EOLR seq 欄或第二份工序列': [pf(B3['model_ie_process 欄名含 seq 的'] == ['seq'] and B3['同一 (model, stage, 段, 區, seq) 有兩列以上的數'] == 0 and B3['model_ie_process eolr 分布'] == [[0, 8530]]),
                                                             '5140 線上複本:欄名含 seq 的只有 seq;8,530 列 eolr 全是 0;同一 (Model, 版, 段, 區, seq) 兩列以上 0'],
    '④ 切換前後總流程數量相同': [pf(G['④ 兩版相同']), '60 / 120 各段道數 %s' % G['④ 各段道數(60 / 120)']['120']],
    '⑤ 條 1 的位移同步在 60、120 兩版各驗一次': [pf(G['⑤ 兩版成員(row id)前後相同'] and G['⑤ 刪掉插的那一道後群回原 seqs'][2]),
                                     '60 [3,4]、120 [4,5] 兩群,在第 1 道後插一道:%s;兩版成員(row id)前後相同;刪掉插的那一道後兩群回原 seqs' % G['⑤ 群 seqs 前 → 後']]},
    '驗收欄是執行端自立(待中樞追認);③ 另記:API 對空分區插列會寫一列 eolr = 120(見 316 註),5140 線上複本沒有這種列')

# ── 326 ──
P = ui['326 ① 入口節點']
A = ui['326 ②③ API / 庫']
put(326, '未實作', {
    '① 入口節點數 0(「不可」的角色)': [pf(P['admin']['/bianche']['bz_inp_可操作'] == 0 and all(P[r]['/ds04']['selVersion_可操作'] is False for r in ('admin', 'editor', 'viewer'))),
                              '沙盒站真瀏覽器:`/bianche` 手填格(input.bz-inp)admin 看得見且可操作 **%d** 格(manager %d、editor %d、viewer %d),而 admin 直打 `/api/bianzhi/unit_manual` 403;'
                              '`/ds04` 版本下拉 #selVersion 對 admin / editor / viewer 都看得見且可操作,而三者直打 `/api/ds04/version/set_current` 403'
                              % (P['admin']['/bianche']['bz_inp_可操作'], P['manager']['/bianche']['bz_inp_可操作'], P['editor']['/bianche']['bz_inp_可操作'], P['viewer']['/bianche']['bz_inp_可操作'])],
    '② 直打 API 回 403': [pf(all(A[r][k][0] == 403 for r in ('admin', 'editor', 'viewer') for k in A[r] if k.startswith('/api'))), 'admin / editor / viewer 直打兩支都 403'],
    '③ 回頭查資料庫沒被改': [pf(all(A[r]['各表列數指紋前後相同'] for r in A)), '各表列數指紋前後相同'],
    '④ 同一輪有「可」的角色當對照組': [pf(A['manager']['/api/bianzhi/unit_manual'][0] not in (401, 403) and A['manager']['/api/ds04/version/set_current'][0] not in (401, 403)),
                           'manager 直打兩支 %s / %s(沒被擋;空 body 所以 400 / 版本不存在)' % (A['manager']['/api/bianzhi/unit_manual'][0], A['manager']['/api/ds04/version/set_current'][0])]},
    '只量 10-14 夜實測記的兩類入口(bianche admin 手填格、ds04 版本下拉),其餘頁 × 角色沒跑(判定已定)')

assert sorted(x['n'] for x in R) == list(range(316, 327))
p = os.path.join(OUTD, '第22批_結果.jsonl')
if os.path.exists(p):
    os.remove(p)
with io.open(p, 'a', encoding='utf-8') as fo:
    for x in sorted(R, key=lambda x: x['n']):
        fo.write(json.dumps(x, ensure_ascii=False) + '\n')
cnt = {}
for x in R:
    cnt[x['判定']] = cnt.get(x['判定'], 0) + 1
print('寫 %s:%d 筆;%s' % (p, len(R), cnt))
