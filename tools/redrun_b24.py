# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 24 批(第 231~240 條;SPEC §21-4 ~ §24-3)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  231 §21-4       :借 acc_032_recheck_b09 seg07(四個子項基線全不合 ⇒ 各道跑不了)。
  232 §22-1       :借 b09 seg08(② ④ database.py 讀進來之後 known_zone() 多一句 / 放回 try-except;③ git numstat 回傳深拷貝改刪那一格)。
  233 §22-3       :借 b09 seg09(② HEAD 樹複本除定義行外 ZONE_ALIAS 改名 換 B9.tree;④ 紅向樹子行程落檔深拷貝四個舊名改回 True)。
  234 §23-4       :借 b09 seg14(④ database.py 讀進來之後 _stage_cells() 那一行拿掉 ie_excel_ok())。
  235 §23-5       :借 b09 seg15(② ㈡ 10_SPEC 複本拿掉 20-2 換 B4.SPEC)。
  236 §23-6       :借 acc_032_recheck_b10 seg01(① B·off 少打一條;② B·on 回應改一字;③ eba42de 樹複本拿掉入口那一道擋;⑤ B·off ie_model_list 回應多一字)。
  237 §23-8       :借 b10 seg02(① 10_SPEC 複本 20-3 R-2 那一句改掉;② B9.run 子行程落檔深拷貝 get_zone_cols 改回 [])。
  238 §第二十四部 :借 b10 seg03(② ④ C830_實得 落檔深拷貝改一處)。
  239 §24-1       :借 b10 seg04(② git show 313b295 回傳改後字 / 鍵名;③ 08_CHANGE_LOG 讀進來之後 C-830 那一行加 approve_review();④ ⑥ C831_實得 落檔深拷貝 / 語言表回傳 / html 回傳改一處)。
  240 §24-3       :借 b10 seg05(① ⑤ 10_SPEC 複本 24-3 表刪一列 / 24-1 ⑥ 改數;① ③ C831_實得 落檔深拷貝改一格)。
用法:python tools\\redrun_b24.py [--seg N ...] [--redo]
"""
import copy
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b04 as B4            # noqa: E402
import acc_032_recheck_b09 as B9            # noqa: E402
import acc_032_recheck_b10 as B10           # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
BOX = os.path.join(R.BOX, 'b24')
B9_TREE0, B9_RUN0, B9_GIT0, B9_PROD0, B9_CL0 = B9.tree, B9.run, B9.git, B9.prod, B9.changelogs
B10_RUN0, B10_EV0, B10_SHOW0, B10_I18N0 = B10.run, B10.ev, B10.show, B10.i18n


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


def box_tree(tag, src):
    d = os.path.join(BOX, tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(BOX, exist_ok=True)
    shutil.copytree(src, d, ignore=shutil.ignore_patterns('.b09_ok', '__pycache__'))
    return d


def spec_cut(tag, head_re, what):
    s = R.rd(R.SPEC)
    sp = R.sec_span(s, head_re)
    if not sp:
        raise AssertionError('破壞造不上去:找不到節「%s」' % head_re)
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    os.makedirs(BOX, exist_ok=True)
    R.wr(p, s[:sp[0]] + s[sp[1]:])
    assert R.rd(p) != s
    return p, '10_SPEC 複本拿掉【%s】那一節(%d 字元)' % (what, sp[1] - sp[0])


def spec_sec_replace(tag, head_re, old, new):
    s = R.rd(R.SPEC)
    sp = R.sec_span(s, head_re)
    if not sp:
        raise AssertionError('破壞造不上去:找不到節「%s」' % head_re)
    body = s[sp[0]:sp[1]]
    n = body.count(old)
    if n == 0:
        raise AssertionError('破壞造不上去:節「%s」裡沒有「%s」' % (head_re, old))
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    os.makedirs(BOX, exist_ok=True)
    R.wr(p, s[:sp[0]] + body.replace(old, new) + s[sp[1]:])
    return p, n


def with_spec(fn, p):
    def g():
        with R.swap(B4, SPEC=p):
            return fn()
    return g


def with_prod9(fn, edit):
    """B9.prod('flask_backend/database.py') 讀進來之後改一處(edit(src) -> src2)。"""
    src0 = B9_PROD0('flask_backend/database.py')
    src1 = edit(src0)
    if src1 == src0:
        raise AssertionError('破壞造不上去:database.py 讀進來之後改不動')

    def prod2(rel):
        return src1 if rel == 'flask_backend/database.py' else B9_PROD0(rel)

    def g():
        with R.swap(B9, prod=prod2):
            return fn()
    return g


def with_ev(fn, key, edit):
    """B10.ev(key) 讀進來之後深拷貝改一處。"""
    d0 = B10_EV0(key)
    d1 = copy.deepcopy(d0)
    edit(d1)
    if d1 == d0:
        raise AssertionError('破壞造不上去:%s_實得 深拷貝改不動' % key)

    def ev2(k):
        return copy.deepcopy(d1) if k == key else B10_EV0(k)

    def g():
        with R.swap(B10, ev=ev2):
            return fn()
    return g


def with_show10(fn, sha, rel, edit):
    """B10.show(sha, rel) 的回傳改一處。"""
    s0 = B10_SHOW0(sha, rel)
    s1 = edit(s0)
    if s1 == s0:
        raise AssertionError('破壞造不上去:git show %s:%s 回傳改不動' % (sha, rel))

    def show2(a, b):
        return s1 if (a, b) == (sha, rel) else B10_SHOW0(a, b)

    def g():
        with R.swap(B10, show=show2):
            return fn()
    return g


# ───────────── 231 · §21-4 ─────────────
def seg01():
    fn = B9.seg07
    rows = [
        ('① 沙盒複本把 else: zones_order = ie_zones_for(seg) 那一行改掉內容(行號不動)⇒ 比內容必紅', STUB, [1]),
        ('① 只比行號仍綠 ⇒ 必判量法不合', STUB, [1]),
        ('① 那一行不在了讀成【已修掉】⇒ 必判不合', STUB, [1]),
        ('② 拿掉三道守衛任一道 ⇒ 七格少一格必紅', STUB, [2]),
        ('② 讓 EXCEL_ZONE_ORDER 四段任一段為空 ⇒ 四格那一格必紅', STUB, [2]),
        ('② 只查前兩道 ⇒ 必判量不到', STUB, [2]),
        ('③ 沙盒 Excel 複本整段拿掉某一段 ⇒ 下一行的記號必須被打到', STUB, [3]),
        ('④ ㈠ 讓 ie_zones_with_source(ZZ假段) 不回 db ⇒ 必紅', STUB, [4]),
        ('④ ㈡ 讓它回 ok:true ⇒ 必紅', STUB, [4]),
        ('④ ㈢ 讓擋它的是另一道(error 不是逐字【段別不合法(實得 \'ZZ假段\')】)⇒ 必紅', STUB, [4]),
        ('④ 只看 ok:false 就判過 ⇒ 必判不合', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg07 判法(四個子項基線全不合 ⇒ 各道跑不了)'


# ───────────── 232 · §22-1 ─────────────
KZ_TAIL = '    if (segment, z) in ZONE_ALIAS:\n        return True\n    return False'


def kz_edit(new_tail):
    def e(src):
        a, b, body, _ = B9.func_span(src, 'known_zone')
        if not body.rstrip().endswith(KZ_TAIL):
            raise AssertionError('破壞造不上去:known_zone() 函式體結尾不是那兩句')
        i = body.rstrip().rfind(KZ_TAIL)
        body2 = body[:i] + new_tail + body.rstrip()[i + len(KZ_TAIL):] + body[len(body.rstrip()):]
        return src.replace(body, body2, 1)
    return e


def seg02():
    fn = B9.seg08

    def mk_more():
        tail = '    if (segment, z) in ZONE_ALIAS:\n        return True\n    z = z   # B24:多一句\n    return False'
        return with_prod9(fn, kz_edit(tail)), 'database.py 讀進來之後(B9.prod 那一步)known_zone() 最後 return False 前面多一句【z = z】'

    def mk_del():
        def git2(*a, raw=False):
            if not raw and a[:3] == ('show', '--numstat', '--format='):
                rc, out = B9_GIT0(*a, raw=raw)
                return rc, out.replace('25\t9\t', '25\t0\t')
            return B9_GIT0(*a, raw=raw)

        def g():
            with R.swap(B9, git=git2):
                return fn()
        return g, 'git show --numstat fc74882 的回傳深拷貝,刪那一格 9 改成 0(加那一格 25 不動)'

    def mk_try():
        tail = ('    try:\n        if z in (ie_zones_for(segment) or []):\n            return True\n    except Exception:\n        pass\n' + KZ_TAIL)
        return with_prod9(fn, kz_edit(tail)), 'database.py 讀進來之後 known_zone() 結尾那兩句前面放回 try: if z in (ie_zones_for(segment) or []): return True / except Exception: pass'

    rows = [
        ('② 沙盒讓 known_zone() 函式體多一句 ⇒ 1 之 1 必紅', mk_more, [2]),
        ('③ 讓 numstat 刪那一格 ≠ 9(例 0)⇒ 必紅', mk_del, [3]),
        ('③ 只驗加 25 ⇒ 必判量不到', META, [3]),
        ('④ 沙盒把 ie_zones_for 那一條 try/except 放回 known_zone() ⇒ 處數 > 0 必紅', mk_try, [4]),
        ('④ 只用【現在沒有了】證 ⇒ 必判不合', META, [4]),
        ('① 把 -c 擺在 show 之後 ⇒ 兩邊都空 ⇒ 必判假的過', STUB, [1]),
        ('① 那 9 行任一字不同 ⇒ 必紅', STUB, [1]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg08 判法(② ④ database.py 讀進來之後改 known_zone();③ git numstat 回傳深拷貝改一格)'


# ───────────── 233 · §22-3 ─────────────
def seg03():
    fn = B9.seg09

    def mk_one():
        h = B9.head()
        red = box_tree('s03_alias1', B9_TREE0(h))
        w = re.compile(r'\bZONE_ALIAS\b')
        changed = []
        for dp, _, fs in os.walk(red):
            for f in fs:
                if not f.endswith('.py'):
                    continue
                p = os.path.join(dp, f)
                s = R.rd(p)
                L = s.split('\n')
                n = 0
                for i, l in enumerate(L):
                    is_def = (f == 'database.py' and os.path.basename(dp) == 'flask_backend' and l.startswith('ZONE_ALIAS = {'))
                    if w.search(l) and not is_def:
                        L[i] = w.sub('ZONE_ALIAS_B24OLD', l)
                        n += 1
                if n:
                    R.wr(p, '\n'.join(L))
                    changed.append('%s ×%d' % (os.path.relpath(p, red).replace(os.sep, '/'), n))
        if not changed:
            raise AssertionError('破壞造不上去:HEAD 樹複本裡沒有可改名的 ZONE_ALIAS')

        def t2(sha):
            return red if sha == h else B9_TREE0(sha)

        def g():
            with R.swap(B9, tree=t2):
                return fn()
        return g, 'HEAD 樹複本:除 flask_backend/database.py 定義行【ZONE_ALIAS = {】之外,全樹 .py 裡出現 ZONE_ALIAS 的行一律改名 ZONE_ALIAS_B24OLD(%s)⇒ 會叫只剩那一行定義行(= 22-1 那一刀沒落地)' % changed[:8]

    def mk_true():
        def run2(sha_or_tree, tag, cfg, excel=True, user=False, xpath=None):
            r = B9_RUN0(sha_or_tree, tag, cfg, excel=excel, user=user, xpath=xpath)
            if tag == 's09_red':
                o = copy.deepcopy(r[0])
                ks = [k for k in o if k.startswith('known ')]
                if not ks:
                    raise AssertionError('破壞造不上去:s09_red 落檔沒有 known 鍵')
                for k in ks:
                    o[k] = True
                r = (o,) + tuple(r[1:])
            return r

        def g():
            with R.swap(B9, run=run2):
                return fn()
        return g, 's09_red 子行程落檔(5d6fadb 紅向樹,ie_zones_for 那一條路已拿掉)深拷貝,四個舊名 known 一律改成 True(= 拿掉那一條路之後四個舊名仍全 True)'

    rows = [
        ('② 現在重跑量到【會叫】仍 = 1 ⇒ 必判 22-1 那一刀沒落地', mk_one, [2]),
        ('② 把落款那一刻與現在的口徑混成一個數 ⇒ 必判不合', META, [2]),
        ('④ 在 22-1 之前的碼上拿掉 ie_zones_for 那一條路,四個舊名仍全 True ⇒ 必判那三句註解不是假的', mk_true, [4]),
        ('① 沙盒多一處真的叫 ZONE_ALIAS ⇒ 三格任一格不同必紅', STUB, [1]),
        ('① 【會叫 = 1】而那 1 處不是定義行 L2643 ⇒ 必判不得當死碼證', STUB, [1]),
        ('③ 沙盒複本拿掉三處註解任一處 ⇒ 3 之 3 必紅', STUB, [3]),
        ('③ 只因行號漂判不合 ⇒ 必判判準錯', STUB, [3]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg09 判法(② HEAD 樹複本 ZONE_ALIAS 改名換 B9.tree;④ 紅向樹子行程落檔深拷貝)'


# ───────────── 234 · §23-4 ─────────────
SC_LINE = "if ie_excel_ok() and _XLS.excel_col_nature(seg, z, k) == '公式':"


def seg04():
    fn = B9.seg14

    def mk_line():
        def e(src):
            a, b, body, _ = B9.func_span(src, '_stage_cells')
            if body.count(SC_LINE) != 1:
                raise AssertionError('破壞造不上去:_stage_cells() 裡【%s】%d 處' % (SC_LINE, body.count(SC_LINE)))
            return src.replace(body, body.replace(SC_LINE, "if _XLS.excel_col_nature(seg, z, k) == '公式':   # B24:拿掉 Excel 讀得到那一道"), 1)
        return with_prod9(fn, e), 'database.py 讀進來之後 _stage_cells() 那一行【%s】拿掉 ie_excel_ok() and(= 拿掉那一行的守衛)' % SC_LINE

    rows = [
        ('④ 沙盒拿掉 _stage_cells() 裡 if ie_excel_ok() and …== \'公式\' 那一行 ⇒ 1 之 1 必紅', mk_line, [5]),
        ('④ 被換掉的欄只比 12 這個數、沒逐欄點名 ⇒ 必判不合', META, [5]),
        ('① 讓任一格不是全新複本、或開場 snapshot ≠ 3 筆 ⇒ 必判起手不同', STUB, [1]),
        ('② 讓 A·off 欄集量成 26(或 B·off 量成 12)⇒ 必判碼沒換到', STUB, [2]),
        ('③ 讓 B·off 的 lock_model() 回 ok:false ⇒ 必判範圍溢出了', STUB, [3]),
        ('③ 四格任一格不是 ok:true ⇒ 必紅', STUB, [3]),
        ('⑤ 讓 B·off 那一筆 snapshot 內容改一個位元組而筆數仍 3 ⇒ 逐位元比必紅', STUB, [4]),
        ('⑤ 只比那兩列仍綠 ⇒ 必判量法恆綠', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg14 判法(④ database.py 讀進來之後改 _stage_cells() 那一行)'


# ───────────── 235 · §23-5 ─────────────
def seg05():
    fn = B9.seg15

    def mk_no202():
        p, made = spec_cut('b24_no202', r'^#+\s+[★ ]*20-2(?![\d-])', '20-2')
        return with_spec(fn, p), made

    rows = [
        ('② 間接證:沙盒複本拿掉 20-2 那一條 ⇒ 1 之 1 必紅', mk_no202, [3]),
        ('① 沙盒讓 B·off 任一分區(含 主流 / 成型主區)拿得到欄 ⇒ 四格那一格必紅', STUB, [1]),
        ('② 129 那一台寫成【所以 129 上不會停】⇒ 必判不合(驗收欄自己寫量不到 · 不碰 129)', STUB, [2]),
        ('③ 沙盒複本拿掉 C-509 那一句或 20-3 R-2 那一句任一處 ⇒ 2 之 2 必紅', STUB, [4]),
        ('④ 讓 20-4 ① 不在清單上或不標【等 Jim】⇒ 必紅', STUB, [5]),
        ('④ 【已寫進 02_OUT】那一句實查 02_OUT 命中 0 ⇒ 必紅;只信那一句不去查 ⇒ 必判不合', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg15 判法(② ㈡ 10_SPEC 複本拿掉 20-2 換 B4.SPEC)'


# ───────────── 236 · §23-6 ─────────────
def run10_edit(tag0, cfg_edit=None, out_edit=None, tree_red=None):
    """B10.run 換掉:tag == tag0 那一趟 cfg 改 / 落檔深拷貝改 / 用紅向樹(tree_red = (sha, 樹路徑))。"""
    def run2(sha, tag, cfg, excel=True):
        if tag != tag0:
            return B10_RUN0(sha, tag, cfg, excel=excel)
        c = copy.deepcopy(cfg)
        if cfg_edit:
            cfg_edit(c)
        if tree_red:
            def t2(s):
                return tree_red[1] if s == tree_red[0] else B9_TREE0(s)
            with R.swap(B9, tree=t2):
                o = B10_RUN0(sha, tag, c, excel=excel)
        else:
            o = B10_RUN0(sha, tag, c, excel=excel)
        if out_edit:
            o = copy.deepcopy(o)
            out_edit(o)
        return o

    return run2


def seg06():
    fn = B10.seg01

    def with_run(run2):
        def g():
            with R.swap(B10, run=run2):
                return fn()
        return g

    def mk_drop():
        def ce(c):
            c['http'] = [u for u in c['http'] if u != B10.SIX[-1]]
        return with_run(run10_edit('s01_B_off', cfg_edit=ce)), 'B·off 那一趟 6 條 GET 少打最後一條 %s(cfg 深拷貝拿掉一條)' % B10.SIX[-1]

    def mk_char():
        u = '/api/ie_model_list'

        def oe(o):
            t = o['http'][u]['text']
            i = next((j for j, ch in enumerate(t) if ch.isdigit()), None)
            if i is None:
                raise AssertionError('破壞造不上去:B·on %s 回應裡沒有數字可換' % u)
            o['http'][u]['text'] = t[:i] + ('1' if t[i] != '1' else '2') + t[i + 1:]
            assert len(o['http'][u]['text']) == len(t)
        return with_run(run10_edit('s01_B_on', out_edit=oe)), 'B·on 那一趟落檔深拷貝,%s 回應全文第一個數字換成另一個數字(長度不變、內容差一個字)' % u

    def mk_gate():
        th = B9_TREE0(B10.B0)
        red = box_tree('s06_eba_nogate', th)
        dp = os.path.join(red, 'flask_backend', 'database.py')
        n = R.rd(dp).replace('\r\n', '\n')
        a, b, body, _ = B9.func_span(n, 'get_model_ie_sheet')
        if 'if not ie_excel_ok():' not in body:
            raise AssertionError('破壞造不上去:eba42de get_model_ie_sheet 裡沒有【if not ie_excel_ok():】')
        n2 = n.replace(body, body.replace('if not ie_excel_ok():', 'if False:   # B24:拿掉入口那一道擋', 1), 1)
        assert n2 != n
        R.wr(dp, n2)
        return with_run(run10_edit('s01_B_off', tree_red=(B10.B0, red))), 'eba42de 樹複本 database.py get_model_ie_sheet()(L%d~L%d)第一個【if not ie_excel_ok():】改成【if False:】,B·off 那一趟跑在這顆樹上' % (a, b)

    def mk_delta():
        u = '/api/ie_model_list'

        def oe(o):
            o['http'][u]['text'] = o['http'][u]['text'] + ' '
        return with_run(run10_edit('s01_B_off', out_edit=oe)), 'B·off 那一趟落檔深拷貝,%s 回應全文尾端多一個空白(= B 的 on / off 差與 A 的不一樣)' % u

    rows = [
        ('① 6 條 GET 少打一條 ⇒ 必判母體不是那一個', mk_drop, [1]),
        ('② 讓 A·on 與 B·on 長度相同而內容差一個字 ⇒ 逐字比必紅', mk_char, [2]),
        ('② 只比 bytes 仍綠 ⇒ 必判量法恆綠', META, [2]),
        ('③ 沙盒拿掉 get_model_ie_sheet() 入口那一道擋 ⇒ error_key 不是 err.spec.unreadable 或 bytes ≠ 414 ⇒ 必紅', mk_gate, [3]),
        ('④ (c) 讓 /api/ie_model_list 的 on/off 差在 A 與 B 之間不一樣 ⇒ 必判那個差是本改動造成的', mk_delta, [5]),
        ('④ (b) 沙盒讓 /api/ie_zones 那一支真的叫那三支任一支 ⇒ 必紅', STUB, [4]),
        ('④ (b) 只 grep 到名字就判【會叫】⇒ 必判不合', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg01 判法(B10.run 換掉:cfg / 落檔深拷貝改一處 / eba42de 紅向樹)'


# ───────────── 237 · §23-8 ─────────────
def seg07():
    fn = B10.seg02

    def mk_r2():
        p, n = spec_sec_replace('b24_203_r2', r'^#+\s+[★ ]*20-3(?![\d-])', '不是另一份看起來很正常的清單', '是另一份清單')
        return with_spec(fn, p), '10_SPEC 複本 20-3 裡【不是另一份看起來很正常的清單】%d 處改成【是另一份清單】(= 拿掉 R-2 那一句)' % n

    def mk_gzc():
        def run2(sha_or_tree, tag, cfg, excel=True, user=False, xpath=None):
            r = B9_RUN0(sha_or_tree, tag, cfg, excel=excel, user=user, xpath=xpath)
            if tag == 'b10s02_off':
                o = copy.deepcopy(r[0])
                o['gzc cutting/ATOM'] = []
                r = (o,) + tuple(r[1:])
            return r

        def g():
            with R.swap(B9, run=run2):
                return fn()
        return g, 'b10s02_off 子行程落檔深拷貝,get_zone_cols(cutting, ATOM) 改成回 [](不是 None)'

    rows = [
        ('① 沙盒複本拿掉 20-3 R-2 那一句 ⇒ 1 之 1 必紅', mk_r2, [1]),
        ('② 讓三格任一格不合(get_zone_cols() 不回 None)⇒ 必紅', mk_gzc, [2]),
        ('③ 沙盒真的拿掉 ① 那一道守衛再量 screen_cols() ⇒ 應得 14 欄;仍得 None ⇒ 必判 ② 自己有一道守衛', STUB, [3]),
        ('③ 不跑這一案就判過 ⇒ 必判判不出一道與兩道', STUB, [3]),
        ('④ 沙盒在 23 個 html 任一個加一處 err.spec.unreadable(或拿掉 except Exception: pass)⇒ 那一格必紅', STUB, [4]),
        ('⑤ 讓 20-4 ① 不在清單上或不標【等 Jim】⇒ 必紅', STUB, [5]),
        ('⑤ 沙盒複本從 07_GAP 拿掉 G-79(或把它標完成)⇒ 必紅', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg02 判法(① 10_SPEC 複本換 B4.SPEC;② B9.run 子行程落檔深拷貝)'


# ───────────── 238 · §第二十四部 ─────────────
def seg08():
    fn = B10.seg03

    def mk_mip():
        def e(d):
            k = sorted(d['probe'])[0]
            d['probe'][k]['mip_rows'] = 4
        return with_ev(fn, 'C830', e), 'C830_實得 落檔深拷貝,probe 第一格 model_ie_process 列數 5 改成 4'

    def mk_rename():
        def e(d):
            r = d['http']['B_on']['routes']
            u = '/api/ie_model_list'
            if u not in r:
                raise AssertionError('破壞造不上去:C830 B_on routes 沒有 %s' % u)
            r['/api/ie_model_list_b24'] = r.pop(u)
        return with_ev(fn, 'C830', e), 'C830_實得 落檔深拷貝,http B_on routes 裡 /api/ie_model_list 換名 /api/ie_model_list_b24'

    def mk_post():
        def e(d):
            d['http']['A_on']['b24_post'] = {'/api/model/3/ie_row': {'method': 'POST'}}
        return with_ev(fn, 'C830', e), 'C830_實得 落檔深拷貝,http A_on 多一格 POST /api/model/3/ie_row'

    def mk_lock():
        def e(d):
            r = d['http']['A_on']['routes']
            r['/api/model/3/lock'] = copy.deepcopy(r[sorted(r)[0]])
        return with_ev(fn, 'C830', e), 'C830_實得 落檔深拷貝,http A_on routes 多一條 /api/model/3/lock(= lock 算進 GET 那一叢)'

    rows = [
        ('② model_ie_process 列數 ≠ 5 ⇒ 必紅', mk_mip, [2]),
        ('② 拿今天重量的數頂替該輪落檔那幾格 ⇒ 必判不合', META, [2]),
        ('② ie_process 0 列記成【命中 0】⇒ 必判兩個類別混了', META, [2]),
        ('④ 讓 GET 少一條或換名 ⇒ 6 之 6 必紅', mk_rename, [4]),
        ('④ 該輪落檔有 POST ⇒ 0 筆那一格必紅', mk_post, [4]),
        ('④ 把 lock 那一條算進 GET ⇒ 必判不合', mk_lock, [4]),
        ('① L-1 129 那一半寫成【所以那一台也一樣】⇒ 必判不合', STUB, [1]),
        ('① 瀏覽器那一半:讓該輪落檔多一張截圖 ⇒ 0 之 0 必紅', STUB, [1]),
        ('③ 沙盒拿掉 except Exception: pass 或兩處 get_zone_cols(...) or [] 任一行 ⇒ 3 之 3 必紅', STUB, [3]),
        ('③ 該輪 numstat 那三處 > 0 ⇒ 必紅', STUB, [3]),
        ('⑤ L-6 129 那一半量不到', STUB, [5]),
        ('⑤ 沙盒複本從 07_GAP 拿掉那一件 ⇒ 1 之 1 必紅', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg03 判法(② ④ C830_實得 落檔深拷貝改一處)'


# ───────────── 239 · §24-1 ─────────────
def seg09():
    fn = B10.seg04
    DB = 'flask_backend/database.py'

    def mk_after():
        a1 = B10.AFTER1
        return (with_show10(fn, B10.C1, DB, lambda s: s.replace(a1, a1.replace('系統不會改用', '系統會改用'), 1)),
                'git show 313b295:database.py 回傳,【改後】那一句裡【系統不會改用】改成【系統會改用】')

    def mk_key():
        def e(s):
            a, b, body, _ = B9.func_span(s, 'lock_model')
            if "'notice'" not in body:
                raise AssertionError("破壞造不上去:313b295 lock_model() 裡沒有 'notice'")
            return s.replace(body, body.replace("'notice'", "'notice_b24'"), 1)
        return with_show10(fn, B10.C1, DB, e), "git show 313b295:database.py 回傳,lock_model() 函式體內鍵名 'notice' 全改成 'notice_b24'"

    def mk_cl():
        def cl2():
            d = B9_CL0()
            for k, t in d.items():
                L = t.split('\n')
                hit = [i for i, l in enumerate(L) if 'C-830' in l and ('G-79' in l or 'R-2' in l)]
                if hit:
                    L[hit[0]] = L[hit[0]] + ' approve_review()'
                    d[k] = '\n'.join(L)
                    return d
            raise AssertionError('破壞造不上去:08_CHANGE_LOG 裡沒有 C-830 那一行')

        def g():
            with R.swap(B9, changelogs=cl2):
                return fn()
        return g, '08_CHANGE_LOG 讀進來之後,C-830 那一行(## C-830 . 2026-08-23 . G-79 R-2 …)尾端加【 approve_review()】'

    def mk_cnt():
        def e(d):
            d['screen']['B_on']['i18n_key_count'] = 296
        return with_ev(fn, 'C831', e), 'C831_實得 落檔深拷貝,screen B_on i18n_key_count 297 改成 296(改前改後差 ≠ 3)'

    def mk_zh():
        def i2(sha_or_path, keys, vars_=None):
            J = B10_I18N0(sha_or_path, keys, vars_)
            if sha_or_path == B10.C1:
                J = copy.deepcopy(J)
                z = J['t']['zh']['err.spec.unreadable']
                J['t']['zh']['err.spec.unreadable'] = z[:-1]
            return J

        def g():
            with R.swap(B10, i18n=i2):
                return fn()
        return g, '313b295 語言表 node 回傳深拷貝,zh 欄 err.spec.unreadable 少最後一個字'

    def mk_se():
        def e(d):
            d['sheet']['B_off']['sheet']['spec_error'] = ''
        return with_ev(fn, 'C831', e), 'C831_實得 落檔深拷貝,sheet B_off spec_error 改成空字串(少掉原句)'

    def mk_screen():
        return (with_show10(fn, B10.C1, 'ie_list.html', lambda s: s + '\n<script>msg(r.spec_error,false);</script>\n'),
                'git show 313b295:ie_list.html 回傳尾端加一行 msg(r.spec_error,false)(= 把 spec_error 上畫面)')

    rows = [
        ('② 沙盒複本把 ①~⑤ 任一處的【改後】字換掉 ⇒ 1 之 1 / 0 之 0 必紅', mk_after, [2]),
        ('② 拿掉四個鍵名任一個 ⇒ 4 之 4 必紅', mk_key, [2]),
        ('③ 讓 C-830 那一份交接句含 approve_review() 那一處 ⇒ 必判是抄來的', mk_cl, [3]),
        ('④ 讓改前改後代碼數差 ≠ 3 ⇒ 必紅', mk_cnt, [4]),
        ('④ zh 欄與後端原句差一個字 ⇒ 必紅', mk_zh, [4]),
        ('⑥ 沙盒讓 spec_error 那一格少掉原句 ⇒ 1 之 1 必紅', mk_se, [6]),
        ('⑥ 讓三個 html 任一個把 spec_error 上畫面 ⇒ 恰 0 那一格必紅', mk_screen, [6]),
        ('① 拿標題的【五處】當事實、只驗五條 ⇒ 必判不合', META, [1]),
        ('⑤ 沙盒拿掉兩份 html 任一份的 r.error_key 判斷式 ⇒ 2 之 2 必紅', STUB, [5]),
        ('⑧ 拿現在的 AtlasI18n 處數頂替落款那一輪的 0 ⇒ 必判兩個口徑混了', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg04 判法(git show 回傳 / 08_CHANGE_LOG / C831_實得 / 語言表回傳 各改一處)'


# ───────────── 240 · §24-3 ─────────────
def seg10():
    fn = B10.seg05
    H243 = r'^#+\s+[★ ]*24-3(?![\d-])'

    def mk_row():
        ln = R.spec_line(H243, '| `lock_model()` `ok`')
        p = R.spec_copy_sec('b24_243_row', H243, ln, '')
        return with_spec(fn, p), '10_SPEC 複本 24-3 表上【lock_model() ok】那一列整列拿掉(= 少比一格那一列):%r' % ln[:60]

    def mk_cell():
        def e(d):
            d['lock']['B_off']['lock_ret']['error_key'] = 'err.b24'
        return with_ev(fn, 'C831', e), 'C831_實得 落檔深拷貝,lock B_off lock_ret error_key err.spec.snapshot 改成 err.b24(一格與表不同)'

    def mk_ctl():
        def e(d):
            d['control_on_A_vs_B']['lock']['diff_keys'] = ['/spec_error']
        return with_ev(fn, 'C831', e), 'C831_實得 落檔深拷貝,control_on_A_vs_B lock 那一格差異鍵 /code_dir 改成 /spec_error(格數仍 1)'

    def mk_cnt():
        p, n = spec_sec_replace('b24_241_cnt', r'^#+\s+[★ ]*24-1(?![\d-])', '294 → **297** 個代碼', '294 → **298** 個代碼')
        return with_spec(fn, p), '10_SPEC 複本 24-1 ⑥【294 → 297 個代碼】%d 處改成【294 → 298】' % n

    rows = [
        ('① 那張表少比一格 ⇒ 必判不算', mk_row, [1]),
        ('① 任一格與落檔不同 ⇒ 必紅', mk_cell, [1]),
        ('① 拿今天重量頂替而沒先還原到那一刻 ⇒ 必判不合', META, [1]),
        ('③ 讓控制組任一格差異落在 code_dir 以外的鍵(格數仍 1)⇒ 6 之 6 必紅', mk_ctl, [3]),
        ('③ 只驗格數 ⇒ 必判照樣過、不合', META, [3]),
        ('⑤ 讓代碼數那一列與 24-1 ⑥ 對不上 ⇒ 必判其中一處過期', mk_cnt, [5]),
        ('② ie_excel_ok 四格從沙盒設定反推 ⇒ 必判量不到它真的讀到沒有', STUB, [2]),
        ('② 讓被測那一支回的值與設定不同 ⇒ 必紅', STUB, [2]),
        ('④ 讓 screen 那 23 格任一格落在語言表以外 ⇒ 23 之 23 必紅', STUB, [4]),
        ('④ shown A 與 B 差一個字 ⇒ 必紅', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b10 seg05 判法(① ⑤ 10_SPEC 複本換 B4.SPEC;① ③ C831_實得 落檔深拷貝)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(24, SEGS, sys.argv[1:]))
