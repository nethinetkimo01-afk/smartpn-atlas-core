# -*- coding: utf-8 -*-
"""第 14 批寫量表前先看落檔長相(只讀;DC 版本線 HEAD 與工具夾)。用法:python tools\\_redrun_b14_peek.py"""
import io
import json
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DCROOT = r'D:\smartpn-datacenter'


def show(rel):
    r = subprocess.run(['git', 'show', 'HEAD:' + rel], cwd=DCROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


d = json.loads(show('DC/3_過程/C954_按下去那一路_實得.json'))
rows = d['角色']['admin']['rows']
for k, v in rows[1].items():
    print(k, json.dumps(v, ensure_ascii=False)[:220])
print([(x['url'], x.get('判')) for x in rows])
print('母體', d['母體'])
print(json.dumps(json.load(io.open(r'D:\smartpn-datacenter\DC\3_過程\工具\_c954_red.json', encoding='utf-8')), ensure_ascii=False, indent=1)[:3000])
