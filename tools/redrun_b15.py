# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 15 批(第 141~150 條;SPEC §5-9-9-7 ~ §5-9-13-3)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py;瀏覽器量表:tools\\redrun_b15_probe.py。
借「查 · 已實作退回」第 3 批現成量表的 2 條(判法逐字照用,只把它讀的路徑 / 落檔夾換成複本):
  149 §5-9-13-1-a = acc_032_recheck_b03.seg10、150 §5-9-13-3 = seg11。
第 142 條 §5-9-9-9-d 清單標【要 Jim 裁】(驗收欄本身要 Jim 裁)⇒ 照判法第 8 步不跑。
其餘 7 條(141、143~148)在「查 · 已實作退回」沒有量表 ⇒ 照各條驗收方式欄逐字寫量表 j1NN(),
驗收欄每一個子項怎麼量寫在 docstring。量表讀的工具(_c955_fendui / _c956_qie / _c956_cross)一律讀
DC\\3_過程\\工具 那一份的【文字複本】(放 沙盒\\redrun\\b15\\mods),輸入改指:
  母體 C954 / 落檔 C955 / C956 = DC\\9_歸檔\\歷史實得_C編號 那一份(原路徑 3_過程 已搬走;版本線 HEAD 上 3_過程 那一份逐位元比對一併記);
  判準來源檔 = 4_參考\\_ARCHIVE\\20260906 那一份(原路徑 2_指令 已搬走);
  station.db = 5140 庫的唯讀線上複本(sqlite backup,mode=ro)拷進沙盒;產品碼 corpus = HEAD 的 git archive 樹複本。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b15.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import contextlib
import copy
import datetime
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

P, F, X = R.P, R.F, R.X
DC = R.DC
DCROOT = os.path.dirname(DC)
TOOLS = os.path.join(DC, '3_過程', '工具')
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
JIM_NOW = os.path.join(DC, '4_參考', '_ARCHIVE', '20260906', '01_IN_2026-09-04_說明文字判準改白名單.md')
BAKDIR = os.path.join(R.ROOT, 'flask_backend', 'data', 'auto_backup')
SPEC = R.SPEC
PY = sys.executable
REG = B3.REG
CACHE = {}


def box(*a):
    p = os.path.join(R.BOX, 'b15', *a)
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


def ctl(name, how, run_, idx):
    """對照組(紅向欄逐字要它【原樣 ⇒ 過】):指定子項 = 過 ⇒ 有效翻紅(證明判準不是永遠紅);不是 過 ⇒ 跑不了(基線本身不過)。"""
    if run_[0] is None:
        return R.cant(name, how, '對照組量測程式例外:%s' % run_[1])
    got = [run_[0][i][1] if i < len(run_[0]) else '沒有這一項' for i in idx]
    ok = all(g == P for g in got)
    return {'道': name, '造法': how, '造上去': '原樣', '指定子項': [i + 1 for i in idx],
            '判': R.OK if ok else R.CANT,
            '理由': ('對照組第 %s 子項 = %s(期望 過)' % ([i + 1 for i in idx], got)) if ok else
                    ('基線本身不過,對照組無從證明(第 %s 子項 = %s)' % ([i + 1 for i in idx], got)),
            '各子項 基線→破壞後': R.flips(run_, run_),
            '破壞後 指定子項實得': [run_[0][i][2][:500] for i in idx if i < len(run_[0])]}


def jload(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def jsave(p, d):
    R.wr(p, json.dumps(d, ensure_ascii=False, indent=1))
    return p


def hist_same(name):
    """9_歸檔 那一份與 DC 版本線 HEAD 上 3_過程 那一份是否逐位元相同。"""
    b = open(os.path.join(HIST, name), 'rb').read() if os.path.exists(os.path.join(HIST, name)) else None
    g = subprocess.run(['git', 'show', 'HEAD:DC/3_過程/' + name], cwd=DCROOT, capture_output=True)
    return b is not None and g.returncode == 0 and g.stdout == b


# ───────────── 沙盒輸入(本批共用;一趟建一次)─────────────
def db_copy():
    """5140 station.db 的唯讀線上複本(sqlite backup,來源 mode=ro)。"""
    if 'db' not in CACHE:
        p = box('station_ro.db')
        if os.path.exists(p):
            os.remove(p)
        src = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
        dst = sqlite3.connect(p)
        src.backup(dst)
        dst.close()
        src.close()
        CACHE['db'] = p
    return CACHE['db']


def prod_tree():
    if 'tree' not in CACHE:
        CACHE['tree'] = R.tree('b15_prod')
    return CACHE['tree']


def load_copy(src_name, tag, pairs=(), **glob):
    """DC\\3_過程\\工具\\<src_name> 的文字複本(可逐字替換,每一對 old 恰好 1 次)→ 以獨立模組載入,再把全域改指沙盒輸入。"""
    orig = R.rd(os.path.join(TOOLS, src_name))
    txt = orig
    for old, new in pairs:
        n = txt.count(old)
        if n != 1:
            raise AssertionError('破壞造不上去:%s 裡「%s」出現 %d 次' % (src_name, old[:60], n))
        txt = txt.replace(old, new)
    p = box('mods', '%s__%s.py' % (src_name[:-3], tag))
    R.wr(p, txt)
    sp = importlib.util.spec_from_file_location('b15_%s_%s' % (src_name[:-3].lstrip('_'), tag), p)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    for k, v in glob.items():
        setattr(m, k, v)
    m._b15_changed = (txt != orig)
    return m


def corpus_cached():
    if 'corpus' not in CACHE:
        m = load_copy('_c956_qie.py', 'corpus', PROD=prod_tree())
        CACHE['corpus'] = m.load_corpus()
    return CACHE['corpus']


def qie(tag, pairs=()):
    m = load_copy('_c956_qie.py', tag, pairs, SRC=os.path.join(HIST, 'C954_兩路字面對照.json'), JIM=JIM_NOW,
                  OUT=box('qie_%s.json' % tag), DB=db_copy(), PROD=prod_tree(), BAKDIR=BAKDIR)
    m.load_corpus = corpus_cached
    return m


def cutter(m):
    rule = m.read_rule()
    vals, _ = m.db_values()
    big, _ = m.load_corpus()
    return m.Cutter(rule, vals | m.bak_names(), big)


def qie_main(m):
    """跑 _c956_qie.main()(文字複本;stdout 收起來)→ (rc, 落檔路徑, stdout 尾巴)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            rc = m.main()
        except m.Bad as e:
            rc = 'Bad: %s' % e
    return rc, m.OUT, buf.getvalue()[-1500:]


# ───────────── 141 · SPEC §5-9-9-7(自寫量表;不開瀏覽器)─────────────
OPS = r'(=|＝|≤|<=|<|≦|≥|>=)'
RX_A = re.compile(r'【[★\s]*命中\s*' + OPS + r'\s*([0-9][0-9,]*)')
RX_B = re.compile(r'出口[^\n【]{0,20}?命中\s*' + OPS + r'\s*([0-9][0-9,]*)')


def j141(spec):
    """驗收(照抄原文):本節那一句出口與 5-9-4-2 第 2 條機械比字串逐字相同;且全庫掃不到任何一節把【命中 = 0】改寫成別的數 ⇒ 命中 0 處。
    ① 本節出口 = 5-9-9-7 程式碼區塊【同一句:【…】】括號裡那一段去掉 ★(強調記號);5-9-4-2 第 2 條 = 該節以「2.」開頭那一行,
       出口 = 最後一個逗號(半形或全形)之後那一段。兩段【逐字】比(不去空白、不比意思)。
    ② 全庫 = 10_SPEC.md 全文(「任何一節」= 規格的節);【把命中 = 0 改寫成別的數】= 【命中 <運算子> <數> 寫在 【 】 裡,
       或寫在「出口」之後 20 字內;運算子 = 以外的、或數 ≠ 0 的,一處算一處 ⇒ 要 0 處。"""
    s = R.rd(spec)
    b997 = REG.section_body(s, '5-9-9-7') or ''
    b942 = REG.section_body(s, '5-9-4-2') or ''
    m = re.search(r'同一句[:：]【(.*?)】', b997)
    e997 = m.group(1).replace('★', '') if m else None
    l2 = [ln for ln in b942.split('\n') if ln.startswith('2.')]
    e942 = re.split(r'[,，]', l2[0])[-1] if len(l2) == 1 else None
    out = {'① 本節出口與 5-9-4-2 第 2 條機械比字串逐字相同':
           (pf(e997 is not None and e942 is not None and e997 == e942),
            '本節出口 %r;5-9-4-2 第 2 條(%d 行以「2.」開頭)出口 %r;逐字相同 %s' % (e997, len(l2), e942, e997 == e942))}
    hits = []
    for i, ln in enumerate(s.split('\n'), 1):
        for rx in (RX_A, RX_B):
            for mm in rx.finditer(ln):
                op, val = mm.group(1), mm.group(2)
                if not (op in ('=', '＝') and val == '0'):
                    hits.append((i, mm.group(0)[:40]))
    hits = sorted(set(hits))
    out['② 全庫掃不到任何一節把【命中 = 0】改寫成別的數 ⇒ 命中 0 處'] = (pf(not hits), '10_SPEC %d 行;改寫成別的數 %d 處 %s' % (s.count('\n') + 1, len(hits), hits[:6]))
    return list(out.items())


def seg01():
    base = frun(j141, SPEC)
    out = []
    old = '同一句:【★命中 = 0】'
    if R.rd(SPEC).count(old) != 1:
        old = '同一句：【★命中 = 0】'
    for name, new, made in (('① 本節那一句出口改寬(命中 = 0 → 命中 ≤ 3)⇒ 與 5-9-4-2 第 2 條比字串不同 ⇒ 必紅', '命中 ≤ 3', '出口 → 命中 ≤ 3'),
                            ('① 判準去空白後比必須被抓到:本節出口只拿掉空白(命中 = 0 → 命中=0)⇒ 逐字比必紅', '命中=0', '出口 → 命中=0'),
                            ('① 判準改成【意思相同】必須被抓到:本節出口換成同義(命中 = 0 → 命中為 0)⇒ 逐字比必紅', '命中為 0', '出口 → 命中為 0')):
        p = R.spec_copy_sec('b15s01_%d' % len(out), r'5-9-9-7 ', old, old.replace('命中 = 0', new))
        out.append(dao_need(name, '10_SPEC 複本 5-9-9-7 那一句「%s」→「%s」' % (old, old.replace('命中 = 0', new)), base, frun(j141, p), [0], made,
                            (R.rd(p) != R.rd(SPEC), '複本與原檔不同:%s' % (R.rd(p) != R.rd(SPEC)))))
        cleanup(p)
    old2 = '2-1 的出口是【命中 = 0】'
    p = R.spec_copy('b15s01_x', old2, '2-1 的出口是【命中 ≤ 3】')
    br = frun(j141, p)
    ln2 = R.rd(SPEC)[:R.rd(SPEC).find(old2)].count('\n') + 1
    out.append(dao_need('② 在規格複本任一節把【命中 = 0】改寫成別的數(【命中 ≤ 3】)⇒ 全庫掃描命中 ≠ 0 ⇒ 必紅',
                        '10_SPEC 複本第 %d 行「%s」→「2-1 的出口是【命中 ≤ 3】」(不在 5-9-9-7 本節)' % (ln2, old2), base, br, [1], '【命中 ≤ 3】',
                        ('命中 ≤ 3' in R.rd(p), '複本含【命中 ≤ 3】:%s' % ('命中 ≤ 3' in R.rd(p)))))
    cleanup(p)
    p = box('spec_b15s01_ctl.md')
    shutil.copyfile(SPEC, p)
    out.append(ctl('③ 對照組:兩處都原樣(10_SPEC 逐位元複本)⇒ 字串相同、命中 0 ⇒ 過', '10_SPEC 逐位元複本', frun(j141, p), [0, 1]))
    cleanup(p)
    return out, '自寫量表 j141(①② 照驗收欄;10_SPEC 讀現行那一份,破壞只在沙盒複本)'


# ───────────── 142 · SPEC §5-9-9-9-d(【要 Jim 裁】,不跑)─────────────
def seg02():
    return [], ''


# ───────────── 143 · SPEC §5-9-10-1(自寫量表;不開瀏覽器)─────────────
def fendui_run(tag):
    """_c955_fendui.py 文字複本當場重跑(母體 = 9_歸檔 那一份 C954;落檔寫沙盒)→ (印出的六堆, 印出的合計, 母體, rc, 尾巴)。"""
    m = load_copy('_c955_fendui.py', tag, SRC=os.path.join(HIST, 'C954_兩路字面對照.json'), OUT=box('fendui_%s.json' % tag))
    buf = io.StringIO()
    rc = 0
    with contextlib.redirect_stdout(buf):
        try:
            m.main()
        except m.Bad as e:
            rc = 'Bad: %s' % e
    txt = buf.getvalue()
    heaps = {mm.group(1): int(mm.group(2)) for mm in re.finditer(r'(?m)^(\S+)\s+(\d+) 種', txt) if mm.group(1) != '母體'}
    mt = re.search(r'逐堆合計 (\d+) = 母體 (\d+)', txt)
    return heaps, (int(mt.group(1)), int(mt.group(2))) if mt else None, rc, txt[-600:]


def j143(landing, rerun):
    """驗收(照抄原文):_c955_fendui.py 印出的六堆數字 ＋ 逐堆合計 = 母體,落檔 C955_216種分堆.json。
    ① 當場重跑(文字複本,母體同一份 C954)印出六堆、印出的逐堆合計 = 母體;
    ② 落檔(本道給的那一份)在、六堆、逐堆種數加起來 = 母體種數 = 逐堆合計;
    ③ 落檔六堆數字 = 當場重跑印出的六堆數字(不同 ⇒ 落檔過期,不得當實得)。"""
    heaps, tot, rc, tail = rerun
    out = [('① _c955_fendui.py 當場重跑印出六堆數字 ＋ 逐堆合計 = 母體',
            (pf(rc == 0 and len(heaps) == 6 and tot is not None and tot[0] == tot[1] == sum(heaps.values())),
             'rc %s;印出 %s;印出的合計 / 母體 %s' % (rc, heaps, tot)))]
    d = jload(landing)
    if d is None:
        out.append(('② 落檔 C955_216種分堆.json 在、六堆、逐堆合計 = 母體', (F, '落檔不在:%s' % landing)))
        lh = {}
    else:
        lh = {k: v.get('種數') for k, v in (d.get('堆') or {}).items()}
        s = sum(x for x in lh.values() if isinstance(x, int))
        out.append(('② 落檔 C955_216種分堆.json 在、六堆、逐堆合計 = 母體',
                    (pf(len(lh) == 6 and s == d.get('母體種數') == d.get('逐堆合計')),
                     '落檔 %d 堆 %s;逐堆加總 %d;母體種數 %s;逐堆合計欄 %s' % (len(lh), lh, s, d.get('母體種數'), d.get('逐堆合計')))))
    diff = {k: (lh.get(k), heaps.get(k)) for k in set(lh) | set(heaps) if lh.get(k) != heaps.get(k)}
    out.append(('③ 落檔六堆數字 = 當場重跑印出的六堆數字', (pf(d is not None and bool(heaps) and not diff), '不同的堆(落檔, 重跑)%s' % (diff or '0 堆'))))
    return out


def seg03():
    src = os.path.join(HIST, 'C955_216種分堆.json')
    rr = fendui_run('base')
    base = frun(j143, src, rr)
    note = '落檔 = 9_歸檔 那一份(與版本線 HEAD 3_過程 那一份逐位元相同 %s);當場重跑 rc %s' % (hist_same('C955_216種分堆.json'), rr[2])
    out = []
    d0 = jload(src)

    def mut(tag, f):
        d = copy.deepcopy(d0)
        made = f(d)
        return jsave(box('c955_%s.json' % tag), d), made
    p, made = mut('plus1', lambda d: (d['堆']['F_其他'].__setitem__('種數', d['堆']['F_其他']['種數'] + 1), 'F_其他 種數 174 → %d' % d['堆']['F_其他']['種數'])[1])
    out.append(dao_need('① 在落檔複本任一堆數字改掉 1 ⇒ 逐堆合計 ≠ 母體 ⇒ 必紅', '落檔複本 F_其他 種數 +1', base, frun(j143, p, rr), [1], made,
                        (sum(v['種數'] for v in jload(p)['堆'].values()) != jload(p)['母體種數'], '複本逐堆加總 %d / 母體 %d' % (sum(v['種數'] for v in jload(p)['堆'].values()), jload(p)['母體種數']))))
    cleanup(p)
    p, made = mut('five', lambda d: (d['堆'].pop('E_待定義'), '拿掉 E_待定義 那一堆')[1])
    out.append(dao_need('② 拿掉一堆(六堆剩五堆)⇒ 必判不合', '落檔複本拿掉 E_待定義', base, frun(j143, p, rr), [1], made, (len(jload(p)['堆']) == 5, '複本 %d 堆' % len(jload(p)['堆']))))
    cleanup(p)

    def stale(d):
        d['堆']['A_開發用語_G67']['種數'] += 1
        d['堆']['F_其他']['種數'] -= 1
        return 'A_開發用語_G67 2 → 3、F_其他 174 → 173(合計仍 216)'
    p, made = mut('stale', stale)
    out.append(dao_need('③ 落檔數字與 _c955_fendui.py 當場重跑印出的六堆數字不同 ⇒ 必判落檔過期、不得當實得', '落檔複本兩堆一加一減(合計不變,只有【與重跑不同】成立)', base, frun(j143, p, rr), [2], made,
                        (sum(v['種數'] for v in jload(p)['堆'].values()) == 216, '複本逐堆加總 %d' % sum(v['種數'] for v in jload(p)['堆'].values()))))
    cleanup(p)
    p = box('c955_missing.json')
    cleanup(p)
    out.append(dao_need('④ 沒有落檔 C955_216種分堆.json ⇒ 必判不合', '量表指向一個不存在的落檔路徑', base, frun(j143, p, rr), [1], '落檔不在', (not os.path.exists(p), '路徑存在 %s' % os.path.exists(p))))
    return out, note


# ───────────── 144 · SPEC §5-9-11-1-a(自寫量表;不開瀏覽器)─────────────
def lits216():
    d = jload(os.path.join(HIST, 'C954_兩路字面對照.json'))
    s = set()
    for v in d.values():
        if isinstance(v, dict) and isinstance(v.get('字面'), list):
            s.update(v['字面'])
    return s


def j144(m, landing):
    """驗收(照抄原文):① mask('1999-12-31') 挖完不含任何數字 且 ⟦值⟧ → ⟦值⟧ 不被併成 ⟦值⟧;② 對照組①挑出來的那一句逐字印在落檔裡。
    ①-甲 用本道給的 _c956_qie 文字複本的 Cutter.mask('1999-12-31'),結果不含 [0-9];
    ①-乙 mask(v0 + ' → ' + v0)(v0 = 沙盒庫 model.model_key 第一個)⇒ ⟦值⟧ 恰好 2 個(沒被併);
    ② 落檔(本道給的那一份 C956_母體切法_實得)對照組【① 說明句】的「字面」是母體 216 種裡逐字找得到的一整句(不是摘要、不是行號)。"""
    cut = cutter(m)
    a = cut.mask('1999-12-31')
    out = [('①-甲 mask(1999-12-31) 挖完不含任何數字', (pf(not re.search(r'[0-9]', a)), '挖完 %r' % a.replace(m.SEP, m.MARK)))]
    try:
        v0 = m.one_model_key()       # 工具自己那一道護欄怎麼取 v0 就怎麼取(不另挑值)
    except m.Bad as e:
        v0, why = None, str(e)
    if v0 is None:
        out.append(('①-乙 ⟦值⟧ → ⟦值⟧ 不被併成 ⟦值⟧', (X, '量不到:工具取 v0 那一步 %s(沙盒庫 = 5140 唯讀複本)' % why)))
    else:
        b = cut.mask(v0 + ' → ' + v0)
        out.append(('①-乙 ⟦值⟧ → ⟦值⟧ 不被併成 ⟦值⟧', (pf(b.count(m.SEP) == 2), 'mask(%r) = %r(⟦值⟧ %d 個)' % (v0 + ' → ' + v0, b.replace(m.SEP, m.MARK), b.count(m.SEP)))))
    d = jload(landing) or {}
    c1 = [c for c in d.get('對照組') or [] if str(c.get('#', '')).startswith('①')]
    w = c1[0].get('字面') if c1 else None
    out.append(('② 對照組①挑出來的那一句逐字印在落檔裡', (pf(isinstance(w, str) and w in lits216()),
                                                     '落檔對照組① %d 筆;字面 %r;在母體 216 種裡逐字找得到 %s' % (len(c1), w, isinstance(w, str) and w in lits216()))))
    return out


NUMSTEP = '        out = NUM.sub(SEP, out)\n'
JOIN_OLD = "JOIN = re.compile(SEP + r'[ 　\\-/:：.,，]*' + SEP)"
PICK_OLD = ('        if (s in cut.big and cut.sent(s) and s.strip() not in cut.valset\n'
            '                and not HASNUM.search(s) and len(CJK.findall(s)) >= 4):\n')


def seg04():
    land = os.path.join(HIST, 'C956_母體切法_實得.json')
    m0 = qie('base')
    base = frun(j144, m0, land)
    out = []
    m1 = qie('nonum', [(NUMSTEP, '')])
    out.append(dao_need('① 在 mask 複本拿掉挖日期 / 數字那一步 ⇒ mask(1999-12-31) 挖完仍含數字 ⇒ 必紅', '_c956_qie 文字複本 mask() 拿掉「out = NUM.sub(SEP, out)」那一行',
                        base, frun(j144, m1, land), [0], '拿掉 NUM.sub', (m1._b15_changed, '複本與原檔不同 %s' % m1._b15_changed)))
    m2 = qie('join', [(JOIN_OLD, JOIN_OLD.replace(".,，]*'", ".,，→]*'"))])
    out.append(dao_need('① 把 ⟦值⟧ → ⟦值⟧ 併成 ⟦值⟧ ⇒ 必紅', '_c956_qie 文字複本分隔字元加「→」', base, frun(j144, m2, land), [1], 'JOIN 加 →', (m2._b15_changed, '複本與原檔不同 %s' % m2._b15_changed)))
    d0 = jload(land)
    for tag, val, name in (('drop', None, '② 在落檔複本拿掉對照組①挑出來的那一句 ⇒ 必判不合'),
                           ('sum', '一句說明句(長度 ≥ 8,取自母體;摘要)', '② 對照組①那一句改成摘要 ⇒ 人眼看不到拿哪一句當陽性 ⇒ 必判不合'),
                           ('line', 'ie_cell_detail.html 第 120 行', '② 對照組①那一句改成只寫行號 ⇒ 必判不合')):
        d = copy.deepcopy(d0)
        c1 = [c for c in d['對照組'] if c['#'].startswith('①')][0]
        if val is None:
            c1.pop('字面')
        else:
            c1['字面'] = val
        p = jsave(box('c956_%s.json' % tag), d)
        out.append(dao_need(name, '落檔複本對照組①「字面」' + ('拿掉' if val is None else '→ %r' % val), base, frun(j144, m0, p), [2], tag,
                            (jload(p) != d0, '複本與原檔不同 %s' % (jload(p) != d0))))
        cleanup(p)
    # ③ 對照組①挑到日期 ⇒ ①③ 一起不過:驗收欄 ①② 沒有量對照組①③ 過不過的子項 ⇒ 跑不了;另把挑法退回乙列之前那一版當場量一次記實得
    m3 = qie('pick', [(PICK_OLD, '        if (s in cut.big and cut.sent(s)):\n')])
    rc, outp, tail = qie_main(m3)
    if os.path.exists(outp):
        got = [(c['#'], c['字面'], c['實得'], c['過']) for c in (jload(outp) or {}).get('對照組', [])[:3]]
    else:
        c3 = cutter(m3)
        s1 = next((s for s in sorted(lits216()) if s in c3.big and c3.sent(s)), None)
        got = '整支沒跑完(%s);退回那一版挑法(整段在產品碼裡 ＋ 句型成立)挑到 %r,classify 判成 %s' % (
            tail.strip().split('\n')[-1][:120], s1, c3.classify(s1)['堆'] if s1 else None)
    d = R.cant('③ 對照組①挑到一個日期(例 2026-08-19)⇒ ①③ 必須一起不過', '_c956_qie 文字複本挑法退回乙列之前(只留【整段在產品碼裡 ＋ 句型成立】)',
               '驗收方式欄只有 ①(mask 兩件)② (那一句印在落檔)兩子項,沒有量【對照組①③ 過不過】的子項 ⇒ 紅向欄要翻的那一點驗收欄沒有;'
               '當場量的實得(rc %s):對照組 ①②③ = %s' % (rc, got))
    d['造上去'] = '挑法退回'
    out.append(d)
    return out, '_c956_qie 文字複本(輸入改指沙盒);落檔 = 9_歸檔 那一份 C956_母體切法_實得(與版本線 HEAD 3_過程 那一份逐位元相同 %s)' % hist_same('C956_母體切法_實得.json')


# ───────────── 145 · SPEC §5-9-11-3(自寫量表;不開瀏覽器)─────────────
def j145(landing):
    """驗收(照抄原文):落檔同時印【命中字面 N 種】與【命中樣板 M 種】,且 M ≤ N;並逐條印出那 M 個樣板的原文(不摘要)。
    落檔 = C956_母體切法_實得.json(本道給的那一份)。
    ① 「命中字面種數」「命中樣板種數」兩個數都在(整數);② M ≤ N;
    ③ 「命中樣板逐條」條數 = M,且逐條與【逐種裡 H_命中 那幾種的「樣板」相異集合】逐字相同(不摘要 = 字面對得上)。"""
    d = jload(landing) or {}
    n, mm = d.get('命中字面種數'), d.get('命中樣板種數')
    ok1 = isinstance(n, int) and isinstance(mm, int)
    out = [('① 落檔同時印【命中字面 N 種】與【命中樣板 M 種】', (pf(ok1), 'N = %r;M = %r' % (n, mm))),
           ('② M ≤ N', (pf(ok1 and mm <= n), 'M %r ≤ N %r:%s' % (mm, n, ok1 and mm <= n)))]
    lst = d.get('命中樣板逐條') or []
    want = sorted(set(r.get('樣板') for r in d.get('逐種') or [] if r.get('堆') == 'H_命中'))
    same = sorted(lst) == want
    out.append(('③ 逐條印出那 M 個樣板的原文(不摘要)', (pf(isinstance(mm, int) and len(lst) == mm and same),
                                                  '逐條 %d 條;M %r;與逐種重算的樣板集合(%d 種)逐字相同 %s;不同的 %s'
                                                  % (len(lst), mm, len(want), same, sorted(set(lst) ^ set(want))[:3]))))
    return out


def seg05():
    land = os.path.join(HIST, 'C956_母體切法_實得.json')
    base = frun(j145, land)
    d0 = jload(land)
    out = []

    def mut(tag, f, name, how, idx):
        d = copy.deepcopy(d0)
        made = f(d)
        p = jsave(box('c956_%s.json' % tag), d)
        out.append(dao_need(name, how, base, frun(j145, p), idx, made, (jload(p) != d0, '複本與原檔不同 %s' % (jload(p) != d0))))
        cleanup(p)
    mut('noN', lambda d: (d.pop('命中字面種數'), '拿掉命中字面種數')[1], '① 在落檔複本拿掉【命中字面 N 種】⇒ 必判不合', '落檔複本 pop 命中字面種數', [0])
    mut('noM', lambda d: (d.pop('命中樣板種數'), '拿掉命中樣板種數')[1], '① 在落檔複本拿掉【命中樣板 M 種】⇒ 必判不合', '落檔複本 pop 命中樣板種數', [0])
    mut('MgtN', lambda d: (d.__setitem__('命中樣板種數', d['命中字面種數'] + 1), '命中樣板種數 → %d(N + 1)' % (d0['命中字面種數'] + 1))[1],
        '② 讓 M > N(樣板多算)⇒ 必紅', '落檔複本 命中樣板種數 = 命中字面種數 + 1', [1])
    mut('drop1', lambda d: (d['命中樣板逐條'].pop(0), '拿掉第 1 條樣板原文 %r' % d0['命中樣板逐條'][0])[1],
        '③ 拿掉 M 個樣板任一個的原文 ⇒ 逐條印出的條數 ≠ M ⇒ 必判不合', '落檔複本 命中樣板逐條 拿掉第 1 條', [2])
    mut('sum1', lambda d: (d['命中樣板逐條'].__setitem__(1, '(摘要)Block 系列欄位來源未定'), '第 2 條原文 → 摘要')[1],
        '③ 把樣板原文改成摘要 ⇒ 字面對不上 ⇒ 必判不合', '落檔複本 命中樣板逐條 第 2 條換成一句摘要', [2])
    return out, '落檔 = 9_歸檔 那一份 C956_母體切法_實得(與版本線 HEAD 3_過程 那一份逐位元相同 %s)' % hist_same('C956_母體切法_實得.json')


# ───────────── 146 · SPEC §5-9-11-4(自寫量表;不開瀏覽器)─────────────
def strip_note(s):
    return re.split(r'[(（]', s or '', maxsplit=1)[0].strip()


def j146(landing):
    """驗收(照抄原文):五個對照組逐個印【該判成什麼 / 實得判成什麼 / 過或不過】,五之五才算數。
    落檔 = C956_母體切法_實得.json(本道給的那一份)的「對照組」。
    ① 五個都在(① ~ ⑤ 各一個);② 每一個三欄(該判成 / 實得 / 過)都印了(不缺、不空);
    ③ 【過或不過】欄與兩欄一致(過 ⇔ 該判成去掉括號註後 = 實得;寫【過】而兩欄不同 ⇒ 不合);
    ④ 五之五:五個都【過】且兩欄一致 ⇒ 才算數。"""
    d = jload(landing) or {}
    cs = d.get('對照組') or []
    tags = [str(c.get('#', ''))[:1] for c in cs]
    out = [('① 五個對照組都在', (pf(sorted(tags) == sorted('①②③④⑤')), '對照組 %d 個 %s' % (len(cs), tags)))]
    miss = [(c.get('#'), k) for c in cs for k in ('該判成', '實得', '過') if k not in c or c[k] in (None, '')]
    out.append(('② 每個對照組都印【該判成 / 實得 / 過或不過】三欄', (pf(bool(cs) and not miss), '缺欄 %s' % (miss or '0'))))
    bad = [(c.get('#'), c.get('該判成'), c.get('實得'), c.get('過')) for c in cs
           if '過' in c and bool(c['過']) != (strip_note(c.get('該判成')) == (c.get('實得') or '').strip())]
    out.append(('③ 【過或不過】欄與兩欄一致', (pf(bool(cs) and not bad), '不一致 %s' % (bad or '0'))))
    good = sum(1 for c in cs if c.get('過') is True and strip_note(c.get('該判成')) == (c.get('實得') or '').strip())
    out.append(('④ 五之五才算數', (pf(good == 5 and len(cs) == 5), '%d 之 %d(落檔自己寫的「對照組過」= %r)' % (good, len(cs), d.get('對照組過')))))
    return out


def seg06():
    land = os.path.join(HIST, 'C956_母體切法_實得.json')
    base = frun(j146, land)
    d0 = jload(land)
    out = []

    def mut(tag, f, name, how, idx):
        d = copy.deepcopy(d0)
        made = f(d)
        p = jsave(box('c956_%s.json' % tag), d)
        out.append(dao_need(name, how, base, frun(j146, p), idx, made, (jload(p) != d0, '複本與原檔不同 %s' % (jload(p) != d0))))
        cleanup(p)
    mut('drop4', lambda d: (d['對照組'].pop(3), '拿掉 ④ 來源不明')[1], '① 在落檔複本拿掉五個對照組任一個 ⇒ 只剩四個 ⇒ 必判不算數', '落檔複本 對照組 拿掉 ④', [0, 3])
    mut('nofield', lambda d: (d['對照組'][1].pop('實得'), '② 資料值 拿掉「實得」欄')[1], '② 任一個對照組拿掉【該判成 / 實得 / 過或不過】任一欄 ⇒ 必判不合', '落檔複本 ② 拿掉實得欄', [1])
    mut('lie', lambda d: (d['對照組'][4].__setitem__('實得', 'S_固定部分不成句'), '⑤ 實得 → S_固定部分不成句,過 欄仍寫 true')[1],
        '③【過或不過】欄寫【過】但兩欄不同 ⇒ 必須被抓到', '落檔複本 ⑤ 實得改成 S_固定部分不成句、過 欄不動', [2])
    # ③ 分類器複本動一處 ⇒ 重跑 ⇒ 該組不過、五之四 ⇒ 必判不算數(基線 = 同一支原樣重跑那一份)
    rc0, p0, t0 = qie_main(qie('ctl0'))
    rc1, p1, t1 = qie_main(qie('deadnum', [("NUM = re.compile(r'[0-9][0-9,.:：\\-/]*')", "NUM = re.compile(r'(?!x)x')   # redrun:數字正規式弄死")]))
    b2 = frun(j146, p0)
    out.append(dao_need('③ 在分類器複本動一處(數字正規式弄死)讓其中一個對照組實得 ≠ 該判成 ⇒ 該組不過、五之四 ⇒ 必判不算數',
                        '_c956_qie 文字複本 NUM 改成永遠不中的正規式;基線 = 同一支原樣當場重跑(rc %s)' % rc0, b2, frun(j146, p1), [3], 'NUM 弄死(重跑 rc %s)' % rc1,
                        (bool(jload(p1)) and any(not c['過'] for c in jload(p1)['對照組']), '重跑後對照組 %s' % [(c['#'], c['實得'], c['過']) for c in (jload(p1) or {}).get('對照組', [])])))
    return out, '落檔 = 9_歸檔 那一份 C956_母體切法_實得(與版本線 HEAD 3_過程 那一份逐位元相同 %s);③ 分類器那一道基線 = 原樣當場重跑' % hist_same('C956_母體切法_實得.json')


# ───────────── 147 · SPEC §5-9-11-5-a(自寫量表;不開瀏覽器)─────────────
def want_of(s):
    pile = re.search(r'(H_命中|D_純資料值|S_固定部分不成句)', s)
    w = re.search(r'來源\s*=\s*(★?來源未判定|產品碼寫死)', s)
    return (pile.group(1) if pile else None), (w.group(1).replace('★', '') if w else None)


def j147(cut, feed=None):
    """驗收(執行端補):把表中 ①~⑤ 五個字面逐一餵給分類器,判成要與「該判成」欄逐列相同
    (① H_命中 ＋ 來源 = 產品碼寫死;② D_純資料值;③ H_命中;④ H_命中 ＋ 來源 = 來源未判定;⑤ D_純資料值)。任一列不同 = 不過。
    表 = 現行 10_SPEC 5-9-11-5-a 那一張(字面取第 2 欄反引號裡、該判成取第 3 欄);分類器 = 本道給的 Cutter.classify;
    ①~⑤ 各一子項;第 6 子項 = 五列都餵到(餵的列數 = 表的列數 = 5)。"""
    rows = B3.rows_of(B3.sec('5-9-11-5-a'), 5)
    use = rows if feed is None else rows[:feed]
    out = []
    for r in rows:
        lit = re.findall(r'`([^`]+)`', r[1])
        pile, src = want_of(r[2])
        if r not in use:
            out.append(('%s 判成與該判成相同' % r[0][:4], (F, '這一列沒有餵給分類器')))
            continue
        rec = cut.classify(lit[0]) if lit else {}
        got_src = (rec.get('來源') or '').replace('★', '') or None
        ok = bool(lit) and rec.get('堆') == pile and (src is None or got_src == src)
        out.append(('%s 判成與該判成相同' % r[0][:4], (pf(ok), '字面 %r;該判成 %s%s;實得 %s ＋ 來源=%s' % (lit[0] if lit else None, pile, (' ＋ 來源=' + src) if src else '', rec.get('堆'), got_src))))
    out.append(('⑥ 五列都餵到', (pf(len(rows) == 5 and len(use) == 5), '表 %d 列;餵了 %d 列' % (len(rows), len(use)))))
    return out


SRC_LINE = "        rec['來源'] = '★來源未判定' if unknown else '產品碼寫死'\n"
UNK_LINE = '        unknown = [f for f in frags if f not in self.big]\n'
REC0 = "        rec = {'字面': s}\n"


def force(lit, upd):
    return [(REC0, REC0 + '        if s == %r:   # redrun\n            rec.update(%r)\n            return rec\n' % (lit, upd))]


def seg07():
    rows = B3.rows_of(B3.sec('5-9-11-5-a'), 5)
    lit = [re.findall(r'`([^`]+)`', r[1])[0] for r in rows]
    c0 = cutter(qie('base'))
    base = frun(j147, c0)
    out = []
    plan = [('① 把來源判定改成【來源未判定】⇒ ① 列不同 ⇒ 必紅', '_c956_qie 文字複本 classify() 來源那一行改成一律「★來源未判定」', [(SRC_LINE, "        rec['來源'] = '★來源未判定'\n")], 0),
            ('② 讓 ② 字面被判成 H_命中 ⇒ 必紅', '_c956_qie 文字複本 classify() 對 ② 那個字面回 H_命中', force(lit[1], {'堆': 'H_命中', '命中': True, '來源': '產品碼寫死'}), 1),
            ('③ 讓 ③ 字面被判成 D_純資料值 ⇒ 必紅', '_c956_qie 文字複本 classify() 對 ③ 那個字面回 D_純資料值', force(lit[2], {'堆': 'D_純資料值', '命中': False}), 2),
            ('④ 讓 ④ 的來源被判成【產品碼寫死】⇒ 必紅', '_c956_qie 文字複本 classify() 碎片查來源那一行改成一律查得到(unknown = [])', [(UNK_LINE, '        unknown = []   # redrun\n')], 3),
            ('⑤ 讓 ⑤ 字面被判成 H_命中 ⇒ 必紅', '_c956_qie 文字複本 classify() 對 ⑤ 那個字面回 H_命中', force(lit[4], {'堆': 'H_命中', '命中': True, '來源': '產品碼寫死'}), 4)]
    for i, (name, how, pairs, idx) in enumerate(plan):
        m = qie('row%d' % (i + 1), pairs)
        br = frun(j147, cutter(m))
        d = dao_need(name, how, base, br, [idx], '複本改了 %s' % m._b15_changed, (m._b15_changed, '複本與原檔不同 %s' % m._b15_changed))
        if br[0] is not None and d['判'] == R.OK:
            other = [k for k in range(5) if k != idx and br[0][k][1] != base[0][k][1]]
            if other:
                d['判'], d['理由'] = R.NOFLIP, '翻紅的不只是那一列:另外翻了第 %s 列(紅向欄要「正好是那一列」)' % [k + 1 for k in other]
        out.append(d)
    out.append(dao_need('五列只餵四列 ⇒ 必判不過', '量表複本只餵前 4 列', base, frun(j147, c0, 4), [5], '餵 4 列', (True, '餵 4 列')))
    return out, '分類器 = _c956_qie 文字複本 Cutter.classify(輸入改指沙盒);表 = 現行 10_SPEC 5-9-11-5-a'


# ───────────── 148 · SPEC §5-9-11-6(自寫量表;不開瀏覽器)─────────────
def cross_mod(tag, pairs=()):
    return load_copy('_c956_cross.py', tag, pairs, A=os.path.join(HIST, 'C955_216種分堆.json'), PROD=prod_tree())


def cross_fire(m):
    """兩份母體種數不同那一份(C956 複本少一種)餵給工具複本 ⇒ 回 (炸了沒, 訊息)。"""
    d = copy.deepcopy(jload(os.path.join(HIST, 'C956_母體切法_實得.json')))
    gone = d['逐種'].pop()
    m.B = jsave(box('c956_215.json'), d)
    m.OUT = box('cross_%s_out.json' % id(m))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            m.main()
            return False, '沒炸(main 正常結束);少放的那一種 %r' % gone['字面'][:40]
        except m.Bad as e:
            return True, str(e)


def j148(cross_json, fire):
    """驗收(照抄原文):上表逐格 = C956_交叉表_實得.json 的 交叉表;兩份母體種數相同(216)而對不起來就炸掉(工具自己 assert)。
    ① 10_SPEC 5-9-11-6 那張表(六列 × D / S / H / 合計)逐格 = 本道給的交叉表落檔(合計 = 三欄加總);
    ② 兩份母體種數相同 = 216(落檔「兩份母體種數」= 216,且 9_歸檔 那兩份 C955 / C956 各自撈出 216 種);
    ③ 對不起來就炸掉:把 C956 那一份少放一種(215)餵給 _c956_cross 工具(本道給的文字複本)⇒ 要炸,
       而且炸的是【兩份母體種數不同】那一道 assert(訊息含「兩份母體種數不同」;別處剛好炸不算)。"""
    rows = B3.rows_of(B3.sec('5-9-11-6'), 5)
    d = jload(cross_json) or {}
    tab = d.get('交叉表') or {}
    cols = ['D_純資料值', 'S_固定部分不成句', 'H_命中']
    bad = []
    for r in rows:
        k = r[0].strip('`* ')
        nums = [int(re.sub(r'[^0-9]', '', c) or -1) for c in r[1:5]]
        js = [tab.get(k, {}).get(c) for c in cols]
        if nums[:3] != js or nums[3] != sum(x for x in js if isinstance(x, int)):
            bad.append((k, nums, js))
    out = [('① 上表逐格 = C956_交叉表_實得.json 的 交叉表', (pf(len(rows) == 6 and len(tab) == 6 and not bad), '表 %d 列 · 落檔 %d 列;對不上 %s' % (len(rows), len(tab), bad or '0')))]
    a = jload(os.path.join(HIST, 'C955_216種分堆.json'))
    b = jload(os.path.join(HIST, 'C956_母體切法_實得.json'))
    na = len({x['字面'] for v in a['堆'].values() for x in v['字面']})
    nb = len({r['字面'] for r in b['逐種']})
    out.append(('② 兩份母體種數相同(216)', (pf(d.get('兩份母體種數') == 216 and na == nb == 216), '落檔兩份母體種數 %r;C955 撈出 %d · C956 撈出 %d' % (d.get('兩份母體種數'), na, nb))))
    ok, msg = fire
    out.append(('③ 對不起來就炸掉(工具自己 assert,炸的是種數那一道)', (pf(ok and '兩份母體種數不同' in msg), '炸了 %s;訊息 %r' % (ok, msg[:120]))))
    return out


ASSERT_OLD = '    if len(a955) != len(b956):\n        raise Bad('


def seg08():
    land = os.path.join(HIST, 'C956_交叉表_實得.json')
    f0 = cross_fire(cross_mod('base'))
    base = frun(j148, land, f0)
    out = []
    d = copy.deepcopy(jload(land))
    d['交叉表']['F_其他']['H_命中'] += 1
    p = jsave(box('c956x_plus1.json'), d)
    out.append(dao_need('① 在落檔複本 C956_交叉表_實得.json 的 交叉表 任一格改掉 1 ⇒ 上表逐格比對不上 ⇒ 必紅', '落檔複本 F_其他 × H_命中 155 → 156', base, frun(j148, p, f0), [0], 'F_其他 H_命中 +1',
                        (jload(p) != jload(land), '複本與原檔不同')))
    cleanup(p)
    out.append(ctl('② 讓兩份母體種數不同(C956 那一份少放一種 = 215)⇒ 工具自己的 assert 必須炸掉', 'C956_母體切法 複本少放最後一種,餵給 _c956_cross 文字複本(原樣)', base, [2]))
    m = cross_mod('noassert', [(ASSERT_OLD, '    if False:   # redrun:拿掉種數那一道 assert\n        raise Bad(')])
    f1 = cross_fire(m)
    out.append(dao_need('② 把工具裡那一道 assert 拿掉 ⇒ 對不起來卻沒炸(或炸在別處)⇒ 必判不合', '_c956_cross 文字複本「if len(a955) != len(b956)」那一道改成 if False', base, frun(j148, land, f1), [2],
                        '拿掉種數 assert;餵 215 種的結果 %s' % (f1,), (m._b15_changed, '複本與原檔不同 %s' % m._b15_changed)))
    return out, '落檔 = 9_歸檔 那一份 C956_交叉表_實得(與版本線 HEAD 3_過程 那一份逐位元相同 %s);工具 = _c956_cross 文字複本' % hist_same('C956_交叉表_實得.json')


# ───────────── 149 · SPEC §5-9-13-1-a(借 B3.seg10;不開瀏覽器)─────────────
def seg09():
    base = R.run(B3.seg10)
    out = []
    name = 'C953_白名單掃描_實得_c973.json'
    d0 = jload(os.path.join(HIST, name))
    rows = B3.rows_of(B3.sec('5-9-13-1-a'), 5)
    w0 = re.findall(r'`([^`]+)`', rows[0][1])[0]
    hit0 = [x for x in d0['命中字面'] if x['字面'] == w0 or ('…' in w0 and x['字面'].startswith(w0.split('…')[0].rstrip('、')))]
    for tag, how in (('drop', '拿掉表第 1 列那一句(%r)' % w0), ('char', '表第 1 列那一句改掉一字(第 1 字換成「X」)')):
        d = copy.deepcopy(d0)
        if tag == 'drop':
            d['命中字面'] = [x for x in d['命中字面'] if x not in hit0]
        else:
            for x in d['命中字面']:
                if x in hit0:
                    x['字面'] = 'X' + x['字面'][1:]
        hd = box('hist_%s' % tag)
        jsave(os.path.join(hd, name), d)
        with R.swap(B3, HIST=hd):
            br = R.run(B3.seg10)
        out.append(dao_need('① 在落檔字面表複本拿掉七列原文任一列、或改掉一字 ⇒ 逐字找不到 ⇒ 不是 7 之 7 ⇒ 必紅(%s)' % ('拿掉一列' if tag == 'drop' else '改掉一字'),
                            '落檔複本(9_歸檔 那一份 c973)命中字面 ' + how, base, br, [0], how, (len(hit0) == 1 and jload(os.path.join(hd, name)) != d0, '表第 1 列在落檔對到 %d 筆' % len(hit0))))
        cleanup(hd)
    out.append(need_base('② 把任一列的命中理由改掉(長度 ≥ 8 改成踩到字元,或反之)⇒ 機械重算與表上不同 ⇒ 必紅', '要先 ② 過', base, [1])
               or R.cant('②', '', '基線 ② 過了,本批沒有寫這一道(redrun_b15 沒寫)'))
    out.append(need_base('③ 把第 5 種那對括號改判成半形、算成踩到字元那一條 ⇒ 必判不合', '要先 ② 過(第 5 種括號判全形那一點在第 2 子項)', base, [1])
               or R.cant('③', '', '基線 ② 過了,本批沒有寫這一道(redrun_b15 沒寫)'))
    return out, '量表 = acc_032_recheck_b03.seg10 原樣;落檔字面表 = 9_歸檔 那一份 C953_白名單掃描_實得_c973(破壞在沙盒複本,HIST 改指)'


# ───────────── 150 · SPEC §5-9-13-3(借 B3.seg11;瀏覽器)─────────────
def probe():
    """一趟 redrun_b15_probe(落檔夾 b15\\probe\\<變體>);同 HEAD、rc=0 跑過就重用。"""
    if 'probe' in CACHE:
        return CACHE['probe']
    d = box('probe', 'x')[:-2]
    mk = os.path.join(d, '_redrun_done.json')
    h = R.head()
    m = jload(mk)
    if m and m.get('head') == h and m.get('rc') == 0:
        print('   probe → 重用(%s 那一趟,rc=0)' % m.get('at'), flush=True)
        CACHE['probe'] = (d, 0)
        return CACHE['probe']
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    t0 = datetime.datetime.now()
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_b15_probe.py'), d], env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=3600)
    R.wr(os.path.join(d, '_probe.log'), 'rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-15000:], r.stderr[-6000:]))
    print('   probe → rc=%s(%s 秒)' % (r.returncode, round((datetime.datetime.now() - t0).total_seconds())), flush=True)
    if r.returncode == 0:
        jsave(mk, {'head': h, 'rc': 0, 'at': datetime.datetime.now().isoformat(timespec='seconds')})
    CACHE['probe'] = (d, r.returncode)
    return CACHE['probe']


def seg10():
    d, rc = probe()
    if rc:
        raise RuntimeError('probe 沒跑成(rc=%s),log 在 %s' % (rc, d))
    with R.swap(B3, BOX=os.path.join(d, 'base')):
        base = R.run(B3.seg11)
    meta = jload(os.path.join(d, 'variants.json'))
    out = []
    for v, name, idx in (('anc', '① 把 data-c6="7" 放到祖先容器(不在直接父層)⇒ 仍被認 ⇒ 必紅(量表複本拿掉【只認直接父層】那一條)', [0]),
                         ('noc7', '② data-c7 寫一個 10_SPEC 查不到的節次 ⇒ 必紅(量表複本拿掉【data-c7 節次在允許清單】那一條)', [1]),
                         ('nobr', '③ 那一段放進半形或全形括號 ⇒ 必紅(量表複本拿掉【不含括號】那一條)', [2]),
                         ('nolist', '④ 量表不印【第 7 類排除掉的逐條原文】⇒ 必判不合', [3])):
        with R.swap(B3, BOX=os.path.join(d, v)):
            br = R.run(B3.seg11)
        mv = meta.get(v) or {}
        out.append(dao_need(name, mv.get('造法', ''), base, br, idx, mv.get('造上去', ''), (bool(mv.get('造上去了')), mv.get('造上去', ''))))
    return out, '量表 = acc_032_recheck_b03.seg11 原樣;各變體 = _c953_whitelist.JS_SCAN / walk 的沙盒複本(redrun_b15_probe;R1~R9 原樣、/bianche × admin 沙盒站)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False),
        6: (seg06, False), 7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, True)}

if __name__ == '__main__':
    try:
        rc = R.main(15, SEGS, sys.argv[1:])
    finally:
        if 'tree' in CACHE:
            R.rmtree(CACHE['tree'])
        if 'db' in CACHE and os.path.exists(CACHE['db']):
            os.remove(CACHE['db'])
    sys.exit(rc)
