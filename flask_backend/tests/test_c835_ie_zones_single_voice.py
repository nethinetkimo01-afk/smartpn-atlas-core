# -*- coding: utf-8 -*-
r"""C-835（10_SPEC 第二十一部 21-3 **R-6** + **R-4**）：分區清單**只准一個口徑**。

## 修之前的形狀（★實證，★不是推的）

同一個問題有兩個答案：

    `GET /api/ie_zones`        → `db.ie_zones_for()` → ③ **舊表 `ie_process`**／`ZONES_FALLBACK`
    `GET /api/model/<id>/ie`   → `EXCEL_ZONE_ORDER`  → ① **那一份 Excel**

★C-835 實得（同一顆庫、同一支碼、★真的打 HTTP，六段逐段）：

    cutting／stitching／stf／assembly   兩條**逐格相同** —— ★而那是**資料剛好對得上**
    stockfit／不存在的段               ★`/api/ie_zones` 回 **200 `ok:true` `zones:[]`**
                                       ★`/api/model/<id>/ie` 回 **`ok:false`「段別不合法」**

★★而【相同】不是【同源】—— ★往沙盒複本的 `ie_process` 塞 **一列** Excel 從來沒有
定義過的分區（`ZZ假分區丁`）⇒ ★`/api/ie_zones` 那一份 **整份被換成 `['ZZ假分區丁']`**，
★`/api/model/<id>/ie` **一個字都沒動**。

★∴ 依 R-6 判準【兩條必須逐格相同，★做不到就把其中一條收掉】+ 實查
**92** 個 `html`/`js` 裡 **0** 處在打那一條 ⇒ ★把 `GET /api/ie_zones` **收掉**。
★同一輪依 R-4 把 `ie_zones_with_source()`（回 `(清單, source)` 而 **source 沒有人接**）
併回 `ie_zones_for()` —— ★收的是**形狀**，★不是把那句宣稱藏起來。

## 這一支測試守的是什麼

★★它守的是【收掉了】這件事**不會被誰無聲地加回來**：
route 回來 → 紅；`ie_zones_with_source` 這個雙回值形狀回來 → 紅。

★★母體斷言：每一條在判之前先斷言母體**非空** —— ★抓不到（改了名字／搬了位置）
時要**紅**，★不是安靜地通過（`panzhun-muti-kong` 那一條）。
"""
import os
import unittest

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)


class TestC835IeZonesSingleVoice(unittest.TestCase):

    def test_1_route_api_ie_zones_收掉了(self):
        """`/api/ie_zones` ★不得在 `url_map` 裡。"""
        import app as A
        rules = [str(r.rule) for r in A.app.url_map.iter_rules()]
        # ★母體斷言:url_map 抓得到東西(★抓不到就是量測工具壞了,★不是它收乾淨了)
        self.assertGreater(len(rules), 50,
                           'url_map 只有 %d 條 ⇒ 先驗量測工具,★不是判它收掉了' % len(rules))
        self.assertIn('/api/model/<int:model_id>/ie', rules,
                      '★對照錨:另一條口徑必須還在 —— 它不在 ⇒ 母體不對')
        self.assertNotIn('/api/ie_zones', rules,
                         '`GET /api/ie_zones` 又回來了(21-3 R-6:只准一個口徑)')

    def test_2_ie_zones_with_source_這個形狀收掉了(self):
        """★不得留著【函式回了 `source` 而沒有人接】這個形狀（21-3 R-4）。"""
        import database as db
        # ★母體斷言:模組真的載得到、★而且那一族函式還在
        self.assertTrue(hasattr(db, 'ie_zones_for'),
                        '`ie_zones_for()` 不見了 ⇒ 母體不對(★不是判 R-4 過了)')
        self.assertFalse(hasattr(db, 'ie_zones_with_source'),
                         '`ie_zones_with_source()` 又回來了(21-3 R-4:不得留著'
                         '【回了而沒有人接】那個形狀)')

    def test_3_ie_zones_for_只回一份清單(self):
        """★回的是 `list`，★不是 `(list, source)`。"""
        import database as db
        got = db.ie_zones_for('cutting')
        self.assertIsInstance(got, list,
                              '`ie_zones_for()` 回的不是 list ⇒ 兩格那個形狀又回來了')
        self.assertGreater(len(got), 0,
                           'cutting 一個分區都回不出來 ⇒ 母體 0,★這一條判不了')
        for z in got:
            self.assertIsInstance(z, str,
                                  '清單裡混進非字串 %r ⇒ 形狀變了' % (z,))


if __name__ == '__main__':
    unittest.main()
