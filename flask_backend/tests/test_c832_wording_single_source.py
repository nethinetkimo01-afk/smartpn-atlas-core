# -*- coding: utf-8 -*-
r"""C-832（G-79 R-3 收尾 L-5）：**同一句話只准有一份權威表述**（D-42）。

## 修之前的形狀（實證，非推論）

C-831 為了讓審核頁看得見那一句話，在 `lock_model()` 裡另外帶了一格 `notice`
（中文原句），理由是「`review_queue.html` 沒有語言表」。★而那一句與
`atlas_i18n.js` 的 zh 欄 **逐字相同** —— ＝ **同一句話兩份表述**。

★實得（C-832，把產品那一份 `atlas_i18n.js` 與從 `review_queue.html` 裡切出來的
  那一個判斷式**真的跑起來**，餵後端真的回的那一包）：

    改前　六格（兩個代碼 × 三語）**全部**顯示中文 —— en／vi 的使用者看到的是中文
    改後　zh 兩格與改前**逐字相同**；en／vi 四格改為該語言（CJK 命中 6/6 → 2/6）

## 這一支測試守的是什麼

★`review_queue.html` 接上語言表之後，`notice` 那一份就收掉了；★而**剩下那一對**
（`get_model_ie_sheet()` 回的 `error` 與語言表的 `err.spec.unreadable` zh）**收不掉** ——
沒有語言表的呼叫端會退回顯示後端原句，那一格必須是一句人看得懂的話。
★∴ 收不掉的那一對**改用機制擋著它們分岔**：本檔逐字比，★一個字不一樣就紅。

★★母體斷言：每一條在判之前先斷言抓到的東西**非空** ——
  抓不到（改了名字／搬了位置）時要**紅**，不是安靜地通過（`panzhun-muti-kong` 那一條）。
"""
import io
import os
import unittest

FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
DB_PY = os.path.join(FB, 'database.py')
I18N_JS = os.path.join(ROOT, 'atlas_i18n.js')
REVIEW_HTML = os.path.join(ROOT, 'review_queue.html')

NL = chr(10)
BS = chr(92)


def read(p):
    return io.open(p, encoding='utf-8').read()


def js_str_after(src, at):
    """從 `at` 起找第一個單引號字串，逐字元讀到收尾的單引號（認得 反斜線 跳脫）。"""
    i = src.index("'", at) + 1
    out = []
    while i < len(src):
        c = src[i]
        if c == BS:
            out.append(src[i + 1])
            i += 2
            continue
        if c == "'":
            return ''.join(out), i + 1
        out.append(c)
        i += 1
    raise AssertionError('單引號字串沒有收尾')


def i18n_entry(src, key):
    """回 {'zh':…, 'en':…, 'vi':…}（語言表裡那一個代碼的三語）。"""
    at = src.index("'%s':" % key)
    got = {}
    for lg in ('zh', 'en', 'vi'):
        j = src.index('%s:' % lg, at)
        got[lg], at = js_str_after(src, j + len(lg) + 1)
    return got


def py_func_src(src, name):
    """把 `def name(` 那一支的原始碼切出來（縮排回到 0 就算結束）。"""
    at = src.index(NL + 'def %s(' % name) + 1
    end = src.index(NL + 'def ', at + 1)
    return src[at:end]


def js_func_src(src, head):
    """數大括號切出一個 JS 函式（★不比字串位置）。"""
    at = src.index(head)
    depth, end = 0, -1
    p = src.index('{', at)
    while p < len(src):
        if src[p] == '{':
            depth += 1
        elif src[p] == '}':
            depth -= 1
            if depth == 0:
                end = p + 1
                break
        p += 1
    assert end > 0, ('函式沒有收尾', head)
    return src[at:end]


KEYS = ('err.spec.unreadable', 'err.spec.snapshot', 'err.snapshot.failed',
        'dlg.approved_partial.t')


class TestC832SingleWording(unittest.TestCase):

    def setUp(self):
        self.db = read(DB_PY)
        self.js = read(I18N_JS)
        self.html = read(REVIEW_HTML)
        # ★母體:三份檔都要讀得到而且不是空的
        for name, s in (('database.py', self.db), ('atlas_i18n.js', self.js),
                        ('review_queue.html', self.html)):
            self.assertGreater(len(s), 1000, '母體 0:%s 讀不到或太短' % name)

    # T-1 ★★收不掉的那一對:逐字相同(★分岔就紅)
    def test_1_spec_unreadable_sentence_is_one_wording(self):
        ent = i18n_entry(self.js, 'err.spec.unreadable')
        self.assertTrue(ent['zh'], '母體 0:語言表沒有 err.spec.unreadable 的 zh')
        fn = py_func_src(self.db, 'get_model_ie_sheet')
        self.assertIn("'error_key': 'err.spec.unreadable'", fn,
                      '母體 0:get_model_ie_sheet() 裡找不到 err.spec.unreadable 那一段')
        self.assertIn(ent['zh'], fn,
                      '★★D-42 分岔了:get_model_ie_sheet() 回的那一句與語言表的'
                      ' err.spec.unreadable zh 欄★不再逐字相同 ——'
                      ' 沒有語言表的呼叫端會顯示後端原句,兩份必須是同一句話。')

    # T-2 ★四個代碼三語齊備(★空字串也算缺,語言表自己會回 ⟪key⟫)
    def test_2_four_keys_present_in_three_languages(self):
        for k in KEYS:
            ent = i18n_entry(self.js, k)
            for lg in ('zh', 'en', 'vi'):
                self.assertTrue(ent[lg].strip(), '語言表 %s 的 %s 是空的' % (k, lg))

    # T-3 ★★`notice` 這一份第二表述★不得再長回來
    def test_3_lock_model_does_not_emit_notice(self):
        fn = py_func_src(self.db, 'lock_model')
        self.assertIn("_ret['error_key'] = 'err.spec.snapshot'", fn,
                      '母體 0:lock_model() 裡找不到 error_key 那一段')
        self.assertNotIn("_ret['notice']", fn,
                         '★★lock_model() 又在產 notice ——'
                         ' 同一句話會變成兩份表述(D-42),★要講什麼一律在語言表那一份。')
        appr = py_func_src(self.db, 'approve_review')
        self.assertIn("for _k in ('error_key'", appr,
                      '母體 0:approve_review() 裡找不到逐格轉發那一列')
        self.assertNotIn("'notice'", appr,
                         '★approve_review() 的轉發清單又把 notice 貼回來了。')

    # T-4 ★審核頁:接上語言表、讀 error_key、不再讀 notice
    def test_4_review_queue_reads_the_language_table(self):
        self.assertIn('<script src="/atlas_i18n.js', self.html,
                      '★review_queue.html 沒有載語言表 ⇒ 那一框會退回硬編中文。')
        fn = js_func_src(self.html, 'async function approve(id){')
        self.assertIn('AtlasDialog.alert', fn, '母體 0:approve() 裡沒有 alert')
        self.assertIn('j.error_key', fn,
                      '★approve() 沒有讀 error_key ⇒ 帳沒記成時畫面上什麼都不會出現。')
        self.assertNotIn('j.notice', fn,
                         '★approve() 又回去讀 notice 了(第二表述)。')
        self.assertIn("AtlasI18n.t('dlg.approved_partial.t')", fn,
                      '★那一框的標題又被硬編成中文 ⇒ en／vi 會出現半頁翻譯的框。')

    # T-5 ★語言表載不到時要**看得見**(fail-loud),不是什麼都不出現
    def test_5_page_has_the_fail_loud_fallback(self):
        self.assertIn('if(!window.AtlasI18n){', self.html,
                      '★語言表載不到時 AtlasI18n.t 會丟例外 ⇒ 那一框整個不見。')
        stub = js_func_src(self.html, 'if(!window.AtlasI18n){')
        self.assertIn("t:k=>'⟪'+k+'⟫'", stub,
                      '★退路要 fail-loud(回 ⟪key⟫),★不得靜默回空字串。')


if __name__ == '__main__':
    unittest.main()
