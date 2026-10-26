# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 16 批(第 151~160 條;SPEC §5-9-13-3-a ~ §8-3)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
借「查 · 已實作退回」現成量表的 5 條(判法逐字照用,只把它讀的路徑 / 落檔夾換成複本):
  152 §5-9-13-8 = acc_032_recheck_b03.seg13、155 §5-10-1 = b03.seg15(探針 b03_probe.empty)、
  156 §第七部 = acc_032_recheck_b04.seg03(探針 b04_probe.states)、159 §8-2-b = b04.seg05(w_counts)、
  160 §8-3 = b04.seg09 那一份 HTTP 探針(acc_032_recheck_b04_http,經 redrun_b16_http 加破壞案)。
其餘 5 條(151、153、154、157、158)照各條驗收方式欄逐字寫量表 j1NN(),驗收欄每一個子項怎麼量寫在 docstring。
瀏覽器的兩條(155、156)先由 tools\\redrun_b16_probe.py 經 heavy.py run 4 量好落檔,本支只讀。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b16.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b03 as B3        # noqa: E402
import acc_032_recheck_b04 as B4        # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
DCROOT = os.path.dirname(DC)
TOOLS = os.path.join(DC, '3_過程', '工具')
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
C809 = os.path.join(DC, '3_過程', '_c809_規格掃描_20260822.md')
SPEC = R.SPEC
SPEC_REL = 'DC/1_規格/M1_IE/10_SPEC.md'
FIRST974 = '8b9ee9dd'      # DC 版本線上 5-9-13-9(C-974)第一次出現的那一顆(git log --reverse -S,2026-09-06)
PY = sys.executable
REG = B3.REG
PBOX = os.path.join(R.BOX, 'b16', 'probe')
HBOX = os.path.join(R.BOX, 'b16', 'http')
VBOX = os.path.join(R.BOX, 'b16', 'v82')
CACHE = {}


def box(*a):
    p = os.path.join(R.BOX, 'b16', *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def pf(ok):
    return P if ok else F


def items(subs):
    return [(k, v[0], v[1] if isinstance(v[1], str) else json.dumps(v[1], ensure_ascii=False, default=str)) for k, v in subs]


def frun(fn, *a, **kw):
    return R.run(lambda: (items(fn(*a, **kw)), ''))


def need_base(name, how, base, idx):
    v, why = R.judge(base, base, idx)
    if v == R.CANT:
        d = R.cant(name, how, why)
        d['基線實得'] = [(base[0][i][2][:400] if base[0] and i < len(base[0]) else base[1]) for i in idx]
        return d
    return None


def dao_need(name, how, base, broken, idx, made, need=None):
    nb = need_base(name, how, base, idx)
    if nb:
        return nb
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:紅向欄要的那個狀態沒出現 —— %s' % str(need[1])[:300])
        d['造上去'] = made
        return d
    d = R.dao(name, how, base, broken, idx, made)
    if need is not None:
        d['狀態出現'] = str(need[1])[:300]
    return d


def jload(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def spec_rows(spec_text, code, ncol):
    return B3.rows_of(REG.section_body(spec_text, code) or '', ncol)


def spec_copy_lines(tag, code_re, fn):
    """10_SPEC 複本:只在 code_re 那一節裡,逐行交給 fn(行) → 新行;回 (路徑, 改了幾行)。"""
    s = R.rd(SPEC)
    a, b = R.sec_span(s, code_re)
    body = s[a:b].split('\n')
    new = [fn(ln) for ln in body]
    n = sum(1 for x, y in zip(body, new) if x != y)
    p = box('spec_%s.md' % tag)
    R.wr(p, s[:a] + '\n'.join(new) + s[b:])
    return p, n


# ───────────── 151 · SPEC §5-9-13-3-a(自寫量表;不開瀏覽器)─────────────
def reg2(tag, pairs=()):
    """DC\\3_過程\\工具\\_c973_reg2.py 的文字複本(SRC 改指 9_歸檔 那一份、OUT 改指沙盒;其餘逐字)→ 載入(模組層就跑完)。
    回 (模組, 例外訊息);載入時拋 Bad(活性樣本不過)⇒ (None, 訊息)。"""
    txt = R.rd(os.path.join(TOOLS, '_c973_reg2.py'))
    base_pairs = [(r"SRC = r'D:\smartpn-datacenter\DC\3_過程\C953_白名單掃描_實得_c973.json'", "SRC = r'%s'" % os.path.join(HIST, 'C953_白名單掃描_實得_c973.json')),
                  (r"OUT = r'D:\smartpn-datacenter\DC\3_過程\C973_七種_可登記性_實得.json'", "OUT = r'%s'" % box('c973_%s.json' % tag))]
    for old, new in base_pairs + list(pairs):
        n = txt.count(old)
        if n != 1:
            raise AssertionError('破壞造不上去:_c973_reg2.py 裡「%s」出現 %d 次' % (old[:60], n))
        txt = txt.replace(old, new)
    p = box('mods', '_c973_reg2__%s.py' % tag)
    R.wr(p, txt)
    sp = importlib.util.spec_from_file_location('b16_reg2_%s' % tag, p)
    m = importlib.util.module_from_spec(sp)
    import contextlib
    buf = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')      # 工具自己會 sys.stdout.reconfigure ⇒ 要給它一個有 reconfigure 的串流
    try:
        with contextlib.redirect_stdout(buf):
            sp.loader.exec_module(m)
    except Exception as e:     # noqa: BLE001 —— 工具自己 raise Bad 也是這裡
        return None, '%s: %s' % (type(e).__name__, str(e)[:200])
    return m, ''


def j151(spec, mod, drop=None):
    """驗收(照抄原文):(a)(b)(c) 三件逐件跑得出數字,且 (c) 的【逐字】欄真的出現在它指的那一節裡;並配活性樣本 真節次 True · 假節次 False(2 之 2);
    尺②【那一節本文逐字拄了這一句】不得再出現 7 之 7 全過。
    (a)(b)(c) = 5-9-13-3-a ② 逐字:(a) 節次 grep 得到 (b) 登記表有那一列 (c) 那一列的【逐字】欄非空,且它真的出現在那一節裡;
    登記表 = 5-9-13-8(本節逐字【那一列要先寫進 5-9-13-8 那張登記表】);一列算 (a) = 節次欄不是「—」且是 10_SPEC 標題枚舉得到的節次;
    (b) = 表上的列數;(c) = 逐字欄非空且不是【沒有一節在要它】的列裡,正規化後(5-9-13-11 一那一把)在那一節本文找得到的列數。
    ① (a)(b)(c) 三件各跑出一個整數(drop = 量表複本拿掉那一件 ⇒ 那一件沒有數)⇒ 過;
    ② 宣稱拄了句子的列(節次不是「—」)全部 (c) 成立 ⇒ 過;
    ③ 活性樣本:_c973_reg2.py 文字複本(sec_exists)真節次 5-10-1 = True、假節次 99-99 = False,且工具沒有 raise ⇒ 過;
    ④ 同一支工具的尺② 可登記數 ≠ 母體數(不是 7 之 7)⇒ 過。"""
    s = R.rd(spec)
    rows = spec_rows(s, '5-9-13-8', 6)
    hs = REG.heads(s)
    num = {}
    cl, bad = [], []
    if drop != 'a':
        num['a'] = sum(1 for r in rows if REG.norm(r[3]) not in ('—', '') and REG.norm(r[3]) in hs)
    if drop != 'b':
        num['b'] = len(rows)
    if drop != 'c':
        n = 0
        for r in rows:
            q = r[4]
            m = re.search(r'逐字[:：]\s*【(.*)】', q)
            quote = m.group(1) if m else ''
            if not quote or '沒有一節在要它' in q:
                continue
            body = REG.section_body(s, REG.norm(r[3]))
            ok = body is not None and REG.norm(quote) in REG.norm(body)
            cl.append((r[0], r[3], ok))
            n += ok
            if not ok:
                bad.append(r[0])
        num['c'] = n
    out = [('① (a)(b)(c) 三件逐件跑得出數字', (pf(all(isinstance(num.get(k), int) for k in 'abc')),
                                             '5-9-13-8 表 %d 列;(a) %s (b) %s (c) %s' % (len(rows), num.get('a', '★沒有量'), num.get('b', '★沒有量'), num.get('c', '★沒有量'))))]
    claim = [r for r in rows if REG.norm(r[3]) not in ('—', '')]
    out.append(('② (c) 的【逐字】欄真的出現在它指的那一節裡', (pf(drop != 'c' and len(cl) == len(claim) and not bad),
                                                      '宣稱拄了句子的列 %d;逐列(列, 節次, 找得到)%s;找不到的列 %s' % (len(claim), cl, bad or '0'))))
    m, err = mod
    if m is None:
        out.append(('③ 活性樣本 2 之 2(真節次 True · 假節次 False)', (F, '_c973_reg2.py 複本載入就停:%s' % err)))
        out.append(('④ 尺② 不得 7 之 7 全過', (X, '工具沒跑完,量不到尺②(%s)' % err)))
        return out
    t, f = m.sec_exists('5-10-1'), m.sec_exists('99-99')
    out.append(('③ 活性樣本 2 之 2(真節次 True · 假節次 False)', (pf(t is True and f is False), '真節次 5-10-1 = %s · 假節次 99-99 = %s(工具枚舉節次 %d 個)' % (t, f, len(m.HEADS)))))
    y2 = getattr(m, 'y2', None)
    out.append(('④ 尺② 不得 7 之 7 全過', (pf(y2 is not None and len(y2) != len(m.rows)), '尺② 可登記 %d 之 %d %s' % (len(y2 or []), len(m.rows), y2))))
    return out


def seg01():
    mb = reg2('base')
    base = frun(j151, SPEC, mb)
    out = []
    for k, nm in (('a', '(a) 節次 grep 得到'), ('b', '(b) 登記表有那一列'), ('c', '(c) 逐字欄出現在那一節')):
        out.append(dao_need('① 在量表複本拿掉 %s 那一件 ⇒ 那一件跑不出數字 ⇒ 必判不合' % nm, '量表 j151 drop=%s' % k, base, frun(j151, SPEC, mb, drop=k), [0],
                            '拿掉 (%s)' % k, (True, '量表 drop=%s' % k)))
    out.append(need_base('② 把 (c) 的【逐字】欄改成它指的那一節裡沒有的句子 ⇒ 必紅', '要先 ② 過', base, [1]) or R.cant('②', '', ''))
    m3 = reg2('true', [('def sec_exists(c):\n    return c in HEADS', 'def sec_exists(c):\n    return True')])
    out.append(dao_need('③ 在判定函式複本把判斷改成永遠回 True ⇒ 假節次回 True ⇒ 不是 2 之 2 ⇒ 必紅', '_c973_reg2.py 複本 sec_exists → return True',
                        base, frun(j151, SPEC, m3), [2], 'sec_exists 永遠 True', (m3[0] is None and 'Bad' in m3[1], '複本載入結果:%s' % (m3[1] or '沒停'))))
    m4 = reg2('quoted', [('    quoted = a in MUTI', '    quoted = True')])
    out.append(dao_need('④ 尺② 跑出 7 之 7 全過 ⇒ 必判門又開著、不合', '_c973_reg2.py 複本 尺② quoted → True', base, frun(j151, SPEC, m4), [3], '尺② 一律 True',
                        (m4[0] is not None and len(m4[0].y2) == len(m4[0].rows), '複本尺② 可登記 %s' % (len(m4[0].y2) if m4[0] else m4[1]))))
    return out, '自寫量表 j151;判定工具 = DC\\3_過程\\工具\\_c973_reg2.py 文字複本(SRC = 9_歸檔 那一份 C953 落檔;OUT 寫沙盒)'


# ───────────── 152 · SPEC §5-9-13-8(借 B3.seg13;不開瀏覽器)─────────────
def seg02():
    with R.swap(B3, SPEC=SPEC):
        base = R.run(B3.seg13)
    out = []
    for name in ('① 任一列【那一節哪一句要它】欄留空 ⇒ 必判不合', '② 填一個指名那一節本文正規化後逐字找不到的句子(硬掰一節)⇒ 必判不合',
                 '③ 填別節規格要的句子頂替 ⇒ 必判不合'):
        out.append(need_base(name, '要先第 1 子項過', base, [0]) or R.cant(name, '', ''))

    def allreg(ln):
        if re.match(r'^\| \d+ \|', ln):
            cells = ln.split('|')
            cells[-2] = ' ★★**可登記** '
            return '|'.join(cells)
        return ln
    p, n = spec_copy_lines('b16s02_allreg', r'5-9-13-8 ', allreg)
    with R.swap(B3, SPEC=p):
        br = R.run(B3.seg13)
    cai = [r[5] for r in spec_rows(R.rd(p), '5-9-13-8', 6)]
    out.append(dao_need('④ 把【裁】那一欄七列全改成【可登記】⇒ 必判不合', '10_SPEC 複本 5-9-13-8 表 %d 列的裁欄全改成「★★**可登記**」' % n, base, br, [1],
                        '%d 列' % n, (len(cai) == 7 and all('可登記' in c and '不得' not in c and '仍是命中' not in c for c in cai), '複本裁欄 %s' % cai)))
    cleanup(p)
    out.append(need_base('對照組:原表每列逐字找得到或逐字寫【沒有一節在要它】⇒ 過', '原樣', base, [0]) or R.cant('對照組', '', ''))
    return out, '量表 = acc_032_recheck_b03.seg13 原樣(SPEC 換成複本)'


# ───────────── 153 · SPEC §5-9-13-9(自寫量表;不開瀏覽器)─────────────
def old974():
    if 'old974' not in CACHE:
        r = subprocess.run(['git', 'show', '%s:%s' % (FIRST974, SPEC_REL)], cwd=DCROOT, capture_output=True)
        CACHE['old974'] = r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None
    return CACHE['old974']


def j153(spec, parts='abc'):
    """驗收(照抄原文):四列逐列【走哪一條】與【新立的節次】對得上 —— 那個節次在 10_SPEC 裡找得到;且【乙】那一條命中 0 列;
    且 5-9-13-8 那 4 列一個字都沒刪 ⇒ 對版本線逐行比,【原文不見的行】= 0。(紅向欄:三樣只量兩樣 ⇒ 必判不算數。)
    a = 四列逐列:新立的節次(第 4 欄第一個反引號裡的節次)是 10_SPEC 標題枚舉得到的節次,而且那一節標題行帶著 `C-974`
        (本表標題逐字【C-974 逐句選路】:新立那一節是同一裁立的,才叫對得上);走哪一條去掉 ★ * 後是甲或丙;
    b = 走哪一條欄是【乙】的列數 = 0;
    c = 5-9-13-8 那 4 列(# 1、2、4、6,即 5-9-13-9 表上的四列)= 版本線上 5-9-13-9 第一次出現那一顆(FIRST974)的那 4 行,
        逐行在現行 10_SPEC 5-9-13-8 本文裡逐字找得到 ⇒ 原文不見的行 = 0;
    ④ 三樣都量了(parts 少一樣 ⇒ 不合)。"""
    s = R.rd(spec)
    rows = spec_rows(s, '5-9-13-9', 5)
    hs = REG.heads(s)
    out = []
    if 'a' in parts:
        rec = []
        for r in rows:
            path = REG.norm(r[2])
            m = re.search(r'`([^`]+)`', r[3])
            code = m.group(1) if m else ''
            hl = ''
            if code in hs:
                st = hs[code][1]
                hl = s[st: s.find('\n', st)]
            rec.append((r[0], path, code, code in hs, 'C-974' in hl))
        ok = len(rows) == 4 and all(x[3] and x[4] and x[1] in ('甲', '丙') for x in rec)
        out.append(('① 四列逐列:走哪一條與新立的節次對得上,節次在 10_SPEC 找得到', (pf(ok), '表 %d 列;逐列(#, 走哪一條, 節次, 找得到, 標題帶 C-974)%s' % (len(rows), rec))))
    else:
        out.append(('① 四列逐列:走哪一條與新立的節次對得上,節次在 10_SPEC 找得到', (X, '★沒有量')))
    if 'b' in parts:
        yi = [r[0] for r in rows if '乙' in REG.norm(r[2])]
        out.append(('② 乙(裁不該在,產品拿掉)命中 0 列', (pf(not yi), '乙 %d 列 %s' % (len(yi), yi))))
    else:
        out.append(('② 乙(裁不該在,產品拿掉)命中 0 列', (X, '★沒有量')))
    if 'c' in parts:
        old = old974()
        if old is None:
            out.append(('③ 5-9-13-8 那 4 列一個字都沒刪(對版本線逐行比,原文不見的行 = 0)', (X, '版本線 %s 取不到' % FIRST974)))
        else:
            ids = [r[0] for r in rows]
            olds = [ln for ln in (REG.section_body(old, '5-9-13-8') or '').split('\n') if re.match(r'^\| (%s) \|' % '|'.join(ids or ['x']), ln)]
            nowb = REG.section_body(s, '5-9-13-8') or ''
            gone = B4.lines_gone('\n'.join(olds), nowb)
            out.append(('③ 5-9-13-8 那 4 列一個字都沒刪(對版本線逐行比,原文不見的行 = 0)',
                        (pf(len(olds) == 4 and not gone), '版本線 %s 上那 4 列(# %s)撈到 %d 行;現行原文不見的行 %d %s' % (FIRST974, ids, len(olds), len(gone), [g[:40] for g in gone]))))
    else:
        out.append(('③ 5-9-13-8 那 4 列一個字都沒刪(對版本線逐行比,原文不見的行 = 0)', (X, '★沒有量')))
    out.append(('④ 三樣都量了(只量兩樣 ⇒ 不算數)', (pf(sorted(parts) == ['a', 'b', 'c']), '量了 %s' % sorted(parts))))
    return out


def seg03():
    base = frun(j153, SPEC)
    out = []
    for tag, old, new, made in (('nf', '`5-10-4`', '`5-10-99`', '第 4 句 新立的節次 5-10-4 → 5-10-99(10_SPEC 找不到)'),
                                ('mis', '`5-10-4`', '`5-10-1`', '第 4 句 新立的節次 5-10-4 → 5-10-1(找得到,但不是 C-974 立的那一節 ⇒ 與走哪一條對不上)')):
        p = R.spec_copy_sec('b16s03_%s' % tag, r'5-9-13-9 ', '| ★★**甲** | %s |' % old, '| ★★**甲** | %s |' % new)
        out.append(dao_need('① 在表複本把任一列【新立的節次】改成 10_SPEC 找不到的節次、或與【走哪一條】對不上 ⇒ 必紅(%s)' % ('找不到' if tag == 'nf' else '對不上'),
                            '10_SPEC 複本 5-9-13-9 ' + made, base, frun(j153, p), [0], made, (R.rd(p) != R.rd(SPEC), '複本與原檔不同 %s' % (R.rd(p) != R.rd(SPEC)))))
        cleanup(p)
    p = R.spec_copy_sec('b16s03_yi', r'5-9-13-9 ', '| ★★**甲** | `5-10-4` |', '| ★★**乙** | `5-10-4` |')
    out.append(dao_need('② 讓【乙(裁不該在,產品拿掉)】那一條命中 1 列 ⇒ 必紅', '10_SPEC 複本 5-9-13-9 第 4 句 走哪一條 甲 → 乙', base, frun(j153, p), [1], '第 4 句 → 乙',
                        ('| ★★**乙** |' in R.rd(p), '複本含乙那一列 %s' % ('| ★★**乙** |' in R.rd(p)))))
    cleanup(p)
    old = '| 1 | `讀取狀態失敗：需要管理員或主管權限` | `/backup-admin` |'
    p = R.spec_copy_sec('b16s03_del', r'5-9-13-8 ', old, old.replace('讀取狀態失敗', '讀取狀態失'))
    out.append(dao_need('③ 在規格複本把 5-9-13-8 那 4 列刪掉一個字 ⇒ 對版本線逐行比【原文不見的行】≠ 0 ⇒ 必紅', '10_SPEC 複本 5-9-13-8 第 1 列「讀取狀態失敗」刪掉「敗」',
                        base, frun(j153, p), [2], '刪一字', (old not in R.rd(p), '複本那一列原文還在 %s' % (old in R.rd(p)))))
    cleanup(p)
    for drop in 'abc':
        out.append(dao_need('④ 三樣只量兩樣(拿掉 %s)⇒ 必判不算數' % drop, '量表 j153 parts 拿掉 %s' % drop, base, frun(j153, SPEC, parts=''.join(x for x in 'abc' if x != drop)), [3],
                            '只量 %s' % ''.join(x for x in 'abc' if x != drop), (True, '')))
    return out, '自寫量表 j153;版本線 = DC git %s(5-9-13-9 第一次出現)' % FIRST974


# ───────────── 154 · SPEC §5-10(自寫量表;不開瀏覽器)─────────────
def j154(c809, spec, mode='read'):
    """驗收(照抄原文):C-809 那一次的掃描輸出 DC\\3_過程\\_c809_規格掃描_20260822.md 組 B 在現場找得到,且它記的兩個數(194 行 / 121 節)
    從那一份檔裡機械撈得到並相同;撈不到 ⇒ 本節退回。
    ① 檔在、檔裡有「## 組 B」那一段;
    ② 兩個數機械撈:行數 = 組 B 段標題「命中 N 行」且 = 段內逐行清單(以「- `」開頭)行數;節數 = 段內表格資料列數;
       與 10_SPEC 5-10 本文那一句「B 組命中 X 行 / Y 節」逐字撈出的 X、Y 相同;
    ③ 撈數的來源是那一份檔(mode = read);改成抄本節文字(mode = copy)⇒ 不合(紅向欄 ③:那樣 ② 的破壞翻不了紅 ⇒ 必判不算數)。"""
    s = R.rd(spec)
    m = re.search(r'B 組命中\s*(\d+)\s*行\s*/\s*(\d+)\s*節', REG.section_body(s, '5-10') or '')
    want = (int(m.group(1)), int(m.group(2))) if m else None
    have = os.path.exists(c809)
    t = R.rd(c809) if have else ''
    i = t.find('\n## 組 B')
    j = t.find('\n## ', i + 1) if i >= 0 else -1
    sec = t[i: j if j > 0 else len(t)] if i >= 0 else ''
    out = [('① 組 B 在現場找得到', (pf(have and bool(sec)), '檔在 %s;組 B 段 %d 字' % (have, len(sec))))]
    if mode == 'copy':
        got = want
        src = '抄 10_SPEC 5-10 本文'
    else:
        hm = re.search(r'命中\s*(\d+)\s*行', sec.split('\n')[1] if sec.count('\n') >= 1 else '')
        n_hdr = int(hm.group(1)) if hm else None
        n_bul = sum(1 for ln in sec.split('\n') if ln.startswith('- `'))
        n_tab = len(B3.rows_of(sec, 4)) if sec else 0
        got = (n_hdr if n_hdr == n_bul else None, n_tab)
        src = '那一份檔(標題 %s 行、逐行清單 %d 行、表格 %d 列)' % (n_hdr, n_bul, n_tab)
    out.append(('② 194 行 / 121 節 從那一份檔機械撈得到並與本節相同', (pf(bool(sec) and want is not None and got == want), '本節 %s;撈到 %s(來源 %s)' % (want, got, src))))
    out.append(('③ 撈數來源是那一份檔(不是抄本節)', (pf(mode == 'read'), '來源 %s' % src)))
    return out


def seg04():
    base = frun(j154, C809, SPEC)
    out = []
    t = R.rd(C809)
    i = t.find('\n## 組 B')
    j = t.find('\n## ', i + 1)
    p = box('c809_noB.md')
    R.wr(p, t[:i] + t[j:])
    out.append(dao_need('① 在 _c809_規格掃描_20260822.md 的沙盒複本拿掉【組 B】那一段 ⇒ 現場找不到 ⇒ 必判本節退回', '掃描輸出複本拿掉「## 組 B」到下一個「## 」', base, frun(j154, p, SPEC), [0],
                        '拿掉組 B %d 字' % (j - i), ('\n## 組 B' not in R.rd(p), '複本含組 B %s' % ('\n## 組 B' in R.rd(p)))))
    cleanup(p)
    old = '## 組 B_母體空時畫面顯示什麼 — 命中 194 行'
    p = box('c809_195.md')
    R.wr(p, t.replace(old, old.replace('194', '195')))
    out.append(dao_need('② 在複本把 194 行改掉 ⇒ 機械撈出來與本節不同 ⇒ 必紅', '掃描輸出複本 組 B 標題 194 → 195', base, frun(j154, p, SPEC), [1], '194 → 195',
                        (old not in R.rd(p), '複本原句還在 %s' % (old in R.rd(p)))))
    br3 = frun(j154, p, SPEC, mode='copy')
    d3 = dao_need('③ 撈數改成抄本節文字、不讀那一份檔 ⇒ ② 那一種破壞不會翻紅 ⇒ 必判不算數', '量表 j154 mode=copy,跑在 ② 那份複本上', base, br3, [2], '抄本節',
                  (True, ''))
    d3['同一趟 ② 子項'] = br3[0][1][1:] if br3[0] else br3[1]
    out.append(d3)
    cleanup(p)
    return out, '自寫量表 j154;掃描輸出 = DC\\3_過程\\_c809_規格掃描_20260822.md(破壞在沙盒複本)'


# ───────────── 155 · SPEC §5-10-1(借 B3.seg15;瀏覽器 —— 探針 redrun_b16_probe empty)─────────────
def probe_run(grp, var, mod, fn):
    vb = os.path.join(PBOX, '%s_%s' % (grp, var))
    mk = jload(os.path.join(vb, '_done.json'))
    meta = jload(os.path.join(vb, 'variant.json')) or {}
    if not mk or mk.get('rc') != 0:
        return (None, '探針這個變體沒有跑成(%s)' % (mk or '沒有 _done.json')), meta
    with R.swap(mod, BOX=vb):
        return R.run(fn), meta


def seg05():
    base, _ = probe_run('empty', 'base', B3, B3.seg15)
    b0 = jload(os.path.join(PBOX, 'empty_base', 'b03_empty.json')) or {}

    def state(var):
        """判法第 3 步:破壞後畫面上真的出現紅向欄要的那個狀態了沒(讀探針落檔)。"""
        d = jload(os.path.join(PBOX, 'empty_%s' % var, 'b03_empty.json')) or {}
        if var in ('cell', 'cell2'):
            g0, g1 = b0.get('格層與分區層', {}).get('畫面', {}), d.get('格層與分區層', {}).get('畫面', {})
            return (g1.get('bad', 0) > 0 or g1.get('dash', 0) < g0.get('dash', 0),
                    '「—」%s → %s 格、undefined/NaN/null %s → %s 格' % (g0.get('dash'), g1.get('dash'), g0.get('bad'), g1.get('bad')))
        if var == 'block0':
            t = (d.get('區塊層') or {}).get('stats-bar 文字') or ''
            return ('尚無資料' not in t and '0' in t, '統計列文字 %r' % t)
        t = (d.get('頁層') or {}).get('說明句')
        return (not any('目前沒有資料' in x for x in (t or [])), '說明句 %s' % t)
    out = []
    for var, name, idx in (('cell', '① 格層:讓空格顯 undefined(不顯「—」)⇒ 必紅(第一趟:改 dec1)', [0]),
                           ('cell2', '① 格層:讓空格顯 undefined(不顯「—」)⇒ 必紅(第二趟:改分區理論 / 實際人數格那兩處)', [0]),
                           ('block0', '③ 區塊層:讓那一格顯 0(不顯【尚無資料】)⇒ 必紅(判準要分得開顯 0 與顯尚無資料)', [2]),
                           ('page', '④ 頁層:拿掉那一句說明 ⇒ 必紅', [3])):
        br, meta = probe_run('empty', var, B3, B3.seg15)
        ok_made = bool(meta.get('造上去了'))
        need = state(var) if ok_made else (False, meta.get('造上去', '沒有 variant.json'))
        out.append(dao_need(name, meta.get('造上去', ''), base, br, idx, meta.get('造上去', ''), need))
        if var == 'cell':
            out.insert(1, need_base('② 分區層:讓 0 列的分區不收合成 ▶ 一行、或小計不是「(無資料)」⇒ 必紅', '要先第 2 子項過', base, [1])
                       or R.cant('②', '', '基線 ② 過了,本批沒有寫這一道'))
    out.append({'道': '(四層都要真畫面實得,只量 API ⇒ 不算數)', '造法': '—', '造上去': '—', '指定子項': [], '判': R.OK,
                '理由': '四層都是探針真畫面量的(沙盒站 + playwright;截圖在 沙盒\\redrun\\b16\\probe\\empty_*\\)', '各子項 基線→破壞後': None, '破壞後 指定子項實得': []}
               if base[0] else R.cant('四層真畫面', '', '基線沒量成'))
    return out, '量表 = acc_032_recheck_b03.seg15 原樣;探針 = acc_032_recheck_b03_probe.empty 原樣(樹換成變體複本,redrun_b16_probe)'


# ───────────── 156 · SPEC §第七部(借 B4.seg03;瀏覽器 —— 探針 redrun_b16_probe states)─────────────
ST_VAR = [('載入中', 'load', '載入中改成空白(骨架列拿掉)⇒ 必紅'), ('無 Model', 'nomodel', '無 Model 時 editor 也看得到新增鈕 ⇒ 必紅'),
          ('無分派(editor)', None, '無分派字面拿掉 ⇒ 必紅'), ('分區 0 列', 'newrow', '分區 0 列空白新增列不見 ⇒ 必紅'),
          ('必填未填', None, '必填未填只說「有欄位未填」不指名哪一格 ⇒ 必紅'), ('存檔中', 'saving', '存檔中鈕沒 disabled ⇒ 必紅'),
          ('存檔成功', None, '成功提示條不消失或 3 秒內就沒 ⇒ 必紅'), ('存檔失敗', 'stack', '失敗提示條顯示堆疊 ⇒ 必紅'),
          ('權限不足', 'perm', '權限不足入口顯示後禁用(不是不顯示)⇒ 必紅'), ('鎖定版', None, '鎖定版拿掉頁頂紅底那一句或輸入格不灰 ⇒ 必紅'),
          ('已駁回', 'reject', '已駁回輸入格仍唯讀 ⇒ 必紅'), ('離線', 'offline', '離線沒有橫幅或沒有重新連線鈕 ⇒ 必紅')]


def seg06():
    base, _ = probe_run('states', 'base', B4, B4.seg03)
    out = []
    for i, (st, var, txt) in enumerate(ST_VAR, 1):
        name = '%s:%s' % (st, txt)
        if var is None:
            out.append(need_base(name, '要先「%s」子項過' % st, base, [i]) or R.cant(name, '', '基線「%s」過了,本批沒有寫這一道的破壞(探針沒有這個變體)' % st))
            continue
        vs = [var, 'perm2'] if var == 'perm' else [var]
        for v in vs:
            br, meta = probe_run('states', v, B4, B4.seg03)
            need = (bool(meta.get('造上去了')), meta.get('造上去', '沒有 variant.json'))
            if v in ('perm', 'perm2') and need[0]:
                # 判法第 3 步:viewer 畫面上真的出現【看得見但 disabled】的入口了沒(讀探針落檔那一格的實得)
                g = ((jload(os.path.join(PBOX, 'states_%s' % v, 'b04_states.json')) or {}).get('權限不足') or {}).get('got', '')
                need = ('看得見但 disabled 的鈕 無' not in g or "': True" in g, 'viewer 那一格實得:%s' % g)
            out.append(dao_need(name + ('(第二趟:改送審鈕那一處)' if v == 'perm2' else ''), meta.get('造上去', ''), base, br, [i], meta.get('造上去', ''), need))
    return out, '量表 = acc_032_recheck_b04.seg03 原樣;探針 = acc_032_recheck_b04_probe.states 原樣(樹換成變體複本,redrun_b16_probe);母體照驗收欄以表列 12 種(待中樞裁第 47 筆)'


# ───────────── 157 · SPEC §8-1(瀏覽器;九步真畫面)─────────────
def j157(d):
    """驗收(照抄原文 8-1【驗收】):九步逐步走得出來(真畫面,不是 API 通);跳步後果兩條各配一次;199 那一句現數(129 現況)。
    量表讀探針 redrun_b16_nine 的 nine.json:
    ① 九步每一步 ok(畫面上找得到、按得下去、庫裡真的變了;API 補的那一步算不合);
    ② 跳步 ③:沒掛 ART 的 Model 分派成了、editor 開 /ie-edit 有資料的列 = 0(空表);分派沒成 ⇒ 情境造不出來 ⇒ 跑不了;
    ③ 跳步 ⑨:編制表取數 API 裡一個有 IE、沒鎖定版的 Model,三段數字全取不到(None);送審 → 通過(= 鎖定)之後同一個 Model 有數;
       找不到這樣一個 Model ⇒ 跑不了;
    ④ 199 個 header 只有 1 個有鎖定版(129 現況)⇒ 現數要讀 129 ⇒ 跑不了。"""
    if d is None or d.get('錯'):
        raise RuntimeError('nine.json 沒有或探針中途錯:%s' % ((d or {}).get('錯')))
    st = d['steps']
    out = [('① 九步逐步走得出來(真畫面)', (pf(len(st) == 9 and all(s['ok'] for s in st)),
            ' / '.join('%s %s:%s(%s)' % (s['步'], s['名'], '合' if s['ok'] else '★不合', s['走法']) for s in st)))]
    a = d['跳步'].get('③ 沒做就分派') or {}
    if not a.get('分派成了'):
        out.append(('② 跳步 ③:沒掛 ART 就分派 ⇒ editor 進去是空表', (X, '情境造不出來:沒掛 ART 的 Model %s 分派 HTTP %s %s(產品的分派前置條件擋下)' % (a.get('model'), a.get('分派 HTTP'), str(a.get('分派回'))[:160]))))
    else:
        out.append(('② 跳步 ③:沒掛 ART 就分派 ⇒ editor 進去是空表', (pf(a.get('editor 開 /ie-edit 有資料的列') == 0), '分派成了;editor 開 /ie-edit 有資料的列 %s' % a.get('editor 開 /ie-edit 有資料的列'))))
    n = d['跳步'].get('⑨ 沒做') or {}
    if not n.get('鎖定前'):
        out.append(('③ 跳步 ⑨:沒鎖定 ⇒ 編制表取不到數', (X, '編制表取數 API 裡找不到【有 IE、沒鎖定版】的 Model:%s' % str(n)[:300])))
    else:
        b0, b1 = n['鎖定前'], n.get('鎖定後') or {}
        none0 = all(b0.get(k) is None for k in ('cutting', 'stitching', 'assembly'))
        num1 = b1.get('has_locked') and any(b1.get(k) is not None for k in ('cutting', 'stitching', 'assembly'))
        out.append(('③ 跳步 ⑨:沒鎖定 ⇒ 編制表取不到數', (pf(none0 and num1), '鎖定前 %s;鎖定後 %s' % (b0, b1))))
    out.append(('④ 199 個 header 只有 1 個有鎖定版(現數)', (X, '129 現況 ⇒ 要讀 129 的庫(判法第 5 步)')))
    return out


def seg07():
    d = jload(os.path.join(PBOX, 'nine_base', 'nine.json'))
    out = []
    base = frun(j157, d)
    out.append(need_base('① ③ 沒做就分派,editor 進去不是空表 ⇒ 必紅', '要先 ② 過', base, [1]) or R.cant('①-③', '', '基線過了,本批沒有寫這一道的破壞'))
    out.append(need_base('① ⑨ 沒做,編制表卻取得到數 ⇒ 必紅', '要先 ③ 過', base, [2]) or R.cant('①-⑨', '', '基線過了,本批沒有寫這一道的破壞'))
    dv = jload(os.path.join(PBOX, 'nine_noasg', 'nine.json'))
    br = frun(j157, dv)
    out.append(dao_need('② 九步任一步在真畫面走不出來(只打 API 通)⇒ 必判不算數', (dv or {}).get('造上去', ''), base, br, [0], (dv or {}).get('造上去', ''),
                        (bool(dv) and any(s['走法'] == 'API 補' for s in dv.get('steps', [])), '變體各步走法 %s' % [(s['步'], s['走法']) for s in (dv or {}).get('steps', [])])))
    out.append(R.cant('③ 【199 個 header 只有 1 個有鎖定版】改成抄本節數字、不現數 ⇒ 沙盒多鎖定一個 header 後數字不變 ⇒ 必判不算數', '',
                      '那一句是 129 現況(本節逐字【129 現況就卡在第⑨步】)⇒ 現數要讀 129 的庫;判法第 5 步:要碰 129 ⇒ 跑不了'))
    return out, '自寫量表 j157 + 真畫面探針 redrun_b16_nine(沙盒站 + 庫複本 + 沙盒帳號;截圖在 沙盒\\redrun\\b16\\probe\\nine_*\\shots)'


# ───────────── 158 · SPEC §8-2(自寫量表;HTTP 層 redrun_b16_v82)─────────────
V82 = [('V82_NODEL', 0, '① 草稿態改 / 刪 / 另存任一件不過 ⇒ 必紅', '沙盒樹複本 delete_model_ie_stage 判準改成永遠擋(草稿刪不掉)'),
       ('V82_PENDOK', 1, '② 送審中四角色逐角色試,任一角色改得動 ⇒ 必紅', '沙盒樹複本 _model_pending_error 待審凍結拿掉'),
       ('V82_LOCKOK', 2, '③ 通過態改或刪得動、或 manager 解不開 ⇒ 必紅', '沙盒樹複本 _model_frozen_error 拿掉鎖定那一半'),
       ('V82_SERIAL', 3, '④ 另存存進去的名字是系統流水號(不是 editor 打的字)⇒ 必紅', '沙盒樹複本 create_model_ie_stage 不讀 stage_name'),
       ('V82_NOPV', 4, '⑤ 三張表任一張不是 2N/2M/2K(逐表各數)⇒ 必紅', '沙盒樹複本 create_model_ie_stage 不複製第三張 model_ie_post_value'),
       ('V82_SHARED', 5, '⑥ 新版改一格後,舊版三張表任一格跟著變 ⇒ 必紅', '沙盒樹複本 ie_row PUT 寫進哪一版改成這個 Model 最早那一版(= 舊版)')]
S_NAMES = ['S1 草稿:改 / 刪 / 另存三件全過', 'S2 送審中:四角色逐角色試,皆不可改', 'S3 通過:改 ❌ / 刪 ❌,而 manager 解得開',
           'S4 另存名字 = editor 打的字', 'S5 三張表逐表 2N/2M/2K,K > 0', 'S6 新版改一格後,舊版三張表逐格相同']


def v82_json(patch):
    p = os.path.join(VBOX, '%s.json' % (patch or 'main'))
    d = jload(p)
    if d and d.get('head') == subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip():
        return d
    cmd = [PY, os.path.join(HERE, 'redrun_b16_v82.py'), '--out', p] + (['--patch', patch] if patch else [])
    r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', timeout=1200)
    if r.returncode != 0:
        raise RuntimeError('redrun_b16_v82 %s rc=%s:%s' % (patch, r.returncode, (r.stdout + r.stderr)[-600:]))
    return jload(p)


def j158(d, roles=None):
    """驗收(照抄原文 8-2【驗收】):三態各一次 · 另存自己命名 · 三張表翻倍逐表各數 · 新版改一格舊版逐格相同(量表 redrun_b16_v82 的 S1~S6)。
    roles = 只採計這幾個角色(紅向欄 ②:只試一兩個角色 ⇒ 必判不算數;S2 要四個角色都試到)。"""
    S = d['S']
    out = []
    for i, k in enumerate(('S1', 'S2', 'S3', 'S4', 'S5', 'S6')):
        ok, got = S[k]['ok'], S[k]['got']
        if k == 'S2' and roles is not None:
            st = next(s for s in d['steps'] if '/review/submit' in s['call'])
            tried = {r: v for r, v in eval_tried(d).items() if r in roles}
            ok = len(tried) == 4 and all(v for v in tried.values())
            got = '只採計 %s:試了 %d 個角色(要 4 個)%s;送審 HTTP %s' % (roles, len(tried), tried, st['http'])
        out.append((S_NAMES[i], (pf(ok), got)))
    return out


def eval_tried(d):
    """從 steps 撈 S2 那四趟(送審之後、通過之前,四個角色各一次 PUT ie_row 那一格):角色 → 擋下了沒。"""
    seen, after = {}, False
    for s in d['steps']:
        if '/review/submit' in s['call']:
            after = True
            continue
        if after and '/approve' in s['call']:
            break
        if after and s['call'].startswith('PUT') and 'ie_row' in s['call'] and s['who'] not in seen:
            seen[s['who']] = not (200 <= s['http'] < 300)
    return seen


def seg08():
    d0 = v82_json(None)
    base = frun(j158, d0)
    out = []
    for patch, idx, name, how in V82:
        d = v82_json(patch)
        out.append(dao_need(name, how, base, frun(j158, d), [idx], '%s(%s)' % (patch, d.get('tree')), (d.get('patch') == patch, '樹 %s' % d.get('tree'))))
        if patch == 'V82_PENDOK':
            out.append(dao_need('② 只試一兩個角色(只採計 editor、manager)⇒ 必判不算數', '量表 j158 S2 只採計 editor / manager(同一趟基線落檔)', base,
                                frun(j158, d0, roles=('editor', 'manager')), [1], '只採計 2 個角色', (True, '')))
        if patch == 'V82_SHARED':
            out[-1]['對照:只比列數'] = '同一個破壞下三張表列數 前後不變(只改一格不增減列)⇒ 只比列數的判準這一道不會翻;本量表 S6 逐格比(celldiff)'
    return out, '自寫量表 j158 + HTTP 探針 redrun_b16_v82(Model 3:原本 1 版,三張表 131 / 38 / 6;沙盒樹 + 庫複本 + 沙盒帳號)'


# ───────────── 159 · SPEC §8-2-b(借 B4.seg05;不開瀏覽器)─────────────
def tree_patch(tag, rel, old, new=None, append=None):
    t = R.tree('b16_%s' % tag)
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    if append is not None:
        out = src + append
    else:
        n = src.count(old)
        if n != 1:
            R.rmtree(t)
            raise AssertionError('破壞造不上去:%s 裡「%s」命中 %d 處' % (rel, old[:60], n))
        out = src.replace(old, new)
    io.open(p, 'w', encoding='utf-8', newline='').write(out)
    return t, out != src


def seg09():
    base_t = R.tree('b16_w0')
    with R.swap(B4, ROOT=base_t):
        base = R.run(B4.seg05)
    R.rmtree(base_t)
    out = [need_base('① 加一句 UPDATE model_ie_stage SET ⇒ ≠ 0 ⇒ 必紅', '要先 W1 過', base, [0]) or R.cant('①', '', '')]
    cases = (('ins', [1], '② 加或刪一句 INSERT INTO model_ie_stage ⇒ ≠ 2 ⇒ 必紅', dict(append='\n\ndef _b16_ins(conn):\n    conn.execute("INSERT INTO model_ie_stage (model_id, stage_name, is_approved, created_by) VALUES (?,?,0,?)", (1, "x", ""))\n'),
              '沙盒樹複本 database.py 尾端加一支 _b16_ins(一句 INSERT INTO model_ie_stage)'),
             ('w3', [2], '③ 其中一句的 is_approved 改成不寫死 0 ⇒ 必紅', dict(old="                 \"VALUES (?, '初版', 0, ?)\", (model_id, user or 'system:G2-3'))",
                                                                         new="                 \"VALUES (?, '初版', ?, ?)\", (model_id, 0, user or 'system:G2-3'))"),
              '沙盒樹複本 database.py 初版那一句 VALUES 的 is_approved 0 → ?'),
             ('w4', [3], '④ 加一處寫 model_ie_stage.approved_at ⇒ ≠ 0 ⇒ 必紅', dict(append='\n\ndef _b16_at(conn):\n    conn.execute("UPDATE model_ie_stage SET approved_at=datetime(\'now\') WHERE id=?", (1,))\n'),
              '沙盒樹複本 database.py 尾端加一支 _b16_at(寫 model_ie_stage.approved_at)'))
    for tag, idx, name, kw, how in cases:
        t, made = tree_patch(tag, 'flask_backend/database.py', kw.get('old'), kw.get('new'), kw.get('append'))
        with R.swap(B4, ROOT=t):
            br = R.run(B4.seg05)
        out.append(dao_need(name, how, base, br, idx, how, (made, '複本與原檔不同 %s' % made)))
        R.rmtree(t)
    out.append(need_base('四個數改成抄本節、不現場重量 ⇒ 上述任一破壞不會翻紅 ⇒ 必判不算數', '要先 W1~W4 全過', base, [0, 1, 2, 3])
               or R.cant('抄本節', '', ''))
    return out, '量表 = acc_032_recheck_b04.seg05 原樣(w_counts 讀的 ROOT 換成 HEAD 樹複本;遮掉 # 註解)'


# ───────────── 160 · SPEC §8-3(HTTP 探針 redrun_b16_http)─────────────
def http_json(patch):
    p = os.path.join(HBOX, '%s.json' % (patch or 'main'))
    d = jload(p)
    if d and 'b16_after' in d and d.get('head') == subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=R.ROOT, capture_output=True, encoding='utf-8').stdout.strip():
        return d
    cmd = [PY, os.path.join(HERE, 'redrun_b16_http.py'), '--out', p] + (['--patch', patch] if patch else [])
    r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace', timeout=1200)
    if r.returncode != 0:
        raise RuntimeError('redrun_b16_http %s rc=%s:%s' % (patch, r.returncode, (r.stdout + r.stderr)[-600:]))
    return jload(p)


def j160(h):
    """驗收(照抄原文 8-3 第 4562 行起):兩條路各量各的(不合併成一句)+ 反審核那一動(功能 34【驗收】① 逐字)。
    ① Model 路:鎖著的 Model × EOLR(通過帳有那一列),editor 送審【另存出來的新版】⇒ 擋,訊息逐字【要修改請先請主管解鎖】;
    ② header 路:同一個 Model 的 header 走 /api/ie/review/submit ⇒ 擋(紅向欄:判準寫成【兩條路都擋】而 header 路量出來是過 ⇒ 不算數);
    ③ 口徑:看的是【那個 Model 鎖著沒有】—— 新版自己 is_approved = 0、Model 仍鎖著 ⇒ 判成不可送(= ① 那一趟的結果,以新版口徑另列);
    ④-甲 按【反審核】⇒ 200 且 unlocked 1(逐字)且有 unapproved_review_id;
    ④-乙 反審核後那個 Model 每一個 header 的 ie_stage.is_approved → 0(對照組:沒反審核的 M1 仍是 1;兩顆都留有 lock_history ⇒ 證明曾經鎖過)。"""
    m = h['m']
    mp, hp = m['8-3 Model 路'], m['8-3 header 路']
    lockn = [v for k, v in mp.items() if k.startswith('M1')][0]
    sent = mp['送出去了(pending 列)']
    msg_ok = '要修改請先請主管解鎖' in json.dumps(mp['resp'], ensure_ascii=False)
    out = [('① Model 路:鎖著的 Model,editor 送審新版 ⇒ 擋,訊息逐字【要修改請先請主管解鎖】', (pf(lockn >= 1 and sent == 0 and msg_ok),
            'M%s×120 通過帳 %d 列;送審新版 %s ⇒ HTTP %s ok=%s,pending 多 %d 列;訊息含那一句 %s' % (m['M1']['model'], lockn, m['M1']['另存 B'], mp['http'], mp['resp'].get('ok'), sent, msg_ok))),
           ('② header 路:同一個 Model 的 header 送審 ⇒ 擋', (pf(hp['送出去了(model_stage_id 空的 pending)'] == 0 and not (hp['resp'] or {}).get('ok')),
            'header %s ⇒ HTTP %s %s,model_stage_id 空的 pending 多 %d 列' % (m['M1']['header'], hp['http'], hp['resp'], hp['送出去了(model_stage_id 空的 pending)']))),
           ('③ 口徑:新版自己 is_approved = 0、Model 仍鎖著 ⇒ 判成不可送', (pf(lockn >= 1 and sent == 0),
            '新版 %s(另存,is_approved 0)、Model %s 通過帳 %d 列 ⇒ 送出去了 %d 列' % (m['M1']['另存 B'], m['M1']['model'], lockn, sent)))]
    un = m['M2']['反審核']
    r = un['resp'] or {}
    out.append(('④-甲 按【反審核】⇒ 200 且 unlocked 1 且有 unapproved_review_id', (pf(un['http'] == 200 and r.get('ok') is True and r.get('unlocked') == 1 and bool(r.get('unapproved_review_id'))),
                'M%s 反審核 HTTP %s %s(那個 Model 有 %d 個 header)' % (m['M2']['model'], un['http'], r, len(h['b16_after']['M2']['headers'])))))
    a = h['b16_after']
    m2 = a['M2']['ie_stage is_approved']
    m1 = a['M1']['ie_stage is_approved']
    ok = (all(v and all(x == 0 for x in v) for v in m2.values()) and any(1 in v for v in m1.values())
          and all(n >= 1 for n in a['M2']['lock_history 列數'].values()))
    out.append(('④-乙 反審核後 ie_stage.is_approved → 0(對照組 M1 仍 1;兩顆都有 lock_history)', (pf(ok),
                'M2 各 header ie_stage.is_approved %s、lock_history %s;M1 %s、lock_history %s' % (m2, a['M2']['lock_history 列數'], m1, a['M1']['lock_history 列數']))))
    return out


def seg10():
    h0 = http_json(None)
    base = frun(j160, h0)
    out = [need_base('① Model 路:拿掉 submit_model_review() 第一段 _model_locked_error ⇒ 鎖著仍送得出去 ⇒ 必紅;訊息改一字 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('①', '', ''),
           need_base('② header 路:判準寫成【兩條路都擋】而 header 路量出來是過 ⇒ 必判不算數', '要先 ② 過', base, [1]) or R.cant('②', '', ''),
           need_base('③ 看【那一版】有沒有鎖的判準:另存出來的新版、Model 仍鎖著 ⇒ 判準照新版自己判成可送 ⇒ 必判口徑錯', '要先 ③ 過', base, [2]) or R.cant('③', '', ''),
           need_base('④ 反審核後沒回 unlocked 1 ⇒ 必紅', '要先 ④-甲 過', base, [3]) or R.cant('④-甲', '', '')]
    h = http_json('B16_KEEPAPPR')
    out.append(dao_need('④ 按【反審核】後 ie_stage.is_approved 沒回 0 ⇒ 必紅', '沙盒樹複本 unlock_stage 那一句 SET is_approved=0 → SET is_approved=is_approved', base, frun(j160, h), [4],
                        'B16_KEEPAPPR(%s)' % h.get('tree'), (h.get('patch') == 'B16_KEEPAPPR', '樹 %s' % h.get('tree'))))
    return out, '量表 j160(驗收欄兩條路各量各的 + 反審核);HTTP 探針 = acc_032_recheck_b04_http 原樣(redrun_b16_http 只換落檔夾、加破壞案、跑完回沙盒庫查 ie_stage / lock_history)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, True), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(16, SEGS, sys.argv[1:]))
