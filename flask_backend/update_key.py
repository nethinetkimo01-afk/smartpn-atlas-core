# -*- coding: utf-8 -*-
"""update_key.py —— 更新鍵後端(規格 `M1_IE\\規格書修正單_20261005_更新鍵.md` + `規格書修正單_20261007_129取包.md`)。

取包來源 = 共享資料夾(路徑在設定檔 `update_source.json`,不寫死在程式;程式一律用 UNC,不倚賴 Y: 磁碟代號)。
  ① status():目前版本(`data/update_state.json`)與【下一包】(共享資料夾裡編號比目前大的最小那一包);
     manager 畫面只拿到「目前版本 / 有沒有新版(第 N 批)/ 是否更新中 / 上一次結果」—— 不含任何路徑、檔名。
  ② apply():把【下一包】交給 `first_boot.py`(備份→停站→換程式→升級庫→起站→檢查→失敗退回)去做,
     以獨立、不出視窗的行程起它(它要把本站停掉,所以不能是本站的子執行緒);
  ③ 共享資料夾連不上 / 裡面沒包:不丟錯誤給畫面(視同「已是最新」),連不上寫進系統記錄(`system_log`)給 manager / admin 查。
"""
import io
import json
import os
import re
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_common as uc

HERE = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(HERE)
DATA = os.path.join(HERE, 'data')
CONF = os.path.join(HERE, 'update_source.json')
STATE = os.path.join(DATA, 'update_state.json')
RESULT = os.path.join(DATA, 'update_result.json')
PACK_RE = re.compile(r'^第(\d+)批(?:_(.*))?$')
SCAN_TIMEOUT = 8          # 秒:共享資料夾連不上時不讓畫面卡住
_LOG_LAST = {}
# 129 第一包預設取包 UNC（Jim extras #2／#7／#14）。站上若缺 update_source.json＝更新鍵不完整；
# 只在「檔案不存在」時寫入，絕不覆蓋各站已改過的設定（與 SITE_CONFIG 不覆蓋原則一致）。
DEFAULT_UNC = r'\\172.16.1.222\ME_Storage\ME Library\IE系統更新'


def _log(level, message):
    """寫進系統記錄;同一句 10 分鐘內只記一次(畫面每次載入都會問,不要把記錄灌爆)。"""
    now = time.time()
    if now - _LOG_LAST.get(message, 0) < 600:
        return
    _LOG_LAST[message] = now
    try:
        import database as db
        db.log_system(level, 'update_key', message)
    except Exception:
        pass


def ensure_source_config():
    """缺 update_source.json 時自動補預設 UNC（只建不蓋）。回 True＝檔案可用。"""
    if os.path.isfile(CONF):
        return True
    try:
        with io.open(CONF, 'w', encoding='utf-8') as f:
            json.dump({
                'unc': DEFAULT_UNC,
                'drive_letter_note': r'Y:\ME Library\IE系統更新(只是備註:磁碟代號每台機器各自掛,程式不讀這一行,只讀 unc)',
                'note': 'auto-seeded: station lacked update_source.json (update-key first-pack gap); edit unc only if this site uses another share',
                'seeded_at': time.strftime('%Y-%m-%d %H:%M:%S'),
            }, f, ensure_ascii=False, indent=2)
            f.write('\n')
        _log('warn', 'update_source.json 缺失,已自動寫入預設取包 UNC(E-UPD-SEED)')
        return True
    except Exception as e:
        _log('error', 'update_source.json 無法建立:%s' % e)
        return False


def write_source_unc(unc):
    """manager 設定取包 UNC。必須是 \\\\ 開頭;寫入後下次 scan 生效。回 (ok, error)。"""
    unc = (unc or '').strip()
    if not unc.startswith('\\\\'):
        return False, '更新來源必須是 UNC 路徑(\\\\主機\\分享\\…),不得用磁碟代號'
    try:
        prev = None
        if os.path.isfile(CONF):
            try:
                with io.open(CONF, encoding='utf-8-sig') as f:
                    prev = json.load(f)
            except Exception:
                prev = {}
        out = dict(prev or {})
        out['unc'] = unc
        out['updated_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        with io.open(CONF, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
            f.write('\n')
        return True, None
    except Exception as e:
        return False, '%s: %s' % (type(e).__name__, e)


def source_dir():
    """取包來源(UNC)。設定檔 `update_source.json` 的 `unc`;磁碟代號那一欄只是備註,程式不讀。
    檔案缺失時先 ensure_source_config()（129 第一包缺口補齊）,仍讀不到才回 None→E-UPD-01。"""
    ensure_source_config()
    try:
        with io.open(CONF, encoding='utf-8-sig') as f:
            unc = (json.load(f).get('unc') or '').strip()
    except Exception as e:
        _log('error', '更新來源設定檔讀不到:%s' % e)
        return None
    if not unc.startswith('\\\\'):
        _log('error', '更新來源設定必須是 UNC 路徑(\\\\主機\\分享\\…),不得用磁碟代號')
        return None
    return unc


def _read(p):
    try:
        with io.open(p, encoding='utf-8-sig') as f:
            return json.load(f)
    except Exception:
        return None


def current_batch():
    """目前批次:★優先用「程式自己算的指紋 = BUILD.json 指紋」驗證過的批次號;驗證不了才退回舊的 update_state.json(只供排序下一包,不顯示)。"""
    try:
        import version_info
        c = version_info.current()
        if c.get('batch_verified') and c.get('batch') is not None:
            return int(c['batch'])
    except Exception:
        pass
    d = _read(STATE) or {}
    try:
        return int(d.get('batch'))
    except Exception:
        return None


# 規格書修正單_20261009_更新取包的共享認證 條 9、11:【連不到路徑】與【認證被拒】要分得開,畫面才說得出是哪一種
#   E-UPD-01 連不到更新路徑(網路斷 / 主機不在 / 逾時 / 設定壞);E-UPD-02 認證被拒(沒權限 / 登入失敗)。
_DENIED_WINERR = {5, 1326, 1219, 1327, 1909, 1331, 2220}      # 存取被拒 / 帳密錯 / 與既有連線衝突 / 帳號停用 …
_DENIED_ERRNO = {13}


def _classify(ex):
    """把掃共享時丟出的例外分成 ('E-UPD-02' 認證被拒 | 'E-UPD-01' 連不到)。只看錯誤種類,不碰任何帳密。"""
    w = getattr(ex, 'winerror', None)
    if isinstance(ex, PermissionError) or w in _DENIED_WINERR or getattr(ex, 'errno', None) in _DENIED_ERRNO:
        return 'E-UPD-02'
    return 'E-UPD-01'


def scan():
    """掃共享資料夾。回 {'ok': 連得到嗎, 'packs': [(批號, 完整路徑, 資料夾名)], 'code': None|'E-UPD-01'|'E-UPD-02'}。
    連不上 / 逾時 ⇒ ok False,並寫系統記錄(不寫帳密;只寫錯誤種類與系統回的一句話)。"""
    src = source_dir()
    if not src:
        return {'ok': False, 'packs': [], 'code': 'E-UPD-01'}
    box = {}

    def work():
        try:
            out = []
            for e in os.scandir(src):
                m = PACK_RE.match(e.name) if e.is_dir() else None
                if m and os.path.isdir(os.path.join(e.path, 'program')):
                    out.append((int(m.group(1)), e.path, e.name))
            box['ok'] = sorted(out)
        except Exception as ex:
            box['err'] = '%s: %s' % (type(ex).__name__, ex)
            box['code'] = _classify(ex)
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(SCAN_TIMEOUT)
    if 'ok' in box:
        return {'ok': True, 'packs': box['ok'], 'code': None}
    code = box.get('code') or 'E-UPD-01'
    _log('error', '更新來源%s(%s):%s' % ('認證被拒' if code == 'E-UPD-02' else '連不上', code,
                                      box.get('err') or ('逾時 %d 秒' % SCAN_TIMEOUT)))
    return {'ok': False, 'packs': [], 'code': code}


def packs():
    """共享資料夾裡的包 [(批號, 完整路徑, 資料夾名)]。連不上 / 逾時 ⇒ [](細節見 scan)。"""
    return scan()['packs']


def next_pack(_scan=None):
    cur = current_batch()
    cur = 0 if cur is None else cur
    ps = [p for p in (_scan['packs'] if _scan else packs()) if p[0] > cur]
    if not ps:
        return None
    n = ps[0][0]                      # 一次只更新到下一包
    return [p for p in ps if p[0] == n][-1]


def scope_of(pack_path):
    """更新包裡 驗收範圍.md 的【範圍】那一句(逐字);沒有那個檔 / 讀不到 ⇒ 空字串(不報錯)。"""
    try:
        t = io.open(os.path.join(pack_path, '驗收範圍.md'), encoding='utf-8-sig').read()
        m = re.search(r'##\s*範圍[^\n]*\n+([^\n#]+)', t)
        return m.group(1).strip() if m else ''
    except Exception:
        return ''


def _fail_result(res, code, reason):
    """把「running 但實際已失敗」的結果檔改寫成誠實的失敗結果(不再讓畫面轉圈)。"""
    out = dict(res)
    out.update({'running': False, 'ok': False, 'code': code, 'reason': reason, 'ts': time.time(),
                'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'last_line': reason})
    try:
        uc.write_json(RESULT, out)
    except Exception:
        pass
    return out


def status():
    cur = current_batch()
    sc = scan()
    nxt = next_pack(sc)
    res = _read(RESULT)
    st = uc.settings()
    running = False
    prog = None
    if res and res.get('running'):
        started = float(res.get('ts', 0))
        pid = res.get('pid')
        if pid and not uc.pid_alive(pid):
            # ★規格:running 但更新行程已不在 ⇒ 立刻判失敗(不等逾時)。標記仍在 ⇒ 下次服務啟動會自動回滾,話要說清楚。
            has_marker = os.path.exists(uc.MARKER)
            res = _fail_result(res, 'E-UPD-97', '更新行程中途消失' + (';下次服務啟動時會自動回滾,系統維持原版本' if has_marker else ',版本沒換'))
        elif time.time() - started > st['total_s'] + st['countdown_s'] + 30 and res.get('step') != 'migrate':      # 升級庫不被砍斷:它還在跑就不改寫成失敗
            res = _fail_result(res, 'E-UPD-30', '更新超過 %d 秒仍沒完成,請通知管理者' % st['total_s'])
        else:
            running = True
            prog = {'step': res.get('step'), 'step_label': res.get('step_label'),
                    'step_s': round(time.time() - float(res.get('step_at') or started), 1),
                    'step_budget_s': res.get('step_budget_s'), 'elapsed_s': round(time.time() - started, 1),
                    'total_s': st['total_s']}
    try:
        import version_info
        _vc = version_info.current()
    except Exception:
        _vc = {'build': None, 'batch_verified': False}
    return {'ok': True, 'current': cur, 'running': running, 'progress': prog, 'build': _vc.get('build'), 'batch_verified': bool(_vc.get('batch_verified')),
            'latest': (res if res and not res.get('running') else None),
            # ★畫面只拿得到批號;路徑、檔名、包資料夾名一概不回
            'available': ({'batch': nxt[0]} if nxt else None),
            # ★規格書修正單_20261009_工具列按鈕與更新鈕 條 11:連不到更新路徑 ⇒ 鈕灰色、提示「連不到更新路徑」(不是綠色)
            'reachable': bool(sc['ok']), 'reach_code': sc['code'], 'poll_timeout_s': st['total_s'] + st['countdown_s'] + 30}
            # ★往來 045 第一項:'field_lock' 不再回(分支已拿掉)


def spawn_independent(cmd, cwd):
    """★把更新行程起成【不是本服務的子行程】:用 WMI Win32_Process.Create,父行程是 WMI 供應者,不是本服務。
    任何針對本服務的 `taskkill /T`(停站、看門狗重啟、人手殺)都殺不到它 —— 更新程式必須活得比它要更新的服務久。
    回 (pid, 'wmi') 或 (None, 錯誤字串)。"""
    ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
          "-Arguments @{CommandLine=$env:UPD_CMD; CurrentDirectory=$env:UPD_CWD}; "
          "if ($r.ReturnValue -eq 0) { 'PID=' + $r.ProcessId } else { 'ERR=' + $r.ReturnValue }")
    env = dict(os.environ, UPD_CMD=subprocess.list2cmdline(cmd), UPD_CWD=cwd)
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', ps], capture_output=True,
                           env=env, timeout=60, creationflags=0x08000000)
        out = (r.stdout or b'').decode('utf-8', 'replace').strip()
        if out.startswith('PID='):
            return int(out[4:]), 'wmi'
        return None, 'wmi 失敗:%s %s' % (out[:80], (r.stderr or b'').decode('utf-8', 'replace')[:120])
    except Exception as e:
        return None, 'wmi 例外:%s: %s' % (type(e).__name__, e)


def apply(port, db_path, mode=None):
    st = status()
    if st['running']:
        return {'ok': False, 'error': '正在更新中,請稍候'}
    m = uc.read_json(uc.MARKER)
    if m and uc.pid_alive(m.get('pid')):
        return {'ok': False, 'error': '上一次更新的收尾還在進行,請稍候'}
    sc = scan()
    nxt = next_pack(sc)
    if not sc['ok']:
        return {'ok': False, 'error': '連不到更新路徑' if sc['code'] == 'E-UPD-01' else '更新路徑認證被拒', 'code': sc['code']}
    if not nxt:
        return {'ok': False, 'error': '已是最新'}
    fb = os.path.join(HERE, 'first_boot.py')           # 程式自帶的那一支(不依賴共享資料夾裡有沒有)
    # 2-18 條 1:不得從網路位置直接執行任何腳本 ⇒ 本機沒有 first_boot.py 就不開始,不改用共享資料夾那一份(2026-10-20 拿掉該退路)
    if not os.path.exists(fb):
        _log('error', '更新程式 first_boot.py 找不到')
        return {'ok': False, 'error': '更新沒有開始'}
    mode = mode or os.environ.get('ATLAS_UPDATE_MODE') or 'station'
    os.makedirs(DATA, exist_ok=True)
    now = time.time()
    # 第一步是權限預檢(2-18 條 16;2026-10-20 起),畫面一開始顯示的就是它,不是「下載更新檔」
    uc.write_json(RESULT, {'running': True, 'target': nxt[0], 'from': st['current'], 'ts': now, 'step': 'precheck',
                           'step_label': uc.STEP_LABEL['precheck'], 'step_at': now,
                           'at': time.strftime('%Y-%m-%d %H:%M:%S')})
    uc.write_json(os.path.join(DATA, 'update_env.json'), {k: v for k, v in os.environ.items() if k.startswith('ATLAS_') or k == 'SKIP_SCHEMA_GUARD'})
    cmd = [sys.executable, fb, '--mode', mode, '--port', str(port), '--tree', TREE,
           '--db', db_path, '--pack', nxt[1], '--packdir', os.path.dirname(nxt[1])]
    pid, how = spawn_independent(cmd, os.path.dirname(fb))
    if pid is None:
        # WMI 起不來:退而求其次用脫離的子行程。first_boot 已不加 /T,但這條路【不受保護】,所以留紀錄、結果檔註明
        _log('error', '更新行程無法獨立起(%s),改用子行程' % how)
        log = io.open(os.path.join(DATA, 'update_run.log'), 'ab')
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             cwd=os.path.dirname(fb), creationflags=0x00000008 | 0x00000200 | 0x08000000)
        pid, how = p.pid, 'child'
    res = _read(RESULT) or {}
    res.update({'pid': pid, 'spawn': how})            # first_boot 一起來也會自己寫 pid;這裡先寫,讓「起了就死」立刻判得出來
    uc.write_json(RESULT, res)
    return {'ok': True, 'started': True, 'target': nxt[0], 'spawn': how}
