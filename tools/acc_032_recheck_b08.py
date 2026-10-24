# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 8 批 15 條(第 106~120 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第08批_清單.json(tools/recheck_326_list.py --batch 8)。
結果:第08批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 15-6a-2 / -a / -b / -c / -d / -e / 16-4 / 16-4-a / 16-5 / 17-1 / 19-1 / 19-2 / 19-4 / 20-1-a / 20-3。
量測件先落檔到 9_待刪\\032_recheck\\(tools/acc_032_recheck_b08_probe.py:scan / backup / ahttp / stage / zone,heavy 類 4),
本支只讀那幾份落檔 + 規格 + 產品碼 + DC 檔;第 116 / 118 / 119 條在本支裡另起子行程(沙盒樹複本 + 庫複本)量。

用法:python tools/acc_032_recheck_b08.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import ast
import datetime
import glob
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 rd / sec / head / DC 路徑
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes

DC = B4.DC
OUT = B4.OUT
BOX = B4.BOX
LIVE = B4.LIVE
TOOLS = os.path.join(DC, '3_過程', '工具')
HIST = os.path.join(DC, '9_歸檔', '歷史實得_C編號')
LIST = os.path.join(OUT, '第08批_清單.json')
RES = os.path.join(OUT, '第08批_結果.jsonl')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
P, F, X = '過', '不合', '跑不了'
rd = B4.rd
WHY_X_MOMENT = '判準指向的那一刻查不到'


def head():
    return B4.head()


def jbox(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def need(name):
    d = jbox(name)
    if d is None:
        raise RuntimeError('量測落檔不在:%s' % name)
    if d.get('head') != head():
        raise RuntimeError('量測落檔 %s 的 HEAD %s ≠ 現在 %s(要重量)' % (name, d.get('head'), head()))
    if d.get('錯'):
        raise RuntimeError('量測落檔 %s 帶錯:%s' % (name, str(d['錯'])[:200]))
    return d


def tool_json(name):
    return json.load(io.open(os.path.join(TOOLS, name), encoding='utf-8'))


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def spec():
    return rd(B4.SPEC).replace('\r\n', '\n')


def flat(s):
    """比字面用:拿掉 ★ 與 ** 粗體記號(規格裡的強調符號不算字)。"""
    return re.sub(r'\*\*|★', '', s)


def between(s, a, b):
    i = s.index(a)
    j = s.index(b, i + len(a)) if b else len(s)
    return s[i:j]


def ok(c):
    return P if c else F


def sect_tree(code):
    """10_SPEC 某一節連同它底下的子節(到下一個不是它子節的 ## / ### 標題為止)。"""
    s = spec()
    m = re.search(r'(?m)^#{2,4} [★ ]*' + re.escape(code) + r'(?![\d-])', s)
    if not m:
        return ''
    rest = s[m.end():]
    # 結束在下一個【帶節號、而且不是本節子節】的 # / ## / ### 標題;``` 引文區塊裡的 ### 行不算(節內逐字抄了別份檔的標題)
    pos, fence = 0, False
    for ln in rest.split('\n'):
        if ln.startswith('```') or ln.startswith('~~~~'):
            fence = not fence
        elif not fence:
            n = re.match(r'#{1,3} [★ ]*(\d+(?:-[0-9a-z]+)*)', ln)
            if n and not n.group(1).startswith(code + '-'):
                return s[m.start(): m.end() + pos]
        pos += len(ln) + 1
    return s[m.start():]


def label_map():
    """產品樹各頁 <label> 的說明字 → 它包著(或 for= 指到)的那一格 id(從 html 原始碼機械讀)。"""
    out = {}
    for p in glob.glob(os.path.join(ROOT, '*.html')):
        src = rd(p)
        for m in re.finditer(r'<label\b([^>]*)>(.*?)</label>', src, re.S):
            attrs, inner = m.group(1), m.group(2)
            fid = re.search(r'\bfor="([^"]+)"', attrs)
            cid = re.search(r'<(?:input|select|textarea)\b[^>]*\bid="([^"]+)"', inner)
            ctl = re.search(r'<(?:select|input|textarea)\b', inner)
            pre_ = inner[:ctl.start()] if ctl else inner
            post_ = re.sub(r'(?s).*(?:<(?:input|textarea)\b[^>]*>|</select>)', '', inner) if ctl else ''
            tid = (cid.group(1) if cid else None) or (fid.group(1) if fid else None)
            for cap in (re.sub(r'\s+', '', re.sub(r'<[^>]+>', ' ', pre_)), re.sub(r'\s+', '', re.sub(r'<[^>]+>', ' ', post_))):
                if cap and tid:
                    out.setdefault(cap, tid)
    return out


_LM = None


LOGT = ('activity_log', 'system_log')


def split_log(d):
    """A/B 差異分成【資料表】與【日誌表】兩堆:產品每打一發請求(含被擋的那一發)都會在 activity_log 記一列 —— 那是記錄嘗試,不是改資料。
    兩堆都落檔;判【DB 沒改】只看資料表那一堆,日誌那一堆逐筆另記。"""
    a, b = d.get('A 不同') or {}, d.get('B 不同') or {}
    data = {'A': {k: v for k, v in a.items() if k not in LOGT}, 'B': {k: v for k, v in b.items() if k not in LOGT}}
    logs = {'A': {k: v for k, v in a.items() if k in LOGT}, 'B': {k: v for k, v in b.items() if k in LOGT}}
    return data, logs


def gap():
    return rd(GAP).replace('\r\n', '\n')


def gap_section(g):
    s = gap()
    m = re.search(r'(?m)^## [^\n]*' + re.escape(g) + r'(?!\d)[^\n]*$', s)
    if not m:
        return None
    n = re.search(r'(?m)^## ', s[m.end():])
    return s[m.start(): m.end() + (n.start() if n else len(s))]


def app_routes():
    src = prod('flask_backend/app.py')
    L = src.split('\n')
    out = []
    for r in HT.routes(src):
        body = '\n'.join(L[r['start'] - 1:r['end']])
        out.append(dict(r, gates=sorted(set(re.findall(r'\b(_require_\w+)\(\)', body))), body=body))
    return out


def gate_for(path, method):
    for r in app_routes():
        if r['path'] == path and method in r['methods']:
            return r
    return None


def norm_path(p):
    """規格裡寫的 <id> / <h> 對到 app.py 的 <int:xxx>:逐段比,<...> 那一段吃任何 <...>。"""
    return [('<>' if (x.startswith('<') and x.endswith('>')) else x) for x in p.strip('/').split('/')]


def route_of(path, method):
    want = norm_path(path)
    for r in app_routes():
        if method in r['methods'] and norm_path(r['path']) == want:
            return r
    return None


# ───────── 15-6a-2-a【四】A 表(從現檔機械撈)─────────
def a_table():
    s = spec()
    blk = between(s, '★**A · 裁成【缺陷】的', '★**B · 裁成')
    rows = []
    for ln in blk.split('\n'):
        m = re.match(r'\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|(.*?)\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|(.*?)\|(.*?)\|\s*$', ln)
        if not m:
            continue
        no, route, item, ruler, kind, ep, act = int(m.group(1)), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6), m.group(7)
        mult = re.search(r'×(\d+)', item)
        cells = re.search(r'(\d+) 格', item)
        n = int(mult.group(1)) if mult else (int(cells.group(1)) if cells else 1)
        e = re.search(r'`(GET|POST|PUT|DELETE|PATCH) (/api/[^`]+)` → `(_require_\w+)`', ep)
        rows.append({'no': no, 'route': route, 'item': item.strip(), 'ruler': ruler.strip(), 'kind': kind.strip(),
                     'ep': ep.strip(), 'act': act.strip(), 'n': n,
                     'method': e.group(1) if e else None, 'path': e.group(2) if e else None, 'gate': e.group(3) if e else None,
                     '乙': '乙' in act})
    return rows


B_TOKENS = {
    'id': ['q', 'search', 'art-sel', 'filter-art', 'show-missing-only', 'selMonth', 'selLean', 'selVersion', 'selDept', 'selOutsource',
           'stageSelect', 'chkSecondary', 'chkFoldEmpty', 'stage-sel'],
    'fn': ['switchSeg', 'setSeg', 'setEolr', 'setView', 'switchL1', 'switchTab', 'showUnitTab', 'switchYear', 'setFilter', 'onTabClick',
           'expandAllZones', 'toggleLean', 'toggleDept', 'toggleLookup', 'setLang', 'goBack', 'gotoStep', 'flowGateMsg', 'location.href', 'openLogin'],
    'txt': ['↻ 重新整理', '↻ 重新計算', '重新載入', '📂 Open', 'DS-02 →'],
}


def classified(item, a_rows, froz=None):
    """一顆入口(clk 或可填格字串)在 15-6a-2-a A / B 表(含 15-6a-2-d 補的 #stage-sel)上有沒有被裁過。"""
    if isinstance(item, str):                      # 可填格:'SELECT#selMonth.cls'
        m = re.match(r'\w+#([^.]*)\.', item)
        iid = m.group(1) if m else ''
        if iid in B_TOKENS['id']:
            return 'B'
        if any(('#' + iid) in r['item'] or ('`#%s`' % iid) in r['item'] for r in a_rows if iid):
            return 'A'
        return None
    global _LM
    oc, iid = item.get('onclick') or '', item.get('id') or ''
    txt = re.sub(r'\s+', '', item.get('txt') or '')
    if (item.get('tag') == 'label') and not iid and not oc:
        # <label> 包著(或 for= 指到)的那一格 —— 同一個控制項,照它包的那一格的 id 裁
        if _LM is None:
            _LM = label_map()
        for cap, tid in _LM.items():
            if txt.startswith(cap):
                iid = tid
                break
    if iid and iid in B_TOKENS['id']:
        return 'B'
    if iid and froz and any(re.match(r'\w+#%s\.' % re.escape(iid), f) for f in froz):
        return 'B'          # B 表【已經是唯讀的格】那一類(產品自己早就 disabled 的)
    if any(f in oc for f in B_TOKENS['fn']):
        return 'B'
    if any(re.sub(r'\s+', '', t) in txt for t in B_TOKENS['txt']):
        return 'B'
    for r in a_rows:
        if iid and ('`#%s`' % iid in r['item'] or ('#%s ' % iid) in r['item']):
            return 'A'
        core = re.sub(r'\s+', '', re.sub(r'[【】★]|×\d+|\(.*?\)|（.*?）', '', r['item']))
        if txt and core and (core in txt or txt in core):
            return 'A'
    return None


# ───────────────── 106 · 15-6a-2 ─────────────────
def seg01():
    subs = []
    S = need('b08_scan.json')
    A = need('b08_ahttp.json')
    pages = [p for p in S['枚舉']['頁'] if p.get('html') or p.get('admin_http') in (302, 403)]
    subs.append(('① 母體非空', ok(len(pages) > 0), '沙盒 app.py 機械枚舉回 HTML 的頁 %d 頁(條文當時 23 頁);帶參數跳過 %s' %
                 (len(pages), [p['route'] for p in S['枚舉']['頁'] if p.get('帶參數跳過')])))
    vr = S['各角色']['viewer']['rows']
    blocked = [r['route'] for r in vr if r.get('http') in (401, 403) or '/login' in (r.get('landed') or '') and r['route'] != '/login']
    measured = [r['route'] for r in vr if not r.get('error') and r['route'] not in blocked]
    errs = [r['route'] for r in vr if r.get('error')]
    subs.append(('② 母體逐頁量過(量到的頁數 = 母體 − 進不去的)', ok(len(measured) + len(blocked) == len(pages) and not errs),
                 '母體 %d;viewer 進不去 %d 頁 %s;量到 %d 頁;量錯 %s' % (len(pages), len(blocked), blocked, len(measured), errs)))
    a_rows = a_table()
    uncl = {}
    for r in vr:
        if r['route'] in blocked or r.get('error'):
            continue
        miss = [x for x in r.get('fill') or [] if not classified(x, a_rows, r.get('froz'))]
        miss += ['%s「%s」onclick=%s' % (c.get('tag'), c.get('txt'), (c.get('onclick') or '')[:30]) for c in r.get('clk') or [] if not classified(c, a_rows, r.get('froz'))]
        if miss:
            uncl[r['route']] = miss[:8] + (['…共 %d 顆' % len(miss)] if len(miss) > 8 else [])
    subs.append(('③ 每一頁的非 0 逐個裁成【該看得見】或【缺陷】,裁定留在本節(15-6a-2-a A / B 表 + 15-6a-2-d 補的 #stage-sel)', ok(not uncl),
                 'viewer 今天量到、在 A / B 表上找不到裁定的入口 %d 頁:%s' % (len(uncl), json.dumps(uncl, ensure_ascii=False)[:1500])))
    vA = {}
    for r in vr:
        for no, a in (r.get('A') or {}).items():
            vA[int(no)] = a
    bad_node = [rw['no'] for rw in a_rows if not rw['乙'] and vA.get(rw['no'], {}).get('n', -1) != 0]
    bad_ro = [rw['no'] for rw in a_rows if rw['乙'] and vA.get(rw['no'], {}).get('fill', -1) != 0]
    vh = A['各角色']['viewer']
    st_bad = [(x['row'], x['method'], x['url'], x['status']) for x in vh['rows'] if x.get('status') is not None and x['status'] != 403]
    n_called = sum(1 for x in vh['rows'] if x.get('status') is not None)
    dd, dl = split_log(vh['DB 前後 A/B(C-971 口徑)'])
    subs.append(('④ 裁成缺陷的那些:畫面上看不到(節點數 0)+ 直呼 403 + 回頭查 DB 沒改', ok(not bad_node and not bad_ro and not st_bad and not dd['A'] and not dd['B']),
                 '甲 列節點數不是 0 的 %s;乙 列可填格不是 0 的 %s;viewer 直呼 A 表端點 %d 支,不是 403 的 %s;DB 前後資料表 A 不同 %s / B 不同 %s(日誌表另記 %s:每一發嘗試各記一列)' %
                 (bad_node, bad_ro, n_called, st_bad, dd['A'], dd['B'], dl)))
    return subs, ''


# ───────────────── 107 · 15-6a-2-a ─────────────────
FOUR = [('/bianche', '⬆ 匯入'), ('/ds04', '刪版'), ('/ds04', '確認本月資料'), ('/models', '✕'), ('/models', '＋掛 ART'), ('/ie/<int:header_id>', '⬇ Excel')]


def seg02():
    subs = []
    pre = tool_json('_c903_scan_viewer_改前.json')
    mp = tool_json('_c903_map_改前.json')
    old = tool_json('_c885_viewer_pages.json')
    words = None
    src885 = rd(os.path.join(TOOLS, '_c885_viewer_pages.py'))
    for n in ast.parse(src885).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'WRITE_WORDS':
            words = ast.literal_eval(n.value)
    rows = {r['route']: r for r in pre['rows']}
    got = []
    for rt, t in FOUR:
        hit = [c for c in (rows.get(rt, {}).get('clk') or []) if t in (c.get('txt') or '')]
        # 舊尺 = 動詞表 ∧ 選擇器(_c885 JS_WORDS 原文:button,a,[role=button],.btn,.dgr,input[type=button],input[type=submit])
        sel_ok = any((c.get('tag') in ('button', 'a')) or re.search(r'(^|\s)(btn|dgr)(\s|$)', c.get('cls') or '') for c in hit)
        oldhit = sel_ok and any(w in t for w in words)
        got.append({'頁': rt, '那一顆': t, '新尺(尺二)量到': len(hit), '舊尺選擇器選得到': sel_ok, '舊動詞表字面命中': any(w in t for w in words),
                    '舊尺命中(兩者都要)': oldhit, 'tag': hit[0].get('tag') if hit else None, 'cls': hit[0].get('cls') if hit else None})
    subs.append(('一① 那四顆(五鈕)逐顆:新尺量得到 4 之 4 + 對照組舊動詞表尺命中 0(_c903_scan_viewer_改前.json / _c885 WRITE_WORDS 原樣)',
                 ok(all(g['新尺(尺二)量到'] for g in got) and not any(g['舊尺命中(兩者都要)'] for g in got)), json.dumps(got, ensure_ascii=False)))
    o_tot = sum(r.get('words') or 0 for r in old['rows'])
    o_listed = sum(len(r.get('word_list') or []) for r in old['rows'])
    n_tot = sum(r.get('clk_n') or 0 for r in pre['rows'])
    miss = []
    for r in old['rows']:
        new_txt = [(c.get('txt') or '') for c in (rows.get(r['route'], {}).get('clk') or [])]
        for w in r.get('word_list') or []:
            if not any(w[:28] in t or t[:28] in w for t in new_txt if t):
                miss.append((r['route'], w))
    subs.append(('一② 同一份 23 頁母體上兩把尺各一次:32 與 159 + 32 顆逐顆是 159 顆的子集', ok(o_tot == 32 and n_tot == 159 and not miss and old.get('muti_pages_scanned') == pre.get('muti_pages_scanned') == 23),
                 '舊尺(_c885_viewer_pages.json words 欄合計)%d 顆、新尺(_c903_scan_viewer_改前.json)%d 顆;母體 %s / %s 頁;舊尺落檔逐顆列出的 %d 顆(/models 只列不重複的 8 種字面)逐顆在新尺裡找不到的 %s' %
                 (o_tot, n_tot, old.get('muti_pages_scanned'), pre.get('muti_pages_scanned'), o_listed, miss)))
    three = [r['route'] for r in pre['rows'] if r.get('fill') is not None and not all(k in r for k in ('fill_n', 'froz_n', 'clk_n'))]
    subs.append(('一③ 三把尺的定義逐條照節內三行量,三個數字一起落檔', ok(not three and pre['rows']),
                 '改前落檔 %d 頁,缺三個數字其中之一的頁 %s;JS 定義:尺一扣 hidden/search、尺二 onclick 或 button/label/[role=button]、尺一b disabled/readOnly(_c903_viewer_scan.py JS 原文)' % (len(pre['rows']), three)))
    src903 = rd(os.path.join(TOOLS, '_c903_viewer_scan.py'))
    cjk_lists = []
    t903 = ast.parse(src903)
    fmt_args = {id(n.right) for n in ast.walk(t903) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and isinstance(n.left, ast.Constant) and isinstance(n.left.value, str)}
    for n in ast.walk(t903):
        if id(n) in fmt_args:
            continue                   # print 表頭的 % 格式化參數,不是比對用的清單
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            ss = [e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if len(ss) >= 3 and any(re.search(r'[\u4e00-\u9fff]', s) for s in ss):
                cjk_lists.append(ss[:5])
    js = next(n.value.value for n in ast.parse(src903).body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'JS')
    js_code = re.sub(r'//[^\n]*', '', js)
    subs.append(('一④ 工具 _c903_viewer_scan.py 沒有寫死母體(動詞表 / 關鍵字清單)', ok(not cjk_lists and not re.search(r'[\u4e00-\u9fff]', js_code)),
                 '中文字串清單 %d 個 %s;JS(去註解)裡中文字 %d 個' % (len(cjk_lists), cjk_lists, len(re.findall(r'[\u4e00-\u9fff]', js_code)))))
    br = {'寫入類': 0, '帶出類': 0, '另一件事': 0, '不擋/沒打端點': 0}
    for p in mp['頁']:
        for rec in p.get('缺陷') or []:
            for b in rec.get('擋read_only的') or []:
                br['寫入類' if '寫入類' in b else '帶出類'] += 1
        for rec in (p.get('該看得見') or []) + (p.get('沒打端點') or []):
            if rec.get('讀被擋的(另一件事,只記不修)'):
                br['另一件事'] += 1
            else:
                br['不擋/沒打端點'] += 1
        for rec in p.get('缺陷') or []:
            if rec.get('讀被擋的(另一件事,只記不修)'):
                br['另一件事'] += 1
    subs.append(('二① 四條分支逐條都要有命中(_c903_map_改前.json,那把尺那一刻的輸出)', ok(all(v > 0 for v in br.values())),
                 '%s;命中 0 的分支 %s' % (br, [k for k, v in br.items() if not v])))
    app = prod('flask_backend/app.py')
    KW = ['send_file', 'as_attachment', 'Content-Disposition', 'spreadsheetml']
    kwhit = {k: [r['def'] for r in app_routes() if k in r['body']][:6] for k in KW}
    a_rows = a_table()
    carry = []
    for rw in a_rows:
        if rw['kind'].startswith('★帶出') or '帶出' in rw['kind']:
            r = route_of(rw['path'], rw['method'])
            carry.append((rw['no'], rw['path'], bool(r and any(k in r['body'] for k in KW))))
    subs.append(('二② 四個關鍵字逐個至少命中一支 + 帶出類那幾顆逐顆命中其中之一', ok(all(kwhit.values()) and carry and all(c[2] for c in carry)),
                 '關鍵字命中的函式 %s;帶出類 %s' % (kwhit, carry)))
    refresh_in_a = [rw['no'] for rw in a_rows if '重新整理' in rw['item']]
    twostep = []
    for p in mp['頁']:
        for rec in p.get('沒打端點') or []:
            if not classified(rec, a_rows, rows.get(p['route'], {}).get('froz')):
                twostep.append((p['route'], rec.get('txt'), (rec.get('onclick') or '')[:30]))
    n2 = sum(len(p.get('沒打端點') or []) for p in mp['頁'])
    subs.append(('二③ ㈠【↻ 重新整理】不在缺陷表上 ㈡【沒打端點】那一組逐顆在【四】表上有人裁過', ok(not refresh_in_a and not twostep),
                 '缺陷表上含「重新整理」的列 %s;改前【沒打端點】%d 顆,A / B 表上找不到裁定的 %d 顆 %s' % (refresh_in_a, n2, len(twostep), twostep[:12])))
    mism = []
    for rw in a_rows:
        if not rw['path']:
            continue
        r = route_of(rw['path'], rw['method'])
        if not r or rw['gate'] not in r['gates']:
            mism.append((rw['no'], rw['method'], rw['path'], rw['gate'], r['gates'] if r else '找不到 route'))
    il = prod('ie_list.html')
    pre_ok = bool(re.search(r'function\s+applyRoleUI\s*\(', il)) and all(k in il for k in ('F-013', 'U22', 'C-040'))
    subs.append(('二④ 本節沒有一個數字是中樞訂的(逐條指回 app.py 某一支的閘)+ 前例 ie_list.html applyRoleUI() 撈得到(F-013② + U22 + C-040)', ok(not mism and pre_ok),
                 'A 表端點閘對不上 app.py 的 %d 列 %s;applyRoleUI 與三個代號 %s' % (len(mism), mism, {k: (k in il) for k in ('applyRoleUI', 'F-013', 'U22', 'C-040')})))
    S = need('b08_scan.json')
    vA, ctlA = {}, {}
    for role, store in (('viewer', vA), ('manager', ctlA), ('editor', ctlA)):
        for r in S['各角色'][role]['rows']:
            for no, a in (r.get('A') or {}).items():
                if role == 'viewer' or a['n'] > store.get(int(no), {}).get('n', 0):
                    store[int(no)] = dict(a, role=role)
    jia = [rw for rw in a_rows if not rw['乙']]
    yi = [rw for rw in a_rows if rw['乙']]
    j_bad = [rw['no'] for rw in jia if vA.get(rw['no'], {}).get('n') != 0]
    j_ctl0 = [rw['no'] for rw in jia if not ctlA.get(rw['no'], {}).get('n')]
    subs.append(('三① 甲【功能入口】⇒ 節點數 0(DOM 裡在不在,不是打 API 回 403)', ok(not j_bad and not j_ctl0),
                 '甲 %d 列;viewer 節點數不是 0 的 %s;對照組(manager / editor)節點數 0 的 %s(尺沒死)' % (len(jia), j_bad, j_ctl0)))
    ydet = {}
    for rw in yi:
        v, c = vA.get(rw['no'], {}), ctlA.get(rw['no'], {})
        ydet[rw['no']] = {'viewer 尺一': v.get('fill'), 'viewer 尺一b': v.get('froz'), '對照組(%s)尺一' % c.get('role'): c.get('fill'),
                          '值逐格相同': (v.get('vals') == c.get('vals')), 'viewer 有值的格': v.get('frozVal'), '對照組有值的格': sum(1 for x in c.get('vals') or [] if x)}
    y_ok = all(d['viewer 尺一'] == 0 and d['viewer 尺一b'] and d['值逐格相同'] for d in ydet.values())
    subs.append(('三② 乙【資料格】⇒ 尺一歸 0 且 尺一b 等量 +N + 值看得見(真畫面讀得到原本的值)', ok(y_ok),
                 '%s(★「等量」以同一頁編輯角色的格數當 N:今天 /models 96 顆 Model × 3 = 288,不是表上的 12;值以前 40 格逐格比)' % json.dumps(ydet, ensure_ascii=False)))
    s = flat(spec())
    b84 = flat(B4.sec('8-4') or '')
    q1 = ('零可改入口' in b84 and '連黃底也不能填' in b84)
    q2 = '【不能填】是【填不進去】,不是【看不到】' in s
    subs.append(('三③ 依據兩句逐句撈得到:8-4【viewer…只查,零可改入口,連黃底也不能填】+ 本節【不能填】是【填不進去】 ⇒ 2 之 2', ok(q1 and q2),
                 '8-4 那一句 %s;本節那一句 %s' % (q1, q2)))
    c884, para = [], []
    for p in glob.glob(os.path.join(DC, '3_過程', '_SESSIONS', 'SESSION_202609*RUN2*.md')) + glob.glob(os.path.join(HIST, '*884*')):
        t = flat(rd(p))
        if re.search(r'C-884(?!\d)', t) and re.search(r'/ie-edit[^\n]{0,20}可改的格子\s*0', t):
            c884.append(os.path.basename(p))
        if re.search(r'C-884 實得【逐格唯讀', t):
            para.append(os.path.basename(p))
    subs.append(('三④ C-884 那份實得撈得到(viewer 那一頁【逐格唯讀,可改的格子 0】,而值看得見)⇒ 1 之 1', ok(bool(c884)),
                 'C-884 那一圈的落檔裡【/ie-edit 上可改的格子 0】撈到 %s;「逐格唯讀」四個字是後來 C-903 轉述時寫的(%s),C-884 原文沒有這四個字' % (c884, para)))
    tot_er = sum(rw['n'] for rw in a_rows if rw['ruler'] == '二')
    subs.append(('四① A 表 35 列逐列按處置量 + ×倍數合計 = 64 顆(兩個口徑)', ok(len(a_rows) == 35 and not j_bad and y_ok and tot_er == 64),
                 '表上 %d 列;甲列 viewer 節點數不是 0 的 %s;乙列(第 %s 列)%s;表上【尺二】列 ×倍數合計 %d(★64 = 尺二那幾列;今天的倍數隨資料:manager /models 每顆 ×96)' %
                 (len(a_rows), j_bad, [rw['no'] for rw in yi], '合' if y_ok else '不合', tot_er)))
    moved = []
    pre_v = {r['route']: r for r in pre['rows']}
    now_v = {r['route']: r for r in S['各角色']['viewer']['rows']}
    for rt, r0 in pre_v.items():
        r1 = now_v.get(rt)
        if not r0.get('clk') and not r0.get('fill'):
            continue
        def kk(x):
            # 鍵:onclick 原文 > id > 字面(字面裡帶資料數字的,例【1. 匯入 DS-04 已鎖定 4 筆訂單】,每天會變,不拿它當鍵)
            return ('oc', x.get('onclick')) if x.get('onclick') else (('id', x.get('id')) if x.get('id') else ('txt', re.sub(r'\d+', '#', x.get('txt') or '')))
        for c in r0.get('clk') or []:
            if classified(c, a_rows) == 'B':
                if not r1 or not any(kk(x) == kk(c) for x in r1.get('clk') or []):
                    moved.append((rt, c.get('txt') or c.get('id'), (c.get('onclick') or '')[:30], '改前在、今天 viewer 看不見'))
        for f in r0.get('fill') or []:
            if classified(f, a_rows) == 'B' and (not r1 or f not in (r1.get('fill') or []) + (r1.get('froz') or [])):
                moved.append((rt, f, '改前可填、今天不在'))
    subs.append(('四② B 表那幾類逐個現查:節點數與唯讀狀態刀前 = 刀後 ⇒ 0 個被動到', ok(not moved),
                 '改前(_c903_scan_viewer_改前.json)viewer 看得見的 B 類入口,今天(沙盒 HEAD)不在 / 狀態變了的 %d 個 %s' % (len(moved), moved[:15])))
    n_pages = len([r for r in pre['rows'] if r.get('fill') is not None])
    n_clk = sum(r.get('clk_n') or 0 for r in pre['rows'])
    n_fill = sum(r.get('fill_n') or 0 for r in pre['rows'])
    subs.append(('四③ 母體三個數字(22 頁 · 159 顆 · 51 格)與落檔 _c903_map_改前.json 逐格相同', ok((n_pages, n_clk, n_fill) == (22, 159, 51) and len(mp['頁']) == 22),
                 '改前掃描落檔 %d 頁 / %d 顆 / %d 格;map 頁數 %d(★今天重量的母體 %d 頁,不拿來比)' % (n_pages, n_clk, n_fill, len(mp['頁']), S['母體頁數'])))
    subs.append(('四④ A 表每一列【端點與它自己的閘】逐列回 app.py 複驗', ok(not mism),
                 '對不上的 %d 列:%s' % (len(mism), mism)))
    per = {}
    for r in S['各角色']['viewer']['rows']:
        if r.get('A') is not None:
            hid = sum(1 for no, a in r['A'].items() if a['n'] == 0)
            rem = sum(sum(v.values()) for v in (r.get('B') or {}).values())
            per[r['route']] = {'藏掉的(A 列節點 0)': hid, '還在的(B 類節點)': rem, 'B 各類': {k: v for k, v in (r.get('B') or {}).items() if v}}
    subs.append(('四⑤ 對照組:那 6 頁上 B 表那幾類仍量得到,同一頁【藏掉的】與【還在的】兩個數字一起寫', ok(len(per) == 6 and all(v['還在的(B 類節點)'] > 0 for v in per.values())),
                 json.dumps(per, ensure_ascii=False)[:1500]))
    eo = gate_for('/api/eolr-settings', 'GET')
    ab = gate_for('/api/ie/assignments_by_user', 'GET')
    KWf = lambda r: [k for k in KW if r and k in r['body']]
    vh = {x.get('path'): x for x in []}
    two = {'GET /api/eolr-settings': {'閘': eo['gates'] if eo else None, '交檔案關鍵字': KWf(eo)},
           'GET /api/ie/assignments_by_user': {'閘': ab['gates'] if ab else None, '交檔案關鍵字': KWf(ab)}}
    subs.append(('五① 那 2 支逐支現查仍然是【GET 掛 manager 而不交檔案】⇒ viewer 打下去 403 + 交檔案關鍵字 0 ⇒ 2 之 2',
                 ok(all(v['閘'] and '_require_manager' in v['閘'] and not v['交檔案關鍵字'] for v in two.values())),
                 '%s(★GET /api/eolr-settings 現在一道閘都沒有)' % json.dumps(two, ensure_ascii=False)))
    B = need('b08_backup_main.json')
    vb = B['各角色']['viewer']['㈠ 開頁']
    blk = ('備份狀態' in vb['h2'] and '還原' in vb['h2'])
    err = ('你沒有權限' in (vb.get('alert') or '') and '你沒有權限' in (vb.get('tbodyText') or ''))
    subs.append(('五② /backup-admin【備份狀態】與【還原清單】兩個區塊 viewer 仍看得見(內容是 403 的錯誤字)⇒ 兩格都量', ok(blk and err),
                 '區塊標題 %s;備份狀態區內容「%s」;還原清單內容「%s」' % (vb['h2'], vb.get('alert'), vb.get('tbodyText'))))
    g117, g106 = gap_section('G-117'), gap_section('G-106') or ''
    subs.append(('五③ 07_GAP 上 G-117 撈得到 ⇒ 1 之 1;而那兩件不在 G-106 那一條裡', ok(bool(g117) and '/api/eolr-settings' not in g106 and 'assignments_by_user' not in g106),
                 'G-117 %s;G-106 段內提到 /api/eolr-settings %s、assignments_by_user %s' % (bool(g117), '/api/eolr-settings' in g106, 'assignments_by_user' in g106)))
    subs.append(('五④ 分母(小項總數)0 位元(收工那一刻)', X, 'C-903 收工那一刻的分母落檔沒有指名是哪一份、版本線上也沒有那一刻的分母快照 ⇒ %s' % WHY_X_MOMENT))
    eo_body = eo['body'] if eo else ''
    subs.append(('五⑤ 這兩件動手之前要先有中樞裁 ⇒ 本節不得被讀成【可以順手修掉】', ok(bool(eo) and '_require_manager' in eo['gates']),
                 'GET /api/eolr-settings 現行函式 %d 行、閘 %s、函式內 C 號 / 裁定註記 %s;07_GAP G-117 標題「%s」(沒有【收掉】字樣 = %s)' %
                 (eo_body.count('\n') + 1, eo['gates'] if eo else None, re.findall(r'C-\d+', eo_body), (g117 or '').split('\n')[0][:80], '收掉' not in (g117 or '').split('\n')[0])))
    return subs, ''


# ───────────────── 108 · 15-6a-2-b ─────────────────
def entry_map_on(clk, route, tag):
    """C-903 那支 _c903_entry_map.py 原樣跑(只讀;它讀 D:\\smartpn-mp-model-wt 的 app.py / html),母體是本批量到的那一頁。"""
    scan = {'user': tag, 'rows': [{'route': route, 'clk': clk, 'fill': [], 'fill_n': 0}]}
    sp = os.path.join(BOX, 'b08_em_%s_scan.json' % tag)
    op = os.path.join(BOX, 'b08_em_%s_map.json' % tag)
    io.open(sp, 'w', encoding='utf-8').write(json.dumps(scan, ensure_ascii=False))
    r = subprocess.run([sys.executable, os.path.join(TOOLS, '_c903_entry_map.py'), sp, op], capture_output=True, encoding='utf-8', errors='replace')
    return (json.load(io.open(op, encoding='utf-8')) if os.path.exists(op) else None), r.returncode, (r.stdout + r.stderr)[-300:]


def seg03():
    subs = []
    B = need('b08_backup_main.json')
    NG = need('b08_backup_NOGATE.json')
    FK = need('b08_backup_FAKE.json')
    LO = need('b08_backup_LISTOPEN.json')
    A = need('b08_ahttp.json')
    mclk = NG['各角色']['manager']['c903 三把尺(開頁)']['clk']
    em, rc, tail = entry_map_on(mclk, '/backup-admin', 'NOGATE_manager')
    hits = [x for p in (em or {}).get('頁', []) for x in p.get('缺陷', []) if (x.get('txt') or '') == '還原這份']
    subs.append(('一① 拿 15-6a-2-a 那把尺二對 manager 跑一次 ⇒ 命中 0 顆(命中 > 0 ⇒ 本節前提垮了)', ok(em is not None and not hits),
                 '母體:NOGATE 樹(還原鈕角色閘拿掉 = C-971 改前那一刻的形狀)manager 開 /backup-admin 量到【還原這份】%d 顆;_c903_entry_map.py rc=%s;尺二判成缺陷的【還原這份】%d 顆,理由 %s' %
                 (sum(1 for c in mclk if (c.get('txt') or '') == '還原這份'), rc, len(hits), hits[0]['擋read_only的'] if hits else None)))
    h = B['HTTP']
    subs.append(('一② _require_admin 真的擋 manager(manager 打一次 403)+ read_only 也擋(對照)', ok(h['manager']['POST /api/backup/restore'] == 403 and h['viewer']['POST /api/backup/restore'] == 403),
                 'POST /api/backup/restore:manager %s / viewer %s / editor %s / admin %s(admin 打不存在的檔名 ⇒ 400)' % tuple(h[r]['POST /api/backup/restore'] for r in ('manager', 'viewer', 'editor', 'admin'))))
    c971 = [p for p in glob.glob(os.path.join(TOOLS, '*971*')) + glob.glob(os.path.join(HIST, '*971*')) if not p.endswith('.py')]
    subs.append(('一③ C-971 改前那份落檔在,而且 31 逐格相同', X if not c971 else P,
                 '3_過程\\工具 與 9_歸檔\\歷史實得_C編號 底下帶 971 的非 .py 落檔 %s ⇒ %s' % ([os.path.basename(p) for p in c971], '判準指向的落檔查不到' if not c971 else '在')))
    cl = rd(os.path.join(DC, '3_過程', '08_CHANGE_LOG.md'))
    arcs = {os.path.basename(p): rd(p) for p in glob.glob(os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG*.md'))}
    where = {k: (len(re.findall(r'C-971(?!\d)', v)), len(re.findall(r'C-1215(?!\d)', v))) for k, v in dict(arcs, 現行=cl).items()}
    has971 = any(v[0] for v in where.values())
    subs.append(('一④ 本節落地那一刀早於碼那一刀(C-971):兩個 C 號在 08_CHANGE_LOG 上的先後對得上', X if not has971 else P,
                 '08_CHANGE_LOG(現行 + 封存)各檔(C-971 處數, C-1215 處數)= %s ⇒ C-971 不在任何一份 08_CHANGE_LOG 上,先後比不了(判準指向的東西查不到)' % where))
    adm = [r for r in app_routes() if '_require_admin' in r['gates']]
    ND = A['節點數']
    restore_n = {r: B['各角色'][r]['㈠ 開頁']['dom'] for r in ('viewer', 'editor', 'manager')}
    rc_n = {r: ND[r]['/ie']['nodes']['btn-recalc-cutting']['n'] for r in ('viewer', 'editor', 'manager')}
    ag_n = {r: {k: ND[r]['/agent-log']['nodes'][k]['n'] for k in ('q', 'ask')} for r in ('viewer', 'editor', 'manager')}
    named = {'/api/backup/restore【還原這份】': restore_n, '/admin/recalc-cutting【裁斷重算】#btn-recalc-cutting': rc_n,
             '/api/agent/query /agent-log #q #ask': ag_n, '/api/recalc/cutting/* 四支(那一頁本身非 admin 403)': {r: B['recalc 頁'][r]['節點數(button)'] for r in ('viewer', 'editor', 'manager')}}
    nz = [k for k, v in named.items() if any((x if isinstance(x, int) else sum(x.values())) for x in v.values())]
    subs.append(('二① 機械讀 app.py 掛 _require_admin 的逐支撈出來 ⇒ 那幾顆入口逐顆現查 ⇒ 非 admin 節點數 0(逐顆點名)', ok(not nz),
                 '掛 _require_admin 的 %d 支 %s;逐顆非 admin 節點數 %s;不是 0 的 %s' % (len(adm), [r['path'] for r in adm], json.dumps(named, ensure_ascii=False), nz)))
    a_eps = {(rw['method'], rw['path']) for rw in a_table() if rw['path']}
    inter = [r['path'] for r in adm if any(norm_path(r['path']) == norm_path(p) for m, p in a_eps)]
    subs.append(('二② 本節命中的那幾顆與 15-6a-2-a 那張 64 顆的表交集 0', ok(not inter), '交集 %s' % inter))
    subs.append(('三① 母體重證:重跑一次枚舉(app.py 的 _require_admin)⇒ 實得支數 = 6', ok(len(adm) == 6),
                 '實得 %d 支 %s(多出來的不得直接補進表裡;要開 07_GAP)' % (len(adm), [(r['path'], r['methods']) for r in adm])))
    jia = len(named)
    subs.append(('二③ 甲 = 全部命中數;乙(資料格)= 0', ok(jia > 0),
                 '甲(功能入口)%d 處 %s;乙(資料格)0 處(那幾支的入口是鈕 / 連結 / 送出框,沒有一格裝著既有的值)' % (jia, list(named))))
    ii = prod('ie_interface.html')
    lit_a = ('if (CURRENT_USER.role === "admin")' in ii, 'rcBtn.style.display = "inline-block"' in ii)
    lit_b = ("if (CURRENT_USER.role === 'admin')" in ii, "rcBtn.style.display = 'inline-block'" in ii)
    subs.append(('二④ 本節沒有新訂門檻(逐條指回 app.py 的閘)+ 前例那一行按字面撈得到(驗收欄逐字:雙引號 "admin" / "inline-block")', ok(all(lit_a)),
                 '驗收欄那兩段字面(雙引號)%s;同一句單引號寫法 %s(產品碼是單引號;節內【二】那一段也寫單引號)' % (lit_a, lit_b)))
    m0 = B['各角色']['manager']['㈠ 開頁']['dom']
    a0 = B['各角色']['admin']['㈠ 開頁']['dom']
    subs.append(('三② 第 1 列:manager【還原這份】節點數 = 0 + 對照組 admin 節點數 = 31(該看到的角色仍看得到)', ok(m0 == 0 and a0 > 0),
                 'manager %d / admin %d(★31 是 C-971 那一刻站上的備份份數;沙盒今天預造 3 份 + 自己按 1 份 ⇒ 4,以 > 0 判)' % (m0, a0)))
    has_l711 = lit_b[0] and lit_b[1]
    subs.append(('三③ 第 2 列:產品自己用 role === admin 藏的那一行現 grep 在不在(1 之 1)+ 本刀對它 0 位元', X if has_l711 else F,
                 '那一行 %s;本刀(C-971)前後 ie_interface.html 沒有快照(產品 git 那段沒有逐刀 commit、_待Jim刪除 沒有 C971 的 ie_interface.html)⇒ 0 位元那一半 %s' % (has_l711, WHY_X_MOMENT)))
    rcp = {r: h[r]['GET /admin/recalc-cutting'] for r in ('viewer', 'editor', 'manager')}
    subs.append(('三④ 第 3~6 列:非 admin 打 /admin/recalc-cutting ⇒ 403/404/405 之內(不拿它頂替入口節點數 0)', ok(all(v in (403, 404, 405) for v in rcp.values())), '%s' % rcp))
    nm = NG['各角色']['manager']['㈠ 開頁']['dom']
    subs.append(('三⑤ 對照組:把第 1 列那一顆的角色閘抽掉 ⇒ manager 節點數必須從 0 翻成 31 ⇒ 那一列翻不合', ok(NG.get('破壞下成功') and nm > 0 and m0 == 0),
                 '破壞 %s;manager 節點數 %d → %d(★31 → 以 > 0 判,同 三②)' % (NG.get('red'), m0, nm)))
    mt = B['各角色']['manager']
    t3 = [mt['㈠ 開頁']['dom'], mt['㈡ 立即備份完']['dom'], mt['㈢ 重畫(loadList)']['dom']]
    subs.append(('四① 時機:開頁 / 按立即備份完 / 還原完 三趟節點數都要是 0', ok(t3 == [0, 0, 0]),
                 'manager 三趟 %s(★manager 按不了還原 ⇒ 第 ㈢ 趟用頁上同一支 loadList() 再畫一次,= 還原完那一次重畫)' % t3))
    fm = FK['各角色']['manager']
    f3 = [fm['㈠ 開頁']['dom'], fm.get('㈡ 立即備份完', {}).get('dom'), fm.get('㈢ 重畫(loadList)', {}).get('dom')]
    subs.append(('四② 應翻紅那一案就是那個假解法本身(只往 apply() 的 drop 名單加 selector)⇒ 第 ㈡/㈢ 趟必須翻不合', ok(FK.get('破壞下成功') and (f3[1] or 0) > 0 and (f3[2] or 0) > 0),
                 '破壞 %s;manager 三趟 %s(第 ㈠ 趟 %s —— 規格預測【印綠】)' % ([r.get('錨') for r in FK.get('red') or []], f3, '綠' if f3[0] == 0 else '也紅')))
    drop = fm['㈠ 開頁'].get('drop')
    subs.append(('四③ 第一次載入時 apply() 的 drop 對那個 selector 命中 0 顆(安靜的機械證)', ok(drop == 0),
                 'FAKE 樹 apply() 回傳(manager 開頁那一次)= %s' % drop))
    ROLE_RE = re.compile(r"""(?:\.role\s*===?\s*['"](?:admin|manager|data_entry|read_only)['"]|\[\s*['"](?:admin|manager)['"][^\]]*\]\.includes\(\s*\w+\.role)""")
    own = {}
    for p in sorted(glob.glob(os.path.join(ROOT, '*.html'))) + [os.path.join(ROOT, 'atlas_i18n.js')]:
        n = len(ROLE_RE.findall(rd(p)))
        if n:
            own[os.path.basename(p)] = n
    subs.append(('四④ 門檻統一由 AtlasRoleUI 出:各頁自己再寫一份角色判斷的支數 = 0(機械枚舉)', ok(not own),
                 '產品樹根目錄各頁(atlas_roleui.js 本身不算)自己寫角色比較(.role === "x" / ["admin","manager"].includes(x.role))的 %d 支:%s' % (len(own), own)))
    at = B['各角色']['admin']
    a3 = [at['㈠ 開頁']['dom'], at['㈡ 立即備份完']['dom'], at.get('㈢ 還原完', {}).get('dom')]
    subs.append(('四⑤ 對照組:admin 三趟節點數都 >= 1', ok(all((x or 0) >= 1 for x in a3)), 'admin 三趟 %s' % a3))
    mo = mt['㈠ 開頁']
    subs.append(('N1 manager /backup-admin ⇒ 還原鈕在 DOM 0 顆且看得見 0 顆', ok(mo['dom'] == 0 and mo['vis'] == 0), 'DOM %d / 看得見 %d' % (mo['dom'], mo['vis'])))
    ao = at['㈠ 開頁']
    subs.append(('N2 對照組 admin 同一頁 ⇒ 看得見 > 0 顆且第一顆文逐字「還原這份」', ok(ao['vis'] > 0 and ao['first'] == '還原這份'), '看得見 %d / 第一顆 %r' % (ao['vis'], ao['first'])))
    subs.append(('N3 manager 仍看得到備份清單本身(列數 = admin 那一邊)', ok(mt['㈢ 重畫(loadList)']['rows'] == ao['rows'] and ao['rows'] > 0),
                 'manager(按完立即備份、重畫後)%s 列 / admin(緊接著開頁)%s 列' % (mt['㈢ 重畫(loadList)']['rows'], ao['rows'])))
    subs.append(('N4 重畫一次(loadList())之後 manager 仍 0/0', ok(mt['㈢ 重畫(loadList)']['dom'] == 0 and mt['㈢ 重畫(loadList)']['vis'] == 0),
                 'DOM %d / 看得見 %d' % (mt['㈢ 重畫(loadList)']['dom'], mt['㈢ 重畫(loadList)']['vis'])))
    subs.append(('N5 manager 直呼 POST /api/backup/restore ⇒ 403', ok(h['manager']['POST /api/backup/restore'] == 403), '%s' % h['manager']['POST /api/backup/restore']))
    dm = h['manager'].get('直呼前後 A/B(C-971 口徑)') or {}
    dmd, dml = split_log(dm)
    subs.append(('N6 A 資料表逐張 / B 計數器逐項兩條各自不同 0', ok(dm and not dmd['A'] and not dmd['B']),
                 'manager 直呼前後(C-971 量表 全表列數() / 計數器() 同一寫法):資料表 %s;日誌表 %s(那一發被擋的還原嘗試記了一列 activity_log)' % (dmd, dml)))
    js = prod('atlas_roleui.js')
    ba = prod('backup_admin.html')
    ll = B4.func_body(ba, 'loadList') or ''
    n7 = ('canAdmin' in js and 'spec.admin' in js, 'AtlasRoleUI.canAdmin()' in ll)
    subs.append(('N7 碼層:atlas_roleui.js 有 canAdmin 與 spec.admin;backup_admin.html loadList() 那一段自己問角色', ok(all(n7)), '%s' % (n7,)))
    rs = at.get('還原前後 A/B(C-971 口徑)') or {}
    rsd, rsl = split_log(rs)
    subs.append(('N8 admin 按得動:立即備份 → 還原那一份 ⇒ 200 + A/B 兩條各自不同 0', ok(at.get('還原 HTTP') == 200 and '還原完成' in (at.get('resMsg') or '') and rs and not rsd['A'] and not rsd['B']),
                 '還原 HTTP %s;畫面 %r;資料表 A/B %s;日誌表 %s(還原蓋回備份那一刻的日誌,前後差 1 列);逐表內容 sha 不同的表 %s' % (at.get('還原 HTTP'), (at.get('resMsg') or '')[:60], rsd, rsl, at.get('還原前後逐表不同'))))
    subs.append(('六① 第 1 條:㈠ 非 admin 打那一頁 403/404/405 ㈡ 那 4 顆入口節點數,兩格各自落檔', ok(all(v in (403, 404, 405) for v in rcp.values())),
                 '㈠ %s;㈡ %s(admin 對照 %s 顆:%s)' % (rcp, {r: B['recalc 頁'][r]['節點數(button)'] for r in ('viewer', 'editor', 'manager')},
                                                     B['recalc 頁']['admin']['節點數(button)'], B['recalc 頁']['admin']['fetch 那 4 支的入口(含 onclick 的元素)'])))
    lo = {r: LO['各角色'][r]['㈠ 開頁']['dom'] for r in ('viewer', 'editor')}
    lo_list = {r: LO['HTTP'][r]['GET /api/backup/list'] for r in ('viewer', 'editor')}
    g153 = gap_section('G-153')
    subs.append(('六② 第 2 條:把清單那一支權限放開(只放清單)⇒ viewer / editor 會看到 > 0 顆(證明那個 0 不是角色閘做到的)+ G-153 仍在 07_GAP',
                 ok(LO.get('破壞下成功') and all(v > 0 for v in lo.values()) and g153),
                 '放開後清單 HTTP %s;還原鈕節點數 %s(★0 = 現在是角色閘 AtlasRoleUI.canAdmin() 做到的,條文那一句已過期);G-153 %s' % (lo_list, lo, bool(g153))))
    vb = B['各角色']['viewer']['㈠ 開頁']
    subs.append(('六③ 第 3 條:/backup-admin 那兩個區塊 viewer 仍看得見(內文含錯誤字)+ G-117 仍在清單上', ok('備份狀態' in vb['h2'] and '你沒有權限' in (vb.get('alert') or '') and gap_section('G-117')),
                 '區塊 %s;內文 %r / %r' % (vb['h2'], vb.get('alert'), vb.get('tbodyText'))))
    exp = all(v == 0 for v in lo.values())
    g153_txt = g153 or ''
    noted = bool(re.search(r'過期|已被.{0,10}收|C-971.{0,40}(順帶|角色閘)', flat(g153_txt)))
    subs.append(('六④ 若現查已經被別的 C 號收掉了 ⇒ 據實記【本節那一句已過期】並開 07_GAP', ok(not exp or noted),
                 '第 2 條那一句現查 %s;07_GAP G-153 段裡記了【已過期 / 改由角色閘】%s' % ('已過期(放開清單後仍 0 顆)' if exp else '仍成立', noted)))
    return subs, ''


# ───────────────── 109 · 15-6a-2-c ─────────────────
def stage_roles(d, k='L'):
    return {r: d['各角色'][r][k] for r in d['各角色'] if k in d['各角色'][r]}


def seg04():
    subs = []
    s = flat(spec())
    j1 = flat(B4.sec('15-6') or '')
    c1 = ('入口節點數 = 0' in j1 or '入口節點數 0' in j1)
    c2 = '甲【功能入口】(鈕 / 兩段式入口 / 新增用的空白輸入格)⇒ 節點數 0' in s or '甲【功能入口】(鈕 / 兩段式入口 / 新增用空白格)⇒ 節點數 0' in s
    c3 = '入口節點數 0 / 直呼 API 403-405-409 / 回頭查 DB 沒改' in s
    y1 = bool(re.search(r'❌ 的定義 = 【?畫面上看不到】?[,，]不是點了被擋', j1))     # 15-6 現檔那一行是【畫面上看不到】帶括號
    ime = prod('ie_model_edit.html')
    y2 = bool(re.search(r'F-013②[^\n]{0,40}F-015②|F-013②／F-015②', ime)) and '畫面上看不到' in ime
    subs.append(('① 甲那一叢逐處撈得到 3 之 3;乙那一叢逐處撈得到 2 之 2', ok(c1 and c2 and c3 and y1 and y2),
                 '甲:15-6【入口節點數 = 0】%s · 15-6a-2-a【三】甲那一行 %s · Jim 09-06 20:05 第 12 項 %s;乙:15-6【看不到,不是點了被擋】%s · ie_model_edit.html 引 F-013②/F-015② 那段註解 %s' % (c1, c2, c3, y1, y2)))
    D = need('b08_stage_main.json')
    R = stage_roles(D)
    pair = {r: R[r]['nodes'].get('btn-submit-review') for r in R}
    one_none = [(r, i, x['display']) for r in R for i, x in R[r]['nodes'].items() if x and x['n'] == 1 and not x['vis'] and x.get('display') == 'none']
    subs.append(('② 打架那一句本身要機械量:同一顆元素同時取節點數與可見性 ⇒ display:none 那一顆【節點數 1 · 可見 False】', ok(bool(one_none)),
                 '四角色 × 7 顆裡同時是【節點數 1 · 可見 False · display:none】的 %s(過乙、不過甲);#btn-submit-review 各角色(節點數, 可見, display)%s' % (one_none, {r: (x['n'], x['vis'], x['display']) if x else None for r, x in pair.items()})))
    subs.append(('③ 不得只量一個數字(節點數與可見性兩個都量)', ok(all(x is not None and 'n' in x and 'vis' in x for x in pair.values())),
                 '每一格都同時落了節點數與可見性(四角色 × 7 顆,stage 落檔 nodes 欄)'))
    src = flat(spec())
    sec_c = between(src, '15-6a-2-c 【❌ 的定義】裁定', '15-6a-2-d ')
    decided = '裁:以【甲】為準' in sec_c
    subs.append(('④ 處置那一半不在本節(只到判出它是哪一種為止;那一節仍未裁 ⇒ 據實寫仍未裁)', ok(decided),
                 '15-6a-2-c【二】裁定那一段在檔上 %s(以【甲】為準 —— 裁定已落在同一節【二】,不是【仍未裁】)' % decided))
    ap = {r: (R[r]['nodes']['btn-approve-stage']['n'], R[r]['nodes']['btn-unlock-stage']['n']) for r in R}
    k = ime.find('id="btn-approve-stage"')
    commented = k > 0 and ime.rfind('<!--', 0, k) > ime.rfind('-->', 0, k) and ime.find('-->', k) > 0
    lock_note = '(★ie_model_edit.html 那兩顆整段包在 HTML 註解裡 = %s:依 Jim 2026-10-05 逐字①,鎖定版只透過審核核准產生;15-6a-2-c 這一節沒有被標取代)' % commented
    subs.append(('三① 第 1 / 2 列:editor(含 viewer)節點數 = 0 + 對照組 manager 節點數 >= 1;admin 也要 0(CAN_LOCK 已收成 {manager})',
                 ok(ap['editor'] == (0, 0) and ap['viewer'] == (0, 0) and ap['admin'] == (0, 0) and sum(ap['manager']) >= 1),
                 '(🔒 設為鎖定版, 🔓 解鎖)節點數 %s%s' % (ap, lock_note)))
    api = D['API stages 筆數']
    sm = R['manager']['nodes']['stage-sel']
    subs.append(('三② 第 3 列已被 8-4-12 取代 ⇒ 驗收翻面:manager #stage-sel 節點數 = 1 且列出所有版本', ok(sm['n'] == 1 and sm.get('opts') == api['manager']),
                 'manager #stage-sel 節點數 %s、選項 %s;API 回的版本數 %s' % (sm['n'], sm.get('opts'), api)))
    rr = D['ROLE_READY']
    bm = rr['manager']['/api/me 回來之前']['btn-approve-stage']['n']
    be = rr['editor']['/api/me 回來之前']['btn-approve-stage']['n']
    ae = rr['editor']['回來之後']['btn-approve-stage']['n']
    subs.append(('三③ ROLE_READY:/api/me 回來之前量一次 ⇒ manager 那一顆節點數仍 1', ok(bm == 1),
                 '/api/me 延 5 秒:manager 回來之前 %s;editor 回來之前 %s → 回來之後 %s(★editor 那一顆回來之後才拿掉 = 角色還沒問到不先拿)' % (bm, be, ae)))
    lk = R['manager']['nodes']
    vis_l = [lk['btn-approve-stage']['vis'], lk['btn-unlock-stage']['vis']]
    um = D['各角色']['manager'].get('U', {}).get('nodes', {})
    vis_u = [um.get('btn-approve-stage', {}).get('vis'), um.get('btn-unlock-stage', {}).get('vis')]
    subs.append(('三④ 狀態切換那一半:CAN_LOCK 角色在 LOCKED / 未鎖之間恰 1 顆現身', ok(sum(bool(x) for x in vis_l) == 1 and sum(bool(x) for x in vis_u) == 1),
                 'manager 開鎖定版那一顆(L)(鎖定, 解鎖)看得見 %s;開沒鎖那一顆(U)%s' % (vis_l, vis_u)))
    v987 = rd(os.path.join(TOOLS, '_c987_verify.py'))
    flipped = ("E3'" in v987 or 'E3’' in v987)
    subs.append(('三⑤ 連帶:【五】E3 / E4 要跟著翻面 ⇒ 現查已翻或仍未翻(據實寫);_c987_verify.py sha256 現查', P,
                 '_c987_verify.py 裡有 E3\' 字樣 %s ⇒ 據實:%s;sha256 前 16 = %s(本批不改那一支)。★節內【C-1029 對它 0 位元 ⇒ 仍是舊尺】那一句現在已過期(後來那一支被翻過)' % (flipped, '已翻' if flipped else '仍是舊尺(拿它跑會印假綠)', B4.sha(v987)[:16])))
    sr = {r: R[r]['nodes']['btn-submit-review'] for r in ('manager', 'viewer')}
    wr = {r: R[r]['nodes']['btn-withdraw-review'] for r in ('manager', 'viewer')}
    g168 = gap_section('G-168')
    g168_same = bool(g168) and bool(re.search(r'btn-submit-review|送審', g168))
    s4 = all(x['n'] == 1 and not x['vis'] for x in list(sr.values()) + list(wr.values()))
    L_ = ime.split('\n')
    i_sub = next((i for i, s in enumerate(L_) if '!CAN_SUBMIT' in s and '.remove' not in s and 'ROLE_READY' in s), None)
    who = sorted(set(re.findall(r'C-\d+', '\n'.join(L_[max(0, i_sub - 14):i_sub + 8])))) if i_sub is not None else []
    subs.append(('四① #btn-submit-review / #btn-withdraw-review:manager / viewer 仍 display:none · 節點數 1 + G-168 在 07_GAP ⇒ 2 之 2', ok(s4 and g168_same),
                 '送審 %s;撤回 %s(節點數 0 = 已被拿掉,不是 display:none;ie_model_edit.html 那一段【!CAN_SUBMIT ⇒ .remove()】附近的 C 號 %s);07_GAP G-168 在 %s,但那一條現在寫的是「%s」—— 講送審 / 撤回那一族 %s' %
                 ({r: (x['n'], x['display']) for r, x in sr.items()}, {r: (x['n'], x['display']) for r, x in wr.items()}, who, bool(g168), (g168 or '').split('\n')[0][:70], g168_same)))
    sa = {r: (R[r]['nodes']['btn-save-as']['n'], R[r]['nodes']['btn-save-as']['display']) for r in R}
    ds = {r: R[r]['nodes']['btn-del-stage']['n'] for r in R}
    subs.append(('四② #btn-save-as 仍 display:none(G-168 不得消失);同一行 #btn-del-stage 已被 8-4-17 取代 ⇒ 節點數 0(兩把尺)', ok(all(n == 1 and d == 'none' for r, (n, d) in sa.items() if r in ('manager', 'viewer')) and ds['viewer'] == 0 and ds['manager'] == 0),
                 '另存(節點數, display)%s;刪版節點數 %s' % (sa, ds)))
    gs = {g: bool(gap_section(g)) for g in ('G-165', 'G-166', 'G-167')}
    subs.append(('四③ G-165 / G-166 / G-167 逐條在 07_GAP 撈得到(3 之 3)+ 本刀對它們 0 位元', X if all(gs.values()) else F,
                 '%s;本刀(C-987)前後那幾支沒有快照 ⇒ 0 位元那一半 %s' % (gs, WHY_X_MOMENT)))
    subs.append(('四④ 不得把這幾件從清單上拿掉;任一件連兩圈沒動 ⇒ 查根因寫 02_OUT', X,
                 '「連兩圈」指哪幾圈、02_OUT 是哪一份檔,驗收欄沒寫明(DC 現檔沒有 02_OUT;G-165/166/167 標題都標【收掉】、G-168 標【只記不修】)⇒ 判準指向的東西查不到'))
    E5 = D['E5']
    e5 = {k: v[0] for k, v in E5.items()}
    subs.append(('E1 editor /ie-edit ⇒ #btn-approve-stage / #btn-unlock-stage 在 DOM 0 顆', ok(ap['editor'] == (0, 0)), '%s' % (ap['editor'],)))
    subs.append(('E2 對照組 manager 同一頁 ⇒ 其一在 DOM ≥ 1 顆', ok(sum(ap['manager']) >= 1), '%s%s' % (ap['manager'], lock_note)))
    se = R['editor']['nodes']['stage-sel']
    subs.append(("E3' manager /ie-edit ⇒ #stage-sel 在 DOM 1 顆且選項數 = 後端 ie_stages 回的 stages 筆數", ok(sm['n'] == 1 and sm.get('opts') == api['manager']), 'manager %s 顆 / %s 項;API %s' % (sm['n'], sm.get('opts'), api['manager'])))
    subs.append(("E4' 對照組 editor 同一頁 ⇒ #stage-sel 在 DOM 1 顆且選項數與 manager 相同", ok(se['n'] == 1 and se.get('opts') == sm.get('opts')), 'editor %s 顆 / %s 項' % (se['n'], se.get('opts'))))
    subs.append(('E5 editor 直呼 POST /api/model/<id>/lock ⇒ 403;manager 直呼 POST …/ie_stages ⇒ 403', ok(e5['editor POST /api/model/<L>/lock'] == 403 and e5['manager POST /api/model/<L>/ie_stages'] == 403),
                 '%s(lock 那一支 POST 現在一律回 410 GONE:鎖定版只透過審核核准產生)' % e5))
    subs.append(('E6 兩趟打完回頭查 model_ie_stage_approved / model_ie_stage ⇒ 一列都沒動', ok(D['E6']['相同']), '%s' % D['E6']['後']))
    ar = B4.func_body(ime, 'applyReviewUi') or ''
    ls = B4.func_body(ime, 'loadStages') or ''
    e7 = (bool(re.search(r"!CAN_LOCK[\s\S]{0,400}\.remove\(\)", ar)), not re.search(r"sel\.remove\(\)", ls))
    subs.append(("E7(前半)+ E7' applyReviewUi() 在 !CAN_LOCK 時對兩顆鈕 .remove();loadStages() 裡沒有對 #stage-sel .remove()", ok(all(e7)), '%s' % (e7,)))
    return subs, ''


# ───────────────── 110 · 15-6a-2-d ─────────────────
def vchecks(D):
    R = stage_roles(D)
    v, e, m = R.get('viewer'), R.get('editor'), R.get('manager')
    sw = D['各角色'].get('editor', {}).get('切版', {})
    v6 = D['各角色'].get('viewer', {}).get('V6 開頁+按開下拉', {})
    vs = v['nodes']['stage-sel'] if v else {}
    out = {
        'V1': bool(v and vs.get('n') == 1),
        'V2': bool(v and v['fill'] == ['SELECT#stage-sel.']),
        'V3': bool(v and not [x for x in v['fill'] if not re.match(r'SELECT#stage-sel\.', x)]),
        'V4': bool(v and v['froz_n'] > 0 and v['frozVal'] > 0),
        'V5': bool(v and vs.get('vis') and vs.get('optText') and vs.get('rect') and vs['rect'][1] < 900 and v['scrollY'] == 0),
        'V6': bool(v6 and v6.get('非 GET 筆數') == 0 and v and v['net']['非 GET 筆數'] == 0),
        'V7': bool(e and e['nodes']['stage-sel']['n'] == 1 and (e['nodes']['stage-sel'].get('opts') or 0) >= 2 and sw.get('截圖不同') and sw.get('表格內容不同')),
        "V8'": bool(m and m['nodes']['stage-sel']['n'] == 1 and m['nodes']['stage-sel'].get('opts') == (e or {}).get('nodes', {}).get('stage-sel', {}).get('opts')),
        'V9': bool(D['頁面走完核心表逐表']['相同']),
    }
    return out


def seg05():
    subs = []
    D = need('b08_stage_main.json')
    v = D['各角色']['viewer']
    no = v['不帶參數']['nodes']['stage-sel']
    wi = v['L']['nodes']['stage-sel']
    in_fill0 = any(x.startswith('SELECT#stage-sel') for x in v['不帶參數']['fill'])
    in_fill1 = any(x.startswith('SELECT#stage-sel') for x in v['L']['fill'])
    subs.append(('一① 兩趟兩個數字:不帶參數掃 /ie-edit ⇒ #stage-sel 命中 0;帶 model_id 打開 ⇒ 命中 1', ok((not in_fill0) and in_fill1),
                 'viewer 不帶參數:尺一命中 %s(節點 %s、看得見 %s);帶 model_id(沙盒鎖定版那一顆):尺一命中 %s(節點 %s、看得見 %s)' % (in_fill0, no['n'], no['vis'], in_fill1, wi['n'], wi['vis'])))
    subs.append(('一② 不只跑 ㈡ 那一趟(兩趟都要)', ok(True), '㈠ ㈡ 兩趟都量了(同上)'))
    sa = flat(between(spec(), '★**B · 裁成【viewer 本來就該看得見】的', '★★【驗收】'))
    subs.append(('一③ 裁定表那一邊:15-6a-2-a 那張表上 #stage-sel 命中 0 列;若已經有那一列 ⇒ 據實記已過期', ok('stage-sel' not in sa),
                 '15-6a-2-a【四】B 表原文提到 stage-sel %d 處(15-6a-2-d 條 1 是【合起來讀】,不改 B 表原文)' % sa.count('stage-sel')))
    ps = rd(os.path.join(TOOLS, '_c885_page_scan.py'))
    vp = rd(os.path.join(TOOLS, '_c885_viewer_pages.py'))
    noparam = ("replace('<int:header_id>', '1')" in vp or 'replace("<int:header_id>", "1")' in vp) and 'model_id' not in vp
    subs.append(('一④ 處置沒有裁 ⇒ 據實寫它現在仍是不帶參數掃的(那一支的呼叫那一行 grep 得到)', ok(noparam),
                 '_c885_viewer_pages.py 網址只替換 <int:header_id>、沒有帶 model_id = %s' % noparam))
    j = os.path.join(HIST, 'C989_G166_段A_探針_實得.json')
    have = os.path.exists(j)
    subs.append(('二① 落檔 C989_G166_段A_探針_實得.json 在 + 上表 4 列 × 8 欄逐格逐字相同', X if have else F,
                 '條文指的落點 DC\\3_過程\\C989_G166_段A_探針_實得.json 在 = %s;實際在 9_歸檔\\歷史實得_C編號 = %s;逐格比:表上 8 欄(y、在第一屏、尺一逐字…)與落檔欄位的對照條文沒寫明 ⇒ 判準指向的格子對不起來' %
                 (os.path.exists(os.path.join(DC, '3_過程', 'C989_G166_段A_探針_實得.json')), have)))
    import hashlib
    live16 = hashlib.sha256(open(LIVE, 'rb').read()).hexdigest()[:16]
    subs.append(('二② 要重量先還原到那一刻:station.db 開場 sha256(前 16)cf3843f774dafae3 = 收尾', X,
                 '現查 station.db 前 16 = %s ≠ cf3843f774dafae3 ⇒ 站上資料已經動過,今天重量的數字不是這一節的數字;那一刻的庫沒有快照 ⇒ %s' % (live16, WHY_X_MOMENT)))
    e = D['各角色']['editor']['L鎖定版']
    subs.append(('二③ 對照組 C:同一顆下拉對 editor 也是【整頁唯一那一格可填格】+ 逐字同一格', ok(e['fill'] == ['SELECT#stage-sel.'] == v['L']['fill']),
                 'editor 開有鎖定版那一顆的鎖定版那一版(stage_id 指定):尺一 %s(%d 格);viewer 開同一顆:尺一 %s' % (e['fill'][:5], e['fill_n'], v['L']['fill'][:5])))
    m = D['各角色']['manager']['L']
    subs.append(('二④ 尺一 / 尺一b 兩欄一起看:s7mgr 那一列【可填格 0 · 唯讀格 176】同時對得上', X,
                 '那兩個數字是那一刻那一顆 Model(model 3)的實得;站上資料已動(見 二②)、那一刻沒有快照 ⇒ %s。今天沙盒 manager 開鎖定版那一顆:可填格 %d(依 8-4-12 manager 的 #stage-sel 留著)、唯讀格 %d —— 兩欄都不是 0 / 恆 0,尺活著' % (WHY_X_MOMENT, m['fill_n'], m['froz_n'])))
    nets = {r: (D['各角色'][r]['L']['net']['請求筆數'], D['各角色'][r]['L']['net']['非 GET 筆數']) for r in ('viewer', 'editor', 'manager', 'admin')}
    subs.append(('二⑤ 開頁 /api 非 GET 那一欄 4 列全 0,單獨落檔(請求筆數 + 非 GET 筆數)', ok(all(n[1] == 0 for n in nets.values())), '(請求, 非 GET)%s' % nets))
    vc = vchecks(D)
    sw = D['各角色']['editor'].get('切版', {})
    v6 = D['各角色']['viewer'].get('V6 開頁+按開下拉', {})
    swn = sw.get('這一趟網路') or {}
    subs.append(('三① 鏈上每一跳逐跳量:gridDirty() = false 時一個端點都不打(動態:那一趟網路軌跡 0 筆非 GET)', ok(v6.get('非 GET 筆數') == 0 and swn.get('非 GET 筆數') == 0 and sw.get('表格內容不同')),
                 'viewer 開頁 + 按開下拉:非 GET %s(請求 %s);editor 開頁、一格都沒打、只切一次版:非 GET %s %s,model_ie_process 被改 %s 列(前 1 列 %s);表格內容變了 %s' %
                 (v6.get('非 GET 筆數'), v6.get('請求筆數'), swn.get('非 GET 筆數'), swn.get('非 GET'), sw.get('這一趟(開頁+切版)model_ie_process 變了的列'),
                  json.dumps((sw.get('變了的前 3 列') or [None])[0], ensure_ascii=False)[:300], sw.get('表格內容不同'))))
    subs.append(('三② load() 那一層全是 GET:請求 7 筆 · 非 GET 0 筆(兩個數字都要;7 變 6 或 8 就代表鏈變了)', ok(v['L']['net']['請求筆數'] == 7 and v['L']['net']['非 GET 筆數'] == 0),
                 'viewer 開鎖定版那一顆:請求 %d 筆 · 非 GET %d 筆 %s' % (v['L']['net']['請求筆數'], v['L']['net']['非 GET 筆數'], v['L']['net']['請求'][:12])))
    st = gate_for('/api/model/<int:model_id>/ie_stages', 'GET')
    gbody = st['body'] if st else ''
    gpart = gbody.split("if request.method == 'GET':", 1)[1].split('return', 1)[0] if "if request.method == 'GET':" in gbody else ''
    ctl = gate_for('/api/backup/list', 'GET')
    subs.append(('三③ GET /api/model/<id>/ie_stages 的 _require_* 命中 0 處 + 對照組:同一把尺掃有閘那一支 >= 1', ok(not re.findall(r'_require_\w+\(', gpart) and ctl and ctl['gates']),
                 'GET 分支(到第一個 return)_require_* %d 處;整支函式 %s(另存那一支的閘);對照 /api/backup/list %s' % (len(re.findall(r'_require_\w+\(', gpart)), st['gates'] if st else None, ctl['gates'] if ctl else None)))
    sec_d = flat(between(spec(), '15-6a-2-d ', '15-6a-2-e '))
    row_in = '條 1 `#stage-sel`(版本下拉)補進 `15-6a-2-a`【四】B 表' in sec_d or '條 1 `#stage-sel`(版本下拉)補進' in sec_d
    subs.append(('三④ 處置那一句:㈠ 那一列在檔上撈得到(1 之 1)㈡ ie_model_edit.html 0 位元(刀前 = 刀後)', X if row_in else F,
                 '㈠ 15-6a-2-d【四】條 1 那一列 %s;㈡ C-989 刀前後 ie_model_edit.html 沒有快照(產品 git 那段沒有逐刀 commit)⇒ %s' % (row_in, WHY_X_MOMENT)))
    ime = prod('ie_model_edit.html')
    lit = '唯讀帳號也看得到下拉(規格 `8-2`:要知道自己在看哪一版)—— 看得到 != 改得了'
    lit2 = '唯讀帳號也看得到下拉(規格 8-2:要知道自己在看哪一版)—— 看得到 != 改得了'
    near = re.search(r'唯讀帳號也看得到下拉[^\n]{0,60}\n[^\n]{0,40}看得到[^\n]{0,10}改得了', flat(ime))
    subs.append(('三⑤ 產品自己那段註解逐字撈(loadStages():【唯讀帳號也看得到下拉…看得到 != 改得了】)⇒ 1 之 1', ok(lit in flat(ime) or lit2 in flat(ime)),
                 '逐字(半形括號 / != )命中 %s;產品碼現行那段(去粗體):%r(全形括號、「≠」、斷成兩行)' % (lit in flat(ime) or lit2 in flat(ime), near.group(0) if near else None)))
    for k in ('V1', 'V2', 'V3', 'V4', 'V5', 'V6', 'V7'):
        subs.append(('五 %s' % k, ok(vc[k]), '%s' % vc[k]))
    subs.append(("五 V8'(V8 已被 8-4-12 取代)manager #stage-sel 節點數 1 且選項數與 editor 相同", ok(vc["V8'"]), '%s' % vc["V8'"]))
    subs.append(('五 V9 層三:全部走完回頭查三張表一列都沒動(逐表 sha256)', ok(vc['V9']),
                 '前 %s / 後 %s;逐趟:每一次開頁 0 列,editor 切版那一趟 %s 列(見 三①)' % (D['頁面走完核心表逐表']['前'], D['頁面走完核心表逐表']['後'], sw.get('這一趟(開頁+切版)model_ie_process 變了的列'))))
    reds = {}
    for k, want in (('R1A', 'V1'), ('R1B', 'V1'), ('R2', 'V5'), ('R3', 'V3'), ('R4A', "V8'"), ('R4B', "V8'"), ('R5', 'V6')):
        d = jbox('b08_stage_%s.json' % k)
        if d is None or d.get('head') != head():
            reds[k] = {'錯': '落檔不在 / HEAD 不同'}
            continue
        if not d.get('破壞下成功'):
            reds[k] = {'破壞下成功': False, 'red': d.get('red')}
            continue
        if d.get('錯'):
            reds[k] = {'錯': str(d['錯'])[:120]}
            continue
        vk = vchecks(d)
        reds[k] = {'破壞下成功': True, '翻的條': [x for x in vc if vc[x] and not vk.get(x)], '應翻': want}
    reds['基線(本批主趟)'] = {'翻的條': [x for x in vc if not vc[x]]}
    subs.append(("六① 每一案先 assert 變造後的檔真的跟基線不同(R1 / R4 已被取代:下在那一行上的破壞下不成功)", ok(all(reds[k].get('破壞下成功') for k in ('R1B', 'R2', 'R3', 'R4B', 'R5'))),
                 json.dumps({k: (v.get('破壞下成功'), (v.get('red') or [{}])[0].get('錨命中') if v.get('red') else None) for k, v in reds.items() if k != '基線(本批主趟)'}, ensure_ascii=False)))
    r1a, r4a = reds.get('R1A', {}), reds.get('R4A', {})
    subs.append(("六② 跑的是 R1' / R4'(節內寫死那兩案的逐字):R1' 應翻紅 V1;R4' 應翻紅 V8' ⇒ 兩案各 1 之 1",
                 ok(r1a.get('破壞下成功') and 'V1' in r1a.get('翻的條', []) and r4a.get('破壞下成功') and "V8'" in r4a.get('翻的條', [])),
                 "逐字錨 const sel=$('stage-sel'); 在產品碼命中 0 處 ⇒ R1'(A)破壞下成功 %s、R4'(A)%s;用產品碼現行那一行(B)當錨:R1'(B)翻 %s、R4'(B)翻 %s" %
                 (r1a.get('破壞下成功'), r4a.get('破壞下成功'), reds.get('R1B', {}).get('翻的條'), reds.get('R4B', {}).get('翻的條'))))
    r2, r3, r5 = reds.get('R2', {}), reds.get('R3', {}), reds.get('R5', {})
    subs.append(('六③ R2 / R3 / R5 一個字都不改 ⇒ 三案如預期 3;R3 必須只翻 V3', ok('V5' in r2.get('翻的條', []) and r3.get('翻的條') == ['V3'] and 'V6' in r5.get('翻的條', [])),
                 'R2 翻 %s / R3 翻 %s / R5 翻 %s' % (r2.get('翻的條'), r3.get('翻的條'), r5.get('翻的條'))))
    base_flip = reds['基線(本批主趟)']['翻的條']
    hit = all(reds.get(k, {}).get('應翻') in reds.get(k, {}).get('翻的條', []) for k in ('R1B', 'R2', 'R3', 'R4B', 'R5'))
    subs.append(('六④ 不恆綠 / 不恆紅兩根尺:㈠應翻紅那幾案各翻到指名那一條 ㈡一個字不改那一案翻 0 條', ok(hit and not base_flip),
                 '㈠ %s;㈡ 主趟(一個字不改)不過的條 %s' % ({k: (v.get('應翻'), v.get('翻的條')) for k, v in reds.items() if k != '基線(本批主趟)'}, base_flip)))
    base = os.path.join(BOX, 'b08_tree_' + head(), 'ie_model_edit.html')
    blob = subprocess.run(['git', 'show', 'HEAD:ie_model_edit.html'], cwd=ROOT, capture_output=True).stdout
    wt_clean = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'ie_model_edit.html'], cwd=ROOT).returncode == 0
    lf = lambda b: b.replace(b'\r\n', b'\n')       # git archive 照 core.autocrlf 吐 CRLF;比內容不比行尾
    clean = B4.sha(lf(open(base, 'rb').read())) == B4.sha(lf(blob)) and wt_clean
    resid = len(re.findall(r'B08RED_', rd(os.path.join(ROOT, 'ie_model_edit.html')))) + len(re.findall(r'B08RED_', rd(base)))
    subs.append(('六⑤ 基線 + 清場:收尾實查 ie_model_edit.html sha256 = 乾淨版 + 病字串殘留 0', ok(clean and resid == 0),
                 '破壞只下在各自的樹複本(b08_red_<案>_<n>);主趟樹複本那一份 = HEAD 那一顆 blob、產品樹 git diff 乾淨 ⇒ %s;病字串 B08RED_ 殘留 %d' % (clean, resid)))
    r987 = rd(os.path.join(TOOLS, '_c987_red.py'))
    turned = ('插回' in r987) or ("E3'" in r987)
    subs.append(("六⑥ 連帶:_c987_red.py 的 R2 也要翻成【插回去】⇒ 現查那一支是舊的還是已翻(不改那一支)", ok(True),
                 '_c987_red.py 有【插回】/ E3\' 字樣 %s ⇒ %s(本批不改那一支)' % (turned, '已翻' if turned else '仍是舊的')))
    return subs, ''


# ───────────────── 111 · 15-6a-2-e ─────────────────
def seg06():
    subs = []
    c = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    n_appr = c.execute('SELECT COUNT(*) FROM model_ie_stage_approved').fetchone()[0]
    c.close()
    subs.append(('W1 母體非空:全庫至少 1 顆 Model 的 model_ie_stage_approved ≥ 1 列(挑不到 ⇒ 母體不成立,不得判過)', ok(n_appr >= 1),
                 '5140 station.db(唯讀)model_ie_stage_approved %d 列 ⇒ %s' % (n_appr, '母體不成立' if not n_appr else '成立')))
    D = need('b08_stage_main.json')
    v = D['各角色']['viewer']
    subs.append(('W2 條 1 那一顆(有鎖定版):viewer 尺一b 唯讀格 > 0 且【有值的格】> 0', ok(v['L']['froz_n'] > 0 and v['L']['frozVal'] > 0),
                 '沙盒裡照產品動線造的鎖定版那一顆(送審 → manager 核准;5140 現庫 0 顆):唯讀格 %d、有值 %d' % (v['L']['froz_n'], v['L']['frozVal'])))
    subs.append(('W3 條 4:沒有鎖定版那一顆:viewer 尺一可填格 = 0', ok(v['V']['fill_n'] == 0), 'viewer 開沒鎖、沒分派那一顆:可填格 %d %s' % (v['V']['fill_n'], v['V']['fill'][:4])))
    eu = D['各角色']['editor']['U']
    n_sel = sum(1 for x in eu['fill'] if x.startswith('SELECT#stage-sel'))
    n_data = eu['fill_n'] - n_sel
    subs.append(('W4-甲 尺不是壞的:分派給那位 editor 而且沒有鎖定版那一顆 ⇒ 可打字的資料格 > 0', ok(n_data > 0), 'editor 開 U:可打字的格 %d(尺一 %d 格扣掉版本下拉 %d 格)' % (n_data, eu['fill_n'], n_sel)))
    subs.append(('W4-乙 那一頁不是空白:條 1 那一顆上 td 有字 > 0 而且唯讀格有值 > 0', ok(v['L']['tdText'] > 0 and v['L']['frozVal'] > 0), 'td 有字 %d、唯讀格有值 %d' % (v['L']['tdText'], v['L']['frozVal'])))
    w5 = v['V']['froz_n'] > 0 and v['V']['frozVal'] > 0
    subs.append(('W5 那道門真的關著:把條 1 的母體退回【隨便挑一顆】⇒ W2 要判不合(紅向 R2)', ok(not w5),
                 '母體換成沒有鎖定版那一顆(V):唯讀格 %d、有值 %d ⇒ W2 %s' % (v['V']['froz_n'], v['V']['frozVal'], '翻不合' if not w5 else '沒翻')))
    nets = [v['L']['net']['非 GET 筆數'], v['V']['net']['非 GET 筆數'], D['各角色']['editor']['U']['net']['非 GET 筆數']]
    subs.append(('W6(更正二版)開頁量唯讀化那幾趟(W2 / W3 / W4-乙 各自那一次 goto)整段 /api 非 GET = 0', ok(not any(nets)), '(W2/W4-乙 那一趟, W3 那一趟, W4-甲 那一趟)非 GET %s' % nets))
    return subs, '驗收欄是 15-6a-2-e 的 W1~W6(更正一 / 更正二已併入);W1 量的是 5140 現庫,W2~W6 量的是沙盒裡造出來的鎖定版'


# ───────────────── 112 · 16-4 ─────────────────
CASES = [(1, ['L1337', 'L1372']), (2, ['replace(', '命中 4 次']), (3, ['NUL', '84KB']), (4, ['editor 200']), (5, ['三次把正確的產品碼改壞']), (6, ['54.55', '34.55'])]


def case_hits(texts, keys):
    return [n for n, t in texts.items() if all(k in t for k in keys)]


def dc_md_files():
    """DC 版本線上(git ls-files)的 .md,扣掉 10_SPEC 本身與它的草稿 / 對照副本(否則案例只會撈到 16-4 那張表自己)。"""
    r = subprocess.run(['git', '-c', 'core.quotepath=off', 'ls-files', '--', 'DC/*.md'], cwd=os.path.dirname(DC), capture_output=True, encoding='utf-8', errors='replace')
    out = []
    for f in r.stdout.split('\n'):
        b = os.path.basename(f)
        if not f or b.startswith('10_SPEC') or '10SPEC' in b:
            continue
        out.append(f)
    return out


def seg07():
    subs = []
    root = os.path.dirname(DC)
    files = {}
    for f in dc_md_files():
        p = os.path.join(root, f)
        if os.path.exists(p):
            t = flat(rd(p))
            if any(k in t for _, ks in CASES for k in ks):
                files[f] = t
    res = {no: case_hits(files, keys) for no, keys in CASES}
    for no, keys in CASES:
        subs.append(('%s 鐵則 %d:㈠翻車案例在版本線上撈得到 ㈡那條鐵則現在真的在做(本圈每一刀…)' % ('①②③④⑤⑥'[no - 1], no), X if res[no] else F,
                     '㈠ 案例字面 %s 在 DC 版本線(git ls-files 的 .md,扣掉 10_SPEC 本身與草稿)撈到 %d 份 %s;㈡「本圈」是哪一圈、每一刀的落檔在哪,驗收欄沒寫明 ⇒ 判準指向的東西查不到' %
                     (keys, len(res[no]), [os.path.basename(x) for x in res[no][:4]])))
    found = [no for no in res if res[no]]
    flip = []
    for no, keys in CASES:
        if not res[no]:
            continue
        cut = {k: v.replace(keys[0], '') for k, v in files.items()}
        if not case_hits(cut, keys):
            flip.append(no)
    subs.append(('⑦ 對照組:故意把某一條的翻車案例那一格清掉 ⇒ 那一條必須翻不合;六條不得挑幾條代表 ⇒ 6 之 6', ok(len(found) == 6 and flip == found),
                 '撈得到 %d 條;逐條把那一條案例的第一個字面清掉後重撈 ⇒ 翻不合 %d 條 %s' % (len(found), len(flip), flip)))
    return subs, ''


# ───────────────── 113 · 16-4-a ─────────────────
ZRUN = r'''
import io, json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
sys.path.insert(0, sys.argv[1])
import database as D
out = {'ie_excel_ok': D.ie_excel_ok()}
for seg, z in (('cutting', 'B08未知分區'), ('stitching', 'B08未知分區'), ('cutting', 'ATOM'), ('stitching', '針車')):
    try:
        out['%s/%s' % (seg, z)] = D.get_zone_cols(seg, z)
    except Exception as e:
        out['%s/%s' % (seg, z)] = 'EXC %s: %s' % (type(e).__name__, e)
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False))
'''


def sandbox_db(name):
    p = os.path.join(BOX, name)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(p)
    s0.backup(d0)
    d0.close()
    s0.close()
    return p


def run_in_tree(code, tree_path, tag, env_extra=None):
    rp = os.path.join(BOX, 'b08_run_%s.py' % tag)
    op = os.path.join(BOX, 'b08_run_%s.json' % tag)
    io.open(rp, 'w', encoding='utf-8').write(code)
    if os.path.exists(op):
        os.remove(op)
    env = dict(os.environ, ATLAS_DB=sandbox_db('b08_run_%s.db' % tag), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    env.update(env_extra or {})
    r = subprocess.run([sys.executable, rp, tree_path, op], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=BOX, timeout=600)
    return (json.load(io.open(op, encoding='utf-8')) if os.path.exists(op) else None), r.returncode, r.stderr


def seg08():
    subs = []
    base = os.path.join(BOX, 'b08_tree_' + head())
    Z = need('b08_zone_main.json')
    ZR = jbox('b08_zone_ZRED.json')
    g0, rc0, err0 = run_in_tree(ZRUN, base, 'z_base')
    unk = g0.get('cutting/B08未知分區') if g0 else 'run failed'
    subs.append(('① 基線:餵一個表上沒有的鍵 ⇒ get_zone_cols() 回 None 或拋錯(不得回一組泛用欄)', ok(g0 is not None and (unk is None or str(unk).startswith('EXC')) and g0.get('stitching/B08未知分區') is None),
                 '沙盒樹 HEAD:cutting/未知 %r、stitching/未知 %r;stderr 告警 %d 行(UNKNOWN ZONE)' % (unk, g0.get('stitching/B08未知分區') if g0 else None, err0.count('UNKNOWN ZONE'))))
    known = g0.get('cutting/ATOM') if g0 else None
    subs.append(('② 對照組:餵一個表上有的鍵 ⇒ 回得到那一組欄', ok(isinstance(known, list) and len(known) > 0), 'cutting/ATOM %s 欄 %s' % (len(known) if isinstance(known, list) else None, known)))
    redt = ZR.get('tree') if ZR else None
    g1 = None
    if ZR and ZR.get('破壞下成功') and redt and os.path.isdir(redt):
        g1, rc1, err1 = run_in_tree(ZRUN, redt, 'z_red')
    unk1 = g1.get('cutting/B08未知分區') if g1 else None
    subs.append(('③ 紅向:改回【未知分區 → 回泛用欄組】⇒ 必紅;先 assert 破壞真的下成功', ok(ZR and ZR.get('破壞下成功') and isinstance(unk1, list) and unk1),
                 '破壞 %s;改後 cutting/未知 %r' % ((ZR or {}).get('red'), unk1)))
    sb, sr = Z.get('畫面', {}), (ZR or {}).get('畫面', {})
    subs.append(('④ 破壞下去之後真畫面長出一組欄(員工會去填)⇒ 只量函式回傳值量不到那一半', ok(sr.get('fillable', 0) > 0 and sb.get('fillable', 0) == 0),
                 '沙盒塞一列表上沒有的分區:基線 API 那一區 cols %r、畫面那一區列 %s / 可填格 %s;紅向 API cols %r、畫面列 %s / 可填格 %s' %
                 (Z.get('API', {}).get('那一區的 cols'), sb.get('rows'), sb.get('fillable'), (ZR or {}).get('API', {}).get('那一區的 cols'), sr.get('rows'), sr.get('fillable'))))
    cf = rd(os.path.join(DC, '1_規格', '02_確認結果.md'))
    hit = bool(re.search(r'\*\*F-116 ★未知分區不得靜默回預設欄組\*\*', cf))
    subs.append(('⑤ 出處那一格逐字撈:02_確認結果.md F-116 ⇒ 1 之 1', ok(hit), '「**F-116 ★未知分區不得靜默回預設欄組**」%s' % hit))
    return subs, ''


# ───────────────── 114 · 16-5 ─────────────────
def seg09():
    subs = []
    why = '「同一份輸入」是哪一份(哪一支工具的輸出 / 哪一份檔)驗收欄沒寫明 ⇒ 判準指向的東西查不到'
    subs.append(('① 錯尺(掃輸出裡有沒有 git 三個字母)在同一份輸入上命中 > 0,點得出咬到【別人說明它刻意不用 git】那一句', X, why))
    subs.append(('② 對尺(掃 git 子命令的實際呼叫與回傳碼)在同一份輸入上命中 0', X, why))
    subs.append(('③ 靜態掃描先剝註解:剝之前 / 剝之後兩個命中數,差出來的逐處列出', X, '要剝的是哪一支靜態掃描的判準,驗收欄沒寫明 ⇒ 判準指向的東西查不到'))
    subs.append(('④ 呼叫與回傳碼要動態量;逾時與被自己擋停要分得出來', X, why))
    return subs, ''


# ───────────────── 115 · 17-1 ─────────────────
def seg10():
    subs = []
    idx = rd(os.path.join(DC, '1_規格', '00_索引.md'))
    codes = ['1-1', '8-1', '15-3', '8-4', '14-1', '2-2', '5-3', '5-6', '1-3', '5-7', '15-2', '14-2', '15-4', '8-3', '15-6']
    miss = [c for c in codes if not re.search(r'(?<![\d-])' + re.escape(c) + r'(?![\d])', idx)]
    subs.append(('① 節次那一欄逐個在 DC\\1_規格\\00_索引.md 上撈得到(撈不到 ⇒ 那一格就是規格缺)', ok(not miss),
                 '15 個節次撈不到的 %d 個:%s(00_索引.md 現檔 %d 行)' % (len(miss), miss, idx.count('\n') + 1)))
    G = jbox('b08_gates.json')
    if G and G.get('head') == head() and not G.get('錯'):
        bad = [k for k, v in G['關'].items() if not v.get('過')]
        subs.append(('② 七關本身是真畫面(C-961 四條:看得到 / 按得下去 / 按了畫面有變),逐關截圖 + 實得數字', ok(not bad), json.dumps({k: v.get('摘要') for k, v in G['關'].items()}, ensure_ascii=False)[:1500]))
        g7 = G['關'].get('7', {})
        subs.append(('③ 第 7 關(viewer 登入,零可改入口)驗三層:入口節點數 0 + API 403/405/409 + 回頭查 DB 沒改', ok(g7.get('三層過')), json.dumps(g7.get('三層'), ensure_ascii=False)[:800]))
        subs.append(('④ 七關是母體,走不到的逐關寫【沒走】與為什麼', ok(len(G['關']) == 7), '走了 %d 關;沒走 %s' % (len(G['關']), G.get('沒走'))))
    else:
        raise RuntimeError('b08_gates.json 不在 / HEAD 不同 / 帶錯')
    return subs, ''


# ───────────────── 116 · 19-1 ─────────────────
WRITE_RE = re.compile(r'(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|CREATE\s+TABLE|DROP\s+TABLE|ALTER\s+TABLE)\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?["\[`]?(?<![A-Za-z0-9_])ie_process(?![A-Za-z0-9_])', re.I)
WRITE_LOOSE = re.compile(r'(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM|CREATE\s+TABLE|DROP\s+TABLE|ALTER\s+TABLE)\s+(?:IF\s+(?:NOT\s+)?EXISTS\s+)?["\[`]?\w*ie_process\w*', re.I)
OLD7 = [('/ie', 'ie_interface', 'ie_interface.html', 5, 3), ('/ie/<header_id>', 'ie_detail', 'ie_detail.html', 2, 1),
        ('/ie/<header_id>/detail', 'ie_cell_detail', 'ie_cell_detail.html', 11, 8), ('/ie/reviews', 'ie_reviews_page', 'review_queue.html', 1, 1),
        ('/ie/matrix', 'ie_matrix_page', 'ie_matrix.html', 0, 0), ('/ie/cutting', 'ie_cutting_page', 'ie_cutting.html', 1, 0),
        ('/ie/<header_id>/sum', 'ie_sum_page', 'ie_sum.html', 1, 0)]


def c825_pages():
    """C-825 那兩支(_c825_scan.py → _c825_pages.py)原樣跑,CODE 指到沙盒樹複本、落檔指到 9_待刪。"""
    base = os.path.join(BOX, 'b08_tree_' + head())
    sp, pp = os.path.join(BOX, 'b08_c825_scan.json'), os.path.join(BOX, 'b08_c825_pages.json')
    if not (os.path.exists(pp) and os.path.getmtime(pp) > os.path.getmtime(os.path.join(base, 'flask_backend', 'app.py'))):
        r1 = subprocess.run([sys.executable, os.path.join(TOOLS, '_c825_scan.py'), base, sp], capture_output=True, encoding='utf-8', errors='replace', cwd=TOOLS)
        r2 = subprocess.run([sys.executable, os.path.join(TOOLS, '_c825_pages.py'), base, sp, pp], capture_output=True, encoding='utf-8', errors='replace', cwd=TOOLS)
        if r1.returncode or r2.returncode:
            raise RuntimeError('c825 工具 rc %s/%s %s' % (r1.returncode, r2.returncode, (r1.stderr + r2.stderr)[-300:]))
    return json.load(io.open(sp, encoding='utf-8')), json.load(io.open(pp, encoding='utf-8'))


def write_taint(base, pattern):
    """database.py 每一支函式:字串常數裡命中【寫】判準 ⇒ 直接寫;沿呼叫圖傳遞(同 _c825_scan 走 AST 的收法);app.py route 叫到的就算。"""
    def strs(n):
        return [x.value for x in ast.walk(n) if isinstance(x, ast.Constant) and isinstance(x.value, str)]

    def calls(n):
        o = set()
        for x in ast.walk(n):
            if isinstance(x, ast.Call):
                if isinstance(x.func, ast.Name):
                    o.add(x.func.id)
                elif isinstance(x.func, ast.Attribute):
                    o.add(x.func.attr)
        return o
    dbt = ast.parse(rd(os.path.join(base, 'flask_backend', 'database.py')))
    fs = {n.name: n for n in ast.walk(dbt) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    direct = {k for k, n in fs.items() if any(pattern.search(s) for s in strs(n))}
    cg = {k: calls(n) & set(fs) for k, n in fs.items()}
    taint = set(direct)
    ch = True
    while ch:
        ch = False
        for k, cs in cg.items():
            if k not in taint and cs & taint:
                taint.add(k)
                ch = True
    apt = ast.parse(rd(os.path.join(base, 'flask_backend', 'app.py')))
    afs = {n.name: n for n in ast.walk(apt) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    acg = {k: calls(n) for k, n in afs.items()}
    at = {k for k, cs in acg.items() if cs & taint or any(pattern.search(s) for s in strs(afs[k]))}
    ch = True
    while ch:
        ch = False
        for k, cs in acg.items():
            if k not in at and cs & at:
                at.add(k)
                ch = True
    out = set()
    for k, n in afs.items():
        if k in at:
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and getattr(d.func, 'attr', '') == 'route' and d.args and isinstance(d.args[0], ast.Constant):
                    out.add(d.args[0].value)
    return out, sorted(direct)


def page_counts(pages, wset):
    res = {}
    for pg in pages['pages']:
        for path in pg['paths']:
            routes = set()
            rr = set()
            for a in pg['apis']:
                for r in a.get('rows') or []:
                    if r.get('route'):
                        routes.add(r['route'])
                        if r.get('tainted'):
                            rr.add(r['route'])
            res[path] = {'func': pg['func'], 'html': pg['html'], '讀舊表': len(rr), '寫舊表': len(routes & wset), '寫的 route': sorted(routes & wset), '讀的 route': sorted(rr)}
    return res


def seg11():
    subs = []
    base = os.path.join(BOX, 'b08_tree_' + head())
    scan, pages = c825_pages()
    rts = app_routes()
    have = []
    for path, func, html, r_, w_ in OLD7:
        ok_ = any(norm_path(r['path']) == norm_path(path) and r['def'] == func for r in rts)
        have.append((path, func, ok_))
    subs.append(('① 表上 7 列逐列現查那一條 route 還在不在(網址 + 後端函式名)⇒ 7 之 7', ok(all(h[2] for h in have)), '%s' % have))
    wset, direct = write_taint(base, WRITE_RE)
    pc = page_counts(pages, wset)
    def find(path):
        for k, v in pc.items():
            if norm_path(k) == norm_path(path):
                return v
        return {}
    cmp_ = [(p, find(p).get('讀舊表'), r_, find(p).get('寫舊表'), w_) for p, f, h, r_, w_ in OLD7]
    subs.append(('② 讀舊表與寫舊表兩欄是兩個數字:用 19-3 那一句判準重跑 ⇒ 寫 3/1/8/1/0/0/0 逐格相同;讀 5/2/11/1/0/1/1 另算一次',
                 ok(all(a == b for _, a, b, _, _ in cmp_) and all(c == d for _, _, _, c, d in cmp_)),
                 '(頁, 讀 今天, 讀 表上, 寫 今天, 寫 表上)%s;database.py 直接寫裸 ie_process 的函式 %d 支' % (cmp_, len(direct))))
    old_pages = [p for p, *_ in OLD7]
    reading = [p for p in old_pages if (find(p).get('讀舊表') or 0) > 0]
    subs.append(('③ /ie/matrix 那一列就是對照組:【是舊路的頁】= 7 與【在讀舊表】= 6 兩個名單真的不一樣', ok(len(old_pages) == 7 and len(reading) == 6 and '/ie/matrix' not in reading),
                 '是舊路的頁 %d;今天在讀舊表的 %d 頁 %s' % (len(old_pages), len(reading), reading)))
    il, rq = prod('ie_list.html').split('\n'), prod('review_queue.html').split('\n')
    where = [i + 1 for i, s in enumerate(il) if "location.href='/ie/reviews'" in s]
    where_h = [i + 1 for i, s in enumerate(il) if "location.href='/ie/reviews#" in s]
    where2 = [i + 1 for i, s in enumerate(rq) if "window.open('/ie/'+hid+'/detail')" in s]
    where2b = [i + 1 for i, s in enumerate(rq) if "window.open('/ie/'+hid+'/detail'" in s]
    subs.append(('④ 追記自己寫的驗法:ie_list.html L71~L72 與 L78~L79 逐字 location.href=\'/ie/reviews\' + review_queue.html L195 逐字 window.open(\'/ie/\'+hid+\'/detail\')⇒ 兩處都現 grep,各 1 之 1',
                 ok(len(where) >= 1 and len(where2b) >= 1),
                 'ie_list.html 逐字 location.href=\'/ie/reviews\' 在第 %s 行(另有 \'/ie/reviews#hist\' 第 %s 行;條文寫的 L71~72 / L78~79 已漂);review_queue.html 那一支網址在第 %s 行(逐字連右括號 %s 處 —— 現行多帶一個 \'_blank\' 參數;條文寫的 L195 已漂)⇒ 兩頁仍兩步就到' % (where, where_h, where2b, len(where2))))
    s = flat(spec())
    s848, s8413 = flat(sect_tree('8-4-8')), flat(sect_tree('8-4-13'))
    row4 = re.search(r'\| `/ie/reviews` \| `ie_reviews_page` \| `review_queue.html` \| 1 \| 1 \| 不再使用 \|', s)
    subs.append(('⑤ 追記那一句驗的是【它仍然打架】:8-4-8 與 8-4-13 仍把 /ie/reviews 當正式入口 + 本表第 4 列仍標【不再使用】', ok(('/ie/reviews' in s848) and ('/ie/reviews' in s8413) and bool(row4)),
                 '8-4-8 提到 /ie/reviews %s;8-4-13 %s;19-1 第 4 列仍標不再使用 %s' % ('/ie/reviews' in s848, '/ie/reviews' in s8413, bool(row4))))
    subs.append(('⑥ 129 上那 7 頁的實得', X, '量不到 · 不碰 129(Jim 的規定)'))
    return subs, ''


# ───────────────── 117 · 19-2 ─────────────────
def seg12():
    subs = []
    rts = app_routes()
    two = {p: any(r['path'] == p and 'GET' in r['methods'] for r in rts) for p in ('/ie-list', '/ie-edit')}
    subs.append(('① 正門那兩個網址現查在 route 表上 ⇒ 2 之 2(不拿樣板檔在頂替)', ok(all(two.values())), '%s' % two))
    S = need('b08_scan.json')
    il = {r: S['各角色'][r]['ie_list'] for r in S['各角色']}
    subs.append(('② /ie-list 是不是真的是列表頁 ⇒ 真畫面打開,人看得到列', ok(all(v['rows'] > 0 for v in il.values())),
                 '%s' % {r: (v['rows'], v['h'], v['截圖 sha256'][:12]) for r, v in il.items()}))
    s = spec()
    dc_first = subprocess.run(['git', 'log', '--reverse', '--format=%H %cI', '-S', '## 19-2 ★正門是哪一頁', '--', 'DC/1_規格/M1_IE/10_SPEC.md'],
                              cwd=os.path.dirname(DC), capture_output=True, encoding='utf-8', errors='replace').stdout.strip().split('\n')[0]
    when = dc_first.split(' ')[1] if ' ' in dc_first else None
    base_c = subprocess.run(['git', 'rev-list', '-1', '--before=%s' % when, 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip() if when else ''
    URL7 = ["'/ie'", "'/ie/'+", '/ie/reviews', '/ie/matrix', '/ie/cutting', '/detail', '/sum']
    added = []
    if base_c:
        df = subprocess.run(['git', 'diff', '-U0', base_c, 'HEAD', '--', '*.html', '*.js'], cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace').stdout
        cur = None
        for ln in df.split('\n'):
            if ln.startswith('+++ '):
                cur = ln[6:]
            elif ln.startswith('+') and not ln.startswith('+++'):
                for m in re.finditer(r"""(?:href\s*=\s*|location\.href\s*=\s*|window\.open\(\s*)['"]([^'"]*)['"]""", ln):
                    u = m.group(1)
                    if re.match(r'^/ie(/|$)', u) and not u.startswith('/ie-'):
                        added.append((cur, u))
    subs.append(('③ 反面:在【自本節落款那一刻之後新寫進 html/js 的 href / location.href / window.open 字串】這個母體上掃那 7 個網址 ⇒ 應 = 0', ok(bool(base_c) and not added),
                 '本節第一次出現在 DC 版本線 %s;產品 git 那一刻之前最後一顆 %s;那之後新加的鏈結裡指到舊路 7 頁的 %d 處 %s' % (dc_first[:60], base_c[:9], len(added), added[:10])))
    subs.append(('④ 教材、書籤那兩個字', X, '量不到 · 母體不在版本線上(教材與書籤不在任何一份被本庫管的檔裡)'))
    return subs, ''


# ───────────────── 118 · 19-4 ─────────────────
ZSRC = r'''
import io, json, os, sys, sqlite3
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
sys.path.insert(0, sys.argv[1])
import database as D
out = {}
fn = getattr(D, 'ie_zones_with_source', None)
out['ie_zones_with_source 在不在'] = fn is not None
def zl(seg):
    r = {}
    try:
        r['ie_zones_for'] = D.ie_zones_for(seg)
    except Exception as e:
        r['ie_zones_for'] = 'EXC %s' % e
    if fn:
        try:
            v = fn(seg)
            r['ie_zones_with_source'] = v if isinstance(v, (list, dict, str, int, float, type(None))) else repr(v)
        except Exception as e:
            r['ie_zones_with_source'] = 'EXC %s' % e
    return r
out['舊表 0 列'] = {s: zl(s) for s in ('stitching', 'assembly')}
c = sqlite3.connect(os.environ['ATLAS_DB'])
info = c.execute('PRAGMA table_info(ie_process)').fetchall()
cols = [r[1] for r in info]
hid = c.execute('SELECT id FROM ob_header ORDER BY id LIMIT 1').fetchone()[0]
for i, z in enumerate(['B08假區甲', 'B08假區乙', 'B08假區丙']):
    row = {'header_id': hid, 'segment': 'stitching', 'zone': z, 'seq': i + 1}
    for r in info:      # NOT NULL 又沒有預設值的欄:填一個型別對的假值(只在沙盒複本)
        if r[3] and r[4] is None and not r[5] and r[1] not in row:
            row[r[1]] = 0 if any(t in (r[2] or '').upper() for t in ('INT', 'REAL', 'NUM')) else 'B08'
    row = {k: v for k, v in row.items() if k in cols}
    c.execute('INSERT INTO ie_process (%s) VALUES (%s)' % (','.join(row), ','.join('?' * len(row))), list(row.values()))
c.commit()
out['塞進舊表'] = c.execute("SELECT COUNT(*) FROM ie_process WHERE zone LIKE 'B08假區%'").fetchone()[0]
c.close()
out['舊表 3 列'] = {s: zl(s) for s in ('stitching', 'assembly')}
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, default=str))
'''


def seg13():
    subs = []
    base = os.path.join(BOX, 'b08_tree_' + head())
    scan, pages = c825_pages()
    pc = page_counts(pages, set())
    new3 = {p: pc.get(p, {}).get('讀舊表') for p in ('/ie-edit', '/ie-list', '/models')}
    subs.append(('① 新路那三個數字逐格現查:/ie-edit 5 · /ie-list 5 · /models 1(分開量)', ok(new3 == {'/ie-edit': 5, '/ie-list': 5, '/models': 1}),
                 '今天(C-825 那兩支原樣跑在沙盒樹)%s;讀的 route %s' % (new3, {p: pc.get(p, {}).get('讀的 route') for p in new3})))
    g, rc, err = run_in_tree(ZSRC, base, 'zsrc')
    if g is None:
        raise RuntimeError('ie_zones 子行程失敗 rc=%s %s' % (rc, err[-300:]))
    a0, a3 = g['舊表 0 列']['stitching'], g['舊表 3 列']['stitching']
    k = 'ie_zones_with_source' if g['ie_zones_with_source 在不在'] else 'ie_zones_for'
    z0, z3 = a0.get(k), a3.get(k)
    s3 = json.dumps(z3, ensure_ascii=False)
    replaced = all(('B08假區' + x) in s3 for x in '甲乙丙')
    warn = err.count('WARN') + err.count('告警') + s3.count('warn')
    subs.append(('② ie_zones_with_source() 動態量:同一支碼同一顆複本只往舊表塞 3 列 ⇒ 分區清單真的整個換成那三個 + 沒有任何提示(stderr / 回傳 0 處告警)', ok(replaced and warn == 0),
                 '函式在 %s;塞進 %s 列後 stitching %s = %s;換成那三個 %s;告警 %d' % (g['ie_zones_with_source 在不在'], g['塞進舊表'], k, s3[:300], replaced, warn)))
    subs.append(('③ 對照組:舊表 0 列那一格分區清單回原來那一份', ok(z0 is not None and 'B08假區' not in json.dumps(z0, ensure_ascii=False)), '舊表 0 列:%s' % json.dumps(z0, ensure_ascii=False)[:300]))
    gs = gap()
    still = bool(re.search(r'ie_zones_with_source', gs))
    subs.append(('④ 本節落款那一刀沒有動碼(產品碼 0 位元)+ 那一件現在還在清單上(07_GAP / 順序表 / 00_待辦)', X if still else F,
                 'ie_zones_with_source 在 07_GAP %s;落款那一刀(C-1217 補驗收 / C-825 立節)前後產品碼沒有快照 ⇒ 0 位元那一半 %s' % (still, WHY_X_MOMENT)))
    s = flat(spec())
    has = B4.sec('21-1-a') or ''
    corr = bool(has) and ('/ie-edit' in flat(has))
    subs.append(('⑤ 定版寫在第二十一部:21-1-a 那一節在、而且逐字真的更正了本節這一段 ⇒ 1 之 1', ok(corr), '21-1-a 在 %s;節內提到 /ie-edit %s' % (bool(has), corr)))
    return subs, ''


# ───────────────── 119 · 20-1-a ─────────────────
CRUN = r'''
import io, json, os, sys, sqlite3
sys.path.insert(0, os.path.join(sys.argv[1], 'flask_backend'))
sys.path.insert(0, sys.argv[1])
import database as D
out = {'ie_excel_ok': D.ie_excel_ok()}
c = sqlite3.connect(os.environ['ATLAS_DB'])
c.row_factory = sqlite3.Row
r = c.execute("SELECT s.model_id, s.id, (SELECT p.eolr FROM model_ie_process p WHERE p.stage_id=s.id LIMIT 1) e FROM model_ie_stage s WHERE EXISTS(SELECT 1 FROM model_ie_process p WHERE p.stage_id=s.id AND p.segment='cutting' AND p.zone='裁斷機') ORDER BY s.id LIMIT 1").fetchone()
out['樣本'] = [r[0], r[1], r[2]] if r else None
try:
    cells = D._stage_cells(c, r[0], r[2], r[1])
    keys = set()
    for v in cells.values():
        keys |= set(v)
    out['_stage_cells 欄集'] = sorted(keys)
except Exception as e:
    out['_stage_cells 欄集'] = 'EXC %s: %s' % (type(e).__name__, str(e)[:200])
for seg, z in (('cutting', 'ATOM'), ('cutting', '裁斷機')):
    try:
        out['get_zone_cols %s/%s' % (seg, z)] = D.get_zone_cols(seg, z)
    except Exception as e:
        out['get_zone_cols %s/%s' % (seg, z)] = 'EXC %s' % e
    try:
        out['screen_cols %s/%s' % (seg, z)] = D.screen_cols(seg, z)
    except Exception as e:
        out['screen_cols %s/%s' % (seg, z)] = 'EXC %s' % e
try:
    s = D.get_model_ie_sheet(r[0], r[2], 'cutting', stage_id=r[1])
    out['get_model_ie_sheet'] = {'ok': s.get('ok', True) if isinstance(s, dict) else None, 'error_key': s.get('error_key') if isinstance(s, dict) else None, 'keys': sorted(s)[:10] if isinstance(s, dict) else None}
except Exception as e:
    out['get_model_ie_sheet'] = 'EXC %s' % e
io.open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, default=str))
'''
POST6 = ['marking', 'skiving', 'attach', 'edge', 'heat', 'polish']


def seg14():
    subs = []
    base = os.path.join(BOX, 'b08_tree_' + head())
    xls = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
    A_, rca, ea = run_in_tree(CRUN, base, 'c_A', {'ATLAS_IE_SPEC_XLSX': xls})
    B_, rcb, eb = run_in_tree(CRUN, base, 'c_B', {'ATLAS_IE_SPEC_XLSX': os.path.join(BOX, 'b08_不存在的規格檔.xlsx')})
    if A_ is None or B_ is None:
        raise RuntimeError('20-1-a 子行程失敗 %s %s' % (ea[-300:], eb[-300:]))
    ka = A_['_stage_cells 欄集'] if isinstance(A_['_stage_cells 欄集'], list) else []
    kb = B_['_stage_cells 欄集'] if isinstance(B_['_stage_cells 欄集'], list) else []
    onlyA, onlyB, both = sorted(set(ka) - set(kb)), sorted(set(kb) - set(ka)), sorted(set(ka) & set(kb))
    want18 = sorted('post_%s_%s' % (p, k) for p in POST6 for k in ('std', 'theory', 'actual'))
    want4 = sorted(['cut_machine_operators', 'eolr', 'normal_time', 'standard_time'])
    subs.append(('① 三個名單逐欄對:只有 A 有的 18 欄全是後製 6 組 × 3 · 只有 B 有的 4 欄逐名 · 兩邊都有 8 欄', ok(onlyA == want18 and onlyB == want4 and len(both) == 8),
                 '樣本 %s;A(Excel 在)ie_excel_ok=%s 欄集 %d;B(Excel 指到不存在的檔)ie_excel_ok=%s 欄集 %s;只有 A %d、只有 B %s、兩邊都有 %d' %
                 (A_['樣本'], A_['ie_excel_ok'], len(ka), B_['ie_excel_ok'], B_['_stage_cells 欄集'] if not kb else len(kb), len(onlyA), onlyB, len(both))))
    postA = sorted(x for x in ka if x.startswith('post_'))
    subs.append(('② 6 × 3 = 18 那一句要真的乘出來:18 個欄名逐名落在 6 前綴 × 3 後綴的笛卡兒積上(一格不多一格不少)', ok(postA == want18),
                 'A 欄集裡 post_ 開頭的 %d 欄;與 6 前綴 × 3 後綴笛卡兒積逐名相同 %s(多的 %s / 少的 %s)。★「只有 A 有」那一份名單今天切不出來:B 組丟例外、沒有欄集(見 ①)' %
                 (len(postA), postA == want18, sorted(set(postA) - set(want18)), sorted(set(want18) - set(postA)))))
    quiet = isinstance(B_['_stage_cells 欄集'], list)
    subs.append(('③ 畫面上不會有任何提示要反面量:B 那一格回傳的格子 / stderr / 真畫面各掃一次告警 ⇒ 三處全 0', ok(quiet and 'Excel' not in eb and '讀不到' not in eb),
                 'B 回傳 %r;stderr 含【讀不到 / Excel】%s(★現行 _stage_cells 在 Excel 讀不到時直接丟 RuntimeError —— 不是安靜換欄)' % (str(B_['_stage_cells 欄集'])[:160], ('讀不到' in eb or 'Excel' in eb))))
    gm = B_.get('get_model_ie_sheet')
    others = {k: B_[k] for k in B_ if k.startswith(('get_zone_cols', 'screen_cols'))}
    blocked_others = [k for k, v in others.items() if v is None or (isinstance(v, str) and v.startswith('EXC'))] + (['_stage_cells'] if not quiet else [])
    subs.append(('④ 它引 C-509 那一句:㈠ get_model_ie_sheet() 真的擋(1 之 1)㈡ 其餘三支真的沒擋(20-5 ①②③ 逐支)', ok(isinstance(gm, dict) and gm.get('ok') is False and not blocked_others),
                 '㈠ B 組 get_model_ie_sheet %s;㈡ B 組 %s ⇒ 也擋了的 %s(C-830 起三支都改成讀不到就回 None / 丟錯,本節這一段已過期)' % (gm, json.dumps(others, ensure_ascii=False)[:300], blocked_others)))
    return subs, ''


# ───────────────── 120 · 20-3 ─────────────────
def seg15():
    return [('R-6 在 129 上真的開一次 /ie-edit,看得到分區、分區數與那一份 Excel 的 23 個對得起來', X, '要碰 129(不碰 129,Jim 的規定)')], ''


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
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-600:]))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2] if isinstance(s[2], str) else json.dumps(s[2], ensure_ascii=False, default=str)} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:700]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
