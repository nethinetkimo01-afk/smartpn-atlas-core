#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bootstrap_backup.py — ME129 首按更新前的一鍵安全網（第5批補項②）。

★為什麼要有這支：
  ME129 現行程式跑的是**舊 /pull**（無自動備份、不 migrate）。第一次按更新走的是舊鏈，
  新安全鏈（update_release：先備份、驗份、失敗即還原）要等更新過一次、程式碼含新鏈之後
  才生效。也就是說「首按」剛好落在還沒有安全網的那一刻。
  這支就是補那一刻：**首按之前，先手動備份 DB 並當場驗證備份可開可讀**，
  萬一首按出事，至少有一份驗證過的備份可以還原。

做什麼（只讀 DB + 寫一份備份，絕不改現場 DB）：
  1. 找到現場 DB（ATLAS_DB 或預設 data/atlas.db）
  2. 帶時間戳複製到 flask_backend/backup/pre_firstpress_<stamp>.db
  3. 立刻 verify_db_readable（開連線 + sqlite_master + integrity_check）——驗不過即大聲報錯

用法（首按前，在 ME129 上跑一次）：
  python flask_backend/bootstrap_backup.py
  退出碼 0 = 備份成功且驗證通過（可以安心首按）；非 0 = 別按，先查 DB。
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    import datetime
    import database as db
    import update_release as U

    db_path = db.DB_PATH
    print('=' * 60)
    print('bootstrap_backup — 首按更新前一鍵備份 + 驗份')
    print('=' * 60)
    if not os.path.isfile(db_path):
        print(f'❌ 找不到現場 DB：{db_path}')
        print('   （ATLAS_DB 沒設對，或這台還沒建過庫）→ 先別按更新。')
        return 2
    print(f'現場 DB：{db_path}（{os.path.getsize(db_path) / 1024 / 1024:.1f} MB）')

    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_dir = os.path.join(BASE, 'backup')
    try:
        bpath = U.timestamped_backup(db_path, backup_dir, 'firstpress_' + stamp)
    except Exception as e:
        print(f'❌ 備份失敗：{e} → 先別按更新。')
        return 2
    print(f'✅ 已備份：{bpath}')

    vok, vdetail = U.verify_db_readable(bpath)
    if not vok:
        print(f'❌ 備份驗證失敗（{vdetail}）→ 這份備份不可靠，先別按更新、先查 DB。')
        return 3
    print(f'✅ 備份驗證通過：{vdetail}')
    print()
    print('可以安心首按更新。若首按出事，用這份備份還原：')
    print(f'   python flask_backend\\restore.py --file "{bpath}"')
    return 0


if __name__ == '__main__':
    sys.exit(main())
