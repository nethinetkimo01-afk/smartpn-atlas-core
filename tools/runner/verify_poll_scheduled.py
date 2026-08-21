# -*- coding: utf-8 -*-
r"""驗證：排程 `SMARTPN_ORDERS_POLL` **真的把執行體跑起來了**。

★為什麼不能只看 `Last Result: 0`（Jim 2026-08-12 指定再驗一層）：
  上一輪就是被排程 UI 騙過去的 —— 動作寫成裸 `python ...`，
  工作排程器不繼承 PATH ⇒ 每次都 `0x80070002`（找不到檔案），
  而 UI 上「Status: Ready、Next Run Time 有值」看起來完全正常。
  ∴ 判準改成**執行體自己留下的那一行**：
    跑完之後 `_poll.log` 必須「**多了一行，而且那一行的時間就是剛才**」。
  只多一行還不夠 —— 舊的一行也是「一行」；時間戳才能分辨
  「這次真的跑了」與「上次跑過留下的殘影」。
"""
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

TASK = 'SMARTPN_ORDERS_POLL'
LOG = os.environ.get('POLL_LOG') or r'D:\smartpn-secrets\runner\_poll.log'
WAIT_SEC = 900          # 輪詢一輪含 leak gate 可能要幾分鐘
FRESH_SEC = 900         # 「剛才」的容忍窗

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def read_lines():
    if not os.path.isfile(LOG):
        return []
    with open(LOG, encoding='utf-8', errors='replace') as f:
        return [ln.rstrip('\n') for ln in f if ln.strip()]


TS_RE = re.compile(r'^\[(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})')


def ts_of(line):
    m = TS_RE.match(line)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S')
    except ValueError:
        return None


def query(field):
    p = subprocess.run(['schtasks', '/query', '/tn', TASK, '/fo', 'LIST', '/v'],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = p.stdout.decode('utf-8', 'replace')
    for ln in out.split('\n'):
        if ln.strip().lower().startswith(field.lower()):
            return ln.split(':', 1)[1].strip()
    return None


def main():
    print('=' * 92)
    print('驗證排程 %s 真的跑起執行體（不只看 Last Result）' % TASK)
    print('日誌：%s' % LOG)
    print('=' * 92)

    ck('P-0 前提：排程存在且非 Disabled',
       (query('Status') or '') not in ('', 'Disabled'),
       'Status=%s' % query('Status'))
    ck('P-1 前提：動作指向 .bat（不是裸 python）',
       '.bat' in (query('Task To Run') or '').lower(),
       'Task To Run=%s' % query('Task To Run'))

    before = read_lines()
    t0 = datetime.now()
    print('\n跑之前 _poll.log 有 %d 行；現在時刻 %s'
          % (len(before), t0.strftime('%Y-%m-%dT%H:%M:%S')))

    rc = subprocess.run(['schtasks', '/run', '/tn', TASK],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    print('schtasks /run → rc=%d %s'
          % (rc.returncode, rc.stdout.decode('utf-8', 'replace').strip()[:120]))
    ck('派工  schtasks /run 回 0', rc.returncode == 0, 'rc=%d' % rc.returncode)

    print('等執行體留下新行（最多 %d 秒）…' % WAIT_SEC)
    deadline = time.time() + WAIT_SEC
    after = before
    while time.time() < deadline:
        time.sleep(10)
        after = read_lines()
        if len(after) > len(before):
            # 等它把這一輪寫完（BAT done 那行）
            if any('BAT done' in ln for ln in after[len(before):]):
                break
    grew = len(after) - len(before)
    print('跑之後 _poll.log 有 %d 行（多了 %d 行）' % (len(after), grew))

    ck('★ _poll.log **多了行**（執行體真的跑了）', grew > 0,
       '前 %d → 後 %d' % (len(before), len(after)))

    newest = None
    for ln in reversed(after):
        newest = ts_of(ln)
        if newest:
            break
    fresh = bool(newest) and (newest >= t0 - timedelta(seconds=5)) and \
        (newest <= datetime.now() + timedelta(seconds=FRESH_SEC))
    ck('★ 最新那一行的時間**就是剛才**（不是上次的殘影）', fresh,
       '最新行時間=%s；派工時刻=%s'
       % (newest.strftime('%Y-%m-%dT%H:%M:%S') if newest else None,
          t0.strftime('%Y-%m-%dT%H:%M:%S')))

    newlines = after[len(before):]
    print('\n本次新增的行：')
    for ln in newlines[:12]:
        print('   %s' % ln)

    ck('新增行裡有 BAT start（.bat 真的被排程叫起來）',
       any('BAT start' in ln for ln in newlines))
    ck('新增行裡有 poll 的 rc=（python 執行體真的跑到底）',
       any('rc=' in ln and 'BAT' not in ln for ln in newlines))
    ck('新增行裡有 BAT done（整輪收尾，不是中途死掉）',
       any('BAT done' in ln for ln in newlines))
    ck('沒有 FATAL（找不到 python／找不到 poll）',
       not any('FATAL' in ln for ln in newlines),
       [ln for ln in newlines if 'FATAL' in ln][:2])

    lastres = query('Last Result')
    ck('Last Result 轉為 0（★這是輔證，不是判準）',
       lastres in ('0', '0x0'), 'Last Result=%s' % lastres)

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
