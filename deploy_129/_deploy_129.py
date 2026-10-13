# -*- coding: utf-8 -*-
"""_deploy_129.py — ME129 一次性部署包的驅動（deploy_129.bat 唯一會呼叫的東西）。

★設計前提是三條中樞裁決，不是偏好：
  D-35 無人化    —— 全程不得停下來要人決策。沒有 y/n、沒有「請確認」、沒有互動輸入。
  D-36 一次性    —— 正式機只帶「已演練到全綠的自包裹」；現場一條命令，缺什麼都不准現場找。
                    → 依賴全部離線帶在 wheels\\，`--no-index`，現場**不連網**也裝得起來。
  D-37 第一偏差即中止 —— 任一步偏離劇本 → **自動回復安全態 + 非 0 退出**，絕不臨場補救。

★「安全態」的定義（回滾的驗收標準，不是感覺）：
    程式碼 HEAD == 進場前的 HEAD
  ∧ DB 三指紋 == 進場前的三指紋（ie_process 列數・actual-header 數・Σ actual_operators）
  ∧ 服務存活狀態 == 進場前的存活狀態
  第三項刻意寫成「== 進場前」而不是「== 活著」：ME129 的 port 5000 **進場前就已經是死的**
  （既有故障，非本包造成、也非驗收標準）。寫成「必須活著」的話，回滾在 129 上會判自己失敗，
  然後有人會去把那條斷言關掉——**假紅比沒有斷言更糟**（CLAUDE.md 坑 3）。

★R7（129 ＝ 繁中 Windows / cp950）全檔適用：
  - 所有輸出走 _emit（cp950 印不出的字降級，不讓 UnicodeEncodeError 炸掉整個部署）
  - 所有 subprocess 讀取寫死 encoding='utf-8'，**禁 text=True 的系統預設**
    理由不是字醜，是**擷取不到輸出**：git rev-parse 回空字串 → 空字串就是回滾錨點。

CLI（Jim 不會用到任何一個；全是演練/測試用）：
  --dry-run           只印會做什麼，零動作
  --simulate-fail X   演練：在指定階段強制失敗，用來證明回滾真的會回滾（需 ATLAS_DRILL=1）

退出碼（.bat 依此分流；★三態，不是兩態）：
  0  部署成功，且「按鍵路徑自動驗證」通過
  3  **部署成功**，但按鍵路徑自動驗證未通過 —— 系統仍在新版上跑、可照常使用
     （刻意不用 1：部署真的成功了，把它印成 [X] 是說謊，而且會讓 Jim 以為要停機回報）
  1  部署未成功（已自動回復安全態）／劇本外例外
  2  演練參數誤用
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

PACK = os.path.dirname(os.path.abspath(__file__))
WHEELS = os.path.join(PACK, 'wheels')
# ★自包裹碼本體（中樞 20261012_0850 條 1,取代 2026-07-24 的 git bundle 做法）：核可版的【程式樹逐檔】放在包內 tree/,
#   **包內不帶任何 git 歷史**(沒有 bundle/.git/commit 物件)。安裝時零網路、零登入、零憑證即可換碼。
#   自證 = MANIFEST 的逐檔 sha256 + 總 manifest sha256(MANIFEST.sha256)+ commit 短雜湊(只當標籤字串)。
TREE_DIR = os.path.join(PACK, 'tree')

# ★八步化用到的兩支同包模組（129_CUTOVER_PLAN 第一部／第二部⑦）。
#   明示把 PACK 放進 sys.path：本檔可能被 `_pack_main.py` import，也可能被直接跑，
#   兩條路徑的 sys.path[0] 不同 —— 靠「剛好在同一個目錄」是碰巧為真，不是被守住的性質。
if PACK not in sys.path:
    sys.path.insert(0, PACK)
import _backup_129 as bk129          # noqa: E402
import _smoke_129 as smoke129        # noqa: E402

# ★用 reconfigure 而不是 `sys.stdout = TextIOWrapper(sys.stdout.buffer, ...)`（R7 也是這樣寫的）：
#   重包一層的話，誰先包誰後包就會決定生死——外層 wrapper 一被回收就把底下的 buffer 關掉，
#   後面所有輸出全部 ValueError: I/O operation on closed file。實測踩過（本包的演練腳本 import 它時）。
#   reconfigure 是就地改設定，沒有這個形狀。
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

# 現場預設值。全部可用環境變數覆寫——**唯一的目的是讓演練能在隔離區跑**，
# Jim 的操作卡上一個變數都沒有（D-35：現場不做決策，就不該有旋鈕）。
DEFAULT_REPO = os.environ.get('ATLAS_REPO') or r'C:\smartpn-atlas-core'
DEFAULT_REMOTE = os.environ.get('ATLAS_REMOTE_URL') or 'https://github.com/Jimforsmartpn/smartpn-core.git'
DEFAULT_BRANCH = os.environ.get('ATLAS_BRANCH') or 'release'
DEFAULT_PORT = int(os.environ.get('ATLAS_PORT') or '5000')

ACTUAL_COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'
FAIL_STAGES = ('detect', 'deps', 'verify_import', 'remote', 'bridge', 'first_update',
               # ★八步化（129_CUTOVER_PLAN 第二部）新增的可演練失敗點。
               #   每一個都對應計畫裡明訂的一條紅向，**沒有演練鉤子的紅向等於沒驗過**。
               'backup', 'stop', 'smoke', 'integrity')
# 誤打指令會生出來的 0 byte 檔（`cd` 打成獨立一行、`start`／`timeout` 被當檔名重導向…）。
# 只清「檔名在這張表內 **且** 大小為 0」的——有內容的同名檔一律不動（可能是別人的東西）。
JUNK_NAMES = ('cd', 'start', 'timeout', 'echo', 'set', 'python', 'git', 'pause', 'exit')


_LOG = None


def _emit(msg=''):
    """螢幕 + 記錄檔（R7：cp950 印不出的字降級，不讓 UnicodeEncodeError 炸掉部署）。

    ★記錄檔由本程式自己寫，不用 `| tee`：cmd 的管線會把 errorlevel 換成**管線最後一段**的退出碼，
      而 tee 永遠成功 → 失敗的部署會被 .bat 讀成成功。D-37 要求「偏差即非 0 退出」，
      那條退出碼就不能經過任何會覆蓋它的東西。
    """
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')
    if _LOG is not None:
        try:
            _LOG.write(msg + '\n')
            _LOG.flush()
        except Exception:
            pass


def run(cmd, cwd=None, timeout=600, env=None):
    """所有外部命令的唯一入口。encoding 寫死 utf-8（R7）。"""
    return subprocess.run(cmd, cwd=cwd, capture_output=True, encoding='utf-8',
                          errors='replace', timeout=timeout, env=env)


def git(root, *args, **kw):
    """所有 git 呼叫的唯一入口——**強制非互動**（D-48：「git 操作絕不互動…絕不彈窗」）。

    ★為什麼在這裡注入而不是在呼叫端逐處加（結構性，同 watchdog 的 PORT 修法）：
      漏一處的後果不是「多一個提示框」，是**整條安裝鏈無限期掛住**——實得 2026-08-06：
      pack drill 的紅向 D（移走 bundle → 只剩網路這條路）跑到 `fetch origin` 時起了
      `git credential-manager get`，CPU 歸零**卡了 20 分鐘**，log 停在「4. 設定 origin」不動。
      在 129 現場，這等於雙擊後畫面停住、永遠等不到 `[OK]` 也等不到 `[X]`，
      而 OPERATIONS_129.md 對現場的承諾是「1～3 分鐘看到結果」。**掛住比失敗更糟**：
      失敗會回滾並留下證據，掛住只留下一個沒人敢關的黑視窗。

    ★契約與 `flask_backend/release_gate.py::_git` **同一份**（D-42 單一表述，不另發明）：
      有已存憑證 → 靜默取用；無憑證 → **乾淨非 0 失敗、零彈窗**。
      **保留 credential.helper（不清空）** —— 129 上 GCM 已存的憑證仍要能用，
      那是日後夜更取得新版的唯一憑藉；清掉會把「防彈窗」做成「永遠更新不了」。
    """
    env = dict(kw.pop('env', None) or os.environ)
    env.setdefault('GIT_TERMINAL_PROMPT', '0')
    env.setdefault('GCM_INTERACTIVE', 'Never')
    cred = ['-c', 'credential.interactive=false', '-c', 'credential.guiPrompt=false']
    return run(['git'] + cred + list(args), cwd=root, env=env, **kw)


def head_commit(root):
    p = git(root, 'rev-parse', 'HEAD')
    return (p.stdout or '').strip() if p.returncode == 0 else ''


def current_branch(root):
    """回傳分支名；detached HEAD 回 None。"""
    p = git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD')
    return (p.stdout or '').strip() or None if p.returncode == 0 else None


def read_last_good(root):
    """讀現場 RELEASE_GATE.json 的 last_good_commit。回傳 (值 or None, 說明)。

    ★本包**不改**這個檔（D-32／R17：閘門異動屬 PENDING_RELEASE）——只讀它。
    """
    gf = os.path.join(root, '00_HANDOFF', 'RELEASE_GATE.json')
    if not os.path.isfile(gf):
        return None, '找不到 %s' % gf
    try:
        with open(gf, 'r', encoding='utf-8') as f:
            g = json.load(f)
    except Exception as e:
        return None, '讀不到/解不開 %s：%s' % (gf, e)
    v = (g.get('last_good_commit') or '').strip()
    return (v or None), (('last_good_commit=%s' % v) if v else '本檔沒有 last_good_commit 欄')


def resolve_commit(root, rev):
    """這個 rev 在**這台機器的 repo** 裡解得出 commit 嗎？回傳 (sha or None, 說明)。

    ★用 `rev-parse --verify <rev>^{commit}` 而不是 `cat-file -t`：後者對 tag/tree 也回東西，
      而我們要問的是「它是不是一顆**能 checkout 的 commit**」。
    """
    if not rev:
        return None, '(空值)'
    p = git(root, 'rev-parse', '--verify', '--quiet', '%s^{commit}' % rev)
    sha = (p.stdout or '').strip()
    if p.returncode != 0 or not re.fullmatch(r'[0-9a-f]{40}', sha or ''):
        return None, '本機解不出 %s（git rev-parse --verify 回 %s）' % (rev, p.returncode)
    return sha, sha[:7]


def port_alive(port, host='127.0.0.1'):
    try:
        with socket.create_connection((host, port), timeout=3):
            return True
    except OSError:
        return False


def pids_on_port(port):
    try:
        out = run(['netstat', '-ano'], timeout=30).stdout or ''
    except Exception:
        return []
    pids = set()
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 5 and 'LISTENING' in line and parts[1].endswith(':%d' % port):
            try:
                if int(parts[-1]) > 0:
                    pids.add(int(parts[-1]))
            except ValueError:
                pass
    return sorted(pids)


def _kill_pid(pid):
    """殺一個 pid(/T)。回傳看 taskkill 離開碼——存取被拒不算殺了。"""
    try:
        p = run(['taskkill', '/PID', str(pid), '/F', '/T'], timeout=30)
        return p.returncode == 0
    except Exception:
        return False


def stop_service(port, timeout=30, stable=3, find_pids=None, kill=None, alive=None, sleep=None, say=None):
    """★確定性停服務(工單 20261013 第二項;不靠時間假設,不是「殺一次、睡一下就當停了」):
    反覆做【重新查誰在聽 → 全部殺 → 查埠】,直到【連續 `stable` 次輪詢(每次約 1 秒)都沒人在聽、也連不上】才回 True;
    `timeout` 內做不到 ⇒ 回 False 並把仍在聽的 PID 寫進紀錄——★呼叫端必須處理 False,不得假設已停。
    為什麼每一輪都重新查、重新殺:實測(2026-10-13 演練輪 1)停服務複驗時 port 仍有人聽(新冒出來的 PID),
    原本只在一開始查一次 PID、殺一次——輪詢期間才起來的行程(看門狗/前一個劇本還原時非同步起的服務)沒人再管。
    `find_pids/kill/alive/sleep/say` 供單元測試注入;正式呼叫不傳。"""
    find_pids = find_pids or pids_on_port
    alive = alive or port_alive
    sleep = sleep or time.sleep
    say = say or (lambda m: None)

    def _kill(pid):
        try:
            return (kill or _kill_pid)(pid)
        except Exception as e:           # 殺不掉不是致命:下一輪重查重殺;逾時才算失敗
            say('殺不掉 pid=%s:%s' % (pid, e))
            return False
    deadline = time.time() + timeout
    clear = 0
    last = []
    while True:
        pids = find_pids(port)
        if pids:
            clear = 0
            last = pids
            for pid in pids:
                say('停服務(pid=%s,port %d)' % (pid, port))
                _kill(pid)
        elif alive(port):                # 埠連得上、卻查不到是誰(權限或剛好在變):不算停了
            clear = 0
        else:
            clear += 1
        if clear >= stable:
            return True
        if time.time() >= deadline:
            say('port %d 在 %d 秒內沒有連續 %d 次確認無人在聽;最後看到的 PID=%s' % (port, timeout, stable, last or '(查不到)'))
            return False
        sleep(1)


def fingerprint(db_path):
    """零損失斷言的三個數 + 表數。缺表記 None（舊庫本來就可能沒有某些表）。"""
    out = {'ie_process_rows': None, 'actual_headers': None, 'actual_sum': None, 'table_count': None}
    if not os.path.isfile(db_path):
        return out
    try:
        c = sqlite3.connect('file:' + db_path.replace('\\', '/') + '?mode=ro', uri=True)
    except sqlite3.Error:
        return out
    try:
        c.execute('PRAGMA query_only = ON')
        for k, sql in (
            ('ie_process_rows', 'SELECT COUNT(*) FROM ie_process'),
            ('actual_headers', 'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + ACTUAL_COND),
            ('actual_sum', 'SELECT SUM(actual_operators) FROM ie_process WHERE ' + ACTUAL_COND),
            ('table_count', "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"),
        ):
            try:
                out[k] = c.execute(sql).fetchone()[0]
            except sqlite3.Error:
                out[k] = None
    finally:
        c.close()
    return out


def fp_str(fp):
    return 'ie_process=%s　actual-header=%s　Σ=%r　表數=%s' % (
        fp['ie_process_rows'], fp['actual_headers'], fp['actual_sum'], fp['table_count'])


def same_fp(a, b):
    return all(a[k] == b[k] for k in ('ie_process_rows', 'actual_headers', 'actual_sum'))


# ── 服務直譯器偵測 ───────────────────────────────────────────────────────────

def detect_interpreter(root):
    """從 flask_backend\\start.bat 解析出**服務真正用的那支 python**。回傳 (path, detail) 或 (None, why)。

    ★為什麼不能直接用 sys.executable，也不能假設是 PATH 上那支：
      這支腳本是 Jim 用哪支 python 點開的、跟 start.bat 用哪支 python 起服務，是**兩件事**。
      裝到 A 的 site-packages、服務跑在 B —— pip 會說 Successfully installed，
      服務照樣 ImportError: No module named flask，而現場沒有人有能力回推這件事。
      所以：以 start.bat 為準（它是服務啟動的單一真相來源），裝完再用**它自己**驗 import。

    start.bat 寫裸 `python` 時（129 現況）才回頭問 PATH——而且是用 `where`（cmd 的解析順序），
    不是用 sys.executable 猜。
    """
    bat = os.path.join(root, 'flask_backend', 'start.bat')
    if not os.path.isfile(bat):
        return None, '找不到 %s（這台不像是 Atlas 現場機）' % bat
    try:
        with open(bat, 'rb') as f:
            txt = f.read().decode('utf-8', 'replace')
    except Exception as e:
        return None, '讀不到 start.bat：%s' % e

    m = re.search(
        r'("?[A-Za-z]:\\[^"\r\n]*?python(?:\d+(?:\.\d+)?)?\.exe"?|(?<![\\/\w])python(?:\d+(?:\.\d+)?)?(?:\.exe)?)'
        r'\s+[^"\r\n]*serve\.py', txt, re.I)
    if not m:
        return None, 'start.bat 裡找不到啟動 serve.py 的 python（劇本外 → 中止，不臆測）'
    tok = m.group(1).strip().strip('"')

    if os.sep in tok or '/' in tok:
        exe = os.path.normpath(tok)
        how = '寫死在 start.bat'
        if not os.path.isfile(exe):
            return None, 'start.bat 指名的直譯器不存在：%s' % exe
    else:
        # 裸 `python` → 照 cmd 的解析順序找（`where`），取第一個。
        p = run(['where', tok], cwd=root, timeout=30)
        cands = [ln.strip() for ln in (p.stdout or '').splitlines() if ln.strip()]
        if p.returncode != 0 or not cands:
            return None, 'start.bat 用裸 `%s`，但 PATH 上找不到它（where 無結果）' % tok
        exe = os.path.normpath(cands[0])
        how = 'start.bat 用裸 `%s` → PATH 第一順位' % tok

    v = run([exe, '-c', 'import sys;print(sys.executable);print("%d.%d" % sys.version_info[:2])'],
            timeout=60)
    if v.returncode != 0:
        return None, '%s 跑不起來：%s' % (exe, (v.stderr or '').strip()[:160])
    lines = [ln.strip() for ln in (v.stdout or '').splitlines() if ln.strip()]
    if len(lines) < 2:
        # R7 實例：讀不到輸出比讀到亂碼更危險——這裡 fail-closed。
        return None, '%s 有回應但拿不到版本（輸出=%r）' % (exe, v.stdout)
    return exe, '%s（%s，Python %s）' % (lines[0], how, lines[1])


# ── 主鏈 ─────────────────────────────────────────────────────────────────────

class Deploy:
    def __init__(self, a):
        self.root = os.path.abspath(a.root)
        self.branch = a.branch
        self.remote = a.remote
        self.port = a.port
        self.db = a.db or os.path.join(self.root, 'flask_backend', 'data', 'atlas.db')
        self.sim = a.simulate_fail
        self.dry = a.dry_run
        self.r = {'ok': False, 'stage': 'init', 'restored': False, 'restore_ok': None,
                  'steps': [], 'anchor': None, 'anchor_branch': None, 'python': None,
                  'pre': None, 'post': None, 'pre_alive': None, 'detail': '',
                  'warnings': [], 'rollback_anchor_source': None,
                  'verify_button': None, 'gate_aligned': None, 'verify_detail': ''}

    def step(self, name, ok, detail=''):
        self.r['steps'].append({'name': name, 'ok': bool(ok), 'detail': detail})
        _emit('  %s %s%s' % ('[OK]' if ok else '[X] ', name, ('　— %s' % detail) if detail else ''))
        return ok

    def warn(self, msg):
        """記警告並繼續（≠ 失敗）。★警告要進 self.r，不能只印在螢幕上：
        只印的話，測試無從斷言「它真的降級了」，而**沒有斷言的行為不是行為，是巧合**。"""
        self.r['warnings'].append(msg)
        _emit('  [!]  %s' % msg)
        return True

    def fail(self, stage, name, detail):
        self.step(name, False, detail)
        self.r['detail'] = detail
        self.r['stage'] = stage
        return False

    # ── 0. 前置 + 錨點 ──
    def preflight(self):
        self.r['stage'] = 'preflight'
        if not os.path.isdir(os.path.join(self.root, '.git')):
            return self.fail('preflight', '0-1 現場 repo 存在', '%s 不是 git repo' % self.root)
        self.step('0-1 現場 repo 存在', True, self.root)

        tracked_dirty = [ln for ln in (git(self.root, 'status', '--porcelain').stdout or '').splitlines()
                         if ln.strip() and not ln.startswith('??')]
        if tracked_dirty:
            # 回滾靠 reset --hard；工作樹髒 → 回滾會吃掉現場檔案 → 寧可一步都不做。
            return self.fail('preflight', '0-2 工作樹乾淨（已追蹤檔）',
                             '有未提交改動 %d 筆（回滾會丟掉它們）：%s'
                             % (len(tracked_dirty), '；'.join(x.strip() for x in tracked_dirty[:5])))
        self.step('0-2 工作樹乾淨（已追蹤檔）', True, '未追蹤檔不擋（reset --hard 不會動到）')

        anchor = head_commit(self.root)
        # ★fail-closed：拿不到有效錨點就不准開始。空字串一路帶到回滾 = `git reset --hard ''`，
        #   回滾自己壞掉，卻要等到出事那一刻才發現（R7 的實際後果就是這個形狀）。
        if not re.fullmatch(r'[0-9a-f]{40}', anchor or ''):
            return self.fail('preflight', '0-3 回滾錨點有效',
                             'git rev-parse HEAD 回傳 %r → 不敢開始' % anchor)
        self.r['anchor'] = anchor
        self.r['anchor_branch'] = current_branch(self.root)
        self.step('0-3 回滾錨點有效', True, 'HEAD=%s　branch=%s'
                  % (anchor[:7], self.r['anchor_branch'] or '(detached)'))

        if not os.path.isfile(self.db):
            return self.fail('preflight', '0-4 現場 DB 存在', '找不到 %s' % self.db)
        pre = fingerprint(self.db)
        if pre['ie_process_rows'] is None:
            return self.fail('preflight', '0-4 現場 DB 可讀', '%s 讀不到 ie_process' % self.db)
        self.r['pre'] = pre
        self.r['pre_alive'] = port_alive(self.port)
        # ★三段 MP 的 Σ 也要在**這一刻**拍下來（⑧ 要拿它比）。表不存在 → None，不是 0。
        self.r['pre_mp'] = self.mp_sums()
        self.step('0-4 拍進場前快照', True, '%s　服務存活=%s　三段MP Σ=%r'
                  % (fp_str(pre), self.r['pre_alive'], self.r['pre_mp']))

        # ── 0-5 包完整性（規格：1_規格\M1_IE\129上線與更新規劃 §4-1，C-816；GAP G-68）──
        #   ★位置寫在規格裡：0-4 之後、pre_health 之前 —— preflight 是【一步都還沒動現場】的階段。
        if not self.pack_integrity():
            return False

        # ── ① 前置檢查的其餘兩項（129_CUTOVER_PLAN 第二部①：健康頁 200 / 磁碟空間 > 備份檔 ×3）──
        self.pre_health()
        if not self.pre_diskspace():
            return False

        self.check_last_good()
        return True

    def pack_integrity(self):
        r"""0-5 包完整性：逐份對 MANIFEST.json 記的 sha256。

        ★規格：`1_規格\M1_IE\129上線與更新規劃` §4-1（C-816 立節）；★缺口 G-68。
        ★★為什麼要在第 0 步就逐檔驗（C-810 紅向 R15 實測,不是推的;原例是 release.bundle 被截斷到 3.4% 仍過 `git bundle verify`）：
          檔頭過不代表本體完整;★壞包若一路走到【第 5 步 分支橋】才死,機器已被動過、人已經在現場等
          ⇒ 病不是「算錯數字」，是「壞在很後面才知道」。2026-10-12 起碼本體是 tree/ 逐檔,每檔 sha256 都在這一步驗。
        ★★fail-closed（§4-1-2 ④）：下面三種都不准往下走 ——
          找不到 MANIFEST／讀不出 files／列的檔不存在或 sha256 對不上。
        ★★母體（§4-1-3 ①）：files 是空的 → 判不合格，**不是**判通過。
        """
        mf = os.path.join(PACK, 'MANIFEST.json')
        if not os.path.isfile(mf):
            return self.fail('preflight', '0-5 包完整性',
                             '找不到 %s → 這不是一個完整的包（fail-closed：不往下走）' % mf)
        try:
            with io.open(mf, encoding='utf-8') as f:
                man = json.load(f)
        except Exception as e:                                   # noqa: BLE001
            return self.fail('preflight', '0-5 包完整性',
                             '%s 讀不出來：%s: %s' % (mf, type(e).__name__, e))

        files = man.get('files')
        if not isinstance(files, dict) or not files:
            return self.fail('preflight', '0-5 包完整性',
                             'MANIFEST.json 的 files 讀不出來或是空的（型別 %s，%d 項）'
                             % (type(files).__name__, len(files) if hasattr(files, '__len__') else -1))
        # ★總 manifest 的 sha256(條 1 第二項):MANIFEST.sha256 必須存在且與 MANIFEST.json 實算相同(fail-closed)
        ms = os.path.join(PACK, 'MANIFEST.sha256')
        if not os.path.isfile(ms):
            return self.fail('preflight', '0-5 包完整性', '找不到 MANIFEST.sha256(總 manifest 的 sha256)→ 不合格')
        want_m = (io.open(ms, encoding='ascii', errors='replace').read().split() or [''])[0].lower()
        got_m = hashlib.sha256(open(mf, 'rb').read()).hexdigest()
        if want_m != got_m:
            return self.fail('preflight', '0-5 包完整性',
                             '總 manifest sha256 不符:MANIFEST.sha256 記 %s／MANIFEST.json 實算 %s' % (want_m[:16], got_m[:16]))
        # ★包內不得帶 git 歷史(條 1):不得有 release.bundle 鍵、不得有 .git/.bundle/.pack/.idx
        hist = [k for k in files if k.lower().endswith(('.bundle', '.pack', '.idx')) or '/.git/' in k.lower() or k.lower().startswith('.git')]
        for dp, dn, fn in os.walk(PACK):
            if 'wheels' in dp.replace('\\', '/').split('/'):
                continue
            hist += [os.path.join(dp, d_) for d_ in dn if d_.lower() == '.git']
            hist += [os.path.join(dp, f_) for f_ in fn if f_.lower().endswith(('.bundle', '.pack', '.idx'))]
        if hist:
            return self.fail('preflight', '0-5 包完整性', '包內出現 git 歷史物件(安裝包不得帶):%s' % '、'.join(hist[:5]))
        # ★程式樹必須在 MANIFEST 裡(沒有 tree/ 項 = 沒有碼本體 = 不合格;★沒有那一項不等於那一項沒事)
        tree_keys = [k for k in files if k.startswith('tree/')]
        must = ('tree/flask_backend/me129_first_update.py', 'tree/flask_backend/serve.py',
                'tree/00_HANDOFF/RELEASE_GATE.json')
        lack = [m for m in must if m not in files]
        if not tree_keys or lack:
            return self.fail('preflight', '0-5 包完整性',
                             'MANIFEST.files 裡沒有程式樹(tree/…)或缺必備檔 %s → 不合格' % '、'.join(lack))
        if not isinstance(man.get('tree_git_ids'), dict) or len(man['tree_git_ids']) != len(tree_keys):
            return self.fail('preflight', '0-5 包完整性', 'MANIFEST 的 tree_git_ids 與 tree/ 檔數不符 → 不合格')

        bad, checked, total_bytes = [], 0, 0
        for rel in sorted(files):
            p = os.path.join(PACK, rel.replace('/', os.sep))
            want = files[rel]
            if not os.path.isfile(p):
                bad.append('%s：包裡不存在（MANIFEST 記 sha256=%s）' % (rel, str(want)[:16]))
                continue
            h = hashlib.sha256()
            with open(p, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
            got = h.hexdigest()
            size = os.path.getsize(p)
            checked += 1
            total_bytes += size
            # ★逐字元相同（§4-1-2 ③）：不得用前綴比、不得只比 bytes。
            if got != want:
                bad.append('%s：MANIFEST 記 %s／實算 %s／檔 %d bytes' % (rel, want, got, size))

        if bad:
            return self.fail('preflight', '0-5 包完整性',
                             '逐份對 MANIFEST sha256：%d/%d 份不合 → %s'
                             % (len(bad), len(files), '；'.join(bad[:5])))
        return self.step('0-5 包完整性', True,
                         '逐份對 MANIFEST sha256：%d 份全同（共 %d bytes；'
                         '程式樹 %d 檔、無 git 歷史、總 manifest sha256 相符）'
                         % (checked, total_bytes, len(tree_keys)))

    def pre_health(self):
        """★**據實記錄，不當閘門** —— 這是對計畫文字的一處明示偏離，理由是機械的：

        `129_CUTOVER_PLAN` 第二部①寫「健康頁 200」。但 `MACHINES.md` 機器 C 段實記
        **「129 的 port 5000 進場前就是死的（既有故障，非本包造成）」**，
        `restore()` 也因此把斷言寫成「服務存活狀態 **== 進場前**」而不是「活著」。
        ∴ 把「健康頁 200」做成擋門 → **129 首次安裝必然過不了第①步**，
        而擋下來的原因與這次要裝的東西**完全無關**。
        → 這一步的產出是**事實 + 警告**，不是綠紅。真正守住「服務有沒有變壞」的是
          ⑥ 起服務的 health 200，與 `restore()` 的「存活狀態 == 進場前」。
        """
        st, body = None, ''
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % self.port, timeout=5) as f:
                st = f.status
                body = f.read().decode('utf-8', 'replace')[:160]
        except urllib.error.HTTPError as e:
            st = e.code
        except Exception as e:
            body = repr(e)
        self.r['pre_health'] = st
        if st == 200:
            return self.step('0-6 進場前健康頁（據實記錄，不擋門）', True, 'HTTP 200 %s' % body[:100])
        self.warn('進場前健康頁**不是 200**（實得 %s）。★這**不擋安裝**：129 的 5000 進場前'
                  '就是死的（既有故障，見 MACHINES.md 機器 C）。真正的守門在 ⑥ 起服務 health 200。'
                  % (st if st is not None else body[:60]))
        return self.step('0-6 進場前健康頁（據實記錄，不擋門）', True,
                         '實得 %s → 已記警告，續行' % (st if st is not None else body[:60]))

    def pre_diskspace(self):
        """磁碟空間 > 備份檔 ×3。★量的是**三個備份地各自所在的磁碟**，不是「C 槽夠不夠」——
        三地可能落在不同顆碟上，只量一顆等於沒量。"""
        need = 0
        try:
            need += os.path.getsize(self.db)
        except OSError:
            pass
        fb = os.path.join(self.root, 'flask_backend')
        for dirpath, dirnames, filenames in os.walk(fb):
            dirnames[:] = [d for d in dirnames if d not in ('__pycache__', 'auto_backup', 'backup')]
            for fn in filenames:
                try:
                    need += os.path.getsize(os.path.join(dirpath, fn))
                except OSError:
                    pass
        want = need * 3
        self.r['backup_need_bytes'] = need
        rows, ok = [], True
        for label, d in bk129.file_sites():
            drive = os.path.splitdrive(os.path.abspath(d))[0] or os.path.abspath(d)
            try:
                free = shutil.disk_usage(drive + '\\').free
            except Exception as e:
                rows.append('%s(%s)=量不到 %r' % (label, drive, e))
                ok = False
                continue
            rows.append('%s(%s)=%.1f GB' % (label, drive, free / 1e9))
            if free < want:
                ok = False
        if not ok:
            return self.fail('preflight', '0-7 三地磁碟空間 > 備份檔 ×3',
                             '需要 %.2f GB（單份 %.2f GB ×3）；實得 %s'
                             % (want / 1e9, need / 1e9, '；'.join(rows)))
        return self.step('0-7 三地磁碟空間 > 備份檔 ×3', True,
                         '需要 %.2f GB；實得 %s' % (want / 1e9, '；'.join(rows)))

    # ── 0-5. last_good_commit 解不出來也不准崩（中樞裁 2026-07-17）──
    def check_last_good(self):
        """★中樞裁定：`last_good_commit` 現在不改（129 尚未首按，填任何值都是假語義），
          **但部署鏈遇到不可解析的 last_good 時必須「降級用 prev 錨點 + 記警告繼續」**。

        現況（實測，2026-07-17）：`RELEASE_GATE.json` 的 last_good_commit = `dbbf2cd`，
        而**新 repo 的血脈已切斷**（最早 commit ＝ `e84044b`「Clean baseline (history severed)」）
        → `dbbf2cd` 只存在於**舊 repo**，在 129 clone 的新 repo 上**必然**解不出來。
        也就是說：**這不是假想情境，這是 129 首按當天的真實狀態。**

        ★為什麼要明示地測它、而不是靠「反正沒人讀它」：
          本包的回滾錨點一直是 **prev 錨點**（進場前 HEAD，見 0-3），從不讀 last_good。
          所以「last_good 壞掉也不崩」目前是**真的**——但它是**碰巧為真**，不是一條被守住的性質。
          碰巧為真的東西沒有斷言看著它：下一個「順手」拿 last_good 當錨點的人會把它變成崩潰，
          而那一刻是**129 開機守門擋下、現場最需要回滾的那一刻**。
          → 這一步把「碰巧」變成「明示的降級 + 警告 + 斷言」。**這才是它不崩的理由。**

        判準：**永遠回 True**（這一步不擋部署）。它的產出是「警告」與「錨點來源」，不是綠紅。
        """
        raw, why = read_last_good(self.root)
        sha, detail = resolve_commit(self.root, raw)
        if sha:
            self.r['rollback_anchor_source'] = 'prev_anchor'
            return self.step('0-5 last_good_commit 可解析（僅供參考，本包不用它當錨點）', True,
                             '%s → %s；★回滾錨點仍用 prev（進場前 HEAD=%s）'
                             % (why, detail, (self.r['anchor'] or '')[:7]))
        # ★降級路徑：記警告 + 明示改用 prev 錨點 + 繼續（**不中止部署**）。
        self.r['rollback_anchor_source'] = 'prev_anchor_degraded'
        self.warn('last_good_commit 不可解析（%s；%s）→ **降級改用 prev 錨點**（進場前 HEAD=%s）'
                  '，部署繼續。' % (why, detail, (self.r['anchor'] or '')[:7]))
        self.warn('  ↳ 這是預期中的：129 尚未首按，last_good 仍指向舊 repo 的 sha；'
                  '新 repo 血脈已切斷（最早 commit ＝ Clean baseline）→ 解不出來是**正常的**，'
                  '不是故障。本包的回滾從來就用 prev 錨點，不用 last_good。')
        return self.step('0-5 last_good_commit 不可解析 → 降級用 prev 錨點 + 記警告繼續（不崩）', True,
                         '錨點來源=%s' % self.r['rollback_anchor_source'])

    # ── 1. 偵測服務直譯器 ──
    def detect(self):
        self.r['stage'] = 'detect'
        if self.sim == 'detect':
            return self.fail('detect', '1. 偵測服務直譯器', '（演練）強制偵測失敗')
        exe, detail = detect_interpreter(self.root)
        if not exe:
            return self.fail('detect', '1. 偵測服務直譯器', detail)
        self.r['python'] = exe
        return self.step('1. 偵測服務直譯器（以 start.bat 為準）', True, detail)

    # ── 2. 離線裝依賴（單型：已裝好 → pip 自己 no-op）──
    def deps(self):
        self.r['stage'] = 'deps'
        req = os.path.join(self.root, 'flask_backend', 'requirements.txt')
        if not os.path.isfile(req):
            return self.fail('deps', '2. 離線安裝依賴', '找不到 %s' % req)
        wheels = WHEELS if self.sim != 'deps' else os.path.join(PACK, '__no_such_wheels__')
        if self.sim == 'deps':
            _emit('  ! 演練：把 --find-links 指到空目錄，證明「裝不起來」會紅')
        p = run([self.r['python'], '-m', 'pip', 'install', '--no-index',
                 '--find-links', wheels, '--disable-pip-version-check', '-r', req],
                cwd=self.root, timeout=600)
        if p.returncode != 0:
            return self.fail('deps', '2. 離線安裝依賴（--no-index）',
                             'pip exit %s：%s' % (p.returncode, (p.stderr or p.stdout or '').strip()[-240:]))
        already = len([ln for ln in (p.stdout or '').splitlines() if 'already satisfied' in ln.lower()])
        return self.step('2. 離線安裝依賴（--no-index --find-links wheels）', True,
                         'pip exit 0（其中 %d 項本來就已滿足 → 重跑為 no-op）' % already)

    # ── 3. 用「服務自己那支 python」驗 import ──
    def verify_import(self):
        """★這步是 D-36 的實質保險：pip 說裝好了 ≠ 服務 import 得到。
        驗的是**服務真正會用的那支直譯器**，不是 pip 剛好裝到哪。驗不過 → 中止 + 還原。"""
        self.r['stage'] = 'verify_import'
        if self.sim == 'verify_import':
            return self.fail('verify_import', '3. 服務直譯器 import 驗證', '（演練）強制 import 驗證失敗')
        code = ('import flask, flask_cors, waitress, openpyxl, xlrd, jinja2, markupsafe;'
                'print(flask.__version__, waitress.__file__ and "waitress-ok", markupsafe.__version__)')
        p = run([self.r['python'], '-c', code], cwd=os.path.join(self.root, 'flask_backend'), timeout=120)
        if p.returncode != 0:
            return self.fail('verify_import', '3. 服務直譯器 import 驗證',
                             '%s 匯入失敗：%s' % (self.r['python'], (p.stderr or '').strip()[-240:]))
        return self.step('3. 服務直譯器 import 驗證（用它自己跑）', True,
                         '%s → flask %s' % (os.path.basename(self.r['python']), (p.stdout or '').strip()))

    # ── 4. remote（單型）──
    def set_remote(self):
        self.r['stage'] = 'remote'
        if self.sim == 'remote':
            return self.fail('remote', '4. 設定 origin', '（演練）強制 remote 失敗')
        # ★自包裹（中樞紅字令根治）：本次安裝從包內程式樹取碼，**不需要 origin**。
        #   只把 origin URL 設對（供**日後**自動更新用），設不設得成都不阻擋安裝。
        if os.path.isdir(TREE_DIR):
            p = git(self.root, 'remote', 'get-url', 'origin')
            cur = (p.stdout or '').strip()
            if cur != self.remote:
                if cur:
                    git(self.root, 'remote', 'set-url', 'origin', self.remote)
                else:
                    git(self.root, 'remote', 'add', 'origin', self.remote)
            return self.step('4. 設定 origin（自包裹：僅供日後自動更新，不影響本次安裝）', True,
                             self.remote)
        cur = (git(self.root, 'remote', 'get-url', 'origin').stdout or '').strip()
        if cur == self.remote:
            return self.step('4. 設定 origin（單型）', True, '已是目標值 → no-op：%s' % self.remote)
        if not cur:
            p = git(self.root, 'remote', 'add', 'origin', self.remote)
        else:
            p = git(self.root, 'remote', 'set-url', 'origin', self.remote)
        if p.returncode != 0:
            return self.fail('remote', '4. 設定 origin', (p.stderr or '').strip()[:200])
        now = (git(self.root, 'remote', 'get-url', 'origin').stdout or '').strip()
        if now != self.remote:
            return self.fail('remote', '4. 設定 origin', '設完仍是 %r' % now)
        return self.step('4. 設定 origin（單型）', True, '%s → %s' % (cur or '(無)', self.remote))

    def tree_target(self):
        """包內程式樹對應的核可 commit full sha(★只是 MANIFEST 裡的字串標籤,包內沒有歷史物件可查)。"""
        try:
            with io.open(os.path.join(PACK, 'MANIFEST.json'), encoding='utf-8') as f:
                sha = (json.load(f).get('target_commit') or '').strip()
        except Exception:                                            # noqa: BLE001
            return None
        return sha if re.fullmatch(r'[0-9a-f]{40}', sha or '') else None

    # ── 5. 分支橋（程式樹版,條 1）──
    def bridge_tree(self):
        """把包內 tree/ 的核可版程式樹逐檔放進現場 repo,提交成【一顆本機 commit】,再讓本機 `release` 分支指向它。
        ★包內沒有歷史 ⇒ 不是 fetch/ff;回滾錨點仍是進場前的 HEAD(restore() 的 checkout -B + reset --hard 照舊有效:
          新 commit 只留在本機,reset 回錨點後程式碼與追蹤檔都回到進場前)。
        ★安全:放檔前先查「清單內的路徑在現場是未追蹤檔」→ 會被蓋掉 ⇒ 拒絕(與舊 `checkout -B` 遇到未追蹤檔會失敗同一語義),
          不靜默覆蓋現場檔案。"""
        tgt = self.tree_target()
        if not tgt:
            return self.fail('bridge', '5. 分支橋（程式樹）', '讀不到 MANIFEST 的 target_commit(40 位 sha 字串標籤)')
        self.r['tree_target'] = tgt
        with io.open(os.path.join(PACK, 'MANIFEST.json'), encoding='utf-8') as f:
            man = json.load(f)
        ids = man['tree_git_ids']                    # 路徑 → git blob id(包內自證用)
        tt = (man.get('target_tree') or '').strip()
        if not re.fullmatch(r'[0-9a-f]{40}', tt or ''):
            return self.fail('bridge', '5. 分支橋（程式樹）', 'MANIFEST 缺 target_tree(git tree oid)')
        cur_tree = (git(self.root, 'rev-parse', 'HEAD^{tree}').stdout or '').strip()
        if cur_tree == tt and current_branch(self.root) == self.branch:
            return self.step('5. 分支橋（自包裹程式樹，單型）', True, '已在核可版的程式樹 → no-op（tree %s、標籤 %s）' % (tt[:7], tgt[:7]))
        paths = sorted(ids)
        tracked = [x for x in (git(self.root, 'ls-files', '-z').stdout or '').split('\0') if x]
        tset = set(tracked)
        # ① 未追蹤檔撞名 → 拒絕(不蓋)
        coll = [pth for pth in paths if pth not in tset and os.path.exists(os.path.join(self.root, *pth.split('/')))]
        if coll:
            return self.fail('bridge', '5. 分支橋（程式樹）',
                             '現場有 %d 個未追蹤檔與包內程式樹撞名,放進去會蓋掉它們,拒絕:%s' % (len(coll), '；'.join(coll[:5])))
        # ② 現場追蹤、但包內程式樹沒有 ⇒ 該移除(同 checkout 目標版的語義)
        gone = [x for x in tracked if x not in ids]
        # ③ 逐檔放(sha256 先驗,再寫),再 git add / rm,再用 checkout-index 讓 git 依現場 autocrlf 寫出工作檔
        for pth in paths:
            src = os.path.join(TREE_DIR, *pth.split('/'))
            want = man['files']['tree/' + pth]
            if hashlib.sha256(open(src, 'rb').read()).hexdigest() != want:
                return self.fail('bridge', '5. 分支橋（程式樹）', '包內程式樹檔 sha256 不符:%s' % pth)
        for pth in paths:
            dst = os.path.join(self.root, *pth.split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(os.path.join(TREE_DIR, *pth.split('/')), dst)
        CH = 120
        for k in range(0, len(paths), CH):
            a = git(self.root, 'add', '-f', '--', *paths[k:k + CH], timeout=300)
            if a.returncode != 0:
                return self.fail('bridge', '5. 分支橋 git add', (a.stderr or '').strip()[-200:])
        for k in range(0, len(gone), CH):
            git(self.root, 'rm', '-q', '-f', '--ignore-unmatch', '--', *gone[k:k + CH], timeout=300)
        for k in range(0, len(paths), CH):                       # 讓工作檔依現場的 core.autocrlf 重寫(與舊 checkout 同樣的行尾語義)
            git(self.root, 'checkout-index', '-f', '-q', '--', *paths[k:k + CH], timeout=300)
        dirty = git(self.root, 'diff', '--cached', '--quiet').returncode != 0
        if dirty:
            c = git(self.root, '-c', 'user.name=pack129', '-c', 'user.email=pack129@localhost', 'commit', '-q', '-m',
                    '安裝包程式樹 %s(包內無 git 歷史;批次 %s)' % (tgt[:7], man.get('batch') or '-'), timeout=300)
            if c.returncode != 0:
                return self.fail('bridge', '5. 分支橋 commit', ((c.stderr or '') + (c.stdout or '')).strip()[-200:])
        git(self.root, 'checkout', '-q', '-B', self.branch, 'HEAD', timeout=300)
        # ④ 驗『裝進去的樹』:索引裡每個路徑的 blob id == MANIFEST 的 tree_git_ids,且無多餘追蹤檔,且工作樹乾淨
        got = {}
        for rec in (git(self.root, 'ls-files', '-s', '-z').stdout or '').split('\0'):
            if not rec:
                continue
            meta, pth = rec.split('\t', 1)
            got[pth] = meta.split()[1]
        bad = [pth for pth in paths if got.get(pth) != ids[pth]]
        extra = [x for x in got if x not in ids]
        st = [ln for ln in (git(self.root, 'status', '--porcelain', '--untracked-files=no').stdout or '').splitlines() if ln.strip()]
        now_tree = (git(self.root, 'rev-parse', 'HEAD^{tree}').stdout or '').strip()
        if now_tree != tt:
            return self.fail('bridge', '5. 分支橋（程式樹）自證', '裝完 HEAD^{tree}=%s ≠ MANIFEST.target_tree=%s' % (now_tree[:12], tt[:12]))
        if bad or extra or st:
            return self.fail('bridge', '5. 分支橋（程式樹）自證',
                             '裝進去的樹與 MANIFEST 不符:不合 %d、多餘 %d、工作樹不乾淨 %d(例 %s)'
                             % (len(bad), len(extra), len(st), (bad or extra or st)[:2]))
        return self.step('5. 分支橋（自包裹程式樹：零網路零憑證、包內無 git 歷史）', True,
                         '%s → 程式樹 %d 檔(標籤 %s;索引逐檔 blob id == MANIFEST;移除 %d 個舊檔)'
                         % (self.r['anchor'][:7], len(paths), tgt[:7], len(gone)))

    # ── 5. 分支橋（單型）──
    def bridge(self):
        self.r['stage'] = 'bridge'
        if self.sim == 'bridge':
            return self.fail('bridge', '5. 分支橋', '（演練）強制分支橋失敗')
        # ★自包裹路徑（零網路零憑證）：從包內程式樹(tree/)逐檔取碼,不碰 origin、包內沒有任何 git 歷史。
        if os.path.isdir(TREE_DIR):
            return self.bridge_tree()
        f = git(self.root, 'fetch', 'origin', self.branch, timeout=300)
        if f.returncode != 0:
            return self.fail('bridge', '5. fetch origin %s' % self.branch, (f.stderr or '').strip()[-200:])
        target = (git(self.root, 'rev-parse', 'origin/%s' % self.branch).stdout or '').strip()
        if not re.fullmatch(r'[0-9a-f]{40}', target or ''):
            return self.fail('bridge', '5. 分支橋', '拿不到 origin/%s 的 sha（%r）' % (self.branch, target))
        if current_branch(self.root) == self.branch and head_commit(self.root) == target:
            return self.step('5. 分支橋 checkout -B %s origin/%s（單型）' % (self.branch, self.branch), True,
                             '已在目標狀態 → no-op（%s）' % target[:7])
        p = git(self.root, 'checkout', '-B', self.branch, 'origin/%s' % self.branch, timeout=300)
        if p.returncode != 0:
            return self.fail('bridge', '5. 分支橋 checkout -B %s' % self.branch,
                             (p.stderr or '').strip()[-200:])
        if head_commit(self.root) != target or current_branch(self.root) != self.branch:
            return self.fail('bridge', '5. 分支橋', '橋完 HEAD=%s branch=%s，與 origin/%s=%s 不符'
                             % (head_commit(self.root)[:7], current_branch(self.root),
                                self.branch, target[:7]))
        return self.step('5. 分支橋 checkout -B %s origin/%s（單型）' % (self.branch, self.branch), True,
                         '%s → %s' % (self.r['anchor'][:7], target[:7]))

    # ── 6. 接既有 first_update 鏈（D-06）──
    def first_update(self):
        """備份→migrate→brand→起服務→健康頁 200，任一步它自己會還原（me129_first_update.py）。
        ★不重寫這條鏈：它已在 release 上、已有自己的回滾與斷言。本包只負責「把它餵飽並看著它」。"""
        self.r['stage'] = 'first_update'
        script = os.path.join(self.root, 'flask_backend', 'me129_first_update.py')
        if not os.path.isfile(script):
            return self.fail('first_update', '6. 首次更新鏈', '橋完仍找不到 %s' % script)
        cmd = [self.r['python'], script, '--root', self.root, '--db', self.db,
               '--branch', self.branch, '--port', str(self.port)]
        # ★自包裹：碼已由 bridge_tree 放好並提交 → 安全鏈的取碼步（第 3 步）不取碼(零網路零憑證、不去 fetch origin)。
        if os.path.isdir(TREE_DIR):
            cmd += ['--tree-installed']
            if self.r.get('tree_target'):
                cmd += ['--target-commit', self.r['tree_target']]
        env = dict(os.environ)
        if self.sim == 'first_update':
            cmd += ['--simulate-fail', 'migrate']
            env['ATLAS_DRILL'] = '1'
            _emit('  ! 演練：讓 first_update 在 migrate 階段強制失敗')
        _emit('')
        _emit('  ── me129_first_update（D-06 安全鏈）開始 ' + '─' * 26)
        p = run(cmd, cwd=self.root, timeout=1800, env=env)
        for ln in (p.stdout or '').splitlines():
            _emit('  │ ' + ln)
        if p.returncode != 0 and (p.stderr or '').strip():
            for ln in (p.stderr or '').splitlines()[-12:]:
                _emit('  │ ' + ln)
        _emit('  ── me129_first_update 結束（exit %s）' % p.returncode + ' ' + '─' * 20)
        _emit('')
        if p.returncode != 0:
            return self.fail('first_update', '6. 首次更新鏈（備份→migrate→brand→起服務→健康頁）',
                             'me129_first_update exit %s' % p.returncode)
        return self.step('6. 首次更新鏈（備份→migrate→brand→起服務→健康頁 200）', True, 'exit 0')

    # ── 7. 清 129 垃圾檔 ──
    def clean_junk(self):
        """清掉誤打指令生出來的 0 byte 空檔（`cd` / `start` / `timeout` …）。

        ★為什麼限定「檔名在表內 **且** size==0 **且** 未被 git 追蹤」三個條件同時成立：
          少任何一個都可能刪到真東西。這步是收尾的清潔，不是清理工具——
          刪錯檔的代價遠大於留著一個 0 byte 檔。
        """
        removed, skipped = [], []
        tracked = set()
        p = git(self.root, 'ls-files')
        if p.returncode == 0:
            tracked = {x.strip().lower() for x in (p.stdout or '').splitlines()}
        for d in (self.root, os.path.join(self.root, 'flask_backend')):
            if not os.path.isdir(d):
                continue
            for name in JUNK_NAMES:
                fp = os.path.join(d, name)
                if not os.path.isfile(fp):
                    continue
                rel = os.path.relpath(fp, self.root).replace('\\', '/').lower()
                if rel in tracked:
                    skipped.append(rel + '(git 追蹤中)')
                    continue
                try:
                    if os.path.getsize(fp) != 0:
                        skipped.append(rel + '(非 0 byte)')
                        continue
                    os.remove(fp)
                    removed.append(rel)
                except OSError as e:
                    skipped.append('%s(%s)' % (rel, e))
        detail = '刪 %d 個 0 byte 空檔%s' % (
            len(removed), ('：' + '、'.join(removed)) if removed else '（本來就沒有 → no-op）')
        if skipped:
            detail += '；保留 %d 個不符條件的：%s' % (len(skipped), '、'.join(skipped[:4]))
        return self.step('7. 清 0 byte 垃圾檔（單型）', True, detail)

    # ── 8. 按鍵路徑自動驗證（D-35：把 Jim 的第二個動作變成腳本的動作）──
    def _sys_user(self, action, username, password=None):
        """用**服務自己那支 python** 動 sys_users（與偵測到的直譯器一致，見 detect_interpreter）。

        ★為什麼敢在正式機建帳號：這支腳本**本來就有這份 DB 的完整寫入權**（它上一步才剛跑完
          migrate 改 schema）。能跑 migrate 的東西再去 INSERT 一列 sys_users，**不是提權**——
          它早就是最高權限了。真正該管的是「用完有沒有清掉」，所以下面 finally + 斷言殘留數。
        ★最小權限：建 **manager** 不建 admin（`_require_manager` 收 admin/manager 兩者，
          而更新鍵只需要 manager）。
        """
        backend = os.path.join(self.root, 'flask_backend')
        if action == 'create':
            code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                    'print("RESULT:%%r" %% (d.create_user(%r,"deploy_129 按鍵路徑驗證（暫時）",'
                    '"manager",%r),))' % (backend, username, password))
        else:
            code = ('import sys;sys.path.insert(0,r"%s");import database as d;'
                    'us=[u for u in d.list_users() if u["username"]==%r];'
                    '[d.delete_user(u["id"]) for u in us];'
                    'print("REMAIN:%%d" %% len([u for u in d.list_users() if u["username"]==%r]))'
                    % (backend, username, username))
        env = dict(os.environ)
        env['ATLAS_DB'] = self.db
        return run([self.r['python'], '-c', code], cwd=backend, timeout=180, env=env)

    def _http(self, opener, path, payload):
        """真 HTTP（R6：不搜字串、不用 test_client）。回傳 (status, body_dict)。"""
        req = urllib.request.Request(
            'http://127.0.0.1:%d%s' % (self.port, path), data=json.dumps(payload).encode(),
            headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with opener.open(req, timeout=120) as resp:
                return resp.status, json.loads(resp.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(body)
            except Exception:
                return e.code, {'_raw': body[:300]}
        except Exception as e:
            return None, {'_err': repr(e)}

    def verify_update_button(self):
        """★**本步已移走，這裡只留一個大聲的空殼**（中樞裁定 2026-07-24#1）。

        原本這裡驗的是**單一通道化之前**的合約（`POST /api/system/update` 回 200 `already_current`）。
        中樞 2026-07-20 把更新鍵改成「**按鍵只觸發 ie5 排程**」之後，那個斷言**永遠不會再成立**——
        而它會把一台**部署得好好的機器**印成「驗證未過」。**拿舊合約去驗新碼，紅的是紀錄不是機器。**

        現行唯一實作在 `_pack_main.Pack.verify_update_button`（D-42：一份事實一份表述）：
          8-2 GET version_status → 8-3 POST update（觸發）→ 8-4 輪詢 selfcheck（看它跑完）。
        正式入口是 `deploy_129.bat` → `_pack_main.py`；**本檔單獨執行時不做末段驗證**，
        並據實回 False（＝退出碼 3：部署成功、末段未驗），**不假裝驗過**。
        """
        self.r['stage'] = 'verify_button'
        self.r['verify_button'] = False
        self.r['verify_detail'] = ('本檔（_deploy_129.py）不做末段更新鍵驗證：'
                                   '單一通道合約的實作在 _pack_main.Pack（正式入口 deploy_129.bat）')
        self.step('8. 更新鍵路徑驗證（本檔不做；實作在 _pack_main.Pack）', False,
                  self.r['verify_detail'])
        self.warn('★請用 deploy_129.bat（→ _pack_main.py）跑正式流程；'
                  '直接跑本檔只會做到部署，末段更新鍵驗證不會執行。')
        return False

    def _verify_update_button_legacy_removed(self):
        """（保留原註解供追溯，**不再被呼叫**）舉證「更新鍵可用」——不是再更新一次。

        中樞裁定（2026-07-17）：操作卡的**動作數必須 ＝ 1**。原本「請 Jim 按一次更新鍵確認它能用」
        是**第二個動作** → 依 D-35 那是設計錯誤。解法不是把它寫進操作卡了事，是**讓腳本自己按**。

        做什麼：部署成功後，對 **`/api/system/update` 同一個端點**打**真 HTTP**，走**同一條鏈**
        （`_require_manager` → `release_gate.check_release` → fetch → 比對 approved/local）。
        **預期路徑＝「已是最新」**：部署剛把 129 橋到 `origin/release` ＝ `approved_commit`
        → `check_release` 回 `reason='already_current'` → 端點回 **HTTP 200**（app.py 明文：
        `code = 200 if reason == 'already_current' else 403`）。

        ★這條斷言證得了什麼（口徑，R10）：服務活著、路由接得上、登入鏈通、發佈閘讀得到
        `RELEASE_GATE.json`、`git fetch` 在現場網路下走得通、且**閘門判定 129 已在核可版上**。
        ＝「Jim 現在去按那顆鍵，會得到『已是最新』」——**這正是要舉證的東西**。
        ★它證**不了**「有新版時按下去會更新成功」——那條路徑要有新版才測得到，
          已在**模擬 129 的演練 4**（4b/4c）真跑過。**不在這裡假裝測得到**（R6：測不出來就別裝）。

        ★失敗不讓已成功的部署變成 [X]（中樞明示）：本步**回傳 True/False 但不觸發 restore**。
          部署已經成功了——程式碼在新版、DB 已 migrate、健康頁 200。因為「驗證沒過」就把一台
          **好好的機器**回滾掉，是拿一個**確定的好狀態**去換一個**未知的原因**，那才是真的危險。
        """
        self.r['stage'] = 'verify_button'
        _emit('')
        _emit('  ── 按鍵路徑自動驗證（真 HTTP 打更新鍵同一端點）' + '─' * 20)

        import http.cookiejar
        user = 'deploy129_verify'
        # 隨機密碼：只活在這個行程的記憶體裡，不落地、不印出、用完帳號整個刪掉。
        import secrets
        pw = secrets.token_urlsafe(24)

        try:
            c = self._sys_user('create', user, pw)
            if 'RESULT:' not in (c.stdout or '') or "'ok': True" not in (c.stdout or ''):
                return self._verify_fail('建不出臨時驗證帳號：%s'
                                         % ((c.stdout or '') + (c.stderr or '')).strip()[-200:])

            opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            st, body = self._http(opener, '/api/login', {'username': user, 'password': pw})
            if st != 200 or not body.get('ok'):
                return self._verify_fail('臨時帳號登入失敗：status=%s body=%s' % (st, body))
            self.step('8-1 真 HTTP 登入（臨時 manager 帳號）', True, 'status=200')

            # ★同一個端點、同一條鏈。中樞的預期路徑 ＝ 200 + already_current。
            st, body = self._http(opener, '/api/system/update', {})
            reason = body.get('reason', '')
            approved, remote = body.get('approved_commit'), body.get('remote_commit')
            detail = ('HTTP %s　reason=%s　approved=%s　remote=%s　message=%s'
                      % (st, reason, approved, remote,
                         (body.get('error') or body.get('message') or '')[:80]))

            # ★這裡刻意把**兩個不同的事實**分開判，不合成一個綠紅（R10：口徑要標明）：
            #   ① 更新鍵**路徑**可不可用（鏈有沒有真的從頭走到尾）
            #   ② **閘有沒有對齊**（approved_commit == release ⇒ Jim 會看到「已是最新」）
            #   合成一個的話，②的問題會被誤讀成「更新鍵壞了」，而那是**錯的診斷**——
            #   路徑好好的，是閘上的資料還沒對齊。**錯的診斷比沒有診斷更貴。**
            if st == 200 and reason == 'already_current':
                self.r['verify_button'] = True
                self.r['gate_aligned'] = True
                self.r['verify_detail'] = detail
                return self.step('8-2 更新鍵路徑：真 HTTP /api/system/update → 已是最新（200）',
                                 True, detail)
            if st == 403 and reason == 'not_approved':
                # 鏈**確實走完了**（登入→發佈閘→fetch→比對→依規則拒絕→服務照跑）＝ 路徑可用。
                # 但閘上的 approved_commit ≠ 遠端 release → 現場按更新鍵會看到「等待中樞核可」。
                # 依 RELEASE_GATE.json 規則 3，這是**規定好的 fail-closed 正確行為**，不是故障；
                # 但它**不是**中樞預期的 200 路徑 → 據實記為「未對齊」並用退出碼 3 讓它浮上來。
                self.r['verify_button'] = True
                self.r['gate_aligned'] = False
                self.r['verify_detail'] = detail
                self.step('8-2 更新鍵路徑可用（鏈真的從頭走到尾），但**閘尚未對齊**', True, detail)
                self.warn('★發佈閘未對齊：閘上 approved_commit=%s ≠ 遠端 release=%s'
                          % (approved, remote))
                self.warn('  ↳ 後果：這台按更新鍵會看到「等待中樞核可」（fail-closed，服務照跑、'
                          '資料不動）——**這是規定好的正確行為，不是故障**，但也不是「已是最新」。')
                self.warn('  ↳ 這**不是本包能修的**：RELEASE_GATE.json 異動屬中樞放行範圍。請回報中樞。')
                return False
            return self._verify_fail(detail)
        except Exception as e:
            return self._verify_fail('驗證過程劇本外例外：%r' % e)
        finally:
            # ★一定要刪，而且要**斷言真的刪掉了**（不是「呼叫過 delete 就算」）。
            #   留一個 manager 帳號在正式機上，比驗證沒過嚴重得多。
            try:
                d = self._sys_user('delete', user)
                out = (d.stdout or '')
                gone = 'REMAIN:0' in out
                self.step('8-3 臨時驗證帳號已刪除（斷言殘留數 == 0）', gone,
                          out.strip()[-120:] or (d.stderr or '').strip()[-120:])
                if not gone:
                    self.warn('★臨時帳號 %s 可能仍在 DB 裡 → 請回報中樞手動移除。' % user)
            except Exception as e:
                self.step('8-3 臨時驗證帳號已刪除', False, '刪除時例外：%r' % e)
                self.warn('★臨時帳號 %s 可能仍在 DB 裡 → 請回報中樞手動移除。' % user)

    def _verify_fail(self, detail):
        self.r['verify_button'] = False
        self.r['verify_detail'] = detail
        self.step('8-2 更新鍵路徑：真 HTTP /api/system/update', False, detail)
        return False

    # ── ② 多地備份 ＋ 四項驗證（129_CUTOVER_PLAN 第一部）──
    def multisite_backup(self):
        """四地備份 ＋ 四項驗證。**缺一不算成功 → 停，不進第三步。**

        ★這一步失敗**不還原**：它跑在停服務與換碼**之前**，一根手指都還沒動到現場。
          「備份失敗就回滾」聽起來很安全，實際上是拿一個沒必要的動作去碰一個完好的系統。
        """
        self.r['stage'] = 'backup'
        if self.sim == 'backup':
            return self.fail('backup', '② 多地備份 ＋ 四項驗證', '（演練）強制備份驗證失敗')
        _emit('')
        _emit('  ── ② 多地備份 ＋ 四項驗證（缺一不算成功）' + '─' * 22)
        approved = self.r.get('tree_target') or self.tree_target() or ''
        health_text = 'HTTP %s（進場前）' % self.r.get('pre_health')
        try:
            res = bk129.run_full(self.db, self.root, approved or head_commit(self.root),
                                 health_text, PACK if os.path.isdir(TREE_DIR) else None,
                                 approved or None)
        except Exception as e:
            return self.fail('backup', '② 多地備份 ＋ 四項驗證', '備份過程例外：%r' % e)
        self.r['backup'] = {
            'ok': res['ok'], 'zip': os.path.basename(res['zip'] or ''),
            'checks': [(c[0], c[2], c[3]) for c in res['checks']],
            'code_site': res['code_site'],
            'sites': [(l, p) for l, p, _ in res['placed']]}
        if not res['ok']:
            bad = '／'.join(c[0] for c in res['checks'] if not c[2])
            return self.fail('backup', '② 多地備份 ＋ 四項驗證（缺一不算成功）',
                             '未過的項：%s → **停止更新，不進第三步**' % (bad or '第4地(GitHub 碼)'))
        return self.step('② 多地備份 ＋ 四項驗證（四項全過）', True,
                         '%s；三地 sha256 一致' % os.path.basename(res['zip']))

    # ── ③ 停服務 ──
    def stop_before_swap(self):
        """停 watchdog → 停 serve → **複驗 port 無監聽**。

        ★複驗才是這一步的重點：`taskkill` 回 0 只代表「訊號送出去了」，
          不代表埠放掉了。埠沒放掉就換碼 → 舊行程還握著舊的 .py 與 DB handle，
          而它接下來寫回去的東西**會蓋掉剛換好的碼**（且完全安靜）。
        """
        self.r['stage'] = 'stop'
        if self.sim == 'stop':
            return self.fail('stop', '③ 停服務', '（演練）強制停服務失敗')
        pids = pids_on_port(self.port)
        stopped = stop_service(self.port, timeout=30)       # 確定性等待:連續確認無人聽才回 True;逾時回 False(不假設已停)
        alive = port_alive(self.port)
        still = pids_on_port(self.port)
        if (not stopped) or alive or still:
            return self.fail('stop', '③ 停服務（複驗 port 無監聽）',
                             'port %d 仍在監聽（PID %s）' % (self.port, still or '未知'))
        return self.step('③ 停服務（複驗 port 無監聽）', True,
                         '收掉 PID %s；port %d 已無監聽' % (pids or '無（進場前就沒在跑）', self.port))

    # ── ⑦ 冒煙五條（30 秒內）──
    def smoke(self):
        self.r['stage'] = 'smoke'
        if self.sim == 'smoke':
            return self.fail('smoke', '⑦ 冒煙五條（30 秒內）', '（演練）強制冒煙失敗')
        _emit('')
        _emit('  ── ⑦ 冒煙五條（30 秒內）' + '─' * 38)
        try:
            ok, checks, el, degraded = smoke129.run_smoke(
                self.root, self.db, self.port, self.r['python'])
        except Exception as e:
            return self.fail('smoke', '⑦ 冒煙五條（30 秒內）', '冒煙過程例外：%r' % e)
        self.r['smoke'] = {'ok': ok, 'elapsed': el, 'degraded': degraded,
                           'checks': [(c['name'], c['ok'], c['detail']) for c in checks]}
        if not ok:
            bad = '；'.join(c['name'] for c in checks if not c['ok'])
            return self.fail('smoke', '⑦ 冒煙五條（30 秒內）', '未過：%s' % bad)
        if degraded:
            # ★「這次沒驗到」必須出現在現場那張畫面上，不能只留在記錄檔裡。
            #   沉默的降級 ＝ 下一個人會以為五條都驗過了。
            self.warn('⑦ 冒煙的第三、四、五條**這次沒有驗到**（現場尚無 Model／IE 資料，'
                      '首裝時的正常狀態）。★不是驗過了，是未驗。manager 建完 Model 後'
                      '請在畫面上走一次完整動線。')
        return self.step('⑦ 冒煙五條（30 秒內）%s' % ('　★三〜五條未驗' if degraded else ''),
                         True, '%d 條全綠，%.1f 秒' % (len(checks), el or 0))

    def mp_sums(self):
        """三段 MP 的 Σ。★表不存在時回 None，**不回 0** —— 0 和「沒有這張表」是兩件事，
        混在一起會讓「migration 新建了 model_mp」被誤判成「Σ 從 0 變成 N ＝ 資料被動過」。"""
        if not os.path.isfile(self.db):
            return None
        try:
            c = sqlite3.connect('file:' + self.db.replace('\\', '/') + '?mode=ro', uri=True)
        except sqlite3.Error:
            return None
        try:
            c.execute('PRAGMA query_only = ON')
            try:
                row = c.execute('SELECT SUM(cutting_mp), SUM(stitching_mp), SUM(assembly_mp) '
                                'FROM model_mp').fetchone()
            except sqlite3.Error:
                return None
            return tuple(row)
        finally:
            c.close()

    # ── ⑧ 資料完整性複驗 ──
    def integrity(self):
        """`ie_process` 筆數與更新前相同；三段 MP 的 Σ 與更新前相同。"""
        self.r['stage'] = 'integrity'
        if self.sim == 'integrity':
            return self.fail('integrity', '⑧ 資料完整性複驗', '（演練）強制完整性失敗')
        post = fingerprint(self.db)
        self.r['post'] = post
        pre = self.r['pre']
        rows_ok = (post['ie_process_rows'] == pre['ie_process_rows'])
        if not rows_ok:
            return self.fail('integrity', '⑧-a ie_process 筆數 == 更新前',
                             '更新前 %s ／ 更新後 %s' % (pre['ie_process_rows'], post['ie_process_rows']))
        self.step('⑧-a ie_process 筆數 == 更新前', True,
                  '%s 筆（未變）' % post['ie_process_rows'])

        pre_mp, post_mp = self.r.get('pre_mp'), self.mp_sums()
        self.r['post_mp'] = post_mp
        if pre_mp is None:
            # migration 新建 model_mp 是**預期中的**，不是資料被動過。據實記錄，不判紅。
            self.warn('三段 MP 的 Σ：更新前 `model_mp` **表不存在**（migration 新建）→ '
                      '本次無可比較基準，據實記為未驗項，不假裝驗過。更新後 Σ=%r' % (post_mp,))
            self.step('⑧-b 三段 MP 的 Σ == 更新前（更新前無此表 → 未驗項）', True,
                      '更新前=無此表 ／ 更新後=%r' % (post_mp,))
        elif post_mp != pre_mp:
            return self.fail('integrity', '⑧-b 三段 MP 的 Σ == 更新前',
                             '更新前 %r ／ 更新後 %r' % (pre_mp, post_mp))
        else:
            self.step('⑧-b 三段 MP 的 Σ == 更新前', True, '%r（未變）' % (post_mp,))
        return self.step('⑧ 資料完整性複驗', True,
                         'ie_process=%s　actual-header=%s　Σ=%r'
                         % (post['ie_process_rows'], post['actual_headers'], post['actual_sum']))

    # ── 安裝 rollback 入口到 D:\（讓現場一行指令，不用臨場想路徑）──
    def install_rollback(self):
        src = os.path.join(PACK, 'atlas_129_rollback.bat')
        tgt = os.environ.get('ATLAS_ROLLBACK_BAT') or r'D:\atlas_129_rollback.bat'
        try:
            if not os.path.isfile(src):
                return self.warn('包內沒有 atlas_129_rollback.bat → 未安裝還原入口')
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            # ★.bat 用 `%~dp0` 找同目錄的 `_rollback_129.py`，所以放 D:\ 的那份要指回包內。
            with open(src, 'r', encoding='ascii', errors='replace') as f:
                body = f.read()
            body = body.replace('"%~dp0_rollback_129.py"', '"%s"' % os.path.join(PACK, '_rollback_129.py'))
            with open(tgt, 'w', encoding='ascii', errors='replace') as f:
                f.write(body)
            return self.step('還原入口已安裝', True, '%s <備份檔名>' % tgt)
        except Exception as e:
            return self.warn('還原入口安裝失敗（%r）→ 仍可用包內的 %s' % (e, src))

    # ── ★八步的單一表述（R25 帳本單一表述律）──
    def core_sequence(self):
        """回滾範圍內的步驟表。**只有這一份**，`_pack_main.Pack` 也吃它。

        ★這個方法為什麼存在（2026-08-07 實得的真事故，不是設計潔癖）：
          八步原本只接在 `Deploy.run_all`，而現場雙擊走的是 `_pack_main.Pack.run_all`
          —— 它**覆寫**了 `run_all` 並自己抄了一份步驟表。結果：
          ②多地備份／③停服務／⑦冒煙／⑧完整性在**真正的安裝路徑上是死碼**，
          而 pack drill 照樣跑出 **87/87 全綠**（它沒有任何一條斷言在數這些步）。
          ★「兩處各寫一份步驟表」＋「沒有斷言在數步驟」＝ 綠燈與事實脫鉤。
          守著這件事的是 `test_129_pack_steps.py`（數 Pack 真的走過哪幾步）。

        順序即 `129_CUTOVER_PLAN` 第二部：③停服務 → ④換碼 → ⑤migration＋⑥起服務
        （這兩步在 `me129_first_update` 既有安全鏈裡，**不重寫它**）→ ⑦冒煙 → ⑧完整性。
        `detect`／`deps`／`verify_import`／`set_remote` 是**跑得起來的前提**，
        不是八步之一，故排在 ③ 之前。
        """
        return (self.detect, self.deps, self.verify_import, self.set_remote,
                self.stop_before_swap, self.bridge, self.first_update,
                self.smoke, self.integrity)

    # ── 回復安全態（D-37）──
    def restore(self, reason):
        self.r['restored'] = True
        _emit('')
        _emit('  ' + '=' * 62)
        _emit('  自動回復安全態中（原因：%s）' % reason)
        _emit('  ' + '=' * 62)
        _st = stop_service(self.port, timeout=30)
        self.step('還原-0 停服務(複驗 port 連續無人聽)', _st, 'port %d %s' % (self.port, '已無人在聽' if _st else '仍有人在聽:%s' % (pids_on_port(self.port) or '未知')))

        a = self.r['anchor']
        if self.r['anchor_branch']:
            git(self.root, 'checkout', '-B', self.r['anchor_branch'], a, timeout=300)
        else:
            git(self.root, 'checkout', '--detach', a, timeout=300)
        git(self.root, 'reset', '--hard', a, timeout=300)
        back = head_commit(self.root)
        c1 = self.step('還原-1 程式碼回到進場前', back == a, 'HEAD=%s（錨點 %s）' % (back[:7], a[:7]))

        post = fingerprint(self.db)
        self.r['post'] = post
        c2 = self.step('還原-2 DB 三指紋 == 進場前（零損失）', same_fp(post, self.r['pre']),
                       '進場前 %s ／ 還原後 %s' % (fp_str(self.r['pre']), fp_str(post)))

        # ★口徑（R10）：斷言的是「服務存活狀態 == 進場前」，不是「服務活著」。
        #   129 的 port 5000 進場前就是死的（既有故障）；寫成「必須活著」會讓回滾在 129 上自判失敗。
        alive = port_alive(self.port)
        c3 = self.step('還原-3 服務存活狀態 == 進場前', alive == self.r['pre_alive'],
                       '進場前=%s ／ 還原後=%s' % (self.r['pre_alive'], alive))

        self.r['restore_ok'] = bool(c1 and c2 and c3)
        return self.r['restore_ok']

    def run_all(self):
        if self.dry:
            _emit('[dry-run] 會做：偵測 start.bat 的 python → 離線裝 wheels → 用它自己驗 import →')
            _emit('          設 origin=%s → checkout -B %s origin/%s →' % (self.remote, self.branch, self.branch))
            _emit('          me129_first_update（備份→migrate→brand→起服務→健康頁 %d）→ 清 0 byte 垃圾檔' % self.port)
            _emit('          → 按鍵路徑自動驗證：真 HTTP 打 /api/system/update 同一端點，預期「已是最新」200')
            _emit('          任一步失敗 → 自動回復安全態（HEAD/指紋/服務存活狀態 == 進場前）+ 非 0 退出')
            _emit('          （按鍵路徑驗證未過 → 退出碼 3：部署仍成功，只是這次沒驗出來）')
            _emit('          last_good_commit 解不出來 → 降級用 prev 錨點 + 記警告繼續（不中止）')
            _emit('[dry-run] 零動作，什麼都沒改。')
            self.r['ok'] = True
            self.r['stage'] = 'dry_run'
            return self.r

        if not self.preflight():
            # 前置沒過 = 一根手指都還沒動 → 不必還原，也不該還原（還原本身就是動作）。
            self.r['detail'] = '前置檢查不過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # ── ② 多地備份 ＋ 四項驗證 ──
        # ★這一步失敗**不還原**：它跑在停服務與換碼之前，現場一根手指都還沒被動過。
        #   還原本身就是動作，對一個完好的系統做不必要的動作，是把風險憑空造出來。
        if not self.multisite_backup():
            self.r['detail'] = '②多地備份四項驗證未過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # 這之後任一步失敗 → 回復安全態。
        for fn in self.core_sequence():
            if not fn():
                self.restore(self.r['detail'])
                return self.r

        self.clean_junk()
        self.install_rollback()

        # ★部署到此已成功。以下的按鍵路徑驗證**不會**、也**不該**改變這件事：
        #   r['ok'] 在驗證之前就設定，驗證只寫 r['verify_button']。兩個事實分開記，
        #   才印得出「部署成功 + 驗證未過」這個**真實存在**的第三種結果（見 main 的三態退出碼）。
        post = fingerprint(self.db)
        self.r['post'] = post
        self.r['ok'] = True
        self.r['stage'] = 'done'
        self.r['detail'] = ('%s → %s，%s' % (self.r['anchor'][:7], head_commit(self.root)[:7], fp_str(post)))

        self.verify_update_button()
        return self.r


def main():
    ap = argparse.ArgumentParser(description='ME129 一次性部署包驅動（現場請改用 deploy_129.bat）')
    ap.add_argument('--root', default=DEFAULT_REPO)
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--remote', default=DEFAULT_REMOTE)
    ap.add_argument('--branch', default=DEFAULT_BRANCH)
    ap.add_argument('--port', type=int, default=DEFAULT_PORT)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--simulate-fail', default=None, choices=FAIL_STAGES)
    ap.add_argument('--log', default=os.environ.get('ATLAS_DEPLOY_LOG') or
                    os.path.join(PACK, 'deploy_129_last_run.log'))
    a = ap.parse_args()

    global _LOG
    try:
        _LOG = open(a.log, 'w', encoding='utf-8', errors='replace')
    except Exception:
        _LOG = None  # 記錄檔開不了不該擋掉部署——螢幕還在，Jim 還是拍得到照。

    if a.simulate_fail and os.environ.get('ATLAS_DRILL') != '1':
        # 防呆靠明示開關，不靠猜：ATLAS_DRILL 只有演練環境有，Jim 的操作卡上沒有這個字。
        _emit('[X] --simulate-fail 是演練參數，需同時設 ATLAS_DRILL=1。正式部署請跑 deploy_129.bat。')
        return 2

    _emit('=' * 70)
    _emit('deploy_129 — ME129 一次性部署包（全自動；失敗會自動還原，不用你動手）')
    _emit('=' * 70)
    _emit('現場 repo ：%s' % a.root)
    _emit('DB        ：%s' % (a.db or os.path.join(a.root, 'flask_backend', 'data', 'atlas.db')))
    _emit('origin    ：%s' % a.remote)
    _emit('branch    ：%s　服務 port：%d' % (a.branch, a.port))
    _emit('離線依賴  ：%s' % WHEELS)
    _emit('')

    d = Deploy(a)
    try:
        r = d.run_all()
    except Exception as e:
        # 劇本外的例外也算「第一偏差」（D-37）：能還原就還原，不能就講清楚，絕不繼續。
        _emit('')
        _emit('[X] 劇本外的例外：%r' % e)
        if d.r.get('anchor'):
            d.restore('劇本外的例外：%r' % e)
        _emit('=' * 70)
        _emit('[X] 部署中止。請拍照整個視窗回報，不要再按第二次。')
        return 1

    _emit('')
    _emit('=' * 70)
    if r['ok'] and r['stage'] == 'dry_run':
        return 0
    if r['ok']:
        _emit('[OK] 部署成功 —— %s' % r['detail'])
        _emit('[OK] 系統已在新版上跑，可以照常用。')
        # ★據實反映（中樞明示）：部署成功與「按鍵路徑驗證」是**兩個事實**，分開印。
        if r.get('verify_button') and r.get('gate_aligned'):
            _emit('[OK] 按鍵路徑驗證：通過 —— 真 HTTP 打了更新鍵同一端點，回「已是最新」。')
            _emit('     → **更新鍵已經替你按過並驗過了**；你想親眼看的話可以再按一次，不按也已驗過。')
            _emit('     實得：%s' % r['verify_detail'])
            _emit('=' * 70)
            return 0
        _emit('')
        if r.get('verify_button'):
            # 路徑可用、但閘未對齊：這是**診斷**，不是「更新鍵壞了」。措辭要讓現場不會誤修。
            _emit('[!] 按鍵路徑驗證：**鏈可用，但發佈閘尚未對齊**。')
            _emit('    腳本真的打了更新鍵同一端點，鏈**從頭走到尾**（登入→發佈閘→fetch→比對→依規則拒絕）。')
            _emit('    實得：%s' % r['verify_detail'])
            _emit('    → 你現在按更新鍵，會看到「等待中樞核可」。**服務照跑、資料不動，這是設計好的安全行為。**')
            _emit('    → 這**不是**部署失敗，也**不是**更新鍵壞了：是閘上的核可版號還沒對齊，只有中樞能改。')
        else:
            _emit('[!] 按鍵路徑驗證：**未通過** —— %s' % (r['verify_detail'] or '(無詳情)'))
            _emit('    它代表的是：「更新鍵現在能不能用」這件事**這次沒驗出來**。')
        _emit('    ★這**不代表部署失敗**：程式碼、資料庫、服務都已在新版上，系統可以照常使用。')
        _emit('    請拍照整個視窗（或傳回記錄檔）回報，然後照常使用系統。不要再按第二次 deploy_129.bat。')
        _emit('=' * 70)
        return 3
    if r['restored'] and r['restore_ok']:
        _emit('[X] 部署沒有成功 —— 但已自動回復到進場前，系統維持原狀。')
        _emit('    原因：%s' % r['detail'])
        _emit('    請拍照整個視窗回報，不要再按第二次、不要自行修補。')
    elif r['restored']:
        _emit('[X] 部署失敗，且**還原斷言有紅** —— 請立刻回報，不要再按第二次。')
        _emit('    原因：%s' % r['detail'])
    else:
        _emit('[X] 部署中止（還沒動到程式碼/DB，系統維持原狀）：%s' % r['detail'])
    _emit('=' * 70)
    return 1


if __name__ == '__main__':
    sys.exit(main())
