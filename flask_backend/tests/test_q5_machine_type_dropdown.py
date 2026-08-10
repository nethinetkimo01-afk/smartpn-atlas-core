# -*- coding: utf-8 -*-
r"""Q5 守衛：設備種類二層下拉（Jim 2026-08-10）。

紅向兩條（Jim 指定）：
  ① 用 `(segment, name_zh)` 當鍵 → 必紅（Assembly/打磨机 重複）
  ② Cutting 段擋住輸入 → 必紅

★①的前提是**實查來的**，不是假設：`MACHINE_TYPE_SEED` 裡
  `('Assembly','打磨机')` 有兩列，越文分別是 `Máy mài thô` 與
  `Máy mài thô (mài keo mũi)` —— **兩台不同的機器**。
  拿中文名當鍵會把它們併成一台：選了哪一台，存進去也分不出來，
  而畫面上就是一個看起來正常的選項。本檔第一條先驗這個前提還在，
  前提沒了（哪天真的去重了）就該讓這條紅向跟著退場，而不是繼續守一個不存在的東西。

★②為什麼「回 ok:False」就算擋住輸入：呼叫端拿到 `ok:False` 幾乎一定會當錯誤處理
  —— 顯示錯誤、停用欄位、或整頁不給存。裁斷段的人照樣要把這一格填完送審。
  ∴ 段對不上時必須是 `ok:True ＋ options:[] ＋ empty:True`，把「沒有選項」
  和「出錯了」分開。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
os.environ.setdefault('ATLAS_DB', r'C:\Users\jim\AppData\Local\Temp\layout_sandbox_5010.db')
import database as db      # noqa: E402
import migrate             # noqa: E402

IE_SEGMENTS = ('cutting', 'stitching', 'assembly', 'stf')


class TestQ5MachineTypeDropdown(unittest.TestCase):

    def test_0_premise_name_zh_is_not_unique(self):
        """① 前提：`(segment, name_zh)` 在真資料裡**不唯一**。前提沒了本條就該退場。"""
        from collections import Counter
        c = Counter((s, zh) for (s, q, zh, vi) in migrate.MACHINE_TYPE_SEED)
        dup = {k: v for k, v in c.items() if v > 1}
        self.assertTrue(dup, '(segment,name_zh) 已經唯一了 —— 紅向①的前提消失，本條該退場')
        self.assertIn(('Assembly', '打磨机'), dup, f'實得的重複是 {dup}，與記載不符')

    def test_1_every_option_carries_id(self):
        """① 每一筆選項都要帶 `id`（唯一鍵）。沒有 id 就只能拿名字當鍵。"""
        for seg in IE_SEGMENTS:
            r = db.machine_types_for_ie_segment(seg)
            if r.get('degraded'):
                continue          # 降級來源據實回 id=None，另一條測它
            for o in r['options']:
                self.assertIn('id', o, f'{seg} 的選項少了 id：{o}')
                self.assertIsNotNone(o['id'], f'{seg} 的選項 id 是 None：{o}')

    def test_1_id_is_unique_but_name_zh_is_not(self):
        """① `id` 唯一、`(segment,name_zh)` 不唯一 —— 兩者同時成立才證明「非用 id 不可」。"""
        opts = db.list_machine_types()['options']
        if opts and opts[0].get('id') is not None:
            ids = [o['id'] for o in opts]
            self.assertEqual(len(ids), len(set(ids)), 'id 竟然不唯一')
        names = [(o['segment'], o['name_zh']) for o in opts]
        self.assertNotEqual(len(names), len(set(names)),
                            '(segment,name_zh) 竟然唯一 —— 那紅向①就沒有守的東西了')

    def test_1_display_carries_both_names(self):
        """① 顯示要 `name_zh` ＋ `name_vi`（Jim 明令）—— 越文正是兩台機器的唯一差別。"""
        for o in db.list_machine_types()['options']:
            self.assertTrue(o.get('name_zh'), f'缺 name_zh：{o}')
            self.assertTrue(o.get('name_vi'), f'缺 name_vi：{o}')

    def test_2_cutting_is_empty_but_not_blocked(self):
        """② Cutting：空清單 ＋ 提示，**ok 仍為 True**（不擋輸入）。"""
        r = db.machine_types_for_ie_segment('cutting')
        self.assertTrue(r['ok'], '★Cutting 回了 ok:False —— 呼叫端會當錯誤處理，等於擋住輸入')
        self.assertEqual(r['options'], [], 'Cutting 不該有機種選項')
        self.assertTrue(r['empty'], 'Cutting 要標 empty，讓前端知道該出提示')
        self.assertTrue(r.get('hint_key'), '缺提示鍵 → 前端只能自己寫死一句話（D-42）')

    def test_2_unknown_segment_also_not_blocked(self):
        """② 沒見過的段名也一樣不擋 —— fail-open 只用在「不給選項」，不用在「不給填」。"""
        r = db.machine_types_for_ie_segment('no_such_segment')
        self.assertTrue(r['ok'])
        self.assertEqual(r['options'], [])
        self.assertTrue(r['empty'])

    def test_mapping_covers_every_ie_segment(self):
        """對照層必須把四個 IE 段全部列出來（含刻意對到 None 的 cutting）。

        少列一個 → `.get()` 回 None，行為**剛好**跟 cutting 一樣（空清單），
        於是「漏填」和「刻意沒有」長得一模一樣。明列才分得出來。
        """
        for seg in IE_SEGMENTS:
            self.assertIn(seg, db.IE_SEGMENT_TO_MACHINE_SEGMENT, f'對照層漏了 {seg}')

    def test_mapping_targets_exist_in_dictionary(self):
        """對照到的機種段必須真的存在於字典裡（打錯字 → 選項恆空，且是安靜的）。"""
        have = {o['segment'] for o in db.list_machine_types()['options']}
        for ie, ms in db.IE_SEGMENT_TO_MACHINE_SEGMENT.items():
            if ms is None:
                continue
            self.assertIn(ms, have, f'{ie} 對到的 {ms!r} 不在機種字典裡')

    def test_all_declared_zones_get_an_answer(self):
        """23 個分區全套用：每個分區所屬的段都問得到答案，且不擋輸入。"""
        import csv
        import io
        raw = open(os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv'), 'rb').read()
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))[1:]
        zones = {(r[0], r[1]) for r in rows}
        self.assertTrue(zones, '標準格式讀不到分區')
        for seg, zone in zones:
            r = db.machine_types_for_ie_segment(seg)
            self.assertTrue(r['ok'], f'{seg}/{zone} 被擋住了')


if __name__ == '__main__':
    unittest.main(verbosity=2)
