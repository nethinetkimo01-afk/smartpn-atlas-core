# -*- coding: utf-8 -*-
r"""ART_RE 修正的紅向實證（Jim 2026-08-11 指定：「工序名_真料號」必須命中）。

★為什麼要有這支：修完一個假陰性，最容易犯的下一個錯是**把它調成永遠命中**
  （CLAUDE.md 第三坑的鏡像）。所以本檔四個方向都測：
    ① 舊口徑漏掉、新口徑必須抓到的（真陽性）
    ② 舊口徑在①上**確實**是 0 —— 這條若轉綠，代表本次 defect 的前提是假的
    ③ 原本抓得到的不得弄丟（無回歸）
    ④ 兩個口徑都不該抓的（真陰性）—— 證明不是「調成永遠紅燈」

★★本檔內**一個真料號都不寫**（本檔第一版寫了，當場被閘門擋下，exit 1）。
  理由是 `data_leak_gate.py` 自己的鐵則：「規格/程式碼不得出現符合 ART 形狀的
  字串，示例一律寫『2碼英文+4碼數字』」。那條鐵則的用途正是
  **「不在真庫裡」不等於「不是真料號」** —— 寫死任何一個像料號的字串，
  下次真的有這個料號時就變成洩漏。
  ∴ 形狀行為用**虛構 token**（由字元組出來，原始碼裡不出現 ART 形狀的字面值）測；
  Jim 指定的**真值案例**放 repo 外 `D:\smartpn-secrets\leakgate_redproof_cases.txt`，
  由 `test_06` 載入實跑 —— 檔不在就 skip，並在訊息裡講清楚「這條沒跑到」，
  ★**不得因為 skip 就把它當綠**。

  ☆這不是「繞過閘門」而是「不製造新的待掃內容」：判準一字未鬆，
    真值仍然被實測，只是存在 repo 外 —— 與詞庫、基準庫同一個處置。
"""
import importlib.util
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'dlg_redproof', os.path.join(ROOT, 'data_leak_gate.py'))
dlg = importlib.util.module_from_spec(_spec)
# ★import 前後要保住 sys.stdout 的參照再還原（同 `tools/status_push.py` 的處置）：
#   data_leak_gate 在 import 時會對 sys.stdout.buffer 再包一層並改綁 sys.stdout；
#   舊 wrapper 一旦失去參照就被 GC，__del__ 會把**底層 buffer 關掉**。
#   在 pytest 的擷取器下這會炸成 `ValueError: I/O operation on closed file`
#   （本檔第一版實得，且症狀是「collected 0 items」——看起來像沒有測試，
#   而不是像壞掉，∴ 特別容易被當成「這支不用跑」）。
_stdout_bak, _stderr_bak = sys.stdout, sys.stderr
try:
    _spec.loader.exec_module(dlg)
finally:
    _gate_stdout = sys.stdout
    sys.stdout, sys.stderr = _stdout_bak, _stderr_bak
    if _gate_stdout is not _stdout_bak:
        try:
            _gate_stdout.detach()      # 只解除包裝，不關底層 buffer
        except Exception:
            pass

OLD_RE = re.compile(r'\b[A-Z]{2}\d{4}\b')      # 修正前的口徑，只在本檔做對照用

# ★虛構 token：**組出來的**，∴ 本檔原始碼裡不存在 ART 形狀的字面值。
#   用 Q/X 開頭是刻意的——真庫實測的料號沒有這兩個字首（詞庫 279 詞逐一確認），
#   但它仍完全符合「2碼英文+4碼數字」的形狀，∴ 測得到形狀行為。
FAKE = 'QX' + '0000'          # 原始碼裡是 'QX' + '0000'，不是一個 ART 形狀的字面值
FAKE2 = 'XQ' + '1111'
SECRETS_CASES = r'D:\smartpn-secrets\leakgate_redproof_cases.txt'


class TestArtReRedproof(unittest.TestCase):

    # ── ① 真陽性：舊口徑漏掉、新口徑必須抓到 ──────────────────────
    UNDERSCORE_CASES = None

    def setUp(self):
        # 每個案例都是「舊口徑 0 命中、新口徑必須命中」的形狀
        self.UNDERSCORE_CASES = [
            ('电脑针车_' + FAKE, FAKE, '底線前綴（本次外洩的實際形狀）'),
            ('60双_CODECHAOS27_' + FAKE + '.xlsx', FAKE, '底線前綴＋副檔名'),
            ('工序_ART_' + FAKE + '_r11', FAKE, '前後皆底線'),
            (FAKE + '_尾接中文', FAKE, '尾端接底線'),
        ]

    def test_01_new_re_catches_underscore_prefixed(self):
        """★核心：底線前綴的料號必須命中。"""
        for text, want, why in self.UNDERSCORE_CASES:
            with self.subTest(text=text):
                got = dlg.ART_RE.findall(text)
                self.assertIn(want, got, f'新口徑漏了（{why}）：{text!r} → {got}')

    def test_02_old_re_really_was_blind(self):
        """自檢：這些案例在舊口徑下**確實**是 0 命中。

        若這條轉綠（舊口徑也抓得到），代表本次修正的前提是假的，
        整個 defect 敘述都要重寫 —— 那比修錯更值得知道。
        """
        for text, want, why in self.UNDERSCORE_CASES:
            with self.subTest(text=text):
                self.assertEqual(
                    OLD_RE.findall(text), [],
                    f'舊口徑竟然抓得到 {text!r} —— 本次 defect 的前提被推翻，停下重查')

    # ── ③ 無回歸 ──────────────────────────────────────────────
    def test_03_no_regression_on_plain_forms(self):
        """修正不得弄丟原本就抓得到的形狀。"""
        for text, want in ((FAKE, FAKE),
                           ('檔3,' + FAKE + ',120', FAKE),
                           ('料號 ' + FAKE2 + ' 已停用', FAKE2)):
            with self.subTest(text=text):
                self.assertIn(want, dlg.ART_RE.findall(text))
                self.assertIn(want, OLD_RE.findall(text), '舊口徑基準線不成立')

    # ── ④ 真陰性：證明不是永遠紅燈 ────────────────────────────────
    def test_04_not_always_red(self):
        for text, why in (('ART-B2', '代號版（本次代號化後的樣子）'),
                          ('SRC-IE-01', '來源檔代號'),
                          ('AB123', '只有 3 碼數字'),
                          ('AB12345', '5 碼數字'),
                          ('XAB1234', '前面多一個字母'),
                          ('AB1234X', '後面多一個字母'),
                          ('ab1234', '小寫'),
                          ('2碼英文+4碼數字', '規格文字本身（閘門鐵則要求的寫法）')):
            with self.subTest(text=text):
                self.assertEqual(dlg.ART_RE.findall(text), [], f'誤報（假紅）：{why}')

    def test_05_deidentified_output_is_clean(self):
        """本次代號化後的三行實際內容，必須 0 命中。"""
        for line in ('stitching,電腦針車,120,檔3,电脑针车、电脑针车_ART-B2',
                     '| 版本 | 2026-08-01 建檔 | 來源:... + 起點真檔 SRC-IE-01 |',
                     '`电脑针车_ART-B2` r11 的 `I=SUM−F`。'):
            with self.subTest(line=line[:40]):
                self.assertEqual(dlg.ART_RE.findall(line), [])

    # ── ⑥ Jim 指定的真值案例（repo 外載入）────────────────────────
    def test_06_real_cases_from_secrets(self):
        """★Jim 指定：用**真實**外洩字串當紅向，必須命中。

        案例存 repo 外（同詞庫、基準庫的處置）。格式：一行一個待測字串。
        ★檔不在 → skip，且訊息明講「這一條沒跑到」——
          skip 不是綠，別把它讀成通過。
        """
        if not os.path.isfile(SECRETS_CASES):
            self.skipTest(
                '⚠️ 真值案例檔不存在：%s —— **本條未執行**，'
                '不得視為通過。建檔方式見本檔 docstring。' % SECRETS_CASES)
        with open(SECRETS_CASES, 'rb') as f:
            lines = [l.strip() for l in f.read().decode('utf-8', 'replace').split('\n')
                     if l.strip() and not l.startswith('#')]
        self.assertGreater(len(lines), 0, '真值案例檔是空的 → 等於沒測')
        for i, text in enumerate(lines, 1):
            with self.subTest(case=i):     # ★不把真值放進訊息
                self.assertTrue(
                    dlg.ART_RE.findall(text),
                    f'第 {i} 條真值案例在新口徑下仍 0 命中 —— 修正沒生效')
                self.assertEqual(
                    OLD_RE.findall(text), [],
                    f'第 {i} 條真值案例在舊口徑下就抓得到 —— 前提被推翻')


if __name__ == '__main__':
    # ── 紅向框架(工單 20261017 第十六項第 1 件)──────────────────────────────
    # ★E2 修理(2026-10-17):原本兩個紅向是「恆等式」—— 只拿本檔自抄的 OLD_RE 比,產品 ART_RE 從沒被換回舊口徑跑過。
    #   改成真的弄壞產品:讀 data_leak_gate.py 原始碼,用 RF.replace_once 把第 96 行 ART_RE 換回修正前口徑
    #   (`\b[A-Z]{2}\d{4}\b`),在記憶體裡 exec 成一份壞的閘門模組(磁碟一個位元不動),
    #   再用【產品函式 scan_text()】跑同一批案例。觀測值 = scan_text 回報的 ART 命中處數(遮蔽後只取數字,不印真值)。
    #     紅向一:底線前綴虛構 token(test_01 那批)→ 壞閘門必須 0 命中 ⇒ 被測 test_01 翻紅
    #     紅向二:repo 外真值案例(test_06 那批)→ 同上;真值檔不在 ⇒ 該紅向判「未跑」(不是有效,也不假裝)
    import io
    import types
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import redframe as RF
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    res = unittest.main(verbosity=2, exit=False).result
    ok = res.wasSuccessful()

    GOOD_LINE = "ART_RE = re.compile(r'(?<![A-Za-z0-9])[A-Z]{2}\\d{4}(?![A-Za-z0-9])')"
    BAD_LINE = "ART_RE = re.compile(r'\\b[A-Z]{2}\\d{4}\\b')"
    GATE = os.path.join(ROOT, 'data_leak_gate.py')

    def gate_module(mutate):
        src = io.open(GATE, encoding='utf-8', newline='').read()
        if mutate:
            src = RF.replace_once(src, GOOD_LINE, BAD_LINE)      # 機制層:錨點恰好一處、換了要變
        m = types.ModuleType('dlg_rf_%s' % ('bad' if mutate else 'good'))
        m.__file__ = GATE
        bak_o, bak_e = sys.stdout, sys.stderr
        try:
            exec(compile(src, GATE, 'exec'), m.__dict__)
        finally:
            gate_o = sys.stdout
            sys.stdout, sys.stderr = bak_o, bak_e
            if gate_o is not bak_o:
                try:
                    gate_o.detach()
                except Exception:
                    pass
        return m

    def art_count(m, text):
        n = 0
        for kind, sample in m.scan_text(text, []):
            if kind == 'ART料號':
                mm = re.match(r'(\d+)', sample)
                n = int(mm.group(1)) if mm else -1
        return n

    _tc = TestArtReRedproof('test_01_new_re_catches_underscore_prefixed')
    _tc.setUp()
    cases01 = [c[0] for c in _tc.UNDERSCORE_CASES]           # 與 test_01 同一批案例(單一表述)
    real = None
    if os.path.isfile(SECRETS_CASES):
        with open(SECRETS_CASES, 'rb') as f:
            real = [l.strip() for l in f.read().decode('utf-8', 'replace').split('\n')
                    if l.strip() and not l.startswith('#')]

    def rows(m):
        c01 = [art_count(m, x) for x in cases01]
        out = [('test_01_new_re_catches_underscore_prefixed', all(n >= 1 for n in c01), c01)]
        if real:
            c06 = [art_count(m, x) for x in real]
            out.append(('test_06_real_cases_from_secrets', all(n >= 1 for n in c06), c06))
        return out

    base = RF.observations(rows(gate_module(False)))
    mech, red = None, []
    try:
        red = rows(gate_module(True))
    except RF.RedInvalid as ex:
        mech = str(ex)
    V = [RF.judge('舊口徑(修正前)在底線前綴案例必為 0 命中', 'test_01_new_re_catches_underscore_prefixed', base, red, mech)]
    NOT_RUN = []
    if real:
        V.append(RF.judge('真值案例在舊口徑下 0 命中', 'test_06_real_cases_from_secrets', base, red, mech))
    else:
        NOT_RUN.append('真值案例在舊口徑下 0 命中:真值檔 %s 不在 ⇒ 未跑' % SECRETS_CASES)
    for v in V:
        print(v.line())
    for s in NOT_RUN:
        print('[未跑] ' + s)
    print('紅向框架:' + RF.summary(V))
    sys.exit(0 if (ok and all(v.counted for v in V)) else 1)
