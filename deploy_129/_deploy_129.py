# -*- coding: utf-8 -*-
"""_deploy_129.py — ME129 一次性部署包的驅動（deploy_129.bat 唯一會呼叫的東西）。

★設計前提是三條中樞裁決，不是偏好：
  D-35 無人化    —— 全程不得停下來要人決策。沒有 y/n、沒有「請確認」、沒有互動輸入。
  D-36 一次性    —— 正式機只帶「已演練到全綠的自包裹」；現場一條命令，缺什麼都不准現場找。
                    → 依賴全部離線帶在 wheels\\，`--no-index`，現場**不連網**也裝得起來。
  D-37 第一偏差即中止 —— 任一步偏離劇本 → **自動回復安全態 + 非 0 退出**，絕不臨場補救。

★「安全態」的定義（回滾的驗收標準，不是感覺）：
    程式碼逐檔 sha256 == 進場前的快照(範圍 = 包內程式樹的每一個路徑;★2026-10-15 起不用 git HEAD,129 沒有 git)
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
# ★安裝路徑不寫死(工單第一項):安裝目標由 _site_detect 偵測(+ 中樞確認檔),預設值在包內 install_target.json。
import _site_detect as site          # noqa: E402
DEFAULT_PORT = int(os.environ.get('ATLAS_PORT') or site.load_config().get('port') or 5000)

ACTUAL_COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'
FAIL_STAGES = ('detect', 'deps', 'verify_import', 'bridge', 'spec', 'first_update',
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


# ── 程式碼快照(無 git 的回滾錨點)──────────────────────────────────────────
#   ★2026-10-15 工單〈安裝目標路徑與開機自啟_129實戰缺陷〉第五項:主鏈去 git 化。
#     129 沒有 git(現場實得:第 3 步 FileNotFoundError = subprocess 找不到 git 執行檔,堆疊見逐步記錄)。
#     回滾錨點改成【程式碼逐檔 sha256 快照】:範圍 = 包內程式樹的每一個路徑在現場的那一份(不存在記 None)。
#     還原 = 被換掉的檔從程式碼備份放回、新加的檔移走 → 再拍一次快照,必須與錨點逐檔相同。

def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 16), b''):
            h.update(blk)
    return h.hexdigest()


BACKUP_RECORD = '_code_backup_record.json'


def load_code_backup(root, since=0.0):
    """讀 <安裝根>/_code_backup/ 底下【時間 ≥ since】最早的那一份換碼紀錄(= 這次按下去之後第一次真的換碼)。
    回 {'dir','replaced','added'} 或 None。給一鍵安裝第 4 步失敗時還原程式碼用。"""
    base = os.path.join(root, '_code_backup')
    best = None
    if not os.path.isdir(base):
        return None
    for d in os.listdir(base):
        rec = os.path.join(base, d, BACKUP_RECORD)
        try:
            with io.open(rec, encoding='utf-8') as f:
                j = json.load(f)
        except Exception:                                            # noqa: BLE001
            continue
        if j.get('time', 0) >= since and (best is None or j['time'] < best[0]):
            best = (j['time'], {'dir': os.path.join(base, d), 'replaced': j.get('replaced') or [], 'added': j.get('added') or [],
                                'spec': j.get('spec')})
    return best[1] if best else None


def manifest():
    with io.open(os.path.join(PACK, 'MANIFEST.json'), encoding='utf-8') as f:
        return json.load(f)


def tree_paths(man=None):
    """包內程式樹的相對路徑(以 / 分隔),來自 MANIFEST 的 files 鍵(tree/ 開頭者)。"""
    man = man or manifest()
    return sorted(k[5:] for k in (man.get('files') or {}) if k.startswith('tree/'))


def code_snapshot(root, paths):
    """{相對路徑: sha256 或 None(不存在)}。"""
    out = {}
    for pth in paths:
        fp = os.path.join(root, *pth.split('/'))
        out[pth] = _sha256_file(fp) if os.path.isfile(fp) else None
    return out


CRLF_EXT = ('.bat', '.cmd')                  # cmd.exe 解析的檔:現場一律寫成 CRLF(與舊 git checkout 的行尾語義相同;裸 LF 的 .bat 遇到標籤 / goto 會被 cmd 吃壞)


def installed_ok(path, want):
    """現場那一份是否等於包內那一份:一般檔逐位元(sha256 == MANIFEST);.bat/.cmd 比「換回 LF 後」的 sha256。"""
    if not os.path.isfile(path):
        return False
    b = open(path, 'rb').read()
    if hashlib.sha256(b).hexdigest() == want:
        return True
    return path.lower().endswith(CRLF_EXT) and hashlib.sha256(b.replace(b'\r\n', b'\n')).hexdigest() == want


def put_file(src, dst):
    """放檔:.bat/.cmd 轉 CRLF 寫出,其餘原樣複製。"""
    if dst.lower().endswith(CRLF_EXT):
        b = open(src, 'rb').read().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        with open(dst, 'wb') as f:
            f.write(b)
    else:
        shutil.copyfile(src, dst)


def snapshot_id(snap):
    return hashlib.sha256(json.dumps(sorted(snap.items()), ensure_ascii=False).encode('utf-8')).hexdigest()


def snapshot_diff(a, b):
    """兩份快照逐檔不同的路徑清單。"""
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def pack_label(man=None):
    """版本識別 = 包名 + MANIFEST sha256(不用 commit / 分支)。"""
    try:
        with io.open(os.path.join(PACK, 'MANIFEST.sha256'), encoding='utf-8') as f:
            msha = f.read().split()[0].strip()
    except Exception:                                                # noqa: BLE001
        try:
            msha = _sha256_file(os.path.join(PACK, 'MANIFEST.json'))
        except Exception:                                            # noqa: BLE001
            msha = '?'
    return '%s(MANIFEST %s)' % (os.path.basename(PACK), msha[:16])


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


SPEC_REL = 'spec/IE_spec_Jim.xlsx'           # 包內與安裝目標底下的同一個相對位置(boot.py setup_env 也讀 <根>\\spec\\IE_spec_Jim.xlsx)
SPEC_ENV = 'ATLAS_IE_SPEC_XLSX'
_ENV_KEY = r'HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment'


def is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:                                                # noqa: BLE001
        return False


def machine_env_get(name):
    """讀機器層環境變數(登錄檔);沒有 → None。"""
    p = run(['reg', 'query', _ENV_KEY, '/v', name], timeout=30)
    if p.returncode != 0:
        return None
    for ln in (p.stdout or '').splitlines():
        t = ln.split(None, 2)
        if len(t) == 3 and t[0].lower() == name.lower():
            return t[2].strip()
    return None


def machine_env_set(name, value):
    """設 / 刪機器層環境變數(需系統管理員)。演練 seam:ATLAS_DRILL=1 且 ATLAS_ENV_SCOPE=process 時只動本行程。回 (ok, detail)。"""
    if os.environ.get('ATLAS_DRILL') == '1' and os.environ.get('ATLAS_ENV_SCOPE') == 'process':
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value
        return True, '(演練)只設本行程,不動機器層'
    if value is None:
        p = run(['reg', 'delete', _ENV_KEY, '/v', name, '/f'], timeout=30)
        return p.returncode == 0, (p.stderr or p.stdout or '').strip()[-160:]
    p = run(['setx', name, value, '/M'], timeout=60)
    return p.returncode == 0, (p.stderr or p.stdout or '').strip()[-160:]


def verify_spec(python, root, path, use_env=True):
    """用安裝目標自己的 python 與自己的 ie_excel_source 真的讀一次規格檔:讀得到、解析得出欄位表。回 (ok, detail)。
    use_env=False:把 ATLAS_IE_SPEC_XLSX 拿掉再讀(證明換另一個啟動器、沒人設變數時也讀得到 → 不只在某一條啟動路徑成立)。"""
    fb = os.path.join(root, 'flask_backend')
    code = ('import os,sys;sys.path.insert(0,os.getcwd());import ie_excel_source as s;'
            'd=s._data();z=(d or {}).get("zone_cols") or {};'
            'print("PATH=%s"%s.XLSX);print("OK=%s"%(d is not None));print("ZONES=%d"%len(z));print("ERR=%s"%s.load_error())')
    env = dict(os.environ)
    env.pop(SPEC_ENV, None)
    if use_env:
        env[SPEC_ENV] = path
    p = run([python, '-c', code], cwd=fb, timeout=180, env=env)
    out = dict(ln.split('=', 1) for ln in (p.stdout or '').splitlines() if '=' in ln)
    zones = int(out.get('ZONES', '0') or 0) if (out.get('ZONES') or '0').isdigit() else 0
    ok = p.returncode == 0 and out.get('OK') == 'True' and zones > 0 and os.path.normcase(os.path.normpath(out.get('PATH', ''))) == os.path.normcase(os.path.normpath(path))
    return ok, '讀的檔=%s;解析=%s;分區欄位表 %d 區;錯誤=%s%s' % (
        out.get('PATH'), out.get('OK'), zones, out.get('ERR'), ('' if p.returncode == 0 else ';exit %s %s' % (p.returncode, (p.stderr or '')[-160:])))


def start_site_service(root, port, timeout=90):
    """用【現場自己的】flask_backend\\start.bat 起服務(還原時起回舊版用),等 port 有人聽。回 (ok, detail)。
    ★不另造啟動方式:start.bat 是現場啟動的單一真相來源(與 detect_interpreter 同一個依據)。"""
    bat = os.path.join(root, 'flask_backend', 'start.bat')
    if not os.path.isfile(bat):
        return False, '找不到 %s' % bat
    try:
        subprocess.Popen(['cmd', '/c', bat], cwd=os.path.dirname(bat), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=0x00000008 | 0x00000200 | 0x08000000)
    except Exception as e:                                           # noqa: BLE001
        return False, '起不來:%r' % (e,)
    t0 = time.time()
    while time.time() - t0 < timeout:
        if port_alive(port):
            return True, 'port %d 已有人聽(%.0f 秒)' % (port, time.time() - t0)
        time.sleep(1)
    return False, '等了 %d 秒 port %d 仍無人聽' % (timeout, port)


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
        self.port = a.port
        self.db = a.db or os.path.join(self.root, 'flask_backend', 'data', 'atlas.db')
        self.sim = a.simulate_fail
        self.dry = a.dry_run
        self.r = {'ok': False, 'stage': 'init', 'restored': False, 'restore_ok': None,
                  'steps': [], 'anchor': None, 'anchor_files': None, 'code_backup': None, 'python': None,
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
        # ★無 git(第五項):現場「是不是 Atlas 安裝」看 flask_backend\start.bat 在不在,不看 .git;讀不到 git 不是異常。
        if not os.path.isfile(os.path.join(self.root, 'flask_backend', 'start.bat')):
            return self.fail('preflight', '0-1 安裝目標存在', '%s 底下找不到 flask_backend\\start.bat(這不像是 Atlas 的安裝)' % self.root)
        self.step('0-1 安裝目標存在', True, self.root)

        # ★0-2 提權(工單第三項 4):開機自啟以 SYSTEM 註冊、規格來源設機器層變數、停 SYSTEM 起的服務 —— 三件都要系統管理員。
        #   未提權就停手(什麼都沒動),不讓它跑到一半才因權限失敗(今天 129:SYSTEM 起的服務、ie5 身分停不掉)。
        if is_admin():
            self.step('0-2 以系統管理員身分執行', True, '已提權')
        elif os.environ.get('ATLAS_DRILL') == '1' and os.environ.get('ATLAS_ALLOW_NONADMIN') == '1':
            self.warn('(演練)未提權,照演練 seam 繼續;開機自啟改以目前使用者、一次性觸發註冊(只驗註冊與 /query,不驗 SYSTEM/開機)')
        else:
            return self.fail('preflight', '0-2 以系統管理員身分執行', '未提權 → 請在「一鍵安裝.bat」上按右鍵 →「以系統管理員身分執行」(什麼都還沒動)')

        # ★回滾錨點 = 程式碼逐檔快照(範圍 = 包內程式樹的每一個路徑在現場的那一份)。拍不到就不准開始。
        try:
            paths = tree_paths()
            snap = code_snapshot(self.root, paths)
        except Exception as e:                                       # noqa: BLE001
            return self.fail('preflight', '0-3 回滾錨點(程式碼逐檔快照)', '拍不到快照:%r → 不敢開始' % (e,))
        if not paths:
            return self.fail('preflight', '0-3 回滾錨點(程式碼逐檔快照)', 'MANIFEST 裡沒有程式樹路徑 → 不敢開始')
        self.r['anchor_files'] = snap
        self.r['anchor'] = snapshot_id(snap)
        have = sum(1 for v in snap.values() if v)
        self.step('0-3 回滾錨點(程式碼逐檔快照,不用 git)', True,
                  '快照 %s;包內程式樹 %d 個路徑,現場已有 %d 個、沒有 %d 個' % (self.r['anchor'][:12], len(paths), have, len(paths) - have))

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

    def tree_target(self):
        """包內程式樹對應的 commit full sha(★只是 MANIFEST 裡的字串標籤,包內沒有歷史物件可查)。"""
        try:
            sha = (manifest().get('target_commit') or '').strip()
        except Exception:                                            # noqa: BLE001
            return None
        return sha if re.fullmatch(r'[0-9a-f]{40}', sha or '') else None

    # ── 5. 換碼（程式樹逐檔,無 git）──
    def bridge_tree(self):
        """把包內 tree/ 逐檔放進安裝目標。★一次 git 呼叫都沒有(第五項)。
        ① 包內每一檔先驗 sha256 == MANIFEST;② 會被蓋掉的現場檔先備份到 <安裝根>/_code_backup/<時間>/;
        ③ 逐檔放;④ 放完逐檔驗現場 sha256 == MANIFEST。
        包外的現場檔一律不動(沒有 git 就分不出哪些是程式、哪些是現場資料 → 寧可留著)。"""
        self.r['tree_target'] = self.tree_target()
        man = manifest()
        files = man.get('files') or {}
        paths = tree_paths(man)
        if not paths:
            return self.fail('bridge', '5. 換碼（程式樹）', 'MANIFEST 沒有程式樹路徑')
        for pth in paths:
            if _sha256_file(os.path.join(TREE_DIR, *pth.split('/'))) != files['tree/' + pth]:
                return self.fail('bridge', '5. 換碼（程式樹）', '包內程式樹檔 sha256 不符:%s' % pth)
        todo = [pth for pth in paths if not installed_ok(os.path.join(self.root, *pth.split('/')), files['tree/' + pth])]
        if not todo:
            return self.step('5. 換碼（程式樹，單型）', True, '現場已逐檔等於本包 → no-op(%s)' % pack_label(man))
        bdir = os.path.join(self.root, '_code_backup', time.strftime('%Y%m%d_%H%M%S'))
        replaced, added = [], []
        try:
            for pth in todo:
                dst = os.path.join(self.root, *pth.split('/'))
                if os.path.isfile(dst):
                    bk = os.path.join(bdir, *pth.split('/'))
                    os.makedirs(os.path.dirname(bk), exist_ok=True)
                    shutil.copy2(dst, bk)
                    replaced.append(pth)
                else:
                    added.append(pth)
        except Exception as e:                                       # noqa: BLE001
            return self.fail('bridge', '5. 換碼:備份被換掉的現場檔', '備份失敗(一檔都還沒換):%r' % (e,))
        self.r['code_backup'] = {'dir': bdir, 'replaced': replaced, 'added': added}
        try:                                                         # 留一份紀錄:外層(一鍵安裝)第 4 步失敗時靠它把程式碼還原到按下去之前
            os.makedirs(bdir, exist_ok=True)
            with io.open(os.path.join(bdir, BACKUP_RECORD), 'w', encoding='utf-8') as f:
                json.dump({'time': time.time(), 'pack': pack_label(man), 'replaced': replaced, 'added': added}, f, ensure_ascii=False)
        except Exception as e:                                       # noqa: BLE001
            return self.fail('bridge', '5. 換碼:寫程式碼備份紀錄', '寫不進紀錄(一檔都還沒換):%r' % (e,))
        self.step('5-a 備份會被換掉的現場檔', True, '%d 檔 → %s;新增 %d 檔(還原時移走)' % (len(replaced), bdir, len(added)))
        for pth in todo:
            dst = os.path.join(self.root, *pth.split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            put_file(os.path.join(TREE_DIR, *pth.split('/')), dst)
        bad = [pth for pth in paths if not installed_ok(os.path.join(self.root, *pth.split('/')), files['tree/' + pth])]
        if bad:
            return self.fail('bridge', '5. 換碼（程式樹）自證', '放完逐檔比對 MANIFEST 不符 %d 檔(例 %s)' % (len(bad), bad[:3]))
        return self.step('5. 換碼（包內程式樹逐檔：零網路零憑證、不呼叫 git）', True,
                         '換 %d 檔(其中新增 %d);程式樹 %d 檔逐檔 == MANIFEST(.bat/.cmd 以 CRLF 寫出、換回 LF 後比);%s'
                         % (len(todo), len(added), len(paths), pack_label(man)))

    # ── 5b. 規格來源(工單 三之一:包內帶規格檔 → 裝到安裝目標底下 → 設機器層變數 → 真的讀得到才往下)──
    def install_spec(self):
        self.r['stage'] = 'spec'
        if self.sim == 'spec':
            return self.fail('spec', '5b. 規格來源', '（演練）強制規格來源失敗')
        man = manifest()
        want = (man.get('files') or {}).get(SPEC_REL)
        src = os.path.join(PACK, *SPEC_REL.split('/'))
        if not want or not os.path.isfile(src):
            return self.fail('spec', '5b. 規格來源', '包內沒有規格檔 %s(MANIFEST %s)→ 不往下裝(不得裝完才讓員工撞到「規格來源讀不到」)'
                             % (SPEC_REL, '有記' if want else '沒記'))
        if _sha256_file(src) != want:
            return self.fail('spec', '5b. 規格來源', '包內規格檔 sha256 與 MANIFEST 不符')
        dst = os.path.join(self.root, *SPEC_REL.split('/'))
        prev_file = _sha256_file(dst) if os.path.isfile(dst) else None
        bk = None
        if prev_file and prev_file != want:
            bk = dst + '.before_%s' % time.strftime('%Y%m%d_%H%M%S')
            shutil.copy2(dst, bk)
        self.r['spec_backup'] = {'dst': dst, 'had': prev_file is not None, 'bk': bk,
                                 'env_prev': machine_env_get(SPEC_ENV), 'env_set': False}
        if prev_file != want:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
        self.step('5b-1 規格檔放到安裝目標底下', _sha256_file(dst) == want, '%s(sha256 %s;原本%s)' % (
            dst, want[:12], '沒有' if prev_file is None else ('相同' if prev_file == want else '不同,已備份 %s' % os.path.basename(bk))))
        ok, det = machine_env_set(SPEC_ENV, dst)
        self.r['spec_backup']['env_set'] = ok
        os.environ[SPEC_ENV] = dst                                   # 本鏈後面起的服務(me129_first_update)直接繼承
        if not ok:
            return self.fail('spec', '5b-2 設機器層 %s' % SPEC_ENV, '設不進去:%s' % det)
        self.step('5b-2 設機器層 %s = %s' % (SPEC_ENV, dst), True, det or '(setx /M)')
        cb = self.r.get('code_backup')
        if cb:                                                       # 規格的進場前狀態也寫進換碼紀錄:外層(一鍵安裝第 4 步失敗)還原時一起回復
            try:
                rec = os.path.join(cb['dir'], BACKUP_RECORD)
                with io.open(rec, encoding='utf-8') as f:
                    j = json.load(f)
                j['spec'] = self.r['spec_backup']
                with io.open(rec, 'w', encoding='utf-8') as f:
                    json.dump(j, f, ensure_ascii=False)
            except Exception as e:                                   # noqa: BLE001
                self.warn('規格的進場前狀態寫不進換碼紀錄(%r):外層還原時規格檔需人工確認' % (e,))
        ok1, d1 = verify_spec(self.r['python'], self.root, dst, use_env=True)
        if not self.step('5b-3 驗規格來源(帶變數):讀得到、解析得出欄位表', ok1, d1):
            return self.fail('spec', '5b-3 驗規格來源', '讀不到或解析不出欄位表:%s' % d1)
        ok2, d2 = verify_spec(self.r['python'], self.root, dst, use_env=False)
        if not self.step('5b-4 驗規格來源(不帶變數 = 換另一個啟動器):仍讀同一份', ok2, d2):
            return self.fail('spec', '5b-4 驗規格來源(不帶變數)', '只在帶變數的啟動路徑上成立:%s' % d2)
        return True

    def restore_spec(self):
        sb = self.r.get('spec_backup')
        if not sb:
            return True
        ok = True
        try:
            if sb['bk'] and os.path.isfile(sb['bk']):
                shutil.copy2(sb['bk'], sb['dst'])
            elif not sb['had'] and os.path.isfile(sb['dst']):
                os.remove(sb['dst'])
        except Exception as e:                                       # noqa: BLE001
            ok = False
            _emit('  [X] 規格檔還原例外:%r' % (e,))
        if sb.get('env_set'):
            e_ok, det = machine_env_set(SPEC_ENV, sb['env_prev'])
            ok = ok and e_ok
        if sb['env_prev'] is None:
            os.environ.pop(SPEC_ENV, None)
        else:
            os.environ[SPEC_ENV] = sb['env_prev']
        return self.step('還原-4 規格檔與 %s 回到進場前' % SPEC_ENV, ok, '變數回到 %r' % sb['env_prev'])

    def bridge(self):
        self.r['stage'] = 'bridge'
        if self.sim == 'bridge':
            return self.fail('bridge', '5. 換碼', '（演練）強制換碼失敗')
        if not os.path.isdir(TREE_DIR):
            return self.fail('bridge', '5. 換碼', '包內沒有程式樹 tree\\(本鏈只從包內取碼,不連網、不用 git)')
        return self.bridge_tree()

    # ── 6. 接既有 first_update 鏈（D-06）──
    def first_update(self):
        """備份→migrate→brand→起服務→健康頁 200，任一步它自己會還原（me129_first_update.py）。
        ★不重寫這條鏈：它已在 release 上、已有自己的回滾與斷言。本包只負責「把它餵飽並看著它」。"""
        self.r['stage'] = 'first_update'
        script = os.path.join(self.root, 'flask_backend', 'me129_first_update.py')
        if not os.path.isfile(script):
            return self.fail('first_update', '6. 首次更新鏈', '橋完仍找不到 %s' % script)
        cmd = [self.r['python'], script, '--root', self.root, '--db', self.db,
               '--branch', 'pack', '--port', str(self.port), '--no-git']
        # ★自包裹：碼已由 bridge_tree 逐檔放好 → 安全鏈的取碼步（第 3 步）不取碼；--no-git:該鏈一次 git 都不呼叫。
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

        ★為什麼限定「檔名在表內 **且** size==0 **且** 不是本包程式樹的檔」三個條件同時成立：
          少任何一個都可能刪到真東西。這步是收尾的清潔，不是清理工具——
          刪錯檔的代價遠大於留著一個 0 byte 檔。
        """
        removed, skipped = [], []
        try:
            tracked = {x.lower() for x in tree_paths()}          # 本包程式樹裡有的路徑一律不刪(不靠 git)
        except Exception:                                        # noqa: BLE001
            tracked = set()
        for d in (self.root, os.path.join(self.root, 'flask_backend')):
            if not os.path.isdir(d):
                continue
            for name in JUNK_NAMES:
                fp = os.path.join(d, name)
                if not os.path.isfile(fp):
                    continue
                rel = os.path.relpath(fp, self.root).replace('\\', '/').lower()
                if rel in tracked:
                    skipped.append(rel + '(本包程式樹的檔)')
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
            res = bk129.run_full(self.db, self.root, approved or 'unknown',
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
        tgt = os.environ.get('ATLAS_ROLLBACK_BAT') or os.path.join(self.root, 'atlas_129_rollback.bat')   # 不寫死磁碟機:放安裝目標底下
        try:
            if not os.path.isfile(src):
                return self.warn('包內沒有 atlas_129_rollback.bat → 未安裝還原入口')
            os.makedirs(os.path.dirname(tgt), exist_ok=True)
            # ★.bat 用 `%~dp0` 找同目錄的 `_rollback_129.py`，所以放 D:\ 的那份要指回包內。
            with open(src, 'r', encoding='ascii', errors='replace') as f:
                body = f.read()
            body = body.replace('"%~dp0_rollback_129.py"', '"%s" --root "%s" --port %d' % (os.path.join(PACK, '_rollback_129.py'), self.root, self.port))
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
        return (self.detect, self.deps, self.verify_import,
                self.stop_before_swap, self.bridge, self.install_spec, self.first_update,
                self.smoke, self.integrity)

    # ── 回復安全態（D-37）──
    def restore(self, reason):
        """★無 git 版(第五項 + 第六項):程式碼從 _code_backup 放回、新加的檔移走;服務進場前活著就用現場自己的
        start.bat 起回舊版。三項逐項斷言,任一項不符 → r['restore_fail'] 寫明哪一項、實際值 vs 進場前值(不得「不明」)。"""
        self.r['restored'] = True
        _emit('')
        _emit('  ' + '=' * 62)
        _emit('  自動回復安全態中（原因：%s）' % reason)
        _emit('  ' + '=' * 62)
        _st = stop_service(self.port, timeout=30)
        self.step('還原-0 停服務(複驗 port 連續無人聽)', _st, 'port %d %s' % (self.port, '已無人在聽' if _st else '仍有人在聽:%s' % (pids_on_port(self.port) or '未知')))

        cb = self.r.get('code_backup')
        err = []
        if cb:
            for pth in cb['replaced']:
                try:
                    dst = os.path.join(self.root, *pth.split('/'))
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(os.path.join(cb['dir'], *pth.split('/')), dst)
                except Exception as e:                               # noqa: BLE001
                    err.append('%s:%r' % (pth, e))
            for pth in cb['added']:
                try:
                    fp = os.path.join(self.root, *pth.split('/'))
                    if os.path.isfile(fp):
                        os.remove(fp)
                except Exception as e:                               # noqa: BLE001
                    err.append('%s:%r' % (pth, e))
        self.restore_spec()
        anchor = self.r.get('anchor_files') or {}
        now = code_snapshot(self.root, sorted(anchor))
        diff = snapshot_diff(anchor, now)
        c1 = self.step('還原-1 程式碼逐檔 sha256 == 進場前快照', not diff and not err,
                       ('放回 %d 檔、移走 %d 檔;快照 %s' % (len(cb['replaced']), len(cb['added']), snapshot_id(now)[:12]) if cb
                        else '本次還沒換碼(程式碼未動);快照 %s' % snapshot_id(now)[:12])
                       if not diff and not err else
                       '不符 %d 檔(例 %s;實際 %s vs 進場前 %s);放回錯誤 %d' % (
                           len(diff), diff[:1], (now.get(diff[0]) or '無')[:12] if diff else '-',
                           (anchor.get(diff[0]) or '無')[:12] if diff else '-', len(err)))

        post = fingerprint(self.db)
        self.r['post'] = post
        c2 = self.step('還原-2 DB 三指紋 == 進場前（零損失）', same_fp(post, self.r['pre']),
                       '進場前 %s ／ 還原後 %s' % (fp_str(self.r['pre']), fp_str(post)))

        if self.r['pre_alive'] and not port_alive(self.port):
            sok, sdetail = start_site_service(self.root, self.port)
            self.step('還原-3a 進場前服務是活的 → 用現場的 start.bat 起回(舊版)', sok, sdetail)
        # ★口徑（R10）：斷言的是「服務存活狀態 == 進場前」，不是「服務活著」。
        alive = port_alive(self.port)
        c3 = self.step('還原-3 服務存活狀態 == 進場前', alive == self.r['pre_alive'],
                       '進場前=%s ／ 還原後=%s' % (self.r['pre_alive'], alive))

        bad = []
        if not c1:
            bad.append('程式碼雜湊:不符 %d 檔(例 %s,實際 %s vs 進場前 %s)' % (
                len(diff), diff[:1], (now.get(diff[0]) or '無')[:12] if diff else '-', (anchor.get(diff[0]) or '無')[:12] if diff else '-')
                if diff else '程式碼放回時出錯 %d 檔(例 %s)' % (len(err), err[:1]))
        if not c2:
            bad.append('DB 指紋:實際 %s vs 進場前 %s' % (fp_str(post), fp_str(self.r['pre'])))
        if not c3:
            bad.append('服務是否在聽:實際 %s vs 進場前 %s' % (alive, self.r['pre_alive']))
        self.r['restore_fail'] = bad
        self.r['restore_ok'] = not bad
        return self.r['restore_ok']

    def run_all(self):
        if self.dry:
            _emit('[dry-run] 會做：偵測 start.bat 的 python → 離線裝 wheels → 用它自己驗 import →')
            _emit('          從包內程式樹逐檔換碼(先備份被換掉的檔;不呼叫 git、不連網) →')
            _emit('          me129_first_update（備份→migrate→brand→起服務→健康頁 %d）→ 清 0 byte 垃圾檔' % self.port)
            _emit('          → 按鍵路徑自動驗證：真 HTTP 打 /api/system/update 同一端點，預期「已是最新」200')
            _emit('          任一步失敗 → 自動回復安全態（程式碼逐檔雜湊/DB 指紋/服務存活狀態 == 進場前）+ 非 0 退出')
            _emit('          （按鍵路徑驗證未過 → 退出碼 3：部署仍成功，只是這次沒驗出來）')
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
        self.r['detail'] = ('換上 %s，%s' % (pack_label(), fp_str(post)))

        self.verify_update_button()
        return self.r


def main():
    ap = argparse.ArgumentParser(description='ME129 一次性部署包驅動（現場請改用 deploy_129.bat）')
    ap.add_argument('--root', default=None, help='不給 = 依 _site_detect 偵測(演練才給)')
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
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
    _emit('安裝目標  ：%s' % a.root)
    _emit('DB        ：%s' % (a.db or os.path.join(a.root, 'flask_backend', 'data', 'atlas.db')))
    _emit('本包      ：%s　服務 port：%d(不用 git、不連網)' % (pack_label(), a.port))
    _emit('離線依賴  ：%s' % WHEELS)
    _emit('')

    if not a.root:                                                   # 安裝目標不寫死:沒給就偵測(工單第一項)
        det = site.decide(a.port)
        for ln in det['lines']:
            _emit(ln)
        if not det['ok']:
            _emit('[X] 停在安裝目標偵測(什麼都沒動):請把這個畫面拍給中樞。')
            return 5
        a.root = det['root']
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
