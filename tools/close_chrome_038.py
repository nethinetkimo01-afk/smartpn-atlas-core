# -*- coding: utf-8 -*-
"""只關 chrome.exe —— 但【不是常規動作】(往來 042 第一項取代 038 第一項全部、026 的授權範圍;原 038 版做法見下)。

042 第一項:要讀當次授權檔 `D:\\smartpn-secrets\\chrome\\授權_<YYYYMMDD>.txt`;
           檔不存在或日期不是今天 ⇒ 拒絕執行並回非 0(一個 chrome.exe 都不關)。
043 第三項:授權檔寫有「授權期間:<起> ~ <迄>」那一行 ⇒ 比對現在時間在不在期間內;不在 ⇒ 拒絕並回非 0。
           (043 的授權檔 授權_20261024.txt 期間到 2026-10-25 21:30,跨日 ⇒ 以期間判,不以檔名日期判;
            沒有期間那一行的授權檔才退回 042 的「檔名日期 = 今天」。)
043 第三項 3:只在類 1 重活記憶體不足時才關 ⇒ 必須帶 `--for <重活名稱>`,且當下可用 < 2048 MB(類 1 門檻),否則拒絕。

授權通過後才照原 038 版做法:
1. 關前在 3_過程\\心跳帳.md append 一行:可用記憶體 + 要關的 chrome pid 與工作集
2. 對有主視窗的 chrome 送關閉訊息(CloseMainWindow);等 30 秒
3. 殘留的逐 pid `taskkill /PID <pid> /F`(不用 /T、不 pattern kill)
4. 關後再量可用記憶體,append 一行
不讀、不寫任何分頁網址。

用法:python tools/close_chrome_038.py --for <重活名稱> [--dry]
  --dry:只判授權,通過就印「授權通過」exit 0,不關任何行程(紅向對照組用)
測試用環境變數:CHROME_AUTH_DIR(授權檔目錄)、CHROME_AUTH_NOW(現在時間 'YYYY-MM-DD HH:MM')、
              CHROME_FREE_MB(當下可用 MB)、CHROME_LEDGER(心跳帳)
exit:0 = 關完 / dry 授權通過;3 = 拒絕(無授權 / 過期 / 不是類 1 記憶體不足)
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time

if sys.stdout is not None: sys.stdout.reconfigure(encoding='utf-8', errors='replace')   # 往來 052 第 83 筆:pythonw 沒有 stdout
LEDGER = os.environ.get('CHROME_LEDGER', r'D:\smartpn-datacenter\DC\3_過程\心跳帳.md')
AUTH_DIR = os.environ.get('CHROME_AUTH_DIR', r'D:\smartpn-secrets\chrome')
HEAVY1_MIN_MB = 2048            # A-4 第 2 條(025 第一項)類 1 門檻
EXIT_REFUSE = 3
FILE_RE = re.compile(r'^授權_(\d{8})\.txt$')
PERIOD_RE = re.compile(r'授權期間\s*[::]\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})\s*~\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2})')


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, encoding='utf-8', errors='replace')
    return r.stdout.strip()


def free_mb():
    if os.environ.get('CHROME_FREE_MB'):
        return int(os.environ['CHROME_FREE_MB'])
    return int(ps('[int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024)'))


def chromes():
    out = ps("Get-Process chrome -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2}' -f $_.Id,[int]($_.WorkingSet64/1MB),[int]($_.MainWindowHandle -ne 0) }")
    rows = []
    for ln in out.splitlines():
        p = ln.split()
        if len(p) == 3:
            rows.append((int(p[0]), int(p[1]), p[2] == '1'))
    return rows


def now_local():
    if os.environ.get('CHROME_AUTH_NOW'):
        return datetime.datetime.strptime(os.environ['CHROME_AUTH_NOW'], '%Y-%m-%d %H:%M')
    return datetime.datetime.now()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def append(line):
    with open(LEDGER, 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def check_auth():
    """回 (通過?, 說明)。"""
    t = now_local()
    try:
        names = sorted(os.listdir(AUTH_DIR))
    except OSError:
        return False, '授權檔目錄不存在:%s' % AUTH_DIR
    seen = []
    for n in names:
        m = FILE_RE.match(n)
        if not m:
            continue
        txt = open(os.path.join(AUTH_DIR, n), encoding='utf-8', errors='replace').read()
        pm = PERIOD_RE.search(txt)
        if pm:
            a = datetime.datetime.strptime(pm.group(1), '%Y-%m-%d %H:%M')
            b = datetime.datetime.strptime(pm.group(2), '%Y-%m-%d %H:%M')
            if a <= t <= b:
                return True, '%s 授權期間 %s ~ %s 含現在 %s' % (n, pm.group(1), pm.group(2), t.strftime('%Y-%m-%d %H:%M'))
            seen.append('%s 期間 %s ~ %s 不含現在' % (n, pm.group(1), pm.group(2)))
        else:
            if m.group(1) == t.strftime('%Y%m%d'):
                return True, '%s 檔名日期是今天(檔內沒有授權期間那一行,照 042)' % n
            seen.append('%s 檔名日期不是今天' % n)
    if not seen:
        return False, '沒有當次授權檔(%s 底下沒有 授權_<日期>.txt)' % AUTH_DIR
    return False, '授權不在效期:' + ';'.join(seen)


def main(argv):
    dry = '--dry' in argv
    name = None
    if '--for' in argv:
        i = argv.index('--for')
        name = argv[i + 1] if i + 1 < len(argv) else None
    ok, why = check_auth()
    if not ok:
        print('拒絕:' + why + '。一個 chrome.exe 都沒關(往來 042 第一項)')
        return EXIT_REFUSE
    if not name:
        print('拒絕:沒帶 --for <類 1 重活名稱>。只在類 1 重活記憶體不足時才關(往來 043 第三項 3)')
        return EXIT_REFUSE
    before = free_mb()
    if before >= HEAVY1_MIN_MB:
        print('拒絕:可用 %d MB ≥ 類 1 門檻 %d MB,不是記憶體不足,不得關(往來 043 第三項 3)' % (before, HEAVY1_MIN_MB))
        return EXIT_REFUSE
    if dry:
        print('授權通過(dry,不關):' + why + ';為 %s,可用 %d MB' % (name, before))
        return 0
    rows = chromes()
    lst = '、'.join('%d(%d)' % (p, m) for p, m, _ in rows)
    append('| %s | 關 Chrome 前(往來 043 第三項當次授權;為類 1 重活 %s) | 可用 %d MB;chrome %d 個,工作集合計 %d MB:%s;%s | 只動 chrome.exe |'
           % (now(), name, before, len(rows), sum(m for _, m, _ in rows), lst, why))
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
    append('| %s | 關 Chrome 後(往來 043 第三項當次授權) | 可用 %d MB;送關閉訊息 %s;30 秒後殘留逐 pid /F:%s;殘留 chrome %d 個 | 只動 chrome.exe |'
           % (now(), after, mains, [p for p, _ in killed], len(remain)))
    print('逐 pid 結束:', killed)
    print('關後 可用', after, 'MB;殘留 chrome', len(remain))
    print(json.dumps({'before': before, 'after': after, 'pids': [p for p, _, _ in rows], 'killed': killed, 'remain': len(remain)}))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
