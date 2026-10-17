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
  | 包 | 桌面上那顆雙擊包 | **`build_129_pack.py` 現建的真包**（有 `MANIFEST.json` ＋ `release.bundle`） | preflight **0-5 包完整性**逐檔對 sha256（規格 4-1）——repo 的 `deploy_129` 目錄**不是一顆包** |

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

紅向框架(工單 20261017 第十六項第 1 件;F 組改造):12 個紅向一律走 tools/redframe.py ——
  機制層 RF.replace_once(錨點恰好一處)／破壞是否真的下成功(排程真的刪掉、工作樹真的髒、flask 真的不在);
  行為層 RF.judge(被測斷言在正向那一輪必須綠、紅向那一輪觀測值必須變且翻紅)。
  原本「前提不成立 → 本場不跑」的(演練 4、5、6b)改成照跑、由框架逐條判。
  結束印「紅向框架:」並寫 _redframe_out/test_deploy_129_drill.txt 與 _report.json。
  只看清單、不起演練:python test_deploy_129_drill.py --redframe-static(依構造就無效的照判,其餘記未跑與原因)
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
# ★PACKSRC ＝ 包的**原始碼**（repo 的 deploy_129 目錄），★只拿來 import 助手常式
#   （fingerprint／port_alive／stop_service）。★它**不是一顆包**：裡面沒有 MANIFEST.json、
#   也沒有 release.bundle。★★真正被測的那份碼一律從下面的 PACK（真包）以**子行程**跑。
PACKSRC = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACKSRC)
import _deploy_129 as dep  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件;F 組改造)

# ── 紅向框架(F 組):本檔全部紅向的清單(名稱, 被測斷言 id)。跑到的走 RF.judge,沒跑到的照實記「未跑」 ──
RF_FILE = 'test_deploy_129_drill.py'
RF_CATALOG = [
    ('紅向4a 排程沒註冊', '4-trigger'),
    ('演練5-RED last_good 可解析', '5-degrade'),
    ('紅向6 舊合約字樣', '6-oldcontract'),
    ('紅向6b 治理閘核可別顆', '6-82'),
    ('紅向6c 端點退回舊行為', '6-83'),
    ('RED-1 沒裝依賴', 'verify_import'),
    ('RED-2 start.bat 指名絕對路徑', 'detect'),
    ('RED-3 start.bat 沒有 serve.py', 'detect'),
    ('RED-4 工作樹有未提交改動', 'deploy-ok'),
    ('RED-5 清垃圾檔', 'clean_junk'),
    ('RED-6 wheels 缺席', 'deploy-ok'),
    ('RED-7 migrate.py 放真炸彈', 'boom-scan'),
]
# 依構造就無效的(不必跑也判得出;跑的時候同樣走這條)
# ★AF 修(2026-10-17):原本三條(紅向6 / RED-5 / RED-7)依構造判無效 —— 紅向6 改判作廢待裁(見 RF_VOID),
#   RED-5 / RED-7 改成真破壞(見 sb_red5 / sb_red7),這張表清空。
RF_STRUCTURAL = {}
VERDICTS = []


def rf_verdict(name, target, base_rows, red_rows, mech=None):
    if name in RF_VOID:                       # AF 修:保護已不在產品碼 → 作廢待裁,不判、不計入
        emit('  [作廢待裁] %s:%s' % (name, RF_VOID[name][:160]))
        return None
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    check('%s:%s' % (name, v.line()), v.counted)
    return v


def rf_write_out(fname, verdicts, catalog, unrun_why, notes=None, group='F'):
    """逐紅向結果寫進 _redframe_out/<檔名>.txt 與 _redframe_out/_report.json;catalog 裡沒有判決的記「未跑」。"""
    out_dir = os.path.join(ROOT, '_redframe_out')
    os.makedirs(out_dir, exist_ok=True)
    got = {}
    for v in verdicts:
        got.setdefault(v.name, v)
    reds = []
    for name, target in catalog:
        v = got.pop(name, None)
        if name in RF_VOID:                   # AF 修:作廢待裁(保護已不在),不計入
            reds.append({'name': name, 'target': str(target), 'state': '作廢待裁', 'why': RF_VOID[name]})
        elif v is not None:
            reds.append({'name': name, 'target': str(target), 'state': v.state, 'why': v.why})
        else:
            reds.append({'name': name, 'target': str(target), 'state': '未跑', 'why': (notes or {}).get(name) or unrun_why})
    for v in got.values():
        reds.append({'name': v.name, 'target': str(v.target), 'state': v.state, 'why': v.why})
    n = {k: sum(1 for r in reds if r['state'] == k) for k in ('有效', '無效', '沒紅', '未跑', '作廢待裁')}
    head = '%s 紅向 %d 個:有效 %d / 無效 %d / 沒紅 %d / 未跑 %d / 作廢待裁 %d' % (fname, len(reds), n['有效'], n['無效'], n['沒紅'], n['未跑'], n['作廢待裁'])
    with open(os.path.join(out_dir, fname.replace('.py', '') + '.txt'), 'w', encoding='utf-8') as f:
        f.write(head + '\n')
        for r in reds:
            f.write('[%s] %s(被測 %s):%s\n' % (r['state'], r['name'], r['target'], r['why']))
    rp = os.path.join(out_dir, '_report.json')
    try:
        rep = json.load(open(rp, encoding='utf-8'))
    except Exception:
        rep = {'group': group, 'files': []}
    rep['group'] = group
    rep['files'] = [x for x in rep.get('files', []) if x.get('file') != fname] + [{'file': fname, 'reds': reds}]
    with open(rp, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(head)
    return reds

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
SIM_FB = os.path.join(SIM_REPO, 'flask_backend')
SIM_SELFCHECK = os.path.join(SIM_FB, 'data', 'nightly_selfcheck.json')
SIM_DESKTOP = os.path.join(SIM, 'desktop')            # 鏡像 129 的桌面：★包放這裡
# ★★G-70（C-818）：`PACK` 從「repo 的 deploy_129 目錄」改成「`build_129_pack.py` **建出來的那顆包**」。
#   ★理由不是為了讓誰變綠：C-817 依規格 **4-1** 在 preflight 加了 **0-5 包完整性**（逐檔對
#   `MANIFEST.json` 的 sha256），★而 repo 目錄本來就不是一顆包（沒有 MANIFEST.json、沒有
#   release.bundle）⇒ 對著它跑**必然**停在 0-5（C-817 實測：ok=False／stage=preflight／bridge 呼叫 0 次）。
#   ★★正解是讓演練對著**真包**跑，★**不是**把 0-5 放寬 —— 為了讓一支演練變綠去放寬判準，
#   正是這顆庫自己記過的病。★而這樣改同時把現場那條路整條納進來：桌面 → 包 → _pack_main.py。
PACK = os.path.join(SIM_DESKTOP, 'deploy_129')        # ★真包（每趟演練開場現建）
# ★drill 名的排程：跑完自刪，絕不碰真機的「Atlas 每日備份」「SmartPN 每晚自動更新」。
DRILL_BACKUP_TASK = 'atlas_deploy_drill_backup'
DRILL_NIGHTLY_TASK = 'atlas_deploy_drill_nightly'

# ★C-1458:演練建/刪排程一律走 sched_guard(逐名白名單 + 註冊紀錄);紀錄檔固定在 temp,跨輪次保留,收尾清理才認得出「這是我建的」。
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import sched_guard as sg                                  # noqa: E402
SCHED_LEDGER = os.path.join(tempfile.gettempdir(), 'atlas_deploy_drill_sched_ledger.jsonl')
os.environ['ATLAS_SCHED_LEDGER'] = SCHED_LEDGER


def _sg_run(a):
    return subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace')


def drill_task_create(argv):
    r, refused, msg = sg.create_task(_sg_run, argv, who='drill')
    if refused:
        raise AssertionError(msg)
    return r


def drill_task_delete(name):
    r, refused, msg = sg.delete_task(_sg_run, name, who='drill')
    return r

DRILL_RUNAS = os.environ.get('USERNAME') or 'drilluser'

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
    boom_hit = scan_boom(SIM_ORIGIN, 'release')          # AF 修:單一實作,RED-7 打的就是這一支
    marks = run(['git', '--git-dir', SIM_ORIGIN, 'ls-tree', '--name-only', 'release'])
    dirty = [x for x in (marks.stdout or '').splitlines() if 'drill_' in x]
    assert not boom_hit and not dirty, (
        '模擬 origin 的 release 帶著演練殘骸（migrate.py 內 _drill_boom hit=%s／marker=%s）→ '
        '這是上一輪演練 4 崩在 push 之後留下的，不是包的問題。'
        '請先 rmtree 模擬區再跑。' % (boom_hit, dirty))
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
    """★驅動的是**正式入口實際會跑的那支**（`_pack_main.py`），不是驅動助手 `_deploy_129.py`
    （中樞裁定 2026-07-24#1 修閘門合約）：`deploy_129.bat` 呼叫的就是 `_pack_main.py`。
    對著助手跑，測到的是**沒有人會執行的路徑**——那是閘門最容易變成裝飾品的方式。
    """
    cmd = [sys.executable, os.path.join(PACK, '_pack_main.py'),
           '--root', SIM_REPO, '--db', SIM_DB, '--remote', SIM_ORIGIN,
           '--branch', 'release', '--port', str(SIM_PORT),
           '--log', os.path.join(SIM, 'run.log')] + list(extra)
    env = {'ATLAS_BACKUP_TASK_NAME': DRILL_BACKUP_TASK,
           'ATLAS_NIGHTLY_TASK_NAME': DRILL_NIGHTLY_TASK,
           'ATLAS_NIGHTLY_RUNAS': DRILL_RUNAS,
           'ATLAS_SELFCHECK_WAIT': os.environ.get('ATLAS_DRILL_SELFCHECK_WAIT') or '60'}
    env.update(kw.get('env', {}))
    return run(cmd, cwd=SIM, timeout=2400, env=sim_env(**env))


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
    # ★成功行的字樣隨入口改版（`_pack_main`：「[OK] 已橋到核可版」）——比對字樣要跟著改，
    #   否則測到的是**上一版的畫面**（這正是本次修閘門要清掉的形狀）。
    check('演練1 畫面出現成功行（[OK] 已橋到核可版／[OK] 部署成功）',
          ('[OK] 已橋到核可版' in (p.stdout or '')) or ('[OK] 部署成功' in (p.stdout or '')))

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


def _sched_can_dispatch_it():
    """機械探針：本機的工作排程器**派不派得動 /it（互動權杖）排程**。

    ★實得（2026-07-24，機器 A）：`/it` 任務一律停在 `Queued`、**執行體一個字都沒跑**。
      不探這一下，整場會把「Windows 沒派工」讀成「更新鍵壞了」——**錯的診斷比沒有診斷更貴**。
    """
    import time as _t
    bat = os.path.join(SIM, 'itprobe.bat')
    log = os.path.join(SIM, 'itprobe.log')
    with open(bat, 'w', encoding='ascii', newline='\r\n') as f:
        f.write('@echo off\r\necho ran >> "%s"\r\nexit /b 0\r\n' % log)
    try:
        os.remove(log)
    except OSError:
        pass
    tn = 'atlas_deploy_drill_itprobe'
    drill_task_create(['schtasks', '/create', '/tn', tn, '/tr', '"%s"' % bat, '/sc', 'daily',
                       '/st', '23:59', '/ru', DRILL_RUNAS, '/it', '/f'])
    subprocess.run(['schtasks', '/run', '/tn', tn], capture_output=True,
                   encoding='utf-8', errors='replace')
    deadline = _t.time() + 20
    ran = False
    while _t.time() < deadline:
        if os.path.isfile(log):
            ran = True
            break
        _t.sleep(1)
    drill_task_delete(tn)
    return ran


def _run_nightly_exec(timeout=1800):
    """跑**排程指向的同一支執行體**（`nightly_update.bat`）。

    ★口徑（R10）：本機派不動 /it（見 `_sched_can_dispatch_it`）→ 「Windows 派工」那一段
      在這裡**驗不到**，據實列未驗項；其餘全鏈（安全鏈、回滾、自檢頁）都真跑。
    """
    bat = os.path.join(SIM_FB, 'nightly_update.bat')
    env = {k: v for k, v in os.environ.items() if not k.startswith('ATLAS_')}
    env['ATLAS_DRILL'] = '1'
    env['ATLAS_PORT'] = str(SIM_PORT)
    env['ATLAS_DB'] = SIM_DB
    env['ATLAS_NIGHTLY_TASK_NAME'] = DRILL_NIGHTLY_TASK
    env['ATLAS_BACKUP_TASK_NAME'] = DRILL_BACKUP_TASK
    env['ATLAS_NIGHTLY_RUNAS'] = DRILL_RUNAS
    return subprocess.run([bat], cwd=SIM_FB, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=timeout, env=env)


def _selfcheck_latest():
    import json as _j
    try:
        with open(SIM_SELFCHECK, encoding='utf-8') as f:
            return (_j.load(f) or {}).get('latest')
    except Exception:
        return None


def drill_update_button(rel_sha):
    """演練 4：**真按更新鍵 —— 單一通道合約**（中樞 2026-07-20 改鏈、2026-07-24 裁定修本閘門）。

    ★合約已換（這是本次修的核心）：`/api/system/update` **不再在服務進程內跑 git**
      （服務身分＝SYSTEM，沒有現場使用者的 GCM 憑證 → 更新永遠失敗），改成**觸發 D-48 的 ie5 排程**，
      結果寫進 `nightly_selfcheck.json`。舊斷言（回 200 `already_current`／403 `not_approved`）
      **永遠不會再成立**，拿它驗新碼＝**假紅**。

    ★本場只驗**契約邊界**（不與 `test_deploy_129_pack_drill.py` 重複；分工寫在 STATUS）：
      4a 排程**沒註冊** → 按鍵必須**明講叫不動**（503 `blocked_by=trigger`），服務照跑、資料不動
      4b 排程**已註冊** → 按鍵回 200 `triggered`，且**那條鏈真的跑得完**（自檢頁出現新結果 no-op）
      「有新版成功／中途失敗自動退回」兩個劇本由交付驗收那支負責（避免兩份帳）。
    """
    emit('')
    emit('── 演練 4：真按更新鍵（單一通道：觸發 ie5 排程 → 輪詢自檢頁）' + '─' * 6)

    # ★潔淨室：前面的演練會在模擬 origin 上留下 release 變體 → 發佈閘會判 not_approved，
    #   於是 4b 的結果變成 `skipped`（等待核可）而不是 `no-op`。**那是上一場的殘骸，不是本場的事實。**
    #   （實得：第一次跑就是這樣紅的 —— 演練必須每次從同一個起點開始，否則它不是演練，是抽籤。）
    _restore_release(rel_sha)
    _set_gov_approve(rel_sha)      # 治理閘也要歸零（模擬 origin 是沿用的，見該函式註解）
    build_sim_repo()
    p0 = deploy()
    if not check('演練4 前提：機器已在包交付的狀態（部署成功 + 健康頁 200）',
                 deployed(p0) and http_health()[0] == 200,
                 'deploy exit=%s　health=%s' % (p0.returncode, http_health()[0])):
        # 紅向框架改造:原本前提不成立就整場不跑;改成照跑,由框架逐條判(前提紅 → 被測斷言正向也會紅 → 判無效)
        emit('  ※ 演練4 前提不成立 → 照跑,紅向交框架判')

    seed = run([SIM_PY_EXE, '-c',
                'import sys;sys.path.insert(0,r"%s");import database as db;'
                'r=db.create_user("drill_admin","Drill Admin","admin","drill123");print(r)'
                % SIM_FB], cwd=SIM_FB, timeout=300, env=sim_env(ATLAS_DB=SIM_DB))
    out = (seed.stdout or '') + (seed.stderr or '')
    check('演練4 前提：模擬庫種出 admin 帳號（真登入用）',
          "'ok': True" in out or 'UNIQUE' in out, out.strip()[:160])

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

    # ── 4a：排程沒註冊 → 必須明講叫不動（★這就是新合約的紅向）──
    drill_task_delete(DRILL_NIGHTLY_TASK)
    # 紅向框架機制層:破壞(刪排程)必須真的下成功 —— 排程還查得到 = 破壞沒下成功
    _q4 = subprocess.run(['schtasks', '/query', '/tn', DRILL_NIGHTLY_TASK], capture_output=True,
                         encoding='utf-8', errors='replace')
    mech_4a = None if _q4.returncode != 0 else '破壞沒下成功:刪排程後 %s 仍查得到' % DRILL_NIGHTLY_TASK
    pre = dep.fingerprint(SIM_DB)
    st, body = post('/api/system/update', {})
    red_4a = [('4-trigger', st == 200 and body.get('triggered') is True, (st, body.get('triggered'), body.get('blocked_by')))]
    check('演練4a 排程未註冊 → 更新鍵回 503 `blocked_by=trigger`（明講叫不動，不是靜默成功）',
          st == 503 and body.get('blocked_by') == 'trigger',
          'status=%s　blocked_by=%s　error=%s' % (st, body.get('blocked_by'),
                                                  str(body.get('error'))[:80]))
    check('演練4a 被擋時服務照跑（現場不中斷）', dep.port_alive(SIM_PORT) and http_health()[0] == 200)
    check('演練4a 被擋時 DB 指紋未變（一根手指都沒動）', dep.same_fp(pre, dep.fingerprint(SIM_DB)),
          dep.fp_str(dep.fingerprint(SIM_DB)))

    # ── 4b：註冊回來 → 按鍵觸發，且那條鏈真的跑得完 ──
    reg = run([SIM_PY_EXE, os.path.join(SIM_FB, 'nightly_update.py'), '--register',
               '--root', SIM_REPO], timeout=300,
              env=sim_env(ATLAS_NIGHTLY_TASK_NAME=DRILL_NIGHTLY_TASK,
                          ATLAS_NIGHTLY_RUNAS=DRILL_RUNAS))
    check('演練4b 前提：每晚更新排程註冊成功（非 SYSTEM、指向 nightly_update.bat）',
          reg.returncode == 0, ((reg.stdout or '') + (reg.stderr or '')).strip().splitlines()[-1][:140]
          if ((reg.stdout or '') + (reg.stderr or '')).strip() else 'rc=%s' % reg.returncode)
    prev = (_selfcheck_latest() or {}).get('time', '')
    st, body = post('/api/system/update', {})
    check('演練4b 排程已註冊 → 更新鍵回 200 `triggered`（單一通道：不在服務內跑 git）',
          st == 200 and body.get('triggered') is True,
          'status=%s　task=%s' % (st, body.get('task')))
    # 紅向框架:4b(排程在)= 正向那一輪;4a(排程刪掉)= 紅向那一輪;被測 = 同一條「更新鍵回 200 triggered」
    base_4b = [('4-trigger', st == 200 and body.get('triggered') is True, (st, body.get('triggered'), body.get('blocked_by')))]
    rf_verdict('紅向4a 排程沒註冊', '4-trigger', base_4b, red_4a, mech_4a)
    dispatched = _sched_can_dispatch_it()
    entry, via = None, ''
    if dispatched:
        import time as _t
        t0 = _t.time()
        while _t.time() - t0 < 240:
            latest = _selfcheck_latest()
            if latest and latest.get('time') and latest.get('time') != prev:
                entry, via = latest, 'scheduler'
                break
            _t.sleep(3)
    if entry is None:
        _run_nightly_exec()
        entry, via = _selfcheck_latest(), 'direct'
    check('演練4b 那條鏈真的跑得完並寫下結果（途徑=%s）' % via, bool(entry),
          'result=%s reason=%s' % ((entry or {}).get('result'), (entry or {}).get('reason')))
    check('演練4b 現場已在核可版 → 結果＝no-op（already_current）',
          (entry or {}).get('result') == 'no-op',
          'result=%s' % (entry or {}).get('result'))
    check('演練4b 跑完後 HEAD 未變、指紋未變、服務仍 200',
          (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'HEAD']).stdout or '').strip()
          == (run(['git', '-C', SIM_REPO, 'rev-parse', '--short', 'origin/release']).stdout or '').strip()
          and dep.same_fp(pre, dep.fingerprint(SIM_DB)) and http_health()[0] == 200,
          dep.fp_str(dep.fingerprint(SIM_DB)))
    if not dispatched:
        check('★未驗項（據實記，非綠非紅）：本機派不動 /it 排程 → 「Windows 派工」那一段驗不到',
              True, '探針：/it 任務 Queued 不執行；本場改跑排程指向的同一支執行體')
    drill_task_delete(DRILL_NIGHTLY_TASK)
    drill_task_delete(DRILL_BACKUP_TASK)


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


def _set_gov_approve(sha):
    """把**模擬 origin 的治理分支（main）**的 `approved_commit` 設成 sha，並回傳原值。

    ★為什麼需要它：`release_gate` 讀的是 `origin/main` 上的閘（P-16 治理解耦），而本演練的
      模擬 origin 是**沿用**的（`build_base` 只在不存在時 bare clone）→ 上一輪留下的核可值會
      一路影響本輪的 8-2 判定。**沿用的環境要主動歸零，不能假設它是乾淨的。**
    """
    import json as _j
    wt = os.path.join(SIM, 'govset')
    rmtree_hard(wt)
    c = run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'main'], timeout=900)
    if c.returncode != 0:
        return None
    gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
    with open(gf, encoding='utf-8') as f:
        g = _j.load(f)
    old = g.get('approved_commit')
    g['approved_commit'] = sha
    g['approved_branch'] = 'release'
    with open(gf, 'w', encoding='utf-8') as f:
        _j.dump(g, f, ensure_ascii=False, indent=2)
    run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
    run(['git', '-C', wt, 'config', 'user.name', 'drill'])
    run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
    run(['git', '-C', wt, 'commit', '-m', 'drill gov: approve %s' % sha, '--no-verify'])
    run(['git', '-C', wt, 'push', '--force', 'origin', 'main'], timeout=600)
    rmtree_hard(wt)
    return old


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
        # 紅向框架改造:原本前提不成立就整場不跑;改成照跑,由框架逐條判
        emit('  ※ 前提不成立 → 照跑,紅向交框架判')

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
    # ★成功行的字樣隨入口改版（`_pack_main`：「已橋到核可版／系統已在新版上跑」）——
    #   比對字樣要跟著改，否則測到的是**上一版的畫面**（這正是本次修閘門要清掉的形狀）。
    check('演練5 不崩潰：部署照樣走到成功',
          ('[OK] 已橋到核可版' in out) or ('[OK] 部署成功' in out))

    # ── 目標行為 2：降級用 prev 錨點 ──
    check('演練5 降級用 prev 錨點：明示印出「降級改用 prev 錨點」且錨點 == 進場前 HEAD',
          '降級改用 prev 錨點' in out and
          'prev_anchor_degraded' in out and anchor[:7] in out,
          '進場前 HEAD=%s' % anchor[:7])

    def _degrade_row(o):
        got = ['降級改用 prev 錨點' in o, 'prev_anchor_degraded' in o, anchor[:7] in o]
        return [('5-degrade', all(got), got)]
    base_5 = _degrade_row(out)

    # ── 目標行為 3：記警告繼續 ──
    warn_lines = [ln for ln in out.splitlines() if ln.strip().startswith('[!]')]
    check('演練5 記警告繼續：警告真的在場（[!] 行），且警告之後鏈**繼續**走完（非中止）',
          len(warn_lines) >= 1 and (('[OK] 已橋到核可版' in out) or ('[OK] 部署成功' in out)),
          '警告 %d 行：%s' % (len(warn_lines), (warn_lines[0].strip()[:70] if warn_lines else '(無)')))
    # ★口徑（本次修閘門時更正）：要驗的是「**部署鏈**（步驟 0–7）沒有任何一步變成 [X]」。
    #   步驟 8（更新鍵驗證）是**非回滾步**，它印 [X] 代表「這次沒驗到」而**不是**部署失敗——
    #   把它算進來，等於用一個無關的事實去判 last_good 降級有沒有壞事。
    chain = out.split('── 更新鍵路徑自動驗證')[0]
    check('演練5 警告 ≠ 失敗：不可解析的 last_good 沒有讓**部署鏈（0–7 步）**任何一步變成 [X]',
          '[X] ' not in chain,
          '部署鏈內 [X] 數＝%d（步驟 8 另計，見上註）' % chain.count('[X] '))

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
    # 紅向框架:被測 =「降級用 prev 錨點」那條;紅向那一輪(last_good 可解析)它必須翻紅
    rf_verdict('演練5-RED last_good 可解析', '5-degrade', base_5, _degrade_row(out2),
               None if _resolvable(head_now) else '破壞沒下成功:改填的 %s 解不出 commit' % head_now)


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
    """演練 6：包**自己按更新鍵**那一步的合約（單一通道版；中樞裁定 2026-07-24#1 修）。

    ★驗的是「包跑完之後，畫面上那幾行到底代表什麼」：
      8-2 GET `version_status` → 發佈閘/fetch/憑證鏈通不通（reason）
      8-3 POST `update`        → **真的觸發**了排程嗎（200 triggered）
      8-4 輪詢 `selfcheck`     → 排程**真的跑完**了嗎、結果是什麼
    ★三個事實分開判（R10）：合成一個的話，「排程沒註冊」會被誤讀成「更新鍵壞了」。
    ★本機派不動 /it → 8-4 會據實印「等 Ns 未見新的自檢結果」並讓整包退 3
      （**部署仍成功**）。本場斷言的是**這個行為本身是對的**，不是要求它一定綠。
    """
    emit('')
    emit('── 演練 6：包自己按更新鍵那一步的合約（8-2／8-3／8-4 三個事實分開判）' + '─' * 2)
    # ★潔淨室（兩件事都要做，缺一 8-2 就會判 not_approved 而那是殘骸不是事實）：
    #   ① release 還原回起點（前一場的變體會留在模擬 origin 上）
    #   ② **治理分支的 approved_commit 也要對齊**——`release_gate` 讀的是 `origin/main` 的閘，
    #      而模擬 origin 是**沿用**的（build_base 只在不存在時才 bare clone），
    #      上一輪 6b 的 `deadbee` 有可能留在那裡。**沿用的環境要主動歸零，不能假設乾淨。**
    _restore_release(rel_sha)
    _set_gov_approve(rel_sha)
    build_sim_repo()
    # ★不要在這裡預先註冊排程（第一版寫錯了，實得 rc=2）：此刻鏡像機還停在**舊樹**，
    #   `flask_backend/nightly_update.py` 根本還不存在——它是橋接之後才有的。
    #   而且**包自己的步驟 N 就會註冊**（順序：註冊 → 才驗更新鍵），所以這裡什麼都不用做。
    p = deploy()
    out = (p.stdout or '') + (p.stderr or '')
    check('演練6 部署本身成功（三態 0/3）', deployed(p), 'exit %s' % p.returncode)
    check('演練6 8-2 有跑：發佈閘/fetch/憑證鏈的判定有印出來（含 reason）',
          '8-2 發佈閘/fetch/憑證鏈' in out,
          [l.strip()[:110] for l in out.splitlines() if '8-2 發佈閘' in l][:1])
    check('演練6 8-3 有跑：真的對 /api/system/update 打了一次（單一通道觸發）',
          '8-3 真按更新鍵' in out,
          [l.strip()[:110] for l in out.splitlines() if '8-3 真按更新鍵' in l][:1])
    triggered_ok = '[OK] 8-3 真按更新鍵' in out
    check('演練6 8-3 的結果是「觸發成功」（排程在、schtasks 叫得動）', triggered_ok,
          '若這裡紅，代表排程沒註冊上——**不是更新鍵壞了**')
    check('演練6 8-4 有跑：輪詢自檢頁看排程有沒有跑完（不論綠紅都要有這一行）',
          '8-4 排程' in out, [l.strip()[:110] for l in out.splitlines() if '8-4 排程' in l][:1])
    check('演練6 8-5 臨時驗證帳號用完刪掉（斷言殘留數 == 0）',
          '[OK] 8-5 臨時驗證帳號已刪除' in out,
          [l.strip()[:90] for l in out.splitlines() if '8-5 臨時驗證帳號' in l][:1])
    # ★舊合約殘留檢查：整份輸出裡**不得**再出現舊斷言的字樣（那是單一通道之前的合約）
    check('★紅向6（合約回歸防線）：輸出裡不得再出現舊合約字樣「已是最新／200」那條斷言',
          '更新鍵路徑：真 HTTP /api/system/update → 已是最新（200）' not in out,
          '舊合約若復活，這條會紅')
    # 紅向框架:這條沒有下任何破壞 → 依構造判無效(機制層記原因)
    _r6 = [('6-oldcontract', '更新鍵路徑：真 HTTP /api/system/update → 已是最新（200）' not in out, None)]
    rf_verdict('紅向6 舊合約字樣', '6-oldcontract', _r6, _r6)   # AF 修:RF_VOID → 作廢待裁

    def _r82(o):
        ln = [l.strip()[:110] for l in o.splitlines() if '8-2 發佈閘' in l][:1]
        return [('6-82', 'reason=already_current' in o, ln)]

    def _r83(o):
        ln = [l.strip()[:110] for l in o.splitlines() if '8-3 真按更新鍵' in l][:1]
        return [('6-83', '[OK] 8-3 真按更新鍵' in o, ln)]
    base_82, base_83 = _r82(out), _r83(out)
    check('演練6 憑證自檢有跑（缺鑰匙那條路存在且判得出 ok）',
          '0-6 憑證自檢' in out,
          [l.strip()[:100] for l in out.splitlines() if '0-6 憑證自檢' in l][:1])

    # ── 6b：**發佈閘語意仍要守得住**（不因合約改版而漏掉；沿用原 6a/6b 的覆蓋面）──
    #   把**治理分支（origin/main）**上的 approved_commit 改成別顆 → 8-2 必須判 not_approved，
    #   而且**部署本身仍然成功、服務照跑**（fail-closed 是規定好的正確行為，不是故障）。
    emit('')
    emit('  ── 6b：治理閘核可別顆 → 8-2 必須判 not_approved，且部署仍成功 ' + '─' * 6)
    bogus = 'deadbee'
    wt = os.path.join(SIM, 'govvar')
    rmtree_hard(wt)
    c = run(['git', 'clone', SIM_ORIGIN, wt, '-b', 'main'], timeout=900)
    if c.returncode != 0:
        check('演練6b 前提：取得模擬治理分支 main', False, (c.stderr or c.stdout or '')[-120:])
        # 紅向框架改造:原本這裡 return(6c 也不跑);改成記 6b 無效、照跑 6c
        rf_verdict('紅向6b 治理閘核可別顆', '6-82', base_82, [], '破壞沒下成功:模擬治理分支 main 取不到(clone 失敗)')
    else:
        import json as _j6
        gf = os.path.join(wt, '00_HANDOFF', 'RELEASE_GATE.json')
        with open(gf, encoding='utf-8') as f:
            g = _j6.load(f)
        orig_approved = g.get('approved_commit')
        g['approved_commit'] = bogus
        with open(gf, 'w', encoding='utf-8') as f:
            _j6.dump(g, f, ensure_ascii=False, indent=2)
        run(['git', '-C', wt, 'config', 'user.email', 'drill@local'])
        run(['git', '-C', wt, 'config', 'user.name', 'drill'])
        run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
        run(['git', '-C', wt, 'commit', '-m', 'drill: gov approve %s' % bogus, '--no-verify'])
        pu = run(['git', '-C', wt, 'push', '--force', 'origin', 'main'], timeout=600)
        check('演練6b 前提：模擬治理分支已改成核可別顆（%s）' % bogus, pu.returncode == 0,
              (pu.stderr or pu.stdout or '')[-100:])
        try:
            p2 = deploy()
            out2 = (p2.stdout or '') + (p2.stderr or '')
            check('演練6b 部署本身仍然成功（閘未對齊**不是**部署失敗）', deployed(p2), 'exit %s' % p2.returncode)
            check('演練6b 8-2 判 not_approved（發佈閘語意守得住，fail-closed）',
                  'reason=not_approved' in out2,
                  [l.strip()[:110] for l in out2.splitlines() if '8-2 發佈閘' in l][:1])
            check('演練6b 服務照跑（現場不中斷）', http_health()[0] == 200, http_health()[1][:80])
            check('★紅向6b：同一條 8-2 在閘對齊時判 already_current、核可別顆才判 not_approved '
                  '→ 證這條斷言不是恆綠',
                  ('reason=already_current' in out) and ('reason=not_approved' in out2))
            # 紅向框架:被測 =「8-2 判 already_current」;閘核可別顆那一輪它必須翻紅
            rf_verdict('紅向6b 治理閘核可別顆', '6-82', base_82, _r82(out2),
                       None if pu.returncode == 0 else '破壞沒下成功:模擬治理分支 push 失敗(rc=%s)' % pu.returncode)
        finally:
            # 用完就還原治理分支，不留給後面的演練（潔淨室）
            with open(gf, encoding='utf-8') as f:
                g = _j6.load(f)
            g['approved_commit'] = orig_approved
            with open(gf, 'w', encoding='utf-8') as f:
                _j6.dump(g, f, ensure_ascii=False, indent=2)
            run(['git', '-C', wt, 'add', '00_HANDOFF/RELEASE_GATE.json'])
            run(['git', '-C', wt, 'commit', '-m', 'drill: restore gov approve', '--no-verify'])
            run(['git', '-C', wt, 'push', '--force', 'origin', 'main'], timeout=600)
            rmtree_hard(wt)

    # ── 6c：★**新合約抓不抓得到真錯**（中樞裁定 2026-07-24#1 明列的紅向實證）──
    #   把端點**改回單一通道之前的行為**（回 200 但**不觸發排程**，長得像「已是最新」），
    #   推成一個 release 變體讓包去部署 → **8-3 必須紅**。
    #   ★這是本次修閘門的核心舉證：不是「新斷言寫得漂亮」，是**舊行為一回來就會被抓到**。
    emit('')
    emit('  ── 6c：把端點改回舊行為（回 200 但不觸發）→ 新合約必須抓到 ' + '─' * 6)

    def _revert_endpoint(w):
        f = os.path.join(w, 'flask_backend', 'app.py')
        src = open(f, encoding='utf-8', errors='replace').read()
        marker = RF6C_MARKER
        fake = (marker +"\n    # drill 6c：模擬「單一通道之前」的行為——回 200 但**不觸發排程**\n"
                "    err = _require_manager()\n    if err: return err\n"
                "    return jsonify({'ok': True, 'reason': 'already_current',\n"
                "                    'message': '（drill 6c）舊合約行為：沒有觸發任何排程'}), 200\n")
        # 紅向框架機制層:錨點恰好一處(原本 assert marker in src + replace(...,1) 擋不住「多處」)
        open(f, 'w', encoding='utf-8').write(RF.replace_once(src, marker, fake))

    old_sha = None
    try:
        try:
            old_sha = _push_release_variant(rel_sha, _revert_endpoint, 'drill 6c: revert update endpoint')
        except RF.RedInvalid as ex:
            rf_verdict('紅向6c 端點退回舊行為', '6-83', base_83, [], str(ex))
            return
        p3 = deploy()
        out3 = (p3.stdout or '') + (p3.stderr or '')
        rf_verdict('紅向6c 端點退回舊行為', '6-83', base_83, _r83(out3))
        check('演練6c 前提：包確實部署到了「行為被改回舊版」的那顆', deployed(p3),
              'exit %s　變體=%s' % (p3.returncode, old_sha))
        check('★紅向6c：端點退回舊行為（200 但不觸發）→ **8-3 必須紅**（新合約抓得到真錯）',
              ('[OK] 8-3 真按更新鍵' not in out3) and ('8-3 真按更新鍵' in out3),
              [l.strip()[:110] for l in out3.splitlines() if '8-3 真按更新鍵' in l][:1])
        check('演練6c 抓到之後**不回滾**（部署仍成功、服務照跑）——驗證沒過不該把好機器弄壞',
              deployed(p3) and http_health()[0] == 200, 'exit %s' % p3.returncode)
    finally:
        _restore_release(rel_sha)


RF6C_MARKER = "@app.route('/api/system/update', methods=['POST'])\ndef system_update():"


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
    _vi_red = bool(d.verify_import())
    mech_r1 = None if p.returncode != 0 else '破壞沒下成功:該 python 其實 import 得到 flask'
    check('RED-1 抽掉「離線裝依賴」→ import 驗證必須紅', not _vi_red,
          '未裝依賴時 verify_import() = False（＝它真的在測東西）')

    # 裝上去之後同一條斷言必須轉綠 → 證明它不是「永遠紅」（假紅同樣有害，CLAUDE.md 坑 3）。
    d2 = dep.Deploy(A())
    d2.r['python'] = red_py
    _vi_base = bool(d2.deps() and d2.verify_import())
    check('RED-1b 同一支 python 裝上依賴後，同一條斷言轉綠（證明不是調成永遠紅）', _vi_base)
    # 紅向框架:RED-1b(裝上依賴)= 正向那一輪;RED-1(沒裝)= 紅向那一輪;被測 = verify_import() 為真
    rf_verdict('RED-1 沒裝依賴', 'verify_import', [('verify_import', _vi_base, _vi_base)],
               [('verify_import', _vi_red, _vi_red)], mech_r1)

    # RED-2：偵測器有沒有在讀 start.bat？還是只是回 PATH 上那支？
    bat = os.path.join(SIM_REPO, 'flask_backend', 'start.bat')
    with open(bat, 'r', encoding='utf-8', errors='replace') as f:
        orig = f.read()
    exe, exe2, mech_r2 = None, None, None
    try:
        try:
            _bat2 = RF.replace_once(orig, r'python flask_backend\serve.py',
                                    r'"%s" flask_backend\serve.py' % sys.executable)
        except RF.RedInvalid as ex:
            mech_r2, _bat2 = str(ex), orig
        with open(bat, 'w', encoding='utf-8') as f:
            f.write(_bat2)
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

    # 紅向框架:RED-3b(原 start.bat)= 正向那一輪;被測 =「偵測結果 == 本行程 PATH 首位 python」
    def _det_row(x):
        nx = os.path.normcase(x) if x else None
        return [('detect', bool(x) and bool(want) and nx == os.path.normcase(want), nx)]
    base_det = _det_row(exe3)
    # ★RED-2 的破壞值是 sys.executable;若它剛好就是本行程 PATH 首位,偵測結果與正向相同 → 框架會判無效(分不出來)
    rf_verdict('RED-2 start.bat 指名絕對路徑', 'detect', base_det, _det_row(exe), mech_r2)
    rf_verdict('RED-3 start.bat 沒有 serve.py', 'detect', base_det, _det_row(exe2))

    # RED-4：前置的「工作樹乾淨」守門會不會紅？（回滾靠 reset --hard，髒工作樹＝會吃掉現場檔案）
    victim = os.path.join(SIM_REPO, 'flask_backend', 'app.py')
    with open(victim, 'a', encoding='utf-8') as f:
        f.write('\n# drill: 假裝現場有人改過而沒 commit\n')
    # 紅向框架機制層:破壞(髒工作樹)必須真的下成功 —— git status 看不到改動 = 沒下成功
    _st4 = (run(['git', '-C', SIM_REPO, 'status', '--porcelain', '--', 'flask_backend/app.py']).stdout or '').strip()
    mech_r4 = None if _st4 else '破壞沒下成功:append 之後 git status 看不到 flask_backend/app.py 的改動'
    p = deploy()
    red_r4 = [('deploy-ok', deployed(p), (p.returncode, '還沒動到程式碼/DB' in (p.stdout or '')))]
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
    # 紅向框架(AF 修):原本 RED-5 沒下任何破壞(依構造無效)→ 改成 sb_red5:deploy_129 複本拿掉「非 0 byte 不刪」那道保護
    _tmp5 = tempfile.mkdtemp(prefix='af_red5_')
    try:
        sb_red5(_tmp5)
    finally:
        shutil.rmtree(_tmp5, ignore_errors=True)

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
    mech_r6 = None if pf.returncode != 0 else '破壞沒下成功:模擬機 python 已有 flask,pip 會正當 no-op(測了個空)'
    red_r6 = [('deploy-ok', deployed(p), (p.returncode, '還沒動到程式碼/DB' in (p.stdout or '')))]
    check('RED-6 wheels 缺席（--no-index + 空 find-links）→ 必須紅並中止', p.returncode != 0,
          'exit %s' % p.returncode)
    check('RED-6 且有自動回復安全態', '自動回復安全態' in (p.stdout or ''))

    # RED-6b：反向 —— 同一支乾淨 python、**wheels 在場**時必須轉綠。
    #   否則上一條可能是「調成永遠紅」（例如 venv 壞了、python 根本跑不動），
    #   那種紅一樣沒有舉證力。**假紅同樣有害**（R6）。
    p2 = deploy()
    check('RED-6b 同一支乾淨 python + wheels 在場 → 轉綠（證明 RED-6 不是永遠紅）',
          deployed(p2), 'exit %s' % p2.returncode)
    # 紅向框架:RED-6b(乾淨 python + wheels 在場、乾淨工作樹)= 正向那一輪;被測 =「部署成功」
    base_dep = [('deploy-ok', deployed(p2), (p2.returncode, '還沒動到程式碼/DB' in (p2.stdout or '')))]
    rf_verdict('RED-4 工作樹有未提交改動', 'deploy-ok', base_dep, red_r4, mech_r4)
    rf_verdict('RED-6 wheels 缺席', 'deploy-ok', base_dep, red_r6, mech_r6)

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
    hit = scan_boom(os.path.join(boom_probe, '.git'), 'HEAD')    # AF 修:與 build_base 同一支 scan_boom
    check('RED-7 ★把演練 4 的真炸彈 append 進 migrate.py → 掃描必須紅（證明縮小範圍後仍在測東西，'
          '不是調成永遠綠）', hit, 'scan_boom 在 migrate.py 命中 M999_drill_boom → %s' % hit)
    rmtree_hard(boom_probe)
    # 紅向框架(AF 修):原本 RED-7 自己另寫一條 git grep(恆等式)→ 改成 sb_red7:正向 / 紅向都走 build_base 用的 scan_boom()
    _tmp7 = tempfile.mkdtemp(prefix='af_red7_')
    try:
        sb_red7(_tmp7)
    finally:
        shutil.rmtree(_tmp7, ignore_errors=True)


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


def build_pack():
    """用**正式建包器**把包產到鏡像桌面（★連建包器一起驗）。

    ★PACK_RELEASE_REF=HEAD：本批（含自包裹 me129_first_update）尚未進正式 release →
      驗收要用「將被核可的那份」打 bundle，否則裝進去的 me129 不認 `--bundle`（實得 exit 2）。
      正式出包一律在中樞把本批推進 release 之後重建。
    ★做法與 `test_deploy_129_pack_drill.py` 的 build_pack() 同一套（同一個事實只准一份做法）。
    """
    rmtree_hard(SIM_DESKTOP)
    os.makedirs(SIM_DESKTOP, exist_ok=True)
    env = dict(os.environ)
    env['PACK_RELEASE_REF'] = os.environ.get('PACK_RELEASE_REF') or 'HEAD'
    env['PYTHONIOENCODING'] = 'utf-8'
    return subprocess.run([sys.executable, os.path.join(ROOT, 'build_129_pack.py'), '--out', PACK],
                          cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace',
                          timeout=1800, env=env)


def _main_body():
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

    # ★★前提（G-70／C-818）：先把**真包**建出來，演練才有東西可以跑。
    #   ★不建包就等於拿 repo 目錄當包 —— 那不是一顆包（沒有 MANIFEST.json）⇒ preflight 0-5 必然擋下。
    bp = build_pack()
    mf = os.path.join(PACK, 'MANIFEST.json')
    bd = os.path.join(PACK, 'tree')      # 2026-10-12(中樞 20261012_0850 條 1):碼本體是 tree/ 程式樹,包內不帶 bundle/git 歷史
    ok_pack = bp.returncode == 0 and os.path.isfile(mf) and os.path.isdir(bd) and not os.path.exists(os.path.join(PACK, 'release.bundle'))
    emit('包      ：%s' % PACK)
    emit('          build_129_pack.py exit=%s／MANIFEST.json %s／tree/ %s（無 release.bundle）'
         % (bp.returncode, '在' if os.path.isfile(mf) else '★不在',
            '在' if os.path.isdir(bd) else '★不在'))
    if not ok_pack:
        emit((bp.stdout or '')[-1500:])
        emit((bp.stderr or '')[-800:])
        emit('[X] 建包沒成功 → ★不往下跑。★往下跑會停在 preflight 0-5，'
             '而那是**包沒建出來**、不是部署碼有問題 —— ★分不清楚的演練沒有舉證力。')
        return 2
    n_files = len((json.load(open(mf, encoding='utf-8')) or {}).get('files') or {})
    check('前提：演練對著 build_129_pack.py 建出來的**真包**跑（MANIFEST.json ＋ tree/ 程式樹都在，無 bundle），'
          '不是拿 repo 的 deploy_129 目錄當包（G-70）',
          ok_pack and n_files > 0,
          'PACK=%s　MANIFEST files=%d　tree/ 在=%s'
          % (PACK, n_files, os.path.isdir(bd)))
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


# ══ AF 修(2026-10-17):沙箱紅向 ════════════════════════════════════════════════════════════════
# 整套演練要建真排程、寫使用者層變數、要 origin/release 與舊樹 fixture → 本機跑不了。
# 但 RED-1/2/3/5/6/7 被測的是【單一產品函式 / 單一掃描函式】,不需要鏡像 129:
#   RED-1 verify_import、RED-6 deps(--no-index wheels)→ 暫存區自建 venv(同一支直譯器,沒裝 vs 從包內 wheels 裝)
#   RED-2/3 detect_interpreter → 暫存區自造 flask_backend\start.bat
#   RED-5 clean_junk → deploy_129 複本上 RF.replace_once 拿掉「非 0 byte 不刪」那道保護
#   RED-7 炸彈掃描 → build_base 與 RED-7 共用 scan_boom()(原本 RED-7 自己另寫一條 git grep = 恆等式)
# 不起服務、不建排程、不寫使用者層變數、不寫 worktree 外(只有 %TEMP% 底下的暫存區,跑完刪)。
RF_VOID = {
    '紅向6 舊合約字樣': '作廢待裁:演練 6 的 8-2 發佈閘/8-3 觸發 D-48/8-4 輪詢合約已整段作廢 —— commit af166a8(C-1407/C-1408,2026-10-12)'
                    '把 deploy_129/_pack_main.py 的 8-2/8-3 改成「換版流程更新鍵狀態 / 版本由指紋判」;'
                    '規格:DC\\1_規格\\M1_IE\\中樞裁示_20261012_0940_孤兒行程與129更新通道不走git.md L50「129 的更新通道完全不走 git」、L59 劇本凡依賴 git 一律作廢',
    '紅向6b 治理閘核可別顆': '作廢待裁:被測「8-2 reason=already_current」(origin/main 治理閘)已不存在 —— commit af166a8 改寫 8-2(不再印 reason=);'
                      '規格:中樞裁示_20261012_0940_孤兒行程與129更新通道不走git.md L50、L59',
    '紅向6c 端點退回舊行為': '作廢待裁:被測「[OK] 8-3 真按更新鍵」已不存在 —— commit af166a8 把 8-3 改成「版本由指紋判(不用 git)」;'
                      '規格:中樞裁示_20261012_0940_孤兒行程與129更新通道不走git.md L50、L59;129部署基準.md L58(每晚 git 更新排程自安裝鏈移除)',
    '演練5-RED last_good 可解析': '作廢待裁:被測的「last_good_commit 不可解析 → 降級改用 prev 錨點」在產品碼已不存在 —— commit a36595a(C-1487,2026-10-15)'
                             '回滾錨點改程式碼逐檔快照、主鏈一次 git 都不呼叫;規格:DC\\1_規格\\M1_IE\\129部署基準.md L55',
    'RED-4 工作樹有未提交改動': '作廢待裁:被測的「git status --porcelain 髒 → 中止」守門在產品碼已不存在 —— commit a36595a(C-1487)刪掉 preflight 的 tracked_dirty;'
                           '規格:129部署基準.md L55(主鏈一次 git 都不呼叫);工單_20261015_安裝主鏈去git化與無git演練條件.md 第二項 5「進場前檢查若讀不到 git,不得當成異常」',
}
SB_VERDICTS = {}


def scan_boom(git_dir, ref):
    """build_base() 的潔淨室炸彈掃描(單一實作;RED-7 打的就是這一支)。回 True = migrate.py 裡有 _drill_boom。"""
    return run(['git', '--git-dir', git_dir, 'grep', '-l', '_drill_boom', ref, '--', 'flask_backend/migrate.py']).returncode == 0


def _sb_venv(tmp, name):
    path = os.path.join(tmp, name)
    p = run([sys.executable, '-m', 'venv', path], timeout=600)
    exe = os.path.join(path, 'Scripts', 'python.exe')
    assert p.returncode == 0 and os.path.isfile(exe), 'venv 建不起來:%s' % ((p.stderr or p.stdout or '')[-300:])
    return exe


class _SbA:
    def __init__(self, root, sim=None):
        self.root, self.db, self.remote, self.branch = root, os.path.join(root, 'flask_backend', 'data', 'atlas.db'), '', 'release'
        self.port, self.dry_run, self.simulate_fail = 5819, False, sim


def sb_red1_6(tmp):
    """RED-1(沒裝依賴 → verify_import 必紅)與 RED-6(wheels 缺席 → deps 必紅);正向 = 同一支 venv 從包內 wheels 裝好之後。"""
    root = os.path.join(tmp, 'site16')
    os.makedirs(os.path.join(root, 'flask_backend'))
    shutil.copy2(os.path.join(ROOT, 'flask_backend', 'requirements.txt'), os.path.join(root, 'flask_backend', 'requirements.txt'))
    py = _sb_venv(tmp, 'venv16')
    pre = run([py, '-c', 'import flask'], timeout=60)
    mech1 = None if pre.returncode != 0 else '破壞沒下成功:新 venv 竟 import 得到 flask'
    d = dep.Deploy(_SbA(root)); d.r['python'] = py
    vi_red = bool(d.verify_import())
    d6 = dep.Deploy(_SbA(root, sim='deps')); d6.r['python'] = py
    dp_red = bool(d6.deps())
    still = run([py, '-c', 'import flask'], timeout=60).returncode != 0
    mech6 = None if still else '破壞沒下成功:wheels 缺席那一輪之後 flask 仍裝上了'
    d2 = dep.Deploy(_SbA(root)); d2.r['python'] = py
    dp_base = bool(d2.deps())
    vi_base = bool(dp_base and d2.verify_import())
    check('沙箱 RED-1 前提:新 venv 沒有 flask', pre.returncode != 0, 'import flask exit %s' % pre.returncode)
    check('沙箱 RED-1b/6b 正向:同一支 venv 從包內 wheels(--no-index)裝好 → deps 與 verify_import 都綠', dp_base and vi_base, str((dp_base, vi_base)))
    SB_VERDICTS['RED-1 沒裝依賴'] = rf_verdict('RED-1 沒裝依賴', 'verify_import', [('verify_import', vi_base, vi_base)],
                                           [('verify_import', vi_red, vi_red)], mech1)
    SB_VERDICTS['RED-6 wheels 缺席'] = rf_verdict('RED-6 wheels 缺席', 'deploy-ok', [('deploy-ok', dp_base, ('deps', dp_base))],
                                              [('deploy-ok', dp_red, ('deps', dp_red))], mech6)
    return py


def sb_red2_3(tmp, other_py):
    """RED-2(start.bat 改指名絕對路徑 → 偵測要跟著變)、RED-3(start.bat 沒有 serve.py → 偵測要紅);正向 = 裸 python → PATH 首位。"""
    root = os.path.join(tmp, 'site23')
    os.makedirs(os.path.join(root, 'flask_backend'))
    bat = os.path.join(root, 'flask_backend', 'start.bat')
    orig = '@echo off\r\ncd /d %~dp0..\r\npython flask_backend\\serve.py\r\n'
    with open(bat, 'w', encoding='utf-8', newline='') as f:
        f.write(orig)
    w = [ln.strip() for ln in (run(['where', 'python'], cwd=root).stdout or '').splitlines() if ln.strip()]
    want = os.path.normcase(os.path.normpath(w[0])) if w else None

    def row(x):
        nx = os.path.normcase(os.path.normpath(x)) if x else None
        return [('detect', bool(x) and bool(want) and nx == want, nx)]
    base = row(dep.detect_interpreter(root)[0])
    mech2 = None
    try:
        b2 = RF.replace_once(orig, r'python flask_backend\serve.py', r'"%s" flask_backend\serve.py' % other_py)
        if os.path.normcase(os.path.normpath(other_py)) == want:
            raise RF.RedInvalid('破壞值與 PATH 首位是同一支 python(分不出來)')
    except RF.RedInvalid as ex:
        mech2, b2 = str(ex), orig
    with open(bat, 'w', encoding='utf-8', newline='') as f:
        f.write(b2)
    red2 = row(dep.detect_interpreter(root)[0])
    with open(bat, 'w', encoding='utf-8', newline='') as f:
        f.write('@echo off\r\nREM 這份 start.bat 沒有起 serve.py\r\n')
    red3 = row(dep.detect_interpreter(root)[0])
    check('沙箱 RED-2/3 正向:start.bat 裸 python → 偵測得 PATH 首位', base[0][1], str((base, want)))
    SB_VERDICTS['RED-2 start.bat 指名絕對路徑'] = rf_verdict('RED-2 start.bat 指名絕對路徑', 'detect', base, red2, mech2)
    SB_VERDICTS['RED-3 start.bat 沒有 serve.py'] = rf_verdict('RED-3 start.bat 沒有 serve.py', 'detect', base, red3)


_RED5_CODE = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
import _deploy_129 as d
class A: pass
a = A(); a.root = sys.argv[2]; a.db = None; a.port = 5819; a.dry_run = False; a.simulate_fail = None
d.Deploy(a).clean_junk()
print('RED5JSON' + json.dumps([os.path.exists(os.path.join(sys.argv[2], 'cd')), os.path.exists(os.path.join(sys.argv[2], 'start'))]))
'''


def sb_red5(tmp):
    """RED-5:clean_junk 拿掉「非 0 byte 不刪」那道保護(在 deploy_129 複本上 RF.replace_once)→ 有內容的 `start` 被刪,斷言必紅。"""
    def one(tag, mutate):
        pk = os.path.join(tmp, 'pack5_' + tag)
        shutil.copytree(PACKSRC, pk, ignore=shutil.ignore_patterns('wheels', '__pycache__'))
        mech = None
        if mutate:
            p = os.path.join(pk, '_deploy_129.py')
            t = open(p, encoding='utf-8', newline='').read()
            try:
                t = RF.replace_once(t, 'if os.path.getsize(fp) != 0:', 'if False:   # RED-5:拿掉非 0 byte 保護')
            except RF.RedInvalid as ex:
                return [], str(ex)
            open(p, 'w', encoding='utf-8', newline='').write(t)
        root = os.path.join(tmp, 'site5_' + tag)
        os.makedirs(os.path.join(root, 'flask_backend'))
        open(os.path.join(root, 'cd'), 'w').close()                          # 0 byte → 該刪
        with open(os.path.join(root, 'start'), 'w', encoding='utf-8') as f:
            f.write('我不是垃圾,我有內容\n')                                   # 非 0 byte → 不准刪
        r = run([sys.executable, '-c', _RED5_CODE, pk, root], timeout=120)
        js = [ln[8:] for ln in (r.stdout or '').splitlines() if ln.startswith('RED5JSON')]
        if not js:
            return [], None
        cd_left, start_left = json.loads(js[-1])
        return [('clean_junk', (not cd_left) and start_left, {'cd 還在': cd_left, 'start 還在': start_left})], mech
    base, _ = one('pos', False)
    red, mech = one('red', True)
    check('沙箱 RED-5 正向:0 byte 的 cd 刪、有內容的 start 留', bool(base) and base[0][1], str(base))
    SB_VERDICTS['RED-5 清垃圾檔'] = rf_verdict('RED-5 清垃圾檔', 'clean_junk', base, red, mech)


def sb_red7(tmp):
    """RED-7:migrate.py 真的 append 炸彈並 commit → scan_boom()(build_base 用的同一支)必須翻紅。"""
    repo = os.path.join(tmp, 'boom7')
    os.makedirs(os.path.join(repo, 'flask_backend'))
    shutil.copy2(os.path.join(ROOT, 'flask_backend', 'migrate.py'), os.path.join(repo, 'flask_backend', 'migrate.py'))
    g = ['git', '-C', repo, '-c', 'user.name=af-sb', '-c', 'user.email=af@sandbox.invalid', '-c', 'commit.gpgsign=false']
    run(['git', 'init', '-q', '-b', 'release', repo])
    run(g + ['add', '-A']); run(g + ['commit', '-q', '-m', 'clean', '--no-verify'])
    gd = os.path.join(repo, '.git')
    clean_hit = scan_boom(gd, 'release')
    base = [('boom-scan', not clean_hit, clean_hit)]
    with open(os.path.join(repo, 'flask_backend', 'migrate.py'), 'a', encoding='utf-8') as f:
        f.write("\n\nMIGRATIONS.append({'id': 'M999" + "_drill_boom', 'desc': 'red-7', 'sql': ['NOT VALID SQL']})\n")
    run(g + ['add', '-A']); run(g + ['commit', '-q', '-m', 'red-7 bomb', '--no-verify'])
    st = (run(['git', '-C', repo, 'log', '--oneline']).stdout or '').strip().splitlines()
    mech = None if len(st) == 2 else '破壞沒下成功:炸彈那一顆沒有 commit 進去(log %d 顆)' % len(st)
    hit = scan_boom(gd, 'release')
    check('沙箱 RED-7 正向:乾淨的 migrate.py → scan_boom 不命中', not clean_hit, str(clean_hit))
    SB_VERDICTS['RED-7 migrate.py 放真炸彈'] = rf_verdict('RED-7 migrate.py 放真炸彈', 'boom-scan', base,
                                                       [('boom-scan', not hit, hit)], mech)


def redframe_sandbox():
    tmp = tempfile.mkdtemp(prefix='af_d129_')
    try:
        py = sb_red1_6(tmp)
        sb_red2_3(tmp, py)
        sb_red5(tmp)
        sb_red7(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _rf_static_notes():
    """--redframe-static 用:不起服務、不建排程、不碰鏡像區,只讀本 repo 的事實,寫進「未跑」的原因裡。"""
    has_rel = run(['git', '-C', ROOT, 'rev-parse', '--verify', '--quiet', 'refs/remotes/origin/release']).returncode == 0
    src = ''
    for fn in sorted(os.listdir(PACKSRC)):
        if fn.endswith('.py'):
            src += open(os.path.join(PACKSRC, fn), encoding='utf-8', errors='replace').read()
    app = open(os.path.join(ROOT, 'flask_backend', 'app.py'), encoding='utf-8', errors='replace').read()
    common = ('沒有沙箱:本演練會建真的 Windows 工作排程(itprobe /it、每晚更新、包第 5 步的備份排程;★sim_env 沒注入 ATLAS_BACKUP_TASK_NAME,'
              '不靠外部殘留值的話包會用正式名「Atlas 每日備份」)'
              '且要 fixture %s(%s)與舊樹 %s;%s' % (FIXTURE, '在' if os.path.exists(FIXTURE) else '不在', OLD_TREE_REPO,
                                                 '本 repo 有 origin/release' if has_rel else
                                                 '★本 repo 沒有 refs/remotes/origin/release → build_base() 的 force fetch 必斷言失敗,'
                                                 '就算有沙箱,所有紅向也跑不到(中斷 → 框架會判無效)'))
    notes = {name: common for name, _ in RF_CATALOG}
    notes['演練5-RED last_good 可解析'] = common + (';靜態:部署包原始碼裡%s「降級改用 prev 錨點」字樣' % ('有' if '降級改用 prev 錨點' in src else '★已沒有'))
    notes['紅向6b 治理閘核可別顆'] = common + (';靜態:部署包原始碼裡%s「8-2 發佈閘」字樣(1012 起 8-2 改成換版流程更新鍵狀態,不再印 reason=)' % ('有' if '8-2 發佈閘/fetch' in src else '★已沒有'))
    notes['紅向6c 端點退回舊行為'] = common + (';靜態:部署包原始碼裡%s「8-3 真按更新鍵」字樣;HEAD 的 app.py 端點錨點出現 %d 次'
                                          % ('有' if '8-3 真按更新鍵' in src else '★已沒有', app.count(RF6C_MARKER)))
    notes['紅向4a 排程沒註冊'] = common + ';GitHub 已停用,單一通道觸發 D-48 夜更那條合約已作廢(1012 條 3)'
    return notes


def main():
    static = '--redframe-static' in sys.argv
    if '--redframe-sandbox' in sys.argv:
        # AF 修:只跑沙箱紅向(RED-1/2/3/5/6/7);作廢的記作廢待裁;其餘(要真排程 / 使用者層變數 / origin/release)記未跑
        try:
            redframe_sandbox()
        finally:
            emit('紅向框架:' + RF.summary(VERDICTS))
            notes = _rf_static_notes()
            notes['紅向4a 排程沒註冊'] = ('未跑:正向那一輪要一個【真的註冊好】的 Windows 排程讓 schtasks /run 觸發(本隊不得建排程;'
                                     '且 schtasks /run 打到真機排程名會真的觸發更新);保護本身(/api/system/update 觸發失敗回 503 blocked_by=trigger)'
                                     '仍在 flask_backend/app.py system_update(),但它依賴的 D-48 每晚 git 更新排程已自安裝鏈移除'
                                     '(129部署基準.md L58)→ 該端點是否仍算現行合約,列待裁')
            rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', notes)
        bad = [r[0] for r in RESULTS if not r[1]]
        return 0 if VERDICTS and all(v.counted for v in VERDICTS) and not bad else 1
    if static:
        # 只判「依構造就無效」的(不必跑);其餘照實記未跑。不起服務、不建排程、不寫鏡像區。
        for name, target in RF_CATALOG:
            if name in RF_STRUCTURAL:
                VERDICTS.append(RF.judge(name, target, {}, [], RF_STRUCTURAL[name]))
        for v in VERDICTS:
            emit(v.line())
        emit('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '未跑', _rf_static_notes())
        return 0
    rc = 2
    try:
        rc = _main_body()
    finally:
        emit('紅向框架:' + RF.summary(VERDICTS))
        rf_write_out(RF_FILE, VERDICTS, RF_CATALOG, '本輪沒跑到(前提不成立提早結束、建包失敗或中途中斷)')
    if VERDICTS and not all(v.counted for v in VERDICTS):
        rc = rc or 1
    return rc


if __name__ == '__main__':
    sys.exit(main())
