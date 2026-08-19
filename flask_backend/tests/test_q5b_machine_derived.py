# -*- coding: utf-8 -*-
r"""追加項守衛：三個公式欄的取值鏈（Jim 2026-08-10，排在 Q5 後、Q6 前）。

紅向（Jim 指定）：**三欄任一落庫成可輸入欄 → 必紅。**

★為什麼排在 Q6 之前：M036 刻意不建這三個欄（衍生欄不落庫，D-25）。
  取值鏈不做，Q6 的 diff 會把它們照成「系統缺這三欄」——**那是假差異**。
  假差異最傷的地方是它跟真差異長得一模一樣，會逼下一棒去建欄；
  一建就違反 D-25，而且從此有人可以手改一個「算出來的」值。

公式（Jim 給的原文）：
  machine_efficiency = 3600 ÷ 機器切割時間（ATOM）；3600 ÷ 總共時間（電腦針車）
  total_machine_time = 換線芯時間 + 換夾板 + 機器時間

★★C-664（2026-08-19，任務清單 N2b）：★本檔原有 **9** 個紅測試，★逐一查明後
  ★**9 個全部是【本檔斷言的是已被推翻的舊規格】，0 個是【系統真的錯】**。
  ★★被推翻的是這兩條（★不是本檔寫錯，是規格在本檔之後改了）：

  ★★推翻 ①  `bobbin_change_time` ★由【公式】改成【手填欄】
     誰      Jim
     哪一天  2026-08-17（**BT-21** 逐字：「★如我規格，★改手工填，★不是公式」）
     落地    C-310 / C-320 / C-321；M040 建了真欄位
     機械佐證 Excel `stitching/電腦針車` 欄清單第 3 欄
             `('換線芯時間(秒/雙)', 'bobbin_change_time')` ＝ ★真的有這一欄
             而 `pairs_per_bobbin`（雙每次）★Jim 明訂【不加】⇒ 舊公式的分母不存在
     ∴ 它★不再是 `DERIVED` 的一員 —— ★它現在【該落庫、該可填、該可寫】，
       ★本檔原本三條「不得落庫／不得可輸入／不得可寫」正好都對著它 ⇒ 全紅。

  ★★推翻 ②  【算得出來】與【畫得出來】★本輪起是兩件事
     誰      Jim
     哪一天  2026-08-18（**BT-18**：「Excel 是本體，不一致一律改系統」
                        ＋「★不創作：Excel 沒有的不得加、有的不得刪」）
     落地    C-310（`get_zone_cols()` 改成【照 Excel 取代】，不再合併 `ZONE_DERIVED_COLS`）
     機械佐證 `ie_excel_source.EXCEL_ZONE_COLS` 實讀：
             `cutting/ATOM` 11 欄、`stitching/電腦針車` 13 欄，★兩邊都【沒有】機器效率／總共時間
     ∴ `ZONE_DERIVED_COLS` 的欄★本來就不該出現在 `get_zone_cols()` ——
       ★本檔原本斷言「必須出現」⇒ 紅。

★★★據實記（★推翻本檔上一棒 C-663 的初判）：
  C-663 把 3 個 `TypeError: unsupported operand type(s) for -: NoneType and float`
  歸成「★炸掉不是斷言不符 ⇒ ★有可能是真缺陷」。★查完是【不對的】——
  ★那個 `-` ★不在系統裡，★在 `unittest.assertAlmostEqual(None, 4.0)` 內部
  （它拿 `round(a-b, 7)` 比大小）⇒ ★系統只是照裁定回了 `None`，★一行都沒炸。
  ⇒ ★★「TypeError」在 unittest 底下★不等於【被測物炸掉】，★下一棒不要再被這個形狀騙一次。
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402

MIGRATE = os.path.join(ROOT, 'flask_backend', 'migrate.py')
HTML = os.path.join(ROOT, 'ie_model_edit.html')
# ★★C-664：`bobbin_change_time` ★移出本組（★推翻 ①，BT-21 / 2026-08-17）。
DERIVED = ('total_machine_time', 'machine_efficiency')
# ★它現在屬於這一組：★手填欄 ⇒ 該落庫、該有輸入格、該在寫入白名單裡。
HANDFILLED = ('bobbin_change_time',)


def read(p):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


class TestMachineDerived(unittest.TestCase):

    # ── 紅向：不得落庫、不得可輸入 ────────────────────────────────────────────
    def test_red_never_a_stored_column(self):
        """★三欄任一出現在 schema → 必紅（衍生欄不落庫，D-25）。"""
        src = read(MIGRATE)
        added = set(re.findall(r'ALTER TABLE model_ie_process ADD COLUMN (\w+)', src))
        for c in DERIVED:
            self.assertNotIn(c, added, f'{c} 被建成資料欄了 —— 衍生欄不落庫')

    def test_red_never_an_input_cell(self):
        """★三欄任一在 `COL_META` 裡被標成 `k:'src'`（黃底可填）→ 必紅。

        落庫是一種，給輸入格是另一種 —— 兩種都會讓「算出來的值」變成人可以改的值。
        """
        html = read(HTML)
        block = html[html.index('const COL_META = {'):]
        block = block[:block.index('\n};')]
        for ln in block.splitlines():
            s = ln.strip()
            if s.startswith('//'):
                continue
            for c in DERIVED:
                if s.startswith(c + ':'):
                    self.assertNotIn("k:'src'", s, f'{c} 被給了可輸入格：{s}')

    def test_red_not_in_zone_extra_cols(self):
        """★不得混進 `ZONE_EXTRA_COLS`（那是資料欄清單，進去就會被查詢）。"""
        for key, extra in db.ZONE_EXTRA_COLS.items():
            for c in DERIVED:
                self.assertNotIn(c, extra, f'{key} 把衍生欄 {c} 當成資料欄')

    # ── 公式本身 ──────────────────────────────────────────────────────────────
    def test_bobbin_change_time_is_no_longer_a_formula(self):
        """★換線芯時間【不再是公式】⇒ 取值鏈一律回 `None`（★推翻 ①，BT-21 / 2026-08-17）。

        ★舊斷言（已作廢，原文留著供追溯）：`32 ÷ 雙每次` ⇒ 期望 `4.0`。
        ★`None` 的語意是【這一欄不是衍生欄，去讀 DB 存值】，★不是「算不出來」。
        """
        v = db.row_bobbin_change_time({'pairs_per_bobbin': 8}, 'stitching', '電腦針車')
        self.assertIsNone(v, '換線芯時間已改手填（BT-21），取值鏈不得再自己算一個值出來')

    def test_total_machine_time_is_sum_of_three(self):
        """換線芯時間 + 換夾板 + 機器時間。"""
        # ★★C-664：源頭由 `pairs_per_bobbin`（舊公式的分母，BT-21 明訂不加）
        #   改成 `bobbin_change_time` 的 **DB 存值**（★推翻 ①）。★期望值 17.0 ★一字不改。
        v = db.row_total_machine_time({'bobbin_change_time': 4,
                                       'clamp_change_time': 3,
                                       'machine_time': 10}, 'stitching', '電腦針車')
        self.assertAlmostEqual(v, 17.0)

    def test_machine_efficiency_atom_uses_cut_time(self):
        """ATOM：3600 ÷ 機器切割時間。"""
        v = db.row_machine_efficiency({'machine_cut_time': 12}, 'cutting', 'ATOM')
        self.assertAlmostEqual(v, 300.0)

    def test_machine_efficiency_sewing_uses_total(self):
        """電腦針車：3600 ÷ 總共時間（＝上面那條鏈的結果）。"""
        # ★★C-664：源頭同上（★推翻 ①）。★期望值 `3600 / 17` ★一字不改。
        v = db.row_machine_efficiency({'bobbin_change_time': 4, 'clamp_change_time': 3,
                                       'machine_time': 10}, 'stitching', '電腦針車')
        self.assertAlmostEqual(v, 3600.0 / 17.0)

    def test_other_zones_get_no_efficiency(self):
        """其他分區標準格式沒有這一欄 → 不給值（給了就是憑空多一欄）。"""
        self.assertIsNone(db.row_machine_efficiency({'machine_cut_time': 12},
                                                    'cutting', '裁斷機'))

    # ── 缺源頭 → None，不是 0 ─────────────────────────────────────────────────
    def test_missing_source_gives_none_not_zero(self):
        """缺源頭欄一律 `None`。0 在畫面上看起來是個算出來的答案，那比空著更糟。"""
        out = db.ie_row_derive({}, 60, 'stitching', '電腦針車')
        for c in DERIVED:
            self.assertIsNone(out[c], f'{c} 在缺源頭時回了 {out[c]!r}')
        # ★★C-664（★推翻 ①）：`bobbin_change_time` ★不得出現在衍生輸出裡。
        #   ★理由是 C-321 記的實害：它一律回 `None`，而取數 API 會拿衍生輸出去蓋值
        #   ⇒ ★會把使用者剛存進 DB 的那個手填值蓋成空的。
        for c in HANDFILLED:
            self.assertNotIn(c, out, f'{c} 已改手填，不得再從衍生輸出蓋回去（C-321）')

    def test_partial_source_does_not_fake_a_total(self):
        """三項少一項 → 總共時間 `None`。把 None 當 0 加會得到一個**看起來像總時間**的數。"""
        row = {'bobbin_change_time': 4, 'machine_time': 10}   # 少 clamp_change_time
        self.assertIsNone(db.row_total_machine_time(row, 'stitching', '電腦針車'))
        self.assertIsNone(db.row_machine_efficiency(row, 'stitching', '電腦針車'),
                          '總時間算不出來，效率也不該有值')

    def test_zero_divisor_gives_none_not_crash(self):
        """除數為 0 → `None`，且不得 raise（一格算不出來不該讓整頁掛掉）。"""
        row = {'pairs_per_bobbin': 0, 'machine_cut_time': 0}
        self.assertIsNone(db.row_bobbin_change_time(row, 'stitching', '電腦針車'))
        self.assertIsNone(db.row_machine_efficiency(row, 'cutting', 'ATOM'))

    def test_derived_cols_stay_out_of_zone_cols(self):
        """★【算得出來】≠【畫得出來】—— `ZONE_DERIVED_COLS` 的欄★不得進欄清單。

        ★★這一條是【反過來寫】的（★推翻 ②，BT-18 / 2026-08-18，落地 C-310）。
        ★舊斷言（已作廢，原文留著供追溯）：「三欄★必須出現在 `get_zone_cols()` 裡，
          否則畫面上根本不會出現那三欄」—— ★那是在 Excel 成為本體【之前】寫的。
        ★現在畫面欄清單★整份由 Excel 取代（不是合併）：
          `ie_excel_source.EXCEL_ZONE_COLS` 實讀 `cutting/ATOM` 11 欄、
          `stitching/電腦針車` 13 欄，★兩邊都【沒有】機器效率／總共時間
          ⇒ ★依「不創作：Excel 沒有的不得加」，它們★不該畫出來。
        ★它們★仍然算得出來（編制表側與機器效率報表在用）——
          ★那一半由 `test_ie_row_derive_carries_them` 守。
        """
        for (seg, zone), cols in db.ZONE_DERIVED_COLS.items():
            got = db.get_zone_cols(seg, zone) or []
            for c in cols:
                self.assertNotIn(c, got,
                                 f'{seg}/{zone} 的畫面欄清單多了 {c} —— Excel 上沒有這一欄')

    def test_derived_cols_absent_elsewhere(self):
        """★沒宣告的分區不得出現這三欄（憑空多一欄，畫面看不出它不該存在）。"""
        for seg, zone in (('stf', '打粗'), ('cutting', '裁斷機'), ('stitching', '主流')):
            got = db.get_zone_cols(seg, zone) or []
            for c in DERIVED:
                self.assertNotIn(c, got, f'{seg}/{zone} 不該有 {c}')

    def test_ie_row_derive_carries_them(self):
        """三個鍵必須從 `ie_row_derive()` 一起出來（呼叫端只認那一個出口）。"""
        out = db.ie_row_derive({'bobbin_change_time': 4, 'clamp_change_time': 3,
                                'machine_time': 10}, 60, 'stitching', '電腦針車')
        for c in DERIVED:
            self.assertIn(c, out, f'ie_row_derive 沒有帶出 {c}')


class TestWriteWhitelist(unittest.TestCase):
    r"""★寫入白名單守衛（Jim 2026-08-10 點名先修）。

    補一個欄有**三段**，缺任一段都是**靜默失敗**：
      ① schema（`migrate.py`）
      ② 畫面欄清單（`ZONE_EXTRA_COLS` ＋ `COL_META` ＋ 語言表）
      ③ **寫入白名單**（`IE_ROW_NUM_SRC`／`IE_ROW_TXT_SRC`）
    ③ 最容易漏，因為 ①② 做完畫面就「看起來對了」——
    員工填得進去、按存檔不報錯、重載卻不見了（F-035／M032 已踩過兩次）。
    """

    def test_every_editable_col_is_writable(self):
        """★畫面上可填（`COL_META` 的 `k:'src'`）的欄，一律要在寫入白名單裡。

        這條把三段綁在一起：只要有人補了欄、給了輸入格、卻忘了白名單，就紅。
        """
        html = read(HTML)
        block = html[html.index('const COL_META = {'):]
        block = block[:block.index('\n};')]
        editable = set()
        for ln in block.splitlines()[1:]:
            t = ln.strip()
            if t.startswith('//') or ':' not in t:
                continue
            if "k:'src'" in t:
                editable.add(t.split(':')[0].strip())
        writable = set(db.IE_ROW_NUM_SRC) | set(db.IE_ROW_TXT_SRC)
        # 這幾個由專屬參數走，不經白名單（`_ie_row_prepare` 的具名參數）
        BY_PARAM = {'standard_time', 'normal_time', 'allowance_pct',
                    'actual_operators', 'part_name', 'mat_cat'}
        missing = sorted(editable - writable - BY_PARAM)
        self.assertEqual(missing, [],
                         f'這些欄畫面可填但存不進去（靜默失敗）：{missing}')

    def test_whitelist_uses_new_names_only(self):
        """★白名單不得殘留 F-169／M037 的舊欄名。

        繼續寫舊名 → 畫面讀新名、存檔寫舊名，兩邊永遠對不上，而且完全不報錯。
        """
        writable = set(db.IE_ROW_NUM_SRC) | set(db.IE_ROW_TXT_SRC)
        for old in ('remark', 'equipment_type',
                    'post_marking_act', 'post_skiving_act', 'post_attach_act',
                    'post_edge_act', 'post_heat_act', 'post_polish_act'):
            self.assertNotIn(old, writable, f'白名單仍用舊名 {old}')

    def test_derived_cols_never_writable(self):
        """★三個公式欄**不得**出現在白名單（可寫 ＝ 人能改掉算出來的值）。"""
        writable = set(db.IE_ROW_NUM_SRC) | set(db.IE_ROW_TXT_SRC)
        for c in DERIVED:
            self.assertNotIn(c, writable, f'衍生欄 {c} 竟然可寫')


# ══════════════════════════════════════════════════════════════════════════════
# ★★C-664（D6「工具先驗」）：★這個 `if __name__` 區塊原本卡在
#   `TestMachineDerived` 與 `TestWriteWhitelist` ★中間 —— ★那是【量測工具自己壞掉】：
#   直接 `python test_q5b_machine_derived.py` 時，`unittest.main()` 在
#   `TestWriteWhitelist` ★還沒被定義★之前就跑掉了 ⇒ ★那 3 條寫入白名單守衛
#   ★一條都不會被收集，★而畫面上印的是「OK」。
#   ★pytest 走 import 不受影響（∴ 26/58/3 那組基準數字不變），
#   ★但任何人用「直接跑這個檔」的方式驗它，★驗到的是【少 3 條】的版本。
#   ⇒ ★移到檔尾。★被測物一行未動，★動的是量測工具本身。
# ══════════════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    unittest.main(verbosity=2)
