# -*- coding: utf-8 -*-
r"""INDEX.md 守衛：資料中心的唯一入口不得與實際上架的檔脫節（Jim 2026-08-10）。

★為什麼要守：`INDEX.md` 是新視窗第一個讀的檔。它一旦與 `MIRRORED` 脫節，
  兩種壞法都是**安靜的**：
    ① 列了一個沒上架的檔 → 新視窗拿到 **404**，然後不知道該不該重試
    ② 上架了卻沒列 → 那份檔等於不存在，沒有人會去讀它
  兩種都不會有任何錯誤訊息，所以只能靠機械比對。

★**不得寫成資料夾網址**：`raw.githubusercontent.com` 不供目錄列表，
  給資料夾網址一律 404（本輪實得）。本檔驗每一條網址都指到具體檔名。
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
    out.update(re.findall(r'`([^`]+\.(?:%s))`' % '|'.join(re.escape(e) for e in exts), txt))
    return out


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

    def test_every_url_points_at_a_mirrored_file(self):
        """③ INDEX 列的每一條網址，都必須是真的上架的檔（否則新視窗拿到 404）。"""
        have = mirrored_names()
        bad = []
        for u in index_urls():
            name = _name_of(u)
            if name and name not in have:
                bad.append(name)
        self.assertEqual(sorted(set(bad)), [], f'INDEX 列了沒上架的檔：{sorted(set(bad))}')

    def test_every_mirrored_file_is_mentioned(self):
        """④ 反向：上架了卻沒在 INDEX 提到 ＝ 那份檔等於不存在。"""
        mentioned = index_named_files()
        missing = sorted(n for n in mirrored_names() if n not in mentioned)
        self.assertEqual(missing, [], f'這些檔上架了但 INDEX 沒提：{missing}')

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
