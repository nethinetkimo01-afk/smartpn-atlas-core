# -*- coding: utf-8 -*-
r"""鏡像新鮮度守衛：**遠端那一份要跟本機這一份是同一份**（Jim 2026-08-10）。

★治的是本輪真的發生過的漏，不是假想：
  `test_index_urls_reachable` 只驗「檔在不在」（HTTP 200），**不驗「是不是最新」**。
  一份檔改了卻沒推，它照樣全綠 —— 而讀網址的人拿到的是舊內容，
  且**沒有任何跡象**告訴他那是舊的。這比 404 更難發現：404 至少會讓人停下來。

★判準用 **sha256 逐位元**，不用 bytes 數：
  兩份檔剛好一樣長但內容不同是可能的（改一個字、換一個數字），
  比大小會放過那種情況，而那正是「內容被改了」最常見的形狀。
  訊息裡**同時報 sha 前 12 碼與 bytes** —— sha 判真偽，bytes 讓人一眼看出差多少。

★`STATUS.md` 不在比對範圍：它由 `status_push.py` 在**推送當下**產生，
  本機那一份永遠是上一輪的。把它算進來會讓這支永遠紅。
  （這不是網開一面：`STATUS.md` 的新鮮度由「每完成一項就推」那條死規則保證，
   而且它每一輪都會被覆寫，舊內容不會留著騙人。）

★網路探針與內容不符**分開報**：探針失敗＝環境問題，不是檔案問題。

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

  ★本檔 3 條:★`test_0_probe` 已由 **C-708** 標退役;★探針本身仍在 `setUpClass` 裡跑
    ⇒ `test_every_mirrored_file_matches_remote` ★照常 `skipTest('網路探針已紅')`,★不是假綠。
  ★`test_skip_list_is_justified` ★不碰網路,★仍在跑。
"""
import hashlib
import os
import sys
import unittest
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H_DIR = os.path.join(ROOT, '00_HANDOFF')
PUSH = os.path.join(ROOT, 'tools', 'status_push.py')
BASE_REPO = 'https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/'
ORIGIN = 'https://github.com/Jimforsmartpn/smartpn-status.git'
HDRS = {'User-Agent': 'mirror-freshness-guard', 'Cache-Control': 'no-cache'}
PROBE = 'INDEX.md'
# 推送當下才產生的檔，本機必然落後一輪 —— 見檔頭說明。
SKIP = {'STATUS.md'}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def push_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location('sp_for_mirror', PUSH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def remote_head():
    """status repo 遠端 main 的 sha。

    ★**一律走釘 sha 的路徑，不走 `main/`**（F-176）：`main/` 有 CDN 快取，
      推完立刻跑會拿到上一版 → 本檔會報一整排「不同步」而其實同步得好好的。
      實得：`INDEX.md` CDN 4901B、釘 sha 4931B、本機 4931B —— 只有 CDN 是舊的。
      **假紅比沒有測試更糟**：它會讓人去查一個不存在的不同步。
    ★釘 sha 是 immutable 路徑，內容一旦推上去就不再變，∴ 沒有快取問題。
    """
    import subprocess
    # ★★C-679(2026-08-19 實得):★這一行★把整套測試掛死 35 分鐘 ——
    #   `git ls-remote` 對 GitHub 發出去、★帳號已停權 ⇒ ★git 停在【等憑證輸入】,
    #   ★沒有 timeout、★沒有關掉互動提示 ⇒ ★★它★永遠不會回來,
    #   ★而 pytest 停在第 20 個測試,★畫面上只看到「..F...FF.FF.F..Fss.」不動 ——
    #   ★★看起來像測試很慢,★實際上是一支子行程在等一個永遠不會有的人輸入密碼。
    #   ★實得:pid 17484 `git ls-remote https://github.com/Jimforsmartpn/smartpn-status.git`
    #         起於 12:18:51,★到 12:5x 仍活著;★pytest 主行程 CPU 只用了 1.2 秒。
    # ★★修法(★Jim 2026-08-19「不得彈登入視窗、不得問帳密」+「不碰 GitHub」):
    #   ① `GIT_TERMINAL_PROMPT=0` / `GIT_ASKPASS` / `SSH_ASKPASS` ⇒ ★要憑證就★當場失敗,不等人
    #   ② `timeout=` ⇒ ★就算閘門漏了,★也★最多卡這麼久
    #   ★★不改判準:取不到 sha 時本檔原本就會 skip / 報「取不到」,★行為一致。
    env = dict(os.environ)
    env.update({'GIT_TERMINAL_PROMPT': '0', 'GIT_ASKPASS': 'echo',
                'SSH_ASKPASS': 'echo', 'GCM_INTERACTIVE': 'never',
                'GIT_CONFIG_COUNT': '1',
                'GIT_CONFIG_KEY_0': 'credential.helper', 'GIT_CONFIG_VALUE_0': ''})
    try:
        p = subprocess.run(['git', 'ls-remote', ORIGIN, 'refs/heads/main'],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           env=env, timeout=20)
    except subprocess.TimeoutExpired:
        return None
    out = p.stdout.decode('utf-8', 'replace').split()
    return out[0] if out else None


def fetch(name, sha_ref=None):
    ref = sha_ref or 'main'
    url = BASE_REPO + ref + '/' + urllib.parse.quote(name)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=HDRS),
                                    timeout=30) as r:
            return r.status, r.read(), None
    except urllib.error.HTTPError as e:
        return e.code, b'', None
    except Exception as e:
        return None, b'', f'{type(e).__name__}: {e}'


class TestMirrorMatchesSource(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.sha_ref = remote_head()
        st, _, err = fetch(PROBE, cls.sha_ref)
        cls.online = (st == 200)
        cls.err = err or f'HTTP {st}（遠端 sha={cls.sha_ref}）'

    @unittest.skip('★C-708 退役:00_HANDOFF 對外發布管線已退役(GitHub 帳號停權;08_環境與已知限制 一之二);登記在 7-3 退役登記表 / 任務清單 N17')
    def test_0_probe(self):
        """★網路探針。它失敗＝環境問題，下面的紅不代表鏡像不同步。"""
        self.assertIsNotNone(self.sha_ref, 'git ls-remote 取不到 status repo 的 main sha')
        self.assertTrue(self.online, f'網路探針失敗（{PROBE}）：{self.err}')

    def test_every_mirrored_file_matches_remote(self):
        """★每個 MIRRORED 檔：worktree 的 sha256 == 遠端 raw 的 sha256。"""
        if not self.online:
            self.skipTest('網路探針已紅')
        m = push_module()
        bad, missing = [], []
        for n in m.MIRRORED:
            if n in SKIP:
                continue
            local_p = os.path.join(H_DIR, n)
            if not os.path.isfile(local_p):
                missing.append(n)
                continue
            with open(local_p, 'rb') as f:
                lb = f.read()
            st, rb, err = fetch(n, self.sha_ref)
            if st != 200:
                bad.append(f'{n} → 遠端 {err or ("HTTP " + str(st))}')
                continue
            if sha(lb) != sha(rb):
                bad.append(f'{n} → 本機 {sha(lb)[:12]} ({len(lb)}B) '
                           f'vs 遠端 {sha(rb)[:12]} ({len(rb)}B)')
        self.assertEqual(missing, [],
                         f'這些檔在 MIRRORED 裡但 00_HANDOFF/ 沒有：{missing}')
        self.assertEqual(bad, [], '鏡像與本機不同步：' + '；'.join(bad))

    def test_skip_list_is_justified(self):
        """★跳過清單只准放「推送當下才產生」的檔，且那些檔必須真的在 MIRRORED 裡。

        少了這條，跳過清單會變成把不想修的紅塞進去的地方。
        """
        m = push_module()
        # ★`STATUS.md` **不在 `MIRRORED`** —— 它由 `status_push` 另外複製過去。
        #   第一版斷言「跳過的必須在 MIRRORED」→ 當場假紅。
        #   正確的判準是：跳過的檔必須真的是「會被推上去、但本機必然落後」那一類，
        #   而 `STATUS.md` 是唯一一個（它在推送當下才產生）。
        self.assertNotIn('STATUS.md', m.MIRRORED,
                         'STATUS.md 竟然進了 MIRRORED —— 那它就該納入比對，跳過清單要改')
        self.assertEqual(SKIP, {'STATUS.md'},
                         f'跳過清單被擴大了：{SKIP} —— 每加一個都要在檔頭寫清楚理由')


if __name__ == '__main__':
    unittest.main(verbosity=2)
