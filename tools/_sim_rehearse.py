# -*- coding: utf-8 -*-
"""在 5140 庫的【複本】+ 臨時站上,把 sim_data.py 的 seed → 驗 → clean 整套跑一遍:清完庫要跟放之前逐列一樣。"""
import os, shutil, sqlite3, subprocess, sys, tempfile, time, socket, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__)); FB = os.path.normpath(os.path.join(HERE, '..', 'flask_backend'))
tmp = tempfile.mkdtemp(prefix='simreh_')
db = os.path.join(tmp, 'copy.db')
s = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True); d = sqlite3.connect(db); s.backup(d); d.close(); s.close()
sock = socket.socket(); sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]; sock.close()
env = dict(os.environ, ATLAS_DB=db, ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'), ATLAS_BACKUP_SHARE=r'\127.0.0.1\no_such_share_xyz\x', PYTHONIOENCODING='utf-8')
code = "import sys; sys.path.insert(0, %r); from app import app; from waitress import serve; serve(app, host='127.0.0.1', port=%d, threads=4)" % (FB, port)
srv = subprocess.Popen([sys.executable, '-c', code], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(60):
        try:
            urllib.request.urlopen('http://127.0.0.1:%d/login' % port, timeout=2); break
        except Exception:
            time.sleep(0.5)
    senv = dict(env, SIM_BASE='http://127.0.0.1:%d' % port, SIM_DB=db, SIM_OUTDIR=os.path.join(tmp, 'out'))
    sys.path.insert(0, HERE)
    snap0 = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0,%r); import os; import sim_data as s; import json; print(json.dumps({t:v['rows'] for t,v in s.snapshot().items()}, sort_keys=True))" % HERE], env=senv, capture_output=True, text=True, encoding='utf-8')
    for mode in ('seed', 'status', 'clean', 'status'):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'sim_data.py'), mode], env=senv, capture_output=True, text=True, encoding='utf-8', errors='replace')
        print('=== %s (rc=%s) ===' % (mode, r.returncode)); print(r.stdout[-3500:]); print(r.stderr[-800:])
        if r.returncode:
            break
    snap1 = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0,%r); import sim_data as s; import json; print(json.dumps({t:v['rows'] for t,v in s.snapshot().items()}, sort_keys=True))" % HERE], env=senv, capture_output=True, text=True, encoding='utf-8')
    a, b = json.loads(snap0.stdout), json.loads(snap1.stdout)
    diffs = [t for t in set(a) | set(b) if a.get(t) != b.get(t)]
    print('清完之後與放之前逐列比對:有差異的表 =', diffs or '無(逐列相同)')
    if diffs:
        for t in diffs[:5]:
            ka, kb = a.get(t, {}), b.get(t, {})
            print('  ', t, '放前', len(ka), '清後', len(kb), '| 差異 rowid:', [k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k)][:8])
finally:
    srv.kill()
    shutil.rmtree(tmp, ignore_errors=True)
