# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 8 批(第 71~80 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 14 批(i210;probe ui40)、第 15 批(i212 / i215 / i219 / i225;probe api / ui)、
第 16 批(i227 / i238 / i239;probe mgrb / ui)、第 17 批(i242 / i243;只讀檔)。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹 / 量表 / 庫複本上**重新量**,經 tools\\redrun_pfunc2.py 另起行程
(落檔夾、狀態檔、量表夾一起換;第 16 批 probe 的 C11 / SRC_TOOLS 在 import 時就算好,也一起換)。
病下在:樹複本(產品碼)/ seed 庫複本 / 量表複本(`3_過程\\工具\\` 那幾支拷到 `沙盒\\redrun\\b08\\`)/
那一刻落檔與規格的記憶體內或沙盒複本 / 截圖夾沙盒複本。
第 5 批起的規矩:破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b08.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import copy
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
import acc_032_recheck_b14 as B14       # noqa: E402
import acc_032_recheck_b15 as B15       # noqa: E402
import acc_032_recheck_b16 as B16       # noqa: E402
import acc_032_recheck_b17 as B17       # noqa: E402

PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
ED = 'ie_model_edit.html'
SRC_TOOLS = os.path.join(R.DC, '3_過程', '工具')
SHOTS = os.path.join(R.DC, '3_過程', '劇本證據')
P13M, P14M, P15M, P16M = ('acc_032_recheck_b13_probe', 'acc_032_recheck_b14_probe', 'acc_032_recheck_b15_probe',
                          'acc_032_recheck_b16_probe')


def box(tag):
    return os.path.join(R.BOX, 'b08', tag)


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
    """HEAD 樹複本(mutate 過)上另起一個行程跑 probe(經 redrun_pfunc2);同一趟同一 tag 只跑一次。回 (落檔夾, 造上去, rc, 樹)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b08_' + tag)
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
        t = None
    CACHE[tag] = (d, made, r.returncode, t)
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
    with R.swap(mod, **sw):
        return R.run(lambda: ([(x['項'], x['結果'], x['got']) for x in fn()], ''))


# ───────────── seed 基線(第 13 批 probe seg_seed;第 14~16 批 probe 要的 state 從這裡來)─────────────
def seed_base():
    ex = [lambda d, t: 'STATE=' + os.path.join(d, 'b13_state.json'), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')]
    return run_probe(P13M, 'seg_seed', 'seed_base', extra=ex)


def seed_state():
    sb = seed_base()[0]
    return json.load(io.open(os.path.join(sb, 'b13_state.json'), encoding='utf-8'))


def state_for(d, t, seed_db=None):
    """那一趟用的 state:seed 基線那一份,root 換成這一趟的樹(seed_db 可換成改過的庫複本)。"""
    s = seed_state()
    s['root'] = t
    if seed_db:
        s['seed_db'] = seed_db
    p = os.path.join(d, 'b13_state.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(s, ensure_ascii=False))
    return 'STATE=' + p


def probe2(mod, fn, out, tag, mutate=None, seed_db=None, more=()):
    ex = [lambda d, t: state_for(d, t, seed_db), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')] + list(more)
    d, made, rc, _ = run_probe(mod, fn, tag, mutate=mutate, extra=ex)
    return d, made, jl(d, out)


def ui40(tag, mutate=None):
    return probe2(P14M, 'seg_ui40', 'b14_ui40.json', 'ui40_' + tag, mutate)


def api15(tag, mutate=None, seed_db=None):
    return probe2(P15M, 'seg_api', 'b15_api.json', 'api15_' + tag, mutate, seed_db)


def ui15(tag, mutate=None):
    return probe2(P15M, 'seg_ui', 'b15_ui.json', 'ui15_' + tag, mutate)


def ui16(tag, mutate=None):
    return probe2(P16M, 'seg_ui', 'b16_ui.json', 'ui16_' + tag, mutate)


def mgrb(tag, src_tools):
    more = [lambda d, t: 'C11=' + os.path.join(d, 'c11'), 'SRC_TOOLS=' + src_tools]
    return probe2(P16M, 'seg_mgrb', 'b16_mgrb.json', 'mgrb_' + tag, None, None, more)


def sp_sec(sp, head, nxt, old, new, count=1):
    """規格(記憶體內)只在 head 那一節(到 nxt 為止)把 old 換成 new;節內恰好 count 次。"""
    i = sp.index(head)
    j = sp.index(nxt, i + len(head))
    blk = sp[i:j]
    n = blk.count(old)
    if n != count:
        raise AssertionError('破壞造不上去:節「%s」裡「%s」出現 %d 次(要 %d 次)' % (head, old[:60], n, count))
    return sp[:i] + blk.replace(old, new) + sp[j:]


def css(tag_rule):
    """ie_model_edit.html 樹複本 <style> 收尾前加一條規則(只動瀏覽器那一份 CSS)。"""
    a = '#grid input[data-i18n-fb="1"]{border-style:dashed !important}\n</style>'
    return edit_f((ED, a, a.replace('</style>', tag_rule + '\n</style>')))


def fake_dir(tag, files, src=SRC_TOOLS):
    """假的量表夾 / 那一刻落檔夾:只放 files 那幾份的複本(copy2);回夾路徑。"""
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for f in files:
        shutil.copy2(os.path.join(src, f), os.path.join(d, f))
    return d


# ───────────── 71 · 40-3(兩層不得混為一談;B14.i210)─────────────
FULL2DISP = ((ED, "' data-full=\"'+(val===null||val===undefined?'':esc(String(val)))+'\"'+",
              "' data-full=\"'+(val===null||val===undefined?'':esc(String(col?fmtCol(val,z,col):fmt(val))))+'\"'+"),
             (ED, "el.setAttribute('data-full', (v===null||v===undefined)?'':String(v));",
              "el.setAttribute('data-full', (v===null||v===undefined)?'':String(fmtCol(v,z,c)));"))
ROUND1 = (DB, "        out['theory_operators'] = st / (div if div is not None\n                                        else mp_divisor(eolr, segment))",
          "        out['theory_operators'] = round(st / (div if div is not None\n                                        else mp_divisor(eolr, segment)), 1)")
# 第 8 批第 1 趟實得:後端取位那一刀(ROUND1)造上去了,但裁斷頁理論人數是前端 recalc() 現算、putVal() 寫進 data-full,
# 後端那個值被蓋掉(data-full 一位小數以內 0 / 17 格)⇒ 第 2 趟改在前端【存值那一步】先四捨五入到一位(顯示層不動)。
ROUND1_FE = ((ED, "' data-full=\"'+(val===null||val===undefined?'':esc(String(val)))+'\"'+",
              "' data-full=\"'+(val===null||val===undefined?'':esc(String(Math.round(val*10)/10)))+'\"'+"),
             (ED, "el.setAttribute('data-full', (v===null||v===undefined)?'':String(v));",
              "el.setAttribute('data-full', (v===null||v===undefined)?'':String(Math.round(v*10)/10));"))


def th_rows(U):
    return (((U.get('40-2a / 40-3 逐頁') or {}).get('cutting') or {}).get('理論人數逐格(分區 / 序 / 畫面 value / data-full / Excel)') or [])


def seg01():
    U0 = ui40('base')[2]
    base = jrun(B14, B14.i210, UI40=U0)
    out = []
    _, made, U1 = ui40('full2disp', edit_f(*FULL2DISP))
    th = [x for x in th_rows(U1) if x[3] not in (None, '')]
    same = sum(1 for x in th if x[2] == x[3])
    out.append(dao_need('① 顯示層的取位寫回值那一層(data-full 寫成畫面顯示的那個值)⇒ 同一格兩個值相等那一格',
                        'HEAD 樹複本 ie_model_edit.html derInput() 與 putVal() 兩處 data-full 改寫成 fmtCol / fmt 之後的字串;沙盒站 + 真瀏覽器跑 probe ui40 原樣',
                        base, jrun(B14, B14.i210, UI40=U1), [0], made,
                        (bool(th) and same == len(th), '裁斷頁理論人數有值的格 %d 格,顯示 == data-full 的 %d 格(例 %s)' % (len(th), same, th[:2]))))
    _, made, U2 = ui40('round1fe', edit_f(*ROUND1_FE))
    th = [x for x in th_rows(U2) if x[3] not in (None, '')]
    dec1 = sum(1 for x in th if len((x[3].split('.') + [''])[1]) <= 1)
    out.append(dao_need('② 把值四捨五入後存回去(畫面存進值那一層之前先取到一位)⇒ 那一格必須翻紅',
                        'HEAD 樹複本 ie_model_edit.html derInput() 與 putVal() 寫 data-full 之前 Math.round(v*10)/10(顯示層 fmtCol 不動);沙盒站 + 真瀏覽器跑 probe ui40 原樣',
                        base, jrun(B14, B14.i210, UI40=U2), [1], made,
                        (bool(th) and dec1 == len(th), '裁斷頁理論人數 data-full 一位小數以內的 %d / %d 格(例 %s);換層前後公式欄 D %s' % (dec1, len(th), th[:2], U2.get('40-3 ② 值那一層換成顯示那一層')))))
    sp1 = sp_sec(B14.SP, '## 32-5 ', '## 32-6 ', '相對誤差 <= 1e-9 才算相同', '相對誤差 <= 1e-9 才算相等')
    out.append(R.dao('③ 規格複本把 32-5 條三改一個字 ⇒ 與錨上逐位元相同那一格', '量表讀到的 10_SPEC(記憶體內)32-5 條三「才算相同」改「才算相等」',
                     base, jrun(B14, B14.i210, UI40=U0, SP=sp1), [2], '才算相同 → 才算相等'))
    out.append(stuck('① 只印一個值 ⇒ 必判不合', '病在量表落檔 ⇒ 本道沒造'))
    return out, '基線 = probe ui40(seed 基線那一顆庫 + HEAD 樹複本,真瀏覽器)+ HEAD 規格原樣'


# ───────────── 72 · 41-1(母體不得寫死,一律現撈;B15.i212)─────────────
SLICE20 = (ED, "(opts||[]).forEach(o=>{", "(opts||[]).slice(0,20).forEach(o=>{")


def seed_db_minus_stitching():
    """seed 基線那一顆庫的複本,machine_type Stitching 段刪一台;回 (路徑, 造上去)。"""
    src = seed_state()['seed_db']
    p = box('db_mt_minus1.db')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        os.remove(p)
    shutil.copyfile(src, p)
    c = sqlite3.connect(p)
    try:
        n0 = c.execute("SELECT COUNT(*) FROM machine_type WHERE segment='Stitching'").fetchone()[0]
        c.execute("DELETE FROM machine_type WHERE id=(SELECT MAX(id) FROM machine_type WHERE segment='Stitching')")
        c.commit()
        n1 = c.execute("SELECT COUNT(*) FROM machine_type WHERE segment='Stitching'").fetchone()[0]
    finally:
        c.close()
    return p, 'machine_type Stitching %d → %d 台' % (n0, n1)


def seg02():
    A0 = api15('base')[2]
    U0 = ui15('base')[2]
    base = jrun(B15, B15.i212, API=A0, UI=U0)
    out = []
    p, made = seed_db_minus_stitching()
    _, _, A1 = api15('mt_minus1', seed_db=p)
    m = A1.get('41-1 machine_type 逐段') or {}
    out.append(dao_need('① 三格合計不等於本節寫的那個數(字典少一台)', 'seed 基線那一顆庫的複本(沙盒)machine_type Stitching 段刪一台;probe api 原樣用它當沙盒站的庫',
                        base, jrun(B15, B15.i212, API=A1, UI=U0), [0], made,
                        (m.get('Stitching') == 19, '沙盒站現撈 machine_type 逐段 %s' % m)))
    add = "\n\ndef _redrun_mt_fixed(mt_rows):\n    return len(mt_rows) == 20   # machine_type Stitching 寫死 20\n"
    db1 = B15.DB + add
    out.append(R.dao('② 產品碼複本加一處把 20 當機台清單長度用 ⇒ 反面掃描處數 = 0 那一格',
                     '量表讀到的 HEAD database.py(記憶體內)文末加一支 len(mt_rows) == 20', base, jrun(B15, B15.i212, API=A0, UI=U0, DB=db1), [1],
                     ('(文末)', add.strip()[:160])))
    _, made, U2 = ui15('slice20', edit_f(SLICE20))
    a = U2.get('41-1 ③ 加一台之後 針車頁') or {}
    out.append(dao_need('③ machine_type 加一台之後那三格不跟著變(下拉寫死只取前 20 台)', 'HEAD 樹複本 ie_model_edit.html srcSelect() 選項清單 .slice(0,20);沙盒站 + 真瀏覽器跑 probe ui 原樣(probe 自己在字典加一台)',
                        base, jrun(B15, B15.i212, API=A0, UI=U2), [2], made,
                        (a.get('第二層選項數(去重)') == [20] and a.get('字典該段') == 21, '加一台之後 針車頁第二層選項數 %s / 字典該段 %s' % (a.get('第二層選項數(去重)'), a.get('字典該段')))))
    out.append(stuck('① 第二層選項數是手打名單 ⇒ 必判不合', '病在量表寫法(名單手打)⇒ 本道沒造'))
    return out, '基線 = probe api / ui(seed 基線那一顆庫 + HEAD 樹複本;ui 真瀏覽器)+ HEAD 產品碼原樣'


# ───────────── 73 · 42-2(寫死 8 個彙總鍵;B15.i215)─────────────
NOZACT = (DB, "                    'zone_actual': z_actual if z_has_actual else None,   # ★C-951/42-2\n", "")
SEGR2 = ((DB, "'seg_theory': seg_theory,       # ★C-951/42-2:輸出不取位", "'seg_theory': round(seg_theory, 2),       # ★C-951/42-2:輸出不取位"),
         (DB, "'seg_mp': seg_theory}", "'seg_mp': round(seg_theory, 2)}"))
MPR2 = (DB, "'seg_mp': seg_theory}", "'seg_mp': round(seg_theory, 2)}")


def seg03():
    A0 = api15('base')[2]
    base = jrun(B15, B15.i215, API=A0)
    out = []
    _, made, A1 = api15('nozact', edit_f(NOZACT))
    ag = A1.get('42-2 / 42-5 彙總鍵') or {}
    miss = sum(1 for x in ag.values() for z in x.get('分區') or [] if z.get('zone_actual') == '〔缺鍵〕')
    out.append(dao_need('① ie 端點少回一個鍵(zone_actual)⇒ 逐鍵印值那一格', 'HEAD 樹複本 database.py get_model_ie_sheet() 分區那一層拿掉 zone_actual;probe api 原樣',
                        base, jrun(B15, B15.i215, API=A1), [0], made, (miss > 0, '四段分區 zone_actual 缺鍵 %d 處' % miss)))
    _, made, A2 = api15('segr2', edit_f(*SEGR2))
    st = ((A2.get('42-2 / 42-5 彙總鍵') or {}).get('stf') or {}).get('頂層鍵') or {}
    out.append(dao_need('② 其中一鍵(seg_theory)回來前先取位 ⇒ 與 seg_ie_sec ÷ 除數自算值比到 1e-9 那一格',
                        'HEAD 樹複本 database.py seg_theory 回傳前 round(…, 2)(seg_mp 同一個值一起取,只讓 ② 那一點變);probe api 原樣',
                        base, jrun(B15, B15.i215, API=A2), [1], made,
                        (st.get('seg_theory') is not None and round(st['seg_theory'], 2) == st['seg_theory'], 'stf seg_theory %s / seg_ie_sec %s' % (st.get('seg_theory'), st.get('seg_ie_sec')))))
    _, made, A3 = api15('mpr2', edit_f(MPR2))
    ag = A3.get('42-2 / 42-5 彙總鍵') or {}
    neq = [sg for sg, x in ag.items() if x['頂層鍵'].get('seg_mp') != x['頂層鍵'].get('seg_theory')]
    out.append(dao_need('③ 只讓 seg_mp 取位、seg_theory 不取 ⇒ 兩格逐位元相同那一格', 'HEAD 樹複本 database.py seg_mp 回傳前 round(…, 2)、seg_theory 不動;probe api 原樣',
                        base, jrun(B15, B15.i215, API=A3), [2], made, (bool(neq), 'seg_mp ≠ seg_theory 的段 %s' % neq)))
    out.append(stuck('① 只看本段把鍵列齊 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    out.append(stuck('② 拿顯示值去比 ⇒ 必判不合', '病在量表寫法 ⇒ 本道沒造'))
    return out, '基線 = probe api(seed 基線那一顆庫 + HEAD 樹複本)NOMERGE 四段'


# ───────────── 74 · 43-A(這張表本身就是判準;B15.i219)─────────────
def seg04():
    base = jrun(B15, B15.i219)
    sp1 = sp_sec(B15.SP, '### ★★43-A ', '### ★★43-2 ', '| 4 | 不插隊,照原訂 | ★★已落地 · 測試站規格.md |', '| 4 | 不插隊,照原訂 |  |')
    out = [R.dao('① 那張表複本把第三欄「落地在哪」第 4 列清空 ⇒ 機械掃空格 = 0 那一格', '量表讀到的 10_SPEC(記憶體內)43-A 第 4 列第三欄清空',
                 base, jrun(B15, B15.i219, SP=sp1), [0], '★★已落地 · 測試站規格.md → (空)'),
           stuck('② 第四欄寫「要」的五題拿本條當碼那一刀已驗 ⇒ 必判不合', '病在報告寫法(本條判定只掃第三欄,不碰五題的碼)⇒ 本道沒造')]
    return out, '基線 = HEAD 10_SPEC 原樣'


# ───────────── 75 · 45-2(三個帳號刪除;B15.i225)─────────────
def grep_in(t):
    og = B15.git

    def g(*a, cwd=None):
        if a and a[0] == 'grep':
            return og(*((a[0], '--no-index') + tuple(a[1:])), cwd=t)
        return og(*a, cwd=cwd) if cwd else og(*a)
    return g


def seg05():
    base = jrun(B15, B15.i225)
    out = []
    # ① 樹複本多放一處 s7ed,清單有沒有跟著多
    t0 = R.tree('b08_s7_clean')
    n0 = len([x for x in grep_in(t0)('grep', '-n', '-I', '-E', 's7ed\\b|s7mgr|s7adm', '--', '.', ':!tools', ':!data')[1].splitlines() if x.strip()])
    t1 = R.tree('b08_s7_more')
    R.wr(os.path.join(t1, 'redrun_b08_s7.md'), 'redrun:多放一處 s7ed\n')
    r1 = jrun(B15, B15.i225, git=grep_in(t1))
    n1 = len([x for x in grep_in(t1)('grep', '-n', '-I', '-E', 's7ed\\b|s7mgr|s7adm', '--', '.', ':!tools', ':!data')[1].splitlines() if x.strip()])
    out.append(dao_need('① 樹複本多放一處 s7ed 而清單沒跟著多 ⇒ 必判不合', 'HEAD 樹複本根目錄加一份檔寫「s7ed」;判定的 git grep 指到樹複本(--no-index)',
                        base, r1, [0], ('(新檔)', 'redrun_b08_s7.md:redrun:多放一處 s7ed'),
                        (n1 == n0, '清單機械產生:乾淨樹複本 %d 行 → 多放一處之後 %d 行(跟著多了)' % (n0, n1))))
    cleanup(t0, t1)
    # ② 種子複本留著建其中一個帳號 ⇒ 重起後那三個沒回來那一格
    t2 = R.tree('b08_s7_seed')
    made = R.edit(os.path.join(t2, 'station.py'), "c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()\nprint('SEED_OK')",
                  "c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()\ndb.create_user('s7ed', 's7ed', 'data_entry', os.urandom(8).hex())\nprint('SEED_OK')")
    sdb = box('db_s7_seed.db')
    if os.path.exists(sdb):
        os.remove(sdb)
    shutil.copyfile(seed_state()['seed_db'], sdb)
    st_src = R.rd(os.path.join(t2, 'station.py'))
    seed_tpl = re.search(r"SEED = r'''(.*?)'''", st_src, re.S).group(1)
    fb = os.path.join(t2, 'flask_backend')
    r = subprocess.run([PY, '-c', seed_tpl % {'fb': fb, 'db': sdb}], cwd=fb, capture_output=True, encoding='utf-8', errors='replace',
                       timeout=300, env=dict(os.environ, PYTHONIOENCODING='utf-8'))

    def one_user(u):
        c = sqlite3.connect('file:%s?mode=ro' % sdb.replace('\\', '/'), uri=True)
        try:
            return c.execute('SELECT COUNT(*) FROM sys_users WHERE username=?', (u,)).fetchone()[0]
        finally:
            c.close()
    back = one_user('s7ed')
    out.append(dao_need('② 種子複本留著建其中一個帳號(s7ed)⇒ 重起後那三個沒回來那一格',
                        'HEAD 樹複本 station.py SEED 加一行 create_user(\'s7ed\');用那一份 SEED 對 seed 基線庫的複本(沙盒)跑一次 = 站重起的建結構那一步;判定讀的 station.py 指樹複本、查帳號的庫指那一份複本',
                        base, jrun(B15, B15.i225, ROOT=t2, one_user=one_user), [1], made,
                        ('SEED_OK' in (r.stdout or '') and back == 1, 'SEED 跑完 %s;沙盒庫 s7ed %d 列' % ('SEED_OK' in (r.stdout or ''), back))))
    cleanup(t2, sdb)
    # ③ 多刪一列
    fa = fake_dir('arc_c1081', ['C1081_出口量表.json'], src=B15.ARC)
    p = os.path.join(fa, 'C1081_出口量表.json')
    E = json.load(io.open(p, encoding='utf-8'))
    hit = [x for x in E if x.get('#') == 'E10']
    hit[0]['實得'], hit[0]['判'] = '11→7 / 24→13', '不合'
    io.open(p, 'w', encoding='utf-8').write(json.dumps(E, ensure_ascii=False, indent=1))
    out.append(R.dao('③ 多刪一列 ⇒ 刪後逐格比不見的恰好那 3 列那一格', '那一刻落檔 C1081_出口量表.json 複本(沙盒)E10 記成量表多刪一列時會落的樣子(實得 11→7、判 不合);判定讀的封存夾指這一份',
                     base, jrun(B15, B15.i225, ARC=fa), [2], ('E10 實得 11→8 / 24→13 判 合', 'E10 實得 11→7 / 24→13 判 不合')))
    cleanup(fa)
    out.append(stuck('② 省略改種子後站重起那一趟 ⇒ 必判不合', '病在量表走法(本條判定讀 station.py 字面 + 5140 現庫,沒有重起那一趟可省)⇒ 本道沒造'))
    out.append(stuck('護欄:沒先數署名欄掛了幾筆 / 動的不是 station.db 複本 / 先刪列後改種子 ⇒ 必判不合', '病在那一圈的走法與順序(那一刻已做完,判定只讀落檔)⇒ 本道沒造'))
    return out, '基線 = HEAD 樹(git grep)+ HEAD station.py + 5140 現庫唯讀查帳號 + 那一刻落檔 C1081_出口量表.json 原樣'


# ───────────── 76 · 46-1(五條機械條文;B16.i227)─────────────
TOOL = '_c991_step12_mgr_b.py'
ORIG = '_C1018_ORIG_c991_step12_mgr_b.py'
ASSERT = ("    if RES['開場']['那個資料夾']:\n        raise Bad('母體不成立:%s 開場就已經有",
          "    if False:\n        raise Bad('母體不成立:%s 開場就已經有")


def tools16(tag, old=None, new=None):
    d = fake_dir('t16_' + tag, [ORIG, TOOL])
    made = R.edit(os.path.join(d, TOOL), old, new) if old else '原樣'
    return d, made


def seg06():
    M0 = mgrb('base', fake_dir('t16_mgrb_base', [TOOL]))[2]
    base = jrun(B16, B16.i227, MGRB=M0)
    out = []
    d, made = tools16('face', "    chk('6e', ", "    chk('6g', ")
    out.append(R.dao('① 工具複本把那一支判準面改一個位元 ⇒ rule_face 逐位元比那一格', '`_c991_step12_mgr_b.py` 複本(沙盒)chk(\'6e\' 改 chk(\'6g\'(e→g 一個位元);判定讀的量表夾指這一份(改前那一份原樣)',
                     base, jrun(B16, B16.i227, MGRB=M0, TOOLS=d), [0], made))
    d, made = tools16('notag', "OFFDIR = r'D:\\smartpn-station\\bk_c991_mgr_' + _RUNTAG", "OFFDIR = r'D:\\smartpn-station\\bk_c991_mgr'")
    out.append(R.dao('② 樣本名不含 _RUNTAG ⇒ 兩格同時成立那一格', '`_c991_step12_mgr_b.py` 複本(沙盒)OFFDIR 拿掉 + _RUNTAG;判定讀的量表夾指這一份',
                     base, jrun(B16, B16.i227, MGRB=M0, TOOLS=d), [1], made))
    d, made = tools16('asr1', '開場就已經有 %d 個檔', '開場就已經有 %d 份檔')
    out.append(R.dao('② 把開場斷言改一個字 ⇒ 兩格同時成立那一格', '`_c991_step12_mgr_b.py` 複本(沙盒)開場斷言「個檔」改「份檔」;判定讀的量表夾指這一份',
                     base, jrun(B16, B16.i227, MGRB=M0, TOOLS=d), [1], made))
    st = fake_dir('t16_mgrb_noasr', [TOOL])
    made = R.edit(os.path.join(st, TOOL), *ASSERT)
    M3 = mgrb('noasr', st)[2]
    r = (M3.get('跑') or {})
    kp = [k for k in r if '指回' in k]
    got = r[kp[0]] if kp else {}
    out.append(dao_need('③ 樣本指回一個已經存在的名字 ⇒ 開場斷言必須當場 Bad;那一道擋拿掉 ⇒ 不 Bad', '`_c991_step12_mgr_b.py` 複本(沙盒)開場斷言那一道 if 改成永不成立;probe mgrb 原樣用它跑(DB 指沙盒、瀏覽器那一步換成擋板)',
                        base, jrun(B16, B16.i227, MGRB=M3), [2], made,
                        (bool(got) and got.get('結果') != 'Bad', '指回 bk_c991_mgr 那一趟 結果 %s(%s)' % (got.get('結果'), str(got.get('訊息'))[:80]))))
    out.append(stuck('① 只宣稱判準相同、沒印改前改後兩邊 sha ⇒ 必判不合', '病在報告寫法 ⇒ 本道沒造'))
    return out, '基線 = `3_過程\\工具\\` 那兩支原樣 + probe mgrb(seed 基線那一顆庫的沙盒複本、量表原樣)'


# ───────────── 77 · 49-3(四頁籤 × 三時點;B16.i238)/ 78 · 49-6(B16.i239)─────────────
TOP6 = '#tabs{top:calc(var(--top-h) + 6px) !important}'
Z1 = '#tabs{z-index:1 !important}'
TOP0 = '#tabs{top:0 !important}'
TOPGAP = '.top{top:14px !important}'
TABSOUT = '#tabs{top:-20px !important}'
NOCLICK = (ED, "onclick=\"setSeg(\\''+k+'\\')\"", "onclick=\"0&&setSeg(\\''+k+'\\')\"")


def pts16(U):
    g = U.get('49-3/49-6') or {}
    return [p for s in B16.SEGS for p in g.get(s) or []]


def seg07():
    U0 = ui16('base')[2]
    base = jrun(B16, B16.i238, UI=U0)
    out = []
    _, made, U = ui16('top6', css(TOP6))
    ps = pts16(U)
    out.append(dao_need('① #tabs 捲到一半時 top 與頂欄實高差 > 1 px ⇒ 那一格', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣' % TOP6,
                        base, jrun(B16, B16.i238, UI=U), [0], made,
                        (any(abs(p['tabsTop'] - p['topH']) > 1 for p in ps), '12 個時點 tabsTop %s / 頂欄實高 %s' % (sorted({p['tabsTop'] for p in ps}), sorted({p['topH'] for p in ps})))))
    _, made, U = ui16('z1', css(Z1))
    ps = pts16(U)
    hit = sum(p['hit'] for p in ps)
    zr = jrun(B16, B16.i238, UI=U)
    out.append(dao_need('② #tabs 的 z-index 調到低於 th.frz ⇒ ② 那一格必須翻不過', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣' % Z1,
                        base, zr, [1], made, (hit < 48, '12 個時點頁籤中心命中自己合計 %d / 48;tabsZ %s' % (hit, sorted({p['tabsZ'] for p in ps})))))
    _, made, U = ui16('top0', css(TOP0))
    ps = pts16(U)
    out.append(dao_need('③ 頁籤列的 top 調成 0 ⇒ 那條縫 = 0 px 必須翻不過', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣' % TOP0,
                        base, jrun(B16, B16.i238, UI=U), [2], made, (any(p['gap'] != 0 for p in ps), '12 個時點縫 %s' % sorted({p['gap'] for p in ps}))))
    out.append(dao_need('④ 某顆頁籤中心被 th 蓋住 ⇒ 4 之 4 那一格', '同 ② 那一趟(#tabs z-index 壓到 1,捲動後頁籤被 th 蓋住)',
                        base, zr, [3], CACHE['ui16_z1'][1], (hit < 48, '12 個時點頁籤中心命中自己合計 %d / 48' % hit)))
    _, made, U = ui16('noclick', edit_f(NOCLICK))
    g = U.get('49-3/49-6') or {}
    out.append(dao_need('⑤ 按某顆頁籤後 data-zone 集合沒換 ⇒ 逐次不同那一格', 'HEAD 樹複本 ie_model_edit.html renderTabs() 四顆鈕 onclick 改成不切段(0&&setSeg);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, jrun(B16, B16.i238, UI=U), [4], made,
                        (g.get('⑤ 逐次不同') is False, '逐次分區數 %s、逐次不同 %s' % (g.get('⑤ 四顆逐顆按 分區集合'), g.get('⑤ 逐次不同')))))
    out.append(stuck('只量三個時點其中兩個、或只走三個頁籤 ⇒ 必判不合', '病在量表走法 ⇒ 本道沒造'))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本,editor 真登入、真瀏覽器)四頁籤 × 三時點'


def seg08():
    U0 = ui16('base')[2]
    base = jrun(B16, B16.i239, UI=U0)
    out = []
    _, made, U = ui16('z1', css(Z1))
    ps = pts16(U)
    bad_a = [(p['tabsZ'], p['thZmax']) for p in ps if p['thInter'] and p['tabsZ'] <= p['thZmax']]
    hit = sum(p['hit'] for p in ps)
    r = jrun(B16, B16.i239, UI=U)
    out.append(dao_need('②-a 只動瀏覽器那一份把 .tabs 的 z-index 調到不大於某顆相交 th ⇒ 那一時點', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣(與第 77 條 ② 同一趟)' % Z1,
                        base, r, [0], made, (bool(bad_a), '有相交且 .tabs z ≤ th 最大 z 的時點 %d 個 %s' % (len(bad_a), bad_a[:3]))))
    out.append(dao_need('②-b 某顆頁籤中心被 th 蓋住 ⇒ 48 之 48 那一格', '同上一趟', base, r, [1], made, (hit < 48, '命中自己合計 %d / 48' % hit)))
    _, made, U = ui16('topgap', css(TOPGAP))
    ps = pts16(U)
    out.append(dao_need('②-c 把頂欄 rect.top 推離 0(上方留空白帶)⇒ 那一張', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣' % TOPGAP,
                        base, jrun(B16, B16.i239, UI=U), [2], made,
                        (any(p['topRectTop'] != 0 for p in ps), '12 個時點頂欄 rect.top %s' % sorted({p['topRectTop'] for p in ps}))))
    _, made, U = ui16('tabsout', css(TABSOUT))
    ps = pts16(U)
    out.append(dao_need('②-c 頁籤列一部分落在視窗外 ⇒ 那一張', 'HEAD 樹複本 ie_model_edit.html CSS 加 %s;沙盒站 + 真瀏覽器跑 probe ui 原樣' % TABSOUT,
                        base, jrun(B16, B16.i239, UI=U), [2], made,
                        (any(not p['tabsInView'] for p in ps), '12 個時點 tabsInView %s、tabsTop %s' % (sorted({p['tabsInView'] for p in ps}), sorted({p['tabsTop'] for p in ps})))))
    out.append(stuck('②-d 本來就據實不過,不得為了它改判準', '49-11 裁定 ②-d 作廢,判定不量(本道照紅向欄逐字不造)'))
    out.append(stuck('12 個時點少量一點、或回頭拿原 ②「相交面積 = 0」當判準 ⇒ 必判不合', '病在量表走法 / 判準 ⇒ 本道沒造'))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本,editor 真登入、真瀏覽器)12 個時點'


# ───────────── 79 · 49-11(裁定;B17.i242)─────────────
PEND = ('00_未完事項.md', '00_現在狀態.md', '00_任務順序.md')
A02 = os.path.join('shots_20261003_C1262_第九則〇', 'A02_editor_cutting_bottom_viewport.png')
A02F = os.path.join('shots_20261003_C1262_第九則〇', 'A02_editor_cutting_bottom_fullpage.png')


def fake_shots(tag, dirs):
    root = box('shots_' + tag)
    if os.path.isdir(root):
        R.rmtree(root)
    os.makedirs(root)
    for d in dirs:
        shutil.copytree(os.path.join(SHOTS, d), os.path.join(root, d), copy_function=shutil.copy2)
    return root


def seg09():
    base = jrun(B17, B17.i242)
    out = []
    sp1 = sp_sec(B17.SP, '### 49-11 ', '### 49-12 ', '**127**', '127(推的)')
    out.append(R.dao('① 四條路其中一條(丁 127)拿掉現量數字、只寫【推的】', '量表讀到的 10_SPEC(記憶體內)49-11 那張表「**127**」改「127(推的)」',
                     base, jrun(B17, B17.i242, SP=sp1), [0], '**127** → 127(推的)'))
    fd = fake_dir('dc_pend', PEND, src=R.DC)
    os.makedirs(os.path.join(fd, '3_過程'))
    add = '\n| 49-6 ②-d | 頁籤帶與 th 相交那一條還沒治好(未完成) |\n'
    io.open(os.path.join(fd, '00_任務順序.md'), 'a', encoding='utf-8', newline='').write(add)
    out.append(R.dao('② 下一棒把 49-6【②-d】列回未完成項', '00_任務順序.md 複本(沙盒)文末加一列「49-6 ②-d … 未完成」;判定讀的 DC 根指這一份(其餘兩份原樣複本)',
                     base, jrun(B17, B17.i242, DC=fd), [1], ('(文末)', add.strip())))
    cleanup(fd)
    ln = [x for x in B17.SP[B17.SP.index('### 49-10 '):B17.SP.index('### 49-11 ')].split('\n') if '④' in x and '②-d' in x]
    sp2 = sp_sec(B17.SP, '### 49-10 ', '### 49-11 ', ln[0] + '\n', '') if len(ln) == 1 else None
    if sp2 is None:
        out.append(stuck('② 把 49-10【驗收】④ 那一句刪掉', '破壞造不上去:49-10 節內帶 ④ 與 ②-d 的行 %d 行(要 1 行)' % len(ln)))
    else:
        out.append(R.dao('② 把 49-10【驗收】④ 那一句刪掉', '量表讀到的 10_SPEC(記憶體內)49-10 節「④ 49-6【②-d】仍然不過…」那一行刪掉',
                         base, jrun(B17, B17.i242, SP=sp2), [1], (ln[0].strip()[:160], '(刪掉)')))
    fs = fake_shots('a02_gone', ['shots_20261003_C1262_第九則〇'])
    os.remove(os.path.join(fs, A02))
    out.append(R.dao('③ 給 Jim 的那一批圖裡裁斷頁【捲到底】換成 _fullpage 那一張(_viewport 那一張抽掉,只剩 _fullpage)', '劇本證據 C1262 第九則〇 夾複本(沙盒)刪掉 A02 _viewport、留 A02 _fullpage;判定讀的截圖根指這一份',
                     base, jrun(B17, B17.i242, SHOTS=fs), [2], ('A02_editor_cutting_bottom_viewport.png 在', 'A02 只剩 _fullpage')))
    cleanup(fs)
    fs = fake_shots('a02_swap', ['shots_20261003_C1262_第九則〇'])
    shutil.copyfile(os.path.join(fs, A02F), os.path.join(fs, A02))
    same = B17.fsha(os.path.join(fs, A02)) == B17.fsha(os.path.join(fs, A02F))
    out.append(dao_need('③ 給 Jim 的那一批圖裡裁斷頁【捲到底】換成 _fullpage 那一張(檔名照舊、內容換成 _fullpage)', '劇本證據 C1262 第九則〇 夾複本(沙盒)A02 _viewport 那一份內容換成 A02 _fullpage 的位元組;判定讀的截圖根指這一份',
                        base, jrun(B17, B17.i242, SHOTS=fs), [2], ('A02 _viewport 位元組', 'A02 _fullpage 位元組(檔名 _viewport)'),
                        (same, 'A02 _viewport sha256 前 16 = _fullpage:%s' % same)))
    cleanup(fs)
    return out, '基線 = HEAD 10_SPEC + DC 四份清單 + 劇本證據原樣'


# ───────────── 80 · 49-12(五條機械;B17.i243)─────────────
D1, D3 = 'shots_20261003_C1260_reshot_第1趟', 'shots_20261003_C1260_reshot_第3趟'
V44, V51 = '44重截_步驟4_manager_駁回後審核記錄_viewport.png', '51重截_步驟4_manager_核准後審核記錄_viewport.png'
F51 = '51重截_步驟4_manager_核准後審核記錄_fullpage.png'
TV, TF = '_選別度_高頁_審核記錄全部_viewport.png', '_選別度_高頁_審核記錄全部_fullpage.png'
OLD44 = os.path.join(SHOTS, 'shots_20261002_C1255_dongxian', '44_步驟4_manager_駁回後佇列.png')
RJ = '_c1260_reshot_out.json'


def shots_cp(tag, dst, src):
    """第 1 / 3 趟夾複本,dst 那一張的位元組換成 src 那一張(src 可為絕對路徑);回 (根, 造上去)。"""
    fs = fake_shots(tag, [D1, D3])
    sp = src if os.path.isabs(src) else os.path.join(fs, D3, src)
    a = B17.fsha(os.path.join(fs, D3, dst))
    shutil.copyfile(sp, os.path.join(fs, D3, dst))
    b = B17.fsha(os.path.join(fs, D3, dst))
    return fs, ('第 3 趟 %s sha %s' % (dst, a), '換成 %s 的位元組 → sha %s' % (os.path.basename(sp), b))


def rj_cp(tag, fn):
    d = fake_dir('t17_' + tag, [RJ])
    p = os.path.join(d, RJ)
    J = json.load(io.open(p, encoding='utf-8'))
    made = fn(J)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(J, ensure_ascii=False, indent=1))
    return d, made


def seg10():
    base = jrun(B17, B17.i243)
    out = []
    fs, made = shots_cp('v51eq44', V51, V44)
    out.append(R.dao('① 重截兩張 _viewport 換成同一張 ⇒ sha256 不同那一格', '劇本證據第 1 / 3 趟夾複本(沙盒)第 3 趟 51 _viewport 換成 44 _viewport 的位元組;判定讀的截圖根指這一份',
                     base, jrun(B17, B17.i243, SHOTS=fs), [0], made))
    cleanup(fs)

    def only3(J):
        a = J['hist_text_reject']
        J['hist_text_reject'] = '已駁回'
        return (a[:80], '已駁回')
    d, made = rj_cp('rej3', only3)
    out.append(R.dao('② 駁回那一張頁上只剩【已駁回】三個字、駁回原因原文不在', '`_c1260_reshot_out.json` 複本(沙盒)hist_text_reject 只留「已駁回」;判定讀的量表夾指這一份',
                     base, jrun(B17, B17.i243, TOOLS=d), [1], made))
    cleanup(d)

    full = {}

    def nopass(J):
        a = J['hist_text_approve']
        J['hist_text_approve'] = a.replace('通過', '')
        full['前'], full['後'] = a, J['hist_text_approve']      # 狀態斷言用全文(第 8 批第 1 趟拿截斷 80 字比,誤判沒造上去)
        return ('「通過」%d 處' % a.count('通過'), '「通過」%d 處' % J['hist_text_approve'].count('通過'))
    d, made = rj_cp('nopass', nopass)
    out.append(dao_need('② 兩張其中一張不含【通過】', '`_c1260_reshot_out.json` 複本(沙盒)hist_text_approve 拿掉「通過」;判定讀的量表夾指這一份',
                        base, jrun(B17, B17.i243, TOOLS=d), [1], made,
                        ('通過' in full['前'] and '通過' not in full['後'], '核准頁 innerText「通過」%d 處 → %d 處' % (full['前'].count('通過'), full['後'].count('通過')))))
    cleanup(d)
    fs, made = shots_cp('diffeq', TV, V44)
    out.append(R.dao('③ 兩個不同畫面的截圖換成同一張 ⇒ 不同畫面之間相同 = 0 那一格', '劇本證據第 1 / 3 趟夾複本(沙盒)第 3 趟 高頁 _viewport 換成 44 _viewport 的位元組;判定讀的截圖根指這一份',
                     base, jrun(B17, B17.i243, SHOTS=fs), [2], made))
    cleanup(fs)

    def nogeo(J):
        n = len(J['shots_all'])
        J['shots_all'] = [x for x in J['shots_all'] if not x['screen'].startswith('44重截')]
        return ('shots_all %d 筆' % n, 'shots_all 拿掉 44 那個畫面 → %d 筆' % len(J['shots_all']))
    d, made = rj_cp('nogeo', nogeo)
    out.append(R.dao('③ 同一畫面那一對相同卻量不出 scrollHeight <= clientHeight ⇒ 必判不合', '`_c1260_reshot_out.json` 複本(沙盒)shots_all 拿掉 44 那個畫面的幾何;判定讀的量表夾指這一份',
                     base, jrun(B17, B17.i243, TOOLS=d), [2], made))
    cleanup(d)
    fs, made = shots_cp('talleq', TF, TV)
    out.append(R.dao('④ scrollHeight > clientHeight 的畫面上兩張 sha 相同(full_page 沒作用)', '劇本證據第 1 / 3 趟夾複本(沙盒)第 3 趟 高頁 _fullpage 換成同一畫面 _viewport 的位元組;判定讀的截圖根指這一份',
                     base, jrun(B17, B17.i243, SHOTS=fs), [3], made))
    cleanup(fs)
    fs, made = shots_cp('old44', F51, OLD44)
    out.append(R.dao('⑤ 舊 44 那一張混進本輪截圖 ⇒ 相同 = 0 那一格', '劇本證據第 1 / 3 趟夾複本(沙盒)第 3 趟 51 _fullpage 換成舊 44(C1255 dongxian 那一張)的位元組;判定讀的截圖根指這一份',
                     base, jrun(B17, B17.i243, SHOTS=fs), [4], made))
    cleanup(fs)
    return out, '基線 = 劇本證據第 1 / 3 趟原樣 + `_c1260_reshot_out.json` 原樣 + 第 17 批 uiV 落檔'


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False),
        6: (seg06, False), 7: (seg07, True), 8: (seg08, True), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(8, SEGS, sys.argv[1:]))
