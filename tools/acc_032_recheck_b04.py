# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 4 批 15 條(第 46~60 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第04批_清單.json(tools/recheck_326_list.py --batch 4)。
結果:第04批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條是 10_SPEC 5-10-5 ~ 8-4-8-b-1(C-976 / C-982 / 第七部 / 8-2-a / C-984 / C-866 / 8-4 / 8-4-3 / C-827 / C-1081 / 8-4-8 / C-985)。
量測件先落檔到 9_待刪\\032_recheck\\,本支只讀那幾份落檔 + 規格 + 產品碼 + DC 版本線 + 改前快照,不開瀏覽器、不寫產品樹:
  · tools/acc_032_recheck_b04_http.py   —— HTTP 層(Flask test_client;主趟 + 紅向 R01~R04)
  · tools/acc_032_recheck_b04_probe.py  —— 真畫面(k5 / states / saveas / roles / flow,heavy 類 4)

用法:python tools/acc_032_recheck_b04.py [--seg N ...] [--redo]
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tokenize
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
DC = r'D:\smartpn-datacenter\DC'
DCROOT = r'D:\smartpn-datacenter'
TOOLS = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS)
OUT = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(OUT, '第04批_清單.json')
RES = os.path.join(OUT, '第04批_結果.jsonl')
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
BAK = os.path.join(DCROOT, '_待Jim刪除_20261024', '9_待刪')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
LIVE = r'D:\smartpn-station\station.db'
SPEC_REL = 'DC/1_規格/M1_IE/10_SPEC.md'
FIRST = '93188fd9'          # DC 版本線上 8-4 / 8-4-3 兩節第一次出現的那一顆(git log --reverse -S,2026-08-19)
P, F, X = '過', '不合', '跑不了'

import _c975_reg as REG                  # noqa: E402  只讀:heads / section_body / check_row / read_registry
import acc_032_recheck_b02 as B2         # noqa: E402  只借 rd


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


rd = B2.rd


def spec():
    return io.open(SPEC, encoding='utf-8', newline='').read()


def sec(code, text=None):
    return REG.section_body(text if text is not None else spec(), code) or ''


def jbox(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def bak(name):
    p = os.path.join(BAK, name)
    return rd(p) if os.path.exists(p) else None


def git_dc(rev, rel):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, rel)], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def sha(s):
    return hashlib.sha256(s.encode('utf-8') if isinstance(s, str) else s).hexdigest()


def prod(rel):
    return rd(os.path.join(ROOT, rel))


def lines_gone(old, new):
    """舊版每一行(非空)在新版裡逐字找不到的那幾行(逐行比)。"""
    nl = set(new.split('\n'))
    return [ln for ln in old.split('\n') if ln.strip() and ln not in nl]


def func_body(src, name, lang='js'):
    """抓 `function name(` / `def name(` 那一段(到下一個同級 function / def 為止)。"""
    if lang == 'js':
        m = re.search(r'(?m)^(?:async\s+)?function\s+%s\s*\(' % re.escape(name), src)
        if not m:
            return None
        n = re.search(r'(?m)^(?:async\s+)?function\s+\w+\s*\(', src[m.end():])
        return src[m.start(): m.end() + (n.start() if n else len(src))]
    m = re.search(r'(?m)^def\s+%s\s*\(' % re.escape(name), src)
    if not m:
        return None
    n = re.search(r'(?m)^(?:def|class|@)\S*', src[m.end():])
    return src[m.start(): m.end() + (n.start() if n else len(src))]


def mask_comments(path):
    """遮掉 # 註解(逐字元,不遮整行)再回原文 —— 量碼裡的 SQL 句數時,我們自己寫的註解不得命中。"""
    src = io.open(path, encoding='utf-8', errors='replace', newline='').read()
    lines = src.split('\n')
    offs, o = [], 0
    for ln in lines:
        offs.append(o)
        o += len(ln) + 1
    b = list(src)
    with io.open(path, 'rb') as f:
        try:
            for tok in tokenize.tokenize(f.readline):
                if tok.type == tokenize.COMMENT:
                    (r1, c1), (r2, c2) = tok.start, tok.end
                    for k in range(offs[r1 - 1] + c1, offs[r2 - 1] + c2):
                        if k < len(b):
                            b[k] = ' '
        except Exception:
            pass
    return ''.join(b)


# ───────────────────────── 46 · §5-10-5 ─────────────────────────
C976_ATTRS = ' data-c6="7" data-c7="5-10-5"'
C976_LIT = '· 狀態載入中…'


def muti():
    """_c976_muti.py 原樣跑,只把落檔改指 9_待刪(它原本寫 3_過程)、頁面枚舉器改在行程內跑(PS.OUT 也指 9_待刪)。"""
    import _c885_page_scan as PS
    import _c976_muti as M
    p_scan = os.path.join(BOX, 'b04_c885_pages.json')
    p_out = os.path.join(BOX, 'b04_C976_暫態佔位_母體.json')
    # 3_過程 那一份已在 DC 版本線 f7abdb9f 刪掉(9_歸檔 也沒有)⇒ 取它的上一顆 f7abdb9f^ 原樣抽出(545,406 bytes)
    c975 = os.path.join(BOX, 'b04_c975_from_b.json')
    PS.OUT = p_scan
    M.SCAN_JSON, M.OUT = p_scan, p_out
    M.C975_SCAN = c975 if os.path.exists(c975) else M.C975_SCAN

    def fake_run(*a, **k):
        PS.main()
        return types.SimpleNamespace(returncode=0, stderr=b'', stdout=b'')
    M.subprocess = types.SimpleNamespace(run=fake_run)
    try:
        M.main()
    except M.Bad as e:
        return None, 'Bad: %s' % e, M.C975_SCAN
    return json.load(io.open(p_out, encoding='utf-8')), None, M.C975_SCAN


def seg01():
    s = spec()
    h = REG.heads(s)
    subs = [('K1 5-10-5 在 10_SPEC 節次表裡查得到', P if '5-10-5' in h else F, '節次枚舉 %d 個;5-10-5 %s' % (len(h), '在' if '5-10-5' in h else '不在'))]
    reg, reg_err = None, None
    try:
        reg = REG.read_registry()
    except REG.Bad as e:
        reg_err = str(e)
    rows = [r for r in REG._table_rows(s) if r['節次'] == '5-10-5']
    bad = []
    for r0 in rows:
        keep = ('可登記' in r0['裁']) and ('不可登記' not in r0['裁'])
        three, ev = REG.check_row(s, '5-10-5', r0['逐字'])
        if not (keep and three):
            bad.append((r0['#'], keep, ev))
    allow = (reg or {}).get('允許節次') or []
    subs.append(('K2 5-9-13-10 有 5-10-5 的列 · 逐列裁 = 可登記 · _c975_reg 三件全過', P if rows and not bad and '5-10-5' in allow else F,
                 '列數 %d;不合的列 %s;登記表允許節次含 5-10-5:%s;read_registry %s' % (len(rows), bad or '無', '5-10-5' in allow, reg_err or 'OK')))
    now = prod('bianche.html')
    orig = bak('20260915__C976_ORIG__bianche.html')
    if orig is None:
        subs.append(('K3 bianche.html 那一句字一個沒改(對 C976_ORIG)', X, '改前快照 20260915__C976_ORIG__bianche.html 不在'))
    else:
        same_file = now.replace(C976_ATTRS, '') == orig
        ln_now = [l.rstrip('\r') for l in now.split('\n') if '狀態載入中' in l]      # 行尾 CR 不算字
        ln_old = [l.rstrip('\r') for l in orig.split('\n') if '狀態載入中' in l]
        same_line = [l.replace(C976_ATTRS, '') for l in ln_now] == ln_old
        subs.append(('K3 bianche.html 241 那一句字一個沒改(sha256 / 逐字對 C976_ORIG)', P if same_line else F,
                     '那一句所在的行:改前 %d 行、現檔 %d 行;拿掉兩個屬性後那幾行逐字相同 %s;整檔拿掉屬性後與改前逐字相同 %s(整檔後來別的刀也動過,判準照驗收欄只看那一句);改前行 sha256 %s / 現檔行 sha256 %s'
                     % (len(ln_old), len(ln_now), same_line, same_file, sha('\n'.join(ln_old))[:12], sha('\n'.join(l.replace(C976_ATTRS, '') for l in ln_now))[:12])))
    m, merr, c975 = muti()
    if m is None:
        subs.append(('K4 那個文字節點的直接父層掛 data-c6="7" data-c7="5-10-5"', X, '母體枚舉器(_c976_muti 原樣)沒有落檔:%s' % merr))
        subs.append(('K6 暫態母體 ≥ 1 且 C-975 那一條命中字面在表裡', X, merr))
    else:
        hit = [c for c in m['逐條(全部候選)'] if c['文字節點'] == C976_LIT]
        ok4 = len(hit) == 1 and hit[0]['data-c6'] == '7' and hit[0]['data-c7'] == '5-10-5'
        subs.append(('K4 那個文字節點的直接父層掛 data-c6="7" data-c7="5-10-5"', P if ok4 else F,
                     '枚舉表命中 %d 處;%s' % (len(hit), ['%s L%d tag %s c6=%s c7=%s' % (c['檔'], c['行'], c['直接父層tag'], c['data-c6'], c['data-c7']) for c in hit])))
        a = m['活性樣本']
        ok6 = bool(a['L1 對得上 C-975 那一條命中字面']) and m['候選(文字節點)數'] >= 1
        subs.append(('K6 暫態母體 ≥ 1 且 C-975 那一條命中字面在表裡(口徑對得上)', P if ok6 else F,
                     '候選 %d · 過門檻 %d · L1 對的是 %r(C-975 落檔 %s)' % (m['候選(文字節點)數'], m['過門檻的(長度≥門檻 或含那五個字元)'], a['L1 對的是哪一條'], os.path.basename(c975))))
    d = jbox('b04_k5.json')
    if not d or 'K5' not in d:
        subs.append(('K5 站上真的在供新碼:登入後 GET /bianche 撈得到 data-c7="5-10-5"', X, '沒有 b04_k5.json'))
        subs.append(('K8 那一句真的在畫面上的那一刻,掃描器自己那支 JS:hit False · white 指到 data-c7=5-10-5 · blind True', X, '沒有 b04_k5.json'))
    else:
        subs.append(('K5 站上真的在供新碼:登入後 GET /bianche 撈得到 data-c7="5-10-5"(真畫面:看得見 · 屬性掛對 · 回來之後被取代)', P if d['K5']['ok'] else F, d['K5']['got']))
        subs.append(('K8 那一句真的在畫面上的那一刻,掃描器自己那支 JS:hit False · white 指到 data-c7=5-10-5 · blind True', P if d['K8']['ok'] else F, d['K8']['got']))
    body = sec('5-10-5', s)
    want = ['資料回來之前★不得整塊空白', '資料回來之後★必須被取代', '不得共用同一句']
    miss = [w for w in want if w not in body]
    subs.append(('K7 本節三條規則在本文裡逐條找得到', P if not miss else F, '本節 %d 字;缺 %s' % (len(body), miss or '無')))
    return subs, '量表 _c976_check.py 寫 3_過程 且打 5140 ⇒ 本批照它的判準逐條重做(K1~K4/K6/K7 讀檔;K5/K8 在沙盒站真畫面,見 b04_k5.json)'


# ───────────────────────── 47 · §5-10-6 ─────────────────────────
def seg02():
    s = spec()
    h = REG.heads(s)
    subs = [('M1 5-10-6 在 10_SPEC 機械枚舉的節次表裡查得到', P if '5-10-6' in h else F, '節次枚舉 %d 個;5-10-6 %s' % (len(h), '在' if '5-10-6' in h else '不在'))]
    rows = [r for r in REG._table_rows(s) if r['節次'] == '5-10-6']
    bad = []
    for r0 in rows:
        keep = ('可登記' in r0['裁']) and ('不可登記' not in r0['裁'])
        three, ev = REG.check_row(s, '5-10-6', r0['逐字'])
        if not (keep and three):
            bad.append((r0['#'], keep, ev))
    subs.append(('M2 5-9-13-10 有節次 = 5-10-6 的列 · 每一列裁 = 可登記 且 _c975_reg 三件全過', P if rows and not bad else F,
                 '列數 %d(#%s);不合的列 %s' % (len(rows), ','.join(r['#'] for r in rows), bad or '無')))
    body = sec('5-10-6', s)
    want = ['操作還沒回完之前★不得沒有回話', '操作回完之後★必須被★那一次的結果取代', '不得共用同一句']
    miss = [w for w in want if w not in body]
    subs.append(('M3 【一】那三條規則在本節本文裡逐條找得到', P if not miss else F, '本節 %d 字;缺 %s' % (len(body), miss or '無')))
    pre0 = re.findall(r'命中[^\n]{0,6}?[=＝:：]\s*\**\s*0\b', body)
    subs.append(('M4 命中據實寫(本節不預先寫 0)', P if not pre0 else F, '本節本文預先寫「命中 = 0」那種句子 %d 處 %s' % (len(pre0), pre0[:3])))
    return subs, ''


# ───────────────────────── 48 · 第七部 ─────────────────────────
STATES = ['載入中', '無 Model', '無分派(editor)', '分區 0 列', '必填未填', '存檔中', '存檔成功', '存檔失敗', '權限不足', '鎖定版', '已駁回', '離線']


def seg03():
    d = jbox('b04_states.json')
    s = spec()
    i = s.find('# 第七部 · 狀態層')
    tb = s[i: s.find('\n# 第八部', i)]
    rows = [ln for ln in tb.split('\n') if ln.startswith('| ') and not ln.startswith('| 狀態') and not ln.startswith('|---')]
    subs = [('母體:第七部表列幾種(驗收欄:裁之前以表列 12 種為母體)', P if len(rows) == 12 else F, '表列 %d 種;標題寫「十一種」' % len(rows))]
    if not d:
        for st in STATES:
            subs.append((st, X, '沒有 b04_states.json'))
        return subs, ''
    for st in STATES:
        r = d.get(st)
        if r is None:
            subs.append((st, X, '探針沒有量這一種'))
        else:
            subs.append((st, P if r['ok'] else F, r['got']))
    return subs, '驗收欄是執行端自立(往來 022 第五項 · 待中樞追認)'


# ───────────────────────── 49 · §2-3(重複號 #2)─────────────────────────
def seg04():
    d = jbox('b04_saveas.json')
    if not d:
        return [('① ~ ④', X, '沒有 b04_saveas.json')], ''
    subs = []
    for k in ('①', '②', '③', '④'):
        r = d.get(k)
        subs.append((r['name'] if r else k, (P if r['ok'] else F) if r else X, r['got'] if r else '探針沒有量'))
    return subs, '驗收欄兩段:2-3 原文那一句 + 8-2-a【驗收】①~④(① 帶 C-927 分母追記、【有字】帶追記之二)'


# ───────────────────────── 50 · §8-2-b ─────────────────────────
def w_counts(root):
    app = mask_comments(os.path.join(root, 'flask_backend', 'app.py'))
    dbp = mask_comments(os.path.join(root, 'flask_backend', 'database.py'))
    code = {'app.py': app, 'database.py': dbp}
    w1 = [(f, src[:m.start()].count('\n') + 1, src[m.start(): src.find('\n', m.start())].strip()[:120])
          for f, src in code.items() for m in re.finditer(r'UPDATE\s+model_ie_stage\s+SET', src)]
    w2 = []
    for f, src in code.items():
        for m in re.finditer(r'INSERT\s+INTO\s+model_ie_stage\s*\(', src):
            seg = src[m.start(): m.start() + 300]
            vals = re.search(r'VALUES\s*\(([^)]*)\)', seg)
            cols = re.search(r'model_ie_stage\s*\(([^)]*)\)', seg)
            w2.append({'檔': f, '行': src[:m.start()].count('\n') + 1, '欄': cols.group(1) if cols else None,
                       'VALUES': vals.group(1) if vals else None})
    w4 = [(f, src[:m.start()].count('\n') + 1) for f, src in code.items()
          for m in re.finditer(r"model_ie_stage\s*\([^)]*approved_at|UPDATE\s+model_ie_stage\s+SET[^\n]*approved_at", src)]
    return w1, w2, w4


def seg05():
    w1, w2, w4 = w_counts(ROOT)
    subs = [('W1 UPDATE model_ie_stage SET = 0 句(現場重量,遮掉 # 註解)', P if len(w1) == 0 else F,
             '%d 句 %s' % (len(w1), w1))]
    subs.append(('W2 INSERT INTO model_ie_stage = 2 句', P if len(w2) == 2 else F, '%d 句 %s' % (len(w2), [(x['檔'], x['行']) for x in w2])))

    def zero(x):
        cols = [c.strip() for c in (x['欄'] or '').split(',')]
        vals = [v.strip() for v in (x['VALUES'] or '').split(',')]
        return 'is_approved' in cols and len(cols) == len(vals) and vals[cols.index('is_approved')] == '0'
    subs.append(('W3 逐句把 is_approved 寫死 0', P if w2 and all(zero(x) for x in w2) else F,
                 '; '.join('%s L%d 欄(%s) VALUES(%s)' % (x['檔'], x['行'], x['欄'], x['VALUES']) for x in w2)))
    subs.append(('W4 model_ie_stage.approved_at 寫入點 = 0 處', P if not w4 else F, '%d 處 %s' % (len(w4), w4)))
    note = ''
    if w1:
        note = 'W1 變了(規格寫 0、現場 %d 句)⇒ 驗收欄逐字:【單一權威 = 通過帳】那一裁要重判、不得直接沿用;那一句改的欄見實得(交中樞)' % len(w1)
    return subs, note


# ───────────────────────── 51 · §8-2-b-1 ─────────────────────────
def stage_label_line(src):
    m = re.search(r'(?m)^function stageLabel\(s\)\{[^\n]*$', src or '')
    return m.group(0) if m else None


def seg06():
    h = jbox('b04_http_main.json')
    subs = []
    if not h:
        return [('K1a', X, '沒有 b04_http_main.json')], ''
    k = h['8-2-b-2']
    subs.append(('K1a 不帶 eolr 打同一支 ⇒ 通過版那一顆 badge 仍 = approved', P if k['K1a']['ok'] else F,
                 'GET /api/model/%s/ie_stages(不帶 eolr)通過版 stage %s badge = %r(沙盒 b04_http_main.json)' % (h['m']['M1']['model'], h['m']['M1']['通過版 A'], k['K1a']['got'])))
    before = bak('20260915__C984_ORIG__ie_model_edit.html')
    after = bak('20260915__C987_ORIG__ie_model_edit.html')
    a0, a1 = stage_label_line(before), stage_label_line(after)
    func0 = func_body(before or '', 'stageLabel')
    func1 = func_body(after or '', 'stageLabel')
    subs.append(('條 4 前端不重判:stageLabel() 這一刀一個字都不動(C984_ORIG 改前 vs C987_ORIG = C-984 收尾後、C-987 動刀前那一版)',
                 (P if func0 and func0 == func1 else F) if before and after else X,
                 'stageLabel() 整段 sha256 改前 %s / 改後 %s(%s)' % (sha(func0 or '')[:12], sha(func1 or '')[:12], '相同' if func0 == func1 else '不同')))
    subs.append(('條 5 model_ie_stage.is_approved / approved_at 兩欄不補寫(跑完非空列數 = 0)', P if k['K8']['ok'] else F, k['K8']['got']))
    app0 = bak('20260915__C984_ORIG_flask_backend__app.py')
    app1 = bak('20260915__C984_RED_ORIG__app.py')
    if app0 and app1:
        def piece(src, key):
            i = src.find(key)
            return src[i: src.find('\n', i)] if i >= 0 else None
        keys = ["s['can_delete'] = not db.model_stage_ever_approved(model_id, s['id'])", 'if _ie_locked_only():']
        same = {kk: (piece(app0, kk) is not None and piece(app0, kk) == piece(app1, kk)) for kk in keys}
        act0 = re.findall(r"(?m)^.*active_stage_id.*$", func_body(app0, 'api_model_ie_stages', 'py') or '')
        act1 = re.findall(r"(?m)^.*active_stage_id.*$", func_body(app1, 'api_model_ie_stages', 'py') or '')
        subs.append(('條 5 can_delete / viewer 只看鎖定版 / active_stage_id 那幾段照舊(C984_ORIG 改前 vs C984_RED_ORIG = C-984 收尾後)',
                     P if all(same.values()) and act0 == act1 else F,
                     '逐行相同 %s;active_stage_id 那幾行 改前 %d / 改後 %d 行、逐字相同 %s' % (same, len(act0), len(act1), act0 == act1)))
    else:
        subs.append(('條 5 can_delete / viewer / active_stage_id 照舊', X, '改前快照不在'))
    return subs, '驗收欄抄到的是 8-2-b-1 條 1-a 的 K1a 與條 4、條 5 ⇒ 照那幾句跑'


# ───────────────────────── 52 · §8-2-b-2 ─────────────────────────
def seg07():
    h = jbox('b04_http_main.json')
    if not h:
        return [('K0~K9', X, '沒有 b04_http_main.json')], ''
    k = h['8-2-b-2']
    names = {'K0': 'K0 母體非空:同一個 Model 同時有通過版與沒通過過的版', 'K1': 'K1 通過版 badge = approved',
             'K1a': 'K1a 不帶 eolr 仍 = approved', 'K2': 'K2 badge_date 前 10 字 = 通過帳 approved_at 前 10 字',
             'K3': 'K3 對照組:沒通過過的那一版 badge = draft 且 badge_date 空', 'K4': 'K4 反審核之後 badge = was_approved',
             'K5': 'K5 K4 那一顆 badge_date 非空', 'K6': 'K6 一趟之內三態各 ≥ 1', 'K7': 'K7 綠字 approved_eolr 通過版 True、其餘 False',
             'K8': 'K8 跑完 model_ie_stage is_approved / approved_at 非空列數 = 0'}
    subs = [(names[x], P if k[x]['ok'] else F, '%s' % (k[x]['got'],)) for x in ('K0', 'K1', 'K1a', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8')]
    before = bak('20260915__C984_ORIG__ie_model_edit.html')
    after = bak('20260915__C987_ORIG__ie_model_edit.html')
    a0, a1, an = stage_label_line(before), stage_label_line(after), stage_label_line(prod('ie_model_edit.html'))
    subs.append(('K9 前端 stageLabel() 那一行 sha256 / 逐字與改前相同(爆炸半徑 = 後端一支)',
                 (P if a0 and a0 == a1 else F) if before and after else X,
                 '那一行 C984_ORIG(改前)sha256 %s / C987_ORIG(C-984 收尾後)%s / 現檔 HEAD %s;改前 = 收尾後 %s,改前 = 現檔 %s'
                 % (sha(a0 or '')[:12], sha(a1 or '')[:12], sha(an or '')[:12], a0 == a1, a0 == an)))
    return subs, '沙盒:%s(母體走產品自己的 API 造:分派 → 送審 → 通過 → 另存;另一個 Model 通過 → 反審核)' % h['sandbox']


# ───────────────────────── 53 · §8-2-b-3 ─────────────────────────
EXPECT = {'R01': {'K1', 'K2', 'K6'}, 'R02': {'K4', 'K5', 'K6'}, 'R03': {'K3', 'K6'}, 'R04': {'K8'}}


def seg08():
    subs = []
    for case, want in EXPECT.items():
        d = jbox('b04_http_%s.json' % case)
        if not d:
            subs.append(('%s 逐案跑,實際翻紅 vs 應翻紅清單 %s' % (case, sorted(want)), X, '沒有 b04_http_%s.json' % case))
            continue
        red = {x for x, v in d['8-2-b-2'].items() if not v['ok']}
        more, less = sorted(red - want), sorted(want - red)
        subs.append(('%s 逐案跑,實際翻紅 vs 應翻紅清單 %s' % (case, sorted(want)), P if not more and not less else F,
                     '樹複本 %s 只改一處(assert 改到);實際翻紅 %s;多翻 %s;少翻 %s' % (os.path.basename(d['tree']), sorted(red), more or '無', less or '無')))
    return subs, '量表照 8-2-b-2 K0~K8 重寫成 HTTP 層(acc_032_recheck_b04_http.py),四案同一支'


# ───────────────────────── 54 · §8-3 ─────────────────────────
def seg09():
    h = jbox('b04_http_main.json')
    if not h:
        return [('兩條路', X, '沒有 b04_http_main.json')], ''
    mp, hp = h['m']['8-3 Model 路'], h['m']['8-3 header 路']
    lockn = [v for k, v in mp.items() if k.startswith('M1')][0]
    resp = mp['resp']
    subs = [('Model 路:鎖著的 Model×EOLR,editor 送審新版 ⇒ 擋(訊息逐字【要修改請先請主管解鎖】)',
             P if lockn >= 1 and mp['送出去了(pending 列)'] == 0 and '要修改請先請主管解鎖' in json.dumps(resp, ensure_ascii=False) else F,
             'M1×120 通過帳 %d 列(鎖著);editor POST /api/model/%s/review/submit stage %s ⇒ HTTP %s ok=%s,pending 多 %d 列;訊息含【要修改請先請主管解鎖】%s'
             % (lockn, h['m']['M1']['model'], h['m']['M1']['另存 B'], mp['http'], resp.get('ok'), mp['送出去了(pending 列)'], '要修改請先請主管解鎖' in json.dumps(resp, ensure_ascii=False)))]
    subs.append(('header 路:同一個鎖著的 Model 的 header,/api/ie/review/submit ⇒ 擋', P if hp['送出去了(model_stage_id 空的 pending)'] == 0 and not (hp['resp'] or {}).get('ok') else F,
                 'header %s ⇒ HTTP %s %s,model_stage_id 空的 pending 多 %d 列(8-3 自己記:G-89)' % (h['m']['M1']['header'], hp['http'], hp['resp'], hp['送出去了(model_stage_id 空的 pending)'])))
    dbp = prod('flask_backend/database.py')
    f = func_body(dbp, 'submit_ie_review', 'py') or ''
    subs.append(('header 路:submit_ie_review 掛 _model_locked_error(兩支名字寫在節裡,要補的是這一支)', P if '_model_locked_error' in f else F,
                 'submit_ie_review 本文含 _model_locked_error %d 處;docstring【送審審核與鎖定版(is_approved)無關、不動它】仍在 %s;ie_cell_detail.html 確認框【送審審核與鎖定版是兩件獨立的事】仍在 %s'
                 % (f.count('_model_locked_error'), '送審審核與鎖定版(is_approved)無關、不動它' in f, '送審審核與鎖定版是兩件獨立的事' in prod('ie_cell_detail.html'))))
    return subs, '驗收欄是 C-866 追記那一段:兩條路各量各的'


# ───────────────────────── 55 · §8-4 ─────────────────────────
def seg10():
    s = spec()
    old = git_dc(FIRST, SPEC_REL)
    now_b, old_b = sec('8-4', s), sec('8-4', old) if old else ''
    i0, i1 = old_b.find('| 角色 | 建立者 | 可做 |'), now_b.find('| 角色 | 建立者 | 可做 |')
    tb_old = old_b[i0: old_b.find('\n\n', i0)] if i0 >= 0 else ''
    tb_now = now_b[i1: now_b.find('\n\n', i1)] if i1 >= 0 else ''
    gone = lines_gone(tb_old, tb_now)
    subs = [('本表原文一個字都沒刪(對版本線逐行比 = 0)', P if tb_old and not gone else F,
             'DC 版本線 %s(本表第一次出現)%d 行 → 現檔不見的行 %d %s' % (FIRST, len(tb_old.split('\n')), len(gone), [g[:40] for g in gone[:3]]))]
    d = jbox('b04_roles.json')
    if not d:
        subs.append(('四個角色逐角色真畫面(看得到 / 按得動 / 該擋的)', X, '沒有 b04_roles.json'))
        return subs, ''
    for role in ('admin', 'manager', 'editor', 'viewer'):
        r = d.get(role) or {}
        for k in ('看得到什麼', '按得動什麼', '該擋的有沒有擋'):
            x = r.get(k)
            subs.append(('%s · %s' % (role, k), (P if x['ok'] else F) if x else X, x['got'] if x else '探針沒有量'))
    return subs, '【看得到什麼】一律以 8-4-12 為準(本節首那一則取代;viewer 審核記錄那一格再被 8-4-25 取代)'


# ───────────────────────── 56 · §8-4-3 ─────────────────────────
def seg11():
    s = spec()
    body = sec('8-4-3', s)
    tag = '已被 2026-08-23 取代 · C-861 · BT-38'
    found = tag in REG.norm(body).replace('·', ' · ') or ('已被 2026-08-23 取代' in body and 'C-861' in body and 'BT-38' in body)
    heads844 = [ln for ln in s.split('\n') if ln.startswith('### ★★8-4-4 ')]
    target = [ln for ln in heads844 if 'post 工序組:' in ln and '固定六組' in ln]
    subs = [('① 取代標【已被 2026-08-23 取代 · C-861 · BT-38】在本節裡逐字找得到', P if found else F,
             '本節 %d 字;取代標那一行 %s' % (len(body), [ln[:80] for ln in body.split('\n') if '已被 2026-08-23 取代' in ln])),
            ('① 它指的 8-4-4 在 10_SPEC 裡找得到(用標題全文當錨,不只用節號)', P if len(target) == 1 else F,
             '以 `### ★★8-4-4 ` 起頭的標題 %d 條;標題全文含【post 工序組:】【固定六組】的 %d 條' % (len(heads844), len(target)))]
    old = git_dc(FIRST, SPEC_REL)
    old_b = sec('8-4-3', old) if old else ''
    gone = lines_gone(old_b, body)
    # 標題行本身在取代時加了標記 ⇒ 標題那一行另比(拿掉取代時加的字之後)
    subs.append(('② 本節原文一個字都沒刪(對版本線逐行比 = 0)', P if old_b and not gone else F,
                 'DC 版本線 %s 那一版 8-4-3 %d 行 → 現檔不見的行 %d %s' % (FIRST, len(old_b.split('\n')), len(gone), [g[:60] for g in gone[:3]])))
    return subs, ''


# ───────────────────────── 57 · §8-4-5 ─────────────────────────
ZK = r'''
import os, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_IE_SPEC_XLSX'] = %(x)r
import database as db
print('ZONES=%%d' %% len(db.excel_zone_keys()))
'''


def zone_count(xlsx):
    env = dict(os.environ, ATLAS_DB=os.path.join(BOX, 'b04_zone_dummy.db'), SKIP_SCHEMA_GUARD='1')
    r = subprocess.run([sys.executable, '-c', ZK % {'fb': os.path.join(ROOT, 'flask_backend'), 'x': xlsx}],
                       capture_output=True, encoding='utf-8', errors='replace', env=env)
    m = re.search(r'ZONES=(\d+)', r.stdout)
    return (int(m.group(1)) if m else None), (r.stdout + r.stderr)[-300:]


def seg12():
    src = prod('flask_backend/ie_excel_source.py')
    lit = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'
    lns = [i + 1 for i, ln in enumerate(src.split('\n')) if lit in ln]
    x_ok = lit if os.path.isfile(lit) else None
    n1, o1 = zone_count(lit) if x_ok else (None, '那一份 Excel 不在')
    n0, o0 = zone_count(os.path.join(BOX, '不存在的_IE規格書.xlsx'))
    subs = [('① Excel 讀得到 ⇒ excel_zone_keys() = 23', (P if n1 == 23 else F) if x_ok else X,
             'ATLAS_IE_SPEC_XLSX 指到寫死那一份(在 %s)⇒ %s 個 %s' % (bool(x_ok), n1, '' if n1 is not None else o1)),
            ('② Excel 讀不到 ⇒ = 0', P if n0 == 0 else F, 'ATLAS_IE_SPEC_XLSX 指到不存在的檔 ⇒ %s 個 %s' % (n0, '' if n0 is not None else o0)),
            ('寫死的路徑現場 grep 得到(行號漂了以字面為準、據實記新行號)', P if lns else F,
             'flask_backend\\ie_excel_source.py 字面 %s 在第 %s 行(規格寫 L29-30)' % (lit, lns))]
    s = spec()
    p20 = [ln for ln in s.split('\n') if ln.startswith('# 第二十部')]
    subs.append(('本節逐字【定版寫在第二十部】⇒ 那一部在 10_SPEC 裡找得到', P if p20 else F, '%s' % [x[:60] for x in p20]))
    return subs, '兩個情境都在本機子行程裡量(只讀 Excel,沙盒庫路徑指 9_待刪)'


# ───────────────────────── 58 · §8-4-7c ─────────────────────────
OLD3 = ('s7ed', 's7mgr', 's7adm')
NEW5 = ('admin', 'manager', 'editor', 'viewer', 's7ed2')


def seg13():
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    users = c.execute('SELECT username, role FROM sys_users').fetchall()
    names = [u[0] for u in users]
    n_ass = c.execute('SELECT COUNT(*) FROM ie_assignments').fetchone()[0]
    ntab = c.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
    c.close()
    old_hits = {u: names.count(u) for u in OLD3}
    subs = [('V1 sys_users 11 列 → 8 列;s7ed / s7mgr / s7adm 逐字命中各 0 列', P if len(users) == 8 and not any(old_hits.values()) else F,
             '5140 station.db(唯讀)現 %d 列;舊三名各 %s' % (len(users), old_hits))]
    have = {u: (u in names) for u in NEW5}
    subs.append(('V2 admin / manager / editor / viewer / s7ed2 五列仍在(且與開場快照逐格相同)', P if all(have.values()) else F,
                 '五列在不在:%s(不在的那幾列就沒有逐格可比)' % have))
    subs.append(('V3 ie_assignments 24 列 → 13 列', P if n_ass == 13 else F, '現 %d 列' % n_ass))
    snap = os.path.join(TOOLS, '_c1081_開場.json')
    subs.append(('V4 19 個署名欄掛著舊三名的列數 766,刪前刪後逐格相同', X,
                 '開場快照 %s;現庫 sys_users 與那一刻不是同一批資料(V1/V2 實得)⇒ 766 列那一份母體在現庫裡逐格比不起來' % ('在' if os.path.exists(snap) else '不在')))
    st = prod('station.py') if os.path.exists(os.path.join(ROOT, 'station.py')) else prod('flask_backend/station.py') if os.path.exists(os.path.join(ROOT, 'flask_backend', 'station.py')) else None
    if st is None:
        subs.append(('V5 station.py 裡舊名(不含 s7ed2)逐字命中 0 處', X, 'station.py 在產品樹裡找不到'))
    else:
        hits = re.findall(r'(?<![\w])(s7adm|s7mgr|s7ed|s7view)(?![\w])', st)
        subs.append(('V5 station.py 裡舊名(不含 s7ed2)逐字命中 0 處', P if not hits else F, '%d 處' % len(hits)))
    subs.append(('V6 除 sys_users 與 ie_assignments 外 62 張表列數與開場快照逐格相同', P if ntab == 64 else F, '現庫 %d 張表(規格那一刻 64 張)' % ntab))
    d = jbox('b04_roles.json')
    v7 = (d or {}).get('8-4-7c V7')
    subs.append(('V7 四個角色(admin / manager / editor / viewer 這四個帳號)各用真瀏覽器真登入一次、登得進去', F if not all(have[u] for u in ('admin', 'manager', 'editor', 'viewer')) else ((P if v7 and v7['ok'] else F) if v7 else X),
                 '那四個帳號在 5140 在不在 %s;manager / editor / viewer 不在 ⇒ 登不進去(沙盒自建的 b04_* 帳號不是這四個,不拿來充數)' % {u: have[u] for u in ('admin', 'manager', 'editor', 'viewer')}))
    h = jbox('b04_http_main.json')
    v8 = (h or {}).get('8-4-7c V8')
    subs.append(('V8 對照組:s7ed / s7mgr / s7adm 拿舊名登入 ⇒ 登不進去', (P if v8 and all(not x['ok'] for x in v8.values()) else F) if v8 else X,
                 '沙盒庫(5140 複本)POST /api/login:%s' % v8))
    return subs, '5140 現庫已無測試帳號(lc_acceptance.py 註:C-1468 刪、C-1481 不補);8-4-7c 本節沒有被標取代 ⇒ 照字面量(交中樞)'


# ───────────────────────── 59 · §2-4(重複號 #2)─────────────────────────
def seg14():
    d = jbox('b04_flow.json')
    if not d:
        return [('①~⑤', X, '沒有 b04_flow.json')], ''
    subs = []
    for k in ('①', '②', '③', '④', '⑤', '追記 9e', '追記 9e2'):
        r = d.get(k)
        subs.append((r['name'] if r else k, (P if r['ok'] else F) if r else X, r['got'] if r else '探針沒有量'))
    return subs, '驗收欄三段:2-4 原文那一句(⑤ 那一條同一件)+ 8-4-8【驗收】①~⑤(③ 誰看得到被 8-4-14 取代成只有 manager)+ C-985 追記'


# ───────────────────────── 60 · §8-4-8-b-1 ─────────────────────────
def seg15():
    h = jbox('b04_http_main.json')
    subs = []
    if not h:
        subs.append(('K8 盲區單獨量', X, '沒有 b04_http_main.json'))
    else:
        b = h['8-4-8-b-2']['K8 盲區(model_stage_id 空的 approved 列)']
        subs.append(('條 5 / K8 盲區:model_stage_id 空的那幾列 approval_void 仍 = False,列數單獨印', P if b['列數'] >= 1 and all(v is False for v in b['approval_void']) else F,
                     '盲區 %d 列(header 路送審 → 通過造的),approval_void %s;不併進 K1/K2 母體' % (b['列數'], b['approval_void'])))
        k6 = h['m']['K6(8-4-8-b-2)']
        subs.append(('條 6 ie_review 任何一列的任何一格不動(反審核前後)', P if not k6['被改的列'] and k6['多出來的列 status'] == ['unapproved'] else F,
                     '反審核前 %d 列 → 後 %d 列;被改的列 %s;多出來的列 %s' % (k6['反審核前列數'], k6['反審核後列數'], k6['被改的列'] or '無', k6['多出來的列 status'])))
    r0 = bak('20260915__C985_ORIG__review_queue.html')
    r1 = bak('20260915__C986_ORIG__review_queue.html')
    if not (r0 and r1):
        subs.append(('條 6 反審核鈕那一行 / .st-unapproved / loadQueue() 這一刀不動', X, '改前快照不在'))
    else:
        def unap(src):
            return [ln for ln in src.split('\n') if '反審核' in ln and ('<button' in ln or 'onclick' in ln)]
        u0, u1 = unap(r0), unap(r1)
        subs.append(('條 6 那顆【反審核】鈕那一行(G-163)這一刀一個字不動(C985_ORIG 改前 vs C986_ORIG = C-985 收尾後)', P if u0 and u0 == u1 else F,
                     '改前 %d 行 / 改後 %d 行,逐字相同 %s' % (len(u0), len(u1), u0 == u1)))
        subs.append(('條 6 .st-unapproved 這一支 CSS 本節不補', P if '.st-unapproved' not in r1 else F,
                     'C-985 收尾後 %d 處(改前 %d);現檔 HEAD %d 處(後來別的刀)' % (r1.count('.st-unapproved'), r0.count('.st-unapproved'), prod('review_queue.html').count('.st-unapproved'))))
        q0, q1 = func_body(r0, 'loadQueue'), func_body(r1, 'loadQueue')
        subs.append(('條 6 待審佇列 loadQueue() 那一段照舊', P if q0 and q0 == q1 else F, 'loadQueue() 整段 sha256 改前 %s / 改後 %s' % (sha(q0 or '')[:12], sha(q1 or '')[:12])))
    a0 = bak('20260915__C984_RED_ORIG__app.py')
    a1 = bak('20260915__C986_ORIG_flask_backend__app.py')
    if a0 and a1:
        f0, f1 = func_body(a0, 'api_model_ie_stages', 'py'), func_body(a1, 'api_model_ie_stages', 'py')
        subs.append(('條 6 8-2-b(下拉三態徽章)那一支照舊', P if f0 and f0 == f1 else F,
                     'api_model_ie_stages 整段 C-984 收尾後(C984_RED_ORIG)sha256 %s / C-985 收尾後(C986_ORIG)%s' % (sha(f0 or '')[:12], sha(f1 or '')[:12])))
    else:
        subs.append(('條 6 8-2-b 那一支照舊', X, '快照不在'))
    return subs, '驗收欄抄到的是 8-4-8-b-1 條 5 後半(盲區 K8)與條 6(這一刀不動哪幾件)⇒ 照那幾句跑;「這一刀」的改前 / 收尾後用 _待Jim刪除 裡的 C985_ORIG / C986_ORIG 快照(C986_ORIG 是 C-986 動刀前的備份 = C-985 收尾後那一版,推定)'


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
    ap.add_argument('--dry', action='store_true')        # 只印不落檔(寫判定程式時自測用)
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
            subs, note = [('檢查程式', '程式錯', '%s: %s' % (type(e).__name__, str(e)[:400]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:900]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
