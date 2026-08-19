# -*- coding: utf-8 -*-
r"""INDEX.md 守衛：資料中心的唯一入口不得與實際上架的檔脫節（Jim 2026-08-10）。

★為什麼要守：`INDEX.md` 是新視窗第一個讀的檔。它一旦與 `MIRRORED` 脫節，
  兩種壞法都是**安靜的**：
    ① 列了一個沒上架的檔 → 新視窗拿到 **404**，然後不知道該不該重試
    ② 上架了卻沒列 → 那份檔等於不存在，沒有人會去讀它
  兩種都不會有任何錯誤訊息，所以只能靠機械比對。

★**不得寫成資料夾網址**：`raw.githubusercontent.com` 不供目錄列表，
  給資料夾網址一律 404（本輪實得）。本檔驗每一條網址都指到具體檔名。

★★【C-709 現況註記 · 2026-08-20】—— ★本檔守的東西【沒有人再寫了】,★據實寫在這裡:

  ★機械實得(★不是判斷):
    · 寫 `00_HANDOFF\STATUS.md` 與 `IE_進度總表.md` 的是工作排程器 `SMARTPN_ORDERS_POLL`
      ⇒ ★★它現在是 **Disabled**;`LastRunTime` = **2026-08-19 09:24:01**,
        ★而 `STATUS.md` mtime = **2026-08-19 09:24:03**(★差 2 秒)⇒ ★那就是它寫的最後一筆。
    · 其餘幾份凍更久:`INDEX.md` **2026-08-11 11:00**、`IE_任務列表.md` / `QUEUE_48H.md` **2026-08-10**。
    · 舊排程 `SMARTPN_AUTO_RUN` / `AUTO_RESUME` / `ORDERS_POLL` / `QUEUE_RESUME` ★四支全部 **Disabled**;
      ★還在跑的只有 `SMARTPN_KEEPER`(★那是 C-687 為【測試站看門狗】新建的,★與本管線無關)。
    · 推到 `github.com/Jimforsmartpn/smartpn-status` 那一段★已由 **C-708** 標為退役
      (GitHub 帳號停權;見 DC\1_規格\08_環境與已知限制.md 一之二 與 **7-3 退役登記**)。
    · 工單與看板已改到 `DC\`(`DC\3_過程\工單\ORDERS_*.md` / `DC\00_看板.md` / `DC\3_過程\任務清單_*.md`)。

  ★★∴ ★本檔剩下的那幾條★是【真的綠】—— ★它們真的在比對、真的會紅 ——
     ★★但它們比對的是【一份沒有人再寫的快照跟自己一致】。
     ⇒ ★★★看到全綠★不代表那套管線活著;★要判「管線活著沒有」★看上面那個排程狀態,★不要看本檔。

  ★★為什麼【不刪】(C-709 決定,★依據任務清單 N20 第 ③ 條):
     ① ★它們沒有紅 ⇒ ★不是 C-708 治的那個病(★永遠紅會被當背景噪音關掉)
     ② ★刪掉會【真的少掉覆蓋】,★而且 `00_HANDOFF\` 哪天若復活★沒有人會發現守衛不見了
     ③ ★地基 7-2 ② 寫死:★測試總數變少必須是看得見的一筆 ⇒ ★沒有理由就不動它
  ★★∴ ★這裡只加【說明】,★★沒有刪任何一條、沒有改任何一條斷言、沒有加任何一條新測試。

  ★本檔讀的是:`00_HANDOFF\INDEX.md`(★mtime 凍在 2026-08-11)與 `tools\status_push.py` 的
    MIRRORED / MIRRORED_PENDING 清單 —— ★★全部是本機檔,★不碰網路。
  ★本檔 7 條:★3 條已由 **C-708** 標退役、★4 條仍在跑。
"""
import os
import re
import sys
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ★2026-08-11 改建：權威的 `INDEX.md` 在**資料中心**（＝ status repo 的工作樹），
#   不再是 `00_HANDOFF/` 的副本。副本存在的唯一理由是離線備查，
#   拿副本來驗會驗到一份沒人在用的檔（而且不會有紅）。
DATACENTER = r'D:\smartpn-datacenter'
INDEX = os.path.join(DATACENTER, 'INDEX.md')
if not os.path.isfile(INDEX):      # 其他機器沒有資料中心 → 退回工作 repo 的副本
    INDEX = os.path.join(ROOT, '00_HANDOFF', 'INDEX.md')
PUSH = os.path.join(ROOT, 'tools', 'status_push.py')
BASE = 'https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/'

# 開場必讀的五份（Jim 指定的固定五行）
MUST = ('STATUS.md', 'QUEUE_48H.md', '00_FOUNDATION_LOCK.md',
        'IE_標準格式.csv', 'INDEX.md')


def read(p):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def mirrored_names():
    """從 `status_push.py` 讀 MIRRORED —— 不手抄，抄了就會腐爛。"""
    sys.path.insert(0, os.path.join(ROOT, 'tools'))
    import importlib.util
    spec = importlib.util.spec_from_file_location('sp_for_index', PUSH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return set(m.MIRRORED) | {'STATUS.md', 'INDEX.md'}


_TRAIL = '`)。，,、；;：:*_ '


def _name_of(url):
    """從網址取檔名。★要把結尾的標點與反引號剝掉 ——
    Markdown 行尾常跟著 `` ` ``／`)`／全形逗號，不剝就會拿到一個
    不存在的「檔名」而判紅（本檔第一版實得：抓到一個單獨的反引號）。"""
    return urllib.parse.unquote(url.rsplit('/', 1)[-1]).rstrip(_TRAIL)


def index_urls():
    return [u.rstrip(_TRAIL)
            for u in re.findall(r'https://raw\.githubusercontent\.com/\S+', read(INDEX))]


def index_named_files():
    """INDEX 裡提到的檔名（網址裡的 ＋ 反引號列的）。

    ★副檔名清單**由 `MIRRORED` 當場算出，不手寫**（R25 產生式）。
      原本寫死 `(md|csv|json)`，而 `MIRRORED` 裡有 `PROTO_IE編輯頁.html` ⇒
      該檔**明明就寫在 INDEX 裡**卻被判成「上架了但沒提」——**假紅**。
      假紅比沒有斷言更糟：它會逼人去把斷言關掉（CLAUDE.md 第三坑）。
      改成從 `MIRRORED` 推導之後，日後再上架任何新副檔名都不會重演；
      ★注意這是**放寬比對面、不是放寬判準**：要求「每個上架的檔都要被提到」
      一字未動，只是讓「被提到」認得出 .html 這種寫法。
    """
    txt = read(INDEX)
    out = set()
    for u in index_urls():
        name = urllib.parse.unquote(u.rsplit('/', 1)[-1]).rstrip(')。，,')
        out.add(name)
    exts = sorted({n.rsplit('.', 1)[-1].lower() for n in mirrored_names() if '.' in n})
    for raw in re.findall(r'`([^`]+\.(?:%s))`' % '|'.join(re.escape(e) for e in exts), txt):
        # ★反引號裡也可能是**URL 編碼過的**檔名（本檔正文就示範了一個，用來說明
        #   中文檔名貼進某些工具會被截斷）。不 unquote 的話會多出一個
        #   `IE_%E6%A8%99...csv` 這種根本不存在的「檔名」——實得，且它讓
        #   「提到幾個檔」這個數字憑空多 1（Jim 裁定二的守衛就是數這個數）。
        out.add(urllib.parse.unquote(raw))
    return out


_ABSENT_RE = re.compile(r'<!--\s*NOT_IN_DATACENTER:\s*(.*?)\s*-->', re.S)


def declared_absent():
    """INDEX 自己宣告「本檔會提到、但不在本 repo」的檔名。

    ★為什麼要有這個宣告，而不是讓守衛去猜：正文一定會提到已移除的檔
      （說明為什麼移除）或住在別處的檔。守衛沒有辦法從語意分辨
      「這是上架清單」與「這是在講一件事」——**能猜的守衛就是會猜錯的守衛**。
      改成 INDEX 明文宣告：要提就要登記，登記本身就是一次覆核。
    """
    m = _ABSENT_RE.search(read(INDEX))
    if not m:
        return set()
    return {s.strip() for s in m.group(1).split(',') if s.strip()}


class TestIndexMatchesMirrored(unittest.TestCase):

    def test_must_read_five_are_present(self):
        """① Jim 指定的五份開場必讀，每一份都要有一條完整網址。"""
        urls = ' '.join(index_urls())
        for n in MUST:
            enc = urllib.parse.quote(n)
            self.assertTrue(n in urls or enc in urls, f'INDEX 缺 {n} 的網址')

    def test_no_directory_urls(self):
        """② ★不得出現資料夾網址（raw 不供目錄列表 → 404）。"""
        bad = [u for u in index_urls()
               if u.rstrip('/').rsplit('/', 1)[-1].lower() in ('main', 'smartpn-status')
               or u.endswith('/')]
        self.assertEqual(bad, [], f'這些是資料夾網址，會 404：{bad}')

    @unittest.skip('★C-708 退役:00_HANDOFF 對外發布管線已退役(GitHub 帳號停權;08_環境與已知限制 一之二);登記在 7-3 退役登記表 / 任務清單 N17')
    def test_every_url_points_at_a_mirrored_file(self):
        """③ INDEX 列的每一條網址，都必須是真的上架的檔（否則新視窗拿到 404）。"""
        have = mirrored_names()
        bad = []
        for u in index_urls():
            name = _name_of(u)
            if name and name not in have:
                bad.append(name)
        self.assertEqual(sorted(set(bad)), [], f'INDEX 列了沒上架的檔：{sorted(set(bad))}')

    @unittest.skip('★C-708 退役:00_HANDOFF 對外發布管線已退役(GitHub 帳號停權;08_環境與已知限制 一之二);登記在 7-3 退役登記表 / 任務清單 N17')
    def test_every_mirrored_file_is_mentioned(self):
        """④ 反向：上架了卻沒在 INDEX 提到 ＝ 那份檔等於不存在。"""
        mentioned = index_named_files()
        missing = sorted(n for n in mirrored_names() if n not in mentioned)
        self.assertEqual(missing, [], f'這些檔上架了但 INDEX 沒提：{missing}')

    @unittest.skip('★C-708 退役:00_HANDOFF 對外發布管線已退役(GitHub 帳號停權;08_環境與已知限制 一之二);登記在 7-3 退役登記表 / 任務清單 N17')
    def test_index_count_equals_datacenter_count(self):
        """⑤ ★Jim 2026-08-11 裁定二：**INDEX 提到的檔數 ＝ 資料中心實際檔數**，不等則紅。

        ★為什麼在③④之外還要這條**數字**的：改建後 `MIRRORED` 由 `git ls-tree`
          當場產生 ⇒ **任何人直推一個檔，它就自動進 MIRRORED**。
          ③④ 是集合關係，能告訴你「哪一個沒對上」；這一條是一個數字，
          能在**還沒去比對之前**就告訴你「差了幾份」——
          而人是會先看數字再決定要不要查的。
        ★正文刻意提到的「不在本 repo」的檔，由 INDEX 的
          `<!-- NOT_IN_DATACENTER: ... -->` 明文宣告後扣除（見 `declared_absent`）。
        """
        named = index_named_files() - declared_absent()
        have = mirrored_names()
        extra = sorted(named - have)
        missing = sorted(have - named)
        self.assertEqual(
            len(named), len(have),
            'INDEX 提到 %d 個檔、資料中心實際 %d 個。\n'
            '  INDEX 提到但不在資料中心（會 404）：%s\n'
            '  在資料中心但 INDEX 沒提（等於不存在）：%s\n'
            '  ★若是刻意提及，加進 INDEX 的 <!-- NOT_IN_DATACENTER: ... --> 那一行。'
            % (len(named), len(have), extra, missing))

    def test_declared_absent_really_is_absent(self):
        """⑥ 反向守衛：宣告成「不在本 repo」的檔，**必須真的不在**。

        ★不然這行宣告就成了萬用豁免：把一個確實上架的檔寫進去，
          ⑤ 就會少數一個而永遠綠 —— 那正是 R24／R26「能自行判斷例外的檢查
          等於沒有檢查」的同型。宣告只能用來**扣除不存在的**，不能用來消音。
        """
        have = mirrored_names()
        wrong = sorted(n for n in declared_absent() if n in have)
        self.assertEqual(wrong, [],
                         f'這些檔被宣告成「不在資料中心」，但它們確實在：{wrong}')

    def test_index_carries_no_stale_column_count(self):
        """⑤ INDEX 不得寫死欄數（F-158 同理）。

        原稿寫「272 欄基準」—— Q6 之後實得 251 列，說明文字過期時
        **沒有任何測試會發現**，只有人照著它去對數才會發現，那時已經晚了。
        """
        txt = read(INDEX)
        bad = [ln.strip() for ln in txt.split('\n')
               if re.search(r'\d+\s*欄基準|基準\s*\d+\s*欄', ln)
               and '不寫欄數' not in ln and '原文寫的是' not in ln]
        self.assertEqual(bad, [], f'INDEX 寫死了欄數：{bad}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
