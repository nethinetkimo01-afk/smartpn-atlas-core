# -*- coding: utf-8 -*-
"""_credcheck.py — 129 雙擊包的「憑證自檢」（★2026-07-24 根治後：只查**日後自動更新**的鑰匙）。

★重大變更（中樞紅字令 2026-07-24）：本模組**不再阻擋安裝**。
  - 安裝的碼本體已在包內（`tree/` 程式樹逐檔,無 git 歷史）→ 零網路、零登入、零憑證即可裝。
  - `probe()` 仍用來偵測「日後 D-48 夜更需要的鑰匙在不在」，供 `_pack_main` 記綠/記警告。
  - ★下面的 `*_card()` 補救卡**已作廢、不再被印**：129 現場實戰證實那些卡叫人「移除憑證重跑」
    在非互動情境下**永遠不會彈登入視窗**，指引無效、白費 Jim 力氣（中樞令第 3 點）。保留函式
    僅供追溯，`_pack_main` 不再呼叫；任何對人指引一律走 OPERATIONS_129.md（已重寫）。


★為什麼要有這一步（實得，不是假設）：
  129 的 repo 是私有的，git 取新版要 GitHub 憑證（GCM 存在**每個使用者自己的**認證管理員裡）。
  沒有鑰匙時，舊行為是「跑到第 5 步 fetch 才失敗 → 觸發回滾 → 螢幕上一長串紅字」。
  對現場的人來說那看起來像「這包壞了」，而真相是「這台缺一把鑰匙、三十秒就能補」。
  **錯的診斷比沒有診斷更貴**（HUB_PROTOCOL R6／D-37 的同一個道理）：
  → 缺鑰匙要在**還沒動任何東西**的時候講清楚，並且直接把補法印在螢幕上。

★三個原則（缺一即失去意義）：
  1. **零動作**：本模組只跑 `git ls-remote`（唯讀、不寫工作樹、不碰 DB、不碰服務）。
  2. **零彈窗**：沿用 `release_gate._git` 的非互動慣例（GIT_TERMINAL_PROMPT=0 +
     credential.interactive=false + guiPrompt=false + GCM_INTERACTIVE=Never）。
     ★**保留** credential.helper（不清空）——129 上 GCM 已存的憑證要取得到，那才是「有鑰匙」的定義。
  3. **分得出「沒鑰匙」與「連不上」**：兩者的補法完全不同（一個是登入一次，一個是查網路），
     合成一句「更新失敗」會讓現場往錯的方向查。

回傳狀態（機械分類，不靠人判斷）：
  'ok'          ls-remote rc=0 —— 鑰匙在、遠端讀得到
  'no_cred'     取不到憑證（GCM 沒存／已失效／被清掉）→ 印「30 秒補法」卡
  'unreachable' 網路/DNS/連線問題（不是鑰匙問題）
  'no_git'      這台沒有 git
"""
import os
import re
import subprocess
import time

# ── 分類樣式（先判「鑰匙」再判「網路」；順序有意義，見下方註解）─────────────────
# ★順序：認證訊息裡常常同時帶著 'unable to access'（git 的外層訊息），
#   先比網路樣式會把「沒鑰匙」誤判成「連不上」→ 現場會去查一個沒壞的網路。
_NO_CRED = (
    'could not read username',            # terminal prompts disabled 時的典型訊息
    'could not read password',
    'terminal prompts disabled',
    'authentication failed',
    'unable to get password',
    'no anonymous write access',
    'invalid username or password',
    'repository not found',               # 私有 repo 未授權時 GitHub 一律回這句（不是「不存在」）
    'credential helper',
    'gcm_interactive',
)
_UNREACHABLE = (
    'could not resolve host',
    'failed to connect',
    'connection timed out',
    'connection refused',
    'operation timed out',
    'network is unreachable',
    'ssl certificate problem',
    'proxy',
    'unable to access',                   # 排在最後：上面的認證樣式都沒中才算網路
)


def _env():
    """非互動 git 環境（同 release_gate._git 的慣例；**不清空 credential.helper**）。"""
    e = dict(os.environ)
    e.setdefault('GIT_TERMINAL_PROMPT', '0')
    e.setdefault('GCM_INTERACTIVE', 'Never')
    e.setdefault('GIT_ADVICE', '0')
    return e


def probe(remote_url, branch='release', timeout=90, cwd=None):
    """唯讀探一次遠端。回傳 (state, detail, secs)。**不寫任何東西。**

    ★用 `ls-remote --heads <url> <branch>` 而不是 `fetch`：
      fetch 會寫進 .git（objects/FETCH_HEAD）——那已經是「動東西」了，而本步的合約是零動作。
    """
    cmd = ['git', '-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false',
           'ls-remote', '--heads', remote_url]
    if branch:
        cmd.append(branch)
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8',
                           errors='replace', timeout=timeout, env=_env())
    except FileNotFoundError:
        return 'no_git', '這台的 PATH 上沒有 git', round(time.time() - t0, 1)
    except subprocess.TimeoutExpired:
        # 逾時本身就是證據：非互動旗標下 git 不該掛住。掛住 ＝ 有東西在等人（彈窗/代理）。
        return 'unreachable', 'git ls-remote 逾時 %ss（非互動旗標下不該掛住）' % timeout, \
               round(time.time() - t0, 1)
    secs = round(time.time() - t0, 1)
    out = ((p.stdout or '') + '\n' + (p.stderr or '')).strip()
    low = out.lower()
    if p.returncode == 0:
        n = len([ln for ln in (p.stdout or '').splitlines() if ln.strip()])
        return 'ok', 'ls-remote rc=0，讀到 %d 個 %s ref（%.1fs）' % (n, branch or 'heads', secs), secs
    for pat in _NO_CRED:
        if pat in low:
            return 'no_cred', 'rc=%s：%s' % (p.returncode, _tail(out)), secs
    for pat in _UNREACHABLE:
        if pat in low:
            return 'unreachable', 'rc=%s：%s' % (p.returncode, _tail(out)), secs
    # 分不出來就**不要猜**（R22：無法歸因的才是要查的異常，且必須寫成「未明」）。
    return 'unreachable', 'rc=%s（訊息不在已知樣式內，據實原樣附上）：%s' % (p.returncode, _tail(out)), secs


def _tail(s, n=220):
    s = re.sub(r'\s+', ' ', s).strip()
    return s[-n:]


# ── 一頁繁中「30 秒補法」卡（缺鑰匙時整頁印出來；現場照著做一次就好）────────────
CARD_WIDTH = 74


def credential_card(remote_url, detail=''):
    """回傳整張卡的字串（呼叫端用 _emit 逐行印，才會同時進記錄檔）。"""
    line = '=' * CARD_WIDTH
    return '\n'.join([
        '',
        line,
        '  [X] 這台電腦目前「沒有鑰匙」——取不到 GitHub 憑證，所以拿不到新版程式。',
        line,
        '',
        '  ★ 先講最重要的一句：**什麼都還沒有動。**',
        '     程式碼、資料庫、正在跑的系統，全部維持原樣。現在可以照常使用。',
        '',
        '  ── 30 秒補法（照做一次，以後不用再做）────────────────────────────',
        '',
        '   1. 按「開始」→ 直接打  cmd  → 開啟「命令提示字元」',
        '',
        '   2. 把下面這一行整行複製貼上，按 Enter：',
        '',
        '         git ls-remote %s' % remote_url,
        '',
        '   3. 螢幕會跳出 GitHub 登入視窗 → 用公司的 GitHub 帳號登入（只要這一次）',
        '',
        '   4. 看到一串像 refs/heads/release 的文字 ＝ 鑰匙已經存好了',
        '',
        '   5. 回到桌面，對  deploy_129.bat  再按兩下 —— 這次就會一路跑完',
        '',
        '  ── 如果第 3 步沒有跳出登入視窗 ─────────────────────────────────',
        '',
        '   按「開始」→ 打「認證管理員」→ 開啟 →「Windows 認證」',
        '   → 找到  git:https://github.com  → 按「移除」→ 回到第 1 步再做一次',
        '',
        '  ── 請不要做的事 ───────────────────────────────────────────────',
        '',
        '   ✗ 不要重複按 deploy_129.bat（沒有鑰匙以前，按幾次都是同一句話）',
        '   ✗ 不要自己去改任何設定檔',
        '',
        '  ── 給回報用（拍照這一行就好）──────────────────────────────────',
        '',
        '   憑證自檢：no_cred　%s' % (_tail(detail, 150) or '(無詳情)'),
        '',
        line,
        '',
    ])


def unreachable_card(remote_url, detail=''):
    """連不上（不是鑰匙問題）——補法完全不同，所以是另一張卡。"""
    line = '=' * CARD_WIDTH
    return '\n'.join([
        '',
        line,
        '  [X] 這台電腦連不到 GitHub（**不是鑰匙的問題**），所以拿不到新版程式。',
        line,
        '',
        '  ★ 什麼都還沒有動。系統照常可以使用。',
        '',
        '  ── 請照做 ─────────────────────────────────────────────────────',
        '',
        '   1. 確認這台電腦可以上網（開瀏覽器看得到任何網頁）',
        '   2. 可以上網以後，回到桌面對  deploy_129.bat  再按兩下',
        '   3. 還是不行 → 拍下這個畫面回報，不要再按第三次',
        '',
        '  ── 給回報用（拍照這一行就好）──────────────────────────────────',
        '',
        '   憑證自檢：unreachable　%s' % (_tail(detail, 150) or '(無詳情)'),
        '',
        line,
        '',
    ])


def no_git_card(detail=''):
    line = '=' * CARD_WIDTH
    return '\n'.join([
        '',
        line,
        '  [X] 這台電腦找不到 git（更新機制需要它）。什麼都還沒有動。',
        line,
        '',
        '   → 請拍下這個畫面回報。這一項現場補不了，需要重裝 git。',
        '',
        '   憑證自檢：no_git　%s' % (_tail(detail, 150) or '(無詳情)'),
        line,
        '',
    ])


def card_for(state, remote_url, detail=''):
    if state == 'no_cred':
        return credential_card(remote_url, detail)
    if state == 'no_git':
        return no_git_card(detail)
    return unreachable_card(remote_url, detail)
