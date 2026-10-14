# -*- coding: utf-8 -*-
"""poll_drill.py —— 輪詢讀檔判演練進度(不掛在演練上)。印:是否還在跑、drill_exit(有的話)、綠/紅項數、最後幾行。"""
import argparse, json, os, re, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser(); ap.add_argument('--tag', required=True)
ap.add_argument('--out', default=os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物')
ap.add_argument('--tail', type=int, default=8); a = ap.parse_args()
base = os.path.join(a.out, 'drill_%s' % a.tag)
def alive(pid):
    try:
        o = subprocess.run(['tasklist', '/FI', 'PID eq %d' % pid, '/NH'], capture_output=True, encoding='mbcs', errors='replace').stdout
        return str(pid) in o
    except Exception:
        return False
pid = json.load(open(base + '.pid')) if os.path.exists(base + '.pid') else {}
txt = open(base + '.out', encoding='utf-8', errors='replace').read() if os.path.exists(base + '.out') else ''
ex = open(base + '.exit').read().strip() if os.path.exists(base + '.exit') else None
ok = len(re.findall(r'^\s*(?:\[?綠\]?|✓|\[OK\]|PASS)', txt, re.M)); red = len(re.findall(r'^\s*(?:\[?紅\]?|✗|\[RED\]|FAIL)', txt, re.M))
print('tag=%s 啟動=%s 演練 pid=%s 還在跑=%s drill_exit=%s' % (a.tag, pid.get('started'), pid.get('drill'), alive(pid['drill']) if pid.get('drill') else None, ex))
print('輸出 %d 位元組;粗計 綠 %d / 紅 %d(以演練自己的總結行為準)' % (len(txt.encode('utf-8')), ok, red))
print('--- 最後 %d 行 ---' % a.tail); print('\n'.join(txt.splitlines()[-a.tail:]))
