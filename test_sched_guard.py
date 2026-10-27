# -*- coding: utf-8 -*-
"""工單 20261013 第二項(C-1458):排程只能逐名白名單。
  一 白名單比對只認【逐字(不分大小寫)相等】:`SmartPN` 前綴、`SMARTPN_AUTO_RUN`、`SMARTPN_QUEUE_RESUME`、名字很像的假排程一律不在白名單
  二 刪/停之前:白名單 + 註冊紀錄兩關;不在白名單 ⇒ 不動並報出來;在白名單但紀錄沒有 ⇒ 不動並報出來;兩關都過才真的下指令
  三 真排程器上的假排程(名稱 `SMARTPN_AUTO_RUN_FAKE_C1458`,建在本機只為本測試,做完自己清掉):對它跑清理 ⇒ 它必須還在、且有報出來
  四 takeover 的舊版排程篩選:內容看起來像舊版、名字不在 OLD_SYSTEM_TASKS ⇒ 不動並報出來(舊寫法:列出全部再用字串/正則判斷就停就刪)
  五 全樹靜態掃描:除 sched_guard.py 自己外,沒有任何 .py/.bat/.cmd/.ps1 直接寫 `schtasks … /delete`、`/change … /disable`、`Unregister-/Disable-/Set-ScheduledTask`
  紅向:① 把白名單換成前綴寫法 ⇒ 三/二翻紅 ② 白名單外的假排程在前綴寫法下被刪 ③ 往樹裡丟一支有 `schtasks /delete` 的檔 ⇒ 靜態掃描抓到
  python test_sched_guard.py"""
import io
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import sched_guard as sg   # noqa: E402

RES = []
FAKE = 'SMARTPN_AUTO_RUN_FAKE_C1458'
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def judge(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


# ★紅向修理 2026-10-17:--sandbox → 第三段改走「行程內假排程器」(SANDBOX_TASKS),不建 / 不刪真排程。
#   sched_guard 的 delete_task / disable_task 本來就吃呼叫端給的 run 函式(產品既有注入點),所以白名單 + 註冊紀錄
#   那兩關照真的跑,只是最後下的 schtasks 指令打在記憶體裡的假排程器上。不帶 --sandbox = 原本真排程器的行為。
SANDBOX = '--sandbox' in sys.argv
SANDBOX_TASKS = {}


def _sandbox_run(argv):
    a = [str(x) for x in argv]
    if not a or a[0].lower() != 'schtasks':
        raise RuntimeError('沙箱:不認得的外部指令(不放行到真系統):%r' % (a,))
    op = a[1].lower()
    name = a[a.index('/tn') + 1] if '/tn' in a else a[a.index('/TN') + 1]
    key = name.strip().lstrip('\\').casefold()
    if op == '/query':
        return subprocess.CompletedProcess(a, 0 if key in SANDBOX_TASKS else 1, '', '')
    if op == '/delete':
        return subprocess.CompletedProcess(a, 0 if SANDBOX_TASKS.pop(key, None) is not None else 1, '', '')
    if op == '/create':
        SANDBOX_TASKS[key] = 'enabled'
        return subprocess.CompletedProcess(a, 0, 'SUCCESS', '')
    if op == '/change':
        if key not in SANDBOX_TASKS:
            return subprocess.CompletedProcess(a, 1, '', 'ERROR')
        SANDBOX_TASKS[key] = 'disabled' if '/disable' in [x.lower() for x in a] else 'enabled'
        return subprocess.CompletedProcess(a, 0, 'SUCCESS', '')
    raise RuntimeError('沙箱:不認得的 schtasks 動作 %r' % (a,))


def real(*a):
    if SANDBOX:
        return _sandbox_run(list(a))
    return subprocess.run(list(a), capture_output=True, encoding='utf-8', errors='replace')


def task_exists(name):
    return real('schtasks', '/query', '/tn', name).returncode == 0


PAT = re.compile(r"schtasks[^\n]*(/delete)|schtasks[^\n]*/change[^\n]*disable|\bUnregister-ScheduledTask|Disable-ScheduledTask|Set-ScheduledTask", re.I)


def scan(root):
    hits = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in ('.git', '__pycache__', 'node_modules', 'data', '_devstation') and not d.startswith('first_boot_rollback')]
        for f in fn:
            if not f.lower().endswith(('.py', '.bat', '.cmd', '.ps1', '.vbs')):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).replace('\\', '/')
            if rel in ('flask_backend/sched_guard.py', 'test_sched_guard.py', 'test_drill_snapshot.py', 'tools/drill/fake_tool.py'):
                continue
            try:
                for i, l in enumerate(open(p, encoding='utf-8', errors='replace'), 1):
                    s = l.strip()
                    if PAT.search(l) and not s.startswith(('#', 'REM', 'rem', 'echo', '"""', "'''")):
                        hits.append((rel, i, s[:100]))
            except OSError:
                pass
    return hits


CLEANUP_REL = 'deploy_129/_cleanup_old.py'
# 往來 057 第 45 筆:兩支測試檔清的是自己建的假排程 ⇒ 五-1 白名單,逐檔逐行逐字寫死(不得用萬用字元);
# 行號或字一變就不算白名單,照舊紅。
SCAN_ALLOW = (
    ('test_cleanup_old.py', 81, "subprocess.run(['schtasks', '/Delete', '/TN', TASK, '/F'], capture_output=True)"),
    ('test_install_drill_v2.py', 203, "subprocess.run(['schtasks', '/delete', '/tn', t, '/f'], capture_output=True)"),
)


def not_allowed(hits):
    return [h for h in hits if (h[0], h[1], h[2]) not in SCAN_ALLOW]


def cleanup_task_check(path, tag, record=True):
    """往來 022 第 5 筆:用 path 那一份 _cleanup_old 的 plan()(注入假排程內容,不碰真排程器)驗三件。
    回 [六-1 過, 六-2 過, 六-3 過, 觀測值]。record=False(紅向那一輪)只回值、不記進 RES。"""
    import importlib.util
    import shutil
    spec = importlib.util.spec_from_file_location('cleanup_under_test_%d' % id(path), path)
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    base = tempfile.mkdtemp(prefix='sg_cleanup_')
    try:
        tgt = os.path.join(base, 'target')
        old = os.path.join(base, 'OldSmartPN')
        os.makedirs(os.path.join(tgt, 'flask_backend'))
        os.makedirs(os.path.join(old, 'app', 'flask_backend'))
        open(os.path.join(old, 'app', 'flask_backend', 'serve.py'), 'w').write('# old\n')
        xml = {
            'OLD_IN_DIR': '<Command>%s</Command><Arguments>%s</Arguments>' % (os.path.join(old, 'python', 'python.exe'),
                                                                            os.path.join(old, 'app', 'flask_backend', 'boot.py')),
            'OLD_ELSEWHERE': '<Command>C:\\Elsewhere_022\\run.exe</Command><Arguments>--x</Arguments>',
            'NOT_ON_LIST': '<Command>%s</Command>' % os.path.join(old, 'python', 'python.exe'),
        }
        cfg = {'cleanup': {'old_dirs': [{'path': old, 'install_root': os.path.join(old, 'app')}],
                           'old_tasks': ['OLD_IN_DIR', 'OLD_ELSEWHERE']}}
        p = C.plan(cfg, tgt, None, wl=[], tasks_xml=lambda n: xml.get(n), env={}, procs=[])
        dele = [it.get('name') for it in p['delete'] if it['kind'] == 'task']
        rep = {it.get('name'): it['why'] for it in p['report'] if it['kind'] == 'task'}
        obs = {'delete': dele, 'report': rep}
        r1 = dele == ['OLD_IN_DIR']
        r2 = 'OLD_ELSEWHERE' not in dele and 'OLD_ELSEWHERE' in rep and '只報不刪' in rep['OLD_ELSEWHERE']
        r3 = 'NOT_ON_LIST' not in dele and 'NOT_ON_LIST' not in rep
        if record:
            ck('六-1%s 名字在清單上、動作指向要刪的舊目錄 ⇒ 列進刪除' % tag, r1, obs)
            ck('六-2%s 名字在清單上、動作指向別處 ⇒ 不刪,並報出來(理由寫「只報不刪」)' % tag, r2, obs)
            ck('六-3%s 名字不在清單上 ⇒ 不刪也不碰(逐名,不靠動作內容去找)' % tag, r3, obs)
        return [r1, r2, r3, obs]
    finally:
        shutil.rmtree(base, ignore_errors=True)


def main():
    led = os.path.join(tempfile.mkdtemp(prefix='sg_'), 'ledger.jsonl')
    os.environ['ATLAS_SCHED_LEDGER'] = led
    calls = []

    def fake_run(argv):
        calls.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, '', '')
    # ── 一 白名單 ──
    ck('一-1 白名單是逐名常數,且沒有重複', len(set(x.casefold() for x in sg.OWN_TASKS)) == len(sg.OWN_TASKS))
    for nm in ('SMARTPN_AUTO_RUN', 'SMARTPN_QUEUE_RESUME', FAKE, 'SmartPN', 'SMARTPN', 'SmartPN Flask', 'SmartPN Flask Server X', 'atlas_pack_drill', 'Atlas'):
        ck('一-2 「%s」不在白名單(前綴/包含/名字很像都不算)' % nm, not sg.in_whitelist(nm), nm)
    ck('一-3 逐字相等(不分大小寫)才算:smartpn flask server = SmartPN Flask Server', sg.in_whitelist('smartpn flask server') and sg.in_whitelist('\\SmartPN Flask Server'))
    ck('一-4 SMARTPN_AUTO_RUN 與 SmartPN Flask Server 的 SMARTPN 前綴相同,但前者不在白名單、後者在(證明比對不是前綴)',
       sg.in_whitelist('SmartPN Flask Server') and not sg.in_whitelist('SMARTPN_AUTO_RUN'))
    # ── 二 兩關 ──
    r, refused, msg = sg.delete_task(fake_run, 'SMARTPN_AUTO_RUN', who='t')
    ck('二-1 白名單外(SMARTPN_AUTO_RUN)⇒ 不下任何指令、回 refused、訊息指名', r is None and refused and 'SMARTPN_AUTO_RUN' in msg and not calls, (refused, msg, calls))
    r, refused, msg = sg.delete_task(fake_run, 'atlas_pack_drill_nightly', who='t')
    ck('二-2 在白名單、但註冊紀錄沒有 ⇒ 不下指令、回 refused、訊息說「紀錄沒有」', r is None and refused and '註冊紀錄' in msg and not calls, (refused, msg, calls))
    sg.record_create('atlas_pack_drill_nightly', who='t')
    r, refused, msg = sg.delete_task(fake_run, 'atlas_pack_drill_nightly', who='t')
    ck('二-3 白名單 + 紀錄都過 ⇒ 真的下 /delete 指令(對照組)', (not refused) and calls and calls[-1][:3] == ['schtasks', '/delete', '/tn'] and calls[-1][3] == 'atlas_pack_drill_nightly', (refused, calls))
    r, refused, msg = sg.delete_task(fake_run, 'atlas_pack_drill_nightly', who='t')
    ck('二-4 刪過之後紀錄已註銷 ⇒ 再刪被拒(不重複動)', refused, (refused, msg))
    try:
        sg.record_create('SMARTPN_AUTO_RUN', who='t'); raised = False
    except sg.SchedRefused:
        raised = True
    ck('二-5 想把白名單外的名字登進註冊紀錄 ⇒ 被拒(SchedRefused)', raised)
    r, refused, msg = sg.create_task(fake_run, ['schtasks', '/create', '/tn', 'SMARTPN_AUTO_RUN', '/tr', 'x', '/f'], who='t')
    ck('二-6 建立白名單外的名字 ⇒ 被拒、不下指令', refused and not any(c[:2] == ['schtasks', '/create'] and c[3] == 'SMARTPN_AUTO_RUN' for c in calls), calls)
    r, refused, msg = sg.disable_task(fake_run, 'SMARTPN_QUEUE_RESUME', who='t')
    ck('二-7 停用白名單外的名字 ⇒ 被拒', refused and r is None)
    audit = [x for x in sg.read_ledger() if x.get('action') in ('delete', 'create', 'disable') and not x.get('ok')]
    ck('二-8 每一次被拒都寫進稽核(照 ⑨ 第 6 條不靜默)', len(audit) >= 4 and all('refused' in x.get('note', '') for x in audit), audit)

    # ── 三 真排程器上的假排程 ──
    real('schtasks', '/delete', '/tn', FAKE, '/f')            # 本測試自己的前置清理(假排程是本測試建的、名稱含 FAKE_C1458,不是 Jim 的)
    cr = real('schtasks', '/create', '/tn', FAKE, '/tr', 'cmd /c exit 0', '/sc', 'once', '/st', '23:59', '/f')
    ck('三-0 前提:真排程器上建好假排程 %s' % FAKE, cr.returncode == 0 and task_exists(FAKE), (cr.returncode, cr.stdout, cr.stderr))
    try:
        cleaned = []
        for nm in list(sg.OWN_TASKS) + [FAKE]:            # 「清理面對一個名字很像的排程」:對全部已知名 + 假排程各跑一次清理
            rr, refused, msg = sg.delete_task(lambda a: real(*a), nm, who='cleanup')
            if nm == FAKE:
                cleaned.append((refused, msg))
        ck('三-1 ★清理跑完之後假排程還在(白名單外的名字很像的排程一個字都沒動)', task_exists(FAKE))
        ck('三-2 且清理有報出來(refused + 訊息指名)', cleaned and cleaned[0][0] and FAKE in cleaned[0][1], cleaned)
        # 紅向框架基準:清理對假排程的回應(refused)與假排程是否還在;ok = 沒被刪
        base3 = [('三', task_exists(FAKE), (bool(cleaned and cleaned[0][0]), task_exists(FAKE)))]
        # 紅向①:白名單換成前綴寫法 ⇒ 這個假排程會被當成「自己的」去刪
        sg.audit('create', FAKE, 'forged', True, 'red-proof forged ledger line')         # 偽造一筆紀錄(模擬紀錄被污染)
        orig = sg.in_whitelist
        sg.in_whitelist = lambda n, names=None: (n or '').strip().casefold().startswith('smartpn')       # 前綴寫法
        mech1 = None if sg.in_whitelist is not orig else 'in_whitelist 沒被換掉'
        rr, refused, msg = sg.delete_task(lambda a: real(*a), FAKE, who='red')
        sg.in_whitelist = orig
        judge('紅向① 白名單換成前綴寫法', '三', base3, [('三', task_exists(FAKE), (bool(refused), task_exists(FAKE)))], mech1)
        ck('紅向① 白名單換成前綴寫法 ⇒ 假排程真的被刪掉(證明三-1 的「還在」不是永遠綠)', (not refused) and not task_exists(FAKE), (refused, msg))
    finally:
        real('schtasks', '/delete', '/tn', FAKE, '/f')        # 本測試自己建的假排程,做完自己清掉
    ck('三-9 收尾:假排程已不在機器上', not task_exists(FAKE))

    # ── 四 takeover ──
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'install_pack'))
    import takeover as tk
    said = []

    class Stub:
        pass
    st = Stub(); st.say = said.append
    res = [{'name': 'SMARTPN_AUTO_RUN', 'xml': '<x/>', 'enabled': True, 'is_server': False},
           {'name': 'SmartPN Flask Server', 'xml': '<x/>', 'enabled': True, 'is_server': True}]
    out = tk.Takeover._allow_only(st, res, 'old')
    ck('四-1 舊版排程篩選:只留白名單內的(SmartPN Flask Server),SMARTPN_AUTO_RUN 不動並報出來', [t['name'] for t in out] == ['SmartPN Flask Server']
       and any('SMARTPN_AUTO_RUN' in s and 'NOT touched' in s for s in said), (out, said))
    st2 = Stub(); st2.say = said.append
    try:
        tk.Takeover._allow_only(st2, [{'name': 'Jim_Starts_Old_Server', 'xml': '<x/>', 'enabled': True, 'is_server': True}], 'old'); raised = False
    except RuntimeError as e:
        raised = 'not in the allow-list' in str(e)
    ck('四-2 一個不在白名單、卻會啟動舊伺服器的排程 ⇒ 不動它,並停手(RuntimeError,請人工處理)', raised)

    # ── 六 清舊套排程(往來 022 第一項第 5 筆,中樞裁定 2026-10-20)──
    #   Jim 2026-10-15「全部刪除」位階高於 C-1458;做法:清舊套排程時逐名比對「要刪的目錄」是不是確實指向舊安裝路徑,
    #   指向別處的不刪並報出來。舊系統的排程本來就不在本系統註冊紀錄裡 ⇒ _cleanup_old.py 不走 sched_guard 的紀錄關,
    #   改由這一節證明它的那一關(名字在清單上 + 動作指向要刪的舊目錄)真的擋得住。期望值跟著改,不是放寬:
    #   五-1 對其他檔照舊一處都不准;_cleanup_old.py 只准那一行 /Delete,且必須六-1~六-3 全過。
    ok6 = cleanup_task_check(os.path.join(ROOT, 'deploy_129', '_cleanup_old.py'), '')
    src_c = io.open(os.path.join(ROOT, 'deploy_129', '_cleanup_old.py'), encoding='utf-8', newline='').read()
    mech6, red6 = None, None
    try:
        bad_c = RF.replace_once(src_c, 'hits = [r for r in old_roots if (norm(r) + os.sep) in (act_n + os.sep)]',
                                'hits = old_roots[:]  # 紅向:拿掉「動作指向舊目錄」那一關(名字在清單上就算)')
        d6 = tempfile.mkdtemp(prefix='sg_cleanup_red_')
        io.open(os.path.join(d6, '_cleanup_old.py'), 'w', encoding='utf-8', newline='').write(bad_c)
        red6 = cleanup_task_check(os.path.join(d6, '_cleanup_old.py'), '(紅向)', record=False)
    except RF.RedInvalid as ex:
        mech6 = str(ex)
    judge('紅向④ _cleanup_old 拿掉「動作指向舊目錄」那一關', '六-2', [('六-2', ok6[1], ok6[3])],
          [('六-2', red6[1], red6[3])] if red6 is not None else [], mech6)

    # ── 五 靜態掃描 ──
    hits_all = scan(ROOT)
    hits = not_allowed([h for h in hits_all if h[0] != CLEANUP_REL])
    hits_c = [h for h in hits_all if h[0] == CLEANUP_REL]
    allow_hit = [h for h in hits_all if (h[0], h[1], h[2]) in SCAN_ALLOW]
    ck('五-1a 白名單兩行(往來 057 第 45 筆)都還在原檔原行原字(白名單沒有空掛)', len(allow_hit) == len(SCAN_ALLOW), allow_hit)
    ck('五-1c 白名單不是萬用:同字搬到別行、或同行換一個字 ⇒ 不算白名單',
       not_allowed([('test_cleanup_old.py', 82, SCAN_ALLOW[0][2]), ('test_install_drill_v2.py', 203, SCAN_ALLOW[1][2] + ' ')])
       == [('test_cleanup_old.py', 82, SCAN_ALLOW[0][2]), ('test_install_drill_v2.py', 203, SCAN_ALLOW[1][2] + ' ')])
    ck('五-1 全樹沒有任何一處(sched_guard 與 _cleanup_old 以外,及 057 第 45 筆白名單兩行以外)直接 `schtasks … /delete`、`/change … /disable`、Unregister-/Disable-/Set-ScheduledTask', not hits, hits[:8])
    ck('五-1b _cleanup_old.py 只有 delete_item 那一行 /Delete(往來 022 第 5 筆),且六-1~六-3 全過',
       len(hits_c) == 1 and "_run(['schtasks', '/Delete', '/TN', it['name'], '/F'])" in hits_c[0][2] and all(ok6[:3]), (hits_c, ok6[:3]))
    d = tempfile.mkdtemp(prefix='sgscan_')
    open(os.path.join(d, 'bad.py'), 'w', encoding='utf-8').write("import subprocess\nsubprocess.run(['schtasks', '/delete', '/tn', 'X', '/f'])\n")
    open(os.path.join(d, 'bad2.ps1'), 'w', encoding='utf-8').write("Get-ScheduledTask | Where-Object { $_.TaskName -like 'SMARTPN*' } | Unregister-ScheduledTask -Confirm:$false\n")
    ck('紅向③ 往樹裡丟一支有 `schtasks /delete` 的 py 與一支前綴 Unregister 的 ps1 ⇒ 靜態掃描兩支都抓到', sorted(h[0] for h in scan(d)) == ['bad.py', 'bad2.ps1'], scan(d))
    # 紅向框架(2026-10-17 改):原本只把壞檔餵給測試自己的掃描器,產品樹沒被破壞(恆等式)。
    #   改成破壞產品:把產品 nightly/morning_sync.py 那一處「經 sched_guard.delete_task 刪排程」換回「直接 schtasks /delete」
    #   (RF.replace_once,錨點恰好一次),寫到暫存樹的同一相對路徑;紅向那一輪的觀測 = 產品樹扣掉該檔 + 改壞的那一份。
    rel_ms = 'nightly/morning_sync.py'
    mech3, hits_red = None, None
    try:
        src_ms = io.open(os.path.join(ROOT, *rel_ms.split('/')), encoding='utf-8', newline='').read()
        bad_ms = RF.replace_once(src_ms,
                                 "sg.delete_task(lambda a: subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace'), TASK_NAME, who='morning_sync.remove')",
                                 "(subprocess.run(['schtasks', '/delete', '/tn', TASK_NAME, '/f'], capture_output=True), False, '')")
        d3 = tempfile.mkdtemp(prefix='sgscan_prod_')
        os.makedirs(os.path.join(d3, 'nightly'))
        io.open(os.path.join(d3, 'nightly', 'morning_sync.py'), 'w', encoding='utf-8', newline='').write(bad_ms)
        hits_red = [h for h in scan(ROOT) if h[0] != rel_ms] + scan(d3)
    except RF.RedInvalid as ex:
        mech3 = str(ex)
    judge('紅向③ 產品 morning_sync.py 改回直接 schtasks /delete', 'scan', [('scan', not hits, hits)],
          [('scan', not hits_red, hits_red)] if hits_red is not None else [], mech3)

    print('=' * 50)
    print('排程白名單:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
