# -*- coding: utf-8 -*-
"""tools/drill_ports.py 的自測(2026-10-15:演練埠快照 / 段中監看 / 歸屬 / 跨段清理)。
用演練埠(預設 5799)真起行程測,不碰別的埠;測完一定清乾淨。
  D1 乾淨時快照 clean
  D2 有人聽(start.bat 形態:父 cmd 帶 ATLAS_PORT=<埠>、命令列相對路徑)→ 快照不乾淨、印得出 PID / 執行檔 / 完整命令列 / 起始時間 / 父行程
  D3 看門狗還沒聽埠(只是活著)→ 快照照樣不乾淨(這種才是會把服務又拉起來的)
  D4 段中監看 + 歸屬:自記 PID 起的監聽者 → 歸「本段自己起的」;沒自記的 → 歸「不是本段自己起的」(外來 1 個)
  D5 清除 → 連續 3 次乾淨;別的埠的服務(本機 5140)不受影響
  D6 快照同時存原始字串(netstat 該埠原始行含該 PID、PowerShell 原始 JSON)與正規化值
  D7 讀取失敗(netstat 壞掉)→ read_ok=False、clean=False、畫面第一行「快照讀取失敗」(不得當成乾淨 / 沒有差異)
紅向(--redproof):①guards() 永遠回空 ⇒ D3 必須紅;②analyze 不讀自記清單 ⇒ D4 必須紅;③讀取失敗當成乾淨(改產品 snapshot 的 except 分支)⇒ D7 必須紅。"""
import json
import os
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import drill_ports as dp  # noqa: E402
import redframe as RF     # noqa: E402  紅向框架(第十六項第 1 件)
MECH = {}

PORT = int(os.environ.get('ATLAS_DRILL_PORT') or '5799')
RES = []


def ck(n, ok, d='', got=None):
    RES.append((n, bool(ok), got))   # got = 被測產品行為的實際值(紅向框架行為層用)
    print('  [%s] %s%s' % ('OK' if ok else 'NG', n, '' if ok else '   ← ' + str(d)[:500]))


def mkdir():
    d = tempfile.mkdtemp(prefix='dptest_')
    os.makedirs(os.path.join(d, 'flask_backend'))
    open(os.path.join(d, 'flask_backend', 'serve.py'), 'w').write(
        'import socket,sys,time\ns=socket.socket();s.bind(("127.0.0.1",int(sys.argv[1])));s.listen(5)\ntime.sleep(600)\n')
    open(os.path.join(d, 'flask_backend', 'watchdog.py'), 'w').write('import time\ntime.sleep(600)\n')
    return d


def launch(d, script, args=''):
    """start.bat 形態:cmd /c "set ATLAS_PORT=<埠>& python flask_backend\\<script>"(相對路徑),回 cmd 的 PID。"""
    p = subprocess.Popen('cmd /c "set ATLAS_PORT=%d& python flask_backend\\%s %s"' % (PORT, script, args), cwd=d,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    return p


def wait(cond, budget=20):
    t0 = time.time()
    while time.time() - t0 < budget:
        if cond():
            return True
        time.sleep(0.5)
    return False


def main(red=None):
    RES.clear()
    MECH.clear()
    if red == 1:
        _og = dp.guards
        dp.guards = lambda port, procs, locks=None: []
        if dp.guards is _og:
            MECH[1] = 'dp.guards 沒被換掉'
    s = dp.snapshot(PORT)
    if not s['clean']:
        print('[X] 演練埠 %d 一開始就不乾淨,不測:\n%s' % (PORT, '\n'.join(dp.describe(s))))
        return 2
    other = dp.listeners(5140)
    ck('D1 乾淨時快照 clean', s['clean'])
    d = mkdir()
    try:
        p1 = launch(d, 'serve.py', str(PORT))
        wait(lambda: dp.listeners(PORT))
        s = dp.snapshot(PORT)
        L = s['listeners'][0] if s['listeners'] else {}
        txt = '\n'.join(dp.describe(s))
        rawl = s['raw']['netstat_lines']
        ck('D6 快照同時存原始字串(netstat 原始行含 PID %s、PowerShell 原始 JSON 含該行程)與正規化值' % L.get('pid'),
           any(str(L.get('pid')) in x and (':%d' % PORT) in x for x in rawl) and ('"pid":%s' % L.get('pid')) in (s['raw']['proc_json'] or '').replace(' ', '')
           and L.get('cmd'), (rawl, (s['raw']['proc_json'] or '')[:200]))
        ck('D2 有人聽 → 不乾淨,印得出 PID / 執行檔 / 完整命令列 / 起始時間 / 父行程(帶 ATLAS_PORT)',
           not s['clean'] and L.get('exe') and 'serve.py' in (L.get('cmd') or '') and L.get('created') and ('ATLAS_PORT=%d' % PORT) in ((L.get('parent') or {}).get('cmd') or '')
           and str(L.get('pid')) in txt, txt)
        dp.clean(PORT)
        p2 = launch(d, 'watchdog.py')
        wait(lambda: any('watchdog.py' in (x.get('cmd') or '') for x in dp.ProcTable().query(dp.PROC_FILTER)), 10)
        time.sleep(1)
        s = dp.snapshot(PORT)
        ck('D3 演練埠看門狗活著但沒聽埠 → 快照照樣不乾淨', not s['clean'] and not s['listeners'] and any('watchdog.py' in (g.get('cmd') or '') for g in s['guards']),
           '\n'.join(dp.describe(s)),
           got=(s['clean'], len(s['listeners']), sum('watchdog.py' in (g.get('cmd') or '') for g in s['guards'])))
        dp.clean(PORT)
        live, stop, selfp = (os.path.join(d, x) for x in ('live.jsonl', 'stop', 'self.jsonl'))
        w = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'drill_ports.py'), 'watch', '--port', str(PORT), '--out', live, '--stop', stop],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
        time.sleep(3)
        p3 = launch(d, 'serve.py', str(PORT))
        open(selfp, 'w', encoding='utf-8').write(json.dumps({'pid': p3.pid, 'what': '自測自記'}, ensure_ascii=False) + '\n')
        wait(lambda: dp.listeners(PORT))
        time.sleep(2)
        dp.clean(PORT)
        p4 = launch(d, 'serve.py', str(PORT))                         # 沒自記 → 外來
        wait(lambda: dp.listeners(PORT))
        time.sleep(2)
        dp.clean(PORT)
        open(stop, 'w').close()
        w.wait(timeout=30)
        if red == 2:
            selfp = None
            if os.path.exists(os.path.join(d, 'self.jsonl')) is False:
                MECH[2] = '自記清單本來就不存在,拿掉它不算破壞'
        lines, foreign = dp.analyze(live, selfp)
        txt = '\n'.join(lines)
        ck('D4 段中監看 + 歸屬:自記的歸「本段自己起的」(PID %d)、沒自記的歸外來(外來恰 1 個)' % p3.pid,
           ('PID %d(自測自記)' % p3.pid) in txt and foreign == 1 and txt.count('監聽者 PID') == 2, txt,
           got=(foreign, txt.count('監聽者 PID'), ('PID %d(自測自記)' % p3.pid) in txt))
        orig_l = dp.listeners

        def broken(port, raw_out=None):
            raise RuntimeError('netstat 失敗:rc=1 (自測注入)')
        orig_snap = dp.snapshot
        if red == 3:
            # 紅向③:破壞下在產品碼上 —— 把 drill_ports.snapshot 的「讀取失敗 → read_ok=False、clean=False」
            # 換成「讀取失敗當成乾淨」,重新編譯進 dp 模組(機制層:錨點必須恰好命中一次)
            import inspect
            src = inspect.getsource(orig_snap)
            try:
                src = RF.replace_once(src, "snap.update(read_ok=False, read_error='%s: %s' % (type(e).__name__, e), clean=False)",
                                      "snap.update(clean=True)")
                exec(compile(src, dp.__file__, 'exec'), dp.__dict__)
                if dp.snapshot is orig_snap:
                    MECH[3] = 'dp.snapshot 沒被換掉'
            except RF.RedInvalid as ex:
                MECH[3] = str(ex)
        dp.listeners = broken
        try:
            s_raw = dp.snapshot(PORT)          # 被測產品的實際輸出
            s = s_raw
        finally:
            dp.listeners = orig_l
            dp.snapshot = orig_snap
        ck('D7 讀取失敗 → read_ok=False、clean=False、第一行「快照讀取失敗」', s['read_ok'] is False and s['clean'] is False
           and dp.describe(s)[0].strip().startswith('★快照讀取失敗'), (s.get('read_ok'), s.get('clean'), dp.describe(s)[:1]),
           got=(s_raw.get('read_ok'), s_raw.get('clean'), dp.describe(s_raw)[:1]))
        ok, s, killed = dp.clean(PORT)
        ck('D5 清除 → 連續 3 次乾淨;5140 的服務不受影響', ok and s['clean'] and dp.listeners(5140) == other, (ok, dp.describe(s), other, dp.listeners(5140)))
    finally:
        dp.clean(PORT)
    n = sum(ok for _, ok, _g in RES)
    print('drill_ports 自測:共 %d 項,通過 %d,不合 %d' % (len(RES), n, len(RES) - n))
    return 0 if n == len(RES) else 1


if __name__ == '__main__':
    if '--redproof' in sys.argv:
        import importlib
        bad = []
        verdicts = []
        print('\n── 正向(沒破壞)基準 ──')
        main()

        def fid_rows():
            out = []
            for n, ok, g in RES:
                out.append((n.split(' ')[0], ok, g))
            return out
        base_obs = RF.observations(fid_rows())
        for k, need in ((1, 'D3'), (2, 'D4'), (3, 'D7')):
            importlib.reload(dp)
            nm = {1: '①guards 永遠回空', 2: '②analyze 不讀自記清單', 3: '③讀取失敗當成乾淨'}[k]
            print('\n── 紅向 %s ──' % nm)
            rc = main(red=k)
            rows = fid_rows() if rc != 2 else []
            v = RF.judge('紅向' + nm, need, base_obs, rows, MECH.get(k))
            verdicts.append(v)
            print('  ' + v.line())
            hit = [ok for n, ok, _g in RES if n.startswith(need)]
            if not hit or hit[0] is not False or not v.counted:
                bad.append(need)
            importlib.reload(dp)
            dp.clean(PORT)                                         # 紅向下 guards 被拿掉時清不到看門狗;用原版清乾淨再進下一輪
        print('\n紅向:%s' % ('全翻紅(3/3)' if not bad else '沒翻紅或框架判非有效:%s' % bad))
        print('紅向框架:' + RF.summary(verdicts))
        sys.exit(0 if not bad else 1)
    sys.exit(main())
