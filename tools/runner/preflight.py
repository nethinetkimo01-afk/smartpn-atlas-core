# -*- coding: utf-8 -*-
r"""每輪開場自檢（ORDERS_20260812_2230 R1-4）。

  ① 取 branch / HEAD / git-common-dir → 印出來給 STATUS 用
     分支不是 mp-on-model-fill → **停**
  ② 跑一次回歸（既有守衛全綠）→ 不綠不往下
  ③ 白名單：只做本工單列到的項；白名單外的一律 BLOCKED 該項，其餘照跑

退出碼：0 = 可以往下　｜　3 = 分支不對　｜　4 = 回歸不綠　｜　2 = 自檢自己壞了

★為什麼分支要當**硬停**而不是警告：這棵工作樹和 `D:\smartpn-core-clean` 共用
  同一個 `.git`（worktree）。站錯分支去改檔，改的是別條線的東西，
  而且**看起來完全正常** —— 這種錯不會自己現形，只會在很久以後以「誰動了我的檔」出現。
"""
import argparse
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ★三層 dirname：本檔在 <work>\tools\runner\ 底下，不是 <work>\tools\ 底下。
#   少一層會算成 …\tools，然後回歸測試「找不到檔」被報成「回歸不綠」——
#   訊息會指著測試說它壞了，其實是路徑算錯（實得：本支第一次跑就是這樣紅的）。
WORK = os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))
EXPECT_BRANCH = 'mp-on-model-fill'
# 既有守衛：這一支涵蓋資安三處閘 ＋ J-11 兩條路徑，綠向 33 條 ＋ 紅向逐項抽掉
REGRESSION = 'test_fix0812_guards.py'


def _git(*args):
    """★encoding 明寫 utf-8：129／本機都是繁中 Windows，
    用 text=True 的系統預設（cp950）讀 git 輸出會**擷取不到內容**，
    而空字串會被下游當成「沒有分支」——比報錯更難查。"""
    p = subprocess.run(['git', *args], cwd=WORK, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT)
    return p.returncode, p.stdout.decode('utf-8', 'replace').strip()


def git_facts():
    facts = {}
    for key, args in (('branch', ('rev-parse', '--abbrev-ref', 'HEAD')),
                      ('head', ('rev-parse', 'HEAD')),
                      ('common_dir', ('rev-parse', '--git-common-dir'))):
        rc, out = _git(*args)
        facts[key] = out if rc == 0 else '(取不到 rc=%d)' % rc
    return facts


def run_regression():
    """回 (是否全綠, 尾段輸出)。

    ★用 stderr 分開接：這支測試在錨點失效時是**丟例外**而不是回報紅，
      而 PowerShell 的 `2>&1` 會把原生程式的 stderr 攪爛 ——
      實得 2026-08-12：整支在 mutate() RuntimeError 掛掉，
      畫面上卻只看得到一排綠，`report()` 根本沒跑到。
    """
    p = subprocess.run([sys.executable, os.path.join(WORK, REGRESSION)],
                       cwd=WORK, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = p.stdout.decode('utf-8', 'replace')
    err = p.stderr.decode('utf-8', 'replace')
    # ★挑「N 綠 / M 紅」那一行，不要直接抓最後一行 —— 最後一行是 `====` 分隔線，
    #   印出來看起來像有結論，其實一個數字都沒有。
    tail = ''
    for ln in reversed(out.strip().split('\n')):
        if re.search(r'\d+\s*綠\s*/\s*\d+\s*紅', ln):
            tail = ln.strip()
            break
    if not tail:
        tail = (out.strip().split('\n')[-1] if out.strip() else '(無輸出)')
    if err.strip():
        tail += '  ｜ STDERR: ' + err.strip().split('\n')[-1]
    return p.returncode == 0, tail


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--skip-regression', action='store_true',
                    help='只做①分支自檢（安靜輪用，省掉兩分鐘的伺服器測試）')
    a = ap.parse_args(argv)

    print('── 每輪開場自檢 ──────────────────────────────────────')
    f = git_facts()
    print('  branch      = %s' % f['branch'])
    print('  HEAD        = %s' % f['head'])
    print('  git-common  = %s' % f['common_dir'])

    if f['branch'] != EXPECT_BRANCH:
        print('  ⛔ 分支不是 %s → 停（不往下做任何事）' % EXPECT_BRANCH)
        return 3
    print('  ✅ ① 分支符合')

    if a.skip_regression:
        print('  ⏭ ② 回歸略過（--skip-regression）')
        return 0

    ok, tail = run_regression()
    print('  %s ② 回歸 %s → %s' % ('✅' if ok else '⛔', REGRESSION, tail))
    if not ok:
        print('  ⛔ 回歸不綠 → 停')
        return 4
    return 0


if __name__ == '__main__':
    sys.exit(main())
