# -*- coding: utf-8 -*-
"""放模擬資料之前:整庫備份(本機 + 共享各一份),印出路徑、大小、sha256、完整性檢查。
來源 = 5140 常駐站的庫(唯讀開啟,用 sqlite 的 backup API 取一致快照;不停站、不寫來源)。"""
import hashlib
import os
import shutil
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
SRC = r'D:\smartpn-station\station.db'
LOCAL = r'D:\smartpn-station\backup\模擬資料前_20261008'
SHARE = r'\\172.16.1.222\ME_Storage\ME Library\IE系統備份\模擬資料前_20261008'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


os.makedirs(LOCAL, exist_ok=True)
dst = os.path.join(LOCAL, 'station.db')
if os.path.exists(dst):
    sys.exit('備份檔已存在,不覆蓋:' + dst)
s = sqlite3.connect('file:%s?mode=ro' % SRC.replace('\\', '/'), uri=True)
d = sqlite3.connect(dst)
s.backup(d)
chk = d.execute('PRAGMA integrity_check').fetchone()[0]
n_tables = d.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='table'").fetchone()[0]
n_models = d.execute('SELECT COUNT(*) FROM model').fetchone()[0]
d.close()
s.close()
print('本機備份:', dst)
print('  大小 %d bytes (%.2f MB);完整性檢查 %s;%d 張表、%d 個 Model;sha256 %s' % (os.path.getsize(dst), os.path.getsize(dst) / 1048576, chk, n_tables, n_models, sha(dst)))
assert chk == 'ok'
os.makedirs(SHARE, exist_ok=True)
sdst = os.path.join(SHARE, 'station.db')
shutil.copy2(dst, sdst)
print('共享備份:', sdst)
print('  大小 %d bytes (%.2f MB);sha256 %s;與本機相同:%s' % (os.path.getsize(sdst), os.path.getsize(sdst) / 1048576, sha(sdst), sha(sdst) == sha(dst)))
assert sha(sdst) == sha(dst)
