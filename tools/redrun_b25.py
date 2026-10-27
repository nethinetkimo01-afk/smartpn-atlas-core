# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 25 批(第 241~250 條;SPEC §24-7 ~ §27-1)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  241 §24-7       :借 acc_032_recheck_b10 seg07(四個子項基線全跑不了 ⇒ 各道跑不了)。
  242 §24-8       :借 b10 seg08(① ② 沙盒語言表複本換 B10.i18n 讀的那一份;③ git show 回傳改一處 / C831_實得 深拷貝)。
  243 §第二十五部 :借 b10 seg09(C831_實得 深拷貝 / 落檔全文多一段;git show 回傳改一處;numstat 回傳改一格)。
  244 §25-4       :驗收方式欄逐字自寫 j244(C832_實得 control_excel_on_diff_keys 三列 × 兩件;③ ④ 東西不在)。
  245 §25-6       :借 b10 seg11(② ③ ④ B10.prod 讀進來之後改一處);④ R2 另寫 j245r2(HEAD 樹複本語言表動一個字,真跑 T-1)。
  246 §第二十六部 :借 b10 seg12(② C832_實得 全文多一格 route;③ 10_SPEC 複本 24-9 拿掉 L-3;⑤ 測試檔讀進來之後多一個 import)。
  247 §26-2       :借 b10 seg13(③ git show dbffc22 ie_list.html 回傳改一處;⑤ dbffc22 atlas_i18n.js 位元組改一處)。
  248 §26-6       :驗收方式欄逐字自寫 j248(dbffc22 ie_list.html 現查 + C833_實得 dom 格逐格 + 語言表真跑)。
  249 §第二十七部 :借 acc_032_recheck_b11 seg01(C833_實得 深拷貝 / 全文;07_GAP 複本;10_SPEC 複本)。
  250 §27-1       :驗收方式欄逐字自寫 j250(10_SPEC 26-9 / 26-6 / 27-1 / 27-9 現查 + dbffc22 ctxLock() 最後一句)。
用法:python tools\\redrun_b25.py [--seg N ...] [--redo]
"""
import copy
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b04 as B4            # noqa: E402
import acc_032_recheck_b09 as B9            # noqa: E402
import acc_032_recheck_b10 as B10           # noqa: E402
import acc_032_recheck_b11 as B11           # noqa: E402

P, F, X = R.P, R.F, R.X
BOX = os.path.join(R.BOX, 'b25')
B10_EV0, B10_EVT0, B10_SHOW0, B10_SHOWB0, B10_I18N0, B10_PROD0, B10_NS0 = B10.ev, B10.ev_text, B10.show, B10.showb, B10.i18n, B10.prod, B10.numstat
B11_EV0, B11_EVT0 = B11.ev, B11.ev_text
C2 = B10.C2
TESTF = B10.TESTF
WHY_THING = B10.WHY_THING
WHY_129 = B10.WHY_129


def run_s(g):
    """R.run,但實得一律轉成字串(借來的量表有幾項實得是 dict / list,R.dao 要切片)。"""
    def g2():
        subs, note = g()
        return [(s[0], s[1], s[2] if isinstance(s[2], str) else str(s[2])) for s in subs], note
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


def STUB():
    raise AssertionError('破壞造不上去:這一道只在基線過時才造(基線不過的道由 go() 先判跑不了)')


META = '這一道改的是【報告怎麼寫 / 量法換成另一把尺】,不是被測的東西;同一個驗收子項在沙盒上沒有可造的輸入讓它翻(判法第 3 條:破壞要造在庫 / 程式樹 / 文件複本上)'


def rep1(s, old, new, what):
    n = s.count(old)
    if n != 1:
        raise AssertionError('破壞造不上去:%s 裡「%s」%d 處(要恰 1 處)' % (what, old[:60], n))
    return s.replace(old, new)


# ───────────── 共用的換法(一律在讀進來之後的複本 / 沙盒檔上改,不碰本尊) ─────────────
def swap_g(fn, pairs):
    """pairs = [(模組, 名, 值)];量測期間換掉,結束換回。"""
    def g():
        olds = [(m, k, getattr(m, k)) for m, k, _ in pairs]
        for m, k, v in pairs:
            setattr(m, k, v)
        try:
            return fn()
        finally:
            for m, k, v in olds:
                setattr(m, k, v)
    return g


def ev_edit(mod, ev0, key, edit):
    d0 = ev0(key)
    d1 = copy.deepcopy(d0)
    edit(d1)
    if d1 == d0:
        raise AssertionError('破壞造不上去:%s_實得 深拷貝改不動' % key)

    def ev2(k):
        return copy.deepcopy(d1) if k == key else ev0(k)
    return (mod, 'ev', ev2)


def evt_edit(mod, evt0, key, edit):
    t0 = evt0(key)
    t1 = edit(t0)
    if t1 == t0:
        raise AssertionError('破壞造不上去:%s_實得 全文改不動' % key)

    def evt2(k):
        return t1 if k == key else evt0(k)
    return (mod, 'ev_text', evt2)


def show_edit(sha, rel, edit):
    s0 = B10_SHOW0(sha, rel)
    s1 = edit(s0)
    if s1 == s0:
        raise AssertionError('破壞造不上去:git show %s:%s 回傳改不動' % (sha, rel))

    def show2(a, b):
        return s1 if (a, b) == (sha, rel) else B10_SHOW0(a, b)
    return (B10, 'show', show2)


def showb_edit(sha, rel, edit):
    b0 = B10_SHOWB0(sha, rel)
    b1 = edit(b0)
    if b1 == b0:
        raise AssertionError('破壞造不上去:git show %s:%s 位元組改不動' % (sha, rel))

    def showb2(a, b):
        return b1 if (a, b) == (sha, rel) else B10_SHOWB0(a, b)
    return (B10, 'showb', showb2)


def prod_edit(rel, edit):
    s0 = B10_PROD0(rel)
    s1 = edit(s0)
    if s1 == s0:
        raise AssertionError('破壞造不上去:%s 讀進來之後改不動' % rel)

    def prod2(r):
        return s1 if r == rel else B10_PROD0(r)
    return (B10, 'prod', prod2)


def spec_block(tag, title, edit):
    """10_SPEC 複本:只改 `## <title>` 那一節(到下一個 `## ` 或 `# 第` 為止)。回 (B4, 'SPEC', 複本路徑)。"""
    s = R.rd(B4.SPEC)
    m = list(re.finditer(r'(?m)^## %s' % re.escape(title), s))
    if len(m) != 1:
        raise AssertionError('破壞造不上去:10_SPEC 以「## %s」起頭的行 %d 行' % (title, len(m)))
    a = m[0].start()
    m2 = re.search(r'(?m)^(## |# 第)', s[a + 3:])
    b = a + 3 + m2.start() if m2 else len(s)
    body = s[a:b]
    body2 = edit(body)
    if body2 == body:
        raise AssertionError('破壞造不上去:10_SPEC「## %s」那一節改不動' % title)
    os.makedirs(BOX, exist_ok=True)
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    R.wr(p, s[:a] + body2 + s[b:])
    return (B4, 'SPEC', p)


def drop_line(prefix):
    def e(body):
        L = body.split('\n')
        hit = [i for i, l in enumerate(L) if l.startswith(prefix)]
        if len(hit) != 1:
            raise AssertionError('破壞造不上去:以「%s」起頭的行 %d 行' % (prefix, len(hit)))
        i = hit[0]
        j = i + 1
        while j < len(L) and L[j].startswith('    ') and not re.match(r'^L-\d', L[j]):
            j += 1
        return '\n'.join(L[:i] + L[j:])
    return e


def box_file(name, data):
    os.makedirs(BOX, exist_ok=True)
    p = os.path.join(BOX, name)
    with open(p, 'wb') as f:
        f.write(data)
    return p


# ───────────── 241 · §24-7 ─────────────
def seg01():
    fn = B10.seg07
    rows = [
        ('① 改用 python 文字模式讀五份檔 ⇒ 兩種檔量出同一個數 ⇒ 必判量法不合', STUB, [1]),
        ('① 任一份 CR / LF 數與落檔不同 ⇒ 10 格那一格必紅', STUB, [1]),
        ('② 沙盒把修補器改回第一版跑一次 ⇒ review_queue.html numstat 應變成 179 / 179', STUB, [2]),
        ('③ 讓修補器改成整份不動 ⇒ numstat 0 / 0 ⇒ 5 / 0 那一格必紅', STUB, [3]),
        ('③ 只驗前一件 ⇒ 必判照樣過、不合', STUB, [3]),
        ('③ 讓比對那一層吃進去的不是 LF 版 ⇒ 必紅', STUB, [3]),
        ('④ 讓收工那一格 184 − 179 ≠ numstat 那個 5 ⇒ 必判其中一把尺在算行不是算 CR', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg07 判法(四個子項基線全跑不了 ⇒ 各道跑不了)'


# ───────────── 242 · §24-8 ─────────────
def i18n_box(tag, edit):
    """HEAD atlas_i18n.js 的沙盒複本改一處;B10.i18n 讀 HEAD 那一份時改讀複本。"""
    src_p = os.path.join(B10.ROOT, 'atlas_i18n.js')
    with open(src_p, 'rb') as f:
        b0 = f.read()
    s1 = edit(b0.decode('utf-8'))
    p = box_file('i18n_%s.js' % tag, s1.encode('utf-8'))

    def i18n2(sha_or_path, keys, vars_=None):
        if os.path.normcase(os.path.abspath(sha_or_path)) == os.path.normcase(os.path.abspath(src_p)):
            sha_or_path = p
        return B10_I18N0(sha_or_path, keys, vars_)
    return (B10, 'i18n', i18n2)


def line_edit(s, starts, old, new):
    """以 starts 起頭(去掉前導空白)的那一行恰 1 行,行內 old 換成 new(恰 1 處)。"""
    L = s.split('\n')
    hit = [i for i, l in enumerate(L) if l.lstrip().startswith(starts)]
    if len(hit) != 1:
        raise AssertionError('破壞造不上去:以「%s」起頭的行 %d 行' % (starts[:50], len(hit)))
    L[hit[0]] = rep1(L[hit[0]], old, new, '那一行')
    return '\n'.join(L)


def seg02():
    fn = B10.seg08

    def mk_miss():
        pr = i18n_box('242_miss', lambda s: rep1(s, "'err.spec.snapshot': {", "'err.spec.snapshot_B25GONE': {", 'atlas_i18n.js'))
        return swap_g(fn, [pr]), 'HEAD atlas_i18n.js 沙盒複本把【\'err.spec.snapshot\': {】那一個代碼改名 err.spec.snapshot_B25GONE(= 拿掉這個代碼的三語),B10.i18n 改讀複本(node 真跑)'

    def mk_ask():
        pr = i18n_box('242_ask', lambda s: line_edit(s, "'err.spec.unreadable': { zh:", '請通知管理員', '請自行處理'))
        return swap_g(fn, [pr]), 'HEAD atlas_i18n.js 沙盒複本 err.spec.unreadable zh 那一句【請通知管理員】改成【請自行處理】(= 不以請通知管理員那一型收尾)'

    def mk_exc():
        pr = i18n_box('242_exc', lambda s: rep1(s, "vi: 'Bản này đã được duyệt. Tuy nhiên không đọc", "vi: 'FileNotFoundError Bản này đã được duyệt. Tuy nhiên không đọc", 'atlas_i18n.js'))
        return swap_g(fn, [pr]), 'HEAD atlas_i18n.js 沙盒複本 err.spec.snapshot vi 那一句開頭多一個 FileNotFoundError(= has_exc_name 為 True)'

    def mk_lf():
        pr = show_edit(B10.B0, 'ie_model_edit.html', lambda s: s.replace('st.loadfail', 'st.loadfaiB25'))
        return swap_g(fn, [pr]), 'git show eba42de:ie_model_edit.html 回傳裡 st.loadfail 一律改成 st.loadfaiB25(= 拿掉 st.loadfail 那一段)'

    def mk_notice():
        def e(d):
            d['lock']['B_off']['lock_ret']['notice'] = ''
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C831', e)]), 'C831_實得 深拷貝 lock B_off lock_ret.notice 改成空字串'

    def mk_caller():
        pr = show_edit(B10.C1, 'review_queue.html', lambda s: s.replace('j.notice', 'j.nB25otice'))
        return swap_g(fn, [pr]), 'git show 313b295:review_queue.html 回傳裡 j.notice 一律改成 j.nB25otice(= 這一支呼叫端不接;第一趟改成 j.noticeB25 仍含 j.notice 字樣,是我造錯)'

    rows = [
        ('① 沙盒語言表拿掉三個代碼任一個的任一語 ⇒ 9 格那一格 missing 必為 True、必紅', mk_miss, [1]),
        ('① 只靜態 grep 到代碼名就判過 ⇒ 必判不合', META, [1]),
        ('② 讓任一語不以【請通知管理員】那一型收尾 ⇒ 6 格那一格必紅', mk_ask, [2]),
        ('② 讓 has_exc_name 為 True ⇒ 6 格那一格必紅', mk_exc, [2]),
        ('③ 沙盒拿掉 st.loadfail 那一段 ⇒ 1 之 1 必紅', mk_lf, [3]),
        ('③ 讓改後 notice 那一格為空 ⇒ 必紅', mk_notice, [3]),
        ('③ 三個呼叫端任一支不接 ⇒ 3 之 3 必紅', mk_caller, [3]),
        ('④ 寫成【G-79 收掉了】⇒ 必判不合', STUB, [4]),
        ('④ 讓 R-4 不在清單上或不標【等 Jim】⇒ 必紅', STUB, [4]),
        ('④ 沙盒複本從 07_GAP 拿掉 G-79 ⇒ 1 之 1 必紅', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg08 判法(① ② 語言表沙盒複本、node 真跑;③ git show 回傳 / C831_實得 深拷貝)'


# ───────────── 243 · §第二十五部 ─────────────
def errtext_edit(grow):
    def e(s):
        fn, n = B10.js_func(s, 'function errText(')
        if n != 1 or not fn:
            raise AssertionError('破壞造不上去:errText() %d 處' % n)
        k = fn.find('return')
        if k < 0:
            raise AssertionError('破壞造不上去:errText() 裡沒有 return')
        fn2 = fn[:k] + ('return  ' + fn[k + 6:] if grow else 'retura' + fn[k + 6:])
        return s.replace(fn, fn2, 1)
    return e


def seg03():
    fn = B10.seg09

    def mk_reach():
        def e(d):
            d['lock']['A_on']['lock_ret']['error_key'] = 'err.snapshot.failed'
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C831', e)]), 'C831_實得 深拷貝 lock A_on lock_ret.error_key 改成 err.snapshot.failed(= 四格有一格走到那一條)'

    def mk_shot():
        return swap_g(fn, [evt_edit(B10, B10_EVT0, 'C831', lambda t: t + '\n{"b25_extra_shot": "shot_b25.png"}\n')]), 'C831_實得 全文(B10.ev_text 回傳)尾巴多一格 shot_b25.png(= 該輪落檔多一張截圖)'

    def mk_err_same():
        return swap_g(fn, [show_edit(B10.C1, 'ie_model_edit.html', errtext_edit(False))]), 'git show 313b295:ie_model_edit.html 回傳 errText() 裡第一個 return 改成 retura(換一個字,長度不變)'

    def mk_err_grow():
        return swap_g(fn, [show_edit(B10.C1, 'ie_model_edit.html', errtext_edit(True))]), 'git show 313b295:ie_model_edit.html 回傳 errText() 裡第一個 return 後面多一個空白(多一個字)'

    def mk_grid():
        return swap_g(fn, [evt_edit(B10, B10_EVT0, 'C831', lambda t: t + '\n{"b25_runner": "playwright"}\n')]), 'C831_實得 全文尾巴多一格 playwright(= 該輪真畫面 > 0 趟)'

    def mk_ns():
        def ns2(sha):
            o = dict(B10_NS0(sha))
            if sha == B10.C1:
                o['ie_list.html'] = ('0', '0')
            return o
        return swap_g(fn, [(B10, 'numstat', ns2)]), 'numstat(313b295) 回傳深拷貝 ie_list.html 改成 0 / 0'

    def mk_ctx():
        return swap_g(fn, [evt_edit(B10, B10_EVT0, 'C831', lambda t: t + '\n{"b25_called": "ctxLock"}\n')]), 'C831_實得 全文尾巴多一格 ctxLock(= 該輪落檔有 ctxLock() 被執行過的紀錄)'

    def mk_l5():
        def e(d):
            nt = d['lock']['B_off']['lock_ret']['notice']
            d['lock']['B_off']['lock_ret']['notice'] = nt[:-1] + ('。' if nt[-1:] != '。' else '!')
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C831', e)]), 'C831_實得 深拷貝 lock B_off lock_ret.notice 最後一個字換掉(兩處差一個字)'

    rows = [
        ('① 拿現在【L-4 已收掉】(25-2)頂替落款那一輪的 0 之 0 ⇒ 必判兩個口徑混了', META, [1]),
        ('① 該輪四格有一格走到 err.snapshot.failed ⇒ 0 之 0 必紅', mk_reach, [1]),
        ('② 讓該輪落檔多一張截圖 ⇒ 0 之 0 必紅', mk_shot, [2]),
        ('② 切出來的 errText() 與檔上那一段差一個字(換字、長度不變)⇒ 1 之 1 必紅', mk_err_same, [2]),
        ('② 切出來的 errText() 與檔上那一段差一個字(多一字)⇒ 1 之 1 必紅', mk_err_grow, [2]),
        ('② 該輪真畫面 > 0 趟 ⇒ 必紅', mk_grid, [2]),
        ('③ 讓那兩份檔 numstat 為 0 ⇒ 那一格必紅', mk_ns, [3]),
        ('③ 該輪落檔有 ctxLock() 被執行過的紀錄 ⇒ 那一格必紅', mk_ctx, [3]),
        ('③ 只驗一格 ⇒ 必判不是這一條', META, [3]),
        ('④ 拿今天重量的數頂替該輪落檔那幾格 ⇒ 必判不合', STUB, [4]),
        ('④ 129 那一半寫成【所以那一台也一樣】⇒ 必判不合', STUB, [4]),
        ('⑤ 讓兩處差一個字 ⇒ 1 之 1 必紅', mk_l5, [5]),
        ('⑤ 拿 25-0 / 25-6 後來做掉的機制頂替本節那一刻的 0 ⇒ 必判口徑混了', META, [5]),
        ('⑥ 讓 ok 為 False、或任一張帳表列數與呼叫前不同 ⇒ 必紅', STUB, [6]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg09 判法(C831_實得 深拷貝 / 全文多一格;git show 回傳改一處;numstat 回傳改一格)'


# ───────────── 244 · §25-4(驗收方式欄逐字自寫) ─────────────
ROWS3 = ['lock_on_b0', 'lock_on_b1', 'approve_on']


def j244():
    subs = []
    E = B10.ev('C832')
    C = E.get('control_excel_on_diff_keys') or {}
    n = {r: len(C.get(r) or []) for r in ROWS3}
    subs.append(('① 三列 × 差異格數恰 1(3 格)', P if (sorted(C) == sorted(ROWS3) and all(v == 1 for v in n.values())) else F,
                 'C832_實得 control_excel_on_diff_keys 列 %s;各列差異格數 %s' % (sorted(C), n)))
    k = {r: C.get(r) for r in ROWS3}
    subs.append(('① 三列 × 那一格鍵名逐字是 code_dir(3 格)', P if all(v == ['code_dir'] for v in k.values()) else F,
                 'C832_實得 各列差異鍵 %s' % k))
    import json as _j
    has_cd = {nm: ('code_dir' in _j.dumps(E.get(nm) or {}, ensure_ascii=False)) for nm in ('lock_cells', 'approve_cells', 'screen')}
    subs.append(('③ 那一格的兩個值分別落在 A 與 B 兩個沙盒根底下 ⇒ 2 之 2', X,
                 'C832_實得 只記了差異鍵名(control_excel_on_diff_keys),三列 A / B 兩趟的 code_dir 值不在落檔(lock_cells / approve_cells / screen 含 code_dir 字樣 %s);'
                 'C-832 的量測 harness 不在(3_過程\\工具 只有 _c832_check.py / _c832_red.py)⇒ %s' % (has_cd, WHY_THING)))
    subs.append(('④ 拿一顆真的被改過的鍵餵同一把尺 ⇒ 差異格數應 > 1', X,
                 '算差異格數的那把尺不在:_c832_check.py c04f 只讀落檔的 diff_keys 判 != [\'code_dir\'],逐鍵比的那一段在 C-832 的 harness 裡,harness 不在 ⇒ 沒有同一把尺可以餵;%s' % WHY_THING))
    return subs, ''


def seg04():
    fn = j244

    def mk_cnt():
        def e(d):
            d['control_excel_on_diff_keys']['lock_on_b0'] = ['code_dir', 'ok']
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C832', e)]), 'C832_實得 深拷貝 control_excel_on_diff_keys.lock_on_b0 改成 [code_dir, ok](差異格數 2)'

    def mk_key():
        def e(d):
            d['control_excel_on_diff_keys']['lock_on_b1'] = ['ok']
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C832', e)]), 'C832_實得 深拷貝 control_excel_on_diff_keys.lock_on_b1 改成 [ok](格數仍 1、鍵名不是 code_dir)'

    rows = [
        ('① 三列任一列差異格數 ≠ 1 ⇒ 6 格那一格必紅', mk_cnt, [1]),
        ('② 沙盒讓差異落在 code_dir 以外的鍵而格數仍 1 ⇒ 鍵名那一件必紅', mk_key, [2]),
        ('② 只驗格數 ⇒ 必判照樣過、不合', META, [2]),
        ('③ 讓 A 與 B 兩趟的 code_dir 落在同一個沙盒根 ⇒ 2 之 2 必紅', STUB, [3]),
        ('④ 拿一顆真的被改過的鍵餵同一把尺 ⇒ 差異格數應 > 1;仍是 1 ⇒ 必判那把尺恆綠', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '驗收方式欄逐字自寫 j244(C832_實得 control_excel_on_diff_keys 三列 × 兩件;③ ④ 判準指向的東西查不到)'


# ───────────── 245 · §25-6 ─────────────
def j245r2():
    """R2 那一案真跑:HEAD 樹複本(或它的紅向複本)上跑 T-1。"""
    t = J245_TREE[0] or B9.tree(B10.head())
    rr = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', os.path.join('tests', os.path.basename(TESTF)) + '::' + 'TestC832WordingSingleSource::test_1_spec_unreadable_sentence_is_one_wording'],
                        cwd=os.path.join(t, 'flask_backend'), capture_output=True, encoding='utf-8', errors='replace', timeout=600, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    tail = (rr.stdout.strip().split('\n') or [''])[-1]
    if 'no tests ran' in rr.stdout or 'not found' in rr.stdout + rr.stderr:
        rr = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-k', 'test_1_', os.path.join('tests', os.path.basename(TESTF))],
                            cwd=os.path.join(t, 'flask_backend'), capture_output=True, encoding='utf-8', errors='replace', timeout=600, env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        tail = (rr.stdout.strip().split('\n') or [''])[-1]
    ran = bool(re.search(r'\b1 (passed|failed)\b', tail))
    v = (P if rr.returncode == 0 else F) if ran else X
    return [('④ R2:T-1 在那一顆樹上跑 ⇒ 綠', v, '樹 %s;pytest rc %s「%s」' % (os.path.basename(t), rr.returncode, tail))], ''


J245_TREE = [None]


def seg05():
    fn = B10.seg11
    tag = '<script src="/atlas_i18n.js?v=ib1-1"></script>'

    def mk_rel():
        return swap_g(fn, [prod_edit('review_queue.html', lambda s: rep1(s, tag, tag.replace('src="/', 'src="'), 'review_queue.html'))]), 'HEAD review_queue.html 讀進來之後(B10.prod)載語言表那一行改成相對路徑 atlas_i18n.js'

    def mk_noload():
        return swap_g(fn, [prod_edit('review_queue.html', lambda s: rep1(s, tag, '', 'review_queue.html'))]), 'HEAD review_queue.html 讀進來之後拿掉載語言表那一行(= 叢內一頁不載語言表)'

    def mk_empty():
        return swap_g(fn, [prod_edit('review_queue.html', lambda s: rep1(s, "t:k=>'⟪'+k+'⟫',", "t:k=>'',", 'review_queue.html'))]), 'HEAD review_queue.html 讀進來之後載不到時的退路 t() 改成回空字串'

    def mk_t1():
        return swap_g(fn, [prod_edit(TESTF, lambda s: s.replace('T-1', 'T-9'))]), 'HEAD %s 讀進來之後 T-1 一律改成 T-9(= id 不叫 T-1)' % TESTF

    def mk_r2():
        t0 = B9.tree(B10.head())
        d = os.path.join(BOX, 's05_r2_tree')
        if os.path.isdir(d):
            R.rmtree(d)
        os.makedirs(BOX, exist_ok=True)
        shutil.copytree(t0, d, ignore=shutil.ignore_patterns('.b09_ok', '__pycache__', '.pytest_cache'))
        p = os.path.join(d, 'atlas_i18n.js')
        s = R.rd(p)
        s2 = line_edit(s, "'err.spec.unreadable': { zh:", 'IE 欄位表暫時不能顯示', 'IE 欄位表暫時無法顯示')
        R.wr(p, s2)

        def g():
            J245_TREE[0] = d
            try:
                return j245r2()
            finally:
                J245_TREE[0] = None
        return g, 'HEAD 樹複本(沙盒 b25\\s05_r2_tree)atlas_i18n.js err.spec.unreadable zh 那一句【暫時不能顯示】改成【暫時無法顯示】(動一個字),在那一顆樹上真跑 T-1'

    rows = [
        ('① 沙盒讓後端那一包再帶一格已翻好的中文原句(notice 長回來)⇒ 命中 0 那一格必紅', STUB, [1]),
        ('① 拿掉 error_key 或 error_args 任一格 ⇒ 3 之 3 必紅', STUB, [1]),
        ('② 母體改成全部 html(沒切出會顯示錯誤的那一叢)⇒ 必判量不到', META, [2]),
        ('② 沙盒讓叢內任一頁那一行改成相對路徑 ⇒ 必紅(R4)', mk_rel, [2]),
        ('② 沙盒讓叢內任一頁不載語言表 ⇒ 必紅(R4)', mk_noload, [2]),
        ('③ 沙盒讓 t() 載不到時回空字串 ⇒ 正面比 key 那一格必紅(R5)', mk_empty, [3]),
        ('③ 只比【不等於原句】仍綠 ⇒ 必判量不到', META, [3]),
        ('④ id 不叫 T-1 ⇒ 3 之 3 必紅', mk_t1, [4]),
        ('④ R1 那一案 T-1 仍綠是刻意的,不得判恆綠', META, [4]),
        ('⑤ 沙盒把對話框標題硬編回中文 ⇒ 1 之 1 必紅(R6)', STUB, [5]),
        ('⑤ 只驗內文那一格 ⇒ 必判【半頁翻譯】照樣過', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    d2, b2 = go(j245r2, [('④ 語言表那一句動一個字 ⇒ T-1 必翻紅(R2)', mk_r2, [1])])
    return daos + d2, '借 acc_032_recheck_b10 seg11 判法(② ③ ④ B10.prod 讀進來之後改一處);④ R2 另寫 j245r2(HEAD 樹複本語言表動一個字,真跑 T-1;基線 %s)' % (b2[0][0][2] if b2[0] else b2[1])


# ───────────── 246 · §第二十六部 ─────────────
def seg06():
    fn = B10.seg12

    def mk_route():
        return swap_g(fn, [evt_edit(B10, B10_EVT0, 'C832', lambda t: t + '\n{"route_atlas_i18n_status": 200}\n')]), 'C832_實得 全文尾巴多一格 route_atlas_i18n_status = 200(= 拿 26-7 那一輪在 5140 量到的 200 頂替本節那一刻)'

    def mk_l3():
        return swap_g(fn, [spec_block('b25_246_l3', '24-9', drop_line('L-3 '))]), '10_SPEC 複本 24-9 拿掉 L-3 那一條(含續行)'

    def mk_imp():
        return swap_g(fn, [prod_edit(TESTF, lambda s: 'import subprocess\n' + s)]), 'HEAD %s 讀進來之後開頭多一行 import subprocess(= 除了讀檔比字串之外還開子行程)' % TESTF

    rows = [
        ('① 讓該輪落檔多一張截圖 ⇒ 0 之 0 必紅', STUB, [1]),
        ('① 讓量表裡 AtlasDialog.alert 不是替身 ⇒ 1 之 1 必紅', STUB, [1]),
        ('② 拿 26-7 那一輪在 5140 量到的 200 頂替本節那一刻【只是推論】⇒ 必判兩個口徑混了', mk_route, [2]),
        ('③ 沙盒複本拿掉 L-1 / L-3 / L-6 / L-7 任一條 ⇒ 4 之 4 必紅', mk_l3, [3]),
        ('③ 24-9 那一節與本節【收掉了】對不上 ⇒ 必判是後來改過,不得判本節寫錯', META, [3]),
        ('④ 129 那幾格寫成【所以那一台也一樣】⇒ 必判不合', STUB, [4]),
        ('④ 沙盒複本從 07_GAP 拿掉 G-79 ⇒ 1 之 1 必紅', STUB, [4]),
        ('⑤ 讓那一支除了讀檔比字串之外還開瀏覽器或打 API ⇒ 1 之 1 必紅', mk_imp, [5]),
        ('⑤ 拿它的綠頂替真畫面那一關 ⇒ 必判不合', META, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg12 判法(② C832_實得 全文多一格;③ 10_SPEC 複本換 B4.SPEC;⑤ 測試檔讀進來之後多一個 import)'


# ───────────── 247 · §26-2 ─────────────
def seg07():
    fn = B10.seg13

    def mk_len():
        def e(s):
            return rep1(s, 'async function ctxLock(mid){', 'async function ctxLock(mid){ ', 'dbffc22 ie_list.html')
        return swap_g(fn, [show_edit(C2, 'ie_list.html', e)]), 'git show dbffc22:ie_list.html 回傳 ctxLock() 起頭多一個空白(672 字元)'

    def mk_two():
        def e(s):
            f, n = B10.js_func(s, 'async function ctxLock(')
            if n != 1:
                raise AssertionError('破壞造不上去:ctxLock() %d 處' % n)
            return s.replace(f, f + '\n' + f, 1)
        return swap_g(fn, [show_edit(C2, 'ie_list.html', e)]), 'git show dbffc22:ie_list.html 回傳 ctxLock() 整段多抄一份(= 不只一處)'

    def mk_other():
        def e(s):
            return rep1(s, 'async function ctxLock(mid){', 'async function ctxLock(mie){', 'dbffc22 ie_list.html')
        return swap_g(fn, [show_edit(C2, 'ie_list.html', e)]), 'git show dbffc22:ie_list.html 回傳 ctxLock(mid) 參數名改成 mie(長度相同、不是同一段碼)'

    def mk_keys():
        def e(b):
            s = b.decode('utf-8')
            return rep1(s, "'err.incomplete':", "'err.spec.snapshot':", 'dbffc22 atlas_i18n.js').encode('utf-8')
        return swap_g(fn, [showb_edit(C2, 'atlas_i18n.js', e)]), 'git show dbffc22:atlas_i18n.js 位元組:\'err.incomplete\' 那一個鍵改名成已有的 \'err.spec.snapshot\'(代碼數少 1)'

    def mk_bit():
        def e(b):
            i = b.find(b'atlas_i18n.js')
            if i < 0:
                raise AssertionError('破壞造不上去:dbffc22 atlas_i18n.js 開頭註解沒有 atlas_i18n.js 字樣')
            return b[:i] + b'Atlas_i18n.js' + b[i + len(b'atlas_i18n.js'):]
        return swap_g(fn, [showb_edit(C2, 'atlas_i18n.js', e)]), 'git show dbffc22:atlas_i18n.js 位元組:開頭註解第一個 atlas_i18n.js 改成 Atlas_i18n.js(代碼數不變、sha 差一個位元組)'

    rows = [
        ('① 沙盒拿掉 _c833_setup.py 工作樹 = HEAD 那道斷言 ⇒ 1 之 1 必紅', STUB, [1]),
        ('① 改成 hard link 不先 unlink ⇒ inode 相同那一格必紅、本尊 sha 刀前 ≠ 刀後 ⇒ 必紅', STUB, [1]),
        ('② 餵 _c833_lock.py 一個不含 c833tmp 的路徑 ⇒ 它必須停下', STUB, [2]),
        ('③ 讓切出來那一段 ≠ 671 字元 ⇒ 必紅', mk_len, [3]),
        ('③ 拿掉【只有一處】那道斷言(那一段出現兩處)⇒ 必紅', mk_two, [3]),
        ('③ 讓切到的是另一段長度相同的碼 ⇒ 頭尾逐字那一格必紅', mk_other, [3]),
        ('③ 只比長度仍綠 ⇒ 必判不合', META, [3]),
        ('④ 讓 msg() / $() / loadAll() 任一支換成替身 ⇒ 3 之 3 必紅', STUB, [4]),
        ('④ 替身多一個或少一個 ⇒ 恰三個那一格必紅', STUB, [4]),
        ('⑤ 讓語言表代碼數 ≠ 298 ⇒ 2 之 2 必紅', mk_keys, [5]),
        ('⑤ 讓語言表與產品樹那一份 sha 差一個位元 ⇒ 2 之 2 必紅', mk_bit, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg13 判法(③ git show dbffc22 ie_list.html 回傳改一處;⑤ dbffc22 atlas_i18n.js 位元組改一處)'


# ───────────── 248 · §26-6(驗收方式欄逐字自寫) ─────────────
MSG_SRC = "function msg(t,ok){const m=$('msg');m.textContent=t;m.className='msg '+(ok?'ok':'err');}"
CSS3 = [('.msg 預設 display:none', r'(?m)^\.msg\{[^}]*display:none[^}]*\}'),
        ('.msg.ok display:block', r'(?m)^\.msg\.ok\{display:block'),
        ('.msg.err display:block', r'(?m)^\.msg\.err\{display:block')]
LOADFAIL_ZH = '載入失敗:HTTP 500'


def j248():
    subs = []
    il = B10.show(C2, 'ie_list.html')
    four = {'msg() 原碼': il.count(MSG_SRC)}
    for nm, rx in CSS3:
        four[nm] = len(re.findall(rx, il))
    subs.append(('① msg() 那一行原碼 + 三條 CSS 逐條現查 4 之 4', P if all(v == 1 for v in four.values()) else F,
                 'dbffc22 ie_list.html(C-833 那一輪的產品 HEAD)各條出現處數 %s' % four))
    E = B10.ev('C833')
    cells = E['dom']['cells']
    J = B10.i18n(C2, ['err.spec.snapshot'])
    six = {}
    for l in ('zh', 'en', 'vi'):
        c = cells.get('loadok_' + l) or {}
        six[l] = (c.get('dom_msg_class') == 'msg err', c.get('dom_msg_text') == J['t'][l]['err.spec.snapshot'])
    subs.append(('② loadok_zh / _en / _vi 三格 × (class = msg err、那一行與 msg() 收到的逐字相同)= 6 格', P if all(a and b for a, b in six.values()) else F,
                 'C833_實得 dom 格 × dbffc22 語言表 err.spec.snapshot(node 真跑;msg() 收到的就是 AtlasI18n.t(r.error_key) 那一句)(class, 逐字相同) %s' % six))
    L9 = B10.flat(B10.part_block('26-9', None))
    l1 = L9.split('L-2')[0]
    s276 = B10.flat(B10.sec('27-6'))
    subs.append(('③ 量的不是真畫面:26-9 L-1 逐字標【沒有開瀏覽器】+ 真瀏覽器那一件 27-6 在 ⇒ 2 之 2(不得拿六格說那一關過了)', P if ('L-1 沒有開瀏覽器' in l1 and bool(s276.strip())) else F,
                 '26-9 L-1【沒有開瀏覽器】%s;10_SPEC 27-6 那一節 %d 字元' % ('L-1 沒有開瀏覽器' in l1, len(s276))))
    lf = (cells.get('loadfail_zh') or {}).get('dom_msg_text')
    lo = (cells.get('loadok_zh') or {}).get('dom_msg_text')
    subs.append(('④ 兩句並列:loadfail_zh 逐字 = 「%s」、而該看見的那一句逐字在(loadok_zh)' % LOADFAIL_ZH, P if (lf == LOADFAIL_ZH and lo == J['t']['zh']['err.spec.snapshot']) else F,
                 'C833_實得 loadfail_zh = %r(與「%s」逐字相同 %s;把全形冒號換成半形才相同 %s);loadok_zh 與語言表那一句逐字相同 %s' %
                 (lf, LOADFAIL_ZH, lf == LOADFAIL_ZH, (lf or '').replace('：', ':') == LOADFAIL_ZH, lo == J['t']['zh']['err.spec.snapshot'])))
    # 只量【驗收】之前的本文:驗收欄 ⑤ 自己就引了那一句,連它一起算 ⇒ 本文那一句拿掉也照樣找得到(恆綠;第一趟就是這樣寫錯)
    s266 = B10.flat(B10.sec('26-6')).split('【驗收】')[0]
    pre = '【看得見】這一半成立於 `loadAll()` 成功的時候' in s266
    pn = E['live'].get('prod_numstat_watched')
    subs.append(('⑤ 收邊帶著前提(26-6【看得見】這一半成立於 loadAll() 成功的時候)+ 該輪 numstat 對那一支 0 命中', P if (pre and pn == '') else F,
                 '26-6 那一句在 %s;C833_實得 live.prod_numstat_watched %r(空 = 0 命中)' % (pre, pn)))
    return subs, ''


def seg08():
    fn = j248

    def mk_css():
        return swap_g(fn, [show_edit(C2, 'ie_list.html', lambda s: rep1(s, '.msg.err{display:block;', '.msg.err{', 'dbffc22 ie_list.html'))]), 'git show dbffc22:ie_list.html 回傳 .msg.err 那一條拿掉 display:block'

    def mk_msg():
        return swap_g(fn, [show_edit(C2, 'ie_list.html', lambda s: rep1(s, MSG_SRC, MSG_SRC.replace("'msg '+", "'msg  '+"), 'dbffc22 ie_list.html'))]), 'git show dbffc22:ie_list.html 回傳 msg() 那一行原碼改一個字'

    def mk_cls():
        def e(d):
            d['dom']['cells']['loadok_en']['dom_msg_class'] = 'msg ok'
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C833', e)]), 'C833_實得 深拷貝 loadok_en dom_msg_class 改成 msg ok'

    def mk_cut():
        def e(d):
            t = d['dom']['cells']['loadok_vi']['dom_msg_text']
            d['dom']['cells']['loadok_vi']['dom_msg_text'] = t[:len(t) // 2]
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C833', e)]), 'C833_實得 深拷貝 loadok_vi dom_msg_text 截掉後半'

    def mk_l1():
        return swap_g(fn, [spec_block('b25_248_l1', '26-9', lambda b: rep1(b, 'L-1 ★★沒有開瀏覽器', 'L-1 ★★有開瀏覽器', '26-9'))]), '10_SPEC 複本 26-9 L-1【沒有開瀏覽器】改成【有開瀏覽器】'

    def mk_lf():
        def e(d):
            d['dom']['cells']['loadfail_zh']['dom_msg_text'] = '載入失敗:HTTP 404'
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C833', e)]), 'C833_實得 深拷貝 loadfail_zh 改成 載入失敗:HTTP 404'

    def mk_pre():
        return swap_g(fn, [spec_block('b25_248_pre', '26-6', lambda b: rep1(b, '【看得見】這一半★★成立於 `loadAll()` 成功的時候;', '【看得見】這一半★★成立;', '26-6'))]), '10_SPEC 複本 26-6 據實記那一段【看得見】這一半成立於 loadAll() 成功的時候 拿掉前提'

    def mk_ns():
        def e(d):
            d['live']['prod_numstat_watched'] = '1\t1\tie_list.html'
        return swap_g(fn, [ev_edit(B10, B10_EV0, 'C833', e)]), 'C833_實得 深拷貝 live.prod_numstat_watched 改成 1\\t1\\tie_list.html'

    rows = [
        ('① 沙盒拿掉三條 CSS 任一條 ⇒ 4 之 4 必紅', mk_css, [1]),
        ('① 沙盒拿掉 msg() 那一行原碼(改一個字)⇒ 4 之 4 必紅', mk_msg, [1]),
        ('② 讓 loadok 任一格 class 不是 msg err ⇒ 6 格那一格必紅', mk_cls, [2]),
        ('② 讓那一行與 msg() 收到的差一個字(截斷一截)⇒ 6 格那一格必紅', mk_cut, [2]),
        ('② 少驗【逐字相同】⇒ 必判量不到被截斷', META, [2]),
        ('③ 拿這六格說真畫面那一關過了 ⇒ 必判不合', mk_l1, [3]),
        ('④ 只列一句 ⇒ 必判量不出【沖掉】', STUB, [4]),
        ('④ loadfail_zh 不是逐字【載入失敗:HTTP 500】⇒ 必紅', mk_lf, [4]),
        ('⑤ 寫成【那一句話看得見】而不帶 loadAll() 成功那個前提 ⇒ 必判不合', mk_pre, [5]),
        ('⑤ 該輪 numstat 對那一支 > 0 ⇒ 必紅、必判順手修了', mk_ns, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '驗收方式欄逐字自寫 j248(dbffc22 ie_list.html 現查 + C833_實得 dom 格 + dbffc22 語言表 node 真跑 + 10_SPEC 26-9 / 26-6 / 27-6)'


# ───────────── 249 · §第二十七部 ─────────────
def gap_drop_g79():
    s = R.rd(B10.GAP)
    L = s.split('\n')
    keep = [l for l in L if not (l.startswith('|') and 'G-79' in (l.split('|')[1] if len(l.split('|')) > 1 else ''))]
    if len(keep) == len(L):
        raise AssertionError('破壞造不上去:07_GAP 沒有 G-79 那一列')
    p = os.path.join(BOX, '07_GAP_noG79.md')
    os.makedirs(BOX, exist_ok=True)
    R.wr(p, '\n'.join(keep))
    return (B10, 'GAP', p)


def seg09():
    fn = B11.seg01

    def mk_shot():
        return swap_g(fn, [evt_edit(B11, B11_EVT0, 'C833', lambda t: t + '\n{"b25_extra_shot": "shot_b25.png"}\n')]), 'C833_實得 全文(B11.ev_text 回傳)尾巴多一格 shot_b25.png'

    def mk_conf():
        def e(d):
            for v in d['screen']['cells'].values():
                if isinstance(v, dict):
                    v.pop('confirm_asked', None)
        return swap_g(fn, [ev_edit(B11, B11_EV0, 'C833', e)]), 'C833_實得 深拷貝 screen 格一律拿掉 confirm_asked(= AtlasDialog.confirm 不是替身)'

    def mk_after():
        def e(d):
            k = sorted(d['dom']['cells'])[0]
            d['dom']['cells'][k]['msg_after_render'] = 'x'
        return swap_g(fn, [ev_edit(B11, B11_EV0, 'C833', e)]), 'C833_實得 深拷貝 dom 第一格多一個 msg_after_render 量測鍵(= 寫成本節那一刻也量了重畫後)'

    def mk_pick():
        def e(t):
            t2, n = re.subn(r'("pick":\s*\{\s*"model_id":\s*)3\b', r'\g<1>4', t, count=1)
            return t2
        return swap_g(fn, [evt_edit(B11, B11_EVT0, 'C833', e)]), 'C833_實得 全文第一個 pick 的 model_id 3 改成 4'

    def mk_g79():
        return swap_g(fn, [gap_drop_g79()]), '07_GAP 複本拿掉 G-79 那一列,B10.GAP 換成複本'

    def mk_244():
        def e(b):
            first, rest = b.split('\n', 1)
            return rep1(first, 'True', 'False', '24-4 標題行') + '\n' + rest
        return swap_g(fn, [spec_block('b25_249_244', '24-4', e)]), '10_SPEC 複本 24-4 標題行【ok 為什麼仍然是 True】改成 False'

    def mk_ns():
        def e(d):
            d['live']['prod_numstat_watched'] = '1\t1\tie_list.html'
        return swap_g(fn, [ev_edit(B11, B11_EV0, 'C833', e)]), 'C833_實得 深拷貝 live.prod_numstat_watched 改成 1\\t1\\tie_list.html'

    def mk_l5():
        def e(b):
            L = b.split('\n')
            hit = [i for i, l in enumerate(L) if l.startswith('L-5 ')]
            if len(hit) != 1:
                raise AssertionError('破壞造不上去:26-9 L-5 %d 行' % len(hit))
            L[hit[0]] = rep1(L[hit[0]], '沒有量', '擋住了', '26-9 L-5')
            return '\n'.join(L)
        return swap_g(fn, [spec_block('b25_249_l5', '26-9', e)]), '10_SPEC 複本 26-9 L-5【沒有量】改成【擋住了】'

    rows = [
        ('① 讓該輪落檔多一張截圖 ⇒ 0 張那一格必紅', mk_shot, [1]),
        ('① 讓 AtlasDialog.confirm 不是替身 ⇒ 1 之 1 必紅', mk_conf, [1]),
        ('① 拿第二十七部真瀏覽器那一件頂替本節 ⇒ 必判兩部口徑混了', META, [1]),
        ('② 拿 27-3 十二格【後來量完了】寫成本節那一刻也量了 ⇒ 必判兩個口徑混成一個數字', mk_after, [2]),
        ('③ 讓前半三格任一格與落檔不同 ⇒ 3 之 3 必紅', mk_pick, [3]),
        ('③ 改成今天再查一次 ⇒ 必判不合', META, [3]),
        ('③ 10,295 那一半寫成【一樣】或【不一樣】⇒ 必判不合', STUB, [4]),
        ('④ L-4 / L-7 / L-8 那幾格(驗收欄自己寫量不到 · 不碰 129)', STUB, [5]),
        ('④ 沙盒複本從 07_GAP 拿掉 G-79 ⇒ 1 之 1 必紅', mk_g79, [6]),
        ('⑤ 沙盒讓 24-4 那一節 ok 不是 True ⇒ L-6 1 之 1 必紅', mk_244, [7]),
        ('⑤ 讓該輪 numstat 對那一支 > 0 ⇒ L-9 必紅', mk_ns, [7]),
        ('⑤ L-5 那一格寫成【擋住了】⇒ 必判不合', mk_l5, [7]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b11 seg01 判法(C833_實得 深拷貝 / 全文;07_GAP 複本換 B10.GAP;10_SPEC 複本換 B4.SPEC)'


# ───────────── 250 · §27-1(驗收方式欄逐字自寫) ─────────────
def norm_ws(s):
    return re.sub(r'\s+', '', s or '')


def j250():
    subs = []
    s271 = B10.flat(B10.sec('27-1'))
    L9 = B10.flat(B10.part_block('26-9', None))
    m = re.search(r'26-9 L-2 逐字:「(.*?)」', s271, re.S)
    q = m.group(1) if m else ''
    l2 = L9.split('\nL-3')[0].split('\nL-2 ')[-1] if '\nL-2 ' in L9 else ''
    hit = norm_ws(L9).count(norm_ws(q)) if q else 0
    subs.append(('① 引得到:27-1 逐字引的 26-9 L-2 那一句,去 26-9 現查逐字在 1 之 1', P if hit == 1 else F,
                 '27-1 引的那一句 %r;26-9 L-2 現查 %r;去掉空白之後逐字出現 %d 處' % (q[:120], ('L-2 ' + l2)[:160], hit)))
    subs.append(('① 還欠著:26-9 L-2 在本節落款那一刻仍是【沒有量】', P if ('沒有量' in l2 and '量了' not in l2.replace('沒有量', '')) else F,
                 '26-9 L-2 那一條含【沒有量】%s' % ('沒有量' in l2)))
    s266 = B10.flat(B10.sec('26-6'))
    w = '【從看不見變成看得見】'
    subs.append(('② 本節引的 26-6 結論【從看不見變成看得見】與 26-6 現查逐字相同(沒說大也沒說小)', P if (w in s271 and w in s266) else F,
                 '27-1 有那一句 %s;26-6 現查有那一句 %s' % (w in s271, w in s266)))
    il = B10.show(C2, 'ie_list.html')
    fn, n = B10.js_func(il, 'async function ctxLock(')
    # 成功那一條路的最後一句 = try 區塊裡 }catch( 之前那一行(函式體最後一行是 catch,不是那一句)
    k = fn.rfind('}catch(')
    last = [x.strip() for x in fn[:k].split('\n') if x.strip()][-1] if k > 0 else ''
    subs.append(('③ ctxLock() 最後一句 = loadAll();(沒有 await)1 之 1', P if (n == 1 and last == 'loadAll();') else F,
                 'dbffc22 ie_list.html ctxLock() %d 處,try 區塊(}catch( 之前)最後一句 %r' % (n, last)))
    L27 = B10.flat(B10.part_block('27-9', None))
    l4 = [x for x in L27.split('\n') if x.startswith('L-4 ')]
    subs.append(('④ 不得讀成【使用者真的讀到了】:27-9 L-4 逐字標著沒量 1 之 1', P if (len(l4) == 1 and '使用者真的讀到了' in l4[0] and '沒有量' in l4[0]) else F,
                 '27-9 以 L-4 起頭的行 %r' % l4))
    return subs, ''


def seg10():
    fn = j250

    def mk_l2():
        return swap_g(fn, [spec_block('b25_250_l2', '26-9', lambda b: rep1(b, '本輪沒有量。', '本輪沒有測。', '26-9'))]), '10_SPEC 複本 26-9 L-2 那一句【本輪沒有量。】改一個字成【本輪沒有測。】'

    def mk_done():
        def e(b):
            i = b.find('\nL-2 ')
            j = b.find('\nL-3 ', i)
            if i < 0 or j < 0:
                raise AssertionError('破壞造不上去:26-9 找不到 L-2 / L-3')
            return b[:i] + b[i:j].replace('沒有量', '已經量了') + b[j:]
        return swap_g(fn, [spec_block('b25_250_done', '26-9', e)]), '10_SPEC 複本 26-9 L-2 那一條【沒有量】改成【已經量了】(= 落款那一刻已標量了)'

    def mk_266():
        return swap_g(fn, [spec_block('b25_250_266', '26-6', lambda b: b.replace('從看不見變成看得見', '從看不見變成看得清楚'))]), '10_SPEC 複本 26-6 節內【從看不見變成看得見】一律改成【從看不見變成看得清楚】(說大)'

    def mk_await():
        def e(s):
            f, n = B10.js_func(s, 'async function ctxLock(')
            if n != 1:
                raise AssertionError('破壞造不上去:ctxLock() %d 處' % n)
            k = f.rfind('loadAll();')
            if k < 0:
                raise AssertionError('破壞造不上去:ctxLock() 裡沒有 loadAll();')
            return s.replace(f, f[:k] + 'await ' + f[k:], 1)
        return swap_g(fn, [show_edit(C2, 'ie_list.html', e)]), 'git show dbffc22:ie_list.html 回傳 ctxLock() 最後那一句 loadAll() 前加上 await'

    def mk_l4():
        return swap_g(fn, [spec_block('b25_250_l4', '27-9', drop_line('L-4 '))]), '10_SPEC 複本 27-9 拿掉 L-4 那一條'

    rows = [
        ('① 沙盒複本從 26-9 拿掉 L-2 那一條(或改一個字)⇒ 引得到那一格 1 之 1 必紅', mk_l2, [1]),
        ('① 讓 L-2 在本節落款那一刻已標【量了】⇒ 還欠著那一格必紅', mk_done, [2]),
        ('① 只驗引得到 ⇒ 必判不合', META, [2]),
        ('② 讓本節引的 26-6 結論與 26-6 現查那一句差一個字(說大)⇒ 必紅', mk_266, [3]),
        ('③ 沙盒在 ctxLock() 最後那一句 loadAll() 前加上 await ⇒ 沒有 await 那一格 1 之 1 必紅', mk_await, [4]),
        ('④ 把本部成績寫成【使用者真的讀到了】⇒ 必判不合', META, [5]),
        ('④ 沙盒複本拿掉 27-9 L-4 那一條 ⇒ 兩節指著同一件事那一格必紅', mk_l4, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '驗收方式欄逐字自寫 j250(10_SPEC 26-9 / 26-6 / 27-1 / 27-9 現查 + dbffc22 ctxLock() 最後一句)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(25, SEGS, sys.argv[1:]))
