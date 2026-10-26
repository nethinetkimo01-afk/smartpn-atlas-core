# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 7 批(第 61~70 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 13 批(acc_032_recheck_b13 i192 / i195;probe seed / api36)
與第 14 批(acc_032_recheck_b14 i196 / i197 / i200 / i201 / i202 / i204 / i206 / i207;probe api / gate6)。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹 / 量表 / 庫複本上**重新量**;第 14 批的 probe 經 tools\\redrun_pfunc2.py 另起行程
(它把 b14 模組與 P13 兩邊的落檔夾一起換,不寫回 `9_待刪\\032_recheck\\`)。
病下在:樹複本(產品碼)/ 量表複本(`3_過程\\工具\\` 那幾支拷到 `9_待刪\\redrun\\b07\\src_<tag>\\`)/ seed 庫複本 /
那一刻落檔與規格的記憶體內複本 / 產品 repo 的本機 clone(9_待刪,`36-11-7` ③ 動產品碼一位元那一道)。
第 5 批起的規矩:破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b07.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b13 as B13       # noqa: E402
import acc_032_recheck_b14 as B14       # noqa: E402

PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
SRC_TOOLS = os.path.join(R.DC, '3_過程', '工具')
# 第 13 / 14 批 probe 的 mk_tools 要的量表(PATCH 那幾支)+ 36-15 ④ ③ 檔名那一關 import 的 _c906_gate6
PROBE_TOOLS = ('cell_compare.py', 'c1016_yangben.py', '_c894_repro.py', '_c901_screen.py', '_c1014_qunceng_heji.py',
               '_c899_addrow.py', '_c898_pages.py', '_c1185_gate6.py', '_c958_scan.py', '_c906_gate6.py')
P13M, P14M = 'acc_032_recheck_b13_probe', 'acc_032_recheck_b14_probe'


def box(tag):
    return os.path.join(R.BOX, 'b07', tag)


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def stuck(name, why):
    return R.cant(name, '—', why)


def edit_f(*edits):
    """edits = (rel, old, new) 一處或多處。"""
    def m(t):
        made = [R.edit(os.path.join(t, rel), old, new) for rel, old, new in edits]
        return made[0] if len(made) == 1 else (' ⏎ '.join(x[0] for x in made)[:160], ' ⏎ '.join(x[1] for x in made)[:160])
    return m


def jl(d, name):
    p = os.path.join(d, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else {}


def run_probe(mod, fn, tag, mutate=None, extra=(), keep=False):
    """HEAD 樹複本(mutate 過)上另起一個行程跑 probe(經 redrun_pfunc2);同一趟同一 tag 只跑一次。回 (落檔夾, 造上去, rc)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b07_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    if not keep:
        cleanup(t)
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def dao_need(name, how, base, broken, idx, made, need=None):
    """need = (狀態出現了沒, 實得);沒出現 ⇒ 跑不了(判法第 3 步)。"""
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:原句改上去了,但紅向欄要的那個狀態沒出現 —— %s' % str(need[1])[:300])
        d['造上去'] = made
        return d
    return R.dao(name, how, base, broken, idx, made)


def jrun(mod, fn, **sw):
    """判定函式(回 [{項, 結果, got}])在換過全域的模組上跑,包成 R.run 吃的形狀。"""
    with R.swap(mod, **sw):
        return R.run(lambda: ([(x['項'], x['結果'], x['got']) for x in fn()], ''))


def tools_copy(tag, edits=(), names=PROBE_TOOLS):
    """量表原檔拷一份(copy2,保留修改時間)到 9_待刪\\redrun\\b07\\src_<tag>\\,在受測的那一支上改;回 (夾, 造上去)。"""
    d = box('src_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for f in names:
        shutil.copy2(os.path.join(SRC_TOOLS, f), os.path.join(d, f))
    made = [R.edit(os.path.join(d, f), a, b) for f, a, b in edits]
    return d, (made[0] if made else '原樣')


# ───────────── seed 基線(第 13 批 probe seg_seed;第 14 批 probe 要的 state 也從這裡來)─────────────
def seed_extra(src_tools=None, srv_src=None):
    ex = [lambda d, t: 'STATE=' + os.path.join(d, 'b13_state.json'), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')]
    if src_tools:
        ex.append('SRC_TOOLS=' + src_tools)
    if srv_src:
        ex.append('SRV_SRC=' + srv_src)
    return ex


def seed_base():
    return run_probe(P13M, 'seg_seed', 'seed_base', extra=seed_extra())


def state_for(d, t, seed_db=None):
    """那一趟用的 state:seed 基線那一份,root 換成這一趟的樹(seed_db 可換成改過的庫複本)。"""
    sb, _, _ = seed_base()
    s = json.load(io.open(os.path.join(sb, 'b13_state.json'), encoding='utf-8'))
    s['root'] = t
    if seed_db:
        s['seed_db'] = seed_db
    p = os.path.join(d, 'b13_state.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(s, ensure_ascii=False))
    return 'STATE=' + p


def probe2(mod, fn, tag, mutate=None, src_tools=None, seed_db=None):
    ex = [lambda d, t: state_for(d, t, seed_db), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')]
    if src_tools:
        ex.append('SRC_TOOLS=' + src_tools)
    return run_probe(mod, fn, tag, mutate=mutate, extra=ex)


def api(tag, mutate=None, src_tools=None, seed_db=None):
    d, made, rc = probe2(P14M, 'seg_api', 'api_' + tag, mutate, src_tools, seed_db)
    return d, made, jl(d, 'b14_api.json')


def gate6(tag, mutate=None, src_tools=None):
    d, made, rc = probe2(P14M, 'seg_gate6', 'g6_' + tag, mutate, src_tools)
    return d, made, jl(d, 'b14_gate6.json')


def api36(tag, src_tools=None):
    d, made, rc = probe2(P13M, 'seg_api36', 'a36_' + tag, None, src_tools)
    return d, made, jl(d, 'b13_api36.json')


def seedj():
    return jl(seed_base()[0], 'b13_seed.json')


def b14(fn, **sw):
    """第 14 批判定:API / G6 / SEED 預設換成本批基線那幾趟的落檔(呼叫端給的優先)。"""
    sw.setdefault('API', api('base')[2])
    sw.setdefault('SEED', seedj())
    if fn in (B14.i200,):
        sw.setdefault('G6', gate6('base')[2])
    return jrun(B14, fn, **sw)


def fake_dc(tag, rel, old, new, count=1):
    """假的 DC 根:只放 rel 那一份文件的複本並改一處(判定函式拿 DC 全域拼路徑);回 (根, 造上去)。"""
    root = box('dc_' + tag)
    if os.path.isdir(root):
        R.rmtree(root)
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p))
    shutil.copy2(os.path.join(R.DC, rel), p)
    return root, R.edit(p, old, new, count)


# ───────────── 61 · 36-11-7(換一顆樣本當場咬出來;B13.i192)─────────────
MEOLR = ('MODEL_EOLR = (60, 120)\n', 'MODEL_EOLR = (60, 120, 190)\n')
NOSTOP = ('cell_compare.py', "    if post_act_sent == 0:\n        raise Bad('★【post 實際人數】一格都沒送出去",
          "    if False:\n        raise Bad('★【post 實際人數】一格都沒送出去")


def clone_with_0908():
    """產品 repo 的本機 clone(9_待刪)+ 一個動 database.py 一位元、日期 2026-09-08 的 commit;回 (clone, 造上去)。"""
    c = box('clone_0908')
    if os.path.isdir(c):
        R.rmtree(c)
    os.makedirs(os.path.dirname(c), exist_ok=True)

    def g(*a, env=None, inp=None):
        r = subprocess.run(['git'] + list(a), cwd=c if os.path.isdir(c) else R.ROOT, capture_output=True, env=env, input=inp)
        if r.returncode != 0:
            raise AssertionError('破壞造不上去:git %s → %s' % (' '.join(a[:3]), r.stderr.decode('utf-8', 'replace')[-300:]))
        return r.stdout.decode('utf-8', 'replace').strip()
    g('clone', '--local', '--no-checkout', '--quiet', R.ROOT, c)
    src = subprocess.run(['git', 'show', 'HEAD:' + DB], cwd=c, capture_output=True).stdout
    i = src.index(b'MODEL_EOLR = (60, 120)')
    new = src[:i] + b'MODEL_EOLR = (60, 121)' + src[i + len(b'MODEL_EOLR = (60, 120)'):]
    assert len(new) == len(src) and new != src
    blob = g('hash-object', '-w', '--stdin', inp=new)
    g('read-tree', 'HEAD')
    g('update-index', '--cacheinfo', '100644,%s,%s' % (blob, DB))
    tree = g('write-tree')
    env = dict(os.environ, GIT_AUTHOR_NAME='redrun', GIT_AUTHOR_EMAIL='redrun@local', GIT_COMMITTER_NAME='redrun',
               GIT_COMMITTER_EMAIL='redrun@local', GIT_AUTHOR_DATE='2026-09-08T10:00:00+07:00', GIT_COMMITTER_DATE='2026-09-08T10:00:00+07:00')
    cm = g('commit-tree', tree, '-p', 'HEAD', '-m', 'redrun b07 36-11-7 ③:產品碼一位元', env=env)
    g('update-ref', 'refs/heads/redrun_b07_0908', cm)
    return c, ('MODEL_EOLR = (60, 120)(clone 的 HEAD)', 'commit %s(2026-09-08)MODEL_EOLR = (60, 121),database.py 一個位元組' % cm[:10])


def seg01():
    sb = seedj()
    base = jrun(B13, B13.i192, SEED=sb)
    out = []
    # ① coerce_model_eolr() 准的那一組值多准一個
    d, made, rc = run_probe(P13M, 'seg_seed', 'seed_meolr', mutate=edit_f((DB,) + MEOLR), extra=seed_extra())
    S1 = jl(d, 'b13_seed.json')
    pre = (((S1.get('36-11-7 前(第一刀之前)') or {}).get('第二次') or {}).get('seed落檔') or {})
    nstf = sum(1 for x in pre.get('refused') or [] if '60／120' in str((x.get('resp') or {}).get('error', '')))
    db1 = B13.DB.replace(*MEOLR)
    out.append(dao_need('① coerce_model_eolr() 准的那一組值多准一個(MODEL_EOLR 加 190)⇒ 被拒前後數字那一格',
                        'HEAD 樹複本 database.py MODEL_EOLR 改 (60, 120, 190);沙盒站重灌 seed(probe seed 原樣)+ 量表讀到的 database.py(記憶體內)同改',
                        base, jrun(B13, B13.i192, SEED=S1, DB=db1), [0], made,
                        (bool(pre) and nstf == 0, '【前】那一份寫成功 %s / 被拒 %d(STF 段「60／120」被拒 %d)' % (pre.get('wrote'), len(pre.get('refused') or []), nstf))))
    # ② post實際人數送出格數為 0 卻不停
    st, made = tools_copy('nostop', (NOSTOP,))
    d, _, rc = run_probe(P13M, 'seg_seed', 'seed_nostop', extra=seed_extra(src_tools=st))
    S2 = jl(d, 'b13_seed.json')
    pp = ((S2.get('36-11-7 第二刀之前的放行條件') or {}).get('run') or {})
    out.append(dao_need('② post實際人數送出格數為 0 ⇒ 必須當場停;拿掉那一道停 ⇒ 繼續跑',
                        '`3_過程\\工具\\cell_compare.py` 複本(9_待刪)把【post 實際人數一格都沒送出去 ⇒ Bad】那一句改成永不成立;probe seed 原樣用它跑',
                        base, jrun(B13, B13.i192, SEED=S2), [1], made,
                        (pp.get('rc') == 0, '放行條件換回第二刀之前那一趟 rc = %s' % pp.get('rc'))))
    cleanup(st)
    # ③ 該圈產品碼動一位元
    c, made = clone_with_0908()
    og = B13.git
    out.append(R.dao('③ 動產品碼一位元(2026-09-08 那一圈多一個 commit)⇒ numstat 0 位元那一格',
                     '產品 repo 的本機 clone(9_待刪)加一個 2026-09-08 的 commit,database.py 改一個位元組;量表的 git 指到那一份 clone',
                     base, jrun(B13, B13.i192, SEED=sb, git=lambda *a, cwd=None: og(*a, cwd=c)), [2], made))
    cleanup(c)
    out.append(stuck('① 只印改完那一格、沒印寫成功 / 被拒兩個數字 ⇒ 必判證不出被擋過', '病在量表落檔 ⇒ 本道沒造'))
    out.append(stuck('③ 拿掉對照組只留量表 ⇒ 必判分不出站不認與量表自己濾掉', '病在量表走法 ⇒ 本道沒造'))
    return out, '基線 = probe seed 在 HEAD 樹複本 + 5140 庫複本上重灌(本批 seed 基線那一趟)+ 產品 repo 原樣'


# ───────────── 62 · 36-12-5(母體要機械枚舉;B13.i195)─────────────
MUDI1 = ('_c1014_qunceng_heji.py', "    gs = sqall('select g.*, m.model_key from model_ie_process_group g'\n               ' join model m on m.id=g.model_id order by g.id')",
         "    gs = sqall('select g.*, m.model_key from model_ie_process_group g'\n               ' join model m on m.id=g.model_id order by g.id limit 1')")
SPECB = ('_c1014_qunceng_heji.py', "    s = io.open(SPEC, encoding='utf-8', newline='').read()\n    i, j = s.index('### 36-12-5'), s.index('### 36-12-6')\n    return set(",
         "    return set(r['id'] for r in sqall('select id from model_ie_process_group'))\n    s = io.open(SPEC, encoding='utf-8', newline='').read()\n    i, j = s.index('### 36-12-5'), s.index('### 36-12-6')\n    return set(")


def seg02():
    sb = seedj()
    A0 = api36('base')[2]
    base = jrun(B13, B13.i195, API36=A0, SEED=sb)
    out = []
    st, made = tools_copy('mudi1', (MUDI1,))
    A1 = api36('mudi1', src_tools=st)[2]
    x = A1.get('36-12-5') or {}
    out.append(dao_need('① 母體寫死成一顆(不從 model_ie_process_group 全庫現撈)',
                        '`_c1014_qunceng_heji.py` 複本(9_待刪)mudi() 那一句加 limit 1;probe api36 原樣用它跑、判定讀的量表碼也指這一份',
                        base, jrun(B13, B13.i195, API36=A1, SEED=sb, TOOLS=st), [0], made,
                        (x.get('工具現數 群數(全庫機械枚舉)') == 1 and (x.get('直接 COUNT(*)') or 0) > 1, '工具現數 %s / 直接 COUNT(*) %s' % (x.get('工具現數 群數(全庫機械枚舉)'), x.get('直接 COUNT(*)')))))
    cleanup(st)
    L = copy.deepcopy(B13.JA('C1014_群層合計_實得.json'))
    gone = (L.get('實得') or {}).pop('@14', None)
    arc = box('arc_1014')
    os.makedirs(arc, exist_ok=True)
    io.open(os.path.join(arc, 'C1014_群層合計_實得.json'), 'w', encoding='utf-8').write(json.dumps(L, ensure_ascii=False))
    out.append(dao_need('② 少了 C914-FILL 那兩個群其中一個(@14)的實得',
                        '那一刻落檔 C1014_群層合計_實得.json 複本(9_待刪)拿掉「實得」裡 @14 那一份;判定讀的封存夾指那一份',
                        base, jrun(B13, B13.i195, API36=A0, SEED=sb, ARC=arc), [1], '實得 @14 拿掉', (gone is not None, '@14 原本在:%s' % (gone is not None))))
    cleanup(arc)
    st, made = tools_copy('specb', (SPECB,))
    A3 = api36('specb', src_tools=st)[2]
    x = A3.get('36-12-5') or {}
    out.append(dao_need('③ 規格那張表改讀工具現數同一個來源 ⇒ 新開一個群也不會叫',
                        '`_c1014_qunceng_heji.py` 複本(9_待刪)spec_biao() 開頭改成回 model_ie_process_group 全表 id;probe api36 原樣用它跑',
                        base, jrun(B13, B13.i195, API36=A3, SEED=sb), [2], made,
                        (x.get('M1 判') is True, 'M1 判 = %s(規格那張表 %s 群)' % (x.get('M1 判'), len(x.get('規格那張表') or [])))))
    cleanup(st)
    out.append(stuck('① 沒印列數 ⇒ 必判不合', '病在量表落檔 ⇒ 本道沒造'))
    out.append(stuck('② 只有一份落檔 ⇒ 必判沒逐顆跑', '與上面拿掉 @14 那一道同一個判點(實得逐顆),病在量表落檔 ⇒ 另造不出不同的一道'))
    return out, '基線 = probe api36(seed 基線那一顆庫 + HEAD 樹複本 + 量表原樣複本)+ 那一刻落檔原樣'


# ───────────── 63 · 36-12-6(結構決定的母體 0;B14.i196)─────────────
NOREJ = ('_c1014_qunceng_heji.py', "        raise Bad('★36-12-6 條二:", "        print('★36-12-6 條二:")


def seg03():
    base = b14(B14.i196)
    out = []
    L = copy.deepcopy(B14.L1014)
    a = [x for x in L['量不到'] if x['條'] == 'A2@14']
    L['量不到'] = [x for x in L['量不到'] if x['條'] != 'A2@14']
    L['判準'].append(dict(a[0], 過=True) if a else {'條': 'A2@14', '過': True})
    out.append(dao_need('① 未入群道數 = 0 那一顆(@14)的乙那半條記成【合】', '那一刻落檔 C1014 的記憶體內複本:A2@14 從量不到搬進判準、記過',
                        base, b14(B14.i196, L1014=L), [0], 'A2@14 量不到 → 判準 過', (bool(a), 'A2@14 原本在量不到:%s' % bool(a))))
    st, made = tools_copy('norej', (NOREJ,), names=('_c1014_qunceng_heji.py',))
    out.append(R.dao('② 整份母體每顆未入群道數都是 0 時不整趟拒絕(照跑)', '`_c1014_qunceng_heji.py` 複本(9_待刪)那一句 raise Bad 改成 print;判定讀的量表碼指這一份',
                     base, b14(B14.i196, TOOLS=st), [1], made))
    cleanup(st)
    L = copy.deepcopy(B14.L1014)
    hit = [x for x in L['判準'] if x['條'] == 'B2@14']
    for x in hit:
        x['過'] = False
    out.append(dao_need('③ 其中一顆(@14)選別度那兩條其中一條(B2)翻不動', '那一刻落檔 C1014 的記憶體內複本:B2@14 記不過',
                        base, b14(B14.i196, L1014=L), [2], 'B2@14 過 → 不過', (bool(hit), 'B2@14 在:%s' % bool(hit))))
    out.append(stuck('③ 結構決定的 0 與尺死了合成一格記 ⇒ 必判不合', '判定把量不到另一格當前提讀(①那一道已讓它記成合),合成一格要改量表落檔格式 ⇒ 本道沒造'))
    return out, '基線 = 那一刻落檔原樣 + 量表原樣 + 本批 api 基線(5140 複本 + seed 基線那一顆庫)'


# ───────────── 64 · 36-12-7(把母體收緊;B14.i197)─────────────
RA_CONST = ('_c1014_qunceng_heji.py', "'select p.seq, ra.row_id, ra.eolr, ra.actual_operators'", "'select p.seq, ra.row_id, ra.eolr, 0 as actual_operators'")


def seg04():
    base = b14(B14.i197)
    out = []
    L = copy.deepcopy(B14.L1014)
    n0 = len(L['判準'])
    L['判準'] = [x for x in L['判準'] if x['條'] != 'F2@14']
    out.append(dao_need('① 只撈一張表(@14 那一顆少了 F2 model_ie_row_actual 那一組)', '那一刻落檔 C1014 的記憶體內複本:判準拿掉 F2@14',
                        base, b14(B14.i197, L1014=L), [0], 'F2@14 拿掉', (len(L['判準']) == n0 - 1, '判準 %d → %d 條' % (n0, len(L['判準'])))))
    L = copy.deepcopy(B14.L1014)
    f = [x for x in L['判準'] if x['條'] == 'F2@41']
    if f and isinstance(f[0].get('實得'), dict) and isinstance(f[0]['實得'].get('開場逐格'), list):
        f[0]['實得']['開場逐格'] = [{'結果': '相同'} for _ in f[0]['實得']['開場逐格']]
        ok = True
    else:
        ok = False
    out.append(dao_need('② 落檔只印【相同】、沒逐格印字面', '那一刻落檔 C1014 的記憶體內複本:F2@41 開場逐格每一格換成只寫「相同」',
                        base, b14(B14.i197, L1014=L), [1], 'F2@41 開場逐格 → 相同', (ok, 'F2@41 開場逐格是逐格清單:%s' % ok)))
    st, made = tools_copy('raconst', (RA_CONST,))
    _, _, A = api('raconst', src_tools=st)
    r = A.get('36-12-7 ③ 真的動一格') or {}
    out.append(dao_need('③ 那一側真的動一格卻不翻(第二張表只撈鍵、值一律當常數)',
                        '`_c1014_qunceng_heji.py` 複本(9_待刪)zone_row_actual() 的 actual_operators 改成常數 0;probe api 原樣用它跑',
                        base, b14(B14.i197, API=A), [2], made,
                        (r.get('F2 條件(ra1 == ra0)動之後') is True, '動之後 F2 條件 = %s(顆 %s)' % (r.get('F2 條件(ra1 == ra0)動之後'), str(r.get('顆'))[:30]))))
    cleanup(st)
    return out, '基線 = 那一刻落檔原樣 + 本批 api 基線(量表原樣複本)'


# ───────────── 65 · 36-15(出口數字 + 紅向活性 + 被測支 0 位元;B14.i200)─────────────
INS_BREAK = ("    return _ie_write_result(db.insert_model_ie_row_after(\n        model_id, d.get('eolr')",
             "    return _ie_write_result({'ok': True}) if True else _ie_write_result(db.insert_model_ie_row_after(\n        model_id, d.get('eolr')")
NROWS = ('_c899_addrow.py', "    m['合計'] = {'條數': len(rows),", "    m['合計'] = {'條數': len(rows) - 1,")
BOK = ('_c899_addrow.py', "    b_ok = (len(m['新增_重整後']['畫面列']) == n0 + 1\n",
       "    b_ok = (len(m['新增_重整後']['畫面列']) == n0 + 1 and len(m.get('刪除_重整後', {}).get('畫面列', [])) >= 0\n")
GLOBW = ('_c906_gate6.py', "'C899_新增與刪除_實得_*.json'", "'C899_新增與刪*_實得_*.json'")
I200_TOOLS = ('_c899_addrow.py', '_c762_g9.py', '_c1185_spec.py', '_c1185_gate6_out.json', '_c1185_spec2.py')


def seg05():
    base = b14(B14.i200)
    out = []
    _, made, G = gate6('insbreak', mutate=edit_f((APP,) + INS_BREAK))
    tot = ((G.get('_c1185_gate6_out') or {}).get('合計') or {})
    out.append(dao_need('一 把新增那一刀真的弄壞(插入 API 回 ok 卻沒插)⇒ A 組必須翻紅', 'HEAD 樹複本 app.py 插入那一支直接回 ok、不呼叫 insert;沙盒站 + 真瀏覽器跑 probe gate6 原樣',
                        base, b14(B14.i200, G6=G), [0], made,
                        ((tot.get('★不合') or 0) > 0, '第 6 關合計 %s;tail %s' % (tot, str((G.get('_c1185_gate6') or {}).get('tail'))[-200:]))))
    st, made = tools_copy('nrows', (NROWS,))
    _, _, G = gate6('nrows', src_tools=st)
    tail = str((G.get('_c1185_gate6') or {}).get('tail'))
    out.append(dao_need('一 合計.條數變小', '`_c899_addrow.py` 複本(9_待刪)條數少算 1;probe gate6 原樣用它跑',
                        base, b14(B14.i200, G6=G), [0], made, ('< 13' in tail, 'gate6 tail 有「< 13」:%s' % ('< 13' in tail))))
    cleanup(st)
    st, made = tools_copy('bok', (BOK,), names=I200_TOOLS)
    out.append(R.dao('二 b_ok 那一行多讀 A3 / A4 以外的一格', '`_c899_addrow.py` 複本(9_待刪,同夾其餘四件 copy2 保留修改時間)b_ok 多讀刪除那一段;判定讀的量表夾指這一份',
                     base, b14(B14.i200, TOOLS=st), [1], made))
    cleanup(st)
    his = box('his_nog')
    os.makedirs(his, exist_ok=True)
    shutil.copy2(os.path.join(B14.HIS, 'C1185_紅向_那把新尺_20260926.json'), his)
    out.append(R.dao('二 C1185_六關那兩關_現量 撈不到', '9_歸檔\\歷史實得_C編號 的複本夾(9_待刪)只放紅向那一份、不放六關那兩關現量;判定讀的歸檔夾指這一份',
                     base, b14(B14.i200, HIS=his), [1], '六關那兩關現量 不在'))
    cleanup(his)
    st, made = tools_copy('globw', (GLOBW,))
    _, _, G = gate6('globw', src_tools=st)
    rv = (G.get('36-15 ④ ③ 檔名打錯') or {}).get('名字打錯') or {}
    out.append(dao_need('四 ③ 落檔名打錯一字卻變成過(glob 放寬)', '`_c906_gate6.py` 複本(9_待刪)第 6 關的 glob 放寬到「新增與刪*」;probe gate6 原樣用它跑',
                        base, b14(B14.i200, G6=G), [3], made, (rv.get('第 6 關狀態') == '過', '名字打錯那一份第 6 關 = %s' % rv.get('第 6 關狀態'))))
    cleanup(st)
    dc, made = fake_dc('nog291', os.path.join('3_過程', '07_GAP.md'), '## `G-291`', '## `G-29x`')
    out.append(R.dao('五 ① 把 G-291 從未解清單拿掉', '07_GAP.md 複本(9_待刪)G-291 標題改號;判定讀的 DC 根指這一份',
                     base, b14(B14.i200, DC=dc), [4], made))
    cleanup(dc)
    for nm, why in (('三 只靠讀碼、沒有弄壞新增那一刀的實得 ⇒ 必判活性沒證', '病在報告寫法 ⇒ 本道沒造(弄壞那一刀上面有跑)'),
                    ('四 ① 被測支複本在跑的中途動一位元 ⇒ sha 前後相同那一格', '跑前跑後兩次 sha 都在同一支 probe 裡量,要在中途動檔得改 probe ⇒ 本道沒造'),
                    ('四 ① 只寫【沒改】⇒ 必判不合', '病在量表落檔 ⇒ 本道沒造'), ('四 ② 只印換之後一個值、或把 JS_ROWS 寫回磁碟', '病在量表(包裝支)寫法 ⇒ 本道沒造'),
                    ('五 ① 沒跑卻沒記【本圈 0 趟】', '病在報告寫法 ⇒ 本道沒造'), ('五 ② 現數欄數與條文 18 只印一格', '病在報告寫法 ⇒ 本道沒造'),
                    ('五 ③ 實得那一格先寫上去、同圈沒真的跑', '病在報告時序 ⇒ 本道沒造')):
        out.append(stuck(nm, why))
    return out, '基線 = probe gate6(seed 基線那一顆庫 + HEAD 樹複本 + 量表原樣複本,真瀏覽器)+ 歸檔 / 07_GAP 原樣'


# ───────────── 66 · 37-1(兩層各自叫什麼;B14.i201)─────────────
def ob_db(tag, sql):
    """seed 基線那一顆庫 → 9_待刪\\redrun\\b07\\db\\<tag>.db,跑一句改 ob_header;回 (路徑, 改到列數)。"""
    sb, _, _ = seed_base()
    s = json.load(io.open(os.path.join(sb, 'b13_state.json'), encoding='utf-8'))
    d = box('db')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, tag + '.db')
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    a = sqlite3.connect('file:%s?mode=ro' % s['seed_db'].replace('\\', '/'), uri=True)
    c = sqlite3.connect(p)
    a.backup(c)
    a.close()
    n = c.execute(sql).rowcount
    c.commit()
    c.close()
    return p, n


def seg06():
    base = b14(B14.i201)
    out = []
    db1 = B14.DB.replace('ROW_EOLR_DEFAULT', 'MODEL_EOLR_DEFAULT').replace('row_eolr', 'eolr')
    out.append(R.dao('① 製程層那個欄名改成與 Model 層同名(row_eolr → eolr、ROW_EOLR_DEFAULT → MODEL_EOLR_DEFAULT)',
                     '量表讀到的 HEAD database.py(記憶體內)兩個製程層字面全換', base, b14(B14.i201, DB=db1), [0], '記憶體內改'))
    p, n = ob_db('ob190', "UPDATE ob_header SET eolr=190 WHERE rowid=(SELECT MIN(rowid) FROM ob_header)")
    _, _, A = api('ob190', seed_db=p)
    o = A.get('37-1 ② ob_header.eolr') or {}
    out.append(dao_need('② ob_header.eolr 寫進一個 60、120 以外的值(190)', 'seed 基線那一顆庫的複本(9_待刪)ob_header 一列 eolr 改 190;probe api 原樣用它當沙盒站的庫',
                        base, b14(B14.i201, API=A), [1], 'ob_header eolr=190 一列(改到 %d 列)' % n, (190 in (o.get('值域') or []), '值域 %s' % o.get('值域'))))
    try:
        p, n = ob_db('obdrop', 'ALTER TABLE ob_header DROP COLUMN eolr')
        _, _, A = api('obdrop', seed_db=p)
        o = A.get('37-1 ② ob_header.eolr') or {}
        out.append(dao_need('② 拿掉 ob_header.eolr 那一欄', 'seed 基線那一顆庫的複本(9_待刪)ALTER TABLE ob_header DROP COLUMN eolr;probe api 原樣用它當沙盒站的庫',
                            base, b14(B14.i201, API=A), [1], 'DROP COLUMN eolr', (o.get('欄在') is False, '欄在 = %s' % o.get('欄在'))))
    except sqlite3.Error as e:
        out.append(stuck('② 拿掉 ob_header.eolr 那一欄', '破壞造不上去:%s: %s' % (type(e).__name__, e)))
    dc, made = fake_dc('nobt16', os.path.join('1_規格', '02_確認結果.md'), 'BT-16', 'BT-1x', count=rdcount(os.path.join(R.DC, '1_規格', '02_確認結果.md'), 'BT-16'))
    out.append(R.dao('③ 拿掉 BT-16 那一條', '02_確認結果.md 複本(9_待刪)BT-16 全部改號;判定讀的 DC 根指這一份', base, b14(B14.i201, DC=dc), [2], made))
    cleanup(dc)
    sp = B14.SP + '\n\n## 37-99 redrun\n\nEOLR 兩層共用一個欄位名 eolr。\n'
    out.append(R.dao('③ 加一節寫成【兩層共用一個欄位名】', '量表讀到的 10_SPEC(記憶體內)文末加一節「EOLR 兩層共用一個欄位名」', base, b14(B14.i201, SP=sp), [2], '記憶體內改'))
    out.append(stuck('① 只撈一個字面 ⇒ 必判不合', '病在量表讀法 ⇒ 本道沒造'))
    return out, '基線 = 本批 api 基線(seed 基線那一顆庫 + HEAD 樹複本)+ HEAD 產品碼 / 規格 / 02_確認結果 原樣'


def rdcount(p, s):
    return R.rd(p).count(s)


# ───────────── 67 / 68 · 37-8-2 / 37-8-4(拒收要擋得住;B14.i202 / i204)─────────────
G_OPEN = ("    if e not in MODEL_EOLR:\n        raise IeInputError(\n            'EOLR 版本只有", "    if False:\n        raise IeInputError(\n            'EOLR 版本只有")
G_MSG = ("            'EOLR 版本只有 %s（實得 %s）' % ('／'.join(str(x) for x in MODEL_EOLR), e),",
         "            'EOLR 版本只有 %s' % ('／'.join(str(x) for x in MODEL_EOLR),),")
G_SIL = ("    if e not in MODEL_EOLR:\n        raise IeInputError(\n            'EOLR 版本只有", "    if e not in MODEL_EOLR:\n        return MODEL_EOLR[0]\n        raise IeInputError(\n            'EOLR 版本只有")
G_ALL = ("    if e not in MODEL_EOLR:\n        raise IeInputError(\n            'EOLR 版本只有", "    if True:\n        raise IeInputError(\n            'EOLR 版本只有")
G_BATCH = ("    if e not in MODEL_EOLR:\n        raise IeInputError(\n            'EOLR 版本只有",
           "    if e not in MODEL_EOLR and 'save_model_ie_rows' not in [f.function for f in __import__('inspect').stack()]:\n        raise IeInputError(\n            'EOLR 版本只有")
G_STF = ('STF_EOLR = 190.0\n', 'STF_EOLR = 191.0\n')


def w(A, e, path):
    return (((A.get('37-8-4 寫入') or {}).get(str(e)) or {}).get(path) or {})


def seg07():
    base = b14(B14.i202)
    out = []
    _, made, A = api('gopen', mutate=edit_f((DB,) + G_OPEN))
    out.append(dao_need('① 餵 190(與 999)⇒ 存進去了', 'HEAD 樹複本 coerce_model_eolr() 那一道擋改成永不成立;probe api 原樣',
                        base, b14(B14.i202, API=A), [0], made, (w(A, 190, '單筆 PUT ie_row').get('ok') is True, '190 單筆 %s' % w(A, 190, '單筆 PUT ie_row'))))
    _, made, A = api('gmsg', mutate=edit_f((DB,) + G_MSG))
    out.append(dao_need('① 擋了但訊息沒印出實得那個值', 'HEAD 樹複本 coerce_model_eolr() 訊息拿掉「實得 %s」;probe api 原樣',
                        base, b14(B14.i202, API=A), [0], made,
                        (w(A, 999, '單筆 PUT ie_row').get('ok') is False and w(A, 999, '單筆 PUT ie_row').get('訊息含實得值') is False, '999 單筆 %s' % w(A, 999, '單筆 PUT ie_row'))))
    _, made, A = api('gsil', mutate=edit_f((DB,) + G_SIL))
    s = A.get('37-8-2 ② 那一道 model_ie_row_actual(前 / 999 與 190 被擋之後 / 對照組寫完)') or {}
    out.append(dao_need('② 寫入口把不合法的值靜默改成 60 存進去', 'HEAD 樹複本 coerce_model_eolr() 不在名單時回 MODEL_EOLR[0](60);probe api 原樣',
                        base, b14(B14.i202, API=A), [1], made, (s.get('前') != s.get('999 與 190 被擋之後'), '前 %s → 被擋之後 %s' % (s.get('前'), s.get('999 與 190 被擋之後')))))
    db1 = B14.DB.replace('ROW_EOLR_DEFAULT = 190.0', 'ROW_EOLR_DEFAULT = 190.5')
    out.append(R.dao('③ 動 ROW_EOLR_DEFAULT 一位元', '量表讀到的 HEAD database.py(記憶體內)ROW_EOLR_DEFAULT = 190.5', base, b14(B14.i202, DB=db1), [2], '記憶體內改'))
    db2 = B14.DB.replace(*G_STF)
    out.append(R.dao('③ 動 STF_EOLR 一位元', '量表讀到的 HEAD database.py(記憶體內)STF_EOLR = 191.0', base, b14(B14.i202, DB=db2), [2], '記憶體內改'))
    return out, '基線 = 本批 api 基線(seed 基線那一顆庫 + HEAD 樹複本)+ HEAD 產品碼原樣'


def seg08():
    base = b14(B14.i204)
    out = []
    _, made, A = api('gopen', mutate=edit_f((DB,) + G_OPEN))
    nn = lambda A, v: sum(((((A.get('37-8-4 前後 eolr=999 / 190 列數') or {}).get('後') or {}).get(str(v)) or {}).values()))   # noqa: E731
    out.append(dao_need('1 拿掉寫入口對 eolr 的擋 ⇒ 送 999 存得進去', 'HEAD 樹複本 coerce_model_eolr() 那一道擋改成永不成立;probe api 原樣',
                        base, b14(B14.i204, API=A), [0], made, (nn(A, 999) > 0, 'eolr=999 列數 %d' % nn(A, 999))))
    out.append(dao_need('2 同上送 190 ⇒ 列數比改之前多', '同上一趟', base, b14(B14.i204, API=A), [1], made, (nn(A, 190) > nn(api('base')[2], 190), 'eolr=190 列數 基線 %d / 這一趟 %d' % (nn(api('base')[2], 190), nn(A, 190)))))
    _, made, A = api('gall', mutate=edit_f((DB,) + G_ALL))
    out.append(dao_need('3 擋改成連 60 / 120 也擋 ⇒ 對照組存不進去', 'HEAD 樹複本 coerce_model_eolr() 一律擋;probe api 原樣',
                        base, b14(B14.i204, API=A), [2], made, (w(A, 60, '單筆 PUT ie_row').get('ok') is False, '60 單筆 %s' % w(A, 60, '單筆 PUT ie_row'))))
    _, made, A = api('gstf', mutate=edit_f((DB,) + G_STF))
    pr = A.get('37-8-4 #4 製程層') or {}
    out.append(dao_need('4 mp_divisor(*, stf) 不再 = 3600 ÷ 190', 'HEAD 樹複本 STF_EOLR = 191.0;probe api 原樣',
                        base, b14(B14.i204, API=A), [3], made, (pr.get('STF_EOLR') == 191.0, 'STF_EOLR %s、mp_divisor %s' % (pr.get('STF_EOLR'), pr.get('mp_divisor(120,stf)')))))
    _, made, A = api('gbatch', mutate=edit_f((DB,) + G_BATCH))
    out.append(dao_need('5 只在單筆 PUT 擋、整批 POST 不擋', 'HEAD 樹複本 coerce_model_eolr() 呼叫堆疊裡有 save_model_ie_rows 就放行;probe api 原樣',
                        base, b14(B14.i204, API=A), [4], made,
                        (w(A, 999, '整批 POST ie_rows').get('ok') is True and w(A, 999, '單筆 PUT ie_row').get('ok') is False,
                         '999 單筆 %s / 整批 %s' % (w(A, 999, '單筆 PUT ie_row').get('http'), w(A, 999, '整批 POST ie_rows').get('http')))))
    _, made, A = api('gmsg', mutate=edit_f((DB,) + G_MSG))
    out.append(dao_need('6 擋了但訊息不帶實得那個值', 'HEAD 樹複本 coerce_model_eolr() 訊息拿掉「實得 %s」;probe api 原樣',
                        base, b14(B14.i204, API=A), [5], made, (w(A, 999, '單筆 PUT ie_row').get('訊息含實得值') is False, '999 單筆 %s' % w(A, 999, '單筆 PUT ie_row'))))
    out.append(stuck('7 讓量測那一趟寫到真庫路徑 ⇒ 真庫 sha256 那一格', '要寫 5140 真庫(判法第 3 步與 031 第四項第 3 點:不碰 5140 真庫)⇒ 量不到'))
    return out, '基線 = 本批 api 基線(seed 基線那一顆庫 + HEAD 樹複本)'


# ───────────── 69 · 38-3-1-b #2(B14.i206)─────────────
ADD_SUB = ('\ndef zone_rollup(rows, eolr, segment, zone, groups=None):\n',
           '\ndef get_ie_zone_subtotal(*a, **k):\n    return None\n\n\ndef zone_rollup(rows, eolr, segment, zone, groups=None):\n')
CONV95 = ('    if p == 0.0:\n        return None\n    return float(model_eolr) / p\n', '    if p == 0.0:\n        return None\n    return float(STF_EOLR) / p\n')
RND = ('_c913_duizhao.py', '    return (SAME if CC.same(e, a) else DIFF), e, a', '    return (SAME if round(e, 6) == round(a, 6) else DIFF), e, a')
SEEDG = ('_c913_duizhao.py', '    # ★母體 0 ⇒ ★★不記成過,★留給 5-6 的涵蓋檢查照實報缺席\n',
         '    # ★母體 0 ⇒ ★★不記成過,★留給 5-6 的涵蓋檢查照實報缺席\n    _REDRUN_SEED = "INSERT INTO model_ie_process_group(model_id, stage_id, segment, zone, seqs) VALUES (?, ?, ?, ?, ?)"\n')
NOABS = ('_c913_duizhao.py', '    # ★母體 0 ⇒ ★★不記成過,★留給 5-6 的涵蓋檢查照實報缺席\n', '')


def seg09():
    base = b14(B14.i206)
    out = []
    t = R.tree('b07_addsub')
    made = R.edit(os.path.join(t, DB), *ADD_SUB)
    out.append(R.dao('① 產品樹複本加一支 get_ie_zone_subtotal', 'HEAD 樹複本 database.py 加一支 get_ie_zone_subtotal;判定掃的產品樹根指這一份',
                     base, b14(B14.i206, ROOT=t), [0], made))
    cleanup(t)
    _, made, A = api('conv95', mutate=edit_f((DB,) + CONV95))
    e = A.get('38-4 例') or {}
    out.append(dao_need('② 總 MP 直接加 95 不換算', 'HEAD 樹複本 mp_converted() 改成 STF_EOLR ÷ PPH(= 回該製程 MP 95);probe api 原樣',
                        base, b14(B14.i206, API=A), [1], made, (e.get('mp_converted(120, pph)') == 95.0, 'mp_converted(120, pph) = %s' % e.get('mp_converted(120, pph)'))))
    for tag, nm, ed, idx in (('rnd', '③ 比對前先 round(…, 6)', RND, [2]), ('seedg', '④ 為了涵蓋數先在庫裡種合併群', SEEDG, [3]),
                             ('noabs', '④ 母體 0 卻沒記缺席(那一句拿掉)', NOABS, [3])):
        st, made = tools_copy(tag, (ed,), names=('_c913_duizhao.py',))
        out.append(R.dao(nm, '`_c913_duizhao.py` 複本(9_待刪)改一處;判定讀的量表夾指這一份', base, b14(B14.i206, TOOLS=st), idx, made))
        cleanup(st)
    out.append(stuck('② mp_pph() / mp_converted() 自己重寫而不是原封取出', '病在量表寫法 ⇒ 本道沒造'))
    out.append(stuck('③ 分區小計差一個 1e-6 量級 ⇒ 完整精度比對那一格', '本條驗收(i206 ③)只讀對照表那一支的比法、沒有跑比對那一趟 ⇒ 差 1e-6 的那一格量不到'))
    return out, '基線 = 本批 api 基線 + HEAD 產品樹 + `_c913_duizhao.py` 原樣'


# ───────────── 70 · 39-2(原文照留 + 本節補一句;B14.i207)─────────────
NOGRP = ('                roll = zone_rollup(zrows, k[1], k[2], z,\n                                   groups=_gmap.get((k[0], k[1], k[2], z)))\n',
         '                roll = zone_rollup(zrows, k[1], k[2], z)\n')
IGN = ('    grouped_seqs = set()\n    group_sum = 0.0\n    has_group = False\n    for g in (groups or []):\n',
       '    grouped_seqs = set()\n    group_sum = 0.0\n    has_group = False\n    for g in ([] if True else (groups or [])):\n')
CACHEG = ('    grouped_seqs = set()\n    group_sum = 0.0\n    has_group = False\n    for g in (groups or []):\n',
          '    if groups is None:\n        groups = _REDRUN_GC.get((segment, zone))\n    else:\n        _REDRUN_GC[(segment, zone)] = groups\n'
          '    grouped_seqs = set()\n    group_sum = 0.0\n    has_group = False\n    for g in (groups or []):\n')
CACHEG0 = ('\ndef zone_rollup(rows, eolr, segment, zone, groups=None):\n', '\n_REDRUN_GC = {}\n\n\ndef zone_rollup(rows, eolr, segment, zone, groups=None):\n')
Q1 = '同群組小計【只計一次】(讀 ie_process_group.headcount);未入群的照自己的'


def seg10():
    base = b14(B14.i207)
    out = []
    sp = B14.SP
    i3 = sp.index('\n## 3-4 ')
    j3 = sp.index('\n## ', i3 + 5)
    blk = sp[i3:j3]
    n = blk.count(Q1)
    sp1 = sp[:i3] + blk.replace(Q1, Q1.replace('只計一次', '只計二次'), 1) + sp[j3:]
    out.append(dao_need('① 規格複本把 3-4 那一句改一個字', '量表讀到的 10_SPEC(記憶體內)3-4 那一節「只計一次」改「只計二次」',
                        base, b14(B14.i207, SP=sp1), [0], '只計一次 → 只計二次', (n >= 1, '3-4 節內那一句 %d 處' % n)))
    _, made, A = api('nogrp', mutate=edit_f((DB,) + NOGRP))
    db1 = B14.DB.replace(*NOGRP) if B14.DB.count(NOGRP[0]) == 1 else B14.DB.replace(NOGRP[0].replace('\n', '\r\n'), NOGRP[1].replace('\n', '\r\n'))
    out.append(dao_need('② 總表那一條畫分區小計的路少帶 groups=', 'HEAD 樹複本 list_ie_models 那一處 zone_rollup 拿掉 groups=;probe api 原樣、判定讀的產品碼(記憶體內)同改',
                        base, b14(B14.i207, API=A, DB=db1), [1], made, (db1 != B14.DB, '記憶體內那一處換上去了:%s' % (db1 != B14.DB))))
    _, made, A = api('ign', mutate=edit_f((DB,) + IGN))
    r = A.get('39-2 反面') or {}
    out.append(dao_need('② 反面餵 groups=None 那一格不翻(zone_rollup 一律不看 groups)', 'HEAD 樹複本 zone_rollup() 迴圈一律走空清單;probe api 原樣',
                        base, b14(B14.i207, API=A), [1], made,
                        ((r.get('原樣') or {}).get('zone_actual') == (r.get('groups=None') or {}).get('zone_actual'), '原樣 %s / groups=None %s' % (r.get('原樣'), r.get('groups=None')))))
    _, made, A = api('cacheg', mutate=edit_f((DB,) + CACHEG0, (DB,) + CACHEG))
    r = A.get('39-2 反面') or {}
    gn = (r.get('groups=None') or {}).get('zone_actual')
    zz = r.get('逐道 actual_operators 直加(C-103 之前的口徑)')
    out.append(dao_need('③ 少帶參數時仍然折抵(zone_rollup 記住上一次的群,少帶時拿來用)', 'HEAD 樹複本 zone_rollup() 加一個模組層快取;probe api 原樣',
                        base, b14(B14.i207, API=A), [2], made,
                        (gn is not None and zz is not None and abs(gn - zz) > 1e-9, 'groups=None %s / 逐道直加 %s' % (gn, zz))))
    out.append(stuck('① 摘要改寫 ⇒ 與錨上逐字比', '與上面改一個字那一道同一個判點(逐字比),病在報告寫法 ⇒ 另造不出不同的一道'))
    out.append(stuck('③ 只看有沒有丟例外 ⇒ 必判不合', '病在量表判準 ⇒ 本道沒造'))
    return out, '基線 = 本批 api 基線(seed 基線那一顆庫 + HEAD 樹複本 + 真合併群)+ HEAD 規格 / 產品碼原樣'


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, True), 4: (seg04, True), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, True), 8: (seg08, True), 9: (seg09, True), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(7, SEGS, sys.argv[1:]))
