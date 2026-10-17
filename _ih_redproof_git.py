# -*- coding: utf-8 -*-
r"""_ih_redproof_git.py — `test_ih_git_noninteractive.py` 的**紅向實證**。

判準（每一條都要四步齊備，缺一步就不算實證）：
  ① 實體抽掉修復（真的改產品碼的位元組，不是 monkeypatch）
  ② 跑守衛 → **指名的那幾條**真的轉紅（不是「有紅就算」——那可能紅在別的地方）
  ③ 還原
  ④ **sha256 逐位元複驗**還原成功（還原不乾淨的下一棒會拿到壞碼）

★R-3 為什麼一定要獨立做（本檔最有價值的一條）：
  它把 `-c` 搬到**子命令之後**——契約那幾個字**一個都沒少**，靜態掃字串照樣全綠，
  但 git 會把它們當成 `ls-remote` 的參數，**契約靜默失效**。
  R-3 若不轉紅，就代表 N-2 只是 N-1 的複製品，沒有獨立的舉證力。

跑法：python _ih_redproof_git.py
"""
import hashlib
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF            # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
VOID = []
BASE_OUT = ['']
GUARD = os.path.join(ROOT, 'test_ih_git_noninteractive.py')
DEP = os.path.join(ROOT, 'deploy_129', '_deploy_129.py')
UR = os.path.join(ROOT, 'flask_backend', 'update_release.py')

R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest().upper()


def run_guard():
    """跑守衛（static-only），回 {斷言名前綴: 綠?}。"""
    p = subprocess.run([sys.executable, '-u', GUARD, '--static-only'], cwd=ROOT,
                       capture_output=True, encoding='utf-8', errors='replace', timeout=600)
    out = p.stdout or ''
    got = {}
    for ln in out.splitlines():
        m = re.match(r'\s*\[(綠|紅)\]\s*(\S+)\s+(.*)', ln)
        if m:
            key = m.group(2) + '|' + m.group(3)[:40]
            got[key] = (m.group(1) == '綠')
    return got, p.returncode, out


def rows_for(out, keys):
    """紅向框架行為層:守衛輸出依被測斷言關鍵字切成 [(key, ok, 守衛對該條印出的整行)]。
    守衛是靜態檢查器 → 觀測值 = 檢查器對好/壞產品碼的輸出(壞輸入式)。"""
    res = []
    for k in keys:
        hit = []
        for ln in (out or '').splitlines():
            m = re.match(r'\s*\[(綠|紅)\]\s*(\S+)\s+(.*)', ln)
            if m and k in (m.group(2) + '|' + m.group(3)[:40]):
                hit.append(ln.strip())
        if hit:
            res.append((k, all(h.startswith('[綠]') for h in hit), hit))
    return res


def reds(got):
    return sorted(k for k, v in got.items() if not v)


# E2 修理(2026-10-17):deploy_129/_deploy_129.py::git 整支已在 a36595a(C-1487「安裝主鏈去 git 化」)拿掉,
#   規格 `DC\1_規格\M1_IE\129部署基準.md` 第 55 行明文:「已改:主鏈一次 git 都不呼叫(C-1487)」。
#   ⇒ 守衛對這支的 N-1/N-2 列必紅(函式不存在),那是【保護已不在】不是回歸;R-0/R-9 的「全綠」前提只看還在的入口。
VOID_PATH = 'deploy_129/_deploy_129.py'


def live_reds(got):
    return [k for k in reds(got) if VOID_PATH not in k]


def mutate(path, old, new, label, expect_red_contains):
    """抽掉 → 驗指名條目轉紅 → 還原 → sha256 複驗。"""
    before = sha(path)
    # ★newline='' 不是可有可無（本檔第一版沒寫，R-1/R-2 的 sha256 複驗當場判紅）：
    #   預設 text mode 讀取會把 CRLF 轉成 \n（universal newlines），寫回時就成了純 LF ——
    #   **產品碼的行尾被紅向工具改掉了**，而 `git diff` 因為 index 存 LF 完全看不出來。
    #   紅向工具把被測的東西弄壞，比沒有紅向更糟（同 CLAUDE.md「假紅同樣有害」）。
    src = open(path, encoding='utf-8', newline='').read()
    # ★改用 newline='' 讀之後，檔案裡的行尾是**真實的 CRLF**，而本檔字面量寫的是 \n
    #   → 多行突變點會 0 命中（第一版修完行尾問題後當場踩到，R-1/R-2/R-4 全判紅）。
    #   ∴ 把突變字串正規化成該檔實際用的行尾再比對。**不是放寬判準，是讓比對對齊現實。**
    eol = '\r\n' if '\r\n' in src else '\n'
    old, new = old.replace('\n', eol), new.replace('\n', eol)
    base = RF.observations(rows_for(BASE_OUT[0], expect_red_contains))
    try:
        broken = RF.replace_once(src, old, new)     # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        ck('%s 前提：突變點在檔中唯一（%d 次命中）' % (label, src.count(old)), False)
        VERDICTS.append(RF.judge(label, expect_red_contains, base, [], str(ex)))
        return
    open(path, 'w', encoding='utf-8', newline='').write(broken)
    try:
        got, rc, out = run_guard()
        VERDICTS.append(RF.judge(label, expect_red_contains, base, rows_for(out, expect_red_contains)))
        red = reds(got)
        hit = [r for r in red if any(e in r for e in expect_red_contains)]
        ck('%s ★抽掉後**指名的**斷言真的轉紅（不是隨便哪一條紅）' % label,
           bool(hit) and rc != 0,
           '轉紅 %d 條，命中指名 %d 條：%s' % (len(red), len(hit), [h.split('|')[0] for h in hit][:4]))
    finally:
        open(path, 'w', encoding='utf-8', newline='').write(src)   # 位元組還原（見上方 newline 註）
    after = sha(path)
    ck('%s 還原後 sha256 逐位元相同' % label, before == after, '%s' % after[:24])


def main():
    print('=' * 74)
    print('_ih_redproof_git — D-48 非互動守衛的紅向實證')
    print('=' * 74)

    got0, rc0, BASE_OUT[0] = run_guard()
    # 守衛 rc 會因作廢入口(見 VOID_PATH)而非 0,前提改成「還在的入口全綠」
    ck('R-0 前提：未突變時守衛(還在的入口)全綠（有紅就無法歸因）', not live_reds(got0),
       '%d 條斷言，紅 %d(其中作廢入口 %d)' % (len(got0), len(reds(got0)), len(reds(got0)) - len(live_reds(got0))))

    print('  ── R-1：抽掉 deploy_129/_deploy_129.py 的非互動契約 ──')
    # E2 修理:R-1【作廢待裁】,不計入 —— 被抽的那道保護(_deploy_129.py::git 的非互動契約)連同 git() 函式
    #   已在 a36595a 拿掉(git log -S"GIT_TERMINAL_PROMPT" -- deploy_129/_deploy_129.py),
    #   規格 129部署基準.md 第 55 行明文取代(主鏈零 git)。不再對產品檔下破壞。
    print('  [作廢待裁] R-1 _deploy_129.py::git 已不存在(a36595a / C-1487;129部署基準.md:55),不計入')
    VOID.append(('R-1', "_deploy_129.py::git 已在 a36595a(C-1487)拿掉;DC\\1_規格\\M1_IE\\129部署基準.md:55 明文「主鏈一次 git 都不呼叫」"))

    print('  ── R-2：抽掉 flask_backend/update_release.py 的非互動契約（各入口各自紅向）──')
    # E2 修理:錨點跟著產品碼走 —— 現行碼多了 creationflags 那一行(不得閃黑窗),舊錨點 0 次
    mutate(UR,
           "    env = dict(os.environ)\n"
           "    env.setdefault('GIT_TERMINAL_PROMPT', '0')\n"
           "    env.setdefault('GCM_INTERACTIVE', 'Never')\n"
           "    cred = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']\n"
           "    return subprocess.run(['git', *cred, *args], cwd=root, capture_output=True,\n"
           "                          encoding='utf-8', errors='replace', timeout=timeout, env=env,\n",
           "    return subprocess.run(['git', *args], cwd=root, capture_output=True,\n"
           "                          encoding='utf-8', errors='replace', timeout=timeout,\n",
           'R-2', ['update_release.py::git'])

    print('  ── R-3 ★：契約字串一個不少，只把 -c 搬到子命令之後（靜默失效）──')
    mutate(UR,
           "    return subprocess.run(['git', *cred, *args], cwd=root, capture_output=True,",
           "    return subprocess.run(['git', *args, *cred], cwd=root, capture_output=True,",
           'R-3', ['N-2|flask_backend/update_release.py'])

    print('  ── R-4：把 credential.helper 清空（防彈窗做成「永遠更新不了」）──')
    mutate(UR,
           "    cred = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']\n"
           "    return subprocess.run(['git', *cred, *args]",
           "    cred = ['-c', 'credential.helper=', '-c', 'credential.interactive=false',\n"
           "            '-c', 'credential.guiPrompt=false']\n"
           "    return subprocess.run(['git', *cred, *args]",
           'R-4', ['N-3|flask_backend/update_release.py'])

    got9, rc9, _ = run_guard()
    ck('R-9 收尾：全部還原後守衛(還在的入口)回到全綠', not live_reds(got9) and reds(got9) == reds(got0),
       '紅 %d(作廢入口 %d)' % (len(reds(got9)), len(reds(got9)) - len(live_reds(got9))))

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('-' * 74)
    print('%d 綠 / %d 紅' % (g, b))
    for v in VERDICTS:
        print(v.line())
    for n, why in VOID:
        print('[作廢待裁] %s:%s(不計入)' % (n, why))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 1 if (b or not all(v.counted for v in VERDICTS)) else 0


if __name__ == '__main__':
    sys.exit(main())
