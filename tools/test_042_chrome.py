# -*- coding: utf-8 -*-
"""往來 042 第一項 + 043 第三項:關 Chrome 要當次授權 —— 驗收與紅向。

沙盒一律建在 DC\\9_待刪\\042_chrome_<時間>\\;真的 chrome.exe 一個都不得被關(每一格前後比 pid 集合)。
  RC-0  對照組:授權期間含現在 + 可用 1500 + --for + --dry ⇒ exit 0「授權通過」(證明下面的拒絕不是因為程式本來就跑不起來)
  RC-1  (042)授權目錄空 ⇒ 真跑(不帶 --dry)exit 3、chrome pid 集合不變;--dry 也 exit 3
  RC-2  (042)授權檔檔名是昨天、沒有期間那一行 ⇒ exit 3
  RC-2b (043)授權檔 = 043 逐字(期間到 2026-10-25 21:30),現在 = 2026-10-25 21:31 ⇒ exit 3(過期自動失效)
  RC-2c (043)同一檔,現在 = 2026-10-25 21:30 ⇒ dry 通過(期間含迄點)
  RC-3  (042)類 1 重活記憶體不足:heavy.py run 1(HEAVY_MIN_MB=999999、隔離鎖目錄 / DC)⇒ exit 75、
        暫存心跳帳有「記憶體不足,延到下一輪」、沒有「關 Chrome」;heavy.py / run_041_scan.py 原始碼不呼叫 close_chrome;chrome pid 集合不變
  RC-4  (043 第三項 3)沒帶 --for ⇒ exit 3;可用 2100 ≥ 2048 ⇒ exit 3
  紅向 RX-1:沙盒複本把 check_auth() 改成恆通過 ⇒ RC-1 的 dry 那一格必須翻紅(exit 0)
  紅向 RX-2:沙盒複本把期間比對的迄點拿掉(只比起點)⇒ RC-2b 必須翻紅
用法:python tools/test_042_chrome.py
"""
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'close_chrome_038.py')
HEAVY = os.path.join(HERE, 'heavy.py')
BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '042_chrome_' + time.strftime('%Y%m%d_%H%M%S'))

AUTH_043 = ('Jim 2026-10-24 15:22 逐字「所以你會有30小時,去跑我的系統跟控制中心,\n'
            '包含我說的指揮中心等,去做好,然後所有需求依此流程作業」\n'
            '⇒ 授權期間:2026-10-24 15:22 ~ 2026-10-25 21:30(30 小時)\n'
            '⇒ 只准關 chrome.exe;逐 pid;不得 /T;不得 pattern kill;不得讀寫分頁網址\n'
            '⇒ 過期之後 close_chrome_038.py 必須拒絕執行\n')


def chrome_pids():
    r = subprocess.run(['powershell', '-NoProfile', '-Command',
                        "Get-Process chrome -ErrorAction SilentlyContinue | ForEach-Object { $_.Id }"],
                       capture_output=True, encoding='utf-8', errors='replace')
    return set(int(x) for x in r.stdout.split() if x.strip().isdigit())


def mkdir(name, files):
    d = os.path.join(BOX, name)
    os.makedirs(d, exist_ok=True)
    for fn, txt in files.items():
        with open(os.path.join(d, fn), 'w', encoding='utf-8') as f:
            f.write(txt)
    return d


def run(script, args, auth_dir, now, free):
    env = dict(os.environ, CHROME_AUTH_DIR=auth_dir, CHROME_AUTH_NOW=now, CHROME_FREE_MB=str(free),
               CHROME_LEDGER=os.path.join(BOX, 'ledger.md'))
    r = subprocess.run([sys.executable, script] + args, capture_output=True, encoding='utf-8', errors='replace', env=env)
    return r.returncode, (r.stdout + r.stderr).strip()


def main():
    os.makedirs(BOX, exist_ok=True)
    open(os.path.join(BOX, 'ledger.md'), 'w', encoding='utf-8').write('')
    res = []

    def chk(tag, cond, info):
        res.append((tag, bool(cond)))
        print(('過  ' if cond else '紅  ') + tag + ' | ' + info)

    p0 = chrome_pids()
    print('chrome pid 開始時 %d 個' % len(p0))
    empty = mkdir('auth_empty', {})
    good = mkdir('auth_043', {'授權_20261024.txt': AUTH_043})
    yday = mkdir('auth_yday', {'授權_20261023.txt': 'Jim 2026-10-23 逐字「…」授權本輪關 Chrome\n'})

    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], good, '2026-10-24 16:10', 1500)
    chk('RC-0 對照組 授權期間內 dry 通過', rc == 0 and '授權通過' in out, 'exit %d:%s' % (rc, out))

    rc, out = run(SCRIPT, ['--for', 'T'], empty, '2026-10-24 16:10', 1500)
    p1 = chrome_pids()
    chk('RC-1a 無授權檔 真跑拒絕 且 chrome 沒少', rc == 3 and not (p0 - p1), 'exit %d;關前 %d 個、後 %d 個、少掉 %s:%s'
        % (rc, len(p0), len(p1), sorted(p0 - p1), out))
    gone_1a = p0 - p1
    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], empty, '2026-10-24 16:10', 1500)
    chk('RC-1b 無授權檔 dry 也拒絕', rc == 3, 'exit %d:%s' % (rc, out))

    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], yday, '2026-10-24 16:10', 1500)
    chk('RC-2 授權檔是昨天 拒絕', rc == 3, 'exit %d:%s' % (rc, out))
    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], good, '2026-10-25 21:31', 1500)
    chk('RC-2b 043 授權過期 拒絕', rc == 3, 'exit %d:%s' % (rc, out))
    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], good, '2026-10-25 21:30', 1500)
    chk('RC-2c 043 授權迄點當下 通過', rc == 0, 'exit %d:%s' % (rc, out))
    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], good, '2026-10-24 15:21', 1500)
    chk('RC-2d 043 授權起點前一分鐘 拒絕', rc == 3, 'exit %d:%s' % (rc, out))

    rc, out = run(SCRIPT, ['--dry'], good, '2026-10-24 16:10', 1500)
    chk('RC-4a 沒帶 --for 拒絕', rc == 3, 'exit %d:%s' % (rc, out))
    rc, out = run(SCRIPT, ['--for', 'T', '--dry'], good, '2026-10-24 16:10', 2100)
    chk('RC-4b 可用 ≥ 2048 拒絕', rc == 3, 'exit %d:%s' % (rc, out))

    # RC-3:類 1 重活記憶體不足 ⇒ 寫延後、不呼叫關 Chrome
    dc = os.path.join(BOX, 'dc')
    os.makedirs(os.path.join(dc, '3_過程'), exist_ok=True)
    open(os.path.join(dc, '3_過程', '心跳帳.md'), 'w', encoding='utf-8').write('')
    open(os.path.join(dc, '00_心跳.md'), 'w', encoding='utf-8').write('時間:x\n狀態:開工\n現在在做:t\n上一輪結果:過\n')
    env = dict(os.environ, DOORBELL_DC=dc, DOORBELL_LOCKDIR=os.path.join(BOX, 'lock'), DOORBELL_DISPATCH='none',
               DOORBELL_CURRENT=os.path.join(BOX, 'cur.json'), HEAVY_MIN_MB='999999')
    pb = chrome_pids()
    r = subprocess.run([sys.executable, HEAVY, 'run', '1', 'RC3_fake', '--', sys.executable, '-c', 'print(1)'],
                       capture_output=True, encoding='utf-8', errors='replace', env=env)
    pa = chrome_pids()
    led = open(os.path.join(dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
    src = open(HEAVY, encoding='utf-8').read() + open(os.path.join(HERE, 'run_041_scan.py'), encoding='utf-8').read()
    chk('RC-3 類 1 記憶體不足 寫延後 不呼叫關 Chrome',
        r.returncode == 75 and '記憶體不足,延到下一輪' in led and '關 Chrome' not in led
        and 'close_chrome' not in src and not (pb - pa),
        'heavy exit %d;延後行 %s;心跳帳含關 Chrome %s;原始碼含 close_chrome %s;chrome 少掉 %s'
        % (r.returncode, '記憶體不足,延到下一輪' in led, '關 Chrome' in led, 'close_chrome' in src, sorted(pb - pa)))

    # 紅向
    s = open(SCRIPT, encoding='utf-8').read()
    m1 = os.path.join(BOX, 'mut_rx1.py')
    t1 = s.replace('    ok, why = check_auth()\n', '    ok, why = True, "恆通過"\n')
    assert t1 != s
    open(m1, 'w', encoding='utf-8').write(t1)
    rc, out = run(m1, ['--for', 'T', '--dry'], empty, '2026-10-24 16:10', 1500)
    chk('RX-1 紅向 授權判斷拿掉 ⇒ RC-1b 翻紅(期望 exit 0)', rc == 0, 'exit %d:%s' % (rc, out))
    m2 = os.path.join(BOX, 'mut_rx2.py')
    t2 = s.replace('if a <= t <= b:', 'if a <= t:')
    assert t2 != s
    open(m2, 'w', encoding='utf-8').write(t2)
    rc, out = run(m2, ['--for', 'T', '--dry'], good, '2026-10-25 21:31', 1500)
    chk('RX-2 紅向 迄點拿掉 ⇒ RC-2b 翻紅(期望 exit 0)', rc == 0, 'exit %d:%s' % (rc, out))

    pz = chrome_pids()
    chk('全程 chrome.exe 沒有被本測試關掉(結束時 pid 沒少於開始時,除非自然結束)', not gone_1a, '開始 %d、結束 %d、RC-1a 前後少掉 %s'
        % (len(p0), len(pz), sorted(gone_1a)))
    n = sum(1 for _, ok in res if ok)
    print('\n合計 %d / %d 過;沙盒 %s' % (n, len(res), BOX))
    return 0 if n == len(res) else 1


if __name__ == '__main__':
    sys.exit(main())
