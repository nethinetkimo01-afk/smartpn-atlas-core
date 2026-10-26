# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 19 批(第 271~285 條)判定工具。
判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
只讀量測工具 `acc_032_recheck_b19_probe.py` 各段落檔(`9_待刪\\032_recheck\\b19_<段>.json`)與兩支小量表的落檔,
每一子項的「過 / 不合」由數字算出來(assert 擋住:判已實作的條,每一子項都要真的量過)。
用法:python tools/acc_032_recheck_b19.py  → append 15 筆到 `第19批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
OUTD = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = json.load(io.open(os.path.join(OUTD, '第19批_清單.json'), encoding='utf-8'))


def J(n):
    return json.load(io.open(os.path.join(BOX, n), encoding='utf-8'))


calc, base, api, ui, uid, u280 = (J('b19_calc_fed.json'), J('b19_base.json'), J('b19_api.json'),
                                  J('b19_ui.json'), J('b19_ui_d.json'), J('b19_ui280.json'))
pwt, s46 = J('b19_pw_tracked.json'), J('b19_280_46.json')
LIVE0 = 'f07dd7e3384179f2'
for d in (calc, base, api, ui, uid, u280):
    assert d['5140 開場']['station.db'][1] == LIVE0 and d['5140 收尾']['station.db'][1] == LIVE0
    assert d['5140 開場']['5140 行程起始'] == d['5140 收尾']['5140 行程起始'] == '2026-10-20T08:27:11'
assert base['產品碼 ac58814(第 18 批量的那一版)→ HEAD 有變的檔'] == []
R = []


def put(n, verdict, subs, note=''):
    it = [x for x in LIST['items'] if x['n'] == n][0]
    if verdict == '已實作':
        assert all(v[0] == '過' for v in subs.values()), (n, subs)
    if verdict == '未實作':
        assert any(v[0] == '不合' for v in subs.values()), n
    R.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': verdict, '子項': subs, '註': note, '日期': '2026-10-25'})


def pf(ok):
    return '過' if ok else '不合'


# ── 271 ──
c120, c60 = calc['比對']['EOLR 120'], calc['比對']['EOLR 60']
assert all(v['status'] == 200 and v['ok'] for k, v in calc['餵入'].items() if k.startswith('EOLR'))
zones = [k for k in c120 if '/' in k]
row_ok = all(not c[k]['輸入不同'] and not c[k]['輸出不同'] for c in (c60, c120) for k in zones)
cut = c120['cutting/裁斷機']
tot_bad = sorted({k for c in (c60, c120) for k in zones if c[k].get('分區合計 不同')})
put(271, '未實作', {
    '①~⑨ 逐列逐格(餵 Excel 輸入後,EOLR 60 / 120 兩份)': [pf(row_ok), '%d 個分區輸入全同、輸出全同(裁斷機每份 27 格)' % len(zones)],
    '⑩ 分區合計': [pf(not tot_bad), '不同的分區:%s;裁斷機 EOLR 120 Excel 標時 %.1f / 理論 %.2f / 實際 %.1f,系統 %.1f / %.4f / %.1f'
                 % (tot_bad, cut['分區合計 Excel']['標時'], cut['分區合計 Excel']['理論'], cut['分區合計 Excel']['實際'],
                    cut['分區合計 系統']['標時'], cut['分區合計 系統']['理論'], cut['分區合計 系統']['實際'])],
    '⑪ 四個頁籤「生產目標」欄節點數': ['沒跑(判定已定)', '']})
assert tot_bad == ['cutting/裁斷機']
# ── 272 ──
u18 = base['第 18 批 upd 段實得(同一份產品碼)']
put(272, '未實作', {
    '1 埠號寫在 02_OUT 與 IE交接說明': [pf(base['272 ①']['02_OUT 含 5150 的行數'] > 0 and base['272 ①']['IE交接說明 含 5150 的行數'] > 0),
                                   '02_OUT 含 5150 %d 行、IE交接說明 %d 行' % (base['272 ①']['02_OUT 含 5150 的行數'], base['272 ①']['IE交接說明 含 5150 的行數'])],
    '3 畫面「可更新:第 N 批 · 驗收範圍」': [pf(base['274 / 272 ie_list.html 字面處數']['可更新:'] > 0), 'ie_list.html「可更新:」%d 處;第 18 批實得提示「%s」' % (
        base['274 / 272 ie_list.html 字面處數']['可更新:'], u18['有新包 manager 提示'].replace('\n', ' / '))],
    '4 成功顯示「已更新到第 N 批」/ 失敗那一句': [pf(u18['正案 已更新到第 N 批 處數'] > 0), '第 18 批實得:正案停在「%s」、反案停在「%s」' % (u18['正案收尾提示'], u18['反案收尾提示'])],
    '2 / 5 / 6 / 9': ['沒跑(判定已定)', '第 18 批 53-2a ③ / 53-5 ③ 已量到不合'], '7 / 8': ['不驗(條文自己寫不驗)', '']})
# ── 273 ──
a273 = api['273 第 2b 條']
put(273, '未實作', {
    '第 2b 條 ART 組成變了 ⇒ 核准被擋': [pf(a273['核准'][0]['ok'] is False and a273['核准'][0]['art_changed'] and a273['核准後 model_ie_stage_approved 列數'] == 0), '核准回 ok=false、art_changed、通過帳 0 列'],
    '第 2b 條 提示逐字「ART 組成已變更,請重新送審」': [pf(all(a273['提示逐字相同'])), '實得字串在中間多「(送審時:…;現在:…)」'],
    '(a)~(f)、第 1 / 3 / 3a / 5 / 7 / 8 條': ['沒跑(判定已定)', '']})
# ── 274 ──
put(274, '未實作', {
    '(a) 沒有新包:反灰、按不下去、「目前版本:第 N 批 已是最新」': [pf(u18['沒有新包 manager disabled'] is True and '目前版本:第' in u18['正案之後 manager 提示'] and '已是最新' in u18['正案之後 manager 提示']),
                                                   '第 18 批實得 disabled True;批次已驗證後提示「%s」' % u18['正案之後 manager 提示'].replace('\n', ' / ')],
    '(b) 新包放進去 ⇒「可更新:第 N+1 批」': [pf('可更新:' in u18['有新包 manager 提示']), '實得「%s」;ie_list.html「可更新:」%d 處' % (
        u18['有新包 manager 提示'].replace('\n', ' / '), base['274 / 272 ie_list.html 字面處數']['可更新:'])],
    '(d) 壞包 ⇒「更新失敗,已退回第 N 批,資料未動」': [pf(u18['反案 更新失敗已退回 處數'] > 0), '實得停在「%s」;ie_list.html「更新失敗,已退回第」%d 處' % (
        u18['反案收尾提示'], base['274 / 272 ie_list.html 字面處數']['更新失敗,已退回第'])],
    '(c) / (e) / (f) / (g)': ['沒跑(判定已定)', '']})
# ── 275 ──
b275 = base['275']
put(275, '未實作', {
    '① 帳號密碼沒有寫進任何檔案或程式碼': [pf(pwt['命中檔數'] == 0), '往來 041 那一個密碼字串在產品追蹤檔 %d / %d 檔、%d 處(含 flask_backend/database.py 第 %s 行 PW_BLOCKLIST)' % (
        pwt['命中檔數'], pwt['追蹤檔數'], pwt['命中處數'], b275['④ database.py 含舊初始密碼的行'])],
    '③ install_129.py 沒有預設密碼常數、沒有 admin 登入檢查': [pf(b275['③ install_129.py 含舊初始密碼處數'] == 0 and b275['③ install_129.py 含 /api/login 處數'] == 0), '密碼字串 0、/api/login 0'],
    '⑤ test_no_default_password 8/8': [pf(b275['⑤ test_no_default_password']['rc'] == 0 and b275['⑤ test_no_default_password']['✓'] == 8 and b275['⑤ test_no_default_password']['✗'] == 0), '8 ✓ / 0 ✗,紅向 2 個有效'],
    '⑥ tree 裡沒有三支舊演練': [pf(not b275['⑥ git ls-files 命中 drill_install / drill_update / first_gate_1008'] and not b275['⑥ 根目錄檔名命中']), '0 / 0'],
    '② / ④': ['沒跑(判定已定)', '④ 另記:禁用清單裡是 041 那一個字串;測試檔叫「舊初始密碼」的那一個字串追蹤檔 0 處(⑤ 第一項)']})
# ── 276 ──
b276 = base['276']
put(276, '已實作', {
    '包內逐檔 sha256 = MANIFEST': [pf(b276['對不上數'] == 0 and b276['MANIFEST files 項數'] > 0), '包 A2(安裝包_20261019_2f8c39c)%d 項全同' % b276['MANIFEST files 項數']],
    '總 MANIFEST.sha256 = 實算': [pf(b276['MANIFEST.sha256 = 實算']), ''],
    '包內外(tree 逐檔 blob = 記錄 = 產品 git 2f8c39c)': [pf(b276['包內 tree 檔 blob ≠ 記錄'] == 0 and b276['記錄 ≠ 產品 git 2f8c39c 那一版'] == 0 and b276['tree_git_ids 項數'] == 956), '956 / 956'],
    '不以 bundle 驗證(包內無 git 歷史、安裝第 0-5 步逐份對 MANIFEST、沒有 git bundle 呼叫)': [pf(b276['git_history_in_pack'] is False and not b276['包內 .bundle/.pack/.idx/.git'] and b276['_deploy_129.py 0-5 逐份對 MANIFEST'] and b276['_deploy_129.py 含 git bundle verify 呼叫'] == 0), '']},
    '實得:b19_base.json,2026-10-25')
# ── 277~279 ──
m = api['277~279']
U = ui['277~279 畫面']
segs_ok = all(U[s]['第一格兩個下拉'] and U[s]['第一層值'] == U[s]['第一層預設'] and
              all(U[s]['切段後第二層選項數'][k] == U[s]['該段啟用筆數(grouped)'][k] for k in U[s]['切段後第二層選項數'])
              for s in ('stitching', 'assembly', 'stf'))
subs = {
    '(a) 三頁兩個下拉、預設本頁段、切段數量 = 啟用筆數;裁斷頁沒有': [pf(segs_ok and U['cutting']['mt_seg 節點'] == 0 and U['cutting']['s_machine_type 節點'] == 0), '針車 / 成型 / STF 第二層 20 / 29 / 14 = 啟用筆數;裁斷 0 節點'],
    '(a2) 針車頁切 Assembly 選一台、存、重整仍是': [pf(U['(a2)']['選']['選的是 Assembly 段的機器'] and U['(a2)']['重整後'] == {'第一層': 'Assembly', '第二層是那台': True}), ''],
    '(b) manager 新增 ⇒ 編輯頁第二層當場有': [pf(m['(b) 新增'][0] == 200 and m['(b) 新增後下拉有它'] and U['(b) 新增後編輯頁第二層有它'] is True), ''],
    '(c) 被引用改名擋下、提示逐字;未被引用改得動': [pf(m['(c) 被引用改名'][0] == 409 and m['(c) 提示逐字「名稱已被引用,不可修改」'] and m['(c) 被引用那一筆名稱沒變'] and m['(c) 未被引用改名'][0] == 200), ''],
    '(d) 停用被引用 ⇒ 新資料選不到、舊資料照顯原名、復原回原狀': [pf(uid['停用'] == 200 and uid['停用後'] == {'API 舊資料原名': True, '下拉有它': False, '畫面': {'那一道顯示原名': True, '別的道下拉有它': False}}
                                                       and uid['復原'] == 200 and uid['復原後'] == uid['停用前']), '實得 b19_ui_d.json'],
    '(e) 刪被引用擋下、提示改用停用;未被引用刪得掉': [pf(m['(e) 刪被引用'][0] == 409 and m['(e) 提示含「改用停用」'] and m['(e) 被引用那一筆還在'] == 1 and m['(e) 刪未被引用'][0] == 200 and m['(e) 刪未被引用'][3] == 0), ''],
    '(f) editor / viewer 進得去、改不動、沒有新增 / 儲存鈕': [pf(all(m['(f)'][r]['頁面'][0] == 200 and m['(f)'][r]['admin 清單'][1] is False and m['(f)'][r]['POST'] == 403 and m['(f)'][r]['PUT'] == 403 and m['(f)'][r]['DELETE'] == 403
                                                         and U['(f) 維護畫面'][r]['新增鈕'] == 0 and U['(f) 維護畫面'][r]['儲存鈕'] == 0 for r in ('editor', 'viewer'))
                                                     and U['(f) 維護畫面']['manager']['新增鈕'] == 1), '對照:manager 新增鈕 1']}
for n in (277, 278, 279):
    put(n, '已實作', subs, '實得:b19_api.json / b19_ui.json / b19_ui_d.json,2026-10-25(三條共用同一份驗收節)')
# ── 280 ──
ue = u280['① ③ editor 編輯頁']
nc = base['280 ⑤ number_consistency(5140 複本)']
put(280, '未實作', {
    '① 預設選中最新草稿': [pf(ue['預設選中草稿'] and not ue['預設選中通過版']), ''],
    '② 總表 = 通過版不是草稿': [pf(u280['② IE 總表 model 98 EOLR 60 人數頁簽 裁斷']['值'] == '—' and u280['裁斷段實際人數 通過版 / 草稿'][0] is None and u280['裁斷段實際人數 通過版 / 草稿'][1] == 9.0),
                           '通過版裁斷段實際人數是空 ⇒ 總表「—」,草稿 9 沒有上總表'],
    '③ 已核准 / 草稿 標示': [pf(all(ue['草稿選項標「草稿」']) and all(ue['通過版選項標「已核准」'])), ''],
    '④ 庫裡的型體都出自 IE規格書_Jim版.xlsx': [pf(s46['xlsx 那一顆 ART 在 5140 的 ob_articles'] is True and s46['5140 Model 筆數'] <= 1),
                                         '5140 Model %d 顆、ART %d 種;xlsx 那一顆樣本的 ART 在 5140 找不到' % (s46['5140 Model 筆數'], s46['5140 ART 種數'])],
    '⑤ number_consistency 全綠': [pf(nc['rc'] == 0 and '不符合計 0' in nc['行']), 'N1 / N5 / N6 / N7 比對 0 格(5140 沒有鎖定版)'],
    '⑥ 5140 測試型體 / 草稿 0 筆': [pf(s46['Model 名 / key 像測試的筆數(TEST|測試|DEMO|樣本|SAMPLE|NOMERGE|Cnnn-|Bnn)'] == 0 and s46['版本名像測試的筆數'] == 0), '以名稱樣式判'],
})
# ── 281~285 ──
L = ui['281~285 列表頁']
li = {
    '(a) 五個頁簽': [pf(all(L[r]['頁簽'] == ['人數', 'PPH', '標時', '效率對比', '鞋型資訊'] for r in L)), '四角色都是 人數 / PPH / 標時 / 效率對比 / 鞋型資訊'],
    '(h) 沒有鎖定版的列 全部「—」': [pf(all(L[r]['沒鎖定版列 不是—的格數'] == 0 and L[r]['沒鎖定版列 值格數'] > 0 for r in L)), '114 列 × 30 格 = 3,420 格都是「—」'],
    '(i) 未導入前 Eff / 效率對比 / 鞋型資訊 / 季度 / Labor count 全部「—」': [pf(all(L[r]['(i) 不是—的格數'] == 0 for r in L)),
        '匯入記錄 %d 筆(從沒匯入過);%d 格裡 %d 格不是「—」,全在季度欄' % (api['281~285 (l)(m) API']['log 形狀']['log'][1],
                                                             L['editor']['(i) 格數'], L['editor']['(i) 不是—的格數'])],
    '(m) editor / viewer 看不到匯入入口、直打 API 403': [pf(all(L[r]['#btn-summary-import'] == 0 and L[r]['#btn-summary-log'] == 0 for r in ('editor', 'viewer'))
                                                     and all(api['281~285 (l)(m) API'][r][k] == 403 for r in ('editor', 'viewer') for k in ('template', 'commit', 'log'))
                                                     and L['manager']['#btn-summary-import'] == 1), '對照:manager 入口 1'],
    '(b)(c)(d)(e)(f)(g)(j)(k)(l)(n)': ['沒跑(判定已定)', '(e)(f) 另記:沙盒庫 114 列沒有一列有鎖定版']}
assert all(x.startswith('season-cell') for r in L for x in L[r]['(i) 不是—的樣本(class|g)'])
for n in (281, 282, 283, 284, 285):
    put(n, '未實作', li, '五條共用同一份驗收節')
p = os.path.join(OUTD, '第19批_結果.jsonl')
if os.path.exists(p):
    os.remove(p)
with io.open(p, 'a', encoding='utf-8') as f:
    for r in R:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
from collections import Counter
print(len(R), Counter(r['判定'] for r in R))
for r in R:
    print(r['n'], r['判定'], {k: v[0] for k, v in r['子項'].items()})
