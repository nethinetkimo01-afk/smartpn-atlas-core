# -*- coding: utf-8 -*-
"""test_deploy_129_drill.py — deploy_129 部署包的驗收閘門：在本機搭模擬 129，整包真跑。

★這支測的不是「程式碼長得對不對」，是「這包到了 129 會不會成功」（D-36：只帶演練到全綠的包）。
  所以模擬 129 必須在**四個會決定成敗的維度**上與現場同形，缺一項這場演練就沒有舉證力：

  | 維度 | ME129 現場 | 本模擬 | 為什麼這維度會決定成敗 |
  |---|---|---|---|
  | 舊樹 | 更新前的舊 commit | `16ccdff`（真的舊 commit，從 C:\\smartpn-atlas-core 取） | 分支橋/pull 撞不撞得過去 |
  | 直譯器 | `python` on PATH，**沒有 flask** | 全新 venv 置於 PATH 首位，**沒有 flask** | 離線裝依賴是本包存在的理由 |
  | 啟動形態 | `start.bat` 用**裸 `python`** 起 serve.py | 同（16ccdff 的 start.bat 本來就是這形態） | 偵測「服務真正用哪支 python」 |
  | 庫 | 真尺寸真形狀 | **真尺寸真形狀 fixture**（見下口徑） | migrate/指紋/健康頁都吃庫的實際內容 |

★★ 口徑（R10，這段最重要，別跳過）：
  fixture ＝ `D:\\smartpn-atlas-core\\real_db_for_recon\\me129_atlas.db.db`，
  是 ME129 的**較早期快照**，**唯讀複製一份到隔離區**再用（絕不原地寫）。
  它實測 ie_process ＝ **10,295** / actual-header ＝ **18** / Σ actual ＝ **1836.18**，
  **不等於**現場現值（10,347 / 18 / 1920.18）。
  → 它是「**真尺寸真形狀 fixture**」，**不是現場現值的複製**。
  → 因此零損失斷言一律寫成「**跑完前後指紋相同**」，
    **不得**寫成「等於 10,347」——那條在這裡會假綠（它比的是 fixture 自己的數字），
    到了 129 又會假紅（現場數字本來就不同）。**「零損失」的定義是「沒變少」，不是「等於某個數」。**

跑法：
    set ATLAS_DRILL=1
    python test_deploy_129_drill.py
"""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # R7；勿改回重包 wrapper（見 _deploy_129 註解）
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACK)
import _deploy_129 as dep  # noqa: E402

OLD_TREE_REPO = os.environ.get('ATLAS_OLD_TREE_REPO') or r'C:\smartpn-atlas-core'
OLD_COMMIT = '16ccdff'
FIXTURE = (os.environ.get('ATLAS_FIXTURE_DB') or
           r'D:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
SIM_PORT = int(os.environ.get('ATLAS_SIM_PORT') or '5799')   # ★絕不用 5000
assert SIM_PORT != 5000, '演練禁用 port 5000'

# ★模擬區放 D:tlas_sim129 而不是 %TEMP%（實測踩過，2026-07-17）：
#   放 %TEMP% 時出現過「pip 明明 exit 0，site-packages 卻缺檔」（click/__init__.py 在、
#   click/core.py 不在 → ModuleNotFoundError: No module named 'click.core'）以及
#   「模擬 repo 整個消失 → 部署自己噴 NotADirectoryError」。%TEMP% 有掃描器/清理器在動它，
#   而**演練環境被別人動 = 演練結果不算數**（分不出是包壞了還是環境被動了）。
#   仍在 repo 外（真資料不進工作區），目錄名保留 atlas_sim129 讓 kill_sim_pythons 的比對繼續有效。
SIM = os.environ.get('ATLAS_SIM_DIR') or 'D:' + os.sep + 'atlas_sim129'
SIM_REPO = os.path.join(SIM, 'smartpn-atlas-core')
SIM_ORIGIN = os.path.join(SIM, 'origin.git')
SIM_PY = os.path.join(SIM, 'cleanpy')
SIM_PY_EXE = os.path.join(SIM_PY, 'Scripts', 'python.exe')
SIM_DB = os.path.join(SIM_REPO, 'flask_backend', 'data', 'atlas.db')

RESULTS = []


def emit(m=''):
    dep._emit(m)


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    emit('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def run(cmd, cwd=None, timeout=1800, env=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=timeout, env=env)


def sim_env(**extra):
    """模擬 129 的環境：把乾淨 venv 推到 PATH 最前面 → 裸 `python` 解析到它（＝現場形態）。"""
    e = dict(os.environ)
    e['PATH'] = os.path.join(SIM_PY, 'Scripts') + os.pathsep + e.get('PATH', '')
    e['ATLAS_DRILL'] = '1'
    e.pop('ATLAS_DB', None)
    e.update(extra)
    return e


# ── 搭模擬 129 ────────────────────────────────────────────────────────────────

def assert_single_instance():
    """★這場演練**同時只能有一個**。這條是本批最貴的一個教訓，值得一段註解：

    症狀千奇百怪、而且每次都不一樣：pip 明明 exit 0 但 site-packages 缺檔
    （`ModuleNotFoundError: No module named 'click.core'`）、模擬 repo 中途整個消失
    （`fatal: not a git repository`）、部署進程 exit 4294967295（＝被 taskkill /F 幹掉）、
    `NotADirectoryError`。每一個看起來都像**部署包有 bug**。

    真因：**上一輪的演練進程還活著**（前一次是被 `timeout` 幹掉外層、python 子進程沒死），
    兩個演練同時對同一個 `D:tlas_sim129` 又 rmtree 又重建；更致命的是
    `kill_sim_pythons()` 用 `CommandLine -like '*atlas_sim129*'` 比對，
    而**另一輪的 deploy 進程 cmdline 裡正好有 `--root ...atlas_sim129...`** → 甲輪把乙輪殺掉。
    → 一個「清理殘留」的機制，變成了兩輪互相殘殺的機制。

    ★方法學（記入 R6）：**環境不獨佔就別開始跑**。查不出原因的隨機紅，
      第一個該懷疑的不是被測物，是「有沒有別人也在動同一份東西」。
      這條斷言把「隨機的假紅」變成「開跑前就講清楚的拒跑」。
    """
    pat = 'test_deploy_129' + '_drill'
    ps = ("Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne %d -and "
          "$_.Name -match 'python' -and $_.CommandLine -and $_.CommandLine -like '*%s*' } | "
          "ForEach-Object { $_.ProcessId }" % (os.getpid(), pat))
    out = (run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], timeout=120).stdout or '')
    others = [x.strip() for x in out.splitlines() if x.strip().isdigit()]
    # 排除自己這條進程鏈（python.exe 常有 launcher → 真直譯器 兩層）
    mine = {str(os.getpid()), str(os.getppid())}
    others = [x for x in others if x not in mine]
    if others:
        raise SystemExit(
            '[X] 偵測到另一個 %s 進程還在跑（pid=%s）→ 拒絕開跑。 '
            '兩輪同時動同一個模擬區會互相 rmtree、互相 taskkill，'
            '產生查不出原因的隨機紅（實測：click/core.py 消失、repo 消失、deploy exit -1）。 '
            '請先把它們殺掉再跑。' % (pat, '、'.join(others)))


def kill_sim_pythons():
    """殺掉上一輪殘留、還抓著模擬庫不放的服務進程。

    ★為什麼要特地做這件事（實測踩過）：上一輪跑到一半炸掉時，serve.py 還活著抓著
      atlas.db-shm → 這一輪 rmtree(ignore_errors=True) **安靜地**留下那些檔案，
      於是「全新的模擬機」其實混著上一輪的殘骸。演練環境不乾淨 = 演練結果不算數。
    """
    dep.stop_service(SIM_PORT, timeout=20)
    ps = ('Get-CimInstance Win32_Process -Filter "Name=\'python.exe\'" | '
          'Where-Object { $_.CommandLine -like "*atlas_sim129*" } | '
          'ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }')
    run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], timeout=120)
    time.sleep(1)


def _chmod_retry(func, path, exc):
    """★git 的 object 檔在 Windows 上是**唯讀**的 → shutil.rmtree 直接 PermissionError，
      而 ignore_errors=True 會**安靜地**把 .git 的殘骸留在原地（實測：模擬機刪不乾淨，
      而且不會有任何錯誤訊息）。把唯讀位拔掉再刪一次。"""
    import stat
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass


def rmtree_hard(path, tries=5):
    for i in range(tries):
        if not os.path.exists(path):
            return True
        shutil.rmtree(path, onerror=_chmod_retry)
        if not os.path.exists(path):
            return True
        kill_sim_pythons()
        time.sleep(1 + i)
    # 刪不掉就別假裝乾淨——寧可整場演練停在這裡，也不要在混著殘骸的機器上宣稱全綠。
    raise RuntimeError('刪不掉 %s（有進程抓著）→ 模擬環境不乾淨，拒絕在上面演練' % path)


def fresh_venv(path):
    """全新的乾淨 python（**沒有 flask**）。每輪重建，不重用。"""
    exe = os.path.join(path, 'Scripts', 'python.exe')
    last = None
    for i in range(3):
        rmtree_hard(path)
        p = run([sys.executable, '-m', 'venv', path], timeout=600)
        if p.returncode == 0 and os.path.isfile(exe):
            return exe
        # ★把 stdout 也一起吐出來：第一版只印 stderr，而 venv 失敗時 stderr 是空的
        #   → 斷言訊息長這樣「venv 建不起來：」，等於什麼都沒說，查不下去（R9）。
        last = 'rc=%s stdout=%r stderr=%r' % (p.returncode, (p.stdout or '')[-300:],
                                              (p.stderr or '')[-300:])
        time.sleep(2 + i)
    raise AssertionError('venv 建不起來（試 3 次）：%s' % last)


def build_base():
    """只做一次的重活：乾淨 venv + 本機 origin（帶 release 分支）。"""
    emit('[sim] 建置基底（乾淨 venv + 本機 origin）…')
    assert_single_instance()
    kill_sim_pythons()
    # ★venv 每輪重建，**絕不重用**（實測踩過）：上一輪的演練會把 flask 裝進去，
    #   下一輪這支 python 就不再是「乾淨的」→ 「進場前沒有 flask」的前提直接破掉，
    #   而那是整場演練的地基（R6 前提斷言：測「X 情況下 Y」之前先斷言 X 真的發生了）。
    fresh_venv(SIM_PY)
    p = run([SIM_PY_EXE, '-c', 'import flask'], timeout=60)
    check('前提：模擬 129 的 python 進場前沒有 flask（＝ME129 的 C:\\Python314 形態）',
          p.returncode != 0 and 'No module named' in (p.stderr or ''),
          '%s → import flask exit %s' % (SIM_PY_EXE, p.returncode))

    if not os.path.isdir(SIM_ORIGIN):
        p = run(['git', 'clone', '--bare', ROOT, SIM_ORIGIN], timeout=900)
        assert p.returncode == 0, 'bare clone 失敗：%s' % p.stderr
    # ★這裡的 ref 選擇是會決定演練有沒有意義的一行，實測踩過：
    #   本工作區的**本地** `release` 分支是**過期的**（37f6c56），
    #   真正會被 129 拉到的是 **origin/release**（dd4ee0c）。
    #   拿本地 release 搭模擬 = 演練了一個 129 永遠不會拿到的版本 → 整場演練假綠。
    # ★force fetch **必須驗退出碼**（實測踩過，2026-07-17 第 5 棒）：原本這行的 rc 沒人看，
    #   fetch 失敗就安靜地沿用上一輪殘留的 release —— 而演練 4 會**push 一顆故意弄壞 migrate
    #   的 commit 到這個模擬 origin**。它一旦崩在 push 之後，殘留的 release 就是那顆炸彈，
    #   下一輪的演練 1 會拉到它 → 整場演練從第一場就紅，而紅的原因是**上一輪的殘骸**，
    #   不是包壞了。實得：release 曾殘留成 fcef1d5（兩顆 drill_bad 疊在 dd4ee0c 上）。
    f = run(['git', '--git-dir', SIM_ORIGIN, 'fetch', ROOT,
             '+refs/remotes/origin/release:refs/heads/release'], timeout=900)
    assert f.returncode == 0, ('模擬 origin 的 force fetch 失敗 → 會沿用上一輪殘骸，'
                               '整場演練失去意義：%s' % (f.stderr or f.stdout))
    rel = (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()
    real = (run(['git', '-C', ROOT, 'rev-parse', '--short', 'origin/release']).stdout or '').strip()
    check('前提：模擬 origin 的 release == 真 origin/release（不是本地過期的 release 分支）',
          bool(rel) and rel == real, '模擬 origin/release=%s　真 origin/release=%s' % (rel, real))

    # ★潔淨室斷言（hermeticity）：模擬 origin 上**不得有任何演練殘留**。
    #   這條專防「上一輪崩在演練 4 的 push 之後」——那會讓下一輪從一顆炸彈開始，
    #   然後有人對著一個沒壞的包查半天。**演練必須每次都從同一個起點開始，否則它不是演練，是抽籤。**
    # ★★ 這條掃描的範圍必須**限定在 flask_backend/migrate.py**，不能掃整棵樹（實測踩過，2026-07-17）：
    #   演練 4 的炸彈是「把 M999_drill_boom **append 到 migrate.py 的 MIGRATIONS**」——
    #   殘骸只會出現在那一個檔案裡。但原版寫的是 `git grep -l _drill_boom release`（掃整棵樹），
    #   而 `_drill_boom` 這個字串**本來就合法地存在於 release 樹上的兩個檔案**：
    #     ① `test_deploy_129_drill.py` —— 就是本檔自己（它得寫出炸彈的名字才造得出炸彈）
    #     ② `STATUS.md` —— 記帳時引用了這個名字
    #   → **這條斷言會掃到它自己**，於是**永遠紅**。
    #
    #   ★為什麼 64/64 那輪沒紅、現在卻紅：那輪跑的時候 `origin/release` ＝ `dd4ee0c`，
    #     **樹上還沒有 test_deploy_129_drill.py**（它是 `3142f15` 那次 merge 才上 release 的）。
    #     也就是說：**這條斷言是被它自己所驗證的那次 merge 弄壞的**，而且是**安靜地**——
    #     從 `3142f15` 起，這支驗收閘門在 main 上**根本跑不起來**，卡在第一個前提。
    #     （這正是 R25「快照會腐爛」的同一個形狀：把「內容的名字」當成「內容的存在」來掃。）
    #
    #   ★這不是弱化斷言（R17）：範圍縮小**之後它才第一次真的在測東西**——
    #     原版掃到的是「有人提到過炸彈的名字」，本版掃的是「**MIGRATIONS 裡真的有那顆炸彈**」。
    #     紅向實證見 redteam() 的 RED-7。
    boom = run(['git', '--git-dir', SIM_ORIGIN, 'grep', '-l', '_drill_boom', 'release',
                '--', 'flask_backend/migrate.py'])
    marks = run(['git', '--git-dir', SIM_ORIGIN, 'ls-tree', '--name-only', 'release'])
    dirty = [x for x in (marks.stdout or '').splitlines() if 'drill_' in x]
    assert boom.returncode != 0 and not dirty, (
        '模擬 origin 的 release 帶著演練殘骸（migrate.py 內 _drill_boom hit=%s／marker=%s）→ '
        '這是上一輪演練 4 崩在 push 之後留下的，不是包的問題。'
        '請先 rmtree 模擬區再跑。' % (boom.returncode == 0, dirty))
    check('前提：模擬 origin 乾淨（無上一輪演練 4 push 進來的 drill 殘骸／炸彈）', True,
          'release=%s，migrate.py 內無 M999_drill_boom、無 drill_* marker' % rel)
    # ★同一個形狀再補一刀：本包第 6 步是**驅動** me129_first_update.py，不是重寫它。
    #   那條鏈若不在模擬 origin 的 release 上，第 6 步會紅——但那是**環境的紅、不是包的紅**，
    #   而有人會因此去改包來「修」它。**假紅同樣有害**（R6）。實測：本機 release 曾 = 37f6c56，
    #   落後 27 個 commit 且**不含這支檔案**——落後是安靜的，不斷言就看不見。
    p = run(['git', '--git-dir', SIM_ORIGIN, 'cat-file', '-e',
             'release:flask_backend/me129_first_update.py'])
    check('前提：模擬 origin 的 release 帶著 me129_first_update.py（本包第 6 步要驅動的那條鏈）',
          p.returncode == 0, 'cat-file exit %s' % p.returncode)
    return rel


def build_sim_repo():
    """把模擬機重置成「更新前的 129」：舊樹 16ccdff + 真尺寸 fixture + 裸 python 的 start.bat。"""
    kill_sim_pythons()
    rmtree_hard(SIM_REPO)
    os.makedirs(SIM_REPO, exist_ok=True)

    tar = os.path.join(SIM, 'old.tar')
    p = run(['git', '-C', OLD_TREE_REPO, 'archive', '-o', tar, OLD_COMMIT], timeout=600)
    assert p.returncode == 0, 'archive %s 失敗：%s' % (OLD_COMMIT, p.stderr)
    # ★用 Python 的 tarfile 解，不用系統 tar（實測踩過）：Windows 內建的 bsdtar 在 cp950
    #   主控台下對舊樹裡的中文檔名一律 "Invalid empty pathname" 而整包解壓失敗。
    #   git archive 寫的是 UTF-8 檔名，tarfile 指定 encoding='utf-8' 才讀得對。R7 的同一個形狀。
    import tarfile
    skip = ('data/source_files/', '00_HANDOFF/')   # 真來源檔/交接文件：又大又與本演練無關
    with tarfile.open(tar, 'r', encoding='utf-8') as tf:
        members = [m for m in tf.getmembers() if not m.name.startswith(skip)]
        tf.extractall(SIM_REPO, members=members, filter='data')
    os.remove(tar)

    # ★start.bat 改成 cd 到模擬機自己的路徑（16ccdff 那份寫死 D:\smartpn-atlas-core）。
    #   **關鍵形態一個字都不動**：仍是裸 `python flask_backend\serve.py`。
    # ★★ 必須在 commit **之前**改（實測踩過）：改完才 commit 的話工作樹是髒的，
    #   deploy 的前置守門會（正確地）拒跑，整場演練連第一步都進不去。
    bat = os.path.join(SIM_REPO, 'flask_backend', 'start.bat')
    with open(bat, 'r', encoding='utf-8', errors='replace') as f:
        txt = f.read()
    txt = txt.replace(r'cd /d D:\smartpn-atlas-core', 'cd /d "%s"' % SIM_REPO)
    with open(bat, 'w', encoding='utf-8') as f:
        f.write(txt)
    assert re.search(r'(?<![\\/\w])python\s+flask_backend\\serve\.py', txt), \
        'start.bat 已不是「裸 python 起 serve.py」的形態 → 這場演練失去代表性'

    for a in (['init', '-b', 'master'], ['config', 'user.email', 'drill@local'],
              ['config', 'user.name', 'drill'], ['add', '-A'],
              ['commit', '-m', 'sim ME129 old tree @%s' % OLD_COMMIT, '--no-verify']):
        p = run(['git', '-C', SIM_REPO] + a, timeout=600)
        assert p.returncode == 0, 'git %s 失敗：%s' % (a[0], p.stderr or p.stdout)

    os.makedirs(os.path.dirname(SIM_DB), exist_ok=True)
    # 唯讀複製：讀 fixture 用 immutable，寫只寫隔離區的副本。fixture 本體一根寒毛都不動。
    shutil.copyfile(FIXTURE, SIM_DB)
    for suf in ('-shm', '-wal'):
        try:
            if os.path.isfile(SIM_DB + suf):
                os.remove(SIM_DB + suf)
        except OSError:
            pass  # 上面 rmtree_hard 已保證沒有殘留進程；真留著也只是 sqlite 會自己重建
    anchor = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    return anchor


def fixture_fp():
    c = sqlite3.connect('file:' + FIXTURE.replace('\\', '/') + '?mode=ro&immutable=1', uri=True)
    try:
        cond = dep.ACTUAL_COND
        return {
            'ie_process_rows': c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0],
            'actual_headers': c.execute('SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + cond).fetchone()[0],
            'actual_sum': c.execute('SELECT SUM(actual_operators) FROM ie_process WHERE ' + cond).fetchone()[0],
        }
    finally:
        c.close()


def deploy(*extra, **kw):
    cmd = [sys.executable, os.path.join(PACK, '_deploy_129.py'),
           '--root', SIM_REPO, '--db', SIM_DB, '--remote', SIM_ORIGIN,
           '--branch', 'release', '--port', str(SIM_PORT),
           '--log', os.path.join(SIM, 'run.log')] + list(extra)
    return run(cmd, cwd=SIM, timeout=2400, env=sim_env(**kw.get('env', {})))


def deployed(p):
    """「部署本身成功」的判準（★三態合約，見 _deploy_129 檔頭）。

    0 ＝ 部署成功且末段按鍵路徑驗證全過；**3 ＝ 部署一樣成功**，只是末段驗證沒全過
    （例如發佈閘尚未對齊）；**1 才是部署失敗**（已自動回復安全態）。
    ★這不是把 `== 0` 放寬成 `in (0,3)`：0 和 3 在合約裡**都是部署成功**，
      差別只在「更新鍵路徑驗證」這個**另一個事實**——那由演練 6 專門逐項斷言。
    """
    return p.returncode in (0, 3)


def http_health():
    """真 HTTP，不是搜字串（R6）。回傳 (status, body)。"""
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % SIM_PORT, timeout=15) as r:
            return r.status, r.read().decode('utf-8', 'replace')[:200]
    except Exception as e:
        return None, repr(e)


# ── 各場演練 ─────────────────────────────────────────────────────────────────

def drill_happy(rel_sha):
    emit('')
    emit('── 演練 1：整包真跑（舊樹 16ccdff + 無 flask 的乾淨 python + 真尺寸 fixture）' + '─' * 6)
    anchor = build_sim_repo()
    pre = dep.fingerprint(SIM_DB)
    # ★不能斷言「HEAD == 16ccdff」：模擬機是重新 git init + 重新 commit 的，sha 必然不同。
    #   要斷言的是**內容真的是 16ccdff 的**——比 blob sha（git 的內容指紋），
    #   不是比 commit sha，也不是比檔名（D-02 的同一個道理：身分用內容判）。
    old_blob = (run(['git', '-C', OLD_TREE_REPO, 'rev-parse',
                     '%s:flask_backend/app.py' % OLD_COMMIT]).stdout or '').strip()
    sim_blob = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD:flask_backend/app.py']).stdout or '').strip()
    check('演練1 前提：起點的程式碼內容真的是舊樹 16ccdff（比 blob 指紋，非 commit sha）',
          bool(old_blob) and old_blob == sim_blob,
          'app.py blob 16ccdff=%s　模擬機=%s' % (old_blob[:10], sim_blob[:10]))
    # ★不寫死 ME129 快照數字（R2／R25：寫死＝fixture 耦合，一換基材就假紅；機器 B 用的是正式
    #   recon 庫 20,434 列，非 ME129 早期快照 10,295 列）。改成**動態讀 fixture 實測列數**再比
    #   模擬庫是否為其忠實副本——語義不變（證庫真的載進來、且是真尺寸非空），且對任何真尺寸基材皆成立。
    fx_rows = fixture_fp()['ie_process_rows']
    check('演練1 前提：模擬庫是 fixture 的忠實副本（動態比 fixture 實測列數，不寫死 ME129 快照數字）',
          fx_rows and fx_rows > 0 and pre['ie_process_rows'] == fx_rows,
          '模擬庫 ie_process=%s／fixture 實測=%s（真尺寸真形狀，非現場現值的複製）'
          % (pre['ie_process_rows'], fx_rows))
    check('演練1 前提：進場前 port %d 沒人聽' % SIM_PORT, not dep.port_alive(SIM_PORT))

    p = deploy()
    emit((p.stdout or '')[-3000:])
    ok = check('演練1 部署本身成功（三態：0/3 皆為成功，1 才是失敗——見 deployed()）',
              deployed(p), 'exit %s' % p.returncode)
    check('演練1 畫面出現 [OK] 部署成功', '[OK] 部署成功' in (p.stdout or ''))

    head = (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    check('演練1 程式碼已橋到 origin/release', head == rel_sha, 'HEAD=%s　origin/release=%s' % (head, rel_sha))

    st, body = http_health()
    check('演練1 健康頁真 HTTP 200（隔離 port %d，非 5000）' % SIM_PORT, st == 200,
          'status=%s　body=%s' % (st, body))

    post = dep.fingerprint(SIM_DB)
    check('演練1 零損失：跑完前後指紋相同（★口徑：比「沒變少」，不比「等於 10,347」）',
          dep.same_fp(pre, post), '前 %s ／ 後 %s' % (dep.fp_str(pre), dep.fp_str(post)))

    # ★這條原本是**假紅**（實測，2026-07-17 第 5 棒）：原查詢寫 `SELECT value ... WHERE key='kind'`，
    #   把 db_identity 當成 key/value 表。但它的真 DDL 是**單列具名欄**表
    #   （`id INTEGER PRIMARY KEY CHECK(id=1), kind, db_uuid, branded_at, metrics`，見 db_identity.py）
    #   → 對**烙印完全正確**的庫也必噴 `no such column: value`，而 except 把它吞成
    #   「讀不到 → 判紅」。**包沒壞，是斷言問過不存在的欄。**
    #   （鏈自己那兩條原生斷言當場就是綠的：「6. 一次性烙印 production」＋「8-2 identity 驗身過」。）
    #   **假紅同樣有害**（R6／CLAUDE.md 坑3）：它會逼人去改一個沒壞的東西，或乾脆把這條關掉。
    ident, cols = None, []
    try:
        c = sqlite3.connect('file:' + SIM_DB.replace('\\', '/') + '?mode=ro', uri=True)
        cols = [r[1] for r in c.execute('PRAGMA table_info(db_identity)')]
        ident = c.execute('SELECT kind FROM db_identity WHERE id = 1').fetchone()
        c.close()
    except sqlite3.Error as e:
        ident = ('讀不到：%r' % e,)
    # 先斷言「這張表真的是我以為的形狀」，再斷言內容 —— 否則欄位改名時這條會再退化成假紅/假綠。
    check('演練1 前提：db_identity 是單列具名欄表（kind 欄存在；非 key/value 表）',
          'kind' in cols and 'value' not in cols, 'PRAGMA table_info → %s' % (cols or '(讀不到)'))
    check('演練1 DB 已烙印 production（first_update 鏈第 6 步真的跑了）',
          bool(ident) and ident[0] == 'production', 'db_identity.kind=%r' % (ident and ident[0]))
    return ok


def drill_idempotent(rel_sha):
    emit('')
    emit('── 演練 2：單型性 —— 同一台再跑一次整包 ' + '─' * 28)
    pre = dep.fingerprint(SIM_DB)
    p = deploy()
    out = p.stdout or ''
    if p.returncode != 0:
        # 紅的時候一定要看得到現場：第一版這裡不印，於是「第二次跑會失敗」只剩一個 exit 1，
        # 查不出是哪一步、也就修不了（R9：證據要留在該批段落內）。
        emit('  ── 演練2 失敗，貼出實得輸出以供追查 ' + '─' * 24)
        emit(out[-2500:])
    check('演練2 第二次部署本身仍成功（三態 0/3）', deployed(p), 'exit %s' % p.returncode)
    check('演練2 origin 已是目標值 → no-op', 'no-op' in out and '設定 origin' in out)
    check('演練2 分支橋已在目標狀態 → no-op', '已在目標狀態 → no-op' in out)
    m = re.search(r'其中 (\d+) 項本來就已滿足', out)
    check('演練2 依賴已滿足 → pip 不重裝', bool(m) and int(m.group(1)) > 0,
          '已滿足 %s 項' % (m.group(1) if m else '?'))
    head = (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    check('演練2 結果與第一次相同（HEAD 不變）', head == rel_sha, 'HEAD=%s' % head)
    post = dep.fingerprint(SIM_DB)
    check('演練2 重跑零損失（指紋不變）', dep.same_fp(pre, post), dep.fp_str(post))
    st, _ = http_health()
    check('演練2 重跑後健康頁仍 200', st == 200, 'status=%s' % st)


def drill_rollback():
    emit('')
    emit('── 演練 3：失敗回滾 —— 人為讓 first_update 的 migrate 失敗 ' + '─' * 12)
    anchor = build_sim_repo()
    pre = dep.fingerprint(SIM_DB)
    # 同演練 1：模擬機是重新 commit 的，sha 必然不同 → 比**內容** blob，不比 commit sha。
    old_blob = (run(['git', '-C', OLD_TREE_REPO, 'rev-parse',
                     '%s:flask_backend/app.py' % OLD_COMMIT]).stdout or '').strip()
    sim_blob = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD:flask_backend/app.py']).stdout or '').strip()
    check('演練3 前提：起點的程式碼內容真的是舊樹 16ccdff + 真尺寸 fixture',
          bool(old_blob) and old_blob == sim_blob,
          'app.py blob=%s　HEAD=%s　%s' % (sim_blob[:10], anchor[:7], dep.fp_str(pre)))

    # ★前提：模擬機得有一支「能跑 pip 的乾淨 python」（實測踩過，2026-07-17 第 5 棒）。
    #   實得：演練 4 跑完後 cleanpy 的 pip 壞了（`No module named 'pip._internal.cache'`）→
    #   演練 3 的 deploy 卡在第 2 步 pip 就中止，**根本沒走到要測的 first_update 回滾**，
    #   於是三條回滾斷言全紅 —— 紅的是**上一場留下的環境**，不是回滾壞了。
    #   這正是 R6 的形狀：測「X 情況下 Y」之前，先斷言 X 真的成立。
    #   → 每次重建乾淨 venv（順帶還原「進場前沒有 flask」這個地基），並先驗 pip 真的能跑。
    fresh_venv(SIM_PY)
    pv = run([SIM_PY_EXE, '-m', 'pip', '--version'], timeout=120)
    check('演練3 前提：模擬機的 pip 可用（否則測不到 first_update 的回滾，只會測到環境壞了）',
          pv.returncode == 0, (pv.stdout or pv.stderr or '').strip()[:120])

    p = deploy('--simulate-fail', 'first_update')
    emit((p.stdout or '')[-2500:])
    check('演練3 部署退出碼 != 0（D-37：偏差即非 0 退出）', p.returncode != 0, 'exit %s' % p.returncode)
    check('演練3 有自動回復安全態（不要人決策）', '自動回復安全態' in (p.stdout or ''))
    check('演練3 沒有要求任何人做任何事（D-35：無 y/n 提示）',
          not re.search(r'\[y/n\]|請確認|按任意鍵繼續|Continue\?', (p.stdout or ''), re.I))

    head = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    check('演練3 程式碼回到 prev（== 進場前錨點 16ccdff）', head == anchor,
          'HEAD=%s　錨點=%s' % (head[:7], anchor[:7]))
    post = dep.fingerprint(SIM_DB)
    check('演練3 DB 指紋 before == after（零損失）', dep.same_fp(pre, post),
          '前 %s ／ 後 %s' % (dep.fp_str(pre), dep.fp_str(post)))
    # ★口徑（R10）：這裡斷言的是**本包自己的**回復安全態三項（還原-1/2/3），
    #   **不是** me129_first_update 內部那三行「還原：…」。兩者判準不同，混在一起比會誤判：
    #   first_update 的內部還原要求「舊版服務起得來 + 健康頁 200」，那條在本情境**必然紅**——
    #   見下方 FINDING-A 的斷言，那是據實記錄的既有行為，不是本包造成的。
    out = p.stdout or ''
    deploy_restore = [ln for ln in out.splitlines() if '還原-' in ln]
    check('演練3 本包的回復安全態三項全綠（還原-1 程式碼／還原-2 指紋／還原-3 服務存活狀態）',
          len(deploy_restore) == 3 and all('[OK]' in ln for ln in deploy_restore),
          ' ｜ '.join(ln.strip()[:46] for ln in deploy_restore))

    # ★FINDING-A（據實記錄，R8：與既有認知不符的發現不粉飾）：
    #   me129_first_update 的**內部**還原斷言要求「舊版服務起得來 + /api/health 200」。
    #   ME129 已 checkout 到 release → 回滾後是「新程式碼 + 未 migrate 的舊 DB」→
    #   serve.py 開機守門 exit 3 → 該條**必然紅**，畫面會印「★還原斷言有紅」。
    #   但系統其實**正確地回到了進場前**（程式碼、DB 指紋、服務存活狀態三者皆同進場前），
    #   且 129 的 port 5000 **進場前本來就是死的** → 這是**假紅**，不是資料風險。
    #   ★未修（D-32／R17）：那支在 release 上、屬既有安全鏈，改它要中樞放行。此處只斷言它確實如此。
    check('FINDING-A：first_update 內部還原斷言在本情境必然紅（假紅，已據實記錄未自行修）',
          '還原：舊版服務起得來' in out and 'exit 3' in out,
          '實得：first_update 印「★還原斷言有紅」，但本包的還原-1/2/3 全綠 → 系統確實回到進場前')


def drill_update_button(rel_sha):
    """演練 4：**真按更新鍵** —— 真 HTTP 打 /api/system/update，走既有可逆鏈。

    ★這場證的不是 deploy 自己跑得起來，是「deploy 交付出來的狀態**接得上既有安全鏈**」。
      dd4ee0c 的 /api/system/update 走 update_release.reversible_update：
      備份→驗份→pull→migrate→開機守門→ready_to_restart，任一步失敗就地回滾程式碼+還原 DB。

    ★★ 口徑（R10，稽核請看這段）：4b/4c 需要「發佈閘核可目標版」才進得了鏈，
      而 dd4ee0c 自帶的閘寫 approved_commit=c83907c（≠ 遠端 release）→ 現況必然是 not_approved。
      因此 4b/4c **在隔離模擬區的 origin 與工作副本上**自建一個核可狀態當 fixture。
      ★本 drill 部署 **origin/release=3142f15**，那顆 commit 的 `check_release` 是**修前版**
        （讀被部署樹／工作副本的 `load_gate()`，**不讀 origin/main**）——P-16 的治理解耦只落在本
        worktree 的模組、**尚未 merge 進 release**（PENDING_RELEASE）。故核可寫在工作副本＝與
        被部署碼實際讀的來源同形；P-16 語義另由 6a-FINDING-B 對 P-16 模組做真模擬守門。
      **本 repo 的 `00_HANDOFF/RELEASE_GATE.json` 一個位元都沒有被改**（D-32／R17：
      閘門異動屬 PENDING_RELEASE，不得自行執行）——動的是 scratchpad 裡那份拋棄式副本。
    """
    emit('')
    emit('── 演練 4：真按更新鍵（真 HTTP /api/system/update，走 reversible_update 可逆鏈）' + '─' * 2)


    # ★先把機器重新部署到「deploy_129 交出來的狀態」再按更新鍵——這場要證的正是
    #   **那個狀態接得上既有安全鏈**。演練 3 剛把機器回滾回舊樹（那正是它的目的），
    #   在舊樹上按更新鍵測到的是別的東西（實得：舊樹根本沒有 00_HANDOFF/RELEASE_GATE.json）。
    build_sim_repo()
    p0 = deploy()
    if not check('演練4 前提：機器已在 deploy_129 交付的狀態（部署成功 + 健康頁 200）',
                 deployed(p0) and http_health()[0] == 200,
                 'deploy exit=%s　health=%s' % (p0.returncode, http_health()[0])):
        # ★前提不成立就**當場收手**（實測踩過，2026-07-17 第 5 棒）：
        #   原本前提紅了還照跑，於是後面每一條都紅（登入紅、4a 紅…），最後崩在
        #   `FileNotFoundError: ...\00_HANDOFF\RELEASE_GATE.json` —— 那個檔案不見**不是缺陷**，
        #   是因為部署沒成功、模擬機還停在**沒有這個檔案的舊樹**上。
        #   一個前提失敗噴出七條紅 + 一個看似無關的例外，**會把查修引到完全錯的方向**。
        #   → 前提紅 = 本場**無法舉證**，據實記一條、收手，不製造衍生紅。
        emit('  ※ 演練4 前提不成立 → 本場不跑（不製造衍生紅；上面那條紅就是本場的結論）')
        emit('    ★口徑：這代表「演練4 未取得舉證」，不代表更新鍵好或壞。')
        return
    emit((p0.stdout or '')[-800:])

    # ★用 drill_admin 而不是 jim：fixture 是**真的 ME129 快照**，裡面本來就有 jim
    #   （實測：create_user('jim') 回 UNIQUE constraint failed）——而我們不知道也不該知道他的密碼。
    # ★斷言寫成「必須 ok=True」：第一版寫成 `'ok' in stdout.lower()`，
    #   結果 {'ok': False, 'error': ...} 也判綠 —— **假綠**。斷言要比值，不是比字串出現過。
    seed = run([SIM_PY_EXE, '-c',
                'import sys;sys.path.insert(0,r"%s");import database as db;'
                'r=db.create_user("drill_admin","Drill Admin","admin","drill123");print(r)'
                % os.path.join(SIM_REPO, 'flask_backend')],
               cwd=os.path.join(SIM_REPO, 'flask_backend'), timeout=300,
               env=sim_env(ATLAS_DB=SIM_DB))
    out = (seed.stdout or '') + (seed.stderr or '')
    check('演練4 前提：模擬庫種出 admin 帳號（真登入用）', "'ok': True" in out, out.strip()[:160])

    import http.cookiejar
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(path, payload):
        import json as _j
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (SIM_PORT, path),
                                     data=_j.dumps(payload).encode(),
                                     headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with opener.open(req, timeout=180) as r:
                return r.status, _j.loads(r.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')
            try:
                return e.code, _j.loads(body)
            except Exception:
                return e.code, {'_raw': body[:300]}
        except Exception as e:
            return None, {'_err': repr(e)}

    st, body = post('/api/login', {'username': 'drill_admin', 'password': 'drill123'})
    check('演練4 真 HTTP 登入 admin 成功', st == 200 and body.get('ok'),
          'status=%s　role=%s' % (st, (body.get('user') or {}).get('role')))

    # ── 4a：照現況按（閘未核可）→ fail-closed，服務照跑 ──
    #   ★口徑（R10）：本 drill 部署的是 **origin/release=3142f15**，那顆 commit 的
    #     `release_gate.check_release` 是**修前版**（讀被部署樹／工作副本的 `load_gate()`，
    #     **不讀 origin/main**）——P-16 只落在本 worktree 的模組，**尚未 merge 進 release**
    #     （屬 PENDING_RELEASE）。故本演練 4 依「被部署碼實際讀什麼」＝**工作副本閘**核可，
    #     與現場行為同形；P-16 的治理解耦另由 6a-FINDING-B（真模擬 P-16 模組）守門。
    pre = dep.fingerprint(SIM_DB)
    st, body = post('/api/system/update', {})
    check('演練4a 未核可 → 更新鍵被發佈閘擋下（403，fail-closed）',
          st == 403 and body.get('blocked_by') == 'release_gate',
          'status=%s　reason=%s　approved=%s　remote=%s'
          % (st, body.get('reason'), body.get('approved_commit'), body.get('remote_commit')))
    check('演練4a 被擋時服務照跑（現場不中斷）', dep.port_alive(SIM_PORT) and http_health()[0] == 200)
    check('演練4a 被擋時 DB 指紋未變（沒動到任何資料）', dep.same_fp(pre, dep.fingerprint(SIM_DB)),
          dep.fp_str(dep.fingerprint(SIM_DB)))

    def make_remote_version(marker, break_migrate):
        """在**隔離模擬區**的 origin/release 上長出一個新版本 B，並把工作副本的閘設成核可 B。

        ★口徑（R10）：本 drill 部署 origin/release=3142f15（**修前 release_gate**，讀工作副本閘），
          故核可寫在**工作副本**與現場同形；P-16（讀 origin/main）尚未 merge 進 release。
        ★一律從**原始 release（rel_sha）** 長出來，並 force push（實測踩過）：
          第一版是「clone 現在的 release 再疊一顆上去」——但 4c 已經把**帶炸彈的 M999**
          push 進 release 了，於是 4b 的「好版本」是長在炸彈上面的 → migrate 照樣失敗、
          4b 永遠 409。**每一場演練都要從同一個乾淨起點長出來，否則前一場會污染後一場。**
        """
        wt = os.path.join(SIM, 'authoring')
        rmtree_hard(wt)   # ignore_errors 會留下 .git 唯讀殘骸 → clone 進非空目錄會失敗
        c = run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'release'], timeout=900)
        assert c.returncode == 0, 'clone authoring 失敗：%s' % (c.stderr or c.stdout)
        r = run(['git', '-C', wt, 'reset', '--hard', rel_sha], timeout=300)
        assert r.returncode == 0, 'reset 回原始 release 失敗：%s' % (r.stderr or r.stdout)
        run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
        run(['git', '-C', wt, 'config', 'user.name', 'drill'])
        with open(os.path.join(wt, marker), 'w', encoding='utf-8') as f:
            f.write('drill marker\n')
        if break_migrate:
            # ★真的把 migrate 弄壞（不是 monkeypatch、不是 --simulate-fail）：
            #   讓新版本帶進一支必然拋例外的 migration → reversible_update 的 migrate 階段
            #   真的失敗 → 真的觸發它自己的回滾。假失敗證明不了真回滾。
            # ★MIGRATIONS 的元素是 {'id','desc','sql':[...]} 的 **dict**，不是 tuple。
            #   第一版寫成 tuple → release_gate.expected_schema() 直接 AttributeError，
            #   serve.py 在**開機守門**就炸了、migrate 根本沒機會失敗 →
            #   演練到的是「我把測具寫壞了」，不是「migrate 失敗會回滾」。前提要先成立（R6）。
            # ★M999 只存在於隔離模擬區的 origin，**永不進本 repo**（R19 的 M 號池不受影響）。
            mig = os.path.join(wt, 'flask_backend', 'migrate.py')
            with open(mig, 'a', encoding='utf-8') as f:
                f.write("\n\nMIGRATIONS.append({\n"
                        "    'id': 'M999_drill_boom',\n"
                        "    'desc': 'drill: 故意讓 migrate 失敗（僅存在於隔離模擬區）',\n"
                        "    'sql': ['THIS IS DELIBERATELY NOT VALID SQL'],\n"
                        "})\n")
        run(['git', '-C', wt, 'add', '-A'], timeout=300)
        run(['git', '-C', wt, 'commit', '-m', 'drill remote version (%s)' % marker,
             '--no-verify'], timeout=300)
        pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'release'], timeout=600)
        assert pu.returncode == 0, 'push 模擬 origin 失敗：%s' % (pu.stderr or pu.stdout)
        sha = (run(['git', '-C', wt, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()

        # 工作副本（模擬 129）的閘改成核可 B，並 commit（否則 dirty 檢查會 409）。
        import json as _j
        gf = os.path.join(SIM_REPO, '00_HANDOFF', 'RELEASE_GATE.json')
        with open(gf, encoding='utf-8') as f:
            g = _j.load(f)
        g['approved_commit'] = sha
        with open(gf, 'w', encoding='utf-8') as f:
            _j.dump(g, f, ensure_ascii=False, indent=2)
        run(['git', '-C', SIM_REPO, 'add', '00_HANDOFF/RELEASE_GATE.json'], timeout=120)
        run(['git', '-C', SIM_REPO, 'commit', '-m', 'drill: sim gate approves %s' % sha,
             '--no-verify'], timeout=120)
        return sha

    # ── 4c：鏈中 migrate 真的失敗 → 自動回滾（先做失敗向，服務會活著）──
    sha_bad = make_remote_version('drill_bad.txt', break_migrate=True)
    prev = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    pre = dep.fingerprint(SIM_DB)
    st, body = post('/api/system/update', {})
    check('演練4c migrate 真的失敗 → 更新鍵回 409 並自陳已回滾',
          st == 409 and body.get('blocked_by') == 'migrate' and body.get('rolled_back'),
          'status=%s　blocked_by=%s　rolled_back=%s　db_restored=%s'
          % (st, body.get('blocked_by'), body.get('rolled_back'), body.get('db_restored')))
    now = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    check('演練4c 程式碼 reset 回 prev（不是留在拉下來的壞版本 %s）' % sha_bad, now == prev,
          'prev=%s　現在=%s' % (prev[:7], now[:7]))
    post_fp = dep.fingerprint(SIM_DB)
    check('演練4c DB 指紋 before == after（零損失；★比「沒變少」不比定值）',
          dep.same_fp(pre, post_fp), '前 %s ／ 後 %s' % (dep.fp_str(pre), dep.fp_str(post_fp)))
    check('演練4c 回滾後服務照跑 + 健康頁 200', http_health()[0] == 200)
    bp = body.get('backup_path')
    check('演練4c 備份檔真的存在磁碟上（DB 動之前就備好且驗過）',
          bool(bp) and os.path.isfile(bp), bp)

    # ── 4b：成功向 —— 鏈全過 ready_to_restart ──
    run(['git', '-C', SIM_REPO, 'reset', '--hard', prev], timeout=120)
    sha_good = make_remote_version('drill_good.txt', break_migrate=False)
    prev2 = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    pre = dep.fingerprint(SIM_DB)
    st, body = post('/api/system/update', {})
    check('演練4b 核可版 → 更新鍵真的走完可逆鏈（200 ok=True，migrated=True）',
          st == 200 and body.get('ok') and body.get('migrated'),
          'status=%s　ok=%s　new_commit=%s　migrated=%s'
          % (st, body.get('ok'), body.get('new_commit'), body.get('migrated')))
    check('演練4b 備份檔真的存在磁碟上', bool(body.get('backup_path')) and
          os.path.isfile(body.get('backup_path') or ''), body.get('backup_path'))
    now2 = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    check('演練4b 程式碼真的前進了（HEAD 已含遠端新版 %s）' % sha_good, now2 != prev2,
          '%s → %s' % (prev2[:7], now2[:7]))
    merged = run(['git', '-C', SIM_REPO, 'merge-base', '--is-ancestor', sha_good, 'HEAD'])
    check('演練4b 拉到的正是遠端核可版（%s 是 HEAD 的祖先）' % sha_good, merged.returncode == 0)
    check('演練4b 零損失：更新前後指紋相同', dep.same_fp(pre, dep.fingerprint(SIM_DB)),
          '前 %s ／ 後 %s' % (dep.fp_str(pre), dep.fp_str(dep.fingerprint(SIM_DB))))
    # ★口徑：4b 成功後端點會 os._exit(0) 重啟自己；模擬區沒有看門狗把它拉回來
    #   （first_update 只在「原本就有看門狗」時才放回去，而模擬機進場前沒有）→
    #   服務在此結束是**模擬區的預期行為**，不是產品缺陷。129 現場有看門狗會把它拉起來。
    time.sleep(3)
    check('演練4b 端點依約自我重啟（os._exit(0)）→ 舊進程已退出',
          not dep.port_alive(SIM_PORT),
          '★口徑：模擬區無看門狗故不會被拉回；129 現場 start.bat 起的看門狗會拉起來')


def _set_sim_gate(**fields):
    """改**模擬 129 工作副本**的 RELEASE_GATE.json 並 commit（否則前置的工作樹乾淨檢查會擋）。

    ★口徑（R10／D-32／R17，稽核請看這段）：動的是 `D:\\atlas_sim129` 隔離區裡那份**拋棄式副本**，
      **本 repo 的 `00_HANDOFF/RELEASE_GATE.json` 一個位元都沒有被改**——閘門異動屬 PENDING_RELEASE，
      不得自行執行。每場演練開頭的 build_sim_repo() 會整個重建模擬機，故副本的改動不會外溢。
    """
    import json as _j
    gf = os.path.join(SIM_REPO, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as f:
        g = _j.load(f)
    old = {k: g.get(k) for k in fields}
    g.update(fields)
    with open(gf, 'w', encoding='utf-8') as f:
        _j.dump(g, f, ensure_ascii=False, indent=2)
    run(['git', '-C', SIM_REPO, 'add', '00_HANDOFF/RELEASE_GATE.json'], timeout=120)
    run(['git', '-C', SIM_REPO, 'commit', '-m', 'drill: sim gate %s' % fields, '--no-verify'],
        timeout=120)
    return old


def _push_release_variant(rel_sha, mutate, msg):
    """在**隔離模擬區**的 origin/release 上長出一個變體並 force push。回傳新 short sha。

    ★為什麼 6b 非得動 origin 不可（實測踩過，本批）：`_set_sim_gate` 改的是**工作副本**，
      但部署第 5 步的分支橋 `checkout -B release origin/release` 會**把工作樹重設成 release**
      → 我剛 commit 的閘門改動當場被沖掉，末段驗證讀到的還是 release 自己那份。
      （演練 5 之所以能用工作副本，是因為 0-5 跑在**分支橋之前**；末段驗證跑在**之後**。
        ★同一份檔案、兩個時點、兩種結果——**時點沒對，就會測到一個你以為改過、其實沒改的東西**。）
    ★一律從 rel_sha 長出來 + 用完 `_restore_release` 還原，理由同 make_remote_version：
      **每一場演練都要從同一個乾淨起點開始，否則前一場會污染後一場。**
    """
    wt = os.path.join(SIM, 'gatevar')
    rmtree_hard(wt)
    c = run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'release'], timeout=900)
    assert c.returncode == 0, 'clone gatevar 失敗：%s' % (c.stderr or c.stdout)
    r = run(['git', '-C', wt, 'reset', '--hard', rel_sha], timeout=300)
    assert r.returncode == 0, 'reset 回 rel_sha 失敗：%s' % (r.stderr or r.stdout)
    run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', wt, 'config', 'user.name', 'drill'])
    mutate(wt)
    run(['git', '-C', wt, 'add', '-A'], timeout=300)
    run(['git', '-C', wt, 'commit', '-m', msg, '--no-verify'], timeout=300)
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'release'], timeout=600)
    assert pu.returncode == 0, 'push 模擬 origin 失敗：%s' % (pu.stderr or pu.stdout)
    sha = (run(['git', '-C', wt, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    rmtree_hard(wt)
    return sha


def _restore_release(rel_sha):
    """把模擬 origin 的 release 還原回原始起點（用完就還，不留給下一場）。"""
    wt = os.path.join(SIM, 'gatevar_restore')
    rmtree_hard(wt)
    run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'release'], timeout=900)
    run(['git', '-C', wt, 'reset', '--hard', rel_sha], timeout=300)
    pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'release'], timeout=600)
    assert pu.returncode == 0, 'restore release 失敗：%s' % (pu.stderr or pu.stdout)
    rmtree_hard(wt)
    now = (run(['git', '--git-dir', SIM_ORIGIN, 'rev-parse', '--short', 'release']).stdout or '').strip()
    assert now == rel_sha, '還原後 release=%s ≠ %s' % (now, rel_sha)
    return now


def _resolvable(rev, cwd=SIM_REPO):
    return run(['git', '-C', cwd, 'rev-parse', '--verify', '--quiet',
                '%s^{commit}' % rev]).returncode == 0


def drill_last_good():
    """演練 5：`last_good_commit` 不可解析 → **部署鏈不得崩潰**（中樞裁 2026-07-17）。

    斷言目標行為：**不崩潰** ∧ **降級用 prev 錨點**（進場前 HEAD）∧ **記警告繼續**。
    """
    emit('')
    emit('── 演練 5：last_good_commit 不可解析 → 部署鏈不得崩潰（降級 prev 錨點 + 警告續跑）' + '─' * 1)
    build_sim_repo()
    p0 = deploy()
    if not check('演練5 前提：機器已在 deploy_129 交付的狀態（部署成功 → 才有 RELEASE_GATE.json）',
                 deployed(p0), 'deploy exit=%s' % p0.returncode):
        emit('  ※ 前提不成立 → 本場不跑（不製造衍生紅）')
        return

    # ★前提斷言（R6）：測「X 情況下 Y」之前，先斷言 X 真的發生了。
    #   若 deadbee 其實解得出來（例如它剛好是某顆 commit 的前綴），這場就測了個空。
    _set_sim_gate(last_good_commit='deadbee')
    check('演練5 前提：`deadbee` 在模擬 129 的 repo 上**真的**解不出 commit（否則測了個空）',
          not _resolvable('deadbee'),
          'git rev-parse --verify deadbee^{commit} → 非 0')
    # ★這一條證明本場**不是假想情境**，而是 129 首按當天的真實狀態。
    check('演練5 前提：現行 gate 真正的 last_good=`dbbf2cd` 在新 repo 上**同樣**解不出來'
          '（新 repo 血脈已切斷 → 這是真實狀態，不是假想）',
          not _resolvable('dbbf2cd'),
          '模擬 129 repo 與本 repo 皆解不出 dbbf2cd（本 repo 最早 commit ＝ Clean baseline）')

    anchor = (run(['git', '-C', SIM_REPO, 'rev-parse', 'HEAD']).stdout or '').strip()
    pre = dep.fingerprint(SIM_DB)

    p = deploy()
    out = p.stdout or ''
    emit(out[-2200:])

    # ── 目標行為 1：不崩潰 ──
    check('演練5 部署鏈不崩潰：部署本身成功（不是崩潰、不是中止、不是回滾）',
          deployed(p), 'exit %s' % p.returncode)
    check('演練5 不崩潰：沒有劇本外例外、沒有 traceback',
          '劇本外的例外' not in out and 'Traceback' not in out)
    check('演練5 不崩潰：部署照樣走到成功', '[OK] 部署成功' in out)

    # ── 目標行為 2：降級用 prev 錨點 ──
    check('演練5 降級用 prev 錨點：明示印出「降級改用 prev 錨點」且錨點 == 進場前 HEAD',
          '降級改用 prev 錨點' in out and
          'prev_anchor_degraded' in out and anchor[:7] in out,
          '進場前 HEAD=%s' % anchor[:7])

    # ── 目標行為 3：記警告繼續 ──
    warn_lines = [ln for ln in out.splitlines() if ln.strip().startswith('[!]')]
    check('演練5 記警告繼續：警告真的在場（[!] 行），且警告之後鏈**繼續**走完（非中止）',
          len(warn_lines) >= 1 and '[OK] 部署成功' in out,
          '警告 %d 行：%s' % (len(warn_lines), (warn_lines[0].strip()[:70] if warn_lines else '(無)')))
    check('演練5 警告 ≠ 失敗：不可解析的 last_good 沒有讓任何一步變成 [X]',
          '[X] ' not in out, '畫面上零個 [X]')

    # ── 沒有副作用 ──
    post = dep.fingerprint(SIM_DB)
    check('演練5 零損失：跑完前後指紋相同（★口徑：比「沒變少」，不比等於 10,347）',
          dep.same_fp(pre, post), '前 %s ／ 後 %s' % (dep.fp_str(pre), dep.fp_str(post)))
    check('演練5 服務仍在跑 + 健康頁真 HTTP 200', http_health()[0] == 200)

    # ── 紅向實證：last_good **可解析**時，同一條斷言必須轉綠（證明它不是「永遠印警告」）──
    #   否則上面那條「降級」可能只是無條件印一行字，根本沒在讀 last_good（＝假綠）。
    head_now = (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
    _set_sim_gate(last_good_commit=head_now)
    check('演練5-RED 前提：改填一個**解得出來**的 sha（%s）' % head_now, _resolvable(head_now))
    p2 = deploy()
    out2 = p2.stdout or ''
    check('演練5-RED last_good 可解析 → **不再降級、不再印警告**（證明它真的在讀那個值，非永遠警告）',
          deployed(p2) and '降級改用 prev 錨點' not in out2
          and 'last_good_commit 可解析' in out2,
          'exit=%s；0-5 走的是「可解析」分支' % p2.returncode)


VERIFY_USER = 'deploy129_verify'


def _sim_users():
    """模擬庫 sys_users 的**去識別化**摘要：(總筆數, 臨時驗證帳號還剩幾筆)。

    ★絕不回傳/列印真實帳號名（R1／D-01）：fixture 是**真的 ME129 快照**，裡面是**真員工帳號**。
      第一版寫成 `return [r[0] for r in ...]`，於是斷言的 detail 會把真實帳號**整串印進畫面**——
      而演練輸出正是我們會貼進 STATUS 的東西 → **一貼就洩漏，而且是安靜地**。
      ★`data_leak_gate` **掃不到這種洩漏**：它的詞庫是**鞋型名／ART**，不是人名 →
      **閘門不會紅，但真名確實出去了**。而本條要斷言的只是「臨時帳號還在不在」，
      **一個計數就夠了** —— 真名一個字都不需要離開那個 DB。
    """
    c = sqlite3.connect('file:' + SIM_DB.replace('\\', '/') + '?mode=ro', uri=True)
    try:
        total = c.execute('SELECT COUNT(*) FROM sys_users').fetchone()[0]
        left = c.execute('SELECT COUNT(*) FROM sys_users WHERE username=?',
                         (VERIFY_USER,)).fetchone()[0]
        return total, left
    finally:
        c.close()


def drill_verify_button(rel_sha):
    """演練 6：`deploy_129.bat` 末段的**按鍵路徑自動驗證**（中樞 2026-07-17 裁：解 D-35 動作數衝突）。

    要證兩件事：
      6a **成功向**：部署完 → 腳本自己真 HTTP 打 `/api/system/update` → 走完同一條鏈 → 「已是最新」200。
      6b **誠實向**：驗證沒過時，**已成功的部署不得變成 [X]**，而整體結果仍要**據實反映**。
    """
    emit('')
    emit('── 演練 6：按鍵路徑自動驗證（腳本自己按更新鍵；D-35 動作數 ＝ 1）' + '─' * 8)
    build_sim_repo()
    pre = dep.fingerprint(SIM_DB)

    # ── 6a：腳本真的自己按了更新鍵，鏈從頭走到尾 ──
    p = deploy()
    out = p.stdout or ''
    emit(out[-2000:])
    check('演練6a 部署本身成功（三態 0/3）', deployed(p), 'exit %s' % p.returncode)
    check('演練6a 腳本**自己**真 HTTP 打了更新鍵同一端點（登入 200 + 打 /api/system/update）',
          '8-1 真 HTTP 登入' in out and '8-2 更新鍵路徑' in out,
          ' ｜ '.join(ln.strip()[:95] for ln in out.splitlines() if '8-1 真 HTTP' in ln or '8-2' in ln))
    check('演練6a 鏈**從頭走到尾**：拿到發佈閘的具名裁決（非逾時/500/例外）',
          'reason=already_current' in out or 'reason=not_approved' in out,
          [ln.strip()[:95] for ln in out.splitlines() if 'reason=' in ln][:1])
    check('演練6a 零損失：整包跑完前後指紋相同（★比「沒變少」，不比等於 10,347）',
          dep.same_fp(pre, dep.fingerprint(SIM_DB)), dep.fp_str(dep.fingerprint(SIM_DB)))
    _t, _left = _sim_users()
    check('演練6a 臨時驗證帳號**用完已刪**（真查 sys_users 計數；★只回計數、不回帳號名——'
          'fixture 是真 ME129 快照，帳號是真員工；印出來就是洩漏，而 leak gate 掃不到人名）',
          _left == 0, 'sys_users 共 %d 筆，其中 %s = %d 筆' % (_t, VERIFY_USER, _left))
    check('演練6a 服務照跑 + 健康頁真 HTTP 200', http_health()[0] == 200)

    # ── 6a-FINDING-B（回歸守門，P-16 修復後翻面）──────────────────────────────
    #   ★這塊原本固化的是「bug 未修」：斷言今日實得＝not_approved，並用「一顆 commit 無法在
    #     自己的樹裡寫下自己的 sha」機械證明 already_current 在鏡像 release 機上**結構性不可達**
    #     （說明保留於此）：舊設計 approved_commit 住在**被部署的 release 樹**（00_HANDOFF/
    #     RELEASE_GATE.json），鏡像機（HEAD==origin/release、無自有歷史）讀到的永遠是**該 release
    #     commit 建立之前的舊值** → remote(release tip) != approved(舊值) 恆成立 → 恆 not_approved。
    #   ★P-16（D-32 授權）把核可來源與**被部署的 release 樹解耦**——approved 改讀**治理分支
    #     origin/main** 樹上的 RELEASE_GATE.json（D-03：只由中樞在 main 填）。main 上「核可 X」是
    #     一顆在 X **之後**的 commit，它的樹能合法地含有 X → 自我指涉悖論消失，兩條綠路徑可達。
    #   ★因此把契約**翻面成回歸守門**（不是刪檢查）：斷言「FINDING-B 已修」——在鏡像-release
    #     真模擬上 check_release 回 already_current／ok 兩路徑**可達**，並**保留** not_approved 的
    #     安全斷言。bug 若復發（核可來源耦合回 release 樹），這三條會立刻變紅。
    #   ★做法：複用 P-16 自身的真模擬 helper（test_release_gate_mirror：拋棄式 git repo、
    #     **不起服務、不聽任何 port、無真資料**），對鏡像-release 機真跑 check_release(fetch=True)。
    import test_release_gate_mirror as rgm       # 局部引入：module import 會插 flask_backend 到 path
    fb_base = tempfile.mkdtemp(prefix='drill_findingB_', dir=SIM)
    try:
        # 世界：release tip = M（＝核可版 X）、治理分支 origin/main 的 gate approved = M
        w = rgm.build_world(fb_base)
        rel_tree_appr = json.loads(run(['git', '--git-dir', w['origin'], 'show',
                                        'release:00_HANDOFF/RELEASE_GATE.json']).stdout).get('approved_commit')
        check('演練6a-FINDING-B 說明（保留）：被部署的 release 樹內 approved(%s) ≠ release tip(%s)'
              '——樹寫不下自己的 sha（＝舊設計 already_current 不可達的根因）'
              % (str(rel_tree_appr)[:7], w['M']),
              rgm.release_gate._short(rel_tree_appr) != w['M'],
              'release 樹 approved=%s' % rel_tree_appr)
        # 路徑1（修前不可達、今可達）：鏡像 HEAD == 核可版 X → already_current
        mir_cur, _ = rgm.make_mirror(fb_base, w['origin'], w['M'])
        ok_ac, info_ac = rgm.run_gate(mir_cur)
        check('演練6a-FINDING-B ★P-16 已修：鏡像 HEAD=核可版 X(%s) → already_current（修前結構性不可達，今可達）'
              % w['M'],
              (not ok_ac) and info_ac.get('reason') == 'already_current',
              'reason=%s approved=%s remote=%s local=%s'
              % (info_ac.get('reason'), info_ac.get('approved_commit'),
                 info_ac.get('remote_commit'), info_ac.get('local_commit')))
        # 路徑2（修前不可達、今可達）：鏡像落後、X 已核可 → ok（准更新至 X）
        mir_behind, _ = rgm.make_mirror(fb_base, w['origin'], w['W'], name='mirror_behind')
        ok_ok, info_ok = rgm.run_gate(mir_behind)
        check('演練6a-FINDING-B ★P-16 已修：鏡像落後、X 已核可 → ok（第二條路徑亦可達，准更新）',
              ok_ok and info_ok.get('reason') == 'ok',
              'ok=%s reason=%s approved=%s remote=%s local=%s'
              % (ok_ok, info_ok.get('reason'), info_ok.get('approved_commit'),
                 info_ok.get('remote_commit'), info_ok.get('local_commit')))
    finally:
        rgm.release_gate.GOV_BRANCH = 'main'
        rmtree_hard(fb_base)
    # 安全未弱化（保留原拒絕斷言）：release 超前到未核可版、main 仍只核可 M → 仍 not_approved
    fb_na = tempfile.mkdtemp(prefix='drill_findingB_na_', dir=SIM)
    try:
        w2 = rgm.build_world(fb_na, release_ahead=True)
        mir2, _ = rgm.make_mirror(fb_na, w2['origin'], w2['M'])
        ok_na, info_na = rgm.run_gate(mir2)
        check('演練6a-FINDING-B 安全未弱化：release 超前到未核可 N(%s)、main 仍只核可 M(%s) → not_approved'
              % (w2['N'], w2['M']),
              (not ok_na) and info_na.get('reason') == 'not_approved',
              'ok=%s reason=%s approved=%s remote=%s'
              % (ok_na, info_na.get('reason'), info_na.get('approved_commit'),
                 info_na.get('remote_commit')))
    finally:
        rgm.release_gate.GOV_BRANCH = 'main'
        rmtree_hard(fb_na)

    # ── 6b 誠實向（★「失敗不得讓已成功的部署變成 [X]」的紅向實證）──
    #   手法：在**模擬 origin 的 release 上**把 approved_commit 清空 → 分支橋會把它帶進工作樹
    #   → load_gate() 回 None → 鏈回 gate_unreadable → **路徑驗證真的沒過**
    #   （與 6a 的「路徑可用但閘未對齊」是**不同的兩件事**，故意分開測）。
    emit('')
    emit('  ── 6b 誠實向：驗證沒過時，成功的部署不可以被印成 [X] ' + '─' * 12)

    def _wipe_approved(wt):
        gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
        with open(gf, encoding='utf-8') as f:
            g = json.load(f)
        g['approved_commit'] = ''
        with open(gf, 'w', encoding='utf-8') as f:
            json.dump(g, f, ensure_ascii=False, indent=2)

    _push_release_variant(rel_sha, _wipe_approved, 'drill 6b: gate with empty approved_commit')
    build_sim_repo()
    pre2 = dep.fingerprint(SIM_DB)
    p2 = deploy()
    out2 = p2.stdout or ''
    emit(out2[-1800:])
    check('演練6b 前提：驗證真的沒過（閘的 approved_commit 清空 → gate_unreadable，'
          '既非 already_current 也非 not_approved）',
          '按鍵路徑驗證：**未通過**' in out2,
          ' ｜ '.join(ln.strip()[:95] for ln in out2.splitlines() if '8-2' in ln))
    check('演練6b ★部署仍然印「[OK] 部署成功」（沒有因為驗證沒過就被印成失敗）',
          '[OK] 部署成功' in out2)
    check('演練6b ★退出碼 == 3（三態：部署成功但未驗過）——**不是** 1（失敗）、也不是 0（全過）',
          p2.returncode == 3, 'exit %s' % p2.returncode)
    check('演練6b 據實反映：畫面明講「不代表部署失敗」+「這次沒驗出來」+ 要回報',
          '這**不代表部署失敗**' in out2 and '沒驗出來' in out2 and '回報' in out2)
    check('演練6b 沒有回滾：機器留在部署好的新版（驗證沒過不該賠掉一台好機器）',
          '自動回復安全態' not in out2 and dep.same_fp(pre2, dep.fingerprint(SIM_DB)),
          dep.fp_str(dep.fingerprint(SIM_DB)))
    check('演練6b 系統仍可照常用：健康頁真 HTTP 200', http_health()[0] == 200)
    _t, _left = _sim_users()
    check('演練6b 臨時驗證帳號**用完已刪**（真查 sys_users 計數；★只回計數、不回帳號名——'
          'fixture 是真 ME129 快照，帳號是真員工；印出來就是洩漏，而 leak gate 掃不到人名）',
          _left == 0, 'sys_users 共 %d 筆，其中 %s = %d 筆' % (_t, VERIFY_USER, _left))

    # ★用完就還原模擬 origin：不把 6b 的壞閘留給後面的演練 4（潔淨室，見 build_base 註解）。
    back = _restore_release(rel_sha)
    check('演練6b 收尾：模擬 origin 的 release 已還原回起點（不污染後續演練）',
          back == rel_sha, 'release=%s' % back)


def redteam():
    """紅向實證（R6）：抽掉修復/保護必須變紅。斷言若從未紅過，它可能根本沒在測東西。"""
    emit('')
    emit('── 紅向實證：抽掉保護，看它會不會紅 ' + '─' * 33)
    build_sim_repo()

    class A:
        root, db, remote, branch = SIM_REPO, SIM_DB, SIM_ORIGIN, 'release'
        port, dry_run, simulate_fail = SIM_PORT, False, None

    # RED-1 ★最重要的一條：verify_import 到底有沒有在測東西？
    #   在「沒裝依賴」的乾淨 python 上直接叫它 → 必須紅。
    #   若這裡是綠的，代表整個離線依賴機制的驗證是空的（pip 說裝好了就信）。
    # ★用**另一支全新的 venv**：演練 1 已經把 flask 裝進 SIM_PY 了，
    #   拿它來測「沒有 flask 時會不會紅」＝ 前提根本不成立（第一版就是這樣假紅的）。
    red_py = fresh_venv(os.path.join(SIM, 'cleanpy_red'))
    d = dep.Deploy(A())
    d.r['python'] = red_py
    p = run([red_py, '-c', 'import flask'], timeout=60)
    check('RED-1 前提：此刻該 python 確實沒有 flask', p.returncode != 0,
          'import flask exit %s' % p.returncode)
    check('RED-1 抽掉「離線裝依賴」→ import 驗證必須紅', not d.verify_import(),
          '未裝依賴時 verify_import() = False（＝它真的在測東西）')

    # 裝上去之後同一條斷言必須轉綠 → 證明它不是「永遠紅」（假紅同樣有害，CLAUDE.md 坑 3）。
    d2 = dep.Deploy(A())
    d2.r['python'] = red_py
    check('RED-1b 同一支 python 裝上依賴後，同一條斷言轉綠（證明不是調成永遠紅）',
          d2.deps() and d2.verify_import())

    # RED-2：偵測器有沒有在讀 start.bat？還是只是回 PATH 上那支？
    bat = os.path.join(SIM_REPO, 'flask_backend', 'start.bat')
    with open(bat, 'r', encoding='utf-8', errors='replace') as f:
        orig = f.read()
    try:
        with open(bat, 'w', encoding='utf-8') as f:
            f.write(orig.replace(r'python flask_backend\serve.py',
                                 r'"%s" flask_backend\serve.py' % sys.executable))
        exe, detail = dep.detect_interpreter(SIM_REPO)
        check('RED-2 start.bat 改指名絕對路徑 → 偵測必須跟著改（不是回 PATH 那支）',
              exe and os.path.normcase(exe) == os.path.normcase(sys.executable)
              and os.path.normcase(exe) != os.path.normcase(SIM_PY_EXE),
              '偵測得 %s（PATH 上那支是 %s）' % (exe, SIM_PY_EXE))

        with open(bat, 'w', encoding='utf-8') as f:
            f.write('@echo off\r\nREM 這份 start.bat 沒有起 serve.py\r\n')
        exe2, why = dep.detect_interpreter(SIM_REPO)
        check('RED-3 start.bat 裡沒有 serve.py → 偵測必須紅（不臆測）', exe2 is None, why)
    finally:
        with open(bat, 'w', encoding='utf-8') as f:
            f.write(orig)
    # ★這條原本是**假紅**（實測，2026-07-17 第 5 棒）：它期望偵測回 SIM_PY_EXE，但
    #   `detect_interpreter` 解「裸 python」用的是 `where`，而 `where` 吃的是**呼叫它的那個
    #   行程的 PATH**。sim venv 只被推到 PATH 最前面於 `sim_env()` —— 那是 **deploy 子行程**
    #   的環境；這裡是在**演練腳本自己的行程**裡直接呼叫，PATH 上第一順位當然是本機的 python。
    #   → 期望值寫錯，不是偵測器壞了。本條的用意只是「證明它不是永遠紅」（RED-3 剛讓它紅過），
    #     所以正確的期望＝**本行程 PATH 上的第一順位 python**，跟 deploy 子行程無關。
    exe3, d3 = dep.detect_interpreter(SIM_REPO)
    w = [ln.strip() for ln in (run(['where', 'python']).stdout or '').splitlines() if ln.strip()]
    want = os.path.normpath(w[0]) if w else None
    check('RED-3b 還原 start.bat 後偵測轉綠（證明不是永遠紅；★期望＝本行程 PATH 首位，非 sim venv）',
          bool(exe3) and bool(want) and os.path.normcase(exe3) == os.path.normcase(want),
          '偵測得 %s／本行程 where python 首位 %s' % (exe3, want))

    # RED-4：前置的「工作樹乾淨」守門會不會紅？（回滾靠 reset --hard，髒工作樹＝會吃掉現場檔案）
    victim = os.path.join(SIM_REPO, 'flask_backend', 'app.py')
    with open(victim, 'a', encoding='utf-8') as f:
        f.write('\n# drill: 假裝現場有人改過而沒 commit\n')
    p = deploy()
    check('RED-4 工作樹有未提交改動 → 部署必須中止且非 0', p.returncode != 0, 'exit %s' % p.returncode)
    check('RED-4 中止時明說「還沒動到程式碼/DB」', '還沒動到程式碼/DB' in (p.stdout or ''))
    run(['git', '-C', SIM_REPO, 'checkout', '--', 'flask_backend/app.py'])

    # RED-5：清垃圾檔會不會刪錯東西？
    junk0 = os.path.join(SIM_REPO, 'cd')
    junk_real = os.path.join(SIM_REPO, 'start')
    open(junk0, 'w').close()                                   # 0 byte → 該刪
    with open(junk_real, 'w', encoding='utf-8') as f:
        f.write('我不是垃圾，我有內容\n')                        # 非 0 byte → 不准刪
    d5 = dep.Deploy(A())
    d5.clean_junk()
    check('RED-5 0 byte 的 `cd` 被刪掉', not os.path.exists(junk0))
    check('RED-5 同名但有內容的 `start` **沒有**被刪（刪錯檔比留著更糟）',
          os.path.isfile(junk_real) and os.path.getsize(junk_real) > 0,
          '仍在，%d bytes' % (os.path.getsize(junk_real) if os.path.isfile(junk_real) else -1))
    if os.path.isfile(junk_real):
        os.remove(junk_real)

    # RED-6：wheels 真的是離線可用嗎？把 --find-links 指到空目錄（＝包裡沒帶對 wheel 的情境）。
    # ★前提必須先成立（實測踩過，2026-07-17 第 5 棒）：這條原本是**假紅**——
    #   它跑在演練 1/2/3 之後，那時 cleanpy **早就裝好 flask 了**，於是
    #   `pip --no-index --find-links <空目錄>` 只會逐項回 "Requirement already satisfied"
    #   然後**正當地 exit 0** → 部署成功 → 本條紅。**紅的不是包，是這條斷言測了個空**：
    #   「拿掉 wheels 會不會裝不起來」在「已經裝好了」的機器上**根本問不出來**。
    #   → 先重建一支乾淨 venv（＝真的沒有 flask），**斷言前提成立**，再問這個問題。
    #     這就是 CLAUDE.md 坑2 的原話：測「X 情況下 Y」前，先斷言 X 真的發生了。
    fresh_venv(SIM_PY)
    pf = run([SIM_PY_EXE, '-c', 'import flask'], timeout=60)
    check('RED-6 前提：此刻模擬機的 python 確實沒有 flask（否則 pip 會正當地 no-op → 測了個空）',
          pf.returncode != 0, 'import flask exit %s' % pf.returncode)
    p = deploy('--simulate-fail', 'deps')
    check('RED-6 wheels 缺席（--no-index + 空 find-links）→ 必須紅並中止', p.returncode != 0,
          'exit %s' % p.returncode)
    check('RED-6 且有自動回復安全態', '自動回復安全態' in (p.stdout or ''))

    # RED-6b：反向 —— 同一支乾淨 python、**wheels 在場**時必須轉綠。
    #   否則上一條可能是「調成永遠紅」（例如 venv 壞了、python 根本跑不動），
    #   那種紅一樣沒有舉證力。**假紅同樣有害**（R6）。
    p2 = deploy()
    check('RED-6b 同一支乾淨 python + wheels 在場 → 轉綠（證明 RED-6 不是永遠紅）',
          deployed(p2), 'exit %s' % p2.returncode)

    # RED-7：潔淨室斷言（build_base 的炸彈掃描）縮小範圍後，**還在測東西嗎**？
    #   ★這條是本批修「永遠紅」的假紅之後**必須**補的紅向實證（R6／CLAUDE.md 坑3）：
    #     把假紅調成綠，跟把斷言關掉，在畫面上長得一模一樣。差別只有一個：
    #     **真的把炸彈放進去時，它會不會紅。**
    boom_probe = os.path.join(SIM, 'boom_probe')
    rmtree_hard(boom_probe)
    c = run(['git', 'clone', SIM_ORIGIN, boom_probe, '-b', 'release'], timeout=900)
    check('RED-7 前提：潔淨的 release 上，掃描是綠的（migrate.py 內無炸彈）',
          c.returncode == 0 and run(['git', '--git-dir', os.path.join(boom_probe, '.git'),
                                     'grep', '-l', '_drill_boom', 'release', '--',
                                     'flask_backend/migrate.py']).returncode != 0)
    # 真的把演練 4 的炸彈 append 進 migrate.py 並 commit（不是假裝）
    run(['git', '-C', boom_probe, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', boom_probe, 'config', 'user.name', 'drill'])
    with open(os.path.join(boom_probe, 'flask_backend', 'migrate.py'), 'a', encoding='utf-8') as f:
        f.write("\n\nMIGRATIONS.append({'id': 'M999" + "_drill_boom', 'desc': 'red-7', "
                "'sql': ['NOT VALID SQL']})\n")
    run(['git', '-C', boom_probe, 'add', '-A'], timeout=300)
    run(['git', '-C', boom_probe, 'commit', '-m', 'red-7: real bomb in migrate.py',
         '--no-verify'], timeout=300)
    hit = run(['git', '--git-dir', os.path.join(boom_probe, '.git'), 'grep', '-l',
               '_drill_boom', 'HEAD', '--', 'flask_backend/migrate.py'])
    check('RED-7 ★把演練 4 的真炸彈 append 進 migrate.py → 掃描必須紅（證明縮小範圍後仍在測東西，'
          '不是調成永遠綠）', hit.returncode == 0,
          'git grep 在 migrate.py 命中 M999_drill_boom → returncode=%s' % hit.returncode)
    rmtree_hard(boom_probe)


def offline_proof():
    """D-36：現場不連網也要裝得起來。--no-index 已排除 PyPI；這裡再證 wheels 覆蓋面。"""
    emit('')
    emit('── wheels 覆蓋面 ' + '─' * 50)
    ws = sorted(os.listdir(os.path.join(PACK, 'wheels')))
    ms = sorted(re.search(r'-(cp\d+)-', w).group(1) for w in ws if w.startswith('markupsafe'))
    check('wheels 內含 markupsafe 多個 cp 版本（C 擴充，wheel 綁 cp 版本；服務直譯器版本未知）',
          len(ms) >= 4, '帶了 %d 個：%s' % (len(ms), '、'.join(ms)))
    pure = [w for w in ws if 'none-any' in w]
    check('flask/werkzeug/jinja2/click/itsdangerous/waitress 為 pure-python（none-any，不綁 cp）',
          all(any(w.startswith(n) for w in pure)
              for n in ('flask-', 'werkzeug-', 'jinja2-', 'click-', 'itsdangerous-', 'waitress-')),
          '共 %d 個 none-any wheel' % len(pure))
    req = os.path.join(ROOT, 'flask_backend', 'requirements.txt')
    with open(req, encoding='utf-8') as f:
        names = [re.split(r'[><=]', ln.strip())[0].replace('-', '_').lower()
                 for ln in f if ln.strip() and not ln.startswith('#')]
    missing = [n for n in names if not any(w.lower().replace('-', '_').startswith(n + '_')
                                           or w.lower().replace('-', '_').startswith(n + '-') for w in ws)]
    check('requirements.txt 每一項在 wheels 內都有對應檔', not missing,
          '缺：%s' % missing if missing else '%d 項全數在場' % len(names))


def main():
    if os.environ.get('ATLAS_DRILL') != '1':
        emit('[X] 請先 set ATLAS_DRILL=1（本演練會起服務、動隔離區的庫）')
        return 2
    for p, what in ((OLD_TREE_REPO, '舊樹來源 repo'), (FIXTURE, 'fixture 庫')):
        if not os.path.exists(p):
            emit('[X] 找不到%s：%s' % (what, p))
            return 2
    os.makedirs(SIM, exist_ok=True)
    emit('=' * 72)
    emit('deploy_129 驗收閘門 —— 模擬 ME129 整包真跑')
    emit('=' * 72)
    ffp = fixture_fp()
    emit('模擬區  ：%s' % SIM)
    emit('fixture ：%s' % FIXTURE)
    emit('★口徑   ：fixture 實測 ie_process=%s／actual-header=%s／Σ=%s'
         % (ffp['ie_process_rows'], ffp['actual_headers'], ffp['actual_sum']))
    emit('          ＝ ME129 **較早期快照**，**不等於**現場現值（10,347／18／1920.18）。')
    emit('          → 真尺寸真形狀 fixture，非現場現值的複製；零損失斷言比「前後相同」，不比某個定值。')
    emit('隔離 port：%d（絕不用 5000）' % SIM_PORT)
    emit('')

    try:
        rel = build_base()
        drill_happy(rel)
        drill_idempotent(rel)
        # ★順序有意義：演練 3 必須在演練 4 **之前**。演練 4 會把新版本 push 進模擬 origin，
        #   跑完之後 origin/release 已不是原始的 dd4ee0c → 演練 3 會橋到被污染的 release，
        #   斷言全部失去意義（實得：演練 3 曾橋到 e2850ab＝演練 4 造出來的 drill_good）。
        drill_rollback()
        # ★演練 5／6 排在演練 4 **之前**，理由同上：演練 4 會 force push 新版本到模擬 origin，
        #   跑完之後 origin/release 已不是原始的 rel_sha。演練 5／6 只動模擬機**工作副本**的
        #   閘門檔（每場開頭 build_sim_repo() 會整個重建），**不碰模擬 origin** → 不污染後續。
        drill_last_good()          # ★中樞 2026-07-17 追加：last_good 不可解析不得崩潰
        drill_verify_button(rel)   # ★中樞 2026-07-17 追加：末段按鍵路徑自動驗證
        drill_update_button(rel)   # ★真按更新鍵（中樞 2026-07-17 追加的驗收合約）
        redteam()
        offline_proof()
    finally:
        dep.stop_service(SIM_PORT, timeout=20)

    emit('')
    emit('=' * 72)
    reds = [r for r in RESULTS if not r[1]]
    for n, ok, d in RESULTS:
        if not ok:
            emit('  [RED] %s　— %s' % (n, d))
    emit('結果：%d/%d 綠，%d 紅' % (len(RESULTS) - len(reds), len(RESULTS), len(reds)))
    emit('=' * 72)
    return 1 if reds else 0


if __name__ == '__main__':
    sys.exit(main())
