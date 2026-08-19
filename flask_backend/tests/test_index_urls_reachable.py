# -*- coding: utf-8 -*-
r"""INDEX 可達性守衛：**清單上的每一條真的拿得到**（Jim 2026-08-10）。

★判準升級的理由（Jim 原話）：
  `test_index_matches_mirrored` 驗的是「INDEX 清單 == MIRRORED 清單」。
  兩份清單一致**只證明兩份文件同步，不證明讀的人拿得到東西** ——
  檔案沒推上去、推壞了、檔名編碼錯，三種情況下那條照樣綠。
  ∴ 本檔真的去抓，斷言 HTTP 200。

★中文檔名**一律先 URL 編碼再抓**：未編碼會拿到 404，而那是**假紅** ——
  它會讓人去查「檔案是不是沒推上去」，實際上檔在、只是網址寫錯。
  這一條本身就是本專案踩過的形狀（`IE_標準格式.csv` 的網址）。

★**待交付段不抓**，但不是放它一馬：
  INDEX 有一段「已宣告、尚未交進來」，明說**還沒有網址、別去抓**。
  對它抓一定 404 → 這條會永遠紅 → 幾天後就被當成背景噪音關掉，
  而那正是紅向最常見的死法。
  ∴ 待交付段跳過，**但另外斷言**：出現在那一段的檔必須真的在 `MIRRORED_PENDING` 裡
  （不得在 `MIRRORED`）。否則有人只要把壞掉的檔搬進那一段就能躲過本檔。

★網路不通與檔案 404 **分開報**：先抓一個已知一定在的檔當探針，
  探針失敗 ＝ 環境問題（fail-closed 但訊息指得出是網路），
  探針成功而某檔 404 ＝ 那個檔真的不在。
  混在一起報會讓「網路斷了」看起來像「十八個檔全掉了」。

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

  ★本檔 4 條:★`test_0_probe` 已由 **C-708** 標退役;
    ★★但★探針本身★還在跑 —— 它在 `setUpClass` 裡(`fetch(PROBE)`),★不是在那條測試裡
    ⇒ ★`cls.online` 照常算得出來 ⇒ ★`test_every_listed_file_returns_200` 與
      `test_chinese_names_need_encoding` ★照常 `skipTest('網路探針已紅')`(★`-rs` 每輪印得出來)。
    ★★∴ ★退役那一條★沒有把那 2 條變成【假綠】,★它們仍然是【明說跳過】。
  ★`test_pending_section_is_really_pending` ★不碰網路,★仍在跑。
"""
import os
import re
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
INDEX = os.path.join(ROOT, '00_HANDOFF', 'INDEX.md')
PUSH = os.path.join(ROOT, 'tools', 'status_push.py')
BASE = 'https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/'
HDRS = {'User-Agent': 'index-reachability-guard', 'Cache-Control': 'no-cache'}
PROBE = 'STATUS.md'                     # 一定在的檔，當網路探針
PENDING_HEADING = '已宣告、尚未交進來'
_TRAIL = '`)。，,、；;：:*_ '


def read(p):
    with open(p, 'rb') as f:
        return f.read().decode('utf-8', 'replace')


def _push_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location('sp_for_reach', PUSH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _split_sections(txt):
    """回 (可用區文字, 待交付區文字)。待交付區 ＝ 那個標題之後的全部。"""
    i = txt.find(PENDING_HEADING)
    return (txt, '') if i < 0 else (txt[:i], txt[i:])


def _names_in(txt):
    """一段文字裡提到的檔名：網址結尾的 ＋ 反引號括起來的 .md/.csv。

    ★取出來一律 `unquote` 一次再回：INDEX 裡有一行是**在解釋 URL 編碼**——
      「`IE_%E6%A8%99…csv` 是 `IE_標準格式.csv` 的 URL 編碼」——
      那個反引號片段會被當成檔名抓走，`fetch()` 再 `quote` 一次就變成
      **二次編碼**，實得 404。第一版就是這樣自己製造了一條假紅。
      假紅比沒有測試更糟：它會讓人去查「檔案是不是掉了」，而檔案好好的。
    """
    out = set()
    for u in re.findall(r'https://raw\.githubusercontent\.com/\S+', txt):
        out.add(u.rstrip(_TRAIL).rsplit('/', 1)[-1])
    out.update(re.findall(r'`([^`]+\.(?:md|csv|json))`', txt))
    return {urllib.parse.unquote(n).rstrip(_TRAIL) for n in out if n}


def fetch(name):
    """★一律先 URL 編碼再抓。回 (status, err)。"""
    url = BASE + urllib.parse.quote(name)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HDRS), timeout=30) as r:
            return r.status, None
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception as e:                      # 連不上、逾時、DNS…
        return None, f'{type(e).__name__}: {e}'


class TestIndexUrlsReachable(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        st, err = fetch(PROBE)
        cls.online = (st == 200)
        cls.probe_err = err or f'HTTP {st}'

    @unittest.skip('★C-708 退役:00_HANDOFF 對外發布管線已退役(GitHub 帳號停權;08_環境與已知限制 一之二);登記在 7-3 退役登記表 / 任務清單 N17')
    def test_0_probe(self):
        """★網路探針：抓一個一定在的檔。它失敗 ＝ 環境問題，不是清單問題。"""
        self.assertTrue(self.online,
                        f'網路探針失敗（{PROBE}）：{self.probe_err} —— '
                        f'這是環境問題，下面那幾條的紅不代表檔案掉了')

    def test_every_listed_file_returns_200(self):
        """★INDEX「可用區」提到的每一個檔，逐條實抓，必須 HTTP 200。"""
        if not self.online:
            self.skipTest('網路探針已紅，跳過以免報出一整排假紅')
        avail, _ = _split_sections(read(INDEX))
        names = sorted(_names_in(avail))
        self.assertTrue(names, 'INDEX 可用區一個檔都沒列 —— 那本身就是問題')
        bad = []
        for n in names:
            st, err = fetch(n)
            if st != 200:
                bad.append(f'{n} → {err or ("HTTP " + str(st))}')
        self.assertEqual(bad, [], '這些檔在 INDEX 上列著但抓不到：' + '；'.join(bad))

    def test_chinese_names_need_encoding(self):
        """★中文檔名**未編碼**時本來就會 404 —— 證明「先編碼」不是可有可無。

        這條同時是上一條的前提說明：若哪天 raw 開始接受未編碼的中文，
        本條會轉綠，那時上一條的「一律先編碼」就可以放寬（而不是憑感覺放寬）。
        """
        if not self.online:
            self.skipTest('網路探針已紅')
        zh = [n for n in _names_in(_split_sections(read(INDEX))[0])
              if any(ord(c) > 127 for c in n)]
        if not zh:
            self.skipTest('可用區沒有中文檔名')
        n = zh[0]
        st_enc, _ = fetch(n)
        try:
            with urllib.request.urlopen(
                    urllib.request.Request(BASE + n, headers=HDRS), timeout=30) as r:
                st_raw = r.status
        except urllib.error.HTTPError as e:
            st_raw = e.code
        except Exception:
            self.skipTest('未編碼那次連線層就失敗，無法比較')
        self.assertEqual(st_enc, 200, f'{n} 編碼後仍抓不到')
        self.assertNotEqual(st_raw, 200,
                            f'{n} 未編碼竟然也通了 —— 「一律先編碼」那條可以放寬了')

    def test_pending_section_is_really_pending(self):
        """★待交付段不抓，但那一段只准放**真的還沒交**的檔。

        少了這條，任何人只要把一個壞掉的檔搬進待交付段，就能躲過上面那條。
        """
        _, pending = _split_sections(read(INDEX))
        if not pending:
            self.skipTest('INDEX 目前沒有待交付段')
        m = _push_module()
        # ★只認**表格列**裡的檔名，不認說明文字。
        #   說明段常常要提到「某某檔交進來之後就該從本段移走」——
        #   那是在講歷史，不是在宣告它還沒交。第一版把整段的反引號名字都算進去，
        #   於是「解釋這條規則」本身就會讓這條規則轉紅（實得踩過）。
        rows = '\n'.join(ln for ln in pending.split('\n')
                         if ln.lstrip().startswith('|') and '---' not in ln)
        for n in sorted(_names_in(rows)):
            if n.endswith('.py') or n == 'INDEX.md':
                continue
            self.assertIn(n, m.MIRRORED_PENDING,
                          f'{n} 放在待交付段，卻不在 MIRRORED_PENDING 裡')
            self.assertNotIn(n, m.MIRRORED,
                             f'{n} 已在 MIRRORED（＝該上架了），不該還躺在待交付段')


if __name__ == '__main__':
    unittest.main(verbosity=2)
