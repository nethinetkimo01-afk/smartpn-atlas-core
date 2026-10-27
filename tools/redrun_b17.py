# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 17 批(第 161~170 條;SPEC §8-4-2 ~ §8-4-12)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
借「查 · 已實作退回」現成量表的 4 條(判法逐字照用,只把它讀的路徑 / 落檔夾換成複本):
  162 §8-4-5 = acc_032_recheck_b04.seg12、166 §8-4-7c = b04.seg13、169 §8-4-8-c = acc_032_recheck_b05.seg03、
  170 §8-4-12 = b05.seg10(畫面 = b05_probe.roles12 原樣經 redrun_b17_probe 跑變體;API = b05_http 主趟當場重跑)。
167 §8-4-7d 量表 = 驗收欄指名的 DC\\3_過程\\工具\\_c1083_verify.py 文字複本(讀寫路徑換成沙盒,其餘逐字)。
其餘 5 條(161、163、164、165、168)照各條驗收方式欄逐字寫量表 j1NN(),驗收欄每一個子項怎麼量寫在 docstring。
瀏覽器的 4 條(161、163、168、170)先由 tools\\redrun_b17_probe.py 經 heavy.py run 4 量好落檔,本支只讀。
166 V8 對照組由 tools\\redrun_b17_http.py 量好落檔(Flask test_client)。
基線那一子項本身不過 ⇒ 那一道照判法第 2 步記 跑不了(基線本身不過),不再造破壞。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b17.py [--seg N ...] [--redo]
"""
import contextlib
import copy
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b04 as B4        # noqa: E402
import acc_032_recheck_b05 as B5        # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
TOOLS = os.path.join(DC, '3_過程', '工具')
SPEC = R.SPEC
PBOX = os.path.join(R.BOX, 'b17', 'probe')
HBOX = os.path.join(R.BOX, 'b17', 'http')
LIVE = R.LIVE
OLD4 = ('s7ed', 's7mgr', 's7adm', 's7view')
ROLE4 = ('editor', 'manager', 'admin', 'viewer')


def box(*a):
    p = os.path.join(R.BOX, 'b17', *a)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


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


def dao_need(name, how, base, broken, idx, made, need=None, flip_on=(F,)):
    nb = need_base(name, how, base, idx)
    if nb:
        return nb
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:紅向欄要的那個狀態沒出現 —— %s' % str(need[1])[:300])
        d['造上去'] = made
        return d
    d = R.dao(name, how, base, broken, idx, made, flip_on)
    if need is not None:
        d['狀態出現'] = str(need[1])[:300]
    return d


def jload(p):
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def probe(grp, var, fn):
    """探針落檔:{grp}_{var}\\fn;_done.json rc 0 且 HEAD 相同才算數(否則丟例外 ⇒ 該段記紅向程式錯)。"""
    vb = os.path.join(PBOX, '%s_%s' % (grp, var))
    mk = jload(os.path.join(vb, '_done.json'))
    if not mk or mk.get('rc') != 0:
        raise RuntimeError('探針 %s/%s 沒有跑成(%s)' % (grp, var, mk))
    d = jload(os.path.join(vb, fn))
    meta = jload(os.path.join(vb, 'variant.json')) or {}
    return d, meta, vb


def tree_patch(tag, rel, old, new=None, append=None):
    t = R.tree('b17_%s' % tag)
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    if append is not None:
        out = src + append
    else:
        if '\r\n' in src and '\n' in old and src.count(old) == 0:
            old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
        n = src.count(old)
        if n != 1:
            R.rmtree(t)
            raise AssertionError('破壞造不上去:%s 裡「%s」命中 %d 處' % (rel, old[:60], n))
        out = src.replace(old, new)
    io.open(p, 'w', encoding='utf-8', newline='').write(out)
    return t, out != src


# ───────────── 161 · SPEC §8-4-2(自寫量表;瀏覽器 —— 探針 redrun_b17_probe submit)─────────────
GATES = (('g1', '①', '名稱空白→擋'), ('g2', '②', '水蜘蛛沒填人數→擋'), ('g3', '③', '填一半→擋'), ('g4', '④', '整列全空→擋'))


def j161(d):
    """驗收(照抄原文 8-4-2【驗收】):★同一趟量到三件:缺格 > 0 · 送得出去 · 畫面看得到缺哪幾格 —— 三件缺一則不合。
    同一趟 = 探針一趟:editor 真畫面按【送審】那一次的回應(缺格數 missing_count)、同一次之後庫裡 pending 多幾列、
    同一次之後畫面(#msg / #badnote 看得見的字)。【缺哪幾格】= 回應 missing 前 3 格的 where(段／分區／第幾道)至少一個出現在看得見的字裡。"""
    r = d.get('回應') or {}
    j = r.get('json') or {}
    miss = j.get('missing') or []
    n = j.get('missing_count') or 0
    p0, p1 = d.get('pending 前→後') or [None, None]
    sent = r.get('http') == 200 and j.get('ok') is True and (p1 or 0) > (p0 or 0)
    seen = ' '.join(x.get('text', '') for x in (d.get('#msg') or {}, d.get('#badnote') or {}) if x.get('visible'))
    hit = [m['where'] for m in miss[:3] if m.get('where') and m['where'] in seen]
    a = ('缺格 > 0(同一趟送審回應 missing_count)', (pf(n > 0), '缺格 %s 格' % n))
    b = ('送得出去(HTTP 200 ok 且那個 Model 的 pending 多了)', (pf(sent), 'HTTP %s ok=%s error=%s;pending %s → %s' % (r.get('http'), j.get('ok'), j.get('error'), p0, p1)))
    c = ('畫面看得到缺哪幾格(看得見的字指名到格)', (pf(bool(hit)), '看得見的字指名到的格 %s;畫面字 %r;.bad 圈出 %d 格' % (hit, seen[:160], len(d.get('圈出的格(.bad)') or []))))
    return [a, b, c, ('同一趟三件齊', (pf(a[1][0] == P and b[1][0] == P and c[1][0] == P), '一趟:%s' % d.get('截圖')))]


def j161_attr(runs):
    """紅向欄逐字【四道作廢的擋門逐道各一案加回去 ⇒ 各自必紅;四道共用一案 ⇒ 證不出來(只翻一次無法指認是哪一道在守)】:
    四道各自那一案都擋下、且擋下那一句只指名它自己那一道 ⇒ 指認得出來(過);否則指認不出來(不合)。"""
    got = {}
    for g, mark, _ in GATES:
        j = ((runs[g].get('回應') or {}).get('json') or {})
        err = j.get('error') or ''
        named = [m for _, m, _ in GATES if ('擋門' + m) in err]
        got[g] = (j.get('ok') is False and named == [mark], named)
    return [('四道各自一案:各自擋下、擋下訊息只指名自己那一道', (pf(all(v[0] for v in got.values())), '各案 擋下且只指名自己:%s' % {k: v for k, v in got.items()}))]


def seg01():
    d0, _, _ = probe('submit', 'base', 'b17_submit.json')
    base = frun(j161, d0)
    out = []
    runs = {}
    for g, mark, txt in GATES:
        d, meta, _ = probe('submit', g, 'b17_submit.json')
        runs[g] = d
        err = ((d.get('回應') or {}).get('json') or {}).get('error') or ''
        out.append(dao_need('作廢的擋門 %s %s 加回去(逐道各一案)⇒ 必紅' % (mark, txt), meta.get('造上去', ''), base, frun(j161, d), [1], meta.get('造上去', '')[:300],
                            (bool(meta.get('造上去了')) and ('擋門' + mark) in err, '擋下訊息 %r' % err)))
    base_a = frun(j161_attr, runs)
    d4, meta4, _ = probe('submit', 'all4', 'b17_submit.json')
    out.append(dao_need('四道共用一案 ⇒ 必判證不出來(只翻一次無法指認是哪一道在守)', '四道擋門同一份樹複本一起加回去;量表 j161_attr 四道的案都換成這一案',
                        base_a, frun(j161_attr, {g: d4 for g, _, _ in GATES}), [0], meta4.get('造上去', '')[:300],
                        (((d4.get('回應') or {}).get('json') or {}).get('ok') is False, '共用案擋下訊息 %r' % (((d4.get('回應') or {}).get('json') or {}).get('error')))))
    dn, metan, _ = probe('submit', 'nosay', 'b17_submit.json')
    jn = (dn.get('回應') or {}).get('json') or {}
    out.append(dao_need('沙盒讓送得出去但畫面不圈缺格(不講)⇒ 必紅', metan.get('造上去', ''), base, frun(j161, dn), [2], metan.get('造上去', ''),
                        (jn.get('ok') is True and (jn.get('missing_count') or 0) > 0 and not (dn.get('#badnote') or {}).get('visible'),
                         '回應 ok=%s 缺格 %s;#badnote 看得見 %s;#msg %r' % (jn.get('ok'), jn.get('missing_count'), (dn.get('#badnote') or {}).get('visible'), (dn.get('#msg') or {}).get('text', '')[:80]))))
    dm, metam, _ = probe('submit', 'nomiss', 'b17_submit.json')
    jm = (dm.get('回應') or {}).get('json') or {}
    out.append(dao_need('同一趟缺格 = 0 ⇒ 母體不成立 ⇒ 必判不算數', metam.get('造上去', ''), base, frun(j161, dm), [0], metam.get('造上去', ''),
                        (jm.get('ok') is True and not jm.get('missing_count'), '回應 ok=%s 缺格 %s' % (jm.get('ok'), jm.get('missing_count')))))
    return out, ('自寫量表 j161 + 真畫面探針 redrun_b17_probe submit(沙盒站 + 庫複本 + 沙盒帳號;Model %s 分派給沙盒 editor,cutting 段用 editor 自己的寫入口加四道:名稱空白 / 水蜘蛛沒填人數 / 填一半 / 整列全空);'
                 '基線那一趟畫面字指名到格,但 .bad 圈出 %d 格(條文【圈出那幾格】,驗收欄量的是【看得到缺哪幾格】⇒ 照驗收欄)'
                 % ((d0.get('資料前置') or {}).get('Model'), len(d0.get('圈出的格(.bad)') or [])))


# ───────────── 162 · SPEC §8-4-5(借 B4.seg12;不開瀏覽器)─────────────
LIT845 = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'


def seg02():
    base = R.run(B4.seg12)
    out = []
    pm = R.patched(B4.seg12, [("    n0, o0 = zone_count(os.path.join(BOX, '不存在的_IE規格書.xlsx'))",
                               "    n0, o0 = None, '只量 Excel 讀得到那一面,沒量讀不到那一面'")])
    out.append(dao_need('① 沙盒讓 Excel 讀不到 ⇒ = 0 —— 只量 Excel 讀得到那一面 ⇒ 必判證不出【它會空】', '量表 B4.seg12 複本拿掉【讀不到】那一趟', base, R.run(pm), [1],
                        '拿掉 ② 那一趟', (True, '② 沒量'), flip_on=(F, X)))
    out.append(need_base('② 讀得到時拿掉 Excel 一個分區 ⇒ ≠ 23 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('②', '', ''))
    t, made = tree_patch('s02_lit', 'flask_backend/ie_excel_source.py', LIT845, r'D:\smartpn-datacenter\DC\1_規格\B17搬走\IE規格書_Jim版.xlsx')
    with R.swap(B4, ROOT=t):
        br = R.run(B4.seg12)
    out.append(dao_need('③ 現場 grep 那一條路徑字面:沙盒把它搬走 ⇒ 找不到 ⇒ 必判不合,不得寫成沒問題', '沙盒樹複本 ie_excel_source.py 那一條路徑改指 1_規格\\B17搬走\\', base, br, [2],
                        '路徑字面改掉', (made, '複本與原檔不同 %s' % made)))
    R.rmtree(t)
    p = R.spec_copy('b17s02_p20', '\n# 第二十部', '\n# (B17 拿掉)第二十部')
    with R.swap(B4, SPEC=p):
        br4 = R.run(B4.seg12)
    out.append(dao_need('④ 10_SPEC.md 沙盒複本拿掉第二十部 ⇒ 找不到 ⇒ 必紅', '10_SPEC 複本「# 第二十部」那一行標題改掉', base, br4, [3], '標題改掉', (True, p)))
    os.remove(p)
    return out, '量表 = acc_032_recheck_b04.seg12 原樣(ROOT / SPEC 換成複本;兩個情境都在本機子行程裡量)'


# ───────────── 163 · SPEC §8-4-6(自寫量表;瀏覽器 —— 探針 redrun_b17_probe pages)─────────────
def j163(d, roles=ROLE4, keep=None, api_only=False):
    """驗收(Jim 逐字,10_SPEC 8-4-6):四個角色各登一次,逐頁截圖;沒有任何一頁同時出現編輯與鎖定。
    頁母體 = app.py 裡回 HTML 的每一條 GET 路由(探針 html_pages());每頁記看得見的【編輯】類(#btn-save / #btn-save-as / #btn-submit-review / 字含「編輯」)
    與【鎖定】類(#btn-lock / #btn-unlock / 字含「鎖定」「解鎖」)。
    本節【驗收要打到真畫面】逐字【API 通不算過】⇒ 每一頁要有那一頁的截圖;本節指路逐字 8-4-1 ④ 對照組【全部都被擋也會過,而那代表系統壞了】⇒ 要有錨:
    editor 至少一頁看得到編輯類、manager / admin 至少一頁看得到鎖定類。
    keep = 只採計每個角色前幾頁(紅向【只截部分頁】用);api_only = 只採計 API(沒有截圖)那一種紀錄(紅向【只打 API】用)。"""
    pages = d.get('頁母體') or []
    rr = {r: (d.get('角色') or {}).get(r) for r in roles}
    pg = {}
    for r, v in rr.items():
        ps = (v or {}).get('頁') or []
        ps = ps[:keep] if keep else ps
        if api_only:
            ps = [{k: x for k, x in p.items() if k not in ('截圖', 'sha256')} for p in ps]
        pg[r] = ps
    full = all(r in roles for r in ROLE4) and all((rr[r] or {}).get('登入') == 200 and len(pg[r]) == len(pages)
                                                  and all(p.get('截圖') and not p.get('錯') for p in pg[r]) for r in roles)
    both = ['%s %s' % (r, p['路由']) for r in roles for p in pg[r] if p.get('編輯') and p.get('鎖定')]
    shot = all(p.get('sha256') for r in roles for p in pg[r]) and bool(pg)
    ed = [p['路由'] for p in pg.get('editor', []) if p.get('編輯')]
    lk = [p['路由'] for r in ('manager', 'admin') for p in pg.get(r, []) if p.get('鎖定')]
    return [('四個角色各登一次、逐頁截圖(頁母體 %d 頁 × 4 個角色)' % len(pages), (pf(full), '角色 %s;各角色有截圖的頁數 %s' % (list(roles), {r: len([p for p in pg[r] if p.get('截圖')]) for r in roles}))),
            ('沒有任何一頁同時出現編輯與鎖定', (pf(not both), '同頁兩顆 %s' % both)),
            ('真畫面(每一頁都有截圖 sha256;API 通不算過)', (pf(shot), '有 sha256 的頁 %d 之 %d' % (sum(1 for r in roles for p in pg[r] if p.get('sha256')), sum(len(pg[r]) for r in roles)))),
            ('對照組錨:editor 有一頁看得到編輯類、manager / admin 有一頁看得到鎖定類', (pf(bool(ed) and bool(lk)), 'editor 編輯類的頁 %s;manager / admin 鎖定類的頁 %s' % (ed[:4], lk[:4])))]


def seg03():
    d0, _, _ = probe('pages', 'base', 'b17_pages.json')
    base = frun(j163, d0)
    out = []
    db_, mb, _ = probe('pages', 'both', 'b17_pages.json')
    both = [(r, p['路由']) for r, v in (db_.get('角色') or {}).items() for p in v['頁'] if p.get('編輯') and p.get('鎖定')]
    out.append(dao_need('沙盒讓任一角色任一頁同時出現編輯與鎖定兩顆 ⇒ 必紅', mb.get('造上去', ''), base, frun(j163, db_), [1], mb.get('造上去', '')[:300], (bool(both), '同頁兩顆 %s' % both)))
    half = len(d0.get('頁母體') or []) // 2
    out.append(dao_need('只截部分頁 ⇒ 必判不算數', '量表 j163 每個角色只採計前 %d 頁(同一趟基線落檔)' % half, base, frun(j163, d0, keep=half), [0], '只採計 %d 頁' % half, (True, '前 %d 頁' % half)))
    out.append(dao_need('少一個角色 ⇒ 必判不算數', '量表 j163 只採計 editor / manager / admin(拿掉 viewer)', base, frun(j163, d0, roles=('editor', 'manager', 'admin')), [0], '少 viewer', (True, '3 個角色')))
    out.append(dao_need('只打 API 通 ⇒ 必判不算數(本節逐字:API 通不算過)', '量表 j163 只採計沒有截圖的紀錄(= API 那一種)', base, frun(j163, d0, api_only=True), [2], '拿掉截圖', (True, '0 張截圖')))
    dn, mn, _ = probe('pages', 'none', 'b17_pages.json')
    nz = {r: sum(len(p.get('編輯') or []) + len(p.get('鎖定') or []) for p in v['頁']) for r, v in (dn.get('角色') or {}).items()}
    bn = frun(j163, dn)
    out.append(dao_need('對照組:四個角色全部什麼都按不到也會過 ⇒ 必判系統壞了、不是權限對了', mn.get('造上去', ''), base, bn, [3], mn.get('造上去', '')[:300],
                        (all(v == 0 for v in nz.values()) and bn[0] is not None and bn[0][1][1] == P,
                         '各角色編輯 + 鎖定類合計 %s;【沒有一頁兩顆】那一項照樣 %s' % (nz, bn[0][1][1] if bn[0] else None))))
    return out, '自寫量表 j163 + 真畫面探針 redrun_b17_probe pages(頁母體 %d 頁 × 4 個角色,每頁截圖;沙盒站 + 庫複本 + 沙盒帳號)' % len(d0.get('頁母體') or [])


# ───────────── 164 · SPEC §8-4-7(自寫量表;不開瀏覽器)─────────────
BOARD = os.path.join(DC, '9_歸檔', '00_看板.md')


def users_ro(db=LIVE):
    c = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
    try:
        return c.execute('SELECT id, username, role, password_hash FROM sys_users').fetchall()
    finally:
        c.close()


def j164(board=BOARD, zero_pass=False):
    """驗收(10_SPEC 8-4-7 機械):① 四個帳號名逐字 = editor / manager / admin / viewer(不是 s7ed 那一組)—— 5140 station.db sys_users(唯讀)各恰 1 列;
    ② 四個各登一次登得進去 —— 帳號不在 ⇒ 登不進去;③ 看板上帳密那幾行帳號名逐字 = 那四個;母體 0 ⇒ 不算過也不算不過(記 跑不了);
    ③-守 判準在母體 0 時沒有判成過。看板 = DC\\9_歸檔\\00_看板.md(【已停止更新】那一份;DC 根目錄已沒有看板)。
    zero_pass = 紅向③【判準若在母體 0 時判過】用。"""
    us = users_ro()
    names = [u[1] for u in us]
    cnt = {n: names.count(n) for n in ROLE4}
    old = {n: names.count(n) for n in OLD4}
    a = ('① 四個帳號名逐字 = editor / manager / admin / viewer 各恰 1 列(不是 s7ed 那一組)', (pf(all(v == 1 for v in cnt.values()) and not any(old.values())), '5140 sys_users %d 列;四名 %s;舊名 %s' % (len(us), cnt, old)))
    b = ('② 四個各登一次,登得進去', (pf(all(v == 1 for v in cnt.values())), '帳號在不在 %s(不在的那幾個登不進去;沙盒自建 lc_* 帳號不是這四個,不拿來充數)' % cnt))
    lines = [ln for ln in (R.rd(board) if os.path.exists(board) else '').split('\n') if re.search(r'帳號|密碼|帳密', ln)]
    if not lines:
        r3 = P if zero_pass else X
        g3 = '看板 %s 帳密那幾行 0 行 ⇒ 母體 0(不算過也不算不過)' % os.path.basename(board)
    else:
        bad = [ln for ln in lines if not any(n in ln for n in ROLE4)]
        r3, g3 = pf(not bad), '帳密行 %d;不是那四個名字的 %d' % (len(lines), len(bad))
    c = ('③ 看板上帳密那幾行帳號名逐字 = 那四個(母體 0 ⇒ 不算過也不算不過)', (r3, g3))
    g = ('③-守 母體 0 時判準沒有判成過', (pf(not (not lines and r3 == P)), '母體 %d 行、③ 判 %s' % (len(lines), r3)))
    return [a, b, c, g]


def seg04():
    base = frun(j164)
    out = [need_base('① 沙盒把任一帳號名改回 s7ed 那一組 ⇒ 必紅', '要先 ① 過', base, [0]) or R.cant('①', '', ''),
           need_base('② 四個任一個登不進去 ⇒ 必紅', '要先 ② 過', base, [1]) or R.cant('②', '', '')]
    br = frun(j164, zero_pass=True)
    out.append(dao_need('③ 看板帳號名那一條母體 0:判準若在母體 0 時判過 ⇒ 必判不合', '量表 j164 母體 0 時改判【過】', base, br, [3], '母體 0 判過', (base[0] is not None and base[0][2][1] == X, '基線 ③ = %s' % (base[0][2][1] if base[0] else None))))
    return out, '自寫量表 j164(5140 station.db 唯讀;看板 = 9_歸檔\\00_看板.md);本條已被 8-4-7b / 8-4-7c 接續改法'


# ───────────── 165 · SPEC §8-4-7b(自寫量表;不開瀏覽器)─────────────
SNAP1081 = os.path.join(TOOLS, '_c1081_開場.json')


def j165(root=R.ROOT, use_in=False):
    """驗收(10_SPEC 8-4-7b 機械 ①~⑤;【條文】① 與【驗收】⑤ 已被 8-4-7c 取代 ⇒ ⑤ 照 8-4-7c ②:24 列 → 13 列):
    ① sys_users 四名各恰 1 列;s7adm / s7mgr / s7ed / s7view 逐字命中 0(不得用 in);s7ed2 仍在且 role = data_entry;
    ② 四個帳號各用真瀏覽器登入一次 —— 帳號不在 ⇒ 登不進去;③ 四列 id / role / password_hash 與改名前逐格相同(改名前 = _c1081_開場.json 那一刻);
    ④-甲 種子 station.py 舊名(不含 s7ed2)命中 0;④-乙 三支活工具(err_alarm.py、cell_compare.py、三支 SKILL.md)舊名命中 0;
    ⑤ ie_assignments 24 → 13(8-4-7c ② 取代)。use_in = 紅向①【比對用 in】用。"""
    us = users_ro()
    names = [u[1] for u in us]
    if use_in:
        old = {n: sum(1 for x in names if n in x) for n in OLD4}
    else:
        old = {n: names.count(n) for n in OLD4}
    cnt = {n: names.count(n) for n in ROLE4}
    s7e2 = [u for u in us if u[1] == 's7ed2']
    a = ('① 四名各恰 1 列;舊四名逐字 0;s7ed2 在且 role = data_entry', (pf(all(v == 1 for v in cnt.values()) and not any(old.values()) and len(s7e2) == 1 and s7e2[0][2] == 'data_entry'),
                                                                      '四名 %s;舊名 %s;s7ed2 %s' % (cnt, old, [(u[1], u[2]) for u in s7e2])))
    b = ('② 四個帳號各用真瀏覽器登入一次,登得進去', (pf(all(v == 1 for v in cnt.values())), '帳號在不在 %s' % cnt))
    snap = jload(SNAP1081)
    if snap is None:
        c = ('③ 四列 id / role / password_hash 與改名前逐格相同', (X, '改名前快照 _c1081_開場.json 不在'))
    else:
        rows = snap.get('sys_users') or snap.get('users') or []
        before = {r.get('username'): (r.get('id'), r.get('role'), r.get('password_hash')) for r in rows if isinstance(r, dict)}
        now = {u[1]: (u[0], u[2], u[3]) for u in us}
        same = {n: (n in before and n in now and before[n] == now[n]) for n in ROLE4}
        c = ('③ 四列 id / role / password_hash 與改名前逐格相同', (pf(all(same.values())), '快照 %d 列;逐格相同 %s' % (len(before), same)))
    pat = re.compile(r'(?<![\w])(s7adm|s7mgr|s7ed|s7view)(?![\w])')
    st = os.path.join(root, 'station.py')
    hits = pat.findall(R.rd(st)) if os.path.exists(st) else None
    d1 = ('④-甲 種子 station.py 舊名(不含 s7ed2)命中 0', ((pf(not hits) if hits is not None else X), '%s 處' % (len(hits) if hits is not None else '檔不在')))
    live = {nm: [os.path.relpath(os.path.join(dp, f), root) for dp, _, fs in os.walk(root) for f in fs if f == nm] for nm in ('err_alarm.py', 'cell_compare.py', 'SKILL.md')}
    d2 = ('④-乙 三支活工具(err_alarm.py、cell_compare.py、三支 SKILL.md)舊名命中 0', ((X if not all(live.values()) else pf(not any(pat.findall(R.rd(os.path.join(root, p))) for v in live.values() for p in v))),
                                                                              '產品樹裡找得到 %s(找不到 ⇒ 量不到,不得寫成沒問題)' % live))
    c_ = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    na = c_.execute('SELECT COUNT(*) FROM ie_assignments').fetchone()[0]
    c_.close()
    e = ('⑤ ie_assignments 24 列 → 13 列(8-4-7c ② 取代原 ⑤)', (pf(na == 13), '現 %d 列' % na))
    return [a, b, c, d1, d2, e]


def seg05():
    base = frun(j165, root=R.ROOT)
    out = [need_base('① sys_users 多一列 editor / 留一列 s7adm / 刪 s7ed2 或改它的 role ⇒ 必紅;比對用 in ⇒ s7ed 撞 s7ed2 ⇒ 必判不合', '要先 ① 過', base, [0]) or R.cant('①', '', ''),
           need_base('② 四個任一個真瀏覽器登不進去 ⇒ 必紅;只打 API ⇒ 必判不算數', '要先 ② 過', base, [1]) or R.cant('②', '', ''),
           need_base('③ 改任一列 password_hash ⇒ 必紅', '要先 ③ 過', base, [2]) or R.cant('③', '', '')]
    t, made = tree_patch('s05_seed', 'station.py', None, append="\n_B17_OLD = 's7adm'\n")
    out.append(dao_need('④ 種子加回一處 s7adm ⇒ 必紅', '沙盒樹複本 station.py 檔尾加一行 _B17_OLD = \'s7adm\'', base, frun(j165, root=t), [3], 'station.py 加一處 s7adm', (made, '複本與原檔不同 %s' % made)))
    R.rmtree(t)
    out.append(need_base('④ 那三支活工具加回一處 s7adm ⇒ 必紅', '要先 ④-乙 過', base, [4]) or R.cant('④-乙', '', ''))
    out.append(need_base('⑤ ie_assignments 改一格 ⇒ 必紅(照 8-4-7c 為準)', '要先 ⑤ 過', base, [5]) or R.cant('⑤', '', ''))
    return out, '自寫量表 j165(5140 station.db 唯讀;改名前快照 = 3_過程\\工具\\_c1081_開場.json;種子 / 活工具讀 HEAD 樹)'


# ───────────── 166 · SPEC §8-4-7c(借 B4.seg13;HTTP V8 —— redrun_b17_http)─────────────
def v8_box(tag, src):
    d = os.path.join(R.BOX, 'b17', 'b04box_%s' % tag)
    os.makedirs(d, exist_ok=True)
    v = jload(src)
    io.open(os.path.join(d, 'b04_http_main.json'), 'w', encoding='utf-8').write(json.dumps({'8-4-7c V8': v['8-4-7c V8']}, ensure_ascii=False))
    return d, v


def seg06():
    bb, vb = v8_box('base', os.path.join(HBOX, 'v8_base.json'))
    with R.swap(B4, BOX=bb):
        base = R.run(B4.seg13)
    out = []
    for i, nm in ((0, 'V1 留一列 s7ed ⇒ 必紅(比對用 LIKE / 前綴 ⇒ 會連 s7ed2 一起算 ⇒ 必判不合)'), (1, 'V2 改 s7ed2 或四列任一格(含 password_hash / created_at)⇒ 必紅'),
                  (2, 'V3 多刪一列 user_id ≠ 14、或少刪一列 ⇒ 必紅'), (3, 'V4 改寫一格署名欄 ⇒ 766 列逐格不同 ⇒ 必紅')):
        out.append(need_base(nm, '要先 V%d 過' % (i + 1), base, [i]) or R.cant(nm, '', ''))
    t, made = tree_patch('s06_v5', 'station.py', None, append="\n_B17_OLD = 's7mgr'\n")
    with R.swap(B4, BOX=bb, ROOT=t):
        br = R.run(B4.seg13)
    out.append(dao_need('V5 station.py 加回一處舊名 ⇒ 必紅', '沙盒樹複本 station.py 檔尾加一行 _B17_OLD = \'s7mgr\'', base, br, [4], 'station.py 加一處 s7mgr', (made, '複本與原檔不同 %s' % made)))
    R.rmtree(t)
    out.append(need_base('V6 其餘 62 張表任一張多一列 ⇒ 必紅', '要先 V6 過', base, [5]) or R.cant('V6', '', ''))
    out.append(need_base('V7 只打 API 不走真瀏覽器 ⇒ 必判不算數', '要先 V7 過', base, [6]) or R.cant('V7', '', ''))
    kb, vk = v8_box('keep', os.path.join(HBOX, 'v8_keep.json'))
    with R.swap(B4, BOX=kb):
        br8 = R.run(B4.seg13)
    out.append(dao_need('V8 對照組 —— 沙盒留著 s7mgr 那一列 ⇒ 舊名登得進去 ⇒ 必紅', '沙盒庫用產品 create_user 建回 s7mgr(redrun_b17_http --keep s7mgr)', base, br8, [7],
                        '沙盒庫多一列 s7mgr', (bool(vk.get('沙盒庫 sys_users 舊名列')) and vk['8-4-7c V8']['s7mgr']['ok'], '沙盒庫舊名列 %s;登入 %s' % (vk.get('沙盒庫 sys_users 舊名列'), vk['8-4-7c V8']))))
    return out, '量表 = acc_032_recheck_b04.seg13 原樣(5140 station.db 唯讀;V8 落檔換成 redrun_b17_http 當場量的;V5 的 ROOT 換成 HEAD 樹複本)'


# ───────────── 167 · SPEC §8-4-7d(量表 _c1083_verify.py 文字複本;不開瀏覽器)─────────────
C991 = ['editor_a', 'editor_b', 'mgr_a', 'mgr_b', 'viewer', 'admin_a', 'admin_b']


def c1083_box(tag, edit_tool=None, edit_json=None, db_sql=None):
    """沙盒工具夾:七支 _c991_step12_*.py、七份 _c1083_跑_*_對齊後.json、_c1083_db_開場.json 拷進來;
    庫 = 5140 station.db 線上複本(sqlite backup,只讀來源)。edit_tool(名, 原句, 改成)/ edit_json(名, fn)/ db_sql 造破壞。"""
    d = os.path.join(R.BOX, 'b17', 'c1083_%s' % tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for n in C991:
        shutil.copy2(os.path.join(TOOLS, '_c991_step12_%s.py' % n), d)
        shutil.copy2(os.path.join(TOOLS, '_c1083_跑_%s_對齊後.json' % n), d)
    shutil.copy2(os.path.join(TOOLS, '_c1083_db_開場.json'), d)
    made = []
    if edit_tool:
        n, a, b = edit_tool
        made.append(R.edit(os.path.join(d, '_c991_step12_%s.py' % n), a, b))
    if edit_json:
        n, fn = edit_json
        p = os.path.join(d, '_c1083_跑_%s_對齊後.json' % n)
        j = json.load(io.open(p, encoding='utf-8'))
        fn(j)
        io.open(p, 'w', encoding='utf-8').write(json.dumps(j, ensure_ascii=False, indent=1))
        made.append('對齊後.json %s 改了' % n)
    db = os.path.join(d, 'station_copy.db')
    s = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    t = sqlite3.connect(db)
    s.backup(t)
    if db_sql:
        for q in db_sql:
            t.execute(q)
        t.commit()
        made.append('庫複本 %s' % db_sql)
    t.close()
    s.close()
    return d, db, made


def c1083(tag, tool_dir, db, prod, pairs=(), guard=True):
    """_c1083_verify.py 文字複本:TOOL / DB / PROD / 兩個落檔路徑換成沙盒(每一對恰好 1 處),其餘逐字;載入(模組層就跑完)→ 讀它的 R。
    回 subs:每一條 (條 量的是, 合→過 / 不合→不合, 實得 vs 應得);它自己 raise Bad ⇒ 那一趟全部 跑不了。
    guard:另加一條【V5 口徑守】—— 我自己數七份落檔輸出全文帶 Bad 的支數 = 它 V5 的實得(紅向欄 V5 後半:把 Bad 讀成不合或過 ⇒ 必判不合)。"""
    src = R.rd(os.path.join(TOOLS, '_c1083_verify.py'))
    base_pairs = [("TOOL = os.path.join(PROC, '工具')", 'TOOL = %r' % tool_dir),
                  ("PROD = os.path.join('D:', os.sep, 'smartpn-mp-model-wt')", 'PROD = %r' % prod),
                  ("DB = os.path.join('D:', os.sep, 'smartpn-station', 'station.db')", 'DB = %r' % db),
                  ("io.open(os.path.join(PROC, 'C1083_驗收_實得.json'), 'w',", 'io.open(%r, \'w\',' % os.path.join(tool_dir, 'C1083_驗收_實得.json')),
                  ("io.open(os.path.join(TOOL, '_c1083_重跑明細.json'), 'w', encoding='utf-8', newline='\\n')", 'io.open(%r, \'w\', encoding=\'utf-8\', newline=\'\\n\')' % os.path.join(tool_dir, '_c1083_重跑明細.json'))]
    for a, b in base_pairs + list(pairs):
        n = src.count(a)
        if n != 1:
            raise AssertionError('_c1083_verify.py 裡「%s」出現 %d 次' % (a[:60], n))
        src = src.replace(a, b)
    p = os.path.join(tool_dir, '_c1083_verify__%s.py' % tag)
    R.wr(p, src)
    sp = importlib.util.spec_from_file_location('b17_c1083_%s' % tag, p)
    m = importlib.util.module_from_spec(sp)
    buf = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
    try:
        with contextlib.redirect_stdout(buf):
            sp.loader.exec_module(m)
    except Exception as e:     # noqa: BLE001 —— 它自己 raise Bad 也是這裡
        if type(e).__name__ == 'Bad':
            return [('_c1083_verify 全部', (X, 'Bad(前提 / 母體不成立,這一趟不算數):%s' % e))]
        raise
    subs = [('%s %s' % (r['條'], r['量的是']), (P if r['判'] == '合' else F, '實得 %s / 應得 %s %s' % (r['實得'], r['應得'], r['註']))) for r in m.R]
    if guard:
        mine = sum(1 for n in C991 if any(k in json.load(io.open(os.path.join(tool_dir, '_c1083_跑_%s_對齊後.json' % n), encoding='utf-8'))['輸出全文']
                                          for k in ('Bad(', '前提不成立', '母體/前提不成立')))
        v5 = [r for r in m.R if r['條'] == 'V5']
        subs.append(('V5 口徑守:輸出全文帶 Bad 的支數(本支自己數)= 量表 V5 實得', (pf(bool(v5) and v5[0]['實得'] == mine), '自己數 %d;量表 V5 實得 %s' % (mine, v5[0]['實得'] if v5 else None))))
    return subs


def seg07():
    prod = R.tree('b17_s07')
    out = []
    try:
        d0, db0, _ = c1083_box('base')
        base = frun(c1083, 'base', d0, db0, prod)
        if base[0] is None:
            raise RuntimeError(base[1])
        idx = {s[0].split(' ')[0]: i for i, s in enumerate(base[0][:-1])}     # 最後一條是本支加的【V5 口徑守】,不得蓋掉量表自己的 V5
        idx['守'] = len(base[0]) - 1

        def case(tag, name, k, how, pairs=(), **kw):
            d, db, made = c1083_box(tag, **kw)
            br = frun(c1083, tag, d, db, prod, pairs)
            out.append(dao_need(name, how, base, br, [idx[k]], ';'.join(str(x) for x in made) or how, (bool(made) or bool(pairs), made or [p[1][:60] for p in pairs])))
        case('v1', 'V1 七支任一處【功能處】改回 s7ed ⇒ 必紅', 'V1', '沙盒拷的 editor_a L35 EDT = \'editor\' → \'s7ed\'', edit_tool=('editor_a', "EDT = 'editor'", "EDT = 's7ed'"))
        case('v2', 'V2 字面處多加一處舊名 ⇒ ≠ 20(已更正,C-1095)⇒ 必紅', 'V2', '沙盒拷的 editor_a docstring 多一個 s7mgr',
             edit_tool=('editor_a', "editor(s7ed) 那一趟 ★前 8 步", "editor(s7ed / s7mgr) 那一趟 ★前 8 步"))
        # 規格 8-4-7d V2(C-1095 更正):母體只收 s7ed|s7mgr|s7adm,s7view 不在母體裡,應得 20。
        # 這一道的【沒破壞】= 量表照規格口徑(PAT 拿掉 s7view、應得 20);【破壞】= 把 s7view 算進母體(= 量表現行那一行 PAT + 應得 21)。
        d2, db2, _ = c1083_box('v2s')
        spec_pairs = [("PAT = re.compile(r'(?<![\\w])(s7ed|s7mgr|s7adm|s7view)(?![\\w])')", "PAT = re.compile(r'(?<![\\w])(s7ed|s7mgr|s7adm)(?![\\w])')"),
                      ("tot_left, 21, tot_left == 21)", "tot_left, 20, tot_left == 20)")]
        b2 = frun(c1083, 'v2s', d2, db2, prod, spec_pairs)
        out.append(dao_need('V2 把 s7view 算進母體 ⇒ 必判不合(原檔逐字:不在母體裡)', '沒破壞 = 量表照 C-1095 口徑(PAT 不含 s7view、應得 20);破壞 = 量表現行 PAT 含 s7view(應得 21)',
                            b2, base, [idx['V2']], '把 s7view 算進母體', (True, '量表現行 PAT 含 s7view')))
        case('v3', 'V3 改七支任一支判準 / 應得值一個位元 ⇒ 必紅', 'V3', '沙盒拷的 editor_a MODEL_ID = 5 → 6', edit_tool=('editor_a', 'MODEL_ID = 5\n', 'MODEL_ID = 6\n'))

        def stale(j):
            j['跑之後']['sha16'] = j['跑之前']['sha16']
        case('v4', 'V4 不重跑、拿舊落檔 ⇒ sha256 不變 ⇒ 必紅', 'V4', '沙盒拷的 editor_a 對齊後.json 跑之後 sha16 = 跑之前', edit_json=('editor_a', stale))

        def badtxt(j):
            j['輸出全文'] = j['輸出全文'] + '\nBad(前提/母體不成立,這一趟不算數):B17 紅向'
        case('v5', 'V5 任一支收到 Bad ⇒ 必紅', 'V5', '沙盒拷的 editor_a 對齊後.json 輸出全文加一行 Bad(', edit_json=('editor_a', badtxt))
        case('v5b', 'V5 把 Bad 讀成不合或過 ⇒ 必判不合(原檔逐字:Bad 不是不合)', '守', '輸出全文加一行 Bad( + 量表複本 isbad 一律 False',
             pairs=[("    isbad = ('Bad(' in txt) or ('前提不成立' in txt) or ('母體/前提不成立' in txt)", '    isbad = False')], edit_json=('editor_a', badtxt))
        case('v6', 'V6 沙盒庫加回一列 s7ed ⇒ 必紅', 'V6b', "庫複本 INSERT sys_users 一列 s7ed",
             db_sql=["INSERT INTO sys_users (username, display_name, role, password_hash) VALUES ('s7ed', 's7ed', 'data_entry', 'x')"])
        out.append(need_base('V7 產品碼改一位元 ⇒ 必紅', '要先 V7 過', base, [idx['V7']]) or R.cant('V7', '', ''))
        case('v8', 'V8 重跑不該動的那幾張表多一列 ⇒ 必紅', 'V8', '庫複本 activity_log 插一列',
             db_sql=["INSERT INTO activity_log (at, category, actor, actor_role, action, target, result, detail) VALUES (datetime('now'), 'b17', 'b17', 'admin', 'b17 紅向', '-', 'ok', '-')"])
    finally:
        R.rmtree(prod)
    return out, '量表 = DC\\3_過程\\工具\\_c1083_verify.py 文字複本(TOOL = 沙盒拷的七支 + 七份對齊後落檔 + 開場庫快照;DB = 5140 線上複本;PROD = HEAD 樹複本(全樹 walk 改成 1,261 檔的 archive 樹,避開 A-4 重活);兩個落檔改寫沙盒;其餘逐字)'


# ───────────── 168 · SPEC §8-4-8(自寫量表;瀏覽器 —— 探針 redrun_b17_probe review)─────────────
def j168(d, screen=True, api=True, admin_sees=False):
    """驗收(執行端補,誰看得到以 8-4-12 為準):manager 登入後那一頁上審核入口在、點得到(點下去到 /ie/reviews 且那一頁有確認通過鈕);
    editor / admin / viewer 審核鈕入口節點數 = 0,直打審核 API 回 403(回頭查庫那一列沒改)。
    紅向欄【只量入口不打 API、或只打 API 不走真畫面 ⇒ 不算數】⇒ 另一條【兩層都量了】;【admin 照本條原文看得到 ⇒ 口徑錯】⇒ 另一條口徑。
    screen / api = 只採計哪一層(紅向用);admin_sees = 照本條原文【admin / manager 看得到】去判 admin(紅向④用)。"""
    rr = d.get('角色') or {} if screen else {}
    A = d.get('直打審核 API(通過)') or {} if api else {}
    m = rr.get('manager') or {}
    a = ('manager 審核入口在(節點 ≥ 1 且看得見)', (pf(m.get('入口節點數', 0) >= 1 and (m.get('#btn-review-queue') or {}).get('visible')) if screen else X, '%s' % {k: m.get(k) for k in ('入口節點數',)}))
    b = ('manager 點得到,點下去到審核佇列(/ie/reviews 且確認通過鈕 ≥ 1)', (pf(m.get('點下去之後網址') == '/ie/reviews' and (m.get('點下去之後 確認通過鈕 .b-ok') or 0) >= 1) if screen else X,
                                                                     '點下去之後 %s、確認通過鈕 %s' % (m.get('點下去之後網址'), m.get('點下去之後 確認通過鈕 .b-ok'))))
    want0 = ('editor', 'viewer') if admin_sees else ('editor', 'admin', 'viewer')
    nodes = {r: (rr.get(r) or {}).get('入口節點數') for r in ('editor', 'admin', 'viewer')}
    c = ('editor / admin / viewer 審核鈕入口節點數 = 0', (pf(all(nodes[r] == 0 for r in want0)) if screen else X, '入口節點數 %s' % nodes))
    ok_api = all((A.get(r) or {}).get('http') == 403 and (A.get(r) or {}).get('那一列 前') == (A.get(r) or {}).get('那一列 後') for r in ('editor', 'admin', 'viewer'))
    e = ('editor / admin / viewer 直打審核 API 403 且回頭查庫那一列沒改', (pf(ok_api) if api else X, '%s' % {r: ((A.get(r) or {}).get('http'), (A.get(r) or {}).get('那一列 後')) for r in ('editor', 'admin', 'viewer')}))
    f = ('入口(真畫面)與 API 兩層都量了', (pf(bool(rr) and bool(A)), '真畫面 %d 個角色;API %d 個角色' % (len(rr), len(A))))
    g = ('口徑:admin 照 8-4-12(審核鈕節點 0),不照本條原文【admin / manager 看得到】', (pf(not admin_sees and nodes.get('admin') == 0) if screen else X,
                                                                        '判準把 admin 當 %s;admin 實得節點 %s' % ('看得到' if admin_sees else '看不到', nodes.get('admin'))))
    return [a, b, c, e, f, g]


def seg08():
    d0, _, _ = probe('review', 'base', 'b17_review.json')
    base = frun(j168, d0)
    out = []
    dn, mn, _ = probe('review', 'nomgr', 'b17_review.json')
    gone = ((dn.get('角色') or {}).get('manager') or {}).get('入口節點數') == 0
    out.append(dao_need('① 沙盒拿掉 manager 那一頁的審核入口 ⇒ 必紅', mn.get('造上去', ''), base, frun(j168, dn), [0], mn.get('造上去', ''), (gone, 'manager 入口節點數 0 %s' % gone)))
    dd, md, _ = probe('review', 'deadlink', 'b17_review.json')
    mm = (dd.get('角色') or {}).get('manager') or {}
    out.append(dao_need('① 讓它點下去到不了審核佇列 ⇒ 必紅', md.get('造上去', ''), base, frun(j168, dd), [1], md.get('造上去', ''),
                        (mm.get('入口節點數') == 1 and mm.get('點下去之後網址') != '/ie/reviews', '入口在 %s、點下去之後 %s' % (mm.get('入口節點數'), mm.get('點下去之後網址')))))
    de, me, _ = probe('review', 'edsee', 'b17_review.json')
    ns = {r: ((de.get('角色') or {}).get(r) or {}).get('入口節點數') for r in ('editor', 'admin', 'viewer')}
    out.append(dao_need('② 沙盒讓 editor / admin / viewer 任一個看得到審核鈕(入口節點數 ≠ 0)⇒ 必紅', me.get('造上去', ''), base, frun(j168, de), [2], me.get('造上去', ''), (any(ns.values()), '節點數 %s' % ns)))
    da, ma, _ = probe('review', 'apiok', 'b17_review.json')
    ap = {r: (v.get('http'), v.get('那一列 後')) for r, v in (da.get('直打審核 API(通過)') or {}).items()}
    out.append(dao_need('③ 沙盒讓任一個被擋角色直打審核 API 回 200 ⇒ 必紅', ma.get('造上去', ''), base, frun(j168, da), [3], ma.get('造上去', ''), (any(v[0] == 200 for v in ap.values()), 'API %s' % ap)))
    out.append(dao_need('③ 只量入口不打 API ⇒ 必判不算數', '量表 j168 只採計真畫面那一層(同一趟基線落檔)', base, frun(j168, d0, api=False), [4], '只採計入口', (True, 'API 0 個角色')))
    out.append(dao_need('③ 只打 API 不走真畫面 ⇒ 必判不算數', '量表 j168 只採計 API 那一層(同一趟基線落檔)', base, frun(j168, d0, screen=False), [4], '只採計 API', (True, '真畫面 0 個角色')))
    out.append(dao_need('④ 判準若照本條原文【admin / manager 看得到】去判 admin ⇒ 必判口徑錯', '量表 j168 把 admin 當看得到(同一趟基線落檔)', base, frun(j168, d0, admin_sees=True), [5], 'admin 口徑照原文', (True, 'admin 當看得到')))
    allz = all(((dn.get('角色') or {}).get(r) or {}).get('入口節點數') == 0 for r in ROLE4)
    bn = frun(j168, dn)
    out.append(dao_need('對照組:四個角色全部看不到也會過 ⇒ 必判系統壞了(manager 那一格要真的在)', mn.get('造上去', '') + '(與 ① 同一趟:現行看得到那一顆的只有 manager)', base, bn, [0], mn.get('造上去', ''),
                        (allz and bn[0] is not None and bn[0][2][1] == P, '四個角色入口節點數全 0 %s;【其餘三個 = 0】那一項照樣 %s' % (allz, bn[0][2][1] if bn[0] else None))))
    return out, '自寫量表 j168 + 真畫面探針 redrun_b17_probe review(沙盒站 + 庫複本 + 沙盒帳號;Model %s 送審中一筆;直打 API = 同一個沙盒站)' % ((d0.get('母體') or {}).get('Model'))


# ───────────── 169 · SPEC §8-4-8-c(借 B5.seg03;不開瀏覽器)─────────────
def old_guard(t):
    """沙盒樹複本 database.py:unapprove_review() 裡【已不是通過版 ⇒ 409】那一整段拿掉(= 舊守衛只讀 r['status'])。"""
    p = os.path.join(t, 'flask_backend', 'database.py')
    s = io.open(p, encoding='utf-8', newline='').read()
    a = s.find("    if void:\n        # ★`conflict`")
    if a < 0:
        a = s.find("    if void:\r\n        # ★`conflict`")
    end_mark = "不能再反審核一次'}"
    b = s.find(end_mark, a)
    if a < 0 or b < 0 or s.count("    if void:") != 1:
        raise AssertionError('破壞造不上去:unapprove_review 那一段找不到或不只一處')
    b = s.find('\n', b) + 1
    io.open(p, 'w', encoding='utf-8', newline='').write(s[:a] + s[b:])
    return s[a:b]


def seg09():
    base = R.run(B5.seg03)
    out = []
    t = R.tree('b17_s09_old')
    cut = old_guard(t)
    with R.swap(B5, ROOT=t):
        br = R.run(B5.seg03)
    for nm in ('① 沙盒保留舊守衛只讀 r[\'status\'],對已不是通過版的列直打反審核 ⇒ 回 200 且帳上多一列 ⇒ 必紅(重現 B6 / B6b)',
               '② 同一顆連按兩次,第二次也 200、也多一列 ⇒ 必紅(重現 B7)',
               '④ 只藏鈕不改後端(c-1 條 4:只藏鈕 = 把病藏起來)⇒ 直打 API 仍 200 ⇒ 必判不合'):
        out.append(dao_need(nm, '沙盒樹複本 database.py unapprove_review() 拿掉【已不是通過版 ⇒ 409】那一段(%d 字;前端條件不動)' % len(cut), base, br, [3], '拿掉後端那一段', (bool(cut), cut[:120])))
    R.rmtree(t)
    t3 = R.tree('b17_s09_fe')
    a3 = "(CAN_AUDIT_C1032() && r.status==='approved' && !r.approval_void)"
    p3 = os.path.join(t3, 'review_queue.html')
    R.edit(p3, a3, "(CAN_AUDIT_C1032() && r.status==='approved')")
    with R.swap(B5, ROOT=t3):
        br3 = R.run(B5.seg03)
    n_void = R.rd(p3).count('approval_void')
    out.append(dao_need('③ 前端條件那一行仍只讀 r.status ⇒ 已不是通過版的列仍長出鈕 ⇒ 必紅', '沙盒樹複本 review_queue.html 那一行條件拿掉 && !r.approval_void', base, br3, [3],
                        '前端條件只讀 r.status', (True, '複本 review_queue.html approval_void 剩 %d 處' % n_void)))
    R.rmtree(t3)
    out.append(R.cant('⑤ 10_SPEC.md 沙盒複本刪掉本節三選一判那一段一字 ⇒ 對版本線逐行比 ≠ 0 ⇒ 必紅', '—',
                      '驗收欄(照抄本節【三選一判】那幾句)沒有【對版本線逐行比】這一項 ⇒ 指定那一點量不到(同第 14 批 144 ③ 的記法)'))
    return out, '量表 = acc_032_recheck_b05.seg03 原樣(ROOT 換成 HEAD 樹複本);① ② ④ 三道同一份破壞(紅向欄三道都指後端那一道守衛)'


# ───────────── 170 · SPEC §8-4-12(借 B5.seg10;瀏覽器 —— 探針 redrun_b17_probe roles12 + b05_http 主趟)─────────────
def r12_box(var):
    d, meta, vb = probe('roles12', var, 'b05_roles12.json')
    if d.get('錯'):
        raise RuntimeError('roles12/%s 有錯:%s' % (var, d['錯']))
    shutil.copyfile(os.path.join(HBOX, 'b05_http_main.json'), os.path.join(vb, 'b05_http_main.json'))
    return vb, d, meta


def seg10():
    bb, d0, _ = r12_box('base')
    with R.swap(B5, BOX=bb):
        base = R.run(B5.seg10)
    names = [s[0] for s in base[0]] if base[0] else []
    ix = lambda k: [i for i, n in enumerate(names) if n.startswith(k)][0]   # noqa: E731
    out = []
    for tag, head_re, start, idx, nm in (('c4', r'8-4-12 ', '| 角色 | 版本 |', ix('【一】表頭'), '① 表頭欄數不是恰 4(一)⇒ assert 必紅(母體換了)'),
                                         ('c5', r'8-4-12 ', '| 角色 | 編輯 IE |', ix('【二】表頭'), '① 表頭欄數不是恰 5(二)⇒ assert 必紅(母體換了)')):
        ln = R.spec_line(head_re, start)
        p = R.spec_copy_sec('b17s10_%s' % tag, head_re, ln, ln.rstrip('\n') + ' B17多一欄 |\n')
        with R.swap(B5, BOX=bb), R.swap(B4, SPEC=p):
            br = R.run(B5.seg10)
        out.append(dao_need(nm, '10_SPEC 複本 8-4-12 那張表表頭多一欄', base, br, [idx], '表頭多一欄', (True, ln.strip()[:60])))
        os.remove(p)
    vb, dv, mv = r12_box('vall')
    with R.swap(B5, BOX=vb):
        brv = R.run(B5.seg10)
    out.append(dao_need('② 沙盒讓 viewer 版本下拉列出全部版本 ⇒ 必紅', mv.get('造上去', ''), base, brv, [ix('【一】版本下拉')], mv.get('造上去', ''),
                        (len((dv.get('viewer') or {}).get('版本下拉') or []) > 1, 'viewer 下拉 %s' % (dv.get('viewer') or {}).get('版本下拉'))))
    pm = R.patched(B5.seg10, [("P if all((v or 0) > 0 for v in hist.values()) else F", "P if hist['viewer'] == 0 and all((hist[r] or 0) > 0 for r in ('editor', 'manager', 'admin')) else F")])
    with R.swap(B5, BOX=bb):
        brp = R.run(pm)
    out.append(dao_need('② viewer 審核記錄入口照本條原文【節點數 = 0】判 ⇒ 必判口徑錯(原文已同步作廢,改依 8-4-25)', '量表 B5.seg10 複本那一格改回原文口徑', base, brp, [ix('【一】審核記錄入口')], '口徑改回原文', (True, 'viewer 實得 %s' % (d0.get('viewer') or {}).get('列表頁 審核記錄入口 #btn-review-hist'))))
    for r in ('editor', 'admin', 'viewer'):
        out.append(need_base('③ 讓 %s 審核鈕節點數 ≠ 0 或直打審核 API 回 200 ⇒ 必紅' % r, '要先那一格過', base, [ix('【二】%s 審核' % r)]) or R.cant(r, '', ''))
    fb, df, mf = r12_box('mgrfill')
    with R.swap(B5, BOX=fb):
        brf = R.run(B5.seg10)
    out.append(dao_need('③ 讓 manager / admin / viewer 任一個編輯格可填 ⇒ 必紅', mf.get('造上去', ''), base, brf, [ix('【二】manager 編輯')], mf.get('造上去', ''),
                        ((df.get('manager') or {}).get('可填格', 0) > 0, 'manager 可填格 %s' % (df.get('manager') or {}).get('可填格'))))
    out.append(need_base('④ 每個【不可】三層缺一層 ⇒ 那一格必判不算數;沙盒讓 API 擋了但 DB 仍被改 ⇒ 必紅', '要先【回頭查 DB 沒改】過', base, [ix('【二】不可那幾格打完回頭查 DB')]) or R.cant('④', '', ''))
    db_, dd, md = r12_box('mgrdiff')
    with R.swap(B5, BOX=db_):
        brd = R.run(B5.seg10)
    out.append(dao_need('⑤ 除 viewer 外三個角色看到的資料改一格不同 ⇒ 必紅;只比列數 ⇒ 必判不算數', md.get('造上去', ''), base, brd, [ix('【二】除 viewer 外')], md.get('造上去', ''),
                        (dd.get('資料逐格:editor = manager') is False and len(set((dd.get('資料逐格:列數') or {}).values())) == 1,
                         '逐格 editor = manager %s;列數 %s(列數相同、逐格不同 ⇒ 量表不是只比列數)' % (dd.get('資料逐格:editor = manager'), dd.get('資料逐格:列數')))))
    t = R.tree('b17_s10_lit')
    R.edit(os.path.join(t, 'flask_backend', 'database.py'), "q += ' AND COALESCE(is_approved,0)=1'", "q += ' AND COALESCE(is_approved,0)>=1'")
    with R.swap(B5, BOX=bb, ROOT=t):
        brl = R.run(B5.seg10)
    out.append(dao_need('⑥ 三處字面沙盒拿掉一處 ⇒ 不是恰 1 處 ⇒ 必判要重判', '沙盒樹複本 database.py 那一句 =1 改成 >=1', base, brl, [ix('【三】')], 'SQL 那一句改掉', (True, t)))
    R.rmtree(t)
    nb, dn, mn = r12_box('none')
    with R.swap(B5, BOX=nb):
        brn = R.run(B5.seg10)
    out.append(dao_need('⑦ 對照組:四個角色全部被擋也會過 ⇒ 同一輪沒有一個【可】的角色當錨 ⇒ 必判系統壞了', mn.get('造上去', ''), base, brn, [ix('【四】manager'), ix('【四】editor')], mn.get('造上去', ''),
                        ((dn.get('editor') or {}).get('可填格') == 0 and (dn.get('manager') or {}).get('審核頁 確認通過鈕 .b-ok') == 0,
                         'editor 可填格 %s、manager 確認通過鈕 %s' % ((dn.get('editor') or {}).get('可填格'), (dn.get('manager') or {}).get('審核頁 確認通過鈕 .b-ok')))))
    gap = os.path.join(DC, '3_過程', '07_GAP.md')
    gcp = box('gap_no168.md')
    g = R.rd(gap)
    g2 = re.sub(r'(?m)^## `G-168`', '## (B17 拿掉)G-168', g)
    R.wr(gcp, g2)
    pg = R.patched(B5.gap_sec, [("t = rd(os.path.join(DC, '3_過程', '07_GAP.md'))", 't = rd(%r)' % gcp)])
    with R.swap(B5, BOX=bb, gap_sec=pg):
        brg = R.run(B5.seg10)
    out.append(dao_need('⑧【沒做的】六條任一條撈不到卻寫成收掉了 ⇒ 必判不合(⑥ G-168 那一族從 07_GAP 複本拿掉)', '07_GAP.md 複本「## `G-168`」標題改掉', base, brg, [ix('【五】⑥')], '標題改掉',
                        (g2 != g, '複本以 ## `G-168` 起頭的節 %d 個' % len(re.findall(r'(?m)^## `G-168`', g2)))))
    os.remove(gcp)
    for k in ('【五】①②', '【五】③', '【五】④', '【五】⑤'):
        out.append(need_base('⑧【沒做的】%s 撈不到卻寫成收掉了 ⇒ 必判不合' % k, '要先那一條過', base, [ix(k)]) or R.cant(k, '', '基線 %s 過了,本批沒有寫這一道的破壞' % k))
    return out, '量表 = acc_032_recheck_b05.seg10 原樣(畫面 = b05_probe.roles12 原樣經 redrun_b17_probe 跑 base / vall / mgrfill / mgrdiff / none;API = b05_http 主趟當場重跑;BOX / ROOT / SPEC / gap_sec 換成複本)'


SEGS = {1: (seg01, True), 2: (seg02, False), 3: (seg03, True), 4: (seg04, False), 5: (seg05, False),
        6: (seg06, False), 7: (seg07, False), 8: (seg08, True), 9: (seg09, False), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(17, SEGS, sys.argv[1:]))
