# -*- coding: utf-8 -*-
r"""C-836（10_SPEC 第二十一部 21-3 **R-3**）：分區清單 **fail-loud 一路到底**。

## 修之前的形狀（★實證，★不是推的）

`ie_zones_for()` 有**三個來源**在搶同一件事：

    ① 那一份 Excel（`EXCEL_ZONE_ORDER`）      ← ★唯一該有的那一份（BT-17/18/19）
    ② 碼裡的第二份（`CUTTING_ZONES_SPEC` / `ZONES_FALLBACK`）
    ③ 舊表 `ie_process` 的 `DISTINCT zone`     ← ★★【資料】變成了【定義】

★C-836 改前實得（同一顆複本、同一支碼）：

    Excel 在        ⇒ 四段 9 / 5 / 4 / 5 與 Excel **逐格相同**
    ★Excel 拿掉     ⇒ ★★它照樣回**一模一樣的四份清單**（②）
                       ⇒ ★這正是 20-3 R-2 明文禁止的【安靜地換成另一份看起來很正常的清單】
    ★舊表塞**一列**  ⇒ ★★`ie_zones_for('stitching')` **整份**被換成 `['ZZ假分區戊']`（③）

★★而【Excel 在的時候兩邊剛好一樣】★不是【同源】—— ★那是**資料剛好對得上**，
★不是機制保證：Jim 改一次 Excel，②③ 那兩份不會跟著動。

★★頁面口徑也量了（`flask test_client` 真的打 `/api/model/<id>/ie`，★不是只叫函式）：
把 Excel 上的 `stitching` 那一段拿掉（＝ 21-4 說的守衛 ③ 破掉）+ 舊表塞一列
⇒ ★★改前那個假分區 **真的長到畫面上**（2 格）；改後 **0 格**、回 `err.spec.unreadable`。

## 這一支測試守的是什麼

★★守【問不出來的時候不准編一個答案】這件事不會被誰無聲地拆掉：
Excel 掛不上／這一段 Excel 沒定義過 → ★必須丟 `IeSpecUnavailable`；
舊表多一列 → ★清單**不得**跟著長。

★★母體斷言：每一條在判之前先斷言母體**非空**／破壞**真的下成功了** ——
抓不到時要**紅**，★不是安靜地通過（`panzhun-muti-kong` 那一條）。
"""
import os
import shutil
import sqlite3
import sys
import unittest

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if FB not in sys.path:
    sys.path.insert(0, FB)

import database as db  # noqa: E402

FAKE_ZONE = 'ZZ假分區_c836'
SEGS = ('cutting', 'stitching', 'assembly', 'stf')


class TestC836ZonesFailLoud(unittest.TestCase):

    def test_1_例外類別在(self):
        """★`IeSpecUnavailable` 是這件事的載體 —— 它不見了 ⇒ 底下每一條都判不了。"""
        self.assertTrue(hasattr(db, 'IeSpecUnavailable'),
                        '`IeSpecUnavailable` 不見了 ⇒ fail-loud 的載體被拿掉了')
        self.assertTrue(issubclass(db.IeSpecUnavailable, Exception),
                        '`IeSpecUnavailable` 不是例外類別')

    def test_2_excel在時四段都問得出來(self):
        """★母體:Excel 掛得上的時候,四段★都要回得出非空清單(★否則底下判不了)。"""
        if not db.ie_excel_ok():
            self.skipTest('這一台 Excel 掛不上（%s）⇒ 本條的母體不成立'
                          % (db.ie_excel_error() or '')[:60])
        eo = getattr(db._XLS, 'EXCEL_ZONE_ORDER', None) or {}
        self.assertTrue(eo, 'EXCEL_ZONE_ORDER 是空的 ⇒ 母體 0')
        for seg in SEGS:
            got = db.ie_zones_for(seg)
            self.assertEqual(got, list(eo.get(seg) or []),
                             '%s：`ie_zones_for()` 與 Excel 那一份逐格不同 '
                             '⇒ 又有第二個來源了' % seg)
            self.assertGreater(len(got), 0, '%s 一個分區都回不出來 ⇒ 母體 0' % seg)

    def test_3_excel掛不上時不得回一份清單(self):
        """★★R-3 的正身：Excel 拿掉 ⇒ ★丟例外，★不得回 ②／③ 那兩份。"""
        real = db._XLS
        self.assertIsNotNone(real, '規格來源模組本來就沒載進來 ⇒ 這一條的破壞下不成功')

        class _Dead(object):
            EXCEL_ZONE_ORDER = {}

            @staticmethod
            def ok():
                return False

            @staticmethod
            def load_error():
                return 'C-836 測試：假裝規格檔讀不到'

        db._XLS = _Dead
        try:
            self.assertFalse(db.ie_excel_ok(), '★破壞沒下成功：`ie_excel_ok()` 還是 True')
            for seg in SEGS:
                with self.assertRaises(db.IeSpecUnavailable,
                                       msg='%s：Excel 掛不上時它還是回了一份清單 '
                                           '⇒ 回退回來了（R-3）' % seg):
                    db.ie_zones_for(seg)
        finally:
            db._XLS = real
        self.assertIs(db._XLS, real, '★還原失敗')

    def test_4_excel少掉一段時不得回退到舊表(self):
        """★★21-4 說那一行【走不到】 —— ★把守衛 ③ 打破，看它會不會活起來。"""
        if not db.ie_excel_ok():
            self.skipTest('Excel 掛不上 ⇒ 這一條的母體不成立')
        eo = getattr(db._XLS, 'EXCEL_ZONE_ORDER', None) or {}
        self.assertIn('stitching', eo, '★母體不對：Excel 上本來就沒有 stitching')
        keep = eo.pop('stitching')
        try:
            self.assertNotIn('stitching', eo, '★破壞沒下成功：那一段還在')
            with self.assertRaises(db.IeSpecUnavailable,
                                   msg='Excel 少掉這一段時它回了一份清單 '
                                       '⇒ 回退到 ②／③ 了（R-3）'):
                db.ie_zones_for('stitching')
        finally:
            eo['stitching'] = keep
        self.assertEqual(db.ie_zones_for('stitching'), list(keep), '★還原失敗')

    def test_5_舊表多一列不得讓清單多一個分區(self):
        """★★③【資料】不得變成【定義】：往 `ie_process` 塞一列從沒定義過的分區。"""
        if not db.ie_excel_ok():
            self.skipTest('Excel 掛不上 ⇒ 這一條的母體不成立')
        base = db.ie_zones_for('stitching')
        self.assertGreater(len(base), 0, '母體 0 ⇒ 這一條判不了')
        self.assertNotIn(FAKE_ZONE, base, '★這個假分區本來就在清單裡 ⇒ 判準是空的')

        conn = db.get_conn()
        try:
            # ★`ie_process.header_id` 有 FOREIGN KEY 到 `ob_header.id`
            #   ⇒ ★不能隨便塞 0(★第一版就是這樣踩到 IntegrityError):要拿一顆真的。
            hdr = conn.execute('SELECT id FROM ob_header ORDER BY id LIMIT 1').fetchone()
            if hdr is None:
                self.skipTest('這一顆庫 `ob_header` 0 列 ⇒ 塞不進去,本條的母體不成立')
            cols = conn.execute('PRAGMA table_info(ie_process)').fetchall()
            n0 = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
            row = {'segment': 'stitching', 'zone': FAKE_ZONE, 'header_id': hdr['id']}
            for c in cols:
                nm, ty, notnull, dflt = c[1], (c[2] or '').upper(), c[3], c[4]
                if notnull and dflt is None and nm != 'id' and nm not in row:
                    row[nm] = 0 if ('INT' in ty or 'REAL' in ty or 'NUM' in ty) else 'x'
            conn.execute('INSERT INTO ie_process (%s) VALUES (%s)'
                         % (','.join(row), ','.join('?' * len(row))), tuple(row.values()))
            conn.commit()
            n1 = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
            self.assertEqual(n1, n0 + 1, '★那一列根本沒塞進去 ⇒ 這一條是假的')
            got = db.ie_zones_for('stitching')
            self.assertNotIn(FAKE_ZONE, got,
                             '★★舊表多一列 ⇒ 分區清單就多一個 '
                             '⇒【資料】又變成【定義】了（21-3 R-2／R-3）')
            self.assertEqual(got, base, '★清單被舊表動到了')
        finally:
            conn.execute('DELETE FROM ie_process WHERE zone=?', (FAKE_ZONE,))
            conn.commit()
            left = conn.execute('SELECT COUNT(*) FROM ie_process WHERE zone=?',
                                (FAKE_ZONE,)).fetchone()[0]
            conn.close()
            self.assertEqual(left, 0, '★還原失敗：假列還在庫裡')

    def test_6_呼叫端不得自己再開一條回退路(self):
        """★`get_model_ie_sheet()` 裡★不得再出現【Excel 沒有就改問別人】那個形狀。"""
        import inspect
        src = inspect.getsource(db.get_model_ie_sheet)
        self.assertIn('ie_zones_for(seg)', src,
                      '★母體不對：呼叫端已經不叫 `ie_zones_for()` 了')
        self.assertIn('IeSpecUnavailable', src,
                      '呼叫端沒有接住 `IeSpecUnavailable` ⇒ 那一句話上不了畫面')
        self.assertNotIn("EXCEL_ZONE_ORDER', {}).get(seg)", src,
                         '★兩條路那個 if／else 又回來了（R-3：只准一條）')


if __name__ == '__main__':
    unittest.main()
