# -*- coding: utf-8 -*-
"""紅向實證 D-DRILL-02：隔離身分**必須釘在使用者層**，否則排程啟動的進程讀不到。

這支不重跑整場（30+ 分鐘），而是把因果鏈的**關鍵那一環**單獨拉出來真跑：

    「schtasks 以 InteractiveToken 啟動的進程，讀不讀得到 ATLAS_NIGHTLY_TASK_NAME？」

    情況 A（使用者層**沒設**＝修復前的形狀）→ 排程進程讀到 None
        → nightly_update.NIGHTLY_TASK_NAME 退回預設 'SmartPN 每晚自動更新'
        → 服務按更新鍵時 schtasks /run 該名字 → rc=1 → 端點 503 blocked_by=trigger
    情況 B（使用者層**有設**＝本輪修法）→ 排程進程讀到演練值 → 叫得動

★為什麼這樣做比「重跑整場」更好：整場有幾十個變因，紅了也不知道是哪一個造成的；
  這支只動**一個變數**，兩種情況其餘完全相同 —— 因果是被隔離出來的，不是推論的。
★安全性：只建自己的 atlas_qc4_probe（跑完即刪），只讀寫自己的暫存檔；
  使用者層變數用「跑前存、跑後還原」，且原值本來就是未設（實得）。不碰 129、不碰 Jim 排程。
"""
import os, subprocess, sys, time, io, json

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

TN = 'atlas_qc4_probe'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import sched_guard as sg      # ★C-1458:建/刪排程只准逐名白名單 + 註冊紀錄
os.environ.setdefault('ATLAS_SCHED_LEDGER', os.path.join(os.environ.get('TEMP') or '.', 'atlas_qc_probe_sched_ledger.jsonl'))
VAR = 'ATLAS_NIGHTLY_TASK_NAME'
DRILL_VALUE = 'atlas_pack_drill_nightly'
DEFAULT_NAME = 'SmartPN 每晚自動更新'
OUT = os.path.join(os.environ.get('TEMP', '.'), '_qc4_probe_out.json')
BAT = os.path.join(os.environ.get('TEMP', '.'), '_qc4_probe.bat')
PY = os.path.join(os.environ.get('TEMP', '.'), '_qc4_probe.py')
RUNAS = (os.environ.get('USERDOMAIN', '') + '\\' + os.environ.get('USERNAME', ''))

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('　← %s' % detail) if detail else ''))


def sh(args):
    p = subprocess.run(args, capture_output=True, encoding='utf-8', errors='replace')
    return p.returncode, ((p.stdout or '') + (p.stderr or '')).strip()


def user_env_get(name):
    p = subprocess.run(['powershell', '-NoProfile', '-Command',
                        "$v=[Environment]::GetEnvironmentVariable('%s','User'); "
                        "if ($null -eq $v) { 'ATLAS_UNSET' } else { $v }" % name],
                       capture_output=True, encoding='utf-8', errors='replace')
    v = (p.stdout or '').strip()
    return None if v in ('ATLAS_UNSET', '') else v


def user_env_set(name, value):
    cmd = ("[Environment]::SetEnvironmentVariable('%s',$null,'User')" % name if value is None
           else "[Environment]::SetEnvironmentVariable('%s','%s','User')" % (name, value))
    return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                          capture_output=True, encoding='utf-8', errors='replace').returncode == 0


# 探針執行體：印出「排程進程實際看到的」變數值 —— 這正是 nightly_update.py:59 讀的那一個
# ★E2 修理(2026-10-17):原探針是本檔自寫的 `os.environ.get(VAR) or 預設名` 複本(恆等式紅向,產品沒跑)。
#   改成在排程進程裡【真的 import 產品 flask_backend/nightly_update.py】,任務名取它算出來的 NIGHTLY_TASK_NAME。
FB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend')
with open(PY, 'w', encoding='utf-8') as f:
    f.write(
        'import os, json, sys\n'
        'v = os.environ.get(%r)\n'
        'sys.path.insert(0, %r)\n'
        'os.chdir(%r)\n'
        'import nightly_update as nu\n'
        'name = nu.NIGHTLY_TASK_NAME\n'
        'json.dump({"seen": v, "resolved_task_name": name}, open(%r, "w", encoding="utf-8"))\n'
        % (VAR, FB_DIR, FB_DIR, OUT))
with open(BAT, 'w', encoding='ascii', newline='\r\n') as f:
    f.write('@echo off\r\n"%s" "%s"\r\n' % (sys.executable, PY))


def run_probe():
    """真的用 schtasks 派工跑一次，回傳排程進程看到的值。"""
    try:
        os.remove(OUT)
    except OSError:
        pass
    _rc, _o = sh(['schtasks', '/create', '/tn', TN, '/tr', '"%s"' % BAT, '/sc', 'daily',
                  '/st', '23:57', '/ru', RUNAS, '/it', '/f'])
    sg.record_create(TN, who='_qc4', ok=(_rc == 0))
    sh(['schtasks', '/run', '/tn', TN])
    deadline = time.time() + 40
    while time.time() < deadline:
        if os.path.isfile(OUT):
            time.sleep(0.4)
            try:
                return json.load(open(OUT, encoding='utf-8'))
            except Exception:
                pass
        time.sleep(1)
    return None


print('=' * 90)
print('紅向 D-DRILL-02：隔離身分沒釘在使用者層 → 排程進程讀不到 → 服務叫錯排程名 → 503')
print('=' * 90)
saved = user_env_get(VAR)
print('進場前使用者層 %s = %r（跑完會還原成這個值）' % (VAR, saved))
print()

try:
    # ── 情況 A：使用者層未設（＝修復前的形狀）────────────────────────────────
    print('── 情況 A：使用者層**未設**（修復前的形狀）──')
    user_env_set(VAR, None)
    a = run_probe()
    ck('A-1 探針經 schtasks 真的跑起來了（拿得到實得，不是超時）', a is not None, '實得=%s' % a)
    if a:
        ck('A-2 ★排程進程**讀不到** %s（這就是遺失的那一格）' % VAR,
           a.get('seen') is None, 'seen=%r' % a.get('seen'))
        ck('A-3 ★★於是任務名退回預設「%s」——本機**沒有**這個任務 → schtasks /run rc=1 → 503'
           % DEFAULT_NAME,
           a.get('resolved_task_name') == DEFAULT_NAME,
           'resolved=%r' % a.get('resolved_task_name'))
        rc, out = sh(['schtasks', '/run', '/tn', DEFAULT_NAME])
        ck('A-4 ★實打：對預設名 /run → rc≠0（＝trigger_scheduled_update 回 False → 端點 503）',
           rc != 0, 'rc=%s　%s' % (rc, out.splitlines()[0][:80] if out else ''))

    # ── 情況 B：使用者層釘上（＝本輪修法 PINNED_ENV）─────────────────────────
    print()
    print('── 情況 B：使用者層**釘上演練值**（本輪修法）──')
    user_env_set(VAR, DRILL_VALUE)
    b = run_probe()
    ck('B-1 探針經 schtasks 真的跑起來了', b is not None, '實得=%s' % b)
    if b:
        ck('B-2 ★排程進程**讀得到** %s（隔離身分活過了「全新環境」）' % VAR,
           b.get('seen') == DRILL_VALUE, 'seen=%r' % b.get('seen'))
        ck('B-3 ★★任務名解析成演練值，不是預設值 → 叫得動 → 200 triggered',
           b.get('resolved_task_name') == DRILL_VALUE,
           'resolved=%r' % b.get('resolved_task_name'))

    # ── 對照：兩種情況**只差這一個變數**，結果相反 ＝ 因果被隔離出來 ────────
    print()
    ck('★對照：同一支探針、同一條 schtasks 路徑，**只差使用者層有沒有設這一個變數**，'
       '解析出的任務名相反（預設名 ↔ 演練名）',
       bool(a) and bool(b) and a.get('resolved_task_name') != b.get('resolved_task_name'),
       'A=%r ／ B=%r' % ((a or {}).get('resolved_task_name'), (b or {}).get('resolved_task_name')))

finally:
    user_env_set(VAR, saved)
    restored = user_env_get(VAR)
    ck('Z 還原：使用者層 %s 回到進場前的值' % VAR, restored == saved,
       '進場前=%r ／ 還原後=%r' % (saved, restored))
    sg.delete_task(lambda a: subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace'), TN, who='_qc4')
    rcq, _ = sh(['schtasks', '/query', '/tn', TN])
    ck('Z 收尾：探針排程已刪除', rcq != 0)
    for p in (OUT, BAT, PY):
        try:
            os.remove(p)
        except OSError:
            pass

g = sum(1 for _, o in R if o)
print()
print('=' * 90)
print('紅向結果：%d 綠 / %d 紅（共 %d 條）' % (g, len(R) - g, len(R)))
print('=' * 90)

# ── 紅向框架(工單 20261017 第十六項第 1 件)──────────────────────────────────
#   本檔的紅向 = 情況 A(使用者層未設)vs 情況 B(釘上演練值)。兩種情況跑的都是本檔自己寫的探針
#   (`os.environ.get(VAR) or 預設名` 的複本),產品 nightly_update.py / 更新端點從頭到尾沒有執行
#   ⇒ 依規則屬「恆等式紅向」(被測程式根本沒跑),照實判【無效】;A/B 的實得照樣印在上面供查。
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF                                                # noqa: E402
# ★E2 修理:探針改成真的 import 產品 nightly_update ⇒ 改用框架判:正向 = 情況 B(釘上演練值)、紅向 = 情況 A(未設)。
_a = (a or {}) if 'a' in dir() else {}
_b = (b or {}) if 'b' in dir() else {}
_base = [('B-3', _b.get('resolved_task_name') == DRILL_VALUE, _b.get('resolved_task_name'))] if _b else []
_red = [('B-3', _a.get('resolved_task_name') == DRILL_VALUE, _a.get('resolved_task_name'))] if _a else []
_V = [RF.judge('情況 A:使用者層未設 ATLAS_NIGHTLY_TASK_NAME', 'B-3', RF.observations(_base), _red)]
for _v in _V:
    print(_v.line())
print('紅向框架:' + RF.summary(_V))
sys.exit(0 if (g == len(R) and all(_v.counted for _v in _V)) else 1)
