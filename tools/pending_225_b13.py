# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 13 批(第 181~195 條 / 共 225)判定 + 量表自檢紅向。

讀:沙盒夾 b13_pure.json(tools\\pending_225_b13_probe.py)+ 三支既有驗收腳本經 heavy.py 類 4 原樣跑的 log
    (test_unique_guard.py / test_assign_precondition.py / tools\\verify_list_rows.py)。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
寫:`第13批_結果.jsonl`(15 筆,append 前先確認本批還沒寫過)。紅向只在記憶體複本上做,不動任何檔。
用法:python tools/pending_225_b13.py [--write]
"""
import copy
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b13')
OUTD = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '031_往來', '查狀態待查')
JSONL = os.path.join(OUTD, '第13批_結果.jsonl')
LST = os.path.join(OUTD, '第13批_清單.json')
LOGS = {'uguard': 'p225_b13_uguard.log', 'assign': 'p225_b13_assign.log', 'list': 'p225_b13_list.log'}
V2 = '2026-10-12 14:01'


def load():
    P = json.load(io.open(os.path.join(BOX, 'b13_pure.json'), encoding='utf-8'))
    Lg = {}
    for k, f in LOGS.items():
        d = {}
        for ln in io.open(os.path.join(BOX, f), encoding='utf-8', errors='replace'):
            if ln[:2] in ('✓ ', '✗ '):
                d[ln[2:].split('   ← ')[0].strip()] = ln.startswith('✓')
        Lg[k] = d
    return P, Lg


def lk(log, prefix):
    """log 裡以 prefix 開頭的檢查:一條都沒有 ⇒ False(空比對不算過)。"""
    v = [ok for n, ok in log.items() if n.startswith(prefix)]
    return bool(v) and all(v)


def S(ok, why):
    return ['過' if ok else '不合', why]


def judge(P, Lg):
    D, R = P['5140 複本'], P['raw 重算']
    U, A, LI = Lg['uguard'], Lg['assign'], Lg['list']
    T = P['對平表']['表']
    G = D['同 EOLR 重複 6 組']
    out = {}
    sel = P['匯入程式挑選規則']
    sel_ok = sel['max('] == 0 and sel['key 用 len('] == 0 and bool(sel['本尊排序鍵']) and "imp[h]['eolr'] == 120 else 1, h)" in sel['本尊排序鍵'][0] and bool(sel['唯一值先到鍵'])
    sel_s = S(sel_ok, '匯入程式非註解行 max( %d、key 用 len( %d;本尊排序鍵 %s;唯一值逐筆照 header id 升冪' % (sel['max('], sel['key 用 len('], sel['本尊排序鍵']))
    raw_s = ['跑不了', '沒有匯入前的指紋可比(撈取記錄有指紋 = %s);只量得到 raw %d 檔最新修改 %s,匯入程式對 RAW 寫入式開檔 = %s' % (
        P['原始資料']['撈取記錄有指紋'], P['原始資料']['raw 檔數'], P['原始資料']['raw 最新修改'], P['原始資料']['匯入程式對 RAW 寫入式開檔'])]
    c130 = D['條 4 那 130 列在庫']
    s130 = S(c130 == 0, '條 4 列的「沒進本體那套」(%s)在庫 Model 本體 %d 列:%s' % (
        '/'.join('%s %s' % (g['鞋型'], g['條 4 列的「沒進本體那套」列數']) for g in G), c130,
        ';'.join('%s 那套 = header %s%s' % (g['鞋型'], g['對得上那個列數的 header'], '(現在是本尊、在庫)' if g['那一套在庫 Model 本體(列)'] else '') for g in G)))
    # 181
    a = D['181']
    out[181] = {'①': S(all(x['header 在庫'] == 0 for x in a) and all(x['同名 Model 在庫'] == 0 for x in a if not x['同名有別的可匯 header']),
                       'ART 全在一對多名單的 header %s:header 在庫 %d;沒有別的可匯 header 的鞋型在庫 Model %d' % (
                           [x['header'] for x in a], sum(x['header 在庫'] for x in a), sum(x['同名 Model 在庫'] for x in a if not x['同名有別的可匯 header']))),
                '②': S(len(a) == 5 and sum(x['來源列'] for x in a) == 100 and not any(x['header 在庫'] for x in a),
                       '%d 個 header、來源 %d 列、在庫 header %d' % (len(a), sum(x['來源列'] for x in a), sum(x['header 在庫'] for x in a))),
                '③': S(sum(v['刪完無 ART,唯一值不成立'] for v in P['排除理由'].values()) > 0 and P['排除理由']['對平_Model欄匯空值_20261012.md']['ART 一對多(當排除理由)'] == 0,
                       '「刪完無 ART,唯一值不成立」出現次數:%s;以「ART 一對多」當排除理由:%s' % (
                           {k: v['刪完無 ART,唯一值不成立'] for k, v in P['排除理由'].items()}, {k: v['ART 一對多(當排除理由)'] for k, v in P['排除理由'].items()}))}

    def table_vs(need):
        ex = [r for r in T if not re.search(r'應搬總列數|本尊 header 列數合計|\*\*差額\*\*', r[0])]   # 排除列 = 扣掉合計 / 本尊合計 / 差額三列
        hit, miss = [], []
        for n, key in need:
            rr = [r for r in ex if r[1] == n]
            (hit if rr and any(key in r[2] for r in rr) else miss).append((n, key, [r[2] for r in rr]))
        extra = [(r[1], r[0]) for r in ex if r[1] not in [n for n, _ in need]]
        return hit, miss, extra
    # 182
    need3 = [(9538, 'ie_list.json'), (242, 'Jim 2026-10-09'), (100, 'ART重複'), (359, '60_120取版與標時處置'), (130, '未裁')]
    hit, miss, extra = table_vs(need3)
    calc3 = 9538 - 242 - 100 - 359 - 130
    out[182] = {'逐列': S(not miss, '條 3 表 5 列對上 %d;對不上 %s' % (len(hit), [(m[0], '要含「%s」' % m[1], m[2]) for m in miss])),
                '沒有其他排除列': S(not extra, '對平表多出的排除列 %s' % extra),
                '差額 0': S(calc3 == D['model_ie_process 總列數'], '9538 − 242 − 100 − 359 − 130 = %d;庫 Model 本體 %d;差 %d' % (calc3, D['model_ie_process 總列數'], calc3 - D['model_ie_process 總列數']))}
    # 183
    out[183] = {'①': s130, '②': sel_s, '裁後': ['跑不了', '驗收欄自寫「裁了之後該留哪一套 / 兩套都匯:要 Jim 裁…裁前推不出驗收判準」']}
    # 184
    mx = D['184 混合 header']
    out[184] = {'①': S(bool(mx) and all(x['header 在庫'] for x in mx), '混合 header %s 在庫 %d / %d' % ([x['header'] for x in mx], sum(1 for x in mx if x['header 在庫']), len(mx))),
                '②': S(D['一對多 ART 在 ob_articles'] == 0, '一對多 ART(10 個)在 ob_articles %d' % D['一對多 ART 在 ob_articles']),
                '③': S(not D['有工序卻 0 個 ART 的 Model'], '有工序卻 0 個 ART 的 Model %s' % D['有工序卻 0 個 ART 的 Model']),
                '④': sel_s, '⑤': s130, '⑥': raw_s}
    # 185
    out[185] = {'①': S(D['migration Model 欄空'] == D['model created_by=migration'] == D['model 列數'] and D['model 列數'] > 0,
                       '舊系統來的 Model %d、Model 欄空 %d(全庫 %d)' % (D['model created_by=migration'], D['migration Model 欄空'], D['model 列數'])),
                '②': S(D['Model 欄 = 任一鞋名'] == 0 and D['Model 欄非空(全庫)'] == 0, 'Model 欄非空 %d、等於鞋名 %d' % (D['Model 欄非空(全庫)'], D['Model 欄 = 任一鞋名'])),
                '③': S(D['來源鞋名在 display_name'][0] == D['來源鞋名在 display_name'][1] > 0, '來源可匯鞋名在鞋名那一層 %d / %d' % tuple(D['來源鞋名在 display_name']))}
    # 186
    nk = D['186 新 key']
    grp_ok = all(any(h['本尊(id 升冪)'] for h in g['headers']) and min(h['header'] for h in g['headers']) == [h['header'] for h in g['headers'] if h['本尊(id 升冪)']][0]
                 and g['庫 Model 本體列'] == [h['列數'] for h in g['headers'] if h['本尊(id 升冪)']][0] for g in G) and len(G) == 6
    re_s = S(P['對平表']['重算後應搬'] == [str(R['9538 − 242 − 100 − 359 − 307'])] and P['對平表']['新 key 段有'],
             '對平表新 key 段「重算後應搬總列數」= %s;本輪 raw 重算 = %d' % (P['對平表']['重算後應搬'], R['9538 − 242 − 100 − 359 − 307']))
    diff0 = S(R['9538 − 242 − 100 − 359 − 307'] == D['model_ie_process 總列數'] == R['本尊列數合計'] and any('**0**' in x for x in P['對平表']['差額列']),
              'raw 重算應搬 %d、本尊合計 %d、庫 Model 本體 %d;對平表差額列 %s' % (R['9538 − 242 − 100 − 359 − 307'], R['本尊列數合計'], D['model_ie_process 總列數'], P['對平表']['差額列']))
    out[186] = {'①': S(nk['被不同鞋名共用的組合'] == 0 and nk['不同 (ART, EOLR) 組合'] > 0, '新 key 下 (ART, EOLR) 組合 %d,被不同鞋名共用 %d ⇒ 重複組與舊 key 相同' % (nk['不同 (ART, EOLR) 組合'], nk['被不同鞋名共用的組合'])),
                '②': re_s,
                '③': S(grp_ok, '6 組同 EOLR 重複:本尊 = id 最小的 header,庫 Model 本體列 = 本尊來源列(%s)' % ['%s %d' % (g['鞋型'], g['庫 Model 本體列']) for g in G]),
                '④': diff0,
                '⑤': S(lk(U, '一-12') and lk(U, '一-15') and lk(U, '一-16') and len(U) >= 40 and all(U.values()), 'test_unique_guard.py 原樣跑 %d 條、過 %d;新 key 那三條(一-12 / 一-15 / 一-16)過' % (len(U), sum(U.values())))}
    # 187
    out[187] = {'①': S(lk(LI, '3 一列') and lk(LI, '4 ART'), 'verify_list_rows:一列 = 鞋名 + EOLR、ART 逗號分隔'),
                '②': S(lk(LI, '3 一列') and lk(LI, '3a'), 'verify_list_rows:畫面列數 = 每個 Model 的 EOLR 版本數(不是一個 ART 一列)'),
                '③': S(lk(LI, '5 鞋名 rowspan'), 'verify_list_rows:鞋名 rowspan = 該 Model 列數')}
    # 188
    late = []
    for f in P['匯入結果檔']:
        if f['apply'] and f['時間'] >= V2:
            ok_ = [c for c in P['對平檔'] if c['差額 0'] and c['時間'][:10] == f['時間'][:10] and c['時間'] < f['時間']]
            late.append((f['檔'], f['時間'], [c['檔'] for c in ok_]))
    out[188] = {'①': S(out[185]['①'][0] == '過' and out[185]['②'][0] == '過', '同 185 ①②'),
                '②': S(lk(LI, '1 Model 欄'), 'verify_list_rows:96 個 Model 欄格子全部顯示「—」'),
                '③': re_s,
                '④': S(bool(late) and all(x[2] for x in late), '%s 起正式匯入:%s' % (V2, ['%s %s ← 之前差額 0 的對平 %s' % x for x in late])),
                '⑤': S(lk(LI, '3 一列'), 'verify_list_rows:沒有一個 ART 佔一列')}
    # 189
    cs = D['189 唯一值重複個案']
    rtn = [g for g in G if any(c['鞋型'] == g['鞋型'] for c in cs)]
    out[189] = {'①': S(bool(cs) and all(c['庫裡掛這個 ART 的 header'] == [c['先到 header']] for c in cs) and bool(rtn) and all(g['逐格不同的格(段/名/正常時間)'] == [0] for g in rtn),
                       '真個案 %s:庫裡這個 ART 只掛在先到 header;該 Model 本體與先到 header 來源逐格(段/名/正常時間)不同 %s 格' % (
                           ['%s %s@%s 先到 %s 後到 %s → 庫掛 %s' % (c['鞋型'], c['ART'], c['EOLR'], c['先到 header'], c['後到 header'], c['庫裡掛這個 ART 的 header']) for c in cs], [g['逐格不同的格(段/名/正常時間)'] for g in rtn])),
                '②': S(bool(rtn) and all(g['庫 Model 本體列'] == [h['列數'] for h in g['headers'] if h['本尊(id 升冪)']][0] for g in rtn),
                       '後到 header 的列沒進庫:%s' % ['%s 庫 %d 列 / 先到 %s / 後到 %s' % (g['鞋型'], g['庫 Model 本體列'], [h['列數'] for h in g['headers'] if h['本尊(id 升冪)']], [h['列數'] for h in g['headers'] if not h['本尊(id 升冪)']]) for g in rtn]),
                '③': S(bool(rtn) and all(g['庫 Model 本體列'] == [h['列數'] for h in g['headers'] if h['本尊(id 升冪)']][0] for g in rtn), '工序列數 = 先到那筆列數(沒有合併)')}
    # 190
    fewer = [g['鞋型'] for g in G if [h['列數'] for h in g['headers'] if h['本尊(id 升冪)']][0] < max(h['列數'] for h in g['headers'])]
    rep = P['190 ② 報告逐組表']
    t2 = P['190 ③ 兩次演練']
    out[190] = {'①': S(grp_ok, '6 組都留 header id 小的;其中留下的是列數較少那套的:%s' % fewer),
                '②': S(rep['每組五欄都有值'] and len(rep['組']) == 6, '匯入報告第二節逐組表 %d 組,每組「保留 header / 保留列數 / 不匯 header / 不匯列數」都有值' % len(rep['組'])),
                '③': S(not t2['不同的鍵(扣 db / elapsed_s)'] and not t2['正式 Model空 與演練_2 不同的鍵(扣 db / elapsed_s / apply)'] and t2['鍵數'] > 0,
                       '演練_Model空_1 / _2 匯入結果 %d 鍵,不同 %s;正式 Model空 與演練 _2 不同 %s' % (t2['鍵數'], t2['不同的鍵(扣 db / elapsed_s)'], t2['正式 Model空 與演練_2 不同的鍵(扣 db / elapsed_s / apply)'])),
                '④': sel_s}
    # 191
    need5 = [(9538, 'ie_list.json'), (242, 'Jim 2026-10-09'), (100, 'ART重複'), (359, '60_120取版與標時處置'), (307, '唯一值重複修正單 v2')]
    hit5, miss5, extra5 = table_vs(need5)
    after = [x for x in P['8707 出現'] if x['時間'] >= V2]
    out[191] = {'①': S(not miss5 and not extra5, '條 5 表 5 列對上 %d;對不上 %s;多出 %s' % (len(hit5), [(m[0], '要含「%s」' % m[1], m[2]) for m in miss5], extra5)),
                '②': diff0,
                '③': S(all(x['8707 次數'] == 0 for x in after) and bool(after), '%s 之後的對平 / 匯入報告 %d 份,含 8707 的 %d 份(之前的 %s)' % (
                    V2, len(after), sum(1 for x in after if x['8707 次數']), ['%s %s' % (x['檔'], x['8707 次數']) for x in P['8707 出現'] if x['時間'] < V2 and x['8707 次數']]))}
    # 192
    out[192] = {'①': S(lk(U, '五-1') and lk(U, '五-2'), 'test_unique_guard 五-1 / 五-2:畫面提示指名已存在的那一筆'),
                '②': S(all(lk(U, '四-%d' % i) for i in range(1, 8)), 'test_unique_guard 四-1~四-7:直呼 API 409、庫內重複數 0'),
                '③': S(lk(U, '五-1') and lk(U, '四-1'), '畫面與 API 兩邊都擋'),
                '④': S(lk(U, '一-3') and lk(U, '四-2') and lk(U, '一-1 ') and lk(U, '四-1') and lk(U, '一-5') and lk(U, '四-3') and lk(U, '三-1') and lk(U, '三-2')
                       and D['唯一值 (Model, ART, EOLR) 重複組'] == 0 and len(D['M059 唯一值觸發器']) == 3 and out[189]['①'][0] == '過',
                       '建 Model 一-3 / 四-2、掛 ART 一-1 / 四-1、ART 移轉 一-5 / 四-3 擋;另存新檔、分區匯入 三-1 / 三-2 前後唯一值快照逐筆相同(造不出重複);'
                       '舊系統導入:5140 複本唯一值重複組 %d、M059 觸發器 %d 個、真個案後到不掛(189 ①)' % (D['唯一值 (Model, ART, EOLR) 重複組'], len(D['M059 唯一值觸發器']))),
                '⑤': S(lk(U, '六-1') and lk(U, '紅向框架判有效:六-1'), 'test_unique_guard 六-1 紅向:拿掉觸發器與函式檢查真的建出第二筆,框架判有效')}
    # 193
    out[193] = {'①': out[189]['③'], '②': sel_s, '③': S(out[190]['①'][0] == '過' and out[190]['③'][0] == '過', '同 190 ① ③'),
                '④': S(all(x['8707 次數'] == 0 and x['v1 次數'] == 0 for x in after) and bool(after), '%s 之後的對平 / 匯入報告 %d 份,引 8707 或 v1 的 %d 份' % (V2, len(after), sum(1 for x in after if x['8707 次數'] or x['v1 次數']))),
                '⑤': S(P['原始資料']['raw 最新修改'] < '2026-10-12', 'raw %d 檔最新修改 %s(早於 v2;10-12 之後沒有撈取)' % (P['原始資料']['raw 檔數'], P['原始資料']['raw 最新修改'])),
                '⑥': raw_s, '⑦': out[188]['④'], '⑧': S(lk(U, '四-1') and lk(U, '四-3'), 'test_unique_guard 四:直呼 API 回 409')}
    # 194
    out[194] = {'①': S(lk(A, '一-3') and lk(A, '一-4') and lk(A, '一-6'), 'test_assign_precondition 一-3 / 一-4:Model 為空 ⇒ 擋;一-6 被擋後沒留指派'),
                '②': S(lk(A, '一-2') and lk(A, '一-5') and lk(A, '一-6'), '一-2 / 一-5:ART 為空 ⇒ 擋'),
                '③': S(lk(A, '一-1'), '一-1 / 一-1b:兩者皆有 ⇒ 指派成立且寫進去')}
    # 195
    out[195] = {'①': S(lk(A, '三 畫面') and sum(1 for n in A if n.startswith('三 畫面')) >= 4, 'test_assign_precondition 三:不可用、寫明缺 Model / 缺 ART(兩種各一次)、點了不靜默'),
                '②': S(all(lk(A, '二-%d' % i) for i in (1, 2, 3, 4, 7)), '二-1~二-4 直呼 API 422 指名缺哪一項;二-7 被擋沒留指派'),
                '③': S(lk(A, '三 畫面') and lk(A, '二-2'), '畫面與 API 兩邊都擋'),
                '④': S(lk(A, '四 紅向') and lk(A, '紅向框架判有效'), '四 紅向:拿掉檢查,沒有 Model 的型體真的派得出去;框架判有效 2 / 2')}
    return out


def verdict(sub):
    v = [x[0] for x in sub.values()]
    if '不合' in v:
        return '未實作'
    if '跑不了' in v:
        return '規格缺'
    return '已實作'


def red(P, Lg):
    """量表自檢紅向:記憶體複本上改一處,該子項必翻。"""
    cases = []

    def case(name, n, key, want, fn):
        P2, L2 = copy.deepcopy(P), copy.deepcopy(Lg)
        fn(P2, L2)
        got = judge(P2, L2)[n][key][0]
        cases.append((name, got == want, '%s %s → %s(要 %s)' % (n, key, got, want)))
    case('R1 一對多 header 在庫', 181, '①', '不合', lambda P, L: P['5140 複本']['181'][0].update({'header 在庫': 1}))
    case('R2 對平改寫排除理由', 181, '③', '過', lambda P, L: (P['排除理由']['對平_Model欄匯空值_20261012.md'].update({'刪完無 ART,唯一值不成立': 1, 'ART 一對多(當排除理由)': 0})))

    def r3(P, L):
        P['對平表']['表'] = [['總', 9538, 'ie_list.json'], ['1609', 242, 'Jim 2026-10-09'], ['刪完無', 100, '本單條 2 ART重複'], ['60/120', 359, '60_120取版與標時處置'], ['同 EOLR', 130, '未裁,見條 4']]
        P['5140 複本']['model_ie_process 總列數'] = 8707
    case('R3 對平表照條 3 且庫 8707', 182, '差額 0', '過', r3)
    case('R4 130 列在庫 0', 183, '①', '過', lambda P, L: P['5140 複本'].update({'條 4 那 130 列在庫': 0}))
    case('R5 匯入程式出現 max(', 183, '②', '不合', lambda P, L: P['匯入程式挑選規則'].update({'max(': 1}))
    case('R6 有工序卻 0 ART 的 Model', 184, '③', '不合', lambda P, L: P['5140 複本'].update({'有工序卻 0 個 ART 的 Model': ['X']}))
    case('R7 Model 欄 = 鞋名', 185, '②', '不合', lambda P, L: P['5140 複本'].update({'Model 欄 = 任一鞋名': 1}))
    case('R8 新 key 共用', 186, '①', '不合', lambda P, L: P['5140 複本']['186 新 key'].update({'被不同鞋名共用的組合': 1}))
    case('R9 列表一列一 ART', 187, '①', '不合', lambda P, L: L['list'].update({k: False for k in L['list'] if k.startswith('3 一列')}))
    case('R10 對平晚於匯入', 188, '④', '不合', lambda P, L: [c.update({'時間': '2026-10-12 23:59:59'}) for c in P['對平檔']])
    case('R11 後到 header 也掛', 189, '①', '不合', lambda P, L: P['5140 複本']['189 唯一值重複個案'][0].update({'庫裡掛這個 ART 的 header': [8, 26]}))
    case('R12 兩次演練不同', 190, '③', '不合', lambda P, L: P['190 ③ 兩次演練'].update({'不同的鍵(扣 db / elapsed_s)': ['plan']}))
    case('R13 100 依據改對', 191, '①', '過', lambda P, L: [r.__setitem__(2, 'ART重複修正單 條 2') for r in P['對平表']['表'] if r[1] == 100])
    case('R14 API 不回 409', 192, '②', '不合', lambda P, L: L['uguard'].update({k: False for k in L['uguard'] if k.startswith('四-1')}))
    case('R15 10-13 又撈過', 193, '⑤', '不合', lambda P, L: P['原始資料'].update({'raw 最新修改': '2026-10-13 09:00:00'}))
    case('R16 API 不回 422', 195, '②', '不合', lambda P, L: L['assign'].update({k: False for k in L['assign'] if k.startswith('二-2')}))
    case('R17 合格的派不出去', 194, '③', '不合', lambda P, L: L['assign'].update({k: False for k in L['assign'] if k.startswith('一-1')}))
    case('R18 log 空(空比對)', 192, '①', '不合', lambda P, L: L.update({'uguard': {}}))
    return cases


def main():
    P, Lg = load()
    J = judge(P, Lg)
    lst = json.load(io.open(LST, encoding='utf-8'))['items']
    rows = []
    for it in lst:
        sub = J[it['n']]
        rows.append({'n': it['n'], 'id': it['id'], 'line': it['line'], '判定': verdict(sub), '子項': sub, '日期': '2026-10-27',
                     '實得': r'D:\smartpn-station\沙盒\p225\b13\b13_pure.json + p225_b13_{uguard,assign,list}.log', 'HEAD': P['HEAD']})
        print('%d %s %s' % (it['n'], verdict(sub), {k: v[0] for k, v in sub.items()}))
    rc = red(P, Lg)
    for n, ok, d in rc:
        print(('✓ ' if ok else '✗ ') + n + '  ' + d)
    print('量表自檢紅向 %d / %d 有效' % (sum(1 for x in rc if x[1]), len(rc)))
    import collections
    print('判定:%s' % dict(collections.Counter(r['判定'] for r in rows)))
    if '--write' in sys.argv:
        if not all(x[1] for x in rc):
            print('✗ 紅向沒全有效,不寫')
            return 1
        if os.path.exists(JSONL):
            print('✗ %s 已存在,不覆寫' % JSONL)
            return 1
        with io.open(JSONL, 'a', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        print('寫 %s(%d 筆)' % (JSONL, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
