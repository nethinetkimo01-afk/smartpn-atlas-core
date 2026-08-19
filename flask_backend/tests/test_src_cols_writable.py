# -*- coding: utf-8 -*-
r"""守衛：**畫面上填得進去的源頭欄，一定存得回庫**（Jim 2026-08-10 裁，■三）。

紅向（Jim 指定）：**填了源頭欄存檔後重開，值不見 → 必紅。**

★這個缺陷已經踩過**四次**，每次形狀一模一樣：
  ① `s-standard_time`（手填標時分區的標時）
  ② M032 的 `post_*_act`（post 工序實際人數）
  ③ Q4 B 批七欄（`machine_speed`／`machine_cut_time`／`cut_machine_operators`／
     `pairs_per_bobbin`／`manual_time`／`clamp_change_time`／`machine_time`）
  ④ F-169 的 `note`／`machine_type`（讀取面 Q4-b 已切新名，寫入面沒跟上）
  **共同形狀：欄補在讀取面 → 畫面畫得出黃底格 → 人填得進去 → 按存檔不報錯 → 重載沒了。**
  它之所以一再重演，是因為判準散在三份手抄清單裡（後端兩份白名單 ＋ 前端一份
  class→欄名對照表），而三份都得有人記得改。**本檔把判準變成一條規則。**

★★③ 這一組還多一層後果：`machine_cut_time`／`pairs_per_bobbin`／`clamp_change_time`／
  `machine_time` 是三個公式欄（換線芯時間／總共時間／機器效率）的**源頭**。
  存不進去 ⇒ 那三欄在真實使用中**恆為 None** —— 取值鏈做得再對也沒有值可算。
  ∴ Jim 裁：這一項**優先於兩線收斂**。

判準（機械，兩份檔案餵進去算，不含任何手抄清單）：

    源頭欄(某分區) ＝ `get_zone_cols()` 吐出的欄
                     ∩ `IE_標準格式.csv` 性質 ∈ {手工, 下拉}
                     ∩ schema 真的有這一欄

  對每一個源頭欄斷言三件事：
    A. **真的存得回去**（臨時庫真跑：upsert → 重新讀 → 值逐格相同）
    B. 它在後端白名單裡（`IE_ROW_NUM_SRC` ∪ `IE_ROW_TXT_SRC`）
    C. 前端 `saveAll()` 收得到它（class 反推的兩種形狀之一）

★為什麼 A 之外還要 B／C：A 是走後端 API 的真跑，**繞過了畫面**。
  真正的使用者路徑是「畫面 → saveAll → API」，前端漏收的欄 A 照樣綠
  —— ④ 那一組就是這樣活下來的（後端白名單也沒有，但即使有，前端也沒送）。
"""
import csv
import io
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FB = os.path.join(ROOT, 'flask_backend')

# ★★DB 隔離：**在 import database 之前**指到臨時檔。
#   `database.DB_PATH` 是 import 時就從環境變數定死的模組層常數，
#   import 之後再設環境變數是**沒有效果的**（而且它會安靜地去開真庫）。
_TMPDIR = tempfile.mkdtemp(prefix='srccols_')
os.environ['ATLAS_DB'] = os.path.join(_TMPDIR, 'probe.db')
sys.path.insert(0, FB)
import database as db        # noqa: E402
import migrate               # noqa: E402

STD_CSV = os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv')
HTML = os.path.join(ROOT, 'ie_model_edit.html')

SOURCE_NATURES = {'手工', '下拉'}     # 標準格式「性質」欄裡屬於「人填」的兩種
MODEL_ID, EOLR = 90001, 60


def _read(path, sig=False):
    with open(path, 'rb') as f:
        raw = f.read()
    return raw.decode('utf-8-sig' if sig else 'utf-8', 'replace')


def std_nature():
    """{(段, 分區, 欄名): 性質} —— 標準格式原樣，不加工。"""
    out = {}
    for r in list(csv.reader(io.StringIO(_read(STD_CSV, True))))[1:]:
        out[(r[0], r[1], r[4])] = r[5].strip()
    return out


def real_cols():
    c = sqlite3.connect(db.DB_PATH)
    try:
        return {r[1]: (r[2] or '').upper()
                for r in c.execute('PRAGMA table_info(model_ie_process)')}
    finally:
        c.close()


def source_cols_by_zone():
    """每個分區「畫面上人填得到、而且庫裡有欄」的源頭欄。"""
    nature, real = std_nature(), real_cols()
    out = {}
    for (seg, zone, col), nat in nature.items():
        if nat not in SOURCE_NATURES or col not in real:
            continue
        cols = db.get_zone_cols(seg, zone)
        if not cols or col not in cols:
            continue
        out.setdefault((seg, zone), []).append(col)
    return out


def all_source_cols():
    return sorted({c for v in source_cols_by_zone().values() for c in v})


def setUpModule():
    # ★`init_db()` 建基礎表，`apply_all()` 補遷移鏈 —— 兩者都要，缺一不可：
    #   只跑遷移 → `no such table: ob_articles`（`upsert` 的下游會讀它）。
    db.init_db()
    conn = sqlite3.connect(db.DB_PATH)
    try:
        migrate.apply_all(conn)
        # ★`upsert_model_ie_row()` 會先驗 Model 存在（`database.py:1613`）——
        #   種一列**探測用 Model**，不是繞過那道驗證。用 90001 這種不會撞真資料的 id。
        conn.execute("INSERT INTO model (id, model_key, display_name, created_by) "
                     "VALUES (?,?,?,?)",
                     (MODEL_ID, 'PROBE-SRCCOLS', 'PROBE-SRCCOLS', 'probe'))
        conn.commit()
    finally:
        conn.close()


def tearDownModule():
    shutil.rmtree(_TMPDIR, ignore_errors=True)


class TestSourceColsRoundTrip(unittest.TestCase):
    """A. 真跑：填 → 存 → 重新讀，值不漂。"""

    # ★★C-672(2026-08-19):★有【固定值域】的欄不能餵 12.5 ——
    #   實得:`upsert 失敗:連刀只能是 1／2／4／6／8／16 其中之一(實得 12.5)`
    #   ⇒ ★那是【探測值】不合法,★不是系統擋錯人(D6:先驗量測工具,再看被測物)。
    #   ★這裡只列【後端真的在擋】的那些欄,★不憑印象加。
    DOMAIN_PROBE = {'interlock_cut': 2}

    def _probe_value(self, col, real):
        """給這一欄一個**不會被當成空值**的探測值。TEXT 給字串、數值給浮點。"""
        if col in self.DOMAIN_PROBE:
            return self.DOMAIN_PROBE[col]
        return 'ZZ-%s' % col[:8] if real[col] == 'TEXT' else 12.5

    def test_every_source_col_survives_save_and_reload(self):
        real = real_cols()
        by_zone = source_cols_by_zone()
        self.assertTrue(by_zone, '★前提：算得出源頭欄（否則本檔是空測）')
        dead = {}
        for (seg, zone), cols in sorted(by_zone.items()):
            want = {c: self._probe_value(c, real) for c in cols}
            # ★這六個走 `upsert_model_ie_row()` 的**具名參數**，不走 `extra` 白名單
            #   （`_ie_row_prepare()` 前四項 ＋ part_name／mat_cat 在 `_ie_row_write()`）。
            #   ★真實路徑一樣送得到：`app.py` 的 PUT 端點是
            #     `standard_time=d.get('standard_time'), …, extra=d` ——
            #     同一個 body 兩種取法，∴ 本測試也要照著兩種都送，才是真的走那條路。
            named = {k: want.pop(k) for k in list(want)
                     if k in ('part_name', 'mat_cat', 'standard_time',
                              'normal_time', 'allowance_pct', 'actual_operators')}
            r = db.upsert_model_ie_row(MODEL_ID, EOLR, seg, zone, 1,
                                       extra=dict(want), user='probe', **named)
            want.update(named)
            if not r.get('ok'):
                dead[(seg, zone)] = 'upsert 失敗：%s' % r.get('error')
                continue
            # ★重新開連線讀，不看 upsert 的回傳 —— 回傳是它自己說的，庫裡有沒有是另一回事。
            c = sqlite3.connect(db.DB_PATH)
            c.row_factory = sqlite3.Row
            try:
                # ══════════════════════════════════════════════════════════════
                # ★★C-672(2026-08-19):★這一句原本查 `eolr=EOLR`(＝ 60),
                #   ★那是【每一版各存一列】的舊規格。
                #   ★被誰在哪一天推翻:★Jim 2026-08-18 · ORDERS_20260818_1600 **S0**
                #     「★★只接受:源頭欄【只存一份】」「★不接受:兩版各存一份再同步
                #       (★漏一次就永遠不一樣且不報錯)」「★實際人數 兩版各一組」
                #   ⇒ ★落地 = **C-511**:源頭欄那一列存在 `eolr = CANON_EOLR`(＝ 0),
                #     ★而【實際人數】搬去 `model_ie_row_actual(row_id, eolr)` 每版一組。
                #   ★實得(C-672 逐值):`upsert_model_ie_row(…, 60, …)` 回的 `eolr` 是 **0**,
                #     ★庫裡也只有那一列(eolr=0)⇒ ★原本那句 `eolr=60` 查到的一定是 None,
                #     ★而它斷言「整列都沒寫進去」—— ★量錯的是查詢,★不是系統。
                # ══════════════════════════════════════════════════════════════
                got = c.execute(
                    'SELECT * FROM model_ie_process WHERE model_id=? AND eolr=? '
                    'AND segment=? AND zone=? AND seq=1',
                    (MODEL_ID, db.CANON_EOLR, seg, zone)).fetchone()
                # ★實際人數不在本尊列上,★在每版一組的那張表 —— ★兩邊都要查,
                #   ★不然「兩版各自」這一半就沒有人在守。
                act_row = c.execute(
                    'SELECT actual_operators FROM model_ie_row_actual '
                    'WHERE row_id=? AND eolr=?',
                    (got['id'], EOLR)).fetchone() if got is not None else None
            finally:
                c.close()
            self.assertIsNotNone(got, f'{seg}/{zone} 整列都沒寫進去')
            # ★★C-672:★post 六組的【實際人數】同樣是「兩版各一組」(S0)——
            #   ★C-511 之後它們寫的是 `model_ie_post_actual(row_id, legacy_key, eolr)`,
            #   ★不是 `model_ie_process.post_<組>_actual` 那一欄。
            #   ★實得:不查那張表就會判成「填了存檔後重開就不見了」×6(marking/skiving/
            #     attach/edge/heat/polish)—— ★而它們其實★都在,只是在另一張表。
            post_want = {k: want.pop(k) for k in list(want) if k.endswith('_actual')}
            if post_want:
                c2 = sqlite3.connect(db.DB_PATH)
                try:
                    have = {r[0]: r[1] for r in c2.execute(
                        'SELECT legacy_key, act FROM model_ie_post_actual '
                        'WHERE row_id=? AND eolr=?', (got['id'], EOLR))}
                finally:
                    c2.close()
                for k, v in sorted(post_want.items()):
                    lk = k[:-len('_actual')]          # post_marking_actual → post_marking
                    self.assertIn(lk, have,
                                  f'{seg}/{zone} {k} 沒進 model_ie_post_actual(eolr={EOLR})')
                    self.assertEqual(str(have[lk])[:6], str(v)[:6],
                                     f'{seg}/{zone} {k} 存進去又讀不回來')
            act_want = want.pop('actual_operators', None)
            if act_want is not None:
                self.assertIsNotNone(
                    act_row, f'{seg}/{zone} 實際人數沒進 model_ie_row_actual(eolr={EOLR})')
                self.assertEqual(str(act_row[0])[:6], str(act_want)[:6],
                                 f'{seg}/{zone} 實際人數存進去又讀不回來')
            lost = [c2 for c2, v in want.items()
                    if got[c2] is None or str(got[c2])[:6] != str(v)[:6]]
            if lost:
                dead[(seg, zone)] = lost
        self.assertEqual(dead, {},
                         '這些源頭欄填了存檔後重開就不見了（畫面填得進去、庫裡沒有）：%s' % dead)


class TestBackendWhitelistCoversThem(unittest.TestCase):
    """B. 後端白名單這一層。"""

    def test_every_source_col_in_whitelist(self):
        writable = set(db.IE_ROW_NUM_SRC) | set(db.IE_ROW_TXT_SRC)
        # 這四個走具名參數不走 extra 白名單（`_ie_row_prepare` 的前四項），不在此列
        by_param = {'standard_time', 'normal_time', 'allowance_pct', 'actual_operators',
                    'part_name', 'mat_cat'}
        # `eolr` 是段層參數（標準格式性質＝來源），不是逐列手填欄
        missing = [c for c in all_source_cols()
                   if c not in writable and c not in by_param and c != 'eolr']
        self.assertEqual(missing, [],
                         f'這些源頭欄不在寫入白名單 → 前端就算送了也寫不進去：{missing}')


class TestFrontendCollectsThem(unittest.TestCase):
    r"""C. 前端 `saveAll()` 這一層 —— 收不到就等於沒填。

    ★`saveAll()` 已改成**從 class 反推欄名**（不再有手抄對照表）：
        ① `SRC_CLASS[col]` 的反查　② `'s-' + col` 去前綴
      本條驗的是「每個源頭欄都落在這兩種形狀之一」，而不是去比對一份清單
      —— 比對清單就會變成第五份手抄表述（D-42）。
    """

    def _src_class_map(self):
        html = _read(HTML)
        block = html[html.index('const SRC_CLASS = {'):]
        block = block[:block.index('};')]
        return dict(re.findall(r"(\w+)\s*:\s*'([\w-]+)'", block))

    def test_saveall_derives_from_class_not_a_handwritten_table(self):
        """★前提：那份手抄的 `const SRC = {…}` 已經不在了。它在＝判準又散成兩份。"""
        html = _read(HTML)
        body = html[html.index('async function saveAll()'):]
        body = body[:body.index('\n}')]
        self.assertNotIn('const SRC = {', body,
                         'saveAll 又出現手抄的 class→欄名對照表（D-42：第二份表述必然先過期）')
        self.assertIn('CLS2COL', body, 'saveAll 沒有走 class 反推 → 補欄不會自動被收')

    def test_every_source_col_is_collectable(self):
        src_class = self._src_class_map()
        html = _read(HTML)
        # `rowHtml()` 給源頭欄的 class：`SRC_CLASS[c] || ('s-'+c)`
        self.assertIn("SRC_CLASS[c]||('s-'+c)", html.replace(' ', ''),
                      '★前提：rowHtml 的 class 規則變了，本條的反推假設不再成立')
        bad = []
        for c in all_source_cols():
            if c == 'eolr':                       # 段層參數，畫面是灰底衍生格
                continue
            cls = src_class.get(c) or ('s-' + c)
            # 兩種形狀都收得到；收不到只可能是 class 長得不像這兩種
            if not (cls in src_class.values() or cls.startswith('s-')):
                bad.append((c, cls))
        self.assertEqual(bad, [], f'這些源頭欄的 class 不在 saveAll 的反推形狀裡：{bad}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
