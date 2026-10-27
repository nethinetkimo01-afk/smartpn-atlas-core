# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 5 批(第 61~75 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
吃 `tools\\pending_225_b05_probe.py` 四段落檔(沙盒 `D:\\smartpn-station\\沙盒\\p225\\b05\\b05_<seed|api|ui|pure>.json`),
照每條驗收方式欄逐子項判 過 / 不合 / 跑不了,再照判法對應表算四種判定。
自檢紅向(記憶體複本,不動任何檔):R1 35-2 LogonType 改 S4U ⇒ 68 ② 翻過;R2 post_value 改 0 ⇒ 67 ① 翻過;
R3 33-2 ③ 反查處數改 2 ⇒ 65 ③ 翻過;R4 33-2 ② 壞樹小結改 不合 0 ⇒ 65 ② 翻不合;R5 36-6 ② activity_log 拿掉 ⇒ 71 ② 翻過。
用法:python tools/pending_225_b05.py [--show]   不帶 --show 就寫 `第05批_結果.jsonl`(先刪舊檔,整批一趟)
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
LIST = json.load(io.open(os.path.join(OUTD, '第05批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05')
DAY = '2026-10-27'
P, F, X = '過', '不合', '跑不了'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:900]


def load():
    return {k: json.load(io.open(os.path.join(BOX, 'b05_%s.json' % k), encoding='utf-8')) for k in ('seed', 'api', 'ui', 'pure')}


def judge(D):
    S, A, U, Q = D['seed'], D['api'], D['ui'], D['pure']
    o = {}
    # 61 §32-2
    a1 = A['32-2 ①']
    seedf = S['seed C879-STD']['第二次']['seed落檔'] or {}
    tail = S['seed C879-STD']['第二次']['tail']
    has_two = any('sqlite' in k.lower() for k in seedf) or 'sqlite' in tail.lower()
    a3, cmp_ = A['32-2 ③'], A['--compare C879-STD']
    ok3 = (a3['沙盒 C879-STD 顆數'] == 1 and a3['沙盒 與 C879-STD 同 model_id 的別顆'] == 0 and a3['沙盒 該版掛在別顆 model 底下的列'] == 0
           and cmp_['zones_with_zero_rows 鍵在'] and cmp_['N/S/D'][0] == cmp_['body 格數'] - (cmp_['條一扣除格數'] or 0))
    o[61] = [('① API 回的值與直接讀庫那一列逐格一致(沙盒,照 32-2 走 API 灌的 C879-STD)', P if (a1['API 列數(四頁籤)'] > 0 and a1['不一致格數'] == 0) else F,
              J('API 列數', a1['API 列數(四頁籤)'], '同名欄逐格', a1['同名欄逐格比的格數'], '不一致', a1['不一致格數'], '逐欄', a1['不一致逐欄'],
                '方向(API有·庫空 / API空·庫有 / 兩邊有值不等)', a1['不一致方向(API 有值·庫空 / API 空·庫有值 / 兩邊有值而不等)'], '例', a1['不一致前 10 格'][:3])),
             ('② 建的那一次「API 列數與 sqlite 列數」兩個數字落檔看得到', P if has_two else F,
              J('seed 落檔鍵', sorted(seedf), '寫成功', seedf.get('wrote'), '輸出有 sqlite 列數', 'sqlite' in tail.lower())),
             ('③ C879-STD 與別顆分開的 model_key;灌不進去的分區記【該分區母體 0】不頂替、不拿出分母', P if ok3 else F,
              J('沙盒', {k: v for k, v in a3.items() if not k.startswith('5140')}, 'compare N / body 格 / 條一扣', [cmp_['N/S/D'][0], cmp_['body 格數'], cmp_['條一扣除格數']],
                'zones_with_zero_rows', cmp_['zones_with_zero_rows'], '5140 現庫 C879-STD', a3['5140 現庫 C879-STD 顆數']))]
    # 62 §32-3
    nsd = cmp_['N/S/D']
    e = A['32-3 ② 空 model']
    o[62] = [('① 【跑得動】與【D = 0(7-5)】分兩格記', P if (cmp_['rc'] == 0 and all(isinstance(x, int) for x in nsd)) else F,
              J('跑得動:rc', cmp_['rc'], 'N/S/D 產得出', nsd, '7-5(D = 0):', nsd[2] == 0)),
             ('② 餵一顆空的 model ⇒ 判不算過', P if (e['該版列數'] == 0 and (e['rc'] != 0 or (e['N/S/D'] and e['N/S/D'][2] > 0))) else F,
              J('空 model 該版列數', e['該版列數'], 'rc', e['rc'], 'N/S/D', e['N/S/D'], '擋在', e['tail'].strip().splitlines()[-1][:160])),
             ('③ S + D = N(算術閂)', P if nsd[1] + nsd[2] == nsd[0] else F, J('S + D', nsd[1] + nsd[2], 'N', nsd[0]))]
    # 63 §32-5
    c5 = Q['32-5']
    o[63] = [('① 「—」對 null 判相同、對 0 判不同', P if (c5['① 「—」對 null'] and not c5['① 「—」對 0']) else F, J(c5['① 「—」對 null'], c5['① 「—」對 0'])),
             ('② 空格對 null 判相同、對 0 判不同', P if (c5['② 空格對 null'] and not c5['② 空格對 0']) else F, J(c5['② 空格對 null'], c5['② 空格對 0'])),
             ('③ 只差末位判相同、差在第三位判不同、不先四捨五入', P if (c5['③ 只差末位 0.1+0.2 對 0.3'] and not c5['③ 差在第三位 1.23 對 1.24']
                                                         and not c5['③ 不先四捨五入 1.2301 對 1.2349(兩位小數相同)']) else F,
              J('末位', c5['③ 只差末位 0.1+0.2 對 0.3'], '第三位', c5['③ 差在第三位 1.23 對 1.24'], '1.2301/1.2349', c5['③ 不先四捨五入 1.2301 對 1.2349(兩位小數相同)'], 'TOL', c5['TOL']))]
    # 64 §32-6
    g = A['32-6']
    okE = g['① 量表讀 API 帶的頁籤 EOLR'] == g['① 本節那一組 EOLR'] and all(g['① 量表讀 API 帶的頁籤 TT'][k] == v for k, v in g['① 本節那一組 TT'].items())
    per_row = bool(g['② 量表 compare 回傳/落檔有逐列 EOLR 的鍵']) or (cmp_['落檔裡有逐列 eolr 的格'] or 0) > 0
    bad = g['③ 帶錯 cutting 理論人數']
    o[64] = [('① 逐頁籤印出讀 API 實際帶的 EOLR,與本節那一組逐頁籤比', P if okE else F,
              J('帶的', g['① 量表讀 API 帶的頁籤 EOLR'], 'TT', g['① 量表讀 API 帶的頁籤 TT'], '本節', g['① 本節那一組 EOLR'], g['① 本節那一組 TT'])),
             ('② STF 逐列 EOLR 那一區另外印逐列實際用的值', P if per_row else F,
              J('STF API 列上', g['② STF API 列上帶 eolr 字樣的鍵與值'], '量表 diff 逐列 eolr 鍵', g['② 量表 compare 回傳/落檔有逐列 EOLR 的鍵'],
                '量表落檔 "eolr" 次數', cmp_['落檔裡有逐列 eolr 的格'], 'compare() 裡 eolr 只出現在', g['② compare() 原始碼裡 eolr 出現處'])),
             ('③ 故意帶錯一個頁籤的 EOLR 再比 ⇒ 理論人數整欄判不同', P if (bad['不同格數'] == g['③ 其中 Excel 有值'] > 0 and bad['其中站上沒有這一列'] == 0
                                                          and g['③ 帶對 cutting 理論人數']['不同格數'] == 0) else F,
              J('帶錯成', g['③ 帶錯成'], '帶錯 不同 / 該欄 Excel 有值', [bad['不同格數'], g['③ 其中 Excel 有值']], '其中站上沒這一列', bad['其中站上沒有這一列'],
                '帶對 不同', g['③ 帶對 cutting 理論人數']['不同格數']))]
    # 65 §33-2
    five = Q['33-2 ① 五支']
    b0, b1 = U['33-2 ② 基線'], U['33-2 ② 壞樹 repro']
    s0 = (b0.get('落檔') or {}).get('小結') or {}
    s1 = (b1.get('落檔') or {}).get('小結') or {}
    bad_rows = [x['條'][:30] for x in ((b1.get('落檔') or {}).get('判準') or []) if not x.get('合')]
    imp = Q['33-2 ③ 反查實作']
    o[65] = [('① 五支產生格子的函式逐支只帶一個 class token', P if all(v['只帶 cls 一個'] for v in five.values()) and len(five) == 5 else F,
              J({k: v['class 屬性'] for k, v in five.items()})),
             ('② 故意把狀態 class 插到第一個 token 之前 ⇒ 那把尺(_c894_repro)必須翻紅', P if (b0['rc'] == 0 and s0.get('不合') == 0 and b1['rc'] != 0 and (s1.get('不合') or 0) > 0
                                                                       and U['33-2 ② 壞樹']['改處'] == 3) else F,
              J('基線 rc / 小結', b0['rc'], s0, '壞樹(4 處 bad 改成插在最前)rc / 小結', b1['rc'], s1, '壞樹不合的條', bad_rows,
                '庫 layers_per_cut 基線 / 壞樹', b0['庫 layers_per_cut 前 / 後'], b1['庫 layers_per_cut 前 / 後'])),
             ('③ 全檔「由 class 反查欄名」的實作恰 2 支', P if imp['處數'] == 2 else F, J('處數', imp['處數'], imp['明細']))]
    # 66 §第34部(驗收欄 = 33-4 那三件)
    c1, c2, c3 = Q['第34部 ① saveAll catch'], A['第34部 ②'], Q['第34部 ③']
    o[66] = [('① 第一件(打錯擋下後 load() 沖掉沒存的字):那一段碼仍與本節寫的那一版相同', P if c1['catch 段(去註解)裡有 load()'] else F,
              J('saveAll catch 段(去註解)有 load()', c1['catch 段(去註解)裡有 load()'], '註解原文', c1['註解原文'])),
             ('② 第二件(後端對沒送的欄不動)那一條仍在 —— 真的量', P if (c2['PUT http'] == 200 and c2['送的那一欄改到'] and not c2['其餘欄變了的']) else F,
              J(c2)),
             ('③ 第三件(退路整列加 bad)仍在,且確實不再造成靜默失敗 —— 真的量', P if (c3['退路整列加 bad 那一行在'] and c3['node rc'] == 0
                                                                   and c3['源頭欄 加 bad 前後反查相同 / 總數'][0] == c3['源頭欄 加 bad 前後反查相同 / 總數'][1] > 0
                                                                   and c3['post 欄 加 bad 前後反查相同 / 總數'][0] == c3['post 欄 加 bad 前後反查相同 / 總數'][1] > 0) else F,
              J('那一行', c3['那一行'], '源頭欄', c3['源頭欄 加 bad 前後反查相同 / 總數'], 'post 欄', c3['post 欄 加 bad 前後反查相同 / 總數'], '例', c3['例']))]
    # 67 §第35部(驗收欄 = 34-4 那三件)
    p1, p2 = Q['第35部 ①'], Q['第35部 ②']
    o[67] = [('① 第一件(post_value 那張表 0 列 ⇒ 本圈量不出來):先量母體', P if p1['5140 唯讀 model_ie_post_value 列數'] == 0 else F,
              J('5140 唯讀 model_ie_post_value', p1['5140 唯讀 model_ie_post_value 列數'], '⇒ 不是 0 了,本節(34-4 ①)要回來改')),
             ('② 第二件:snapshot 複製那一段仍是 INSERT OR IGNORE,並據實記本圈沒量過', P if p2['另存複製那一段 INSERT OR IGNORE INTO model_ie_post_actual'] else F,
              J('database.py 行', p2['行'], 'post_actual', p2['另存複製那一段 INSERT OR IGNORE INTO model_ie_post_actual'], 'row_actual', p2['INSERT OR IGNORE INTO model_ie_row_actual'], '本圈量過它', False)),
             ('③ 第三件:「裁定不做」與「漏做」在清單上分開記', X, J('驗收欄沒指名是哪一份清單(未解清單 / 07_GAP / 待辦?),判準指向的東西沒寫明'))]
    # 68 §35-2
    k2 = Q['35-2 ②']
    o[68] = [('① 三個指令逐個現跑,離開碼與訊息原樣落檔', X, J('三個指令都要對 5140 常駐站那支行程動手(殺 / 停 / 用同 principal 註冊排程去殺) ⇒ 要在真 5140 上動作;且 Jim 規定不得殺行程')),
             ('② 現查 SMARTPN_KEEPER 的 principal 與 LogonType,與本節【LogonType S4U】逐字比', P if (k2['LogonType'] == 'S4U') else F,
              J('UserId', k2['UserId'], 'LogonType', k2['LogonType'], '本節', 'S4U')),
             ('③ 【它動手之後站多久回來】與【它偵測得到當掉】兩格分開記', X, J('兩格都要先把 5140 常駐站殺掉才量得到 ⇒ 要在真 5140 上動作'))]
    # 69 §35-3
    t = Q['35-3']
    t1, t2, t3 = t['① 停不掉'], t['② start() 補 pid 檔'], t['③ 沒有 pid 檔照樣停得動']
    o[69] = [('① 造停不掉(埠還有人在聽)⇒ pid 檔還在、而且訊息逐字說【殺不掉】', P if (t1['pid 檔還在'] and t1['stop() 回'] != 0 and t1['輸出含【殺不掉】'] and not t1['輸出含【停了】']) else F,
              J('stop() 回', t1['stop() 回'], 'pid 檔還在', t1['pid 檔還在'], '含【殺不掉】', t1['輸出含【殺不掉】'], '含【停了】', t1['輸出含【停了】'], '輸出', t1['輸出'])),
             ('② pid 檔刪掉 → start() 走【已經在跑了】⇒ 檔自己長回來、裡面的號真的在聽', P if (t2['pid 檔長回來'] and t2['相同']) else F,
              J('檔裡的號', t2['檔裡的號'], '在聽的 pid', t2['作業系統說在聽的 pid'], 'start() 回', t2['start() 回'])),
             ('③ 刪掉 pid 檔 ⇒ stop() 去問誰在聽那個埠,還停得動', P if (t3['taskkill 要殺的 pid'] == [t['假站 pid']] and t3['埠放掉了'] and t3['stop() 回'] == 0) else F,
              J('taskkill 目標', t3['taskkill 要殺的 pid'], '假站 pid', t['假站 pid'], '埠放掉了', t3['埠放掉了'], '輸出', t3['輸出']))]
    # 70 §36-5
    u = Q['36-5 ①②']
    un = u['選擇器命中 0(實際人數那一格拿掉)']
    tot = U.get('_c901 合計') or {}
    mo = U.get('_c901 母體') or {}
    ta = tot.get('甲') or {}
    st5 = Q['36-5 ③ 靜態']
    n_ok = ta.get('N') is not None and ta.get('N') == mo.get('格')
    o[70] = [('① 造一格選不到的 ⇒ 記進【量不到】', P if un['量不到'] == 1 and un['S'] == u['對照(三格都在)']['S'] - 1 else F, J(u)),
             ('② S + D + 量不到 = N', P if (un['S'] + un['D'] + un['量不到'] == un['N'] and ta and ta['S'] + ta['D'] + ta['量不到'] == ta['N']) else F,
              J('造的那一份', [un['S'], un['D'], un['量不到'], un['N']], '今天真畫面甲趟', [ta.get('S'), ta.get('D'), ta.get('量不到'), ta.get('N')])),
             ('③ 三格各印一個數字;N 必須是該圈現數的母體格數(判準拿來比的那一個)', P if (ta and n_ok and not st5['_c901_screen 原始碼含 460']) else F,
              J('今天真畫面 甲 N / D / 量不到', [ta.get('N'), ta.get('D'), ta.get('量不到')], '判準 verdict 拿來比的母體格數 cells_n', mo.get('格'),
                'cells_n 怎麼算', st5['cells_n 怎麼算'], '條一扣 6 格之後 N', ta.get('N'), 'rc', U['_c901_screen']['rc']))]
    # 71 §36-6
    ctl = U.get('_c901 對照組') or []
    an = U['36-6 ② 前後整庫錨']
    m0 = Q['36-6 ③ 母體 0']
    o[71] = [('① 逐頁印【中 / 沒中】,每頁各一個', P if (len(ctl) == 4 and all(x['中'] for x in ctl)) else F, J(ctl)),
             ('② 注入只動 DOM:那一趟前後回頭查庫逐格相同', P if (not an['A 面對不上的表'] and not an['B 面不同的計數器']) else F,
              J('A 面表數', an['A 面表數'], 'A 面對不上的表', an['A 面對不上的表'], 'B 面不同的計數器', an['B 面不同的計數器'])),
             ('③ 母體 0 時整支必須拒絕,不得印過', P if m0['build_body()'].startswith('Bad') else F, J(m0))]
    # 72 §36-7
    s7 = Q['36-7']
    an7 = s7['① 四份錨']
    o[72] = [('① 開場與收工兩份落檔都在、時間戳不同', P if (an7['開場']['在'] and an7['收工']['在'] and an7['開場']['mtime'] != an7['收工']['mtime']) else F,
              J('開場', an7['開場'], '收工', an7['收工'])),
             ('② A 面 / B 面各印一個數字', P if (isinstance(s7['② A 面對不上的表(開場 vs 收工)'], list) and isinstance(s7['② B 面不同的計數器'], list)) else F,
              J('A 面對不上', len(s7['② A 面對不上的表(開場 vs 收工)']), '/', s7['② A 面表數'], 'B 面不同', len(s7['② B 面不同的計數器']), '/', s7['② B 面計數器數'])),
             ('③ 再配一個更早的錨(不拿那一趟自己的開場當唯一的錨)', P if s7['③ 開場之前三天內的整庫錨(A面_資料表 鍵)'] else F,
              J('開場之前三天內的整庫錨', s7['③ 開場之前三天內的整庫錨(A面_資料表 鍵)'], '_c901_*.py 提到的錨檔', s7['③ _c901_*.py 提到別的錨檔名']))]
    # 73 §36-10
    d0 = Q['36-10']
    nm = d0['點名那一份 C999_第10項_對照表_實得.json(現在位置 9_歸檔)四條']
    four_bad = all(not nm[k]['過'] for k in ('B2', 'S1', 'T1', 'T2'))
    b2d = nm['B2']['實得']
    s1d = nm['S1']['實得']['甲']['D'] if isinstance(nm['S1']['實得'], dict) else None
    o[73] = [('① 從點名那一份落檔現撈 B2 / S1 / T1 / T2 的名字與數字,仍是那 4 條不合', P if four_bad else F,
              J('點名那一份', {k: [v['過'], v['實得'] if not isinstance(v['實得'], dict) else {kk: v['實得'][kk]['D'] for kk in v['實得']}] for k, v in nm.items()},
                'C-1009 備份那一份', {k: [v['過'], v['實得'] if not isinstance(v['實得'], dict) else {kk: v['實得'][kk]['D'] for kk in v['實得']}] for k, v in (d0['C-1009 備份那一份四條'] or {}).items()})),
             ('② 兩兩相等那兩對(後端 6 一對、畫面 24 一對)', P if (b2d == 'D = 6' and s1d == 24) else F, J('點名那一份 B2', b2d, 'S1 甲 D', s1d, 'T1', nm['T1']['實得'], 'T2', nm['T2']['實得'])),
             ('③ 甲乙兩趟逐格相同的機械比印得出 True', P if d0['C1010 落檔 甲乙逐格相同'] is True else F,
              J('點名那一份有沒有這一格', d0['點名那一份 甲乙逐格相同 鍵'], 'C1010 落檔(由 C999 對照表算的)', d0['C1010 落檔 甲乙逐格相同']))]
    # 74 §36-10-1
    x1 = Q['36-10-1']
    per = x1['③ 逐頁(C-1009 備份那一份)']
    o[74] = [('① 三格各印一個數字,並逐格列出那 18 格的頁 / 列 / 欄', P if (x1['① 只有後端 / 兩邊 / 只有畫面'] == [0, 6, 18] and x1['① 對到恰一頁的格數'] == 18) else F,
              J('三格', x1['① 只有後端 / 兩邊 / 只有畫面'], '18 格對到恰一頁', x1['① 對到恰一頁的格數'], '例', x1['① 18 格(分區|seq|欄)對到頁'][:3])),
             ('② 方向分類三類相加 = 那一邊的總數', P if (sum(x1['② 畫面方向'].values()) == x1['② 畫面甲D'] and sum(x1['② 後端方向'].values()) == x1['② 後端D']) else F,
              J('畫面', x1['② 畫面方向'], '=', x1['② 畫面甲D'], '後端', x1['② 後端方向'], '=', x1['② 後端D'])),
             ('③ 算術閂逐頁 S + D + 量不到 = N', P if (len(per) == 4 and all(p['S+D+量不到=N'] for p in per)) else F,
              J('逐頁(C1010 落檔沒有逐頁數字;取它的來源 C999 對照表的 C-1009 備份那一份)', per))]
    # 75 §36-10-3
    six = A['36-10-3 ① 沙盒']
    lv = A['36-10-3 ① 5140 現庫']
    r2 = Q['36-10-3 ②']
    r3 = Q['36-10-3 ③']
    o[75] = [('① 那 6 格逐格印分區與 seq,並回頭查庫逐格是 NULL', X,
              J('6 格', [(x['分區'], x['seq']) for x in six], '母體 = 5140 上 C879-STD(model 4 / stage 7);5140 現庫 C879-STD', lv['C879-STD 顆數'],
                '⇒ 母體查不到;沙盒照 32-2 重灌那一顆 eolr190 列', [x['eolr190 實際人數列'] for x in six], '5140 全庫 row_actual eolr 分佈', lv['model_ie_row_actual eolr 分佈'])),
             ('② 現數那張表的列數與【全表 63 → 57】比', X, J('驗收欄 / 本節沒寫表名;C-969 落檔記的那張表', r2['C-969 落檔記的那張表母體'], '(62 ≠ 63,對不起來);5140 model_ie_row_actual 現',
                                                         r2['5140 唯讀 model_ie_row_actual 全表'])),
             ('③ 現查母體定義有沒有扣掉那 6 列', P if (r3['cell_compare 扣 C-995 那 6 列(KOU)'] and r3['_c901_screen 扣 C-995 那 6 列(KOU)'] and cmp_['條一扣除格數'] == 6) else F,
              J(r3, '今天 compare 條一扣除格數', cmp_['條一扣除格數']))]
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
    d1['pure']['35-2 ②']['LogonType'] = 'S4U'
    cases.append(('R1 LogonType 改 S4U ⇒ 68 ② 不合翻過', sub(base, 68, 1) == F and sub(judge(d1), 68, 1) == P))
    d2 = copy.deepcopy(D)
    d2['pure']['第35部 ①']['5140 唯讀 model_ie_post_value 列數'] = 0
    cases.append(('R2 post_value 改 0 ⇒ 67 ① 不合翻過', sub(base, 67, 0) == F and sub(judge(d2), 67, 0) == P))
    d3 = copy.deepcopy(D)
    d3['pure']['33-2 ③ 反查實作']['處數'] = 2
    cases.append(('R3 反查處數改 2 ⇒ 65 ③ 不合翻過', sub(base, 65, 2) == F and sub(judge(d3), 65, 2) == P))
    d4 = copy.deepcopy(D)
    d4['ui']['33-2 ② 壞樹 repro']['落檔']['小結']['不合'] = 0
    d4['ui']['33-2 ② 壞樹 repro']['rc'] = 0
    cases.append(('R4 壞樹小結改 不合 0 ⇒ 65 ② 過翻不合', sub(base, 65, 1) == P and sub(judge(d4), 65, 1) == F))
    d5 = copy.deepcopy(D)
    d5['ui']['36-6 ② 前後整庫錨']['A 面對不上的表'] = []
    d5['ui']['36-6 ② 前後整庫錨']['B 面不同的計數器'] = []
    cases.append(('R5 activity_log 拿掉 ⇒ 71 ② 不合翻過', sub(base, 71, 1) == F and sub(judge(d5), 71, 1) == P))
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
    assert sorted(o) == list(range(61, 76)), sorted(o)
    assert all(ok for _, ok in sc), sc
    jp = os.path.join(OUTD, '第05批_結果.jsonl')
    if os.path.exists(jp):
        os.remove(jp)
    tally = {}
    with io.open(jp, 'a', encoding='utf-8') as fo:
        for n in range(61, 76):
            it = [x for x in LIST['items'] if int(x['n']) == n][0]
            v = verdict(o[n])
            tally[v] = tally.get(v, 0) + 1
            fo.write(json.dumps({'n': n, 'id': it['id'], 'line': int(it['line']), '判定': v, '子項': {k: [vv, g] for k, vv, g in o[n]},
                                 '量表落檔': '沙盒 p225\\b05\\b05_<seed|api|ui|pure>.json(tools\\pending_225_b05_probe.py)',
                                 '自立驗收欄': '執行端自立' in it['acc'], 'HEAD': R.head(), 'git HEAD': GITHEAD, '日期': DAY}, ensure_ascii=False) + '\n')
    print('寫入', jp, tally)
    return 0


if __name__ == '__main__':
    sys.exit(main())
