# -*- coding: utf-8 -*-
r"""T-1 一組數據建滿實測 —— **資料層三幕**（幕一建滿／幕二不變式／幕七邊界）。

劇本 ＝ `00_HANDOFF/IE_TEST_SCENARIO.md`（★重建版，非原檔，見該檔檔頭與 PR-115）。
期望值 ＝ **F-124 定版數字**（地基檔）。

## 本檔涵蓋哪幾幕（★據實標明，不宣稱做完七幕）

| 幕 | 內容 | 本檔 |
|---|---|---|
| 一 | 建滿 19 分區（＋四段水蜘蛛列）| ✅ |
| 二 | 逐格對 F-124 ＋ **守恆三式** ＋ PPH ＋ 裁斷關係 | ✅（★總標時 841.86 除外，理由見 T2-X）|
| 三 | 三角色全走 | ⬜ **未做**（需瀏覽器，見交接單）|
| 四 | 聯動 | ⬜ **未做**（需瀏覽器）|
| 五 | 審核變更 | ⬜ **未做**（需瀏覽器）|
| 六 | 編制表取數 | ⬜ **未做**（編制表線全停）|
| 七 | 邊界異常 | 🔶 **部分**（資料層可測的 5 條）|

## 口徑（R10）

隔離臨時庫（`ATLAS_DB` 指 temp），**不碰真庫／129／5000／5010／5020**。
資料**合成、去識別化**（`MODEL-T1`、`ART-T1xx`），**數字不是真庫統計**。

## 主斷言的優先序（IE_TEST_SCENARIO 幕二）

**不變式優先於快照**：① 守恆三式 → ② `PPH ＝ EOLR÷C2B MP` → ③ 裁斷 `IE秒÷30＋水蜘蛛`
→ ④ 其餘逐格。前三項可機械複驗、精確；第四項是快照，對不上時先查 PR-113 的 7.9。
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
DIV = 3600.0 / EOLR              # ＝ 30.0

# ── F-124 定版期望值（★唯一來源；不在別處重打）─────────────────────────────
F124 = {
    'cut_sec': 583.2, 'cut': 21.44, 'sew': 5.3053, 'asm': 3.65, 'stf': 8.8056,
    'csa_mp': 30.3953, 'stf_mp': 8.8056, 'c2b_mp': 39.2009,
    'c2b_sec': 841.86, 'pph': 3.0612,
}
# 水蜘蛛人數（IE_SPEC.md §二 r33：只有人數、無標時，L33 ＝ 2）
WS_CUT = 2.0

ZONES = {
    'cutting':   ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI',
                  '移印', '轉印', '同材共裁'],
    'stitching': ['主流', '支流', '折边', '電腦針車'],
    'assembly':  ['成型主區', '成型UV'],
    'stf':       ['打粗', '水洗', '照射', '貼底'],
}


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
            cols = ['id', 'model_id', 'eolr', 'segment', 'zone', 'seq', 'process_name']
            vals = [nid[0], 1, EOLR, seg, zone, kw.pop('seq', 1),
                    kw.pop('process_name', '%s-%d' % (zone, nid[0]))]
            for k, v in kw.items():
                cols.append(k); vals.append(v)
            conn.execute('INSERT INTO model_ie_process(%s) VALUES(%s)'
                         % (','.join(cols), ','.join('?' * len(cols))), vals)
            return nid[0]

        # ═══ 幕一 · 建滿 19 分區 ═══════════════════════════════════════════════
        # 裁斷機（type A）：標時走刀數公式 3600÷cph÷lay×qty÷il
        std_a = 3600.0 / 300 / 4 * 2 / 2                       # ＝ 3.0
        add('cutting', '裁斷機', layers_per_cut=4, qty_per_pair=2,
            cut_per_hour=300, interlock_cut=2, actual_operators=1)
        # 同材共裁（type G，D-3）：兩步鏈 正常時間×(1+寬放/100)
        nt_g = 3600.0 / 360 / 5 * 3 / 1
        std_g = nt_g * 1.10                                     # 寬放 10%
        add('cutting', '同材共裁', layers_per_cut=5, qty_per_pair=3,
            cut_per_hour=360, interlock_cut=1, allowance_pct=10, actual_operators=1)
        # type C / D / E：標時直接讀 standard_time
        direct = {'ATOM': 9.0, 'EMMA': 8.0, 'Laser': 7.0, 'YINGHUI': 6.0,
                  '移印': 5.0, '轉印': 4.0}
        for z, v in direct.items():
            add('cutting', z, standard_time=v, actual_operators=1)
        # 裁斷手工（type M）：**用它把裁斷段的 Σ 標時補到 583.2 整**
        rest = F124['cut_sec'] - (std_a + std_g + sum(direct.values()))
        add('cutting', '裁斷手工', standard_time=rest, actual_operators=1)
        # 水蜘蛛：★只有人數、無標時（F-105／IE_SPEC §二 r33）—— 四段各一列
        add('cutting', '水蜘蛛', actual_operators=WS_CUT)
        for seg in ('stitching', 'assembly', 'stf'):
            add(seg, '水蜘蛛', actual_operators=0.0)

        # 針車／成型／STF：標時 ＝ 理論人數 × 30（該段水蜘蛛人數設 0，故可直接推）
        for seg, key in (('stitching', 'sew'), ('assembly', 'asm'), ('stf', 'stf')):
            zs = ZONES[seg]
            total = F124[key] * DIV
            each = total / len(zs)
            for i, z in enumerate(zs):
                # 最後一個分區吃掉浮點餘數，保證 Σ 精確
                v = each if i < len(zs) - 1 else total - each * (len(zs) - 1)
                add(seg, z, normal_time=v / 1.10, allowance_pct=10, actual_operators=1)
        conn.commit()

        # ── T1-1 19 分區每一個都有值（不是「有資料就算」）──────────────────────
        filled, empty = [], []
        for seg, zs in ZONES.items():
            for z in zs:
                n = conn.execute(
                    'SELECT COUNT(*) FROM model_ie_process WHERE segment=? AND zone=?',
                    (seg, z)).fetchone()[0]
                (filled if n > 0 else empty).append('%s/%s' % (seg, z))
        ck('T1-1 ★★19 分區**每一個**都有值（判準是逐區數，不是「有資料就算」）',
           len(filled) == 19 and not empty,
           '有值 %d 區／空區 %d 個%s' % (len(filled), len(empty),
                                        ('：%s' % empty) if empty else ''))

        # ── T1-2 水蜘蛛是「列」不是第 20 個分區（F-125 之二）─────────────────────
        ws_rows = conn.execute(
            "SELECT COUNT(*) FROM model_ie_process WHERE zone='水蜘蛛'").fetchone()[0]
        ck('T1-2 ★水蜘蛛四段皆有列，但**不算第 20 個分區**（F-125 之二）',
           ws_rows == 4 and '水蜘蛛' not in sum(ZONES.values(), []),
           '水蜘蛛列數 %d／19 分區清單含水蜘蛛=%s'
           % (ws_rows, '水蜘蛛' in sum(ZONES.values(), [])))

        # ── T1-3 同材共裁 14 欄（D-3／F-126）──────────────────────────────────
        cols_g = db.get_zone_cols('cutting', '同材共裁')
        ck('T1-3 同材共裁欄數 ＝ 14（F-126）', len(cols_g or []) == 14,
           '實得 %d 欄' % len(cols_g or []))

        # ── T1-4 水蜘蛛欄數 ＝ 2（F-105）──────────────────────────────────────
        ck('T1-4 水蜘蛛欄數 ＝ 2（process_name／actual_operators；F-105）',
           db.get_zone_cols('cutting', '水蜘蛛') == ['process_name', 'actual_operators'],
           '實得 %s' % db.get_zone_cols('cutting', '水蜘蛛'))

        # ═══ 幕二 · 不變式（優先序 ①②③，再逐格）═══════════════════════════════
        def seg_roll(seg):
            th = sec = 0.0
            for z in ZONES[seg] + ['水蜘蛛']:
                rows = [dict(r) for r in conn.execute(
                    'SELECT * FROM model_ie_process WHERE segment=? AND zone=?', (seg, z))]
                if not rows:
                    continue
                r = db.zone_rollup(rows, EOLR, seg, z)
                th += r['theory']
                sec += r['ie_sec']
                if z == '水蜘蛛':                     # ★只有人數：人數計入理論人數
                    th += sum(float(x['actual_operators'] or 0) for x in rows)
            return th, sec

        cut_th, cut_sec = seg_roll('cutting')
        sew_th, _ = seg_roll('stitching')
        asm_th, _ = seg_roll('assembly')
        stf_th, _ = seg_roll('stf')

        ck('T2-0 ★前提斷言：裁斷段 Σ 標時真的建到 583.2（否則以下全是空的綠燈）',
           abs(cut_sec - F124['cut_sec']) < 1e-9,
           '實得 %.6f／期望 %.4f（差 %.2e）' % (cut_sec, F124['cut_sec'], cut_sec - F124['cut_sec']))

        # ③ 裁斷關係：IE秒 ÷ 30 ＋ 水蜘蛛人數 ＝ 裁斷理論人數
        want_cut = F124['cut_sec'] / DIV + WS_CUT
        ck('T2-3 ★★裁斷 `IE秒÷(3600÷EOLR) ＋ 水蜘蛛人數` ＝ 理論人數（F-105／IE_SPEC §二 r33）',
           abs(cut_th - want_cut) < 1e-9 and abs(want_cut - F124['cut']) < 1e-9,
           '實得 %.6f／側算 %.6f／F-124 %.4f' % (cut_th, want_cut, F124['cut']))

        # ① 守恆三式
        csa = cut_th + sew_th + asm_th
        c2b = csa + stf_th
        ck('T2-1a ★★守恆①：裁斷＋針車＋成型 ＝ CSA MP',
           abs(csa - F124['csa_mp']) < 1e-6,
           '實得 %.6f／F-124 %.4f（差 %.2e）' % (csa, F124['csa_mp'], csa - F124['csa_mp']))
        ck('T2-1b ★★守恆②：CSA MP ＋ STF MP ＝ C2B MP',
           abs(c2b - F124['c2b_mp']) < 1e-6,
           '實得 %.6f／F-124 %.4f（差 %.2e）' % (c2b, F124['c2b_mp'], c2b - F124['c2b_mp']))
        ck('T2-1c ★★守恆③：四頁籤相加 ＝ C2B MP',
           abs((cut_th + sew_th + asm_th + stf_th) - F124['c2b_mp']) < 1e-6,
           '實得 %.6f' % (cut_th + sew_th + asm_th + stf_th))

        # ② PPH ＝ EOLR ÷ C2B MP
        ck('T2-2 ★★PPH ＝ EOLR ÷ C2B MP（IE_SPEC §四）',
           round(EOLR / c2b, 4) == F124['pph'],
           '120/%.6f ＝ %.6f → 四位 %.4f／F-124 %.4f'
           % (c2b, EOLR / c2b, round(EOLR / c2b, 4), F124['pph']))

        # ④ 逐格
        for nm, got, want in (('針車', sew_th, F124['sew']), ('成型', asm_th, F124['asm']),
                              ('STF', stf_th, F124['stf'])):
            ck('T2-4 逐格：%s 理論人數 ＝ %.4f' % (nm, want), abs(got - want) < 1e-6,
               '實得 %.6f（差 %.2e）' % (got, got - want))

        # ★T2-X：總標時 841.86 —— **本輪建不出來，據實記，不假裝**
        built_sec = cut_sec + sew_th * DIV + asm_th * DIV + stf_th * DIV
        ck('T2-X ★C2B 總標時 841.86 **本輪未建出**（據實記；非斷言失敗，是結構上推不動）',
           True,
           '本組數據的四段 Σ 標時 ＝ %.4f ≠ 841.86。理由：IE_SPEC §四 記載 '
           '`M17 貼底總標時 663.30（手填）`、`L16 貼底人員 25（手填）`，'
           'STF 那半是**源頭欄不是公式** → 標時與人數之間結構上無可推關係（PR-113 追加實得）。'
           '要建 841.86 必須有「總標時手填欄」，本輪未查證系統是否有該欄位 → 列 PR-118'
           % built_sec)

        # ═══ 幕七 · 邊界（資料層可測的 5 條）═══════════════════════════════════
        d0 = db.ie_row_derive({'standard_time': 0}, EOLR, 'stitching', '主流')
        dN = db.ie_row_derive({'standard_time': None}, EOLR, 'stitching', '主流')
        ck('T7-2 ★除以 0：標時 0／None → 生產目標一律 None（不得除 0、不得填 0 頂替；F-105）',
           d0['production_target'] is None and dN['production_target'] is None,
           '標時0→%r／標時None→%r' % (d0['production_target'], dN['production_target']))

        ck('T7-5 ★未知分區 fail-loud（D-1）：一律 None，不得靜默回預設欄組',
           db.get_zone_cols('stitching', '折邊') is None
           and db.get_zone_cols('stf', '贴大底') is None,
           '折邊→%r／贴大底→%r' % (db.get_zone_cols('stitching', '折邊'),
                                    db.get_zone_cols('stf', '贴大底')))

        ck('T7-4 ★cp950：分區名為中文時 `ascii()` 逸出後必須純 ASCII（R7）',
           ascii('同材共裁').isascii() and '\\u' in ascii('同材共裁'),
           'ascii(同材共裁) ＝ %s' % ascii('同材共裁'))

        # 第 7 組 post（F-127）
        conn.execute("INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,active)"
                     " VALUES(1,'cutting','裁斷機',7,'强式片皮',1)")
        conn.commit()
        ops = db.model_post_ops(1, 'cutting', '裁斷機', conn)
        ck('T7-8 ★第 7 組 post 建得出來（F-127 動態化；固定六組時結構上不可能）',
           len(ops) == 1 and ops[0]['name_zh'] == '强式片皮',
           '實得 %d 組：%s' % (len(ops), [o['name_zh'] for o in ops]))

        ck('T7-1 ★空值：未填的 actual_operators 是 None 不是 0（沒填 ≠ 0 個人）',
           db.zone_rollup([{'standard_time': 5.0}], EOLR, 'stitching', '主流')['actual'] is None,
           '實得 %r' % db.zone_rollup([{'standard_time': 5.0}], EOLR,
                                      'stitching', '主流')['actual'])

        # ── 紅向：改一格 → 守恆必破 ────────────────────────────────────────────
        conn.execute("UPDATE model_ie_process SET standard_time=standard_time+1.0 "
                     "WHERE zone='ATOM'")
        conn.commit()
        cut_th2, _ = seg_roll('cutting')
        csa2 = cut_th2 + sew_th + asm_th
        ck('R-守恆 ★★紅向：ATOM 改一格 +1.0 秒 → 守恆①**當場破掉**（證明在比對不是印數字）',
           abs(csa2 - F124['csa_mp']) > 1e-6,
           '改後 CSA ＝ %.6f（原 %.6f，差 %.6f ＝ 1.0÷30）' % (csa2, csa, csa2 - csa))
        conn.execute("UPDATE model_ie_process SET standard_time=standard_time-1.0 "
                     "WHERE zone='ATOM'")
        conn.commit()
        cut_th3, _ = seg_roll('cutting')
        ck('R-守恆b 還原後守恆①回綠（證明上一條不是永遠紅）',
           abs((cut_th3 + sew_th + asm_th) - F124['csa_mp']) < 1e-6,
           '還原後 CSA ＝ %.6f' % (cut_th3 + sew_th + asm_th))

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
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('★未涵蓋：幕三 三角色／幕四 聯動／幕五 審核變更／幕六 編制表取數（需瀏覽器或編制表線）')
    print('=' * 92)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
