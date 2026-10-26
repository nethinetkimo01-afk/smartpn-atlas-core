# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 2 批(第 11~20 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 3、4 批那一支(acc_032_recheck_b03 / b04 的 segNN);要開瀏覽器的量測(存 MP、SUM_C2B、K5/K8)
借第 3、4 批 probe 的同名函式,只把樹複本、落檔夾換成 `9_待刪\\redrun\\b02\\`。破壞只在複本上(10_SPEC 複本 / HEAD 樹複本 /
3_過程\\工具 複本 / 落檔複本)。要開瀏覽器的段(11、14、15、20)經 heavy.py run 4 起。
用法:python tools\\redrun_b02.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import io
import json
import os
import re
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b03 as B3        # noqa: E402
import acc_032_recheck_b03_probe as P3  # noqa: E402
import acc_032_recheck_b04 as B4        # noqa: E402
import acc_032_recheck_b04_probe as P4  # noqa: E402

P, F, X = R.P, R.F, R.X
SPEC = R.SPEC


def box(*a):
    p = os.path.join(R.BOX, 'b02', *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def sec_n(head_re, old):
    s = R.rd(SPEC)
    a, b = R.sec_span(s, head_re)
    return s[a:b].count(old)


def probe(mod, fn_name, root, tag):
    """probe 的同名函式(mp / c2b / k5)在 root 樹複本上跑,落檔進 9_待刪\\redrun\\b02\\<tag>\\;回那個資料夾。"""
    d = box(tag, 'x')[:-2]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    with R.swap(mod, tree=lambda: root, BOX=d):
        getattr(mod, fn_name)()
    return d


def tools_copy(tag, names):
    """3_過程\\工具 底下幾支複本(量測模組 TOOLS 換成這裡)。"""
    d = box('tools_' + tag, 'x')[:-2]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for n in names:
        shutil.copyfile(os.path.join(B3.TOOLS, n), os.path.join(d, n))
    return d


# ───────────── 11 · SPEC §5-9-8-4(b03 seg02;④ 要瀏覽器)─────────────
CUT = 'e1ead51'


def git_real(rev, path):
    """B3.git_prod 的 cwd 是模組全域 ROOT;換成樹複本(不是 git 倉庫)時 git show 會失敗 ⇒ 一律在真工作樹跑(第 1 次實得:①㈡ ㈢ 連帶把 ①㈠ ② 翻成不合)。"""
    import subprocess
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, path)], cwd=R.ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def seg11():
    B3.git_prod = git_real
    base = R.run(B3.seg02)
    out = []
    real_bak, real_gp = B3.bak, B3.git_prod
    strip = lambda t: t.replace(B3.OLD_MP, '') if t else t

    def bak_strip(name):
        return strip(real_bak(name))

    def gp(mod):
        def f(rev, path):
            t = real_gp(rev, path)
            return mod(t) if (rev == CUT + '^' and path == 'models.html') else t
        return f
    with R.swap(B3, bak=bak_strip, git_prod=gp(strip)):
        out.append(R.dao('① ㈠ 改前就沒有那一段的 C953_ORIG 複本', '兩份【改前】(_待Jim刪除 的 C953_RED_ORIG 與 git e1ead51^:models.html)都換成拿掉那一段的複本(記憶體內)',
                         base, R.run(B3.seg02), [0], 'OLD_MP → 空'))
    t = R.tree('s11a')
    p = os.path.join(t, 'models.html')
    R.wr(p, R.rd(p) + '\n' + B3.OLD_MP + '\n')
    with R.swap(B3, ROOT=t):
        out.append(R.dao('① ㈡ 產品樹複本放回那一段', 'HEAD 樹複本 models.html 尾端放回那一段', base, R.run(B3.seg02), [1], '現檔命中 0 → 1'))
    cleanup(t)
    t = R.tree('s11b')
    made = R.edit(os.path.join(t, 'models.html'), '存 MP</button>', '</button>')
    with R.swap(B3, ROOT=t):
        out.append(R.dao('① ㈢ 連【存 MP】鈕的字一起刪', 'HEAD 樹複本 models.html「存 MP</button>」→「</button>」', base, R.run(B3.seg02), [2], made))
    cleanup(t)
    with R.swap(B3, git_prod=gp(lambda x: x + '\n' + B3.OLD_MP if x else x)):
        out.append(R.dao('② 那一段改前命中 2 段照樣下刀', 'git e1ead51^:models.html 換成多貼一份那一段的複本(記憶體內)', base, R.run(B3.seg02), [3], '改前命中 1 → 2'))
    old = '★★`→` 一併拿掉:★它是【整句命中字元】之一,★★而它★不是欄位名,★是排版用的箭頭'
    sp = R.spec_copy_sec('s11c', r'5-9-8-4 ', old, '★★`→` 一併拿掉', count=sec_n(r'5-9-8-4 ', old))
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('③ 拿掉 → 一併拿掉的理由', '10_SPEC.md 複本 5-9-8-4 那一句理由刪掉', base, R.run(B3.seg02), [4], '理由 → 空'))
    cleanup(sp)
    g = R.patched(B3.seg02, [("capture_output=True).stdout\n    eb, ea", "capture_output=True).stdout.replace(b'\\n', b'\\r\\n')\n    eb, ea")])
    out.append(R.dao('⑤ models.html 複本整檔行尾翻掉', '改後那一版 blob 整檔 LF → CRLF(記憶體內複本)再比', base, R.run(g), [6], 'LF → CRLF'))
    # ④ 要瀏覽器:存 MP
    if os.environ.get('REDRUN_BROWSER') == '1':
        t0 = R.tree('s11mp0')
        d0 = probe(P3, 'mp', t0, 's11mp0')
        cleanup(t0)
        with R.swap(B3, BOX=d0):
            base4 = R.run(B3.seg02)
        t = R.tree('s11mp1')
        made = R.edit(os.path.join(t, 'models.html'), 'async function saveMp(id){\n', 'async function saveMp(id){ return;   // redrun 破壞④\n')
        d1 = probe(P3, 'mp', t, 's11mp1')
        cleanup(t)
        with R.swap(B3, BOX=d1):
            out.append(R.dao('④ 對照組:saveMp() 弄壞 ⇒ 按【存 MP】存不住', 'HEAD 樹複本 models.html saveMp() 第一行 return;沙盒 /models manager 按存 MP(probe mp 原樣)',
                             base4, R.run(B3.seg02), [5], made))
    else:
        out.append(R.cant('④ 對照組:saveMp() 弄壞', '要開瀏覽器', '本趟 --nobrowser;經 heavy.py run 4 那一趟補(本道不計入)'))
    return out, '④ 的基線用同一支 probe mp 在 HEAD 樹複本上重量'


# ───────────── 12 · SPEC §5-9-8-6(b03 seg03;不開瀏覽器)─────────────
JIA = '| **甲 · 權限被擋才出現** | 5 |'


def seg12():
    base = R.run(B3.seg03)
    out = []
    sp = R.spec_copy_sec('s12a', r'5-9-8-6 ', JIA, '| **甲 · 權限被擋才出現** | 4 |')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('① 甲堆拿掉一種(種數 5 → 4)', '10_SPEC.md 複本 5-9-8-6 甲列種數 5 → 4', base, R.run(B3.seg03), [0], '5 → 4'))
    cleanup(sp)
    sp = R.spec_copy_sec('s12b', r'5-9-8-6 ', '`尚無 DS-04 版本`、', '`尚無 DS-04 版本`、`redrun 不存在的字面`、')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 表複本放一種命中字面清單裡沒有的字', '10_SPEC.md 複本 5-9-8-6 乙列多一個字面', base, R.run(B3.seg03), [1], '多 1 種'))
    cleanup(sp)
    sp = R.spec_copy_sec('s12c', r'5-9-8-6 ', '`尚無 DS-04 版本`、', '')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 處置寫成把例刪掉', '10_SPEC.md 複本 5-9-8-6 乙列刪掉一個字面', base, R.run(B3.seg03), [1], '少 1 種'))
    cleanup(sp)
    sp = R.spec_copy_sec('s12d', r'5-9-8-6 ', '| ★★`5-10-1` ★逐字要的', '| ★★`5-99-9` ★逐字要的')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('③ 乙堆【現在為什麼在畫面上】指到不存在的節', '10_SPEC.md 複本 5-9-8-6 乙列 5-10-1 → 5-99-9', base, R.run(B3.seg03), [2], '5-10-1 → 5-99-9'))
    cleanup(sp)
    o = '白名單要不要加'
    sp = R.spec_copy_sec('s12e', r'5-9-8-6 ', o, '白名單要', count=sec_n(r'5-9-8-6 ', o))
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('④ ㈠ 規格複本刪掉那一句原文(的一段字)', '10_SPEC.md 複本 5-9-8-6「白名單要不要加」→「白名單要」', base, R.run(B3.seg03), [3], '刪「不要加」'))
    cleanup(sp)
    h = '#### 5-9-13-14 ★★`C-994` —— '
    sp = R.spec_copy(('s12f'), h, '#### 5-9-13-14 ★★ —— ')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('④ ㈡ 5-9-13-14 複本拿掉 C-994', '10_SPEC.md 複本 5-9-13-14 標題拿掉 C-994', base, R.run(B3.seg03), [3], '拿掉 C-994'))
    cleanup(sp)
    sp = R.spec_copy_sec('s12g', r'5-9-8-6 ', '`尚無 DS-04 版本`、', '`MP(舊層 · 已被 IE 秒衍生取代)→`、`尚無 DS-04 版本`、')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('⑤ 對照組:MP 說明句出現在這 11 種裡', '10_SPEC.md 複本 5-9-8-6 乙列多放 MP 說明句', base, R.run(B3.seg03), [4], 'MP 說明句進表'))
    cleanup(sp)
    return out, ''


# ───────────── 13 · SPEC §5-9-9-6(b03 seg04;不開瀏覽器,破壞在落檔複本)─────────────
def seg13():
    base = R.run(B3.seg04)
    out = []
    real_h, real_b = B3.jhist, B3.jbox
    KD = '母體漂移(那一顆不見了/文字變了)'

    def jh(mod):
        def f(name, rel):
            d, same = real_h(name, rel)
            if name == 'C954_按下去那一路_實得.json':
                d = copy.deepcopy(d)
                mod(d)
            return d, same
        return f

    def drop_drift(d):
        r = next(r for v in d['角色'].values() for r in v['rows'] if KD in r)
        del r[KD]

    def drop_land(d):
        h = next(h for v in d['角色'].values() for r in v['rows'] for h in (r.get('按出來的新命中') or []) if '按完人在哪一頁' in h)
        del h['按完人在哪一頁']

    def drop_seg(d):
        del d['合計']['按出來的新命中合計']

    def drop_kind(d):
        d['★按出來的命中字面'] = []
    for name, how, mod in (('① 落檔複本拿掉某一頁次的【母體漂移】', '某一頁次那一列刪掉母體漂移欄', drop_drift),
                           ('① 落檔複本拿掉某一段的【按完人在哪一頁】', '某一段命中刪掉按完人在哪一頁欄', drop_land),
                           ('② 只留總數:拿掉【段數】', '合計刪掉按出來的新命中合計(段數)', drop_seg),
                           ('② 只留總數:拿掉【不同字面的種數】', '命中字面清單清空(種數)', drop_kind)):
        with R.swap(B3, jhist=jh(mod)):
            out.append(R.dao(name, 'C-954 全量落檔複本(記憶體內):' + how, base, R.run(B3.seg04), [0], how))

    def jb(name):
        d = real_b(name)
        if name == 'b03_smoke_viewer_2.json' and d:
            d = copy.deepcopy(d)
            d['★按出來的命中字面'].append({'字面': 'redrun 第二趟多出來的一段新字面'})
        return d
    with R.swap(B3, jbox=jb):
        out.append(R.dao('③ 連跑兩趟,第二趟種數與第一趟不同', 'smoke viewer 第二趟落檔複本(記憶體內)多一段新字面', base, R.run(B3.seg04), [1], '第二趟 +1 種'))
    with R.swap(B3, jbox=lambda name: None if name == 'b03_smoke_viewer_2.json' else real_b(name)):
        out.append(R.dao('③ 只跑一趟就交', '第二趟落檔拿掉(只有一趟)', base, R.run(B3.seg04), [1], '第二趟 → 無', flip_on=(F, X)))
    return out, '③「只跑一趟就交」:紅向欄逐字「必判不可重現那一條沒證」⇒ 量測回 跑不了(沒有第二趟)也算翻'


# ───────────── 14 · SPEC §5-9-10 / 15 · §5-9-10-2(b03 seg06 / seg07;② ③ 要瀏覽器)─────────────
B2LINE = "    pending.append('Block2 大底課三欄（標準產量／貼底人員／生產效率）：' + STF_NOTE)\n"
C2B = {}


def c2b(tag, mutate):
    """probe c2b 在 HEAD 樹複本(mutate 過)上跑一次;同一趟同一 tag 只跑一次(14 / 15 共用)。"""
    if tag in C2B:
        return C2B[tag]
    t = R.tree('c2b_' + tag)
    made = mutate(t) if mutate else '原樣'
    d = probe(P3, 'c2b', t, 'c2b_' + tag)
    cleanup(t)
    C2B[tag] = (d, made)
    return C2B[tag]


def add_item(t):
    return R.edit(os.path.join(t, 'flask_backend', 'database.py'), B2LINE, B2LINE + "    pending.append('Block9 redrun 多一條')\n")


def drop_item(t):
    return R.edit(os.path.join(t, 'flask_backend', 'database.py'), "    pending.append('Block2 總計（Total PPH／TCT）：含大底課 → 待定義')\n", '')


def code_breaks(fn, out, base, first_sentence):
    t = R.tree('cb1')
    made = R.edit(os.path.join(t, 'flask_backend', 'database.py'), B2LINE,
                  ("    # %s\n" % first_sentence) + B2LINE)
    with R.swap(B3, ROOT=t):
        out.append(R.dao('① database.py 複本放回【依中樞裁定】', 'HEAD 樹複本 database.py 待定義清單那一段前放回一行「%s」' % first_sentence[:30], base, R.run(fn), [0], made))
    cleanup(t)
    t = R.tree('cb2')
    made = R.edit(os.path.join(t, 'flask_backend', 'database.py'), B2LINE, "    _jq = 'JIM_QUESTIONS'\n" + B2LINE)
    with R.swap(B3, ROOT=t):
        out.append(R.dao('② 該函式內放回一個 JIM_QUESTIONS', 'HEAD 樹複本 database.py 該函式內加一行 JIM_QUESTIONS', base, R.run(fn), [0], made))
    cleanup(t)


def seg14():
    base = R.run(B3.seg06)
    out = []
    code_breaks(B3.seg06, out, base, '依中樞裁定')
    real_b = B3.jbox

    def stale(name):
        d = real_b(name)
        if name == 'b03_c2b.json' and d:
            d = copy.deepcopy(d)
            d['起站時刻'] = 0.0                      # 量測拿它跟 database.py mtime(數字)比;第 1 次寫成字串 ⇒ 量測程式崩
        return d
    with R.swap(B3, jbox=stale):
        out.append(R.dao('② 不重起站、拿舊行程量', 'b03_c2b.json 複本(記憶體內)起站時刻改成 0(早於 database.py mtime)', base, R.run(B3.seg06), [1], '起站時刻 → 0'))
    if os.environ.get('REDRUN_BROWSER') == '1':
        d0, _ = c2b('base', None)
        with R.swap(B3, BOX=d0):
            base2 = R.run(B3.seg06)
        d1, made = c2b('add', add_item)
        with R.swap(B3, BOX=d1):
            out.append(R.dao('② SUM_C2B 清單多放一條', 'HEAD 樹複本 database.py 待定義清單多一條;重起沙盒站真瀏覽器按 SUM_C2B(probe c2b 原樣)', base2, R.run(B3.seg06), [1], made))
        d2, made = c2b('drop', drop_item)
        with R.swap(B3, BOX=d2):
            out.append(R.dao('③ 拿掉另外那 5 條之一', 'HEAD 樹複本 database.py 待定義清單拿掉「Block2 總計」那一條;重起沙盒站重量', base2, R.run(B3.seg06), [2], made))
    else:
        out.append(R.cant('② ③ 清單多 / 少一條', '要開瀏覽器', '本趟 --nobrowser;經 heavy.py run 4 那一趟補(本道不計入)'))
    return out, '② ③ 的基線用同一支 probe c2b 在 HEAD 樹複本上重量'


def seg15():
    base = R.run(B3.seg07)
    out = []
    code_breaks(B3.seg07, out, base, '大底課（Stockfitting）依中樞裁定先空白不動：不取數、不推算、不預設值')
    if os.environ.get('REDRUN_BROWSER') == '1':
        d0, _ = c2b('base', None)
        with R.swap(B3, BOX=d0):
            base2 = R.run(B3.seg07)
        d2, made = c2b('drop', drop_item)
        with R.swap(B3, BOX=d2):
            out.append(R.dao('③ 對照組:改字同時把待定義清單拿掉一條', 'HEAD 樹複本 database.py 待定義清單拿掉一條(①② 原樣 0);重起沙盒站重量', base2, R.run(B3.seg07), [1], made))
    else:
        out.append(R.cant('③ 清單少一條', '要開瀏覽器', '本趟 --nobrowser;經 heavy.py run 4 那一趟補(本道不計入)'))
    return out, ''


# ───────────── 16 · SPEC §5-9-12-5(b03 seg08;不開瀏覽器)─────────────
def seg16():
    base = R.run(B3.seg08)
    out = []
    d = tools_copy('s16a', ['_c954_click.py'])
    p = os.path.join(d, '_c954_click.py')
    s = R.rd(p)
    m = re.search(r'\ndef judge_text\(.*?(?=\ndef |\nclass )', s, re.S)
    blk = m.group(0)
    blk2 = blk.replace('def judge_text(', 'def judge_text( ', 1)
    R.wr(p, s.replace(blk, blk2))
    with R.swap(B3, TOOLS=d):
        out.append(R.dao('① judge_text 改掉一個字', '_c954_click.py 複本 judge_text 定義行多一個空白', base, R.run(B3.seg08), [0], 'judge_text( → judge_text( '))
    cleanup(d)
    real_b = B3.jbox

    def jb(mod):
        def f(name):
            x = real_b(name)
            if name == 'b03_smoke_editor_1.json' and x:
                x = copy.deepcopy(x)
                mod([r for v in x['角色'].values() for r in v['rows']][0])
            return x
        return f

    def no_alert(r):
        cg = r['對照組']
        k3 = [k for k in cg if k.startswith('③')][0]
        cg[k3] = 0
        cg['合'] = False

    def drift(r):
        r['對照鈕在母體裡'] = 2
    with R.swap(B3, jbox=jb(no_alert)):
        out.append(R.dao('② 對話框那一條腿拿掉(對照組 ③ alert 撈不到)', 'smoke editor 落檔複本(記憶體內)對照組 ③ = 0、合 = false', base, R.run(B3.seg08), [1], '③ 1 → 0'))
    with R.swap(B3, jbox=jb(drift)):
        out.append(R.dao('③ 同一頁與修之前那一趟不同(對照鈕在母體裡 ≠ 3)', 'smoke editor 落檔複本(記憶體內)對照鈕在母體裡 3 → 2', base, R.run(B3.seg08), [2], '3 → 2'))
    d = tools_copy('s16b', ['_c954_click.py'])
    p = os.path.join(d, '_c954_click.py')
    R.wr(p, R.rd(p) + '\ndef _redrun_bad(:\n')
    with R.swap(B3, TOOLS=d):
        out.append(R.dao('④ 複本放一個語法錯', '_c954_click.py 複本尾端加一行語法錯', base, R.run(B3.seg08), [3], '+ def _redrun_bad(:'))
    cleanup(d)
    d = tools_copy('s16c', ['_c954_click.py'])
    p = os.path.join(d, '_c954_click.py')
    b = open(p, 'rb').read()
    i = b.index(b'\n')
    open(p, 'wb').write(b[:i] + b'\r' + b[i:])
    with R.swap(B3, TOOLS=d):
        out.append(R.dao('④ 任一行寫成 CRLF', '_c954_click.py 複本第 1 行行尾改 CRLF', base, R.run(B3.seg08), [3], 'CRLF 0 → 1'))
    cleanup(d)
    return out, ''


# ───────────── 17 · SPEC §5-9-13(b03 seg09;不開瀏覽器,破壞在判準來源檔複本)─────────────
def seg17():
    import _c953_whitelist as W
    base = R.run(B3.seg09)
    out = []
    src = W.JIM
    for name, old, new in (('加一類', '6 頁面標題\n', '6 頁面標題  7 redrun 多一類\n'),
                           ('長度門檻 8 → 9', '只要長度 ≥ 8 個字', '只要長度 ≥ 9 個字'),
                           ('那五個字元多一個', '「【」其中之一', '「【」「#」其中之一')):
        p = box('jim_' + name.replace(' ', '') + '.md')
        shutil.copyfile(src, p)
        made = R.edit(p, old, new)
        with R.swap(W, JIM=p, _JIM_HIT=[p]):
            out.append(R.dao('規格(判準來源檔)複本:' + name, '01_IN_2026-09-04 判準來源檔複本 ' + name, base, R.run(B3.seg09), [0], made))
        cleanup(p)
    p = box('jim_原樣.md')
    shutil.copyfile(src, p)
    with R.swap(W, JIM=p, _JIM_HIT=[p]):
        ctl = R.run(B3.seg09)
    cleanup(p)
    ok = ctl[0] is not None and ctl[0][0][1] == P
    out.append({'道': '對照組:三處都原樣(來源檔逐位元複本)⇒ 加 0 刪 0 ⇒ 過', '造法': '判準來源檔原樣複本', '造上去': '—', '指定子項': [1],
                '判': R.OK if ok else R.NOFLIP, '理由': '對照組第 1 子項 = %s(期望 過)' % (ctl[0][0][1] if ctl[0] else ctl[1]),
                '各子項 基線→破壞後': R.flips(base, ctl), '破壞後 指定子項實得': [ctl[0][0][2][:300] if ctl[0] else ctl[1]]})
    return out, '三處逐一各做一次(紅向欄:每一次都必須翻紅)'


# ───────────── 18 · SPEC §5-9-13-4(b03 seg12;不開瀏覽器)─────────────
SHI1 = '`🔒 需要 經理 / 管理員 權限才能檢視審核佇列。`'


def seg18():
    base = R.run(B3.seg12)
    out = []
    real_h = B3.jhist

    def jh(name, rel):
        d, same = real_h(name, rel)
        if name == 'C953_白名單掃描_實得_c973.json':
            d = copy.deepcopy(d)
            for x in d['命中字面']:
                if x['字面'] == SHI1.strip('`'):
                    x['字面'] = x['字面'] + 'x'
        return d, same
    with R.swap(B3, jhist=jh):
        out.append(R.dao('① 落檔複本改掉一字(實例一)', 'C-973 落檔複本(記憶體內)實例一那個字面多一個字', base, R.run(B3.seg12), [0], '+x'))
    sp = R.spec_copy_sec('s18a', r'5-9-13-4 ', '| ★★**容得下**(①②③全成立) |', '| ★★**容不下** |')
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 判定複本動一處:實例一表上改成容不下', '10_SPEC.md 複本 5-9-13-4 實例一【容不容得下】容得下 → 容不下', base, R.run(B3.seg12), [0], '容得下 → 容不下'))
    cleanup(sp)
    g = R.patched(B3.seg12, [("brk = bool(re.search(r'[()（）]', w))", "brk = False")])
    out.append(R.dao('③ 讓實例三被算成【容得下】', '量測函式複本:括號判斷拿掉(實例三重算成容得下)', base, R.run(g), [0], 'brk → False'))
    return out, ''


# ───────────── 19 · SPEC §5-9-13-10(b03 seg14;不開瀏覽器)─────────────
def seg19():
    base = R.run(B3.seg14)
    out = []
    d = tools_copy('s19a', ['_c975_reg.py', '_c953_whitelist.py'])
    made = R.edit(os.path.join(d, '_c975_reg.py'), "TABLE_SEC = '5-9-13-10'", "TABLE_SEC = '5-9-13-8'")
    with R.swap(B3, TOOLS=d):
        out.append(R.dao('① 量表原始碼複本讀的節次改成 5-9-13-8', '_c975_reg.py 複本 TABLE_SEC → 5-9-13-8', base, R.run(B3.seg14), [0], made))
    cleanup(d)
    s = R.rd(SPEC)
    a, b = R.sec_span(s, r'5-9-13-8 ')
    first_row = [ln for ln in s[a:b].split('\n') if ln.startswith('| 1 |')][0]
    sp = R.spec_copy_sec('s19b', r'5-9-13-8 ', first_row, first_row.replace('| 1 |', '| 1 ', 1))
    with R.swap(B3, SPEC=sp):
        out.append(R.dao('② 規格複本 5-9-13-8 那張表刪一個字', '10_SPEC.md 複本 5-9-13-8 第 1 列刪一個「|」', base, R.run(B3.seg14), [1], '刪 1 字'))
        g = R.patched(B3.seg14, [("P if old8 and has10 and not gone else F", "P if has10 else F")])
        weak = R.run(g)
    cleanup(sp)
    ok = weak[0] is not None and weak[0][1][1] == P
    out.append({'道': '② 對照:判準只量【新的在】、不量 5-9-13-8 還在 ⇒ 同一種破壞不翻紅(證明 5-9-13-8 那一半要量)', '造法': '量測函式複本:② 只看 5-9-13-10 在;規格複本同上',
                '造上去': '判準 → 只看 has10', '指定子項': [2], '判': R.OK if ok else R.NOFLIP,
                '理由': '弱化判準下第 2 子項 = %s(期望 過 = 被兩張都在騙過)' % (weak[0][1][1] if weak[0] else weak[1]),
                '各子項 基線→破壞後': R.flips(base, weak), '破壞後 指定子項實得': [weak[0][1][2][:300] if weak[0] else weak[1]]})
    return out, ''


# ───────────── 20 · SPEC §5-10-5(b04 seg01;K5 / K8 要瀏覽器)─────────────
IDX = {'K1': 0, 'K2': 1, 'K3': 2, 'K4': 3, 'K6': 4, 'K5': 5, 'K8': 6, 'K7': 7}
LOAD = '<span style="color:#8E8E93" data-c6="7" data-c7="5-10-5">月份 <b>${esc(month())}</b> · 狀態載入中…</span>'


def muti_box(tag):
    """b04 muti() 落檔夾換到 redrun(它原本寫 032_recheck 的 b04_*;不覆蓋上一批的證據)。"""
    d = box('muti_' + tag, 'x')[:-2]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    c975 = os.path.join(B4.BOX, 'b04_c975_from_b.json')
    if os.path.exists(c975):
        shutil.copyfile(c975, os.path.join(d, 'b04_c975_from_b.json'))
    return d


def run20(tree=None, spec=None, k5dir=None, tag='x'):
    import _c976_muti as M
    import _c885_page_scan as PS
    kw = {'BOX': muti_box(tag)}
    if tree:
        kw['ROOT'] = tree
    if spec:
        kw['SPEC'] = spec
    # 沒給樹複本 ⇒ 一律指回真工作樹(第 1 次實得:前一段 probe c2b 的 wire() 把 PS.APP 改到已刪的樹複本、沒還原 ⇒ 基線程式崩)
    root = tree or R.ROOT
    with R.swap(B4, **kw), R.swap(M, PROD=root), R.swap(PS, APP=os.path.join(root, 'flask_backend', 'app.py')), \
            R.swap(B4.REG, SPEC=spec or os.path.join(R.DC, '1_規格', 'M1_IE', '10_SPEC.md')):
        if k5dir:
            shutil.copyfile(os.path.join(k5dir, 'b04_k5.json'), os.path.join(kw['BOX'], 'b04_k5.json'))
        else:
            src = os.path.join(B4.BOX if False else r'D:\smartpn-datacenter\DC\9_待刪\032_recheck', 'b04_k5.json')
            if os.path.exists(src):
                shutil.copyfile(src, os.path.join(kw['BOX'], 'b04_k5.json'))
        r = R.run(B4.seg01)
    cleanup(kw['BOX'])
    return r


def seg20():
    base = run20(tag='base')
    out = []
    sp = R.spec_copy('s20a', '\n### 5-10-5 ', '\n### 5-10-5x ')
    out.append(R.dao('K1 節次表拿掉 5-10-5', '10_SPEC.md 複本「### 5-10-5 」標題改掉', base, run20(spec=sp, tag='k1'), [IDX['K1']], '5-10-5 → 5-10-5x'))
    cleanup(sp)
    o = '★★**可登記**(★`C-976` 已掛碼)'
    sp = R.spec_copy_sec('s20b', r'5-9-13-10 ', o, '★★**不可登記**')
    out.append(R.dao('K2 5-9-13-10 第 8 列裁改成非【可登記】', '10_SPEC.md 複本 5-9-13-10 第 8 列裁 → 不可登記', base, run20(spec=sp, tag='k2'), [IDX['K2']], '可登記 → 不可登記'))
    cleanup(sp)
    t = R.tree('s20c')
    made = R.edit(os.path.join(t, 'bianche.html'), LOAD, LOAD.replace('狀態載入中', '狀態讀取中'))
    out.append(R.dao('K3 bianche.html 那一句改一字', 'HEAD 樹複本 bianche.html 狀態載入中 → 狀態讀取中', base, run20(tree=t, tag='k3'), [IDX['K3']], made))
    cleanup(t)
    t = R.tree('s20d')
    made = R.edit(os.path.join(t, 'bianche.html'), LOAD,
                  '<span data-c6="7" data-c7="5-10-5"><span style="color:#8E8E93">月份 <b>${esc(month())}</b> · 狀態載入中…</span></span>')
    out.append(R.dao('K4 data-c6 / data-c7 移到祖先容器', 'HEAD 樹複本 bianche.html 兩個屬性搬到外層 span(直接父層沒有)', base, run20(tree=t, tag='k4'), [IDX['K4']], made))
    cleanup(t)
    t = R.tree('s20e')
    import _c976_muti as M
    n = 0
    for fn in os.listdir(t):
        if fn.endswith(('.html', '.js')):
            p = os.path.join(t, fn)
            s = R.rd(p)
            s2 = s
            for k in M.KEYS:
                s2 = s2.replace(k, '')
            if s2 != s:
                R.wr(p, s2)
                n += 1
    out.append(R.dao('K6 暫態母體清成 0', 'HEAD 樹複本根目錄 .html / .js 把 _c976_muti KEYS(載入中 / Loading …)字面全拿掉(%d 支)' % n, base, run20(tree=t, tag='k6'),
                     [IDX['K6']], '%d 支檔' % n))
    cleanup(t)
    o = '資料回來之前★不得整塊空白'
    sp = R.spec_copy_sec('s20f', r'^### 5-10-5 ', o, '資料回來之前', count=sec_n(r'^### 5-10-5 ', o))
    out.append(R.dao('K7 本節三條規則之一從本文拿掉', '10_SPEC.md 複本 5-10-5 本文「不得整塊空白」拿掉', base, run20(spec=sp, tag='k7'), [IDX['K7']], '拿掉一條'))
    cleanup(sp)
    if os.environ.get('REDRUN_BROWSER') == '1':
        t0 = R.tree('s20k5base')
        d0 = probe(P4, 'k5', t0, 's20k5base')
        cleanup(t0)
        base5 = run20(k5dir=d0, tag='k5base')
        t = R.tree('s20k5')
        made = R.edit(os.path.join(t, 'bianche.html'), LOAD, LOAD.replace(' data-c6="7" data-c7="5-10-5"', ''))
        d1 = probe(P4, 'k5', t, 's20k5')
        cleanup(t)
        out.append(R.dao('K5 / K8 站上供舊碼(沒有 data-c7="5-10-5")', 'HEAD 樹複本 bianche.html 拿掉兩個屬性;沙盒站真畫面 + 掃描器 JS(probe k5 原樣)',
                         base5, run20(k5dir=d1, tag='k5'), [IDX['K5'], IDX['K8']], made))
    else:
        out.append(R.cant('K5 / K8 站上供舊碼', '要開瀏覽器', '本趟 --nobrowser;經 heavy.py run 4 那一趟補(本道不計入)'))
    return out, 'K4 / K6 的 muti() 落檔換到 9_待刪\\redrun\\b02\\muti_*(不覆蓋第 4 批 032_recheck 那幾份);K5/K8 基線用同一支 probe k5 在 HEAD 樹複本上重量'


SEGS = {11: (seg11, True), 12: (seg12, False), 13: (seg13, False), 14: (seg14, True), 15: (seg15, True),
        16: (seg16, False), 17: (seg17, False), 18: (seg18, False), 19: (seg19, False), 20: (seg20, True)}
SEGS = {k - 10: v for k, v in SEGS.items()}

if __name__ == '__main__':
    sys.exit(R.main(2, SEGS, sys.argv[1:]))
