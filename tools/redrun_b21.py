# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 21 批(第 201~210 條;SPEC §15-2 ~ §15-6a-2-c)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  201 §15-2       :借 acc_032_recheck_b07 seg09;HTTP 破壞案 NOLOCK / ALWAYSLOCK / NOTXN / ALWAYSROLL(tools\\redrun_b21_http.py)。
  202 §15-3       :借 b07 seg10;HTTP 破壞案 EVER200 / NOEXIST200 / ROLE200 / OKFALSE200 / REJ_BLANK / REJ_STORE_EMPTY / NOTE400 / EDCALL;⑥ 10_SPEC 複本。
  203 §15-4       :借 b07 seg11(① ② 基線不合;③ 那一格量表寫死 過 ⇒ 量表改成只跑 ㈠ 看它翻不翻)。
  204 §15-5-c     :借 b07 seg12(DC 三份檔的沙盒複本:02_確認結果 / 08_CHANGE_LOG / 封存那一份;B7.DC 換成複本夾)。
  205 §PR-102     :借 b07 seg13;① ② 瀏覽器破壞案 PR_CANCEL / PR_BLANKNULL(redrun_probe 換樹,經 heavy 類 4);④ ⑤ 樹複本 PR_OROR。
  206 §15-6a      :借 b07 seg14;① HTTP 破壞案 DL_NOGATE + 枚舉結果少 /download;③ 驗收腳本複本加一份寫死的端點清單。
  207~210         :借 acc_032_recheck_b08 seg01~04(見各段)。
用法:python tools\\redrun_b21.py [--seg N ...] [--redo]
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
import acc_032_recheck_b07 as B7            # noqa: E402
import acc_032_recheck_b08 as B8            # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
BOX = os.path.join(R.BOX, 'b21')
B7_NEED0, B8_NEED0 = B7.need, B8.need          # 換掉之前的原本那一支(換掉之後再呼叫 B7.need 會呼叫到自己)
HBOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def run_s(g):
    """R.run,但實得一律轉成字串(借來的量表有幾項實得是 dict,R.dao 要切片)。"""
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
        if base[0] is not None and any(i >= len(base[0]) or base[0][i][1] != P for i in i0):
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


# ───────────── 共用:HTTP 破壞案落檔 ─────────────
def hj(case):
    p = os.path.join(HBOX, 'b07_http_%s.json' % case)
    if not os.path.exists(p) and os.path.exists(p + '.crash.json'):
        cr = json.load(io.open(p + '.crash.json', encoding='utf-8'))
        raise AssertionError('破壞後量測程式崩(不是判不合,是 b07 HTTP 量表整趟沒跑完,只落半份 %s):%s;半份裡有的段 %s'
                             % (os.path.basename(p) + '.crash.json', (cr.get('程式錯(這一趟沒跑完)') or '')[-260:].replace('\n', ' / '), [k for k in cr if not k.startswith('程式錯')][:12]))
    if not os.path.exists(p):
        raise AssertionError('破壞造不上去:HTTP 破壞案 %s 沒有落檔(%s)' % (case, p))
    d = json.load(io.open(p, encoding='utf-8'))
    if d.get('head') != B7.head():
        raise AssertionError('HTTP 破壞案 %s 的 HEAD %s ≠ 現在 %s' % (case, d.get('head'), B7.head()))
    if not d.get('真庫 sha256 不變'):
        raise AssertionError('HTTP 破壞案 %s 收尾真庫 sha256 變了(%s)' % (case, d.get('真庫 sha256 不變')))
    return d


def with_http(fn, case, need=None):
    def mk():
        d = hj(case)
        red = d.get('紅向') or d.get('red') or {}
        if need:
            ok, got = need(d)
            if not ok:
                raise AssertionError('破壞後紅向欄要的狀態沒出現(判法第 3 步):%s' % got)

        def g():
            with R.swap(B7, need=lambda name: d if name == 'b07_http_main.json' else B7_NEED0(name)):
                return fn()
        return g, 'HTTP 破壞案 %s(樹複本只改一處,b07 HTTP 量表整趟重跑):%s' % (case, J(red)[:300])
    return mk


def main_http(fn):
    def g():
        with R.swap(B7, need=lambda name: hj('main') if name == 'b07_http_main.json' else B7_NEED0(name)):
            return fn()
    return g


def at(d, *ks):
    for k in ks:
        d = (d or {}).get(k) if isinstance(d, dict) else None
    return d


# ───────────── 201 · §15-2 ─────────────
def need_nolock(d):
    o = d['15-2']['① 樂觀鎖']
    return (o.get('A 用舊 version 存') or [0])[0] == 200, 'A 用舊 version 存 %s;DB 之後 %s' % (o.get('A 用舊 version 存'), o.get('DB 之後(應仍是 B 的值)'))


def need_alwayslock(d):
    o = d['15-2']['① 樂觀鎖']
    return (o.get('A 改用新 version') or [0])[0] != 200, 'A 改用新 version %s' % o.get('A 改用新 version')


def need_notxn(d):
    f2 = d['15-2']['② fault_at']
    return bool(f2['有異動的表']), 'fault_at=3 ⇒ %s、異動 %s' % (f2['回應'][0], f2['有異動的表'])


def need_roll(d):
    c = d['15-2']['② 對照:不帶 fault_at']
    return c['列數 前 / 後'][1] != c['列數 前 / 後'][0] + 5, '不帶 fault_at ⇒ %s' % J(c)


def seg01():
    fn = B7.seg09
    G = main_http(fn)
    rows = [
        ('① 沙盒拿掉 base_row_version 比對 ⇒ A 用舊 version 存回 200 且 DB 有變動 ⇒ ① 必紅', with_http(fn, 'NOLOCK', need_nolock), [1]),
        ('① 對照:A 用新 version 存不進去 ⇒ 必判恆擋', with_http(fn, 'ALWAYSLOCK', need_alwayslock), [1]),
        ('② 沙盒拿掉批次 transaction ⇒ 送 5 列、fault_at=3 後前幾列留下 ⇒ ② 必紅', with_http(fn, 'NOTXN', need_notxn), [2]),
        ('② 對照:不帶 fault_at 送 5 列不是 +5 ⇒ 必判恆回滾', with_http(fn, 'ALWAYSROLL', need_roll), [2]),
        ('③ 沙盒刪掉 14 支表列端點或 C-106 那 10 支任一支 ⇒ 現查不存在必紅', '基線本身不過,翻紅無從區分(基線子項 ③ = 不合:14 支表列端點閘與那一格相同只有 6 / 14)', [3]),
        ('③ 改任一支的閘 ⇒ 與那一格不同必紅', '同上(基線子項 ③ 不合)', [3]),
        ('③ 讓 method 打錯回 200 ⇒ 必紅', '同上(基線子項 ③ 不合)', [3]),
        ('③ 讓已被 C-861 · BT-38 取代的那一列 POST / DELETE 回 200 ⇒ 必紅', '同上(基線子項 ③ 不合)', [3]),
        ('④ 沙盒加一支函式名含 reorder / resequence / move_row / sort 的端點 ⇒ 必翻成【那一句已過期】', '基線本身不過,翻紅無從區分(基線子項 ④ = 不合:HEAD 已有 api_model_ie_rows_reorder 1 支)', [4]),
        ('④ 把排序道寫進【B 類已補】那一堆 ⇒ 必判不合', '同上(基線子項 ④ 不合)', [4]),
        ('⑤㈠ 讓那三支 group 端點任一支回 404 以外 ⇒ 必翻成【已過期】', '基線本身不過,翻紅無從區分(基線子項 ⑤ = 不合:三支已是 POST 200 / PATCH 400 / DELETE 400)', [5]),
        ('⑤㈡ 把 07_GAP 上 G-37 刪掉 ⇒ 撈不到必紅', '同上(基線子項 ⑤ 不合)', [5]),
        ('⑥ 沙盒在全文加一行把 header 路寫成【使用者動線】⇒ 掃出 1 行必紅', '基線本身量不到(子項 ⑥ 跑不了:【把 header 路寫成使用者動線的行】條文沒寫怎麼判)', [6]),
        ('⑥ 把那六處任一處刪掉 ⇒ 不再是 6 之 6 ⇒ 必紅', '同上(基線子項 ⑥ 跑不了)', [6]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg09 判法;HTTP 量測 = acc_032_recheck_b07_http.py 本輪重跑(main + NOLOCK / ALWAYSLOCK / NOTXN / ALWAYSROLL,各一趟,樹複本只改一處)'


# ───────────── 202 · §15-3 ─────────────
def need_del(key, sub=None):
    def f(d):
        v = d['15-3']['② 刪版本'].get(key)
        c = (v.get(sub) if (sub and isinstance(v, dict)) else v)
        c0 = c[0] if isinstance(c, list) else c
        return c0 == 200 if not isinstance(c0, dict) else any(x == 200 for x in c0.values()), '%s ⇒ %s' % (key, J(v))
    return f


def need_role(d):
    v = d['15-3']['② 刪版本']['角色閘擋(manager / admin / viewer 打真的那一版)']
    return any(x != 403 for x in v.values()), '角色閘擋 ⇒ %s' % J(v)


def need_rej(key, want):
    def f(d):
        j = d['15-3']['④ 駁回'][key]
        return want(j), '%s ⇒ %s' % (key, J(j))
    return f


def need_note(d):
    v = d['15-3']['⑤ 鎖定不帶 note(header 路 approve stage)']
    return v.get('manager') != 200, '⑤ 鎖定不帶 note ⇒ %s' % J(v)


def need_edcall(d):
    c = d['15-1']['③ ast 呼叫點']['_require_editor']
    return c > 0, '_require_editor ast 呼叫點 %s' % c


def seg02():
    fn = B7.seg10
    G = main_http(fn)

    def mk6():
        p = R.spec_copy_sec('b21_s202', r'^## 15-3 流程端點', '歷史      /api/ie/review/history          GET   _require_manager', '歷史(B21 刪掉被更正那一行原文)')

        def g():
            with R.swap(B7, SPEC=p):
                return G()
        return g, '10_SPEC 複本(15-3 節內):「歷史 /api/ie/review/history GET _require_manager」那一行原文改掉'
    rows = [
        ('① 沙盒把【歷史】那一行改回原文口徑(read_only 回 200)⇒ ㈠ 必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:對不上 7 行 —— 歷史 viewer 已是 200、佇列 / 通過 / 駁回 / 鎖定 / 解鎖 / 建版本 admin 403)', [1]),
        ('① 把【佇列】那一行也順手改成 _require_review_reader ⇒ 必判改了不該改的口徑', '同上(基線子項 ① 不合)', [1]),
        ('① 讓【送審】或【撤回】對 admin 回 200 ⇒ ㈡ 必紅', '同上(基線子項 ① 不合)', [1]),
        ('② 刪版本:讓非 data_entry 回 200(角色閘與分派閘拿掉)⇒ 5 之 5 少一格必紅', with_http(fn, 'ROLE200', need_role), [2]),
        ('② 刪版本:不存在的版回 200 ⇒ 5 之 5 少一格必紅', with_http(fn, 'NOEXIST200', need_del('那一版不存在(editor,已分派的 M3 header 上打不存在的 stage)')), [2]),
        ('② 刪版本:曾經鎖定過的版回 200 ⇒ 5 之 5 少一格必紅', with_http(fn, 'EVER200', need_del('曾經鎖定過(M3 header:鎖 → 解鎖 → editor 刪)', '結果')), [2]),
        ('③ 沙盒把那三種任一種改回【200 + body ok:false】⇒ ③ 必紅', with_http(fn, 'OKFALSE200', need_del('現行鎖定版')), [3]),
        ('③ 只看 body 不看碼 ⇒ 必判量不到 G-208 那一型', '量表 ③ 寫死看回應碼,沒有【只看 body】那一條路可破 ⇒ 造不上去', [3]),
        ('④ 讓只有空白的原因回 200 ⇒ ④ 第二案必紅', with_http(fn, 'REJ_BLANK', need_rej('只有空白', lambda j: j['http'] == 200)), [4]),
        ('④ 對照:填了原因回 200 但 reject_reason 落庫為空 ⇒ 必紅', with_http(fn, 'REJ_STORE_EMPTY', need_rej('對照:填了原因', lambda j: j['http'] == 200 and not (j.get('reject_reason 現值') or '').strip())), [4]),
        ('⑤ 讓不帶 note 的鎖定回 400 ⇒ ⑤ 必紅', with_http(fn, 'NOTE400', need_note), [5]),
        ('⑥ 沙盒刪掉三則更正所指的任一行原文(歷史那一行)⇒ 撈不到必紅', mk6, [6]),
        ('⑥ 讓 _require_editor 多一個發動得到的呼叫點 ⇒ 動態量不是 0 ⇒ 必紅', with_http(fn, 'EDCALL', need_edcall), [6]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg10 判法;HTTP 量測 = b07 HTTP 量表本輪重跑(main + ROLE200 / NOEXIST200 / EVER200 / OKFALSE200 / REJ_BLANK / REJ_STORE_EMPTY / NOTE400 / EDCALL);⑥ 10_SPEC 複本'


# ───────────── 203 · §15-4 ─────────────
def seg03():
    fn = B7.seg11
    G = main_http(fn)
    only1 = R.patched(B7.seg11, [("a1, a2, a3 = v[ks[0]], v[ks[1]], v[ks[2]]", "a1, a2, a3 = v[ks[0]], 403, 404      # B21:只跑 ㈠,㈡ ㈢ 當成照預期")])

    def mk_only1():
        return main_http(only1), '量表參數:② 只跑 ㈠(㈡ ㈢ 不量、當成照預期),看 ③【三案都量了】翻不翻'
    rows = [
        ('① 沙盒讓未登入的 API 回 302(或頁面回 401)⇒ 兩種口徑混了 ⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:409 動待審版 editor PUT 待審版 ⇒ 200、寫進去了)', [1]),
        ('① 409 三案任一案回 200 ⇒ 必紅', '同上(基線子項 ① 不合)', [1]),
        ('① 造不出來的碼(500)寫成過 ⇒ 必判不合', '基線本身量不到(子項 ①之500 = 跑不了:不改產品碼造不出伺服器錯誤)', [2]),
        ('② 沙盒把權限檢查挪到存在性檢查之後 ⇒ ㈠ 必紅', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:PUT ie_row ㈢ 403、POST review approve ㈢ 200)', [3]),
        ('② 沙盒拿掉存在性檢查(整支恆 403)⇒ ㈢ 必紅', '同上(基線子項 ② 不合)', [3]),
        ('③ 只跑 ㈠ 或只跑 ㈠㈡ 就判過 ⇒ 必判不算數', mk_only1, [4]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg11 判法(讀本輪重跑的 b07_http_main.json);③ 那一格在借來的量表裡寫死【過】'


# ───────────── 204 · §15-5-c ─────────────
H155C = r'^### ★15-5-c '
DC3 = [('1_規格', '02_確認結果.md'), ('3_過程', '08_CHANGE_LOG.md'), ('3_過程', '封存', '08_CHANGE_LOG_日期切不出來.md')]


def mini_dc(tag, edits=()):
    d = os.path.join(BOX, 'dc_%s' % tag)
    if os.path.isdir(d):
        R.rmtree(d)
    for parts in DC3:
        s = os.path.join(DC, *parts)
        t = os.path.join(d, *parts)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copyfile(s, t)
    made = []
    for parts, old, new, cnt in edits:
        p = os.path.join(d, *parts)
        s = R.rd(p)
        if callable(old):
            s2, n = old(s)
            cnt = n if n >= 1 else 1
        else:
            n = s.count(old)
            s2 = s.replace(old, new)
        if n != cnt or s2 == s:
            raise AssertionError('破壞造不上去:%s 命中 %d 處(要 %d)' % (parts[-1], n, cnt))
        R.wr(p, s2)
        made.append('%s:%s' % (parts[-1], new if isinstance(new, str) else ''))
    return d, ';'.join(made)


def seg04():
    fn = B7.seg12

    def mk1():
        d, made = mini_dc('s204a', [(DC3[0], '## PR-102 鎖定版備註按【取消】', '## (B21 刪)PR一〇二 鎖定版備註按【取消】', 1)])

        def g():
            with R.swap(B7, DC=d):
                return fn()
        return g, 'DC 三份檔複本夾,02_確認結果.md 上「## PR-102 鎖定版備註按【取消】」標題改掉 —— ' + made

    def mk3():
        def kill(s):
            return re.subn(r'(?m)^C-203\b', 'C-二〇三(B21 刪)', s)
        d, made = mini_dc('s204c', [(DC3[2], kill, None, None)])

        def g():
            with R.swap(B7, DC=d):
                return fn()
        return g, 'DC 三份檔複本夾,封存 08_CHANGE_LOG_日期切不出來.md 上行首「C-203」改掉(現行 08_CHANGE_LOG 本來就 0 處)'

    def mk4():
        s = R.rd(R.SPEC)
        sp = R.sec_span(s, H155C)
        if not sp:
            raise AssertionError('破壞造不上去:找不到 15-5-c 那一節')
        a, b = sp
        add = '\n★(B21 加)按取消 ⇒ `lock_history` 0 列變動:本節宣告已修好、驗收過。\n'
        p = os.path.join(R.BOX, 'spec_b21_s204.md')
        R.wr(p, s[:b] + add + s[b:])

        def g():
            with R.swap(B7, SPEC=p):
                return fn()
        return g, '10_SPEC 複本:15-5-c 那一節尾端加一句「按取消 ⇒ lock_history 0 列變動:本節宣告已修好、驗收過」'
    rows = [
        ('① 沙盒把 02_確認結果.md 上 PR-102 刪掉 ⇒ 撈不到 ⇒ 1 之 1 必紅', mk1, [1]),
        ('① 撈不到而把引文當成出處還在 ⇒ 必判不合', '量表 ① 只量 02_確認結果 上撈不撈得到,沒有【拿本節引文當出處】那一條路可破 ⇒ 造不上去', [1]),
        ('② 沙盒把本節引文改一個字 ⇒ 與 02_確認結果 那一則逐行比必紅', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:8 行全形 / 半形標點不同)', [2]),
        ('② 改用 difflib 逐字元比大檔 ⇒ 必判尺選錯', '同上(基線子項 ② 不合)', [2]),
        ('③ 沙盒把 08_CHANGE_LOG 上 C-203 刪掉 ⇒ 2 之 2 少一格必紅', mk3, [3]),
        ('④ 本節替【按取消 ⇒ lock_history 0 列變動】宣告過 ⇒ 必判不合', mk4, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b07 seg12 判法(DC 三份檔換成沙盒複本夾 / 10_SPEC 複本);④ 那一格在借來的量表裡寫死【過】'


# ───────────── 205 · §PR-102 ─────────────
B21T = os.path.join(R.BOX, 'b21')
S13 = R.patched(B7.seg13, [
    ("src = rd(os.path.join(ROOT, f))", "src = rd(os.path.join(B21_TREE, f))"),
    ("src = prod('ie_cell_detail.html')", "src = rd(os.path.join(B21_TREE, 'ie_cell_detail.html')).replace('\\r\\n', '\\n')"),
    ("    assert \"|| ''\" in inj and inj != live, '紅向:活碼加回 `|| \\'\\'` 之後尺要咬得到'          # 去註解這一步沒有把活碼也濾掉\n", "    pass\n"),
])


def s13_on(tree, box=None):
    def g():
        B7.B21_TREE = tree
        if box:
            with R.swap(B7, BOX=box):
                return S13()
        return S13()
    return g


def tree_box(case):
    t = os.path.join(B21T, 'tree_%s' % case)
    b = os.path.join(B21T, 'box_%s' % case)
    return t, b


def pr_mk(case, need):
    def mk():
        t, b = tree_box(case)
        p = os.path.join(b, 'b07_pr102.json')
        if not os.path.exists(p):
            raise AssertionError('破壞造不上去:瀏覽器破壞案 %s 沒有落檔(%s)' % (case, p))
        d = json.load(io.open(p, encoding='utf-8'))
        if d.get('head') != B7.head():
            raise AssertionError('瀏覽器破壞案 %s 的 HEAD %s ≠ 現在 %s' % (case, d.get('head'), B7.head()))
        ok, got = need(d)
        if not ok:
            raise AssertionError('破壞後紅向欄要的狀態沒出現(判法第 3 步):%s' % got)
        return s13_on(B7.ROOT, b), '瀏覽器破壞案 %s(樹 %s 只改 ie_cell_detail.html 一處;acc_032_recheck_b07_probe pr102 經 redrun_probe 換樹重跑,heavy 類 4):%s' % (case, t, got)
    return mk


def need_cancel(d):
    a = d['① 按取消']
    return a['前'] != a['後'], '按取消 前 %s / 後 %s' % (J(a['前']), J(a['後']))


def need_null(d):
    b = d['② 留白確定']
    return J(b['後'].get('lock_history 最後一列 note')) != J([{'note': '', 't': 'text'}]), '留白確定 後 %s' % J(b['後'])


def seg05():
    t_or, _ = tree_box('PR_OROR')
    dead = R.patched(S13, [("r'(?<![\\w.])prompt\\s*\\('", "r'B21_尺死了_PROMPT\\('"), ("r'AtlasDialog\\.prompt\\s*\\('", "r'B21_尺死了_ATLAS\\('")])

    def mk_dead():
        def g():
            B7.B21_TREE = B7.ROOT
            return dead()
        return g, '量表參數:④ 掃 prompt( 的兩條 regex 換成撈不到任何東西的字面(= 尺死了,總處數 0)'

    def mk_oror():
        if not os.path.isdir(t_or):
            raise AssertionError('破壞造不上去:樹複本 %s 不在' % t_or)
        return s13_on(t_or), '樹複本 PR_OROR(只改 ie_cell_detail.html 一處:approveCurrentStage() 的 AtlasDialog.prompt({…allowEmpty:true}) 後加回 `|| \'\'`)'
    rows = [
        ('① 沙盒讓按取消仍呼叫鎖定 API ⇒ lock_history 或 ie_stage.is_approved 有 1 列變動 ⇒ ① 必紅', pr_mk('PR_CANCEL', need_cancel), [1]),
        ('① 只量 lock_history ⇒ 必判量不到版被鎖了而歷史沒寫那一種', '量表 ① 寫死前後整份比(lock_history 與 ie_stage.is_approved 兩格一起),沒有【只量 lock_history】那一條路可破 ⇒ 造不上去', [1]),
        ('② 沙盒讓留白確定寫入 null ⇒ note 不是空字串 ⇒ ② 必紅', pr_mk('PR_BLANKNULL', need_null), [2]),
        ('② 兩案少跑一案 ⇒ 必判【恆不留痕】與【恆留痕】分不開、不算數', '量表兩案寫死都跑,沒有【少跑一案】那一條路可破 ⇒ 造不上去', [1, 2]),
        ('③ 改用 API 打代替真畫面按原生 prompt 取消 ⇒ 必判量不到、不算數', '基線本身不過,翻紅無從區分(基線子項 ③ = 不合:舊頁【設為鎖定版】鈕節點 0,人走不到那兩個對話框)', [3]),
        ('④ 沙盒在取消與留白語意不同的一處 prompt( 加回 || "" ⇒ 命中 1 必紅', mk_oror, [4]),
        ('④ 掃出的總處數 = 0 ⇒ 必判尺死了', mk_dead, [4]),
        ('⑤ 沙盒把 approveCurrentStage() 那一行改回 || "" ⇒ ⑤ 必紅', mk_oror, [5]),
    ]
    daos, base = go(s13_on(B7.ROOT), rows)
    return daos, '借 acc_032_recheck_b07 seg13 判法(④ ⑤ 讀檔改成讀 B21_TREE:基線 = 產品樹、破壞 = 樹複本;⑤ 量表裡那一行自帶的 assert 拿掉,因為破壞後那一句原文已不在);① ② 瀏覽器破壞案落檔在 沙盒\\redrun\\b21\\box_<案>'


# ───────────── 206 · §15-6a ─────────────
def need_dl(d):
    rows = d['15-6a-1']['母體']
    r = [x for x in rows if x[0] == '/download/<path:filename>']
    return bool(r) and '_require_manager' not in r[0][2], '/download 那一列 %s' % J(r)


def seg06():
    fn = B7.seg14
    G = main_http(fn)

    def mk_drop():
        d = json.loads(json.dumps(hj('main')))
        n0 = len(d['15-6a-1']['母體'])
        d['15-6a-1']['母體'] = [x for x in d['15-6a-1']['母體'] if x[0] != '/download/<path:filename>']
        if len(d['15-6a-1']['母體']) != n0 - 1:
            raise AssertionError('破壞造不上去:枚舉結果裡 /download/<path:filename> 不是恰好 1 列')

        def g():
            with R.swap(B7, need=lambda name: d if name == 'b07_http_main.json' else B7_NEED0(name)):
                return fn()
        return g, '枚舉結果(主趟 b07_http_main.json 的 15-6a-1 母體)拿掉 /download/<path:filename> 那一列(%d → %d 支)' % (n0, n0 - 1)

    def mk_hard():
        r = os.path.join(BOX, 'root_s206')
        if os.path.isdir(r):
            R.rmtree(r)
        for f in ('acc_032_recheck_b07_http.py', 'acc_032_recheck_b07_probe.py'):
            R.wr(os.path.join(r, 'tools', f), R.rd(os.path.join(R.ROOT, 'tools', f)))
        p = os.path.join(r, 'tools', 'acc_032_recheck_b07_http.py')
        s = R.rd(p)
        m = re.search(r'(?m)^def export_probe\(.*\):\r?\n', s)
        if not m:
            raise AssertionError('破壞造不上去:複本裡找不到 def export_probe')
        s2 = s[:m.end()] + "    _b21_hard = ['/api/ie/export/capacity', '/download/<path:filename>']      # B21 破壞:寫死的端點清單\n" + s[m.end():]
        R.wr(p, s2)

        def g():
            with R.swap(B7, ROOT=r):
                return G()
        return g, '驗收腳本複本(tools\\acc_032_recheck_b07_http.py)的 export_probe() 開頭加一份寫死的端點清單'
    rows = [
        ('① 沙盒拿掉 /download/<path:filename> 的 _require_manager ⇒ 缺的支數 1 必紅', with_http(fn, 'DL_NOGATE', need_dl), [1]),
        ('① 讓枚舉結果不含 /download/<path:filename> ⇒ 必紅', mk_drop, [1]),
        ('② 沙盒在 viewer 打得開的任一頁加一個可改入口(或可帶出資料的匯出鈕)⇒ 8-4【零可改入口】那一頁必紅', '基線本身量不到(子項 ② 跑不了:8-4【零可改入口】沒寫明搜尋框 / 篩選下拉 / 改密碼 / 匯出鈕算不算可改入口)', [2]),
        ('③ 把驗收腳本改成寫死的端點或頁面清單 ⇒ 必紅', mk_hard, [3]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg14 判法(讀本輪重跑的 b07_http_main.json / b07_vpages.json);① HTTP 破壞案 DL_NOGATE;③ 驗收腳本複本'


# ───────────── 共用:b08 量測落檔的資料層破壞(落檔 JSON 深拷貝後改一處,B8.need 換成回改過那一份)─────────────
def b8_need(name, edit):
    def mk():
        d = json.loads(json.dumps(B8.need(name)))
        made = edit(d)

        def g():
            with R.swap(B8, need=lambda n: d if n == name else B8_NEED0(n)):
                return B8_FN[0]()
        return g, '量測落檔 %s 深拷貝:%s' % (name, made)
    return mk


B8_FN = [None]


def b8_go(fn, rows):
    B8_FN[0] = fn
    return go(fn, rows)


# ───────────── 207 · §15-6a-2 ─────────────
def e_empty(d):
    n = len(d['枚舉']['頁'])
    d['枚舉']['頁'] = []
    return '枚舉頁 %d → 0(母體清成空)' % n


def e_empty_all(d):
    n, m = len(d['枚舉']['頁']), len(d['各角色']['viewer']['rows'])
    d['枚舉']['頁'] = []
    d['各角色']['viewer']['rows'] = []
    return '枚舉頁 %d → 0、viewer 逐頁列 %d → 0(母體空、量的也空)' % (n, m)


def _measured(d):
    return [r for r in d['各角色']['viewer']['rows'] if not r.get('error') and r.get('http') not in (401, 403) and '/login' not in (r.get('landed') or '')]


def e_skip1(d):
    ms = _measured(d)
    if not ms:
        raise AssertionError('破壞造不上去:viewer 沒有量到的頁')
    r = ms[-1]
    d['各角色']['viewer']['rows'] = [x for x in d['各角色']['viewer']['rows'] if x is not r]
    return 'viewer 進得去的 %s 那一頁的量測列拿掉(進得去卻沒被量)' % r['route']


def e_fake403(d):
    ms = _measured(d)
    if not ms:
        raise AssertionError('破壞造不上去:viewer 沒有量到的頁')
    r = ms[-1]
    rt = r['route']
    r.clear()
    r.update({'route': rt, 'http': 403})
    return 'viewer 進得去的 %s 那一頁不量、改記成 http 403(算進【進不去的】,沒寫為什麼)' % rt


def seg07():
    fn = B8.seg01
    rows = [
        ('① 沙盒把頁面母體清成空(枚舉那一支回空清單)⇒ 母體非空必紅', b8_need('b08_scan.json', e_empty), [1]),
        ('① 母體空而 ②③④ 印綠 ⇒ 必判三道都是空桶恆綠、不算數(② 那一道:母體與量的都空)', b8_need('b08_scan.json', e_empty_all), [2]),
        ('② 沙盒讓一頁進得去卻沒被量 ⇒ 量到的頁數 ≠ 母體 − 進不去的 ⇒ ② 必紅', b8_need('b08_scan.json', e_skip1), [2]),
        ('② 把沒量的頁算進【進不去的】⇒ 必判不合(要寫為什麼進不去)', b8_need('b08_scan.json', e_fake403), [2]),
        ('③ 把某一頁的一個非 0 留著沒裁(或裁定只寫在別的檔)⇒ ③ 必紅', '基線本身不過,翻紅無從區分(基線子項 ③ = 不合:viewer 量到、A / B 表上找不到裁定的入口 8 頁 —— 登出 / 改密碼等)', [3]),
        ('④ 讓一顆裁成缺陷的入口仍在畫面上(節點數 1)⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 ④ = 不合:viewer 直呼 A 表第 33 列 GET /api/ie/export/100002 ⇒ 200)', [4]),
        ('④ 讓它直呼回 200 ⇒ 必紅', '同上(基線子項 ④ 不合)', [4]),
        ('④ 讓它回 403 但 DB 仍被寫進 1 格 ⇒ 回頭查 DB 必紅', '同上(基線子項 ④ 不合)', [4]),
        ('④ 只量一層 ⇒ 必判不算過', '同上(基線子項 ④ 不合)', [4]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg01 判法(讀本輪重量的 b08_scan.json / b08_ahttp.json;破壞 = 量測落檔深拷貝後改一處)'


# ───────────── 共用:DC 3_過程\工具 / 07_GAP / 10_SPEC 的沙盒複本(B8.TOOLS / B8.GAP / B4.SPEC 換成複本)─────────────
TOOLF = ('_c903_scan_viewer_改前.json', '_c903_map_改前.json', '_c885_viewer_pages.json', '_c885_viewer_pages.py', '_c903_viewer_scan.py')


def tools_mk(tag, fname, edit):
    def mk():
        d = os.path.join(BOX, 'tools_%s' % tag)
        if os.path.isdir(d):
            R.rmtree(d)
        os.makedirs(d)
        for f in TOOLF:
            shutil.copyfile(os.path.join(B8.TOOLS, f), os.path.join(d, f))
        p = os.path.join(d, fname)
        if fname.endswith('.json'):
            j = json.load(io.open(p, encoding='utf-8'))
            made = edit(j)
            io.open(p, 'w', encoding='utf-8').write(json.dumps(j, ensure_ascii=False))
        else:
            s = R.rd(p)
            s2, made = edit(s)
            if s2 == s:
                raise AssertionError('破壞造不上去:%s 沒變' % fname)
            R.wr(p, s2)

        def g():
            with R.swap(B8, TOOLS=d):
                return B8_FN[0]()
        return g, '3_過程\\工具 五份檔複本夾,%s:%s' % (fname, made)
    return mk


def gap_mk(tag, old, new, cnt=1):
    def mk():
        s = R.rd(B8.GAP)
        n = s.count(old)
        if n != cnt:
            raise AssertionError('破壞造不上去:07_GAP 裡「%s」%d 處(要 %d)' % (old[:40], n, cnt))
        p = os.path.join(BOX, 'gap_%s.md' % tag)
        R.wr(p, s.replace(old, new))

        def g():
            with R.swap(B8, GAP=p):
                return B8_FN[0]()
        return g, '07_GAP 複本:「%s」→「%s」' % (old[:60], new[:60])
    return mk


def spec8_mk(tag, old, new, cnt=1):
    def mk():
        s = R.rd(B8.B4.SPEC)
        n = s.count(old)
        if n != cnt:
            raise AssertionError('破壞造不上去:10_SPEC 裡「%s」%d 處(要 %d)' % (old[:40], n, cnt))
        p = os.path.join(BOX, 'spec8_%s.md' % tag)
        R.wr(p, s.replace(old, new))

        def g():
            with R.swap(B8.B4, SPEC=p):
                return B8_FN[0]()
        return g, '10_SPEC 複本:「%s」→「%s」' % (old[:80].replace('\n', '⏎'), new[:80].replace('\n', '⏎'))
    return mk


def gauge_mk(fn, pairs, what):
    def mk():
        g = R.patched(fn, pairs)
        return g, '量表參數:%s' % what
    return mk


# ───────────── 208 · §15-6a-2-a ─────────────
def e_dropbtn(j):
    r = [x for x in j['rows'] if x['route'] == '/bianche'][0]
    n0 = len(r['clk'])
    r['clk'] = [c for c in r['clk'] if not (c.get('tag') == 'label' and c.get('cls') == 'btn-outline' and '匯入' in (c.get('txt') or ''))]
    if len(r['clk']) != n0 - 1:
        raise AssertionError('破壞造不上去:/bianche 那一顆 <label class="btn-outline">⬆ 匯入 不是恰好 1 顆')
    r['clk_n'] = (r.get('clk_n') or 0) - 1
    return '/bianche 的 <label class="btn-outline">⬆ 匯入 從新尺量到的清單拿掉(新尺漏掉它)'


def e_swap1(j):
    for r in j['rows']:
        for c in r.get('clk') or []:
            if '儲存設定' in (c.get('txt') or ''):
                c['txt'] = 'B21 換掉的一顆'
                return '%s 那一顆【儲存設定】(舊尺 32 顆之一)字面換成別的一顆,總數 159 不變' % r['route']
    raise AssertionError('破壞造不上去:新尺清單裡找不到【儲存設定】')


def e_drop3(j):
    for r in j['rows']:
        if 'froz_n' in r and r.get('fill') is not None:
            del r['froz_n']
            return '%s 那一頁的 froz_n(尺一b)那個數字不落檔' % r['route']
    raise AssertionError('破壞造不上去')


def e_words(s):
    m = re.search(r'(?m)^JS = ', s)
    if not m:
        raise AssertionError('破壞造不上去:_c903_viewer_scan.py 找不到 JS = 那一行')
    return s[:m.start()] + "WORDS_B21 = ['刪除', '儲存', '匯入', '新增']      # B21 破壞:寫死的動詞表\n" + s[m.start():], '在 JS = 之前加一行 WORDS_B21 = [刪除, 儲存, 匯入, 新增]'


def e_deadbranch(j):
    n = 0
    for p in j['頁']:
        for k in ('該看得見', '沒打端點', '缺陷'):
            for rec in p.get(k) or []:
                if rec.get('讀被擋的(另一件事,只記不修)'):
                    rec.pop('讀被擋的(另一件事,只記不修)')
                    n += 1
    if not n:
        raise AssertionError('破壞造不上去:map 裡沒有【另一件事】那一枝')
    return '【讀被擋的(另一件事,只記不修)】那一枝 %d 筆全拿掉(分支命中 0)' % n


def _yi_nos():
    return [rw['no'] for rw in B8.a_table() if rw['乙']]


def e_hide_cells(d):
    yi = set(_yi_nos())
    n = 0
    for r in d['各角色']['viewer']['rows']:
        for no, a in (r.get('A') or {}).items():
            if int(no) in yi and a.get('froz'):
                a['froz'] = 0
                a['fill'] = 0
                n += 1
    if not n:
        raise AssertionError('破壞造不上去:viewer 乙列沒有尺一b > 0 的格')
    return 'viewer 乙列(資料格)整個藏掉:尺一 0、尺一b 0(%d 列)' % n


def e_blank_vals(d):
    yi = set(_yi_nos())
    n = 0
    for r in d['各角色']['viewer']['rows']:
        for no, a in (r.get('A') or {}).items():
            if int(no) in yi and a.get('vals') and any(a['vals']):
                a['vals'] = ['' for _ in a['vals']]
                n += 1
    if not n:
        raise AssertionError('破壞造不上去:viewer 乙列的值本來就全空(對照組有值的格也是 0)⇒ 讀成空白跟原本一樣')
    return 'viewer 乙列的值讀成空白(%d 列)' % n


def e_unhide1(d):
    jia = [rw['no'] for rw in B8.a_table() if not rw['乙']]
    for r in d['各角色']['viewer']['rows']:
        for no, a in (r.get('A') or {}).items():
            if int(no) in jia and a.get('n') == 0:
                a['n'] = 1
                return 'viewer %s 那一頁 A 表第 %s 列(甲)少藏一顆:節點數 0 → 1' % (r['route'], no)
    raise AssertionError('破壞造不上去')


def seg08():
    fn = B8.seg02
    T, M = '_c903_scan_viewer_改前.json', '_c903_map_改前.json'
    rows = [
        ('【換尺段】① 沙盒讓新尺漏掉 <label class="btn-outline"> ⇒ ㈠ 必紅', tools_mk('s208a', T, e_dropbtn), [1]),
        ('【換尺段】② 159 顆裡少掉舊 32 顆其中 1 顆而總數不變 ⇒ 逐顆比必紅', tools_mk('s208b', T, e_swap1), [2]),
        ('【換尺段】③ 三個數字少落檔一個 ⇒ 必判不合', tools_mk('s208c', T, e_drop3), [3]),
        ('【換尺段】④ 在 _c903_viewer_scan.py 加一份寫死的動詞表 ⇒ 機械掃那一支必紅', tools_mk('s208d', '_c903_viewer_scan.py', e_words), [4]),
        ('【裁定段】① 四條分支任一條命中 0 ⇒ 必據實記死枝', tools_mk('s208e', M, e_deadbranch), [5]),
        ('【裁定段】② 把四個關鍵字任一個從函式裡拿掉 ⇒ 該關鍵字命中 0 ⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 二② = 不合:帶出類那幾顆有一顆沒命中關鍵字)', [6]),
        ('【裁定段】③ 尺改回往下追三層 ⇒【↻ 重新整理】必須回到缺陷表(翻紅)', '基線本身不過,翻紅無從區分(基線子項 二③ = 不合:改前【沒打端點】105 顆裡 10 顆在 A / B 表上找不到裁定)', [7]),
        ('【裁定段】③ 兩段式入口那一組漏裁一顆 ⇒ 必紅', '同上(基線子項 二③ 不合)', [7]),
        ('【唯讀化段】② 沙盒把資料格整個藏掉 ⇒ 尺一歸 0 仍過、尺一b 沒有等量 +N ⇒ 必紅', b8_need('b08_scan.json', e_hide_cells), [10]),
        ('【唯讀化段】② 只量尺一 ⇒ 必判量不到', '量表 三② 寫死尺一 / 尺一b / 值三件一起量,沒有【只量尺一】那一條路可破 ⇒ 造不上去', [10]),
        ('【唯讀化段】② 值讀成空白 ⇒ 必紅', b8_need('b08_scan.json', e_blank_vals), [10]),
        ('【唯讀化段】① 只量 403 ⇒ 必判不算過', '量表 三① 寫死量 DOM 節點數,沒有【只量 403】那一條路可破 ⇒ 造不上去', [9]),
        ('【兩張表段】① 讓 ×4 那一列少藏一顆 ⇒ 35 列仍對、64 顆對不上 ⇒ 必紅', b8_need('b08_scan.json', e_unhide1), [13]),
        ('【兩張表段】② 動到 B 表一格 ⇒ 刀前 ≠ 刀後必紅', '基線本身不過,翻紅無從區分(基線子項 四② = 不合:改前 viewer 看得見的 B 類入口今天不在 / 狀態變了的 13 個)', [14]),
        ('【兩張表段】③ 拿今天重量的數取代落檔 ⇒ 必判不算數', gauge_mk(fn, [("n_pages = len([r for r in pre['rows'] if r.get('fill') is not None])", "n_pages = S['母體頁數']      # B21:拿今天重量的數")], '四③ 頁數改拿今天重量的母體頁數(不拿落檔)'), [15]),
        ('【兩張表段】⑤ 照逐字對照組:整頁都藏 ⇒ B 表那幾類量不到 ⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 四⑤ = 不合:/backup-admin 還在的 B 類節點 0)', [17]),
        ('【只記不修段】① 讓那 2 支任一支改回不擋或開始交檔案 ⇒ 必翻成【已過期】', '基線本身不過,翻紅無從區分(基線子項 五① = 不合:GET /api/eolr-settings 現在一道閘都沒有)', [18]),
        ('【只記不修段】③ 把 G-117 刪掉 ⇒ 必紅', gap_mk('s208g', '## G-117 · ', '## (B21 刪)G一一七 · '), [20]),
        ('【只記不修段】③ 把 G-117 併進 G-106(那兩件寫進 G-106 那一條)⇒ 必紅', gap_mk('s208h', '## G-106 · ★viewer 的 `/models` 上一整排寫入入口【看得見】(C-884 · 2026-09-03)\n',
                                                                                   '## G-106 · ★viewer 的 `/models` 上一整排寫入入口【看得見】(C-884 · 2026-09-03)\n(B21 併進:G-117 那兩件 GET /api/eolr-settings、GET /api/ie/assignments_by_user)\n'), [20]),
        ('【只記不修段】④ 分母動 1 位元 ⇒ 機械 assert 必紅', '基線本身量不到(子項 五④ 跑不了:C-903 收工那一刻的分母快照查不到)', [21]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg02 判法(3_過程\\工具 五份檔 / 07_GAP 換成沙盒複本;b08_scan.json 深拷貝改一處;四③ 量表參數)'


# ───────────── 209 · §15-6a-2-b ─────────────
def root_mk(case):
    def mk():
        t = os.path.join(B21T, 'tree_%s' % case)
        if not os.path.isdir(t):
            raise AssertionError('破壞造不上去:樹複本 %s 不在' % t)

        def g():
            with R.swap(B8, ROOT=t):
                return B8_FN[0]()
        return g, '樹複本 %s(HEAD 樹另拷一份、只改一處;tools\\_redrun_b21_trees.py)' % case
    return mk


def set_at(path, val, what):
    def e(d):
        x = d
        for k in path[:-1]:
            x = x[k]
        old = x.get(path[-1]) if isinstance(x, dict) else None
        if old == val:
            raise AssertionError('破壞造不上去:%s 本來就是 %r' % ('/'.join(map(str, path)), val))
        x[path[-1]] = val
        return '%s:%r → %r' % (what, old, val)
    return e


def multi(*es):
    def e(d):
        return ';'.join(f(d) for f in es)
    return e


def spec_a_row_mk(tag):
    def mk():
        s = R.rd(B8.B4.SPEC)
        i = s.find('★**A · 裁成【缺陷】的')
        if i < 0:
            raise AssertionError('破壞造不上去:找不到 A 表')
        m = re.compile(r'(?m)^\|\s*1\s*\|').search(s, i)
        if not m:
            raise AssertionError('破壞造不上去:A 表找不到第 1 列')
        row = '| 99 | `/backup-admin` | B21 加:還原這份 | 二 | 寫入類 | `POST /api/backup/restore` → `_require_admin` | 甲 |\n'
        p = os.path.join(BOX, 'spec8_%s.md' % tag)
        R.wr(p, s[:m.start()] + row + s[m.start():])

        def g():
            with R.swap(B8.B4, SPEC=p):
                return B8_FN[0]()
        return g, '10_SPEC 複本:15-6a-2-a【四】A 表第 1 列之前加一列 POST /api/backup/restore → _require_admin(本節命中的那一支也出現在 A 表上)'
    return mk


def seg09():
    fn = B8.seg03
    BK, NG, FK = 'b08_backup_main.json', 'b08_backup_NOGATE.json', 'b08_backup_FAKE.json'
    rows = [
        ('【反證段】① 拿尺二對 manager 跑出 > 0 顆 ⇒ 必據實記本節前提垮了', '跑不了:本輪沒造出【尺二判成缺陷的還原這份】(要改 3_過程\\工具\\_c903_entry_map.py 的判法,或造一顆它會判缺陷的入口;造法紅向欄沒定,本輪沒做)', [1]),
        ('【反證段】① 沙盒把尺二改成只看 read_only 以外 ⇒ 命中數變了 ⇒ 必判尺讀錯對象', '同上(要改 _c903_entry_map.py 判法本身,本輪沒做)', [1]),
        ('【反證段】② 讓 _require_admin 放過 manager(回 200)⇒ ② 必紅', b8_need(BK, set_at(['HTTP', 'manager', 'POST /api/backup/restore'], 200, 'manager 直呼還原')), [2]),
        ('【反證段】② 拿掉 read_only 那一格對照 ⇒ 必判不算數', '量表 一② 寫死 manager / viewer 兩格一起判,沒有【拿掉 read_only 對照】那一條路可破 ⇒ 造不上去', [2]),
        ('【反證段】③ 拿今天的 0 頂替落檔的 31 ⇒ 必判不算數', '基線本身量不到(子項 一③:C-971 改前那份落檔查不到)', [3]),
        ('【反證段】④ 兩個 C 號先後對調 ⇒ ④ 必紅', '基線本身量不到(子項 一④:C-971 不在任何一份 08_CHANGE_LOG 上)', [4]),
        ('【一般化段】① 只寫總數不逐顆點名 ⇒ 必判不合', '量表 二① 寫死逐顆點名,沒有【只寫總數】那一條路可破 ⇒ 造不上去', [5]),
        ('【一般化段】② 讓本節命中的任一顆也出現在 15-6a-2-a 64 顆表上 ⇒ 交集 ≠ 0 必紅', spec_a_row_mk('s209b'), [6]),
        ('【一般化段】③ 乙那一格跳過不量 ⇒ 必判【分類恆判甲】分不開', '量表 二③ 乙那一格本來就寫死 0 處、沒量(實得欄逐字【乙(資料格)0 處】,判準只看甲 > 0)⇒ 破壞後的狀態就是現狀,造不上去;照實記這一格寫死', [8]),
        ('【一般化段】④ 按行號 L711 撈而非按字面 ⇒ 必判尺選錯', '量表 二④ 寫死按字面撈,沒有【按行號】那一條路可破 ⇒ 造不上去', [9]),
        ('【逐支表段】⑤ 對照組:抽掉第 1 列那一顆的角色閘 ⇒ manager 節點數必須從 0 翻成 31;翻不了 ⇒ 必判尺死了', b8_need(NG, set_at(['各角色', 'manager', '㈠ 開頁', 'dom'], 0, 'NOGATE 樹 manager 開頁還原鈕節點數(角色閘抽掉了卻沒翻)')), [13]),
        ('【逐支表段】① 沙盒多加一支 _require_admin 端點 ⇒ 實得支數 ≠ 6 ⇒ 必紅', root_mk('ADMIN7'), [7]),
        ('【逐支表段】② 缺 admin 31 那一格對照 ⇒ 必判不算數', b8_need(BK, set_at(['各角色', 'admin', '㈠ 開頁', 'dom'], 0, 'admin 開頁還原鈕節點數')), [10]),
        ('【逐支表段】④ 拿頁 403 頂替入口節點數 0 ⇒ 必判不合', '量表 三④ 只量 /admin/recalc-cutting 回應碼、本身寫明不拿它頂替(入口節點數在 二① 量),沒有【頂替】那一條路可破 ⇒ 造不上去', [12]),
        ('【安靜無效段】② 實作改成只往 drop 名單加 selector ⇒ 第 ㈡ / ㈢ 趟必紅、第 ㈠ 趟印綠;三趟都綠 ⇒ 必判尺只量了載入那一刻',
         b8_need(FK, multi(set_at(['各角色', 'manager', '㈡ 立即備份完', 'dom'], 0, 'FAKE 樹 manager ㈡ 趟節點數'), set_at(['各角色', 'manager', '㈢ 重畫(loadList)', 'dom'], 0, 'FAKE 樹 manager ㈢ 趟節點數'))), [15]),
        ('【安靜無效段】④ 沙盒在一頁另寫一份角色判斷 ⇒ 支數 ≠ 0 必紅', root_mk('ROLEJS'), [17]),
        ('【安靜無效段】⑤ admin 三趟任一趟節點數 0 ⇒ 必判把鈕全砍了', b8_need(BK, set_at(['各角色', 'admin', '㈡ 立即備份完', 'dom'], 0, 'admin ㈡ 趟還原鈕節點數')), [18]),
        ('【據實段】② 放開清單那一支權限後 viewer / editor 仍是 0 顆 ⇒ 必判那個 0 不是【順帶】', '量表 六② 本身就是這一案(LISTOPEN 樹實量);判準方向見基線實得,不另造', [28]),
        ('【據實段】② 刪掉 G-153 ⇒ 必紅', gap_mk('s209g', '## `G-153` ——', '## `(B21 刪)G一五三` ——', 1), [28]),
        ('【據實段】② 刪掉 G-117 ⇒ 必紅', gap_mk('s209h', '## G-117 · ', '## (B21 刪)G一一七 · '), [29]),
        ('【據實段】④ 若現查已被別的 C 號收掉 ⇒ 必翻成【已過期】、不得刪原文', '量表 六④ 判的是 G-153 段有沒有記【已過期 / 改由角色閘】;要造【收掉了而沒記】得同時改 LISTOPEN 實量與 07_GAP,本輪沒造', [30]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg03 判法(b08_backup_main / NOGATE / FAKE 落檔深拷貝改一處;07_GAP / 10_SPEC 複本;ADMIN7 / ROLEJS 樹複本換 B8.ROOT)'


# ───────────── 210 · §15-6a-2-c ─────────────
def flatspec_mk(tag, old, new, what):
    """10_SPEC 複本先去 ★ / ** 強調記號(量表比字面本來就先 flat,去掉不改任何判定)再把 old 全部換掉(至少 1 處)。"""
    def mk():
        s = B8.flat(R.rd(B8.B4.SPEC))
        n = s.count(old)
        if n < 1:
            raise AssertionError('破壞造不上去:10_SPEC(去強調記號)裡「%s」0 處' % old[:40])
        p = os.path.join(BOX, 'spec8_%s.md' % tag)
        R.wr(p, s.replace(old, new))

        def g():
            with R.swap(B8.B4, SPEC=p):
                return B8_FN[0]()
        return g, '10_SPEC 複本(去強調記號):%s(%d 處)' % (what, n)
    return mk


def nodes_set(role, key, field, val, k='L'):
    def e(d):
        x = d['各角色'][role][k]['nodes'][key]
        old = x.get(field)
        if old == val:
            raise AssertionError('破壞造不上去:%s %s.%s 本來就是 %r' % (role, key, field, val))
        x[field] = val
        return '%s 開鎖定版那一頁 #%s 的 %s:%r → %r' % (role, key, field, old, val)
    return e


def e_remove_vs_none(d):
    n = 0
    for r, v in d['各角色'].items():
        for i, x in (v.get('L', {}).get('nodes') or {}).items():
            if x and x.get('n') == 1 and not x.get('vis') and x.get('display') == 'none':
                x['n'] = 0
                x['display'] = None
                n += 1
    if not n:
        raise AssertionError('破壞造不上去:沒有 display:none 那一型')
    return '【節點數 1 · 可見 False · display:none】那 %d 格全改成節點數 0(= 從 display:none 改成 .remove())' % n


def e_drop_vis(d):
    n = 0
    for r, v in d['各角色'].items():
        x = (v.get('L', {}).get('nodes') or {}).get('btn-submit-review')
        if x and 'vis' in x:
            del x['vis']
            n += 1
    return '#btn-submit-review 四角色那一格只留節點數、不落可見性(%d 格)' % n


def e_opts_plus(d):
    x = d['各角色']['editor']['L']['nodes']['stage-sel']
    old = x.get('opts')
    x['opts'] = (old or 0) + 1
    return 'editor #stage-sel 選項數 %r → %r(與 manager 不同)' % (old, x['opts'])


def seg10():
    fn = B8.seg04
    ST = 'b08_stage_main.json'
    rows = [
        ('【打架段】① 沙盒刪掉甲叢 3 處任一處原文 ⇒ 3 之 3 少一格必紅', flatspec_mk('s210a', '入口節點數 0 / 直呼 API 403-405-409 / 回頭查 DB 沒改', '(B21 刪)', '甲叢第 3 處【入口節點數 0 / 直呼 API 403-405-409 / 回頭查 DB 沒改】改掉'), [1]),
        ('【打架段】② 把那一顆從 display:none 改成 .remove() ⇒ 節點數 0 · 可見 False ⇒【打架】量不到 ⇒ 必翻成【已過期】', b8_need(ST, e_remove_vs_none), [2]),
        ('【打架段】③ 只量可見或只量節點數 ⇒ 必判不算數', b8_need(ST, e_drop_vis), [3]),
        ('【打架段】④ 把【打架已裁完】寫進本節驗收 ⇒ 必判不合', flatspec_mk('s210d', '15-6a-2-c 【❌ 的定義】裁定', '15-6a-2-c 【❌ 的定義】裁定(B21 加:打架已裁完)', '15-6a-2-c 標題後加【打架已裁完】'), [4]),
        ('【這一刀段】① 讓 editor 在 🔒 那一顆節點數 = 1 ⇒ 必紅', b8_need(ST, nodes_set('editor', 'btn-approve-stage', 'n', 1)), [5]),
        ('【這一刀段】① 拿掉 manager 對照 ⇒ 必判不算數', b8_need(ST, multi(nodes_set('manager', 'btn-approve-stage', 'n', 0), nodes_set('manager', 'btn-unlock-stage', 'n', 0))), [5]),
        ('【這一刀段】② 拿第 3 列舊那一格【節點數 0】去驗 ⇒ 必判出假不合', '量表 三② 寫死翻面後的判準(節點數 1 + 選項數),沒有【拿舊那一格去驗】那一條路可破 ⇒ 造不上去', [6]),
        ('【這一刀段】② 沙盒讓 manager 的 #stage-sel 只列一版 ⇒ 選項數 ≠ stages 筆數 ⇒ 必紅', b8_need(ST, nodes_set('manager', 'stage-sel', 'opts', 1)), [6]),
        ('【這一刀段】③ 量不到的時機併進命中 0 ⇒ 必判不合', '量表 三③ 寫死量【/api/me 回來之前】那一刻,沒有【併進命中 0】那一條路可破 ⇒ 造不上去', [7]),
        ('【這一刀段】④ 把狀態切換那一顆也要求成節點數 0 ⇒ 必判尺讀錯', '量表 三④ 寫死量可見性恰 1 顆,沒有【要求節點數 0】那一條路可破 ⇒ 造不上去', [8]),
        ('【這一刀段】⑤ 拿 _c987_verify.py 直接跑而不另包一層 ⇒ 必判會印假綠', '量表 三⑤ 那一格寫死【過】(只據實寫有沒有 E3\' 字樣),沒有【直接跑 _c987_verify.py】那一條路 ⇒ 造不上去', [9]),
        ('【據實段】① 量到送審 / 撤回節點數 0 ⇒ 必判是別的 C 號動過', b8_need(ST, nodes_set('manager', 'btn-submit-review', 'n', 0)), [10]),
        ('【據實段】② 拿同一把尺量 #btn-save-as 與 #btn-del-stage ⇒ 必判出假不合', '量表 四② 寫死兩顆各用各的尺,沒有【同一把尺】那一條路可破 ⇒ 造不上去', [11]),
        ('【據實段】③ 刪掉 G-165 / G-166 / G-167 任一條 ⇒ 3 之 3 少一格必紅', gap_mk('s210g', '## `G-165` ——', '## `(B21 刪)G一六五` ——', 1), [12]),
        ("【取代段】E3' 沙盒讓 loadStages() 對 #stage-sel 呼叫 .remove() ⇒ E7' 必紅(碼層)", root_mk('STAGEREM'), [20]),
        ("【取代段】E3' 同一破壞 ⇒ E3'(畫面 #stage-sel 節點數)必紅", '要拿 STAGEREM 樹重跑 b08 stage 瀏覽器量測(heavy 類 4);本輪沒跑這一趟', [16]),
        ("【取代段】E4' editor 選項數與 manager 不同 ⇒ 必紅", b8_need(ST, e_opts_plus), [17]),
        ("【取代段】E7' 後半 拿掉鎖定 / 解鎖那兩顆的 .remove() ⇒ 必紅", root_mk('LOCKKEEP'), [20]),
    ]
    daos, base = b8_go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg04 判法(b08_stage_main.json 深拷貝改一處;10_SPEC / 07_GAP 複本;STAGEREM / LOCKKEEP 樹複本換 B8.ROOT)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(21, SEGS, sys.argv[1:]))
