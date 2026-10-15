# -*- coding: utf-8 -*-
r"""drill_ports.py —— 演練埠的快照、段中監看、跨段清理與歸屬(2026-10-15 中樞裁示:F 紅不得用推測結案)。

起因:演練 v2r3 劇本 F 第 3 步「停服務」30 秒內演練埠一直被 PID 16008 佔住,事後查不到它是誰
(行程已結束、本機沒開行程建立稽核、各段 log 都沒記它)。所以改成【當場記】:
  · snap    :拍一張埠快照 —— 演練埠上每個監聽者的 PID / ExecutablePath / 完整 CommandLine / 起始時間 / 父行程,
              加上「演練埠的看門狗/服務」(還沒聽埠、但隨時會把服務拉起來的那一類);乾淨 exit 0,不乾淨 exit 1 並逐一印出。
  · watch   :段中監看(每秒一次)—— 每個新出現的 python/cmd 行程(含完整命令列、父 PID、起始時間)與演練埠監聽者的增減,
              逐筆寫 jsonl。16008 那種「段中冒出來、收尾前又消失」的行程,只有這個抓得到(前後快照抓不到)。
  · analyze :段後歸屬 —— 段中出現過的每個監聽者,沿父 PID 往上追,看是不是這一段自己起的行程(自記 PID 清單)的後代。
  · 每張快照同時存【原始字串】(netstat 該埠的原始行、PowerShell 回的原始 JSON)與【正規化值】(listeners / guards);
    讀取失敗(netstat / PowerShell 出錯)→ read_ok=False、clean=False,describe 第一行印「快照讀取失敗」——★不得當成乾淨或「沒有差異」(C-1474 教訓)。
  · clean   :清掉演練埠上的任何監聽者 + 演練埠的看門狗/服務(不限哪一個演練目錄),並連續 3 次確認無人聽。
「演練埠的看門狗/服務」= python 行程,命令列含 watchdog.py / boot.py / serve.py,且符合其一:
  命令列含暫存區的 drill_v2_ 目錄;父行程(cmd)命令列含 ATLAS_PORT=<演練埠>(start.bat 起的那種,命令列是相對路徑);
  或它的 PID 就是某個演練目錄 watchdog.lock 裡記的 PID(且起始時間早於 lock 寫入,防 PID 重用)。
  ★不碰別的埠的服務(本機 5140 的 serve.py 命令列是相對路徑、父行程不帶演練埠,不會被認成演練的)。
用法:python tools/drill_ports.py snap --port 5799 [--out X.json]
      python tools/drill_ports.py watch --port 5799 --out X.jsonl --stop STOPFILE
      python tools/drill_ports.py analyze --live X.jsonl --self Y.jsonl --pidfile drill_<tag>.pid [--out Z.md]
      python tools/drill_ports.py clean --port 5799"""
import argparse
import datetime
import glob
import json
import os
import subprocess
import sys
import tempfile
import time

PS_SERVER = r'''
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
while ($true) {
  $l = [Console]::In.ReadLine()
  if ($l -eq $null -or $l -eq 'quit') { break }
  $r = @(Get-CimInstance Win32_Process -Filter $l | ForEach-Object {
    $c = $null; if ($_.CreationDate) { $c = $_.CreationDate.ToString('yyyy-MM-dd HH:mm:ss.fff') }
    [pscustomobject]@{ pid = [int]$_.ProcessId; ppid = [int]$_.ParentProcessId; name = $_.Name; exe = $_.ExecutablePath; cmd = $_.CommandLine; created = $c } })
  [Console]::Out.WriteLine((ConvertTo-Json -InputObject $r -Compress -Depth 3))
  [Console]::Out.WriteLine('<<END>>')
  [Console]::Out.Flush()
}
'''
PROC_FILTER = "Name='python.exe' OR Name='pythonw.exe' OR Name='cmd.exe'"
GUARD_SCRIPTS = ('watchdog.py', 'boot.py', 'serve.py')


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]


class ProcTable:
    """常駐一支 PowerShell 查 Win32_Process(每次查詢約 0.2 秒,不必每次重開 PowerShell)。"""

    def __init__(self):
        self.ps1 = os.path.join(tempfile.gettempdir(), 'drill_ports_ps_%d.ps1' % os.getpid())
        with open(self.ps1, 'w', encoding='utf-8-sig') as f:
            f.write(PS_SERVER)
        self.p = subprocess.Popen(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', self.ps1],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  encoding='utf-8', errors='replace', creationflags=0x08000000)

    def query(self, flt):
        return self.query_raw(flt)[0]

    def query_raw(self, flt):
        """回 (解析後的清單, PowerShell 原始回應字串)。"""
        self.p.stdin.write(flt + '\n')
        self.p.stdin.flush()
        buf = []
        while True:
            ln = self.p.stdout.readline()
            if not ln:
                raise RuntimeError('PowerShell 查詢行程中斷')
            if ln.strip() == '<<END>>':
                break
            buf.append(ln)
        txt = ''.join(buf).strip()
        return (json.loads(txt) if txt else []), txt

    def by_pid(self, pid):
        r = self.query('ProcessId=%d' % int(pid))
        return r[0] if r else None

    def close(self):
        try:
            self.p.stdin.write('quit\n')
            self.p.stdin.flush()
            self.p.wait(timeout=10)
        except Exception:                                            # noqa: BLE001
            self.p.kill()
        try:
            os.remove(self.ps1)
        except OSError:
            pass


def listeners(port, raw_out=None):
    """演練埠上 LISTENING 的 PID(netstat;繁中系統狀態字是「接聽」)。raw_out(list)給了就把該埠的 netstat 原始行附進去。
    netstat 本身失敗(離開碼 ≠ 0 或沒有任何輸出)→ 丟 RuntimeError(呼叫端記「快照讀取失敗」,不得當成無人聽)。"""
    r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, encoding='mbcs', errors='replace')
    out = r.stdout or ''
    if r.returncode != 0 or not out.strip():
        raise RuntimeError('netstat 失敗:rc=%s %s' % (r.returncode, (r.stderr or '')[:200]))
    pids = set()
    for ln in out.splitlines():
        t = ln.split()
        if len(t) >= 2 and t[1].endswith(':%d' % port) and raw_out is not None:
            raw_out.append(ln.rstrip())
        if len(t) >= 5 and t[1].endswith(':%d' % port) and t[3] in ('LISTENING', '接聽') and t[4].isdigit() and int(t[4]) > 0:
            pids.add(int(t[4]))
    return sorted(pids)


def drill_locks():
    """所有演練目錄(暫存區 drill_v2_*)底下的 watchdog.lock → {pid: (lock 路徑, lock 修改時間)}。"""
    tmp = tempfile.gettempdir()
    out = {}
    for pat in ('drill_v2_*/*/flask_backend/watchdog.lock', 'drill_v2_*/*/*/flask_backend/watchdog.lock'):
        for p in glob.glob(os.path.join(tmp, pat)):
            try:
                out[int(open(p).read().strip())] = (p, os.path.getmtime(p))
            except (OSError, ValueError):
                pass
    return out


def _ts(s):
    try:
        return datetime.datetime.strptime(s, '%Y-%m-%d %H:%M:%S.%f').timestamp()
    except Exception:                                                # noqa: BLE001
        return None


def guards(port, procs, locks=None):
    """演練埠的看門狗/服務(見檔頭定義)。回 [(proc, 理由)]。"""
    locks = drill_locks() if locks is None else locks
    by = {p['pid']: p for p in procs}
    tmp_mark = (os.path.join(tempfile.gettempdir(), 'drill_v2_')).lower()
    out = []
    for p in procs:
        if (p.get('name') or '').lower() not in ('python.exe', 'pythonw.exe'):
            continue
        cmd = p.get('cmd') or ''
        if not any(s in cmd for s in GUARD_SCRIPTS):
            continue
        why = None
        par = by.get(p.get('ppid'))
        if tmp_mark in cmd.lower() or '\\drill_v2_' in cmd.lower():
            why = '命令列在演練目錄'
        elif par and ('ATLAS_PORT=%d' % port) in (par.get('cmd') or ''):
            why = '父行程命令列帶 ATLAS_PORT=%d' % port
        elif p['pid'] in locks and 'watchdog.py' in cmd:
            c = _ts(p.get('created') or '')
            if c is not None and c <= locks[p['pid']][1] + 5:
                why = '演練目錄 watchdog.lock 記的 PID(%s)' % locks[p['pid']][0]
        if why:
            out.append((p, why))
    return out


def snapshot(port, pt=None):
    """一張埠快照:監聽者(含父行程)+ 演練埠的看門狗/服務。clean = 讀取成功 且 兩者皆空。
    raw = 原始字串(netstat 該埠原始行、PowerShell 原始 JSON);listeners/guards = 正規化值。讀取失敗 → read_ok=False、clean=False。"""
    own = pt is None
    snap = {'at': now(), 'port': port, 'read_ok': True, 'read_error': None, 'listeners': [], 'guards': [], 'clean': False,
            'raw': {'netstat_lines': [], 'proc_json': None, 'listener_proc_json': {}}}
    try:
        pt = pt or ProcTable()
        procs, raw_json = pt.query_raw(PROC_FILTER)
        snap['raw']['proc_json'] = raw_json
        by = {p['pid']: p for p in procs}
        for pid in listeners(port, snap['raw']['netstat_lines']):
            p = by.get(pid)
            if p is None:
                lp, lraw = pt.query_raw('ProcessId=%d' % pid)
                snap['raw']['listener_proc_json'][str(pid)] = lraw
                p = lp[0] if lp else {'pid': pid, 'ppid': None, 'name': '(查不到:已結束或無權限)', 'exe': None, 'cmd': None, 'created': None}
            par = (by.get(p.get('ppid')) or pt.by_pid(p['ppid'])) if p.get('ppid') else None
            snap['listeners'].append(dict(p, parent=par))
        snap['guards'] = [dict(p, why=w, parent=by.get(p.get('ppid'))) for p, w in guards(port, procs)]
        snap['clean'] = not snap['listeners'] and not snap['guards']
    except Exception as e:                                           # noqa: BLE001
        snap.update(read_ok=False, read_error='%s: %s' % (type(e).__name__, e), clean=False)
    finally:
        if own and pt is not None:
            pt.close()
    return snap


def describe(snap):
    """把快照寫成人讀的幾行(紅了就印這個)。讀取失敗一定排第一行,不得被當成乾淨。"""
    lines = []
    if not snap.get('read_ok', True):
        lines.append('  ★快照讀取失敗:%s(不是乾淨,也不是「沒有差異」;本張快照不可用)' % snap.get('read_error'))
    for p in snap['listeners']:
        lines.append('  監聽者 PID %s(%s)起於 %s;執行檔 %s' % (p['pid'], p.get('name'), p.get('created'), p.get('exe')))
        lines.append('    命令列:%s' % p.get('cmd'))
        par = p.get('parent')
        if par:
            lines.append('    父行程 PID %s 起於 %s:%s' % (par['pid'], par.get('created'), par.get('cmd')))
        else:
            lines.append('    父行程 PID %s(已不在)' % p.get('ppid'))
    for g in snap['guards']:
        lines.append('  演練埠看門狗/服務 PID %s 起於 %s(%s);命令列:%s' % (g['pid'], g.get('created'), g['why'], g.get('cmd')))
        par = g.get('parent')
        if par:
            lines.append('    父行程 PID %s:%s' % (par['pid'], par.get('cmd')))
    return lines or ['  (乾淨:演練埠無人聽、沒有演練埠的看門狗/服務;netstat 該埠原始行 %d 行)' % len(snap.get('raw', {}).get('netstat_lines') or [])]


def _kill(pid):
    return subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'], capture_output=True).returncode == 0


def clean(port, say=None, timeout=60, stable=3):
    """清掉演練埠上的任何監聽者 + 演練埠看門狗/服務(先殺看門狗,否則它會把服務又拉起來),
    直到連續 stable 次(每次約 1 秒)快照都乾淨。回 (ok, 最後一張快照, 殺過的 PID 清單)。"""
    say = say or (lambda m: None)
    pt = ProcTable()
    killed = []
    try:
        t0, ok_n, snap = time.time(), 0, None
        while True:
            snap = snapshot(port, pt)
            if snap['clean']:
                ok_n += 1
                if ok_n >= stable:
                    return True, snap, killed
            else:
                ok_n = 0
                for g in snap['guards']:
                    say('收尾清除:演練埠看門狗/服務 PID %s(%s)%s' % (g['pid'], g['why'], g.get('cmd')))
                    _kill(g['pid'])
                    killed.append(g['pid'])
                for p in snap['listeners']:
                    say('收尾清除:演練埠監聽者 PID %s %s' % (p['pid'], p.get('cmd')))
                    _kill(p['pid'])
                    killed.append(p['pid'])
            if time.time() - t0 > timeout:
                return False, snap, killed
            time.sleep(1)
    finally:
        pt.close()


def watch(port, out, stop, interval=0.5):
    """每 0.5 秒記:新出現/消失的 python/cmd 行程、演練埠監聽者的增減。直到 stop 檔出現。"""
    pt = ProcTable()
    seen, lis = {}, set()

    def emit(f, ev, **kw):
        f.write(json.dumps(dict(ev=ev, t=now(), **kw), ensure_ascii=False) + '\n')
        f.flush()
    with open(out, 'a', encoding='utf-8') as f:
        emit(f, 'watch_start', port=port, pid=os.getpid())
        while not os.path.exists(stop):
            try:
                procs = pt.query(PROC_FILTER)
                cur = {(p['pid'], p.get('created')): p for p in procs}
                for k, p in cur.items():
                    if k not in seen:
                        emit(f, 'proc_new', **p)
                for k, p in list(seen.items()):
                    if k not in cur:
                        emit(f, 'proc_gone', pid=p['pid'], created=p.get('created'))
                seen = cur
                now_l = set(listeners(port))
                by = {p['pid']: p for p in procs}
                for pid in sorted(now_l - lis):
                    p = by.get(pid) or pt.by_pid(pid) or {'pid': pid}
                    emit(f, 'listen_add', **dict(p, pid=pid))
                for pid in sorted(lis - now_l):
                    emit(f, 'listen_del', pid=pid)
                lis = now_l
            except Exception as e:                                   # noqa: BLE001
                emit(f, 'watch_error', err=repr(e))
            time.sleep(interval)
        emit(f, 'watch_stop')
    pt.close()


def analyze(live, selfp, pidfile=None):
    """段中出現過的每個監聽者:詳細資料 + 沿父 PID 往上追,是不是本段自己起的行程(自記清單)的後代。回 (行, 外來監聽者數)。"""
    recs = {}                                                        # pid → [proc 紀錄](同 PID 可能被重用,用起始時間挑)
    adds = []
    for ln in open(live, encoding='utf-8'):
        try:
            e = json.loads(ln)
        except ValueError:
            continue
        if e['ev'] in ('proc_new', 'listen_add') and e.get('pid') is not None:
            recs.setdefault(e['pid'], []).append(e)
        if e['ev'] == 'listen_add':
            adds.append(e)
    roots = {}
    if selfp and os.path.exists(selfp):
        for ln in open(selfp, encoding='utf-8'):
            try:
                e = json.loads(ln)
                roots[int(e['pid'])] = e.get('what', '')
            except (ValueError, KeyError):
                pass
    if pidfile and os.path.exists(pidfile):
        j = json.load(open(pidfile))
        roots.setdefault(int(j['drill']), '演練本體')
        roots.setdefault(int(j['wrapper']), '演練 wrapper')

    def rec(pid, before=None):
        c = [r for r in recs.get(pid, []) if r.get('created')]
        if before:
            c = [r for r in c if r['created'] <= before] or c
        return c[-1] if c else (recs.get(pid) or [None])[-1]
    lines, foreign = [], 0
    for a in adds:
        chain, cur, hit = [], a, None
        for _ in range(12):
            if cur is None:
                break
            if cur['pid'] in roots:
                hit = (cur['pid'], roots[cur['pid']])
                break
            chain.append(cur)
            pp = cur.get('ppid')
            if not pp:
                break
            nxt = rec(pp, cur.get('created'))
            if nxt is None:
                if pp in roots:
                    hit = (pp, roots[pp])
                else:
                    chain.append({'pid': pp, 'cmd': '(監看沒記到這個父行程:不是 python/cmd,或在監看取樣前就結束)'})
                break
            cur = nxt
        if hit is None:
            foreign += 1
        lines.append('- %s 監聽者 PID %s 起於 %s:%s' % (a['t'], a['pid'], a.get('created'), a.get('cmd')))
        lines.append('  歸屬:%s' % ('本段自己起的 —— 是 PID %s(%s)的後代' % hit if hit else '★不是本段自己起的(往上追不到本段任何自記 PID)'))
        for c in chain[1:]:
            lines.append('  ↑ 父 PID %s 起於 %s:%s' % (c['pid'], c.get('created'), c.get('cmd')))
    if not adds:
        lines.append('- (本段演練埠沒有出現任何監聽者;監看檔無 listen_add)')
    return lines, foreign


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['snap', 'watch', 'analyze', 'clean'])
    ap.add_argument('--port', type=int, default=int(os.environ.get('ATLAS_DRILL_PORT') or 5799))
    ap.add_argument('--out')
    ap.add_argument('--stop')
    ap.add_argument('--live')
    ap.add_argument('--self', dest='selfp')
    ap.add_argument('--pidfile')
    a = ap.parse_args()
    if a.cmd == 'snap':
        s = snapshot(a.port)
        if a.out:
            json.dump(s, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('\n'.join(describe(s)))
        return 0 if s['clean'] else 1
    if a.cmd == 'watch':
        watch(a.port, a.out, a.stop)
        return 0
    if a.cmd == 'analyze':
        lines, foreign = analyze(a.live, a.selfp, a.pidfile)
        txt = '\n'.join(lines) + '\n'
        if a.out:
            open(a.out, 'w', encoding='utf-8').write(txt)
        print(txt)
        return 0 if foreign == 0 else 1
    ok, s, killed = clean(a.port, say=print)
    print('\n'.join(describe(s)))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
