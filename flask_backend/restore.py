"""
Restore atlas.db from a backup file.

Usage:
  python flask_backend/restore.py --date 20260616
  python flask_backend/restore.py --file flask_backend/backup/pre_update_20260617_140000.db
  python flask_backend/restore.py --latest-pre-migrate      # 最近一次 migration 前的備份

★R12-D3 演練實得，本檔修掉的兩個缺陷（原版的行為寫在各段註解裡）：
  ① **不吃 `ATLAS_DB`**：`migrate.py`／`database.py`／`db_backup.py` 全都用
     `os.environ.get('ATLAS_DB')` 覆寫目標庫，只有本檔把路徑寫死成 `data/atlas.db`。
     後果不是「不方便」，是**還原到錯的庫**——在沙盒／演練／隔離副本上跑一次還原，
     它會把備份蓋到**正式庫路徑**上去，而畫面上印的是「Done」。
  ② **還原後零驗證**：`shutil.copy2` 不拋例外只代表**檔案複製成功**，
     不代表那份檔是一個能用的 SQLite 庫（截斷的備份照樣 copy 得過去）。
     ∴ 還原後強制驗：`PRAGMA integrity_check` ＋ 至少讀得出表 ＋ 基準列數印出來給人對。
     驗不過 → **把剛才的安全備份自動蓋回去**並以非 0 退出（fail-closed）。
"""
import argparse
import os
import shutil
import sqlite3
import sys
from datetime import datetime

if hasattr(sys.stdout, 'reconfigure'):          # R7：129 是 cp950，print 路徑一律先設好
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE   = os.path.dirname(os.path.abspath(__file__))
DB     = os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')
BACKUP = os.environ.get('ATLAS_BACKUP_DIR') or os.path.join(BASE, 'backup')

# 基準三項（R2）：還原後印出來，讓人不必開 DB 也對得了帳
BASELINE_TABLES = ('ie_process', 'ob_header', 'ie_stage', 'allocation_item')


def verify_db(path):
    """回傳 (ok, 訊息, 基準列數 dict)。**驗不過就是不過**，不猜、不放行。"""
    if not os.path.exists(path):
        return False, '還原後檔案不存在：%s' % path, {}
    if os.path.getsize(path) == 0:
        return False, '還原後檔案是 0 byte：%s' % path, {}
    try:
        conn = sqlite3.connect(path)
    except Exception as e:
        return False, '還原後開不起來：%s: %s' % (type(e).__name__, e), {}
    try:
        r = conn.execute('PRAGMA integrity_check').fetchone()
        if not r or r[0] != 'ok':
            return False, 'integrity_check 非 ok：%r' % (r[0] if r else None), {}
        tabs = {x[0] for x in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        if not tabs:
            return False, '還原後一張表都沒有（備份是空檔？）', {}
        counts = {}
        for t in BASELINE_TABLES:
            if t in tabs:
                counts[t] = conn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
        return True, 'integrity_check=ok，表數 %d' % len(tabs), counts
    except Exception as e:
        return False, '驗證途中出錯：%s: %s' % (type(e).__name__, e), {}
    finally:
        conn.close()


def _latest(prefix):
    if not os.path.isdir(BACKUP):
        return None
    c = sorted(f for f in os.listdir(BACKUP)
               if f.startswith(prefix) and f.endswith('.db'))
    return os.path.join(BACKUP, c[-1]) if c else None


def main():
    parser = argparse.ArgumentParser(description='Restore atlas.db from backup')
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument('--date', help='Date in YYYYMMDD format, e.g. 20260616')
    g.add_argument('--file', help='Exact backup file path')
    g.add_argument('--latest-pre-migrate', action='store_true',
                   help='最近一次 pre_migrate_*.db（migration 前自動備份的那份）')
    args = parser.parse_args()

    if args.date:
        src = os.path.join(BACKUP, 'atlas_%s.db' % args.date)
    elif args.latest_pre_migrate:
        src = _latest('pre_migrate_')
        if not src:
            print('[restore] ERROR: %s 內找不到任何 pre_migrate_*.db' % BACKUP)
            return 2
    else:
        src = args.file

    print('[restore] 備份目錄 : %s' % BACKUP)
    print('[restore] 還原目標 : %s' % DB)
    print('[restore] 來源     : %s' % src)

    if not os.path.exists(src):
        print('[restore] ERROR: backup not found: %s' % src)
        if os.path.isdir(BACKUP):
            available = [f for f in os.listdir(BACKUP) if f.endswith('.db')]
            if available:
                print('[restore] Available backups:')
                for f in sorted(available):
                    print('  %s' % f)
        return 2

    # 來源先驗過再動目標：拿一份壞備份去蓋掉好的現行庫，是最貴的一種「還原」
    ok, msg, _ = verify_db(src)
    if not ok:
        print('[restore] ERROR: 來源備份本身驗不過 → 不動目標庫。%s' % msg)
        return 3

    safety = None
    if os.path.exists(DB):
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')   # R13：秒解析度會撞名
        os.makedirs(BACKUP, exist_ok=True)
        safety = os.path.join(BACKUP, 'pre_restore_%s.db' % stamp)
        shutil.copy2(DB, safety)
        print('[restore] 現行庫已存到: %s' % safety)

    # WAL/SHM 一起處理：只蓋主檔會讓舊的 -wal 把還原的內容再蓋回去
    for suf in ('-wal', '-shm'):
        p = DB + suf
        if os.path.exists(p):
            os.remove(p)
    os.makedirs(os.path.dirname(DB) or '.', exist_ok=True)
    shutil.copy2(src, DB)

    ok, msg, counts = verify_db(DB)
    if not ok:
        print('[restore] ERROR: 還原後驗證不過 → %s' % msg)
        if safety and os.path.exists(safety):
            shutil.copy2(safety, DB)
            print('[restore] 已自動把還原前的庫蓋回去: %s' % safety)
        return 4

    print('[restore] 還原後驗證: %s' % msg)
    for t in BASELINE_TABLES:
        if t in counts:
            print('[restore]   %-16s %d 列' % (t, counts[t]))
    print('[restore] Done. Restart Flask to apply.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
