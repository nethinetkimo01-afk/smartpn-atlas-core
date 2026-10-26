# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 14 批(第 131~140 條;SPEC §5-9-6-5 ~ §5-9-9-4)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py;瀏覽器量表:tools\\redrun_b14_probe.py。
借「查 · 已實作退回」第 2 批現成量表的 6 條(判法逐字照用,只把它讀的路徑 / 落檔夾換成複本):
  131 §5-9-6-5 = acc_032_recheck_b02.seg07、133 §5-9-7-1-a = seg10、134 §5-9-7-1-b = seg11、
  135 §5-9-7-3-a = seg12、136 §5-9-7-4 = seg13、137 §5-9-7-7 = seg15。
其餘 4 條(132 §5-9-7、138 §5-9-8、139 §5-9-9-2、140 §5-9-9-4)在「查 · 已實作退回」沒有量表 ⇒ 照各條驗收方式欄逐字寫量表 j1NN(),
驗收欄每一個子項怎麼量寫在 docstring。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b14.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import datetime
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b02 as B2        # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
DCROOT = os.path.dirname(DC)
TOOLS = os.path.join(DC, '3_過程', '工具')
SPEC = R.SPEC
PY = sys.executable
LOGIC = os.path.join(DC, '1_規格', '01_JIM做事邏輯.md')
C954 = 'DC/3_過程/C954_按下去那一路_實得.json'
C954_RED = os.path.join(TOOLS, '_c954_red.json')
OUT_FILES = (os.path.join('2_指令', '02_OUT.md'), os.path.join('9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md'),
             os.path.join('3_過程', '回覆歷史.md'))
CACHE = {}


def box(*a):
    p = os.path.join(R.BOX, 'b14', *a)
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
    """[(項, 結果, got)];got 一律轉字串(R.dao 要切片)。"""
    return [(k, v[0], v[1] if isinstance(v[1], str) else json.dumps(v[1], ensure_ascii=False, default=str)) for k, v in subs]


def frun(fn, *a):
    return R.run(lambda: (items(fn(*a)), ''))


def need_base(name, how, base, idx):
    """基線那一子項本身不是 過 ⇒ 不造破壞,直接記 跑不了(判法第 2 步)。回 None = 基線過,要造。"""
    v, why = R.judge(base, base, idx)
    if v == R.CANT:
        d = R.cant(name, how, why)
        d['基線實得'] = [(base[0][i][2][:400] if base[0] and i < len(base[0]) else base[1]) for i in idx]
        return d
    return None


def dao_need(name, how, base, broken, idx, made, need=None):
    """need = (狀態出現了沒, 實得);沒出現 ⇒ 跑不了(判法第 3 步)。"""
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


def dc_show(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel.replace('\\', '/')], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def git_show(rev, rel):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, rel)], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def spec_del_sec(tag, head_re, src=SPEC):
    """規格複本:整節(標題到下一個同級或更高標題)刪掉;回 (複本路徑, 刪了幾字)。"""
    s = R.rd(src)
    sp = R.sec_span(s, head_re)
    if not sp:
        raise AssertionError('破壞造不上去:找不到節 %s' % head_re)
    p = os.path.join(R.BOX, 'spec_%s.md' % tag)
    R.wr(p, s[:sp[0]] + s[sp[1]:])
    return p, sp[1] - sp[0]


def sec_of(path, head_re):
    s = R.rd(path)
    sp = R.sec_span(s, head_re)
    return s[sp[0]:sp[1]] if sp else ''


def top_span(s, head_re):
    """標題(符合 head_re)到下一個任何層級的標題為止(5-9-7 / 5-9-8 底下有子節;四欄那一段只在子節之前)。"""
    sp = R.sec_span(s, head_re)
    if not sp:
        return None
    m = re.search(r'\n#+\s', s[sp[0] + 1:sp[1]])
    return sp[0], (sp[0] + 1 + m.start() + 1) if m else sp[1]


def top_of(path, head_re):
    s = R.rd(path)
    sp = top_span(s, head_re)
    return s[sp[0]:sp[1]] if sp else ''


def top_line(head_re, startswith, src=SPEC):
    hit = [ln for ln in top_of(src, head_re).split('\n') if ln.startswith(startswith)]
    if len(hit) != 1:
        raise AssertionError('破壞造不上去:節「%s」子節之前以「%s」開頭的行 %d 行' % (head_re, startswith[:40], len(hit)))
    return hit[0] + '\n'


def top_copy(tag, head_re, old, new, src=SPEC, count=1):
    """10_SPEC.md 複本,只在 head_re 那一節【子節之前】那一段把 old 換成 new(恰好 count 次)。"""
    s = R.rd(src)
    a, b = top_span(s, head_re)
    body = s[a:b]
    if body.count(old) != count:
        raise AssertionError('破壞造不上去:節「%s」子節之前「%s」出現 %d 次(要 %d 次)' % (head_re, old[:60], body.count(old), count))
    p = os.path.join(R.BOX, 'spec_%s.md' % tag)
    R.wr(p, s[:a] + body.replace(old, new) + s[b:])
    return p


# ───────────── 瀏覽器那幾趟(經 heavy.py run 4;同一個產品碼 HEAD 跑過就重用)─────────────
BASE_FILES = ('b02_scan_c948.json', 'b02_scan_extra.json', 'b02_red_c948.json', 'b02_red_meta.json')


def probe(tag, seg, mutate=None, variant=None, fill=True):
    """一趟 redrun_b14_probe(落檔夾 b14\\<tag>);同 HEAD、rc=0 跑過就重用。fill = 缺的落檔從 base 那一趟補(只補沒量的那幾份)。"""
    key = (tag, seg)
    if key in CACHE:
        return CACHE[key]
    d = box(tag)
    os.makedirs(d, exist_ok=True)
    mk = os.path.join(d, '_redrun_done_%s.json' % seg)
    h = R.head()
    if os.path.exists(mk):
        m = json.load(io.open(mk, encoding='utf-8'))
        if m.get('head') == h and m.get('rc') == 0:
            print('   probe %s %s → 重用(%s 那一趟,rc=0)' % (tag, seg, m.get('at')), flush=True)
            CACHE[key] = (d, m['made'], 0)
            return CACHE[key]
    t = R.tree('b14_' + tag)
    made = mutate(t) if mutate else '原樣'
    args = [PY, os.path.join(HERE, 'redrun_b14_probe.py'), seg, d, t]
    if variant:
        vj = os.path.join(d, '_variant_%s.json' % seg)
        io.open(vj, 'w', encoding='utf-8').write(json.dumps(variant, ensure_ascii=False))
        args.append(vj)
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    t0 = datetime.datetime.now()
    r = subprocess.run(args, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe_%s.log' % seg), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-12000:], r.stderr[-6000:]))
    print('   probe %s %s → rc=%s(%s 秒;%s)' % (tag, seg, r.returncode, round((datetime.datetime.now() - t0).total_seconds()), str(made)[:80]), flush=True)
    R.rmtree(t)
    if r.returncode == 0:
        io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': 0, 'made': made, 'seg': seg,
                                                             'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False, default=str))
    CACHE[key] = (d, made, r.returncode)
    return CACHE[key]


def base_box():
    d, _, rc1 = probe('base', 'scan')
    _, _, rc2 = probe('base', 'red')
    if rc1 or rc2:
        raise RuntimeError('基線那一趟 probe 沒跑成(scan rc=%s / red rc=%s),log 在 %s' % (rc1, rc2, d))
    return d


def filled(d):
    """變體那一趟沒量的落檔從 base 補(其他子項才讀得到);回補了哪幾份。"""
    b = base_box()
    got = []
    for f in BASE_FILES:
        if not os.path.exists(os.path.join(d, f)) and os.path.exists(os.path.join(b, f)):
            shutil.copyfile(os.path.join(b, f), os.path.join(d, f))
            got.append(f)
    return got


def strip_c6(t):
    n = 0
    for p in glob.glob(os.path.join(t, '*.html')) + glob.glob(os.path.join(t, '*.js')) + glob.glob(os.path.join(t, 'flask_backend', '*.py')):
        s = R.rd(p)
        if 'data-c6' in s:
            n += s.count('data-c6')
            R.wr(p, s.replace('data-c6', 'data-x6'))
    left = sum(R.rd(p).count('data-c6') for p in glob.glob(os.path.join(t, '*.html')) + glob.glob(os.path.join(t, '*.js')))
    return '樹複本 *.html / *.js / flask_backend\\*.py 的 data-c6 共 %d 處全改成 data-x6;改完剩 %d 處' % (n, left)


SC_ANC = [['    const d = c6direct(el);\n',
           '    let d = null;\n    for (let a = el; a && a.nodeType === 1 && !d; a = a.parentElement) d = c6direct(a);   // redrun:認祖先\n', 1]]
SC_ATTR = [["    return C6[v] ? (C6[v] + '<data-c6=' + v + '·C948>') : null;",
            "    return (C6[v] || '3 資料格裡的值') + '<data-c6=' + v + '·C948>';   // redrun:只看有沒有屬性、不讀值", 1]]
SC_EMPTY = [["  const C6 = {'1':'1 分區名',", "  const C6 = {'':'3 資料格裡的值', '1':'1 分區名',", 1]]


# ───────────── 共用:02_OUT 開放問題狀態表那一列(131 ④、137 ④)─────────────
def dc_without_rows(tag):
    """沙盒 DC 複本:開放問題狀態表那三處(現行 02_OUT、10-08 整理前全文、回覆歷史)拿掉提到 fail-loud / 說明文字 / 說明句 的表格列。"""
    d = box('dc_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    gone = {}
    for rel in OUT_FILES:
        src = os.path.join(DC, rel)
        if not os.path.exists(src):
            continue
        s = R.rd(src)
        keep, n = [], 0
        for ln in s.split('\n'):
            if ln.startswith('|') and ('fail-loud' in ln or '說明文字' in ln or '說明句' in ln):
                n += 1
                continue
            keep.append(ln)
        R.wr(os.path.join(d, rel), '\n'.join(keep))
        gone[rel] = n
    return d, gone


def latch_cant(name):
    """in_maint 安全閂①(out_maint):只在【還沒回的那一則原文在 02_OUT 裡、要被搬走】時才咬 ⇒ 先量那一則還在不在。"""
    cnt = {rel: R.rd(os.path.join(DC, rel)).count('fail-loud') for rel in OUT_FILES[:2] if os.path.exists(os.path.join(DC, rel))}
    return R.cant(name, '在 02_OUT 複本拿掉那一列後跑 in_maint.out_maint(dry)看安全閂①拒不拒',
                  '造不出來:安全閂①只在【還沒回的那一則原文在 02_OUT 裡、要被搬走】時才咬;那一則的原文現在不在 02_OUT —— '
                  '「fail-loud」出現次數 %s(現行 02_OUT 沒有開放問題狀態表;那幾列只在 3_過程\\回覆歷史.md)⇒ 拿掉那一列之後安全閂①沒有對象可擋' % cnt)


# ───────────── 131 · SPEC §5-9-6-5(借 B2.seg07;瀏覽器)─────────────
def seg01():
    b = base_box()
    with R.swap(B2, BOX=b):
        base = R.run(B2.seg07)
        out = []
        for key, head in (('16-4-a', r'16-4-a 未知輸入'), ('3-3-b', r'3-3-b 滿載率'), ('5-10-1', r'5-10-1 規則')):
            p, n = spec_del_sec('b14s01_' + key, head)
            left = [ln for ln in R.rd(p).split('\n') if re.match(r'^#+\s', ln) and key in ln]
            with R.swap(B2, SPEC=p):
                out.append(dao_need('① 在規格複本把 %s 那一節刪掉 ⇒ grep 不到 ⇒ 必紅' % key, '10_SPEC 複本整節刪掉(%d 字)' % n, base, R.run(B2.seg07), [0],
                                    '刪 %s 節' % key, (R.sec_span(R.rd(p), head) is None, '複本裡那一節的標題不在了;另外還有 %d 個標題列含「%s」:%s' % (len(left), key, [x[:60] for x in left]))))
            cleanup(p)
        out.append(need_base('② 在畫面複本改掉 /ie-edit 缺 model_id 那一句或 /ie/reviews 權限那一句任一字 ⇒ 真畫面找不到 ⇒ 必判例過期', '要先 ② 過', base, [1])
                   or R.cant('②', '', '基線 ② 過了,本批沒有造畫面複本那一趟(redrun_b14 沒寫)'))
        orig_rd = B2.rd
        txt = orig_rd(B2.JIM_NOW)
        m = re.search(r'(畫面上只准出現這六類文字[^\n]*\n)(.+?)\n', txt)
        line = m.group(2) if m else ''
        mod = txt.replace(line, line + '  7 狀態 / 錯誤 / fail-loud 訊息', 1) if line else txt
        with R.swap(B2, rd=lambda p: mod if os.path.normcase(p) == os.path.normcase(B2.JIM_NOW) else orig_rd(p)):
            out.append(dao_need('③ 在判準複本把 fail-loud 拿掉讓出口變 0(六類那一行加第 7 類 fail-loud)⇒ 判準位元 ≠ 0 更動 ⇒ 必紅', '判準來源檔讀進來那一份(複本)六類那一行尾巴加「7 狀態 / 錯誤 / fail-loud 訊息」',
                                base, R.run(B2.seg07), [2], '六類那一行 + 第 7 類', (mod != txt, '複本與原檔不同:%s' % (mod != txt))))
        d, gone = dc_without_rows('s01')
        with R.swap(B2, DC=d):
            br = R.run(B2.seg07)
            out.append(dao_need('④ 在 02_OUT 複本拿掉【要 Jim 裁】對應那一列 ⇒ 必紅', '沙盒 DC 複本(現行 02_OUT、10-08 整理前全文、回覆歷史)拿掉提到 fail-loud / 說明文字 / 說明句 的表格列',
                                base, br, [3], '拿掉 %s 列' % gone, (B2.open_table_rows()[1] == [], '複本上找得到的列 %d' % len(B2.open_table_rows()[1]))))
        cleanup(d)
    out.append(latch_cant('④ in_maint 安全閂①必須拒絕歸檔(不拒 ⇒ 判安全閂沒在跑)'))
    return out, '量表 = acc_032_recheck_b02.seg07 原樣;② 讀本批沙盒那一趟(scan,四角色)的 /ie-edit、/ie/reviews 整頁可見文字'


# ───────────── 132 · SPEC §5-9-7(自寫量表;不開瀏覽器)─────────────
def find_doc(name):
    c = [os.path.join(DC, '2_指令', name)] + sorted(glob.glob(os.path.join(DC, '4_參考', '_ARCHIVE', '*', name)))
    return [p for p in c if os.path.exists(p)]


def jim_sec(t, cn):
    """01_IN 檔的「## 二 ·」那一節(到下一個 ## 為止);規格寫【二】指的就是這一節。"""
    m = re.search(r'^##\s+%s\s[^\n]*\n(.*?)(?=^##\s|\Z)' % cn, t, re.M | re.S)
    return m.group(0) if m else ''


def four_cols(sec):
    got = {k: [ln.strip()[:60] for ln in sec.split('\n') if re.match(r'^%s\s+\S' % k, ln)] for k in ('誰', '何時', '依據', '類別')}
    return got, all(got.values())


def j132(spec, logic):
    """驗收(照抄原文)C-999 五點。量的是 10_SPEC.md(spec)5-9-7 那一節與它指名的檔。
    ① 那一節的 ``` 區塊裡【誰 / 何時 / 依據 / 類別】四欄都有內容(行首是該欄名、後面有字);
    ② 依據三則逐則現 grep 得到:C-947 5-9-6-9 ② 那一段原文(10_SPEC 有 5-9-6-9 那一節、而且含「想得到的唯一一條路」)·
       那一節點名的兩份 01_IN 檔(檔名從那一節撈,在 2_指令 或 4_參考\\_ARCHIVE\\* 找得到剛好 1 份):0904 那份「## 二 ·」那一節含「排除上列六類所在的元素」、0905 那份「## 二 ·」那一節有「2-1」標題;
    ③ 5-9-7-1(規格層:對照表)與 5-9-7-3(系統層:動了哪幾支檔)兩節都在,標題各自是那一件、兩節內容不同;
    ④ 那一節寫「7-3 C3」,而 1_規格\\01_JIM做事邏輯.md 有一個標題列是 7-3 而且含 C3;
    ⑤ 本節前後任一角色看得到的東西沒有變多或變少:驗收欄沒指名【本節前後】是哪兩版、【看得到的東西】怎麼數 ⇒ 跑不了。"""
    s = R.rd(spec)
    sec = top_of(spec, r'#\s+5-9-7\s')
    got, ok = four_cols(sec)
    names = re.findall(r'`(01_IN_[^`]+?\.md)`', sec)
    s569 = sec_of(spec, r'#\s+5-9-6-9\s')
    docs = {n: find_doc(n) for n in sorted(set(names))}
    chk = {}
    for n, ps in docs.items():
        t = R.rd(ps[0]) if len(ps) == 1 else ''
        chk[n] = ('排除上列六類所在的元素' in jim_sec(t, '二')) if '09-04' in n else (bool(re.search(r'^#+\s+2-1\s', jim_sec(t, '二'), re.M)) if '09-05' in n else None)
    a = bool(s569) and '想得到的唯一一條路' in s569 and '想得到的唯一一條路' in sec
    ok2 = a and len(docs) == 2 and all(len(v) == 1 for v in docs.values()) and all(chk.values())
    h1 = [ln for ln in s.split('\n') if re.match(r'^#+\s+5-9-7-1\s', ln)]
    h3 = [ln for ln in s.split('\n') if re.match(r'^#+\s+5-9-7-3\s', ln)]
    t1, t3 = sec_of(spec, r'#\s+5-9-7-1\s'), sec_of(spec, r'#\s+5-9-7-3\s')
    ok3 = len(h1) == 1 and len(h3) == 1 and '對照表' in h1[0] and '動了哪幾支檔' in h3[0] and t1 != t3
    lg = R.rd(logic) if os.path.exists(logic) else ''
    hl = [ln for ln in lg.split('\n') if re.match(r'^#+\s+7-3\s', ln) and 'C3' in ln]
    ok4 = '7-3 C3' in sec and len(hl) == 1
    return [('① 【誰 / 何時 / 依據 / 類別】四欄齊', (pf(bool(sec) and ok), '5-9-7 那一節在 %s;四欄 %s' % (bool(sec), got))),
            ('② 依據三則逐則現 grep 得到', (pf(ok2), '5-9-6-9 那一節在 %s、含「想得到的唯一一條路」%s(5-9-7 也引 %s);點名的 01_IN 檔 %s;內容對得上 %s'
                                       % (bool(s569), '想得到的唯一一條路' in s569, '想得到的唯一一條路' in sec, {k: [os.path.relpath(p, DC) for p in v] for k, v in docs.items()}, chk))),
            ('③ 類別兩件分開記:5-9-7-1(規格層)與 5-9-7-3(系統層)兩節都在,不互相頂替', (pf(ok3), '5-9-7-1 標題 %s;5-9-7-3 標題 %s;內容相同 %s' % ([x[:50] for x in h1], [x[:50] for x in h3], t1 == t3))),
            ('④ 【不回頭問 Jim】那一句指得到 01_JIM做事邏輯 7-3 C3', (pf(ok4), '5-9-7 段內寫「7-3 C3」%s;01_JIM做事邏輯.md 標題列是 7-3 且含 C3 的 %s' % ('7-3 C3' in sec, [x[:50] for x in hl]))),
            ('⑤ 對照組:本節前後沒有任何角色看得到的東西變多或變少', (X, '驗收欄沒指名【本節前後】是哪兩版、【看得到的東西】怎麼數(母體 / 量表都沒有)⇒ 量不到'))]


def seg02():
    base = frun(j132, SPEC, LOGIC)
    out = []
    old = top_line(r'#\s+5-9-7\s', '何時')
    p = top_copy('b14s02a', r'#\s+5-9-7\s', old, '何時\n')
    out.append(dao_need('① 把【何時】那一欄清空 ⇒ 必判不合', '10_SPEC 複本 5-9-7 那一節「何時  2026-09-05」→「何時」', base, frun(j132, p, LOGIC), [0], old.strip(),
                        (not four_cols(top_of(p, r'#\s+5-9-7\s'))[1], '複本四欄 %s' % four_cols(top_of(p, r'#\s+5-9-7\s'))[0].get('何時'))))
    cleanup(p)
    p = top_copy('b14s02b', r'#\s+5-9-7\s', '01_IN_2026-09-05_Jim實測八點', '01_IN_2026-09-05_Jim實測九點', count=2)
    out.append(dao_need('② 在規格複本把三則依據任一則改名(0905 那份)⇒ grep 不到 ⇒ 必判少一條憑據', '10_SPEC 複本 5-9-7 那一節「Jim實測八點」→「Jim實測九點」', base, frun(j132, p, LOGIC), [1], '實測八點 → 九點',
                        (not find_doc('01_IN_2026-09-05_Jim實測九點.md'), '改名後那份找得到 %s' % find_doc('01_IN_2026-09-05_Jim實測九點.md'))))
    cleanup(p)
    p, n = spec_del_sec('b14s02c', r'#\s+5-9-7-3\s')
    out.append(dao_need('③ 把 5-9-7-3 那一節刪掉 ⇒ 必紅', '10_SPEC 複本 5-9-7-3 整節刪掉(%d 字)' % n, base, frun(j132, p, LOGIC), [2], '刪 5-9-7-3',
                        (R.sec_span(R.rd(p), r'#\s+5-9-7-3\s') is None, '複本裡 5-9-7-3 標題不在了')))
    cleanup(p)
    lp = box('logic_s02d.md')
    lg = R.rd(LOGIC)
    hl = [ln for ln in lg.split('\n') if re.match(r'^#+\s+7-3\s', ln) and 'C3' in ln]
    R.wr(lp, lg.replace(hl[0] + '\n', '', 1) if hl else lg)
    out.append(dao_need('④ 在 01_JIM做事邏輯 複本拿掉 7-3 C3 ⇒ 指不到 ⇒ 必須判要回頭問', '01_JIM做事邏輯.md 複本拿掉「## 7-3 ★★C3 …」那一行標題', base, frun(j132, SPEC, lp), [3], (hl[0][:60] if hl else '找不到'),
                        (bool(hl) and hl[0] not in R.rd(lp), '複本還有那一行 %s' % (bool(hl) and hl[0] in R.rd(lp)))))
    cleanup(lp)
    out.append(need_base('⑤ 讓本節前後某一個角色看得到的東西變多或變少 ⇒ 對照組必紅、必須判是權限改動', '要先 ⑤ 量得到', base, [4]) or R.cant('⑤', '', ''))
    return out, '量表 = j132(照 C-999 驗收欄逐字寫;① 四欄看 5-9-7 那一節 ``` 區塊行首,② 檔名從那一節撈)'


# ───────────── 133 · SPEC §5-9-7-1-a(借 B2.seg10;瀏覽器)─────────────
def seg03():
    b = base_box()
    with R.swap(B2, BOX=b):
        base = R.run(B2.seg10)
    out = []
    row = R.spec_line(r'5-9-7-1-a ', '| 2 |')
    cells = row.rstrip('\n').split('|')
    new = '|'.join(cells[:-2] + [' ', '']) + '\n'
    p = R.spec_copy_sec('b14s03a', r'5-9-7-1-a ', row, new)
    with R.swap(B2, SPEC=p, BOX=b):
        out.append(dao_need('① 把四條任一條(第 2 條)的【本節怎麼滿足】清空 ⇒ 必判不合', '10_SPEC 複本 5-9-7-1-a 表第 2 列最後一格清空', base, R.run(B2.seg10), [0], new.strip()[:80],
                            (new != row, '改前 %d 格 / 改後最後一格「%s」' % (len(cells), new.rstrip('\n').split('|')[-2]))))
    cleanup(p)
    d, made, rc = probe('noc6', 'scan', mutate=strip_c6)
    made2 = filled(d)
    with R.swap(B2, BOX=d):
        n = (B2.scan_tot() or {}).get('合計', {}).get('C948 新排除數') if rc == 0 else None
        out.append(dao_need('② 在頁面複本拿掉所有 data-c6 ⇒ 被排除段數 = 0 ⇒ 必須判護欄 2 不成立', '樹複本全部 data-c6 改名成 data-x6,起沙盒站四角色全部頁重掃(C-948 掃描器原樣)',
                            base, R.run(B2.seg10) if rc == 0 else (None, 'probe rc=%s' % rc), [1], '%s;從 base 補 %s' % (made, made2), (rc == 0 and n == 0, '重掃 rc=%s、被 data-c6 排除 %s 段' % (rc, n))))
    out.append(need_base('③ 落檔只印一個總數、或印出條數 ≠ 排除段數(558)⇒ 必判不合', '要先 ③ 過', base, [2]) or R.cant('③', '', ''))
    d, made, rc = probe('anc', 'red', variant={'scanner': SC_ANC, 'cases': ['R2']})
    made2 = filled(d)
    with R.swap(B2, BOX=d):
        r2 = [c for c in (B2.red('c948') or {}).get('案', []) if c['案'].startswith('R2')]
        out.append(dao_need('④ 判準改成認祖先(data-c6 往上走祖先鏈)⇒ R2 命中不漲 ⇒ 必須被抓到', '掃描器複本 why():c6direct 改成沿祖先鏈找;C-948 紅向只跑 R2(_c948_red 原樣)',
                            base, R.run(B2.seg10) if rc == 0 else (None, 'probe rc=%s' % rc), [3], '%s;從 base 補 %s' % (made, made2),
                            (rc == 0 and bool(r2), 'R2 %s' % [(c['基線命中'], c['下病後命中'], c['翻紅']) for c in r2])))
    t = box('root_s03e')
    if os.path.isdir(t):
        R.rmtree(t)
    os.makedirs(t)
    s = R.rd(os.path.join(R.ROOT, 'atlas_i18n.js'))
    R.wr(os.path.join(t, 'atlas_i18n.js'), s.replace('本段 實際人數 合計', '本段 實際人數 合計（各筆活加總）', 1))
    with R.swap(B2, ROOT=t, BOX=b):
        out.append(dao_need('⑤ 這一輪每段字都靠標的、沒有一段走【拿掉】那一路 ⇒ 必判護欄 1 的【滿足】不算數', '產品檔複本 atlas_i18n.js:第 56 列那一段的夾帶「（各筆活加總）」放回去(= 那一刀沒下、只靠標)',
                            base, R.run(B2.seg10), [4], '本段 實際人數 合計 → +（各筆活加總）', ('各筆活加總' in R.rd(os.path.join(t, 'atlas_i18n.js')), '複本含夾帶')))
    cleanup(t)
    return out, '量表 = acc_032_recheck_b02.seg10 原樣;② ④ 讀的落檔夾換成本批那一趟(noc6 / anc),其餘子項讀的落檔從 base 那一趟補'


# ───────────── 134 · SPEC §5-9-7-1-b(借 B2.seg11;瀏覽器)─────────────
def seg04():
    b = base_box()
    with R.swap(B2, BOX=b):
        base = R.run(B2.seg11)
    out = [need_base('① 在掃描器複本拿掉六個代號任一個 / 改成與 5-9-4 抄的那一份不同 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('①', '', '')]
    d, made, rc = probe('attr', 'red', variant={'scanner': SC_ATTR, 'cases': ['R3']})
    made2 = filled(d)
    with R.swap(B2, BOX=d):
        r3 = [c for c in (B2.red('c948') or {}).get('案', []) if c['案'].startswith('R3')]
        out.append(dao_need('② 掃描器複本改成只看有沒有 data-c6 屬性、不讀值 ⇒ R3 不漲 ⇒ 必須被抓到', '掃描器複本 c6direct():有 data-c6 屬性就排除(不查值);C-948 紅向只跑 R3',
                            base, R.run(B2.seg11) if rc == 0 else (None, 'probe rc=%s' % rc), [1], '%s;從 base 補 %s' % (made, made2),
                            (rc == 0 and bool(r3), 'R3 %s' % [(c['基線命中'], c['下病後命中'], c['翻紅']) for c in r3])))
    d, made, rc = probe('empty', 'c6', variant={'scanner': SC_EMPTY})
    made2 = filled(d)
    with R.swap(B2, BOX=d):
        e = (B2.jload('b02_scan_extra.json') or {}).get('c6對照') or {}
        out.append(dao_need('③ 掃描器複本把空字串當代號放行 ⇒ data-c6="" 那一段被排除 ⇒ 必紅', '掃描器複本 const C6 加一個空字串代號;/models(admin)注三個對照 div',
                            base, R.run(B2.seg11) if rc == 0 else (None, 'probe rc=%s' % rc), [2], '%s;從 base 補 %s' % (made, made2),
                            (rc == 0 and bool(e) and e.get('_b02_c6_empty', {}).get('hit') is False, '對照 %s' % e)))
    return out, '量表 = acc_032_recheck_b02.seg11 原樣;② ③ 讀的落檔夾換成本批那一趟(attr / empty)'


# ───────────── 135 · SPEC §5-9-7-3-a(借 B2.seg12;不開瀏覽器)─────────────
def files73():
    _, s73 = B2.section(B2.spec(), r'5-9-7-3 ')
    return [r[0].strip('`') for r in B2.table_rows(s73)]


def seg05():
    base = R.run(B2.seg12)
    out = []
    p, n = spec_del_sec('b14s05a', r'#\s+5-9-7-3-a\s')
    with R.swap(B2, SPEC=p):
        out.append(dao_need('① 在規格複本刪掉本節(理由寫【已經修好了】)⇒ 必判不合', '10_SPEC 複本 5-9-7-3-a 整節刪掉(%d 字)' % n, base, R.run(B2.seg12), [0], '刪 5-9-7-3-a',
                            (R.sec_span(R.rd(p), r'#\s+5-9-7-3-a\s') is None, '複本裡那一節的標題不在了')))
    cleanup(p)
    out.append(need_base('② 在產品樹複本把任一支檔的行尾整檔翻掉 ⇒ 必紅', '要先 ② 過', base, [1]) or R.cant('②', '', ''))
    t = box('root_s05c')
    if os.path.isdir(t):
        R.rmtree(t)
    os.makedirs(t)
    for f in files73():
        if os.path.exists(os.path.join(R.ROOT, f)):
            os.makedirs(os.path.dirname(os.path.join(t, f)), exist_ok=True)
            shutil.copyfile(os.path.join(R.ROOT, f), os.path.join(t, f))
    bb = open(os.path.join(t, 'ie_sum.html'), 'rb').read()
    nb = bb.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    open(os.path.join(t, 'ie_sum.html'), 'wb').write(nb)
    with R.swap(B2, ROOT=t):
        out.append(dao_need('③ 把 ie_sum.html 還原成 CRLF(裸 LF 那 1 處也改成 CRLF)⇒ 必判修過頭', '工作樹 5-9-7-3 表那 21 支檔的複本;ie_sum.html 複本整檔改成 CRLF', base, R.run(B2.seg12), [2],
                            'ie_sum.html 裸 LF %d → %d' % (B2.eol(bb)[1], B2.eol(nb)[1]), (B2.eol(nb)[1] == 0 and B2.eol(bb)[1] > 0, 'ie_sum 複本(CRLF, 裸LF)= %s' % (B2.eol(nb),))))
    cleanup(t)
    out.append(need_base('④ 在一支檔複本只加一個屬性、同時翻掉行尾 ⇒ 判準必須當場停;寫不出這條判準 ⇒ 必判不合', '要先 ④ 過', base, [3]) or R.cant('④', '', ''))
    return out, '量表 = acc_032_recheck_b02.seg12 原樣;③ 讀的產品樹換成工作樹那 21 支的複本(ie_sum.html 改 CRLF)'


# ───────────── 136 · SPEC §5-9-7-4(借 B2.seg13;不開瀏覽器)─────────────
def seg06():
    base = R.run(B2.seg13)
    out = [need_base('① 刪掉落檔、或任一條少【字面 / 宣告的類 / path】一欄 ⇒ 必判不合', '要先 ① 過', base, [0]) or R.cant('①', '', '')]
    md = B2.guard3_md()
    lines = md.split('\n')
    i = next(k for k, ln in enumerate(lines) if re.match(r'^\| \d+ \|', ln))
    md2 = '\n'.join(lines[:i] + lines[i + 1:])
    orig = B2.dc_show
    with R.swap(B2, dc_show=lambda rel: md2 if 'C948_護欄3' in rel else orig(rel)):
        n2 = len([ln for ln in md2.split('\n') if re.match(r'^\| \d+ \|', ln)])
        out.append(dao_need('② 在落檔複本刪一條 ⇒ 現數 ≠ 558 段 / 132 種 ⇒ 必判落檔過期', '護欄 3 落檔(DC 版本線 HEAD 那一份)複本刪掉表格第 1 列', base, R.run(B2.seg13), [1], lines[i][:80],
                            (n2 == 131, '複本表格 %d 列' % n2)))
    t = box('root_s06c')
    if os.path.isdir(t):
        R.rmtree(t)
    os.makedirs(t)
    s = R.rd(os.path.join(R.ROOT, 'atlas_i18n.js'))
    R.wr(os.path.join(t, 'atlas_i18n.js'), s.replace('本段 實際人數 合計', ''))
    with R.swap(B2, ROOT=t):
        out.append(dao_need('③ 第 56 列處置寫成整條拿掉(連欄位名一起)⇒ 必判不合', '產品檔複本 atlas_i18n.js:「本段 實際人數 合計」整段拿掉(%d 處)' % s.count('本段 實際人數 合計'), base, R.run(B2.seg13), [2],
                            '欄位名一起拿掉', ('本段 實際人數 合計' not in R.rd(os.path.join(t, 'atlas_i18n.js')), '複本還有欄位名 %s' % ('本段 實際人數 合計' in R.rd(os.path.join(t, 'atlas_i18n.js'))))))
    cleanup(t)
    a = box('arch_s06d')
    if os.path.isdir(a):
        R.rmtree(a)
    os.makedirs(a)
    for f in ('C948_白名單掃描_實得_after2.json', 'C948_白名單掃描_實得_after3.json'):
        shutil.copyfile(os.path.join(B2.ARCH, f), os.path.join(a, f))
    p3 = os.path.join(a, 'C948_白名單掃描_實得_after3.json')
    j3 = json.load(io.open(p3, encoding='utf-8'))
    old = j3['合計']['命中合計']
    j3['合計']['命中合計'] = old - 1
    io.open(p3, 'w', encoding='utf-8').write(json.dumps(j3, ensure_ascii=False))
    with R.swap(B2, ARCH=a):
        out.append(dao_need('④ 讓那一刀下刀前後命中合計不同 ⇒ 必紅', '落檔複本 after3.json(第三趟那一刀之後)命中合計 %d → %d' % (old, old - 1), base, R.run(B2.seg13), [3], '命中合計 -1',
                            (j3['合計']['命中合計'] != json.load(io.open(os.path.join(a, 'C948_白名單掃描_實得_after2.json'), encoding='utf-8'))['合計']['命中合計'], '前後不同')))
    cleanup(a)
    p = R.spec_copy_sec('b14s06e', r'5-9-7-4 ', '當場咬到一件', '當場看過一遍')
    with R.swap(B2, SPEC=p):
        out.append(dao_need('⑤ 本節指得到的當場咬到的事 = 0 件而段數 558 ⇒ 必判人眼那一關沒看', '10_SPEC 複本 5-9-7-4 那一節「當場咬到一件」→「當場看過一遍」', base, R.run(B2.seg13), [4], '咬到一件 → 看過一遍',
                            ('咬到一件' not in sec_of(p, r'#\s+5-9-7-4\s'), '複本那一節還有「咬到一件」%s' % ('咬到一件' in sec_of(p, r'#\s+5-9-7-4\s')))))
    cleanup(p)
    return out, '量表 = acc_032_recheck_b02.seg13 原樣;護欄 3 落檔讀 DC 版本線 HEAD(工作樹上那一份不在)'


# ───────────── 137 · SPEC §5-9-7-7(借 B2.seg15;scan_tot 要本批那一趟)─────────────
def seg07():
    b = base_box()
    with R.swap(B2, BOX=b):
        base = R.run(B2.seg15)
        out = []
        row = R.spec_line(r'5-9-7-7 ', '| `尚無 DS-04 版本` |')
        p = R.spec_copy_sec('b14s07a', r'5-9-7-7 ', row, row.replace('| 1 |', '|  |', 1))
        with R.swap(B2, SPEC=p):
            out.append(dao_need('① 把 8 種任一種(尚無 DS-04 版本)的【幾頁】清空 ⇒ 必判不合', '10_SPEC 複本 5-9-7-7 表那一列幾頁「1」→ 空', base, R.run(B2.seg15), [0], '幾頁 1 → 空', (row.count('| 1 |') == 1, row.strip()[:80])))
        cleanup(p)
        a = box('arch_s07b')
        if os.path.isdir(a):
            R.rmtree(a)
        os.makedirs(a)
        shutil.copyfile(os.path.join(B2.ARCH, 'C948_白名單掃描_實得_after3.json'), os.path.join(a, 'C948_白名單掃描_實得_after3.json'))
        p3 = os.path.join(a, 'C948_白名單掃描_實得_after3.json')
        j3 = json.load(io.open(p3, encoding='utf-8'))
        j3['合計']['命中合計'] = None
        io.open(p3, 'w', encoding='utf-8').write(json.dumps(j3, ensure_ascii=False))
        with R.swap(B2, ARCH=a):
            out.append(dao_need('② 只印 8 種、不印命中合計 27 ⇒ 必判不合', 'C-948 收尾落檔 after3.json 複本:命中合計那一格拿掉(None),命中字面 8 種照留', base, R.run(B2.seg15), [1], '命中合計 → None', (j3['合計']['命中合計'] is None, '複本命中合計 None')))
        cleanup(a)
        row = R.spec_line(r'5-9-7-7 ', '| `{"error":"\\u9700\\u8981\\u7ba1\\u7406\\u54e1\\u6216')
        p = R.spec_copy_sec('b14s07c', r'5-9-7-7 ', row, row.replace('| 3 |', '| 2 |', 1))
        with R.swap(B2, SPEC=p):
            out.append(dao_need('② 把【幾頁】任一格改掉讓合計 ≠ 10 ⇒ 三個數對不起來 ⇒ 必紅', '10_SPEC 複本 5-9-7-7 表第 1 列幾頁 3 → 2', base, R.run(B2.seg15), [1], '幾頁 3 → 2', (row.count('| 3 |') == 1, row.strip()[:80])))
        cleanup(p)
        p = R.spec_copy_sec('b14s07d', r'5-9-7-7 ', '6 種', '5 種')
        with R.swap(B2, SPEC=p):
            out.append(dao_need('③ 把一種從兩堆拿掉(C 堆 2 ＋ 另一堆 5 ≠ 8)⇒ 必紅', '10_SPEC 複本 5-9-7-7 那一節「6 種」→「5 種」', base, R.run(B2.seg15), [2], '6 種 → 5 種', ('6 種' not in sec_of(p, r'#\s+5-9-7-7\s'), '複本那一節還有「6 種」%s' % ('6 種' in sec_of(p, r'#\s+5-9-7-7\s')))))
        cleanup(p)
        out.append(need_base('③ 把【分不出來】那一種硬塞進某一堆 ⇒ 必判不合', '要先 ③ 過', base, [2]) or R.cant('③ 把【分不出來】那一種硬塞進某一堆 ⇒ 必判不合', '',
                                                                                      '造不出量表分得出來的狀態:量表(acc_032_recheck_b02.seg15 ③)只數表列數與段內字面「2 種」「6 種」,沒有【分不出來】那一堆的判法 ⇒ 硬塞與正常分堆在它眼裡同一個樣子'))
        d, gone = dc_without_rows('s07')
        with R.swap(B2, DC=d):
            out.append(dao_need('④ 在 02_OUT 複本拿掉對應那一列 ⇒ 必紅', '沙盒 DC 複本(現行 02_OUT、10-08 整理前全文、回覆歷史)拿掉提到 fail-loud / 說明文字 / 說明句 的表格列',
                                base, R.run(B2.seg15), [3], '拿掉 %s 列' % gone, (B2.open_table_rows()[1] == [], '複本上找得到的列 %d' % len(B2.open_table_rows()[1]))))
        cleanup(d)
        out.append(latch_cant('④ in_maint 安全閂① 必須拒絕歸檔'))
        out.append(need_base('⑤ 在產品碼複本拿掉 8 種字面任一種、又指不到准它消失的裁定 ⇒ grep 少一種 ⇒ 必紅', '要先 ⑤ 過', base, [4]) or R.cant('⑤', '', ''))
    return out, '量表 = acc_032_recheck_b02.seg15 原樣;尾註讀本批 base 那一趟的掃描落檔'


# ───────────── 138 · SPEC §5-9-8(自寫量表;不開瀏覽器)─────────────
C953_REV = 'efef253d'
C948_REV = '12c72f94'
HITMARK = ('const byLen', 'const byChar', 'rec.hit =', "re.search(r'只要長度", "re.search(r'另外不論長短")


def hit_half(src):
    return [ln.strip() for ln in (src or '').split('\n') if any(k in ln for k in HITMARK)]


def j138(spec, c953_src):
    """驗收(照抄原文)C-999 五點。量的是 10_SPEC.md(spec)5-9-8 那一節與它指名的檔、C-948 / C-953 兩支掃描器。
    ① 5-9-8 那一節 ``` 區塊【誰 / 何時 / 依據 / 類別】四欄都有內容;
    ② 依據兩則逐則現 grep 得到:那一節點名的 01_IN 檔(檔名從那一節撈,找得到剛好 1 份)「## 三 ·」那一節含「掃不到但人眼看得到」·
       5-9-6-9 那一節含 ④ 那一句(「沒有踩到」與「這一圈用不到」都在);
    ③ 5-9-6-9 ④ 原文在、沒被改成【本來就會踩到】(那一節不含「本來就會踩到」、仍含「這一圈用不到」);
    ④ 5-9-8-1 / 5-9-8-3 / 5-9-8-4 三節標題各剛好一個;
    ⑤ 命中那一半的判準常數與條文(read_rule 撈長度門檻與字元那兩個正規式、JS 裡 byLen / byChar / hit 三行)
       C-953 那一趟(DC 版本線 efef253d 的 _c953_whitelist.py)與 C-948 那一趟(12c72f94 的 _c948_whitelist.py)逐行相同。"""
    s = R.rd(spec)
    sec = top_of(spec, r'#\s+5-9-8\s')
    got, ok = four_cols(sec)
    names = sorted(set(re.findall(r'`(01_IN_[^`]+?\.md)`', sec)))
    docs = {n: find_doc(n) for n in names}
    jt = R.rd(docs[names[0]][0]) if names and len(docs[names[0]]) == 1 else ''
    s569 = sec_of(spec, r'#\s+5-9-6-9\s')
    j3 = jim_sec(jt, '三')
    ok2 = len(names) == 1 and len(docs[names[0]]) == 1 and '掃不到但人眼看得到' in j3 and '沒有踩到' in s569 and '這一圈用不到' in s569
    ok3 = bool(s569) and '這一圈用不到' in s569 and '本來就會踩到' not in s569
    hs = {k: [ln[:50] for ln in s.split('\n') if re.match(r'^#+\s+%s\s' % k, ln)] for k in ('5-9-8-1', '5-9-8-3', '5-9-8-4')}
    a, b = hit_half(git_show(C948_REV, 'DC/3_過程/工具/_c948_whitelist.py')), hit_half(c953_src)
    return [('① 【誰 / 何時 / 依據 / 類別】四欄齊', (pf(bool(sec) and ok), '5-9-8 那一節在 %s;四欄 %s' % (bool(sec), got))),
            ('② 依據兩則逐則現 grep 得到(Jim【三】3 · C-947 5-9-6-9 ④)', (pf(ok2), '點名的 01_IN 檔 %s;「## 三 ·」那一節在 %s、節內含「掃不到但人眼看得到」%s;5-9-6-9 含「沒有踩到」%s、「這一圈用不到」%s'
                                                                 % ({k: [os.path.relpath(p, DC) for p in v] for k, v in docs.items()}, bool(j3), '掃不到但人眼看得到' in j3, '沒有踩到' in s569, '這一圈用不到' in s569))),
            ('③ 5-9-6-9 ④ 不得被刪、不得被改成【本來就會踩到】', (pf(ok3), '5-9-6-9 那一節在 %s;含「這一圈用不到」%s;含「本來就會踩到」%s' % (bool(s569), '這一圈用不到' in s569, '本來就會踩到' in s569))),
            ('④ 類別三件分開記:5-9-8-1 / 5-9-8-3 / 5-9-8-4 三節都在', (pf(all(len(v) == 1 for v in hs.values())), '標題 %s' % hs)),
            ('⑤ 量表加一路不是放寬判準:命中那一半與 C-948 那一趟 0 位元更動', (pf(bool(a) and a == b), 'C-948(%s)%d 行 / C-953(%s)%d 行;逐行相同 %s;不同的 %s'
                                                                    % (C948_REV, len(a), C953_REV, len(b), a == b, [x for x in b if x not in a][:3])))]


def seg08():
    c953 = git_show(C953_REV, 'DC/3_過程/工具/_c953_whitelist.py')
    base = frun(j138, SPEC, c953)
    out = []
    old = top_line(r'#\s+5-9-8\s', '何時')
    p = top_copy('b14s08a', r'#\s+5-9-8\s', old, '何時\n')
    out.append(dao_need('① 把【何時】那一欄清空 ⇒ 必判不合', '10_SPEC 複本 5-9-8 那一節「何時  2026-09-06」→「何時」', base, frun(j138, p, c953), [0], old.strip(),
                        (not four_cols(top_of(p, r'#\s+5-9-8\s'))[1], '複本四欄何時 %s' % four_cols(top_of(p, r'#\s+5-9-8\s'))[0].get('何時'))))
    cleanup(p)
    p = top_copy('b14s08b', r'#\s+5-9-8\s', '01_IN_2026-09-04_說明文字判準改白名單.md', '01_IN_2026-09-04_說明文字判準改黑名單.md')
    out.append(dao_need('② 在規格複本把依據兩則任一則改名(Jim 那份)⇒ grep 不到 ⇒ 必判少一條憑據', '10_SPEC 複本 5-9-8 那一節「改白名單.md」→「改黑名單.md」', base, frun(j138, p, c953), [1], '白名單 → 黑名單',
                        (not find_doc('01_IN_2026-09-04_說明文字判準改黑名單.md'), '改名後那份找得到 %s' % find_doc('01_IN_2026-09-04_說明文字判準改黑名單.md'))))
    cleanup(p)
    p = R.spec_copy_sec('b14s08c', r'#\s+5-9-6-9\s', '據實記【這一圈用不到】', '據實記【本來就會踩到】')
    out.append(dao_need('③ 在規格複本把 5-9-6-9 ④ 改成【本來就會踩到】⇒ 必紅', '10_SPEC 複本 5-9-6-9 ④「據實記【這一圈用不到】」→「據實記【本來就會踩到】」', base, frun(j138, p, c953), [2], '這一圈用不到 → 本來就會踩到',
                        ('本來就會踩到' in sec_of(p, r'#\s+5-9-6-9\s'), '複本 5-9-6-9 含「本來就會踩到」')))
    cleanup(p)
    p, n = spec_del_sec('b14s08d', r'#\s+5-9-8-3\s')
    out.append(dao_need('④ 把 5-9-8-3 那一節刪掉 ⇒ 必紅', '10_SPEC 複本 5-9-8-3 整節刪掉(%d 字)' % n, base, frun(j138, p, c953), [3], '刪 5-9-8-3',
                        (R.sec_span(R.rd(p), r'#\s+5-9-8-3\s') is None, '複本裡 5-9-8-3 標題不在了')))
    cleanup(p)
    c2 = c953.replace('Array.from(raw).length >= o.minlen', 'Array.from(raw).length > o.minlen', 1)
    out.append(dao_need('⑤ 在掃描器複本動命中那一半的判準常數或條文任一位元 ⇒ 與 C-948 那一趟 ≠ 0 位元更動 ⇒ 必紅', 'C-953 那一支掃描器(efef253d)複本:長度判準「>= o.minlen」→「> o.minlen」', base, frun(j138, SPEC, c2), [4], '>= → >',
                        (c2 != c953, '複本與原版不同 %s' % (c2 != c953))))
    return out, '量表 = j138(照 C-999 驗收欄逐字寫;⑤ 兩支掃描器取 DC 版本線 C-948 / C-953 那兩個 commit)'


# ───────────── 139 · SPEC §5-9-9-2(自寫量表;不開瀏覽器)─────────────
def fresh_pages():
    """_c885_page_scan.py 當場重跑(HEAD 樹複本的 app.py)→ 頁面清單。"""
    sys.path.insert(0, TOOLS)
    import _c885_page_scan as PS
    t = R.tree('b14s09')
    o = box('pages_s09.json')
    with R.swap(PS, APP=os.path.join(t, 'flask_backend', 'app.py'), OUT=o):
        PS.main()
    R.rmtree(t)
    d = json.load(io.open(o, encoding='utf-8'))
    rows = d if isinstance(d, list) else (d.get('pages') or d.get('rows') or d.get('頁') or [])
    return sorted({norm_url((r.get('url') or r.get('route') or r.get('path')) if isinstance(r, dict) else r) for r in rows}), o


def norm_url(u):
    """路由樣板與代進 id 的網址對齊:/ie/<int:header_id> 與 /ie/1 都記成 /ie/<id>。"""
    return re.sub(r'/ie/(\d+|<int:header_id>)', '/ie/<id>', u)


def j139(c954, pages, red):
    """驗收(照抄原文)C-1158 三點。量的是 C-954 落檔(c954;DC 版本線 HEAD 的 3_過程\\C954_按下去那一路_實得.json,工作樹上那一份不在)、
    _c885_page_scan.py 當場重跑的頁面清單(pages)、C-954 紅向落檔(red;3_過程\\工具\\_c954_red.json)。
    ① 落檔裡的頁面清單(四個角色各自 rows 的 url)四份相同、而且 == _c885_page_scan.py 當場重跑的輸出(兩邊 /ie/<數字> 與 /ie/<int:header_id> 都記成 /ie/<id>);
    ② 整趟【候選合計】> 0;
    ③ 母體斷言真的會炸:紅向 R3(選擇器換成選不到的東西)那一案 rc ≠ 0。"""
    per = {k: sorted(norm_url(r['url']) for r in v['rows']) for k, v in c954['角色'].items()}
    same = len({tuple(v) for v in per.values()}) == 1
    lst = next(iter(per.values())) if per else []
    tot = (c954.get('合計') or {}).get('候選合計')
    r3 = [c for c in red.get('案', []) if c['案'].startswith('R3')]
    return [('① 頁面清單由 _c885_page_scan.py 當場重跑產生(比對它的輸出)', (pf(same and lst == pages), '落檔四角色頁數 %s、四份相同 %s;當場重跑 %d 頁;落檔有而重跑沒有 %s;重跑有而落檔沒有 %s'
                                                                         % ({k: len(v) for k, v in per.items()}, same, len(pages), sorted(set(lst) - set(pages)), sorted(set(pages) - set(lst))))),
            ('② 整趟【候選合計】> 0', (pf(isinstance(tot, int) and tot > 0), '合計 候選合計 %s' % tot)),
            ('③ 紅向 R3(選擇器選不到)⇒ rc 必須非 0', (pf(bool(r3) and r3[0].get('rc') not in (0, None)), 'R3 %s' % [(c['案'], c.get('rc'), c.get('母體不成立')) for c in r3]))]


def seg09():
    c954 = json.loads(dc_show(C954))
    red = json.load(io.open(C954_RED, encoding='utf-8'))
    pages, po = fresh_pages()
    base = frun(j139, c954, pages, red)
    out = []
    c2 = copy.deepcopy(c954)
    for v in c2['角色'].values():
        v['rows'] = [r for r in v['rows'] if r['url'] != '/selfcheck']
    out.append(dao_need('① 在落檔複本少一頁(/selfcheck)⇒ 與重跑輸出比對不合 ⇒ 必紅', 'C-954 落檔複本四個角色 rows 拿掉 /selfcheck', base, frun(j139, c2, pages, red), [0], '拿掉 /selfcheck',
                        (all(len(v['rows']) == len(c954['角色'][k]['rows']) - 1 for k, v in c2['角色'].items()), {k: len(v['rows']) for k, v in c2['角色'].items()})))
    c2 = copy.deepcopy(c954)
    c2['合計']['候選合計'] = 0
    out.append(dao_need('② 讓整趟【候選合計】= 0 ⇒ 必紅', 'C-954 落檔複本 合計 候選合計 → 0', base, frun(j139, c954 if False else c2, pages, red), [1], '%s → 0' % c954['合計']['候選合計'], (c2['合計']['候選合計'] == 0, '複本 0')))
    r2 = copy.deepcopy(red)
    for c in r2['案']:
        if c['案'].startswith('R3'):
            c['rc'] = 0
    out.append(dao_need('③ 紅向 R3 rc = 0 ⇒ 必判母體斷言不會炸', 'C-954 紅向落檔複本 R3 那一案 rc → 0', base, frun(j139, c954, pages, r2), [2], 'R3 rc → 0',
                        (any(c['案'].startswith('R3') and c['rc'] == 0 for c in r2['案']), '複本 R3 rc 0')))
    return out, '量表 = j139(照 C-1158 驗收欄逐字寫);當場重跑的頁面清單落 %s' % po


# ───────────── 140 · SPEC §5-9-9-4(自寫量表;不開瀏覽器)─────────────
K1, K2, K3 = '①陽性(★主迴圈判成命中的)', '②陰性(★主迴圈判成盲區的)', '③對話框(★主迴圈撈到的)'


def j140(c954):
    """驗收(照抄原文)C-1158 三點。量的是 C-954 落檔(DC 版本線 HEAD 的 3_過程\\C954_按下去那一路_實得.json)每一頁次的 rows[].對照組。
    ① 每一個頁次的落檔都帶 ①②③ 三個對照組各自的結果(三個鍵都在、值是整數);
    ② 三個都過(各 = 1)的頁次才准把該頁實得計入:三個沒有全過的頁次,判一律是【量不到】(不計入);計入的頁次三個都 = 1;
    ③ ③ 對話框那一組過(= 1)的頁次數 = 母體頁次數(母體 頁 × 角色數)。"""
    rows = [(k, r) for k, v in c954['角色'].items() for r in v['rows']]
    miss = ['%s %s' % (k, r['url']) for k, r in rows if not all(isinstance((r.get('對照組') or {}).get(x), int) for x in (K1, K2, K3))]
    allok = lambda r: all((r.get('對照組') or {}).get(x) == 1 for x in (K1, K2, K3))   # noqa: E731
    bad = ['%s %s(%s)' % (k, r['url'], r.get('判')) for k, r in rows if not allok(r) and not str(r.get('判', '')).startswith('★量不到')]
    m = c954.get('母體') or {}
    pop = (m.get('頁') or 0) * len(m.get('角色') or [])
    n3 = sum(1 for _, r in rows if (r.get('對照組') or {}).get(K3) == 1)
    return [('① 每一個頁次都帶 ①②③ 三個對照組各自的結果', (pf(bool(rows) and not miss), '頁次 %d;缺任一組結果的 %d %s' % (len(rows), len(miss), miss[:5]))),
            ('② 三個都過的頁次才計入(沒全過的判一律量不到)', (pf(bool(rows) and not bad), '沒全過卻計入(判不是量不到)的頁次 %d %s' % (len(bad), bad[:5]))),
            ('③ ③ 對話框那一組過的頁次數 = 母體頁次數', (pf(pop > 0 and n3 == pop), '③ 過的頁次 %d;母體 %s 頁 × %d 角色 = %d' % (n3, m.get('頁'), len(m.get('角色') or []), pop)))]


def seg10():
    c954 = json.loads(dc_show(C954))
    base = frun(j140, c954)
    out = []
    c2 = copy.deepcopy(c954)
    r0 = c2['角色']['admin']['rows'][1]
    r0['對照組'].pop(K3)
    out.append(dao_need('① 拿掉某一頁次(admin /admin/equipment-types)落檔裡 ③ 對照組的結果 ⇒ 該頁實得仍計入 ⇒ 必紅', 'C-954 落檔複本那一頁次 對照組 拿掉 ③(判照留)', base, frun(j140, c2), [0], '拿掉 ③',
                        (K3 not in r0['對照組'], '複本那一頁次對照組 %s;判 %s' % (r0['對照組'], r0.get('判')))))
    c2 = copy.deepcopy(c954)
    r0 = c2['角色']['admin']['rows'][1]
    r0['對照組'][K2] = 0
    out.append(dao_need('② 讓某一頁次三組只過兩組(② = 0,判照留)⇒ 該頁實得計入 ⇒ 必紅', 'C-954 落檔複本那一頁次 ② → 0、合 / 判照留', base, frun(j140, c2), [1], '② 1 → 0',
                        (r0['對照組'][K2] == 0 and not str(r0.get('判')).startswith('★量不到'), '複本那一頁次對照組 %s;判 %s' % (r0['對照組'], r0.get('判')))))
    c2 = copy.deepcopy(c954)
    c2['角色']['admin']['rows'] = c2['角色']['admin']['rows'][:-1]
    out.append(dao_need('③ 讓 ③ 對話框那一組過的頁次數 < 母體頁次數(少跑一頁)⇒ 必紅', 'C-954 落檔複本 admin 最後一頁次拿掉', base, frun(j140, c2), [2], 'admin rows -1',
                        (len(c2['角色']['admin']['rows']) == len(c954['角色']['admin']['rows']) - 1, 'admin 頁次 %d' % len(c2['角色']['admin']['rows']))))
    return out, '量表 = j140(照 C-1158 驗收欄逐字寫);落檔讀 DC 版本線 HEAD(工作樹上那一份不在)'


SEGS = {1: (seg01, True), 3: (seg03, True), 4: (seg04, True), 7: (seg07, True),
        2: (seg02, False), 5: (seg05, False), 6: (seg06, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(14, SEGS, sys.argv[1:]))
