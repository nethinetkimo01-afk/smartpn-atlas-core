# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 5 批(第 41~50 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 10、11 批那幾支(acc_032_recheck_b10 seg06 / 10 / 14 / 15、acc_032_recheck_b11 seg03 / 07 / 11 / 12 / 14 / 15)。
不開瀏覽器的(41~46)在行程內跑:病下在 9_待刪 的樹複本 / 落檔複本(C832 / C833 / C834 實得 JSON)/ 規格複本 / 截圖夾複本 / 量表讀到的 git 輸出(記憶體內)上。
要開瀏覽器的(47~50)共用一支 probe func(b11_func.json):HEAD 樹複本(基線)與破壞過的樹複本上**重新量**
(tools\\redrun_b11func.py 另起一個行程跑原 probe,樹與落檔夾換成 `9_待刪\\redrun\\b05\\<tag>\\`),不沿用舊落檔;經 heavy.py run 4 起。
用法:python tools\\redrun_b05.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import io
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b04 as B4        # noqa: E402
import acc_032_recheck_b09 as B9        # noqa: E402
import acc_032_recheck_b10 as B10       # noqa: E402
import acc_032_recheck_b11 as B11       # noqa: E402

P, F, X = R.P, R.F, R.X
PY = sys.executable
CACHE = {}


def box(tag):
    return os.path.join(R.BOX, 'b05', tag)


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def stuck(name, how, why):
    """紅向欄寫的是【判準 / 量表本身 / 報告寫法】那一面:不是對受測物下病 ⇒ 不造,照實記 跑不了。"""
    return R.cant(name, how, why)


def edit_f(rel, old, new, count=1):
    return lambda t: R.edit(os.path.join(t, rel), old, new, count)


def htree(tag, mut):
    """HEAD 樹複本(git archive)+ 一處病;回 (樹, 造上去)。"""
    t = R.tree('b05_' + tag)
    return t, mut(t)


def ev_mut(mod, key, tag, fn):
    """量表讀的那一份實得 JSON(C832 / C833 / C834)拷進 9_待刪\\redrun\\b05\\ev\\,在複本上改;回 (複本路徑, 造上去)。"""
    E = json.load(io.open(mod.EV[key], encoding='utf-8'))
    E0 = copy.deepcopy(E)
    made = fn(E)
    assert E != E0, '破壞造不上去:%s 複本與原本相同' % key
    p = os.path.join(box('ev'), '%s_%s.json' % (key, tag))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(E, ensure_ascii=False))
    return p, made


def ev_dao(mod, key, tag, fn, seg, base, name, how, idx):
    p, made = ev_mut(mod, key, tag, fn)
    with R.swap(mod, EV=dict(mod.EV, **{key: p})):
        d = R.dao(name, how, base, R.run(seg), idx, made)
    cleanup(p)
    return d


# ───────────── 41 · SPEC §24-5(b10 seg06;HEAD 樹 + 子行程,不開瀏覽器)─────────────
ZH_UNR = ("    'err.spec.unreadable': { zh: '規格來源目前讀不到", "    'err.spec.unreadable': { zh: '規格來源現在讀不到")
EN_UNR = ("en: 'The specification source cannot be read right now", "en: 'The specification source (FileNotFoundError) cannot be read right now")
VI_UNR = ('Vui lòng báo quản trị viên đặt lại tệp quy cách về đúng vị trí; sau khi đặt xong chỉ cần tải lại trang này',
          'Vui lòng báo người phụ trách đặt lại tệp quy cách về đúng vị trí; sau khi đặt xong chỉ cần tải lại trang này')
SPECERR = ("_CACHE['error'] = '規格檔讀不到:%s(%s)' % (XLSX, ex.__class__.__name__)", "_CACHE['error'] = '(%s)' % (ex.__class__.__name__,)")
EXPR7 = ('if(r.error_key) msg(AtlasI18n.t(r.error_key, r.error_args||{}),false);',
         "if(r.error_key) msg(AtlasI18n.t(r.error_key, r.error_args||{})+' '+(r.spec_error||''),false);")


def b10_on_tree(t, fn):
    """b10 量表改讀這一顆樹:ROOT(prod / i18n 讀檔)、B9.tree(子行程起的那一顆)都換成 t;head() 只是標籤,換成固定字。"""
    with R.swap(B10, ROOT=t, head=lambda: 'redrun'), R.swap(B9, tree=lambda sha: t):
        return R.run(fn)


def seg01():
    base = R.run(B10.seg06)
    out = []
    t, made = htree('s41_zh', edit_f('atlas_i18n.js', *ZH_UNR))
    b1 = b10_on_tree(t, B10.seg06)
    out.append(R.dao('① atlas_i18n.js 中文欄與後端原句差一個字', 'HEAD 樹複本 atlas_i18n.js err.spec.unreadable zh「目前」→「現在」;同一支量表在這顆樹上重跑', base, b1, [0], made))
    out.append(R.dao('④ 讓 ①②③ 只有一格成立(① 紅、②③ 綠)⇒ 必判挑了一條', '同上一道那一趟(只動 ① 那一對)', base, b1, [3], made))
    cleanup(t)
    for tag, name, how, rel, pair, idx in (
            ('en', '② 任一語 has_exc_name 為 True', 'atlas_i18n.js err.spec.unreadable en 插進「(FileNotFoundError)」', 'atlas_i18n.js', EN_UNR, [1]),
            ('vi', '② 任一語不以【請通知管理員】那一型收尾', 'atlas_i18n.js err.spec.unreadable vi「quản trị viên」→「người phụ trách」', 'atlas_i18n.js', VI_UNR, [1]),
            ('se', '③ spec_error 少掉原句', 'flask_backend/ie_excel_source.py 讀不到時那一句只留例外名(拿掉【規格檔讀不到:路徑】)', 'flask_backend/ie_excel_source.py', SPECERR, [2]),
            ('scr', '③ 三個 html 任一個把 spec_error 上畫面', 'ie_model_edit.html 顯示 error_key 那一行後面接上 r.spec_error', 'ie_model_edit.html', EXPR7, [2])):
        t, made = htree('s41_' + tag, edit_f(rel, *pair))
        out.append(R.dao(name, 'HEAD 樹複本 %s;同一支量表在這顆樹上重跑' % how, base, b10_on_tree(t, B10.seg06), idx, made))
        cleanup(t)
    out.append(stuck('④ 三格分趟量 ⇒ 必判不合(要同一趟)', '—', '病在量表落檔方式(分不分趟),不是受測物 ⇒ 本道沒造'))
    out.append(stuck('③ 少量後一件 ⇒ 必判【不上畫面】沒被證', '—', '病在量表讀法(少量一件),不是受測物 ⇒ 本道沒造'))
    return out, '基線 = b10 seg06 原樣(HEAD 樹 + 子行程 Excel 不在);破壞各道換成 HEAD 樹複本'


# ───────────── 42 · SPEC §25-1(b10 seg10;git dbffc22 輸出 + 樹複本 pytest,不開瀏覽器)─────────────
C2 = B10.C2
I18N_ADD = ("    'dlg.approved_partial.t': { zh: '通過了，但有一件要處理',", "    'redrun.x': { zh: 'x', en: 'x', vi: 'x' },\n    'dlg.approved_partial.t': { zh: '通過了，但有一件要處理',")
I18N_NOEN = ("                       en: 'Approved — but one thing needs attention',\n", "")
RQ_REL = ('<script src="/atlas_i18n.js', '<script src="atlas_i18n.js')
RQ_WARN = ('     相對路徑會解成 /ie/atlas_dialog.js → 轉址成 HTML，元件靜默不存在。 -->', '     -->')
LOCK_NOTICE = ("def lock_model(model_id, user='', note='', eolr=None, stage_id=None):\n",
               "def lock_model(model_id, user='', note='', eolr=None, stage_id=None):\n    _redrun_notice = None\n")


def one_sub(s, old, new):
    n = s.count(old)
    if n != 1:
        raise AssertionError('破壞造不上去:「%s」出現 %d 次(要 1 次)' % (old[:60], n))
    return s.replace(old, new)


def fake_show(sha0, rel0, old, new):
    """量表讀到的 git show <sha0>:<rel0>(記憶體內)換一處;其餘照原樣。回 (show, showb, 造上去)。"""
    os_, ob_ = B10.show, B10.showb
    txt = one_sub(os_(sha0, rel0), old, new)

    def show(sha, rel):
        return txt if (sha, rel) == (sha0, rel0) else os_(sha, rel)

    def showb(sha, rel):
        return txt.encode('utf-8') if (sha, rel) == (sha0, rel0) else ob_(sha, rel)
    return show, showb, (old[:120], new[:120])


def seg02():
    base = R.run(B10.seg10)
    out = []
    ons = B10.numstat
    for name, how, f, idx in (
            ('① 四列 numstat 任一格與 dbffc22 落檔不同', 'dbffc22 的 numstat(量表讀到的,記憶體內)database.py 9 / 6 → 9 / 7;git 庫不動',
             lambda d: d.update({'flask_backend/database.py': ('9', '7')}), [0]),
            ('② 那一顆 commit 的檔清單多出第五份', 'dbffc22 的 numstat(記憶體內)多一列 flask_backend/app.py 1 / 0;git 庫不動',
             lambda d: d.update({'flask_backend/app.py': ('1', '0')}), [1])):
        def ns(sha, f=f):
            d = dict(ons(sha))
            if sha == C2:
                f(d)
            return d
        with R.swap(B10, numstat=ns):
            out.append(R.dao(name, how, base, R.run(B10.seg10), idx, how))
    out.append(stuck('① 改成現讀分支頭 ⇒ 必判那一格恆真', '—', '病在量表取 sha 的方法(寫死 / 現讀),不是受測物 ⇒ 本道沒造'))
    out.append(stuck('② 只驗 app.py 一份 ⇒ 必判擋不住別的檔被動', '—', '病在量表讀法 ⇒ 本道沒造'))
    for name, how, rel, pair, idx in (
            ('③ 代碼數差 ≠ 1', 'dbffc22 atlas_i18n.js(記憶體內)多一個代碼 redrun.x ⇒ 299', 'atlas_i18n.js', I18N_ADD, [2]),
            ('③ dlg.approved_partial.t 少一語(en)', 'dbffc22 atlas_i18n.js(記憶體內)dlg.approved_partial.t 拿掉 en 那一行', 'atlas_i18n.js', I18N_NOEN, [2]),
            ('④ 那一行改成相對路徑', 'dbffc22 review_queue.html(記憶體內)atlas_i18n.js 那一行拿掉開頭斜線', 'review_queue.html', RQ_REL, [3]),
            ('④ 拿掉 atlas_dialog.js 那一行註解', 'dbffc22 review_queue.html(記憶體內)記坑那一行註解拿掉', 'review_queue.html', RQ_WARN, [3]),
            ('⑤ 那兩支任一支的碼裡出現 notice', 'dbffc22 database.py(記憶體內)lock_model 第一行插 _redrun_notice = None', 'flask_backend/database.py', LOCK_NOTICE, [4])):
        sh, sb, made = fake_show(C2, rel, *pair)
        with R.swap(B10, show=sh, showb=sb):
            out.append(R.dao(name, how + ';同一支量表重跑', base, R.run(B10.seg10), idx, made))
    out.append(stuck('③ 297 與 24-1 ⑥ 對不上 ⇒ 必判其中一處過期', '—', '量表把 297 寫在原始碼裡(J1 keys == 297),沒有讀 24-1 ⑥;要造得改量表 ⇒ 本道沒造'))
    out.append(stuck('④ 改成相對路徑仍綠 ⇒ 必判量法恆綠', '—', '這一道就是量表 ④ 子項自己那一半(紅向樹 pytest 改相對路徑 rc ≠ 0),基線那一趟已實跑;不是對受測物另下病'))
    out.append(stuck('⑤ 照 25-7 R3 那一案 T-3 必翻紅', '—', '量表 ⑤ 讀的是 C832_實得 紅向 R3 的落檔(那一刻的結果),不重跑 T-3;要重跑得另寫量表 ⇒ 本道沒造'))
    return out, '①②:病下在量表讀到的 numstat(記憶體內),git 庫一個字都不動;③~⑤:病下在量表讀到的 git show 文字(記憶體內)'


# ───────────── 43 · SPEC §26-3(b10 seg14;C833 / C832 實得複本,不開瀏覽器)─────────────
def _set(path, v):
    def f(E):
        d = E
        for k in path[:-1]:
            d = d[k]
        old = d[path[-1]]
        d[path[-1]] = v
        return '%s:%r → %r' % ('.'.join(str(x) for x in path), str(old)[:60], str(v)[:60])
    return f


def seg03():
    base = R.run(B10.seg14)
    out = []
    S = B10.seg14
    for key, tag, fn, name, idx in (
            ('C833', 'ek_off', _set(['lock', 'off_b0', 'error_key'], 'err.spec.snapshotX'), '① off_b0 的 error_key 不是 err.spec.snapshot', [0]),
            ('C833', 'ek_on0', _set(['lock', 'on_b0', 'error_key'], 'err.snapshot.failed'), '① on_b0 有值', [0]),
            ('C833', 'pn', _set(['live', 'prod_numstat_watched'], '1\t0\tflask_backend/database.py'), '② 該輪 numstat 對那一層 > 0', [1]),
            ('C833', 'okf', _set(['lock', 'on_b3', 'ok'], False), '② 三格任一格 ok 不是 True', [1]),
            ('C833', 'notice', lambda E: (_set(['lock', 'on_b0', 'notice'], '這一版有一件要處理')(E), _set(['lock', 'on_b0', 'has_notice'], True)(E))[0],
             '③ 三格任一格 notice 有值', [2]),
            ('C832', 'pre0', lambda E: (_set(['lock_cells', 'A_off_b0', 'has_notice'], False)(E), _set(['lock_cells', 'A_on_b3', 'has_notice'], False)(E))[0],
             '③ 改前那一版也是 0 ⇒ 必判那個 0 本來就是 0', [2]),
            ('C833', 'nowin', lambda E: _set(['lock', 'off_b0', 'lock_ret', 'spec_error'], '規格檔讀不到(FileNotFoundError)')(E),
             '④ off_b0 那一包 spec_error 裡沒有 Windows 路徑', [3])):
        out.append(ev_dao(B10, key, tag, fn, S, base, name, '%s_實得 複本(9_待刪\\redrun\\b05\\ev)上改;同一支量表重跑' % key, idx))
    d = box('tools')
    os.makedirs(d, exist_ok=True)
    src = R.rd(os.path.join(B10.TOOLS, '_c833_check.py'))
    n = src.count('def c01d')
    io.open(os.path.join(d, '_c833_check.py'), 'w', encoding='utf-8', newline='').write(src.replace('def c01d', 'def c01x'))
    with R.swap(B10, TOOLS=d):
        out.append(R.dao('③ 改用 01d 以外的另一把尺', '3_過程\\工具\\_c833_check.py 複本 def c01d → def c01x(%d 處);同一支量表重跑' % n, base, R.run(S), [2], 'c01d → c01x × %d' % n))
    cleanup(d)
    out.append(stuck('① 拿今天重打的結果頂替 ⇒ 必判不合', '—', '病在量表取數來源(落檔 / 今天重打),不是受測物 ⇒ 本道沒造'))
    out.append(stuck('④ 只驗 26-4 那個 0 ⇒ 必判恆綠', '—', '病在量表讀法(少驗分母那一格)⇒ 本道沒造'))
    return out, '病一律下在 9_待刪\\redrun\\b05 的實得複本 / 工具複本上,原落檔不動'


# ───────────── 44 · SPEC §26-5(b10 seg15;C833 實得複本 + ie_list.html 複本,不開瀏覽器)─────────────
LOCKCALL = {'method': 'POST', 'path': '/api/model/3/lock'}
CMT = ('//     繞過畫面直打 API 一樣被擋（修復前實得', '//     （修復前實得')


def _cells(fn):
    def f(E):
        return fn(E['screen']['cells'])
    return f


def seg04():
    base = R.run(B10.seg15)
    out = []
    S = B10.seg15

    def app(cell, item):
        return lambda C: (C[cell]['api_calls'].append(item), '%s.api_calls += %s' % (cell, item))[1]

    def setv(cell, k, v):
        return lambda C: (C[cell].__setitem__(k, v), '%s.%s → %r' % (cell, k, v))[1]

    def shown_ok(cell, v):
        return lambda C: (C[cell]['shown'].__setitem__('ok', v), '%s.shown.ok → %r' % (cell, v))[1]

    def fnsrc(E):
        s = E['screen']['fn_src']
        ln = s.split('\n')[1]
        E['screen']['fn_src'] = s.replace(ln + '\n', '', 1)
        return 'fn_src 拿掉第一行 %r' % ln[:40]
    for tag, fn, name, idx in (
            ('c_api', _cells(app('cancel_en', LOCKCALL)), '① 取消那三格任一格 API 被打到', [0]),
            ('c_msg', _cells(setv('cancel_vi', 'msg_count', 1)), '① 取消那三格任一格話 > 0 句', [0]),
            ('c_la', _cells(setv('cancel_zh', 'loadAll_calls', 1)), '① 取消那三格任一格 loadAll > 0 次', [0]),
            ('ctrl0', _cells(setv('off_b0_zh', 'api_calls', [])), '① 拿掉對照組(按下去那一格打 0 次)⇒ 那個 0 沒意義', [0]),
            ('n_api', _cells(app('nomodel_zh', LOCKCALL)), '② 沒有選 Model 那三格 API > 0', [1]),
            ('n_msg', _cells(setv('nomodel_en', 'msg_count', 2)), '② 沒有選 Model 那三格話 ≠ 1 句', [1]),
            ('n_ok', _cells(shown_ok('nomodel_vi', True)), '② 沒有選 Model 那三格旗標不是紅', [1]),
            ('n_if', fnsrc, '② 拿掉第一行 if(!mid)', [1]),
            ('r2', _cells(app('on_b0_en', LOCKCALL)), '③ 按下去那一步打 2 次(反例一)', [2]),
            ('r0', _cells(setv('on_b3_vi', 'api_calls', [])), '③ 按下去那一步打 0 次(反例二)', [2]),
            ('f_ok', _cells(shown_ok('apifail_zh', True)), '④ API 丟例外那三格話不是紅', [3]),
            ('f_la', _cells(setv('apifail_en', 'loadAll_calls', 1)), '④ API 丟例外那三格 loadAll > 0 次', [3])):
        out.append(ev_dao(B10, 'C833', tag, fn, S, base, name, 'C833_實得 複本(9_待刪\\redrun\\b05\\ev)上改;同一支量表重跑', idx))
    op = B10.prod
    il = one_sub(op('ie_list.html'), *CMT)
    with R.swap(B10, prod=lambda rel: il if rel == 'ie_list.html' else op(rel)):
        out.append(R.dao('⑤ 拿掉 ie_list.html 那一條註解(繞過畫面直打 API 一樣被擋)', '量表讀到的 HEAD ie_list.html(記憶體內)那一句拿掉;同一支量表重跑', base, R.run(S), [4], CMT[0][:40]))
    out.append(stuck('② 拿掉 if(!mid) 之後【話 1 句】若仍在 ⇒ 必判是別的分支喊的', '—', '量表沒有重跑畫面(讀的是 C833 那一刻的落檔),拿掉那一行之後話還在不在量不到 ⇒ 本道沒造(拿掉那一行本身見上面一道)'))
    out.append(stuck('⑤ 把畫面九格讀成【後端那一道閘驗過了】⇒ 必判不合', '—', '病在報告寫法,不是受測物 ⇒ 本道沒造'))
    return out, '病一律下在 C833_實得 複本 / 量表讀到的 ie_list.html 文字(記憶體內)上,原落檔與產品樹不動'


# ───────────── 45 · SPEC §27-4(b11 seg03;C834 實得複本 + 規格複本 + 截圖夾複本,不開瀏覽器)─────────────
def seg05():
    base = R.run(B11.seg03)
    out = []
    S = B11.seg03
    s = R.rd(R.SPEC)
    a, b = R.sec_span(s, r'^#+ 27-4 ')
    n = s[a:b].count('沒有這一節的話')
    sp = R.spec_copy_sec('b05s45', r'^#+ 27-4 ', '沒有這一節的話', '(redrun 拿掉)', count=n)
    with R.swap(B4, SPEC=sp):
        out.append(R.dao('① 只引 27-3 那 12 格、不連本節一起引 ⇒ 必判判準恆綠', '10_SPEC.md 複本 27-4 節【沒有這一節的話】拿掉(%d 處);同一支量表重跑' % n, base, R.run(S), [0], '%d 處' % n))
    cleanup(sp)
    E = json.load(io.open(B11.EV['C834'], encoding='utf-8'))
    k0 = sorted(k for k in E['cells'] if '_err' in k or '_ok' in k)[0]

    def cell(k, path, v):
        def f(E):
            d = E['cells'][k]
            for x in path[:-1]:
                d = d[x]
            old = d[path[-1]]
            d[path[-1]] = v
            return '%s.%s:%r → %r' % (k, '.'.join(path), str(old)[:40], str(v)[:40])
        return f
    who = E['cells'][k0]['after']['who_text']
    for tag, fn, name, idx in (
            ('sent', cell(k0, ['after', 'sentinel'], True), '② 重畫之後哨兵仍在任一格', [1]),
            ('who1', cell(k0, ['after', 'who_text'], who[:-1] + 'X'), '③ 回來的字串差一個字', [2]),
            ('who0', cell(k0, ['after', 'who_text'], ''), '③ 重畫之後 #who 仍是空字串', [2]),
            ('ctrl', lambda E: (cell('FAIL_s7ed_zh', ['after', 'msg_class'], 'msg ok')(E), cell('FAIL_s7ed_zh', ['after', 'msg_text'], E['cells']['FAIL_s7ed_zh']['before']['msg_text'])(E))[0],
             '④ 對照組不把 /api/ie_model_list 擋成失敗(照樣成功)', [3])):
        out.append(ev_dao(B11, 'C834', tag, fn, S, base, name, 'C834_實得 複本(9_待刪\\redrun\\b05\\ev)上改;同一支量表重跑', idx))
    d = box('shots834')
    if os.path.isdir(d):
        R.rmtree(d)
    shutil.copytree(B11.SHOTS834, d)
    gone = sorted(f for f in os.listdir(d) if f.endswith('.png') and not f.startswith('C834_FAIL_'))[0]
    os.remove(os.path.join(d, gone))
    with R.swap(B11, SHOTS834=d):
        out.append(R.dao('④ 27-8 截圖 ≠ 18 張', 'shots_20260823_C834 複本拿掉一張成功路徑截圖(%s)⇒ 17 張;同一支量表重跑' % gone, base, R.run(S), [3], '拿掉 %s' % gone))
    cleanup(d)
    out.append(stuck('② 拿錨① 說 #msg 沒被動 ⇒ 必判兩件混了', '—', '病在報告寫法 ⇒ 本道沒造'))
    out.append(stuck('③ 只留錨① 或只留錨② ⇒ 必判少證一段', '—', '病在量表讀法 ⇒ 本道沒造'))
    out.append(stuck('④ 把這 6 格與 27-3 的 12 格相加成一個母體 ⇒ 必判不合', '—', '病在量表 / 報告的數法 ⇒ 本道沒造'))
    return out, '病一律下在 9_待刪\\redrun\\b05 的規格複本 / C834 實得複本 / 截圖夾複本上,原檔不動'


# ───────────── 46 · SPEC §28-5(b11 seg07;git 3ff51ef 輸出 + 樹複本 import app,不開瀏覽器)─────────────
ROUTE = ("@app.route('/api/ds04/version/rename', methods=['POST'])", "# redrun 拿掉 @app.route('/api/ds04/version/rename', methods=['POST'])")


def seg06():
    base = R.run(B11.seg07)
    out = []
    S = B11.seg07
    ons = B10.numstat
    for name, how, f in (
            ('① 表上 4 份 × 加 / 刪 8 格任一格與 git show --numstat 3ff51ef 不同', '3ff51ef 的 numstat(量表讀到的,記憶體內)app.py 20 / 5 → 20 / 6;git 庫不動',
             lambda d: d.update({'flask_backend/app.py': ('20', '6')})),
            ('① 份數 ≠ 4', '3ff51ef 的 numstat(記憶體內)多一列 atlas_i18n.js 1 / 0;git 庫不動', lambda d: d.update({'atlas_i18n.js': ('1', '0')}))):
        def ns(sha, f=f):
            d = dict(ons(sha))
            if sha == '3ff51ef':
                f(d)
            return d
        with R.swap(B10, numstat=ns):
            out.append(R.dao(name, how + ';同一支量表重跑', base, R.run(S), [0], how))
    og = B11.git

    def g_main(*a):
        if a == ('merge-base', '--is-ancestor', '3ff51ef', 'main'):
            return 0, ''
        return og(*a)
    with R.swap(B11, git=g_main):
        out.append(R.dao('② 那一顆 commit 落在 main', '量表讀到的 git merge-base --is-ancestor 3ff51ef main(記憶體內)rc 1 → 0;git 庫不動', base, R.run(S), [1], 'rc 1 → 0'))
    src = B9.tree('3ff51ef')
    t = box('t_3ff51ef_route')
    if os.path.isdir(t):
        R.rmtree(t)
    shutil.copytree(src, t, ignore=shutil.ignore_patterns('.b09_ok'))
    made = R.edit(os.path.join(t, 'flask_backend', 'app.py'), *ROUTE)
    ot = B9.tree
    with R.swap(B9, tree=lambda sha: t if sha == '3ff51ef' else ot(sha)):
        out.append(R.dao('③ url_map 總條數 ≠ 217(順手多拿掉一條成 216)', '3ff51ef 樹複本 app.py 多拿掉 /api/ds04/version/rename 那一條路由;量表子行程 import app 重數', base, R.run(S), [2], made))
    cleanup(t)
    out.append(stuck('① 改用 mtime 判 ⇒ 必判不合', '—', '病在量表判準(內容 / mtime),不是受測物 ⇒ 本道沒造'))
    out.append(stuck('② 分支格不是 mp-on-model-fill', '—', '量表的分支名寫在原始碼裡;要造得改量表 ⇒ 本道沒造(落在 main 那一道上面有跑)'))
    out.append(stuck('④ 本庫現查取不到時寫成【命中 0】⇒ 必判量不到與命中 0 混了', '—', '病在報告寫法 ⇒ 本道沒造'))
    return out, '①②:病下在量表讀到的 git 輸出(記憶體內),git 庫不動;③:3ff51ef 樹複本拷進 9_待刪 下病'


# ───────────── 47~50 · SPEC §功能02 / 03 / 06 / 07(b11 seg11 / 12 / 14 / 15;瀏覽器 probe func)─────────────
DB = 'flask_backend/database.py'
CM_COMMIT = ("        conn.commit()\n        return {'ok': True, 'model_id': cur.lastrowid, 'model_key': key,",
             "        conn.rollback()\n        return {'ok': True, 'model_id': cur.lastrowid, 'model_key': key,")
CM_UNIQ = ("    conn = get_conn()\n    try:\n        cur = conn.execute(\n            \"INSERT INTO model (model_key, display_name, created_by, \"",
           "    conn = get_conn()\n    try:\n        conn.execute('DROP INDEX IF EXISTS uq_model_key_nonblank')\n        cur = conn.execute(\n            \"INSERT INTO model (model_key, display_name, created_by, \"")
ART_NULL = ("        conn.execute('INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)',\n                     (hid, a, model_id))",
            "        conn.execute('INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)',\n                     (hid, a, None))")
ART_NOWRITE = ("        mat = materialize_model_ie_from_art(conn, model_id, hid, a, user=user)\n        conn.commit()\n        return {'ok': True, 'model_id': model_id, 'header_id': hid, 'art': a,",
               "        mat = materialize_model_ie_from_art(conn, model_id, hid, a, user=user)\n        conn.rollback()\n        return {'ok': True, 'model_id': model_id, 'header_id': hid, 'art': a,")
ART_NOCHK = ("        if not conn.execute('SELECT 1 FROM model WHERE id=?', (model_id,)).fetchone():\n            return {'ok': False, 'error': 'Model 不存在（model_id=%r）' % (model_id,)}\n        before = conn.execute(",
             "        if False:\n            return {'ok': False, 'error': 'Model 不存在（model_id=%r）' % (model_id,)}\n        before = conn.execute(")
AS_LIST = ("    const eds=(us.users||[]).filter(u=>u.role==='data_entry'&&u.active!==0);",       # manager 呼叫 /api/users 只看得到 editor / viewer(list_users_for)
           "    const eds=(us.users||[]).filter(u=>(u.role==='data_entry'||u.role==='read_only')&&u.active!==0);")  # ⇒ 多放 viewer 才造得出【清單多一個非 editor】
AS_VALID = ("      validate:(v)=>eds.some(x=>x.username===v.trim().toLowerCase())\n        ? null : AtlasI18n.t('dlg.assign.bad',{v:v})",
            "      validate:(v)=>null")
AS_MSG = ("    msg(AtlasI18n.t('msg.assign.ok',{who:u.display_name}),true);", "    msg(AtlasI18n.t('msg.assign.ok',{who:u.username}),true);")
AS_NOWRITE = ("            \"INSERT OR IGNORE INTO ie_assignments (header_id, user_id, assigned_at) VALUES (?,?,datetime('now'))\",",
              "            \"SELECT ?, ?\",")
UM_NOWRITE = ("                     \"VALUES ('', NULL, ?, ?, 'model_rename', ?)\", (model_id, model_id, user or ''))\n        conn.commit()",
              "                     \"VALUES ('', NULL, ?, ?, 'model_rename', ?)\", (model_id, model_id, user or ''))\n        conn.rollback()")
UM_MIP = ("                     \"VALUES ('', NULL, ?, ?, 'model_rename', ?)\", (model_id, model_id, user or ''))\n        conn.commit()",
          "                     \"VALUES ('', NULL, ?, ?, 'model_rename', ?)\", (model_id, model_id, user or ''))\n"
          "        conn.execute('DELETE FROM model_ie_process WHERE id=(SELECT MAX(id) FROM model_ie_process WHERE model_id=?)', (model_id,))\n        conn.commit()")


def fprobe(tag, mutate=None):
    """HEAD 樹複本(mutate 過)上另起一個行程跑 probe func;同一趟同一 tag 只跑一次。回 (b11_func.json 路徑, 造上去)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box('f_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b05_f_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_b11func.py'), t, d], env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=3000)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe func %s → rc=%s(%s)' % (tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    cleanup(t)
    for x in os.listdir(d):                           # 沙盒站的庫複本與備份夾,判定段用不到
        p = os.path.join(d, x)
        if os.path.isdir(p) and x.startswith('b11_func_'):
            R.rmtree(p)
    CACHE[tag] = (os.path.join(d, 'b11_func.json'), made)
    return CACHE[tag]


def fjudged(seg, p):
    with R.swap(B11, FUNC=p):
        return R.run(seg)


def fseg(seg, cases, note_extra=(), need=None):
    """need = {tag: fn(J) → (紅向欄要的狀態真的出現了沒, 實得)};沒出現 ⇒ 那一道 跑不了(判法第 3 步:破壞要真的造上去)。"""
    p0, _ = fprobe('base')
    base = fjudged(seg, p0)
    out = []
    for tag, name, rel, pair, idx in cases:
        p, made = fprobe(tag, edit_f(rel, *pair))
        how = 'HEAD 樹複本 %s;沙盒站 + 真瀏覽器跑 probe func 原樣' % rel
        if need and tag in need and os.path.exists(p):
            got, why = need[tag](json.load(io.open(p, encoding='utf-8')))
            if not got:
                d = R.cant(name, how, '破壞造不上去:原句改上去了(%s),但紅向欄要的那個狀態沒出現 —— %s' % (made[1][:60] if not isinstance(made, str) else made, why))
                d['造上去'] = made
                out.append(d)
                continue
        out.append(R.dao(name, how, base, fjudged(seg, p), idx, made))
    out += list(note_extra)
    return out, '基線 = 同一支 probe func 在 HEAD 樹複本上重量(沙盒站、沙盒帳號每趟隨機密碼不落檔)'


def seg07():
    return fseg(B11.seg11, (
        ('cm_nowrite', '① 右鍵新增只加在畫面、不寫庫(重整仍在 / model 列數 +1 必紅)', DB, CM_COMMIT, [0]),
        ('cm_uniq', '② 拿掉 Model 唯一鍵那一道檢查(同名再建成功、model 列數 +1 必紅)', DB, CM_UNIQ, [1])))


def seg08():
    return fseg(B11.seg12, (
        ('art_null', '① 新增的 ART 的 model_id 為空', DB, ART_NULL, [0]),
        ('art_nowrite', '① 新增只加在畫面、不寫庫(重整仍在必紅)', DB, ART_NOWRITE, [0]),
        ('art_nochk', '② 拿掉該端點【要指定 Model】那一道檢查(不指定 Model 直打成功、ob_articles +1 必紅)', DB, ART_NOCHK, [1])),
        need={'art_nochk': lambda J: (lambda f: (any(v[1] is True for v in (f.get('不指定 Model 直打') or {}).values())
                                                 or (f.get('直打前後 ob_articles 列數') or [0, 0])[0] != (f.get('直打前後 ob_articles 列數') or [0, 0])[1],
                                                 '直打 (status, ok) %s、ob_articles %s(add_art_to_model 那一道拿掉後,_ensure_model_header 第二道【Model 不存在】仍擋;單一破壞造不出【直打成功】)'
                                                 % (f.get('不指定 Model 直打'), f.get('直打前後 ob_articles 列數'))))(J.get('功能03') or {})})


def seg09():
    return fseg(B11.seg14, (
        ('as_list2', '① 可分派清單多出 viewer 帳號', 'ie_list.html', AS_LIST, [0]),
        ('as_valid', '② 打不在清單裡的帳號按得下去(框被關掉)', 'ie_list.html', AS_VALID, [1]),
        ('as_msg', '③ 打清單內的帳號,訊息不含該人顯示名', 'ie_list.html', AS_MSG, [2]),
        ('as_nowrite', '④ set_ie_assignment 沒寫入(該 (header, user) 那一列不在)', DB, AS_NOWRITE, [3])),
        (stuck('① 驗法改用 in 而不是逐行逐字比 ⇒ 必判不合', '—', '病在量表比法 ⇒ 本道沒造'),
         stuck('④ 對本來就在的人拿【列數不變】判沒生效 ⇒ 必判不合', '—', '病在量表判準 ⇒ 本道沒造')),
        need={'as_list2': lambda J: (lambda L: (dict(L.get('我的帳號在清單(逐字)') or []).get('b11_view') is True,
                                                '框裡清單(逐字)%s' % L.get('我的帳號在清單(逐字)')))((J.get('功能06') or {}).get('① 分派框清單') or {})})


def seg10():
    return fseg(B11.seg15, (
        ('um_nowrite', '① 只改畫面不寫庫(重整後回到舊名、model 該列 name 與新名不同)', DB, UM_NOWRITE, [0]),
        ('um_mip', '② 改名順手改到 model_ie_process(刪掉該 Model 最後一列)', DB, UM_MIP, [1])))


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False),
        6: (seg06, False), 7: (seg07, True), 8: (seg08, True), 9: (seg09, True), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(5, SEGS, sys.argv[1:]))
