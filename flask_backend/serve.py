#!/usr/bin/env python3
"""
Production launcher — serves the Flask app via waitress (multi-threaded WSGI).

Why: 壓測 (test_output/ie_stress_test_real.md) 證明 app.run()（Werkzeug 開發
伺服器）在 20 並發下把重型細表讀取排隊序列化，p95 達 ~10.7 秒。waitress 多線程
同時服務多個請求，p95 可降回接近單線程量級。SQLite 本身無問題（無 locked）。

不改 app.py：直接 import 既有 app 物件。app.py 的 if __name__=='__main__' 仍保留
app.run() 當開發後備。

啟動方式（取代 python app.py）：
    python flask_backend/serve.py
"""
import os
import sys

# ★開機自動收尾(規格 20261009 更新流程驗收與逾時):在載入 app / database【之前】先看「更新進行中」標記。
#   標記還在、更新行程已不在 ⇒ 上次更新死在半路(停電/當機/被殺)⇒ 先自動回滾,再往下起服務。
#   放在最前面,是因為回滾會把程式檔換回舊版;之後才 import 的模組讀到的就是回滾後的檔。
#   ★不依賴看門狗、不依賴更新行程記得回滾:5140 沒有看門狗,129 也不把復原責任丟給它。
_BE = os.path.dirname(os.path.abspath(__file__))
try:
    sys.path.insert(0, _BE)
    import update_common as _uc
    _uc.standby_stop(int(os.environ.get('ATLAS_PORT', '5000')))        # 備援頁(更新失敗時留下的)先讓出埠
    _r = _uc.recover_if_unfinished(print)
    if _r:
        print('開機收尾結果:%s' % _r)
except Exception as _e:                      # 收尾本身出錯不得讓服務起不來(標記還在,下次啟動會再試)
    print('開機收尾出錯(不影響起服務):%s: %s' % (type(_e).__name__, _e))

# F2/F3(PF-PACK-13):用【本檔旁邊】的 version_info.py 絕對路徑載入,蓋掉 PYTHONPATH／
# sitecustomize 預先塞進 sys.modules 的外來模組;並 bind_runtime 釘死 compute 樹。
def _pin_version_info(be_dir):
    import importlib.util
    path = os.path.join(be_dir, 'version_info.py')
    if not os.path.isfile(path):
        raise RuntimeError('version_info.py missing next to serve.py: %s' % path)
    spec = importlib.util.spec_from_file_location('version_info', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules['version_info'] = mod
    spec.loader.exec_module(mod)
    if hasattr(mod, 'bind_runtime'):
        mod.bind_runtime(be_dir=be_dir)
    return mod

_pin_version_info(_BE)

import database as db
import db_identity
import release_gate
from app import app

PORT    = int(os.environ.get('ATLAS_PORT', '5000'))
THREADS = int(os.environ.get('ATLAS_THREADS', '8'))

if __name__ == '__main__':
    db.init_db()  # 與 app.py __main__ 一致：啟動前確保 schema/migration/seed

    # ── 開機守門（坑2-1）───────────────────────────────────────────────────────
    # ★為什麼這段要在這裡，而不是只在 app.py：
    #   app.py 的 __main__ 早就有 schema 守門，但 **serve.py 一道都沒有**——
    #   而 start.bat／現場跑的正是 serve.py（waitress），app.py __main__ 只是開發後備。
    #   結果：有守門的是開發路徑，生產路徑裸奔。實測（2026-07-16）把 8,295 列的樣本庫
    #   餵給 serve.py，它照常印出 starting on http://0.0.0.0:5000，頁面照開、數字全是樣本的。
    #   守門必須守在真正會被執行的那條路上，否則它只是一段註解。
    #
    # 兩道分工：
    #   schema   guard — 程式與 DB schema 配不配（新程式配舊 DB → 白畫面）
    #   identity guard — 這份 DB 是不是它該是的那份（樣本庫頂替 → 安靜給錯數字）
    # 任一不過 → exit 3。寧可起不來且講清楚原因，也不要安靜地服務錯的資料。
    # SKIP_SCHEMA_GUARD=1 供閘門/測試在刻意製造的破庫上跑，正式現場不設此變數。
    if not os.environ.get('SKIP_SCHEMA_GUARD'):
        if not release_gate.guard_or_die(db.DB_PATH):
            sys.exit(3)
        if not db_identity.guard_or_die(db.DB_PATH):
            sys.exit(3)

    print(f'Atlas Data System (waitress, threads={THREADS}) starting on http://0.0.0.0:{PORT}')
    from waitress import serve
    serve(app, host='0.0.0.0', port=PORT, threads=THREADS)
