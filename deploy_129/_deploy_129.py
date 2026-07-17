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
"""
import argparse
import io
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time

PACK = os.path.dirname(os.path.abspath(__file__))
WHEELS = os.path.join(PACK, 'wheels')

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
FAIL_STAGES = ('detect', 'deps', 'verify_import', 'remote', 'bridge', 'first_update')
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
    return run(['git'] + list(args), cwd=root, **kw)


def head_commit(root):
    p = git(root, 'rev-parse', 'HEAD')
    return (p.stdout or '').strip() if p.returncode == 0 else ''


def current_branch(root):
    """回傳分支名；detached HEAD 回 None。"""
    p = git(root, 'symbolic-ref', '--quiet', '--short', 'HEAD')
    return (p.stdout or '').strip() or None if p.returncode == 0 else None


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


def stop_service(port, timeout=30):
    pids = pids_on_port(port)
    for pid in pids:
        try:
            run(['taskkill', '/PID', str(pid), '/F', '/T'], timeout=30)
        except Exception:
            pass
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not port_alive(port):
            return True
        time.sleep(1)
    return not port_alive(port)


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
                  'pre': None, 'post': None, 'pre_alive': None, 'detail': ''}

    def step(self, name, ok, detail=''):
        self.r['steps'].append({'name': name, 'ok': bool(ok), 'detail': detail})
        _emit('  %s %s%s' % ('[OK]' if ok else '[X] ', name, ('　— %s' % detail) if detail else ''))
        return ok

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
        self.step('0-4 拍進場前快照', True, '%s　服務存活=%s' % (fp_str(pre), self.r['pre_alive']))
        return True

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

    # ── 5. 分支橋（單型）──
    def bridge(self):
        self.r['stage'] = 'bridge'
        if self.sim == 'bridge':
            return self.fail('bridge', '5. 分支橋', '（演練）強制分支橋失敗')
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

    # ── 回復安全態（D-37）──
    def restore(self, reason):
        self.r['restored'] = True
        _emit('')
        _emit('  ' + '=' * 62)
        _emit('  自動回復安全態中（原因：%s）' % reason)
        _emit('  ' + '=' * 62)
        stop_service(self.port, timeout=30)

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
            _emit('          任一步失敗 → 自動回復安全態（HEAD/指紋/服務存活狀態 == 進場前）+ 非 0 退出')
            _emit('[dry-run] 零動作，什麼都沒改。')
            self.r['ok'] = True
            self.r['stage'] = 'dry_run'
            return self.r

        if not self.preflight():
            # 前置沒過 = 一根手指都還沒動 → 不必還原，也不該還原（還原本身就是動作）。
            self.r['detail'] = '前置檢查不過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # 這之後任一步失敗 → 回復安全態。
        for fn in (self.detect, self.deps, self.verify_import, self.set_remote, self.bridge,
                   self.first_update):
            if not fn():
                self.restore(self.r['detail'])
                return self.r

        self.clean_junk()
        post = fingerprint(self.db)
        self.r['post'] = post
        self.r['ok'] = True
        self.r['stage'] = 'done'
        self.r['detail'] = ('%s → %s，%s' % (self.r['anchor'][:7], head_commit(self.root)[:7], fp_str(post)))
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
        _emit('=' * 70)
        return 0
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
