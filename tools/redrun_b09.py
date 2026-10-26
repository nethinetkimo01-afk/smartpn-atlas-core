# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 9 批(第 81~90 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 17 批(i247 / i248 / i250 / i252 / i255;probe uiA / uiR / uiV / q2 / api6)、
第 18 批(i260 / i261 / i270;probe ui / upd)、第 19 批(第 276 / 277 條;probe base / api / ui / ui_d)。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹 / 包複本 / 更新包複本上**重新量**,經 tools\\redrun_pfunc2.py 另起行程
(落檔夾、狀態檔一起換;第 18 批 upd 的 PACKS / UNC_BASE、第 19 批 base 的 PACK_A2 也一起換)。
第 19 批判定那一支(acc_032_recheck_b19.py)是模組層級腳本、import 就會刪掉重寫第 19 批結果檔 ⇒ 不 import,
第 276 / 277 條那兩段判定逐字照抄成 j276() / j277()。
第 5 批起的規矩:破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
同一趟量測(同一個 tag、同一個產品碼版本)落檔完成就記 `_redrun_done.json`,下一次(含被砍之後下一輪)直接重用,不重量。
用法:python tools\\redrun_b09.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
import hashlib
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
import acc_032_recheck_b17 as B17       # noqa: E402
import acc_032_recheck_b18 as B18       # noqa: E402
import acc_032_recheck_b18_probe as P18  # noqa: E402

PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
ED = 'ie_model_edit.html'
LS = 'ie_list.html'
I18N = 'atlas_i18n.js'
P13M, P17M, P18M, P19M = ('acc_032_recheck_b13_probe', 'acc_032_recheck_b17_probe', 'acc_032_recheck_b18_probe',
                          'acc_032_recheck_b19_probe')
RECHECK_BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
PACKS = os.path.join(R.DC, '5_產出', '更新包')
PACK_A2 = os.path.join(PACKS, '129上線_複製這個_20261019_包A2', '安裝包_20261019_2f8c39c_包A最小包')
BAT = '第一次上線_雙擊這個.bat'


def box(tag):
    return os.path.join(R.BOX, 'b09', tag)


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


def append_f(rel, add):
    def m(t):
        p = os.path.join(t, rel)
        s = R.rd(p)
        R.wr(p, s + add)
        assert R.rd(p) != s
        return ('(文末)', add.strip()[:160])
    return m


def jl(d, name):
    p = os.path.join(d, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else {}


def run_probe(mod, fn, tag, mutate=None, extra=()):
    """HEAD 樹複本(mutate 過)上另起一個行程跑 probe(經 redrun_pfunc2);同一 tag 同一產品碼版本只跑一次(落檔完成就記號,下次重用)。
    回 (落檔夾, 造上去, rc)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    mk = os.path.join(d, '_redrun_done.json')
    h = R.head()
    if os.path.exists(mk):
        m = json.load(io.open(mk, encoding='utf-8'))
        if m.get('head') == h and m.get('rc') == 0:
            made = m['made'] if isinstance(m['made'], str) else tuple(m['made'])
            print('   probe %s %s %s → 重用(%s 那一趟,rc=0)' % (mod[-9:], fn, tag, m.get('at')), flush=True)
            CACHE[tag] = (d, made, 0)
            return CACHE[tag]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b09_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    cleanup(t)
    if r.returncode == 0:
        import datetime
        io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': 0, 'made': made, 'mod': mod, 'fn': fn,
                                                             'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False))
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def dao_need(name, how, base, broken, idx, made, need=None):
    """need = (狀態出現了沒, 實得);沒出現 ⇒ 跑不了(判法第 3 步)。"""
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:原句改上去了,但紅向欄要的那個狀態沒出現 —— %s' % str(need[1])[:300])
        d['造上去'] = made
        return d
    d = R.dao(name, how, base, broken, idx, made)
    if need is not None:
        d['狀態出現'] = str(need[1])[:300]
    return d


def jrun(mod, fn, **sw):
    """判定函式(回 [{項, 結果, got}])在換過全域的模組上跑,包成 R.run 吃的形狀。"""
    # got 有的是 dict(例 i252 ③),R.dao 要切片 ⇒ 一律轉字串(第 9 批第 1 趟第 4 段實得 KeyError: slice)
    with R.swap(mod, **sw):
        return R.run(lambda: ([(x['項'], x['結果'], x['got'] if isinstance(x['got'], str) else json.dumps(x['got'], ensure_ascii=False))
                               for x in fn()], ''))


def frun(fn, *a):
    """自己照抄的判定(回 [(項, 結果, got)])包成 R.run 吃的形狀。"""
    return R.run(lambda: (fn(*a), ''))


# ───────────── seed 基線(第 13 批 probe seg_seed;第 17~19 批 probe 要的 state 從這裡來)─────────────
def seed_base():
    ex = [lambda d, t: 'STATE=' + os.path.join(d, 'b13_state.json'), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')]
    return run_probe(P13M, 'seg_seed', 'seed_base', extra=ex)


def seed_state():
    sb = seed_base()[0]
    return json.load(io.open(os.path.join(sb, 'b13_state.json'), encoding='utf-8'))


def state_for(d, t):
    """那一趟用的 state:seed 基線那一份,root 換成這一趟的樹。"""
    s = seed_state()
    s['root'] = t
    p = os.path.join(d, 'b13_state.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(s, ensure_ascii=False))
    return 'STATE=' + p


def probe2(mod, fn, out, tag, mutate=None, more=()):
    ex = [lambda d, t: state_for(d, t), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')] + list(more)
    d, made, rc = run_probe(mod, fn, tag, mutate=mutate, extra=ex)
    return d, made, jl(d, out)


def uiA(tag, m=None):
    return probe2(P17M, 'seg_uiA', 'b17_uiA.json', 'uiA_' + tag, m)


def uiR(tag, m=None):
    return probe2(P17M, 'seg_uiR', 'b17_uiR.json', 'uiR_' + tag, m)


def uiV(tag, m=None):
    return probe2(P17M, 'seg_uiV', 'b17_uiV.json', 'uiV_' + tag, m)


def q2(tag, m=None):
    return probe2(P17M, 'seg_q2', 'b17_q2.json', 'q2_' + tag, m)


def api6(tag, m=None):
    return probe2(P17M, 'seg_api6', 'b17_api6.json', 'api6_' + tag, m)


def ui18(tag, m=None):
    return probe2(P18M, 'seg_ui', 'b18_ui.json', 'ui18_' + tag, m)


def upd18(tag, packs):
    """seg_upd 從 ROOT 拷程式(不吃樹複本)、從 PACKS 拿 first_boot.py;更新來源走本機迴路 UNC = 這一趟的落檔夾。"""
    more = ['PACKS=' + packs, lambda d, t: 'UNC_BASE=' + '\\\\127.0.0.1\\D$' + d[2:]]
    return probe2(P18M, 'seg_upd', 'b18_upd.json', 'upd18_' + tag, None, more)


def base19(tag, pack):
    """第 19 批 seg_base:讀 BOX 下的 b18_upd.json(第 18 批那一刻落檔)⇒ 拷一份進這一趟的落檔夾;包 A2 指包複本。"""
    def put_b18(d, t):
        shutil.copy2(os.path.join(RECHECK_BOX, 'b18_upd.json'), os.path.join(d, 'b18_upd.json'))
        return 'REDRUN_B18UPD=' + os.path.join(d, 'b18_upd.json')
    return probe2(P19M, 'seg_base', 'b19_base.json', 'base19_' + tag, None, [put_b18, 'PACK_A2=' + pack])


def api19(tag, m=None):
    return probe2(P19M, 'seg_api', 'b19_api.json', 'api19_' + tag, m)


def ui19(tag, m=None):
    return probe2(P19M, 'seg_ui', 'b19_ui.json', 'ui19_' + tag, m)


def uid19(tag, m=None):
    return probe2(P19M, 'seg_ui_d', 'b19_ui_d.json', 'uid19_' + tag, m)


def sp_sec(sp, head, nxt, old, new, count=1):
    """規格(記憶體內)只在 head 那一節(到 nxt 為止)把 old 換成 new;節內恰好 count 次。"""
    i = sp.index(head)
    j = sp.index(nxt, i + len(head))
    blk = sp[i:j]
    n = blk.count(old)
    if n != count:
        raise AssertionError('破壞造不上去:節「%s」裡「%s」出現 %d 次(要 %d 次)' % (head, old[:60], n, count))
    return sp[:i] + blk.replace(old, new) + sp[j:]


def sp_drop(sp, head, nxt, startswith):
    """規格(記憶體內)head 那一節(到 nxt 為止)裡以 startswith 開頭的那一整行刪掉(恰好 1 行);回 (新規格, 那一行)。"""
    i = sp.index(head)
    j = sp.index(nxt, i + len(head))
    lines = sp[i:j].split('\n')
    hit = [k for k, ln in enumerate(lines) if ln.startswith(startswith)]
    if len(hit) != 1:
        raise AssertionError('破壞造不上去:節「%s」裡以「%s」開頭的行 %d 行' % (head, startswith[:40], len(hit)))
    gone = lines.pop(hit[0])
    return sp[:i] + '\n'.join(lines) + sp[j:], gone


def css(tag_rule):
    """ie_model_edit.html 樹複本 <style> 收尾前加一條規則(只動瀏覽器那一份 CSS)。"""
    a = '#grid input[data-i18n-fb="1"]{border-style:dashed !important}\n</style>'
    return edit_f((ED, a, a.replace('</style>', tag_rule + '\n</style>')))


# ───────────── 81 · 50-1(頁首不得被任何一層蓋住;B17.i247)─────────────
TH_BTN = ('#grid table.zt thead tr.hdr2 th.frz-1{position:fixed !important;left:0 !important;top:0 !important;'
          'width:140px !important;height:var(--top-h) !important;z-index:30 !important}')
TH_PT = ('#grid table.zt thead tr.hdr2 th.frz-2{position:fixed !important;left:calc(50% - 10px) !important;top:0 !important;'
         'width:20px !important;height:var(--top-h) !important;z-index:30 !important}')
TOPZ6 = '.top{z-index:6 !important}'
TABSZ6 = '#tabs{z-index:6 !important}'
TOPZ5 = '.top{z-index:5 !important}'


def ua_sw(U):
    return dict(UA=U, TOP=U.get('頁首 四頁籤×三時點'), NEG=U.get('頁首 陰性對照 .top z-index 壓回 5'))


def pts17(U):
    g = U.get('頁首 四頁籤×三時點') or {}
    return [p for s in B17.SEGS for p in g.get(s) or []]


def seg01():
    U0 = uiA('base')[2]
    base = jrun(B17, B17.i247, **ua_sw(U0))
    out = []
    _, made, U = uiA('thbtn2', css(TH_BTN))
    ps = pts17(U)
    cov = [p['五顆鈕'].get('btn-back') for p in ps if str(p['五顆鈕'].get('btn-back', '')).startswith('命中 TH')]
    out.append(dao_need('① 頁首五顆鈕其中一顆(#btn-back)在某一時點被 th 蓋住 ⇒ 20 之 20 那一格',
                        'HEAD 樹複本 ie_model_edit.html CSS 加一條:每張表 thead 欄名列(tr.hdr2)第一顆凍結 th(frz-1) 固定在左上角(140 px 寬、頁首高、z-index 30)蓋住 #btn-back;沙盒站 + 真瀏覽器跑 probe uiA 原樣',
                        base, jrun(B17, B17.i247, **ua_sw(U)), [0], made,
                        (bool(cov), '12 個時點 #btn-back 被 th 蓋住 %d 個(例 %s);五顆鈕命中合計 %d / 60' % (len(cov), cov[:1], sum(p['五顆命中'] for p in ps)))))
    _, made, U = uiA('thpt2', css(TH_PT))
    ps = pts17(U)
    mid = [p['五點'][2] for p in ps if len(p['五點']) == 5 and str(p['五點'][2]).startswith('TH')]
    out.append(dao_need('② 頁首帶其中一個代表點(水平 3/6)命中 th ⇒ 20/20 那一格',
                        'HEAD 樹複本 ie_model_edit.html CSS 加一條:每張表 thead 欄名列(tr.hdr2)第二顆凍結 th(frz-2) 固定在視窗水平正中(20 px 寬、頁首高、z-index 30);沙盒站 + 真瀏覽器跑 probe uiA 原樣',
                        base, jrun(B17, B17.i247, **ua_sw(U)), [1], made,
                        (bool(mid), '12 個時點第 3 個代表點命中 th %d 個(例 %s);五點命中合計 %d / 60' % (len(mid), mid[:1], sum(p['五點命中'] for p in ps)))))
    _, made, U = uiA('topz6', css(TOPZ6))
    ps = pts17(U)
    le = [(p['topZ'], p['thTopZmax']) for p in ps if p['topZ'] <= p['thTopZmax']]
    out.append(dao_need('③ .top 的 computed z-index 不大於某顆相交 th ⇒ 那一時點', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe uiA 原樣' % TOPZ6,
                        base, jrun(B17, B17.i247, **ua_sw(U)), [2], made,
                        (bool(le), '.top z ≤ 相交 th 最大 z 的時點 %d 個 %s' % (len(le), le[:3]))))
    _, made, U = uiA('tabsz6', css(TABSZ6))
    ps = pts17(U)
    out.append(dao_need('④ .tabs 的 z-index 不再大於那幾顆 th ⇒ 49-6【②-a】/【②-b】/【②-c】仍然過那一格', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe uiA 原樣' % TABSZ6,
                        base, jrun(B17, B17.i247, **ua_sw(U)), [3], made,
                        (bool(ps) and all(p['tabsZ'] == 6 for p in ps), '12 個時點 .tabs z %s、與頁籤相交 th 最大 z %s' % (sorted({p['tabsZ'] for p in ps}), sorted({p['thTabsZmax'] for p in ps})))))
    _, made, U = uiA('topz5', css(TOPZ5))
    ps = pts17(U)
    out.append(dao_need('⑤ 把 .top 的 z-index 壓回 5(驗收欄自帶的陰性對照;改在樹複本 CSS 上做)⇒ ① 與 ② 必須翻回不過', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe uiA 原樣' % TOPZ5,
                        base, jrun(B17, B17.i247, **ua_sw(U)), [0, 1], made,
                        (bool(ps) and all(p['topZ'] == 5 for p in ps), '12 個時點 .top z %s;五顆鈕 %d / 60、五點 %d / 60' % (sorted({p['topZ'] for p in ps}), sum(p['五顆命中'] for p in ps), sum(p['五點命中'] for p in ps)))))
    return out, '基線 = probe uiA(seed 基線那一顆庫 + HEAD 樹複本,editor 真登入、真瀏覽器)四頁籤 × 三時點'


# ───────────── 82 · 50-4(頁首拿掉 display_name;B17.i248)─────────────
ROLES = ['editor', 'manager', 'viewer', 'admin']
WHO_BACK = (ED, "    const me=await api('/api/me');\n",
            "    const me=await api('/api/me');\n    (function(){const t=document.querySelector('.top'); if(t&&me.user){const s=document.createElement('span'); s.id='who'; s.textContent='· '+me.user.display_name; t.appendChild(s);}})();\n")
LIST_WHO_EMPTY = (LS, "    $('who').textContent = me.user? ('· '+me.user.display_name):'';", "    $('who').textContent = '';")
NO_R95A = ('flask_backend/tests/test_q2_five.py', "                ck('R9-5a 前提自證", "                0 and ck('R9-5a 前提自證")


def ur_sw(U, **kw):
    d = dict(UR=U, HEADS=U.get('頁首 四角色×四頁'))
    d.update(kw)
    return d


def seg02():
    U0 = uiR('base')[2]
    Q0 = q2('base')[2]
    base = jrun(B17, B17.i248, **ur_sw(U0, Q2=Q0))
    out = []
    _, made, U = uiR('whoback', edit_f(WHO_BACK))
    H = U.get('頁首 四角色×四頁') or {}
    has = {r: (H.get(r) or {}).get('/ie-edit', {}).get('頁首innerText含display_name') for r in ROLES}
    br1 = jrun(B17, B17.i248, **ur_sw(U, Q2=Q0))
    need = (all(v is True for v in has.values()), '四角色 /ie-edit 頁首 innerText 含 display_name %s' % has)
    out.append(dao_need('① /ie-edit 頁首某一處仍含 display_name(#who 留【· 名字】)⇒ 4 之 4 那一格',
                        'HEAD 樹複本 ie_model_edit.html `/api/me` 回來那一行後面加回 #who(span 掛在 .top、內容 = 「· 」+ display_name);沙盒站 + 真瀏覽器跑 probe uiR 原樣',
                        base, br1, [0], made, need))
    out.append(stuck('① display_name 寫死不從 /api/me 現拿、或四個角色少登一個 ⇒ 必判不合', '病在量表寫法 / 走法 ⇒ 本道沒造'))
    _, made, U = uiR('listwho0', edit_f(LIST_WHO_EMPTY))
    H = U.get('頁首 四角色×四頁') or {}
    gone = {r: ((H.get(r) or {}).get('/ie-list', {}).get('who') or {}).get('text') for r in ROLES}
    out.append(dao_need('② /ie-list 的 #who 也清空 ⇒ 仍然看得到那一格', 'HEAD 樹複本 ie_list.html loadAll() 寫 #who 那一行改成寫空字串;沙盒站 + 真瀏覽器跑 probe uiR 原樣',
                        base, jrun(B17, B17.i248, **ur_sw(U, Q2=Q0)), [1], made,
                        (bool(gone) and all(v == '' for v in gone.values()), '四角色 /ie-list #who text %s' % gone)))
    _, made, Q = q2('nor95a', edit_f(NO_R95A))
    g5 = [x for x in (Q.get('R9-5a 那幾行') or []) if '[綠] R9-5a' in x]
    out.append(dao_need('③ 把 test_q2_five.py 那一條判準(R9-5a)刪掉 ⇒ 必判不合', 'HEAD 樹複本 flask_backend\\tests\\test_q2_five.py R9-5a 那一個 ck(...) 前面加 `0 and`(不執行);probe q2 原樣跑那一支',
                        base, jrun(B17, B17.i248, **ur_sw(U0, Q2=Q)), [2], made,
                        (not g5, '那一趟 R9-5a 那幾行 %s;整支 rc %s' % (Q.get('R9-5a 那幾行'), Q.get('rc')))))
    out.append(stuck('③ 改錨後沒跑一趟 R9-5a ⇒ 必判不合', '病在量表走法 ⇒ 本道沒造'))
    out.append(dao_need('④ 把 #who 那一行寫回去(驗收欄自帶的陰性對照;改在樹複本上做)⇒ ① 必須翻回不過', '同 ① 那一趟(樹複本加回 #who)',
                        base, br1, [0], CACHE['uiR_whoback'][1], need))
    return out, '基線 = probe uiR(seed 基線那一顆庫 + HEAD 樹複本,四角色真登入、真瀏覽器)+ probe q2(HEAD 樹複本 test_q2_five.py 原樣)'


# ───────────── 83 · 51-1(鎖定版只透過審核產生;B17.i250)─────────────
SAVEBTN = '  <button class="btn g" id="btn-save" onclick="saveAll()"></button>\n'
LOCKBTN = (ED, SAVEBTN, SAVEBTN + '  <button class="btn" id="redrun-lock">設為鎖定版</button>\n')
LOCKBTN_HID = (ED, SAVEBTN, SAVEBTN + '  <button class="btn" id="redrun-lock" style="display:none">設為鎖定版</button>\n')
NOLOCKVIEW = (ED, '      LOCKED = !!lk.locked;', '      LOCKED = false;')


def lockcell(U, role, pg):
    H = U.get('頁首 四角色×四頁') or {}
    return ((H.get(role) or {}).get('51-1 鎖定節點') or {}).get(pg) or {}


def seg03():
    UR0 = uiR('base')[2]
    UV0 = uiV('base')[2]
    base = jrun(B17, B17.i250, **ur_sw(UR0, UV=UV0))
    out = []
    _, made, U = uiR('lockbtn', edit_f(LOCKBTN))
    vis = {r: lockcell(U, r, '/ie-edit').get('看得到的字') for r in ('manager', 'admin')}
    out.append(dao_need('① /ie-edit 留下【設為鎖定版】一個節點 ⇒ 節點數 = 0 那一格', 'HEAD 樹複本 ie_model_edit.html 頁首【儲存】鈕後面加一顆 <button>設為鎖定版</button>;沙盒站 + 真瀏覽器跑 probe uiR 原樣',
                        base, jrun(B17, B17.i250, **ur_sw(U, UV=UV0)), [0], made,
                        (all('設為鎖定版' in (v or []) for v in vis.values()), 'manager / admin /ie-edit 看得到的鎖定字 %s' % vis)))
    out.append(stuck('① manager、admin 少登一個角色或少量一頁 ⇒ 必判不合', '病在量表走法 ⇒ 本道沒造'))
    _, made, U = uiR('lockbtnhid', edit_f(LOCKBTN_HID))
    c = {r: (lockcell(U, r, '/ie-edit').get('節點'), lockcell(U, r, '/ie-edit').get('看得到')) for r in ('manager', 'admin')}
    out.append(dao_need('② 只把那一顆 display:none 卻還留在 DOM ⇒ 依 C-961 口徑量節點數仍必紅', 'HEAD 樹複本 ie_model_edit.html 頁首加一顆 <button style="display:none">設為鎖定版</button>;沙盒站 + 真瀏覽器跑 probe uiR 原樣',
                        base, jrun(B17, B17.i250, **ur_sw(U, UV=UV0)), [0], made,
                        (all(n and n >= 1 for n, _ in c.values()), 'manager / admin /ie-edit 鎖定字節點(全部, 看得到)%s' % c)))
    _, made, V = uiV('nolockview', edit_f(NOLOCKVIEW))
    b = V.get('51-1 manager 核准後 /ie-edit') or {}
    ap = (V.get('庫 通過後') or {}).get('approved 列')
    out.append(dao_need('③ manager 核准一筆送審之後那一版畫面上不是鎖定版 ⇒ 那一格', 'HEAD 樹複本 ie_model_edit.html 讀 /lock 之後 LOCKED 一律寫 false(後端照常核准、通過帳照常寫);沙盒站 + 真瀏覽器跑 probe uiV 原樣',
                        base, jrun(B17, B17.i250, **ur_sw(UR0, UV=V)), [1], made,
                        (bool(ap) and b.get('已核准鎖定') == 0, '庫 model_ie_stage_approved %s;manager /ie-edit「已核准鎖定」%s 處、橫幅 %s' % (ap, b.get('已核准鎖定'), b.get('banner')))))
    return out, '基線 = probe uiR(manager / admin 三頁鎖定節點)+ probe uiV(走 API 送審 → 核准後 manager 真畫面)'


# ───────────── 84 · 51-2a(中樞裁定引文;B17.i252)─────────────
def seg04():
    base = jrun(B17, B17.i252)
    out = []
    sp1 = sp_sec(B17.SP, '### 51-2a ', '### 51-2b ', '不搬、不複製', '不搬、不拷貝')
    out.append(R.dao('① 本節引文改一個字 ⇒ 與 01_IN【第十二則】【一】逐字相同那一格', '量表讀到的 10_SPEC(記憶體內)51-2a 引文「不搬、不複製」改「不搬、不拷貝」',
                     base, jrun(B17, B17.i252, SP=sp1), [0], ('不搬、不複製', '不搬、不拷貝')))
    sp2, gone = sp_drop(B17.SP, '### 51-2a ', '### 51-2b ', '> - 「已有鎖定版」提示')
    out.append(R.dao('① 本節引文少一行(bullet 5 行少 1 行)⇒ 與 01_IN【第十二則】【一】逐字相同那一格', '量表讀到的 10_SPEC(記憶體內)51-2a 引文第 4 個 bullet 那一行刪掉',
                     base, jrun(B17, B17.i252, SP=sp2), [0], (gone.strip()[:160], '(刪掉)')))
    sp3, gone = sp_drop(B17.SP, '### 51-2 ', '### 51-2a ', '> 唯一值 = IE 總表的一行')
    out.append(R.dao('② 51-2 與版本線上一版差一行 ⇒ 逐行相同那一格', '量表讀到的 10_SPEC(記憶體內)51-2【規則】那一行引文刪掉',
                     base, jrun(B17, B17.i252, SP=sp3), [1], (gone.strip()[:160], '(刪掉)')))
    sp4, gone = sp_drop(B17.SP, '### 51-2b ', '### 51-3 ', '### 51-2c ')
    out.append(R.dao('③ 拿掉 51-2b~51-2d 其中一節(51-2c)⇒ 三節都查得到那一格', '量表讀到的 10_SPEC(記憶體內)51-2c 節標題那一行刪掉',
                     base, jrun(B17, B17.i252, SP=sp4), [2], (gone.strip()[:160], '(刪掉)')))
    return out, '基線 = HEAD 10_SPEC + 3_過程\\指令歷史 + DC git 2c37ff46 原樣'


# ───────────── 85 · 51-6(反審核;B17.i255)─────────────
NOUNLOCK = (DB, '    res = unlock_model(model_id, user=reviewer)\n', "    res = {'ok': True, 'count': 1}   # redrun:反審核不真的解鎖\n")


def seg05():
    UV0 = uiV('base')[2]
    A0 = api6('base')[2]
    base = jrun(B17, B17.i255, UV=UV0, A6=A0)
    _, made, V = uiV('nounlock', edit_f(NOUNLOCK))
    _, _, A = api6('nounlock', edit_f(NOUNLOCK))
    r6 = V.get('51-6') or {}
    st = A.get('反審核後 ie_stage.is_approved') or []
    out = [dao_need('① manager 按【反審核】之後該行仍有鎖定版(is_approved 仍是 1)⇒ 那一格', 'HEAD 樹複本 database.py unapprove_review() 呼叫 unlock_model 那一行換成直接回 {ok, count 1}(不真的解鎖);沙盒站 + 真瀏覽器跑 probe uiV 原樣、probe api6 原樣',
                    base, jrun(B17, B17.i255, UV=V, A6=A), [0, 1], made,
                    ((r6.get('按之後 approved 列數') or 0) >= 1 and bool(st) and all(x.get('is_approved') == 1 for x in st),
                     '真畫面按後 approved 列 %s → %s;API 反審核 %s,ie_stage.is_approved 反審核後 %s' % (r6.get('按之前 approved 列數'), r6.get('按之後 approved 列數'), A.get('反審核'), st))),
           stuck('② 不是 manager 按、或沒量 is_approved 只看畫面 ⇒ 必判不合', '病在量表走法 ⇒ 本道沒造')]
    return out, '基線 = probe uiV(manager 真畫面按【反審核】)+ probe api6(走 API 反審核,不開瀏覽器)'


# ───────────── 86 · 52-3(列表頁拿掉頁簽;B18.i260)─────────────
TABBZ = (LS, '<div class="top"><h1 id="pg-title"></h1>', '<div class="tabs" style="display:none"><button id="tab-bz">編制表</button></div><div class="top"><h1 id="pg-title"></h1>')
SHELL_BZ = ("onclick=\"onTabClick('bianche')\">編制表</button>", "onclick=\"onTabClick('bianche')\">編製表</button>")
SHELLTXT = ('app_shell.html',) + SHELL_BZ
# 第 9 批第 1 趟實得:列表頁的列是從 SUM(/api/ie_summary)畫的,不是 BLOCKS ⇒ 改 BLOCKS 那一刀列數不變(殼裡仍 114 列)⇒ 第 2 趟改 SUM
IFRAME0 = (LS, '    SUM=sm.rows||[];', '    SUM=(window.top!==window.self)?[]:(sm.rows||[]);')


def u18_sw(U, **kw):
    d = dict(UI=U, LST=U.get('列表頁 四角色'))
    d.update(kw)
    return d


def seg06():
    U0 = ui18('base')[2]
    base = jrun(B18, B18.i260, **u18_sw(U0))
    out = []
    _, made, U = ui18('tabbz', edit_f(TABBZ))
    L = U.get('列表頁 四角色') or {}
    c = {r: (L[r].get('#tab-bz 節點'), L[r].get('.tabs 節點')) for r in L}
    out.append(dao_need('① /ie-list 留下 #tab-bz 與 .tabs 一個節點(只 display:none)⇒ 節點數 = 0 那一格', 'HEAD 樹複本 ie_list.html 頁首前面加 <div class="tabs" style="display:none"><button id="tab-bz">;沙盒站 + 真瀏覽器跑 probe ui(第 18 批)原樣',
                        base, jrun(B18, B18.i260, **u18_sw(U)), [0], made, (bool(c) and all(a >= 1 and b >= 1 for a, b in c.values()), '四角色 (#tab-bz, .tabs) %s' % c)))
    # ② 對錨 0 位元:app_shell.html 複本改一個字,用 probe 同一支 fsha 重量那一格
    d = box('shell_anchor')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'app_shell.html')
    shutil.copyfile(os.path.join(R.ROOT, 'app_shell.html'), p)
    s0 = P18.fsha(p)
    R.edit(p, *SHELL_BZ)
    s1 = P18.fsha(p)
    B2 = copy.deepcopy(B18.B)
    B2['52-3 ② app_shell.html']['HEAD 工作樹 sha256[:16]'] = s1
    out.append(dao_need('② app_shell.html 複本改一個字 ⇒ 對錨 0 位元那一格', 'app_shell.html 複本(沙盒)編制表那一顆「編制表」改「編製表」;判定讀的 HEAD 工作樹 sha256[:16] 換成用 probe 同一支 fsha 對這一份重量的值',
                        base, jrun(B18, B18.i260, **u18_sw(U0, B=B2)), [1], ('sha256[:16] %s' % s0, '%s(改一個字之後)' % s1),
                        (s0 == B18.B['52-3 ② app_shell.html']['HEAD 工作樹 sha256[:16]'] and s1 != s0, '複本改前 %s(= 落檔 %s)→ 改後 %s' % (s0, B18.B['52-3 ② app_shell.html']['HEAD 工作樹 sha256[:16]'], s1))))
    cleanup(d)
    _, made, U = ui18('shelltxt', edit_f(SHELLTXT))
    mt = (U.get('殼 切換') or {}).get('.main-tabs 按鈕')
    out.append(dao_need('② .main-tabs 字面差一個字 ⇒ 逐字 IE表 / 編制表那一格', 'HEAD 樹複本 app_shell.html 編制表那一顆字面改「編製表」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i260, **u18_sw(U)), [1], made, (mt == ['IE表', '編製表'], '殼 .main-tabs %s' % mt)))
    _, made, U = ui18('iframe0b', edit_f(IFRAME0))
    sh = U.get('殼 切換') or {}
    L = U.get('列表頁 四角色') or {}
    out.append(dao_need('③ 切回 IE 表之後 tr.mrow = 0 ⇒ 那一格', 'HEAD 樹複本 ie_list.html loadAll() 在 iframe 裡(window.top≠self)時 SUM 給空陣列(直開 /ie-list 照常);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i260, **u18_sw(U)), [2], made,
                        (sh.get('切回 IE 表 tr.mrow') == 0 and (L.get('editor') or {}).get('列數 tr.mrow', 0) > 0,
                         '殼裡切回 IE 表 tr.mrow %s;直開 /ie-list editor %s 列' % (sh.get('切回 IE 表 tr.mrow'), (L.get('editor') or {}).get('列數 tr.mrow')))))
    out.append(stuck('③ 只量有沒有報錯 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    out.append(stuck('④ 只量刀後 #tab-ie = 0、沒有刀前 = 1 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    return out, '基線 = probe ui(第 18 批;seed 基線那一顆庫 + HEAD 樹複本,四角色真登入、真瀏覽器)+ 第 18 批 base 那一刻落檔(對錨那一格)'


# ───────────── 87 · 52-5(editor 看得到全部列;B18.i261)─────────────
MEOK = '    if(me.user){ ME={role:me.user.role,id:me.user.id}; }'
DROP1 = (LS, MEOK, MEOK + " if(ME.role==='data_entry'){ const _m=SUM.length?SUM[SUM.length-1].model_id:null; SUM=SUM.filter(r=>r.model_id!==_m); }")
NOTA1 = (I18N, "'ctx.notassigned': { zh: '此型體未分派給你'", "'ctx.notassigned': { zh: '此型體未分派給您'")
MINEMSG = (LS, '  if(CAN_EDIT_THIS){\n', "  if(CAN_EDIT_THIS){ body+=item('ctx-redrun',AtlasI18n.t('ctx.notassigned'),'0');\n")
VIEW1 = (I18N, "'ctx.viewonly': { zh: '查看（唯讀帳號沒有可改的動作）'", "'ctx.viewonly': { zh: '查看（唯讀帳號沒有可改的動做）'")
EDVIEWMSG = (LS, "    $('who').textContent = me.user? ('· '+me.user.display_name):'';",
             "    $('who').textContent = me.user? ('· '+me.user.display_name+(me.user.role==='data_entry'?' 唯讀帳號沒有可改的動作':'')):'';")
UNASSIGN_EDIT = (ED, '    UNASSIGNED = (sheet.assigned_to_me === false);', '    UNASSIGNED = false;')
BE_ALLOW = (APP, "    if db.user_is_assigned_model(model_id, u['id']):\n        return None", "    if True:   # redrun:分派閘拿掉\n        return None")


def rk(U, role, tag):
    return (((U.get('列表頁 四角色') or {}).get(role) or {}).get('右鍵') or {}).get(tag) or {}


def seg07():
    U0 = ui18('base')[2]
    base = jrun(B18, B18.i261, **u18_sw(U0))
    out = []
    _, made, U = ui18('drop1b', edit_f(DROP1))
    L = U.get('列表頁 四角色') or {}
    e, m = L.get('editor') or {}, L.get('manager') or {}
    out.append(dao_need('① editor 看到的列數比同一趟 manager 少 ⇒ 列數相等那一格', 'HEAD 樹複本 ie_list.html loadAll() editor 角色時 SUM 拿掉最後一個 Model 的列;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [0], made,
                        (e.get('列數 tr.mrow', 0) < m.get('列數 tr.mrow', 0), 'editor %s 列 / manager %s 列' % (e.get('列數 tr.mrow'), m.get('列數 tr.mrow')))))
    out.append(stuck('① 寫死列數、或【分派給我】/【非我維護】其中一邊 = 0 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    _, made, U = ui18('nota1', edit_f(NOTA1))
    x = rk(U, 'editor', '非我維護')
    out.append(dao_need('② 【非我維護】那一列右鍵選單字面差一個字 ⇒ 逐字【此型體未分派給你】那一格', 'HEAD 樹複本 atlas_i18n.js ctx.notassigned 中文「你」改「您」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [1], made, (x.get('命中節點') == 0, 'editor 右鍵非我維護 %s' % x)))
    _, made, U = ui18('minemsg', edit_f(MINEMSG))
    x = rk(U, 'editor', '分派給我')
    out.append(dao_need('② 讓【分派給我】那一列也出現那一句 ⇒ 對照組那一格', 'HEAD 樹複本 ie_list.html 右鍵選單 CAN_EDIT_THIS 那一支先加一項 ctx.notassigned;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [1], made, ((x.get('命中節點') or 0) >= 1, 'editor 右鍵分派給我 %s' % x)))
    _, made, U = ui18('view1', edit_f(VIEW1))
    x = rk(U, 'viewer', '非我維護')
    out.append(dao_need('③ viewer 那一句差一個字 ⇒ 逐字【唯讀帳號沒有可改的動作】那一格', 'HEAD 樹複本 atlas_i18n.js ctx.viewonly 中文「動作」改「動做」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [2], made,
                        (not any('唯讀帳號沒有可改的動作' in w for w in (x.get('字') or [])), 'viewer 右鍵非我維護 %s' % x)))
    _, made, U = ui18('edviewmsg', edit_f(EDVIEWMSG))
    n = ((U.get('列表頁 四角色') or {}).get('editor') or {}).get('整頁含【唯讀帳號沒有可改的動作】')
    out.append(dao_need('③ editor 整頁出現【唯讀帳號沒有可改的動作】一處 ⇒ 命中 0 那一格', 'HEAD 樹複本 ie_list.html #who 那一行 editor 角色時尾巴多寫那一句;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [2], made, ((n or 0) >= 1, 'editor 整頁含那一句 %s 處' % n)))
    out.append(stuck('③ 只量一個方向 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    _, made, U = ui18('unassignedit', edit_f(UNASSIGN_EDIT))
    dbl = (((U.get('列表頁 四角色') or {}).get('editor') or {}).get('雙擊進編輯頁') or {}).get('非我維護') or {}
    out.append(dao_need('④ 【非我維護】那一列可編格數 > 0 ⇒ 那一格', 'HEAD 樹複本 ie_model_edit.html UNASSIGNED 一律寫 false(不看後端 assigned_to_me);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [3], made, (isinstance(dbl, dict) and (dbl.get('可編格') or 0) > 0, 'editor 雙擊非我維護 %s' % dbl)))
    _, made, U = ui18('beallow', edit_f(BE_ALLOW))
    a = U.get('52-5 ④ 存檔 API') or {}
    out.append(dao_need('④ 後端直接打存檔 API 回 2xx ⇒ 那一格', 'HEAD 樹複本 app.py _require_model_assigned() 分派那一道改成一律放行;沙盒站跑 probe ui 原樣(editor 直打 POST ie_rows)',
                        base, jrun(B18, B18.i261, **u18_sw(U)), [3], made,
                        (200 <= (a.get('status') or 0) < 300, 'editor POST ie_rows ⇒ %s;model_ie_process 指紋 %s → %s' % (a.get('status'), a.get('model_ie_process 指紋 前'), a.get('後')))))
    out.append(stuck('④ 只量畫面 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    return out, '基線 = probe ui(第 18 批;seed 基線那一顆庫 + HEAD 樹複本,四角色真登入、真瀏覽器、editor 直打存檔 API)'


# ───────────── 88 · 53-9(第一次上線雙擊檔;B18.i270)─────────────
NOBK = ("        bk, live, back = backup(a.db, bkdir, '第%d批' % n)\n", "        bk, live, back = 'redrun_skip.db', 1, 1   # redrun:跳過備份\n")
BANG = ("        say('成功')\n", "        say('成功!')\n")
FP_FILES = ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py')


def fake_packs(tag, edit=None, bat0=False):
    """更新包夾複本:只放那支 .bat 與它叫的 first_boot.py(copy2);回 (夾, 造上去)。"""
    d = box('packs_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for f in (BAT, 'first_boot.py'):
        shutil.copy2(os.path.join(PACKS, f), os.path.join(d, f))
    made = '原樣'
    if edit:
        made = R.edit(os.path.join(d, 'first_boot.py'), *edit)
    if bat0:
        n0 = os.path.getsize(os.path.join(d, BAT))
        open(os.path.join(d, BAT), 'wb').close()
        made = ('%s %d bytes' % (BAT, n0), '%s 0 bytes' % BAT)
    return d, made


def bat_measure(pk):
    """probe base 段 `53-9 ①` 那一格,同一寫法在更新包夾複本上重量(那一段 seg_base 還要讀整個 5_產出\\更新包 逐包逐支 sha,不整段重跑)。"""
    bat = os.path.join(pk, BAT)
    return {'在': os.path.isfile(bat), 'bytes': os.path.getsize(bat) if os.path.isfile(bat) else None,
            'bat 叫的': [x.strip() for x in open(bat, 'rb').read().decode('ascii', 'replace').split('\n') if 'python' in x.lower()],
            'first_boot.py 與 HEAD flask_backend/first_boot.py 相同': P18.fsha(os.path.join(pk, 'first_boot.py')) == P18.fsha(os.path.join(R.ROOT, 'flask_backend', 'first_boot.py'))}


def b270_sw(Bm, UP, f0, f1):
    keys = ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py', 'station.db', '5140 行程起始')
    return dict(B=Bm, UP=UP, F0=f0, F1=f1, SAME5140=all(f0.get(k) == f1.get(k) for k in keys))


def seg08():
    pk0, _ = fake_packs('base')
    B0 = copy.deepcopy(B18.B)
    B0['53-9 ①'] = bat_measure(pk0)
    UP0 = upd18('base', pk0)[2]
    f0, f1 = UP0.get('5140 開場') or {}, UP0.get('5140 收尾') or {}
    base = jrun(B18, B18.i270, **b270_sw(B0, UP0, f0, f1))
    out = []
    pk, made = fake_packs('bat0', bat0=True)
    B1 = copy.deepcopy(B0)
    B1['53-9 ①'] = bat_measure(pk)
    out.append(dao_need('① 第一次上線_雙擊這個.bat 複本清成 0 位元組 ⇒ 存在 / bytes > 0 那一格', '更新包夾複本(沙盒)那支 .bat 清成 0 bytes;`53-9 ①` 那一格照 probe base 段同一寫法在複本上重量(判定讀的 B 換成這一份)',
                        base, jrun(B18, B18.i270, **b270_sw(B1, UP0, f0, f1)), [0], made, (B1['53-9 ①']['bytes'] == 0, '複本 %s' % B1['53-9 ①'])))
    cleanup(pk)
    pk, made = fake_packs('nobk', edit=NOBK)
    UP = upd18('nobk', pk)[2]
    dd = UP.get('53-9 演練') or {}
    out.append(dao_need('② 開發站演練跳過備份(備份沒 +1)⇒ ② 那一格', '更新包夾複本(沙盒)first_boot.py ①備份那一行換成不備份直接給值;probe upd 原樣(PACKS 指這一份),沙盒樹 + 沙盒庫 + 沙盒埠',
                        base, jrun(B18, B18.i270, **b270_sw(B0, UP, f0, f1)), [1], made,
                        (bool(dd.get('auto_backup 份數 前 → 後')) and dd['auto_backup 份數 前 → 後'][0] == dd['auto_backup 份數 前 → 後'][1],
                         'auto_backup %s;/login %s;stdout 末 %s' % (dd.get('auto_backup 份數 前 → 後'), (dd.get('/login 序列') or [])[-3:], (dd.get('stdout 各行') or [])[-3:]))))
    pk, made = fake_packs('bang', edit=BANG)
    UP = upd18('bang', pk)[2]
    dd = UP.get('53-9 演練') or {}
    out.append(dao_need('③ 視窗最後一個非空行多一個字(【成功!】)⇒ 撈 stdout 最後一個非空行比那一格', '更新包夾複本(沙盒)first_boot.py say(\'成功\') 改 say(\'成功!\');probe upd 原樣(PACKS 指這一份)',
                        base, jrun(B18, B18.i270, **b270_sw(B0, UP, f0, f1)), [2], made, (dd.get('最後一個非空行') == '成功!', '最後一個非空行 %r' % dd.get('最後一個非空行'))))
    # ④ 5140 程式檔複本改一個位元組:開場 / 收尾指紋改在複本上量(真 5140 一個位元不碰)
    d = box('fp5140')
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for rel in FP_FILES:
        os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
        shutil.copy2(os.path.join(R.ROOT, rel), os.path.join(d, rel))

    def fp(root):
        o = {rel: [os.path.getsize(os.path.join(root, rel)), P18.fsha(os.path.join(root, rel))] for rel in FP_FILES}
        o.update({k: f0.get(k) for k in ('station.db', '5140 pid', '5140 行程起始')})
        return o
    g0 = fp(d)
    p = os.path.join(d, 'flask_backend', 'database.py')
    b = open(p, 'rb').read()
    open(p, 'wb').write(b[:-1] + bytes([b[-1] ^ 1]))
    g1 = fp(d)
    diff = [k for k in g0 if g0[k] != g1[k]]
    out.append(dao_need('④ 沙盒 5140 程式檔複本改一個位元組 ⇒ 0 位元那一格', '5140 那三支程式的複本(沙盒)量開場指紋 → database.py 複本最後一個位元組 xor 1 → 量收尾指紋;station.db 與行程起始照 probe upd 那一趟對真 5140 唯讀量到的值',
                        base, jrun(B18, B18.i270, **b270_sw(B0, UP0, g0, g1)), [3], ('database.py 複本 %s' % g0['flask_backend/database.py'], '最後一個位元組 xor 1 → %s' % g1['flask_backend/database.py']),
                        (diff == ['flask_backend/database.py'], '開場 / 收尾不同的鍵 %s' % diff)))
    cleanup(d)
    out.append(stuck('對 5140 跑 ⇒ 必判不合', '要碰 5140(031 第四項第 3 點:不碰 5140 真庫)⇒ 本道不造'))
    return out, '基線 = probe upd(第 18 批;HEAD 程式的沙盒樹 + 沙盒庫 + 本機迴路 UNC,更新包夾複本原樣)+ 第 18 批 base 那一刻落檔(`53-9 ①` 那一格在更新包夾複本上重量)'


# ───────────── 89 · 中樞裁示_20261012_0850 條 1(安裝包不得含 git bundle;第 19 批第 276 條)─────────────
def j276(b19base):
    """逐字照抄 acc_032_recheck_b19.py `# ── 276 ──` 那一段的四個子項判法(那支不能 import)。"""
    b = b19base['276']

    def pf(ok):
        return '過' if ok else '不合'
    return [('包內逐檔 sha256 = MANIFEST', pf(b['對不上數'] == 0 and b['MANIFEST files 項數'] > 0), '%d 項;對不上 %s' % (b['MANIFEST files 項數'], b['sha256 對不上 / 不在'][:5])),
            ('總 MANIFEST.sha256 = 實算', pf(b['MANIFEST.sha256 = 實算']), str(b['MANIFEST.sha256 = 實算'])),
            ('包內外(tree 逐檔 blob = 記錄 = 產品 git 2f8c39c)', pf(b['包內 tree 檔 blob ≠ 記錄'] == 0 and b['記錄 ≠ 產品 git 2f8c39c 那一版'] == 0 and b['tree_git_ids 項數'] == 956),
             '%s / %s / %s' % (b['tree_git_ids 項數'], b['包內 tree 檔 blob ≠ 記錄'], b['記錄 ≠ 產品 git 2f8c39c 那一版'])),
            ('不以 bundle 驗證(包內無 git 歷史、安裝第 0-5 步逐份對 MANIFEST、沒有 git bundle 呼叫)', pf(b['git_history_in_pack'] is False and not b['包內 .bundle/.pack/.idx/.git'] and b['_deploy_129.py 0-5 逐份對 MANIFEST'] and b['_deploy_129.py 含 git bundle verify 呼叫'] == 0),
             '歷史 %s;包內 bundle 類 %s;bundle 呼叫 %s' % (b['git_history_in_pack'], b['包內 .bundle/.pack/.idx/.git'], b['_deploy_129.py 含 git bundle verify 呼叫']))]


def pack_copy(tag):
    d = box('pack_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    shutil.copytree(PACK_A2, d, copy_function=shutil.copy2)
    return d


def seg09():
    pk0 = pack_copy('base')
    B0 = base19('base', pk0)[2]
    base = frun(j276, B0)
    out = []
    man = json.load(io.open(os.path.join(PACK_A2, 'MANIFEST.json'), encoding='utf-8'))
    one_f = 'README.md' if 'README.md' in man['files'] else sorted(man['files'])[0]
    pk = pack_copy('byte1')
    p = os.path.join(pk, one_f)
    b = open(p, 'rb').read()
    open(p, 'wb').write(b[:-1] + bytes([b[-1] ^ 1]))
    B1 = base19('byte1', pk)[2]
    bad = ((B1.get('276') or {}).get('sha256 對不上 / 不在') or [])
    out.append(dao_need('① 包複本內任一檔(%s)改一個位元組 ⇒ manifest 逐檔 sha256 比對那一格' % one_f, '包 A2 複本(沙盒)%s 最後一個位元組 xor 1;probe base(第 19 批)原樣,包路徑指這一份' % one_f,
                        base, frun(j276, B1), [0], ('%s sha %s' % (one_f, man['files'][one_f][:16]), '最後一個位元組 xor 1 → %s' % hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]),
                        (one_f in bad, '那一趟逐檔對不上 %s' % bad[:5])))
    pk = pack_copy('mandrop')
    m2 = copy.deepcopy(man)
    del m2['files'][one_f]
    mp = os.path.join(pk, 'MANIFEST.json')
    io.open(mp, 'w', encoding='utf-8', newline='').write(json.dumps(m2, ensure_ascii=False, indent=2))
    old = R.rd(os.path.join(pk, 'MANIFEST.sha256'))
    io.open(os.path.join(pk, 'MANIFEST.sha256'), 'w', encoding='utf-8', newline='').write(hashlib.sha256(open(mp, 'rb').read()).hexdigest() + old[old.index(' '):])
    B2 = base19('mandrop', pk)[2]
    b2 = B2.get('276') or {}
    out.append(dao_need('② manifest 少列一個包內有的檔(%s;總 MANIFEST.sha256 跟著重算)⇒ manifest 逐檔 sha256 比對那一格' % one_f,
                        '包 A2 複本(沙盒)MANIFEST.json files 拿掉 %s 那一項(那個檔還在包裡)、MANIFEST.sha256 重算成新那一份的 sha;probe base 原樣,包路徑指這一份' % one_f,
                        base, frun(j276, B2), [0], ('MANIFEST files %d 項' % len(man['files']), '拿掉 %s → %d 項(檔還在)' % (one_f, len(m2['files']))),
                        (b2.get('MANIFEST files 項數') == len(man['files']) - 1 and os.path.isfile(os.path.join(pk, one_f)) and b2.get('MANIFEST.sha256 = 實算') is True,
                         '那一趟 MANIFEST 項數 %s、總 sha 相符 %s、%s 在包裡 %s' % (b2.get('MANIFEST files 項數'), b2.get('MANIFEST.sha256 = 實算'), one_f, os.path.isfile(os.path.join(pk, one_f))))))
    pk = pack_copy('deploybundle')
    add = "\n# redrun:改用 bundle 驗包內外\n_REDRUN_BUNDLE_VERIFY = ['git', 'bundle', 'verify', 'pack.bundle']\n"
    dp = os.path.join(pk, '_deploy_129.py')
    R.wr(dp, R.rd(dp) + add)
    B3 = base19('deploybundle', pk)[2]
    n3 = (B3.get('276') or {}).get('_deploy_129.py 含 git bundle verify 呼叫')
    out.append(dao_need('③ 改用 bundle 驗【包內外逐位元相同】(安裝腳本複本加一段 git bundle verify 呼叫)⇒ 必判不合', '包 A2 複本(沙盒)_deploy_129.py 文末加 [\'git\', \'bundle\', \'verify\', …];probe base 原樣,包路徑指這一份',
                        base, frun(j276, B3), [3], ('(文末)', add.strip()[:160]), ((n3 or 0) >= 1, '那一趟 git bundle 呼叫 %s 處' % n3)))
    pk = pack_copy('bundlein')
    open(os.path.join(pk, 'redrun.bundle'), 'wb').write(b'# v2 git bundle\n')
    B4 = base19('bundlein', pk)[2]
    h4 = (B4.get('276') or {}).get('包內 .bundle/.pack/.idx/.git')
    out.append(dao_need('④ 包複本放進一個 git bundle ⇒ 必判不合', '包 A2 複本(沙盒)根目錄放一份 redrun.bundle;probe base 原樣,包路徑指這一份',
                        base, frun(j276, B4), [3], ('(新檔)', 'redrun.bundle'), (bool(h4), '那一趟包內 bundle 類 %s' % h4)))
    for t in ('base', 'byte1', 'mandrop', 'deploybundle', 'bundlein'):
        cleanup(box('pack_' + t))
    return out, '基線 = probe base(第 19 批;包 A2 複本原樣,產品 git 2f8c39c)'


# ───────────── 90 · 規格書修正單_20261007_機器名稱 §一(第 19 批第 277 條)─────────────
def j277(m, U, uid):
    """逐字照抄 acc_032_recheck_b19.py `# ── 277~279 ──` 那一段的七個子項判法(那支不能 import)。"""
    def pf(ok):
        return '過' if ok else '不合'
    segs_ok = all(U[s]['第一格兩個下拉'] and U[s]['第一層值'] == U[s]['第一層預設'] and
                  all(U[s]['切段後第二層選項數'][k] == U[s]['該段啟用筆數(grouped)'][k] for k in U[s]['切段後第二層選項數'])
                  for s in ('stitching', 'assembly', 'stf'))
    return [
        ('(a) 三頁兩個下拉、預設本頁段、切段數量 = 啟用筆數;裁斷頁沒有', pf(segs_ok and U['cutting']['mt_seg 節點'] == 0 and U['cutting']['s_machine_type 節點'] == 0),
         str({s: (U[s].get('切段後第二層選項數'), U[s].get('該段啟用筆數(grouped)')) for s in ('stitching', 'assembly', 'stf')})[:400]),
        ('(a2) 針車頁切 Assembly 選一台、存、重整仍是', pf(U['(a2)']['選']['選的是 Assembly 段的機器'] and U['(a2)']['重整後'] == {'第一層': 'Assembly', '第二層是那台': True}), str(U['(a2)'])[:400]),
        ('(b) manager 新增 ⇒ 編輯頁第二層當場有', pf(m['(b) 新增'][0] == 200 and m['(b) 新增後下拉有它'] and U['(b) 新增後編輯頁第二層有它'] is True),
         '%s / %s / %s' % (m['(b) 新增'], m['(b) 新增後下拉有它'], U['(b) 新增後編輯頁第二層有它'])),
        ('(c) 被引用改名擋下、提示逐字;未被引用改得動', pf(m['(c) 被引用改名'][0] == 409 and m['(c) 提示逐字「名稱已被引用,不可修改」'] and m['(c) 被引用那一筆名稱沒變'] and m['(c) 未被引用改名'][0] == 200),
         '%s / %s / %s / %s' % (m['(c) 被引用改名'], m['(c) 提示逐字「名稱已被引用,不可修改」'], m['(c) 被引用那一筆名稱沒變'], m['(c) 未被引用改名'])),
        ('(d) 停用被引用 ⇒ 新資料選不到、舊資料照顯原名、復原回原狀', pf(uid['停用'] == 200 and uid['停用後'] == {'API 舊資料原名': True, '下拉有它': False, '畫面': {'那一道顯示原名': True, '別的道下拉有它': False}}
                                                           and uid['復原'] == 200 and uid['復原後'] == uid['停用前']), str({k: uid.get(k) for k in ('停用前', '停用', '停用後', '復原', '復原後')})[:400]),
        ('(e) 刪被引用擋下、提示改用停用;未被引用刪得掉', pf(m['(e) 刪被引用'][0] == 409 and m['(e) 提示含「改用停用」'] and m['(e) 被引用那一筆還在'] == 1 and m['(e) 刪未被引用'][0] == 200 and m['(e) 刪未被引用'][3] == 0),
         '%s / %s / %s / %s' % (m['(e) 刪被引用'], m['(e) 提示含「改用停用」'], m['(e) 被引用那一筆還在'], m['(e) 刪未被引用'])),
        ('(f) editor / viewer 進得去、改不動、沒有新增 / 儲存鈕', pf(all(m['(f)'][r]['頁面'][0] == 200 and m['(f)'][r]['admin 清單'][1] is False and m['(f)'][r]['POST'] == 403 and m['(f)'][r]['PUT'] == 403 and m['(f)'][r]['DELETE'] == 403
                                                             and U['(f) 維護畫面'][r]['新增鈕'] == 0 and U['(f) 維護畫面'][r]['儲存鈕'] == 0 for r in ('editor', 'viewer'))
                                                         and U['(f) 維護畫面']['manager']['新增鈕'] == 1), str(U['(f) 維護畫面'])[:300]),
    ]


# 第 9 批第 1 趟實得:切段後第二層是 mtOptionsFor() 重組的、不走 srcSelect() ⇒ 改 srcSelect 那一刀切段後照樣 20 / 29 / 14 ⇒ 第 2 趟改 mtOptionsFor
SLICE20 = (ED, '  let o=(MT_BY_SEG[seg]||[]).map(mk);', '  let o=(MT_BY_SEG[seg]||[]).slice(0,20).map(mk);')
# 第 9 批第 1 趟實得:後端不帶 machine_segment,前端 mtSegOfValue() 照機器名字反查仍回 Assembly ⇒ 第 2 趟改前端:第一層一律回本頁段
NOMSEG = (ED, '  if(k && rs && MT_SEGS.includes(rs)) return rs;', '  return MACHINE_SEG_LABEL||MT_SEGS[0];   // redrun:第一層不看存的段、不照名字反查')
MTG_CACHE = ('\n\n# redrun:兩個下拉的字典第一次算完就記住,之後新增 / 停用都不再現撈(要重起站才看得到)\n'
             '_redrun_mtg_orig = machine_types_grouped\n_redrun_mtg_memo = []\n\n\n'
             'def machine_types_grouped():\n    if not _redrun_mtg_memo:\n        _redrun_mtg_memo.append(_redrun_mtg_orig())\n    return _redrun_mtg_memo[0]\n')
RENAME_OK = (DB, "            if ref > 0:\n                return {'ok': False, 'referenced': True, 'ref_count': ref,\n                        'error': '名稱已被引用",
             "            if False:   # redrun:被引用照樣改名\n                return {'ok': False, 'referenced': True, 'ref_count': ref,\n                        'error': '名稱已被引用")
INACT_IN = (DB, "                inact.setdefault(r['segment'], []).append(", "                by.setdefault(r['segment'], []).append(")
DEL_OK = (DB, "        if ref > 0:\n            return {'ok': False, 'referenced': True, 'ref_count': ref,\n                    'error': '已被引用,請改用停用'}",
          "        if False:   # redrun:被引用照樣刪\n            return {'ok': False, 'referenced': True, 'ref_count': ref,\n                    'error': '已被引用,請改用停用'}")
ADMINBTN = ('machine_types_admin.html', 'CAN_EDIT=!!j.can_edit;', 'CAN_EDIT=true;')


def seg10():
    A0, U0, D0 = api19('base')[2], ui19('base')[2], uid19('base')[2]
    U0s, A0s = U0.get('277~279 畫面') or {}, A0.get('277~279') or {}
    base = frun(j277, A0s, U0s, D0)
    out = []
    _, made, U = ui19('slice20b', edit_f(SLICE20))
    E = U.get('277~279 畫面') or {}
    mis = {s: (E[s].get('切段後第二層選項數'), E[s].get('該段啟用筆數(grouped)')) for s in ('stitching', 'assembly', 'stf')
           if s in E and any(v != (E[s].get('該段啟用筆數(grouped)') or {}).get(k) for k, v in (E[s].get('切段後第二層選項數') or {}).items())}
    out.append(dao_need('(a) 第二層筆數與 machine_type 該段啟用筆數不同(第二層寫死只取前 20 台)⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html mtOptionsFor() 第二層選項清單 .slice(0,20);沙盒站 + 真瀏覽器跑 probe ui(第 19 批)原樣',
                        base, frun(j277, A0s, E, D0), [0], made, (bool(mis), '切段後第二層 vs 啟用筆數 不同的頁 %s' % str(mis)[:250])))
    _, made, U = ui19('nomsegb', edit_f(NOMSEG))
    E = U.get('277~279 畫面') or {}
    a2 = E.get('(a2)') or {}
    lib = a2.get('庫裡那一列') or []
    out.append(dao_need('(a2) 重整後第一層跑回原值 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html mtSegOfValue() 一律回本頁那一段(不看存的 machine_segment、不照名字反查;存檔照常);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j277, A0s, E, D0), [1], made,
                        ((a2.get('選') or {}).get('選的是 Assembly 段的機器') is True and isinstance(a2.get('重整後'), dict) and a2['重整後'].get('第一層') != 'Assembly',
                         '庫裡那一列 %s;重整後 %s' % (lib, a2.get('重整後')))))
    _, made, A = api19('mtgcache', append_f(DB, MTG_CACHE))
    Am = A.get('277~279') or {}
    out.append(dao_need('(b) manager 新增一筆後編輯頁第二層要重起站才選得到 ⇒ 必紅', 'HEAD 樹複本 database.py 文末把 machine_types_grouped() 包一層:第一次算完就記住(站不重起不再現撈);沙盒站跑 probe api(第 19 批)原樣',
                        base, frun(j277, Am, U0s, D0), [2], made,
                        ((Am.get('(b) 新增') or [0])[0] == 200 and Am.get('(b) 新增後下拉有它') is False, '新增 %s;新增後下拉有它 %s' % (Am.get('(b) 新增'), Am.get('(b) 新增後下拉有它')))))
    _, made, A = api19('renameok', edit_f(RENAME_OK))
    Am = A.get('277~279') or {}
    out.append(dao_need('(c) 已被引用的機器改名成功 ⇒ 必紅', 'HEAD 樹複本 database.py 改名那一道「被引用就擋」改成永不成立;沙盒站跑 probe api 原樣',
                        base, frun(j277, Am, U0s, D0), [3], made, ((Am.get('(c) 被引用改名') or [0])[0] == 200, '被引用改名 %s' % Am.get('(c) 被引用改名'))))
    _, made, D = uid19('inactin', edit_f(INACT_IN))
    out.append(dao_need('(d) 停用已引用的那筆後新資料下拉仍選得到 ⇒ 必紅', 'HEAD 樹複本 database.py machine_types_grouped() 停用那一批改放進可選那一批;沙盒站 + 真瀏覽器跑 probe ui_d 原樣',
                        base, frun(j277, A0s, U0s, D), [4], made, ((D.get('停用後') or {}).get('下拉有它') is True, '停用後 %s' % D.get('停用後'))))
    _, made, A = api19('delok', edit_f(DEL_OK))
    Am = A.get('277~279') or {}
    out.append(dao_need('(e) 已被引用的刪得掉 ⇒ 必紅', 'HEAD 樹複本 database.py 刪除那一道「被引用就擋」改成永不成立;沙盒站跑 probe api 原樣',
                        base, frun(j277, Am, U0s, D0), [5], made, ((Am.get('(e) 刪被引用') or [0])[0] == 200, '刪被引用 %s' % Am.get('(e) 刪被引用'))))
    _, made, U = ui19('adminbtn', edit_f(ADMINBTN))
    E = U.get('277~279 畫面') or {}
    F = E.get('(f) 維護畫面') or {}
    out.append(dao_need('(f) editor / viewer 維護畫面上有新增 / 儲存鈕 ⇒ 必紅', 'HEAD 樹複本 machine_types_admin.html CAN_EDIT 一律 true(不看後端 can_edit);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j277, A0s, E, D0), [6], made,
                        (all(((F.get(r) or {}).get('新增鈕') or 0) >= 1 for r in ('editor', 'viewer')), '維護畫面 %s' % F)))
    return out, '基線 = probe api / ui / ui_d(第 19 批;seed 基線那一顆庫 + HEAD 樹複本;ui / ui_d 真瀏覽器)'


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, True), 4: (seg04, False), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, True), 8: (seg08, True), 9: (seg09, False), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(9, SEGS, sys.argv[1:]))
