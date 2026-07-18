# -*- coding: utf-8 -*-
"""test_release_gate_cp950.py — 證明更新鍵 403 gate_unreadable 的真根因已修（R7 cp950 家族第二咬）。

★為什麼非要這一支不可（缺陷正是從這個洞漏出去的）：
  既有 deploy_gate.py 測 release_gate 時**monkeypatch 掉 `_git`**（塞假 sha）→ 真正的
  `git show origin/main:RELEASE_GATE.json` **解碼那一步從沒被測過**。於是 `text=True`
  在 cp950 上解 git 的 UTF-8 blob 會爆這件事，在**非-cp950 的模擬機上不重現**（R21），
  在**有 monkeypatch 的單元測試裡也不重現** → 一路綠燈到真 129 才咬。
  這支**不 monkeypatch _git**，用**真 git repo + 真 non-ASCII 治理 gate** 跑，補上那個洞。

證四件事：
  RED  舊行為（text=True＝系統預設）在 cp950 下解真 gate blob **會 UnicodeDecodeError**（根因實證）。
  1    修後 `_git(['show', origin/main:...])` 用 utf-8 讀含 ★→＝≠發 的 gate **不爆**、解得出 dict。
  2    兩路徑可達（P-16）：already_current（HEAD==release==approved）與 ok（HEAD 落後、release==approved）。
  3    非互動契約：無憑證/取不到遠端 → **乾淨非 0 失敗**（不掛起、不彈窗）；且 _git 帶
       GIT_TERMINAL_PROMPT=0 + credential.interactive=false。

跑法：python test_release_gate_cp950.py   （需 git；全在 repo 外隔離區，跑完自刪）
"""
import json
import os
import shutil
import stat
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import release_gate  # noqa: E402  ← 直接測真模組，不 monkeypatch _git

SANDBOX = r'D:\atlas_cp950_test'          # repo 外（真資料不進工作區的同一律；這裡是合成資料）
REPO = os.path.join(SANDBOX, 'repo')
ORIGIN = os.path.join(SANDBOX, 'origin.git')

# 一份**含大量非 cp950-安全字元**的治理 gate（★→＝≠／—、以及開頭「發」＝ UTF-8 0xe7 0x99 0xbc）。
# 這正是真 RELEASE_GATE.json 的形狀：note 欄塞滿治理敘述。
GATE_DOC = ("發佈閘★治理來源＝origin/main → 不從被部署樹讀；remote≠approved 一律 fail-closed。"
            "說明：一顆 commit 無法在自己樹裡寫下自己的 sha（f793334≠3142f15 已機械證明）—— "
            "故 approved 只由中樞在 main 填。這行刻意含 ★ → ＝ ≠ ／ — 等 UTF-8 專屬字。")

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''),
          flush=True)
    return bool(ok)


def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=300)


def _rmhard(path):
    def onerr(func, p, exc):
        try:
            os.chmod(p, stat.S_IWRITE); func(p)
        except Exception:
            pass
    if os.path.exists(path):
        shutil.rmtree(path, onerror=onerr)


def write_gate(repo, approved, release_branch='release', last_good='dbbf2cd'):
    d = os.path.join(repo, '00_HANDOFF')
    os.makedirs(d, exist_ok=True)
    g = {'_doc': [GATE_DOC], 'approved_branch': release_branch, 'approved_commit': approved,
         'approved_by': '中樞', 'approved_at': '2026-07-18', 'last_good_commit': last_good,
         'note': GATE_DOC + '（★此欄再塞一次確保 blob 夠多非 ASCII：資料零損失、逐格對舊欄。）'}
    with open(os.path.join(d, 'RELEASE_GATE.json'), 'w', encoding='utf-8') as f:
        json.dump(g, f, ensure_ascii=False, indent=2)


def build_repo():
    """真 git repo：release 有 tip R；main 的 gate approved=short(R)（P-16 解耦：main 樹含 release 的 sha）。"""
    _rmhard(SANDBOX)
    os.makedirs(REPO)
    run(['git', 'init', '-b', 'main'], cwd=REPO)
    run(['git', 'config', 'user.email', 'cp950@test'], cwd=REPO)
    run(['git', 'config', 'user.name', 'cp950'], cwd=REPO)
    # 先做兩顆 commit 當 release 血脈（好測「ok」：HEAD 落後 release 一顆）。
    write_gate(REPO, approved='PLACEHOLD')
    open(os.path.join(REPO, 'app.py'), 'w', encoding='utf-8').write('# v0\n')
    run(['git', 'add', '-A'], cwd=REPO); run(['git', 'commit', '-m', 'v0', '--no-verify'], cwd=REPO)
    parent = run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO).stdout.strip()
    open(os.path.join(REPO, 'app.py'), 'w', encoding='utf-8').write('# v1 release tip\n')
    run(['git', 'add', '-A'], cwd=REPO); run(['git', 'commit', '-m', 'v1', '--no-verify'], cwd=REPO)
    rel = run(['git', 'rev-parse', '--short', 'HEAD'], cwd=REPO).stdout.strip()
    run(['git', 'branch', 'release'], cwd=REPO)          # release tip = R = v1
    # main 再前進一顆，把 gate 的 approved 填成 short(R)（合法：這顆 main commit 在 R 之後）。
    write_gate(REPO, approved=rel)
    run(['git', 'add', '-A'], cwd=REPO)
    run(['git', 'commit', '-m', 'gov: approve %s' % rel, '--no-verify'], cwd=REPO)
    # bare origin + push 兩分支 + fetch 讓 origin/main、origin/release 存在。
    run(['git', 'init', '--bare', ORIGIN])
    run(['git', 'remote', 'add', 'origin', ORIGIN], cwd=REPO)
    run(['git', 'push', 'origin', 'main', 'release'], cwd=REPO)
    run(['git', 'fetch', 'origin'], cwd=REPO)
    return parent, rel


def point_release_gate_at(repo):
    """把 release_gate 的模組常數指到測試 repo（不碰 _git 本體＝真的測解碼）。"""
    release_gate.ROOT = repo
    release_gate.GATE_FILE = os.path.join(repo, '00_HANDOFF', 'RELEASE_GATE.json')


def main():
    print('=' * 74)
    print('test_release_gate_cp950 — 更新鍵 gate_unreadable 真根因（cp950/text=True）已修之實證')
    print('=' * 74)
    if run(['git', '--version']).returncode != 0:
        print('[X] 無 git，無法跑本測'); return 1

    parent, rel = build_repo()
    point_release_gate_at(REPO)

    # 讀真 gate blob 的原始位元組（origin/main 樹上那份）。
    raw = subprocess.run(['git', 'show', 'origin/main:00_HANDOFF/RELEASE_GATE.json'],
                         cwd=REPO, capture_output=True).stdout

    # ── RED：舊 text=True（系統預設＝129 是 cp950）解這份 UTF-8 blob 會爆 → 根因實證 ──
    threw = False
    try:
        raw.decode('cp950')
    except UnicodeDecodeError:
        threw = True
    check('RED 根因：治理 gate blob 以 cp950 解（＝舊 text=True 在 129 的行為）會 UnicodeDecodeError',
          threw, '這正是更新鍵回 gate_unreadable→403 的那一爆；證明 bug 為真、非假想')
    check('RED 前提：這份 gate 真的含非 cp950 字元（否則測了個空）',
          any(ord(ch) > 127 for ch in raw.decode('utf-8')) and
          sum(1 for ch in raw.decode('utf-8') if ch in '★→＝≠／—發') >= 3,
          '含 ★→＝≠／—發 等 UTF-8 專屬字')

    # ── 1：修後 gov_gate() 用 utf-8 讀，同一份 blob 不爆、解得出 approved ──
    g = release_gate.gov_gate()
    check('1 修後 gov_gate() 讀 origin/main 治理 gate 不爆、解得出 dict（utf-8）',
          isinstance(g, dict) and g.get('approved_commit') == rel,
          'approved_commit=%s（＝release tip %s）' % ((g or {}).get('approved_commit'), rel))

    # ── 2：兩路徑可達（P-16 結構性可達）──
    run(['git', 'checkout', 'release'], cwd=REPO)  # HEAD = R = release tip = approved
    ok_a, info_a = release_gate.check_release(fetch=True)
    check('2a already_current 可達：HEAD==release==approved → reason=already_current（非結構不可達）',
          (not ok_a) and info_a.get('reason') == 'already_current',
          'reason=%s approved=%s remote=%s local=%s'
          % (info_a.get('reason'), info_a.get('approved_commit'),
             info_a.get('remote_commit'), info_a.get('local_commit')))
    run(['git', 'checkout', parent], cwd=REPO)     # HEAD 落後 release 一顆
    ok_b, info_b = release_gate.check_release(fetch=True)
    check('2b ok 可達：HEAD 落後、release==approved → ok=True（可更新至核可版）',
          ok_b and info_b.get('reason') == 'ok',
          'ok=%s reason=%s' % (ok_b, info_b.get('reason')))

    # ── 3：非互動契約 ──
    # 3a 功能：origin 指到不存在的路徑 → fetch 乾淨非 0 失敗（不掛起、不彈窗）。
    run(['git', 'remote', 'set-url', 'origin', r'D:\atlas_cp950_test\NO_SUCH.git'], cwd=REPO)
    rc, out, err = release_gate._git(['fetch', 'origin', 'main'])
    check('3a 無法取得遠端 → _git 乾淨回非 0（fail-closed 的前提；不掛起）',
          rc != 0, 'rc=%s（%s）' % (rc, (err or out).strip()[:80]))
    ok_c, info_c = release_gate.check_release(fetch=True)
    check('3a-鏈 fetch 失敗 → check_release 回 fetch_failed（服務照跑、資料不動）',
          (not ok_c) and info_c.get('reason') == 'fetch_failed', 'reason=%s' % info_c.get('reason'))
    # 3b 結構：_git 帶了非互動旗標與 env（保證零彈窗；真私有 repo 的零彈窗在鏡像演練實跑）。
    import ast
    import inspect
    import textwrap
    srcfn = inspect.getsource(release_gate._git)
    check('3b _git 帶非互動契約：GIT_TERMINAL_PROMPT=0 + credential.interactive=false + guiPrompt=false',
          "GIT_TERMINAL_PROMPT" in srcfn and "credential.interactive=false" in srcfn
          and "credential.guiPrompt=false" in srcfn,
          '無憑證→乾淨報錯零彈窗（保留 credential.helper 讓已存憑證仍可用→200）')
    # ★用 AST 檢**真的呼叫**，不是搜字串——srcfn 的 docstring 本來就提到 `text=True`（規則原文），
    #   搜字串會被它誤傷（正是本批要滅絕的「掃字串 vs 掃呼叫點」形狀，R25）。
    call_ok = False
    for node in ast.walk(ast.parse(textwrap.dedent(srcfn))):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'run'):
            kws = {k.arg for k in node.keywords}
            enc = next((k.value.value for k in node.keywords
                        if k.arg == 'encoding' and isinstance(k.value, ast.Constant)), None)
            call_ok = ('text' not in kws and 'universal_newlines' not in kws and enc == 'utf-8')
    check('3b _git 的**真呼叫**用 encoding=utf-8、無 text=True（AST 檢呼叫點，非搜字串）', call_ok,
          '呼叫點 subprocess.run(encoding=utf-8, 無 text=True)')

    _rmhard(SANDBOX)
    reds = [n for n, ok, _ in RESULTS if not ok]
    print('=' * 74)
    print('%d 綠 / %d 紅' % (sum(1 for _, ok, _ in RESULTS if ok), len(reds)))
    print('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
