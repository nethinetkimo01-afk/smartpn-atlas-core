# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 23 批(第 221~230 條;SPEC §19-4 ~ §21-3)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  221 §19-4       :借 acc_032_recheck_b08 seg13(③ 對照組:ie_zones 子行程落檔深拷貝改一處 / 量表拿掉對照組;⑤ 10_SPEC 複本換 B4.SPEC)。
  222 §第二十部   :驗收方式欄逐字自寫 j222(① ㈠ C-827 那一輪產品 commit 數、㈡ b08_scan.json 本輪重量(heavy 類 4)裡那 7 頁真畫面;
                    ② C827_實得 落檔截圖數;③ C-827 那一支 _c827_xls.py 原樣跑在 HEAD 樹複本 + 塞一條 getattr 動態呼叫的紅向樹;④ 量不到;⑤ C-825 那兩支今天重算)。
  223 §20-1-a     :借 b08 seg14(A 組子行程落檔深拷貝改一欄名)。
  224 §20-3       :借 b08 seg15(R-6 要碰 129,量不到)。
  225 §20-4       :借 acc_032_recheck_b09 seg01(10_SPEC 複本換 B4.SPEC;git 回傳深拷貝改一處;HEAD 樹複本加一份分區定義換 B9.tree)。
  226 §20-5       :借 b09 seg02(HEAD 樹複本拿掉 get_model_ie_sheet() 那一道 if not ie_excel_ok() 換 B9.tree;量表拿掉對照組)。
  227 §第二十一部 :借 b09 seg03(④ 紅向樹那一條改成靜態呼叫)。
  228 §21-1-a     :借 b09 seg04(子行程落檔深拷貝改一處;量表拿掉 ㈠;10_SPEC 複本刪 19-4 換 B4.SPEC)。
  229 §21-1-b     :借 b09 seg05(HEAD 樹複本加 ZONES_FALLBACK 換 B9.tree;量表參數;database.py 讀進來之後改 docstring 一句)。
  230 §21-3       :借 b09 seg06(R-7 要碰 129,量不到)。
用法:python tools\\redrun_b23.py [--seg N ...] [--redo]
"""
import copy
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
import acc_032_recheck_b09 as B9            # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
BOX = os.path.join(R.BOX, 'b23')
B8_RIT0, B8_NEED0 = B8.run_in_tree, B8.need
B9_TREE0, B9_RUN0, B9_GIT0, B9_PROD0 = B9.tree, B9.run, B9.git, B9.prod
ME = sys.modules[__name__]


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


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


def STUB():
    raise AssertionError('破壞造不上去:這一道只在基線過時才造(基線不過的道由 go() 先判跑不了)')


META = '這一道改的是【報告怎麼寫 / 量法換成另一把尺】,不是被測的東西;同一個驗收子項在沙盒上沒有可造的輸入讓它翻(判法第 3 條:破壞要造在庫 / 程式樹 / 文件複本上)'


def box_tree(tag, src):
    """把一顆樹複本(src)整顆再拷一份到 redrun\\b23\\<tag>(每道一份,先刪舊的)。"""
    d = os.path.join(BOX, tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(BOX, exist_ok=True)
    shutil.copytree(src, d, ignore=shutil.ignore_patterns('.b09_ok', '__pycache__'))
    return d


def spec_cut(tag, head_re, what):
    """10_SPEC.md 複本,把 head_re 那一節(到下一個同級或更高標題)整段拿掉。"""
    s = R.rd(R.SPEC)
    sp = R.sec_span(s, head_re)
    if not sp:
        raise AssertionError('破壞造不上去:找不到節「%s」' % head_re)
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    os.makedirs(BOX, exist_ok=True)
    R.wr(p, s[:sp[0]] + s[sp[1]:])
    assert R.rd(p) != s
    return p, '10_SPEC 複本拿掉【%s】那一節(%d 字元)' % (what, sp[1] - sp[0])


def spec_sec_replace_all(tag, head_re, old, new):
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
        with R.swap(B8.B4, SPEC=p):
            return fn()
    return g


# ───────────── 221 · §19-4 ─────────────
def seg01():
    fn = B8.seg13
    FAKE = ['B08假區甲', 'B08假區乙', 'B08假區丙']

    def mk_ctrl():
        def rit(code, tree_path, tag, env_extra=None):
            g, rc, err = B8_RIT0(code, tree_path, tag, env_extra)
            if tag == 'zsrc' and g is not None:
                g = copy.deepcopy(g)
                for k in ('ie_zones_with_source', 'ie_zones_for'):
                    if k in g['舊表 0 列']['stitching'] or k == 'ie_zones_for':
                        g['舊表 0 列']['stitching'][k] = list(FAKE)
            return g, rc, err

        def g():
            with R.swap(B8, run_in_tree=rit):
                return fn()
        return g, 'ie_zones 子行程落檔(b08_run_zsrc.json)讀進來後深拷貝,【舊表 0 列】那一格 stitching 分區清單換成那三個假分區 %s(= 沒回原來那一份)' % FAKE

    def mk_noctl():
        g = R.patched(fn, [("a0, a3 = g['舊表 0 列']['stitching'], g['舊表 3 列']['stitching']",
                            "a0, a3 = {}, g['舊表 3 列']['stitching']      # B23:只量【塞了 3 列】那一格,不量對照組")])
        return g, '量表參數:③ 不量【舊表 0 列】那一格(只留塞了 3 列那一格)'

    def mk_no211a():
        p, made = spec_cut('b23_no211a', r'^#+\s+[★ ]*21-1-a(?![\d-])', '21-1-a')
        return with_spec(fn, p), made

    def mk_211a_noedit():
        p, n = spec_sec_replace_all('b23_211a_edit', r'^#+\s+[★ ]*21-1-a(?![\d-])', '/ie-edit', '/ie-頁')
        return with_spec(fn, p), '10_SPEC 複本 21-1-a 那一節裡【/ie-edit】%d 處全改成【/ie-頁】(更正本段那一句改掉)' % n

    rows = [
        ('③ 舊表 0 列那一格分區清單沒回原來那一份 ⇒ 必紅', mk_ctrl, [3]),
        ('③ 只量【塞了 3 列】那一格 ⇒ 必判證明不了是舊列贏', mk_noctl, [3]),
        ('① 把 5 / 5 / 1 相加成 11 去對 ⇒ 必判口徑混了', STUB, [1]),
        ('① 沙盒讓 /ie-edit 少一條 ⇒ 那一格必紅、另兩格不動', STUB, [1]),
        ('② 沙盒只往舊表塞 3 列而分區清單沒換 ⇒ 必判本節前提垮了', STUB, [2]),
        ('② 讓它換了卻在 stderr 印一行告警 ⇒ 【沒有提示】必紅', STUB, [2]),
        ('② 只讀碼推不動態量 ⇒ 必判不算數', STUB, [2]),
        ('④ 本節落款那一刀產品碼差 > 0 位元 ⇒ 必紅', STUB, [4]),
        ('④ 把那一件從 07_GAP / 順序表 / 00_待辦 拿掉 ⇒ 必判用跳過解決', STUB, [4]),
        ('⑤ 沙盒拿掉 21-1-a ⇒ 1 之 1 必紅、本段必判仍是未被更正的舊說法', mk_no211a, [5]),
        ('⑤ 沙盒改掉 21-1-a 更正本段那一句 ⇒ 1 之 1 必紅', mk_211a_noedit, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg13 判法(③ 子行程落檔深拷貝改一處 / 量表拿掉對照組;⑤ 10_SPEC 複本換 B4.SPEC)'


# ───────────── 222 · §第二十部 ─────────────
C827 = os.path.join(DC, '9_歸檔', '歷史實得_C編號', 'C827_實得_20260823.json')
CALL = "getattr(db, 'get_' + 'zone_cols')"
SCAN = None          # None ⇒ B8.need('b08_scan.json');紅向時換成深拷貝
C827J = None         # None ⇒ 讀 C827 落檔;紅向時換成深拷貝


def seg_match(pat, url):
    a, b = pat.strip('/').split('/'), url.strip('/').split('/')
    return len(a) == len(b) and all(x == y or (x.startswith('<') and x.endswith('>')) for x, y in zip(a, b))


def j222():
    subs = []
    rc, lg = B9.git('log', '--format=%h', '%s..%s^' % (B9.T0, B9.T1))
    between = [x for x in lg.split('\n') if x]
    scan = ME.SCAN if ME.SCAN is not None else B8.need('b08_scan.json')
    rows = scan['各角色']['admin']['rows']
    seven = []
    for path, func, html, r_, w_ in B8.OLD7:
        hit = [r for r in rows if seg_match(path, r['url'])]
        opened = bool(hit) and all(r.get('http') == 200 and seg_match(path, r.get('landed') or '') for r in hit)
        seven.append((path, [(r['url'], r.get('http'), r.get('landed')) for r in hit], opened))
    subs.append(('① L-1 兩個數字:㈠ 本節落款那一刀(C-827 那一輪)產品碼 0 位元 ㈡ 那 7 個網址現在真的還打得開(真畫面,不是 route 表)',
                 P if (not between and len(seven) == 7 and all(s[2] for s in seven)) else F,
                 '㈠ C-827 那一輪(5d6fadb 之後、fc74882 之前)產品 commit %d 顆 %s;㈡ b08_scan.json(HEAD %s,沙盒樹 + 庫複本 + 沙盒 admin,真瀏覽器)那 7 頁:%s' %
                 (len(between), between[:5], scan.get('head'), seven)))
    cj = ME.C827J if ME.C827J is not None else json.load(io.open(C827, encoding='utf-8'))
    txt = json.dumps(cj, ensure_ascii=False)
    shots = len(re.findall(r'\.png|\.jpe?g|截圖|screenshot', txt, re.I))
    subs.append(('② L-2 那一刻真的沒開瀏覽器:本節那一輪的落檔裡截圖 0 張', P if shots == 0 else F,
                 '那一輪的落檔 = 9_歸檔\\歷史實得_C編號\\C827_實得_20260823.json(C-827、2026-08-23);截圖 / .png / .jpg 字面 %d 處' % shots))
    th = B9.tree(B9.head())
    J0 = B9.c827_xls(th)
    red = box_tree('j222_red', th)
    ap_p = os.path.join(red, 'flask_backend', 'app.py')
    s = R.rd(ap_p)
    s += "\n\n@app.route('/api/b23_dynamic_probe')\ndef b23_dynamic_probe():\n    return jsonify({'n': len(%s('cutting', 'ATOM') or [])})\n" % ME.CALL
    R.wr(ap_p, s)
    JR = B9.c827_xls(red)
    seen = 'b23_dynamic_probe' in JR['hit_routes']
    up = JR['routes_n'] == J0['routes_n'] + 1
    subs.append(('③ L-3 反面:把一條動態組出來的呼叫塞進沙盒複本 ⇒ 那把靜態尺必須量不到它', P if (up and not seen) else F,
                 'C-827 那一支(_c827_xls.py)原樣跑:HEAD 樹 route %d;紅向樹 app.py 尾端加一條 route 以 %s 呼叫 ⇒ route %d(+1 = 加成功 %s);命中清單裡有它 %s' %
                 (J0['routes_n'], ME.CALL, JR['routes_n'], up, seen)))
    subs.append(('④ L-4 量的那一顆不是 129 ⇒ 標【量不到 · 不碰 129】', X, '量不到 · 不碰 129(Jim 的規定)'))
    scan2, pages = B8.c825_pages()
    pc = B8.page_counts(pages, set())
    three = {p: pc.get(p, {}).get('讀舊表') for p in ('/ie-edit', '/ie-list', '/models')}
    tot = sum(v or 0 for v in three.values())
    subs.append(('⑤ L-5 兩件都要量:㈠ C-825 交付物第 3-2 節那一格仍然是 14 ㈡ 本節用的 11 與兩個口徑(html 網址字串 / 去重到 route)各自重算都是 11',
                 F if tot != 11 else X,
                 '㈠ C-825 交付物檔在 DC 裡查不到(9_歸檔\\歷史實得_C編號 只有 C827_實得;判準指向的東西查不到);㈡ C-825 那兩支(_c825_scan.py → _c825_pages.py)今天原樣跑在 HEAD 樹:三頁讀舊表 %s,合計 %d(≠ 11);另一個口徑(html 網址字串)沒有現成的那一支可重算' % (three, tot)))
    return subs, ''


def seg02():
    fn = j222

    def mk_commit():
        def git2(*a, raw=False):
            if not raw and len(a) == 3 and a[0] == 'log' and a[1] == '--format=%h' and '..' in a[2]:
                return 0, 'b23dead\n'
            return B9_GIT0(*a, raw=raw)

        def g():
            with R.swap(B9, git=git2):
                return fn()
        return g, 'git log 5d6fadb..fc74882^ 的回傳深拷貝多一顆產品 commit「b23dead」(= 落款那一刀產品碼差 > 0)'

    def mk_close():
        d = copy.deepcopy(B8_NEED0('b08_scan.json'))
        rows = d['各角色']['admin']['rows']
        hit = [r for r in rows if seg_match('/ie/matrix', r['url'])]
        if not hit:
            raise AssertionError('破壞造不上去:scan 裡沒有 /ie/matrix 那一列')
        for r in hit:
            r['http'], r['landed'] = 404, '/ie/matrix'

        def g():
            with R.swap(ME, SCAN=d):
                return fn()
        return g, 'b08_scan.json(本輪重量)深拷貝,admin 那一頁 /ie/matrix 改成 http 404(= 沙盒關掉 7 個網址其中一個)'

    def mk_shot():
        d = copy.deepcopy(json.load(io.open(C827, encoding='utf-8')))
        d['截圖'] = [{'名': 'b23_放進來的一張.png'}]

        def g():
            with R.swap(ME, C827J=d):
                return fn()
        return g, 'C827_實得 落檔深拷貝,加一格【截圖】放 1 張 b23_放進來的一張.png'

    def mk_static():
        def g():
            with R.swap(ME, CALL='db.get_zone_cols'):
                return fn()
        return g, '紅向樹那一條 route 改成靜態呼叫 db.get_zone_cols(...)(= 那把尺量得到它 ⇒ L-3 那一句寫錯)'

    rows = [
        ('① L-1 落款那一刀產品碼差 > 0 位元 ⇒ 必紅', mk_commit, [1]),
        ('① 沙盒關掉 7 個網址任一個 ⇒ ㈡ 必紅、且要開 07_GAP', mk_close, [1]),
        ('① 只查 route 表 ⇒ 必判不是真畫面', META, [1]),
        ('② L-2 那一輪落檔裡放進 1 張截圖 ⇒ 截圖數 ≠ 0 必紅', mk_shot, [2]),
        ('③ L-3 靜態尺量到了 ⇒ 必判 L-3 寫錯、要據實改條文', mk_static, [3]),
        ('④ L-4 寫成【所以那一台也一樣】⇒ 必判不合(要標【量不到 · 不碰 129】)', META, [4]),
        ('⑤ 沙盒把 C-825 第 3-2 節那一格改成 11 ⇒ ㈠ 必紅、要查是誰改的', STUB, [5]),
        ('⑤ 兩個口徑任一個重算 ≠ 11 ⇒ ㈡ 必紅', STUB, [5]),
        ('⑤ 只算一個口徑 ⇒ 必判不算數', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '自寫量表 j222(① 借 b09 git / b08_scan.json 本輪重量;② C827_實得 落檔;③ 借 b09 c827_xls 原樣跑;⑤ 借 b08 c825_pages)'


# ───────────── 223 · §20-1-a ─────────────
def seg03():
    fn = B8.seg14

    def mk_col(old, new, what):
        def mk():
            def rit(code, tree_path, tag, env_extra=None):
                g, rc, err = B8_RIT0(code, tree_path, tag, env_extra)
                if tag == 'c_A' and g is not None and isinstance(g.get('_stage_cells 欄集'), list):
                    g = copy.deepcopy(g)
                    if old not in g['_stage_cells 欄集']:
                        raise AssertionError('破壞造不上去:A 欄集裡沒有 %s' % old)
                    g['_stage_cells 欄集'] = sorted(new if x == old else x for x in g['_stage_cells 欄集'])
                return g, rc, err

            def g():
                with R.swap(B8, run_in_tree=rit):
                    return fn()
            return g, 'A 組子行程落檔(b08_run_c_A.json)讀進來後深拷貝,欄集裡【%s】改名【%s】(%s;總數 26 不變)' % (old, new, what)
        return mk

    rows = [
        ('② 沙盒讓 18 欄裡一欄的後綴不是 std / theory / actual ⇒ 笛卡兒積 18 之 18 必紅', mk_col('post_marking_std', 'post_marking_avg', '後綴不在 3 個裡'), [2]),
        ('② 沙盒讓 18 欄裡一欄的前綴不在那 6 組 ⇒ 笛卡兒積 18 之 18 必紅', mk_col('post_polish_actual', 'post_press_actual', '前綴不在 6 組裡'), [2]),
        ('① 沙盒把 A 的一個後製欄換成另一個名字但總數 26 / 12 不變 ⇒ 逐欄比必紅', STUB, [1]),
        ('③ 沙盒讓 B 那一格在 stderr 印一行告警而回傳格子不變 ⇒ 三處掃必紅', STUB, [3]),
        ('④ 拿掉 get_model_ie_sheet() 的 ie_excel_ok() 擋 ⇒ ㈠ 必紅', STUB, [4]),
        ('④ 沙盒讓其餘三支任一支也擋了 ⇒ ㈡ 必翻成本段過期', STUB, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg14 判法(② A 組子行程落檔深拷貝改一欄名)'


# ───────────── 224 · §20-3 ─────────────
def seg04():
    fn = B8.seg15
    rows = [
        ('R-6 沙盒讓分區數與那一份 Excel 的 23 個差 1 ⇒ 必紅', STUB, [1]),
        ('R-6 只看碼改了沒、不開 /ie-edit ⇒ 必判不算數', STUB, [1]),
        ('R-6 沒有在 129 上開過卻標【完成】⇒ 必判不合', STUB, [1]),
        ('R-6 129 那一格:標【量不到 · 不碰 129】,不得拿沙盒那一格頂替', STUB, [1]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b08 seg15 判法(R-6 要在 129 上開 /ie-edit,量不到 · 不碰 129)'


# ───────────── 225 · §20-4 ─────────────
def b9_tree_swap(red):
    h = B9.head()

    def t2(sha):
        return red if sha == h else B9_TREE0(sha)
    return t2


def seg05():
    fn = B9.seg01

    def mk_row():
        ln = R.spec_line(r'^#+\s+[★ ]*20-4(?![\d-])', '| ② |')
        p = R.spec_copy_sec('b23_204_row', r'^#+\s+[★ ]*20-4(?![\d-])', ln, '')
        return with_spec(fn, p), '10_SPEC 複本 20-4 表上【#】= ② 那一列整列拿掉:%r' % ln[:80]

    def mk_chain():
        def git2(*a, raw=False):
            rc, out = B9_GIT0(*a, raw=raw)
            if not raw and a[:2] == ('show', '--numstat'):
                out = out + '1\t0\tbuild_129_pack.py\n'
            return rc, out

        def g():
            with R.swap(B9, git=git2):
                return fn()
        return g, 'git show --numstat fc74882 的回傳深拷貝多一列「build_129_pack.py +1」(= 上線鏈三支其中一支差 > 0 位元)'

    def mk_zones2():
        th = B9_TREE0(B9.head())
        red = box_tree('s05_zones2', th)
        R0, _, _, _ = B9_RUN0(B9.head(), 'b23_keys', {}, excel=True)
        keys = R0.get('excel_zone_keys') if isinstance(R0.get('excel_zone_keys'), list) else []
        st = sorted(set(k[1] for k in keys if k[0] == 'stitching'))
        if not st:
            raise AssertionError('破壞造不上去:Excel 那一份 stitching 分區名取不到')
        dp = os.path.join(red, 'flask_backend', 'database.py')
        R.wr(dp, R.rd(dp) + '\n\nB23_SECOND_ZONES = %r   # B23:碼裡第二份分區定義\n' % (st,))

        def g():
            with R.swap(B9, tree=b9_tree_swap(red)):
                return fn()
        return g, 'HEAD 樹複本 database.py 尾端加一個常數 B23_SECOND_ZONES = %s(stitching 整段 %d 個分區寫進碼)' % (st, len(st))

    def mk_prod():
        def git2(*a, raw=False):
            if not raw and len(a) == 3 and a[0] == 'log' and a[1] == '--format=%h' and '..' in a[2]:
                return 0, 'b23dead\n'
            return B9_GIT0(*a, raw=raw)

        def g():
            with R.swap(B9, git=git2):
                return fn()
        return g, 'git log 5d6fadb..fc74882^ 的回傳深拷貝多一顆產品 commit「b23dead」(= 產品碼差 > 0 位元)'

    rows = [
        ('① 沙盒刪掉表上 ① ② ③ 任一列 ⇒ 必紅(母體收窄)', mk_row, [1]),
        ('② 沙盒 .gitignore 複本第 108 行動 1 位元 ⇒ ㈠ 必紅', STUB, [2]),
        ('② 把那份 xlsx 放進版本線(git ls-files 回 1 列)⇒ ㈡ 必紅', STUB, [2]),
        ('③ 讓上線鏈三支任一支差 > 0 位元 ⇒ 必紅', mk_chain, [3]),
        ('③ 沙盒在碼裡寫進第二份分區定義 ⇒ 必紅', mk_zones2, [3]),
        ('③ 只量一件 ⇒ 必判不算數', META, [3]),
        ('④ 產品碼差 > 0 位元 ⇒ 必紅', mk_prod, [4]),
        ('④ 把【中樞的判寫下來了】讀成【R-2 / R-3 收掉了】⇒ 必判不合', META, [4]),
        ('⑤ 沙盒拿掉 R-4(或讓它被滿足)⇒ 1 之 1 必紅、要開 07_GAP', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg01 判法(10_SPEC 複本換 B4.SPEC;git 回傳深拷貝改一處;HEAD 樹複本加第二份分區定義換 B9.tree)'


# ───────────── 226 · §20-5 ─────────────
def seg06():
    fn = B9.seg02

    def mk_nogate():
        th = B9_TREE0(B9.head())
        red = box_tree('s06_nogate', th)
        dp = os.path.join(red, 'flask_backend', 'database.py')
        src = R.rd(dp)
        n = src.replace('\r\n', '\n')
        a, b, body, _ = B9.func_span(n, 'get_model_ie_sheet')
        if not body or 'if not ie_excel_ok():' not in body:
            raise AssertionError('破壞造不上去:get_model_ie_sheet 裡沒有【if not ie_excel_ok():】')
        body2 = body.replace('if not ie_excel_ok():', 'if False:   # B23:拿掉入口那一道擋', 1)
        n2 = n.replace(body, body2, 1)
        assert n2 != n
        R.wr(dp, n2)

        def g():
            with R.swap(B9, tree=b9_tree_swap(red)):
                return fn()
        return g, 'HEAD 樹複本 database.py get_model_ie_sheet()(L%d~L%d)第一個【if not ie_excel_ok():】改成【if False:】' % (a, b)

    def mk_noctl():
        g = R.patched(fn, [("gs = B.get('sheet %s/%s/cutting' % (A['樣本'][0], A['樣本'][2] or 120)) if A.get('樣本') else None",
                            "gs = None      # B23:缺 get_model_ie_sheet() 那一格(不量對照組)")])
        return g, '量表參數:④ 不量 get_model_ie_sheet() 那一格(缺對照組)'

    rows = [
        ('④ 拿掉 get_model_ie_sheet() 的 if not ie_excel_ok() ⇒ B 格不擋 ⇒ 必紅', mk_nogate, [4]),
        ('④ 缺這一格 ⇒ 必判那三個【沒擋】可能是量法沒量到', mk_noctl, [4]),
        ('① 沙盒在 database.py 前面插一行讓三支行號漂 ⇒ 只比行號必紅、比內容仍 3 之 3', STUB, [1]),
        ('① 改掉 ① 那一行逐字 ⇒ 必紅', STUB, [1]),
        ('② 六格任一格數字差 1 ⇒ 必紅', STUB, [2]),
        ('② B 那 12 欄裡拿掉兩個公式欄任一個 ⇒ 多量那一件必紅', STUB, [2]),
        ('③ 讓 B 那 15 欄沒有 production_target(或 A 那 10 欄有)⇒ 三件少一件必紅', STUB, [3]),
        ('③ 缺 ㈠ C-505 那一則 ⇒ 必判看不出違反 Jim 的令', STUB, [3]),
        ('⑤ 三支 × 三處任一處印一行告警 ⇒ 【安靜】必紅', STUB, [5]),
        ('⑤ 另立一條【要加 fail-loud】⇒ 必判不合', META, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg02 判法(HEAD 樹複本拿掉入口那一道擋換 B9.tree;量表拿掉對照組)'


# ───────────── 227 · §第二十一部 ─────────────
def seg07():
    fn = B9.seg03

    def mk_static():
        g = R.patched(fn, [("getattr(db, 'get_' + 'zone_cols')", "db.get_zone_cols")])
        return g, '紅向樹那一條 route 改成靜態呼叫 db.get_zone_cols(...)(= 這把尺量得到它)'

    rows = [
        ('④ 沙盒塞一條呼叫而這把尺量到它 ⇒ 必判尺不是靜態圖', mk_static, [4]),
        ('④ 把 8 寫成【受影響的就這 8 條】⇒ 必判不合', META, [4]),
        ('① 沙盒把 8 條裡的一條換成另一條 route(總數仍 8)⇒ 逐對比必紅', STUB, [1]),
        ('① 只比總數仍綠 ⇒ 必判量法不合', STUB, [1]),
        ('② 讓母體量成 0(或 217 / 335 / 13 / 29 任一格差 1)⇒ 四格任一格必紅', STUB, [2]),
        ('② 把 13 與 29 合成一個數 ⇒ 必判混了口徑', STUB, [2]),
        ('③ ㈠ 拿掉 api_model_ie_sheet 那一道擋 ⇒ 那一格必紅', STUB, [3]),
        ('③ ㈡ 讓 ie_review_approve 只在註解提到 _stage_cells()、實際不叫 ⇒ 動態量必紅', STUB, [3]),
        ('③ 只 grep 到名字就判過 ⇒ 必判不合', STUB, [3]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg03 判法(④ 紅向樹那一條改靜態呼叫)'


# ───────────── 228 · §21-1-a ─────────────
def seg08():
    fn = B9.seg04

    def run_edit(tag0, edit, what):
        def mk():
            def run2(sha_or_tree, tag, cfg, excel=True, user=False, xpath=None):
                r = B9_RUN0(sha_or_tree, tag, cfg, excel=excel, user=user, xpath=xpath)
                if tag == tag0:
                    o = copy.deepcopy(r[0])
                    edit(o)
                    r = (o,) + tuple(r[1:])
                return r

            def g():
                with R.swap(B9, run=run2):
                    return fn()
            return g, what
        return mk

    def e_noplus(o):
        hb, ha = o.get('http') or {}, o.get('http 塞後') or {}
        if not hb or not ha:
            raise AssertionError('破壞造不上去:s04_C 落檔沒有 http / http 塞後')
        for u in ha:
            if u in hb:
                ha[u]['rows'] = hb[u]['rows']

    def e_oldmove(o):
        h = o.get('http') or {}
        hit = [u for u in h if isinstance(h[u], dict) and isinstance(h[u].get('rows'), int)]
        if not hit:
            raise AssertionError('破壞造不上去:s04_B 落檔沒有 rows')
        for u in hit:
            h[u]['rows'] += 1

    def mk_noA():
        g = R.patched(fn, [("C, _, _, _ = run(head(), 's04_C', {'http': urls, 'new_row': sm[0] if sm else 1}, excel=True, user=True)",
                            "C = {}      # B23:缺 ㈠(不量新表塞一列那一趟)")])
        return g, '量表參數:③ 不量 ㈠ 新表塞一列那一趟,只報 ㈡'

    def mk_no194():
        p, made = spec_cut('b23_no194', r'^#+\s+[★ ]*19-4(?![\d-])', '19-4')
        return with_spec(fn, p), made

    rows = [
        ('③ ㈠ 往新表塞一列而頁面沒多一列 ⇒ 必紅', run_edit('s04_C', e_noplus, 's04_C 子行程落檔深拷貝,【http 塞後】每一頁 rows 改回塞前那個數(= 新表塞了一列頁面沒多)'), [3]),
        ('③ ㈡ 往舊表塞三列而頁面有變動 ⇒ 必紅', run_edit('s04_B', e_oldmove, 's04_B 子行程落檔深拷貝,舊表塞 3 列後每一頁 rows 各 +1(= 頁面有變動)'), [3]),
        ('③ 缺 ㈠ 只報 ㈡ 那個 0 ⇒ 必判證不了', mk_noA, [3]),
        ('④ 沙盒複本刪掉 19-4 那一段 ⇒ 兩處少一處必紅、必判違反【原文不刪】', mk_no194, [4]),
        ('① 只量到兩個口徑其中一格 ⇒ 必判這一節沒做到', STUB, [1]),
        ('① ㈠ 讓 ie_zones_with_source() B 回的不是塞進去的那三個假分區 ⇒ 必紅', STUB, [1]),
        ('① ㈡ 讓 /ie-edit 那一頁出現任一個假分區、或 A/B 5 區不逐格相同 ⇒ 必紅', STUB, [1]),
        ('② 沙盒在 database.py 前面插一行讓三道守衛行號漂 ⇒ 行號那一格必紅', STUB, [2]),
        ('② 拿掉任一道守衛 ⇒ 3 之 3 少一格必紅', STUB, [2]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg04 判法(子行程落檔深拷貝改一處;量表拿掉 ㈠;10_SPEC 複本刪 19-4 換 B4.SPEC)'


# ───────────── 229 · §21-1-b ─────────────
def seg09():
    fn = B9.seg05

    def mk_fb():
        th = B9_TREE0(B9.head())
        red = box_tree('s09_fb', th)
        dp = os.path.join(red, 'flask_backend', 'database.py')
        R.wr(dp, R.rd(dp) + "\n\nZONES_FALLBACK = {'stitching': ['ZZ假分區甲']}   # B23:把 ZZ假分區甲 加進 ZONES_FALLBACK\n")

        def g():
            with R.swap(B9, tree=b9_tree_swap(red)):
                return fn()
        return g, 'HEAD 樹複本 database.py 尾端加 ZONES_FALLBACK = {stitching: [ZZ假分區甲]}(模組層名稱蓋過 __getattr__ 導出那一份)'

    def mk_fb_skip():
        th = B9_TREE0(B9.head())
        red = box_tree('s09_fb2', th)
        dp = os.path.join(red, 'flask_backend', 'database.py')
        R.wr(dp, R.rd(dp) + "\n\nZONES_FALLBACK = {'stitching': ['ZZ假分區甲']}   # B23:把 ZZ假分區甲 加進 ZONES_FALLBACK\n")
        g0 = R.patched(fn, [('"ZONES_FALLBACK": {k: list(v) for k, v in dict(D.ZONES_FALLBACK).items()}', '"ZONES_FALLBACK_沒查": 0')])

        def g():
            with R.swap(B9, tree=b9_tree_swap(red)):
                return g0()
        return g, '同上(ZZ假分區甲 放進 ZONES_FALLBACK)+ 量表參數:② 少查 ZONES_FALLBACK 那一處(只查 Excel 23 個 / CUTTING_ZONES_SPEC)'

    def mk_doc():
        src0 = B9_PROD0('flask_backend/database.py')
        a, b, body, _ = B9.func_span(src0, '_zone_cols_base')
        q = '缺口看起來像已存在'
        if q not in body:
            raise AssertionError('破壞造不上去:_zone_cols_base 函式體內沒有【%s】' % q)
        src1 = src0.replace(body, body.replace(q, '缺口看起來像不存在'), 1)
        assert src1 != src0

        def prod2(rel):
            return src1 if rel == 'flask_backend/database.py' else B9_PROD0(rel)

        def g():
            with R.swap(B9, prod=prod2):
                return fn()
        return g, 'database.py 讀進來之後(B9.prod 那一步)_zone_cols_base()(L%d~L%d)docstring【%s】改成【缺口看起來像不存在】' % (a, b, q)

    rows = [
        ('② 沙盒把 ZZ假分區甲 加進 ZONES_FALLBACK ⇒ 3 之 3 命中 0 必紅', mk_fb, [2]),
        ('② 少查一處 ⇒ 必判結論不成立', mk_fb_skip, [2]),
        ('④ 沙盒複本改掉 _zone_cols_base() docstring 那一句 ⇒ 1 之 1 必紅', mk_doc, [4]),
        ('① A 格量成 8 欄 ⇒ 必判 D-1 本來就沒擋', STUB, [1]),
        ('① B 格不是 8 欄 ⇒ 必紅', STUB, [1]),
        ('③ 讓六段鏈任一段只在碼裡提到、實際沒被叫到 ⇒ 動態量那一段必紅', STUB, [3]),
        ('③ 用讀碼推的代替動態量 ⇒ 必判不合', STUB, [3]),
        ('⑤ ㈠ 讓 B 格 ie_excel_ok() = False ⇒ 必紅', STUB, [5]),
        ('⑤ ㈡ 讓 B 格 stderr 也印那一句(或 A 格不印)⇒ 必紅', STUB, [5]),
        ('⑤ 只量 B 那個 0 ⇒ 必判證不了【放行是安靜的】', STUB, [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg05 判法(HEAD 樹複本加 ZONES_FALLBACK 換 B9.tree;量表參數;database.py 讀進來之後改 docstring 一句)'


# ───────────── 230 · §21-3 ─────────────
def seg10():
    fn = B9.seg06
    rows = [
        ('R-7 沙盒讓 /ie-edit 分區數 ≠ Excel 的 23 個(多一個或少一個)⇒ 必紅', STUB, [1]),
        ('R-7 129 上真的開一次那一格:標【量不到 · 不碰 129】、不得拿沙盒那一格頂替、不得標【完成】', STUB, [1]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b09 seg06 判法(R-7 要在 129 上開 /ie-edit,量不到 · 不碰 129)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(23, SEGS, sys.argv[1:]))
