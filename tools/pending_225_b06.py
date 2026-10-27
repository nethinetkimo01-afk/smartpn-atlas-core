# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 6 批(第 76~90 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
吃 `tools\\pending_225_b06_probe.py` 三段落檔(沙盒 `D:\\smartpn-station\\沙盒\\p225\\b06\\b06_<api|ui|pure>.json`),
照每條驗收方式欄逐子項判 過 / 不合 / 跑不了,再照判法對應表算四種判定。
自檢紅向(記憶體複本,不動任何檔):R1 造錯 auto 值 verdict 改翻紅 ⇒ 76 ③ 翻過;R2 0位元錨補上 _c901_screen ⇒ 79 ③ 翻過;
R3 38-3 改成從 Excel 機械枚舉、規則表 0 條 ⇒ 86 ① 翻過;R4 段層動一格後 14.135 仍對得上 ⇒ 84 ③ 翻不合;
R5 36-12 拿掉一個子節的【驗收】⇒ 78 ③ 翻不合;R6 38-5 一欄存得住改 False ⇒ 89 ① 翻不合(基線過時)/ 補齊翻過(基線不合時)。
用法:python tools/pending_225_b06.py [--show]   不帶 --show 就寫 `第06批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import copy
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第06批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b06')
DAY = '2026-10-27'
P, F, X = '過', '不合', '跑不了'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip()
ZONES4 = ('cutting', 'stitching', 'assembly', 'stf')
FIVE = ('成型UV', '打粗', '水洗', '照射', '貼底')


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:900]


def load():
    return {k: json.load(io.open(os.path.join(BOX, 'b06_%s.json' % k), encoding='utf-8')) for k in ('api', 'ui', 'pure')}


def c914_cols(U):
    """C-914 沙盒重跑那一趟:逐段逐欄三格。"""
    c = U.get('C914 落檔') or {}
    segs = {k: v for k, v in c.items() if k.startswith('s2:')}
    rows = []
    for k, v in segs.items():
        for col in v.get('逐欄') or []:
            rows.append(dict(col, 段=k))
    return segs, rows


def judge(D):
    A, U, Q = D['api'], D['ui'], D['pure']
    o = {}
    # 76 §36-10-4
    a1 = Q['36-10-4 ①']
    ok1 = (not a1['訊息帶 C-1010 的 commit'] and a1['32-7 母體那一句(只涵蓋 Excel 那四頁籤上有的欄)在第幾行']
           and a1['36-8 母體那一句在第幾行'] and a1['45-3 標題在第幾行'])
    a2, a3 = Q['36-10-4 ②'], Q['36-10-4 ③']
    pages = a2['第 5 批 ui 段(2026-10-27,同 HEAD)C901_out 逐頁盲區格數']
    ok2 = a2['compare() 回傳帶盲區那一格'] and pages and all(p['甲'] is not None and p['乙'] is not None for p in pages)
    o[76] = [('① 該圈(C-1010)產品碼 0 位元 + 兩份打架的那兩節原文都還在', P if ok1 else F,
              J('C-1010 commit', a1['訊息帶 C-1010 的 commit'], '09-07 當天 commit', a1['2026-09-07 當天的 commit'],
                '32-7 句', a1['32-7 母體那一句(只涵蓋 Excel 那四頁籤上有的欄)在第幾行'], '36-8 句', a1['36-8 母體那一句在第幾行'], '45-3', a1['45-3 標題在第幾行'])),
             ('② 條三盲區那個數字真的印出來', P if ok2 else F, J(a2)),
             ('③ 條四選別度:造一格真的錯的自動值 ⇒ 必須翻紅', P if a3['造錯 verdict(翻紅應為 False)'] is False else F,
              J('基線', a3['基線 auto=5(= 理論 5)'], a3['基線 verdict'], '造錯 auto=7', a3['造錯 auto=7(≠ 理論 5)'], 'verdict', a3['造錯 verdict(翻紅應為 False)'],
                'verdict() 用到盲區', a3['verdict() 原始碼用到盲區']))]
    # 77 §36-11-2(自立驗收欄)
    b1, b2, b3, b4 = A['36-11-2 一'], Q['36-11-2 二'], Q['36-11-2 三'], Q['36-11-2 四']
    n3 = b4['C1013 落檔 N3(條三落地那一刻 C879-STD 上的群)']
    o[77] = [('一 合併群內各道那一格仍在逐格尺母體裡', P if (b1['seq 1、2(群 41 那一組,C1013 落檔記的)在母體裡'] == [1, 2] and not any(b2['compare() 原始碼含 ghc / group'])) else F,
              J('母體 cutting/裁斷機 seq', b1['Excel 母體 cutting/裁斷機 有的 seq'], '欄數', b1['cutting/裁斷機 欄數'], '母體總格', b1['Excel 母體總格數'],
                'compare() 含 ghc/group', b2['compare() 原始碼含 ghc / group'])),
             ('二 畫面命中 0 的格記量不到,不改比群首 ghc', P if (b2['只有 ghc 那一格時']['量不到'] == 1 and b2['只有 ghc 那一格時']['S'] == 0 and not b2['candidates() 原始碼含 ghc']) else F,
              J(b2['只有 ghc 那一格時'], b2['unseen'][:1])),
             ('三 逐格尺用沒有合併群那一顆、12 合併後小計用有合併群那一顆', P if ('SAMPLE_NOMERGE' in b3['_c901_screen 預設樣本'][0] and 'SAMPLE_MERGED' in b3['_c913_duizhao 樣本'][0]
                                                                     and b3['SAMPLE_NOMERGE'] != b3['SAMPLE_MERGED']) else F, J(b3)),
             ('四 條三落地前 C879-STD(model 4)上的合併群仍在', P if (n3 and n3[0]['過'] and "'id': 41" in n3[0]['實得']) else F,
              J('C1013 N3', n3, '今天 5140 唯讀 C879-STD 顆數', b4['5140 唯讀現庫 C879-STD 顆數']))]
    # 78 §36-12
    c1, c2, c3 = A['36-12 ①'], Q['36-12 ②'], Q['36-12 ③']
    rev = [x for x in c2['沒有否定的那幾行(反過來寫成比格的候選)'] if '驗法' not in x]
    o[78] = [('① 子節 36-12-2 等式兩側逐格印出來、兩側都是分區層', P if (c1['算得出來'] >= 1 and c1['左右相等'] == c1['算得出來']) else F,
              J('全庫群', c1['全庫群數'], '顆數', c1['顆數'], '算得出來', c1['算得出來'], '左右相等', c1['左右相等'], '例', c1['逐顆'][:2])),
             ('② C-1014 變更紀錄還在 + 子節沒有一條反過來寫成比格', P if (c2['C-1014 條目標題'] and not rev) else F,
              J(c2['C-1014 條目標題'], '比…格 行', c2['36-12 本節與子節提到【比 … 格】的行'], '反過來的', rev)),
             ('③ 子節任一條缺【驗收】⇒ 本節不算過', P if not c3['缺【驗收】的子節'] else F, J(c3))]
    # 79 §第37部(驗收欄是 36-15-1【五】那三件;本圈 = C-1185)
    d = Q['第37部']
    st = ' '.join(d['① G-291 那一節狀態行'] or [])
    o[79] = [('① G-291 仍在未解清單 + 本圈趟數印成 0', P if (d['① G-291 在 07_GAP 第幾行'] and '不得從清單消失' in st
                                                 and d['① C-1185 本圈第 2 關趟數(C-1185 自己產的 G9 落檔份數)'] == 0) else F,
              J('07_GAP 行', d['① G-291 在 07_GAP 第幾行'], '狀態', st[:100], 'C-1185 讀的落檔', d['① C-1185 第 2 關讀的落檔'],
                '本圈趟數', d['① C-1185 本圈第 2 關趟數(C-1185 自己產的 G9 落檔份數)'])),
             ('② 六關兩格(過幾關 / 不合幾關)各印一格', P if (d['② C906 六關最新一份(過 / 不合)'][0] is not None and d['② C906 六關最新一份(過 / 不合)'][1] is not None) else F,
              J('C906 最新(過 / 不合)', d['② C906 六關最新一份(過 / 不合)'], 'C-1185 小結', d['② C-1185 小結'])),
             ('③ _c901_screen.py 本圈 sha256 刀前 = 刀後(機械,不是宣稱)', P if d['③ _c901_screen.py 在 0位元錨裡'] else F,
              J('C-1185 0位元錨記了', d['③ C-1185 0位元錨 記了哪幾支'], '_c901_screen 現在 sha', d['③ _c901_screen.py 現在 sha256']))]
    # 80 §37-2(自立驗收欄)
    e = Q['37-2 原始碼']
    ui_btn = U.get('37-2 編輯頁 Model 層 EOLR 那一顆')
    txt = [b[1] for b in e['ie_model_edit.html [id^=eolr-] 按鈕']]
    ui_txt = [x['text'] for x in ui_btn] if ui_btn else None
    ok80 = sorted(txt) == ['120', '60'] and '190' not in txt and (ui_txt is None or (sorted(ui_txt) == ['120', '60']))
    o[80] = [('Model 層 EOLR 選項數 = 2、逐字 60 / 120、沒有 190', P if (ok80 and ui_txt is not None) else (F if not ok80 else X),
              J('原始碼', e['ie_model_edit.html [id^=eolr-] 按鈕'], 'MODEL_EOLR', e['database.py MODEL_EOLR'], '沙盒真畫面', ui_btn, U.get('37-2 編輯頁網址')))]
    # 81 §37-3
    f1, f2, f3 = A['37-3 ①'], Q['37-3 ②'], Q['37-3 ③']
    o[81] = [('① 五個製程機械枚舉現數 = 5', P if (f1['process_eolr_zones() 現數'] == 5 and f1['原始碼是機械枚舉(讀 EXCEL_ZONE_COLS 裡帶 row_eolr 的分區)']
                                         and sorted(z for _, z in f1['名單']) == sorted(FIVE)) else F, J(f1)),
             ('② 與 F-098 對不上那一處兩邊個數各印一格(四個 對 五個)', P if (f2['F-098 那一側個數'] == 4 and f2['37-3 那一側個數'] == 5) else F, J(f2)),
             ('③ 成型 assembly 那一頁的歸屬 0 位元變動', P if (f3['1-2 現在 vs 2026-10-12 改前備份 sha 相同'] and any('成型UV' in x and 'assembly' in x for x in f3['1-2 成型UV 那一行'])
                                                      and ['assembly', '成型UV'] in f1['名單']) else F, J(f3))]
    # 82 §37-4(驗收 = Jim 那一則【四】三句)
    g = A['37-4 現在(沙盒 C879-STD)']
    c909ok = Q['37-7-2 ①②']['後(C909 落檔 total_mp)']
    ok_g = all(g[k]['total_mp(37-4 換算後)'] is not None and g[k]['差額 = 段合計 − total_mp'] not in (None, 0) for k in g)
    o[82] = [('① 改之前與改之後各算一次總 MP、把差額寫出來', P if ok_g else F,
              J({k: [v['段合計(直接加)'], v['total_mp(37-4 換算後)'], v['差額 = 段合計 − total_mp']] for k, v in g.items()})),
             ('② 不得只驗選單就交(總 MP 那一條鏈真的算過)', P if ok_g else F, J('total_mp 量不到的列', {k: v['total_mp_unmeasurable 筆數'] for k, v in g.items()})),
             ('③ 「現在是不是直接加 95」有量過才寫成已知', P if c909ok else F, J('C909 改之後落檔 total_mp', c909ok))]
    # 83 §37-5(自立驗收欄)
    h = Q['37-5 ①']
    o[83] = [('① _c907_scan.py 與 _c907_scan.md 都在', P if (h['_c907_scan.py 在'] and h['_c907_scan.md 在']) else F, J(h)),
             ('② 標「不動 / 只記不改」那幾處與本部動手前逐字相同', X, '比對用的「動手前版本」本條沒有指名哪一版(驗收欄自己寫要 Jim 裁);DC 不是 git,查過 _ARCHIVE\\spec_改前備份_20261012(2026-10-12,比 C-907 晚一個多月)')]
    # 84 §37-7-2
    i1, i3 = Q['37-7-2 ①②'], A['37-7-2 ③']
    pre = i1['前(C907 落檔直接讀)']
    o[84] = [('① 【前】直接讀 C907_改之前的總MP_實得.json,不重算', P if (pre.get('60') == 14.135 and pre.get('120') == 19.561667) else F, J(pre)),
             ('② 三個數字各印一格、差額算得出來', P if i1['差額(前 − 後,本支算)'] == {k: v for k, v in (('60', 5.958333), ('120', 3.208334))} else F,
              J('前', pre, '後', i1['後(C909 落檔 total_mp)'], '差額', i1['差額(前 − 後,本支算)'], '規格', i1['規格寫的差額'], '今天沙盒',
                {k: v['total_mp(37-4 換算後)'] for k, v in g.items()})),
             ('③ 段層真的動一格之後 14.135000 那一格必須翻紅', P if (i3['14.135000 那一格(段合計 == 14.135)動之前'] and i3['14.135000 那一格動之後(應翻紅 = False)'] is False) else F, J(i3))]
    # 85 §37-8-0
    k = Q['37-8-0']
    o[85] = [('① 重跑 _c958_specscan.py 印份數與命中行', P if (k['① rc'] == 0 and k['① 掃了幾份 / 命中行 / 同一行'][0]) else F,
              J('份數 / 命中行 / 同一行', k['① 掃了幾份 / 命中行 / 同一行'], '規格寫的', [31, 21, 0])),
             ('② 塞一行讓兩者同時出現 ⇒ 那一格不再是原值(0 與尺死了分得開)', P if k['② 塞一行之後 同一行'] == k['② 基線 同一行'] + 1 else F,
              J('基線', k['② 基線 同一行'], '塞一行後', k['② 塞一行之後 同一行'])),
             ('③ assert C958_規格掃描_實得.json 在 + 該趟 1_規格 0 位元', P if (k['③ C958_規格掃描_實得.json 在'] and k['③ 0 位元']) else F,
              J(k['③ 該趟 1_規格 前後(sha / 檔數)']))]
    # 86 §38-3(自立驗收欄)
    m = Q['38-3 ①']
    ok86 = m['有沒有從 Excel 本體機械枚舉公式種類(讀 formula 分群)'] and m['RULES 手打規則表條數(1~N 逐條寫在原始碼)'] == 0
    o[86] = [('① 量表從 Excel 本體機械枚舉公式種類(不寫死 13、不手打清單),再與 13 種逐種對', P if ok86 else F,
              J('從 Excel 枚舉', m['有沒有從 Excel 本體機械枚舉公式種類(讀 formula 分群)'], '手打規則表', m['RULES 手打規則表條數(1~N 逐條寫在原始碼)'],
                '種類數從哪來', m['種類數 N_KIND 從哪裡數'], 'RULES 之前寫死 13', m['原始碼(去 docstring / 註解)在 RULES 之前寫死 13'],
                '今天沙盒重跑配不到', (A.get('C912 摘要') or {}).get('miss'))),
             ('② 13 種每一種在對照表上至少一列', X, '分母 13 還是 11 與 43-1 第 8 題衝突、沒有明文取代語(驗收欄自己寫要 Jim 裁);對照表那一支今天在沙盒跑不起來(沙盒 C879-STD 沒有合併群 ⇒ YangbenBad),'
              '原始碼 DROPPED_KINDS = (4, 6)、EXCEL_NONE_KINDS = (12, 13)')]
    # 87 §4(自立驗收欄)
    n4 = Q['§4 ②']
    o[87] = [('① 4 生產目標 / 6 電腦針車 總共時間 各一列、三欄寫等你回、不從 13 種拿掉', X,
              '與 43-1 第 8 題(那兩欄「不進」對照表)衝突、沒有明文取代語(驗收欄自己寫要 Jim 裁);實得:_c913_duizhao 原始碼 DROPPED_KINDS = (4, 6)(C-960 照 43-8 退出母體),今天沙盒跑不起來(YangbenBad)'),
             ('② 38-5 三件 0 欄、38-6 0 格、截圖 0 張照實記,不由「不同 7 / 460 逐格相同」寫成維護得動', P if (len(n4['38-3-1-c 記 0 欄 / 0 格 / 0 張的行']) >= 3
                                                                                           and not n4['其中沒有否定(不得 / 不是 / 推論 / 不算)的行']) else F,
              J(n4['38-3-1-c 記 0 欄 / 0 格 / 0 張的行'][2:5], '維護得動行數', n4['10_SPEC 提到維護得動的行數'], 'C-914 在 10_SPEC', n4['C-914(鍵盤逐格填)在 10_SPEC 出現次數']))]
    # 88 §38-4
    r = Q['38-4']
    o[88] = [('① MP=95 與貼底 EOLR 照兩式算一次得 PPH=2', P if r['① PPH = 190 ÷ 95(產品碼 mp_pph)'] == 2.0 else F, J(r['① PPH = 190 ÷ 95(產品碼 mp_pph)'])),
             ('② 兩個數各印一格並印差額(95 / 60)', P if (r['② 換算後 MP(產品碼 mp_converted)'] == 60.0 and r['② 差額 95 − 換算後'] == 35.0) else F,
              J('直接加', r['② 直接加的 MP'], '換算後', r['② 換算後 MP(產品碼 mp_converted)'], '差額', r['② 差額 95 − 換算後'])),
             ('③ 第一列換成別的數之後那一格必須翻紅', P if (r['③ 對照表那一支第一列寫死 mp_pph(190, 95) 一處'] == 1 and r['③ 判那一列的那一行在']
                                                and r['③ 基線 95 ⇒'] == '相同' and r['③ 換成 96 ⇒(應翻紅 = 不同)'] == '不同') else F,
              J({kk: vv for kk, vv in r.items() if kk.startswith('③')}))]
    # 89 §38-5 / 90 §38-6(C-914 那兩支在沙盒站重跑)
    segs, cols = c914_cols(U)
    tested = [c for c in cols if '填得進去' in c]
    skipped = [c for c in cols if c.get('狀態')]
    three = [c for c in tested if all(k in c for k in ('填得進去', '存得住', '改得動'))]
    bad = [c for c in tested if not (c.get('填得進去') is True and c.get('存得住') is True and c.get('改得動') is True)]
    s2 = U.get('s2') or []
    ran = bool(segs) and len(s2) == 8
    tested_names = set(c['欄'] for c in tested)
    empty = sorted(set('%s|%s' % (c['段'], c['欄']) for c in skipped))      # 三格全空著的(Excel 那一列是空的,量表沒填)
    bad += [dict(c, 填得進去=None, 存得住=None, 改得動=None) for c in skipped]
    v1 = (P if (ran and not bad and len(three) == len(tested) and tested) else (F if ran else X))
    o[89] = [('① 逐欄印【填得進去 / 存得住 / 改得動】三格;任一件空著不算維護得動', v1,
              J('段數', len(segs), '有填的欄', len(tested), '三格齊', len(three), 'Excel 空不填(三格空著)', empty,
                '空著的欄別處有沒有測過', sorted(set(c['欄'] for c in skipped) & tested_names), '走過的分區 / Excel 母體分區', [len(segs), 23],
                '不成立', [(c['段'], c['欄'], c.get('填得進去'), c.get('存得住'), c.get('改得動')) for c in bad][:20], 's2 rc', [x['rc'] for x in s2])),
             ('② 不成立的那幾欄逐欄列出欄名(不是只印百分比)', P if ran else X,
              J('不成立欄名', sorted(set('%s|%s' % (c['段'], c['欄']) for c in bad))[:30])),
             ('③ 存得住 = 存檔後重整再讀一次逐格比(不是看 payload)', P if (ran and all('重整後讀回' in c for c in tested)) else (F if ran else X),
              J('有【重整後讀回】的欄', sum(1 for c in tested if '重整後讀回' in c), '/', len(tested)))]
    src = Q['38-6 ①']
    forb = sum(v for f in src.values() for kk, v in f.items() if kk not in ('keyboard.type 處數', 'select_option 處數'))
    zones = set(k.split(':')[1] for k in segs)
    procs = set(k.split(':')[2] for k in segs if k.split(':')[1] in ('assembly', 'stf'))
    o[90] = [('① 那一趟沒有匯入 / 種資料進庫 / 直打 API / fill() 一次塞', P if (forb == 0 and ran) else (F if forb else X),
              J('禁的那幾條路命中', forb, '逐支', src, '新 Model 建之後 s2 之前 process 列數', U.get('建之後 process 列數(s2 之前,從空白開始)'))),
             ('② 四個分區各至少一列、五個 190 製程各一列,逐格印出來', P if (ran and set(ZONES4) <= zones and set(FIVE) <= procs) else (F if ran else X),
              J('分區', sorted(zones), '製程', sorted(procs))),
             ('③ 逐格兩趟:第一趟值還在、第二趟值是新的,兩格都印', P if (ran and tested and all('重整後讀回' in c and '改後重整讀回' in c for c in tested
                                                                       if c.get('填得進去') is True)) else (F if ran else X),
              J('兩趟都印的欄', sum(1 for c in tested if '重整後讀回' in c and '改後重整讀回' in c), '/', len(tested)))]
    return o


def verdict(subs):
    vs = [v for _, v, _ in subs]
    if any(v == F for v in vs):
        return '未實作'
    if any(v != P for v in vs):
        return '規格缺'
    return '已實作' if vs else '規格缺'


def selfcheck(D, base):
    def sub(o, n, i):
        return o[n][i][1]
    cases = []
    d1 = copy.deepcopy(D)
    d1['pure']['36-10-4 ③']['造錯 verdict(翻紅應為 False)'] = False
    cases.append(('R1 造錯 auto 值 verdict 改翻紅 ⇒ 76 ③ 不合翻過', sub(base, 76, 2) == F and sub(judge(d1), 76, 2) == P))
    d2 = copy.deepcopy(D)
    d2['pure']['第37部']['③ _c901_screen.py 在 0位元錨裡'] = True
    cases.append(('R2 0位元錨補上 _c901_screen ⇒ 79 ③ 不合翻過', sub(base, 79, 2) == F and sub(judge(d2), 79, 2) == P))
    d3 = copy.deepcopy(D)
    d3['pure']['38-3 ①']['有沒有從 Excel 本體機械枚舉公式種類(讀 formula 分群)'] = True
    d3['pure']['38-3 ①']['RULES 手打規則表條數(1~N 逐條寫在原始碼)'] = 0
    cases.append(('R3 改成從 Excel 機械枚舉、規則表 0 條 ⇒ 86 ① 不合翻過', sub(base, 86, 0) == F and sub(judge(d3), 86, 0) == P))
    d4 = copy.deepcopy(D)
    d4['api']['37-7-2 ③']['14.135000 那一格動之後(應翻紅 = False)'] = True
    cases.append(('R4 段層動一格後 14.135 仍對得上 ⇒ 84 ③ 過翻不合', sub(base, 84, 2) == P and sub(judge(d4), 84, 2) == F))
    d5 = copy.deepcopy(D)
    d5['pure']['36-12 ③']['缺【驗收】的子節'] = ['36-12-7']
    cases.append(('R5 拿掉 36-12-7 的【驗收】⇒ 78 ③ 過翻不合', sub(base, 78, 2) == P and sub(judge(d5), 78, 2) == F))
    d6 = copy.deepcopy(D)
    c = d6['ui'].get('C914 落檔') or {}
    k0 = [k for k in c if k.startswith('s2:')]
    if sub(base, 89, 0) == P and k0:
        for col in c[k0[0]]['逐欄']:
            if '存得住' in col:
                col['存得住'] = False
                break
        cases.append(('R6 一欄存得住改 False ⇒ 89 ① 過翻不合', sub(judge(d6), 89, 0) == F))
    elif sub(base, 89, 0) == F and k0:
        for kk in k0:
            for col in c[kk]['逐欄']:
                col.pop('狀態', None)
                if True:
                    col['填得進去'] = col['存得住'] = col['改得動'] = True
                    col.setdefault('重整後讀回', 'x')
        cases.append(('R6 不成立的欄全改成三格過 ⇒ 89 ① 不合翻過', sub(judge(d6), 89, 0) == P))
    else:
        cases.append(('R6 89 ① 基線是跑不了,無從翻', False))
    return cases


def main():
    D = load()
    o = judge(D)
    sc = selfcheck(D, o)
    for n in sorted(o):
        print('=' * 6, n, verdict(o[n]))
        for k, v, g in o[n]:
            print('   [%s] %s :: %s' % (v, k[:60], g[:300]))
    print('自檢紅向', sc)
    if '--show' in sys.argv:
        return 0
    assert sorted(o) == list(range(76, 91)), sorted(o)
    assert all(ok for _, ok in sc), sc
    jp = os.path.join(OUTD, '第06批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(76, 91):
            it = [x for x in LIST['items'] if int(x['n']) == n][0]
            v = verdict(o[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': int(it['line']), '判定': v, '子項': {k: [vv, g] for k, vv, g in o[n]},
                                 '量表落檔': '沙盒 p225\\b06\\b06_<api|ui|pure>.json(tools\\pending_225_b06_probe.py)',
                                 '自立驗收欄': '執行端自立' in it['acc'], 'HEAD': R.head(), 'git HEAD': GITHEAD, '日期': DAY}, ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
