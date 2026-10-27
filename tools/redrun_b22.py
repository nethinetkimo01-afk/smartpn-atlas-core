# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 22 批(第 211~220 條;SPEC §16-2 ~ §19-2)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  211 §16-2       :驗收方式欄逐字自寫 j211(母體 =【那一份工單】,驗收欄沒指名哪一份 ⇒ 照實記量不到)。
  212 §16-3       :驗收方式欄逐字自寫 j212(母體 =【這一圈】的步驟,驗收欄沒指名 ⇒ 照實記量不到)。
  213 §16-4       :借 acc_032_recheck_b08 seg07(⑦ 對照組:B8.flat 換成清掉一條案例字面的那一支 / B8.CASES 只留三條)。
  214 §16-5       :借 b08 seg09(四個子項都量不到)。
  215 §16-7       :驗收方式欄逐字自寫 j215(10_SPEC 16-7 那張表記憶體複本;① ② ⑤ 量表本身,③ ④ 量不到)。
  216 §16-8       :驗收方式欄逐字自寫 j216(三列各自的對象 —— 哪一支排程 / 哪一份落檔 / 哪一份日誌 —— 驗收欄沒指名 ⇒ 照實記量不到)。
  217 §第十七部   :驗收方式欄逐字自寫 j217(同 216,三型都量不到)。
  218 §17-1       :借 b08 seg10(00_索引 複本夾換 B8.DC;b08_gates.json 本輪重量(heavy 類 4)後深拷貝改一處,判【三層過】那一步照 probe 原式重算)。
  219 §19-1       :借 b08 seg11(app.py / ie_list.html / review_queue.html 小樹複本換 B8.ROOT;database.py 小樹複本換寫入判準的 base;10_SPEC 複本換 B4.SPEC;c825 頁落檔深拷貝)。
  220 §19-2       :借 b08 seg12(小樹複本 / b08_scan.json 本輪重量後深拷貝 / 量表參數)。
用法:python tools\\redrun_b22.py [--seg N ...] [--redo]
"""
import io
import json
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b08 as B8            # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
BOX = os.path.join(R.BOX, 'b22')
B8_NEED0, B8_C825_0, B8_FLAT0 = B8.need, B8.c825_pages, B8.flat


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def pf(ok):
    return P if ok else F


def rdn(p):
    return R.rd(p).replace('\r\n', '\n')


def run_s(g):
    """R.run,但實得一律轉成字串(借來的量表有幾項實得是 dict / list,R.dao 要切片)。"""
    def g2():
        subs, note = g()
        return [(s[0], s[1], s[2] if isinstance(s[2], str) else J(s[2])) for s in subs], note
    return R.run(g2)


def go(gauge, rows):
    """rows = [(道名, mk 或 原因字串, 指定子項(1 起))];mk() -> (破壞後的量測函式, 造上去的描述),造不上去 raise AssertionError。"""
    base = run_s(gauge)
    out = []
    for name, mk, idx in rows:
        i0 = [i - 1 for i in idx]
        if isinstance(mk, str):
            out.append(R.cant(name, '', mk))
            continue
        if base[0] is None:
            out.append(R.cant(name, '', '基線量測程式例外:%s' % base[1]))
            continue
        if any(i >= len(base[0]) or base[0][i][1] != P for i in i0):
            bad = [(i + 1, base[0][i][1] if i < len(base[0]) else '沒有') for i in i0]
            out.append(R.cant(name, '', '基線本身不過,翻紅無從區分(基線子項 %s;實得 %s)' % (bad, [str(base[0][i][2])[:300] for i in i0 if i < len(base[0])])))
            continue
        try:
            g, made = mk()
        except AssertionError as e:
            out.append(R.cant(name, '', str(e)))
            continue
        br = run_s(g)
        out.append(R.dao(name, 'x', base, br, i0, made))
    return out, base


def g0(gauge):
    return lambda: (gauge({'spec': rdn(R.SPEC)}), '')


# ───────────── 211 · §16-2 ─────────────
WHY211 = '母體 =【那一份工單上的每一步】(16-2 驗收 ① 逐字),驗收欄沒指名是哪一份工單 ⇒ 母體指不到、量不到'


def j211(c):
    return [
        ('① 那一份工單每一步 P / A / D / R / X 五格齊 ⇒ 5 × N 格;缺格逐步逐格列出', X, WHY211),
        ('② D 格接得回 16-1 那把尺(一條指令 + 一個可比對輸出兩樣都在),不另立第二把', X, '母體跟 ① 同一份工單 ⇒ 量不到'),
        ('③ X 格不得是【等 Jim】/【停下來】(16-7 那兩種除外)', X, '母體跟 ① 同一份工單 ⇒ 量不到'),
        ('④ 對照組:某一步 R 段拿掉 ⇒ 那一步翻不合,按段名比不按個數', X, '① 本身量不到 ⇒ 對照組無從比'),
    ]


def seg01():
    G = j211
    rows = [
        ('④ 沙盒工單複本把某一步的 R 段拿掉 ⇒ 那一步必須翻不合', '基線本身量不到(子項 ④ 跑不了:%s)' % WHY211, [4]),
        ('④ 再把 R 段改名成別的段名但總段數補回 5 ⇒ 按段名比必紅、按個數比量不到 ⇒ 必判尺只數了段數', '同上(子項 ④ 跑不了)', [4]),
        ('① 讓某一步 P / A / D / R / X 任一格空 ⇒ 那一步必紅、且要寫出哪一步缺哪一格', '基線本身量不到(子項 ① 跑不了:%s)' % WHY211, [1]),
        ('① 只寫總數 ⇒ 必判不合', '同上(子項 ① 跑不了)', [1]),
        ('② 讓 D 格只有指令、沒有可比對輸出 ⇒ 接 16-1 那把尺必紅', '基線本身量不到(子項 ② 跑不了:母體同 ①)', [2]),
        ('② 另立第二把尺量 D ⇒ 必判不合', '同上(子項 ② 跑不了)', [2]),
        ('③ 把某一步 X 格寫成【等 Jim】或【停下來】(不是 16-7 那兩種)⇒ 必紅', '基線本身量不到(子項 ③ 跑不了:母體同 ①)', [3]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j211(驗收欄的母體【那一份工單】沒指名;照實記量不到,沒有替它補母體)'


# ───────────── 212 · §16-3 ─────────────
WHY212 = '母體 =【這一圈】哪幾個步驟屬於哪一型(16-3 驗收 ④ 逐字【這一圈哪幾列量不到(例:沒有那一型的步驟可跑)】),驗收欄沒指名是哪一圈、哪些步驟 ⇒ 母體指不到、量不到'


def j212(c):
    return [
        ('① D 欄逐列跑(加欄位四個數字 / 改公式完整精度 / 加閘 + 對照組 200 / 接前端鈕三個 / 資料層六個數字 / 版面寬度全等)', X, WHY212),
        ('② R 欄 6 案各真的下那一刀、各真的翻紅', X, '要下刀的對象(哪一步的那一欄 / 那一道閘 / 那一顆鈕)同 ① 母體 ⇒ 量不到'),
        ('③ 每一案只翻它自己那一列;一個字不改那一案翻 0 列', X, '② 本身量不到 ⇒ 無從比'),
        ('④ 六列是母體,量不到的逐列寫【量不到】與為什麼,不併進命中 0', X, '六列逐列都量不到(理由同 ①);【這一圈】沒指名 ⇒ 這一項自己也無從判過'),
    ]


def seg02():
    G = j212
    W = '基線本身量不到(子項 %s 跑不了:' + WHY212 + ')'
    rows = [
        ('② 6 案逐案真的下刀(移除該欄 / 改回舊公式 / 抽掉閘 / 抽掉接線 / 只複製一張表 / 改回 auto)⇒ 各自那一列必紅', W % '②', [2]),
        ('② 任一案沒翻 ⇒ 先查破壞下成功沒有,不得寫【那一列恆綠】', '同上(子項 ② 跑不了)', [2]),
        ('③ 每一案翻了別列 ⇒ 必判破壞下歪了', W % '③', [3]),
        ('③ 一個字不改那一案翻 > 0 列 ⇒ 必判恆紅', '同上(子項 ③ 跑不了)', [3]),
        ('① 加欄位只量 PRAGMA 不量填 / 存 / 重載 ⇒ 必判四個數字缺三', W % '①', [1]),
        ('① 改公式拿取整後的值比 ⇒ 必判精度層沒比', '同上(子項 ① 跑不了)', [1]),
        ('① 加閘缺對照組 200 ⇒ 必判不算數', '同上(子項 ① 跑不了)', [1]),
        ('① 接前端鈕只量節點數 ⇒ 必判三個缺二', '同上(子項 ① 跑不了)', [1]),
        ('① 資料層六個數字少一個 ⇒ 必紅', '同上(子項 ① 跑不了)', [1]),
        ('① 版面寬度差 1px 或 scrollWidth > clientWidth ⇒ 必紅', '同上(子項 ① 跑不了)', [1]),
        ('④ 把量不到的列併進命中 0 ⇒ 必判不合', W % '④', [4]),
        ('④ 只挑幾列代表 ⇒ 必判不合', '同上(子項 ④ 跑不了)', [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j212(驗收欄的母體【這一圈的步驟】沒指名;照實記量不到)'


# ───────────── 213 · §16-4 ─────────────
def seg03():
    fn = B8.seg07

    def mk_clear():
        k = B8.CASES[0][1][0]           # 鐵則 1 案例的第一個字面(L1337)

        def g():
            with R.swap(B8, flat=lambda s: B8_FLAT0(s).replace(k, '')):
                return fn()
        return g, 'DC 版本線 .md 讀進來之後(B8.flat 那一步)把鐵則 1 翻車案例的字面「%s」整個清掉(案例那一格清空)' % k

    def mk_pick():
        g = R.patched(fn, [("found = [no for no in res if res[no]]", "found = [no for no in res if res[no]][:3]      # B22:只挑三條代表")])
        return g, '量表參數:⑦ 撈得到的案例只取前三條代表(六條照量,⑦ 只看三條)'
    rows = [
        ('⑦ 沙盒把某一條的翻車案例那一格清掉 ⇒ 那一條必須翻不合', mk_clear, [7]),
        ('⑦ 只挑幾條代表 ⇒ 必判不是 6 之 6', mk_pick, [7]),
        ('① 讓一刀的落檔行號與 sha 分兩趟取 ⇒ 支數 ≠ 0 必紅', '基線本身量不到(子項 ① = 跑不了:「本圈」是哪一圈、每一刀的落檔在哪,驗收欄沒寫明)', [1]),
        ('② 沙盒讓突變錨點 count == 1 但落在另一節 ⇒ 只 assert count 量不到、再 assert 落點必紅', '基線本身量不到(子項 ② = 跑不了:同 ①)', [2]),
        ('③ 讓掃 HTML 那一族任一支改走 grep,並在被掃檔放一個 NUL ⇒ 被靜默跳過 ⇒ 必紅', '基線本身量不到(子項 ③ = 跑不了:同 ①)', [3]),
        ('④ 讓一條【該擋的擋住了】只有 403 沒有對照組 200 ⇒ 配不出來的條數 ≠ 0 必紅', '基線本身量不到(子項 ④ = 跑不了:同 ①)', [4]),
        ('⑤ 紅向報【不如預期】時改到產品碼 1 次 ⇒ 次數 ≠ 0 必紅', '基線本身量不到(子項 ⑤ = 跑不了:同 ①)', [5]),
        ('⑥ 讓一根尺沒先印 repr() 就下判 ⇒ 必紅', '基線本身量不到(子項 ⑥ = 跑不了:同 ①)', [6]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg07 判法(⑦ 對照組:B8.flat 換成多清一個案例字面的版本 / B8.CASES 參數)'


# ───────────── 214 · §16-5 ─────────────
def seg04():
    fn = B8.seg09
    W = '基線本身量不到(子項 %s = 跑不了:「同一份輸入」/ 要剝的是哪一支靜態掃描的判準,驗收欄沒寫明)'
    rows = [
        ('② 沙盒讓對尺讀不到輸入(恆回 0)⇒ 錯尺 > 0、對尺 0 分不出尺死了與真的沒有 ⇒ 只跑對尺必判不算數', W % '②', [2]),
        ('② 在輸入裡真的加一次 git 子命令呼叫 ⇒ 對尺必須翻成 > 0', W % '②', [2]),
        ('① 把那一句【刻意不用 git】的說明從輸入拿掉 ⇒ 錯尺命中掉成 0 ⇒ 必判量不到它咬的是那一句', W % '①', [1]),
        ('③ 讓剝註解那一步不生效 ⇒ 剝前剝後兩個命中數相同 ⇒ 必紅', W % '③', [3]),
        ('③ 只給剝完那一個數 ⇒ 必判不算數', W % '③', [3]),
        ('④ 造一次 git 呼叫逾時、一次被自己擋停 ⇒ 兩種都讀成 0 ⇒ 必紅', W % '④', [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg09 判法(四個子項都量不到)'


# ───────────── 215 · §16-7 ─────────────
H167 = r'^## 16-7 '


def t167(S):
    """16-7 那一節的表:回 (標題那一行, [(列號, 最後那一欄的字(去 **))])。"""
    lines = S.split('\n')
    rows = []
    for ln in lines:
        m = re.match(r'^\|\s*\**(\d+)\**\s*\|', ln)
        if m:
            cells = [x.strip() for x in ln.strip().strip('|').split('|')]
            rows.append((int(m.group(1)), cells[-1].replace('**', '').replace('★', '').strip()))      # ★ / ** 是強調符號,不算字(同 B8.flat)
    return lines[0], rows


def judge167(rows):
    bad = []
    for n, last in rows:
        if 1 <= n <= 8:
            okk = last.startswith('不停')
        elif n == 9:
            okk = last == '結束'
        elif n == 10:
            okk = last.startswith('停') and '唯一' in last
        else:
            okk = False
        if not okk:
            bad.append((n, last))
    return len(rows) == 10 and [n for n, _ in rows] == list(range(1, 11)) and not bad, bad


def j215(c):
    S = c['spec']
    sp = R.sec_span(S, H167)
    if not sp:
        raise RuntimeError('10_SPEC 找不到 16-7 那一節')
    sec = S[sp[0]:sp[1]]
    title, rows = t167(sec)
    s = []
    ok1, bad = judge167(rows)
    s.append(('① 那一欄逐列現查:第 1~8 列【不停】· 第 9 列【結束】· 第 10 列【停(唯一)】⇒ 10 之 10;對不上逐列列出', pf(ok1),
              J('列數', len(rows), '對不上的列', bad, '逐列', rows)))
    stops = [n for n, last in rows if not last.startswith('不停')]
    t_ok = '只有兩種可以停' in title.replace('★', '').replace('**', '')
    s.append(('② 標題【只有兩種可以停】與表對得上:會停的列數恰 2(第 9 結束 + 第 10 停)', pf(t_ok and len(stops) == 2),
              J('標題', title, '標題含【只有兩種可以停】', t_ok, '會停的列', stops) + ('' if (t_ok and len(stops) == 2) else ' ⇒ 標題與表打架,要開 07_GAP(本量表只報,不改任何一邊)')))
    s.append(('③ 本圈 SESSION 上因第 1~8 列情況而停的紀錄 = 0;第 1 / 2 / 8 列寫進問題檔的則數撈得到', X,
              '【本圈】是哪一圈、SESSION 檔與那一份問題檔(JIM_QUESTIONS.md)是哪一份,驗收欄沒指名 ⇒ 母體指不到、量不到'))
    s.append(('④ 第 9 列活性:本圈開場真的量過兩個 session 搶同一棵樹(問 CommandLine,不問 pid),實得支數落檔', X,
              '【本圈開場】那一次量測的落檔在哪,驗收欄沒指名 ⇒ 量不到'))
    ctl = [(n, ('停' if n == 4 else last)) for n, last in rows]
    ok5, bad5 = judge167(ctl)
    s.append(('⑤ 對照組:第 4 列那一格改成【停】⇒ ① 必須翻不合(按那一欄的字比,不是數列數)', pf(ok1 and not ok5),
              J('改後 ① 判', ok5, '改後對不上的列', bad5)))
    return s


def row_edit(n, new_last=None, title=None):
    """10_SPEC 16-7 節記憶體複本:第 n 列最後一欄換成 new_last;或標題換成 title。"""
    def e(S):
        a, b = R.sec_span(S, H167)
        sec = S[a:b]
        lines = sec.split('\n')
        if title is not None:
            assert '只有兩種可以停' in lines[0]
            lines[0] = lines[0].replace('只有兩種可以停', title)
            return S[:a] + '\n'.join(lines) + S[b:], '16-7 標題【只有兩種可以停】→【%s】' % title
        hit = [i for i, ln in enumerate(lines) if re.match(r'^\|\s*\**%d\**\s*\|' % n, ln)]
        if len(hit) != 1:
            raise AssertionError('破壞造不上去:16-7 表上第 %d 列 %d 行' % (n, len(hit)))
        ln = lines[hit[0]]
        cells = ln.rstrip().rstrip('|').split('|')
        old = cells[-1]
        cells[-1] = ' **%s** ' % new_last
        lines[hit[0]] = '|'.join(cells) + '|'
        if lines[hit[0]] == ln:
            raise AssertionError('破壞造不上去:第 %d 列沒變' % n)
        return S[:a] + '\n'.join(lines) + S[b:], '第 %d 列最後一欄「%s」→「%s」' % (n, old.strip(), new_last)
    return e


def spec_mk(gauge, *edits):
    def mk():
        S0 = rdn(R.SPEC)
        S = S0
        made = []
        for e in edits:
            S, m = e(S)
            made.append(m)
        assert S != S0
        return (lambda: (gauge({'spec': S}), '')), '10_SPEC 記憶體複本(16-7 節內):' + ';'.join(made)
    return mk


def seg05():
    G = j215
    rows = [
        ('⑤ 沙盒把第 4 列(紅向不過)那一格改成【停】⇒ 必須翻不合', spec_mk(G, row_edit(4, '停')), [1]),
        ('⑤ 再把第 9 列改成【不停】讓會停的列數仍是 2 ⇒ 只數列數量不到 ⇒ 必判要按那一欄的字比', spec_mk(G, row_edit(4, '停'), row_edit(9, '不停')), [1]),
        ('① 任一列最後一欄改一個字 ⇒ 10 之 10 少一格必紅、且要列出是哪一列', spec_mk(G, row_edit(6, '會停')), [1]),
        ('② 沙盒讓會停的列數變 3 ⇒ 必紅、且要開 07_GAP', spec_mk(G, row_edit(7, '停')), [2]),
        ('② 改標題去對上表 ⇒ 必判不合', spec_mk(G, row_edit(7, '停'), row_edit(0, title='只有三種可以停')), [2]),
        ('③ 沙盒 SESSION 複本加一筆【因第 1~8 列情況而停】⇒ 應 0 處必紅', '基線本身量不到(子項 ③ 跑不了:【本圈】SESSION 檔沒指名)', [3]),
        ('③ 拿掉第 1 / 2 / 8 列任一則問題檔紀錄 ⇒ 寫了幾則對不上 ⇒ 必紅', '同上(子項 ③ 跑不了)', [3]),
        ('④ 拿 pid 判兩個 session 而不問 CommandLine ⇒ 必判尺選錯', '基線本身量不到(子項 ④ 跑不了:本圈開場量測落檔沒指名)', [4]),
        ('④ 沒量開場活性 ⇒ 必判第 9 列等於沒驗', '同上(子項 ④ 跑不了)', [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j215(10_SPEC 16-7 節記憶體複本;表列取行首 | N |、最後一欄去 ** 比字;② 標題錨【只有兩種可以停】;③ ④ 母體沒指名照實記量不到)'


# ───────────── 216 · §16-8 ─────────────
WHY216 = '驗收欄三列各自的對象 —— 哪一支排程(Last Result 那一支)/ 哪一支工具的落檔(執行 0 條、拒絕 0 條那一份)/ 哪一份日誌(時間戳那幾行)—— 驗收欄與 16-8 條文都沒指名 ⇒ 母體指不到、量不到'


def j216(c):
    return [
        ('① 排程【Last Result: 0】但日誌沒多一行 ⇒ 判不過(判準 = 日誌真的多一行)', X, WHY216),
        ('② 讀到 0 條可執行、0 條拒絕 ⇒ 出紅燈', X, WHY216),
        ('③ 時間戳擠在同一兩秒 ⇒ 判不過(判準 = 間隔遞增)', X, WHY216 + ';【間隔合理】的數值條文沒寫,驗收欄已列要 Jim 裁,不猜門檻'),
    ]


def seg06():
    G = j216
    rows = [
        ('① 沙盒讓排程回【Last Result: 0】但日誌沒多一行 ⇒ 只看 Last Result 會印綠 ⇒ 必判尺讀錯對象、改看日誌多一行', '基線本身量不到(子項 ① 跑不了:%s)' % WHY216, [1]),
        ('② 沙盒餵 0 條可執行、0 條拒絕 ⇒ 必須出紅燈;出綠燈 ⇒ 必判不合', '基線本身量不到(子項 ② 跑不了:同 ①)', [2]),
        ('③ 讓時間戳擠在同一兩秒 ⇒ 間隔不遞增 ⇒ 必紅', '基線本身量不到(子項 ③ 跑不了:同 ①)', [3]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j216(三列的對象驗收欄沒指名;照實記量不到。紅向欄逐字【間隔合理的數值條文沒寫 ⇒ 本行不替它造破壞、不猜門檻】照辦,不列成一道)'


# ───────────── 217 · §第十七部 ─────────────
WHY217 = '三型各自要拿【防法】當尺去跑的那一份落檔 —— 哪一支排程的日誌 / 哪一支工具那一趟的落檔(紅燈欄)/ 哪一份時間戳 —— 驗收欄沒指名(④ 自己也寫【例:沒有那一型的落檔可跑】)⇒ 母體指不到、量不到'


def j217(c):
    return [
        ('① 第 1 型:刀前行數 / 刀後行數兩個數字,差 >= 1', X, WHY217),
        ('② 第 2 型:造一趟【執行 0 / 拒絕 0】⇒ 那一份落檔紅燈欄不得是【無】', X, WHY217),
        ('③ 第 3 型:逐筆算差 ⇒ 遞增且每一筆差 > 0', X, WHY217),
        ('④ 三型是母體,量不到的據實寫;三型各配一個對照組(正常那一趟翻 0)', X, '三型都量不到(理由同 ①)⇒ 對照組無從跑;量不到照實列(不併進命中 0)'),
    ]


def seg07():
    G = j217
    W = '基線本身量不到(子項 %s 跑不了:' + WHY217 + ')'
    rows = [
        ('① 沙盒讓排程回【Last Result: 0】但日誌刀前刀後行數相同 ⇒ 差 < 1 ⇒ ① 必紅', W % '①', [1]),
        ('① 判準若只看 Last Result 印綠 ⇒ 必判就是這一型的病', '同上(子項 ① 跑不了)', [1]),
        ('② 沙盒造一趟【執行 0 / 拒絕 0】⇒ 落檔紅燈欄寫【無】⇒ ② 必紅', W % '②', [2]),
        ('③ 沙盒讓兩筆時間戳相同(差 = 0)或倒退 ⇒ ③ 必紅', W % '③', [3]),
        ('③ 只判時間戳在不在 ⇒ 必判量不到補寫', '同上(子項 ③ 跑不了)', [3]),
        ('④ 三型各跑一趟正常對照組 ⇒ 各自必須翻 0,翻 > 0 ⇒ 必判那把尺恆紅', W % '④', [4]),
        ('④ 某一型沒有落檔可跑卻併進命中 0 ⇒ 必判不合', '同上(子項 ④ 跑不了)', [4]),
        ('④ 只挑一型代表 ⇒ 必判不是 3 之 3', '同上(子項 ④ 跑不了)', [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j217(三型的落檔驗收欄沒指名;照實記量不到)'


# ───────────── 共用:b08 量測落檔深拷貝 / 小樹複本 / 10_SPEC 複本 ─────────────
B8_FN = [None]


def b8_go(fn, rows):
    B8_FN[0] = fn
    return go(fn, rows)


def b8_need(name, edit):
    def mk():
        d = json.loads(json.dumps(B8_NEED0(name)))
        made = edit(d)

        def g():
            with R.swap(B8, need=lambda n: d if n == name else B8_NEED0(n), jbox=lambda n: d if n == name else B8.__dict__['_jbox0'](n)):
                return B8_FN[0]()
        return g, '量測落檔 %s 深拷貝:%s' % (name, made)
    return mk


B8._jbox0 = B8.jbox
MINI = ('flask_backend/app.py', 'flask_backend/database.py', 'ie_list.html', 'review_queue.html')


def mini_root(tag, edits):
    """產品樹小複本(只拷 MINI 四支,從工作樹讀 = HEAD 內容);edits = [(相對路徑, old, new, 次數)]。"""
    d = os.path.join(BOX, 'root_%s' % tag)
    if os.path.isdir(d):
        R.rmtree(d)
    for f in MINI:
        R.wr(os.path.join(d, f), R.rd(os.path.join(R.ROOT, f)))
    made = []
    for f, old, new, cnt in edits:
        o, n = R.edit(os.path.join(d, f), old, new, cnt)
        made.append('%s:「%s」→「%s」' % (f, o[:80], n[:80]))
    return d, ';'.join(made)


def root_mk(tag, edits):
    def mk():
        d, made = mini_root(tag, edits)

        def g():
            with R.swap(B8, ROOT=d):
                return B8_FN[0]()
        return g, '產品樹小複本(app.py / database.py / ie_list.html / review_queue.html)換 B8.ROOT:' + made
    return mk


def spec8_mk(tag, edit, what):
    def mk():
        s = rdn(B8.B4.SPEC)
        s2 = edit(s)
        if s2 == s:
            raise AssertionError('破壞造不上去:10_SPEC 複本沒變(%s)' % what)
        p = os.path.join(BOX, 'spec_%s.md' % tag)
        R.wr(p, s2)

        def g():
            with R.swap(B8.B4, SPEC=p):
                return B8_FN[0]()
        return g, '10_SPEC 複本(換 B4.SPEC):' + what
    return mk


def gauge_mk(fn, pairs, what, extra=None):
    def mk():
        g = R.patched(fn, pairs)
        if extra:
            for k, v in extra.items():
                setattr(B8, k, v)
        return g, '量表參數:%s' % what
    return mk


# ───────────── 218 · §17-1 ─────────────
IDX_RE = r'(?<![\d-])15-3(?![\d])'


def mini_dc_idx():
    d = os.path.join(BOX, 'dc_s218')
    if os.path.isdir(d):
        R.rmtree(d)
    s = R.rd(os.path.join(DC, '1_規格', '00_索引.md'))
    s2, n = re.subn(IDX_RE, '一五之三(B22 刪)', s)
    if n < 1:
        raise AssertionError('破壞造不上去:00_索引.md 上「15-3」0 處')
    R.wr(os.path.join(d, '1_規格', '00_索引.md'), s2)
    return d, n


def recalc7(g7):
    """照 acc_032_recheck_b08_probe.gates 第 7 關原式重算【三層過】(probe 原式:sum(entry)==0 and not fill_data and API 全在 403/405/409 and fp0 == fp1)。"""
    t = g7['三層']
    entry, fill, api, same = t['入口節點數'], t['可填格(扣 #stage-sel)'], t['API'], t['DB 前後相同']
    g7['三層過'] = (sum(entry.values()) == 0 and not fill and all(v in (403, 405, 409) for v in api.values()) and same)
    g7['過'] = g7['三層過']


def e_entry1(d):
    g7 = d['關']['7']
    k = sorted(g7['三層']['入口節點數'])[0]
    g7['三層']['入口節點數'][k] = 1
    recalc7(g7)
    return '第 7 關 viewer 入口節點數 %s 0 → 1(三層過照 probe 原式重算 = %s)' % (k, g7['三層過'])


def e_api200(d):
    g7 = d['關']['7']
    k = sorted(g7['三層']['API'])[0]
    g7['三層']['API'][k] = 200
    recalc7(g7)
    return '第 7 關 viewer 直呼 %s 回 200(三層過照 probe 原式重算 = %s)' % (k, g7['三層過'])


def e_dbw(d):
    g7 = d['關']['7']
    g7['三層']['DB 前後相同'] = False
    recalc7(g7)
    return '第 7 關 API 照樣 403 但 DB 前後不同(三層過照 probe 原式重算 = %s)' % g7['三層過']


def e_noshot(d):
    for k in sorted(d['關']):
        v = d['關'][k]
        if v.get('過') and k != '7':
            v.pop('截圖', None)
            v['摘要'] = {'只跑 API': True}
            return '第 %s 關拿掉截圖、摘要換成只有【只跑 API】(過 那一格照落檔不動)' % k
    raise AssertionError('破壞造不上去:沒有第 7 關以外過的關')


def e_drop_gate(d):
    k = sorted(d['關'])[2]
    d['關'].pop(k)
    return '第 %s 關整筆拿掉(沒走),【沒走】那一格不寫(只剩走過幾關)' % k


def e_drop_gate_done(d):
    k = sorted(d['關'])[2]
    d['關'].pop(k)
    d['沒走'] = list(d.get('沒走') or []) + ['第 %s 關已走完' % k]
    return '第 %s 關整筆拿掉,【沒走】那一格用完成式寫「第 %s 關已走完」' % (k, k)


def seg08():
    fn = B8.seg10
    GT = 'b08_gates.json'

    def mk_idx():
        d, n = mini_dc_idx()

        def g():
            with R.swap(B8, DC=d):
                return fn()
        return g, 'DC 複本夾(只放 1_規格\\00_索引.md),索引上「15-3」%d 處全改成「一五之三(B22 刪)」' % n
    rows = [
        ('① 沙盒 00_索引.md 複本刪掉驗收列的任一個節次(15-3)⇒ 那一格必須被列成規格缺、且寫出是哪一格', mk_idx, [1]),
        ('① 只寫總數 ⇒ 必判不合', '量表 ① 寫死列出撈不到的節次名單,沒有【只寫總數】那一條路可破 ⇒ 造不上去', [1]),
        ('② 某一關只跑 API 通、沒有截圖與實得數字 ⇒ 必判那一關等於沒驗', b8_need(GT, e_noshot), [2]),
        ('② 元素存在但按了畫面不變 ⇒ 必紅', '量表 ② 只讀 probe 落檔各關的【過】;【按了畫面有變】是 probe 在各關裡各自量的(沒有一格統一叫【畫面有變】可改)⇒ 要拿破壞過的樹重跑 b08 gates 瀏覽器量測,本輪沒跑這一趟', [2]),
        ('③ 沙盒讓 viewer 有一個可改入口節點數 = 1 ⇒ 必紅', b8_need(GT, e_entry1), [3]),
        ('③ 讓 API 回 200 ⇒ 必紅', b8_need(GT, e_api200), [3]),
        ('③ 回 403 但 DB 被寫進 1 格 ⇒ 回頭查 DB 必紅', b8_need(GT, e_dbw), [3]),
        ('③ 只量【看不到】⇒ 必判過的是乙口徑', '量表 ③ 寫死三層一起判(入口節點數 + API + DB),沒有【只量看不到】那一條路可破 ⇒ 造不上去', [3]),
        ('④ 有一關沒走卻只寫走過幾關 ⇒ 必判不合', b8_need(GT, e_drop_gate), [4]),
        ('④ 用完成式寫沒走的那一關 ⇒ 必判不合', b8_need(GT, e_drop_gate_done), [4]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg10 判法(00_索引 複本夾換 B8.DC;b08_gates.json 本輪重量後深拷貝改一處,第 7 關【三層過】照 probe 原式重算)'


# ───────────── 219 · §19-1 ─────────────
def c825_edit(edit):
    def mk():
        sc, pg = B8_C825_0()
        pg2 = json.loads(json.dumps(pg))
        made = edit(pg2)

        def g():
            with R.swap(B8, c825_pages=lambda: (sc, pg2)):
                return B8_FN[0]()
        return g, 'C-825 頁落檔(b08_c825_pages.json)深拷貝:%s' % made
    return mk


def e_matrix_read(pg):
    for p in pg['pages']:
        if '/ie/matrix' in p['paths']:
            p['apis'] = list(p.get('apis') or []) + [{'rows': [{'route': '/api/b22_假讀舊表', 'tainted': True}]}]
            return '/ie/matrix 那一頁多一支讀舊表的 API(/api/b22_假讀舊表 tainted)'
    raise AssertionError('破壞造不上去:C-825 頁落檔裡沒有 /ie/matrix')


def wbase_mk():
    def mk():
        d = os.path.join(BOX, 'wbase_s219')
        if os.path.isdir(d):
            R.rmtree(d)
        for f in ('flask_backend/app.py', 'flask_backend/database.py'):
            R.wr(os.path.join(d, f), R.rd(os.path.join(B8.BOX, 'b08_tree_' + B8.head(), f)))
        p = os.path.join(d, 'flask_backend', 'app.py')
        s = R.rd(p)
        m = re.search(r"(?m)^@app\.route\('/ie/cutting'\)\r?\n(?:@[^\n]*\n)*def (\w+)\(\):\r?\n", s)
        if not m:
            raise AssertionError('破壞造不上去:app.py 找不到 /ie/cutting 那一支')
        api = re.search(r"(?m)^@app\.route\('(/api/ie/cutting[^']*)'[^\n]*\)\r?\n(?:@[^\n]*\n)*def (\w+)\(", s)
        if not api:
            raise AssertionError('破壞造不上去:app.py 找不到 /api/ie/cutting… 那一支')
        k = s.index('\n', api.end()) + 1
        s2 = s[:k] + "    _b22 = 'UPDATE ie_process SET seq = seq'      # B22 破壞:多一處裸 ie_process 寫入\n" + s[k:]
        R.wr(p, s2)
        sc0, pg0 = B8_C825_0()
        hit = [x['paths'] for x in pg0['pages'] for a in x.get('apis') or [] for r in a.get('rows') or [] if r.get('route') == api.group(1)]
        if not hit:
            raise AssertionError('破壞造不上去:%s 不在任何一頁的 API 清單上(加了也不會算進哪一頁)' % api.group(1))
        g = R.patched(B8.seg11, [("base = os.path.join(BOX, 'b08_tree_' + head())", "base = B22_WBASE")])
        B8.B22_WBASE = d
        return g, '寫入判準讀的樹換成小複本(app.py / database.py),app.py %s(def %s)那一支開頭加一行字串常數「UPDATE ie_process SET seq = seq」;那一支被這幾頁叫到 %s' % (api.group(1), api.group(2), hit[:3])
    return mk


def seg09():
    fn = B8.seg11
    pc_rd = R.patched(B8.page_counts, [("'寫舊表': len(routes & wset)", "'寫舊表': len(rr)")])

    def mk_swap_rw():
        def g():
            with R.swap(B8, page_counts=pc_rd):
                return fn()
        return g, '量表參數:page_counts 的【寫舊表】改拿【讀舊表】那一份名單算(拿一個數字頂替另一個)'

    def strip_row(s):
        lines = s.split('\n')
        hit = [i for i, ln in enumerate(lines) if ln.startswith('| `/ie/matrix` |')]
        if len(hit) != 1:
            raise AssertionError('破壞造不上去:19-1 表上 /ie/matrix 那一列 %d 行' % len(hit))
        del lines[hit[0]]
        return '\n'.join(lines)

    def sec_repl(code, old, new):
        def e(s):
            t = B8.sect_tree(code).replace('\r\n', '\n')      # 跟借來的量表 ⑤ 同一支定位(sect_tree:含子節、``` 區塊裡的 ### 不算)
            if not t or s.count(t) != 1:
                raise AssertionError('破壞造不上去:10_SPEC 找不到 %s(或那一段不只一處)' % code)
            a = s.index(t)
            b = a + len(t)
            body = s[a:b]
            if old not in body:
                raise AssertionError('破壞造不上去:%s 節內沒有「%s」' % (code, old))
            return s[:a] + body.replace(old, new) + s[b:]
        return e
    rows = [
        ('③ 讓尺把【是舊路的頁】與【在讀舊表】量成同一個數 ⇒ 必判尺把兩個口徑混了', gauge_mk(fn, [("reading = [p for p in old_pages if (find(p).get('讀舊表') or 0) > 0]", "reading = list(old_pages)      # B22:兩個口徑混成一個")], '③ 在讀舊表的名單直接拿是舊路的頁那一份'), [3]),
        ('③ /ie/matrix 讀舊表量成 > 0 ⇒ 必紅', c825_edit(e_matrix_read), [3]),
        ('① 沙盒刪掉 7 條 route 任一條(/ie/matrix)⇒ 7 之 7 少一格必紅', root_mk('s219a', [('flask_backend/app.py', "@app.route('/ie/matrix')\n", "@app.route('/ie/matrix_b22')\n", 1)]), [1]),
        ('① 把那一列從表上拿掉 ⇒ 必判母體收窄', spec8_mk('s219b', strip_row, '19-1 表上 /ie/matrix 那一列整列刪掉'), [1]),
        ('② 沙盒在一頁多加一處裸 ie_process 寫入 ⇒【寫舊表】那一格 ≠ 表上數字必紅', wbase_mk(), [2]),
        ('② 拿【讀舊表】那一欄頂替【寫舊表】⇒ 必判不合', mk_swap_rw, [2]),
        ('④ 沙盒把 ie_list.html 的 /ie/reviews 改掉 ⇒ 命中 0 ⇒ 必判追記前提垮了', root_mk('s219d', [('ie_list.html', "location.href='/ie/reviews'", "location.href='/ie/reviews_b22'", None)]), [4]),
        ('⑤ 沙盒拿掉 8-4-8 把 /ie/reviews 當正式入口那一句 ⇒【仍然打架】必紅', spec8_mk('s219e', sec_repl('8-4-8', '/ie/reviews', '/ie/rev_b22'), '8-4-8 節內 /ie/reviews 全改 /ie/rev_b22'), [5]),
        ('⑤ 把它讀成【打完了】⇒ 必判不合', '量表 ⑤ 寫死量兩處逐字都還在,沒有【讀成打完了】那一條路可破 ⇒ 造不上去', [5]),
        ('⑥ 把 129 那一格併進 7 之 7 ⇒ 必判不合(要標【量不到 · 不碰 129】)', '基線本身量不到(子項 ⑥ = 跑不了:量不到 · 不碰 129)', [6]),
    ]
    # ④ 那一處次數照實數(ie_list.html 裡逐字 location.href='/ie/reviews' 幾處就換幾處)
    n4 = R.rd(os.path.join(R.ROOT, 'ie_list.html')).count("location.href='/ie/reviews'")
    rows[6] = (rows[6][0], root_mk('s219d', [('ie_list.html', "location.href='/ie/reviews'", "location.href='/ie/reviews_b22'", n4)]), rows[6][2])
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg11 判法(小樹複本換 B8.ROOT;寫入判準 base 換小複本;10_SPEC 複本換 B4.SPEC;C-825 頁落檔深拷貝;量表參數)'


# ───────────── 220 · §19-2 ─────────────
def e_blank_list(d):
    r = sorted(d['各角色'])[0]
    v = d['各角色'][r]['ie_list']
    if not v.get('rows'):
        raise AssertionError('破壞造不上去:%s 的 /ie-list 列數本來就 0' % r)
    n = v['rows']
    v['rows'] = 0
    return '%s 開 /ie-list 那一趟列數 %s → 0(route 在、頁是空白)' % (r, n)


def seg10():
    fn = B8.seg12
    inj = gauge_mk(fn, [(".stdout\n        cur = None", ".stdout + \"\\n+++ b/ie_b22.html\\n+<a href='/ie/reviews'>B22</a>\"\n        cur = None")],
                   '落款之後新加的 html/js 差異裡多一處 <a href=\'/ie/reviews\'>(ie_b22.html,新寫一行)')
    whole = gauge_mk(fn, [("base_c = subprocess.run(['git', 'rev-list', '-1', '--before=%s' % when, 'HEAD']",
                           "base_c = subprocess.run(['git', 'rev-list', '--max-parents=0', 'HEAD']")],
                     '母體改成整庫(落款那一刻換成第一顆 commit:從頭到 HEAD 的每一行 html/js)')
    rows = [
        ('① 沙盒刪掉 /ie-list 的 route 而樣板檔留著 ⇒ 2 之 2 必紅', root_mk('s220a', [('flask_backend/app.py', "@app.route('/ie-list')\n", "@app.route('/ie-list-b22')\n", 1)]), [1]),
        ('① 拿【樣板檔在】頂替 ⇒ 必判口徑錯', '量表 ① 寫死查 app.py route 表,沒有【拿樣板檔在頂替】那一條路可破 ⇒ 造不上去', [1]),
        ('② 讓 /ie-list 打開是空白頁(route 在但沒有列)⇒ 真畫面那一格必紅', b8_need('b08_scan.json', e_blank_list), [2]),
        ('② 拿 route 表頂替真畫面 ⇒ 必判不合', '量表 ② 寫死讀真畫面落檔的列數與截圖,沒有【拿 route 表頂替】那一條路可破 ⇒ 造不上去', [2]),
        ('③ 沙盒在落款之後新寫一處 href 指向 19-1 那 7 個網址任一個 ⇒ 應 0 必翻 1', inj, [3]),
        ('③ 拿整庫當母體 ⇒ 舊有那幾處命中 ⇒ 必判母體選錯(恆不合)', whole, [3]),
        ('④ 把【教材、書籤】讀成【0 處 ⇒ 過】⇒ 必判不合(要標【量不到 · 母體不在版本線上】)', '基線本身量不到(子項 ④ = 跑不了:量不到 · 母體不在版本線上)', [4]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg12 判法(小樹複本換 B8.ROOT;b08_scan.json 本輪重量後深拷貝改一處;③ 量表參數)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(22, SEGS, sys.argv[1:]))
