# -*- coding: utf-8 -*-
"""往來 038 第一項(沿用 026 授權與做法):只關 chrome.exe。

1. 關前在 3_過程\心跳帳.md append 一行:可用記憶體 + 要關的 chrome pid 與工作集
2. 對有主視窗的 chrome 送關閉訊息(CloseMainWindow);等 30 秒
3. 殘留的逐 pid `taskkill /PID <pid> /F`(不用 /T、不 pattern kill)
4. 關後再量可用記憶體,append 一行
不讀、不寫任何分頁網址。
"""
import datetime
import json
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LEDGER = r'D:\smartpn-datacenter\DC\3_過程\心跳帳.md'


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, encoding='utf-8', errors='replace')
    return r.stdout.strip()


def free_mb():
    return int(ps('[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)'))


def chromes():
    out = ps("Get-Process chrome -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2}' -f $_.Id,[int]($_.WorkingSet64/1MB),[int]($_.MainWindowHandle -ne 0) }")
    rows = []
    for ln in out.splitlines():
        p = ln.split()
        if len(p) == 3:
            rows.append((int(p[0]), int(p[1]), p[2] == '1'))
    return rows


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def append(line):
    with open(LEDGER, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def main():
    before = free_mb()
    rows = chromes()
    lst = '、'.join('%d(%d)' % (p, m) for p, m, _ in rows)
    append('| %s | 關 Chrome 前(往來 038 第一項,沿用 026) | 可用 %d MB;chrome %d 個,工作集合計 %d MB:%s | 只動 chrome.exe |'
           % (now(), before, len(rows), sum(m for _, m, _ in rows), lst))
    print('關前 可用', before, 'MB;chrome', len(rows), '個', lst)
    if not rows:
        print('沒有 chrome 行程')
    mains = [p for p, _, w in rows if w]
    for p in mains:
        ps('(Get-Process -Id %d -ErrorAction SilentlyContinue).CloseMainWindow() | Out-Null' % p)
    print('送關閉訊息:', mains)
    time.sleep(30)
    left = chromes()
    killed = []
    for p, _, _ in left:
        r = subprocess.run(['taskkill', '/PID', str(p), '/F'], capture_output=True, encoding='utf-8', errors='replace')
        killed.append((p, r.returncode))
    time.sleep(3)
    remain = chromes()
    after = free_mb()
    append('| %s | 關 Chrome 後(往來 038 第一項) | 可用 %d MB;送關閉訊息 %s;30 秒後殘留逐 pid /F:%s;殘留 chrome %d 個 | 只動 chrome.exe |'
           % (now(), after, mains, [p for p, _ in killed], len(remain)))
    print('逐 pid 結束:', killed)
    print('關後 可用', after, 'MB;殘留 chrome', len(remain))
    print(json.dumps({'before': before, 'after': after, 'pids': [p for p, _, _ in rows], 'killed': killed, 'remain': len(remain)}))


if __name__ == '__main__':
    main()
