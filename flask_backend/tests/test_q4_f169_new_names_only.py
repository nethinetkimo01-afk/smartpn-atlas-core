# -*- coding: utf-8 -*-
r"""Q4 紅向③守衛：F-169 收斂後，**讀取一律走新欄名**（Jim 2026-08-10）。

紅向③：**舊欄名復活被讀取 → 必紅。**

★舊欄 `remark`／`equipment_type` 的**欄與資料都還在**（M036 只加不改，Jim 定為過渡態）。
  所以「舊名還在 DB 裡」是對的、不判紅；判紅的是**讀取面又去讀舊名**。
  這個區別很重要：把「欄還在」也判紅會逼人去 DROP COLUMN，而那正是 R2 禁止的。

★為什麼過渡期特別危險：兩個名字同時存在且**都查得到值**。
  讀舊名不會報錯、不會回 None、畫面照樣有東西 —— 只是那個值從此不再跟著新名更新。
  這是最壞的形狀：錯的路徑和對的路徑長得一模一樣。∴ 只能靠守衛盯著，不能靠人記得。
"""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db  # noqa: E402

DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
HTML = os.path.join(ROOT, 'ie_model_edit.html')
I18N = os.path.join(ROOT, 'atlas_i18n.js')
MIGRATE = os.path.join(ROOT, 'flask_backend', 'migrate.py')

# 舊名 → 新名（F-169）。權威在 `IE_標準格式.csv` 的「欄位名(系統)」。
RETIRED = {'remark': 'note', 'equipment_type': 'machine_type'}


def read(p):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def live_lines(text):
    """只看活碼；註解裡提到舊名（說明歷史）是刻意保留的。"""
    out = []
    for ln in text.split('\n'):
        st = ln.strip()
        if st.startswith('#') or st.startswith('//'):
            continue
        out.append(ln)
    return out


class TestF169NewNamesOnly(unittest.TestCase):

    def test_zone_cols_never_emit_retired_names(self):
        """③ 任何分區的欄清單都不得吐出舊欄名。"""
        import csv
        import io
        raw = open(os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv'), 'rb').read()
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))[1:]
        zones = {(r[0], r[1]) for r in rows}
        bad = {}
        for z in zones:
            cols = db.get_zone_cols(*z) or []
            hit = [c for c in cols if c in RETIRED]
            if hit:
                bad[z] = hit
        self.assertEqual(bad, {}, f'這些分區還在吐舊欄名：{bad}')

    def test_extra_map_never_uses_retired_names(self):
        """③ `ZONE_EXTRA_COLS` 也不得出現舊名（擋「下一棒照舊表抄」）。"""
        for key, extra in db.ZONE_EXTRA_COLS.items():
            for c in extra:
                self.assertNotIn(c, RETIRED, f'{key} 的附加欄用了舊名 {c}')

    def test_frontend_uses_new_names_only(self):
        """③ `COL_META` 與語言表都只准有新名的鍵。"""
        html = read(HTML)
        block = html[html.index('const COL_META = {'):]
        block = block[:block.index('\n};')]
        meta = {ln.split(':')[0].strip()
                for ln in block.splitlines()[1:]
                if ':' in ln and not ln.strip().startswith('//')}
        for old, new in RETIRED.items():
            self.assertNotIn(old, meta, f'COL_META 仍有舊鍵 {old}')
            self.assertIn(new, meta, f'COL_META 缺新鍵 {new}')
        js = read(I18N)
        for old, new in RETIRED.items():
            self.assertNotIn(f"'col.{old}'", js, f'語言表仍有舊鍵 col.{old}')
            self.assertIn(f"'col.{new}'", js, f'語言表缺新鍵 col.{new}')

    def test_retired_columns_still_exist_in_schema(self):
        """★反向斷言：舊欄**必須還在** schema 裡（過渡態，資料不刪）。

        這條刻意跟上面三條反著走：判紅的是「還在讀舊名」，不是「舊名還存在」。
        少了這條，下一棒會以為「清乾淨」就是把欄砍掉 —— 那是 R2 禁止的，
        而且砍掉之後 M036 的 `down` 也就無處可退。
        """
        src = read(MIGRATE)
        cols = set(re.findall(r'ALTER TABLE model_ie_process ADD COLUMN (\w+)', src))
        for old in RETIRED:
            self.assertIn(old, cols, f'舊欄 {old} 不在 schema 裡了 —— 過渡態被破壞')

    def test_migration_copies_old_into_new(self):
        """★M036 必須把舊欄的值搬進新欄，否則新名讀到的是空的（安靜的空）。"""
        src = read(MIGRATE)
        for old, new in RETIRED.items():
            self.assertRegex(
                src, rf'UPDATE model_ie_process SET {new} = {old}\b',
                f'M036 沒有把 {old} 複製進 {new}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
