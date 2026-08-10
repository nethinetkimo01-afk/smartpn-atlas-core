# -*- coding: utf-8 -*-
r"""Q1 守衛：補 80 欄 A 批（Jim 2026-08-10）。

紅向兩條（Jim 指定）：
  ① 欄數對不上 → 必紅
  ② `seq` 存成欄位 → 必紅

★口徑取捨（先講清楚，免得後面有人把紅調成綠）：
  隊列原文寫「該分區欄數 ＝ 標準格式欄數」。**A 批做完仍達不到那個數**，
  因為標準格式列出的缺欄不只 A 批那三種（例如 cutting/ATOM 還缺
  `machine_speed`／`machine_cut_time`／`machine_efficiency`，那些 schema 沒有）。
  ∴ 本檔把①拆成兩層，兩層都是機械比對、都不許人手調：
    ①-a 每個分區的欄清單 ＝ base ＋ 該分區**應補的 A 批欄**，逐欄逐序比對。
    ①-b 補完後**剩餘缺口** ＝ 本檔釘死的那一份。缺口變大變小都紅
        —— 它是「還欠多少」的帳，不是可以慢慢忘掉的 TODO。
  把①寫成「等於標準格式欄數」會讓這條**現在就是紅的、而且 A 批做對也不會變綠**，
  那種紅過幾天就會被當成背景噪音關掉。分層之後每一層都能真的綠、也真的會紅。

★A 批 51 格 → 實做 33 格、18 格不做，逐格有據（見 `database.ZONE_EXTRA_COLS` 註解
  與 `00_HANDOFF/PENDING_RULINGS.md`）：標準格式（F-147 唯一基準）給水蜘蛛只有 2 欄，
  裁斷段只有 ATOM 有設備種類。硬補那 18 格會讓①-a 當場自相矛盾。
"""
import csv
import io
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402

STD_CSV = os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv')
HTML = os.path.join(ROOT, 'ie_model_edit.html')
I18N = os.path.join(ROOT, 'atlas_i18n.js')

# 標準格式的中文對應名 → schema 欄名（schema 實得 43 欄，migrate.py 遷移鏈掃出）
ALIAS = {'note': 'remark', 'machine_type': 'equipment_type'}

# ①-b 釘死的剩餘缺口：補完 A 批之後，標準格式仍列為缺、而本輪不做的欄。
#     值是 schema 名（經 ALIAS 正規化）。**這份表變動即紅**。
#     ★`seq` 會**永遠**留在這份缺口裡，那是對的：標準格式把「序號」列成一欄，
#       但中樞 1-3 裁定它是**即時算的列序**、渲染層產生、不落資料欄（紅向②）。
#       ∴ 這一格是「標準格式與裁定的口徑差」，不是待補的工作 —— 留在帳上、不補。
#     ★以下內容由 `IE_標準格式.csv` ＋ `get_zone_cols()` 機械算出，不是手寫的。
#       手寫過一版，把 `equipment_type` 誤記進針車／成型／STF（那些 base 本來就有），
#       被本條當場擋下 —— 這條守衛第一次生效就是抓自己。
RESIDUAL = {
    ('assembly', '成型UV'):   ['seq'],
    ('assembly', '成型主區'):  ['seq'],
    ('cutting', 'ATOM'):     ['seq', 'process_name', 'machine_speed',
                              'machine_cut_time', 'machine_efficiency', 'allowance_pct'],
    ('cutting', 'EMMA'):     ['seq'],
    ('cutting', 'Laser'):    ['seq'],
    ('cutting', 'YINGHUI'):  ['seq'],
    ('cutting', '移印'):      ['eolr'],
    ('cutting', '裁斷手工'):   ['seq'],
    ('cutting', '裁斷機'):    ['seq', 'normal_time', 'allowance_pct', 'cut_machine_operators'],
    ('cutting', '轉印'):      ['seq'],
    ('stf', '打粗'):          ['seq'],
    ('stf', '水洗'):          ['seq'],
    ('stf', '照射'):          ['seq'],
    ('stf', '貼底'):          ['seq'],
    ('stitching', '主流'):    ['seq'],
    ('stitching', '折边'):    ['eolr'],
    ('stitching', '支流'):    ['seq'],
    ('stitching', '電腦針車'): ['seq', 'pairs_per_bobbin', 'bobbin_change_time',
                              'manual_time', 'clamp_change_time', 'machine_time',
                              'total_machine_time', 'machine_efficiency', 'machine_speed'],
}


def _std_rows():
    raw = open(STD_CSV, 'rb').read().decode('utf-8-sig')
    return list(csv.reader(io.StringIO(raw)))[1:]


def _std_split():
    """回 (有欄序的欄, 無欄序的欄=缺口)，欄名已正規化成 schema 名。"""
    have, miss = {}, {}
    for r in _std_rows():
        key = (r[0], r[1])
        col = ALIAS.get(r[4], r[4])
        (have if r[2].strip() else miss).setdefault(key, []).append(col)
    return have, miss


class TestQ1ABatch(unittest.TestCase):

    def test_1a_zone_cols_equal_base_plus_abatch(self):
        """①-a 每個分區欄清單 ＝ base ＋ 該分區應補的 A 批欄（逐欄逐序）。"""
        for (seg, zone), extra in db.ZONE_EXTRA_COLS.items():
            base = db._zone_cols_base(seg, zone)
            self.assertIsNotNone(base, f'{seg}/{zone}：base 回 None（分區不該是未知的）')
            want = list(base) + [c for c in extra if c not in base]
            got = db.get_zone_cols(seg, zone)
            self.assertEqual(got, want, f'{seg}/{zone} 欄清單對不上')

    def test_1a_added_cell_count_is_33(self):
        """①-a 本輪實補格數必須恰好 33（A 批 51 − 標準格式沒有的 18）。"""
        n = 0
        for (seg, zone), extra in db.ZONE_EXTRA_COLS.items():
            base = db._zone_cols_base(seg, zone) or []
            n += len([c for c in extra if c not in base])
        self.assertEqual(n, 33, f'實補格數 {n} ≠ 33')

    def test_1a_extras_are_supported_by_standard(self):
        """①-a 補的每一欄都要是標準格式真的列為缺的（不得自己加戲）。"""
        _, miss = _std_split()
        for (seg, zone), extra in db.ZONE_EXTRA_COLS.items():
            allowed = set(miss.get((seg, zone), []))
            for c in extra:
                self.assertIn(c, allowed,
                              f'{seg}/{zone} 補了 {c}，但標準格式沒把它列為缺欄')

    def test_1b_residual_gap_is_pinned(self):
        """①-b 補完後的剩餘缺口 ＝ 釘死的那一份。缺口變大變小都紅。"""
        _, miss = _std_split()
        got = {}
        for key, m in miss.items():
            cur = db.get_zone_cols(*key)
            if cur is None:          # D-1 fail-loud 的分區另案，不在本條管轄
                continue
            left = [c for c in m if c not in cur]
            if left:
                got[key] = left
        self.assertEqual({k: sorted(v) for k, v in got.items()},
                         {k: sorted(v) for k, v in RESIDUAL.items()},
                         '剩餘缺口與釘死的清單不符')

    def test_2_seq_never_a_data_column(self):
        """② `seq` 一旦出現在任何分區的欄清單就紅（序號＝即時算列序，不落資料欄）。"""
        have, miss = _std_split()
        offenders = []
        for key in set(list(have) + list(miss)):
            cur = db.get_zone_cols(*key) or []
            if 'seq' in cur:
                offenders.append(key)
        self.assertEqual(offenders, [], f'這些分區把 seq 當成資料欄：{offenders}')

    def test_2_seq_not_in_any_extra_map(self):
        """② 連 `ZONE_EXTRA_COLS` 都不許出現 seq（擋住「下一棒順手加進去」）。"""
        for key, extra in db.ZONE_EXTRA_COLS.items():
            self.assertNotIn('seq', extra, f'{key} 的附加欄含 seq')

    def test_frontend_col_meta_covers_every_emitted_col(self):
        """前端 `COL_META` 少一鍵 ＝ 該欄被 `if(!m) return;` **靜默丟棄**（不報錯、畫面就是沒有）。

        ∴ 後端吐得出來的欄，前端一律要有 meta。這條就是在擋「補了欄但畫面沒有」。
        """
        html = open(HTML, 'rb').read().decode('utf-8', 'replace')
        block = html[html.index('const COL_META = {'):]
        block = block[:block.index('\n};')]
        meta_keys = {ln.split(':')[0].strip()
                     for ln in block.splitlines()[1:]
                     if ':' in ln and not ln.strip().startswith('//')}
        have, miss = _std_split()
        emitted = set()
        for key in set(list(have) + list(miss)):
            emitted.update(db.get_zone_cols(*key) or [])
        missing = sorted(emitted - meta_keys)
        self.assertEqual(missing, [], f'COL_META 缺這些鍵，畫面會靜默少欄：{missing}')

    def test_i18n_has_title_for_every_emitted_col(self):
        """語言表少一鍵 → 表頭渲染成 `⟪col.xxx⟫`（`colTitle()` 的缺鍵形狀）。"""
        js = open(I18N, 'rb').read().decode('utf-8', 'replace')
        have, miss = _std_split()
        emitted = set()
        for key in set(list(have) + list(miss)):
            emitted.update(db.get_zone_cols(*key) or [])
        missing = sorted(c for c in emitted if f"'col.{c}'" not in js)
        self.assertEqual(missing, [], f'語言表缺這些鍵，表頭會變問號：{missing}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
