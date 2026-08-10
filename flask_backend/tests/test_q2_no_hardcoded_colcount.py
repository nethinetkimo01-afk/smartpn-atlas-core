# -*- coding: utf-8 -*-
r"""Q2 守衛：前端與欄數有關的常數不得硬編（Jim 2026-08-10）。

紅向（Jim 指定）：**加一欄後表頭欄數對不上 → 必紅**。

★這條紅向真正該守的東西：表頭欄數必須是**算出來的**，不是寫死的。
  只要版面裡還留著任何一個「代表欄數/子欄數/前綴長度」的字面數字，
  加一欄之後那個數字就過期，而**過期是安靜的** ——
  表頭少一格 → `hdr1` 的 colspan 總和與 `hdr2` 的 th 數對不齊 → 欄名整排位移 →
  斷言照樣讀得到東西，只是讀到隔壁欄的名字（C-007b ② 與 test_m032 M-1b 全靠這個對齊）。
  ∴ 本檔守的是「**沒有任何一處還寫死**」，那是「欄數永遠對得上」的充分條件，
  而且是**靜態可驗**的 —— 不必開瀏覽器就會紅。
  瀏覽器層的實際欄數對照由既有的 `test_c007b_zone_driven_cols` 負責，兩層不重疊。

★本檔自己不得出現字面欄數（F-158）：判準是「這些 pattern 命中數為 0」與
  「這些具名常數存在」，沒有任何一個數字被寫死。

★Q2 之前那四個字面數字看起來都像 3 或 2，其實來源各不相同 —— 這正是它們危險的原因：
    `posts.length*3` 的 3 ＝ 每組 post 幾個子欄
    `total-2`       的 2 ＝ 區段標題列尾端幾個 MP 格
    `colspan="3"`   的 3 ＝ 同第一個，但寫在另一處（改了一個忘了另一個 → 立刻錯位）
    `slice(3)`      的 3 ＝ `ps-`/`po-`/`pa-` 前綴長度
  四個都不是「欄數」本身，卻全都因為改欄而失效。
"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HTML = os.path.join(ROOT, 'ie_model_edit.html')


def source():
    with open(HTML, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def live_lines():
    """只回**活的程式碼行**——註解裡引用舊寫法當反例是刻意保留的，不該判紅。"""
    return [ln for ln in source().split('\n') if not ln.strip().startswith('//')]


# 禁止出現在活碼裡的寫死形狀。key 是人看得懂的名字，value 是 regex。
FORBIDDEN = {
    'posts.length 乘上寫死的子欄數': r'posts\.length\s*\*\s*\d',
    'total 減去寫死的尾端格數':      r'total\s*-\s*\d',
    'post 表頭寫死的 colspan':       r'colspan="\d"',
    'class 前綴用寫死的長度切':      r'\.slice\(\s*\d\s*\)',
    'total 加上寫死的序號欄數':      r'=\s*\d\s*\+\s*cols\.length',
}

# 必須存在的具名常數（＝那四個數字現在的唯一出處）
REQUIRED = [
    'const POST_SUB',        # 每組 post 的子欄
    'const POST_PREFIX',     # ps-/po-/pa-
    'const SEQ_COL_COUNT',   # 最左的 # 欄
    'const ZONE_TAIL_MP',    # 區段標題列尾端的 MP 格
    'function postKeyOf',    # 由 class 反推 post key，取代 slice(數字)
]


class TestQ2NoHardcodedColCount(unittest.TestCase):

    def test_no_forbidden_literals_in_live_code(self):
        """① 活碼裡不得留任何「代表欄數/子欄數/前綴長度」的字面數字。"""
        lines = live_lines()
        for name, pat in FORBIDDEN.items():
            hits = [(i + 1, ln.strip()[:100])
                    for i, ln in enumerate(lines) if re.search(pat, ln)]
            self.assertEqual(hits, [], f'{name} —— 仍有寫死：{hits}')

    def test_named_constants_exist(self):
        """② 那四個數字必須有唯一出處；常數不見了＝有人把它們又攤回去了。"""
        src = source()
        missing = [c for c in REQUIRED if c not in src]
        self.assertEqual(missing, [], f'具名常數缺少：{missing}')

    def test_total_is_computed_from_lengths(self):
        """③ `total` 必須完全由長度算出，三個項全部是具名常數或 .length。"""
        m = re.search(r'const total\s*=\s*([^;]+);', source())
        self.assertIsNotNone(m, '找不到 total 的定義')
        expr = m.group(1)
        self.assertNotRegex(expr, r'\d', f'total 的算式裡還有字面數字：{expr}')
        for token in ('SEQ_COL_COUNT', 'cols.length', 'posts.length', 'POST_SUB.length'):
            self.assertIn(token, expr, f'total 少了 {token}：{expr}')

    def test_post_colspan_follows_post_sub(self):
        """④ post 表頭的 colspan 必須吃 `POST_SUB.length`（與資料列的子欄數同源）。"""
        self.assertRegex(source(), r'colspan="\'\+POST_SUB\.length\+\'"',
                         'post 表頭的 colspan 沒有跟著 POST_SUB')

    def test_post_key_derived_from_prefix_length(self):
        """⑤ post key 一律走 `postKeyOf()`；它用 `pre.length` 切，不用寫死的長度。"""
        m = re.search(r'function postKeyOf\([^)]*\)\s*\{(.+?)\n\}', source(), re.S)
        self.assertIsNotNone(m, '找不到 postKeyOf')
        self.assertIn('.length', m.group(1), 'postKeyOf 沒有用前綴長度來切')
        self.assertNotRegex(m.group(1), r'slice\(\s*\d', 'postKeyOf 裡仍有寫死的切法')

    def test_comments_carry_no_stale_column_counts(self):
        """⑥ 註解裡不得寫死「某分區有幾欄」（F-158：欄數一律去標準格式算）。

        Q1 補欄後，舊註解的「裁斷機 29／YINGHUI 15」「22→28／12→14」當場過期。
        註解過期比程式過期更難發現 —— 沒有任何測試會讀它，卻有人會照它改程式。
        """
        # ★整數才算「欄數」；小數是別的量（例如分區 IE 秒 45.6），不得誤判。
        #   第一版把「裁斷機 45.6 而非 225.6」判成寫死欄數 —— 假紅。
        #   ★第二版寫成 `\d+(?!\s*[.．])` 仍然假紅：`\d+` 會**回溯** ——
        #     「45」後面是小數點 → 退成「4」，後面是「5」不是小數點 → 照樣命中。
        #     ∴ lookahead 必須連「後面還是數字」一起排除，才真的是「整數到此為止」。
        bad = [(i + 1, ln.strip()[:100])
               for i, ln in enumerate(source().split('\n'))
               if re.search(r'(裁斷機|YINGHUI)\s*\d+(?![\d.．])', ln)
               and '不寫死' not in ln and '已過期' not in ln]
        self.assertEqual(bad, [], f'註解裡還有寫死的分區欄數：{bad}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
