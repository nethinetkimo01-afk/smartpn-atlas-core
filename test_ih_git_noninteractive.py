# -*- coding: utf-8 -*-
r"""test_ih_git_noninteractive.py — D-48「git 操作絕不互動」的**落實**守衛。

★本檔守的不是「規則寫過了」，是「**每一條會走網路取碼的路都真的關掉了互動**」。

**為什麼補這支（實得，2026-08-06 I-H 重跑 pack drill 時抓到）**：
  D-48 早就明訂「`GIT_TERMINAL_PROMPT=0` ＋ GCM 非互動；取不到憑證＝乾淨失敗，絕不彈窗」，
  而且 `release_gate._git`／`_credcheck.py`／`nightly_update.bat` 三處都照做了 ——
  **唯獨兩條真正會在 129 上被走到的路漏掉**：
    ① `deploy_129/_deploy_129.py::git`（雙擊安裝鏈的分支橋）
    ② `flask_backend/update_release.py::git`（更新鍵與 me129_first_update 都走它）
  後果實得：pack drill 紅向 D（移走 bundle → 只剩網路這條路）跑到 `fetch origin` 時
  起了 `git-credential-manager get`，**CPU 歸零卡了 20 分鐘**，log 停在「4. 設定 origin」。
  在 129 現場那就是雙擊後畫面停住，**等不到 `[OK]` 也等不到 `[X]`**。
  ★**掛住比失敗更糟**：失敗會回滾並留證據，掛住只留下一個沒人敢關的黑視窗。

★N-4 為什麼要跑行為對照組，靜態掃字串不夠：
  掃到 `GIT_TERMINAL_PROMPT` 這幾個字只證明「有人打過這串字」，不證明「它真的傳給了 git」——
  傳錯位置（`-c` 放在子命令後面）、env 被呼叫端覆蓋、helper 被別的 config 搶走，
  這些**每一種都會讓字串在場而行為照掛**。∴ N-4 真的對「需要憑證的 URL」發一次 fetch：
    N-4a（**前提自證／對照組**）不帶契約 → **必須掛住**（timeout 才算成立）
    N-4b（判準）      帶契約     → **必須乾淨非 0 返回**，且明顯比 N-4a 快
  只驗 N-4b 而不驗 N-4a，可能只是這台機器根本不會彈窗（＝空測，同 QUEUE_STATE 記的那個病）。

跑法：python test_ih_git_noninteractive.py
"""
import ast
import os
import re
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
# 需要憑證才拿得到的 URL（私有／不存在皆可——重點是 git 會去要憑證）
PROBE_URL = 'https://github.com/Jimforsmartpn/DOES_NOT_EXIST_pack129_probe.git'
HANG_SECS = 25          # 對照組等這麼久還沒回來 ＝ 掛住成立
CONTRACT = ('GIT_TERMINAL_PROMPT', 'GCM_INTERACTIVE',
            'credential.interactive=false', 'credential.guiPrompt=false')

R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def func_source(path, name):
    """取某個檔裡某個 top-level 函式的原始碼（**AST 定位，不用 regex 猜**）。

    ★用 AST 的理由同 R25：靠 grep 判「這段字在不在那個函式裡」會被顯示層與相鄰函式騙。
    """
    src = open(os.path.join(ROOT, path), encoding='utf-8').read()
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(src, node) or ''
    return ''


def cmd_tokens(src):
    """把「傳給 subprocess 的那個命令 list」攤平成 token 序列（**AST，不用 regex**）。

    支援兩種既有寫法，兩支產品碼各用一種：
        `['git'] + cred + list(args)`        （_deploy_129.py，BinOp 串接）
        `['git', *cred, *args]`              （update_release.py，List + Starred）
    回傳例：`['git', 'cred', 'args']`。

    ★為什麼非得 AST 不可（本檔第一版在這裡栽過，由 `_ih_redproof_git.py` 的 R-3 抓出來）：
      第一版用 `re.search(r"'git'.{0,12}(cred|\\*cred)")` 判「cred 有沒有緊跟在 git 後面」，
      而 `['git', *args, *cred]` —— **契約字串一個沒少、順序卻是錯的** —— 照樣落在 12 字元窗內，
      regex 判綠。∴ 那條斷言當時只是 N-1 的複製品，**對「靜默失效」這個真正的失效形狀零舉證力**。
      順序是**結構**，就該用結構（AST）判，不能用字元距離猜。
    """
    def flat(e):
        if isinstance(e, ast.List):
            out = []
            for el in e.elts:
                out += flat(el.value if isinstance(el, ast.Starred) else el)
            return out
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
            return flat(e.left) + flat(e.right)
        if isinstance(e, ast.Starred):
            return flat(e.value)
        if isinstance(e, ast.Name):
            return [e.id]
        if isinstance(e, ast.Constant):
            return [e.value]
        if isinstance(e, ast.Call):              # list(args) → args
            return [a.id for a in e.args if isinstance(a, ast.Name)] or ['call']
        return ['?']

    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Call) and node.args:
            toks = flat(node.args[0])
            if toks and toks[0] == 'git':
                return toks
    return []


def has_contract(path, name):
    s = func_source(path, name)
    return s, [c for c in CONTRACT if c not in s]


def gcm_procs_started_after(t0):
    """列出 t0 之後才起的 git-credential-manager（只清自己惹出來的，不動別人的）。"""
    cmd = ("Get-CimInstance Win32_Process -Filter \"Name='git-credential-manager.exe' "
           "OR Name='git.exe'\" | Where-Object { $_.CreationDate -gt [datetime]'%s' } "
           "| ForEach-Object { $_.ProcessId }" % time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(t0)))
    p = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                       capture_output=True, encoding='utf-8', errors='replace', timeout=90)
    return [int(x) for x in (p.stdout or '').split() if x.strip().isdigit()]


def kill_pids(pids):
    if not pids:
        return
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    'Stop-Process -Id %s -Force -ErrorAction SilentlyContinue'
                    % ','.join(str(p) for p in pids)],
                   capture_output=True, encoding='utf-8', errors='replace', timeout=90)


def probe(with_contract):
    """對 PROBE_URL 發一次 ls-remote。回 (是否掛住, 耗時, returncode)。

    ★**不可以用 `subprocess.run(..., capture_output=True, timeout=)`**（本檔第一版踩過，
      症狀是「測試自己掛住 5 分鐘」）：Windows 上 timeout 只 kill 掉**子**進程 git，
      而 `git-credential-manager` 是**孫**進程、還握著同一支 stdout 管道 →
      `communicate()` 繼續等管道關閉，於是 `TimeoutExpired` **永遠不會拋出來**。
      ∴ 改成：輸出導**檔**（不建管道）＋ `Popen` 自己輪詢 ＋ 逾時 `taskkill /T /F` 殺**整棵樹**。
      ★這正是本檔要抓的那個病的第三個實例——量測方法本身把要量的東西弄不見（同 F-149）。
    """
    env = dict(os.environ)
    args = []
    if with_contract:
        env['GIT_TERMINAL_PROMPT'] = '0'
        env['GCM_INTERACTIVE'] = 'Never'
        args = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']
    else:
        # 對照組：把契約**明確拿掉**（本 session 的 env 可能已帶著它們，繼承會讓對照組假成立）
        for k in ('GIT_TERMINAL_PROMPT', 'GCM_INTERACTIVE'):
            env.pop(k, None)
    import tempfile
    fh = tempfile.TemporaryFile()
    t0 = time.time()
    hung, rc = False, None
    p = subprocess.Popen(['git'] + args + ['ls-remote', '--heads', PROBE_URL],
                         stdout=fh, stderr=fh, cwd=ROOT, env=env)
    while True:
        rc = p.poll()
        if rc is not None:
            break
        if time.time() - t0 >= HANG_SECS:
            hung = True
            subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'],
                           capture_output=True, timeout=60)
            break
        time.sleep(0.3)
    dt = time.time() - t0
    fh.close()
    kill_pids(gcm_procs_started_after(t0))     # 不留殘骸（尤其對照組那顆等輸入的）
    return hung, dt, rc


def main():
    print('=' * 74)
    print('test_ih_git_noninteractive — D-48「git 絕不互動」落實守衛')
    print('=' * 74)

    for path, fn, why in (('deploy_129/_deploy_129.py', 'git', '雙擊安裝鏈的分支橋'),
                          ('flask_backend/update_release.py', 'git', '更新鍵／me129_first_update'),
                          ('flask_backend/release_gate.py', '_git', '發佈閘（既有，防回歸）')):
        s, miss = has_contract(path, fn)
        ck('N-1 %s::%s 帶完整非互動契約（%s）' % (path, fn, why), s and not miss,
           ('缺 %s' % miss) if miss else '四項全在')

    # ★N-2：`-c` 必須在**子命令之前**（git 的規矩；放後面會被當成子命令的參數而靜默失效）
    for path, fn in (('deploy_129/_deploy_129.py', 'git'),
                     ('flask_backend/update_release.py', 'git')):
        toks = cmd_tokens(func_source(path, fn))
        ok = ('cred' in toks and 'args' in toks
              and toks.index('cred') < toks.index('args'))
        ck('N-2 %s::%s 的 -c 參數排在子命令之前（放後面會靜默失效）' % (path, fn), ok,
           '命令序列＝%s' % (toks,))

    # ★N-3：**保留 credential.helper**——清掉會把「防彈窗」做成「129 永遠更新不了」
    for path, fn in (('deploy_129/_deploy_129.py', 'git'),
                     ('flask_backend/update_release.py', 'git')):
        s = func_source(path, fn)
        ck('N-3 %s::%s 沒有清空 credential.helper（129 已存憑證仍要能用）' % (path, fn),
           'credential.helper=' not in s)

    # ── N-4 行為對照組（真的發網路請求）───────────────────────────────
    # ★--static-only：紅向實證用（紅向驗的是 N-1/N-2/N-3 有沒有牙，與 N-4 無關），
    #   跳過它可省下每輪 26 秒的真等待。**正式驗收一律不帶此旗標**（見檔尾的收尾斷言）。
    if '--static-only' in sys.argv:
        print('  ── N-4 已略過（--static-only；正式驗收不得帶）──')
        g = sum(1 for _, o in R if o)
        b = len(R) - g
        print('-' * 74)
        print('%d 綠 / %d 紅（static-only）' % (g, b))
        return 1 if b else 0
    print('  ── N-4 行為層：對需要憑證的 URL 真發 ls-remote（對照組先跑）──')
    hung0, dt0, rc0 = probe(with_contract=False)
    ck('N-4a ★前提自證／對照組：**不帶**契約時 git 真的掛住（否則 N-4b 是空測）',
       hung0, '%.1fs 未返回（上限 %ds）' % (dt0, HANG_SECS) if hung0
       else '★竟然 %.1fs 就回了 rc=%s → 這台機器測不出掛住，N-4b 不成立' % (dt0, rc0))

    hung1, dt1, rc1 = probe(with_contract=True)
    ck('N-4b ★帶契約時**乾淨非 0 失敗**，不掛住', (not hung1) and rc1 not in (0, None),
       '%.1fs 返回 rc=%s' % (dt1, rc1) if not hung1 else '掛了 %.1fs' % dt1)
    ck('N-4c 帶契約明顯比對照組快（同一個 URL、同一台機器）',
       (not hung1) and dt1 < dt0, '契約 %.1fs vs 對照 %.1fs' % (dt1, dt0))

    # ★N-5：me129_first_update **不得**自己另起一份 subprocess 呼叫 git
    #   （另起一份＝D-42 說的「必有一份先腐爛」，這次漏的正是這種形狀）
    src = open(os.path.join(ROOT, 'flask_backend', 'me129_first_update.py'), encoding='utf-8').read()
    own = re.findall(r"subprocess\.\w+\(\s*\[\s*['\"]git['\"]", src)
    ck('N-5 me129_first_update 一律走 update_release.git，沒有自己另起 git 呼叫',
       not own, '自起 git 呼叫 %d 處' % len(own))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('-' * 74)
    print('%d 綠 / %d 紅' % (g, b))
    return 1 if b else 0


if __name__ == '__main__':
    sys.exit(main())
