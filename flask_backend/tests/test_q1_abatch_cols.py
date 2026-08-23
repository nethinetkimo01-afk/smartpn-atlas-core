# -*- coding: utf-8 -*-
r"""Q1 守衛：補 80 欄 A 批（Jim 2026-08-10）。

紅向兩條（Jim 指定）：
  ① 欄數對不上 → 必紅
  ② `seq` 存成欄位 → 必紅

★★F-158「紅向不准寫死欄數」：本檔**沒有任何字面欄數／格數**。
  判準是一條規則，兩份檔案（`IE_標準格式.csv` ＋ `migrate.py` 的遷移鏈）餵進去算：

      應補欄(某分區) ＝ 標準格式列為缺的欄 ∩ schema 有的欄 ∩ 非 seq ∩ 不在 base 裡

  標準格式改了、schema 加欄了，本檔的期望值**自動跟著變**，不需要有人回來改數字。
  ★第一版寫的是 `assertEqual(n, 33)` 與一份手抄的 `RESIDUAL` 字典 —— 那正是 F-158
    要禁的形狀：數字一旦與檔案脫鉤，檔案改了它就變成假紅（或更糟，變成假綠）。
    那份手抄 `RESIDUAL` 當初還真的抄錯過（把 `equipment_type` 記進針車／成型／STF，
    而那些 base 本來就有），被守衛自己抓出來。

★為什麼不直接斷言「欄數 ＝ 標準格式欄數」（隊列原文的字面寫法）：
  標準格式列的缺欄裡有兩類**本來就不該補進資料欄**的：
    ·`seq`：中樞 1-3 裁定序號是**即時算的列序**、渲染層產生（紅向②就是在守這件事）。
    ·schema 沒有的欄（`machine_speed`／`cut_machine_operators` …）：補那些要 ALTER TABLE，
      屬 Q4 範圍，而 Q1 明令「不動 schema」。
  ∴ 直接用「等於標準格式欄數」會讓這條**現在就是紅的、而且 Q1 做到完美也不會變綠**。
  那種紅過幾天就會被當成背景噪音關掉。改成上面那條規則之後，每一層都能真的綠、也真的會紅
  —— 剩下那些沒補的，由 `test_residual_is_only_seq_or_missing_from_schema` 逐欄說明白為什麼。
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

STD_CSV = os.path.join(ROOT, '00_HANDOFF', 'IE_標準格式.csv')
MIGRATE = os.path.join(ROOT, 'flask_backend', 'migrate.py')
HTML = os.path.join(ROOT, 'ie_model_edit.html')
I18N = os.path.join(ROOT, 'atlas_i18n.js')

# ★F-169 已收斂（M036 落地 + Q4-b 讀取面切換）：標準格式的「欄位名(系統)」就是
#   讀取用的欄名，**不再需要對照表**。留成空 dict 而不是刪掉，是為了讓
#   「哪天又出現兩套名」有個明確的地方可看 —— 空的對照表本身就是一句話：現在只有一套。
ALIAS = {}

# 序號不進資料欄（中樞 1-3 裁）。這是**規則**不是數字，可以寫死。
NEVER_A_DATA_COL = {'seq'}


def _read(path, binary_utf8_sig=False):
    with open(path, 'rb') as f:
        raw = f.read()
    return raw.decode('utf-8-sig' if binary_utf8_sig else 'utf-8', 'replace')


def schema_cols():
    """`model_ie_process` 的最終欄集 —— 從 migrate.py 的遷移鏈機械掃出，不手抄。"""
    src = _read(MIGRATE)
    created = re.search(r'CREATE TABLE IF NOT EXISTS model_ie_process \((.*?)\)\'\'\'',
                        src, re.S)
    cols = set()
    if created:
        for line in created.group(1).splitlines():
            m = re.match(r'\s*(\w+)\s+\w', line)
            if m and m.group(1).upper() not in ('UNIQUE', 'PRIMARY'):
                cols.add(m.group(1))
    cols.update(re.findall(r'ALTER TABLE model_ie_process ADD COLUMN (\w+)', src))
    return cols


def std_split():
    """標準格式：(有欄序＝系統已有, 無欄序＝缺)，欄名已正規化成 schema 名。"""
    rows = list(csv.reader(io.StringIO(_read(STD_CSV, True))))[1:]
    have, miss = {}, {}
    for r in rows:
        key = (r[0], r[1])
        col = ALIAS.get(r[4], r[4])
        (have if r[2].strip() else miss).setdefault(key, []).append(col)
    return have, miss


def expected_extras():
    """由檔案推導的「每個分區應補哪些欄」。這就是①的期望值來源。"""
    _, miss = std_split()
    sch = schema_cols()
    out = {}
    for key, cols in miss.items():
        base = db._zone_cols_base(*key)
        if base is None:          # D-1 fail-loud 的分區不在本檔管轄
            continue
        want = [c for c in cols
                if c in sch and c not in NEVER_A_DATA_COL and c not in base]
        if want:
            out[key] = want
    return out


def all_zones():
    have, miss = std_split()
    return set(list(have) + list(miss))


# ══════════════════════════════════════════════════════════════════════════════
# ★★C-671(2026-08-19):★本檔的期望值來源【換了一份】—— 為什麼要換,寫在這裡。
#
#   ★本檔原本整份的期望值來自 `00_HANDOFF/IE_標準格式.csv`(Jim 2026-08-10)。
#   ★★那一份在 2026-08-18 被推翻:
#     ① ORDERS_20260818_1600 「S2 渲染照 Excel」逐字:「★23 個分區(順序照 Excel)」、
#        「★『水蜘蛛』不是分區 → 系統若有獨立分區,★移除」、「★Excel 沒有的不得出現」
#     ② BT-18(Jim 2026-08-18)「★Excel 是本體,系統與 Excel 不一致 ⇒ ★改系統」
#     ③ 落地 = C-310:`get_zone_cols()` 對【Excel 定義過的分區】★整段改走 Excel 分支,
#        ★不再吃 `_zone_cols_base()` ＋ `ZONE_EXTRA_COLS`(★是取代,不是合併)
#
#   ★機械佐證(★C-671 實得,兩份逐鍵比對):
#     Excel 定義 ★23 個分區;CSV ★22 個。
#     ★CSV 有、Excel 沒有:('assembly','成型主區')、('stitching','主流')、('stitching','支流')、
#        ★水蜘蛛 ×4(cutting/stitching/assembly/stf)
#     ★Excel 有、CSV 沒有:★其它直工 ×4、('stitching','針車主流')、('stitching','針車支流')、
#        ('assembly','成型主流')、('assembly','成型支流')
#   ⇒ ★★CSV 那一份是【改名前 + 含水蜘蛛 + 缺其它直工】的舊分區表。
#
#   ★∴ 本檔的分工改成:
#     ·【Excel 定義過的分區】→ 期望值來自 Excel(`excel_expected_cols`),逐欄逐序相等
#     ·【Excel 沒定義的分區】→ ★原判準原封不動(那裡 `ZONE_EXTRA_COLS` 仍然是驅動畫面的那一張表)
#   ★★沒有放寬:Excel 那一側是【完全相等】,★比原本「base ＋ 附加」更嚴
#     (它同時擋掉「多一欄」與「少一欄」與「順序跑掉」)。
# ══════════════════════════════════════════════════════════════════════════════
def excel_zones():
    """★Excel(Jim 的 `IE規格書_Jim版.xlsx`)定義過的分區集合;讀不到就回空集合。"""
    try:
        import ie_excel_source as _XLS
    except Exception:
        return set()
    if not db.ie_excel_ok():
        return set()
    return set(_XLS.EXCEL_ZONE_COLS)


def excel_expected_cols(key):
    """★照 Excel 逐欄推出這一分區【畫面上該有的資料欄】。

    ★三條規則(★與 `get_zone_cols()` 的 Excel 分支同一套,★但在這裡是【獨立寫一次】,
      所以它擋得住「那一段被改壞」):
        ① `seq` 不進資料欄(NEVER_A_DATA_COL,中樞 1-3 裁)—— 但 Excel 上它是第 1 欄
        ② `post::<組>::<std|theory|actual>` 展開成 schema 真欄 `post_<組>_<kind>`
        ③ 去重、★保留 Excel 的欄序
    """
    import ie_excel_source as _XLS
    out = []
    for _nm, k, _nat, _f in _XLS.EXCEL_ZONE_COLS[key]:
        if k in NEVER_A_DATA_COL:
            continue
        if k.startswith('post::'):
            grp, kind = k.split('::')[1], k.split('::')[2]
            col = db._POST_GROUP_KEY.get(grp)
            if col is None:
                continue
            k = '%s_%s' % (col, kind)
        if k not in out:
            out.append(k)
    return out


class TestQ1ABatch(unittest.TestCase):

    def test_1_extra_map_equals_file_derived(self):
        """① `ZONE_EXTRA_COLS` 必須等於「兩份檔案算出來的那一份」，逐分區逐欄。

        表是靜態寫在 database.py 的（避免後端相依 00_HANDOFF/），
        但它**沒有自己的意見** —— 與檔案不符即紅。
        """
        ex = excel_zones()
        # ★C-671:兩側用【同一組過濾】——
        #   ① Excel 定義過的分區:`ZONE_EXTRA_COLS` 已經不驅動畫面(C-310 取代)
        #      ⇒ 由 `test_1_zone_cols_equal_base_plus_extras` 的 Excel 分支逐欄判
        #   ② `_zone_cols_base()` 回 None 的分區(D-1 fail-loud,例如被 Excel 改名掉的
        #      `成型主區`／`主流`／`支流`):本檔原本就寫明「不在本檔管轄」——
        #      ★但那句話先前★只套在 want 這一側,★got 那一側沒套 ⇒ 兩側不同底
        keep = lambda k: (k not in ex) and (db._zone_cols_base(*k) is not None)
        want = {k: sorted(v) for k, v in expected_extras().items() if keep(k)}
        got = {k: sorted(v) for k, v in db.ZONE_EXTRA_COLS.items() if keep(k)}
        self.assertEqual(got, want, 'ZONE_EXTRA_COLS 與標準格式＋schema 推導結果不符')

    def test_1_zone_cols_equal_base_plus_extras(self):
        """① 每個分區的欄清單 ＝ base ＋ schema 補欄 ＋ 公式欄（逐欄逐序）。

        ★公式欄（`ZONE_DERIVED_COLS`）是**另一張表**：它們 schema 永遠不會有，
          由取值鏈算。兩張表分開，上面那條「∩ schema 有的欄」的斷言才守得住
          —— 併成一張就只能放寬，而放寬之後「有人把衍生欄 ALTER 進庫」就判不出來。
        """
        ex = excel_zones()
        # ★C-671:Excel 定義過的分區 → ★逐欄逐序【完全等於 Excel】(★不是 base ＋ 附加)
        for key in sorted(ex):
            self.assertEqual(db.get_zone_cols(*key), excel_expected_cols(key),
                             f'{key} 欄清單與 Jim 的 Excel 不符(BT-18:改系統,不是改 Excel)')
        # ★Excel 沒定義的分區 → 原判準一字不動
        for key, extra in expected_extras().items():
            if key in ex:
                continue
            base = db._zone_cols_base(*key)
            want = list(base)
            for c in list(extra) + list(db.ZONE_DERIVED_COLS.get(key, ())):
                if c not in want:
                    want.append(c)
            self.assertEqual(db.get_zone_cols(*key), want, f'{key} 欄清單對不上')

    def test_1_nothing_added_beyond_file(self):
        """① 反向：不得補標準格式沒說缺的欄（擋「自己加戲」）。"""
        _, miss = std_split()
        ex = excel_zones()
        for key, extra in db.ZONE_EXTRA_COLS.items():
            if key in ex:
                continue      # ★C-671:Excel 分區的「不得加戲」由上面那條【完全相等】擋,★更嚴
            allowed = set(miss.get(key, []))
            for c in extra:
                self.assertIn(c, allowed, f'{key} 補了 {c}，標準格式沒把它列為缺欄')

    def test_1_unlisted_zones_untouched(self):
        """① 推導結果沒點到的分區（例如水蜘蛛），欄清單必須與 base 逐位相同。"""
        want = expected_extras()
        for key in all_zones():
            if key in want or key in db.ZONE_DERIVED_COLS:
                continue
            base = db._zone_cols_base(*key)
            self.assertEqual(db.get_zone_cols(*key), base, f'{key} 不該被動到')

    def test_csv_rule_scope_is_accounted_for(self):
        """★★C-671(D4:基準值不得是 0)——★這一條是【上面三條現在管轄 0 個分區】的說明書。

        ★實得(2026-08-19):把「Excel 定義過的」與「`_zone_cols_base()` 回 None 的」濾掉之後,
          ★`test_1_extra_map_equals_file_derived` / `test_1_nothing_added_beyond_file` /
          ★`test_residual_is_only_seq_or_missing_from_schema` 的管轄範圍 = ★**0 個分區**
          ⇒ ★★它們現在是【恆綠】的(D4 明文:K = 0 什麼都沒驗到)。
        ★★∴ 不能就這樣放著 —— ★本條把那個 0 變成【要說得出理由的 0】:
          ★CSV 上的每一個分區,★都必須落在【Excel 有】或【已被改名/移除(base is None)】兩類之一。
          ★哪天冒出第三類(★沒人裁定過、也不在 Excel 的新分區),★本條就紅。
        ★★三條的牙齒去哪裡了:★去了 `test_1_zone_cols_equal_base_plus_extras` 的 Excel 分支
          —— ★那裡是【逐欄逐序完全相等】,★同時擋多一欄、少一欄、順序跑掉。
        """
        ex = excel_zones()
        zones = all_zones()
        self.assertGreater(len(zones), 0, 'CSV 一個分區都讀不到 ⇒ 先驗量測工具(D6)')

        # ★★第三類是【水蜘蛛】,★它是【已裁定】的一類,不是漏網的:
        #   F-125 之二(中樞 2026-08-05)+ ORDERS_20260818_1600 S2(Jim 逐字
        #   「『水蜘蛛』不是分區 → 系統若有獨立分區,★移除」)
        #   ⇒ ★★裁定的形狀是【移出分區清單、但那 515 列照樣顯示】,
        #     ★∴ 它★不在 `ie_zones_for()` 的清單裡,★而 `get_zone_cols()` 仍回兩欄。
        #   ★★C-835:原本叫的是 `ie_zones_with_source()`(回兩格),★它依 21-3 R-4
        #     併回 `ie_zones_for()` 只回清單 ⇒ ★這裡跟著改,★斷言的實質一個字沒動。
        #   ★這裡★不是「跳過它」,★是【把那個裁定寫成斷言】—— 形狀變了就紅。
        for seg in sorted({k[0] for k in zones}):
            listed = db.ie_zones_for(seg)
            self.assertNotIn(db.WATER_SPIDER, listed,
                             f'{seg}:水蜘蛛又跑回分區清單(F-125 之二 / S2 明文移除)')
        # ★★C-671 實得(★據實記,★不照註解抄):`database.py` L2500 那段註解寫著
        #   「`get_zone_cols()` 仍回 ['process_name','actual_operators']」,
        #   ★而實跑回的是 ★三欄:['process_name','theory_operators','actual_operators']
        #   ⇒ ★★註解過期(★不是系統壞掉:理論人數也是【人數】,F-105 那句是「只有人數、無標時」)。
        #   ★∴ 這裡斷言的是【裁定的實質】,★不是那份過期註解抄來的欄清單:
        ws_cols = db.get_zone_cols('cutting', db.WATER_SPIDER) or []
        self.assertIn('process_name', ws_cols, '水蜘蛛連工序名都沒有 ⇒ 那 515 列會空掉')
        self.assertIn('actual_operators', ws_cols, '水蜘蛛少了實際人數(F-105:它只有人數)')
        self.assertEqual([c for c in ws_cols if 'standard_time' in c or 'normal_time' in c], [],
                         '水蜘蛛出現標時欄(F-105 明文:只有人數、★無標時)')

        unaccounted = sorted(k for k in zones
                             if k not in ex and db._zone_cols_base(*k) is not None
                             and k[1] != db.WATER_SPIDER
                             and k not in db.ZONE_EXTRA_COLS)
        self.assertEqual(unaccounted, [],
                         f'這些分區 Excel 沒定義、也沒被改名移除、也不是水蜘蛛:{unaccounted}')

    def test_2_seq_never_a_data_column(self):
        """② `seq` 出現在任何分區的欄清單就紅（序號＝即時算列序，不落資料欄）。"""
        bad = [k for k in all_zones() if 'seq' in (db.get_zone_cols(*k) or [])]
        self.assertEqual(bad, [], f'這些分區把 seq 當成資料欄：{bad}')

    def test_2_seq_not_in_extra_map(self):
        """② 連 `ZONE_EXTRA_COLS` 都不許出現 seq（擋「下一棒順手加進去」）。"""
        for key, extra in db.ZONE_EXTRA_COLS.items():
            self.assertNotIn('seq', extra, f'{key} 的附加欄含 seq')

    def test_residual_is_only_seq_or_missing_from_schema(self):
        """補完後**剩下沒補的**，每一欄都要能歸到兩個已裁定的理由之一：
        ①它是 `seq`（不落資料欄）②schema 沒有這一欄（要 ALTER TABLE，屬 Q4）。
        歸不到 → 紅，代表出現了「沒人裁定過、也沒補」的欄，那才是真缺口。
        """
        _, miss = std_split()
        sch = schema_cols()
        ex = excel_zones()
        unexplained = {}
        for key, cols in miss.items():
            if key in ex:
                continue      # ★C-671:Excel 定義過的分區,★有哪些欄由 Excel 說了算(BT-18)
            cur = db.get_zone_cols(*key)
            if cur is None:
                continue
            left = [c for c in cols
                    if c not in cur and c not in NEVER_A_DATA_COL and c in sch]
            if left:
                unexplained[key] = left
        self.assertEqual(unexplained, {}, f'這些欄沒補、也沒有已裁定的理由：{unexplained}')

    def test_frontend_col_meta_covers_every_emitted_col(self):
        """前端 `COL_META` 少一鍵 ＝ 該欄被 `if(!m) return;` **靜默丟棄**（不報錯、畫面就是沒有）。"""
        html = _read(HTML)
        block = html[html.index('const COL_META = {'):]
        block = block[:block.index('\n};')]
        meta_keys = {ln.split(':')[0].strip()
                     for ln in block.splitlines()[1:]
                     if ':' in ln and not ln.strip().startswith('//')}
    # ★★C-712（2026-08-20，N21）：`emitted` 改讀 `db.screen_cols()`，**不再讀 `get_zone_cols()`**。
    #
    #   ★★這不是「為了讓它綠而改測試」——★三選一判（Jim 的規定）先判過：
    #     · 本條斷言的**原則**沒有變，也沒有被推翻：
    #       「★每一個**送到畫面**的欄，都必須有 `COL_META` / 語言表鍵，否則被
    #        `if(!m) return;` 靜默丟棄」——★C-712 一個字都沒有放寬它。
    #     · 變的是【去哪裡拿那份「送到畫面的欄」】。★原本拿 `get_zone_cols()`，
    #       ★而那是**資料層**清單：裁斷機那 18 個 `post_*_std/_theory/_actual` 是
    #       `model_ie_process` 上的真欄，資料層要它們，★**但畫面不畫它們**——
    #       規格 `M1_IE/10_SPEC.md` §2-2 第一句逐字：「結構 B ＝ **14 基本欄 ＋ post 欄群**」，
    #       ★post 欄群走 `post_fields` 那條路（畫面上真的有 18 個 post 子欄，另外畫）。
    #     · ∴ 判定 = **③ 系統寫錯**（C-671 當初也判 ③）：系統把兩份清單混成一份。
    #       ★★系統那一半已由 **C-711** 修掉（payload 不再送 post_，
    #         裁斷機分區標題列 colspan **48 → 30**、分區小計偏移 **484/462px → 0/0**，
    #         thead 那 39 個 th 前後逐項相同 = 一欄都沒少）。
    #       ★★本條剩下的是【測試量錯了對象】——★量的是資料層那一份。
    #   ★為什麼是 `db.screen_cols()` 而不是在這裡自己濾掉 `post_`：
    #     ★那會是**第二份清單**，而 `database.py` 自己的註解記過這個病
    #     （手抄清單一定過期 → 「畫面填得進去、存檔沒收到」）。
    #     ∴ payload 與本檔**呼叫同一支函式**，同一個界線只有一個定義。
    #   ★★仍未做（據實記，不假裝做完）：沒有加「畫面欄不得出現任何 `post_*`」那條新斷言——
    #     那是**新增紅向**，工單沒寫的不加（Jim 的規定）。★已記在任務清單 N21。
        emitted = set()
        for key in all_zones():
            emitted.update(db.screen_cols(*key) or [])
        self.assertEqual(sorted(emitted - meta_keys), [],
                         'COL_META 缺鍵 → 畫面會靜默少欄')

    def test_i18n_has_title_for_every_emitted_col(self):
        """語言表少一鍵 → 表頭渲染成 `⟪col.xxx⟫`（`colTitle()` 的缺鍵形狀）。"""
        js = _read(I18N)
        # ★C-712（N21）：同上一條——`emitted` ＝ **送到畫面**的那一份（`screen_cols`），
        #   不是資料層那一份（`get_zone_cols`）。理由與三選一判逐字寫在上一條。
        emitted = set()
        for key in all_zones():
            emitted.update(db.screen_cols(*key) or [])
        self.assertEqual(sorted(c for c in emitted if f"'col.{c}'" not in js), [],
                         '語言表缺鍵 → 表頭會變問號')


if __name__ == '__main__':
    unittest.main(verbosity=2)
