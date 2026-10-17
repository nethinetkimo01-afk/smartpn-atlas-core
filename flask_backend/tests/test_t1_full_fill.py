# -*- coding: utf-8 -*-
r"""T-1 一組數據建滿實測 —— **資料層三幕**（幕一建滿／幕二不變式／幕七邊界）。

劇本 ＝ `00_HANDOFF/IE_TEST_SCENARIO.md`（★重建版，非原檔，見該檔檔頭與 PR-115）。

## ★★2026-10-17 幕二輸入與期望值改依規格 §9-2 新值（紅向修理隊 C;測試落後規格,不是放寬）

原本幕二的逐道輸入／期望（D1 36、D3~D9 手填標時、裁斷 571.1、水蜘蛛含入理論人數、STF 除數段層 190）
**早於 C-310／C-505／BT-18**，現行規格已明文取代：
  · `DC 1_規格/M1_IE/10_SPEC.md:8141-8166` §9-2 表:輸入一律取資料頁籤範例值(中樞 20261012_1045 條 4,同檔 :8175)
  · 同檔 :8168-8172 依 C-310 更新(標準時間 ＝ 正常時間 × (1+寬放%),裁斷機也套寬放;ATOM 標時是公式不可手填)
  · 同檔 :8180-8188 新側算:裁斷 512.3／17.076667、針車 63.8／2.126667、成型 22／0.947222、STF 44／2.322222、
    CSA 20.150556、C2B 22.472778;★水蜘蛛不進理論人數合計(:8188;§9-2 表水蜘蛛列 :8146)
  · 成型UV、STF 逐列 EOLR 190(:8180;BT-23,database._row_eolr_divisor)
∴ 本檔幕二改用 §9-2 新輸入,期望值逐項由該節表格手算(不從系統反推)。下方「571.1」一段是**舊帳**,只留作對照。

## ★本輪（F-131／F-135／F-136 之後）改了什麼

| 項 | 改前 | 改後 |
|---|---|---|
| 分區數 | 19（含同材共裁）| **18**（F-131 移除同材共裁；F-134 定版）|
| 幕二建法 | 只湊**段合計**（`裁斷手工` 吃餘數、其餘段平均分攤）| **逐道照劇本原輸入建**（層/片/刀/連刀/正常時間/寬放）|
| STF 除數 | 30（EOLR 120）**錯** | **18.947（EOLR 190）**，F-130 五 |
| post 七組 | 沒建 | **真的建 7 列 `model_post_op` ＋ 值**（走 D-4 長表，不是舊六欄）|
| 裁斷合計 | 583.2 | **571.1**（＝ 583.2 − 同材共裁 12.1；推導見下）|
| 總標時 | 斷言 841.86 | **不列驗收**（F-130 裁定 3）|

## ★★裁斷合計為什麼是 571.1 而不是 563.2（本輪機械對帳，附算術）

劇本 `:45` 的算式寫著 `36+9.6+**380**(post七組)+…+12.1 = 563.2`，
但同一份劇本 `:34` 列的七組是 `120 80 60 50 40 30 20`：

```
Σ(七組)   = 400          Σ(前六組) = 380      差 20 ＝ 涂边那一組
七組理論人數 4+2.667+2+1.667+1.333+1+0.667 = 13.334 ；×30 = 400.02  → 佐證 400
```

∴ **劇本 `:45` 的「380(post七組)」是把七組加成六組**（漏 `涂边` 20 秒）。
連帶的三個帳目全部因此對上：

```
含同材共裁 ＋ post400 = 583.2   ← F-124 定版，且 583.2/30+2 = 21.44 ＝劇本:46 逐位元相同
含同材共裁 ＋ post380 = 563.2   ← 劇本:45（漏 20）
F-124 掛著的「差 7.9」 = 20（涂边） − 12.1（同材共裁）  ← 同一個 7.9，根因即此
```

**F-130 裁定 2 說「583.2 是重複計入 12.1」不成立**：583.2 是 post 修正成 400 後的正確值。
∴ F-131 移除同材共裁之後的**唯一自洽解**：

```
裁斷合計標時  = 583.2 − 12.1     = 571.1
裁斷理論人數  = 21.44 − 12.1/30  = 21.0366667   ；複驗 571.1/30 + 水蜘蛛2 差 0.00e+00
```

★本檔採 **571.1**，並把 563.2／583.2 兩個舊值連同算術一起印出來（`T2-R` 對帳條）。
待裁項見 `PENDING_RULINGS`（本輪新增）。

## ★F-135 凍結分區的處置

`裁斷手工／YINGHUI／移印／轉印` 真庫 **0 列 → 規格凍結、不列入驗收**。
本檔**照建它們的道**（它們仍在 F-134 的 18 個定版內、劇本也給了輸入），
但 **T1-1 的驗收判準只算 14 個有資料分區**，凍結的 4 個**另列、不判對錯**。

## 本檔涵蓋哪幾幕（★據實標明，不宣稱做完七幕）

| 幕 | 內容 | 本檔 |
|---|---|---|
| 一 | 建滿 18 分區（＋四段水蜘蛛列）| ✅ |
| 二 | 逐道對劇本 ＋ **守恆三式** ＋ PPH ＋ 裁斷關係 ＋ STF 190 | ✅ |
| 三／四／五 | 三角色／聯動／審核 | ⬜ 需瀏覽器（另檔）|
| 六 | 編制表取數 | ⬜ 編制表線全停 |
| 七 | 邊界異常 | 🔶 資料層可測的 5 條 |

## 口徑（R10）

隔離臨時庫（`ATLAS_DB` 指 temp），**不碰真庫／129／5000／5010／5020**。
資料**合成、去識別化**（`MODEL-T1`、`ART-T1xx`），**數字不是真庫統計**。

## 主斷言的優先序（IE_TEST_SCENARIO 幕二）

**不變式優先於快照**：① 守恆三式 → ② `PPH ＝ EOLR÷C2B MP` → ③ 段 `IE秒÷除數＋水蜘蛛`
→ ④ 逐道標時。前三項可機械複驗、精確；第四項對的是劇本逐格原值。
"""
import os
import shutil
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, FB)

R = []
TMP = tempfile.mkdtemp(prefix='t1_fill_')
WORK = os.path.join(TMP, 'atlas.db')
os.environ['ATLAS_DB'] = WORK
os.environ.setdefault('SKIP_SCHEMA_GUARD', '1')

EOLR = 120
DIV = 3600.0 / EOLR                    # ＝ 30.0
EOLR_STF = 190                         # ★F-130 五：STF 段用 EOLR 190
DIV_STF = 3600.0 / EOLR_STF            # ＝ 18.947368…

# ── 劇本逐道原輸入（IE_TEST_SCENARIO.md 幕二 2-1～2-4，一字不改）───────────────
# 裁斷 post 七組（劇本 :34）：工序名 → 標時
POST7 = [('印线', 120.0), ('磨皮', 80.0), ('强式片皮', 60.0), ('削皮', 50.0),
         ('擦膠', 40.0), ('贴补强', 30.0), ('涂边', 20.0)]
# 各段水蜘蛛人數 —— ★2026-10-17 依 10_SPEC.md:8146(§9-2 水蜘蛛列:資料頁籤 裁斷!C76、針車!C39、成型!C32、STF!C37 皆為 2)
WS = {'cutting': 2.0, 'stitching': 2.0, 'assembly': 2.0, 'stf': 2.0}
DIV_ROW190 = 3600.0 / 190              # 成型UV、STF 逐列 EOLR 190(10_SPEC.md:8180;BT-23)

# ── 幕二逐道期望標時(10_SPEC.md:8143-8165 §9-2 表『標時』欄新值,逐列手算)──────────
EXP_ROW = {'D1': 3600.0 / 300 / 4 / 1 * 2 * 1.10,     # 6.6
           'D2': 3600.0 / 180 / 2 / 2 * 1 * 1.10,     # 5.5
           'D3': 10 * 1.10,
           'D4': 30.0 / 4 * 2 * 1.12, 'D5': 30.0 / 4 * 2 * 1.12,
           'D6': 30.0 / 4 * 2 * 1.12, 'D7': 30.0 / 4 * 2 * 1.12,   # 16.8
           'D8': 10 * 1.10, 'D9': 10 * 1.10,
           'S1': 11.0, 'S2': 11.0, 'S3': 11.0, 'S4': (4 + 8 + 76 - 60) * 1.10,   # 30.8
           'A1': 11.0, 'A2': 11.0,
           'T1': 11.0, 'T2': 11.0, 'T3': 11.0, 'T4': 11.0}
# 該道理論人數的除數:成型UV、STF 逐列 190,其餘 CSA 30
ROW_DIV = {k: (DIV_ROW190 if k in ('A2', 'T1', 'T2', 'T3', 'T4') else DIV) for k in EXP_ROW}
_SEGOF = {'D': 'cutting', 'S': 'stitching', 'A': 'assembly', 'T': 'stf'}
POST_SUM = sum(v for _n, v in POST7)   # 400(★不乘寬放,中樞 20261010_1620 條 2)

# ── 幕二段合計期望（★由上面的逐道輸入推出，不是另外抄一份）──────────
EXP_SEC = {sg: sum(v for k, v in EXP_ROW.items() if _SEGOF[k[0]] == sg) for sg in _SEGOF.values()}
EXP_SEC['cutting'] += POST_SUM
EXP_TH = {sg: sum(v / ROW_DIV[k] for k, v in EXP_ROW.items() if _SEGOF[k[0]] == sg) for sg in _SEGOF.values()}
EXP_TH['cutting'] += POST_SUM / DIV
# 規格 10_SPEC.md:8181-8186 印出來的(六位)值 —— 只用來自檢上面的手算沒抄錯
SPEC_PRINTED = {'sec': {'cutting': 512.3, 'stitching': 63.8, 'assembly': 22.0, 'stf': 44.0},
                'th': {'cutting': 17.076667, 'stitching': 2.126667, 'assembly': 0.947222, 'stf': 2.322222},
                'csa': 20.150556, 'c2b': 22.472778}
# 帳上舊快照（只作對帳輸出，不作判準）
LEGACY = {'563.2 劇本:45（post 加成六組＋含同材共裁）': 563.2,
          '583.2 F-124 定版（post400＋含同材共裁）': 583.2}

# ★F-134 定版 18 分區；F-135 凍結 4 個（真庫 0 列，不列入驗收）
ZONES = {
    'cutting':   ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印'],
    'stitching': ['主流', '支流', '折边', '電腦針車'],
    'assembly':  ['成型主區', '成型UV'],
    'stf':       ['打粗', '水洗', '照射', '貼底'],
}
FROZEN = {'裁斷手工', 'YINGHUI', '移印', '轉印'}          # F-135／F-136
GHOST = '同材共裁'                                        # F-131 已整項移除


sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def build_db():
    c = sqlite3.connect(WORK)
    c.row_factory = sqlite3.Row          # 與 database.py::get_conn() 同形狀（D-51）
    c.executescript('''
        CREATE TABLE model (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);
        CREATE TABLE model_ie_process (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model_id INTEGER, eolr INTEGER, segment TEXT, zone TEXT, seq INTEGER,
            process_name TEXT, part_name TEXT, mat_cat TEXT, machine TEXT,
            layers_per_cut REAL, qty_per_pair REAL, cut_per_hour REAL, interlock_cut INTEGER,
            normal_time REAL, allowance_pct REAL, standard_time REAL, actual_operators REAL,
            machine_speed REAL, machine_cut_time REAL,
            bobbin_change_time REAL, manual_time REAL, clamp_change_time REAL, machine_time REAL,
            row_eolr REAL, machine_type TEXT, machine_qty REAL,
            post_marking_std REAL, post_marking_act REAL,
            post_skiving_std REAL, post_skiving_act REAL,
            post_attach_std  REAL, post_attach_act  REAL,
            post_edge_std    REAL, post_edge_act    REAL,
            post_heat_std    REAL, post_heat_act    REAL,
            post_polish_std  REAL, post_polish_act  REAL);
    ''')
    c.commit()
    import migrate as mg
    for s in next(m for m in mg.MIGRATIONS if m['id'] == 'M035')['sql']:
        c.execute(s)
    c.commit()
    return c


def main():
    print('=' * 92)
    print('T-1 一組數據建滿（資料層三幕：幕一建滿／幕二不變式／幕七邊界）')
    print('=' * 92)
    conn = build_db()
    try:
        import database as db
        conn.execute("INSERT INTO model(id,name) VALUES(1,'MODEL-T1')")
        nid = [1000]

        def add(seg, zone, **kw):
            nid[0] += 1
            eolr = EOLR_STF if seg == 'stf' else EOLR
            cols = ['id', 'model_id', 'eolr', 'segment', 'zone', 'seq', 'process_name']
            vals = [nid[0], 1, eolr, seg, zone, kw.pop('seq', 1),
                    kw.pop('process_name', '%s-%d' % (zone, nid[0]))]
            for k, v in kw.items():
                cols.append(k); vals.append(v)
            conn.execute('INSERT INTO model_ie_process(%s) VALUES(%s)'
                         % (','.join(cols), ','.join('?' * len(cols))), vals)
            return nid[0]

        # ═══ 幕一 · 逐道照劇本建滿 18 分區 ═════════════════════════════════════
        # ── 裁斷(★10_SPEC.md:8143-8153 §9-2 新輸入,取自資料頁籤 裁斷!r11/r12/r20/r28/r36/r44/r52/r60/r68)──
        #    裁斷機:刀數公式 = 正常時間,再乘寬放(C-310);ATOM 類:切割÷層×片 再乘寬放 12(標時是公式,不可手填)
        d1 = add('cutting', '裁斷機', seq=1, process_name='D1',
                 layers_per_cut=4, qty_per_pair=2, cut_per_hour=300,
                 interlock_cut=1, allowance_pct=10, actual_operators=1)
        add('cutting', '裁斷機', seq=2, process_name='D2',
            layers_per_cut=2, qty_per_pair=1, cut_per_hour=180,
            interlock_cut=2, allowance_pct=10, actual_operators=1)
        add('cutting', '裁斷手工', process_name='D3', normal_time=10.0, allowance_pct=10.0, actual_operators=1)
        for z, pn in (('ATOM', 'D4'), ('EMMA', 'D5'), ('Laser', 'D6'), ('YINGHUI', 'D7')):
            add('cutting', z, process_name=pn, part_name=pn, layers_per_cut=4, machine_speed=2000,
                qty_per_pair=2, machine_cut_time=30.0, allowance_pct=12.0, actual_operators=1)
        for z, pn in (('移印', 'D8'), ('轉印', 'D9')):
            add('cutting', z, process_name=pn, normal_time=10.0, allowance_pct=10.0, actual_operators=1)

        # ── 裁斷機 post 七組（D-4 長表，F-127）：掛在 D1 那一道 ──────────────────
        for i, (nm, std) in enumerate(POST7, start=1):
            conn.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,active)'
                         ' VALUES(1,?,?,?,?,1)', ('cutting', '裁斷機', i, nm))
            op_id = conn.execute('SELECT id FROM model_post_op WHERE model_id=1 AND '
                                 'segment=? AND zone=? AND seq=?',
                                 ('cutting', '裁斷機', i)).fetchone()[0]
            conn.execute('INSERT INTO model_ie_post_value(row_id,post_op_id,std) VALUES(?,?,?)',
                         (d1, op_id, std))

        # ── 針車(10_SPEC.md:8156-8159;資料頁籤 針車!r11/r18/r25/r32)：正常時間 × (1 + 寬放/100) ──
        for z, pn in (('主流', 'S1'), ('支流', 'S2'), ('折边', 'S3')):
            add('stitching', z, process_name=pn, normal_time=10.0, allowance_pct=10.0,
                actual_operators=1)
        # ★電腦針車:正常時間 = (換線芯+換夾板+機器)−手工 = 28(衍生,database.row_normal_time)
        add('stitching', '電腦針車', process_name='S4', bobbin_change_time=4, manual_time=60,
            clamp_change_time=8, machine_time=76, allowance_pct=10.0, actual_operators=1)

        # ── 成型(10_SPEC.md:8160-8161;成型!r11/r25)── 成型UV 逐列 EOLR 190
        add('assembly', '成型主區', process_name='A1', normal_time=10.0, allowance_pct=10.0,
            actual_operators=1)
        add('assembly', '成型UV', process_name='A2', row_eolr=190, normal_time=10.0,
            allowance_pct=10.0, actual_operators=1)

        # ── STF(10_SPEC.md:8162-8165;STF!r10/r17/r24/r30)── 逐列 EOLR 190(除數 18.947)
        for z, pn in (('打粗', 'T1'), ('水洗', 'T2'), ('照射', 'T3'), ('貼底', 'T4')):
            add('stf', z, process_name=pn, row_eolr=190, normal_time=10.0, allowance_pct=10.0,
                actual_operators=1)

        # ── 水蜘蛛：★只有人數、無標時（F-105／IE_SPEC §二 r33）—— 四段各一列 ────
        for seg, n in WS.items():
            add(seg, '水蜘蛛', process_name='水蜘蛛', actual_operators=n)
        conn.commit()

        # ── T1-1 驗收範圍 14 分區每一個都有值（凍結 4 個另列，F-135）──────────────
        scope, frozen_seen, empty = [], [], []
        for seg, zs in ZONES.items():
            for z in zs:
                n = conn.execute(
                    'SELECT COUNT(*) FROM model_ie_process WHERE segment=? AND zone=?',
                    (seg, z)).fetchone()[0]
                tag = '%s/%s' % (seg, z)
                if z in FROZEN:
                    frozen_seen.append('%s(%d列)' % (tag, n))
                elif n > 0:
                    scope.append(tag)
                else:
                    empty.append(tag)
        ck('T1-1 ★★驗收範圍 **14 個有資料分區**每一個都有值（F-135：凍結 4 個不列入驗收）',
           len(scope) == 14 and not empty,
           '驗收有值 %d 區／空區 %d 個%s；凍結區（不判對錯）%s'
           % (len(scope), len(empty), ('：%s' % empty) if empty else '', frozen_seen))

        ck('T1-1b ★分區定版總數 ＝ 18（F-134：裁斷8／針車4／成型2／STF4）',
           sum(len(v) for v in ZONES.values()) == 18 and len(ZONES['cutting']) == 8,
           '實得 %d 個（裁斷 %d）' % (sum(len(v) for v in ZONES.values()),
                                     len(ZONES['cutting'])))

        # ── T1-2 水蜘蛛是「列」不是第 19 個分區（F-125 之二）──────────────────────
        ws_rows = conn.execute(
            "SELECT COUNT(*) FROM model_ie_process WHERE zone='水蜘蛛'").fetchone()[0]
        ck('T1-2 ★水蜘蛛四段皆有列，但**不算一個分區**（F-125 之二）',
           ws_rows == 4 and '水蜘蛛' not in sum(ZONES.values(), []),
           '水蜘蛛列數 %d／18 分區清單含水蜘蛛=%s'
           % (ws_rows, '水蜘蛛' in sum(ZONES.values(), [])))

        # ── T1-3 ★F-131 回退守衛：同材共裁**不再是分區**，且 fail-loud ──────────────
        ck('T1-3 ★★F-131 回退守衛：`同材共裁` 已非 IE 分區 → `get_zone_cols` 回 None 且不在清單'
           '（有人把它加回來，本條當場轉紅）',
           db.get_zone_cols('cutting', GHOST) is None
           and GHOST not in sum(ZONES.values(), [])
           and GHOST not in db.CUTTING_ZONE_TYPE
           and GHOST not in db.CUTTING_ZONES_SPEC,
           'get_zone_cols=%r／在ZONES=%s／在CUTTING_ZONE_TYPE=%s／在CUTTING_ZONES_SPEC=%s'
           % (db.get_zone_cols('cutting', GHOST), GHOST in sum(ZONES.values(), []),
              GHOST in db.CUTTING_ZONE_TYPE, GHOST in db.CUTTING_ZONES_SPEC))

        # ── T1-4 水蜘蛛欄數 ＝ 2（F-105）────────────────────────────────────────
        ck('T1-4 水蜘蛛欄數 ＝ 2（process_name／actual_operators；F-105）',
           db.get_zone_cols('cutting', '水蜘蛛') == ['process_name', 'actual_operators'],
           '實得 %s' % db.get_zone_cols('cutting', '水蜘蛛'))

        # ── T1-5 post 七組真的建出來了（前提斷言：否則 T2-0 是空的綠燈）──────────
        ops = db.model_post_ops(1, 'cutting', '裁斷機', conn)
        pv = db.post_values_for_rows([d1], conn)
        post_sum = sum(v['std'] for v in pv.get(d1, {}).values() if v['std'] is not None)
        ck('T1-5 ★★前提斷言：裁斷機 post **七組**真的建出來且 Σ標時 ＝ 400（劇本 :34 逐項）',
           len(ops) == 7 and abs(post_sum - 400.0) < 1e-9,
           '實得 %d 組 %s／Σ標時 %.2f' % (len(ops), [o['name_zh'] for o in ops], post_sum))

        # ═══ 幕二 · 不變式（優先序 ①②③，再逐道）════════════════════════════════
        post_map = db.post_values_for_rows(
            [r[0] for r in conn.execute('SELECT id FROM model_ie_process')], conn)

        def seg_roll(seg):
            """該段的 (理論人數, IE秒)。★STF 用 EOLR 190（F-130 五）。"""
            eolr = EOLR_STF if seg == 'stf' else EOLR
            th = sec = 0.0
            for z in ZONES[seg] + ['水蜘蛛']:
                rows = [dict(r) for r in conn.execute(
                    'SELECT * FROM model_ie_process WHERE segment=? AND zone=?', (seg, z))]
                if not rows:
                    continue
                for r in rows:
                    # ★空 list ＝「已遷移、這列沒有 post 值」；None 才是「還沒遷移」
                    r['_post_dyn'] = list(post_map.get(r['id'], {}).values())
                r = db.zone_rollup(rows, eolr, seg, z)
                th += r['theory']
                sec += r['ie_sec']
                # ★2026-10-17:水蜘蛛【不】進理論人數合計(10_SPEC.md:8188、:8146)—— 原本測試自己在這裡 += 水蜘蛛人數(F-105 舊口徑)
            return th, sec

        roll = {s: seg_roll(s) for s in ZONES}
        cut_th, cut_sec = roll['cutting']
        sew_th, sew_sec = roll['stitching']
        asm_th, asm_sec = roll['assembly']
        stf_th, stf_sec = roll['stf']

        # ── T2-0 前提：四段 Σ 標時逐段對劇本原值 ─────────────────────────────────
        for seg, got in (('cutting', cut_sec), ('stitching', sew_sec),
                         ('assembly', asm_sec), ('stf', stf_sec)):
            ck('T2-0 ★前提斷言：%s 段 Σ 標時 ＝ %.2f（逐道由 §9-2 新輸入算出，非湊數）'
               % (seg, EXP_SEC[seg]),
               abs(got - EXP_SEC[seg]) < 1e-9,
               '實得 %.6f（差 %.2e）' % (got, got - EXP_SEC[seg]))

        # ── T2-R ★裁斷合計三個候選的對帳（不是判準，是把算術攤開給下一棒看）───────
        ck('T2-S ★自檢：本檔逐道手算的段合計 ＝ 規格 10_SPEC.md:8181-8186 印出的新值(標時零誤差、理論 |差| ≤ 5e-7)',
           all(abs(EXP_SEC[k] - v) < 1e-9 for k, v in SPEC_PRINTED['sec'].items())
           and all(abs(EXP_TH[k] - v) < 5e-7 for k, v in SPEC_PRINTED['th'].items())
           and abs(EXP_TH['cutting'] + EXP_TH['stitching'] + EXP_TH['assembly'] - SPEC_PRINTED['csa']) < 5e-7
           and abs(sum(EXP_TH.values()) - SPEC_PRINTED['c2b']) < 5e-7,
           '手算 標時 %s／理論 %s' % ({k: round(v, 6) for k, v in EXP_SEC.items()},
                                    {k: round(v, 6) for k, v in EXP_TH.items()}))
        ck('T2-R ★(舊帳對照,已被 §9-2 新值 512.3 取代)對帳：裁斷 571.1 ＝ F-124 的 583.2 − 同材共裁 12.1；'
           '563.2 之所以少 20 是劇本 :45 把 post 七組加成六組（漏 涂边 20）',
           abs(571.1 - (583.2 - 12.1)) < 1e-9 and abs((583.2 - 563.2) - 20.0) < 1e-9,
           '583.2−12.1=%.1f／583.2−563.2=%.1f（＝涂边 20）／舊快照 %s'
           % (583.2 - 12.1, 583.2 - 563.2, LEGACY))

        # ── ③ 段關係：段理論人數 ＝ Σ(逐道標時 ÷ 該道除數) ＋ post÷30;★水蜘蛛不含(10_SPEC.md:8188)──
        #    (原『IE秒÷除數 ＋ 水蜘蛛』是 F-105 舊口徑;成型段因 A2 逐列 190 已不是單一除數)
        SEGKEY = {'裁斷': 'cutting', '針車': 'stitching', '成型': 'assembly', 'STF': 'stf'}
        T23 = {}

        def t23(seg, th):
            want = EXP_TH[SEGKEY[seg]]
            return abs(th - want) < 1e-9, round(th, 9), want

        for seg, th in (('裁斷', cut_th), ('針車', sew_th), ('成型', asm_th), ('STF', stf_th)):
            ok, got, want = t23(seg, th)
            T23[seg] = (ok, got)
            ck('T2-3 ★★%s 理論人數 ＝ §9-2 側算(逐道標時÷該道除數,水蜘蛛不含)' % seg, ok,
               '實得 %.9f／側算 %.9f（差 %.2e）' % (th, want, th - want))

        # ── ★STF 除數必須是 18.947 不是 30（F-130 五；本輪修的真缺陷）──────────────
        ck('T2-5 ★★STF 段除數 ＝ 3600÷190 ＝ 18.947368…（**不是 30**；F-130 五）',
           abs(DIV_STF - 3600.0 / 190) < 1e-12 and abs(round(DIV_STF, 3) - 18.947) < 1e-12,
           '實得 %.9f（四捨三位 %.3f）；若誤用 30 則 STF 理論人數會是 %.6f'
           % (DIV_STF, round(DIV_STF, 3), stf_sec / DIV + WS['stf']))

        # ── ① 守恆三式 ────────────────────────────────────────────────────────
        csa = cut_th + sew_th + asm_th
        c2b = csa + stf_th
        exp_csa = EXP_TH['cutting'] + EXP_TH['stitching'] + EXP_TH['assembly']   # 10_SPEC.md:8186
        exp_stf = EXP_TH['stf']
        exp_c2b = exp_csa + exp_stf
        ck('T2-1a ★★守恆①：裁斷＋針車＋成型 ＝ CSA MP',
           abs(csa - exp_csa) < 1e-9,
           '實得 %.9f／側算 %.9f（差 %.2e）' % (csa, exp_csa, csa - exp_csa))
        ck('T2-1b ★★守恆②：CSA MP ＋ STF MP ＝ C2B MP',
           abs(c2b - exp_c2b) < 1e-9 and abs(stf_th - exp_stf) < 1e-9,
           'CSA %.9f ＋ STF %.9f ＝ %.9f／側算 %.9f' % (csa, stf_th, c2b, exp_c2b))
        ck('T2-1c ★★守恆③：四頁籤相加 ＝ C2B MP',
           abs((cut_th + sew_th + asm_th + stf_th) - exp_c2b) < 1e-9,
           '實得 %.9f' % (cut_th + sew_th + asm_th + stf_th))

        # ── ② PPH ＝ EOLR ÷ C2B MP ────────────────────────────────────────────
        ck('T2-2 ★★PPH ＝ EOLR ÷ C2B MP（IE_SPEC §四）',
           abs(EOLR / c2b - EOLR / exp_c2b) < 1e-12,
           '120/%.9f ＝ %.6f → 四位 %.4f' % (c2b, EOLR / c2b, round(EOLR / c2b, 4)))

        # ── ④ 逐道：對 §9-2 每一道的標時新值(EXP_ROW,模組頂端) ─────────────────────
        bad = []
        for r in conn.execute('SELECT * FROM model_ie_process ORDER BY id'):
            r = dict(r)
            want = EXP_ROW.get(r['process_name'])
            if want is None:
                continue
            got = db.row_std(r, r['segment'], r['zone'])
            if got is None or abs(got - want) > 1e-9:
                bad.append('%s 實得 %r 期望 %s' % (r['process_name'], got, want))
        ck('T2-4 ★逐道標時對 §9-2 新值（19 道，走 `row_std` 真實作，非重打公式）',
           not bad, '對上 %d 道／對不上 %d 道%s'
           % (len(EXP_ROW) - len(bad), len(bad), ('：%s' % bad) if bad else ''))

        # ── T2-X 總標時：★F-130 裁定 3 —— 不列驗收，只印 ─────────────────────────
        ck('T2-X ★C2B 總標時**不列為驗收項**（F-130 裁定 3：貼底總標時手填，與人數鏈無可推關係）',
           True,
           '本組四段 Σ 標時 ＝ %.2f（裁斷 %.1f ＋ 針車 %.2f ＋ 成型 %.1f ＋ STF %.1f）；'
           '帳上舊值 841.86／821.86 皆已作廢(規格新值 642.1),只驗人數鏈'
           % (cut_sec + sew_sec + asm_sec + stf_sec, cut_sec, sew_sec, asm_sec, stf_sec))

        # ═══ 幕七 · 邊界（資料層可測的 5 條）═══════════════════════════════════
        d0 = db.ie_row_derive({'standard_time': 0}, EOLR, 'stitching', '主流')
        dN = db.ie_row_derive({'standard_time': None}, EOLR, 'stitching', '主流')
        # ★期望值更新 2026-10-12(中樞 20261012_1045 條 2;依據 C-505):ie_row_derive 不再回傳 production_target(整欄移除);
        #   原『標時 0/None → 生產目標 None(不得除 0、不得填 0 頂替)』的精神保留:標時 0/None 時理論人數仍是 None,且回傳裡根本沒有生產目標鍵。
        ck('T7-2 ★標時 0／None → 理論人數 None(不得除 0、不得填 0 頂替；F-105),且回傳不帶 production_target(C-505)',
           d0['theory_operators'] is None and dN['theory_operators'] is None and 'production_target' not in d0 and 'production_target' not in dN,
           '標時0→%r／標時None→%r' % (d0.get('theory_operators'), dN.get('theory_operators')))

        ck('T7-5 ★未知分區 fail-loud（D-1）：一律 None，不得靜默回預設欄組',
           db.get_zone_cols('stitching', '折邊') is None
           and db.get_zone_cols('stf', '贴大底') is None,
           '折邊(繁)→%r／贴大底→%r（★F-133 補正：簡體「折边」真庫 121 列，屬本期範圍）'
           % (db.get_zone_cols('stitching', '折邊'), db.get_zone_cols('stf', '贴大底')))

        ck('T7-4 ★cp950：分區名為中文時 `ascii()` 逸出後必須純 ASCII（R7）',
           ascii('電腦針車').isascii() and '\\u' in ascii('電腦針車'),
           'ascii(電腦針車) ＝ %s' % ascii('電腦針車'))

        ck('T7-8 ★第 7 組 post 建得出來（F-127 動態化；固定六組時結構上不可能）',
           len(ops) == 7 and ops[6]['name_zh'] == POST7[6][0],
           '第 7 組實得 %r（六欄制的 POST_ALL 只有 %d 個 key）'
           % (ops[6]['name_zh'] if len(ops) > 6 else None, len(db.POST_ALL)))

        ck('T7-1 ★空值：未填的 actual_operators 是 None 不是 0（沒填 ≠ 0 個人）',
           db.zone_rollup([{'standard_time': 5.0}], EOLR, 'stitching', '主流')['actual'] is None,
           '實得 %r' % db.zone_rollup([{'standard_time': 5.0}], EOLR,
                                      'stitching', '主流')['actual'])

        # ── 紅向①：改一格 → 守恆必破 ───────────────────────────────────────────
        #    ★2026-10-17:ATOM 標時依 C-310 是公式(切割÷層×片×1.12),改 standard_time 存值不會進計算(上一輪觀測值不變);
        #      改它的源頭欄「機器切割時間」+1.0 秒 → 標時 +0.56 → CSA +0.56÷30
        _nA = conn.execute("UPDATE model_ie_process SET machine_cut_time=machine_cut_time+1.0 "
                           "WHERE zone='ATOM'").rowcount
        conn.commit()
        csa2 = seg_roll('cutting')[0] + sew_th + asm_th
        # 紅向框架:被測 = zone_rollup 從庫裡算出的 CSA(兩輪都真的重算)
        _v(RF.judge('R-守恆 ATOM 改一格 +1.0 秒', 'T2-1a',
                    RF.observations([('T2-1a', abs(csa - exp_csa) < 1e-9, round(csa, 9))]),
                    [('T2-1a', abs(csa2 - exp_csa) < 1e-9, round(csa2, 9))],
                    None if _nA > 0 else '破壞沒下成功:UPDATE ATOM 命中 0 列'))
        ck('R-守恆 ★★紅向：ATOM 改一格 +1.0 秒 → 守恆①**當場破掉**（證明在比對不是印數字）',
           abs(csa2 - exp_csa) > 1e-9,
           '改後 CSA ＝ %.9f（原 %.9f，差 %.9f ＝ 1.0÷4×2×1.12÷30）' % (csa2, csa, csa2 - csa))
        conn.execute("UPDATE model_ie_process SET machine_cut_time=machine_cut_time-1.0 "
                     "WHERE zone='ATOM'")
        conn.commit()
        ck('R-守恆b 還原後守恆①回綠（證明上一條不是永遠紅）',
           abs((seg_roll('cutting')[0] + sew_th + asm_th) - exp_csa) < 1e-9,
           '還原後 CSA ＝ %.9f' % (seg_roll('cutting')[0] + sew_th + asm_th))

        # ── 紅向②：★post 七組少一組 → 清單必掉（劇本 2-5 紅向①）───────────────
        _nP = conn.execute("UPDATE model_post_op SET active=0 WHERE seq=7 AND zone='裁斷機'").rowcount
        conn.commit()
        pm2 = db.post_values_for_rows([d1], conn)
        ops2 = db.model_post_ops(1, 'cutting', '裁斷機', conn)
        _v(RF.judge('R-post7 停用第 7 組', 'T1-5組數',
                    RF.observations([('T1-5組數', len(ops) == 7, [o['name_zh'] for o in ops])]),
                    [('T1-5組數', len(ops2) == 7, [o['name_zh'] for o in ops2])],
                    None if _nP > 0 else '破壞沒下成功:UPDATE 第 7 組命中 0 列'))
        ck('R-post7 ★★紅向：post 停用第 7 組 → 清單掉到 6 組（劇本 2-5 紅向①「少一組必紅」）',
           len(ops2) == 6,
           '停用後清單 %d 組 %s；★值表仍有 %d 格（停用不刪值，F-103①）'
           % (len(ops2), [o['name_zh'] for o in ops2], len(pm2.get(d1, {}))))
        conn.execute("UPDATE model_post_op SET active=1 WHERE seq=7 AND zone='裁斷機'")
        conn.commit()
        ck('R-post7b 還原後回 7 組',
           len(db.model_post_ops(1, 'cutting', '裁斷機', conn)) == 7,
           '還原後 %d 組' % len(db.model_post_ops(1, 'cutting', '裁斷機', conn)))

        # ── 紅向③：★STF 誤用除數 30 → 理論人數必偏（劇本 2-5 紅向③）──────────────
        #    破壞下在產品上(行程內換函式):database._row_eolr_divisor 的「該列 EOLR」那兩行換成回 None(逐列 EOLR 被忽略),
        #    且 database.STF_EOLR 退回 120 → STF 走 mp_divisor = 3600÷120 = 30。再用同一支 seg_roll(zone_rollup)重算 STF。
        import inspect
        import textwrap
        _orig_div, _orig_stf = db._row_eolr_divisor, db.STF_EOLR
        mech, red_res, wrong = None, [], None
        try:
            src = textwrap.dedent(inspect.getsource(_orig_div))
            src2 = RF.replace_once(src, "    e = _row_num(row, 'row_eolr') or ROW_EOLR_DEFAULT\n    return 3600.0 / e\n",
                                   "    return None\n")
            g = dict(db.__dict__)
            exec(compile(src2, '<red:_row_eolr_divisor>', 'exec'), g)
            db._row_eolr_divisor = g['_row_eolr_divisor']
            db.STF_EOLR = 120.0
            if db._row_eolr_divisor is _orig_div or db.STF_EOLR == _orig_stf:
                raise RF.RedInvalid('破壞沒下成功:_row_eolr_divisor / STF_EOLR 沒被換掉')
            wrong = seg_roll('stf')[0]
            ok, got, _w = t23('STF', wrong)
            red_res = [('T2-3:STF', ok, got)]
        except RF.RedInvalid as ex:
            mech = str(ex)
        finally:
            db._row_eolr_divisor, db.STF_EOLR = _orig_div, _orig_stf
        _v(RF.judge('R-stf30 STF 誤用除數 30(產品 _row_eolr_divisor 忽略逐列 EOLR + STF_EOLR 退回 120)', 'T2-3:STF',
                    RF.observations([('T2-3:STF', T23['STF'][0], T23['STF'][1])]), red_res, mech))
        ck('R-stf30 ★★紅向：STF 若誤用除數 30 → 理論人數由 %.6f 變 %s（劇本 2-5 紅向③）'
           % (stf_th, ('%.6f' % wrong) if wrong is not None else '—'),
           wrong is not None and abs(wrong - stf_th) > 1e-6,
           '應 ＝ 44÷30 ＝ %.6f' % (44.0 / 30))
        back = seg_roll('stf')[0]
        ck('R-stf30b 換回產品函式後 STF 理論人數回到原值', abs(back - stf_th) < 1e-12, '還原後 %.9f' % back)

    finally:
        try:
            conn.close()
        except Exception:
            pass
        shutil.rmtree(TMP, ignore_errors=True)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('T-1 資料層三幕： %d 綠 / %d 紅' % (g, b))
    print('紅向框架:' + RF.summary(VERDICTS))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('★未涵蓋：幕三 三角色／幕四 聯動／幕五 審核變更／幕六 編制表取數（需瀏覽器或編制表線）')
    print('★F-135 凍結（真庫 0 列、不列入驗收）：裁斷手工／YINGHUI／移印／轉印')
    print('=' * 92)
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
