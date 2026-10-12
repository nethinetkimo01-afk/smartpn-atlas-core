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


def _pick_demo(db):
    """★夜間工單 20261012 第三項:演練用的 Model【從來源庫讀】,不寫死 id / 版本 / ART / 鞋名。
    條件:有 ART、有至少一道工序、有一個正式版本(非 ~scratch~);取 id 最小者。回 dict(model, src_stage, art, shoe, key)。
    (原本寫死 (3, 6, 'A-301') = 舊測試鞋型 GD-M3;清空重匯後那顆已不存在 ⇒ 演練起不來。)"""
    c = sqlite3.connect('file:%s?mode=ro' % db.replace(chr(92), '/'), uri=True)
    try:
        # 優先:只有 1 個 ART(測試的『再掛第二個 ART』假設起點是一個 ART),其次填過最多實際人數(驗證要比對的數字才不是一片空);同分取 id 小者
        order = ('SELECT id FROM model ORDER BY (SELECT COUNT(*) FROM ob_articles a WHERE a.model_id=model.id)<>1, '
                 '-(SELECT COUNT(*) FROM model_ie_row_actual r JOIN model_ie_process p ON p.id=r.row_id WHERE p.model_id=model.id AND r.actual_operators IS NOT NULL), id')
        for (mid,) in c.execute(order).fetchall():
            art = c.execute("SELECT art FROM ob_articles WHERE model_id=? AND TRIM(COALESCE(art,''))<>'' ORDER BY id LIMIT 1", (mid,)).fetchone()
            stg = c.execute("SELECT s.id FROM model_ie_stage s WHERE s.model_id=? AND s.stage_name NOT LIKE '~scratch~%' "
                            "AND EXISTS (SELECT 1 FROM model_ie_process p WHERE p.model_id=s.model_id AND p.stage_id=s.id) ORDER BY s.id LIMIT 1", (mid,)).fetchone()
            if art and stg:
                m = c.execute('SELECT display_name, model_key FROM model WHERE id=?', (mid,)).fetchone()
                return {'model': mid, 'src_stage': stg[0], 'art': art[0], 'shoe': m[0], 'key': m[1]}
    finally:
        c.close()
    raise RuntimeError('來源庫裡找不到「有 ART、有工序、有正式版本」的 Model,演練無從建立通過版')

_SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(backend)r)
os.environ['ATLAS_DB'] = %(db)r
import migrate
migrate.run()      # 複本是正式庫的複製,可能還沒跑到最新的 migration → 先升級(複本裡的備份留在暫存夾,一起被刪)
import database as d
# 測試用帳號只放在複本(5140 不放):缺哪個補哪個,密碼 sim2026(演練腳本都用這組)
for _u, _n, _r in (('admin', 'S7管理員', 'admin'), ('manager', 'S7主管', 'manager'), ('editor', 'S7編輯', 'data_entry'), ('s7ed2', 'S7編輯二', 'data_entry'), ('viewer', 'S7檢視', 'read_only')):
    _c = sqlite3.connect(%(db)r)
    _has = _c.execute('SELECT 1 FROM sys_users WHERE username=?', (_u,)).fetchone()
    _c.close()
    if not _has:
        d.create_user(_u, _n, _r, 'sim2026')
r = d.create_model_ie_stage(%(model)d, '演練鎖定版', user='manager', source_stage_id=%(src)d)
sid = r['stage_id']
# 版本下拉要有多個版本可看(權限/版本類檢查看『看得到全部版本』):再另存一個草稿版(演練複本,不影響通過版 id)
d.create_model_ie_stage(%(model)d, '演練草稿版', user='manager', source_stage_id=%(src)d)
c = sqlite3.connect(%(db)r)
for e in (60, 120):
    c.execute("INSERT INTO model_ie_stage_approved(model_id,eolr,stage_id,approved_by,approved_at,art) VALUES(?,?,?,'manager',datetime('now'),?)", (%(model)d, e, sid, %(art)r))
# 被指派的 editor:演練複本裡把 editor 指派給這個 Model(F-032 編輯者只能編輯派給自己的);要驗『沒派給他』的檢查自己先拿掉這一筆
c.execute("INSERT OR IGNORE INTO ie_assignments(header_id,user_id,assigned_at) SELECT DISTINCT a.header_id,(SELECT id FROM sys_users WHERE username='editor'),datetime('now') FROM ob_articles a WHERE a.model_id=%(model)d")
# Model 欄匯空值之後來源庫的 Model 編號是空的;演練複本裡補一個(只在複本,模擬 manager 補 Model),讓『用 Model+ART 對應』的測試有鍵可用
c.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(model_key)=''", (%(key)r, %(model)d))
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
            demo = _pick_demo(self.db)
            self.demo = demo
            self.src_stage, self.art, self.shoe, self.key = demo['src_stage'], demo['art'], demo['shoe'], (demo['key'] or ('RH-%d' % demo['model']))
            out = subprocess.run([sys.executable, '-c', _SEED % dict(backend=BACKEND, db=self.db, model=demo['model'], src=demo['src_stage'], art=demo['art'], key=(demo['key'] or ('RH-%d' % demo['model'])))],
                                 capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=120)
            if out.returncode != 0:
                raise RuntimeError('複本建通過版失敗:' + out.stderr[-600:])
            self.model, self.stage = demo['model'], int(out.stdout.strip().splitlines()[-1])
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
