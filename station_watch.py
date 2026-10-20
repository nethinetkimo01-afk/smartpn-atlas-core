# -*- coding: utf-8 -*-
r"""常駐測試站的看門狗(Jim 2026-08-19 13:4x N-2:「★掛掉 → 自己重起,並在 _OUTBOX 記一行」)。

★每 60 秒問一次【站在不在】:★㈠ 5140 有沒有 LISTENING ★㈡ `/api/health` 200(★逾時 20 秒)
  —— ★兩個★任一不成立 → ★重起 → ★在 `_OUTBOX` 記一行。
★★C-1041(`G-215`):★★不看程式碼 mtime(★規格 `DC\1_規格\測試站規格.md` **3-2d-2**)。
★★_OUTBOX 只寫【要 Jim 知道的】那一種,★一句話,★不附證據不附出處。
★★連續不通只記【第一次】那一行 —— ★否則他手機上會被同一件事洗版。
"""
import io
import json                                            # ★★`C-1335`:`GUARD_JSON` 落檔
import os
import re                                                  # ★C-1069(`G-218`):`note()` 的錨改用正規式
import sys
import time
import traceback

# ★★C-684:★本支是用 `pythonw` 起的(★Jim:★不得開新 console、不得彈視窗)
#   ⇒ ★`sys.stdout` 是 **None**,★任何 print / reconfigure 都會在 import 當下炸掉,
#     ★而且★沒有任何畫面看得到它炸了(★第一版就是這樣:起來 2 秒後不見,站掛了沒人重起)。
#   ★∴ ★先把 stdout/stderr 接到檔案,★再 import 會 print 的東西。
WATCHLOG = r'D:\smartpn-station\watch.log'
os.makedirs(os.path.dirname(WATCHLOG), exist_ok=True)
_lf = io.open(WATCHLOG, 'a', encoding='utf-8', errors='replace', buffering=1)
sys.stdout = _lf
sys.stderr = _lf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import station                                             # noqa: E402

OUTBOX = r'D:\smartpn-datacenter\DC\2_指令\02_OUT.md'
# ★★C-687(Jim 2026-08-19 16:1x P1/P4):★看板上「可驗」那幾行★不得在站沒開時還掛著網址。
#   ★★為什麼由【看門狗】來寫,★不是由 runner 寫:
#     ★runner 那邊的閘門(Ensure-Station / Write-Board)★已經改好了,★但★現在跑的那支
#     ★是 15:53 用【改前的檔】起的 ⇒ ★要整支重起才生效,★而重起它 = 砍掉正在跑的那一圈。
#   ★★Jim 逐字:「★P1 最先做 —— ★它不需要站起來,只是把假的字改掉。」
#   ★∴ ★看門狗每 60 秒探測完★順手把【可驗清單.md】寫成當下實得:
#     ★通   → 貼真正的可驗內容(可驗清單_內容.md)
#     ★不通 → ★只留一行「測試站未啟動,暫時無法驗」⇒ ★舊 runner 照貼也是【真的】
VERIFY_SRC = r'D:\smartpn-datacenter\DC\3_過程\可驗清單_內容.md'
VERIFY_OUT = r'D:\smartpn-datacenter\DC\3_過程\可驗清單.md'
DOWN_LINE = '★測試站未啟動,暫時無法驗 —— ★現在沒有可以點的網址(自己會一直重試)'


def write_verify(up):
    """★把可驗清單寫成【當下實得】。★站沒開就★不留網址。"""
    if up:
        try:
            body = io.open(VERIFY_SRC, encoding='utf-8').read()
        except OSError:
            return
    else:
        body = DOWN_LINE + '\n'
    try:
        cur = io.open(VERIFY_OUT, encoding='utf-8').read()
    except OSError:
        cur = None
    if cur != body:                      # ★沒變就不寫,★免得每 60 秒攪動 Drive 同步
        io.open(VERIFY_OUT, 'w', encoding='utf-8', newline='\n').write(body)


EVERY = 60
# ★★C-1041(`G-215`)· 2026-09-14 ★中樞裁定★逐字:
#   【看門狗只看【5140 有沒有 LISTENING】,不看程式碼 mtime。
#     程式碼變了要重起 → 由紅向自己在還原完之後明確叫一次重起,不靠看門狗猜。
#     理由:看門狗的職責是「站掛了叫起來」,不是「程式變了自動重啟」,兩件混在一起就會互踢。】
#   ⇒ ★★【比程式碼時間 → 重起】那一整段(★它的三個常數 ＋ 那一支走檔案樹的函式)
#     ★與 `C-1041` 第一刀那個【量測閂】★★一起拿掉。
#   ★★為什麼:★紅向/驗收每一案都寫被監看的檔 ⇒ ★時間戳一律換成現在 ⇒ ★看門狗 60 秒內必定
#     重起一次,★落在下一趟量測中途 ⇒ `ERR_CONNECTION_REFUSED` ⇒ ★★假綠 ⇒ ★連續四圈孤兒圈。
#   ★規格:`DC\1_規格\測試站規格.md` **3-2d-2**(★條文 ＋ 驗收 W1~W7 ＋ 紅向 R1~R3)。
#   ★★本段★刻意★不把那幾個舊名字寫出來 —— ★規格 W4 逐字要它們在本檔★各 0 次,
#     ★而【註解自己滿足了判準】是庫裡逐字記過的一型。


# ★★C-1069(`G-218`)· 規格 `DC\1_規格\測試站規格.md` **3-2d-2b** ㈠㈡ —— ★★三選一判是③【系統寫錯】:
#   ★舊版的錨★靠【`02_OUT` 裡碰巧有某個字面】,★而 `C-999` 補了那張【開放問題狀態表】之後
#     ★整份★找不到那個序列 ⇒ `ValueError: substring not found` ⇒ ★★站救回來了(`W3` 合),
#     ★★而【在 `_OUTBOX` 記一行】★一個位元都沒寫出去(★`C-1055` ★真的跑出來的)。
#   ★★㈠ ★兩條路★都要有:★路一 有 `^## ` ⇒ 插在【★第一個】之前(`02_OUT` 逐字【最新在最上面】);
#     ★路二 ★一個 `^## ` 都沒有 ⇒ ★接在★檔尾。★★缺一 = ★下一個【substring not found】。
#   ★★㈡ ★整支包 `try` —— ★【救站】是 Jim `N-2` 的★主條,【記一行】是★附條
#     ⇒ ★★附條炸掉★★不得讓 `tick()` 中斷(★中斷 ⇒ `_state['down']` 停在舊值 ⇒
#       【連續不通只記第一次】那一條★跟著死);★★而★寫不進去★要在 `watch.log` 留一行(★★不得靜默)。
_OUT_ANCHOR_RE = re.compile(r'(?m)^## ')


def note(line):
    try:
        s = io.open(OUTBOX, encoding='utf-8').read()
        m = _OUT_ANCHOR_RE.search(s)
        blk = '## %s · 要你知道的\n\n%s\n\n' % (time.strftime('%Y-%m-%d %H:%M'), line)
        if m:                                              # ★路一
            head, tail = s[:m.start()], s[m.start():]
        else:                                              # ★路二:接在檔尾
            head, tail = s, ''
            if not head.endswith('\n\n'):                  # ★否則 `##` 會接在別人那一行尾巴
                head += '\n' if head.endswith('\n') else '\n\n'
        io.open(OUTBOX, 'w', encoding='utf-8', newline='\n').write(head + blk + tail)
    except Exception:
        # ★★寫不進去★不得靜默(★規格 3-2d-2b ㈡)—— ★而主條(救站)★已經做完了
        print('%s note() 寫不進 02_OUT ★附條炸掉,不拖垮主條' % time.strftime('%H:%M:%S'))
        traceback.print_exc()


_state = {'down': False}


def tick():
    """★一次檢查:站在 → 什麼都不做;站不在 → 重起 + (第一次才)在 _OUTBOX 記一行。

    ★★【站在不在】★兩個都要成立(★規格 `測試站規格.md` **3-2d-2** ①②):
      ㈠ `station._listen_pid()` —— ★誰在聽 5140(★問作業系統,★不問 pid 檔)
      ㈡ `station.health()` —— `/api/health` **200**(★Jim **N-2** 本來就有的那一條)
    ★★兩個都要 = ★更嚴,★不是更鬆:★只看 ㈠ ⇒ 站在聽卻每一發都 500 會被判成活;
      ★只看 ㈡ ⇒ ★裁定逐字那一句【只看 LISTENING】就沒有落地。
    """
    # 2-24 條 10~13:更新流程換版期間寫維護旗標 ⇒ 這一輪不重起站(服務本來就短暫不在);
    #   旗標過了最長時限(= 更新總逾時)由 maint_state 自己刪掉 ⇒ 下一輪照常接管。
    try:
        sys.path.insert(0, station.FB)
        import update_common as _uc
        _ms = _uc.maint_state()
    except Exception:
        _ms = None
    if _ms == 'active':
        if not _state.get('maint'):
            print('%s 更新換版中(維護模式),暫停重起' % time.strftime('%H:%M:%S'))
        _state['maint'] = True
        return
    if _state.get('maint') or _ms == 'expired':
        print('%s 維護模式%s,恢復接管' % (time.strftime('%H:%M:%S'), '超過最長時限自動解除' if _ms == 'expired' else '已解除'))
    _state['maint'] = False
    lp = station._listen_pid()
    ok, _msg = station.health()
    up = bool(lp) and ok
    write_verify(up)                     # ★★P1/P4:每一次探測完都把可驗清單寫成當下實得
    if up:
        _state['down'] = False
        return
    print('%s 站不在(LISTENING=%s · health=%s) → 重起'
          % (time.strftime('%H:%M:%S'), lp, ok))
    try:
        station.stop()
        station.start()
        ok2, _ = station.health()
    except SystemExit:
        ok2 = False
    except Exception:
        ok2 = False                      # ★★起站丟任何例外都不得讓看門狗中斷(★16:0x 那次的根因)
    write_verify(ok2)
    if not _state['down']:
        # ★連續不通只記第一次 —— ★否則同一件事會把他手機洗版
        note('測試站剛才掛了,已經自己重起%s;網址和帳密沒變。'
             % ('成功' if ok2 else '失敗 —— 現在還開不起來'))
    _state['down'] = not ok2


# ── ★★C-1330 · 2026-10-06 · 孤兒 console host 清掃 ＋ 記憶體保險 ──────────────
#   ★依據:`2_指令\01_IN.md`【2026-10-06 中樞第十九則 · 定稿】【一】★逐字:
#     1【清孤兒從 keeper 每 5 分鐘一次,改成★每 60 秒一次,★放進已在背景跑的
#        `station_watch.py`(它本來就 pythonw、每 60 秒、沒有視窗)。不另開排程、不另開視窗。】
#     2【清法照 `keeper.ps1` C-1328 那四條全中才動(只 conhost/OpenConsole、父已不在、
#        沒有可見視窗、不在保護名單),逐支按程式編號停,不准用名稱一次砍全部、
#        不准碰 5140、不准重開機。keeper 那段保留當第二道。】
#     3【`station_watch.py` 裡查詢或呼叫外部程式一律不出視窗(Windows 用 CREATE_NO_WINDOW)
#        且等它結束;查不到就這一趟不動(同 C-1043 紀律)。】
#     4【記憶體保險:每趟量一次,≥ 85% → 把執行端設定檔 Pause 改 true,
#        看板第一行寫「記憶體 xx% 自動暫停」。只暫停,不砍執行端。】
#   ★依據 Jim 2026-10-06 ★逐字:「一直開黑色視窗就是要當機」「我已關,你不要再出問題,去查」
#
#   ★★【一】3 怎麼做到的:★★本段★一支外部程式都不叫 —— ★全部走 Win32 API(`ctypes`):
#     `CreateToolhelp32Snapshot` 列行程 · `EnumWindows` 認可見視窗 ·
#     `GlobalMemoryStatusEx` 量記憶體 · `OpenProcess` + `TerminateProcess` 停。
#     ★★理由(★不是偷懶,★是根因):★要清的東西★就是【開子行程留下來的 conhost】——
#       ★用 `powershell` 子行程去查,★那一趟自己就再生一次行程建立(★`CREATE_NO_WINDOW`
#       ★只保證★不配 console,★而 keeper 那一側是★每 5 分鐘一次所以壓得住,
#       ★每 60 秒一次★壓不住)⇒ ★★不叫外部程式 = ★這一層★結構上生不出黑窗。
#     ★★「查不到就這一趟不動」:★下面每一支查詢★失敗一律回 `None`,
#       ★而 `sweep_console_hosts()` 看到 `None` ★一支都不動(★`C-1043` 同一條紀律:
#       ★【數不到】不等於【不在】)。
import ctypes                                              # noqa: E402
import ctypes.wintypes as _wt                              # noqa: E402

_CONSOLE_NAMES = ('conhost.exe', 'openconsole.exe')
_KEEP_PREFIX = ('python', 'windowsterminal')                # ★保護名單(★照 keeper C-1328 ④)
RUNNER_CFG = r'D:\smartpn-datacenter\DC\2_指令\04_RUNNER設定.md'
BOARD = r'D:\smartpn-datacenter\DC\00_看板.md'
BOARD_MAX = 2000                                           # ★`C-855` 硬上限
MEM_STOP = 80                                              # ★★`C-1335`【二】2 逐字【≥ 80%(原 85%)】
#   ★原本是 **85**(★第十九則【一】4)—— ★★被【第二十則】【二】2 ★逐字取代。★原值不藏:
#     `MEM_STOP = 85  # ★【一】4 逐字【≥ 85%】`
COUNT_STOP = 8                                             # ★★`C-1335`【二】1 逐字【總數 > 8】
#   ★★逐字是【>】★不是【≥】⇒ ★剛好 8 支★不暫停(★實得:10-06 10:56~11:20 共 25 趟,
#     ★`left` 在 **3~8** 之間震盪,★最高★剛好 8 ⇒ ★門檻就壓在那上面一格)。
GUARD_JSON = r'D:\smartpn-datacenter\DC\3_過程\黑窗守門_實得.json'
#   ★★為什麼要這份落檔:★`00_看板.md` 是★產出檔(★看門狗每 60~120 秒整份覆蓋)⇒
#     ★這一支★直接寫看板★活不過一次 keeper。★∴ ★它只寫★實得,
#     ★★看板那一行由★唯一寫手 `board_progress.py` ★讀這份落檔來寫。
_MEM_LINE_RE = re.compile(r'(?m)^★記憶體 \d+% 自動暫停.*\r?\n')


class _PE32(ctypes.Structure):
    _fields_ = [('dwSize', _wt.DWORD), ('cntUsage', _wt.DWORD),
                ('th32ProcessID', _wt.DWORD),
                ('th32DefaultHeapID', ctypes.POINTER(ctypes.c_ulong)),
                ('th32ModuleID', _wt.DWORD), ('cntThreads', _wt.DWORD),
                ('th32ParentProcessID', _wt.DWORD), ('pcPriClassBase', ctypes.c_long),
                ('dwFlags', _wt.DWORD), ('szExeFile', ctypes.c_char * 260)]


class _MEMSTATEX(ctypes.Structure):
    _fields_ = [('dwLength', _wt.DWORD), ('dwMemoryLoad', _wt.DWORD),
                ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                ('ullTotalPageFile', ctypes.c_ulonglong),
                ('ullAvailPageFile', ctypes.c_ulonglong),
                ('ullTotalVirtual', ctypes.c_ulonglong),
                ('ullAvailVirtual', ctypes.c_ulonglong),
                ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]


def _procs():
    """★列【行程編號 / 父編號 / 檔名】—— ★查不到回 `None`(★不是空集合)。"""
    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)      # TH32CS_SNAPPROCESS
    if snap in (0, -1, 0xFFFFFFFF, ctypes.c_void_p(-1).value):
        return None
    out = []
    try:
        e = _PE32()
        e.dwSize = ctypes.sizeof(_PE32)
        if not k32.Process32First(snap, ctypes.byref(e)):
            return None
        while True:
            out.append((int(e.th32ProcessID), int(e.th32ParentProcessID),
                        e.szExeFile.decode('mbcs', 'replace')))
            if not k32.Process32Next(snap, ctypes.byref(e)):
                break
    except Exception:
        return None
    finally:
        k32.CloseHandle(snap)
    return out or None


def _visible_pids():
    """★有【可見的最上層視窗】的那些行程編號 —— ★查不到回 `None`。

    ★等於 keeper C-1328 的 ③【`MainWindowHandle` = 0 才動】。
    """
    u32 = ctypes.windll.user32
    got = set()
    cb = ctypes.WINFUNCTYPE(_wt.BOOL, _wt.HWND, _wt.LPARAM)

    def _one(h, _l):
        if u32.IsWindowVisible(h):
            p = _wt.DWORD(0)
            u32.GetWindowThreadProcessId(h, ctypes.byref(p))
            if p.value:
                got.add(int(p.value))
        return True
    if not u32.EnumWindows(cb(_one), 0):
        return None                                         # ★枚舉失敗 ⇒ 這一趟不動
    return got


def _name_of(pid):
    """★停之前★再問一次名字(★庫裡記過:程式編號會被作業系統重用)。查不到回 `None`。"""
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))            # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        n = _wt.DWORD(len(buf))
        if not k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return None
        return os.path.basename(buf.value)
    finally:
        k32.CloseHandle(h)


def _kill(pid):
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x0001, False, int(pid))            # PROCESS_TERMINATE
    if not h:
        return False
    try:
        return bool(k32.TerminateProcess(h, 1))
    finally:
        k32.CloseHandle(h)


def mem_pct():
    """★記憶體使用率(整數%)—— ★查不到回 `None`。"""
    m = _MEMSTATEX()
    m.dwLength = ctypes.sizeof(_MEMSTATEX)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return None
    return int(m.dwMemoryLoad)


def sweep_console_hosts(procs_fn=None, vis_fn=None, kill_fn=None):
    """★四條★全中才停;★任一查詢量不到 ⇒ ★這一趟★一支都不動。

    ★★三個參數★只給【量選別度】用(★預設 `None` = ★真查詢,★常駐跑的就是這一路):
      ★真環境裡★造不出孤兒 conhost(★兩種造法實測 conhost 都跟著父結束)⇒
      ★`swept = 0` 與【尺壞了】★長得一樣 ⇒ ★★餵一組人造的行程清單★才量得出
      ★【四條各自擋得住 / 該停的真的停】(★落檔 `3_過程/C1330_選別度_實得.json`)。
    """
    ps = (procs_fn or _procs)()
    vis = (vis_fn or _visible_pids)()
    if ps is None or vis is None:
        print('%s SWEEP skip=查詢量不到(procs=%s · visible=%s)'
              % (time.strftime('%H:%M:%S'), ps is None, vis is None))
        return (None, None, None)
    live = set(p for p, _pp, _n in ps)
    keep = set([os.getpid()])
    for p, _pp, n in ps:
        if n.lower().startswith(_KEEP_PREFIX):
            keep.add(p)
    looked = swept = 0
    for p, pp, n in ps:
        if n.lower() not in _CONSOLE_NAMES:                 # ① 只 conhost / OpenConsole
            continue
        looked += 1
        if p in keep:                                       # ④ 保護名單
            continue
        if pp in live:                                      # ② 父還在 ⇒ 還在做事
            continue
        if p in vis:                                        # ③ 還有可見窗 ⇒ 不動
            continue
        nm = _name_of(p)
        if nm is None or nm.lower() not in _CONSOLE_NAMES:  # ★編號被重用 ⇒ 不動
            continue
        if (kill_fn or _kill)(p):
            swept += 1
    left = len([1 for p, _pp, n in ((procs_fn or _procs)() or ps)
                if n.lower() in _CONSOLE_NAMES])
    print('%s SWEEP mem=%s looked=%d swept=%d left=%d'
          % (time.strftime('%H:%M:%S'), mem_pct(), looked, swept, left))
    return (looked, swept, left)


def _pause_runner():
    """★把執行端設定檔 `Pause` 改 true —— ★只暫停,★不砍執行端、★不重開機(【二】1 逐字)。

    ★回 `(有沒有被本趟改到, 改完檔上實值)`;★讀不到 ⇒ 例外往上丟(★呼叫端包著)。
    """
    s = io.open(RUNNER_CFG, encoding='utf-8', newline='').read()
    s2 = re.sub(r'(?m)^(Pause\s*=\s*)false\s*$', lambda m: m.group(1) + 'true', s)
    if s2 != s:
        io.open(RUNNER_CFG, 'w', encoding='utf-8', newline='').write(s2)
    m = re.search(r'(?m)^Pause\s*=\s*(\w+)\s*$', s2)
    return (s2 != s, m.group(1) if m else None)


def _board_first(line, old_re):
    """★看板【標題之後那一行】寫一行;★同類舊行先清掉。★`C-855` 硬上限 2,000 b。

    ★★`C-1335` 修掉的 bug:★原本那一行是
      `b2 = b2[:i + len(nl)] + nl + line + nl if i >= 0 else line + nl + b2`
      ⇒ ★★把★第一行之後★整份丟掉(★看板只剩標題與那一行)。★現在接回去。
    ★★而這一支★只在【直接寫看板】那條路用;★常態路是寫 `GUARD_JSON` 給 `board_progress.py` 讀。
    """
    b = io.open(BOARD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in b else '\n'
    b2 = old_re.sub('', b)
    i = b2.find(nl)
    if i >= 0:
        b2 = b2[:i + len(nl)] + nl + line + nl + b2[i + len(nl):]
    else:
        b2 = line + nl + b2
    if b2 != b and len(b2.encode('utf-8')) <= BOARD_MAX:
        io.open(BOARD, 'w', encoding='utf-8', newline='').write(b2)
        return True
    return False


def console_count():
    """★`console host` ★**總數**(★不是孤兒數)—— ★查不到回 `None`。

    ★★【二】1 逐字是【console host ★總數 > 8】⇒ ★這一支量的是★總數,
      ★與 `sweep_console_hosts()` 回的 `left` 同一個口徑(★兩邊都是【現查一次再數】)。
    ★★查不到回 `None`(★`C-1043` 同一條紀律:★【數不到】不等於【0 支】)⇒ ★那一趟★不暫停。
    """
    ps = _procs()
    if ps is None:
        return None
    return len([1 for _p, _pp, n in ps if n.lower() in _CONSOLE_NAMES])


def mem_guard():
    """★【二】2:≥ `MEM_STOP`% → `Pause` 改 true ＋ 看板那一行。★只暫停,不砍。★回 `pct`。

    ★★`C-1335`:門檻 85 → **80**;動作改走 `_pause_runner()` / `_board_first()`
      (★同一套動作給【數量】那一條共用)。★介面不變(★`_c1330_memguard_liang.py` 在量它)。
    """
    pct = mem_pct()
    if pct is None or pct < MEM_STOP:
        return pct
    try:
        chg, now = _pause_runner()
        if chg:
            print('%s MEMGUARD mem=%d%% ⇒ Pause 改 true(檔上 %s)'
                  % (time.strftime('%H:%M:%S'), pct, now))
    except Exception:
        traceback.print_exc()
    try:
        _board_first('★記憶體 %d%% 自動暫停(%s)' % (pct, time.strftime('%H:%M')), _MEM_LINE_RE)
    except Exception:
        traceback.print_exc()
    return pct


def count_guard():
    """★★【二】1 + 2 —— ★每趟量【console host 總數】與【記憶體】,★超門檻就暫停;
    ★★而★每趟(★不只超門檻那趟)把實得寫進 `GUARD_JSON`。

    ★★落檔那幾格 = ★看板那一行要的全部:
      `at` 何時量的 · `count` 幾支 · `mem` 百分比 · `over` 超了哪幾條 ·
      `paused_now` 檔上 `Pause` 實值 · `changed` 這一趟有沒有被它改到。
    ★★量不到(`None`)⇒ ★不暫停、★落檔照寫 `null`(★看板那一行會寫【量不到】,★不寫 0)。
    """
    cnt = console_count()
    pct = mem_pct()
    over = []
    if cnt is not None and cnt > COUNT_STOP:
        over.append('黑窗 %d 支' % cnt)
    if pct is not None and pct >= MEM_STOP:
        over.append('記憶體 %d%%' % pct)
    changed = False
    paused_now = None
    if over:
        try:
            changed, paused_now = _pause_runner()
            print('%s COUNTGUARD %s ⇒ Pause 改 true(本趟改到=%s 檔上=%s)'
                  % (time.strftime('%H:%M:%S'), ' · '.join(over), changed, paused_now))
        except Exception:
            traceback.print_exc()
    else:
        try:
            s = io.open(RUNNER_CFG, encoding='utf-8', newline='').read()
            m = re.search(r'(?m)^Pause\s*=\s*(\w+)\s*$', s)
            paused_now = m.group(1) if m else None
        except Exception:
            traceback.print_exc()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'count': cnt, 'mem': pct,
           'count_stop': COUNT_STOP, 'mem_stop': MEM_STOP, 'over': over,
           'paused_now': paused_now, 'changed': changed}
    try:
        io.open(GUARD_JSON, 'w', encoding='utf-8', newline='').write(
            json.dumps(rec, ensure_ascii=False, indent=1) + '\n')
    except Exception:
        traceback.print_exc()
    return rec


def main():
    print('== watch 起於 %s ==' % time.strftime('%Y-%m-%d %H:%M:%S'))
    while True:
        try:
            tick()
        except Exception:
            traceback.print_exc()
        # ★★C-1330:★附條★各自包 —— ★炸掉★不得拖垮主條(救站)
        try:
            sweep_console_hosts()
        except Exception:
            traceback.print_exc()
        try:
            mem_guard()
        except Exception:
            traceback.print_exc()
        # ★★`C-1335`【二】1:★數量那一條 —— ★附條各自包,★炸掉不得拖垮主條(救站)
        try:
            count_guard()
        except Exception:
            traceback.print_exc()
        time.sleep(EVERY)


if __name__ == '__main__':
    sys.exit(main())
