# -*- coding: utf-8 -*-
"""_a82_mksub.py — 造 A8-2 實驗基材（隔離複本，**絕不碰 recon 本尊**）。

**為什麼要這一步（不是為了讓它變綠）**：要拿「比對器會不會抓到灌錯」做對照實驗，
必須先有一個**比對器本來就綠**的基材；否則「灌錯後變紅」證不出因果（本來就紅）。
本機沒有 `me129_sandbox.db`（機器差異，見 MACHINES.md 回寫），故以 recon 複本造基材。

兩件事，都走**產品自己的路徑**，不手改 schema：
  ① `database.init_db()` —— app 開機時本來就會跑的 schema 自癒。recon 複本建立於
     `interlock_cut` 欄加入之前，缺它會讓 `get_ie_cell_data` 整支回 `ok:False`
     （實得 error = `no such column: interlock_cut`；此即 STATUS 已記的 BUG-0：
     該欄以 ad-hoc ALTER 加入而**未收進 MIGRATIONS**）。
  ② `UPDATE ie_stage SET is_approved=1` —— `get_ie_sum` 只讀已核可版本；recon 複本
     140 個 stage 一個都沒核可。沿用 A1 取數改接批的同一手法。

用法：python _a82_mksub.py <來源複本> <輸出基材>
"""
import io
import os
import shutil
import sqlite3
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

src, dst = sys.argv[1], sys.argv[2]
assert os.path.abspath(src) != os.path.abspath(dst), '來源與目的不可同一檔'
assert 'real_db_for_recon' not in os.path.abspath(dst), '★拒絕寫進 recon 目錄（本尊禁寫）'
shutil.copyfile(src, dst)
for suf in ('-shm', '-wal'):
    try:
        os.remove(dst + suf)
    except OSError:
        pass


def cols(path, table):
    c = sqlite3.connect(path)
    r = [x[1] for x in c.execute('PRAGMA table_info(%s)' % table)]
    c.close()
    return r


print('① schema 自癒前：ie_process 有 interlock_cut =', 'interlock_cut' in cols(dst, 'ie_process'))

os.environ['ATLAS_DB'] = dst
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import database as db          # noqa: E402

db.init_db()
print('① schema 自癒後：ie_process 有 interlock_cut =', 'interlock_cut' in cols(dst, 'ie_process'))

c = sqlite3.connect(dst)
c.row_factory = sqlite3.Row
before = c.execute('SELECT COUNT(*) n, SUM(COALESCE(is_approved,0)) a FROM ie_stage').fetchone()
print('② 核可前：ie_stage %d 列，已核可 %s 列' % (before['n'], before['a']))
c.execute('UPDATE ie_stage SET is_approved=1')
c.commit()
after = c.execute('SELECT COUNT(*) n, SUM(COALESCE(is_approved,0)) a FROM ie_stage').fetchone()
print('② 核可後：ie_stage %d 列，已核可 %s 列' % (after['n'], after['a']))
assert after['n'] == before['n'], '列數不可變（只改旗標，不新增不刪除）'
print('ie_process 列數（不可變）=', c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0])
c.close()
print('基材已產出 =', dst)
