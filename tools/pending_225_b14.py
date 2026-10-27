# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 14 批(第 196~210 條 / 共 225)判定 + 量表自檢紅向。

讀:沙盒夾 b14_pure.json / b14_api.json / b14_svs.json(tools\\pending_225_b14_probe.py)+ 既有驗收腳本經 heavy.py 類 4 原樣跑的 log
    (p225_b14_<名>.log:assign / assign_pkg / pinbao / nosub / gshift / gpe / pulled / pulled_b14 / uguard)。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
寫:`第14批_結果.jsonl`(15 筆,append 前先確認本批還沒寫過)。紅向只在記憶體複本上做,不動任何檔。
用法:python tools/pending_225_b14.py [--write]
"""
import copy
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b14')
OUTD = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '031_往來', '查狀態待查')
JSONL = os.path.join(OUTD, '第14批_結果.jsonl')
LST = os.path.join(OUTD, '第14批_清單.json')
LOGS = ('assign', 'assign_pkg', 'pinbao', 'nosub', 'gshift', 'gpe', 'pulled', 'pulled_b14', 'uguard')
LIVE0 = 'f07dd7e3384179f2'
DAY = '2026-10-28'


def load():
    J = {k: json.load(io.open(os.path.join(BOX, 'b14_%s.json' % k), encoding='utf-8')) for k in ('pure', 'api', 'svs')}
    Lg, T = {}, {}
    for k in LOGS:
        d = {}
        for ln in io.open(os.path.join(BOX, 'p225_b14_%s.log' % k), encoding='utf-8', errors='replace'):
            if ln[:2] in ('✓ ', '✗ '):
                d[ln[2:].split('   ← ')[0].strip()] = ln.startswith('✓')
        Lg[k] = d
        T[k] = json.load(io.open(os.path.join(BOX, 'b14_tst_%s.json' % k), encoding='utf-8'))
    return J, Lg, T


def lk(log, prefix):
    """log 裡以 prefix 開頭的檢查:一條都沒有 ⇒ False(空比對不算過)。"""
    v = [ok for n, ok in log.items() if n.startswith(prefix)]
    return bool(v) and all(v)


def allok(Lg, T, k):
    return T[k]['rc'] == 0 and T[k]['✗'] == 0 and T[k]['✓'] > 0 and bool(Lg[k]) and all(Lg[k].values())


def S(ok, why):
    return ['過' if ok else '不合', why]


def judge(J, Lg, T):
    P, A, V = J['pure'], J['api'], J['svs']
    LA, LP, LN, LS, LE, LM, LB, LU = Lg['assign'], Lg['pinbao'], Lg['nosub'], Lg['gshift'], Lg['gpe'], Lg['pulled'], Lg['pulled_b14'], Lg['uguard']
    out = {}
    M = P['Model']
    recon = [r for r in P['對平 / 匯入報告'] if r['檔'] == '對平_Model欄匯空值_20261012.md'][0]
    a96 = A['96 個 Model 指派給 editor(manager 直呼 API)']
    ui_assign = S(lk(LA, '三'), '既有 test_assign_precondition.py 原樣跑(rc %s,✓ %d ✗ %d):真瀏覽器 manager 在列表頁右鍵,Model 為空 / 沒有 ART 的列指派入口不可用、寫明缺哪一項,點了不靜默(三 開頭各條)' % (T['assign']['rc'], T['assign']['✓'], T['assign']['✗']))
    api96 = S(a96['總數'] == M['數'] == 96 and a96['回 422 且 code=ASSIGN_PRECONDITION'] == 96 and a96['回 200'] == 0,
              '沙盒站(5140 線上複本)manager 直呼 POST /api/model/<id>/assign 把 %d 個 Model 派給 editor:回 200 %d、回 422 且 code=ASSIGN_PRECONDITION %d、missing 分布 %s' % (
                  a96['總數'], a96['回 200'], a96['回 422 且 code=ASSIGN_PRECONDITION'], a96['missing 分布']))
    # 196
    out[196] = {'①': S(M['數'] == 96 and M['model_key 空'] == 96 and M['created_by'] == ['migration'] and P['Model 本體列'] == 8530 and recon['含 8530'] > 0 and lk(LA, '五'),
                       '5140 複本 Model %d 個、model_key 空 %d、created_by %s(都是匯入的),Model 本體 %d 列 = 對平表(%s)應搬 8530;test_assign_precondition 五「Model 為空的資料能被建出來(匯入不被這條擋)」%s' % (
                           M['數'], M['model_key 空'], M['created_by'], P['Model 本體列'], recon['修改'], '過' if lk(LA, '五') else '沒過')),
                '②': S(api96[0] == '過' and lk(LA, '一-3') and lk(LA, '二'), api96[1] + ';同一批 Model 為空的資料,指派才被擋(test 一-3、二 開頭各條)')}
    # 197
    put = A['Model 管理(PUT /api/model/<id> 改 model_key)']
    after = A['補 Model 之後指派給 editor']
    out[197] = {'①': S(M['model_key 空'] == 96, '5140 複本 Model 欄全空的 Model 數 = %d(條文 96)' % M['model_key 空']),
                '②': api96,
                '③': S(put['manager'][0] == 200 and put['manager 之後 model_key'] and after['status'] == 200 and after['ok'] and after['ie_assignments 多出列'] == 1,
                       'manager PUT /api/model/%d 補 model_key → %s,之後同一個 Model 指派給 editor → %s(ie_assignments 多 %d 列)' % (after['model'], put['manager'][0], after['status'], after['ie_assignments 多出列'])),
                '④': S(all(put[r][0] == 403 for r in ('admin', 'editor', 'viewer')) and put['非 manager 之後 model_key'] == '',
                       'admin / editor / viewer 呼叫 PUT /api/model/<id> 都回 %s(「%s」),model_key 沒被改' % ([put[r][0] for r in ('admin', 'editor', 'viewer')], put['admin'][1])),
                '⑤': ui_assign,
                '⑥': S(lk(LA, '一-') and lk(LA, '二-') and lk(LA, '四'), 'test_assign_precondition 一(函式層擋)、二(API 422)、四(紅向:拿掉檢查真的派得出去)全過 ⇒ 條 1 的擋法仍在')}
    # 198
    mu, pk = P['必過清單'], P['包 A2']
    out[198] = {'①': S(11 in mu['含「指派前置條件」的列'] and 7 in mu['含「唯一值防呆」的列'] and '2026-10-12' in mu['第 11 列'] and '2026-10-12' in mu['第 7 列'],
                       '`129上線前必過清單` 第 11 列「指派前置條件」、第 7 列「唯一值防呆」都在同一張清單(清單第一行:沒有完整結論不得上 129),兩列現況都是 2026-10-12 驗過;清單沒有「批」這一欄,「同一批」以同一張上線前必過清單、同一天驗過計'),
                '②': S(pk['database.py 有 assign_block_for_header'] and pk['database.py 有 ASSIGN_PRECONDITION'] and pk['app.py _assign_json 回 422'] and all(pk['assign 函式與 HEAD 逐字相同'].values()) and allok(Lg, T, 'assign_pkg'),
                       '共享資料夾唯一沒作廢的包 %s(approval 狀態 %s):指派前置條件六個函式與 HEAD 逐字相同、_assign_json 回 422;包內自帶的 test_assign_precondition.py 在包樹複本(flask_backend 逐檔與包相同 = %s;補了量表框架 tools\\redframe.py,包內沒帶)原樣跑 rc %s,✓ %d ✗ %d' % (
                           pk['夾'], pk['approval']['狀態'], T['assign_pkg'].get('包樹 flask_backend 逐檔與包相同'), T['assign_pkg']['rc'], T['assign_pkg']['✓'], T['assign_pkg']['✗']))}
    # 199
    out[199] = {'①': S(api96[0] == '過' and ui_assign[0] == '過', '畫面:' + ui_assign[1] + ';API:' + api96[1]),
                '②': S(api96[0] == '過' and lk(LA, '二-'), '直呼 API 也擋(96 / 96 回 422;test 二 開頭各條)'),
                '③': S(a96['回 200'] == 0 and lk(LA, '二-'), '擋下時回 422,回 200 的 %d' % a96['回 200']),
                '④': S(A['擋下之後 model_key 逐格相同'] and A['擋下之後 ie_assignments 逐列相同'] and A['補 Model 之後 其餘 95 個 model_key 逐格相同'],
                       '96 次被擋的指派前後 model_key 96 格逐格相同、ie_assignments 逐列相同;manager 補了一個之後其餘 95 格仍逐格相同(沒有自動補值)'),
                '⑤': S(api96[0] == '過' and M['model_key 空'] == 96, '上線初期(5140 複本 = 匯入後的庫)96 個 Model 一個都派不出去,擋法沒被拿掉')}
    # 200
    out[200] = {'①': S(lk(LP, '4a'), 'verify_pinbao.py 原樣跑(rc %s,✓ %d ✗ %d):4a 品包填實際人數 3 後裁斷實際人數合計 +3' % (T['pinbao']['rc'], T['pinbao']['✓'], T['pinbao']['✗'])),
                '②': S(lk(LP, '4b'), 'verify_pinbao 4b 標時合計、理論人數合計不變'),
                '③': S(lk(LP, '4c') and lk(LP, '8d') and lk(LP, '2a'), 'verify_pinbao 4c 品包分區標題列實際人數小計 = 3.0、理論人數與標時小計「—」;8d 其它直工同形;2a 欄位與其它直工相同(序號 / 流程 / 實際人數)'),
                '④': S(lk(LN, 'S1') and lk(LN, 'S2') and lk(LN, 'S3') and lk(LN, 'U'),
                       'verify_no_substitution.py 原樣跑(rc %s,✓ %d ✗ %d):S1 段合計 = 已填列加總(含品包 3),不是理論頂替;S2 全未填的分區 = None(「—」)不是 0;S3 標示未填列數;U 真瀏覽器空格不放理論人數、合計旁「有 N 列未填」' % (T['nosub']['rc'], T['nosub']['✓'], T['nosub']['✗']))}
    # 201
    pb_code = P['程式裡的品包(非註解行)']
    ie_pb = [x for x in pb_code if x[0].endswith('ie_excel_source.py')]
    bz_pb = [x for x in pb_code if 'BIANZHI' in x[2] or 'TRACKED_UNITS' in x[2] or "_unit('品包')" in x[2] or "('品包', '副總室')" in x[2] or '品包1組' in x[2]]
    other = [x for x in pb_code if x not in ie_pb and x not in bz_pb]
    out[201] = {'①': S(lk(LP, '7'), 'verify_pinbao 7:編製表取數口徑(get_model_mp_derived)裁斷段實際人數變動量 = 品包實際人數加總(+3),Model 總 MP 同步 +3'),
                '②': S(not any(P['取數函式內含「品包」'].values()) and len(ie_pb) == 2 and all('EXTRA_ZONE' in x[2] for x in ie_pb) and all(not re.search(r'mp|MP|actual|人數', x[2]) for x in other),
                       '裁斷段人力取數函式 get_model_mp_derived / get_model_mp_for_art / zone_rollup 內「品包」0 次;IE 的品包只出現在 ie_excel_source.py 兩行(EXTRA_ZONES 分區定義、EXTRA_ZONE_SOURCE 來源註記);'
                       '另有 %d 行是編製表自己的「品包」單位列(BIANZHI_UNITS / TRACKED_UNITS / 直間比「-」,編制表 v3 b §① D15 / G15),不是 IE 裁斷的品包分區;其餘 %d 行:%s' % (len(bz_pb), len(other), [x[:2] for x in other])),
                '③': S(lk(LP, '7') and lk(LP, '4b'), 'verify_pinbao 7:填值前後裁斷段實際人數變動 = +3 = 品包實際人數加總,理論人數合計不變(4b),沒有別的變動來源')}
    # 202
    o = V['原樣']
    lists = P['清單裡的品包']
    live_lists = {k: v for k, v in lists.items() if '作廢' not in k}
    xlsx_pb = [l for v in live_lists.values() for l in v if 'xlsx' in l and '沒有品包' in l]
    out[202] = {'①': S(lk(LP, '6b'), 'verify_pinbao 6b:品包只在裁斷頁籤(針車 / 成型 / STF 沒有)'),
                '②': S(lk(LP, '2a') and lk(LP, '2b'), 'verify_pinbao 2a 後端欄位、2b 畫面欄名:序號 / 流程 / 實際人數三欄,沒有標時 / 理論人數 / 計算欄'),
                '③': S(lk(LP, '7') and lk(LN, 'S1'), 'verify_pinbao 7 Model 總 MP 同步 +3;verify_no_substitution S1 段合計含品包 3'),
                '④': S(lk(LP, '1a') and lk(LP, '1b'), 'verify_pinbao 1a 後端分區順序、1b 畫面 DOM:品包在其它直工之後、為最後一區'),
                '⑤': S(not xlsx_pb, '現行清單(00_未完事項、規格索引、待中樞裁、Jim 待裁總表 v4;作廢版不算)含「品包」且含「規格缺 / 待補 / 缺」的行 %d 行,其中說「xlsx 沒有品包」的 %d 行(v4 X9「⑩品包」是編制表 xlsx 的⑩品包分頁驗收缺,不是 IE 裁斷品包分區)' % (
                    sum(len(v) for v in live_lists.values()), len(xlsx_pb))),
                '⑥': S(o['rc'] == 0 and all('不計入' in l for l in o['含「系統多」且含「品包」的行']) and o['含「修正單」且含「品包」的行數'] >= 1 and '②系統多 0' in o['stdout 尾'],
                       'spec_vs_system.py 原樣跑(沙盒庫,rc %s,%s 秒):%s;含「系統多」且含「品包」的行 %d 行,都是說明「不計入②系統多」的那一句(%s);含「修正單」且含「品包」的行 %d' % (
                           o['rc'], o['秒'], [l for l in o['stdout 尾'].splitlines() if '差異' in l][-1:], len(o['含「系統多」且含「品包」的行']),
                           [l[:60] for l in o['含「系統多」且含「品包」的行']], o['含「修正單」且含「品包」的行數'])),
                '⑦': S(lk(LP, '5b') and not P['atlas_i18n.js 含「品包」的行'], 'verify_pinbao 5b 越文時分區名仍是「品包」;atlas_i18n.js 含「品包」的行 %d(沒有翻譯對照)' % len(P['atlas_i18n.js 含「品包」的行'])),
                '⑧': S(P['xlsx']['DC 規格夾']['sha'] == P['xlsx']['1008 副本']['sha'] and lk(LP, 'xlsx 未被修改'),
                       '`IE規格書_Jim版.xlsx` sha256 %s…(修改時間 %s)= 2026-10-09 的副本 `IE_spec_Jim.xlsx`(%s)逐位元相同;verify_pinbao 跑前跑後 sha256 相同' % (
                           P['xlsx']['DC 規格夾']['sha'][:16], P['xlsx']['DC 規格夾']['mtime'], P['xlsx']['1008 副本']['mtime']))}
    # 203 / 204 時序
    g1 = P['防呆驗過紀錄']['c33c3b8'][:19]
    g2 = P['防呆驗過紀錄']['29dd81b'][:19]
    imps = P['匯入結果檔']
    clr = {i['檔']: i for i in imps if '清空重匯' in i['檔']}
    c1, c2 = clr['匯入結果_清空重匯_正式_1012.json'], clr['匯入結果_清空重匯_Model空_1012.json']
    pre_apply = [i for i in imps if i['apply'] and i['開始(寫完 − elapsed_s)'] < g1]
    pre_dry = [i for i in imps if not i['apply'] and i['開始(寫完 − elapsed_s)'] < g1 and i['開始(寫完 − elapsed_s)'] >= '2026-10-12']
    out[203] = {'①': S(g1 < c1['開始(寫完 − elapsed_s)'] and g2 < c2['開始(寫完 − elapsed_s)'],
                       '防呆驗過紀錄(提交 c33c3b8 %s「test_unique_guard 34/34」)早於第一次清空重匯開始 %s;改新 key 後的驗過紀錄(29dd81b %s「41/41」)早於第二次清空重匯開始 %s' % (
                           g1, c1['開始(寫完 − elapsed_s)'], g2, c2['開始(寫完 − elapsed_s)'])),
                '②': S(all(i['開始(寫完 − elapsed_s)'] > g1 for i in clr.values()) and len(clr) == 2,
                       '清空重匯的記錄 %d 份(%s),全部在 %s 之後;清空重匯工具 clear_for_reimport.py 首次提交 %s' % (len(clr), [i['檔'] for i in clr.values()], g1, P['清空重匯工具 clear_for_reimport 首次提交']))}
    gf = P['防呆判準 c33c3b8 vs HEAD']
    nr = [r for r in P['對平 / 匯入報告'] if r['修改'] >= '2026-10-12 14:01']
    out[204] = {'①': S(gf['_unique_find']['逐字相同'] and gf['_model_key_dup_error']['逐字相同'] and gf['migrate M059 段']['逐字相同'] and gf['UNIQUE_DUP_CODES'][0] == gf['UNIQUE_DUP_CODES'][1]
                       and all('顯示' in l or '—' in l for l in gf['_unique_dup_error']['HEAD 比 c33c3b8 多的行']) and allok(Lg, T, 'uguard'),
                       '防呆判準 c33c3b8(10-12 14:26 驗過)→ HEAD:_unique_find、_model_key_dup_error、M059 觸發器段、UNIQUE_DUP_CODES 逐字相同;_unique_dup_error 只改一行訊息(Model 欄空時顯示「—」,不改判準);test_unique_guard.py 原樣跑 rc %s,✓ %d ✗ %d' % (
                           T['uguard']['rc'], T['uguard']['✓'], T['uguard']['✗'])),
                '②': ['跑不了', '判準指向的「匯入記錄」沒有寫明母體:apply=True 寫進 5140 站庫的 10-12 兩次清空重匯都在防呆驗過紀錄之後(同 203);但 ① 2026-10-09 有 %d 份 apply=True 的匯入記錄(%s),那時防呆與本修正單都還沒有(10-12 14:33 已被清空重匯清掉);'
                       '② 2026-10-12 有 %d 份演練(apply=False、寫臨時庫,開始 %s)早於 14:26:23 那筆驗過紀錄,而驗過紀錄只有提交時間(測試實際跑的時刻是它之前某一刻,查不到)。這兩類算不算「匯入記錄」條文沒寫' % (
                           len(pre_apply), [i['檔'] for i in pre_apply], len(pre_dry), [i['開始(寫完 − elapsed_s)'] for i in pre_dry])],
                '③': S(allok(Lg, T, 'nosub'), 'verify_no_substitution.py 原樣跑 rc %s,✓ %d ✗ %d:未填實際人數不計入、不用理論 / 舊值 / 0 頂替(S / L / D / A / E / M 六條取數路),畫面合計旁「有 N 列未填」、全沒填顯示「—」(U)' % (T['nosub']['rc'], T['nosub']['✓'], T['nosub']['✗'])),
                '④': S(nr and all(r['含 8707'] == 0 and r['含 8166'] == 0 for r in nr) and all(any('8530' in l for l in r['應搬總列數那一行']) for r in nr),
                       '14:01 之後的對平 / 匯入報告 %d 份(%s)應搬總列數都是 8530、含 8707 / 8166 都是 0' % (len(nr), [r['檔'] for r in nr]))}
    # 205 / 206
    s_ = V['拿掉第五節兩處']
    five = o['第五節各筆五項']
    out[205] = {'①': S(bool(o['第五節標題行']) and 'xlsx 過期文字——以修正單為準' in o['第五節標題行'][0], 'spec_vs_system.py 輸出有「%s」' % (o['第五節標題行'][:1])),
                '②': S(len(five) == 2 and all(f['xlsx 原樣'] and f['過期文字'] and f['以修正單為準'] and f['系統現況(現場量)'] and f['判定'] for f in five),
                       '第五節 %d 處(%s),各印 xlsx 原樣 / 過期文字 / 以修正單為準 / 系統現況(現場量)/ 判定五項:%s' % (len(five), [f['id'] for f in five], [[f['xlsx 原樣'], f['過期文字'], f['以修正單為準'], f['系統現況(現場量)'], f['判定']] for f in five])),
                '③': S(o['tot'] == s_['tot'] and not o['差異行含 水蜘蛛 / 刪版'] and s_['stale 筆數'] == 0 and o['stale 筆數'] == 2,
                       '同一份沙盒庫跑兩趟:原樣 tot %s;拿掉第五節兩處(stale 0 筆)tot %s ⇒ 差異數逐類相同;①~⑤ 差異行含「水蜘蛛 / 刪版」%d 行' % (o['tot'], s_['tot'], len(o['差異行含 水蜘蛛 / 刪版']))),
                '④': S(o['rc'] == s_['rc'], 'exit code 原樣 %s、拿掉兩處 %s' % (o['rc'], s_['rc']))}
    dl = A['刪版(假 id)']
    sysl = {f['id']: ' '.join(f['系統現況那一行']) for f in five}
    out[206] = {'①': out[202]['⑧'],
                '②': S('與修正單一致' in sysl.get('6-1', '') and '只放 data_entry' in sysl.get('6-2', '') and all(dl[r][0] == 403 and '需要編輯員權限' in dl[r][1] for r in ('admin', 'manager', 'viewer'))
                       and '需要編輯員權限' not in dl['editor'][1] and lk(LP, '4b'),
                       '第五節系統現況(現場量):6-1「%s」;6-2「%s」;沙盒站直打刪版 API:admin / manager / viewer 回 403「需要編輯員權限(刪版)」,editor 過了角色閘(回的是「%s」);verify_pinbao 4b 水蜘蛛不進理論 / 標時合計' % (
                           sysl.get('6-1', '')[-60:], sysl.get('6-2', '')[-60:], dl['editor'][1][:30])),
                '③': out[205]['③']}
    # 207
    ins, insn, de, den, fa = P['群 真個案 插道'], P['群 真個案 插道(拿掉同步)'], P['群 真個案 刪道(群之前)'], P['群 真個案 刪道(拿掉同步)'], P['群 交易中途失敗']
    nm = lambda r, k: r[k][1]
    ph = ['Phối phom 配楦', 'Nhồi phom/gõ đều 套楦/锤平']
    cg = P['程式 群位移']
    out[207] = {'①': S(nm(ins, '前 120 群 1600') == ph and nm(ins, '後 120 群 1600') == ph and nm(ins, '後 60 群 2667') == ph and ins['插道'].get('ok') and ins['後 120 群 1600'][0] == [6, 7]
                       and nm(de, '後 120 群 1600') == ph and nm(de, '後 60 群 2667') == ph and de['刪道'].get('ok'),
                       '5140 複本真個案(Model 7 成型主流,120 群 [5,6] = Phối phom、Nhồi phom;60 同成員):第 2 道後插一道 → 群 %s,成員 120 %s / 60 %s;刪第 1 道 → 群 %s,成員不變' % (
                           ins['後 120 群 1600'][0], nm(ins, '後 120 群 1600'), nm(ins, '後 60 群 2667'), de['後 120 群 1600'][0])),
                '②': S(fa.get('前後快照逐格相同') and fa.get('交易內群 seqs 跟前快照不同(證明失敗點在群位移之後)') and fa['插道'].get('ok') is False,
                       '注入:道序號與群 seqs 都已在交易內位移(交易內群 seqs 已改、位移 %s 列)之後拋例外 → 插道回 ok=False,重開庫群 seqs 與道序號逐格 = 插道前' % fa['交易內'].get('交易內位移列數')),
                '③': S(cg['_shift_group_seqs 呼叫處所在函式'] == ['_shift_model_ie_seq'] and not cg['_shift_group_seqs 內有 commit('] and set(cg['UPDATE model_ie_process_group SET seqs 所在函式']) <= {'_shift_group_seqs', 'reorder_model_ie_rows'}
                       and not cg['函式名含 repair / fix / recompute / rebuild 且碰群'] and not cg['app.py 有 UPDATE model_ie_process_group'],
                       '群位移只在 _shift_model_ie_seq 裡同步呼叫(不 commit,呼叫端交易);改群 seqs 的只有 %s;沒有 repair / fix / recompute 類函式碰群;app.py 沒有直接改群;另有 %s 含改群語句(遷移 M061 與紅向線量表,不是執行期補償)' % (
                           cg['UPDATE model_ie_process_group SET seqs 所在函式'], cg['tools / flask_backend 其它 .py 有 UPDATE model_ie_process_group'])),
                '④': S(nm(insn, '後 120 群 1600') == ['May đế giữa 拉邦', 'Phối phom 配楦'] and nm(den, '後 120 群 1600') != ph and lk(LS, '五-c') and lk(LS, '紅向框架判有效'),
                       '拿掉同步(_shift_group_seqs 變空操作)同一真個案:插道後成員變成 %s(正是條文寫的滑法)、刪道後變成 %s ⇒ 翻紅;test_group_shift.py 原樣跑 rc %s,✓ %d ✗ %d(五-c / 五-d 實測案例、紅向框架判有效)' % (
                           nm(insn, '後 120 群 1600'), nm(den, '後 120 群 1600'), T['gshift']['rc'], T['gshift']['✓'], T['gshift']['✗'])),
                '⑤': S(cg['delete_model_ie_row 用 _dissolve_group'] and lk(LS, '三') and lk(LS, '六-1'),
                       '驗收欄末句「驗有沒有自補規則」:刪群內的道 = 解除該群、各道恢復原值(delete_model_ie_row 呼叫 _dissolve_group;test_group_shift 三、六-1 過),依據 v3〈刪道不跳框刪版本要確認_C616範圍釐清_v2 §條3〉(Jim 2026-10-13 11:45),不是自補')}
    # 208
    out[208] = {'①': S(lk(LM, '一') and lk(LM, '二') and lk(LM, '三') and lk(LM, '四-2'), 'test_pulled_marker.py 原樣跑 rc %s,✓ %d ✗ %d:不相鄰群 [1,3,5] 的第 3、5 道標「↑ 併入 G1」、title 說明原序號;切 60 依 60 的群' % (T['pulled']['rc'], T['pulled']['✓'], T['pulled']['✗'])),
                '②': S(lk(LB, 'B14-①'), '同一支腳本只多加量測(判準行不動):拿掉合併格全部 rowspan 後,每一道的標示與拿掉前逐道相同(B14-①)'),
                '③': S(lk(LB, 'B14-②'), '「顯示順序與序號不一致」= 排在比自己小的序號之前的道:每一道都有標示(B14-②)。另量「位置 ≠ 序號」的道(B14-③)%s,見交中樞' % ('也都有標示' if lk(LB, 'B14-③') else '不是每一道都有標示(被擠下去的道沒標)'))}
    # 209
    ch = P['變更紀錄先後']
    out[209] = {'①': S('擋使用者大量作業、不擋安裝' in mu['第 20 列'], '`129上線前必過清單` 第 20 列「合併群組位移缺陷(規格書修正單_20261013;標「擋使用者大量作業、不擋安裝」)」'),
                '②': S(ch['C-1449'][:19] < ch['C-1455'][:19] and ch['C-1449'][:19] < ch['C-1456'][:19] and all(P['CHANGE_LOG 標題'].values()),
                       '變更紀錄先後:C-1449 條 1 %s < C-1455 條 2 %s、C-1456 條 3 %s(git 提交時間;08_CHANGE_LOG 三筆都在)' % (ch['C-1449'][:19], ch['C-1455'][:19], ch['C-1456'][:19]))}
    # 210
    ts = P['表結構']
    out[210] = {'①': S(out[207]['②'][0] == '過' and out[207]['③'][0] == '過', '同 207 ② ③'),
                '②': S(ts['含 seq 的欄'] == ['seq'] and ts['model_ie_process eolr 值'] == [[0, 8530]] and ts['同 (model, stage, segment, zone, seq) 多於一列'] == 0
                       and ts['工序表名含 model_ie_process 的表'] == ['model_ie_process', 'model_ie_process_group'] and lk(LE, '三'),
                       '5140 複本:model_ie_process 含 seq 的欄只有 seq、eolr 全是 0(8530 列)、同一道多於一列 0;工序表只有 model_ie_process(另一張是群);test_group_per_eolr.py 原樣跑 rc %s,✓ %d ✗ %d(三:切 60↔120 工序本體 seq 只存一份)' % (T['gpe']['rc'], T['gpe']['✓'], T['gpe']['✗'])),
                '③': out[207]['⑤'],
                '④': S(out[208]['①'][0] == '過' and out[208]['③'][0] == '過', '同 208 ① ③'),
                '⑤': S('條 1' in mu['第 20 列'] and '擋使用者大量作業' in mu['第 20 列'], '必過清單第 20 列寫明條 1(位移同步,C-1449)並標「擋使用者大量作業、不擋安裝」')}
    return out


ORDER = {196: '①②', 197: '①②③④⑤⑥', 198: '①②', 199: '①②③④⑤', 200: '①②③④', 201: '①②③', 202: '①②③④⑤⑥⑦⑧', 203: '①②', 204: '①②③④',
         205: '①②③④', 206: '①②③', 207: '①②③④⑤', 208: '①②③', 209: '①②', 210: '①②③④⑤'}


def verdict(subs):
    vals = [v[0] for v in subs.values()]
    if '不合' in vals:
        return '未實作'
    if '跑不了' in vals:
        return '規格缺'
    return '已實作'


def check_env(J, T):
    for k in ('pure', 'api', 'svs'):
        assert J[k]['5140 開場']['sha16'] == LIVE0 and J[k]['5140 收尾']['sha16'] == LIVE0, k
    assert J['pure']['產品碼 dcecdf8..HEAD 扣 tools 變動檔'] == []


def redteam(J, Lg, T):
    """量表自檢紅向:記憶體複本上把某一個量到的值改壞,該子項必須翻轉。"""
    base = judge(J, Lg, T)
    cases = []

    def case(name, n, sub, mut, want):
        J2, L2, T2 = copy.deepcopy(J), copy.deepcopy(Lg), copy.deepcopy(T)
        mut(J2, L2, T2)
        got = judge(J2, L2, T2)[n][sub][0]
        cases.append((name, n, sub, base[n][sub][0], got, got == want and base[n][sub][0] != want))

    def setk(d, path, v):
        for p in path[:-1]:
            d = d[p]
        d[path[-1]] = v

    case('R1 有一個 Model 指派回 200', 197, '②', lambda J, L, T: setk(J['api'], ['96 個 Model 指派給 editor(manager 直呼 API)', '回 200'], 1), '不合')
    case('R2 admin 改得了 model_key', 197, '④', lambda J, L, T: setk(J['api'], ['Model 管理(PUT /api/model/<id> 改 model_key)', 'admin'], [200, '']), '不合')
    case('R3 補 Model 後仍派不出去', 197, '③', lambda J, L, T: setk(J['api'], ['補 Model 之後指派給 editor', 'status'], 422), '不合')
    case('R4 被擋之後 model_key 被改', 199, '④', lambda J, L, T: setk(J['api'], ['擋下之後 model_key 逐格相同'], False), '不合')
    case('R5 包內 assign 函式與 HEAD 不同', 198, '②', lambda J, L, T: setk(J['pure'], ['包 A2', 'assign 函式與 HEAD 逐字相同', 'set_ie_assignment'], False), '不合')
    case('R6 必過清單沒有唯一值防呆', 198, '①', lambda J, L, T: setk(J['pure'], ['必過清單', '含「唯一值防呆」的列'], []), '不合')
    case('R7 清空重匯早於防呆驗過', 203, '①', lambda J, L, T: [x.update({'開始(寫完 − elapsed_s)': '2026-10-12 14:00:00'}) for x in J['pure']['匯入結果檔'] if x['檔'] == '匯入結果_清空重匯_正式_1012.json'], '不合')
    case('R8 防呆函式被改', 204, '①', lambda J, L, T: setk(J['pure'], ['防呆判準 c33c3b8 vs HEAD', '_unique_find', '逐字相同'], False), '不合')
    case('R9 14:01 之後的報告用 8707', 204, '④', lambda J, L, T: [x.update({'含 8707': 1}) for x in J['pure']['對平 / 匯入報告'] if x['檔'] == '對平_Model欄匯空值_20261012.md'], '不合')
    case('R10 第五節拿掉後 exit code 變了', 205, '④', lambda J, L, T: setk(J['svs'], ['拿掉第五節兩處', 'rc'], 1), '不合')
    case('R11 第五節拿掉後差異數變了', 205, '③', lambda J, L, T: setk(J['svs'], ['拿掉第五節兩處', 'tot'], {'①系統缺': 1}), '不合')
    case('R12 第五節少一項判定', 205, '②', lambda J, L, T: J['svs']['原樣']['第五節各筆五項'][0].update({'判定': False}), '不合')
    case('R13 manager 刪得了版', 206, '②', lambda J, L, T: setk(J['api'], ['刪版(假 id)', 'manager'], [200, '']), '不合')
    case('R14 xlsx 兩份不同', 202, '⑧', lambda J, L, T: setk(J['pure'], ['xlsx', '1008 副本', 'sha'], '0' * 64), '不合')
    case('R15 插道後成員滑掉', 207, '①', lambda J, L, T: setk(J['pure'], ['群 真個案 插道', '後 120 群 1600'], [[5, 6], ['May đế giữa 拉邦', 'Phối phom 配楦']]), '不合')
    case('R16 交易失敗後群已改', 207, '②', lambda J, L, T: setk(J['pure'], ['群 交易中途失敗', '前後快照逐格相同'], False), '不合')
    case('R17 拿掉同步也不滑(紅向沒紅)', 207, '④', lambda J, L, T: setk(J['pure'], ['群 真個案 插道(拿掉同步)', '後 120 群 1600'], [[5, 6], ['Phối phom 配楦', 'Nhồi phom/gõ đều 套楦/锤平']]), '不合')
    case('R18 有補償函式', 207, '③', lambda J, L, T: setk(J['pure'], ['程式 群位移', '函式名含 repair / fix / recompute / rebuild 且碰群'], ['repair_groups']), '不合')
    case('R19 工序表多一個 per-EOLR seq 欄', 210, '②', lambda J, L, T: setk(J['pure'], ['表結構', '含 seq 的欄'], ['seq', 'seq_60']), '不合')
    case('R20 拿掉 rowspan 後標示不見', 208, '②', lambda J, L, T: [L['pulled_b14'].update({k: False}) for k in list(L['pulled_b14']) if k.startswith('B14-①')], '不合')
    case('R21 log 空(空比對)', 200, '①', lambda J, L, T: L.update({'pinbao': {}}), '不合')
    case('R22 必過清單第 20 列沒標擋大量作業', 209, '①', lambda J, L, T: setk(J['pure'], ['必過清單', '第 20 列'], '| 20 | 合併群組 |'), '不合')
    case('R23 條 2 先於條 1', 209, '②', lambda J, L, T: setk(J['pure'], ['變更紀錄先後', 'C-1455'], '2026-10-13 08:00:00 +0700|x'), '不合')
    case('R24 清單裡有「xlsx 沒有品包」當規格缺', 202, '⑤', lambda J, L, T: J['pure']['清單裡的品包'].update({'00_未完事項.md': ['| 規格缺 | xlsx 沒有品包 |']}), '不合')
    case('R25 取數函式另設品包規則', 201, '②', lambda J, L, T: setk(J['pure'], ['取數函式內含「品包」', 'get_model_mp_derived'], True), '不合')
    case('R26 品包被報成系統多一區', 202, '⑥', lambda J, L, T: J['svs']['原樣']['含「系統多」且含「品包」的行'].append('| 裁斷 | 品包 | ②系統多 1 |'), '不合')
    case('R27 第五節被算進差異(exit 1)', 205, '④', lambda J, L, T: setk(J['svs']['原樣'], ['rc'], 1), '不合')
    return cases


def main():
    J, Lg, T = load()
    check_env(J, T)
    out = judge(J, Lg, T)
    lst = json.load(io.open(LST, encoding='utf-8'))
    rows = []
    for it in lst['items']:
        n = it['n']
        subs = out[n]
        assert ''.join(subs) == ORDER[n], (n, list(subs))
        v = verdict(subs)
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '日期': DAY, '子項': subs,
                     '驗收欄': '執行端自立 · 待中樞追認', '結果檔': '5_產出\\031_往來\\查狀態待查\\第14批_結果_20261028.md'})
        print('%d %s %s' % (n, v, ' '.join('%s%s' % (k, s[0]) for k, s in subs.items())))
    cnt = {}
    for r in rows:
        cnt[r['判定']] = cnt.get(r['判定'], 0) + 1
    print('計:', cnt)
    rc = redteam(J, Lg, T)
    ok = sum(1 for c in rc if c[5])
    for c in rc:
        print('  %s %s:%d %s 基線 %s → %s' % ('有效' if c[5] else '無效', c[0], c[1], c[2], c[3], c[4]))
    print('量表自檢紅向 %d / %d 有效' % (ok, len(rc)))
    if '--write' in sys.argv:
        assert ok == len(rc), '紅向有無效的,不寫'
        assert not os.path.exists(JSONL), '本批已寫過'
        with io.open(JSONL, 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        print('寫 %s(%d 筆)' % (JSONL, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
