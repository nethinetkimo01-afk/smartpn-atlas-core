# -*- coding: utf-8 -*-
"""往來 018 第一項 真預設值實跑(暫存 DC / 鎖目錄;不碰真 DC 的 00_心跳.md)。
  A 段 門檻用真預設值(不設 HEAVY_MIN_MB = 2048 MB):當下可用記憶體多少、重活開不開始(照實記)
  B 段 M-4 週期用真預設值(BEAT_SEC 120、DEAD_SEC 300):跑一件 330 秒的重活,
       00_心跳.md 開工狀態下時間至少前進 2 次、寫得出是哪一件;跑到 300 秒以上時 --judge 不判死。
       B 段的門檻設 HEAVY_MIN_MB=1(B 段驗心跳,不驗門檻;門檻由 A 段與 test_heavy M-2 驗)
結果寫 JSON 到第一個參數。
用法:python tools/acc_018_heavy.py <out.json>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_heavy as T           # noqa: E402

out = {}
tmp = tempfile.mkdtemp(prefix='hv_acc_')
try:
    dc, ctl = T.mk(tmp)
    base = T.env(tmp, dc)
    for k in ('DOORBELL_BEAT_SEC', 'DOORBELL_DEAD_SEC', 'HEAVY_MIN_MB'):
        base.pop(k)

    # A 段
    m = subprocess.run([sys.executable, T.HEAVY, 'mem'], env=base, capture_output=True, encoding='utf-8', errors='replace')
    lg0 = len(T.hlog(dc))
    r = subprocess.run(T.heavy_cmd(T.HEAVY, ctl, 'A', 1, name='真門檻探測'), env=base, capture_output=True,
                       encoding='utf-8', errors='replace')
    out['A'] = {'mem': m.stdout.strip(), 'counter_mb': T.counter_mb(), 'rc': r.returncode,
                'started': bool(T.starts(ctl, 'A')), 'log': T.hlog(dc)[lg0:].strip()}
    print('A 段', out['A'], flush=True)

    # B 段
    e = dict(base, HEAVY_MIN_MB='1')
    t0 = time.time()
    h = subprocess.Popen(T.heavy_cmd(T.HEAVY, ctl, 'B', 330, name='真週期心跳重活'), env=e, stdout=subprocess.DEVNULL)
    seen, judges = [], []
    while h.poll() is None:
        kv = T.heart_kv(dc)
        if kv.get('狀態') == '開工' and '真週期心跳重活' in kv.get('現在在做', '') and kv.get('時間') not in [s[0] for s in seen]:
            seen.append((kv.get('時間'), kv.get('現在在做')))
            print('心跳', seen[-1], flush=True)
        el = time.time() - t0
        if el > 310 and not judges:
            j = subprocess.run([sys.executable, T.DOORBELL, '--judge'], env=e, capture_output=True, encoding='utf-8',
                               errors='replace').stdout.strip()
            judges.append((int(el), j))
            print('judge', judges[-1], flush=True)
        time.sleep(1)
    out['B'] = {'rc': h.returncode, 'secs': int(time.time() - t0), 'beats': seen, 'judge': judges,
                'advances': len(seen) - 1, 'log': T.hlog(dc).strip().split('\n')[-3:]}
    out['B_ok'] = (h.returncode == 0 and len(seen) - 1 >= 2 and bool(judges) and judges[0][1].startswith('不判死|開工'))
    print('B 段 過' if out['B_ok'] else 'B 段 不過', flush=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
