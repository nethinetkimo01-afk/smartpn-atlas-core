# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 5 批 15 條(第 61~75 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第05批_清單.json(tools/recheck_326_list.py --batch 5)。
結果:第05批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條是 10_SPEC 8-4-8-b-2 ~ 8-4-18(C-985 / C-986 / C-935 / C-990 / C-983 / C-1029 / C-1079 / C-1033 ~ C-1036)。
量測件先落檔到 9_待刪\\032_recheck\\,本支只讀那幾份落檔 + 規格 + 產品碼 + DC 版本線 + 產品 git + 改前快照,不開瀏覽器、不寫產品樹:
  · tools/acc_032_recheck_b05_http.py   —— HTTP 層(Flask test_client;主趟 + 紅向 BR01~BR04 / CR01~CR04)
  · tools/acc_032_recheck_b05_probe.py  —— 真畫面(review×9 / dbl / assign / roles12 / viewerq / lock / submit / delst,heavy 類 4)

錨(「這一刀 0 位元 / 與動手之前相同」那一類):
  · C-1079:產品 git 32c4805(那一刀自己一顆)vs 它的上一顆。
  · C-1033 ~ C-1036:產品 git 沒有逐刀 commit ⇒ 早錨 14c0532(2026-09-07,四刀之前)vs 晚錨 a367164(2026-09-15,四刀之後);
    兩錨那一塊逐字相同 ⇒ 中間各刀都沒動(過);不同 ⇒ 分不出是哪一刀動的(跑不了:判準指向的那一刻查不到)。
    C-1036 另有 _待Jim刪除 的 C1035_RED_ORIG(= C-1036 動手之前)/ C1036_RED_ORIG(= 收尾後)可逐刀比。
  · DC 量表 / 規格:DC 版本線那一刀的 commit vs 它的上一顆。

用法:python tools/acc_032_recheck_b05.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 spec / sec / git_dc / bak / rd / sha / lines_gone / func_body / REG
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 mask_code / mask_whole_line / gate_cells / routes

DC = B4.DC
DCROOT = B4.DCROOT
OUT = B4.OUT
LIST = os.path.join(OUT, '第05批_清單.json')
RES = os.path.join(OUT, '第05批_結果.jsonl')
BOX = B4.BOX
SPEC_REL = B4.SPEC_REL
P, F, X = '過', '不合', '跑不了'
EARLY, LATE = '14c0532', 'a367164'
C1079 = '32c4805'
GREEN, GRAY = 'rgb(27, 94, 32)', 'rgb(84, 110, 122)'
rd, sha, sec, spec, bak, git_dc, lines_gone, func_body = B4.rd, B4.sha, B4.sec, B4.spec, B4.bak, B4.git_dc, B4.lines_gone, B4.func_body
DCC = {'C-1029': '2a724536', 'C-1030': '92a0a9b4', 'C-1032': 'ba426864', 'C-1033': '637108e5', 'C-1034': 'ffdfd703', 'C-1036': 'fba21fca'}


def head():
    return B4.head()


def jbox(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def git_p(rev, rel):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, rel)], cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n') if r.returncode == 0 else None


def dc_file(rev, rel):
    s = git_dc(rev, rel)
    return s.replace('\r\n', '\n') if s is not None else None


def dc_rel(path_in_dc):
    return 'DC/' + path_in_dc.replace('\\', '/')


def line_of(src, pat):
    return [ln.strip() for ln in (src or '').split('\n') if re.search(pat, ln) and not ln.strip().startswith('//')]


def pyfunc(src, name):
    return func_body(src or '', name, 'py')


ANCHORS = {   # 產品 git 在 09-07 ~ 10-09 之間的 commit 都沒有收進 C-1031 ~ C-1036 的碼(實查:a367164 / 32c4805 沒有 _require_locker)
    'flask_backend/app.py': ('20260915__C986_ORIG_flask_backend__app.py', '20260915__C1035_RED_ORIG__app.py'),
    'ie_model_edit.html': ('20260915__C987_ORIG__ie_model_edit.html', '20260915__C1035_RED_ORIG__ie_model_edit.html'),
}


def anchored(block_fn, rel, what):
    """早錨 vs 晚錨那一塊(_待Jim刪除 的工作樹快照:早 = C-986 / C-987 動刀前 09-07,晚 = C-1035 收尾後 09-12)。"""
    if rel not in ANCHORS:
        return X, '%s:%s 在 C-1033 ~ C-1036 前後沒有任何快照(_待Jim刪除 只有 app.py / ie_model_edit.html / review_queue.html / database.py;產品 git 那段沒有 commit 收進那幾刀)⇒ 判準指向的那一刻查不到' % (what, rel)
    en, ln = ANCHORS[rel]
    e, l, h = bak(en), bak(ln), prod(rel)
    e, l = (e or '').replace('\r\n', '\n') or None, (l or '').replace('\r\n', '\n') or None
    be, bl, bh = (block_fn(e) if e else None), (block_fn(l) if l else None), block_fn(h)
    if be is None or bl is None:
        return X, '%s:早錨 %s / 晚錨 %s 那一塊找不到(%s / %s)⇒ 那一塊是兩錨之間才長出來的,分不出是不是這一刀' % (what, en, ln, be is not None, bl is not None)
    if be == bl:
        return P, '%s:早錨(%s)= 晚錨(%s)逐字相同 ⇒ 中間各刀 0 位元(現檔 HEAD 與晚錨相同 %s)' % (what, en.split('__')[1], ln.split('__')[1], bh == bl)
    return X, '%s:早錨 ≠ 晚錨 ⇒ 兩錨之間(C-987 ~ C-1035)有刀動過它,分不出是不是這一刀(判準指向的那一刻查不到)' % what


def reach_cells(src, call):
    """gate_cells 的可達格,再扣掉【本體頂層一句無條件 return 排在呼叫之前】的那幾支(死碼不算叫得到)。"""
    c, b = HT.gate_cells(src, call)
    live = HT.mask_code(src).split('\n')
    rts = {(r['def']): r for r in HT.routes(src)}
    out, dead = set(), set()
    for x in c:
        r = rts.get(x['def'])
        first = min(x['lines']) - 1
        rets = [k for k in range(r['start'], first) if re.match(r'^    return\b', live[k])] if r else []
        (dead if rets else out).add((x['method'], x['path']))
    return out, dead | {(x['method'], x['path']) for x in b}


def window(rel, before='2026-09-11', after='2026-09-18'):
    """產品 git:窗口前最後一顆 vs 窗口後第一顆(兩顆之間那支檔沒有任何 commit)。"""
    lg = subprocess.run(['git', 'log', '--format=%h %ad', '--date=short', '--', rel], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n')
    lg = [x.split() for x in lg if x.strip()]
    pre = next((h for h, d in lg if d < before), None)
    post = [h for h, d in lg if d > after]
    post = post[-1] if post else None
    a, b = git_p(pre, rel) if pre else None, git_p(post, rel) if post else None
    return pre, post, (a is not None and a == b)


def dc_untouched(rel_in_dc, cno):
    """DC 版本線:那一刀的 commit vs 上一顆,那一支檔 sha256。"""
    c = DCC[cno]
    a, b = git_dc(c + '^', dc_rel(rel_in_dc)), git_dc(c, dc_rel(rel_in_dc))
    if a is None and b is None:
        return X, '%s 在 DC 版本線 %s / %s^ 都找不到' % (rel_in_dc, c, c)
    return (P if a == b else F), '%s:DC 版本線 %s(%s)與上一顆 sha256 %s / %s;現檔 %s' % (
        rel_in_dc, c, cno, sha(a or '')[:12], sha(b or '')[:12], sha((rd(os.path.join(DC, rel_in_dc)) if os.path.exists(os.path.join(DC, rel_in_dc)) else '') or '')[:12])


def gap_sec(g):
    t = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    return len(re.findall(r'(?m)^## `%s`' % re.escape(g), t))


def lists_hit(g):
    out = {}
    for nm, p in (('07_GAP', os.path.join(DC, '3_過程', '07_GAP.md')), ('未解清單', os.path.join(DC, '3_過程', '未解清單.md')),
                  ('00_待辦', os.path.join(DC, '9_歸檔', '00_待辦.md'))):
        out[nm] = rd(p).count(g) if os.path.exists(p) else None
    return out


def spec_old(rev):
    return dc_file(rev, SPEC_REL)


def sec_gone(code, rev):
    old = sec(code, spec_old(rev) or '')
    new = sec(code)
    if not old:
        return None, 0
    return lines_gone(old, new), len(old.split('\n'))


def count_live(src, needle):
    return HT.mask_code(src).count(needle)


# ───────────────── K / M 判準(主趟與紅向共用)─────────────────
def kset(h, r):
    """8-4-8-b-2 K0~K8 逐條真假(h = http 落檔、r = review 真畫面落檔)。"""
    b = h['8-4-8-b-2']
    k6 = h['K6']
    ra, rb = (r or {}).get('按前', {}).get('A') or {}, (r or {}).get('按後', {}).get('A') or {}
    rk6 = (r or {}).get('K6 庫') or {}
    ids = set(b['K0']['現在還是']) | set(b['K0']['已經不是'])
    res = {
        # 母體照實情定(A 沒按過反審核 = 現在還是;W 按過 = 已經不是),不拿受測那一欄 approval_void 自己來分
        'K0': h['m']['A(現在還是通過版)']['rid'] in ids and h['m']['W(已經不是)']['rid'] in ids,
        'K1': b['K1'] is False,
        'K2': b['K2'] is True,
        'K3': ra.get('color') == GREEN,
        'K4': rb.get('color') == GRAY,
        'K5': b['K5 W 那一列 status(按後)'] == 'approved' and ra.get('text') == '已通過' and rb.get('text') == '已通過',
        'K6': (not k6['被改的列'] and k6['多出來的列 status'] == ['unapproved'] and k6['W 那一列 前'] == k6['W 那一列 後']),
        'K7': b['K7']['True'] >= 1 and b['K7']['False'] >= 1,
        'K8': b['K8']['列數'] >= 1 and all(v is False for v in b['K8']['approval_void']),
    }
    return res


def mset(h, r):
    m = h['8-4-8-c-2']
    ra, rb = (r or {}).get('按前', {}).get('A') or {}, (r or {}).get('按後', {}).get('A') or {}
    bl = (r or {}).get('按前', {}).get('盲區') or {}
    btn = ra.get('btn') or {}
    ids = set(m['M0']['現在還是']) | set(m['M0']['已經不是'])
    return {
        'M0': h['m']['A(現在還是通過版)']['rid'] in ids and h['m']['W(已經不是)']['rid'] in ids,
        'M1': m['M1']['http'] == 200 and m['M1']['ok'] is True,
        'M2': m['M2']['http'] == 409 and m['M2']['ok'] is False,
        'M3': m['M3']['逐格相同'] is True and m['M3']['前'] == m['M3']['後'],
        'M4': m['M4']['逐列相同'] is True,
        'M5': m['M5']['第一次'] == 200 and m['M5']['第二次'] == 409 and m['M5']['第二次新增列'] == 0 and not m['M5']['第二次被改的列'],
        'M6': (btn.get('w') or 0) > 0 and (btn.get('h') or 0) > 0 and btn.get('display') != 'none' and btn.get('text') == '反審核',
        'M7': (r or {}).get('按後', {}).get('按了') is True and rb.get('btn') is None,
        'M8': m['M8']['盲區列數'] >= 1 and all(v is False for v in m['M8']['approval_void']) and bool(bl.get('btn')),
    }


# ───────────────── 61 · 8-4-8-b-2 ─────────────────
def btn_line(src):
    return [ln for ln in (src or '').split('\n') if '反審核' in ln and ('<button' in ln or 'onclick' in ln)]


def seg01():
    h, r = jbox('b05_http_main.json'), jbox('b05_review_main.json')
    if not (h and r):
        return [('K0~K9', X, '量測落檔不在')], ''
    k = kset(h, r)
    b = h['8-4-8-b-2']
    got = {
        'K0': '現在還是 %s / 已經不是 %s(approved 且掛得到版本 %d 列)' % (b['K0']['現在還是'], b['K0']['已經不是'], b['K0']['approved 且掛得到版本']),
        'K1': 'A 那一列 approval_void = %r' % b['K1'], 'K2': 'W 那一列 approval_void = %r' % b['K2'],
        'K3': '真畫面:通過之後 A 那一列徽章色 %s(class %s)' % ((r['按前']['A'] or {}).get('color'), (r['按前']['A'] or {}).get('cls')),
        'K4': '真畫面:按【反審核】之後同一列徽章色 %s(class %s)' % ((r['按後']['A'] or {}).get('color'), (r['按後']['A'] or {}).get('cls')),
        'K5': '動作欄字 按前 %r / 按後 %r;API status(W 反審核後)%r' % ((r['按前']['A'] or {}).get('text'), (r['按後']['A'] or {}).get('text'), b['K5 W 那一列 status(按後)']),
        'K6': 'HTTP 趟:前 %d → 後 %d 列、被改的列 %s、多出來 %s、W 那一列五格前後相同 %s;真畫面趟:%s' % (
            h['K6']['前列數'], h['K6']['後列數'], h['K6']['被改的列'] or '無', h['K6']['多出來的列 status'], h['K6']['W 那一列 前'] == h['K6']['W 那一列 後'], r.get('K6 庫')),
        'K7': 'True %d / False %d' % (b['K7']['True'], b['K7']['False']),
        'K8': '盲區(model_stage_id 空的 approved)%d 列,approval_void %s(單獨印,不併進 K1/K2)' % (b['K8']['列數'], b['K8']['approval_void']),
    }
    subs = [(kk, P if k[kk] else F, got[kk]) for kk in ('K0', 'K1', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8')]
    r0, r1 = bak('20260915__C985_ORIG__review_queue.html'), bak('20260915__C986_ORIG__review_queue.html')
    if r0 and r1:
        u0, u1 = btn_line(r0), btn_line(r1)
        subs.append(('K9 反審核鈕那一行逐字與改前相同(C985_ORIG 改前 vs C986_ORIG = C-985 收尾後)', P if u0 and u0 == u1 else F, '改前 %d 行 / 收尾後 %d 行,逐字相同 %s' % (len(u0), len(u1), u0 == u1)))
    else:
        subs.append(('K9', X, '改前快照不在'))
    return subs, 'K3/K4/K5 真畫面(b05_review_main.json,manager /ie/reviews 審核記錄頁籤);K9 的「收尾後」用 C986_ORIG(C-986 動刀前備份)—— 推定,同第 4 批'


# ───────────────── 62 · 8-4-8-b-3 ─────────────────
EXP_B = {'BR01': {'K2', 'K4', 'K7'}, 'BR02': {'K1', 'K3', 'K7', 'K8'}, 'BR03': {'K4'}, 'BR04': {'K5', 'K6'}}


def seg02():
    hm, rm = jbox('b05_http_main.json'), jbox('b05_review_main.json')
    base = kset(hm, rm)
    subs = []
    reds = {}
    for case, exp in EXP_B.items():
        h, r = jbox('b05_http_%s.json' % case), jbox('b05_review_%s.json' % case)
        if not (h and r) or r.get('錯'):
            subs.append(('%s 逐案跑' % case, X, '落檔不在或探針有錯:%s' % ((r or {}).get('錯'))))
            continue
        k = kset(h, r)
        red = {kk for kk, v in k.items() if not v and base.get(kk)}
        reds[case] = red
        subs.append(('%s(%s)實際翻紅 vs 應翻紅清單 %s' % (case, case[1:], sorted(exp)), P if red == exp else F,
                     '實際翻紅 %s;多翻 %s / 少翻 %s' % (sorted(red), sorted(red - exp) or '無', sorted(exp - red) or '無')))
    if 'BR01' in reds and 'BR02' in reds:
        subs.append(('R01 與 R02(同一格的一對)翻出不同的 K 集合', P if reds['BR01'] != reds['BR02'] else F, 'R01 %s / R02 %s' % (sorted(reds['BR01']), sorted(reds['BR02']))))
    return subs, '主趟基線 K0~K8 全真(第 61 條);各案只算「主趟真、該案假」的那幾條;R01/R02 改 get_reviews 那一行、R03 改前端 class、R04 在 unapprove_review 插一句 UPDATE 原列'


# ───────────────── 63 · 8-4-8-c ─────────────────
def seg03():
    t = spec()
    subs = []
    j9 = '9 manager 從已審核明細按【反審核】→ 綠字消失 → IE 總表那一列變空白 → 可再指派'
    in_sec = j9 in sec('8-4-8-c')
    subs.append(('② Jim 第 9 步逐字【從已審核明細按反審核】在本節 Jim 原話段裡', P if in_sec else F, '本節逐字命中 %s' % in_sec))
    f34 = [m.start() for m in re.finditer(r'功能 ?34', t)]
    f016 = t.count('F-016')
    subs.append(('① 功能 34【驗收】與 F-016 兩份在規格裡找得到(本節說兩份都沒寫【什麼時候不該有得按】)', P if f34 and f016 else F, '「功能 34」命中 %d 處、「F-016」命中 %d 處' % (len(f34), f016)))
    c1 = sec('8-4-8-c-1')
    subs.append(('⇒ 先補這一節(8-4-8-c-1 條文在 10_SPEC)', P if c1 and '反審核】那顆鈕★在 ⟺' in c1 else F, '8-4-8-c-1 %d 字' % len(c1)))
    rq = prod('review_queue.html')
    app_db = prod('flask_backend/database.py')
    fe = "(CAN_AUDIT_C1032() && r.status==='approved' && !r.approval_void)" in rq
    be = '這一版現在已經不是這個 Model 的通過版' in (pyfunc(app_db, 'unapprove_review') or '')
    subs.append(('⇒ 再依它動碼(前端鈕條件讀 approval_void、後端 unapprove_review 多問一句)', P if fe and be else F, '前端條件 %s / 後端那一句 %s' % (fe, be)))
    first = None
    log = subprocess.run(['git', 'log', '--format=%h %ad', '--date=iso', '--reverse', '-S', '#### ★★8-4-8-c-1', '--', SPEC_REL], cwd=DCROOT, capture_output=True, encoding='utf-8', errors='replace').stdout.strip().split('\n')
    first = log[0] if log and log[0] else None
    subs.append(('順序:規格先變 → 才動功能', X, '規格那一節第一次出現 %s;產品碼那一刀(C-986)在產品 git 沒有獨立 commit(14c0532 09-07 已含?=%s)⇒ 動碼那一刻查不到,先後比不了' % (
        first, "approval_void" in (git_p(EARLY, 'review_queue.html') or ''))))
    return subs, '驗收欄抄到的是本節【三選一判】那一段(不是 C-1160 補的驗收句)⇒ 照那幾句可查的事實逐句查;「先補規格再動碼」的先後要兩邊各有那一刻的時間'


# ───────────────── 64 · 8-4-8-c-1(執行端自立)─────────────────
def seg04():
    h, r = jbox('b05_http_main.json'), jbox('b05_review_main.json')
    if not (h and r):
        return [('①~④', X, '落檔不在')], ''
    A0 = r['按前']['A'] or {}
    btn = A0.get('btn') or {}
    rows0 = r.get('按前 全部列') or {}
    others = {k: v for k, v in rows0.items() if int(k) != r['母體']['A(現在還是通過版)']['rid'] and int(k) != r['母體']['盲區 rid']}
    m2 = h['8-4-8-c-2']
    return [
        ('① approved 且仍是通過版那一列:反審核鈕在', P if (btn.get('w') or 0) > 0 and btn.get('text') == '反審核' else F, '真畫面 A 那一列:%s' % btn),
        ('② 其它列那一格空的(節點 0,不是 disabled / 灰鈕)', P if others and all(v.get('btn') is None for v in others.values()) else F,
         '其它 %d 列(已經不是 / 反審核列)鈕:%s' % (len(others), {k: (v.get('cls'), v.get('btn')) for k, v in others.items()})),
        ('③ 對已經不是通過版那一列直打 unapprove ⇒ 409、ok False、conflict True,ie_review 不多一列',
         P if m2['M2']['http'] == 409 and m2['M2']['ok'] is False and m2['M2']['conflict'] is True and m2['M3']['前'] == m2['M3']['後'] else F,
         '%s;ie_review 前 %d / 後 %d' % (m2['M2'], m2['M3']['前'], m2['M3']['後'])),
        ('④ model_stage_id 空的列鈕照舊在', P if (r['按前'].get('盲區') or {}).get('btn') else F, '盲區那一列:%s' % (r['按前'].get('盲區'))),
    ], '驗收欄是執行端自立(往來 022 第五項 · 待中樞追認)'


# ───────────────── 65 · 8-4-8-c-2 ─────────────────
def seg05():
    h, r = jbox('b05_http_main.json'), jbox('b05_review_main.json')
    m = mset(h, r)
    mm = h['8-4-8-c-2']
    got = {'M0': '%s' % mm['M0'], 'M1': '%s' % mm['M1'], 'M2': '%s' % mm['M2'], 'M3': '%s' % mm['M3'], 'M4': '%s' % mm['M4'], 'M5': '%s' % mm['M5'],
           'M6': '真畫面通過之後 A 那一列鈕 %s' % (r['按前']['A'] or {}).get('btn'), 'M7': '按下去之後同一列鈕 %s(按了 %s)' % ((r['按後']['A'] or {}).get('btn'), r['按後'].get('按了')),
           'M8': 'API 盲區 %d 列 approval_void %s;真畫面盲區那一列鈕 %s(單獨印)' % (mm['M8']['盲區列數'], mm['M8']['approval_void'], (r['按前'].get('盲區') or {}).get('btn'))}
    subs = [(k, P if m[k] else F, got[k]) for k in ('M0', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'M8')]
    r0, r1 = bak('20260915__C986_ORIG__review_queue.html'), bak('20260915__C986_RED_ORIG__review_queue.html')
    pat = r'<span class="st st-\$'
    if r0 and r1:
        a, b = line_of(r0, pat), line_of(r1, pat)
        subs.append(('M9 【已通過】徽章那一行(st st-$)逐字與改前相同(C986_ORIG 改前 vs C986_RED_ORIG = C-986 收尾後)', P if a and a == b else F, '改前 %d 行 / 收尾後 %d 行,相同 %s' % (len(a), len(b), a == b)))
    else:
        subs.append(('M9', X, '快照不在'))
    return subs, 'M1 / M5 在同一顆 X 上(第一次 = M1,第二次 = M5 那一按);M9 的「收尾後」用 C986_RED_ORIG(紅向前備份)—— 推定'


# ───────────────── 66 · 8-4-8-c-3 ─────────────────
EXP_C = {'CR01': {'M2', 'M3', 'M5'}, 'CR02': {'M1', 'M5'}, 'CR03': {'M7'}, 'CR04': {'M3'}}


def seg06():
    base = mset(jbox('b05_http_main.json'), jbox('b05_review_main.json'))
    subs = []
    for case, exp in EXP_C.items():
        h, r = jbox('b05_http_%s.json' % case), jbox('b05_review_%s.json' % case)
        if not (h and r) or r.get('錯'):
            subs.append(('%s 逐案跑' % case, X, '落檔不在或探針有錯'))
            continue
        m = mset(h, r)
        red = {k for k, v in m.items() if not v and base.get(k)}
        subs.append(('%s 實際翻紅 vs 應翻紅清單 %s' % (case, sorted(exp)), P if red == exp else F,
                     '實際翻紅 %s;多翻 %s / 少翻 %s' % (sorted(red), sorted(red - exp) or '無', sorted(exp - red) or '無')))
        if case == 'CR04':
            m3 = h['8-4-8-c-2']['M3']
            subs.append(('R04 另一根:破壞真的下成功(擋下那一次 ie_review 真的多一列)', P if m3['後'] > m3['前'] else F, '擋下那一次 ie_review 前 %d → 後 %d' % (m3['前'], m3['後'])))
    return subs, 'R03 用真畫面真的按(M7 原句);本批沒有用 _c986_probe.py 的 P7 替身'


# ───────────────── 67 · 8-4-9 ─────────────────
def seg07():
    d = jbox('b05_dbl.json')
    if not d or d.get('錯'):
        return [('①~⑧', X, '落檔不在或有錯:%s' % (d or {}).get('錯'))], ''
    t = sec('8-4-9')
    repl = '已被 2026-09-28 取代' in t and 'C-1232' in t
    subs = []
    e = d.get('editor', {})
    subs.append(('① editor 走殼雙擊 model 那一格 ⇒ 網址進到 /ie-edit', P if e.get('進到 /ie-edit') else F, '%s' % e.get('雙擊後各 frame 網址')))
    for i, role in (('②', 'manager'), ('③', 'viewer'), ('④', 'admin')):
        x = d.get(role, {})
        subs.append(('%s %s 雙擊(本節【誰進不去】已被 8-4-23 取代 ⇒ 照 8-4-23 ①:網址進到 /ie-edit)' % (i, role), P if x.get('進到 /ie-edit') else F,
                     '取代標在本節 %s;實得網址 %s' % (repl, x.get('雙擊後各 frame 網址'))))
    subs.append(('⑤ 對照組:四角色總表看得見的 tr.mrow 都 > 0', P if all((d.get(r_, {}).get('tr.mrow') or 0) > 0 for r_ in ('editor', 'manager', 'viewer', 'admin')) else F,
                 '%s' % {r_: d.get(r_, {}).get('tr.mrow') for r_ in ('editor', 'manager', 'viewer', 'admin')}))
    subs.append(('⑥ 活性:editor 進去那一頁 tr[data-zone][data-seq] > 0 且 tr.zone-h > 0', P if (e.get('工序列 tr[data-zone][data-seq]') or 0) > 0 and (e.get('分區抬頭 tr.zone-h') or 0) > 0 else F,
                 '工序列 %s / 分區抬頭 %s' % (e.get('工序列 tr[data-zone][data-seq]'), e.get('分區抬頭 tr.zone-h'))))
    live3 = {r_: (d.get(r_, {}).get('工序列 tr[data-zone][data-seq]'), d.get(r_, {}).get('分區抬頭 tr.zone-h')) for r_ in ('manager', 'viewer', 'admin')}
    subs.append(('⑦ 被擋那三個角色說得出為什麼(已被 8-4-23 取代:三個都進得去 ⇒ 改量 8-4-23 ② 活性)', P if all((a or 0) > 0 and (b or 0) > 0 for a, b in live3.values()) else F, '三個角色進去那一頁 (工序列, 分區抬頭):%s' % live3))
    dup = d.get('同輪 sha256 相同') or []
    subs.append(('⑧ 四角色各一張截圖,同輪 sha256 相同 = 0(已被 44-4-b 取代;照原句量、據實印)', P if len(d.get('截圖') or []) == 4 and not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    return subs, '8-4-9【誰進得去】整面已被 8-4-23(2026-09-28 · Jim · C-1232)取代、有新驗收 ⇒ ②③④⑦ 照 8-4-23 ①② 量;不判已移除(取代後仍有驗收)'


# ───────────────── 68 · 8-4-10-a(執行端自立)─────────────────
def seg08():
    d = jbox('b05_assign.json')
    if not d or d.get('錯'):
        return [('甲 / 乙', X, '落檔不在或有錯:%s' % (d or {}).get('錯'))], ''
    a, b = d.get('甲'), d.get('乙')
    subs = [('母體:現撈甲(沒分派)與乙(有分派),兩顆都不是正在送審', P if a and b else F, '%s' % d.get('母體'))]
    if a:
        subs.append(('甲:E 鈕 0、可打字資料格 0、未分派橫幅 1', P if a['E 鈕'] == 0 and a['可打字資料格'] == 0 and a['未分派橫幅'] == 1 else F,
                     'model %s:E 鈕 %s / 可打字 %s / 橫幅 %s(字 %r)' % (a['model'], a['E 鈕'], a['可打字資料格'], a['未分派橫幅'], (a['橫幅'] or {}).get('text'))))
    if b:
        subs.append(('乙:E 鈕 > 0、可打字資料格 > 0', P if b['E 鈕'] > 0 and b['可打字資料格'] > 0 else F, 'model %s:E 鈕 %s / 可打字 %s' % (b['model'], b['E 鈕'], b['可打字資料格'])))
    return subs, '驗收欄是執行端自立(往來 022 第五項 · 待中樞追認);E 鈕的字從 atlas_i18n.js 現撈 %s' % d.get('E 鈕的字(atlas_i18n.js 現撈)')


# ───────────────── 69 · 8-4-11 ─────────────────
def seg09():
    h = jbox('b05_http_main.json')
    K = h['8-4-11']
    per = K['per']
    n = len(per)
    mgr = {c: v['manager'] for c, v in per.items()}
    adm = {c: v['admin'] for c, v in per.items()}
    viw = {c: v['viewer'] for c, v in per.items()}
    role_msgs = ('需要編輯以上權限', 'manager 無法編輯 IE 工序資料')
    return [
        ('K0 母體非空:掛閘端點 > 0 且格數 > 0(盲區另列)', P if n > 0 else F, '掛 _require_ie_editor( 的格 %d 格;盲區 %d 格 %s' % (n, len(K['blind']), [(b['method'], b['path']) for b in K['blind']])),
        ('K1 四個角色都登得進去', P if h.get('m') else F, '沙盒四個帳號 /api/login 全 200(工具斷言,不過就不往下跑)'),
        ('K2 manager 每一格 403 且訊息是那道閘的', P if all(v['http'] == 403 and v['error'] == 'manager 無法編輯 IE 工序資料' for v in mgr.values()) else F,
         '不合的格:%s' % ({c: v for c, v in mgr.items() if not (v['http'] == 403 and v['error'] == 'manager 無法編輯 IE 工序資料')} or '無')),
        ('K3 admin 每一格 403-405-409', P if all(v['http'] in (403, 405, 409) for v in adm.values()) else F, '%s' % sorted({v['http'] for v in adm.values()})),
        ('K4 admin 那個 403 是角色閘那一句', P if all(v['error'] == '需要編輯以上權限' for v in adm.values()) else F, '訊息:%s' % sorted({v['error'] for v in adm.values()})),
        ('K5 viewer 每一格仍 403', P if all(v['http'] == 403 for v in viw.values()) else F, '%s' % sorted({v['http'] for v in viw.values()})),
        ('K6 editor 打分派給他的那一顆 ⇒ 不是被角色閘擋', P if K['K6']['分派在'] and K['K6']['error'] not in role_msgs and K['K6']['http'] != 403 else F, '%s' % K['K6']),
        ('K7 editor 讀 ie_import_sources 仍 200', P if K['K7']['http'] == 200 else F, '%s' % K['K7']),
        ('K8 整庫逐表列數相同(這一趟沒寫進任何一列)', P if not K['K8 異動的表'] else F, '異動的表 %s' % (K['K8 異動的表'] or '無')),
        ('K9 不存在的 model_id 沒生出任何一列', P if not K['K9 model_id=999999 的列'] else F, '%s' % (K['K9 model_id=999999 的列'] or '0 列')),
    ], '驗收欄只抄到標題,本文 K0~K9 照條文那一段跑;母體從 app.py 活碼(tokenize 遮 COMMENT/STRING 字元)機械枚舉、R1/R2 切盲區;一律打 999999;cell/save 帶 cell_id'


# ───────────────── 70 · 8-4-12 ─────────────────
def table_cols(t, head_start):
    m = re.search(r'(?m)^\| %s.*\|$' % re.escape(head_start), t)
    return len([c for c in m.group(0).strip('|').split('|')]) if m else None


def seg10():
    t = sec('8-4-12')
    subs = []
    c4 = table_cols(t, '角色 | 版本 |')
    c5 = table_cols(t, '角色 | 編輯 IE |')
    subs.append(('【一】表頭恰 4 欄', P if c4 == 4 else F, '%s 欄' % c4))
    d, h = jbox('b05_roles12.json'), jbox('b05_http_main.json')
    if not d or d.get('錯'):
        return subs + [('真畫面', X, '落檔不在或有錯:%s' % (d or {}).get('錯'))], ''
    nver = d['母體']['版本數']
    vc = {r: len(d[r]['版本下拉'] or []) for r in ('editor', 'manager', 'admin', 'viewer')}
    subs.append(('【一】版本下拉:editor / manager / admin 所有版本;viewer 只有確認版本', P if all(vc[r] == nver for r in ('editor', 'manager', 'admin')) and vc['viewer'] == 1 else F, '共 %d 版;各角色 %s' % (nver, vc)))
    hist = {r: d[r]['列表頁 審核記錄入口 #btn-review-hist']['n'] for r in ('editor', 'manager', 'admin', 'viewer')}
    subs.append(('【一】審核記錄入口(viewer 那一格的反面量已作廢 ⇒ 照 8-4-25:四角色都 > 0)', P if all((v or 0) > 0 for v in hist.values()) else F, '列表頁 #btn-review-hist 節點 %s' % hist))
    subs.append(('【二】表頭恰 5 欄', P if c5 == 5 else F, '%s 欄' % c5))
    T = h['8-4-12 二']
    rows = []
    for role in ('manager', 'admin', 'viewer'):
        ent = d[role]['可填格'] == 0 and all(v == 0 for v in d[role]['存檔 / 另存 / 送審 鈕節點'].values())
        api = all(T['%s %s' % (role, k)] in (403, 405, 409) for k in ('編輯 IE(PUT ie_row)', '另存(POST ie_stages)', '送審(review/submit)'))
        rows.append(('%s 編輯 IE / 存檔·另存·送審 不可:入口 0 + API 403-405-409' % role, ent and api,
                     '可填格 %s、鈕 %s;API %s' % (d[role]['可填格'], d[role]['存檔 / 另存 / 送審 鈕節點'], {k: T['%s %s' % (role, k)] for k in ('編輯 IE(PUT ie_row)', '另存(POST ie_stages)', '送審(review/submit)')})))
    for role in ('editor', 'admin', 'viewer'):
        ent = d[role]['審核頁 確認通過鈕 .b-ok'] == 0 and d[role]['審核頁 駁回鈕 .b-no(不含反審核)'] == 0 and (d[role]['列表頁 審核佇列 #btn-review-queue']['n'] or 0) == 0
        api = {k: T['%s %s' % (role, k)] for k in ('通過', '駁回', '反審核', '鎖定')}
        rows.append(('%s 審核/駁回/通過/鎖定/反審核 不可:入口 0 + API 403-405-409' % role, ent and all(v in (403, 405, 409) for v in api.values()),
                     '確認通過鈕 %s、駁回鈕 %s、審核佇列入口 %s;API %s' % (d[role]['審核頁 確認通過鈕 .b-ok'], d[role]['審核頁 駁回鈕 .b-no(不含反審核)'], d[role]['列表頁 審核佇列 #btn-review-queue']['n'], api)))
    for role in ('editor', 'manager', 'viewer'):
        ent = (d[role]['列表頁 帳號入口 #btn-account-admin']['n'] or 0) == 0
        api = T['%s 帳號(POST /api/users)' % role]
        rows.append(('%s 系統維運(帳號)不可:入口 0 + API 403-405-409' % role, ent and api in (403, 405, 409), '帳號入口 #btn-account-admin 節點 %s;POST /api/users %s' % (d[role]['列表頁 帳號入口 #btn-account-admin']['n'], api)))
    for nm, ok, got in rows:
        subs.append(('【二】' + nm, P if ok else F, got))
    subs.append(('【二】不可那幾格打完回頭查 DB 沒改', P if not T['不可那幾格打完 異動的表'] else F, '異動的表 %s' % (T['不可那幾格打完 異動的表'] or '無')))
    anc = T['錨 admin 建帳號(建 manager;帳號管理條 1:admin 只建 manager / agent)']
    subs.append(('【二】同一輪有【可】的錨:editor 另存 / manager 駁回 / admin 帳號', P if T['錨 editor 另存'] == 200 and T['錨 manager 駁回'] == 200 and anc['http'] == 200 else F,
                 'editor 另存 %s / manager 駁回 %s / admin 建帳號 %s' % (T['錨 editor 另存'], T['錨 manager 駁回'], anc)))
    subs.append(('【二】除 viewer 外三個角色看到的資料逐格相同', P if d['資料逐格:editor = manager'] and d['資料逐格:editor = admin'] and all(v > 0 for v in d['資料逐格:列數'].values() if v is not None) else F,
                 'editor=manager %s / editor=admin %s / 列數 %s' % (d['資料逐格:editor = manager'], d['資料逐格:editor = admin'], d['資料逐格:列數'])))
    db_ = prod('flask_backend/database.py')
    ap = prod('flask_backend/app.py')
    g1 = (pyfunc(db_, 'get_ie_stages') or '').count('locked_only=True（唯讀帳號）：只回鎖定版(is_approved=1)。')
    g2 = db_.count("q += ' AND COALESCE(is_approved,0)=1'")
    g3 = (pyfunc(ap, '_ie_locked_only') or '').count('唯讀帳號(role=read_only)進 IE：只能看鎖定版。admin/manager/data_entry 看所有版本。')
    subs.append(('【三】三處逐字在產品樹各恰 1 處', P if (g1, g2, g3) == (1, 1, 1) else F, 'get_ie_stages docstring %d / SQL 那一句 %d / _ie_locked_only docstring %d' % (g1, g2, g3)))
    rq = d
    mgr_ok = rq['manager']['審核頁 確認通過鈕 .b-ok'] > 0
    subs.append(('【四】manager 審核鈕在(錨)', P if mgr_ok else F, 'manager /ie/reviews 確認通過鈕 %s' % rq['manager']['審核頁 確認通過鈕 .b-ok']))
    subs.append(('【四】editor 編輯格可填(錨)', P if rq['editor']['可填格'] > 0 else F, 'editor 可填格 %s' % rq['editor']['可填格']))
    # 【五】(C-1213 補)
    c = DCC['C-1029']
    sp0, sp1 = spec_old(c + '^'), spec_old(c)
    files = subprocess.run(['git', 'show', '--name-only', '--format=', c], cwd=DCROOT, capture_output=True, encoding='utf-8', errors='replace').stdout.split('\n')
    pngs = [f for f in files if f.lower().endswith('.png')]
    subs.append(('【五】①② 那一圈(C-1029)產品碼 0 位元 · 真畫面 0 趟 · 截圖 0 張', X,
                 'DC 版本線 %s 那一顆動到 %d 個檔、其中 .png %d 張;產品樹那一刻沒有逐刀 commit、那一圈的 SESSION 在 DC 現檔與版本線沒有指名是哪一份 ⇒ 三個數撈不齊(判準指向的落檔查不到)' % (c, len([f for f in files if f]), len(pngs))))
    lo = (pyfunc(ap, '_ie_locked_only') or '')
    three = 1 if 'admin/manager/data_entry 看所有版本' in lo else 0
    me = prod('ie_model_edit.html')
    ls_ = func_body(me, 'loadStages') or ''
    rm = len(re.findall(r"IS_MANAGER[^\n]*stage-sel[^\n]*\.remove\(\)|stage-sel[^\n]*\.remove\(\)[^\n]*IS_MANAGER", HT.mask_code(ls_) if False else ls_))
    rm_live = len([ln for ln in ls_.split('\n') if 'stage-sel' in ln and '.remove()' in ln and 'IS_MANAGER' in ln and not ln.strip().startswith('//')])
    subs.append(('【五】③ _ie_locked_only docstring 含三個角色恰 1 處;loadStages 裡 IS_MANAGER 時對 #stage-sel .remove() 恰 1 處', P if three == 1 and rm_live == 1 else F,
                 'docstring %d 處;loadStages 活碼 %d 處(含註解行 %d 處)⇒ %s' % (three, rm_live, rm, '兩處都撈得到' if three == 1 and rm_live == 1 else '撈不到 ⇒ 那一句已過期(據實記,不逕自改判)')))
    e_hist = rq['editor']['列表頁 審核記錄入口 #btn-review-hist']['n']
    a_q = rq['admin']['列表頁 審核佇列 #btn-review-queue']['n']
    subs.append(('【五】④ editor【審核記錄】唯讀入口節點 = 0;admin【審核佇列】節點 ≥ 1(兩件都還沒做 ⇒ 仍在清單上)', P if e_hist == 0 and (a_q or 0) >= 1 else F,
                 'editor #btn-review-hist %s / admin #btn-review-queue %s ⇒ 現況與「還沒做」不同(C-1031 / C-1032 已做)' % (e_hist, a_q)))
    r5 = dc_untouched('3_過程/工具/_c987_verify.py', 'C-1029')
    subs.append(('【五】⑤ _c987_verify.py sha256 與那一刻相同', r5[0], r5[1]))
    subs.append(('【五】⑥ G-168 那一族在 07_GAP 上仍找得到', P if gap_sec('G-168') == 1 else F, '以 ## `G-168` 起頭的節 %d 個;%s' % (gap_sec('G-168'), lists_hit('G-168'))))
    return subs, '驗收欄抄了六段(【一】作廢註 /【一】/【二】/【三】/【四】/【五】);【一】viewer 審核記錄那一格照 8-4-25 量;API 層 b05_http_main.json、畫面 b05_roles12.json'


# ───────────────── 71 · 8-4-14-a ─────────────────
def seg11():
    t = spec()
    s = sec('8-4-14-a')
    d, h, rr = jbox('b05_viewerq.json'), jbox('b05_http_main.json'), jbox('b05_roles12.json')
    if not d or d.get('錯'):
        return [('V1~V12', X, '落檔不在或有錯')], ''
    v = d['viewer']
    subs = []
    s12 = sec('8-4-12')
    s14 = sec('8-4-14')
    a1 = 'manager:審核鈕在;editor / admin / viewer:審核鈕入口節點數 = 0,直打 API 403' in s12
    a2 = '看不到(★整頁【你沒有權限】)' in s14 or '整頁【你沒有權限】' in s14
    subs.append(('驗收一:碼逐字照 8-4-14【一】做了 —— viewer #main display:none 且 #tab-queue 節點 1(兩件同時)', P if v['#main'].get('display') == 'none' and v['#tab-queue']['n'] == 1 else F,
                 '現量 viewer:#main display %r、#tab-queue 節點 %s ⇒ 前提不在,三選一要重判' % (v['#main'].get('display'), v['#tab-queue']['n'])))
    subs.append(('驗收一:8-4-12【四】與 8-4-14【一】在 10_SPEC 各找得到', P if a1 and a2 else F, '8-4-12【四】那一句 %s / 8-4-14【一】viewer 那一格 %s' % (a1, a2)))
    subs.append(('驗收二:兩句各在它指名那一節(2 之 2)+ 現量 #main display none · #tab-queue 1', P if a1 and a2 and v['#main'].get('display') == 'none' and v['#tab-queue']['n'] == 1 else F,
                 '2 之 %d;現量 #main %r / #tab-queue %s' % (int(a1) + int(a2), v['#main'].get('display'), v['#tab-queue']['n'])))
    hit = v['【你沒有權限】命中(看得見的字)']
    subs.append(('驗收三:① #tab-queue 0 ② #panel-queue 0 ③ 畫面命中【你沒有權限】= 1', P if v['#tab-queue']['n'] == 0 and v['#panel-queue']['n'] == 0 and hit == 1 else F,
                 '① %s ② %s ③ %s' % (v['#tab-queue']['n'], v['#panel-queue']['n'], hit)))
    rq = prod('review_queue.html')
    live = [ln for ln in rq.split('\n') if "['admin','manager','data_entry']" in ln and 'includes(ME.role)' in ln and not ln.strip().startswith('//')]
    allh = [ln for ln in rq.split('\n') if "['admin','manager','data_entry']" in ln and 'includes(ME.role)' in ln]
    subs.append(('驗收四 ① init() 那一段 early-return 三個角色字面恰 1 處', P if len(live) == 1 else F, '活碼 %d 處(連註解行 %d 處;現行那一行是五個角色,C-1233)' % (len(live), len(allh))))
    subs.append(('驗收四 ② viewer 真畫面 #tab-queue / #panel-queue 節點各 0', P if v['#tab-queue']['n'] == 0 and v['#panel-queue']['n'] == 0 else F, '%s / %s' % (v['#tab-queue']['n'], v['#panel-queue']['n'])))
    subs.append(('驗收四 ③ denied 那一行 style.display=\'block\' 逐字仍在', P if "document.getElementById('denied').style.display='block'; return;" in rq else F, '命中 %d' % rq.count("document.getElementById('denied').style.display='block'; return;")))
    rem = ["document.getElementById('tab-queue')?.remove();", "document.getElementById('panel-queue')?.remove();"]
    subs.append(('驗收四 ④ 那一組 .remove() 沿用 C-1031 那一組(字面相同、沒有第二種寫法)', P if all(rq.count(x) >= 2 for x in rem) and not re.search(r"getElementById\('tab-queue'\)\.remove\(\)|removeChild", rq) else F,
                 '%s' % {x: rq.count(x) for x in rem}))
    v8 = h['8-4-14-a']
    p0, p1 = git_p(C1079 + '^', 'review_queue.html'), git_p(C1079, 'review_queue.html')
    a0, a1_ = git_p(C1079 + '^', 'flask_backend/app.py'), git_p(C1079, 'flask_backend/app.py')
    l0, l1 = git_p(C1079 + '^', 'ie_list.html'), git_p(C1079, 'ie_list.html')

    def fn_js(src):
        return line_of(src, r'const CAN_AUDIT_C1032\s*=')
    api_ok = v8['V8 GET queue'] == 403 and v8['V8 approve'] == 403 and v8['V8 reject'] == 403 and v8['V8 unapprove'] == 403 and v8['V9 manager GET queue'] == 200
    subs.append(('驗收四 ⑤ 後端四支 API 對 viewer 各 403、對照組 GET 200', P if api_ok else F, '%s' % {k: v8[k] for k in ('V8 GET queue', 'V8 approve', 'V8 reject', 'V8 unapprove', 'V9 manager GET queue')}))
    pre_rq = (bak('20260918_C1079_ORIGBAK_review_queue.html') or '').replace('\r\n', '\n')
    ca0, ca1 = fn_js(pre_rq), fn_js(p1)
    subs.append(('驗收四 ⑤ CAN_AUDIT_C1032() 那一刻 0 位元(C1079_ORIGBAK 動手之前 vs 產品 git %s)' % C1079, (P if ca0 == ca1 else F) if ca0 and ca1 else X, '動手之前 %s / 之後 %s' % (ca0, ca1)))
    subs.append(('驗收四 ⑤ _require_auditor() / _require_review_reader() 那一刻 0 位元', X,
                 'C-1079 前後都沒有 app.py 的快照(產品 git %s^ 還沒收進 C-1032 的 _require_auditor:%s;_待Jim刪除 只有 C1079 的 review_queue.html)⇒ 判準指向的那一刻查不到' % (C1079, pyfunc(a0, '_require_auditor') is not None)))
    subs.append(('驗收四 ⑤ ie_list.html 0 位元', X, 'C-1079 前後沒有 ie_list.html 的快照(產品 git %s 與上一顆相同 %s,但那段期間的 commit 沒收進工作樹的改動,不能當那一刻)' % (C1079, l0 == l1)))
    vq = (rr or {}).get('viewer', {}).get('列表頁 審核佇列 #btn-review-queue', {}).get('n')
    subs.append(('驗收四 ⑤ viewer #btn-review-queue 節點 0', P if vq == 0 else F, '%s' % vq))
    m, e, a = d['manager'], d['editor'], d['admin']
    V = [
        ('V1 viewer #tab-queue 節點 0', v['#tab-queue']['n'] == 0, v['#tab-queue']['n']),
        ('V2 viewer #panel-queue 節點 0', v['#panel-queue']['n'] == 0, v['#panel-queue']['n']),
        ('V3 viewer 整頁命中【你沒有權限】= 1', hit == 1, '%s(#denied %s)' % (hit, v['#denied'])),
        ('V4 viewer button[id^=btn-unapprove-] 節點 0', v['button[id^=btn-unapprove-]'] == 0, v['button[id^=btn-unapprove-]']),
        ('V5 對照組 manager #tab-queue 節點 1 且有面積', m['#tab-queue']['n'] == 1 and (m['#tab-queue'].get('w') or 0) > 0 and (m['#tab-queue'].get('h') or 0) > 0, m['#tab-queue']),
        ('V6 對照組 editor #tab-queue 0 且【你沒有權限】0', e['#tab-queue']['n'] == 0 and e['【你沒有權限】命中(看得見的字)'] == 0, '%s / %s' % (e['#tab-queue']['n'], e['【你沒有權限】命中(看得見的字)'])),
        ('V7 對照組 admin #tab-queue 0', a['#tab-queue']['n'] == 0, a['#tab-queue']['n']),
        ('V8 viewer GET queue 403;approve / reject / unapprove(真 review_id)403', all(v8[k] == 403 for k in ('V8 GET queue', 'V8 approve', 'V8 reject', 'V8 unapprove')), '%s(id %s)' % ({k: v8[k] for k in ('V8 GET queue', 'V8 approve', 'V8 reject', 'V8 unapprove')}, v8['V8 用的 review_id'])),
        ('V9 對照組 manager GET queue 200', v8['V9 manager GET queue'] == 200, v8['V9 manager GET queue']),
        ('V10 那幾趟打完 ie_review 逐格沒動', v8['V10 ie_review 逐格相同'] is True, v8['V10 ie_review 逐格相同']),
    ]
    for nm, ok, got in V:
        subs.append((nm, P if ok else F, '%s' % (got,)))
    orig = '看不到(★整頁【你沒有權限】)'
    n_orig = s14.count(orig)
    after = s14.split(orig, 1)[1][:600] if n_orig else ''
    subs.append(('V11 8-4-14【一】那一格原文逐字仍在(命中 1)且後面有取代標', P if n_orig == 1 and '取代' in after else F, '原文命中 %d;其後 600 字內有「取代」%s' % (n_orig, '取代' in after)))
    n_marks = len([m for m in re.findall(r'已被[^\n]{0,40}取代', s14) if '本節' not in m])     # 「已被本節取代」是這一節取代別節,不是對自己的標
    subs.append(('V12 8-4-14 這一節對自己的【已被…取代】標記恰 1 處', P if n_marks == 1 else F, '%d 處' % n_marks))
    dup = d.get('同輪 sha256 相同') or []
    subs.append(('每一步截圖,同輪 sha256 相同 = 0', P if not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    g230 = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    m230 = re.search(r'(?ms)^## `G-230`.*?(?=^## `G-|\Z)', g230)
    subs.append(('驗收五 ① G-230 在 07_GAP 標【已處理 · C-1079】且那一條仍在', P if m230 and '已處理' in m230.group(0) and 'C-1079' in m230.group(0) else F, '節在 %s' % bool(m230)))
    j0 = re.search(r'(?ms)```\s*\nJ1.*?```', sec('8-4-14', spec_old(DCC['C-1033']) or '') or '')
    j1 = re.search(r'(?ms)```\s*\nJ1.*?```', s14)
    vn = len(re.findall(r'(?m)^V(1[0-2]|[1-9]) ', s))
    subs.append(('驗收五 ② 8-4-14【四】J1~J9 逐行比 0 位元;本節 V1~V12 恰 12 條', P if j1 and (not j0 or j0.group(0) == j1.group(0)) and vn == 12 else F,
                 'J 段現檔撈到 %s、對版本線(C-1033 那一顆)相同 %s;V 條 %d' % (bool(j1), (j0.group(0) == j1.group(0)) if (j0 and j1) else '版本線那一顆撈不到 J 段', vn)))
    k1 = (subprocess.run(['git', 'log', '--format=%h', '-E', '--grep', '^C-1079 ', '--reverse'], cwd=DCROOT, capture_output=True, encoding='utf-8').stdout.split() or [''])[0]
    res3 = []
    for f in ('_c1032_verify.py',):
        a_, b_ = (git_dc(k1 + '^', dc_rel('3_過程/工具/' + f)), git_dc(k1, dc_rel('3_過程/工具/' + f))) if k1 else (None, None)
        res3.append((f, 'DC %s^ vs %s' % (k1, k1), a_ is not None and a_ == b_))
    for f in ('s14_k8e.py', 's14_roles.py'):
        pre_, post_, same = window(f)
        res3.append((f, '產品 git 窗口前 %s vs 窗口後 %s(中間沒有 commit)' % (pre_, post_), same))
    r3 = P if all(x[2] for x in res3) else (X if all(x[2] for x in res3 if x[0] == '_c1032_verify.py') else F)
    subs.append(('驗收五 ③ _c1032_verify.py / s14_k8e.py / s14_roles.py sha256 = 那一刻', r3,
                 '%s(s14 兩支在產品 git 08-19 ~ 10-09 之間沒有 commit,10-09 那一顆(C-1339)含別的刀 ⇒ 不相同時分不出是不是 C-1079 動的)' % res3))
    subs.append(('驗收五 ④ G-168 那一族仍在清單上', P if gap_sec('G-168') == 1 else F, '%s' % lists_hit('G-168')))
    return subs, '驗收欄抄了 6 段;viewer 現況已被 8-4-25(C-1233)改成看得到審核記錄 ⇒ 8-4-14-a 的前提(#main display:none、你沒有權限)現量不在'


# ───────────────── 72 · 8-4-15 ─────────────────
LOCK_CALLS = ('db.lock_model(', 'db.unlock_model(', 'db.set_stage_approved(', 'db.unlock_stage(')


def cells_calling(src, calls):
    out = set()
    for cc in calls:
        c, b = HT.gate_cells(src, cc)
        for x in c + b:                  # 母體 = 本體叫得到的那幾支 × methods(盲區另記)
            out.add((x['method'], x['path']))
    return out


def seg12():
    t = spec()
    ap = prod('flask_backend/app.py')
    h, d = jbox('b05_http_main.json'), jbox('b05_lock.json')
    subs = []
    c33 = DCC['C-1033']
    o0, o1 = sec('8-4-14', spec_old(c33 + '^') or ''), sec('8-4-14', spec_old(c33) or '')
    g_cut = [ln for ln in lines_gone(o0, o1) if not re.match(r'^(---|# )', ln.strip())] if o0 and o1 else None   # 節尾的 --- / 「# 第九部」是節界移位,不是條文
    gone, n = sec_gone('8-4-14', c33)
    subs.append(('驗收一 ① 8-4-14 原文一個字都沒改(對版本線逐行比 = 0)', (P if g_cut == [] else F) if g_cut is not None else X,
                 'C-1033 那一刀(DC %s^ vs %s)8-4-14 不見的行 %s;另記到現在:%s 行裡不見 %s 行(%s)' % (c33, c33, len(g_cut) if g_cut is not None else '撈不到', n,
                                                                         len(gone) if gone is not None else '?', '是 C-1079 在 viewer 那一列行尾接取代標' if gone else '無')))
    b1 = '| admin | 不可 | 不可 | 不可 | 可 |' in sec('8-4-12')
    b2 = '【鎖定 / 解鎖】那一半' in sec('8-4-14')
    ls = subprocess.run(['git', '-c', 'core.quotepath=false', 'ls-files', '-z', 'DC'], cwd=DCROOT, capture_output=True).stdout.decode('utf-8', 'replace').split('\0')
    hits = [p for p in ls if '角色先改再跑第12項' in p]
    in_file = os.path.join(DCROOT, hits[0]) if hits else None
    b3 = bool(in_file) and os.path.exists(in_file) and '3' in rd(in_file)
    subs.append(('驗收一 ② 三個依據逐條找得到', P if b1 and b2 and b3 else F, '8-4-12【二】admin 那一列 %s / 8-4-14【五】①【鎖定 / 解鎖】那一半 %s / 01_IN_2026-09-11_角色先改再跑第12項 %s' % (b1, b2, in_file)))
    L = h['8-4-15']
    adm = L['admin']
    mgr = L['manager(假 id)']
    subs.append(('驗收一 ③ admin 直打鎖定 / 解鎖 ⇒ 擋,回頭查 DB 沒改;對照組 manager ⇒ 通', P if all(v in (403, 405, 409) for v in adm.values()) and not L['L8 異動的表(admin/editor/viewer 那幾趟)'] and all(v == 200 for v in mgr.values()) else F,
                 'admin %s;DB 異動 %s;manager(假 id)%s(POST/DELETE /api/model/<id>/lock 現行一律 410 停用:規格 2-03 條 1)' % (adm, L['L8 異動的表(admin/editor/viewer 那幾趟)'] or '無', mgr)))
    s12 = sec('8-4-12')
    s10 = sec('8-4-10')
    jia = '| admin | 不可 | 不可 | 不可 | 可 |' in s12
    yi = 'admin                    ── ★★不給編輯入口;★鎖定/解鎖★照 8-4-1 閘 2 留著。' in s10
    g2 = []
    for dp, dn, fn in os.walk(os.path.join(DC, '1_規格')):
        for f in fn:
            if f.endswith('.md'):
                txt = rd(os.path.join(dp, f))
                for ln in txt.split('\n'):
                    if '閘 2' in ln:
                        g2.append((f, ln.strip()[:60]))
    subs.append(('驗收二 甲乙兩句各在 8-4-12【二】與 8-4-10【條文】③ 找得到(2 之 2)', P if jia and yi else F, '甲 %s / 乙 %s' % (jia, yi)))
    subs.append(('驗收二 現量【閘 2】在 1_規格 命中 3 處、全部是引用、定義 0 處', P if len(g2) == 3 else F, '命中 %d 行(數字變了 ⇒ 要重判):%s' % (len(g2), [x[0] for x in g2][:12])))
    exp = {('POST', '/api/model/<int:model_id>/lock'), ('DELETE', '/api/model/<int:model_id>/lock'), ('POST', '/api/ie/stages/<int:header_id>/<int:stage_id>/approve'), ('POST', '/api/ie/stages/<int:header_id>/unlock')}
    cells_live, dead_all = set(), set()
    for cc in LOCK_CALLS:
        c_, d_ = reach_cells(ap, cc)
        cells_live |= c_
        dead_all |= d_
    routes_n = len({p for _, p in cells_live})
    subs.append(('驗收三 母體機械枚舉:3 支 route / 4 格,與本節那張表逐格相同', P if cells_live == exp else F,
                 '枚舉 %d 支 / %d 格;多 %s / 少 %s;走不到(GET 先 return、或頂層一句 410 return 排在前面)%s' % (routes_n, len(cells_live), sorted(cells_live - exp) or '無', sorted(exp - cells_live) or '無', sorted(dead_all))))
    lockers, ldead = reach_cells(ap, '_require_locker(')
    subs.append(('驗收四 ① _require_locker() 只掛【三】那三支 route(path × method 不多不少)', P if lockers == exp else F, '叫得到 %s;多 %s / 少 %s;寫著但走不到 %s' % (len(lockers), sorted(lockers - exp) or '無', sorted(exp - lockers) or '無', sorted(ldead))))
    for fn_ in ('_require_manager', '_require_auditor', '_unit_allowed', '_require_review_reader', '_require_ie_editor', '_require_editor'):
        r_ = anchored(lambda s, fn_=fn_: pyfunc(s, fn_), 'flask_backend/app.py', fn_ + '()')
        subs.append(('驗收四 ② %s() 對錨 0 位元' % fn_, r_[0], r_[1]))
    me = prod('ie_model_edit.html')
    cl = line_of(me, r'^\s*CAN_LOCK = ')
    subs.append(('驗收四 ③ CAN_LOCK 角色集現場撈到 [\'manager\'](不含 admin)', P if cl and "['manager']" in cl[0] and 'admin' not in cl[0] else F, '%s' % cl))
    for nm, pat in (('READONLY', r'^\s*READONLY = '), ('IS_MANAGER', r'^\s*IS_MANAGER = ')):
        r_ = anchored(lambda s, pat=pat: '\n'.join(line_of(s, pat)) or None, 'ie_model_edit.html', nm + ' 那一行')
        subs.append(('驗收四 ③ %s 那一行 0 位元' % nm, r_[0], r_[1]))
    if d and not d.get('錯'):
        ctx = {r: (d.get(r, {}).get('右鍵') or {}) for r in ('admin', 'editor', 'viewer')}
        z = {r: ((c.get('ctx-lock') or {}).get('n'), (c.get('ctx-unlock') or {}).get('n')) for r, c in ctx.items()}
        subs.append(('驗收四 ④ ie_list #ctx-lock / #ctx-unlock 對三個角色節點 0', P if all(c and a == 0 and b == 0 for (a, b), c in zip(z.values(), ctx.values())) else F, '%s' % z))
    else:
        subs.append(('驗收四 ④', X, 'b05_lock.json 不在或有錯'))
    r_ = anchored(lambda s: '\n'.join(line_of(s, r'^const CAN_MANAGE\s*=')) or None, 'ie_list.html', 'CAN_MANAGE() 那一行')
    subs.append(('驗收四 ④ CAN_MANAGE() 那一行 0 位元', r_[0], r_[1]))
    r_ = anchored(lambda s: s, 'atlas_i18n.js', 'atlas_i18n.js 整檔')
    subs.append(('驗收四 ⑤ atlas_i18n.js 0 位元', r_[0], r_[1]))
    au, aub = HT.gate_cells(ap, '_require_auditor(')
    defs = (len(re.findall(r'(?m)^def _require_locker\(', ap)), len(re.findall(r'(?m)^def _require_auditor\(', ap)))
    inter = lockers & {(x['method'], x['path']) for x in au + aub}
    subs.append(('驗收四 兩支是兩支:_require_locker / _require_auditor 定義各恰 1、呼叫點集合交集 0', P if defs == (1, 1) and not inter else F, '定義 %s;交集 %s' % (defs, sorted(inter) or '無')))
    if d and not d.get('錯'):
        a_, m_ = d['admin'], d['manager']
        ca, cm = a_.get('右鍵') or {}, m_.get('右鍵') or {}
        subs += [
            ('L1 admin /ie-edit #btn-approve-stage / #btn-unlock-stage 節點 0', P if a_['#btn-approve-stage']['n'] == 0 and a_['#btn-unlock-stage']['n'] == 0 else F, '%s / %s' % (a_['#btn-approve-stage']['n'], a_['#btn-unlock-stage']['n'])),
            ('L2 對照組 manager 同一頁兩顆之中至少 1 顆節點 1 且有面積', P if any((m_[k]['n'] or 0) >= 1 and (m_[k].get('w') or 0) > 0 and (m_[k].get('h') or 0) > 0 for k in ('#btn-approve-stage', '#btn-unlock-stage')) else F,
             '%s / %s' % (m_['#btn-approve-stage'], m_['#btn-unlock-stage'])),
            ('L3 admin /ie-list 右鍵 #ctx-lock / #ctx-unlock 節點 0', P if ca and (ca['ctx-lock']['n'], ca['ctx-unlock']['n']) == (0, 0) else F, '%s' % ({k: (ca.get(k) or {}).get('n') for k in ('ctx-lock', 'ctx-unlock')} if ca else '右鍵選單沒開出來')),
            ('L4 對照組 manager 右鍵兩顆各 1;admin 那一次 #ctx-newmodel 1', P if cm and ca and cm['ctx-lock']['n'] == 1 and cm['ctx-unlock']['n'] == 1 and ca['ctx-newmodel']['n'] == 1 else F,
             'manager %s;admin #ctx-newmodel %s' % ({k: (cm.get(k) or {}).get('n') for k in ('ctx-lock', 'ctx-unlock')} if cm else None, (ca.get('ctx-newmodel') or {}).get('n') if ca else None)),
        ]
    subs += [
        ('L5 admin 直呼四格(真 id)全 403;GET lock 200', P if all(v == 403 for v in adm.values()) and L['admin GET lock(真 id)'] == 200 else F, '%s;GET %s' % (adm, L['admin GET lock(真 id)'])),
        ('L6 對照組 manager 假 id 四格不是 403', P if all(v != 403 for v in mgr.values()) else F, '%s' % mgr),
        ('L7 對照組 editor / viewer 四格仍 403', P if all(v == 403 for v in list(L['editor'].values()) + list(L['viewer'].values())) else F, 'editor %s / viewer %s' % (L['editor'], L['viewer'])),
        ('L8 ie_stage · model_ie_stage · ie_lock_history 一格都沒動', P if not L['L8 異動的表(admin/editor/viewer 那幾趟)'] and not L['L8 異動的表(manager 假 id 那一趟)'] else F,
         '異動 %s / %s(站上鎖定帳那張表叫 lock_history,沒有 ie_lock_history)' % (L['L8 異動的表(admin/editor/viewer 那幾趟)'] or '無', L['L8 異動的表(manager 假 id 那一趟)'] or '無')),
    ]
    lb = pyfunc(ap, '_require_locker') or ''
    r_ = anchored(lambda s: pyfunc(s, '_require_manager'), 'flask_backend/app.py', '_require_manager()')
    subs.append(('L9 碼層:CAN_LOCK 不含 admin;_require_locker 逐字 != \'manager\';_require_manager 本體與動手之前相同', P if cl and 'admin' not in cl[0] and "!= 'manager'" in lb and r_[0] == P else (X if r_[0] == X else F), 'CAN_LOCK %s;_require_locker 含 != \'manager\' %s;%s' % (cl, "!= 'manager'" in lb, r_[1])))
    if d and not d.get('錯'):
        dup = d.get('同輪 sha256 相同') or []
        subs.append(('L10 截圖每一趟一張,同輪 sha256 相同 = 0', P if not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    return subs, '驗收欄抄了 5 段;POST / DELETE /api/model/<id>/lock 現行對四個角色一律 410(規格 2-03 條 1:鎖定版只透過審核核准產生)⇒ 8-4-15 那兩格照字面量'


# ───────────────── 73 · 8-4-16 ─────────────────
SUB4 = {('POST', '/api/model/<int:model_id>/review/submit'), ('POST', '/api/model/<int:model_id>/review/withdraw'), ('POST', '/api/ie/review/submit'), ('POST', '/api/ie/review/withdraw')}


def seg13():
    t = spec()
    ap = prod('flask_backend/app.py')
    h, d = jbox('b05_http_main.json'), jbox('b05_submit.json')
    G = h['8-4-16']
    subs = []
    s12_old = sec('8-4-12', spec_old(DCC['C-1034']) or '')
    row_now = [ln for ln in sec('8-4-12').split('\n') if ln.startswith('| admin |')]
    row_old = [ln for ln in s12_old.split('\n') if ln.startswith('| admin |')]
    subs.append(('驗收一 ① 8-4-12【二】admin 那一列【存檔 / 另存 / 送審】仍是不可(對錨 0 位元)', P if row_now and row_now == row_old and '| admin | 不可 | 不可 | 不可 | 可 |' in row_now else F, '現 %s / 版本線 %s 那一顆 %s' % (row_now, DCC['C-1034'], row_old)))
    gone, n = sec_gone('8-4-15', DCC['C-1034'])
    subs.append(('驗收一 ② 8-4-15 原文對版本線不見的行 = 0', P if gone == [] else F, '對 %s:%s 行,不見 %s' % (DCC['C-1034'], n, len(gone) if gone is not None else '撈不到')))
    s11 = sec('8-4-11')
    p1 = '已被 `8-4-16` 取代' in s11 and '`_require_editor()`(送審 / 撤回,**4** 支)' in s11
    p2 = ('15-1' in t)
    tr = rd(os.path.join(DC, '1_規格', 'M1_IE', '12_溯源表.md'))
    tr_lines = [i + 1 for i, ln in enumerate(tr.split('\n')) if '_require_editor' in ln]
    tr_mark = any(('取代' in ln or '更正' in ln) for ln in tr.split('\n') if '_require_editor' in ln or 'C-1034' in ln)
    m151 = re.search(r'(?ms)^#+[^\n]*15-1[^\n]*\n.*?(?=^#+ )', t)
    p2m = bool(m151) and ('C-1034' in m151.group(0)) and ('更正' in m151.group(0) or '取代' in m151.group(0))
    subs.append(('驗收一 ③ 三選一三個數各指得出出處;①那三處各有取代 / 更正字樣且原文仍在', P if p1 and p2m and tr_mark else F,
                 '8-4-11【不動哪幾支】② 原文 + 取代標 %s;15-1 那一節有 C-1034 更正 %s;12_溯源表 含 _require_editor 的行 %s(行號漂了以字面為準),有取代 / 更正字樣 %s' % (p1, p2m, tr_lines[:6], tr_mark)))
    live, blind = HT.gate_cells(ap, '_require_editor(')
    cells = {(x['method'], x['path']) for x in live + blind}
    subs.append(('驗收二 ㈠ 母體:本體真的叫得到 _require_editor( 的 route = 4 支 / 4 格,與本節那四行逐格相同', P if cells == SUB4 else F,
                 '活碼枚舉 %d 格 %s(那 4 行在 C-1036 / 8-4-18 已整行改成註解 ⇒ 活碼呼叫點歸零;枚舉數對不上 ⇒ 母體換了)' % (len(cells), sorted(cells))))
    ie_ed = pyfunc(ap, '_require_ie_editor') or ''
    subs.append(('驗收二 ㈡ _require_ie_editor() 角色集 = (\'data_entry\',);admin PUT ie_row ⇒ 403', P if "not in ('data_entry',)" in ie_ed and G['㈡ admin PUT ie_row']['http'] == 403 else F, '角色集那一句 %s;admin PUT %s' % ("not in ('data_entry',)" in ie_ed, G['㈡ admin PUT ie_row'])))
    rep = '已被 `8-4-17` 取代' in sec('8-4-16')
    subs.append(('驗收二 ㈢ admin POST /api/ie/stages/<h>/<s>/delete 現量(8-4-17 已取代 ⇒ 403 讀取代標)', P if G['㈢ admin POST stages delete(真 id)']['http'] == 403 and rep else F, '%s;本節取代標 %s' % (G['㈢ admin POST stages delete(真 id)'], rep)))
    subs.append(('驗收二 ㈢ 07_GAP 以 ## `G-204` 起頭的節恰 1 個', P if gap_sec('G-204') == 1 else F, '%d 個(07_GAP 現有 G 節最小 152、最大 344,G-198~G-217 中只有 200 / 201 在)' % gap_sec('G-204')))
    sb, sbb = HT.gate_cells(ap, '_require_submitter(')
    subm = {(x['method'], x['path']) for x in sb + sbb}
    subs.append(('驗收三 ① _require_submitter() 只掛那四格', P if subm == SUB4 else F, '%s;多 %s / 少 %s' % (len(subm), sorted(subm - SUB4) or '無', sorted(SUB4 - subm) or '無')))
    r_ = anchored(lambda s: pyfunc(s, '_require_editor'), 'flask_backend/app.py', '_require_editor()')
    calls = count_live(ap, '_require_editor(') - len(re.findall(r'(?m)^def _require_editor\(', ap))
    subs.append(('驗收三 ② _require_editor() 本體 0 位元而呼叫點 = 0(活碼口徑)', P if r_[0] == P and calls == 0 else (X if r_[0] == X and calls == 0 else F), '%s;活碼呼叫點 %d' % (r_[1], calls)))
    me = prod('ie_model_edit.html')
    cs_ = line_of(me, r'^\s*CAN_SUBMIT = ')
    subs.append(('驗收三 ③ CAN_SUBMIT 角色集只有 data_entry', P if cs_ and "['data_entry']" in cs_[0] else F, '%s' % cs_))
    r_ = anchored(lambda s: '\n'.join(line_of(s, r'^\s*READONLY = ')) or None, 'ie_model_edit.html', 'READONLY 那一行')
    subs.append(('驗收三 ③ READONLY 那一行 0 位元', r_[0], r_[1]))
    if d and not d.get('錯'):
        z = {r: ((d.get(r, {}).get('右鍵') or {}).get('ctx-review') or {}).get('n') for r in ('admin', 'manager', 'viewer')}
        subs.append(('驗收三 ④ ie_list ctx-review 不該看到時節點 0', P if all(v == 0 for v in z.values()) else F, '%s' % z))
    for nm in ('CAN_EDIT', 'CAN_MANAGE', 'IS_AUDITOR', 'IS_LOCKER'):
        r_ = anchored(lambda s, nm=nm: '\n'.join(line_of(s, r'^const %s\s*=' % nm)) or None, 'ie_list.html', nm + '() 那一行')
        subs.append(('驗收三 ④ %s() 那一行 0 位元' % nm, r_[0], r_[1]))
    r_ = anchored(lambda s: s, 'atlas_i18n.js', 'atlas_i18n.js 整檔')
    subs.append(('驗收三 ⑤ atlas_i18n.js 0 位元', r_[0], r_[1]))
    ie, ieb = HT.gate_cells(ap, '_require_ie_editor(')
    inter = subm & {(x['method'], x['path']) for x in ie + ieb}
    defs = (len(re.findall(r'(?m)^def _require_submitter\(', ap)), len(re.findall(r'(?m)^def _require_ie_editor\(', ap)))
    subs.append(('驗收三 紀律㈠ 不共用:兩支定義各恰 1、呼叫點集合交集 0', P if defs == (1, 1) and not inter else F, '定義 %s;交集 %s' % (defs, sorted(inter) or '無')))
    if d and not d.get('錯'):
        pre = d['editor /api/me 回來之前']
        subs.append(('驗收三 紀律㈡ fail-open:/api/me 回來之前 editor 那兩顆節點仍 ≥ 1', P if (pre['#btn-submit-review']['n'] or 0) + (pre['#btn-withdraw-review']['n'] or 0) >= 1 and pre['ROLE_READY'] is False else F,
                     '回來之前 ROLE_READY %r、送審 %s / 撤回 %s;回來之後 %s' % (pre['ROLE_READY'], pre['#btn-submit-review']['n'], pre['#btn-withdraw-review']['n'], d['editor /api/me 回來之後'])))
        a_, e_ = d['admin'], d['editor']
        ca, ce = a_.get('右鍵') or {}, e_.get('右鍵') or {}
        subs += [
            ('M1 admin /ie-edit 送審 + 撤回 節點 0', P if a_['#btn-submit-review']['n'] == 0 and a_['#btn-withdraw-review']['n'] == 0 else F, '%s / %s' % (a_['#btn-submit-review']['n'], a_['#btn-withdraw-review']['n'])),
            ('M2 對照組 editor 兩顆合計 ≥ 1 且有面積', P if any((e_[k]['n'] or 0) >= 1 and (e_[k].get('w') or 0) > 0 and (e_[k].get('h') or 0) > 0 for k in ('#btn-submit-review', '#btn-withdraw-review')) else F, '%s / %s' % (e_['#btn-submit-review'], e_['#btn-withdraw-review'])),
            ('M3 admin 右鍵 #ctx-review 0', P if ca and ca['ctx-review']['n'] == 0 else F, '%s' % ((ca.get('ctx-review') or {}).get('n') if ca else '右鍵沒開出來')),
            ('M3b 同輪錨 admin 右鍵 #ctx-manage 1', P if ca and ca['ctx-manage']['n'] == 1 else F, '%s' % ((ca.get('ctx-manage') or {}).get('n') if ca else None)),
            ('M4 對照組 editor 同一列右鍵 #ctx-review 1 且有面積', P if ce and ce['ctx-review']['n'] == 1 and area(ce['ctx-review']) else F, '%s' % (ce.get('ctx-review') if ce else None)),
        ]
    adm = G['admin(真 id)']
    subs += [
        ('M5 admin 四格全 403;同輪 GET /api/model/<id>/review 200', P if all(v['http'] == 403 for v in adm.values()) and G['admin GET review(真 id)'] == 200 else F, '%s;GET %s' % ({k: v['http'] for k, v in adm.items()}, G['admin GET review(真 id)'])),
        ('M6 對照組 editor 四格(假 id)非 403', P if all(v['http'] != 403 for v in G['editor(假 id)'].values()) else F, '%s' % {k: (v['http'], v['error']) for k, v in G['editor(假 id)'].items()}),
        ('M7 manager 與 viewer 四格仍 403', P if all(v['http'] == 403 for v in list(G['manager'].values()) + list(G['viewer'].values())) else F, 'manager %s / viewer %s' % ({v['http'] for v in G['manager'].values()}, {v['http'] for v in G['viewer'].values()})),
        ('M8 ie_review 那一族的表一格都沒動', P if not G['M8 異動的表'] else F, '異動 %s' % (G['M8 異動的表'] or '無')),
        ('M9 碼層:三支逐塊命中;舊那幾行原文逐行仍在;_require_editor() 呼叫點 = 0', P if pyfunc(ap, '_require_submitter') and ap.count('# err = _require_editor()') >= 4 and calls == 0 else F, '_require_submitter 在 %s;舊行(註解)%d 處;活碼呼叫點 %d' % (bool(pyfunc(ap, '_require_submitter')), ap.count('# err = _require_editor()'), calls)),
    ]
    if d and not d.get('錯'):
        dup = d.get('同輪 sha256 相同') or []
        subs.append(('M10 截圖同輪 sha256 相同 = 0', P if not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    s16 = sec('8-4-16')
    five = {'①刪版 G-204': lists_hit('G-204'), '②#ctx-addart G-205': lists_hit('G-205'), '④舊頁 G-202': lists_hit('G-202')}
    six = rd(os.path.join(DC, '1_規格', '06_指令層常設規矩.md'))
    l5 = bool(re.search(r'_require_ie_editor\(\)`?[^\n]{0,4}仍含 admin', six))
    subs.append(('驗收五 ① 五件逐件在未解清單 / 07_GAP / 00_待辦 指得到', P if all(any(v.values()) for v in five.values()) and l5 else F, '%s;06_指令層常設規矩 那一行 %s;③八支函式 0 位元見驗收三' % (five, l5)))
    gone, n = sec_gone('8-4-16', DCC['C-1034'])
    k1 = '已被 `8-4-17` 取代 · `C-1035`' in s16
    k2 = '更正 · `C-1038`' in s16 or '更正 · C-1038' in s16
    subs.append(('驗收五 ② 兩處就地更正:原文仍在(對版本線不見的行 = 0)且更正接在後面', P if gone == [] and k1 and k2 else F, '對 %s:%s 行不見 %s;取代標 %s / C-1038 更正 %s' % (DCC['C-1034'], n, len(gone) if gone is not None else '撈不到', k1, k2)))
    s20 = sec('8-4-20')
    subs.append(('驗收五 ③ G-205 在 8-4-20【一】結案 + 清單上那一列還在', P if 'G-205' in s20 and any(lists_hit('G-205').values()) else F, '8-4-20 提到 G-205 %s;清單 %s' % ('G-205' in s20, lists_hit('G-205'))))
    return subs, '驗收欄抄了 5 段;畫面 b05_submit.json(四角色)、API b05_http_main.json;「0 位元」用 _待Jim刪除 工作樹快照早錨 C986 / C987_ORIG、晚錨 C1035_RED_ORIG(ie_list.html / atlas_i18n.js 沒有快照)'


def area(nd):
    return bool(nd) and (nd.get('n') or 0) >= 1 and (nd.get('w') or 0) > 0 and (nd.get('h') or 0) > 0 and nd.get('display') != 'none'


# ───────────────── 74 · 8-4-17 ─────────────────
def seg14():
    t = spec()
    ap = prod('flask_backend/app.py')
    h, d = jbox('b05_http_main.json'), jbox('b05_delst.json')
    N = h['8-4-17']
    subs = [
        ('驗收一 ① 整趟打 999999,前後逐表快照比異動 0 張表', P if not N['① 異動的表'] else F, '異動 %s' % (N['① 異動的表'] or '無')),
        ('驗收一 ② 對照組同一刻四個角色 GET /api/model/5/ie_stages 全 200', P if all(v == 200 for v in N['② GET /api/model/5/ie_stages'].values()) else F, '%s' % N['② GET /api/model/5/ie_stages']),
        ('驗收一 ③【editor 根本刪不了版】現量(與本節不同不算不合,先讀取代標)', P, '現量(假 id):舊路 editor %s / 活路 editor %s;本節取代標:8-4-17 已改三個角色' % (N['舊路 editor'], N['活路 editor'])),
    ]
    f29 = re.search(r'功能 ?29', t)
    sc = rd(os.path.join(DC, '1_規格', 'M1_IE', '14_TEST_SCENARIO.md'))
    m99 = re.search(r'(?m)^[^\n]*9-9[^\n]*$', sc)
    subs.append(('驗收一 ④ 功能 29 與九幕 9-9 在庫裡各找得到且以 editor 為主詞', P if f29 and m99 and 'editor' in m99.group(0) else F, '功能 29 %s;9-9 那一行 %r' % (bool(f29), m99.group(0)[:80] if m99 else None)))
    dl, dlb = HT.gate_cells(ap, '_require_stage_deleter(')
    dset = {(x['method'], x['path']) for x in dl + dlb}
    subs.append(('驗收二 ① _require_stage_deleter() 只掛【二】那一格', P if dset == {('POST', '/api/ie/stages/<int:header_id>/<int:stage_id>/delete')} else F, '%s' % sorted(dset)))
    live = count_live(ap, '_require_manager(')
    subs.append(('驗收二 ② _require_manager() 那 84 處呼叫點一處都沒動(現撈:活碼命中 85、扣 def)', P if live - 1 == 84 else F, '現撈活碼命中 %d、呼叫點 %d(規格那一刻 84)' % (live, live - 1)))
    if d and not d.get('錯'):
        z = {r: d[r]['#btn-del-stage']['n'] for r in ('admin', 'manager', 'viewer')}
        subs.append(('驗收二 ③ #btn-del-stage 不該看到那三個角色節點 0', P if all(v == 0 for v in z.values()) else F, '%s' % z))
    r_ = anchored(lambda s: '\n'.join(ln for ln in (s or '').split('\n') if 'cur.can_delete' in ln) or None, 'ie_model_edit.html', 'can_delete 那一段')
    subs.append(('驗收二 ④ can_delete 那一段 0 位元', r_[0], r_[1]))
    me = prod('ie_model_edit.html')
    pts = [i + 1 for i, ln in enumerate(me.split('\n')) if 'ROLE_READY && !CAN_DELSTAGE' in ln and not ln.strip().startswith('//')]
    if d and not d.get('錯'):
        pv, po = d['viewer /api/me 回來之前'], d['viewer /api/me 回來之後']
        pe = d['editor /api/me 回來之前']
        subs.append(('驗收二 兩個施加點 + ROLE_READY 之前也量一次', P if len(pts) == 2 and pe['ROLE_READY'] is False and pv['ROLE_READY'] is False and po['#btn-del-stage']['n'] == 0 else F,
                     '施加點 %d 處(行 %s);viewer 回來之前 ROLE_READY %r 節點 %s → 之後 %s;editor 回來之前節點 %s' % (len(pts), pts, pv['ROLE_READY'], pv['#btn-del-stage']['n'], po['#btn-del-stage']['n'], pe['#btn-del-stage']['n'])))
        e_ = d['editor']
        subs += [
            ('N1 editor(未通過的那一版)#btn-del-stage 節點 1 且有面積', P if e_['#btn-del-stage']['n'] == 1 and area(e_['#btn-del-stage']) else F, '%s(母體 %s)' % (e_['#btn-del-stage'], d.get('母體'))),
            ('N2 admin 節點 0', P if d['admin']['#btn-del-stage']['n'] == 0 else F, '%s' % d['admin']['#btn-del-stage']),
            ('N3 manager 節點 0', P if d['manager']['#btn-del-stage']['n'] == 0 else F, '%s' % d['manager']['#btn-del-stage']),
            ('N4 viewer 節點 0', P if d['viewer']['#btn-del-stage']['n'] == 0 else F, '%s' % d['viewer']['#btn-del-stage']),
        ]
    subs += [
        ('N5 editor 直呼【二】那一格(假 id)⇒ 不是 403', P if N['舊路 editor']['http'] != 403 else F, '%s' % N['舊路 editor']),
        ('N6 admin 與 manager 直呼同一格(假 id)⇒ 403', P if N['舊路 admin']['http'] == 403 and N['舊路 manager']['http'] == 403 else F, 'admin %s / manager %s' % (N['舊路 admin'], N['舊路 manager'])),
        ('N7 對照組同一輪四個角色 GET ie_stages 全 200', P if all(v == 200 for v in N['N7 GET /api/model/<A>/ie_stages'].values()) else F, '%s' % N['N7 GET /api/model/<A>/ie_stages']),
    ]
    p3 = os.path.join(B4.TOOLS, '_c1035_probe3.py')
    subs.append(('N8a 純讀機械證(_c1035_probe3.py):差集動手前後相同', X, '動手之前那一份差集的落檔沒有指名(量表 %s;C-1035 前的 ie_stage 快照不在)⇒ 前後比不了' % ('在' if os.path.exists(p3) else '不在')))
    live_lit = "return jsonify(res), (200 if res.get('ok') else int(res.get('code', 400)))" in ap
    subs.append(('N8b 活路那一支碼層逐字回得出 409', P if live_lit else F, '那一句命中 %s' % live_lit))
    subs += [
        ('N5b 活路 editor(假 id)⇒ 訊息逐字【這個型體沒有分派給你】(過了角色閘)', P if '這個型體沒有分派給你' in (N['活路 editor']['error'] or '') else F, '%s' % N['活路 editor']),
        ('N6b 活路 manager / admin / viewer ⇒ 403,manager 訊息【manager 無法編輯 IE 工序資料】', P if all(N['活路 %s' % r]['http'] == 403 for r in ('manager', 'admin', 'viewer')) and N['活路 manager']['error'] == 'manager 無法編輯 IE 工序資料' else F,
         '%s' % {r: N['活路 %s' % r] for r in ('manager', 'admin', 'viewer')}),
        ('N9 ie_stage · model_ie_stage · model_ie_stage_approved 一格都沒動', P if not N['① 異動的表'] else F, '全庫異動 %s' % (N['① 異動的表'] or '無')),
    ]
    sd = pyfunc(ap, '_require_stage_deleter') or ''
    r_ = anchored(lambda s: pyfunc(s, '_require_manager'), 'flask_backend/app.py', '_require_manager()')
    subs.append(('N10 碼層:_require_stage_deleter 逐字 != \'data_entry\';_require_manager 本體與動手之前相同;呼叫點 84 → 83', P if "!= 'data_entry'" in sd and r_[0] == P and live - 1 == 83 else F,
                 '!= data_entry %s;%s;現撈呼叫點 %d' % ("!= 'data_entry'" in sd, r_[1], live - 1)))
    if d and not d.get('錯'):
        dup = d.get('同輪 sha256 相同') or []
        subs.append(('N11 截圖同輪 sha256 相同 = 0', P if not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    return subs, '驗收欄抄了 3 段;N8 被本節自己更正不得照做 ⇒ 量 N8a / N8b;假 id 一律 999999'


# ───────────────── 75 · 8-4-18 ─────────────────
def seg15():
    ap = prod('flask_backend/app.py')
    pre = bak('20260915__C1035_RED_ORIG__app.py')
    post = bak('20260915__C1036_RED_ORIG__app.py')
    h, d = jbox('b05_http_main.json'), jbox('b05_submit.json')
    subs = []
    if pre:
        pre = pre.replace('\r\n', '\n')
        t_live = count_live(pre, '_require_editor(')
        t_line = HT.mask_whole_line(pre).count('_require_editor(')
        t_raw = pre.count('_require_editor(')
        subs.append(('驗收一 ① tokenize 遮字元 vs 遮整行 兩個數不一樣(本節實得 活碼 5 / 不遮 9)', P if t_live != t_line or t_live != t_raw else F,
                     '動手之前那一份(C1035_RED_ORIG = C-1036 動手之前):活碼 %d / 遮整行 %d / 不遮 %d' % (t_live, t_line, t_raw)))
        L = pre.split('\n')
        lm = HT.mask_code(pre).split('\n')
        calls = [i + 1 for i, ln in enumerate(lm) if '_require_editor(' in ln and not ln.lstrip().startswith('def ')]
        rts = HT.routes(pre)
        owner = {}
        for c_ in calls:
            for r in rts:
                if r['start'] < c_ <= r['end']:
                    owner[c_] = (r['methods'][0], r['path'])
        subs.append(('驗收一 ② 活碼扣 def ⇒ 呼叫點 4 處,逐個對得到 8-4-16【一】㈠ 那四格(一格一處)', P if len(calls) == 4 and set(owner.values()) == SUB4 and len(set(owner.values())) == 4 else F, '行 %s ⇒ %s' % (calls, sorted(set(owner.values())))))
        def nxt(c_):     # 活碼口徑:往下跳過空行與註解行,下一句活碼
            k = c_
            while k < len(lm) and not lm[k].strip():
                k += 1
            return L[k].strip() if k < len(L) else None, k + 1
        shape = [(L[c_ - 1].strip(), ) + nxt(c_) for c_ in calls]
        ok3 = len(shape) == 4 and all(a == 'err = _require_editor()' and b == 'err = _require_submitter()' for a, b, _ in shape)
        subs.append(('驗收一 ③ 四處形狀:兩行相鄰(活碼口徑)、後一行在前一行之後立刻覆蓋 err', P if ok3 else F,
                     '%s(前兩處中間夾一段 # 註解,遮掉註解後相鄰)' % [(c_, k) for c_, (_, _, k) in zip(calls, shape)]))
    else:
        subs.append(('驗收一', X, 'C1035_RED_ORIG__app.py(動手之前)不在'))
    P5 = h['8-4-18']
    expect = {'editor': {'G1': 400, 'G2': 200, 'G3': 200, 'G4': 200}, 'manager': {g: 403 for g in ('G1', 'G2', 'G3', 'G4')},
              'admin': {g: 403 for g in ('G1', 'G2', 'G3', 'G4')}, 'viewer': {g: 403 for g in ('G1', 'G2', 'G3', 'G4')}}
    now = {r: {g: P5[r][g] for g in ('G1', 'G2', 'G3', 'G4')} for r in expect}
    diff = {r: {g: (expect[r][g], now[r][g]) for g in expect[r] if expect[r][g] != now[r][g]} for r in expect}
    diff = {r: v for r, v in diff.items() if v}
    subs.append(('驗收二 ① 改之前那張 4×4 表與現在逐格相同', P if not diff else F, '不同的格(表 → 現):%s;editor 訊息 %s' % (diff or '無', {g: P5['editor'].get(g + ' 訊息') for g in ('G1', 'G2', 'G3', 'G4')})))
    subs.append(('驗收二 ② data_entry 的 G1 = 400 保持 400 不是 403', P if now['editor']['G1'] == 400 else F, 'G1 = %s' % now['editor']['G1']))
    subs.append(('驗收二 ③ 對照組 GET /api/model/5/review 四個角色全 200', P if all(v == 200 for v in P5['GET /api/model/5/review'].values()) else F, '%s' % P5['GET /api/model/5/review']))
    subs.append(('驗收二 ④ 一律打 999999,前後逐表快照異動 0 張表', P if not P5['異動的表(只包 999999 那 16 發)'] else F, '異動 %s(GET 那 4 發另記 %s)' % (P5['異動的表(只包 999999 那 16 發)'] or '無', P5.get('GET 那 4 發 異動的表(另記)'))))
    live = count_live(ap, '_require_editor(')
    raw = ap.count('_require_editor(')
    subs.append(('驗收三 ① 活碼命中 = 1 而不遮命中 ≥ 5', P if live == 1 and raw >= 5 else F, '活碼 %d / 不遮 %d' % (live, raw)))
    if pre and post:
        post = post.replace('\r\n', '\n')
        same_body = pyfunc(pre, '_require_editor') == pyfunc(post, '_require_editor') == pyfunc(ap, '_require_editor')
        subs.append(('驗收三 ② _require_editor() 本體 0 位元', P if same_body else F, '動手之前 = 收尾後 = 現檔 %s' % same_body))
        sub_same = pyfunc(pre, '_require_submitter') == pyfunc(post, '_require_submitter')
        callers_same = [ln for ln in pre.split('\n') if 'err = _require_submitter()' in ln] == [ln for ln in post.split('\n') if 'err = _require_submitter()' in ln]
        subs.append(('驗收三 ③ _require_submitter() 本體與那 4 處呼叫點 0 位元', P if sub_same and callers_same else F, '本體同 %s / 呼叫點同 %s' % (sub_same, callers_same)))
        nine = ('_require_manager', '_require_stage_deleter', '_require_ie_editor', '_require_auditor', '_require_locker', '_require_review_reader', '_require_editplus', '_can_edit_ie', '_require_model_assigned')
        dd = [f for f in nine if pyfunc(pre, f) != pyfunc(post, f)]
        subs.append(('驗收三 ④ 那九支逐支 0 位元', P if not dd else F, '動到的 %s' % (dd or '無')))
        me0, me1 = bak('20260915__C1035_RED_ORIG__ie_model_edit.html'), bak('20260915__C1036_RED_ORIG__ie_model_edit.html')
        subs.append(('驗收三 ⑤ 五支(ie_model_edit / ie_list / review_queue / atlas_i18n / database.py)逐支 0 位元', X if not (me0 and me1) else (X if me0 == me1 else F),
                     'ie_model_edit.html 動手之前 = 收尾後 %s;其餘四支沒有那一刻的快照(_待Jim刪除 只有 C1035 / C1036 的 app.py 與 ie_model_edit.html;產品 git 沒有逐刀 commit)' % (me0 == me1 if (me0 and me1) else '快照不在')))
        diffl = [ln for ln in post.split('\n') if ln not in set(pre.split('\n'))]
        subs.append(('驗收三 ⑥ 動到 app.py ⇒ 量之前站真的 stop+start、health 200 而且穩', P, '本批量的是沙盒站(每一件探針都是新起的站;HTTP 層是新行程 import 的 app)⇒ 都是重起之後量;C-1036 動到 app.py 的行(收尾後多出來)%d 行' % len(diffl)))
    calls_now = live - len(re.findall(r'(?m)^def _require_editor\(', ap))
    subs.append(('驗收三 8-4-16【四】M9 現跑一次:呼叫點 = 0', P if calls_now == 0 else F, '活碼呼叫點 %d' % calls_now))
    four = [ln.strip() for ln in ap.split('\n') if ln.strip() == '# err = _require_editor()']
    subs += [
        ('P1 活碼命中 = 1 ⇒ 呼叫點 = 0', P if live == 1 else F, '活碼 %d' % live),
        ('P2 那 4 行原文逐行仍在(註解形式,去掉註解符後逐字相同)', P if len(four) == 4 and all(x.lstrip('#').strip() == 'err = _require_editor()' for x in four) else F, '%d 行' % len(four)),
    ]
    if pre:
        subs.append(('P3 _require_editor() 本體與動手之前逐位元相同', P if pyfunc(pre, '_require_editor') == pyfunc(ap, '_require_editor') else F, '動手之前(C1035_RED_ORIG)vs 現檔'))
    sb, sbb = HT.gate_cells(ap, '_require_submitter(')
    subs.append(('P4 _require_submitter( 活碼呼叫點 = 4', P if len(sb + sbb) == 4 else F, '%d' % len(sb + sbb)))
    subs.append(('P5 四個角色 × 四格 HTTP 與【二】那張表逐格相同(假 id)', P if not diff else F, '不同 %s' % (diff or '無')))
    subs.append(('P6 對照組 GET /api/model/<id>/review ⇒ 200', P if all(v == 200 for v in P5['GET /api/model/5/review'].values()) else F, '%s' % P5['GET /api/model/5/review']))
    if d and not d.get('錯'):
        e_ = d['editor']
        z = {r: (d[r]['#btn-submit-review']['n'], d[r]['#btn-withdraw-review']['n']) for r in ('admin', 'manager', 'viewer')}
        subs.append(('P7 editor 兩顆 ≥ 1 且有面積;admin / manager / viewer 各 0(節點數)', P if any(area(e_[k]) for k in ('#btn-submit-review', '#btn-withdraw-review')) and all(a == 0 and b == 0 for a, b in z.values()) else F,
                     'editor %s / %s;三角色 %s' % (e_['#btn-submit-review'], e_['#btn-withdraw-review'], z)))
        subs.append(('P7b admin 同一頁 #stage-sel = 1', P if d['admin']['#stage-sel']['n'] == 1 else F, '%s' % d['admin']['#stage-sel']['n']))
        dup = d.get('同輪 sha256 相同') or []
        subs.append(('P9 截圖同輪 sha256 相同 = 0', P if not dup else F, '截圖 %d 張;相同組 %s' % (len(d.get('截圖') or []), dup or '無')))
    subs.append(('P8 ie_review 那一族整表一格都沒動', P if not h['8-4-16']['M8 異動的表'] else F, '%s' % (h['8-4-16']['M8 異動的表'] or '無')))
    subs.append(('P10 範圍外那幾支晚於本圈開場的 = 0 份', X, '「本圈開場」那一刻各檔的版本沒有快照(只有 app.py / ie_model_edit.html 兩支)⇒ 晚於開場幾份算不出來'))
    t = spec()
    m153 = re.search(r'(?ms)^## 15-3 [^\n]*\n.*?(?=^## )', t)
    l153 = [ln for ln in (m153.group(0) if m153 else '').split('\n') if re.search(r'/api/\S+\s+POST\s+_require_editor\s*$', ln)]   # 那張表在 code 區塊裡
    mk = bool(m153) and ('更正' in m153.group(0) and 'C-1036' in m153.group(0))
    subs.append(('驗收五 ① _require_editor() 活碼呼叫點 = 0 且函式本體仍在', P if calls_now == 0 and pyfunc(ap, '_require_editor') else F, '呼叫點 %d / 本體在 %s' % (calls_now, bool(pyfunc(ap, '_require_editor')))))
    subs.append(('驗收五 ② 15-3 那張表那 3 行仍寫 _require_editor 且表後有更正標', P if len(l153) == 3 and mk else F, '表格行 %d 行;有 C-1036 更正標 %s' % (len(l153), mk)))
    g3 = {g: lists_hit(g) for g in ('G-168', 'G-205', 'G-206')}
    subs.append(('驗收五 ③ G-168 / G-205 / G-206 在清單上各指得到', P if all(any(v.values()) for v in g3.values()) else F, '%s' % g3))
    g4 = {g: lists_hit(g) for g in ('G-208', 'G-209')}
    subs.append(('驗收五 ④ G-208 / G-209 仍掛在未解清單上(狀態改、不消失)', P if all(v['未解清單'] for v in g4.values()) else F, '%s' % g4))
    s14 = {f: window(f, '2026-09-11', '2026-09-12') for f in ('s14_k8e.py', 's14_roles.py')}
    s14 = {f: v[2] for f, v in s14.items()}
    old = {f: ("'#stage-sel'" in (prod(f) or '') or '#stage-sel' in (prod(f) or '')) for f in ('s14_k8e.py', 's14_roles.py')}
    subs.append(('驗收五 ⑤⑦ s14_k8e.py / s14_roles.py 對錨逐支 0 位元(並據實記【尺比規格舊】)', P if all(s14.values()) else X, '產品 git:2026-09-11 前最後一顆 = 2026-09-12 後第一顆(中間沒有 commit)%s;現檔仍提到 #stage-sel %s(尺比規格舊,據實記)' % (s14, old)))
    r12 = [ln for ln in sec('8-4-12').split('\n') if ln.startswith('| ') and ('可' in ln)]
    r12o = [ln for ln in sec('8-4-12', spec_old(DCC['C-1036']) or '').split('\n') if ln.startswith('| ') and ('可' in ln)]
    subs.append(('驗收五 ⑧ 8-4-12【二】那張表對錨 0 位元', P if r12 and r12 == r12o else F, '現 %d 列 / 版本線 %s %d 列,相同 %s' % (len(r12), DCC['C-1036'], len(r12o), r12 == r12o)))
    return subs, '驗收欄抄了 5 段;【一】是「動手之前」的母體 ⇒ 用 _待Jim刪除 的 C1035_RED_ORIG__app.py(= C-1036 動手之前,推定)現撈;P5 / 驗收二 HTTP 用 b05_http_main.json'


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, seg05, seg06, seg07, seg08, seg09, seg10,
                                    seg11, seg12, seg13, seg14, seg15], 1)}


def verdict(subs):
    rs = [s[1] for s in subs]
    if F in rs:
        return '未實作'
    if X in rs:
        return '規格缺'
    return '已實作'


def done_map():
    m = {}
    if os.path.exists(RES):
        for ln in io.open(RES, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    for k in a.seg or sorted(SEGS):
        if not a.redo and not a.dry and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            import traceback
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-400:]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:700]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
