# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 2 批 15 條(第 16~30 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第02批_清單.json(tools/recheck_326_list.py --batch 2)。
結果:第02批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條全是 10_SPEC 5-9-4 ~ 5-9-7(C-910 / C-947 / C-948 說明文字白名單那幾圈)。要開瀏覽器的量測
先經 tools/acc_032_recheck_b02_probe.py(scan / red,heavy 類 4)在沙盒量好落檔到 9_待刪\\032_recheck\\,
本支只讀那幾份落檔 + 規格 + 產品碼 + DC 版本線,不開瀏覽器、不寫產品樹。

用法:python tools/acc_032_recheck_b02.py [--seg N ...] [--redo]
"""
import argparse
import datetime
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
DCROOT = r'D:\smartpn-datacenter'
TOOLS = os.path.join(DC, '3_過程', '工具')
OUT = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = os.path.join(OUT, '第02批_清單.json')
RES = os.path.join(OUT, '第02批_結果.jsonl')
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
BAK = os.path.join(DCROOT, '_待Jim刪除_20261024', '9_待刪')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
ARCH = os.path.join(DC, '3_過程', '封存', '落檔_202609')
JIM_NOW = os.path.join(DC, '4_參考', '_ARCHIVE', '20260906', '01_IN_2026-09-04_說明文字判準改白名單.md')
JIM_OLD = os.path.join(DC, '2_指令', '01_IN_2026-09-04_說明文字判準改白名單.md')
P, F, X = '過', '不合', '跑不了'
ORDER = ['editor', 'manager', 'viewer', 'admin']


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


def rd(p):
    return io.open(p, 'rb').read().decode('utf-8', 'replace')


def dc_show(rel):
    """DC 版本線 HEAD 上那一份(工作樹上已不在的落檔從這裡讀;只讀)。"""
    r = subprocess.run(['git', 'show', 'HEAD:' + rel.replace('\\', '/')], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def jload(name):
    p = os.path.join(BOX, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else None


def spec():
    return rd(SPEC)


def section(text, title_re):
    """標題(# 開頭、含 title_re)到下一個同級或更高標題為止。"""
    lines = text.split('\n')
    for i, ln in enumerate(lines):
        m = re.match(r'^(#+)\s', ln)
        if m and re.search(title_re, ln):
            lv = len(m.group(1))
            out = [ln]
            for ln2 in lines[i + 1:]:
                m2 = re.match(r'^(#+)\s', ln2)
                if m2 and len(m2.group(1)) <= lv:
                    break
                out.append(ln2)
            return i + 1, '\n'.join(out)
    return None, ''


def table_rows(sec):
    """區段裡第一張表的資料列(去掉表頭與分隔列),每列切成格。"""
    rows, started = [], False
    for ln in sec.split('\n'):
        if ln.startswith('|'):
            cells = [c.strip() for c in ln.strip().strip('|').split('|')]
            if not started:
                started = 'hdr'
                continue
            if started == 'hdr' and set(''.join(cells)) <= set('-: '):
                started = True
                continue
            rows.append(cells)
        elif started is True and rows:
            break
    return rows


def prod_files():
    return [p for p in glob.glob(os.path.join(ROOT, '*.html')) + glob.glob(os.path.join(ROOT, '*.js'))
            + [os.path.join(ROOT, 'flask_backend', 'app.py'), os.path.join(ROOT, 'flask_backend', 'database.py')]]


def grep_prod(s):
    return {os.path.relpath(p, ROOT): rd(p).count(s) for p in prod_files() if s in rd(p)}


def nz(s):
    """比字面用:全形括號冒號換半形、拿掉空白。"""
    return re.sub(r'\s+', '', s.replace('（', '(').replace('）', ')').replace('：', ':'))


def scan_tot():
    d = jload('b02_scan_c948.json')
    if not d:
        raise RuntimeError('沒有 b02_scan_c948.json(先跑 acc_032_recheck_b02_probe.py scan)')
    return d


def page_text(role, url):
    e = jload('b02_scan_extra.json')
    pg = (e or {}).get('整頁文字', {}).get(role, {}).get('pages', {}).get(url)
    return (pg or {}).get('text')


def red(name):
    return jload('b02_red_%s.json' % name)


def bak_file(tag, f):
    for pre in ('20260919_3_過程_', '20260918_C1074__DC_3_過程_'):
        p = os.path.join(BAK, '%s%s_%s' % (pre, tag, f.replace('/', '__')))
        if os.path.exists(p):
            return p
    return None


# ───────────────────────── 16 · §5-9-4-2 ─────────────────────────
def seg01():
    d = scan_tot()
    per = {r: (d['角色'][r]['命中合計'], d['角色'][r]['不合'], d['角色'][r]['量不到']) for r in ORDER}
    lits = [x['字面'][:40] for x in d['命中字面'][:6]]
    tot = d['合計']['命中合計']
    subs = [('① Jim 打開任何一頁看不到一句完整的說明句 ⇒ C-948 掃描器(同一份判準)四個角色各走全部頁,命中 = 0',
             P if tot == 0 and d['合計']['量不到'] == 0 else F,
             '沙盒(HEAD 樹複本 + 5140 station.db 線上複本)母體 %s 頁 × 4 角色;命中合計 %d、不合頁次 %d、量不到 %d;'
             '各角色(命中, 不合頁次, 量不到)%s;命中字面 %d 種,前幾種 %s'
             % (d['母體']['本支要走的頁'], tot, d['合計']['不合'], d['合計']['量不到'], per, len(d['命中字面']), lits))]
    shots = d.get('截圖', {})
    by = {r: len(glob.glob(os.path.join(BOX, 'b02_shots', '%s_*.png' % r))) for r in ORDER}
    subs.append(('② 真畫面截圖,四個角色各一輪', P if all(by.values()) else F,
                 '截圖 %s 張、不同 sha256 %s(9_待刪\\032_recheck\\b02_shots\\);各角色張數 %s' % (shots.get('張數'), shots.get('不同 sha256'), by)))
    return subs, '掃描器判準來源檔寫死 2_指令\\01_IN_2026-09-04_…;該檔 2026-09-06 已歸到 4_參考\\_ARCHIVE\\20260906\\,本批改指那一份(內容沒改)'


# ───────────────────────── 17 · §5-9-4-3-b ─────────────────────────
def seg02():
    s = spec()
    _, sec = section(s, r'5-9-4-3-b ')
    rows = table_rows(sec)
    cells = [(r[0], r[-1]) for r in rows]
    subs = [('① 三件逐件有【過?】那一格(空著 = 不合)', P if len(rows) == 3 and all(c for _, c in cells) else F,
             '10_SPEC 5-9-4-3-b 表 %d 列;各列【過?】格 %s' % (len(rows), cells))]
    ph = ['左鍵雙擊 model', '開操作選單', '移出 MP', '勾走部件']
    cnt = {}
    for r in ORDER:
        t = page_text(r, '/ie-list')
        cnt[r] = None if t is None else {p: t.count(p) for p in ph}
    lh = rd(os.path.join(ROOT, 'ie_list.html'))
    i18 = rd(os.path.join(ROOT, 'atlas_i18n.js'))
    code = {'ie_list.html <div class="hint">': len(re.findall(r'<div[^>]*class="[^"]*\bhint\b', lh)),
            'ie_list.html .hint CSS': len(re.findall(r'\.hint\b', lh)),
            'ie_list.html hint-body': lh.count('hint-body'), 'ie_list.html hint-mine': lh.count('hint-mine'),
            "atlas_i18n.js 'list.hint'": i18.count("'list.hint'"), "atlas_i18n.js 'list.mine.some'": i18.count("'list.mine.some'"),
            "atlas_i18n.js 'list.mine.none'": i18.count("'list.mine.none'")}
    ok = all(v is not None and not any(v.values()) for v in cnt.values()) and not any(code.values())
    subs.append(('② 四個角色各掃一次 /ie-list,截圖那一條的逐字四段命中 0;另 ie_list.html 的 hint 元素 / CSS / hint-body / hint-mine 與語言表三個鍵命中 0',
                 P if ok else F, '整頁可見文字(各角色)%s;產品碼 %s' % (cnt, code)))
    r2 = rows[1] if len(rows) > 1 else []
    subs.append(('③ 第 2 件據實不過(命中 598 · 不合 88 頁次)', P if r2 and '不過' in r2[-1] and '598' in ''.join(r2) and '88' in ''.join(r2) else F,
                 '第 2 列:%s' % (' | '.join(r2)[:200])))
    c910 = dc_show('DC/3_過程/C910_白名單掃描_實得.json')
    tot = json.loads(c910)['合計']['命中合計'] if c910 else None
    subs.append(('④ 第 3 件【這一圈用不到】的證據:掃出來的比人眼看到的多', P if tot and tot > 1 else X,
                 'C-910 那一趟落檔(DC 版本線 HEAD 的 3_過程\\C910_白名單掃描_實得.json;工作樹上已不在)命中合計 %s;'
                 '人眼看到的 = Jim 09-04 截圖那一條藍底說明列(01_IN 09-04【一】逐字兩句)' % tot))
    return subs, ''


# ───────────────────────── 18 · §5-9-4-3-c ─────────────────────────
def seg03():
    c910 = dc_show('DC/3_過程/C910_白名單掃描_實得.json')
    subs = []
    if not c910:
        return [('① C-910 落檔', X, '版本線上也找不到 3_過程\\C910_白名單掃描_實得.json')], ''
    d = json.loads(c910)
    roles = {k: (v.get('帳號'), v.get('登入碼'), v.get('命中合計'), v.get('不合')) for k, v in d['角色'].items()}
    wl = rd(os.path.join(TOOLS, '_c910_whitelist.py'))
    self_login = '#btnLogin' in wl and 'keyboard.type' in wl and 'add_cookies' not in wl
    subs.append(('① 四列都在、登入碼 = 200,而且瀏覽器自己登入(不借 API 的 cookie)',
                 P if len(roles) == 4 and all(v[1] == 200 for v in roles.values()) and self_login else F,
                 'C910 落檔(版本線 HEAD)四角色(帳號, 登入碼, 命中, 不合)%s;_c910_whitelist.py 登入走 #username/#password 打字 + #btnLogin、沒有 add_cookies:%s'
                 % (roles, self_login)))
    hits = [v[2] for v in roles.values()]
    subs.append(('② 四份母體相同而四個角色的命中不得完全相同', P if len(set(hits)) > 1 and len(set(v[3] for v in roles.values())) == 1 else F,
                 '命中 %s;不合頁次 %s' % (hits, [v[3] for v in roles.values()])))
    sd = os.path.join(DC, '3_過程', '劇本證據', 'shots_20260904_C910')
    fs = sorted(glob.glob(os.path.join(sd, '*.png')))
    hs = [hashlib.sha256(open(p, 'rb').read()).hexdigest() for p in fs]
    dup = len(hs) - len(set(hs))
    subs.append(('③ 截圖 89 張 · 不同 sha256 54 張兩個數都要印;撞到相同 sha256 ⇒ 刪掉不重拍',
                 P if dup == 0 else F,
                 '現數 %s:%d 張、不同 sha256 %d 張 ⇒ 相同 sha256 的重複檔還留著 %d 張(沒刪);'
                 '落檔記的是 截圖 %s' % (sd.replace(DC, 'DC'), len(fs), len(set(hs)), dup, d.get('截圖'))))
    subs.append(('④ 截圖落在 3_過程\\劇本證據\\ 或 3_過程\\截圖\\', P if fs else F, '%s 在、%d 張' % (sd.replace(DC, 'DC'), len(fs))))
    return subs, '③ 的不合:5-9-4-3-c 表下那一句自己寫「同一角色不同頁本來就會撞到相同畫面,據實記」而留著 89 張,與驗收欄「刪掉不重拍」相衝 —— 照驗收欄字面記'


# ───────────────────────── 19 · §5-9-5-2 ─────────────────────────
def seg04():
    s = spec()
    _, t551 = section(s, r'5-9-5-1 ')
    rows = table_rows(t551)
    bad = [r for r in rows if len(r) > 1 and (re.search(r'<span>', r[1]) or '沒有綁' in r[1] or '沒綁' in r[1])]
    js = re.search(r'JS_SCAN = r"""(.*?)"""', rd(os.path.join(TOOLS, '_c948_whitelist.py')), re.S).group(1)
    raw_rule = [k for k in ('outerHTML', 'fetch(', 'XMLHttpRequest', 'innerHTML', '原始 HTML') if k in js]
    subs = [('① 兩條(值寫在任意 <span>;分區名寫在沒綁控制項的 <label>)不在對照表上,掃描器也沒有【不在原始 HTML ⇒ 判成值】那一條',
             P if not bad and not raw_rule else F,
             '5-9-5-1 對照表 %d 列,DOM 訊號欄提到任意 <span> / 沒綁的 %s;C-948 掃描器 JS 裡讀原始 HTML 的字 %s。'
             '另記:5-9-5-1 第 8 列 data-c6(C-948)是產品碼明寫,不是工具猜(5-9-7-1 那一段理由)' % (len(rows), bad, raw_rule))]
    e = (jload('b02_scan_extra.json') or {}).get('bianche', {})
    nodes = {r: v.get('畫面上含【單位本月未匯入】的文字節點') for r, v in e.items()}
    inraw = {r: v.get('每一段在不在原始 HTML 裡') for r, v in e.items()}
    have = [r for r in e if e[r].get('畫面上含【單位本月未匯入】的文字節點')]
    if not have:
        r2 = X
    else:
        r2 = P if all(not any(inraw[r]) for r in have) else F
    subs.append(('② 拿【這一段字不在伺服器回的原始 HTML 裡】當規則跑一趟 ⇒ /bianche「⚠ N 單位本月未匯入:…」必須被它排除',
                 r2, '沙盒 /bianche 各角色畫面上含該句的文字節點 %s;各段在不在原始 HTML(瀏覽器同一 cookie 直接 GET /bianche)%s%s'
                 % (nodes, inraw, '' if have else ' ⇒ 沙盒(5140 複本)畫面上沒有那一句,母體不成立')))
    _, t552 = section(s, r'5-9-5-2 ')
    subs.append(('③ 【不補】要有寫下來的理由', P if '為什麼不補' in t552 and '護欄 1' in t552 else F,
                 '5-9-5-2 段內「為什麼不補」%s、指名踩護欄 1 %s' % ('為什麼不補' in t552, '護欄 1' in t552)))
    return subs, ''


# ───────────────────────── 20 · §5-9-6-1 ─────────────────────────
def seg05():
    s = spec()
    _, sec = section(s, r'5-9-6-1 ')
    rows = table_rows(sec)
    subs = [('① 五條逐條有【出處】那一欄', P if len(rows) == 5 and all(r[-1] for r in rows) else F,
             '5-9-6-1 表 %d 列;出處欄空的 %d 列' % (len(rows), sum(1 for r in rows if not r[-1])))]
    _, s965 = section(s, r'5-9-6-5 ')
    _, s943d = section(s, r'5-9-4-3-d ')
    r2 = rows[1] if len(rows) > 1 else ['']
    r4 = rows[3] if len(rows) > 3 else ['']
    ok2 = '不動' in ''.join(r2) and '5-9-6-5' in ''.join(r2) and '不拿掉' in s965
    ok4 = '不動' in ''.join(r4) and 'C 堆' in ''.join(r4) and '另立缺口' in s943d
    subs.append(('② 第 2 條(fail-loud 不動)與 5-9-6-5 對得上;第 4 條(API JSON 不動)與 5-9-4-3-d C 堆對得上', P if ok2 and ok4 else F,
                 '第 2 條含「不動」+ 指 5-9-6-5:%s,5-9-6-5 寫「不拿掉」:%s;第 4 條含「不動」+「C 堆」:%s,5-9-4-3-d C 堆寫「另立缺口」:%s'
                 % ('不動' in ''.join(r2) and '5-9-6-5' in ''.join(r2), '不拿掉' in s965, '不動' in ''.join(r4) and 'C 堆' in ''.join(r4), '另立缺口' in s943d)))
    _, s953 = section(s, r'5-9-5-3 ')
    _, s964 = section(s, r'5-9-6-4 ')
    a = 'MP(舊層 · 已被 IE 秒衍生取代)→' in s953
    b = any('allocation.html' in ln and '欄位名留著' in ln for ln in s964.split('\n'))
    subs.append(('③ 第 5 條有真樣本落地:5-9-5-3 第 3 列 + 5-9-6-4 allocation.html 那一刀,兩處都指得到', P if a and b else F,
                 '5-9-5-3 有「MP(舊層 · 已被 IE 秒衍生取代)→」那一列:%s;5-9-6-4 有 allocation.html「欄位名留著」那一刀:%s' % (a, b)))
    t = {r: page_text(r, '/ie-edit') for r in ORDER}
    got = {r: (v is not None and '缺 model_id' in v) for r, v in t.items()}
    subs.append(('④ 對照組:一句 fail-loud 訊息跑完五條之後仍留著(/ie-edit 不帶 model_id 那一句)', P if any(got.values()) else F,
                 '沙盒 /ie-edit(沒帶 model_id)整頁可見文字含「缺 model_id」:%s' % got))
    return subs, ''


# ───────────────────────── 21 · §5-9-6-4 ─────────────────────────
def keep_marks(new):
    """該留著的那一半:替換字串裡的可見字;沒有可見字就取 id= 或 function 名。"""
    txt = re.sub(r'<[^>]+>', '', new).strip()
    if txt and not txt.startswith('//') and 'function' not in new:
        return [txt]
    m = re.findall(r'id="([^"]+)"', new)
    if m:
        return ['id="%s"' % x for x in m]
    m = re.findall(r'function (\w+)\(', new)
    return ['function %s(' % x for x in m]


def seg06():
    sys.path.insert(0, TOOLS)
    import _c947_apply as AP
    s = spec()
    _, sec = section(s, r'5-9-6-4 ')
    rows = table_rows(sec)
    subs = [('① 27 列,【下了?】全部有值', P if len(rows) == 27 and all(r[-1] for r in rows) else F,
             '5-9-6-4 表 %d 列;【下了?】空的 %d 列' % (len(rows), sum(1 for r in rows if not r[-1])))]
    per, bad = [], []
    for k, (f, why, mode, find, new) in enumerate(AP.EDITS, 1):
        op = bak_file('C947_ORIG', f)
        o = rd(op) if op else None
        cur = rd(os.path.join(ROOT, f))
        if mode == 'line':
            n_o = o.count(find) if o is not None else None
            n_c = cur.count(find)
        else:
            n_o = len(re.findall(find, o)) if o is not None else None
            n_c = len(re.findall(find, cur))
        km = keep_marks(new) if new else []
        kept = {m: cur.count(m) for m in km}
        ok = n_o == 1 and n_c == 0 and all(kept.values())
        per.append('%d %s〔%s〕原檔 %s 段 / 現檔 %d 段 / 留著的 %s' % (k, f, why[:18], n_o, n_c, kept or '—(整段拿掉,沒有該留的那一半)'))
        if not ok:
            bad.append(k)
    subs.append(('② 每一刀三個方向:㈠ C947_ORIG 原檔 grep 得到 ㈡ 產品樹現檔命中 0 ㈢ 該留著的那一半仍在;③ 每一刀改前恰好 1 段',
                 P if not bad and len(AP.EDITS) == 27 else F,
                 '原檔取自 _待Jim刪除_20261024\\9_待刪\\20260919_3_過程_C947_ORIG_*(3_過程\\C947_ORIG\\ 已不在);'
                 '_c947_apply.py EDITS %d 刀;不合的刀 %s;逐刀:%s' % (len(AP.EDITS), bad, ' ‖ '.join(per))))
    i18 = rd(os.path.join(ROOT, 'atlas_i18n.js'))
    left = [k for k in AP.I18N_KEYS if "'%s'" % k in i18]
    subs.append(('另:atlas_i18n.js 那一列(0 刀,拿掉 legend.* 10 個鍵)⇒ 現檔 10 個鍵都不在', P if not left and len(AP.I18N_KEYS) == 10 else F,
                 '現檔還在的 legend.* 鍵 %s' % left))
    subs.append(('④ 本節逐字不摘要 ⇒ 27 列不得收成一句話', P if len(rows) == 27 else F, '表 %d 列' % len(rows)))
    return subs, ''


# ───────────────────────── 22 · §5-9-6-5 ─────────────────────────
def open_rows_all():
    """02_OUT 開放問題狀態表的每一列,三個地方都收:現行 02_OUT、10-08 整理前全文、以及歷次【搬,不刪】進
    3_過程\\回覆歷史.md 的那幾段表(第 3 批實查補:第 1 版只看前兩處,漏了回覆歷史 ⇒ 第 2 批第 22、30 條誤判找不到)。
    只收【開放問題狀態表】標題之後、到下一個 # 標題為止的表格列。⇒ [(檔, 行號, 列)]"""
    out = []
    for p in (os.path.join(DC, '2_指令', '02_OUT.md'),
              os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md'),
              os.path.join(DC, '3_過程', '回覆歷史.md')):
        if not os.path.exists(p):
            continue
        lines = rd(p).split('\n')
        on = False
        for i, ln in enumerate(lines, 1):
            if '開放問題狀態表' in ln:
                on = True
                continue
            if on and ln.startswith('#') and '開放問題狀態表' not in ln and not ln.startswith('###   '):
                on = False
            if on and ln.startswith('|') and not set(ln.replace('|', '').strip()) <= set('-: '):
                out.append((os.path.relpath(p, DC), i, ln))
    return out


def open_table_rows():
    cur = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
    hit = ['%s L%d %s' % (f, i, ln[:80]) for f, i, ln in open_rows_all()
           if ('fail-loud' in ln or '說明文字' in ln or '說明句' in ln)]
    return '開放問題狀態表' in cur, hit


def seg07():
    s = spec()
    hs = {k: bool(re.search(r'^#+\s.*%s' % re.escape(k), s, re.M)) for k in ('16-4-a', '3-3-b', '5-10-1')}
    subs = [('① 三個節次 16-4-a / 3-3-b / 5-10-1 現 grep 得到', P if all(hs.values()) else F, '10_SPEC 標題列 %s' % hs)]
    a = {r: (page_text(r, '/ie-edit') or '') for r in ORDER}
    b = {r: (page_text(r, '/ie/reviews') or '') for r in ORDER}
    ga = {r: ('缺 model_id' in v and '本頁只能從列表雙擊某個 Model 進來' in v) for r, v in a.items()}
    gb = {r: '需要 經理 / 管理員 權限才能檢視審核佇列' in v for r, v in b.items()}
    subs.append(('② 兩個實例逐字在真畫面上找得到(/ie-edit 缺 model_id 那一句 · /ie/reviews 權限那一句)',
                 P if any(ga.values()) and any(gb.values()) else F, '沙盒整頁可見文字:/ie-edit %s;/ie/reviews %s' % (ga, gb)))
    r = subprocess.run(['git', '-c', 'core.quotepath=false', 'log', '--follow', '--name-status', '--format=@%h %ad', '--date=short', '--',
                        os.path.relpath(JIM_NOW, DCROOT).replace('\\', '/')], cwd=DCROOT, capture_output=True, encoding='utf-8')
    st = [ln.split('\t')[0] for ln in r.stdout.split('\n') if ln and not ln.startswith('@')]
    # 第 1 次只看 A / R100 ⇒ R093 判不合;實得 R093 是 C-964 歸檔時檔頭加一行「已被…取代」標記。
    # 判準 0 位元 = 判準本文:拿第一版(新增那一次)與現檔,各自拿掉檔頭取代標記行與空行後逐字比
    first = subprocess.run(['git', 'log', '--follow', '--diff-filter=A', '--format=%h', '--',
                            os.path.relpath(JIM_NOW, DCROOT).replace('\\', '/')], cwd=DCROOT, capture_output=True, encoding='utf-8').stdout.split()
    o = subprocess.run(['git', 'show', '%s:%s' % (first[-1], os.path.relpath(JIM_OLD, DCROOT).replace('\\', '/'))],
                       cwd=DCROOT, capture_output=True).stdout.decode('utf-8', 'replace') if first else ''
    body = lambda t: [x for x in t.replace('\r', '').split('\n') if x.strip() and not x.startswith('> ★★【已被')]
    unchanged = bool(o) and body(o) == body(rd(JIM_NOW))
    jt = rd(JIM_NOW) if os.path.exists(JIM_NOW) else ''
    m = re.search(r'只要長度\s*≥\s*(\d+)\s*個字', jt)
    subs.append(('③ 出口【命中 = 0】據實記【在現行判準下到不了】⇒ 判準 0 位元更動', P if unchanged and m and m.group(1) == '8' else F,
                 '判準來源檔(Jim 09-04 那一則,現在 4_參考\\_ARCHIVE\\20260906\\)DC 版本線歷次 %s(R093 = C-964 歸檔時檔頭加一行取代標記);'
                 '第一版 %s 與現檔拿掉取代標記行後判準本文逐字相同 %s;長度門檻現撈 %s;2_指令 原路徑在不在 %s'
                 % (st, first[-1] if first else None, unchanged, m.group(1) if m else None, os.path.exists(JIM_OLD))))
    has_tab, hit = open_table_rows()
    subs.append(('④ 【要 Jim 裁】那一句 ⇒ 02_OUT 的開放問題狀態表上找得到對應那一列', P if hit else F,
                 '現行 2_指令\\02_OUT.md 有沒有開放問題狀態表:%s(2026-10-08 整理時整份搬到 9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md);'
                 '那一份的表上提到 fail-loud / 說明文字 的列 %s' % (has_tab, hit or '0 列')))
    return subs, ''


# ───────────────────────── 23 · §5-9-6-6 ─────────────────────────
def seg08():
    pys = glob.glob(os.path.join(TOOLS, '*.py')) + glob.glob(os.path.join(ROOT, 'tools', '*.py'))
    me = os.path.abspath(__file__)
    use = []
    for p in pys:
        if os.path.abspath(p) == me:
            continue
        t = rd(p)
        for ln in t.split('\n'):
            # 同一行要同時有「== 92」與字面 / 種(第 1 次整支檔判 ⇒ 咬到 _c1209 / _c736 的「92 頁次」,檢查程式錯)
            if re.search(r'(==|!=|<=|>=)\s*92\b', ln) and ('字面' in ln or '種' in ln or 'lits' in ln):
                use.append(os.path.relpath(p, DCROOT if p.startswith(DC) else ROOT))
                break
    subs = [('① 機械判:全庫拿本節那 92 種當出口的工具 = 0 支', P if not use else F,
             '掃 3_過程\\工具\\ 與 tools\\ 共 %d 支 .py:同一支裡有「== / != / <= / >= 92」而且講命中 / 字面的 %s' % (len(pys), use or '0 支'))]
    after = os.path.join(ARCH, 'C947_白名單掃描_實得_after.json')
    d = json.load(io.open(after, encoding='utf-8'))
    lits = [nz(x['字面']) for x in d['命中字面']]
    lits_dec = []    # API 回的 JSON 原文在畫面上是 \\uXXXX 跳脫,解回中文再比(同一段字的兩種寫法)
    for x in d['命中字面']:
        try:
            lits_dec.append(nz(json.dumps(json.loads(x['字面']), ensure_ascii=False, separators=(',', ':'))))
        except Exception:
            pass
    s = spec()
    _, sec = section(s, r'5-9-6-6 ')
    rows = table_rows(sec)
    res, miss = {}, []
    for r in rows:
        exs = re.findall(r'`([^`]+)`', r[-1])
        got = {}
        for e in exs:
            # 例裡的「…」是省略:取省略號前那一段比(第 1 次只刪「…」⇒ 留下空括號「()」比不到,檢查程式錯)
            k = nz(e.split('…')[0]).rstrip('(:')
            got[e] = any(k in L for L in lits + lits_dec)
            if not got[e]:
                miss.append(e)
        res[r[0][:12]] = got
    subs.append(('② 四堆逐堆至少一個例,每一個例都在【改後那一趟】的命中字面清單裡找得到',
                 P if rows and all(res.values()) and all(any(v.values()) for v in res.values()) and not miss else F,
                 'C-947 改後那一趟落檔 3_過程\\封存\\落檔_202609\\C947_白名單掃描_實得_after.json 命中字面 %d 種;逐堆逐例 %s;找不到的 %s'
                 % (len(lits), res, miss or '0')))
    fl = [r for r in rows if 'fail-loud' in r[0]]
    subs.append(('③ 【fail-loud / 空母體那一句】那一堆指回 5-9-6-5', P if fl and '5-9-6-5' in ''.join(fl[0]) else F, '那一列:%s' % (' | '.join(fl[0])[:120] if fl else '沒有')))
    keep = {'本段 實際人數 合計': ['本段 實際人數 合計', '各筆活加總'], 'MP 彙總': ['MP 彙總'], 'CSA 直工本月': ['CSA 直工本月'], '缺鎖定版 IE': ['缺鎖定版 IE']}
    got = {k: {w: sum(grep_prod(w).values()) for w in v} for k, v in keep.items()}
    ok = all(got[k][k] > 0 for k in keep) if all(k in got[k] for k in keep) else all(v[list(v)[0]] > 0 for v in got.values())
    subs.append(('④ 【欄位名夾帶說明(還沒清的)】那一堆 ⇒ 處置照 5-9-6-1 第 5 條(留欄位名),整條拿掉 = 不合',
                 P if ok else F, '產品碼(HEAD 根目錄 .html/.js + app.py/database.py)欄位名字面命中數 %s(各筆活加總 = 已拿掉的夾帶)' % got))
    return subs, ''


# ───────────────────────── 24 · §5-9-6-7 ─────────────────────────
def red_common(name, src, cases_strings):
    r = red(name)
    meta = jload('b02_red_meta.json') or {}
    subs = []
    if not r:
        return [('① 紅向重跑', X, '沒有 b02_red_%s.json(%s)' % (name, (meta.get(name) or {}).get('rc')))], None
    r1 = ''
    res1 = P if (r['案數'], r['翻紅'], r['沒翻紅'], r['還原對不上的'], r['殘留']) == (3, 3, 0, 0, 0) else F
    if res1 == F and name == 'c948' and r['還原對不上的'] == 0 and r['殘留'] == 0:
        # 沒翻紅的案先分原因(5-9-7-5 ⑥):R1 寫死 /ie/1/sum 而複本沒有 header 1;R2 病字串「👟 GD-SHOE-1」是測試資料、複本沒有
        b = red('c948r1') or {}
        rb = (b.get('案') or [{}])[0]
        why = []
        for c in r['案']:
            if c['翻紅']:
                continue
            if c['案'].startswith('R1') and rb.get('翻紅'):
                why.append('R1 頁 /ie/1/sum 在 5140 複本不存在(ob_header 沒有 id 1)⇒ 基線 %d、下病後 %d 都是空頁;換成 %s 補量 ⇒ 基線 %d → 下病後 %d、翻紅'
                           % (c['基線命中'], c['下病後命中'], rb.get('頁'), rb.get('基線命中'), rb.get('下病後命中')))
            elif c['案'].startswith('R2') and c['下病後命中'] > c['基線命中'] and c['畫面病字串量到幾句'] == 0:
                why.append('R2 命中 %d → %d 有漲,工具判沒翻紅只因病字串「👟 GD-SHOE-1」是測試資料、5140 複本沒有那一個 Model'
                           % (c['基線命中'], c['下病後命中']))
            else:
                why = None
                break
        if why:
            res1, r1 = X, ';沒翻紅的案都是前提資料不在(不是判準空 / 突變抵消):' + ' ‖ '.join(why)
    subs.append(('① 3 案 · 翻紅 3 · 沒翻紅 0 · 還原對不上 0 · 殘留 0', res1,
                 '本批在 HEAD 樹複本上原樣重跑 _%s_red.py:案 %s / 翻紅 %s / 沒翻紅 %s / 還原對不上 %s / 殘留 %s;逐案(頁, 基線命中, 下病後命中, 翻紅)%s'
                 % (name, r['案數'], r['翻紅'], r['沒翻紅'], r['還原對不上的'], r['殘留'],
                    [(c['頁'], c['基線命中'], c['下病後命中'], c['翻紅']) for c in r['案']]) + r1))
    code = rd(os.path.join(TOOLS, src))
    body = code.split('def main', 1)[1]
    subs.append(('③ 基線當趟重跑(不拿 disk 上的落檔當基線)', P if 'base_hits, base_ctrl = measure(' in body and 'json.load' not in body else F,
                 '%s main():基線 = 當趟 measure() %s;main 裡讀舊落檔 json.load %s' % (src, 'base_hits, base_ctrl = measure(' in body, 'json.load' in body)))
    fin = re.findall(r'^\s*finally\s*:', code, re.M)
    pre = '開跑前清場' in code and 'live' in code
    subs.append(('④ 還原不寫在 finally;開跑前先清場,條件是【對不上而且找得到自己的病字串】才還原',
                 P if not fin and pre else F, '%s:finally: 區塊 %d 個;清場段(對不上 + 找得到病字串才寫回)%s' % (src, len(fin), pre)))
    return subs, r


def seg09():
    sys.path.insert(0, TOOLS)
    import _c947_red as R7
    subs, r = red_common('c947', '_c947_red.py', None)
    if r is None:
        return subs, ''
    tagged = [m for c in R7.CASES for m in c[3] if '<' in m]
    put = [(c['頁'], c['放回去那幾句量到幾句']) for c in r['案']]
    subs.insert(1, ('② 病字串要拿【DOM 文字】那一種寫法(帶標籤的比不到)', P if not tagged else F,
                    '_c947_red.py CASES 帶標籤的病字串 %s;本批重跑各案放回去那幾句量到幾句 %s' % (tagged, put)))
    meta = jload('b02_red_meta.json') or {}
    same = meta.get('樹複本收尾 sha256 與改前相同') or {}
    subs.append(('⑤ 收工 commit 之後再跑一次,sha256 全對得上', P if same and all(same.values()) and r['還原對不上的'] == 0 else F,
                 '本批在 HEAD %s(C-947 收工之後)的樹複本上重跑:各案還原後 sha256 與改後那一版相同 %s;樹複本收尾 sha256 與開跑前相同 %s'
                 % (meta.get('head'), [c['還原後 sha256 與改後那一版相同'] for c in r['案']], same)))
    return subs, '紅向在 9_待刪 的樹複本上下病(判法:破壞只在沙盒),不是產品樹;改前那一版取自 _待Jim刪除_20261024 的 C947_ORIG 備份'


# ───────────────────────── 25 · §5-9-7-1-a ─────────────────────────
def row56():
    o = bak_file('C948_ORIG_C', 'atlas_i18n.js')
    ot = rd(o) if o else ''
    cur = rd(os.path.join(ROOT, 'atlas_i18n.js'))
    return {'改前(C948_ORIG_C)含夾帶': '本段 實際人數 合計（各筆活加總）' in ot,
            '現檔還含夾帶': '各筆活加總' in cur, '現檔欄位名在': '本段 實際人數 合計' in cur}


def guard3_md():
    return dc_show('DC/3_過程/C948_護欄3_被data-c6排除的每一段字.md')


def seg10():
    s = spec()
    _, sec = section(s, r'5-9-7-1-a ')
    rows = table_rows(sec)
    subs = [('① 四條逐條有【本節怎麼滿足】那一格', P if len(rows) == 4 and all(r[-1] for r in rows) else F,
             '5-9-7-1-a 表 %d 列;空的 %d' % (len(rows), sum(1 for r in rows if not r[-1])))]
    d = scan_tot()
    n = d['合計']['C948 新排除數']
    subs.append(('② 護欄 2:【被 data-c6 排除的段數】現數 > 0', P if n > 0 else F, '本批沙盒掃描(HEAD,四角色全部頁)被 data-c6 排除 %d 段、不同字面 %d 種' % (n, len(d['C948 新排除字面']))))
    md = guard3_md()
    trows = [ln for ln in (md or '').split('\n') if re.match(r'^\| \d+ \|', ln)]
    m = re.search(r'被排除的\*\*段數\*\* `(\d+)`', md or '')
    seg = int(m.group(1)) if m else None
    subs.append(('③ 護欄 3:落檔逐條印出來 ⇒ 印出來的條數 == 排除的段數(558)', P if md and len(trows) == seg else F,
                 '落檔 3_過程\\C948_護欄3_被data-c6排除的每一段字.md(工作樹上不在,讀 DC 版本線 HEAD):表格 %d 列、檔頭寫段數 %s ⇒ 印的是【不同字面】一字一列(附幾頁),'
                 '不是一段一列;本批現數 %d 段' % (len(trows), seg, n)))
    r8 = red('c948')
    r2 = [c for c in (r8 or {}).get('案', []) if c['案'].startswith('R2')]
    subs.append(('④ 護欄 4 的活性 = 紅向 R2(data-c6 搬到祖先容器)命中必須漲回去', P if r2 and r2[0]['下病後命中'] > r2[0]['基線命中'] else (X if not r8 else F),
                 '本批重跑 R2:%s' % ([(c['頁'], c['基線命中'], c['下病後命中'], c['翻紅']) for c in r2] or (jload('b02_red_meta.json') or {}).get('c948'))))
    r56 = row56()
    subs.append(('⑤ 護欄 1 的活性:至少一段字判【不是那六類】而走【拿掉】(5-9-7-4 第 56 列 → 第三趟那一刀)',
                 P if r56['改前(C948_ORIG_C)含夾帶'] and not r56['現檔還含夾帶'] and r56['現檔欄位名在'] else F,
                 '%s(改前取自 _待Jim刪除_20261024 的 C948_ORIG_C 備份)' % r56))
    return subs, ''


# ───────────────────────── 26 · §5-9-7-1-b ─────────────────────────
def seg11():
    js = re.search(r'JS_SCAN = r"""(.*?)"""', rd(os.path.join(TOOLS, '_c948_whitelist.py')), re.S).group(1)
    c6 = dict(re.findall(r"'([1-6])':'([^']+)'", re.search(r'const C6 = \{(.*?)\};', js, re.S).group(1)))
    jt = rd(JIM_NOW)
    line = re.search(r'畫面上只准出現這六類文字[^\n]*\n(.+?)\n', jt).group(1).strip()
    jim = dict(re.findall(r'([1-6]) (\S+)', line))
    diff = {k: (c6.get(k), k + ' ' + jim.get(k, '')) for k in '123456' if c6.get(k) != k + ' ' + jim.get(k, '')}
    subs = [('① 六個代號逐個在掃描器現碼裡 grep 得到,而且與 Jim 09-04 那一則【二】第一行逐字相同',
             P if len(c6) == 6 and not diff else F,
             '_c948_whitelist.py const C6 %d 個代號;與 Jim 那一行(%s)逐字不同的 %s' % (len(c6), line, diff or '0'))]
    r8 = red('c948')
    r3 = [c for c in (r8 or {}).get('案', []) if c['案'].startswith('R3')]
    subs.append(('② 紅向 R3(值寫成 7)命中必須漲', P if r3 and r3[0]['翻紅'] else (X if not r8 else F),
                 '本批重跑 R3:%s' % [(c['頁'], c['基線命中'], c['下病後命中'], c['翻紅']) for c in r3]))
    e = (jload('b02_scan_extra.json') or {}).get('c6對照') or {}
    ok = (e.get('_b02_c6_empty', {}).get('hit') is True and e.get('_b02_c6_7', {}).get('hit') is True
          and bool(e.get('_b02_c6_3', {}).get('white')))
    subs.append(('③ 對照組 data-c6="" ⇒ 那一段字仍要命中(另配 7 與 3 兩個對照)', P if ok else (X if not e else F),
                 '沙盒 /models(admin)注三個 div 用同一支 JS 掃:%s' % e))
    return subs, ''


# ───────────────────────── 27 · §5-9-7-3-a ─────────────────────────
def eol(b):
    crlf = b.count(b'\r\n')
    return crlf, b.count(b'\n') - crlf


def cls(c):
    return 'CRLF' if c[0] and not c[1] else ('LF' if c[1] and not c[0] else ('混' if c[0] else '空'))


def seg12():
    s = spec()
    ln, sec = section(s, r'5-9-7-3-a ')
    subs = [('① 本節是坑清單,不得因為已經修好了就刪', P if sec and '_c948_apply.py' in sec else F, '10_SPEC 第 %s 行 5-9-7-3-a 在:%s' % (ln, bool(sec)))]
    _, s73 = section(s, r'5-9-7-3 ')
    files = [r[0].strip('`') for r in table_rows(s73)]
    per, flip = [], []
    for f in files:
        o = bak_file('C948_ORIG', f) or bak_file('C948_ORIG_B', f) or bak_file('C948_ORIG_C', f)
        if not o:
            per.append('%s 原檔找不到' % f)
            flip.append(f)
            continue
        a, b = eol(open(o, 'rb').read()), eol(open(os.path.join(ROOT, f), 'rb').read())
        if cls(a) != cls(b) and not (f == 'ie_sum.html'):
            flip.append(f)
        per.append('%s %s→%s' % (f, a, b))
    ac = subprocess.run(['git', 'config', 'core.autocrlf'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
    blob_cr = {f: subprocess.run(['git', 'show', 'HEAD:' + f], cwd=ROOT, capture_output=True).stdout.count(b'\r') for f in flip}
    res2 = P if len(files) == 21 and not flip else (X if ac == 'true' and flip and not any(blob_cr.values()) else F)
    subs.append(('② 整檔被翻掉 0 支:逐支數 CRLF 與裸 LF,與 C948_ORIG 原檔逐支同一種', res2,
                 '5-9-7-3 表 %d 支;原檔取自 _待Jim刪除_20261024 的 C948_ORIG(_B/_C)備份;工作樹行尾種類變了的 %s;逐支(CRLF, 裸LF)原檔→HEAD 工作樹:%s;'
                 '本 repo core.autocrlf=%s,那幾支在版本線 blob 裡的 CR 數 %s ⇒ 工作樹行尾由 checkout 決定,'
                 '驗收欄沒寫明比的是工作樹還是版本線'
                 % (len(files), flip or '0 支', ' ‖ '.join(per), ac, blob_cr)))
    c = eol(open(os.path.join(ROOT, 'ie_sum.html'), 'rb').read())
    subs.append(('③ ie_sum.html 本來就是裸 LF 的那 1 處 ⇒ 現查仍是裸 LF', P if c[1] == 1 else F, 'ie_sum.html HEAD(CRLF, 裸LF)= %s' % (c,)))
    cand = []
    for p in glob.glob(os.path.join(TOOLS, '_c948_*.py')):
        t = rd(p)
        if re.search(r'預期.{0,12}bytes|bytes 差|屬性字元', t):
            cand.append(os.path.basename(p))
    ap = rd(os.path.join(TOOLS, '_c948_apply.py'))
    textmode = "io.open(p, encoding='utf-8').read()" in ap
    subs.append(('④ 【怎麼發現的】寫成一條可重跑的判準(預期 bytes 差 = 加的屬性字元數 ⇒ 差太多當場停)', P if cand else F,
                 '3_過程\\工具\\_c948_*.py 裡寫了 bytes 差判準的 %s;_c948_apply.py 現碼仍是文字模式讀(io.open(p, encoding=\'utf-8\'))+ binary 寫:%s'
                 % (cand or '0 支', textmode)))
    return subs, ''


# ───────────────────────── 28 · §5-9-7-4 ─────────────────────────
def seg13():
    disk = os.path.join(DC, '3_過程', 'C948_護欄3_被data-c6排除的每一段字.md')
    md = guard3_md()
    hdr = next((ln for ln in (md or '').split('\n') if ln.startswith('| # |')), '')
    cols = [c.strip() for c in hdr.strip('|').split('|')]
    three = all(any(k in c for c in cols) for k in ('那一段字', '判成哪一類', 'path'))
    subs = [('① 落檔存在,而且逐條有【字面 + 宣告的類 + path】三欄', P if os.path.exists(disk) and three else F,
             '工作樹 %s 在不在:%s(DC 版本線 HEAD 有、工作樹被刪,git status = D);版本線那一份表頭欄 %s ⇒ 有 path 欄 %s'
             % (disk.replace(DC, 'DC'), os.path.exists(disk), cols, any('path' in c for c in cols)))]
    m = re.search(r'被排除的\*\*段數\*\* `(\d+)`.*?字面\*\* `(\d+)`', md or '', re.S)
    trows = [ln for ln in (md or '').split('\n') if re.match(r'^\| \d+ \|', ln)]
    a3 = json.load(io.open(os.path.join(ARCH, 'C948_白名單掃描_實得_after3.json'), encoding='utf-8'))
    src = (a3['合計']['C948 新排除數'], len(a3['C948 新排除字面']))
    ok = m and (int(m.group(1)), int(m.group(2))) == (558, 132) == src and len(trows) == 132
    subs.append(('② 段數 558 · 不同字面 132 種,兩個數從落檔現數', P if ok else F,
                 '落檔檔頭 段數 %s / 字面 %s;表格 %d 列;它的來源 after3.json(3_過程\\封存\\落檔_202609)段數 %s / 字面 %s'
                 % (m.group(1) if m else None, m.group(2) if m else None, len(trows), src[0], src[1])))
    r56 = row56()
    subs.append(('③ 第 56 列那一件(判 2 欄位名而夾帶說明)⇒ 欄位名留著、拿掉夾帶那一段', P if r56['改前(C948_ORIG_C)含夾帶'] and not r56['現檔還含夾帶'] and r56['現檔欄位名在'] else F, str(r56)))
    a2 = json.load(io.open(os.path.join(ARCH, 'C948_白名單掃描_實得_after2.json'), encoding='utf-8'))
    h2, h3 = a2['合計']['命中合計'], a3['合計']['命中合計']
    subs.append(('④ 【這一刀不會讓命中數變】量得出來:下刀前後命中合計相同', P if h2 == h3 else F,
                 '第三趟那一刀前(after2.json)命中合計 %s、後(after3.json)%s' % (h2, h3)))
    s = spec()
    _, sec = section(s, r'5-9-7-4 ')
    subs.append(('⑤ 本節至少指得到 1 件它當場咬到的事', P if '第 56 列' in sec and '咬到一件' in sec else F, '5-9-7-4 段內「當場咬到一件」+「第 56 列」:%s' % ('第 56 列' in sec and '咬到一件' in sec)))
    return subs, '① 的不合有兩層:落檔在工作樹上不見了(3_過程 有 216 個已追蹤檔在工作樹被刪、沒 commit,誰刪的本批沒查到);版本線那一份的表沒有 path 欄(有 tag 欄)'


# ───────────────────────── 29 · §5-9-7-5 ─────────────────────────
def seg14():
    subs, r = red_common('c948', '_c948_red.py', None)
    if r is None:
        return subs, ''
    two = [(c['案'][:2], c['基線命中'], c['下病後命中']) for c in r['案']]
    subs.insert(1, ('② 每一案兩個數都印(基線命中 + 下病後命中),基線不得已經命中病字串',
                    P if all(isinstance(a, int) and isinstance(b, int) for _, a, b in two) else F,
                    '各案 %s;基線命中病字串的案 _c948_red.py 會 raise Bad 而不出落檔(本批落檔有 3 案 ⇒ 0 案)' % two))
    r2 = [c for c in r['案'] if c['案'].startswith('R2')]
    subs.append(('⑤ R2 是不可頂替的那一案 ⇒ R2 命中必須漲回去', P if r2 and r2[0]['下病後命中'] > r2[0]['基線命中'] else F, 'R2(基線, 下病後, 工具的翻紅旗:要命中漲且量到病字串)%s' % [(c['基線命中'], c['下病後命中'], c['翻紅']) for c in r2]))
    no = [c['案'] for c in r['案'] if not c['翻紅']]
    subs.append(('⑥ 沒翻紅時先分三種(判準空 / 突變抵消 / 母體只砍一處)', P if not no else X, '工具判沒翻紅的案 %s ⇒ 三種都不是,是前提資料不在(見 ①)' % no if no else '0 案(本子項沒有對象)'))
    back = [c['收尾回到基線'] for c in r['案']]
    return subs, '本批重跑另記:收尾複驗回到基線 %s;紅向在 9_待刪 樹複本上下病' % back


# ───────────────────────── 30 · §5-9-7-7 ─────────────────────────
def seg15():
    s = spec()
    _, sec = section(s, r'5-9-7-7 ')
    rows = table_rows(sec)
    pages = [int(r[1]) for r in rows if len(r) > 2 and r[1].isdigit()]
    subs = [('① 8 種逐種有【幾頁】與【出現在】兩欄', P if len(rows) == 8 and len(pages) == 8 and all(r[2] for r in rows) else F,
             '5-9-7-7 表 %d 列;幾頁 %s' % (len(rows), pages))]
    a3 = json.load(io.open(os.path.join(ARCH, 'C948_白名單掃描_實得_after3.json'), encoding='utf-8'))
    h, n = a3['合計']['命中合計'], len(a3['命中字面'])
    sp = sum(x['頁數'] for x in a3['命中字面'])
    subs.append(('② 命中合計 27 與不同字面 8 種,而【幾頁】合計 = 10,三個數對得起來', P if (h, n, sum(pages), sp) == (27, 8, 10, 10) else F,
                 'C-948 收尾落檔 after3.json 命中合計 %d / 字面 %d 種 / 頁數合計 %d;表上幾頁合計 %d(27 = 四角色各自命中加總,10 = 不同頁)' % (h, n, sp, sum(pages))))
    subs.append(('③ 恰好兩堆:C 堆 2 種 + fail-loud/權限/母體空 6 種 = 8', P if '2 種' in sec and '6 種' in sec and len(rows) == 8 else F,
                 '段內寫 C 堆 2 種:%s、fail-loud 6 種:%s;表 %d 列' % ('2 種' in sec, '6 種' in sec, len(rows))))
    has_tab, hit = open_table_rows()
    subs.append(('④ 根因指回 5-9-6-5,而 02_OUT 的開放問題狀態表上找得到對應那一列', P if '5-9-6-5' in sec and hit else F,
                 '段內指 5-9-6-5:%s;現行 02_OUT 有開放問題狀態表 %s;歸檔全文那張表提到 fail-loud / 說明文字 的列 %s' % ('5-9-6-5' in sec, has_tab, hit or '0 列')))
    lit = {'需要管理員或主管權限': '需要管理員或主管權限', '需要管理員權限': '需要管理員權限', '讀取狀態失敗': '讀取狀態失敗',
           '尚無 DS-04 版本': '尚無 DS-04 版本', '單位本月未匯入': '單位本月未匯入', '缺 model_id': '缺 model_id',
           '需要 經理 / 管理員 權限才能檢視審核佇列': '需要 經理 / 管理員 權限才能檢視審核佇列'}
    got = {k: grep_prod(v) for k, v in lit.items()}
    miss = [k for k, v in got.items() if not v]
    subs.append(('⑤ 那 8 種字面現在仍在產品碼裡 grep 得到(少一種就要指得到哪一則裁定准它消失)', P if not miss else F,
                 '產品碼(HEAD)逐字命中:%s;找不到的 %s(兩種 JSON 那一列以伺服器端中文字面 grep;「⚠ 11 單位…」那一句是 JS 拼的,grep 固定段)'
                 % ({k: sum(v.values()) for k, v in got.items()}, miss or '0')))
    d = scan_tot()
    return subs, '另記本批沙盒現數:命中合計 %d、不同字面 %d 種(與 C-948 收尾 27 / 8 不同母體:沙盒帳號與 5140 複本資料)' % (d['合計']['命中合計'], len(d['命中字面']))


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
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    for k in a.seg or sorted(SEGS):
        if not a.redo and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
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
            print('   %s %s —— %s' % (s[1], s[0], s[2][:700]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
