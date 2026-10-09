# -*- coding: utf-8 -*-
"""演練複本(規格書修正單 20261007 第 6 條):複製一份庫 → 在複本上建通過版/鎖定版 → 起一支臨時伺服器(別的埠)
→ 跑完 → 關伺服器、刪複本。5140 與正式庫一個位元都不碰(只以唯讀方式備份讀取)。

用法(被 edit_page_selfcheck.py 呼叫):
    with Rehearsal() as rh:
        rh.base      # http://127.0.0.1:<埠>
        rh.model     # 有通過版的 Model id
        rh.stage     # 該 Model 的鎖定(通過)版 id
        rh.db        # 複本路徑(給 number_consistency 用 ATLAS_DB 指過去)
離開 with 區塊一律關掉子行程並刪掉暫存資料夾(WAL 檔鎖住時重試)。
"""
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
def _pick_src():
    """演練複本的底。預設 = 5140 常駐站的庫;★2026-10-08 起 5140 可能放著【模擬資料】(manifest.json 在 = 還沒清):
    模擬資料會讓 GD-M3 變成已核准、導入表有值,而演練要的是乾淨的起點 ⇒ 這時改用「放模擬資料前」那份備份當底。
    清掉模擬資料之後(manifest 被改名)自動回到 5140 的庫。REHEARSAL_SRC_DB 環境變數永遠優先。"""
    if os.environ.get('REHEARSAL_SRC_DB'):
        return os.environ['REHEARSAL_SRC_DB']
    live = r'D:\smartpn-station\station.db'
    pre = r'D:\smartpn-station\backup\模擬資料前_20261008\station.db'
    mani = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '更新包', '模擬資料_20261008', 'manifest.json')
    return pre if (os.path.exists(mani) and os.path.exists(pre)) else live


SRC_DB = _pick_src()
DEMO_MODEL, SRC_STAGE, ART = 3, 6, 'A-301'      # 規格書那一顆 GD-M3 的複本上才建通過版;正式庫的 GD-M3 不核准

_SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(backend)r)
os.environ['ATLAS_DB'] = %(db)r
import migrate
migrate.run()      # 複本是正式庫的複製,可能還沒跑到最新的 migration → 先升級(複本裡的備份留在暫存夾,一起被刪)
import database as d
r = d.create_model_ie_stage(%(model)d, '演練鎖定版', user='manager', source_stage_id=%(src)d)
sid = r['stage_id']
c = sqlite3.connect(%(db)r)
for e in (60, 120):
    c.execute("INSERT INTO model_ie_stage_approved(model_id,eolr,stage_id,approved_by,approved_at,art) VALUES(?,?,?,'manager',datetime('now'),?)", (%(model)d, e, sid, %(art)r))
c.commit(); c.close()
print(sid)
'''

_SERVE = r'''
import os, sys
sys.path.insert(0, %(backend)r)
os.environ['ATLAS_DB'] = %(db)r
from app import app
%(extra)s
from waitress import serve
serve(app, host='127.0.0.1', port=%(port)d, threads=4)
'''


def _free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Rehearsal:
    def __init__(self, extra_code=''):
        """extra_code:只給演練用的額外程式(例如註冊一條會出錯的測試路由);正式程式碼裡沒有這種路由。"""
        self.extra = extra_code
        self.proc = None

    def _spawn(self):
        env = dict(os.environ, PYTHONIOENCODING='utf-8')
        self.proc = subprocess.Popen([sys.executable, '-c', _SERVE % dict(backend=BACKEND, db=self.db, port=self.port, extra=self.extra)],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        for _ in range(60):
            try:
                urllib.request.urlopen(self.base + '/login', timeout=2)
                return
            except Exception:
                if self.proc.poll() is not None:
                    raise RuntimeError('演練伺服器起不來')
                time.sleep(0.5)
        raise RuntimeError('演練伺服器 30 秒內沒回應')

    def stop_server(self):
        """把演練站停掉(測「連不上伺服器」用);庫與資料夾不動。"""
        if self.proc is not None:
            self.proc.kill()
            try:
                self.proc.wait(timeout=10)
            except Exception:
                pass
            self.proc = None

    def start_server(self):
        self._spawn()

    def __enter__(self):
        self.dir = tempfile.mkdtemp(prefix='rehearsal_')
        self.db = os.path.join(self.dir, 'rehearsal.db')
        self.proc = None
        try:
            src = sqlite3.connect('file:%s?mode=ro' % SRC_DB.replace(chr(92), '/'), uri=True)
            dst = sqlite3.connect(self.db)
            src.backup(dst)
            dst.close()
            src.close()
            env = dict(os.environ, PYTHONIOENCODING='utf-8')
            out = subprocess.run([sys.executable, '-c', _SEED % dict(backend=BACKEND, db=self.db, model=DEMO_MODEL, src=SRC_STAGE, art=ART)],
                                 capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=120)
            if out.returncode != 0:
                raise RuntimeError('複本建通過版失敗:' + out.stderr[-600:])
            self.model, self.stage = DEMO_MODEL, int(out.stdout.strip().splitlines()[-1])
            self.port = _free_port()
            self.base = 'http://127.0.0.1:%d' % self.port
            self._spawn()
            return self
        except Exception:
            self.close()
            raise

    def close(self):
        if self.proc is not None:
            self.proc.kill()
            try:
                self.proc.wait(timeout=10)
            except Exception:
                pass
        for _ in range(20):
            try:
                shutil.rmtree(self.dir)
                break
            except OSError:
                time.sleep(0.5)
        self.gone = not os.path.exists(self.dir)

    def __exit__(self, *a):
        self.close()
        return False
