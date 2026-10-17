# -*- coding: utf-8 -*-
"""run_drill_bg / poll_drill 的實測(用假演練腳本,不跑真演練):
  一 啟動後立刻返回,演練本體在背景;輸出寫檔;結束後 .exit 出現且內容 = 假演練的離開碼
  二 外層(啟動它的行程)所在的 Windows Job 被整個砍掉(TerminateJobObject,= 工具/shell 被殺時的真實機制,C-1465 四次卡住的原因),
     演練本體照跑到結束、.exit 照寫
  三 poll_drill 讀檔判進度:跑著時『還在跑=True』、結束後 drill_exit 正確
  四 紅向(框架判):把 tools/run_drill_bg.py 的暫存副本拿掉 CREATE_BREAKAWAY_FROM_JOB(RF.replace_once),同樣流程、同樣砍 Job
     → wrapper 留在外層 Job 裡跟著死 → .exit 不出現 → 本檔「二」必須翻紅
  紅向框架修理(D 隊):舊版紅向跑的是測試自寫的 direct.py、正向外層從沒被殺(恆等式);改成兩輪都跑被測腳本、都砍外層 Job。
  沙箱:輸出全在暫存目錄;Job 是本行程自建的拋棄式 Job,只裝本測試啟動的行程;產品檔不動(破壞下在暫存副本)。
  python test_run_drill_bg.py"""
import ctypes, json, os, subprocess, sys, tempfile, time
from ctypes import wintypes
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__)); RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)


def ck(n, ok, d=''):
    RES.append(bool(ok)); print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


# ── 拋棄式 Windows Job(KILL_ON_JOB_CLOSE + 允許 breakaway)────────────────
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.CreateJobObjectW.restype = wintypes.HANDLE
k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
k32.OpenProcess.restype = wintypes.HANDLE
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
k32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]


class _BASIC(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]


class _IO(ctypes.Structure):
    _fields_ = [(n, ctypes.c_uint64) for n in ('a', 'b', 'c', 'd', 'e', 'f')]


class _EXT(ctypes.Structure):
    _fields_ = [('Basic', _BASIC), ('Io', _IO), ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]


def new_job():
    h = k32.CreateJobObjectW(None, None)
    info = _EXT()
    info.Basic.LimitFlags = 0x2000 | 0x800        # KILL_ON_JOB_CLOSE | BREAKAWAY_OK(和工具 harness 一樣:允許脫離才有得脫)
    k32.SetInformationJobObject(h, 9, ctypes.byref(info), ctypes.sizeof(info))
    return h


def in_job(job, pid):
    hp = k32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
    if not hp:
        return None
    r = wintypes.BOOL(0)
    k32.IsProcessInJob(hp, job, ctypes.byref(r))
    k32.CloseHandle(hp)
    return bool(r.value)


d = tempfile.mkdtemp(prefix='bgdrill_')
fake = os.path.join(d, 'fake_drill.py')
open(fake, 'w', encoding='utf-8').write("import sys,time\nprint('start',flush=True)\nfor i in range(6):\n    print('step',i,flush=True); time.sleep(1)\nprint('done',flush=True)\nsys.exit(7)\n")
env = dict(os.environ, ATLAS_DRILL_SCRIPT=fake, PYTHONIOENCODING='utf-8')


def job_round(script, tag, poll=False):
    """外層 = launcher(在拋棄式 Job 裡):等 1 秒(讓 Job 先指派好)→ 跑被測 run_drill_bg.py → 再睡 60 秒裝作還活著的 shell。
    被測腳本寫出 .pid 後立刻 TerminateJobObject(外層與 Job 裡的一切被砍)。回傳 [(fid, ok, got)]。"""
    res = []
    launcher = os.path.join(d, 'launcher_%s.py' % tag)
    open(launcher, 'w', encoding='utf-8').write(
        "import subprocess,sys,time\ntime.sleep(1)\n"
        "r=subprocess.run([sys.executable,%r,'--tag',%r,'--out',%r])\n"
        "open(%r,'w').write(str(r.returncode))\ntime.sleep(60)\n" % (script, tag, d, os.path.join(d, 'launcher_%s.rc' % tag)))
    job = new_job()
    outer = subprocess.Popen([sys.executable, launcher], env=env, cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assigned = bool(k32.AssignProcessToJobObject(job, int(outer._handle)))
    res.append(('前提:外層在 Job 裡', assigned and in_job(job, outer.pid) is True, assigned))
    base = os.path.join(d, 'drill_%s' % tag)
    t0 = time.time()
    while time.time() - t0 < 20 and not (os.path.exists(base + '.pid') and os.path.exists(os.path.join(d, 'launcher_%s.rc' % tag))):
        time.sleep(0.2)
    rcf = os.path.join(d, 'launcher_%s.rc' % tag)
    rc = open(rcf).read().strip() if os.path.exists(rcf) else None
    res.append(('一:立刻返回', rc == '0', rc))
    pid = {}
    for _ in range(20):
        try:
            pid = json.load(open(base + '.pid')); break
        except Exception:
            time.sleep(0.2)
    wrap_in_job = in_job(job, pid['wrapper']) if pid.get('wrapper') else None
    if poll:
        pr = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'poll_drill.py'), '--tag', tag, '--out', d], capture_output=True, encoding='utf-8', errors='replace')
        res.append(('三:跑著', '還在跑=True' in pr.stdout and 'drill_exit=None' in pr.stdout, pr.stdout[:300]))
    # ★ 砍外層:整個 Job 砍掉(外層 launcher 此刻還活著在睡)
    outer_alive_before_kill = outer.poll() is None
    k32.TerminateJobObject(job, 1)
    try:
        outer.wait(timeout=10)
    except Exception:
        pass
    res.append(('前提:砍之前外層還活著、砍之後外層死了', outer_alive_before_kill and outer.poll() is not None, (outer_alive_before_kill, outer.poll())))
    t0 = time.time()
    while time.time() - t0 < 25 and not os.path.exists(base + '.exit'):
        time.sleep(0.5)
    ex = open(base + '.exit').read().strip() if os.path.exists(base + '.exit') else None
    res.append(('二', ex == '7', {'exit': ex, 'wrapper_in_outer_job': wrap_in_job}))
    k32.CloseHandle(job)
    if poll:
        out = open(base + '.out', encoding='utf-8', errors='replace').read() if os.path.exists(base + '.out') else ''
        res.append(('一:全程', 'start' in out and 'done' in out, out[-100:]))
        pr = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'poll_drill.py'), '--tag', tag, '--out', d], capture_output=True, encoding='utf-8', errors='replace')
        res.append(('三:結束', 'drill_exit=7' in pr.stdout and '還在跑=False' in pr.stdout, pr.stdout[:200]))
    return res


LAB = {'前提:外層在 Job 裡': '前提 外層 launcher 確實被指派進拋棄式 Job(X 沒發生就別測 Y)',
       '一:立刻返回': '一 啟動腳本立刻返回(exit 0)',
       '三:跑著': '三 跑著時 poll 說還在跑、drill_exit=None',
       '前提:砍之前外層還活著、砍之後外層死了': '前提 砍 Job 前外層還活著、砍之後外層確實死了',
       '二': '二 外層所在的 Job 被整個砍掉,演練本體仍跑完並寫出 .exit = 假演練離開碼 7',
       '一:全程': '一 輸出寫檔且含全程(start…done)',
       '三:結束': '三 結束後 poll 顯示 drill_exit=7、不在跑'}
POS = job_round(os.path.join(ROOT, 'tools', 'run_drill_bg.py'), 't1', poll=True)
for fid, ok, got in POS:
    ck(LAB.get(fid, fid), ok, got)

# 四 紅向:被測腳本的暫存副本拿掉 CREATE_BREAKAWAY_FROM_JOB(其餘不動),同流程同砍法
src = open(os.path.join(ROOT, 'tools', 'run_drill_bg.py'), encoding='utf-8').read()
redroot = os.path.join(d, 'red'); os.makedirs(os.path.join(redroot, 'tools'))
mech = None
try:
    broken = RF.replace_once(src, 'creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB | CREATE_NO_WINDOW',
                             'creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW')
    open(os.path.join(redroot, 'tools', 'run_drill_bg.py'), 'w', encoding='utf-8').write(broken)
except RF.RedInvalid as ex_:
    mech = str(ex_)
RED = [] if mech else job_round(os.path.join(redroot, 'tools', 'run_drill_bg.py'), 't_red')
for fid, ok, got in RED:
    print('    (紅向那一輪)%s %s → %s' % ('✓' if ok else '✗', LAB.get(fid, fid), got))
v = RF.judge('四 拿掉 CREATE_BREAKAWAY_FROM_JOB,外層 Job 被砍', '二', RF.observations(POS), RED, mech)
VERDICTS.append(v)
print('  ' + v.line())
bad = [x for x in RES if not x]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
print('紅向框架:' + RF.summary(VERDICTS)); sys.exit(1 if bad else 0)
