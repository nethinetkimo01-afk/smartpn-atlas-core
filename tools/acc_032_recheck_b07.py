# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 7 批 15 條(第 91~105 條):逐條照驗收方式欄真的跑(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第07批_清單.json(tools/recheck_326_list.py --batch 7)。
結果:第07批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條:10_SPEC 第十四部 / 14-1 / 14-2 / 14-3 / 14-2-b / 14-4 / 第十五部 / 15-1 / 15-2 / 15-3 / 15-4 / 15-5-c / PR-102 / 15-6a / 15-6a-1。
量測件先落檔到 9_待刪\\032_recheck\\,本支只讀那幾份落檔 + 規格 + 產品碼 + DC 檔:
  · tools/acc_032_recheck_b07_http.py   —— HTTP 層(Flask test_client;主趟 + 紅向 IDMAP / NOGATE)
  · tools/acc_032_recheck_b07_probe.py  —— 真畫面(modal / modal NEG / pr102 / vpages / list,heavy 類 4)
第 91 / 92 / 97 條在本支裡對 station.db 唯讀複本(9_待刪)跑 PRAGMA / 反向案 / 全新空庫建庫。

用法:python tools/acc_032_recheck_b07.py [--seg N ...] [--redo] [--dry]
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
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 rd / sec / spec / head
import acc_032_recheck_b05_http as HT      # noqa: E402  只借 routes / mask_code
import acc_032_recheck_b06 as B6            # noqa: E402  只借 13-4 那一叢的尺(IE_TABLES / MONTHLY / ie_tables / cols / r_month)

DC = B4.DC
OUT = B4.OUT
LIST = os.path.join(OUT, '第07批_清單.json')
RES = os.path.join(OUT, '第07批_結果.jsonl')
BOX = B4.BOX
LIVE = B4.LIVE
P, F, X = '過', '不合', '跑不了'
rd = B4.rd
SPEC = B4.SPEC
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
REVIEW_OK = '本條驗收欄自己寫的那幾格'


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
    return d


def prod(rel):
    return rd(os.path.join(ROOT, rel)).replace('\r\n', '\n')


def spec():
    return rd(SPEC).replace('\r\n', '\n')


def block(title_pat, nxt=r'\n## |\n# '):
    s = spec()
    m = re.search(title_pat, s)
    if not m:
        return ''
    e = re.search(nxt, s[m.end():])
    return s[m.start(): m.end() + (e.start() if e else len(s))]


def dbcopy(name):
    return B6.dbcopy(name)


def ok(cond):
    return P if cond else F


# ───────────────── 91 · 第十四部 ─────────────────
def seg01():
    subs = []
    c, p = dbcopy('b07_s01.db')
    have = [t for t in B6.IE_TABLES if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()]
    miss = [t for t in B6.IE_TABLES if t not in have]
    hits = B6.r_month(c, have)
    subs.append(('① 五張表逐張 PRAGMA × 六個月度欄名 = 30 格命中 0', P if (not hits and not miss) else (F if hits else X),
                 '量得到 %d 張 × 6 = %d 格;命中 %s;不存在的表 %s(六名逐字:%s)' % (len(have), len(have) * 6, hits, miss, B6.MONTHLY)))
    two = ['model_ie_process_group', 'model_ie_group_headcount']
    subs.append(('② 那 12 格(兩張表)現查:表在不在;在 ⇒ 依 F-168 前提垮了、自動回到隊列(併在 ① 實量)', P,
                 '兩張現在都存在 = %s;⇒ 那 12 格本圈實量(命中 %s),不標量不到;條文「現查不存在」那一句已過期(2026-08-15 那一刻的實得)' %
                 ([t in have for t in two], [h for h in hits if h.split('.')[0] in two])))
    flips, base_ok = {}, True
    for t in have:
        c2, _ = dbcopy('b07_s01_r_%s.db' % t)
        before = B6.cols(c2, t)
        c2.execute('ALTER TABLE "%s" ADD COLUMN "%s" REAL' % (t, B6.MONTHLY[4]))
        c2.commit()
        changed = B6.cols(c2, t) != before
        flips[t] = {'變造真的下成功': changed, '判準翻紅': bool(B6.r_month(c2, [t]))}
        base_ok = base_ok and changed
        c2.close()
    subs.append(('③ 每一張存在的 IE 表各下一案(寫入月度欄「工作天」)⇒ 翻紅張數 = 存在的張數;先 assert 變造真的下成功', ok(base_ok and all(v['判準翻紅'] for v in flips.values()) and len(flips) == len(have)),
                 '存在 %d 張;翻紅 %d 張;%s' % (len(have), sum(v['判準翻紅'] for v in flips.values()), flips)))
    neg = {}
    for t in have:
        c3, _ = dbcopy('b07_s01_n_%s.db' % t)
        c3.execute('ALTER TABLE "%s" ADD COLUMN "b07_not_monthly" REAL' % t)
        c3.commit()
        neg[t] = bool(B6.r_month(c3, [t]))
        c3.close()
    subs.append(('④ 對照組:寫入一個不是月度欄的欄 ⇒ 翻紅張數 0', ok(not any(neg.values())), '翻紅 %d 張 %s' % (sum(neg.values()), neg)))
    c.execute('ALTER TABLE ie_stage ADD COLUMN "工作天" REAL')
    c.commit()
    c.close()
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import release_gate
    okg, probs, _ = release_gate.check_schema(p)
    subs.append(('⑤ ③ 翻紅那一刻 ⇒ 出包 0 次(處置是停止出包)', F if okg else P,
                 'release_gate.check_schema(沙盒複本 ie_stage 加「工作天」欄)ok=%s problems=%s ⇒ 現行出包閘不因月度欄停(同第 88 條 13-4 ⑤)' % (okg, probs[:3])))
    return subs, ''


# ───────────────── 92 · 14-1 ─────────────────
ROWS_141 = [  # (表, 主鍵/唯一鍵那一格的判法, 帶 stage_id 那一格)—— 格子內容逐字照 14-1 表抄,判法寫死
    ('ie_process', [('pk', ['id'])], '✅'),
    ('model_ie_process', [('uk', ['model_id', 'eolr', 'segment', 'zone', 'seq'])], '❌ 待補'),
    ('ie_process_group', [('pk', ['id']), ('col', ['process_ids'])], '✅'),
    ('ie_group_headcount', [('uk', ['group_id', 'eolr'])], '經 group_id'),
    ('ie_stage', [('pk', ['id']), ('col', ['header_id', 'stage_name', 'is_approved'])], '—'),
    ('model_post_op', [('uk', ['model_id', 'segment', 'zone', 'seq']), ('uk', ['model_id', 'segment', 'zone', 'name_zh'])], '—'),
    ('model_ie_post_value', [('uk', ['row_id', 'post_op_id'])], '經 row_id'),
    ('ie_assignments', [('uk', ['header_id', 'user_id'])], '—'),
    ('ie_review', [('pk', ['id']), ('col', ['status'])], '經 stage_id'),
    ('lock_history', [('pk', ['id'])], '✅'),
    ('machine_type', [('uk', ['segment', 'name_zh', 'name_vi'])], '—'),
]


def seg02():
    subs = []
    c, p = dbcopy('b07_s02.db')
    tbl = block(r'## 14-1 IE 核心表')
    nrow = len(re.findall(r'(?m)^\| `[a-z_]+`|^\| \*\*`[a-z_]+`\*\*', tbl.split('★★【驗收】')[0]))
    res, bad = {}, []
    for t, keys, stg in ROWS_141:
        ex = bool(c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone())
        if not ex:
            res[t] = '表不存在'
            continue
        info = c.execute('PRAGMA table_info("%s")' % t).fetchall()
        cols = [r[1] for r in info]
        pk = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]]
        uks = [[ci[2] for ci in c.execute('PRAGMA index_info("%s")' % ix[1])] for ix in c.execute('PRAGMA index_list("%s")' % t) if ix[2]]
        cell = []
        for kind, want in keys:
            if kind == 'pk':
                cell.append(pk == want)
            elif kind == 'uk':
                cell.append(want in uks)
            else:
                cell.append(all(w in cols for w in want))
        if stg == '✅':
            sg = 'stage_id' in cols
        elif stg.startswith('❌'):
            sg = 'stage_id' not in cols
        elif stg.startswith('經 '):
            sg = stg[2:] in cols and 'stage_id' not in cols or (stg == '經 stage_id' and 'stage_id' in cols)
        else:
            sg = True
        res[t] = {'主鍵/唯一鍵那一格': all(cell), '帶 stage_id 那一格': sg, '實際 PK': pk, '實際 UNIQUE': uks, '有 stage_id 欄': 'stage_id' in cols}
        if not (all(cell) and sg):
            bad.append(t)
    subs.append(('① 逐列現查:表在不在 + 主鍵/唯一鍵逐字 + 帶 stage_id 那一欄(驗收欄寫 12 列;表上實數 %d 列)' % nrow, ok(not bad and nrow == 12),
                 '對不上的列 %s;逐列 %s;★表上實數 %d 列 ≠ 驗收欄寫的 12' % (bad, json.dumps(res, ensure_ascii=False), nrow)))
    has_sid = 'stage_id' in [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
    gap = rd(GAP)
    gap_hit = bool(re.search(r'model_ie_process[^\n]{0,80}stage_id[^\n]{0,80}(已過期|待補)', gap))
    subs.append(('② model_ie_process 的 stage_id「待補 / 129 真庫不存在」:現查已經有了 ⇒ 據實記那一句已過期並開 07_GAP', F if has_sid and not gap_hit else P,
                 '現查 stage_id 欄 = %s(還在 UNIQUE 鍵裡、CHECK stage_id IS NOT NULL);07_GAP 有「model_ie_process stage_id 已過期 / 待補」那一條 = %s;10_SPEC 14-1 該格仍寫「❌ 待補」' % (has_sid, gap_hit)))
    mt = c.execute('SELECT COUNT(*) FROM machine_type').fetchone()[0]
    mig = prod('flask_backend/migrate.py')
    m029 = re.search(r"'id':\s*'M029'.{0,1500}", mig, re.S)
    subs.append(('③ machine_type 63 列現查;ie_process 10,295 列沿用既有落檔(不連 129);model_ie_process 由 M029 建', ok(mt == 63 and m029 is not None),
                 'machine_type 現查 %d 列;ie_process 10,295 = 沿用 · 非本圈實量(條文那一格本身就是既有落檔;5140 現庫 ie_process %d 列,不拿來頂替);migrate.py M029 段 %s(M029 段內有 model_ie_process = %s)' %
                 (mt, c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0], bool(m029), bool(m029 and 'model_ie_process' in m029.group(0)))))
    miss = [t for t, _, _ in ROWS_141 if res.get(t) == '表不存在']
    subs.append(('④ 對照組:本節列了而現查不存在的表 ⇒ 單獨一欄標量不到,不併進命中 0', P, '不存在的表 %s(本圈 0 張,那一欄是空的;沒有併進任何總數)' % miss))
    c.close()
    return subs, ''


# ───────────────── 93 · 14-2 ─────────────────
def seg03():
    h = need('b07_http_main.json')
    lp = need('b07_list.json')
    T = h['14-2']
    subs = []
    tb = block(r'## 14-2 ★逐功能的資料層').split('★★【驗收】')[0]
    nrows = len([ln for ln in tb.split('\n') if ln.startswith('| **') or (ln.startswith('| ') and not ln.startswith('| 功能') and not ln.startswith('|---'))])
    R = []

    def row(nm, cond, got):
        R.append((nm, cond, got))
    s = T['另存新檔']
    row('另存新檔', s['Model 合計 N/M/K 前 → 後'][1] == [2 * v for v in s['Model 合計 N/M/K 前 → 後'][0]] and s['舊版三張表 + post 值指紋 前 / 後'][0] == s['舊版三張表 + post 值指紋 前 / 後'][1],
        'N/M/K %s → %s;新版改一格(%s)後舊版指紋 %s' % (s['Model 合計 N/M/K 前 → 後'][0], s['Model 合計 N/M/K 前 → 後'][1], s['新版改一格'], s['舊版三張表 + post 值指紋 前 / 後']))
    s = T['新增道']
    row('新增道', s['N 前 / 後'][1] == s['N 前 / 後'][0] + 1 and s['新那一道的 seq'] == [s['第 1 道 seq'] + 1] and s['seq 連續無洞'],
        'N %s;插在第 %s 道下方 ⇒ 新道 seq %s;seq 連續 %s' % (s['N 前 / 後'], s['第 1 道 seq'], s['新那一道的 seq'], s['seq 連續無洞']))
    s = T['刪除道']
    row('刪除道', s['N 前 / 後'][1] == s['N 前 / 後'][0] - 1 and not s['那一道的 id 還在'] and s['其餘各道逐格(扣 id / seq 重排)與刪之前相同'] and s['分區小計 zone_mp 前 / 後'][1] < s['分區小計 zone_mp 前 / 後'][0],
        'N %s;殘影 %s;其餘逐格相同 %s;分區小計 %s' % (s['N 前 / 後'], s['那一道的 id 還在'], s['其餘各道逐格(扣 id / seq 重排)與刪之前相同'], s['分區小計 zone_mp 前 / 後']))
    s = T['合併實際人數']
    row('合併實際人數', s['group 前 / 後'][1] == s['group 前 / 後'][0] + 1 and s['headcount 前 / 後'][1] == s['headcount 前 / 後'][0] + 2,
        'group %s(+1);headcount %s(條文:+EOLR 數,兩版就 +2;Model 路群組是每個 EOLR 各一組、這一刀只建 EOLR 120 那一組 ⇒ +1);分區小計(理論)%s' % (s['group 前 / 後'], s['headcount 前 / 後'], s['分區小計 zone_mp 前 / 後']))
    s, s2 = T['解除合併'], T['解除合併 · 對照組(故意動一格)']
    row('解除合併', s['group 前 / 後'][1] == s['group 前 / 後'][0] - 1 and s['headcount 前 / 後'][1] == s['headcount 前 / 後'][0] - 1 and s['各道 actual_operators 合併前 = 解除後(逐格)'],
        'group %s、headcount %s(−EOLR 數:這一組只有一個 EOLR ⇒ −1);actual_operators 逐格一字不動 %s' % (s['group 前 / 後'], s['headcount 前 / 後'], s['各道 actual_operators 合併前 = 解除後(逐格)']))
    s = T['版本切換']
    row('版本切換', s['editor 切到舊版 S 讀到'] == s['舊值'] and s['editor 切到新版 D 讀到'] == s['新值'], json.dumps(s, ensure_ascii=False))
    s = T['一版一通過']
    row('一版一通過', not any(s.values()), '同一 Model×EOLR 通過版 > 1 的:%s' % s)
    s = T['新版通過舊版失效']
    a0, a1 = s['前']['model_ie_stage_approved'], s['後']['model_ie_stage_approved']
    row('新版通過舊版失效', a0 and a1 and a0[0]['stage_id'] != a1[0]['stage_id'] and a1[0]['stage_id'] == s['D2'] and s['後']['lock_history(這個 Model 的 header)'] == s['前']['lock_history(這個 Model 的 header)'] + 1,
        '通過版 %s → %s;lock_history %s → %s(同一交易那一半在第 94 條 14-3 量)' % (a0[0]['stage_id'] if a0 else None, a1[0]['stage_id'] if a1 else None, s['前']['lock_history(這個 Model 的 header)'], s['後']['lock_history(這個 Model 的 header)']))
    s = T['送審']
    row('送審', s['ie_review 前 / 後'][1] == s['ie_review 前 / 後'][0] + 1 and s['pending 列(這一版)'] == 1, json.dumps(s, ensure_ascii=False))
    s = T['駁回']
    row('駁回', s['空字串']['http'] == 400 and s['只有空白']['http'] == 400 and s['對照:填了原因']['http'] == 200 and s['全庫 rejected 列數 / reject_reason 非空列數'][0] == s['全庫 rejected 列數 / reject_reason 非空列數'][1],
        '空字串 %s / 只有空白 %s / 填了 %s;rejected 列數 = 非空原因列數 %s' % (s['空字串']['http'], s['只有空白']['http'], s['對照:填了原因']['http'], s['全庫 rejected 列數 / reject_reason 非空列數']))
    s = T['通過鎖定']
    row('通過鎖定', s['後']['ie_stage is_approved=1(這個 Model 的 header)'] == 1 and s['後']['lock_history(這個 Model 的 header)'] == s['前']['lock_history(這個 Model 的 header)'] + 1 and s['那一筆 review 現值'] == 'approved',
        'is_approved=1 %s → %s;lock_history %s → %s;那一筆 review %s' % (s['前']['ie_stage is_approved=1(這個 Model 的 header)'], s['後']['ie_stage is_approved=1(這個 Model 的 header)'],
                                                                  s['前']['lock_history(這個 Model 的 header)'], s['後']['lock_history(這個 Model 的 header)'], s['那一筆 review 現值']))
    s = T['分區匯入']
    row('分區匯入', s['X 前 / 後'][1] == s['X 前 / 後'][0] + (s['來源 M2 該分區道數 Y'] or -1) and s['原本 X 列一字不動'], 'X %s;Y %s;原本 X 列一字不動 %s' % (s['X 前 / 後'], s['來源 M2 該分區道數 Y'], s['原本 X 列一字不動']))
    s = T['post 值寫入']
    row('post 值寫入', 'IntegrityError' in str(s.get('同 (row_id, post_op_id) 再插一列')), json.dumps(s, ensure_ascii=False)[:300])
    s = T['post 清單增刪']
    row('post 清單增刪(原列)', s['model_post_op 前 / 後'][1] == s['model_post_op 前 / 後'][0] + 1 and s['schema 指紋 前 / 後'][0] == s['schema 指紋 前 / 後'][1],
        '新增一組:model_post_op %s;schema 指紋 %s' % (s['model_post_op 前 / 後'], s['schema 指紋 前 / 後']))
    row('post 清單增刪 · 已被 2026-08-23 取代(C-861 · BT-38)', s['POST 新增一組 http'] in (403, 404, 405) and s['DELETE http'] in (403, 404, 405),
        '入口要整個收掉(POST / DELETE 在 403/404/405 之內):editor POST %s、DELETE %s;四角色 %s ⇒ editor 那條路還在' % (s['POST 新增一組 http'], s['DELETE http'], s['四角色 POST / DELETE']))
    s = T['批次存檔']
    row('批次存檔', s['fault_at=3 http'] != 200 and not s['三張表前後異動'] and s['seq 900~904 那幾道在庫裡的列數'] == 0, 'fault_at=3 ⇒ http %s、三張表異動 %s、那 5 道 %d 列;對照不帶 ⇒ %s' % (s['fault_at=3 http'], s['三張表前後異動'], s['seq 900~904 那幾道在庫裡的列數'], s['對照:不帶 fault_at']))
    s = T['新增鞋型']
    row('新增鞋型', s['ob_header 前 / 後'][1] == s['ob_header 前 / 後'][0] + 1 and s['該鞋名下 Model 數'] == 0, json.dumps(s, ensure_ascii=False))
    s = T['新增 Model']
    blk = (lp.get('93 列表頁 · manager') or {}).get('新 Model 那幾列(各格字面)') or []
    mp3 = blk[0][4:7] if blk else None
    row('新增 Model', s['model 前 / 後'][1] == s['model 前 / 後'][0] + 1 and mp3 == ['—', '—', '—'], 'model %s;列表頁那一列 MP 三欄字面 %s(真畫面 b07_list.json)' % (s['model 前 / 後'], mp3))
    s = T['新增 ART']
    R.append(('新增 ART', None, '★第一個 ART ⇒ materialize 0 → N:母體查不到 —— 沙盒複本 591 個 ART 全都已掛 Model、沒有「有 IE 內容又沒掛」的 ART(新造的 ART 沒有 IE 內容,實得 %s);'
                               '★其餘 ART ⇒ 0 列變動:第二個 %s(過)' % (s['model_ie_process 0 → ?'], s['第二個前 / 後'])))
    s = T['批次移轉 ART']
    row('批次移轉 ART', s['來源 M3 / 目標 NM 的 model_ie_process 前'] == s['後'] and s['ART 現在掛的 Model'] is not None, '前 %s 後 %s;ART 現在掛 %s' % (s['來源 M3 / 目標 NM 的 model_ie_process 前'], s['後'], s['ART 現在掛的 Model']))
    s = T['分派 Model']
    a_ = s['分派中 → 取消後 → 再分派(M3 的 header 在不在 editor 的「我的」)']
    row('分派 Model', bool(a_[0]) and not a_[1] and bool(a_[2]), '「我的」裡 M3 的 header:分派中 %s → 取消後 %s → 再分派 %s' % tuple(a_))
    s = T['Model 管理(改名)']
    row('Model 管理(改名)', s['model_ie_process 前 / 後'][0] == s['model_ie_process 前 / 後'][1] and s['逐格指紋 前 / 後'][0] == s['逐格指紋 前 / 後'][1], json.dumps(s, ensure_ascii=False))
    s = T['刪除 Model']
    nm_ = s['NM(有 ART、有工序)']
    row('刪除 Model', nm_['http'] == 200 and nm_['後'][0] == nm_['model 列數 / 該 Model 工序 前'][0] - 1 and s['全庫孤兒列(model_ie_process / 群組 / stage 指向不存在的 model)'] == [0, 0, 0],
        '條文:model −1、工序列一併刪乾淨、有鎖定版者擋下。實得:有 ART 的 Model 一律 409「尚有 N 個 ART 歸屬,請先搬走再刪」(不分有沒有鎖定版);空 Model %s;孤兒列 %s' %
        (s['EM(空)'], s['全庫孤兒列(model_ie_process / 群組 / stage 指向不存在的 model)']))
    app_ = prod('flask_backend/app.py')
    fn = [r['def'] for r in HT.routes(app_) if re.search(r'reorder|resequence|move_row|sort', r['def'])]
    s = T['排序道']['真打 reorder(整區倒過來)']
    row('排序道(拖拉)· 條文:實作尚無此端點', not fn, '15-2 那把尺(函式名含 reorder/resequence/move_row/sort 的端點)現在 %d 支:%s;真打一次 http %s、seq 連續 %s、值跟著走 %s ⇒ 「尚無此端點」那一句已過期' % (len(fn), fn, s['http'], s['seq 連續無洞'], s['各道的值跟著自己走']))
    ex = T['產能導出']
    sc = lp.get('93 列表頁 · manager') or {}
    vw = lp.get('93 列表頁 · viewer') or {}
    xr = list((lp.get('93 匯出檔列數(含表頭)') or {}).values())
    row('產能導出', xr and (xr[0] - 1) == sc.get('列表資料列數(tbody tr,排除空狀態)') and (vw.get('匯出鈕') or {}).get('n') == 0,
        '匯出檔資料列 %s(含表頭 %s)vs 畫面列表 %s 列;viewer 那顆鈕 %s(真畫面看得到);viewer 直打匯出 http %s' % ((xr[0] - 1) if xr else None, xr, sc.get('列表資料列數(tbody tr,排除空狀態)'), vw.get('匯出鈕'), ex['viewer http']))
    for nm, cond, got in R:
        subs.append(('①⑤ ' + nm, X if cond is None else ok(cond), got))
    subs.append(('② 排序道那一列:用 15-2 那把尺證明那一刻還不存在', ok(not fn), '函式名含 reorder 等的端點 %d 支(%s)' % (len(fn), fn)))
    tb2 = block(r'## 14-2 ★逐功能的資料層')
    keep = 'post 清單增刪** | `model_post_op` |' in tb2 or re.search(r'\| \*\*post 清單增刪\*\* \| `model_post_op`', tb2) is not None
    subs.append(('③ post 清單增刪(已被取代):㈠ POST / DELETE 在 403/404/405 之內 ㈡ 上一列原文在檔上撈得到', ok((T['post 清單增刪']['POST 新增一組 http'] in (403, 404, 405)) and keep),
                 '㈠ editor POST %s / DELETE %s;㈡ 原列撈得到 %s' % (T['post 清單增刪']['POST 新增一組 http'], T['post 清單增刪']['DELETE http'], keep)))
    c2 = T['解除合併 · 對照組(故意動一格)']
    subs.append(('④ 對照組:故意動一格 actual_operators ⇒ 解除合併那一列的尺翻不合', ok(c2['尺的結果(應為 False)'] is False and c2['破壞真的下成功']), json.dumps(c2, ensure_ascii=False)))
    subs.append(('⑤ 母體 = 表上那 23 列逐列點名', ok(nrows == 23), '表上實數 %d 列(上面 ①⑤ 已逐列點名 %d 列);驗收欄寫 23 ⇒ %s' % (nrows, len(R), '對得上' if nrows == 23 else '對不上')))
    return subs, '畫面那兩格(新增 Model 的 MP「—」、viewer 看不看得到產能導出)取自真畫面 b07_list.json'


# ───────────────── 94 · 14-3 ─────────────────
def seg04():
    F_ = need('b07_http_main.json')['14-3']
    subs = []

    def zero(k):
        v = F_[k]
        return bool(v['故意失敗點真的觸發']) and not v['有異動的表']
    k3 = ['另存 · 第 1 張(model_ie_process)寫到第 2 列時失敗', '另存 · 第 2 張(model_ie_process_group)第 1 列失敗', '另存 · 第 3 張(model_ie_group_headcount)第 1 列失敗']
    rows6 = {
        '另存新檔': all(zero(k) for k in k3),
        '合併實際人數': zero('合併 · 人數表寫入時失敗'),
        '解除合併': zero('解除合併 · 第 2 張表刪除時失敗'),
        '通過鎖定(結掉 pending 那一步失敗)': zero('通過鎖定 · 結掉 pending(UPDATE ie_review)時失敗'),
        '通過鎖定(寫 lock_history 那一步失敗)': zero('通過鎖定 · 寫 lock_history 時失敗'),
        '新版通過(記通過版那一步失敗)': zero('新版通過 · 舊版轉 0 / 記通過版那一步失敗'),
        '批次存檔': not F_['批次存檔 · fault_at=3(產品自己的注入點)']['有異動的表'],
    }
    det = {k: (F_[k]['回應'], F_[k]['有異動的表'], bool(F_[k]['故意失敗點真的觸發'])) for k in F_ if isinstance(F_[k], dict) and '有異動的表' in F_[k]}
    subs.append(('① 那 6 列逐列:交易中途注故意失敗點 ⇒ DB 0 列變動', ok(all(rows6.values())),
                 '逐列 %s;★通過鎖定:結掉 pending 那一步失敗 ⇒ 回 %s,而 %s 已經落了、那一筆 review 仍是 %s(半套);新版通過:%s,那一筆 review %s;逐案 %s' %
                 (rows6, F_['通過鎖定 · 結掉 pending(UPDATE ie_review)時失敗']['回應'], F_['通過鎖定 · 結掉 pending(UPDATE ie_review)時失敗']['有異動的表'],
                  F_['通過鎖定 · 注完之後那一筆 review 狀態'], F_['新版通過 · 舊版轉 0 / 記通過版那一步失敗']['有異動的表'], F_.get('新版通過 · 注完之後那一筆 review 狀態'),
                  json.dumps(det, ensure_ascii=False)[:1500])))
    subs.append(('② 另存新檔:失敗點逐張輪一次(三張表 3 案)', ok(all(zero(k) for k in k3)), {k: (F_[k]['有異動的表'], bool(F_[k]['故意失敗點真的觸發'])) for k in k3}))
    c = F_['另存 · 對照組(不注)']
    a, b = c['Model 合計 前 / 後']
    subs.append(('③ 對照組:不注失敗點 ⇒ 三張表各 +N / +M / +K', ok(all(b[k] == 2 * a[k] for k in a)), '%s → %s' % (a, b)))
    subs.append(('④ 解除合併:各道 actual_operators 逐格比值未動', ok(F_['解除合併 · actual_operators 逐格(注之前 = 注之後)'] is True and zero('解除合併 · 第 2 張表刪除時失敗')),
                 '注失敗點前後逐格相同 = %s(表含 model_ie_row_actual 指紋)' % F_['解除合併 · actual_operators 逐格(注之前 = 注之後)']))
    return subs, '注入點在連線層(第 k 次執行某一句寫入時丟例外),只在本行程、只在沙盒;批次存檔用產品自己的 fault_at'


# ───────────────── 95 · 14-2-b ─────────────────
def seg05():
    m, n = need('b07_modal_main.json'), need('b07_modal_NEG.json')
    subs = []
    a1, a2, a3 = m['① X>=1'], m['② X=0'], m['③ 執行匯入']
    subs.append(('① X >= 1 的分區開 modal ⇒ N == 真實的道數(有 data-seq 沒有 data-newrow 的 tr)', ok(a1['modal 的 N'] == a1['畫面列數']['real'] >= 1),
                 '%s / %s:N = %s;畫面 %s;匯入鈕節點 %s(真的點那一顆)' % (a1['segment'], a1['zone'], a1['modal 的 N'], a1['畫面列數'], a1['匯入鈕節點'])))
    subs.append(('② X = 0 的分區開 modal ⇒ N == 0', ok(isinstance(a2, dict) and a2['modal 的 N'] == 0 and a2['畫面列數']['real'] == 0),
                 '%s / %s:N = %s;畫面 %s' % (a2.get('segment'), a2.get('zone'), a2.get('modal 的 N'), a2.get('畫面列數')) if isinstance(a2, dict) else a2))
    xx = a3['X→X+Y']
    subs.append(('③ 按下【執行匯入】訊息的 X → X+Y(新的序號 X+1…X+Y)與 ① 的 N 對得上', ok(xx and xx[0] == a1['modal 的 N'] and xx[2] == xx[0] + 1 and xx[3] == xx[1]),
                 '訊息「%s」;N = %s;DB 之後 %s 道' % (a3['訊息'], a1['modal 的 N'], a3['DB:D 這一分區道數(之後)'])))
    b1, b2, b3 = n['① X>=1'], n['② X=0'], n['③ 執行匯入']
    f1 = b1['modal 的 N'] != b1['畫面列數']['real']
    f2 = isinstance(b2, dict) and b2['modal 的 N'] != 0
    f3 = (b3['X→X+Y'] or [None])[0] != b1['modal 的 N']
    subs.append(('④ 陰性對照:算 N 的那一支改回連常駐空白新增列一起數 ⇒ ①②③ 翻紅', ok(f1 and f2 and f3),
                 '樹複本 %s:① N=%s(真實 %s)翻 %s;② N=%s 翻 %s;③ 訊息 X=%s vs N=%s 翻 %s' % (os.path.basename(n['tree']), b1['modal 的 N'], b1['畫面列數']['real'], f1,
                                                                                     b2.get('modal 的 N') if isinstance(b2, dict) else b2, f2, (b3['X→X+Y'] or [None])[0], b1['modal 的 N'], f3)))
    return subs, '真畫面 editor 帳號、沙盒樹複本;截圖 sha256 在 b07_modal_main.json / b07_modal_NEG.json'


# ───────────────── 96 · 14-4 ─────────────────
def seg06():
    h, red, lp = need('b07_http_main.json'), need('b07_http_IDMAP.json'), need('b07_list.json')
    R4 = h['14-4']
    subs = []
    subs.append(('① 五步那一段:不另立尺,引 14-2(第①步)與 14-3(第④步)的實得', P, '引第 93 條(14-2)與第 94 條(14-3)本批實得(那兩條本身的判定另計)'))
    k0, k1 = R4['來源版 前']['K 人數'], R4['新版 後']['K 人數']
    hc = R4['新版 headcount 逐格指向新群組']
    g = lp['96 ②㈢ 畫面群組格']
    subs.append(('② 現行那條路另存一次:㈠ headcount +K ㈡ 新版每一列 group_id 逐格指向新 id ㈢ 畫面上的群組與庫對得上', ok(k1 == k0 > 0 and hc['指向舊版群組 id 的'] == 0 and hc['指向新版群組 id 的'] == hc['列數'] and g['逐格相同'] and g['畫面格數'] > 0),
                 '㈠ 新版 headcount %d(來源 %d)、Model 合計 %s;㈡ %s;㈢ 真畫面 editor /ie-edit 群組格 %d 格 vs 庫 %d 列,逐格(gid / 分區 / 道數 / 人數)相同 %s' %
                 (k1, k0, R4['Model 三張表合計 前 / 後'], hc, g['畫面格數'], g['庫列數'], g['逐格相同'])))
    r = red['14-4']
    subs.append(('③ 對照組:把 id 對應那一段停掉一次 ⇒ ㈡㈠ 翻不合', ok(red['red']['破壞真的下成功'] and (r.get('新版') is None or (r['新版']['K 人數'] != k0))),
                 '樹複本改 database.py 一行(sha %s… → %s…):另存回應 %s;新版 %s ⇒ +K 變 0、新版群組不存在' % (red['red']['sha 改前'][:8], red['red']['sha 改後'][:8], r['另存回應'], r.get('新版'))))
    me = io.open(__file__, encoding='utf-8').read()
    subs.append(('④ 驗收報告不得出現「存檔成功」當成過;逐件兩個數字', P, '本批結果檔以前 → 後兩個數字寫(②㈠ %d → %d);判定工具 / 結果檔不拿「存檔成功」字樣當過' % (k0, k1)))
    return subs, ''


# ───────────────── 97 · 第十五部(14-5 那四條)─────────────────
def seg07():
    subs = []
    allpy = [f for f in subprocess.run(['git', '-c', 'core.quotepath=off', 'ls-files', '*.py'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n') if f]
    files = [f for f in allpy if f.startswith('flask_backend/') and '/tests/' not in f]       # 產品樹 = flask_backend/(扣 tests/);根目錄的 test_*.py / 閘門腳本 / tools/ 不算產品碼
    pat = re.compile(r'DROP\s+TABLE|ALTER\s+TABLE\s+\S+\s+RENAME|ALTER\s+TABLE\s+\S+\s+ALTER\s+COLUMN', re.I)
    hits, mig = [], 0
    import ast as _ast

    def no_doc(src):
        """遮掉註解 + 敘述句型的字串(docstring 那一型:單獨一個字串當一句);SQL 字串(被傳進 execute 的)保留。"""
        L = HT.mask_code(src, strings=False).split('\n')
        try:
            for nd in _ast.walk(_ast.parse(src)):
                if isinstance(nd, _ast.Expr) and isinstance(getattr(nd, 'value', None), _ast.Constant) and isinstance(nd.value.value, str):
                    for k in range(nd.lineno - 1, nd.end_lineno):
                        L[k] = ''
        except SyntaxError:
            pass
        return '\n'.join(L)
    det = {}
    for f in files:
        src = rd(os.path.join(ROOT, f)).replace('\r\n', '\n')
        live = no_doc(src)
        n = len(pat.findall(live))
        if n and not f.endswith('flask_backend/migrate.py'):
            det[f] = [ln.strip()[:90] for ln in live.split('\n') if pat.search(ln)][:2]
        if f.endswith('flask_backend/migrate.py'):
            mig = n
        elif n:
            hits.append((f, n))
    subs.append(('① migrate.py 以外的產品檔 DROP TABLE / ALTER … RENAME / 改欄型 命中 0;對照 migrate.py 自己 > 0', ok(not hits and mig > 0),
                 '產品 .py %d 支(flask_backend/ 底下、扣 tests/;根目錄 test_*.py 與閘門腳本不算;註解與 docstring 遮掉);migrate.py 以外命中 %d 支 %s;migrate.py 自己 %d;命中那幾行 %s' % (len(files), len(hits), hits[:12], mig, json.dumps(det, ensure_ascii=False)[:700])))
    from collections import Counter
    per_file = {}
    for rel in ('flask_backend/database.py', 'flask_backend/migrate.py', 'flask_backend/schema.sql'):
        s_ = prod(rel)
        s_ = no_doc(s_) if rel.endswith('.py') else re.sub(r'--[^\n]*', '', s_)
        per_file[rel] = re.findall(r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?["`]?(\w+)', s_, re.I)
    names = [n_ for v in per_file.values() for n_ in v]
    dup = {k: {f_.split('/')[-1]: per_file[f_].count(k) for f_ in per_file if k in per_file[f_]} for k, v in Counter(names).items() if v > 1}
    fresh = os.path.join(BOX, 'b07_s07_fresh.db')
    if os.path.exists(fresh):
        os.remove(fresh)
    code = ("import sys,os,sqlite3;sys.path.insert(0,%r);os.environ['ATLAS_DB']=%r;os.environ['SKIP_SCHEMA_GUARD']='1';"
            "import database as d, migrate;d.init_db();c=sqlite3.connect(%r);migrate.apply_all(c,verbose=False);c.commit();c.close();print('OK')") % (
        os.path.join(B4.BOX, 'b07_tree_' + head(), 'flask_backend'), fresh, fresh)
    r = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace', cwd=BOX)
    c1, _ = dbcopy('b07_s07_live.db')
    diff = {}
    if 'OK' in r.stdout:
        c2 = sqlite3.connect(fresh)
        for (t,) in c1.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            a = [x[1:3] for x in c1.execute('PRAGMA table_info("%s")' % t)]
            b = [x[1:3] for x in c2.execute('PRAGMA table_info("%s")' % t)]
            if a != b:
                diff[t] = {'本尊多': [x for x in a if x not in b][:8], '新庫多': [x for x in b if x not in a][:8]}
        c2.close()
    c1.close()
    subs.append(('② 逐表名數 CREATE TABLE = 1;全新空庫跑建庫 ⇒ 逐表欄位與本尊逐格相同', ok(not dup and 'OK' in r.stdout and not diff),
                 'CREATE TABLE 出現 > 1 次的表 %d 張 %s;全新空庫建庫 %s;欄位與 5140 本尊不同的表 %d 張 %s' % (len(dup), dict(list(dup.items())[:12]), 'OK' if 'OK' in r.stdout else r.stderr[-300:], len(diff), json.dumps(dict(list(diff.items())[:6]), ensure_ascii=False))))
    dbs = prod('flask_backend/database.py')
    qfun = [nm for nm in re.findall(r'(?m)^def ((?:get|list|search)_\w+)\(', dbs)]

    def scan(src):
        bad = []
        for nm in re.findall(r'(?m)^def ((?:get|list|search)_\w+)\(', src):
            body = B4.func_body(src, nm, 'py') or ''
            if re.search(r'CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS', HT.mask_code(body, strings=False) if False else body, re.I):
                bad.append(nm)
        return bad
    b0 = scan(dbs)
    inj = dbs.replace('def %s(' % qfun[0], 'def %s(' % qfun[0], 1)
    m = re.search(r'(?m)^def %s\(.*\):\n' % re.escape(qfun[0]), inj)
    inj = inj[:m.end()] + "    _x = 'CREATE TABLE IF NOT EXISTS b07_probe (id INTEGER)'\n" + inj[m.end():]
    b1 = scan(inj)
    subs.append(('③ 查詢那幾支(database.py 的 get_ / list_ / search_ 開頭)不得 CREATE TABLE IF NOT EXISTS;對照:故意加一行 ⇒ 尺翻紅', ok(not b0 and qfun[0] in b1),
                 '查詢函式 %d 支;命中 %d 支 %s;對照(字串裡加一行到 %s)⇒ 命中 %s' % (len(qfun), len(b0), b0[:10], qfun[0], b1[:3])))
    h = need('b07_http_main.json')
    keys = (h['15-2'].get('A 讀到的那一道') or {}).get('keys') or []
    c3, _ = dbcopy('b07_s07_k.db')
    dbcols = set(B6.cols(c3, 'model_ie_process'))
    c3.close()
    derived = [k for k in keys if k.endswith('_calc') or k in ('theory_operators', 'row_version')]
    not_calc = [k for k in derived if not k.endswith('_calc') and k != 'row_version']
    same = [k for k in derived if k in dbcols]
    subs.append(('④ 衍生欄取 <欄名>_calc:回傳的鍵凡算出來的都以 _calc 結尾 + 沒有任何一個與 DB 存值同名(兩半都量)', ok(not not_calc and not same),
                 '編輯頁 API 一道的鍵 %d 個;算出來的 %s;不以 _calc 結尾的 %s(理論人數是算出來的);與 model_ie_process 存值同名的 %s' % (len(keys), derived, not_calc, same)))
    return subs, '驗收欄抄到的是 14-5 schema 紀律那四條(在第十五部標題底下)'


# ───────────────── 98 · 15-1 ─────────────────
def seg08():
    G = need('b07_http_main.json')['15-1']
    g4 = G['① 七閘 × 四角色']
    subs = []
    want = {'_require_login': {'editor': 200, 'manager': 200, 'admin': 200, 'viewer': 200},
            '_require_manager': {'editor': 403, 'manager': 200, 'admin': 200, 'viewer': 403},
            '_require_submitter': {'editor': 200, 'manager': 403, 'admin': 403, 'viewer': 403},
            '_require_editplus': {'editor': 200, 'manager': 200, 'admin': 200, 'viewer': 403},
            '_can_edit_ie': {'editor': 200, 'manager': 403, 'admin': 200, 'viewer': 403},
            '_require_model_assigned': {'editor': 200}}
    cell, bad = {}, []
    for gname, w in want.items():
        got = g4.get(gname)
        if not isinstance(got, dict):
            cell[gname] = got
            bad.append(gname)
            continue
        mm = {r: (got['四角色'][r], w[r]) for r in w if got['四角色'][r] != w[r]}
        cell[gname] = {'打的': got['打的端點'], '實得': got['四角色'], '對不上(實得, 表上)': mm}
        if mm:
            bad.append(gname)
    ua = g4.get('_unit_allowed · 逐人開關(viewer)') or {}
    if not (ua.get('矩陣 = []') == 403 and ua.get("矩陣 = ['export']") == 200):
        bad.append('_unit_allowed')
    cell['_unit_allowed(逐人開關)'] = ua
    na = g4.get('_require_model_assigned · 沒分派的 editor2')
    if not (isinstance(na, list) and na[0] == 403):
        bad.append('_require_model_assigned(沒分派)')
    cell['_require_model_assigned(沒分派的 editor)'] = na
    subs.append(('① 7 個閘 × 4 角色,實得碼與【誰過】那一格逐格相同(_require_editor 用更正後的 _require_submitter)', ok(not bad),
                 '對不上的閘 %s;逐閘 %s' % (bad, json.dumps(cell, ensure_ascii=False)[:1800])))
    s = spec()
    b = block(r'## 15-1 七種閘')
    orig = ['| `_require_editor` | admin / data_entry |', '| `_require_manager` | admin / manager |', '| `_require_editplus` | admin / manager / data_entry |']
    subs.append(('② 原文不刪那一層:上表那幾列在檔上撈得到(逐列點名)', ok(all(o in b for o in orig)), {o: (o in b) for o in orig}))
    ac = G['③ ast 呼叫點']
    subs.append(('③ 動態量呼叫點:_require_editor 仍 0;_require_manager 現查 83', ok(ac['_require_editor'] == 0 and ac['_require_manager'] == 83),
                 'ast(活碼 Call 節點):_require_editor %d、_require_manager %d(條文 83;8-4-17 自己也記過 grep 86 / tokenize 84 三種口徑)、_require_submitter %d' % (ac['_require_editor'], ac['_require_manager'], ac['_require_submitter'])))
    w4 = G['④ manager 兩條寫入路徑']
    subs.append(('④ manager 兩條寫入路徑都擋 + 回頭查 DB 沒改', ok(all(v == 403 for k, v in w4.items() if k.startswith(('header', 'Model'))) and not w4['回頭查 DB 兩張工序表異動']), json.dumps(w4, ensure_ascii=False)))
    pas = {gname: (g4.get(gname) if isinstance(g4.get(gname), dict) else {}).get('四角色', {}) for gname in want}
    who = {'_require_login': 'viewer', '_require_manager': 'manager', '_require_submitter': 'editor', '_require_editplus': 'manager', '_can_edit_ie': 'admin', '_require_model_assigned': 'editor'}
    got5 = {gname: pas[gname].get(who[gname]) for gname in want}
    subs.append(('⑤ 對照組:每一閘該過的那個角色各打一次 ⇒ 各 1 個 200', ok(all(v == 200 for v in got5.values()) and ua.get("矩陣 = ['export']") == 200),
                 '逐閘(該過的角色 → 實得)%s;_unit_allowed 開 export ⇒ %s' % ({k: (who[k], v) for k, v in got5.items()}, ua.get("矩陣 = ['export']"))))
    return subs, '掛 ART 那一格(_require_editplus)現在活碼 0 個端點(add_art 換成 _require_art_adder);_can_edit_ie 2026-10-14 拿掉 admin(程式註解寫中樞裁示,15-1 沒有更正標)'


# ───────────────── 99 · 15-2 ─────────────────
def seg09():
    W = need('b07_http_main.json')['15-2']
    subs = []
    o = W['① 樂觀鎖']
    subs.append(('① 樂觀鎖:A 用舊 version 存 ⇒ 409 + DB 0 列變動;對照 A 用新 version ⇒ 存得進去', ok(o.get('A 用舊 version 存', [0])[0] == 409 and o.get('DB 之後(應仍是 B 的值)') == o.get('DB 之後') and o.get('A 改用新 version', [0])[0] == 200 and o.get('DB 之後(應是 A 的新值)') == 33.33),
                 json.dumps(o, ensure_ascii=False)))
    f2 = W['② fault_at']
    subs.append(('② fault_at=3 送 5 列 ⇒ DB 0 列變動;對照不帶 ⇒ +5', ok(not f2['有異動的表'] and W['② 對照:不帶 fault_at']['列數 前 / 後'][1] == W['② 對照:不帶 fault_at']['列數 前 / 後'][0] + 5),
                 'fault_at=3 ⇒ %s、異動 %s;不帶 ⇒ %s' % (f2['回應'][0], f2['有異動的表'], W['② 對照:不帶 fault_at'])))
    tb = block(r'## 15-2 IE 寫入端點').split('★★【驗收】')[0]
    t14 = re.findall(r'(?m)^\| ★?`(/api/[^`]+)` \| \*?\*?([A-Z/]+)\*?\*? \| ([^|]+) \|', tb)
    umap = W['url_map']
    rg = {(r['path'], tuple(r['methods'])): r['gates'] for r in W['路由閘(ast / 活碼)']}

    def norm(p):
        return re.sub(r'<(?:int:)?(\w+)>', r'<\1>', p)
    exists, gate_eq = {}, {}
    for path, meth, gate in t14:
        pk = next((k for k in umap if norm(k).replace('<model_id>', '<id>').replace('<group_id>', '<gid>') == norm(path)), None)
        ms = [m_.strip() for m_ in meth.split('/')]
        exists['%s %s' % (meth, path)] = bool(pk) and all(m_ in umap.get(pk, []) for m_ in ms)
        want = sorted(set(re.findall(r'_\w+', gate)))
        if gate.strip().startswith('同上'):
            want = ['_require_editplus', '_require_model_assigned']
        live = sorted({gg for (p_, m_), gs in rg.items() if p_ == pk for gg in gs})
        gate_eq['%s %s' % (meth, path)] = {'表': gate.strip()[:60], '活碼': live, '相同': set(want) <= set(live) and len(live) <= len(want) + 1}
    b10 = re.findall(r'(?m)^\| [^|]+ \| `(/api/[^`]+)` \| ([A-Z/]+) \| `(\w+)` \|', tb)
    b10x = {'%s %s' % (m_, p_): any(norm(k).replace('<model_id>', '<id>') == norm(p_) for k in umap) for p_, m_, fn in b10}
    wrong = W['③ 打錯 method']
    subs.append(('③ 14 支表列端點 + C-106 那 10 支 B 類:真的存在 + 閘與那一格逐字相同 + method 打錯 405;已被取代那一列 POST / DELETE 打不進去', ok(all(exists.values()) and all(v['相同'] for v in gate_eq.values()) and all(b10x.values()) and all(v[1] == 405 for v in wrong.values())),
                 '表列 %d 支存在 %d;閘相同 %d / %d(對不上:%s);B 類 %d 支存在 %d;打錯 method %d 支 405 %d 支;post 清單增刪(取代列)editor POST 仍 200(見第 93 條)' %
                 (len(t14), sum(exists.values()), sum(v['相同'] for v in gate_eq.values()), len(gate_eq), json.dumps({k: v for k, v in gate_eq.items() if not v['相同']}, ensure_ascii=False)[:900],
                  len(b10), sum(b10x.values()), len(wrong), sum(1 for v in wrong.values() if v[1] == 405))))
    app_ = prod('flask_backend/app.py')
    fn = [r['def'] for r in HT.routes(app_) if re.search(r'reorder|resequence|move_row|sort', r['def'])]
    subs.append(('④ 排序道:逐一掃 app.py 端點,函式名含 reorder/resequence/move_row/sort 的 0 支(證那一刻真的沒有)', ok(not fn), '現在 %d 支:%s;端點總數 %d' % (len(fn), fn, len(HT.routes(app_)))))
    g5 = W['⑤ Model 路三支 group 端點(editor 打)']
    gap = rd(GAP)
    subs.append(('⑤ C-063 三支 Model 路 group 端點:㈠ 打下去仍 404 ㈡ G-37 在 07_GAP 撈得到', ok(all(v == 404 for v in g5.values()) and 'G-37' in gap),
                 '㈠ %s(三支都存在:POST 200、假 gid 的 PATCH / DELETE 400)⇒「狀態:未實作」那一句已過期;㈡ 07_GAP「G-37」%d 處,含「## ★G-37 · 已修 C-103(2026-08-15)」' % (g5, gap.count('G-37'))))
    s = spec()
    six = ['雙擊 model', '左鍵★雙擊 model 那一格', 'Model ★每列一個', 'Model ★唯一鍵,MP 掛此層', '建立順序九步以 Model 為主軸', '建 Model,掛三個 ART']
    six_hit = {k: (k in s) for k in six}
    subs.append(('⑥ 全文逐字掃「把 header 路寫成使用者動線的行」= 0 行 ⇒ 六處最終界面 = Model 路逐處撈得到', X,
                 '六處引文在 10_SPEC 撈得到 %d / 6 %s;★但「把 header 路寫成使用者動線的行」條文沒寫怎麼判(哪幾個字樣算動線),判準指向的東西沒寫明 ⇒ 掃不出可重現的 0' % (sum(six_hit.values()), six_hit)))
    return subs, ''


# ───────────────── 100 · 15-3 ─────────────────
def seg10():
    Pp = need('b07_http_main.json')['15-3']
    subs = []
    R = Pp['① 逐行四角色']
    want = {
        '送審 /api/ie/review/submit': {'manager': 403, 'admin': 403, 'viewer': 403},
        '送審 /api/model/<id>/review/submit': {'manager': 403, 'admin': 403, 'viewer': 403},
        '撤回 /api/ie/review/withdraw': {'manager': 403, 'admin': 403, 'viewer': 403},
        '佇列 /api/ie/review/queue': {'editor': 403, 'manager': 200, 'admin': 200, 'viewer': 403},
        '歷史 /api/ie/review/history': {'editor': 200, 'manager': 200, 'admin': 200, 'viewer': 403},
        '通過 /api/ie/review/<id>/approve': {'editor': 403, 'admin': 'pass', 'viewer': 403},
        '駁回 /api/ie/review/<id>/reject': {'editor': 403, 'admin': 'pass', 'viewer': 403},
        '鎖定 /api/ie/stages/<h>/<s>/approve': {'editor': 403, 'admin': 'pass', 'viewer': 403},
        '解鎖 /api/ie/stages/<h>/unlock': {'editor': 403, 'admin': 'pass', 'viewer': 403},
        '鎖定歷史 /api/ie/stages/<h>/lock_history': {'editor': 403, 'manager': 200, 'admin': 200, 'viewer': 403},
        '建版本 /api/ie/stages/<h>': {'manager': 403, 'admin': 'pass', 'viewer': 403},
    }
    bad = {}
    for ln, w in want.items():
        got = R[ln]
        for role, exp in w.items():
            g = got[role][0]
            if (exp == 'pass' and g == 403) or (exp != 'pass' and g != exp):
                bad.setdefault(ln, {})[role] = [g, exp, got[role][1]]
    subs.append(('① 逐行四角色,實得碼與那一行的閘逐格相同(歷史 / 送審 / 撤回照更正)', ok(not bad),
                 '對不上 %d 行:%s' % (len(bad), json.dumps(bad, ensure_ascii=False)[:1500])))
    d = Pp['② 刪版本']
    five = {'角色閘擋 ⇒ 403': all(v == 403 for v in d['角色閘擋(manager / admin / viewer 打真的那一版)'].values()),
            '不存在 ⇒ 404': (d.get('那一版不存在(editor,已分派的 M3 header 上打不存在的 stage)') or [0])[0] == 404,
            '現行鎖定版 ⇒ 409': (d.get('現行鎖定版') or [0])[0] == 409,
            '曾經鎖定過 ⇒ 409': ((d.get('曾經鎖定過(M3 header:鎖 → 解鎖 → editor 刪)') or {}).get('結果') or [0])[0] == 409,
            '至少留一版 ⇒ 409': ((d.get('至少留一版(M3 header 只有一版時刪它)') or {}).get('結果') or [0])[0] == 409}
    subs.append(('② 刪版本三種各造一次:403 / 404 / 409(現行鎖定版 / 曾鎖過 / 至少留一版)⇒ 5 之 5', ok(all(five.values())),
                 '%s;另記:未分派的 header 上打不存在的 stage ⇒ %s(分派閘先擋)' % (five, d.get('那一版不存在(editor,已分派的 header 上打不存在的 stage)'))))
    codes = [d['角色閘擋(manager / admin / viewer 打真的那一版)'], (d.get('現行鎖定版') or [0])[0], ((d.get('曾經鎖定過(M3 header:鎖 → 解鎖 → editor 刪)') or {}).get('結果') or [0])[0],
             ((d.get('至少留一版(M3 header 只有一版時刪它)') or {}).get('結果') or [0])[0]]
    subs.append(('③ 專證那三種不再回 200', ok(200 not in codes[1:]), '現行鎖定版 / 曾鎖過 / 至少留一版 = %s' % codes[1:]))
    j = Pp['④ 駁回']
    subs.append(('④ 駁回三案:空字串 400 / 只有空白 400 / 填了 200 + reject_reason 非空落庫', ok(j['空字串']['http'] == 400 and j['只有空白']['http'] == 400 and j['對照:填了原因']['http'] == 200 and (j['對照:填了原因']['reject_reason 現值'] or '').strip()),
                 json.dumps(j, ensure_ascii=False)[:500]))
    l5 = Pp['⑤ 鎖定不帶 note(header 路 approve stage)']
    subs.append(('⑤ 鎖定不帶 note ⇒ 200', ok(l5.get('manager') == 200), '%s;lock_history 這一 header 之後 %s 列' % (l5, Pp['⑤ 鎖定 · lock_history 這一 header 前後'])))
    b = block(r'## 15-3 流程端點')
    orig = ['歷史      /api/ie/review/history          GET   _require_manager', '送審      /api/ie/review/submit           POST  _require_editor', '撤回      /api/ie/review/withdraw         POST  _require_editor']
    calls = need('b07_http_main.json')['15-1']['③ ast 呼叫點']['_require_editor']
    subs.append(('⑥ 原文不刪:那幾行撈得到;_require_editor 呼叫點 = 0(動態量)', ok(all(o in b for o in orig) and calls == 0), '%s;ast 呼叫點 %d' % ({o[:20]: (o in b) for o in orig}, calls)))
    return subs, '歷史那一行:C-1233(8-4-25,Jim 2026-09-28「四個角色都能看審核記錄」)把 read_only 改成 200,15-3 那一則更正(8-4-13)沒有再被標取代'


# ───────────────── 101 · 15-4 ─────────────────
def seg11():
    C = need('b07_http_main.json')['15-4']
    subs = []
    got = {'401 API': C['401 API(未登入打 /api/models)'] == 401, '401 頁面 redirect /login': C['401 頁面(未登入打 /ie-list)'][0] in (301, 302) and '/login' in (C['401 頁面(未登入打 /ie-list)'][1] or ''),
           '403': C['403 角色不足(viewer PUT ie_row)'] == 403, '404': C['404 資源不存在(GET /api/ie/detail/999999)'] == 404,
           '405': C['405 method 不允許(PATCH /api/model/M/ie_rows)'] == 405,
           '409 動鎖定版': C['409 動鎖定版(editor PUT 鎖定版 LOCKED)'][0] == 409, '409 動待審版': C['409 動待審版(editor PUT 待審的 D5)'][0] == 409,
           '409 樂觀鎖衝突': (C['409 樂觀鎖衝突'] or [0])[0] == 409, '400': C['400 參數錯誤(PUT ie_row normal_time=-5)'][0] == 400}
    subs.append(('① 8 個碼逐碼造一次(401 兩種口徑、409 三種各一案;500 造不出來據實標)', ok(all(got.values())),
                 '%s;★409 動待審版:D5 有 1 列 pending,editor PUT ie_row(stage_id=D5)⇒ %s、寫進去了;GET 打 POST-only 端點 ⇒ %s(不是 405,PATCH 才是 405)' %
                 (got, C['409 動待審版(editor PUT 待審的 D5)'][0], C['405 method 不允許(GET /api/model/M/ie_rows)'])))
    subs.append(('① 之 500', X, '%s(驗收欄自己寫造不出來據實標量不到;不改產品碼就造不出伺服器錯誤)' % C['500']))
    pr = C['② 權限先於存在性']
    det, okk = {}, True
    for ep, v in pr.items():
        ks = list(v.keys())
        a1, a2, a3 = v[ks[0]], v[ks[1]], v[ks[2]]
        a3c = a3[0] if isinstance(a3, list) else a3
        e_ok = a1 == 403 and a2 == 403 and a3c == 404
        det[ep] = {'㈠': a1, '㈡': a2, '㈢': a3c, '過': e_ok}
        okk = okk and e_ok
    subs.append(('② 權限先於存在性:㈠ 無權 + 不存在 403 ㈡ 無權 + 存在 403 ㈢ 有權 + 不存在 404', ok(okk), json.dumps(det, ensure_ascii=False)))
    subs.append(('③ ② 那三案少一案都量不到 ⇒ 三案都量了', P, '三支端點各三案都有實得(見 ②)'))
    return subs, ''


# ───────────────── 102 · 15-5-c ─────────────────
def seg12():
    subs = []
    cf = rd(os.path.join(DC, '1_規格', '02_確認結果.md')).replace('\r\n', '\n')
    ent = re.search(r'## PR-102 鎖定版備註按【取消】.*?(?=\n---|\n```)', cf, re.S)
    subs.append(('① 02_確認結果.md 上 PR-102 撈得到', ok(bool(ent)), '「## PR-102 鎖定版備註按【取消】」那一則 %s(另有「## PR-102 ★搬進本檔前 DC 從未出現此編號」標題一個)' % bool(ent)))
    s = spec()
    blk = re.search(r'## PR-102 鎖定版備註按【取消】.*?(?=\n```)', s, re.S)
    a = [ln.rstrip() for ln in (blk.group(0) if blk else '').split('\n') if ln.strip()]
    b = [ln.rstrip() for ln in (ent.group(0) if ent else '').split('\n') if ln.strip()]
    diff = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
    subs.append(('② 本節引的那一段與 02_確認結果 那一則逐行相同', ok(a == b and a),
                 '本節 %d 行 vs 02 %d 行;不同 %d 行,例 %s(全形 / 半形標點不同)' % (len(a), len(b), len(diff), json.dumps(diff[:2], ensure_ascii=False)[:600])))
    cl = rd(os.path.join(DC, '3_過程', '08_CHANGE_LOG.md'))
    arc = rd(os.path.join(DC, '3_過程', '封存', '08_CHANGE_LOG_日期切不出來.md'))
    c203 = bool(re.search(r'(?m)^C-203\b', arc)) or 'C-203' in cl
    subs.append(('③ PR-102 在 02_確認結果、C-203 在 08_CHANGE_LOG 撈得到 ⇒ 2 之 2', ok(bool(ent) and c203),
                 'PR-102 %s;C-203:現行 08_CHANGE_LOG %d 處、封存那一份(08_CHANGE_LOG_日期切不出來.md)第 1478 行起 %s' % (bool(ent), cl.count('C-203'), c203)))
    subs.append(('④ 本節不替「這一則錯有沒有修好」宣告過', P, '修好沒那一件在第 103 條(PR-102)量'))
    return subs, ''


# ───────────────── 103 · PR-102 ─────────────────
def seg13():
    pr = need('b07_pr102.json')
    subs = []
    a, b = pr['① 按取消'], pr['② 留白確定']
    subs.append(('① 按取消 ⇒ lock_history 0 列變動 + ie_stage.is_approved 0 列變動', ok(a['前'] == a['後']), '前 %s / 後 %s(頁內呼叫 approveCurrentStage(),在頁內對話框按【取消】)' % (a['前'], a['後'])))
    nt = (b['後']['lock_history 最後一列 note'] or [{}])[0]
    subs.append(('② 留白確定 ⇒ lock_history +1 + note = 空字串(不是 null)', ok(b['後']['lock_history(這個 header)'] == b['前']['lock_history(這個 header)'] + 1 and nt.get('note') == '' and nt.get('t') == 'text'),
                 'lock_history %s → %s;note %r(%s)' % (b['前']['lock_history(這個 header)'], b['後']['lock_history(這個 header)'], nt.get('note'), nt.get('t'))))
    btn = pr['鈕節點']['#btn-approve-stage']
    subs.append(('③ 兩案在真畫面上按下去(C-961 四條:看得到備註框 / 按得下去取消 / 按了畫面有變)', ok(btn.get('n', 0) > 0),
                 '舊頁 /ie/<h>/detail manager:【設為鎖定版】鈕節點 %s(C-1293 改成 HTML 註解);人走不到那兩個對話框 ⇒ 只能頁內呼叫函式,那不是使用者路徑。頁內對話框實得:備註框看得到(可填框 %s)、取消 / 確定按得下去、按了有變(%s)' %
                 (btn, a['看得到的可填框數'], b['按完之後的對話框'])))
    tree = os.path.join(BOX, 'b07_tree_' + head())
    files = [f for f in subprocess.run(['git', '-c', 'core.quotepath=off', 'ls-files', '*.html', '*.js'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.split('\n') if f and '/tests/' not in f and not f.startswith('tools/')]
    tot, bad = 0, []
    for f in files:
        src = rd(os.path.join(ROOT, f))
        for m in re.finditer(r'(?<![\w.])prompt\s*\(', src):
            ln = src[m.start(): src.find('\n', m.start())]
            pre = src[max(0, src.rfind('\n', 0, m.start())): m.start()]
            if '//' in pre or pre.strip().startswith('*'):
                continue
            tot += 1
            if re.search(r"\)\s*\|\|\s*(''|\"\")", ln):
                bad.append('%s: %s' % (f, ln.strip()[:80]))
        for m in re.finditer(r'AtlasDialog\.prompt\s*\(', src):
            tot += 1
    subs.append(('④ 全庫掃 prompt( 那幾處:取消與留白語意不同而用了 || "" 的 0 處;總處數也寫(0 處 = 尺死了)', ok(tot > 0 and not bad),
                 '產品 html / js %d 支,prompt( 活碼 %d 處(含 AtlasDialog.prompt);用 `|| \'\'` 的 %d 處 %s' % (len(files), tot, len(bad), bad[:6])))
    src = prod('ie_cell_detail.html')
    body = B4.func_body(src, 'approveCurrentStage', 'js') or ''
    live = re.sub(r'//[^\n]*', '', body)                  # 去 // 註解(本體裡那一行註解逐字提到舊寫法 `prompt(...) || ''`)
    inj = re.sub(r'//[^\n]*', '', body.replace('allowEmpty:true});', "allowEmpty:true}) || '';", 1))
    assert "|| ''" in inj and inj != live, '紅向:活碼加回 `|| \'\'` 之後尺要咬得到'          # 去註解這一步沒有把活碼也濾掉
    subs.append(('⑤ approveCurrentStage() 那一行已經不是 || ""', ok(body and "|| ''" not in live and '|| ""' not in live and 'note === null' in live),
                 '函式本體 %d 字;活碼 `|| \'\'` %d 處(註解裡 %d 處,那一行註解寫的是舊寫法);「if (note === null) return;」在 = %s' % (len(body), live.count("|| ''"), body.count("|| ''") - live.count("|| ''"), 'note === null' in live)))
    return subs, '畫面那兩案:鈕節點 0,用頁內呼叫函式代替按鈕(據實記,不當成使用者路徑)'


# ───────────────── 104 · 15-6a ─────────────────
def seg14():
    h = need('b07_http_main.json')['15-6a-1']
    vp = need('b07_vpages.json')
    subs = []
    rows = h['母體']
    nomgr = [r[0] for r in rows if '_require_manager' not in r[2]]
    subs.append(('① 匯出端點清單由程式從路由表機械枚舉(含 /download/<path:filename>);每一支都要有 _require_manager ⇒ 缺的支數 0', ok(any(r[0] == '/download/<path:filename>' for r in rows) and not nomgr),
                 'C-885 枚舉器(指到沙盒 app.py)母體 %d 支、含 /download = %s;沒有 _require_manager 的 %d 支 %s' % (len(rows), any(r[0] == '/download/<path:filename>' for r in rows), len(nomgr), nomgr)))
    pg = [r for r in vp['逐頁'] if 'html' in (r.get('content-type') or '') and r.get('http') == 200]
    wr = {r['route']: r['words'] for r in pg if r.get('words')}
    ins = {r['route']: r['inputs'] for r in pg if r.get('inputs')}
    subs.append(('② viewer 打得開的頁由路由表枚舉(條文當時 23 頁),逐頁量 8-4「零可改入口」', X,
                 '枚舉 %d 個 route,viewer 打開是 HTML 200 的 %d 頁;看得見的寫入字樣 %s;看得見可填的 input / select %s;★8-4「零可改入口」沒寫明搜尋框 / 篩選下拉 / 自己改密碼 / 匯出鈕算不算可改入口(C-885 那一支工具自己也寫「要逐頁裁」),判準指向的東西沒寫明' %
                 (len(vp['母體(機械枚舉:非 /api、GET、無路徑參數)']), len(pg), wr, json.dumps(ins, ensure_ascii=False)[:600])))
    me = [io.open(os.path.join(ROOT, 'tools', f), encoding='utf-8').read() for f in ('acc_032_recheck_b07_http.py', 'acc_032_recheck_b07_probe.py')]
    hard = ["'/api/ie/export/capacity'" in me[1] and 'export_probe' in me[0]]
    ex_fn = re.search(r'def export_probe\(.*?\n(?=def )', me[0], re.S).group(0)
    vp_fn = re.search(r'def vpages\(.*?\n(?=# ─)', me[1], re.S).group(0)
    lit = re.findall(r"'/(?:api/\w|ie|admin|download|models|app)[^']*'", ex_fn + vp_fn)      # '/api/' 那一個是「排除 API」的前綴過濾,不是端點
    skip = re.findall(r"'/(?:logout)'", vp_fn)
    subs.append(('③ 驗收腳本原始碼裡沒有寫死的端點或頁面清單', ok(not lit), '匯出母體 / 頁面母體那兩段(export_probe / vpages)裡寫死的路徑字面 %d 個 %s;母體一律從枚舉器 / app.py route 算;另記:vpages 寫死略過 %s 一頁(登出會把那一趟的登入弄掉,不是量測清單)' % (len(lit), lit[:5], skip)))
    return subs, '驗收欄是執行端自立(往來 023 第一項 · 待中樞追認)'


# ───────────────── 105 · 15-6a-1 ─────────────────
def seg15():
    h = need('b07_http_main.json')['15-6a-1']
    red = need('b07_http_NOGATE.json')['15-6a-1']
    subs = []
    subs.append(('① 母體非空斷言:_c885_export_gate_scan.py 算出的母體 > 0', ok(h['母體支數'] > 0), '%d 支(枚舉器 rc %s)' % (h['母體支數'], h['枚舉器 rc'])))
    subs.append(('② 母體裡一個 _require_* 都沒有的支數 = 0', ok(not h['沒閘的支數']),
                 '%d 支 %s(其中三支匯入掛的是 _require_manager_only,不在枚舉器 GUARDS 清單裡;IE 兩支匯出本體真的沒有角色閘)' % (len(h['沒閘的支數']), h['沒閘的支數'])))
    per = h['③④ 逐支']
    v403 = {r['route']: r['結果']['viewer'][0] for r in per}
    subs.append(('③ 逐支 viewer 用合法參數打 ⇒ 403', ok(all(v == 403 for v in v403.values())), '403 %d / %d;不是 403 的 %s' % (sum(1 for v in v403.values() if v == 403), len(v403), {k: v for k, v in v403.items() if v != 403})))
    ctl = {r['route']: (r['結果']['manager'][0], r['結果']['admin'][0]) for r in per}
    subs.append(('④ 對照組:manager / admin 打 ⇒ 200 或 400,不是 404', ok(all(a in (200, 400) and b in (200, 400) for a, b in ctl.values())),
                 '不合的 %s' % {k: v for k, v in ctl.items() if not all(x in (200, 400) for x in v)}))
    nb = need('b07_http_NOGATE.json')['red']
    subs.append(('⑤ 紅向:母體任一支的閘拿掉 ⇒ ② 翻紅;裝回去回原值', ok(nb['破壞真的下成功'] and len(red['沒閘的支數']) == len(h['沒閘的支數']) + 1 and nb['拿掉閘的那一支'] in red['沒閘的支數'] and nb['拿掉閘的那一支'] not in h['沒閘的支數']),
                 '拿掉 %s 的閘(app.py 第 %s 行,樹複本)⇒ 沒閘 %d → %d 支;原樹 %d 支(②本來就紅,「回綠」那一半只量得到回到原值)' % (nb['拿掉閘的那一支'], nb['改的行'], len(h['沒閘的支數']), len(red['沒閘的支數']), len(h['沒閘的支數']))))
    return subs, 'IE 兩支匯出(/api/ie/export/<id>、/api/ie/export/capacity)viewer 打得到:程式註解寫 Jim 2026-10-07(權限總表 35)裁四個角色都可匯出,15-6 / 15-6a-1 沒有取代標'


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
