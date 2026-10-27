# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 17 批 第 166 條 §8-4-7c V8 對照組:拿舊名 s7ed / s7mgr / s7adm 登入 ⇒ 登不進去。
Flask test_client(不起服務)+ HEAD 樹複本 + station.db 線上複本(sqlite backup,只讀來源)。
--keep s7mgr:紅向欄 V8 那一案【沙盒留著 s7mgr 那一列】⇒ 在沙盒庫用產品自己的 create_user 建回 s7mgr(密碼隨機、不落檔)後再登。
輸出 json:{'8-4-7c V8': {名: {'http', 'ok'}}, ...},格式與 acc_032_recheck_b04_http 那一格相同(acc_032_recheck_b04.seg13 原樣讀)。
用法:python tools\\redrun_b17_http.py --out <json> [--keep s7mgr]
"""
import argparse
import hashlib
import io
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = r'D:\smartpn-station\station.db'
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b17', 'http')


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--keep')
    a = ap.parse_args()
    s0 = sha(LIVE)
    tag = a.keep or 'base'
    os.makedirs(BOX, exist_ok=True)
    head = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
    t = os.path.join(BOX, 'tree_%s_%s' % (tag, head))
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = t + '.tar'
        subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT, check=True)
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    sbx = os.path.join(BOX, 'v8_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    src = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    dst = sqlite3.connect(sbx)
    src.backup(dst)
    dst.close()
    src.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1', 'ATLAS_BACKUP_DIR': os.path.join(BOX, 'bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'share')})
    os.environ.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(BOX, d), exist_ok=True)
    sys.path.insert(0, os.path.join(t, 'flask_backend'))
    sys.path.insert(0, t)
    import database as db
    assert os.path.abspath(db.DB_PATH).lower() == os.path.abspath(sbx).lower(), '沙盒閂沒關上:%s' % db.DB_PATH
    out = {'head': head, 'tree': t, 'keep': a.keep}
    pw = {}
    if a.keep:
        p = 'b17-' + secrets.token_hex(6)
        r = db.create_user(a.keep, a.keep, 'manager', p)
        out['建回那一列'] = {'ok': r.get('ok'), 'error': r.get('error')}
        pw[a.keep] = p
    c = sqlite3.connect(sbx)
    out['沙盒庫 sys_users 舊名列'] = c.execute("SELECT username, role FROM sys_users WHERE username IN ('s7ed','s7mgr','s7adm')").fetchall()
    c.close()
    from app import app
    app.config['TESTING'] = True
    v8 = {}
    for nm in ('s7ed', 's7mgr', 's7adm'):
        cl = app.test_client()
        r = cl.post('/api/login', json={'username': nm, 'password': pw.get(nm, 'b17-not-the-password')})
        j = r.get_json(silent=True) or {}
        v8[nm] = {'http': r.status_code, 'ok': bool(j.get('ok'))}
    out['8-4-7c V8'] = v8
    out['真庫 sha256 不變'] = sha(LIVE) == s0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s;V8 %s;真庫不變 %s' % (a.out, v8, out['真庫 sha256 不變']))
    return 0 if out['真庫 sha256 不變'] else 1


if __name__ == '__main__':
    sys.exit(main())
