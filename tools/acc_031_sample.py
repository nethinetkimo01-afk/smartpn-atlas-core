# -*- coding: utf-8 -*-
"""往來 031 第二項:「已實作 326」抽 30 條,逐條照驗收方式欄真的跑一次(分段,一條一段)。

判法先寫死在 DC\\5_產出\\031_往來\\抽驗\\判法_先寫死_20261024.md:
  子項記 過 / 不合 / 跑不了;任一不合 ⇒ 不符;無不合但有跑不了 ⇒ 驗收欄本身不可執行;全過 ⇒ 符合。
樣本:樣本_第1次.json(tools/sample_031_impl.py,seed 20261024)。
結果:抽驗結果_第1次.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。
真庫只做唯讀線上複本(9_待刪\\031_acc\\),破壞只在複本上。

用法:python tools/acc_031_sample.py [--seg N ...] [--redo]
"""
import argparse
import datetime
import io
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
OUT = os.path.join(DC, '5_產出', '031_往來', '抽驗')
SAMPLE = os.path.join(OUT, '樣本_第1次.json')
RES = os.path.join(OUT, '抽驗結果_第1次.jsonl')
BOX = os.path.join(r'D:\smartpn-station\沙盒', '031_acc')
STATION_DB = r'D:\smartpn-station\station.db'
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
V3 = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v3.md')
P, F, X = '過', '不合', '跑不了'


def head():
    return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                          encoding='utf-8').stdout.strip()


def db_copy(name):
    os.makedirs(BOX, exist_ok=True)
    dst_p = os.path.join(BOX, name)
    if os.path.exists(dst_p):
        os.remove(dst_p)
    src = sqlite3.connect('file:%s?mode=ro' % STATION_DB.replace('\\', '/'), uri=True)
    dst = sqlite3.connect(dst_p)
    src.backup(dst)
    src.close()
    return dst, dst_p


def cols(c, t):
    return [r[1] for r in c.execute('PRAGMA table_info(%s)' % t)]


def has_table(c, t):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone() is not None


def grep_file(path, pat):
    txt = io.open(path, encoding='utf-8', errors='replace').read().split('\n')
    return [(i, ln) for i, ln in enumerate(txt, 1) if pat in ln]


# ───────────────────────── 各段 ─────────────────────────

IE_TABLES = ['model_ie_process', 'model_ie_post_value', 'model_ie_process_group', 'model_ie_group_headcount', 'ie_stage']
MONTHLY = ['移出部件', '各部門生產目標', '當月數量', '機台數', '工作天', '日工時']   # 13-4-1 表,逐字


def monthly_hits(c):
    hits, missing = [], []
    for t in IE_TABLES:
        if not has_table(c, t):
            missing.append(t)
            continue
        cs = cols(c, t)
        for m in MONTHLY:
            if m in cs:
                hits.append('%s.%s' % (t, m))
    return hits, missing


def seg_monthly(full):
    """第 2 條(§第十四部)與第 18 條(§13-4-3)共用:五張表 × 六名 PRAGMA。full=True 才跑第十四部的 ③④⑤。"""
    subs = []
    c, p = db_copy('s_monthly.db')
    hits, missing = monthly_hits(c)
    n_cells = (len(IE_TABLES) - len(missing)) * len(MONTHLY)
    subs.append(('① 五張表 × 六個月度欄名(13-4-1 逐字)PRAGMA 命中 0', P if not hits and not missing else (F if hits else X),
                 '量得到 %d 格;命中 %s;不存在的表 %s' % (n_cells, hits, missing)))
    if full:
        subs.append(('② 原寫兩張表不存在、12 格量不到', P if not missing else X,
                     'model_ie_process_group / model_ie_group_headcount 現查%s ⇒ 12 格已回到①量過(F-168)'
                     % ('都存在' if not missing else '仍缺 %s' % missing)))
    # ③ 紅向:每張存在的表各寫入一個月度欄(複本)⇒ ① 必紅;④ 對照:寫入非月度欄 ⇒ 0
    flipped, ctrl = 0, 0
    for t in IE_TABLES:
        if not has_table(c, t):
            continue
        base = cols(c, t)
        c.execute('ALTER TABLE %s ADD COLUMN "工作天" REAL' % t)
        assert cols(c, t) != base, '破壞沒下成功'
        h, _ = monthly_hits(c)
        flipped += 1 if any(x.startswith(t + '.') for x in h) else 0
    c.commit()
    c2, p2 = db_copy('s_monthly_ctrl.db')
    for t in IE_TABLES:
        if not has_table(c2, t):
            continue
        c2.execute('ALTER TABLE %s ADD COLUMN "ctrl_not_monthly" REAL' % t)
        h, _ = monthly_hits(c2)
        ctrl += 1 if any(x.startswith(t + '.') for x in h) else 0
    c2.commit()
    n_exist = len(IE_TABLES) - len(missing)
    if full:
        subs.append(('③ 紅向:每張存在的表寫入一個月度欄 ⇒ 翻紅張數 = 存在張數', P if flipped == n_exist else F,
                     '翻紅 %d / 存在 %d' % (flipped, n_exist)))
        subs.append(('④ 對照組:寫入非月度欄 ⇒ 翻紅 0', P if ctrl == 0 else F, '翻紅 %d' % ctrl))
        # ⑤ ③ 翻紅那一刻 ⇒ 出包 0 次:現行唯一的 schema 守門 release_gate.check_schema 拿被寫入月度欄的複本去跑
        c.close()
        sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
        import release_gate
        ok, probs, _ = release_gate.check_schema(p)
        subs.append(('⑤ ③ 翻紅那一刻 ⇒ 出包 0 次(停止出包)', F if ok else P,
                     'release_gate.check_schema(加了月度欄的複本) ok=%s problems=%s;該函式 docstring「多出來的一律放行」;'
                     'repo 內 *.py 搜「月度欄 / 13-4-1 / 13-4-3」0 個檔 ⇒ 沒有任何一道會因月度欄停出包' % (ok, probs[:3])))
    else:
        c.close()
    c2.close()
    return subs


def seg02():
    return seg_monthly(True), '五張表現在都存在;另記:model_ie_process 有 machine_qty 欄(13-4-1 #4「機台數」是不是指它,條文只給中文名,不自判)'


def seg18():
    subs = seg_monthly(False)
    subs.append(('(條文表名後的「…」)五張以外要量哪幾張', X, '驗收欄自己寫「要 Jim 裁範圍,不自己加表」'))
    return subs, ''


def seg03():
    subs = []
    # C-972 那一版的三處(白名單六類 / 長度門檻 8 / 那五個字元):要拿 C-972 版掃描器或其輸出來比
    cands = [os.path.join(DC, '3_過程', f) for f in os.listdir(os.path.join(DC, '3_過程'))
             if re.match(r'_c97[0-2]_scan\.out$', f) or ('c972' in f.lower() and 'whitelist' in f.lower())]
    scanner = [f for f in subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n')
               if '_c953_whitelist' in f]
    subs.append(('① 三處對 C-972 那一版逐字比 ⇒ 加 0 刪 0', X,
                 'C-972 那一版查不到:3_過程 掃描輸出只有 _c973~_c976_scan.out(C-972 之後),C-972 版 %s;'
                 '掃描器 _c953_whitelist.py 不在 repo(%s);判準源檔 01_IN_2026-09-04_說明文字判準改白名單.md 不在 2_指令\\'
                 % ('0 份' if not cands else cands, scanner or '0 個')))
    return subs, '另記:_c973~_c976 四份輸出的判準行(長度門檻 8;整句命中字元 →;=(【;六類)逐字相同'


def seg28():
    subs = []
    rows = [('讀取狀態失敗：需要管理員或主管權限', 17), ('需要管理員或主管權限', 10), ('尚無 DS-04 版本', 12),
            ('⚠ 11 單位本月未匯入：CSA、大底課、…、現場技轉/KTHT', None),
            ('缺 model_id：本頁只能從列表雙擊某個 Model 進來（MP 只能按 Model 編輯）', 48),
            ('🔒 需要 經理 / 管理員 權限才能檢視審核佇列。', None), ('目前沒有待審核的送審 🎉', 12)]
    f = os.path.join(DC, '3_過程', 'C953_白名單掃描_實得_c973.json')
    subs.append(('① 七列原文逐字在落檔的字面表裡找得到 7 之 7', X,
                 '落檔字面表 %s %s(_c973_scan.out 末行記的落檔位置)' % (f, '存在' if os.path.exists(f) else '不存在')))
    five = '→;=(【'
    bad = []
    notes = []
    for t, n in rows:
        reason_len = len(t) >= 8
        reason_five = any(ch in t for ch in five)
        if not reason_len or reason_five:
            bad.append(t)
        if n is not None and n != len(t):
            notes.append('「%s」表上長度 %d、實算 %d' % (t, n, len(t)))
    full = '（' in rows[4][0] and '(' not in rows[4][0]
    subs.append(('② 七列命中理由機械重算(長度 ≥ 8 / 那五個字元)與表上相同;第 5 種括號判全形', P if not bad and full else F,
                 '七列都是長度 ≥ 8、0 列含那五個字元;第 5 種括號全形=%s;%s' % (full, ';'.join(notes) or '長度全對')))
    return subs, ''


def last_def_src(path, name):
    import ast
    src = io.open(path, encoding='utf-8').read()
    tree = ast.parse(src)
    defs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
    if not defs:
        return None, 0
    d = defs[-1]                                   # 同名取最後那一支(後面那支蓋掉前面)
    lines = src.split('\n')[d.lineno - 1:d.end_lineno]
    return '\n'.join(lines), len(defs)


DEDUCT = ('moved', '移出', '外移', 'is_checked', 'allocation')


def deduct_hits(body):
    out = []
    for i, ln in enumerate(body.split('\n'), 1):
        code = ln.split('#', 1)[0]
        if any(t in code for t in DEDUCT):
            out.append(i)
    return out


def seed_approved(c, n=3):
    """5140 現在 model_ie_stage_approved 0 筆 ⇒ 列表三欄全空(母體空)。複本上挑工序最多的 n 個 (Model, stage) 造核准版。"""
    picks = c.execute('SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id '
                      'ORDER BY COUNT(normal_time) DESC LIMIT ?', (n,)).fetchall()
    k = 0
    for mid, sid in picks:
        for e in (60, 120):             # 工序列的 eolr 欄在 5140 全是 0(版別不在列上),核准表照兩個 EOLR 各造一筆

            c.execute("INSERT INTO model_ie_stage_approved(model_id, eolr, stage_id, approved_by, approved_at, art) "
                      "VALUES (?,?,?,'acc031',datetime('now'),'')", (mid, e, sid))
            k += 1
    c.commit()
    return picks, k


def sandbox_db_module(name, approved=False):
    """在 9_待刪 複本上 import database(env 指複本)。approved=True 先造核准版。"""
    c, p = db_copy(name)
    if approved:
        seed_approved(c)
    c.close()
    os.environ['ATLAS_DB'] = p
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import database
    return database


def seg05():
    subs = []
    dbpy = os.path.join(ROOT, 'flask_backend', 'database.py')
    hits = {}
    for fn in ('zone_rollup', 'list_ie_models'):
        body, n = last_def_src(dbpy, fn)
        hits[fn] = (deduct_hits(body) if body else None, n)
    ok1 = all(h[0] == [] for h in hits.values())
    subs.append(('① zone_rollup() / list_ie_models() 全函式 body(同名取最後一支)移出扣減運算 = 0', P if ok1 else F,
                 '; '.join('%s(定義 %d 支)命中行 %s(字樣 %s,註解不算)' % (k, v[1], v[0], '/'.join(DEDUCT)) for k, v in hits.items())))
    body, n = last_def_src(dbpy, 'get_bianzhi_detail')
    ch = deduct_hits(body) if body else []
    subs.append(('② 對照組:編制表側那一支找得到扣減', P if ch else F,
                 'get_bianzhi_detail(定義 %d 支)命中 %d 行' % (n, len(ch))))
    db = sandbox_db_module('s05.db', approved=True)
    KEYS = ('cutting', 'stitching', 'assembly')

    def snap():
        r = db.list_ie_models()
        return {(m['model_id'], row['eolr'], k): row.get(k) for m in r['models'] for row in m['rows'] for k in KEYS}
    base = snap()
    nonnull = sum(1 for v in base.values() if v not in (None, 0))
    orig = db.zone_rollup

    hit = [0]

    def deducted(*a, **kw):                         # 紅向:引入扣減(每區理論人數與 IE 秒各扣一成,模擬減掉移出那一份)
        r = orig(*a, **kw)
        if isinstance(r, dict):
            r = dict(r)
            for k in ('theory', 'ie_sec', 'actual'):     # 三欄 = 實際人數加總(list_ie_models L8549 row[seg] = ac)
                if r.get(k):
                    r[k] = r[k] * 0.9
                    hit[0] += 1
        return r
    db.zone_rollup = deducted
    try:
        red = snap()
    finally:
        db.zone_rollup = orig
    changed = sum(1 for k in base if base[k] != red.get(k))
    if nonnull == 0:
        subs.append(('③ 前提:列表三欄有值', X, '造了核准版仍 0 格有值 ⇒ 母體空,不判'))
        return subs, ''
    subs.append(('③ 紅向:在 zone_rollup() 引入扣減 ⇒ 列表 cutting/stitching/Assembly 三欄數字必變', P if changed > 0 else F,
                 '複本 %d 個 Model(造 3 個核准版);三欄有值的格 %d;破壞真的扣到 %d 次;引入扣減後變動 %d 格'
                 '(在函式層量 list_ie_models(),不是瀏覽器畫面)' % (len({k[0] for k in base}), nonnull, hit[0], changed)))
    return subs, ''


class Sandbox:
    """沙盒站:station.db 線上複本 + 另一埠(lc_acceptance.Srv;沙盒內自建五個角色帳號)。5140 本體不動。"""

    def __init__(self, port, approved=False):
        import tempfile
        sys.path.insert(0, ROOT)
        import lc_acceptance as LA
        import c9_acceptance as C9
        self.LA, self.C9 = LA, C9
        os.makedirs(BOX, exist_ok=True)
        os.environ['TEMP'] = os.environ['TMP'] = BOX
        self.tmp = tempfile.mkdtemp(prefix='s%d_' % port, dir=BOX)
        self.srv = LA.Srv(ROOT, port, self.tmp)
        if approved:
            c = sqlite3.connect(self.srv.db)
            seed_approved(c)
            c.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.srv.stop()

    def client(self, role):
        return self.LA.Client(self.srv, role)

    def browser(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self._b = self._pw.chromium.launch()
        return self._b

    def page(self, role):
        ctx, pg = self.C9.login(self._b, self.srv, role)
        return pg

    def close_browser(self):
        self._b.close()
        self._pw.stop()


def git_show(rev, path):
    r = subprocess.run(['git', 'show', '%s:%s' % (rev, path)], cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def seg08():
    subs = []
    CUT = 'e1ead51'                                   # C-953 那一刀(git log -S「已被 IE 秒衍生取代」models.html)
    OLD = '<label>MP（舊層 · 已被 IE 秒衍生取代）→</label>'   # 原檔是全形括號(git show 實查)
    orig = os.path.join(DC, '3_過程', 'C953_ORIG')
    before = git_show(CUT + '^', 'models.html')
    after = git_show(CUT, 'models.html')
    now = io.open(os.path.join(ROOT, 'models.html'), encoding='utf-8', newline='').read()
    n_before = before.count(OLD) if before else -1
    subs.append(('① ㈠ 原檔裡那一段 grep 得到(改前真的有)', P if n_before >= 1 else F,
                 '3_過程\\C953_ORIG %s;改用 git %s^:models.html(那一刀的上一版)命中 %d'
                 % ('存在' if os.path.exists(orig) else '不存在', CUT, n_before)))
    subs.append(('① ㈡ 產品樹現檔 grep 命中 0', P if now.count(OLD) == 0 and '已被 IE 秒衍生取代)→' not in now else F,
                 'models.html(HEAD)命中 %d' % now.count(OLD)))
    keep = {'<label>MP</label>': now.count('<label>MP</label>'), 'mpCell(': now.count('mpCell('),
            'saveMp(': now.count('saveMp('), '存 MP</button>': now.count('存 MP</button>')}
    blk = now[max(0, now.find('<label>MP</label>') - 600):now.find('<label>MP</label>')]
    cm = [ln.strip() for ln in blk.split('\n') if ln.strip().startswith('//')]
    cm3 = [c for c in cm if ('舊層' in c or '已被' in c or 'PENDING_RELEASE' in c)]
    subs.append(('① ㈢ 該留著的仍在(MP / mpCell() / saveMp() / 存 MP 鈕 / 同段 3 行 // 註解)',
                 P if all(keep.values()) and len(cm3) == 3 else F, '%s;同段 // 註解(舊層 / 已被 / PENDING_RELEASE)%d 行' % (keep, len(cm3))))
    subs.append(('② 下刀前命中恰好 1 段', P if n_before == 1 else F, '改前命中 %d 段' % n_before))
    spec = io.open(SPEC, encoding='utf-8').read()
    why = '`→` 一併拿掉:★它是【整句命中字元】之一'
    subs.append(('③ → 一併拿掉的理由要寫著', P if why.replace('`', '') in spec.replace('`', '').replace('★', '') or
                 '一併拿掉:★它是【整句命中字元】之一' in spec else F, '10_SPEC 5-9-8-4 程式碼區塊第 2 行'))

    def eol(s):
        crlf = s.count('\r\n')
        return crlf, s.count('\n') - crlf
    eb, ea = eol(before or ''), eol(after or '')
    subs.append(('⑤ models.html 改前改後行尾兩個數(CRLF, 裸LF)相同', P if eb == ea else F, '改前 %s / 改後 %s' % (eb, ea)))
    # ④ 對照組:那顆【存 MP】鈕按下去仍存得住(真畫面,manager)
    with Sandbox(5891) as sb:
        b = sb.browser()
        try:
            pg = sb.page('manager')
            pg.goto(sb.srv.base + '/models')
            pg.wait_for_selector('button:has-text("存 MP")', timeout=30000)
            btn = pg.locator('button:has-text("存 MP")').first
            oc = btn.get_attribute('onclick')
            mid = int(re.search(r'saveMp\((\d+)\)', oc).group(1))
            inp = pg.locator('#mp_cutting_mp_%d' % mid)
            inp.fill('7.25')
            btn.click()
            pg.wait_for_timeout(2500)
            c = sqlite3.connect(sb.srv.db)
            got = c.execute('SELECT cutting_mp FROM model WHERE id=?', (mid,)).fetchone()
            c.close()
            ok = got is not None and got[0] is not None and abs(float(got[0]) - 7.25) < 1e-9
            subs.append(('④ 對照組:【存 MP】鈕按下去仍存得住(真畫面 manager /models)', P if ok else F,
                         'model %d 填 7.25 按存 MP ⇒ 庫裡 cutting_mp = %s' % (mid, got)))
        finally:
            sb.close_browser()
    return subs, '㈠ 用 git 上一版代替 C953_ORIG(那個檔查不到)'


def spec_sections(path):
    """回 [(行號, 所屬節號, 行)];節號取最近一個 ##~#### 標題的 N-N…。"""
    out, sec = [], None
    for i, ln in enumerate(io.open(path, encoding='utf-8', errors='replace').read().split('\n'), 1):
        m = re.match(r'^#{2,4} (\d+-\d+[\w-]*)', ln)
        if m:
            sec = m.group(1)
        out.append((i, sec, ln))
    return out


def seg13():
    subs = []
    PH = '送審審核與鎖定版'
    hits = [(i, s) for i, s, ln in spec_sections(SPEC) if PH in ln]
    in83 = [h for h in hits if h[1] == '8-3']
    subs.append(('① grep -n "%s" 10_SPEC.md ⇒ 2 行、且都落在 8-3' % PH, P if len(hits) == 2 and len(in83) == 2 else F,
                 '命中 %d 行 %s;落在 8-3 的 %d 行(其中 51-9 自己的引文與驗收句也含這串字)' % (len(hits), hits, len(in83))))
    pc = {}
    for rel in ('flask_backend/database.py', 'ie_cell_detail.html'):
        pc[rel] = [i for i, _ in grep_file(os.path.join(ROOT, rel.replace('/', os.sep)), PH)]
    subs.append(('② 產品碼那兩處 grep 得到(程式那一刀之前)', P if all(pc.values()) else F, '%s' % pc))
    subs.append(('③ 8-3 與版本線上一版逐行相同', X,
                 '51 部寫於 2026-10-05(修正單 20261005);10_SPEC 不在 git,_ARCHIVE\\spec_改前備份_20261012 是 10-12 的版本(在 51 部之後),'
                 '10-05 以前那一版查不到'))
    return subs, ''


def seg16():
    subs = []
    v3 = io.open(V3, encoding='utf-8').read()
    i = v3.find('#### 38-3-1-b ★那 6 種')
    blk = v3[i:i + 3000]
    kinds = {}
    for k in ('4 生產目標', '6 總共時間', '10 190 換算', '11 分區小計', '12 合併後小計', '13 總 MP'):
        m = re.search(r'^ ?%s\s+(\S.*)$' % re.escape(k), blk, re.M)
        kinds[k] = bool(m and m.group(1).strip())
    subs.append(('① 六種逐種印得出【去處 / 依據】', P if all(kinds.values()) else F, '%s' % kinds))
    out_now = io.open(os.path.join(DC, '2_指令', '02_OUT.md'), encoding='utf-8').read()
    arch = os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md')
    out_old = io.open(arch, encoding='utf-8').read() if os.path.exists(arch) else ''
    row_now = ('生產目標' in out_now) and ('總共時間' in out_now)
    row_old = ('生產目標' in out_old) or ('總共時間' in out_old)
    dbpy = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read()
    code = ('def production_target_for_model' in dbpy, dbpy.count('total_machine_time'))
    subs.append(('② 卡住那兩種:02_OUT 那一列還在 + production_target_for_model() 與 total_machine_time 都還在碼上',
                 P if row_now and code[0] and code[1] else F,
                 '2_指令\\02_OUT.md 含「生產目標」與「總共時間」=%s(該檔 2026-10-08 整理成只留未結);歸檔全文 %s 含=%s;'
                 'database.py production_target_for_model=%s、total_machine_time %d 處' % (row_now, os.path.basename(arch), row_old, code[0], code[1])))
    m1 = re.search(r'蓋住 13 種裡的 \*\*(\d+) 種\*\*', blk)
    m2 = re.search(r'蓋住 `10` `11` `12` `13`', blk)
    m3 = re.search(r'`4` `6` ★★兩種', blk)
    tot = (int(m1.group(1)) if m1 else 0) + (4 if m2 else 0) + (2 if m3 else 0)
    subs.append(('③ 第一層 + 第二層 + 沒有母體的種數 = 13', P if tot == 13 else F, '%s + %s + %s = %d' % (
        m1.group(1) if m1 else '?', 4 if m2 else '?', 2 if m3 else '?', tot)))
    return subs, '另記:11 分區小計的去處 get_ie_zone_subtotal(),同號 #2 那一條自己記「產品裡沒有這一支」'


def sha16(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:16]


def seg12():
    import shutil
    import time
    import urllib.request
    subs = []
    db0 = sha16(STATION_DB)
    h = json.loads(urllib.request.urlopen('http://127.0.0.1:5140/api/health', timeout=10).read().decode('utf-8'))
    ok1 = (not h.get('stale')) and h.get('build') == h.get('build_at_start')
    # ② 開發站起得來:照 _devstation\_start_dev_5150.cmd 的環境起(庫改用它那顆庫的複本,不動開發站本身的庫)
    dev = os.path.join(ROOT, '_devstation')
    os.makedirs(BOX, exist_ok=True)
    ddb = os.path.join(BOX, 's12_station_dev.db')
    src = sqlite3.connect('file:%s?mode=ro' % os.path.join(dev, 'flask_backend', 'data', 'station_dev.db').replace('\\', '/'), uri=True)
    dst = sqlite3.connect(ddb)
    src.backup(dst)
    src.close()
    dst.close()
    PORT = 5150
    env = dict(os.environ, ATLAS_PORT=str(PORT), ATLAS_DB=ddb, ATLAS_PACK_DIR=os.path.join(dev, '_packs'),
               ATLAS_DB_KIND='production', PYTHONIOENCODING='utf-8',
               ATLAS_BACKUP_DIR=os.path.join(BOX, 's12_bk'), ATLAS_BACKUP_SHARE=os.path.join(BOX, 's12_share'))
    log = open(os.path.join(BOX, 's12_dev.log'), 'w', encoding='utf-8', errors='replace')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(dev, 'flask_backend'), env=env,
                         stdout=log, stderr=subprocess.STDOUT)
    st = None
    try:
        for _ in range(120):
            if p.poll() is not None:
                break
            try:
                st = urllib.request.urlopen('http://127.0.0.1:%d/login' % PORT, timeout=3).status
                break
            except Exception:
                time.sleep(0.5)
    finally:
        p.kill()
        p.wait(timeout=30)
        log.close()
    db1 = sha16(STATION_DB)
    subs.append(('① 5140 只能透過更新鍵改變:程式檔與庫刀前刀後逐值相同', P if ok1 and db0 == db1 else F,
                 '5140 /api/health:build=%s、build_at_start=%s、stale=%s「%s」、started_at=%s;station.db sha256[:16] 本段前後 %s / %s'
                 % (h.get('build'), h.get('build_at_start'), h.get('stale'), h.get('stale_note'), h.get('started_at'), db0, db1)))
    subs.append(('② 開發站起得來:GET /login 200,埠 ≠ 5000 / 5140 / 129', P if st == 200 and PORT not in (5000, 5140) else F,
                 '照 _start_dev_5150.cmd 的環境起(庫用複本):埠 %d、/login = %s' % (PORT, st)))
    hits = {}
    for rel in (os.path.join('2_指令', '02_OUT.md'), os.path.join('1_規格', 'IE交接說明.md')):
        hits[rel] = [i for i, _ in grep_file(os.path.join(DC, rel), str(PORT))]
    subs.append(('③ 埠號寫進兩份(02_OUT.md、IE交接說明.md 各 ≥ 1 處)', P if all(hits.values()) else F, '%s' % hits))
    return subs, ''


CUT_ORDER = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工', '品包']


def seg14():
    subs = []
    got = {}
    with Sandbox(5892) as sb:
        b = sb.browser()
        try:
            pg = sb.page('manager')
            for mid in (58, 89):
                pg.goto(sb.srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid)
                pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                pg.wait_for_timeout(800)
                zs = pg.evaluate("()=>{const o=[];document.querySelectorAll('#grid tr[data-zone]').forEach(t=>{"
                                 "const z=t.getAttribute('data-zone');if(o[o.length-1]!==z&&!o.includes(z))o.push(z)});return o}")
                got[mid] = zs
        finally:
            sb.close_browser()
    ok1 = all(v == CUT_ORDER for v in got.values()) and got
    subs.append(('① 裁斷頁籤分區順序逐一等於 裁斷機 → … → 其它直工 → 品包(真畫面 /ie-edit 裁斷頁籤)',
                 P if ok1 else F, '%s' % got))
    ok2 = all(v and v[-1] == '品包' and '其它直工' in v and v.index('其它直工') == len(v) - 2 for v in got.values()) and got
    subs.append(('② 品包在其它直工之下、是裁斷頁籤最後一區', P if ok2 else F, '各 Model 最後兩區 %s' % {k: v[-2:] for k, v in got.items()}))
    ok3 = all(v.index('品包') > v.index('其它直工') for v in got.values() if '品包' in v and '其它直工' in v) and got
    subs.append(('③ 品包沒有排在其它直工之前', P if ok3 else F, ''))
    return subs, '畫面上 #grid tr[data-zone] 依 DOM 順序去重'


def seg21():
    subs = []
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import acc_029_lock_entry as L29
    with Sandbox(5893) as sb:
        res = L29.measure(sb.srv, L29.NEW_SCOPE, 'acc031')
        cells = {('%s %s' % k): (None if v is None else len(v)) for k, v in res.items()}
        ok1 = bool(cells) and all(v == 0 for v in cells.values()) and len(cells) == 6
        subs.append(('① manager / admin 各登一次,/ie-list(右鍵)、/ie-edit、/ie/<id>/detail 鎖定 / 解鎖節點數 = 0(029 補後三頁)',
                     P if ok1 else F, '%s(用 tools\\acc_029_lock_entry.measure,前提逐格斷言)' % cells))
        # ② manager 核准一筆送審之後,那一版畫面上是鎖定版
        c = sqlite3.connect(sb.srv.db)
        eid = c.execute("SELECT id FROM sys_users WHERE username=?", (sb.LA.USERS['editor'][0],)).fetchone()[0]
        mid, sid = c.execute('SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id '
                             'ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()
        # 5140 的 96 個 Model 全部 model_key 空白 ⇒ 指派前提 ASSIGN_PRECONDITION 擋下;複本上補一個 key 造前提
        n_key = c.execute("SELECT SUM(COALESCE(model_key,'')<>'') FROM model").fetchone()[0]
        c.execute("UPDATE model SET model_key='ACC031-%d' WHERE id=?" % mid, (mid,))
        c.commit()
        c.close()
        m = sb.client('manager')
        st_a, j_a = m.call('POST', '/api/model/%d/assign' % mid, {'user_id': eid})
        e = sb.client('editor')
        st_s, j_s = e.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': 120})
        st_q, j_q = m.call('GET', '/api/ie/review/queue')
        rv = [r for r in (j_q.get('reviews') or []) if r.get('model_id') == mid]
        why = '(5140 有 model_key 的 Model %s 個,複本補 1 個)assign %s %s;submit %s %s;queue 該 Model %d 筆' % (
            n_key, st_a, str(j_a)[:80], st_s, str(j_s)[:160], len(rv))
        if st_s != 200 or not rv:
            subs.append(('② manager 核准一筆送審之後,那一版畫面上是鎖定版', X,
                         '前提沒造出來(送審沒成):%s ⇒ 不判' % why))
            return subs, ''
        rid = rv[0]['id']
        st_p, j_p = m.call('POST', '/api/ie/review/%d/approve' % rid, {'confirm': True})
        b = sb.browser()
        try:
            pg = sb.page('manager')
            pg.goto(sb.srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid)
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1500)
            txt = pg.evaluate("()=>document.body.innerText")
        finally:
            sb.close_browser()
        locked = ('鎖定版' in txt) or ('已核准' in txt) or ('🔒' in txt)
        c = sqlite3.connect(sb.srv.db)
        appr = c.execute('SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', (mid, sid)).fetchone()[0]
        c.close()
        snippet = [ln for ln in txt.split('\n') if '鎖定' in ln or '核准' in ln][:4]
        subs.append(('② manager 核准一筆送審之後,那一版畫面上是鎖定版', P if (st_p == 200 and locked and appr) else F,
                     '%s;approve %s %s;庫 model_ie_stage_approved 該版 %d 筆;編輯頁含鎖定字樣 %s' % (why, st_p, str(j_p)[:120], appr, snippet)))
    return subs, ''


def prep_assigned(sb):
    """複本上挑工序最多的 Model、補 model_key、manager 指派給 editor。回 (model_id, stage_id)。"""
    c = sqlite3.connect(sb.srv.db)
    eid = c.execute("SELECT id FROM sys_users WHERE username=?", (sb.LA.USERS['editor'][0],)).fetchone()[0]
    mid, sid = c.execute('SELECT model_id, stage_id FROM model_ie_process GROUP BY model_id, stage_id '
                         'ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()
    c.execute("UPDATE model SET model_key='ACC031-%d' WHERE id=?" % mid, (mid,))
    c.commit()
    c.close()
    st, j = sb.client('manager').call('POST', '/api/model/%d/assign' % mid, {'user_id': eid})
    assert st == 200 and j.get('ok'), ('指派前提沒造出來', st, j)
    return mid, sid


def seg26():
    subs = []
    with Sandbox(5894) as sb:
        mid, sid = prep_assigned(sb)
        c = sqlite3.connect(sb.srv.db)
        n0 = {t: c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0] for t in ('ie_stage', 'model_ie_stage')}
        c.close()
        b = sb.browser()
        try:
            pg = sb.page('editor')
            url = sb.srv.base + '/ie-edit?model_id=%d&eolr=120&segment=cutting' % mid
            cnt = "()=>{const s=document.getElementById('stage-sel');return s?s.options.length:-1}"
            pg.goto(url)
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1000)
            o0 = pg.evaluate(cnt)
            st, j = pg.evaluate("async(a)=>{const r=await fetch('/api/model/'+a[0]+'/ie_stages',{method:'POST',"
                                "headers:{'Content-Type':'application/json'},body:JSON.stringify({stage_name:'acc031新版',stage_id:a[1]})});"
                                "return [r.status, await r.json()]}", [mid, sid])
            pg.goto(url)
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1000)
            o1 = pg.evaluate(cnt)
            pg.reload()
            pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            pg.wait_for_timeout(1000)
            o2 = pg.evaluate(cnt)
        finally:
            sb.close_browser()
        c = sqlite3.connect(sb.srv.db)
        n1 = {t: c.execute('SELECT COUNT(*) FROM %s' % t).fetchone()[0] for t in ('ie_stage', 'model_ie_stage')}
        nid = j.get('stage_id') or j.get('id')
        appr = c.execute('SELECT is_approved FROM model_ie_stage WHERE id=?', (nid,)).fetchone() if nid else None
        c.close()
        subs.append(('① 建版 ⇒ `ie_stage` +1 列 → 版本下拉多一項 → 重整仍在',
                     P if (n1['ie_stage'] - n0['ie_stage'] == 1 and o1 == o0 + 1 and o2 == o1) else F,
                     '建版(editor,走畫面「另存新版」同一支 POST /api/model/<id>/ie_stages)%s %s;ie_stage %d→%d、model_ie_stage %d→%d;'
                     '版本下拉 %d → %d → 重整 %d' % (st, str(j)[:100], n0['ie_stage'], n1['ie_stage'], n0['model_ie_stage'],
                                                 n1['model_ie_stage'], o0, o1, o2)))
        subs.append(('② 新版的 is_approved = 0', P if appr is not None and (appr[0] or 0) == 0 else F,
                     'model_ie_stage id=%s is_approved=%s' % (nid, appr)))
    return subs, '驗收欄寫的是 `ie_stage`(header 路的表);Model 路建版寫 `model_ie_stage`,兩張都量、照驗收欄字面判'


def ctx_items(pg, base, mid):
    pg.goto(base + '/ie-list')
    pg.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
    tr = pg.locator('#grid tbody tr.mrow[data-model="%d"]' % mid).first
    tr.click(button='right')
    pg.wait_for_timeout(500)
    return pg.evaluate("()=>[...document.querySelectorAll('#ctx [id]')].map(e=>e.id)")


def seg11():
    subs = []
    with Sandbox(5895) as sb:
        mid, sid = prep_assigned(sb)
        c = sqlite3.connect(sb.srv.db)
        hids = sorted(r[0] for r in c.execute('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', (mid,)))
        r0 = c.execute('SELECT COUNT(*) FROM ie_review').fetchone()[0]
        c.close()
        b = sb.browser()
        try:
            pe = sb.page('editor')
            items_e = ctx_items(pe, sb.srv.base, mid)
            st, j = pe.evaluate("async(m)=>{const r=await fetch('/api/model/'+m+'/review/submit',{method:'POST',"
                                "headers:{'Content-Type':'application/json'},body:'{}'});return [r.status, await r.json()]}", mid)
            pm = sb.page('manager')
            items_m = ctx_items(pm, sb.srv.base, mid)
        finally:
            sb.close_browser()
        c = sqlite3.connect(sb.srv.db)
        r1 = c.execute('SELECT COUNT(*) FROM ie_review').fetchone()[0]
        pend = c.execute("SELECT COUNT(*) FROM ie_review WHERE status='pending'").fetchone()[0]
        c.close()
        ok1 = st == 200 and j.get('count') == 1 and sorted(j.get('header_ids') or []) == hids and r1 - r0 == 1 and pend >= 1
        subs.append(('① 右鍵【送審】⇒ 200 且 count 1 / header_ids = 我送的那顆 → ie_review +1 列 status = pending',
                     P if ok1 and 'ctx-review' in items_e else F,
                     'editor 右鍵選單 %s;送審(右鍵那一項呼叫的同一支 POST /api/model/<id>/review/submit)%s count=%s header_ids=%s(該 Model %s);'
                     'ie_review %d→%d、pending %d' % (items_e, st, j.get('count'), j.get('header_ids'), hids, r0, r1, pend)))
        m = sb.client('manager')
        sq, jq = m.call('GET', '/api/ie/review/queue')
        rv = [r for r in (jq.get('reviews') or []) if r.get('model_id') == mid]
        subs.append(('② manager 的審核佇列看得到那一筆', P if rv else F, 'queue %s,該 Model %d 筆' % (sq, len(rv))))
        subs.append(('③ 送審完全不擋:有空格的版本送 ⇒ 照樣 200', P if st == 200 and j.get('incomplete') else (X if st == 200 else F),
                     '同一筆送審:status %s、incomplete=%s、missing %d 格(該版本來就有空格)' % (st, j.get('incomplete'), len(j.get('missing') or []))))
        sm, jm = m.call('POST', '/api/model/%d/review/submit' % mid, {})
        g85 = ('ctx-review' in items_m) and sm == 403
        subs.append(('④ G-85:manager 右鍵選單上有【送審】而後端 403(現在量得到會紅)', F if g85 else P,
                     'manager 右鍵選單 %s;manager 打送審 %s' % (items_m, sm)))
        rid = rv[0]['id'] if rv else None
        sa, ja = m.call('POST', '/api/ie/review/%d/approve' % rid, {'confirm': True}) if rid else (None, {})
        e = sb.client('editor')
        s_m, j_m = e.call('POST', '/api/model/%d/review/submit' % mid, {})
        s_h, j_h = e.call('POST', '/api/ie/review/submit', {'header_id': hids[0] if hids else None, 'stage_id': None})
        blocked_m = s_m != 200 or not j_m.get('ok', True)
        blocked_h = s_h != 200 or not j_h.get('ok', True)
        subs.append(('⑤ 鎖定期間送審要擋,兩條路各量一次(Model 路 / header 路 /api/ie/review/submit)',
                     P if (sa == 200 and blocked_m and blocked_h) else F,
                     '核准(上鎖)%s;鎖定後 Model 路 %s %s;header 路 %s %s' % (sa, s_m, str(j_m)[:90], s_h, str(j_h)[:90])))
    return subs, ''


def raw_get(cl, path):
    try:
        r = cl.op.open(cl.srv.base + path, timeout=120)
        return r.status, r.headers.get('Content-Type', ''), r.read()
    except urllib_error() as e:
        return e.code, e.headers.get('Content-Type', ''), e.read()


def urllib_error():
    import urllib.error
    return urllib.error.HTTPError


def seg15():
    import io as _io
    subs = []
    with Sandbox(5896, approved=True) as sb:
        st, ct, blob = raw_get(sb.client('manager'), '/api/ie/export/capacity')
        head = None
        if st == 200 and 'spreadsheet' in ct:
            import openpyxl
            ws = openpyxl.load_workbook(_io.BytesIO(blob), data_only=True).worksheets[0]
            head = [c.value for c in ws[1]]
        subs.append(('① manager / admin 按【產能導出】⇒ 真的產出檔 → 讀回來內容與畫面逐格相同', X,
                     '檔真的產出(manager %s、%d bytes、表頭 %d 欄 %s…);但現行匯出是「IE 產能彙總表」(2026-10-07 改,ie_list.html L929),'
                     '欄位不是列表畫面上的欄,驗收欄沒寫要對哪一個畫面 ⇒ 逐格比的對象查不到' % (st, len(blob), len(head or []), (head or [])[:6])))
        stv, _, bv = raw_get(sb.client('viewer'), '/api/ie/export/capacity')
        b = sb.browser()
        try:
            pv = sb.page('viewer')
            pv.goto(sb.srv.base + '/ie-list')
            pv.wait_for_selector('#grid tbody tr.mrow[data-model]', timeout=30000)
            pv.wait_for_timeout(800)
            words = pv.evaluate("()=>{const t=[...document.querySelectorAll('button,a')].filter(e=>e.offsetParent!==null)"
                                ".map(e=>(e.textContent||'').trim());const w=['匯出','導出','下載','Export','CSV','Excel'];"
                                "return t.filter(x=>w.some(k=>x.includes(k)))}")
            links = pv.evaluate("()=>[...document.querySelectorAll('a[download],a[href*=export]')].length")
        finally:
            sb.close_browser()
        msg = bv[:200].decode('utf-8', 'replace')
        ok2 = not words and links == 0 and stv == 403 and '無 導出 功能權限' in msg
        subs.append(('② viewer 不得渲染:整頁掃【匯出/導出/下載/Export/CSV/Excel】命中 0、下載連結 0;直打端點 ⇒ 403「無 導出 功能權限」',
                     P if ok2 else F, 'viewer /ie-list 看得到的鈕命中 %s、下載連結 %d;直打 %s「%s」(權限總表 35,2026-10-07 已改成四角色可匯)'
                     % (words, links, stv, msg[:40] if stv != 200 else '(xlsx %d bytes)' % len(bv))))
        subs.append(('③ 錨:同一支端點用 manager 打回 200 / 400,不是 404', P if st in (200, 400) else F, 'manager %s' % st))
    return subs, ''


def seg30():
    import struct
    subs = []
    with Sandbox(5897) as sb:
        m = sb.client('manager')
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()[0]
        c.close()
        res = {}
        for segname in ('cutting', 'stitching', 'assembly', 'stf'):
            st, j = m.call('GET', '/api/model/%d/ie?eolr=120&segment=%s' % (mid, segname))
            res[segname] = (st, j)
    ZK = ('zone_theory', 'zone_ie_sec', 'zone_actual', 'zone_mp')
    SK = ('seg_theory', 'seg_ie_sec', 'seg_actual', 'seg_mp')
    miss, printed, bad2, bad3, obs = [], {}, [], [], []
    for sg, (st, j) in res.items():
        if st != 200:
            miss.append('%s:%s' % (sg, st))
            continue
        zs = j.get('zones') or []
        for k in SK:
            if k not in j:
                miss.append('%s.%s' % (sg, k))
        for z in zs:
            for k in ZK:
                if k not in z:
                    miss.append('%s/%s.%s' % (sg, z.get('zone'), k))
            if 'zone_mp' in z and 'zone_theory' in z and struct.pack('d', float(z['zone_mp'] or 0)) != struct.pack('d', float(z['zone_theory'] or 0)):
                bad3.append('%s/%s zone' % (sg, z.get('zone')))
        printed[sg] = {k: j.get(k) for k in SK}
        dv = j.get('divisor')
        if j.get('seg_ie_sec') is not None and dv:
            calc = j['seg_ie_sec'] / dv
            if j.get('seg_theory') is None or abs(calc - j['seg_theory']) > 1e-9:
                (bad2 if sg == 'stf' else obs).append('%s:seg_ie_sec/divisor=%r vs seg_theory=%r' % (sg, calc, j.get('seg_theory')))
        if 'seg_mp' in j and 'seg_theory' in j and repr(j['seg_mp']) != repr(j['seg_theory']):
            bad3.append('%s seg' % sg)
    subs.append(('① 8 個鍵逐鍵打一次 API 印出回來的值', P if not miss else F, '缺 %s;段層值 %s' % (miss[:8], json.dumps(printed, ensure_ascii=False)[:400])))
    st_s, j_s = res['stf']
    n2 = 1 if st_s == 200 and j_s.get('seg_ie_sec') is not None and j_s.get('divisor') else 0
    subs.append(('② 不得取位:拿 seg_ie_sec 與貼底那個除數自己再算,與回來的值比到 1e-9', (P if not bad2 else F) if n2 else X,
                 '貼底(stf)段 seg_ie_sec=%r、divisor=%r、seg_theory=%r;不合 %s' % (j_s.get('seg_ie_sec'), j_s.get('divisor'), j_s.get('seg_theory'), bad2)))
    subs.append(('③ seg_mp 與 seg_theory 逐位元相同,zone 那一對同理', P if not bad3 else F, '不同 %s' % bad3))
    return subs, 'Model %d、EOLR 120、四段各打一次 /api/model/<id>/ie;驗收欄沒要求、只記不判:其他段 ie_sec÷除數 ≠ theory 的 %s' % (mid, obs)


def seg17():
    subs = []
    os.makedirs(BOX, exist_ok=True)
    env = dict(os.environ, TEMP=BOX, TMP=BOX, PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable, os.path.join('tests', 'test_t1_seven_asserts.py')], cwd=os.path.join(ROOT, 'flask_backend'),
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=900)
    out = r.stdout + r.stderr
    io.open(os.path.join(BOX, 's17_t1.txt'), 'w', encoding='utf-8').write(out)
    tot = re.search(r'T-1 補七條斷言:\s*(\d+) 綠 / (\d+) 紅', out.replace('：', ':'))
    st = {}
    for k in ('A-4e', 'A-4f', 'A-4g', 'A-4h'):
        m = re.search(r'^\s*\[(綠|紅|作廢)\] %s ' % k, out, re.M)
        st[k] = m.group(1) if m else None
    g, rd = (int(tot.group(1)), int(tot.group(2))) if tot else (None, None)
    ok2 = g == 50 and rd == 0 and all(v == '綠' for v in st.values())
    subs.append(('② test_t1_seven_asserts.py 裡 A-4e / A-4f / A-4g / A-4h 各恰 1 處且跑起來綠;總數 50 綠 / 0 紅', P if ok2 else F,
                 '實跑 rc=%s:%s 綠 / %s 紅;%s(輸出 9_待刪\\031_acc\\s17_t1.txt)' % (r.returncode, g, rd, st)))
    pr = io.open(os.path.join(ROOT, '00_HANDOFF', 'PENDING_RULINGS.md'), encoding='utf-8').read()
    subs.append(('③ PR-124 仍在 PENDING_RULINGS 上 ⇒ 撈得到', P if '## PR-124' in pr else F,
                 '00_HANDOFF\\PENDING_RULINGS.md「## PR-124」%s' % ('在' if '## PR-124' in pr else '不在')))
    return subs, '① 逐型打 model_review_precheck() 與 ④ 超界對照組本輪沒跑:② 已不合,判定已定,不影響結果(照實記未跑)'


def seg01():
    """舊系統遷移 §三(驗收 (a)~(n),適用全單)。遷移在 5140 演練(修正單 七「在 5140 演練,不在 129」)⇒ 5140 庫線上複本就是新系統那一側。"""
    subs = []
    c, _ = db_copy('s01.db')
    OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
    n_hdr = c.execute('SELECT COUNT(*) FROM ob_header').fetchone()[0]
    subs.append(('(a) header 121 筆扣掉 1609 之後一筆不少進到新系統', X,
                 '新系統 ob_header %d 筆;舊系統 header 清單要開舊系統或逐一讀 raw\\ 原始檔才數得出(raw\\ 只有 extra_header_* 102 份,'
                 '_匯入統計.json 記「ART一對多整個header 跳過 100 列」)——母體沒寫明是哪一份,不猜' % n_hdr))
    for k, why in (('(b) 每筆每段工序列數與舊系統相同;抽 20 道逐欄比', '要舊系統的列數'),
                   ('(c) 新系統段層人數 = 舊系統 /api/ie/<id>/sum,逐格相同', '要打舊系統(129 現場)'),
                   ('(e) 28 筆無工序的 header 顯示「無IE資料」', '28 筆是哪 28 筆沒有寫明'),
                   ('(j) 每個 editor 看到的鞋型清單與舊系統相同', '要舊系統'),
                   ('(k) 帳號名當密碼登入 → 被要求改密碼…', '要用真帳號的舊密碼登入,密碼不得寫進任何檔'),
                   ('(l) 全庫全日誌掃不到舊系統密碼與憑證', '要舊密碼清單當比對母體(不得落檔)'),
                   ('(n) epph 四欄沒進新系統任何欄位', '要逐欄比對舊值,屬全庫掃描(類 1 重活)')):
        subs.append((k, X, why))
    n1609 = c.execute("SELECT COUNT(*) FROM ob_header WHERE model_name LIKE '%1609%'").fetchone()[0]
    raw_has = any('1609' in f for f in os.listdir(os.path.join(OLD, 'raw'))) or os.path.exists(os.path.join(OLD, '_來源列數統計.json'))
    subs.append(('(f) 修正單點名的 1609 那一個鞋型不在新系統裡;原始撈回的檔案裡還在', P if n1609 == 0 and raw_has else F,
                 '新系統 ob_header 名稱含 1609 的 %d 筆;原始檔(_來源列數統計.json「1609」242 列)在=%s' % (n1609, raw_has)))
    tail = c.execute("SELECT COUNT(*) FROM ob_header WHERE model_name LIKE '%Target Output%'").fetchone()[0] + \
        c.execute("SELECT COUNT(*) FROM model WHERE display_name LIKE '%Target Output%'").fetchone()[0]
    e_null = c.execute('SELECT COUNT(*) FROM ob_header WHERE eolr IS NULL').fetchone()[0]
    subs.append(('(g) 鞋型名沒有「Target Output…」尾巴;EOLR 進到 EOLR 欄位', P if tail == 0 and e_null == 0 else F,
                 '帶尾巴 %d 筆;ob_header.eolr 空 %d 筆' % (tail, e_null)))
    shoes = [r[0] for r in c.execute('SELECT DISTINCT model_name FROM ob_header')]
    names = {r[0] for r in c.execute('SELECT display_name FROM model')}
    no_model = [s for s in shoes if s not in names]
    two = c.execute('SELECT COUNT(*) FROM (SELECT art FROM ob_articles GROUP BY art HAVING COUNT(DISTINCT model_id) > 1)').fetchone()[0]
    subs.append(('(h) 每個鞋型有一個同名 Model,ART 全掛在上面;沒有任何 ART 掛到兩個 Model', P if not no_model and two == 0 else F,
                 '鞋型 %d 個、沒有同名 Model 的 %d 個;掛到兩個以上 Model 的 ART %d 個' % (len(shoes), len(no_model), two)))
    n_u = c.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0]
    roles = dict(c.execute('SELECT role, COUNT(*) FROM sys_users GROUP BY role').fetchall())
    subs.append(('(i) 15 個帳號都在,角色對得上', P if n_u >= 15 else F, '新系統 sys_users %d 個 %s(帳號名不落檔)' % (n_u, roles)))
    view3 = roles.get('read_only', 0)
    subs.append(('(m) tongcai / dianno / dacu 是 viewer、有密碼、台帳標「待轉 unit」;全庫掃不到免密碼帳號', X,
                 'read_only 角色 %d 個(少於 3);逐名對要寫帳號名,帳號名不落檔 —— 只記人數,台帳那一欄要開 129 台帳' % view3))
    c.close()
    return subs, ''


def product_text():
    out = {}
    for f in os.listdir(ROOT):
        if f.endswith(('.html', '.js')):
            out[f] = io.open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()
    for f in ('app.py', 'database.py'):
        out[f] = io.open(os.path.join(ROOT, 'flask_backend', f), encoding='utf-8', errors='replace').read()
    return out


def seg19():
    hits = [f for f in os.listdir(os.path.join(DC, '3_過程'))
            if os.path.isfile(os.path.join(DC, '3_過程', f)) and '740dc6ce' in io.open(os.path.join(DC, '3_過程', f), encoding='utf-8', errors='replace').read()]
    return [('①~⑤ 重截兩張 _viewport 的 sha 不同 / innerText / 不同畫面 sha / 選別度 / 舊 44、51', X,
             '五條都要拿那一輪的截圖檔重算;sha 740dc6ce… / 463c1b85… 的截圖或量表在 3_過程\\ 查到 %d 份 %s,條文沒寫截圖夾路徑' % (len(hits), hits))], ''


def seg29():
    subs = []
    tools = [f for f in subprocess.run(['git', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n') if f]
    use = [f for f in tools if '5-9-6-6' in io.open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read()]
    subs.append(('① 全庫拿本節那 92 種當出口的工具 = 0 支', P if not use else F, 'repo *.py %d 支,引用 5-9-6-6 的 %s' % (len(tools), use)))
    subs.append(('② 四堆逐堆至少一個例,每例在【改後那一趟】的命中字面清單裡找得到', X, '「改後那一趟」的命中字面清單是哪一份檔,條文沒寫;3_過程 的 C953 落檔(C953_白名單掃描_實得_*.json)查不到'))
    v3 = io.open(V3, encoding='utf-8').read()
    i = v3.find('#### 5-9-6-6')
    blk = v3[i:i + 2500]
    ok3 = re.search(r'fail-loud / 空母體那一句\*\* \| ★見 `5-9-6-5`', blk) is not None
    subs.append(('③ fail-loud / 空母體那一堆指回 5-9-6-5,不算進還沒清的', P if ok3 else F, '表上那一列「★見 `5-9-6-5`」%s' % ('在' if ok3 else '不在')))
    pt = '\n'.join(product_text().values())
    ex = [('本段 實際人數 合計(各筆活加總)', '實際人數'), ('MP 彙總(唯讀 · 來自 ob_epph)', 'MP 彙總')]
    res = []
    for orig, field in ex:
        o = orig in pt or orig.replace('(', '（').replace(')', '）') in pt
        f = field in pt
        res.append('%s:原句%s、欄位名%s' % (orig, '在' if o else '不在', '在' if f else '不在'))
    bad = [r for r in res if '原句不在、欄位名不在' in r]
    subs.append(('④ 欄位名夾帶說明那一堆:處置照 5-9-6-1 第 5 條(留欄位名、拿掉夾帶),整條拿掉 = 不合', P if not bad else F, ';'.join(res)))
    return subs, ''


def seg23():
    subs = []
    secs = spec_sections(SPEC)
    r2 = [i for i, s, ln in secs if s and s.startswith('20-3') and '只把 Excel 拿掉' in ln]
    subs.append(('① 20-3 R-2 判準那一句仍在檔上 1 之 1', P if len(r2) >= 1 else F, '10_SPEC 20-3 內含「只把 Excel 拿掉」的行 %s' % r2))
    _, p = db_copy('s23.db')
    env = dict(os.environ, ATLAS_DB=p, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8',
               ATLAS_IE_SPEC_XLSX=os.path.join(BOX, '不存在_IE_spec.xlsx'))
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'acc_031_s23_child.py')], capture_output=True,
                       encoding='utf-8', errors='replace', env=env, timeout=300)
    line = [ln for ln in r.stdout.split('\n') if ln.startswith('ACC031_S23 ')]
    if not line:
        raise RuntimeError('子行程沒有輸出:%s' % (r.stderr[-400:]))
    d = json.loads(line[0][len('ACC031_S23 '):])
    ok2 = d['excel_ok'] is False and d['get_zone_cols'] is None and d['screen_cols'] is None and d['stage_cells'].startswith('丟例外')
    subs.append(('② Excel 拿掉:get_zone_cols() → None · screen_cols() → None · _stage_cells() → 丟例外', P if ok2 else F, '%s' % d))
    ok3 = d.get('guard_found') == 1 and d.get('red_screen_cols') == 14
    subs.append(('③ 一道守衛管兩支:把 ① 那一道拿掉,screen_cols() 當場回到 14 欄', P if ok3 else F,
                 'get_zone_cols 開頭 ie_excel_ok() 守衛 %s 處;拿掉後 screen_cols(cutting, 裁斷機) = %s 欄'
                 '(不再是 None ⇒「一道管兩支」行為成立;數字不是 14:10_SPEC 2-2-1「第 14 欄生產目標拿掉」修正單 20261004 第 11 條)'
                 % (d.get('guard_found'), d.get('red_screen_cols'))))
    htmls = [f for f in os.listdir(ROOT) if f.endswith('.html')]
    n_unr = sum(io.open(os.path.join(ROOT, f), encoding='utf-8', errors='replace').read().count('err.spec.unreadable') for f in htmls)
    dbl = io.open(os.path.join(ROOT, 'flask_backend', 'database.py'), encoding='utf-8').read().split('\n')
    sites = []
    for i, ln in enumerate(dbl):
        if '_stage_cells(' in ln and not ln.lstrip().startswith(('def ', '#')):
            win = dbl[i:i + 6]
            if any(w.strip() == 'except Exception: pass' or (w.strip() == 'except Exception:' and dbl[dbl.index(w) + 1].strip() == 'pass') for w in win):
                sites.append(i + 1)
    subs.append(('④ R-3 仍然不合:html 裡 err.spec.unreadable 0 處,且 _stage_cells 呼叫端的 except Exception: pass 仍在 1 之 1',
                 P if n_unr == 0 and len(sites) >= 1 else F, '%d 個 html 命中 %d;呼叫後 6 行內 except…pass 的呼叫點 %s'
                 '(database.py 呼叫點 L6037 旁註「C-831:原本是 except Exception: pass」⇒ 已被別輪改掉,驗收欄自己寫這種情形 = 是別輪做的)'
                 % (len(htmls), n_unr, sites)))
    gap = io.open(os.path.join(DC, '3_過程', '07_GAP.md'), encoding='utf-8').read()
    subs.append(('⑤ R-4 仍在清單等 Jim;R-6 量不到(不碰 129)⇒ 現查 07_GAP G-79 仍在', P if '| **G-79** |' in gap else F,
                 '07_GAP「| **G-79** |」%s;R-6 那一格照條文本來就取不到' % ('在' if '| **G-79** |' in gap else '不在')))
    return subs, ''


def seg24():
    subs = []
    C829 = 'fc74882'          # git log「C-829 G-80: known_zone() 不再讀舊表 ie_process…」
    ns = subprocess.run(['git', 'show', '--numstat', '--format=', C829], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
    diff_db = subprocess.run(['git', 'show', C829, '--', 'flask_backend/database.py'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout
    app_touched = 'flask_backend/app.py' in ns
    subs.append(('① C-829 對 /api/ie_zones 那支 route 的 numstat 0 / 0', P if not app_touched else F, 'C-829 commit %s numstat:%s' % (C829, ns.replace('\n', ' ; '))))
    subs.append(('① A/B 四格逐格相同', X, '/api/ie_zones 現在已收掉(app.py L4089「收掉了,留碑不留碼」),A/B 那四格是 C-829 那一刻的量表,查不到原量表、也打不到那支'))
    subs.append(('② source 那一格與 ie_zones_with_source() 一個字都沒改(C-829 那一刀)', P if 'ie_zones_with_source' not in diff_db else F,
                 'C-829 database.py diff 只動 known_zone()(@@ -2718),含 ie_zones_with_source %d 處' % diff_db.count('ie_zones_with_source')))
    with Sandbox(5898) as sb:
        m = sb.client('manager')
        db = sandbox_db_module('s24.db')
        diff = []
        for segname in ('stitching', 'assembly'):
            st, j = m.call('GET', '/api/model/1/ie?eolr=120&segment=%s' % segname)
            a = [z['zone'] for z in (j.get('zones') or [])]
            b = [z['zone'] for z in (db.get_model_ie_sheet(1, 120, segname).get('zones') or [])]
            diff.append('%s:API %d 區 %s / 函式 %d 區 %s' % (segname, len(a), a, len(b), b))
            if a != b:
                diff[-1] += ' ✗'
    subs.append(('③ /api/model/1/ie 與 get_model_ie_sheet() 兩個口徑各量一次(針車 / 成型),A 與 B 逐格相同', P if not any('✗' in x for x in diff) else F, '; '.join(diff)))
    gap = io.open(os.path.join(DC, '3_過程', '07_GAP.md'), encoding='utf-8').read()
    has = {k: (k in gap) for k in ('R-6', 'R-4')}
    subs.append(('④ R-6 與 R-4 仍不合,07_GAP 上仍在清單', P if all(has.values()) else F, '07_GAP 含 %s' % has))
    return subs, ''


def seg27():
    subs = []
    L = io.open(SPEC, encoding='utf-8', errors='replace').read().split('\n')

    def block(head):
        s = next(i for i, ln in enumerate(L) if ln.startswith(head))
        e = next((i for i in range(s + 1, len(L)) if L[i].startswith('## ') or L[i].startswith('# ')), len(L))
        return L[s:e]
    part = block('## 25-9 ')            # 驗收講的 L-1~L-7 在 25-9(緊接第二十六部標題之前;v3 把它切進第二十六部那一條)
    p249 = block('## 24-9 ')
    subs.append(('① L-1:該輪落檔截圖 0 張,且該輪量表裡 AtlasDialog.alert 仍是替身 1 之 1', X,
                 'C-833(2026-08-23)那一輪的落檔截圖夾與量表,條文沒寫路徑;3_過程 沒有 _c833 開頭的檔'
                 if not any(f.startswith('_c833') for f in os.listdir(os.path.join(DC, '3_過程'))) else '3_過程 有 _c833 檔,但條文沒寫是哪一份'))
    l2 = [ln for ln in part if ln.startswith('L-2')]
    subs.append(('② L-2:驗的是本節落款那一刻它確實只是推論(26-7 收掉一半)', P if l2 and '推論' in ''.join(part[part.index(l2[0]):part.index(l2[0]) + 3]) else F,
                 '第二十六部 L-2 行 %s' % (l2[0][:60] if l2 else '找不到')))
    have = {k: any(ln.startswith(k + ' ') for ln in p249) for k in ('L-1', 'L-3', 'L-6', 'L-7', 'L-4')}
    four = all(have[k] for k in ('L-1', 'L-3', 'L-6', 'L-7'))
    subs.append(('③ L-3:那四條(24-9 L-1 / L-3 / L-6 / L-7)逐條現查仍在 4 之 4;收掉那一半拿 24-9 現查', P if four else F,
                 '24-9 各 L 行在不在 %s(L-4 收掉那一半:24-9 L-4 行仍在檔上=%s,原文不刪)' % ({k: have[k] for k in ('L-1', 'L-3', 'L-6', 'L-7')}, have['L-4'])))
    gap = io.open(os.path.join(DC, '3_過程', '07_GAP.md'), encoding='utf-8').read()
    subs.append(('④ L-5 / L-6 量不到(不碰 129)⇒ 現查 07_GAP G-79 仍在 1 之 1', P if '| **G-79** |' in gap else F, ''))
    t = io.open(os.path.join(ROOT, 'flask_backend', 'tests', 'test_c832_wording_single_source.py'), encoding='utf-8').read()
    imps = re.findall(r'^(?:import|from) (\S+)', t, re.M)
    net = [k for k in ('test_client', 'urlopen', 'requests', 'playwright', 'subprocess') if k in t]
    subs.append(('⑤ L-7:test_c832_wording_single_source.py 真的只讀檔比字串 1 之 1', P if not net else F, 'import %s;網路 / 子行程字樣 %s' % (imps, net)))
    return subs, ''


def seg20():
    subs = []
    has_c974 = any('_c974_muti2' in f for f in subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n'))
    subs.append(('N0 母體:_c974_muti2.py 機械枚舉的支數 = 量表列的支數', X, '_c974_muti2.py 在 repo:%s;3_過程 只有 _c974_scan.out(白名單掃描輸出,不是那支)' % has_c974))
    with Sandbox(5899) as sb:
        b = sb.browser()
        try:
            got = {}
            for role in ('viewer', 'admin'):
                pg = sb.page(role)
                for path in ('/ie/reviews', '/backup-admin'):
                    pg.goto(sb.srv.base + path)
                    pg.wait_for_load_state('networkidle', timeout=30000)
                    pg.wait_for_timeout(1500)
                    got[(role, path)] = pg.evaluate("()=>document.body.innerText")
        finally:
            sb.close_browser()
    v1 = got[('viewer', '/ie/reviews')]
    subs.append(('N1 viewer 開 /ie/reviews ⇒ 【你沒有權限】= 1、【檢視審核佇列】= 0', P if v1.count('你沒有權限') == 1 and v1.count('檢視審核佇列') == 0 else F,
                 '你沒有權限 %d、檢視審核佇列 %d' % (v1.count('你沒有權限'), v1.count('檢視審核佇列'))))
    v2 = got[('viewer', '/backup-admin')]
    raw = [k for k in ('"error"', '{"error"', '需要管理員或主管權限', '"ok":false', '"ok": false') if k in v2]
    subs.append(('N2 viewer 開 /backup-admin ⇒ 畫面命中 API error 原文 = 0', P if not raw else F, '命中 %s' % raw))
    a1, a2 = got[('admin', '/ie/reviews')], got[('admin', '/backup-admin')]
    subs.append(('N3 對照組:admin 開同樣兩頁 ⇒ 看得到真內容,【你沒有權限】命中 0', P if ('你沒有權限' not in a1 and '你沒有權限' not in a2 and len(a1) > 20 and len(a2) > 20) else F,
                 '/ie/reviews %d 字、/backup-admin %d 字;你沒有權限 %d / %d(條文寫 s7adm,沙盒用 admin 角色帳號)' % (len(a1), len(a2), a1.count('你沒有權限'), a2.count('你沒有權限'))))
    for k in ('N4 第 2·3 處碼裡逐字命中【你沒有權限】= 1、【限 manager／admin】= 0', 'N5 第 4 處碼裡那一行逐字 = 【你沒有權限】',
              'N6 非 403 的錯誤路行為不變(對照組)', 'N7 8 處改完白名單重掃【權限被擋】那一族命中不得比改前多'):
        subs.append((k, X, '「第 N 處」是 43-6 那張 8 處表的編號、改前的命中數是 C-974 那一輪的量表;本輪沒有對應到檔與行,沒跑'))
    return subs, ''


def seg10():
    subs = []
    with Sandbox(5901) as sb:
        c = sqlite3.connect(sb.srv.db)
        mid = c.execute('SELECT model_id FROM model_ie_process GROUP BY model_id ORDER BY COUNT(normal_time) DESC LIMIT 1').fetchone()[0]
        # 造前提:複本上把這個 Model 裁斷段【轉印】分區的列刪光 ⇒ 一個 0 列分區
        z0 = c.execute("SELECT zone, COUNT(*) FROM model_ie_process WHERE model_id=? AND segment='cutting' GROUP BY zone ORDER BY 2 LIMIT 1", (mid,)).fetchone()
        c.execute("DELETE FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone=?", (mid, z0[0]))
        c.commit()
        left = c.execute("SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND segment='cutting' AND zone=?", (mid, z0[0])).fetchone()[0]
        c.close()
        assert left == 0, '0 列分區沒造出來'
        b = sb.browser()
        try:
            pg = sb.page('manager')
            found = None
            for segname in ('cutting',):
                pg.goto(sb.srv.base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (mid, segname))
                pg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
                pg.wait_for_timeout(1000)
                info = pg.evaluate("""()=>{
                  const t=document.querySelector('#grid'); const txt=t?t.innerText:'';
                  const dash=[...document.querySelectorAll('#grid td')].filter(td=>td.innerText.trim()==='—').length;
                  const zero=[...document.querySelectorAll('#grid td')].filter(td=>/^(undefined|NaN|null)$/.test(td.innerText.trim())).length;
                  const empt=[...document.querySelectorAll('#grid tr')].filter(tr=>/\\(無資料\\)|（無資料）/.test(tr.innerText)).map(tr=>tr.innerText.replace(/\\s+/g,' ').slice(0,60));
                  return {dash, bad:zero, empty_rows:empt, tri:(txt.match(/▶/g)||[]).length};}""")
                if found is None or (info['empty_rows'] and not found[1]['empty_rows']):
                    found = (segname, info)
            seg_, info = found
            subs.append(('格層:無值顯「—」,不顯 0 / undefined / NaN', P if info['dash'] > 0 and info['bad'] == 0 else F,
                         '/ie-edit Model %d %s:「—」%d 格、undefined/NaN/null %d 格' % (mid, seg_, info['dash'], info['bad'])))
            ok_z = bool(info['empty_rows']) and info['tri'] > 0
            subs.append(('分區層(0 列):仍顯示、收合成 ▶ 一行、小計「(無資料)」', P if ok_z else F,
                         '%s(複本刪光【%s】%d 列造 0 列分區):含(無資料)的列 %s、▶ %d 個' % (seg_, z0[0], z0[1], info['empty_rows'][:3], info['tri'])))
            # 頁層 / 區塊層:把複本的 Model 全部搬走(只在沙盒複本),量 /ie-list
            c = sqlite3.connect(sb.srv.db)
            c.execute('DELETE FROM ob_articles')
            c.execute('DELETE FROM model')
            c.commit()
            n_m = c.execute('SELECT COUNT(*) FROM model').fetchone()[0]
            c.close()
            pg.goto(sb.srv.base + '/ie-list')
            pg.wait_for_load_state('networkidle', timeout=30000)
            pg.wait_for_timeout(2000)
            lt = pg.evaluate("()=>document.body.innerText")
            skel = pg.evaluate("()=>({grid:!!document.querySelector('#grid'), btns:[...document.querySelectorAll('button')].filter(b=>b.offsetParent!==null).length})")
        finally:
            sb.close_browser()
    bad = [k for k in ('undefined', 'NaN', 'null') if k in lt]
    one = [ln for ln in lt.split('\n') if ('尚無' in ln or '沒有' in ln or '無資料' in ln)]
    subs.append(('頁層(整張總表 0 列):骨架與入口照常顯示,以一句話說明是預期狀態', P if (n_m == 0 and skel['grid'] and skel['btns'] > 0 and one and not bad) else F,
                 '複本 Model %d 個;/ie-list #grid=%s、可見按鈕 %d 個、說明句 %s、undefined/NaN/null %s' % (n_m, skel['grid'], skel['btns'], one[:2], bad)))
    subs.append(('區塊層(統計 / 彙總 0 列):一句【尚無資料】,不得顯 0', X,
                 '驗收欄沒寫是哪一個統計 / 彙總區塊;/ie-list 0 列時的頁面字見上一格'))
    return subs, ''


def seg06():
    subs = []
    _, p = db_copy('s06.db')
    env = dict(os.environ, ATLAS_DB=p, SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_ALLOW_FAULT_INJECT='1',
               ACC_SPEC=SPEC, TEMP=BOX, TMP=BOX, ATLAS_BACKUP_DIR=os.path.join(BOX, 's06_bk'), ATLAS_BACKUP_SHARE=os.path.join(BOX, 's06_share'))
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'acc_031_s06_child.py')], capture_output=True,
                       encoding='utf-8', errors='replace', env=env, timeout=600, cwd=os.path.join(ROOT, 'flask_backend'))
    line = [ln for ln in r.stdout.split('\n') if ln.startswith('ACC031_S06 ')]
    if not line:
        raise RuntimeError('子行程沒有輸出:%s' % (r.stderr[-600:]))
    d = json.loads(line[0][len('ACC031_S06 '):])
    L = d['lock']
    ok1 = L['B'] == 200 and L['A_old'] == 409 and L['after_A_old'] == L['after_B'] and L['A_new'] == 200 and L['after_A_new'] == 33.5
    subs.append(('① 樂觀鎖:A 讀 → B 改存 → A 用舊 version 存 ⇒ 409 + A 那次 DB 0 列變動;對照:A 用新 version 存得進去', P if ok1 else F, '%s' % L))
    Fd = d['fault']
    ok2 = Fd['n_after_fault'] == Fd['n0'] and Fd['fault_status'] != 200 and Fd['n_after_normal'] - Fd['n0'] == 5
    subs.append(('② fault_at:送 5 列、fault_at=3 ⇒ DB 0 列變動;對照:不帶 fault_at ⇒ +5 列', P if ok2 else F, '%s' % Fd))
    T = d['table']
    bad_e = [t['path'] + ' ' + t['method'] for t in T if not t['exists']]
    bad_w = [t['path'] for t in T if t['wrong_status'] != 405]
    bad_g = [t['path'] for t in T if not t['gate_in_src']]
    subs.append(('③ 那 14 支表列端點:真的存在 + method 打錯 ⇒ 405', P if len(T) == 14 and not bad_e and not bad_w else F,
                 '表列 %d 支;不存在 %s;打錯 method 不是 405 的 %s' % (len(T), bad_e, [(t['path'], t['wrong_method'], t['wrong_status']) for t in T if t['wrong_status'] != 405])))
    subs.append(('③ 閘與那一格逐字相同', P if not bad_g else F, '閘那一格反引號裡的函式名不在該端點原始碼裡的 %s' % [(t['path'], t['gate_tokens']) for t in T if not t['gate_in_src']]))
    subs.append(('③ C-106 那 10 支【B 類】;標【已被 C-861 · BT-38 取代】那一列 POST / DELETE 打不進去', X, '那 10 支與被取代那一列在 15-2 表外,條文沒列是哪幾支'))
    subs.append(('④ 排序道(拖拉):app.py 端點函式名含 reorder / resequence / move_row / sort 的 0 支', P if not d['reorder'] else F, '%s' % d['reorder']))
    gm = [t for t in T if '/ie_group' in t['path']]
    subs.append(('⑤ C-063 那三支 Model 路 group 端點:仍 404 + G-37 撈得到;日後做好 ⇒ 回到 ③ 那把尺', P if gm and all(t['exists'] for t in gm) else F,
                 '三支現在都存在(已實作)⇒ 照驗收欄回到 ③ 量:%s' % [(t['path'], t['method'], t['exists'], t['wrong_status']) for t in gm]))
    return subs, '⑥(全文掃 header 路寫成使用者動線的行)本輪沒跑:前面已有子項跑不了 / 判定看其餘子項'


def seg09():
    subs = []
    led = os.path.join(DC, '5_產出', '129台帳')
    subs.append(('(a) 跑一次台帳腳本 → 八類全部有內容', X,
                 '八類台帳腳本查不到:5_產出\\129台帳\\ 只有 %s(那支只量 /api/health 通不通);repo 內檔名含 ledger / 台帳 的只有 00_HANDOFF\\47_GOAL_LEDGER.md' % os.listdir(led)))
    subs.append(('(b) 台帳裡掃不到密碼、金鑰、雜湊', X, '八類台帳本體查不到(同上)'))
    for k in ('(c) 區網另一台打 http://<129>:5000/api/health 不登入看得到批次與版本', '(e) 接手安裝後舊程式資料夾 _OLD_DISABLED;改回原名舊版可啟動',
              '(f) 重開機 → 5000 上是新版;開機自檢留一筆', '(g) 動過 129 之後台帳有新的一版'):
        subs.append((k, X, '要碰 129 / 5000(不碰 129)'))
    with Sandbox(5903) as sb:
        b = sb.browser()
        res = {}
        try:
            pg = sb.page('manager')
            for path in ('/ie-list', '/models', '/bianche', '/ie/reviews'):
                pg.goto(sb.srv.base + path)
                pg.wait_for_load_state('networkidle', timeout=30000)
                pg.wait_for_timeout(1200)
                res[path] = pg.evaluate("""()=>{const W=innerWidth;const out=[];
                  document.querySelectorAll('body *').forEach(e=>{if(!e.offsetParent&&e.id!=='smartpn-version-banner')return;
                    const r=e.getBoundingClientRect();const t=(e.innerText||'').trim();
                    if(r.top<90&&r.left>W*0.55&&t&&t.length<80&&e.children.length===0)out.push(t)});
                  const ban=document.getElementById('smartpn-version-banner');
                  return {tr:out.slice(0,12), banner:ban?ban.textContent:null};}""")
        finally:
            sb.close_browser()
    ok = {p: (any('批次' in t for t in v['tr']) and any(re.search(r'\d+\.\d+', t) for t in v['tr'])) for p, v in res.items()}
    subs.append(('(d) 任一畫面右上角看得到批次與版本', P if all(ok.values()) else F,
                 '各頁右上角(top<90、left>55%%)葉節點字 %s;版本橫幅 %s' % ({p: v['tr'][:5] for p, v in res.items()}, {p: v['banner'] for p, v in res.items()})))
    return subs, ''


def listen_pid(port):
    r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, encoding='utf-8', errors='replace')
    for ln in r.stdout.splitlines():
        m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, ln)
        if m:
            return int(m.group(1))
    return None


def seg07():
    import shutil
    import urllib.request
    subs = []
    bat = os.path.join(DC, '5_產出', '更新包', '第一次上線_雙擊這個.bat')
    fb = os.path.join(DC, '5_產出', '更新包', 'first_boot.py')
    subs.append(('① 那個檔存在:5_產出\\更新包\\第一次上線_雙擊這個.bat(bytes > 0)', P if os.path.exists(bat) and os.path.getsize(bat) > 0 else F,
                 '%s bytes' % (os.path.getsize(bat) if os.path.exists(bat) else '不存在')))
    h0 = json.loads(urllib.request.urlopen('http://127.0.0.1:5140/api/health', timeout=10).read().decode('utf-8'))
    db0 = sha16(STATION_DB)
    dev = os.path.join(ROOT, '_devstation')
    tree = os.path.join(BOX, 's07_tree_' + datetime.datetime.now().strftime('%H%M%S'))
    shutil.copytree(dev, tree, ignore=shutil.ignore_patterns('_packs', '_packs_away', '__pycache__', 'auto_backup', 'first_boot_rollback_*'))
    dbp = os.path.join(BOX, 's07.db')
    src = sqlite3.connect('file:%s?mode=ro' % os.path.join(dev, 'flask_backend', 'data', 'station_dev.db').replace('\\', '/'), uri=True)
    dst = sqlite3.connect(dbp)
    src.backup(dst)
    src.close()
    dst.close()
    pack = os.path.join(dev, '_packs', '第6批_20261005')   # 53-9 正常演練包(第 7 批是 C-1304 故意弄壞的紅向包)
    PORT = 5904
    assert listen_pid(PORT) is None, '演練埠已被占用'
    bk = os.path.join(tree, 'flask_backend', 'data', 'auto_backup')
    n_bk0 = len(os.listdir(bk)) if os.path.isdir(bk) else 0
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=BOX, TMP=BOX,
               ATLAS_BACKUP_DIR=os.path.join(BOX, 's07_bk'), ATLAS_BACKUP_SHARE=os.path.join(BOX, 's07_share'))
    # ★first_boot 的預設是 --mode station --port 5140 --tree 本 repo --db 真 station.db:一個預設都不用
    r = subprocess.run([sys.executable, fb, '--mode', 'serve', '--port', str(PORT), '--tree', tree, '--db', dbp, '--pack', pack],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=900)
    st = None
    try:
        st = urllib.request.urlopen('http://127.0.0.1:%d/login' % PORT, timeout=10).status
    except Exception as e:
        st = 'ERR %s' % e
    finally:
        pid = listen_pid(PORT)
        if pid:
            subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)
    res_p = os.path.join(tree, 'flask_backend', 'data', 'update_result.json')
    res = json.load(io.open(res_p, encoding='utf-8')) if os.path.exists(res_p) else {}
    log = res.get('log') or []
    n_bk1 = len(os.listdir(bk)) if os.path.isdir(bk) else 0
    steps = {k: any(ln.startswith(k) and '★' not in ln for ln in log) for k in ('①備份', '②停站', '③換程式', '④起站並檢查')}   # 帶 ★ = 那一步沒成
    ok2 = n_bk1 - n_bk0 >= 1 and all(steps.values()) and st == 200 and r.returncode == 0
    subs.append(('② 在開發站上演練過一次:備份 +1 → 停站 → 換程式 → 起站 → GET /login 200', P if ok2 else F,
                 'first_boot rc=%s;備份 %d→%d;步驟 %s;/login %s;樹 = 9_待刪\\031_acc\\%s(開發站複本)、庫 = 複本、包 = _devstation\\_packs\\%s、埠 %d'
                 % (r.returncode, n_bk0, n_bk1, steps, st, os.path.basename(tree), os.path.basename(pack), PORT)))
    lines = [ln for ln in (r.stdout or '').split('\n') if ln.strip()]
    last = lines[-1].strip() if lines else (res.get('last_line') or '')
    subs.append(('③ 視窗最後一行逐字元只有【成功】或【失敗,已退回原版】', P if last in ('成功', '失敗,已退回原版') else F,
                 'stdout 最後一個非空行「%s」(update_result.json last_line「%s」)' % (last[:60], res.get('last_line'))))
    h1 = json.loads(urllib.request.urlopen('http://127.0.0.1:5140/api/health', timeout=10).read().decode('utf-8'))
    db1 = sha16(STATION_DB)
    ok4 = db0 == db1 and h0.get('started_at') == h1.get('started_at') and h0.get('build') == h1.get('build')
    subs.append(('④ 執行端對 5140 0 位元:程式與 station.db sha256 刀前刀後相同、5140 行程開機時間沒變', P if ok4 else F,
                 'station.db %s / %s;5140 started_at %s / %s;build %s / %s' % (db0, db1, h0.get('started_at'), h1.get('started_at'), h0.get('build'), h1.get('build'))))
    return subs, ''


def seg22():
    subs = []
    out = os.path.join(DC, '5_產出')
    evid = [f for f in os.listdir(out) if '5140' in f and '更新' in f]
    subs.append(('(a) 更新包上架前,有真機(5140)跑過的證據:更新前後健康頁、筆數、耗時', F,
                 '包 A2 已在共享資料夾(00_任務順序 C 線「包 A2 在共享資料夾(未核准)」);真 5140 從畫面按更新鈕還沒做'
                 '(00_任務順序 B-U「真 5140 從畫面按更新鈕 … 過了才出包」、往來 034 第三項裁「真機那一按由 Jim 按」);5_產出 檔名含 5140 + 更新 的 %s' % evid))
    return subs, '(b)~(g) 要在一棵非 git 的模擬樹上真的按更新鈕(往來 034 第二項),本輪沒跑:(a) 已不合,判定已定(照實記未跑)'


def seg_no_criterion(why):
    def f():
        return [('驗收方式欄', X, why)], ''
    return f


SEGS = {
    1: seg01,
    2: seg02,
    3: seg03,
    5: seg05,
    6: seg06,
    7: seg07,
    8: seg08,
    9: seg09,
    10: seg10,
    11: seg11,
    12: seg12,
    13: seg13,
    14: seg14,
    15: seg15,
    16: seg16,
    4: seg_no_criterion('驗收方式欄:「驗收缺…要 Jim 裁 —— 每一條要做到什麼才算收掉沒有寫,推不出驗收判準,不猜」'),
    17: seg17,
    18: seg18,
    19: seg19,
    20: seg20,
    21: seg21,
    22: seg22,
    23: seg23,
    24: seg24,
    26: seg26,
    25: seg_no_criterion('驗收方式欄:「驗收缺…要 Jim 裁 —— 本條本身沒有可驗的判準,不另立」'),
    27: seg27,
    28: seg28,
    29: seg29,
    30: seg30,
}


def verdict(subs):
    rs = [s[1] for s in subs]
    if F in rs:
        return '不符'
    if X in rs:
        return '驗收欄本身不可執行'
    return '符合'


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
    smp = json.load(io.open(SAMPLE, encoding='utf-8'))
    items = smp['items']
    h = head()
    done = done_map()
    todo = a.seg or sorted(SEGS)
    total = len(items)
    for k in todo:
        if k not in SEGS:
            print('第 %d 段 / 共 %d 段:還沒寫檢查,跳過' % (k, total))
            continue
        if not a.redo and k in done and done[k].get('head') == h:
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, total, done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, total, it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:      # 檢查自己炸了 ⇒ 不算任何一種判定,照實記
            subs, note = [('檢查程式', '程式錯', '%s: %s' % (type(e).__name__, e))], ''
        v = verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2]} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], s[2]))
        print('   ⇒ %s' % v, flush=True)
        io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
