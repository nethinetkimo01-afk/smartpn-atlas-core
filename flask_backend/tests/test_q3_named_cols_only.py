# -*- coding: utf-8 -*-
r"""Q3 守衛：`model_ie_process` 一律具名查詢（Jim 2026-08-10 裁定）。

紅向（Jim 指定）：**任一處 `SELECT * FROM model_ie_process` 復活 → 必紅。**

★為什麼一處都不留（Jim 的理由，記在這裡免得下一棒覺得「這處沒差」）：
  Q4 要 `ALTER TABLE` 加欄。任何 `SELECT *` → `dict(r)` 的路徑，加欄之後就多一個鍵；
  而 `ie_row_derive`／`row_std`／`zone_rollup` 都是 `row.get(k)` 取值 ——
  新欄若與既有鍵同名或同語意，會**安靜地**改掉算出來的數字，沒有任何錯誤訊息。
  存檔回讀那一處更直接：它把整列灌進 API 回應，`SELECT *` 等於
  「schema 加什麼欄，回應就多什麼欄」，呼叫端看不出來，也沒有測試會發現。

★**唯一允許的例外**（Jim 裁定的條件，本檔逐條驗）：遷移 seed。
  它要取的是 `post_seed_for(ztype)` 動態算出的 `<legacy_key>_std`／`_act`，
  欄名在編譯期不存在、具名列不出來；且只在該次遷移跑一次。
  ∴ 允許保留，但**必須帶註記**說明「欄集由本遷移定義，不受後續加欄影響」。
  沒有註記的 `SELECT *` 一律判紅 —— 例外要靠寫下來的理由存在，不靠人記得。

★本檔零字面欄數（F-158）：涵蓋關係用集合運算判，不比對數字。
"""
import csv
import io
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402

DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
MIGRATE = os.path.join(ROOT, 'flask_backend', 'migrate.py')
STD_CSV = os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv')

# 例外必須出現的字樣（＝那條裁定的關鍵句）
EXCEPTION_MARK = '欄集由本遷移'


def read(p, sig=False):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8-sig' if sig else 'utf-8', 'replace')


def schema_cols():
    """`model_ie_process` 最終欄集 —— 從遷移鏈機械掃出，不手抄。"""
    src = read(MIGRATE)
    m = re.search(r'CREATE TABLE IF NOT EXISTS model_ie_process \((.*?)\)\'\'\'', src, re.S)
    cols = set()
    if m:
        for line in m.group(1).splitlines():
            g = re.match(r'\s*(\w+)\s+\w', line)
            if g and g.group(1).upper() not in ('UNIQUE', 'PRIMARY'):
                cols.add(g.group(1))
    cols.update(re.findall(r'ALTER TABLE model_ie_process ADD COLUMN (\w+)', src))
    return cols


def all_declared_zones():
    """標準格式列出的所有 (分頁, 分區)。"""
    rows = list(csv.reader(io.StringIO(read(STD_CSV, True))))[1:]
    return {(r[0], r[1]) for r in rows}


class TestQ3NamedColsOnly(unittest.TestCase):

    def test_no_select_star_except_annotated_migration(self):
        """① `SELECT * FROM model_ie_process` 只准留在**帶註記的**遷移 seed 那一處。"""
        lines = read(DB_PY).split('\n')
        hits = [i for i, ln in enumerate(lines)
                if 'SELECT * FROM model_ie_process' in ln]
        unannotated = []
        for i in hits:
            # 註記寫在該行之前的註解區塊裡；往上找到第一個非註解行為止
            j, found = i - 1, False
            while j >= 0 and lines[j].strip().startswith('#'):
                if EXCEPTION_MARK in lines[j]:
                    found = True
                    break
                j -= 1
            if not found:
                unannotated.append((i + 1, lines[i].strip()[:90]))
        self.assertEqual(unannotated, [],
                         f'這些 SELECT * 沒有裁定註記，一律判紅：{unannotated}')

    def test_annotated_exception_is_singular(self):
        """② 例外只准有一處。多一處就是有人拿它當後門。"""
        n = read(DB_PY).count('SELECT * FROM model_ie_process')
        self.assertEqual(n, 1, f'SELECT * FROM model_ie_process 出現 {n} 次，只准 1 次（遷移 seed）')

    def test_named_select_helper_is_used_everywhere(self):
        """③ 四個查詢點都要走 `mip_sheet_select()`，不得各寫各的欄清單。"""
        src = read(DB_PY)
        self.assertGreaterEqual(
            src.count('mip_sheet_select('), 5,          # 定義 1 ＋ 呼叫 4
            '呼叫點少於四處 —— 有查詢點沒接上具名清單')

    def test_sheet_cols_cover_version_cols(self):
        """④ 具名清單必須涵蓋版本戳要的欄，否則併發偵測會安靜失效。"""
        want = db._mip_sheet_cols_wanted()
        need = set(db.IE_ROW_VERSION_COLS) & schema_cols()
        self.assertEqual(sorted(need - want), [], '版本戳的欄沒被涵蓋')

    def test_sheet_cols_cover_rollup_cols(self):
        """⑤ 必須涵蓋小計鏈要的欄（`MIP_ROLLUP_COLS` 已有自己的 AST 守衛）。"""
        want = db._mip_sheet_cols_wanted()
        need = set(db.MIP_ROLLUP_COLS) & schema_cols()
        self.assertEqual(sorted(need - want), [], '小計鏈的欄沒被涵蓋')

    def test_sheet_cols_cover_every_displayed_col(self):
        """⑥ 必須涵蓋**每個分區畫面上的每一欄**（∩ schema）。

        這條就是 Q1 與 Q3 的接縫：Q1 補了欄，若這裡沒跟上，
        畫面要的欄查不出來 → 那一格永遠是空的，而**空白不會報錯**。
        """
        want = db._mip_sheet_cols_wanted()
        sch = schema_cols()
        missing = {}
        for seg, zone in all_declared_zones():
            cols = db.get_zone_cols(seg, zone)
            if not cols:
                continue
            left = sorted((set(cols) & sch) - want)
            if left:
                missing[(seg, zone)] = left
        self.assertEqual(missing, {}, f'這些分區的顯示欄沒被涵蓋：{missing}')

    def test_sheet_cols_are_subset_of_schema(self):
        """⑦ 想要的欄 ∩ schema 之後不得為空，且交集才是真的送進 SQL 的那份。

        衍生欄（生産目標／理論人數）不落庫，直接塞進 SELECT 會 `no such column`。
        """
        inter = db._mip_sheet_cols_wanted() & schema_cols()
        self.assertTrue(inter, '欄清單與 schema 交集為空')
        self.assertNotIn('production_target', inter, '衍生欄不該進 SELECT')
        self.assertNotIn('theory_operators', inter, '衍生欄不該進 SELECT')


if __name__ == '__main__':
    unittest.main(verbosity=2)
