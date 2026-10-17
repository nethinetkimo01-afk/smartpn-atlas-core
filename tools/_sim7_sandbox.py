# -*- coding: utf-8 -*-
"""_sim7_sandbox.py —— 紅向修理隊 E2(2026-10-17)給 s14_run 系列紅向用的沙箱 seam。只給測試用。

起因:`sim7_env.py` 把證據目錄寫死在資料中心(`E.DC = D:\\smartpn-datacenter\\DC`),
  `s14_run.py` 每跑一幕就往 `DC\\3_過程\\劇本結果_*.md`、`DC\\3_過程\\劇本證據\\S14_act*.json` 與截圖目錄寫檔;
  隔離庫則放在 `%TEMP%\\sim7_<port>.db`(與別隊共用 %TEMP%)。紅向一跑就寫資料中心 = 不准跑。
做法(不改 sim7_env.py / s14_run.py 任何一個位元):
  另起一個 python,先 import sim7_env,把 E.DC / E.ORD / E.SHOT 改指本次的暫存沙箱,再 runpy 執行 s14_run.py;
  同時把子行程的 TMP/TEMP 指到沙箱 ⇒ 隔離庫 sim7_<port>.db 也落在沙箱。
  埠由呼叫端給(SIM7_PORT);跑前先確認沒人在聽,有人在聽就不跑(回 rc=98,呼叫端照「取不到」判)。
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SBX_ROOT = os.path.join(tempfile.gettempdir(), 'e2_sim7_sbx')

_CODE = r'''
import os, sys, runpy
ROOT, SBX, ACT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sim7_env as E
E.DC = SBX
E.ORD = os.path.join(SBX, '3_過程', '劇本證據')
E.SHOT = os.path.join(E.ORD, 'shots_%s' % E.RUN_DATE)
os.makedirs(E.ORD, exist_ok=True)
assert 'smartpn-datacenter' not in (E.DC + E.ORD + E.SHOT), '沙箱沒換成功'
sys.argv = ['s14_run.py', '--act', ACT, '--headless']
runpy.run_path(os.path.join(ROOT, 's14_run.py'), run_name='__main__')
'''


def port_busy(port):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(('127.0.0.1', int(port))) == 0
    finally:
        s.close()


def sbx_dir(tag):
    return os.path.join(SBX_ROOT, tag)


def run_s14(act, tag, port, date=None):
    """跑一幕 s14_run(沙箱)。回 (rc, rows_json_list 或 None, db_path, 輸出末段)。"""
    port = int(port)
    sbx = sbx_dir(tag)
    shutil.rmtree(sbx, ignore_errors=True)
    tmp = os.path.join(sbx, 'tmp')
    os.makedirs(tmp, exist_ok=True)
    date = date or ('rfE2_%s' % tag)
    db = os.path.join(tmp, 'sim7_%d.db' % port)
    if port_busy(port):
        return 98, None, db, '埠 %d 已有人在聽,不跑' % port
    env = dict(os.environ, SIM7_PORT=str(port), SIM7_DATE=date, PYTHONIOENCODING='utf-8',
               TMP=tmp, TEMP=tmp)
    r = subprocess.run([sys.executable, '-c', _CODE, ROOT, sbx, str(act)], cwd=ROOT,
                       capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=3600)
    out = os.path.join(sbx, '3_過程', '劇本證據', 'S14_act%s_%s.json' % (act, date))
    rows = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else None
    return r.returncode, rows, db, ((r.stdout or '') + (r.stderr or ''))[-6000:]


def cleanup(tag=None):
    shutil.rmtree(sbx_dir(tag) if tag else SBX_ROOT, ignore_errors=True)
