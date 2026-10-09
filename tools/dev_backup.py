# -*- coding: utf-8 -*-
"""開發站「動工前手動備份」(規格 20261009開發站備份與C流水號 條10~12):檔名帶用途、本機一份 + 試寫共享一份、integrity_check = ok 才算。
用法: python tools\\dev_backup.py <用途>      例: python tools\\dev_backup.py 遷移動工前
  - 原子方式(SQLite backup API),不改原庫;
  - 共享寫不進去 ⇒ 明寫「共享備份未完成」(不當成有兩份),結束碼 3;★不把任何帳密寫進腳本:共享用的是目前這個 Windows 使用者已存的連線(Y: / 認證管理員),本腳本看不到也不碰帳密。"""
import os, sys, sqlite3, shutil, datetime, hashlib, getpass
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
purpose = sys.argv[1] if len(sys.argv) > 1 else '動工前'
SRC = os.environ.get('ATLAS_DB') or r'D:\smartpn-station\station.db'
LOC = r'D:\smartpn-station\backup\開發站動工前'
SH = r'\\172.16.1.222\ME_Storage\ME Library\IE系統備份\開發站動工前'
name = '%s_%s.db' % (datetime.datetime.now().strftime('%Y%m%d_%H%M'), purpose)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


os.makedirs(LOC, exist_ok=True)
dst = os.path.join(LOC, name)
src = sqlite3.connect('file:' + SRC.replace('\\', '/') + '?mode=ro', uri=True)
d = sqlite3.connect(dst); src.backup(d); d.execute('PRAGMA journal_mode=DELETE'); d.commit()
ic = d.execute('pragma integrity_check').fetchone()[0]
rows = sum(d.execute('select count(*) from "%s"' % t[0]).fetchone()[0] for t in d.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'").fetchall())
d.close(); src.close()
print('本機:%s  integrity=%s  總列數=%d  %d 位元組  sha256=%s' % (dst, ic, rows, os.path.getsize(dst), sha(dst)[:16]))
if ic != 'ok':
    print('★integrity_check 不是 ok,這份備份不能用'); sys.exit(1)
try:
    os.makedirs(SH, exist_ok=True)
    sd = os.path.join(SH, name)
    shutil.copy2(dst, sd)
    ok = sha(sd) == sha(dst)
    c = sqlite3.connect(sd); ic2 = c.execute('pragma integrity_check').fetchone()[0]; c.close()
    if ok and ic2 == 'ok':
        print('共享:%s  integrity=ok  雜湊與本機相同 ⇒ 共享備份完成(寫入身分:Windows 使用者 %s,用該使用者已存的連線;腳本沒有任何帳密)' % (sd, getpass.getuser()))
        sys.exit(0)
    print('★共享備份未完成:寫進去了但驗證不過(雜湊相同=%s,integrity=%s)。目前只有本機一份,不算兩份。' % (ok, ic2)); sys.exit(3)
except Exception as e:
    print('★共享備份未完成:%s: %s。目前只有本機一份,不算兩份。' % (type(e).__name__, e)); sys.exit(3)
