#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
serve_sandbox_layout.py — 隔離沙盒 server（USER-SIM／版面／CRUD 測試的前置）

**為什麼補這支（2026-07-28）**：`test_layout_allocation.py`／`test_model_crud_chain.py`／
`test_sum_c2b_strict.py` 的檔頭都寫「環境（隔離）：serve_sandbox_layout.py → 127.0.0.1:5401」，
但這支檔案**從未進過 git**（`git log --all --diff-filter=A -- "*serve_sandbox*"` 0 命中）——
當時是臨時腳本，跑完就沒了。後果：**乾淨 clone 上那三支測試一律 CONNECTION_REFUSED**，
而錯誤訊息長得像「功能壞了」。這正是 D-42「其中一份必然先腐爛，而讀的人不知道它爛了」的形狀。
→ 補進 repo，讓驗收可複跑。

用法：
    python serve_sandbox_layout.py                 # 預設 5401
    ATLAS_PORT=5511 python serve_sandbox_layout.py # SUM 嚴格測用

安全（三紅線）：
  - 來源庫在 **repo 外**（D:\\smartpn-secrets\\sandbox\\me129_sandbox.db），**永不進 git**。
  - 每次啟動**複製成拋棄式複本**再服務 → 原始沙盒庫唯讀、不被測試改到。
  - 複本烙印 kind=test；**絕不碰 port 5000（本尊）／正式庫／真 129**。
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "flask_backend")

PORT = int(os.environ.get("ATLAS_PORT", "5401"))
SRC = os.environ.get("SANDBOX_SRC", r"D:\smartpn-secrets\sandbox\me129_sandbox.db")
# 複本檔名帶 port：5401 與 5511 可並存互不干擾
DST = os.environ.get("SANDBOX_DST",
                     os.path.join(tempfile.gettempdir(), "layout_sandbox_%d.db" % PORT))
FRESH = os.environ.get("SANDBOX_FRESH", "1") != "0"


def main():
    if not os.path.isfile(SRC):
        sys.stderr.write(
            "ERROR: 找不到真形狀沙盒庫：%s\n"
            "  它在 repo 外（機密資產）。本機台帳：D:\\smartpn-secrets\\sandbox\\\n"
            "  沒有它就不能跑真形狀 USER-SIM——**不要改用空庫頂替**（空庫會綠得很好看）。\n" % SRC)
        return 2

    if FRESH or not os.path.isfile(DST):
        if os.path.isfile(DST):
            os.remove(DST)
        shutil.copy2(SRC, DST)
        made = "重新複製"
    else:
        made = "沿用既有複本（SANDBOX_FRESH=0）"

    src_mb = os.path.getsize(SRC) / 1024.0 / 1024.0
    dst_mb = os.path.getsize(DST) / 1024.0 / 1024.0

    # ★ 必須在 import database/app 之前設定（database.py 在 import 期就讀 ATLAS_DB）
    os.environ["ATLAS_DB"] = DST
    os.environ["ATLAS_DB_KIND"] = "test"
    os.environ.setdefault("ATLAS_ENV", "test")

    sys.path.insert(0, BACKEND)
    import db_identity                      # noqa: E402
    import database as db                   # noqa: E402
    from app import app                     # noqa: E402

    # 烙印為 test：開機守門要求身分相符，否則會擋（那是正確行為）
    ident = db_identity.read_identity_path(DST) if hasattr(db_identity, "read_identity_path") else None
    ok, msg = db_identity.brand(DST, "test", force=True)
    print("[SANDBOX] 烙印 kind=test → %s %s" % (ok, msg))

    # ★ 必須先跑 MIGRATIONS 再 init_db。
    #   實得 2026-07-28：init_db() **只對全新 DB** 在最後套 MIGRATIONS（見 database.py 該處註解），
    #   而沙盒複本是**既有庫** → 少了這一步，複本停在 M024，M025（per_hour_output）根本不存在，
    #   而 server 照樣起得來、頁面照樣打得開。**驗收會在過期 schema 上全綠**——
    #   這正是「綠燈不等於證據」的形狀（坑#2）。129 現場走的是 migrate 升級路徑，沙盒必須一致。
    import migrate as mg                   # noqa: E402
    import sqlite3                          # noqa: E402
    _c = sqlite3.connect(DST)
    try:
        _before = set(r[0] for r in _c.execute(
            "SELECT id FROM schema_migrations").fetchall()) if _c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone() else set()
        mg.apply_all(_c, verbose=False)
        _c.commit()
        _after = set(r[0] for r in _c.execute("SELECT id FROM schema_migrations").fetchall())
    finally:
        _c.close()
    print("[SANDBOX] MIGRATIONS：既有 %d 支 → 本次補套 %d 支 %s；最終最高 = %s"
          % (len(_before), len(_after - _before), sorted(_after - _before) or "(無)",
             max(_after) if _after else "(無)"))

    db.init_db()

    print("[SANDBOX] %s：%s (%.1f MB) → %s (%.1f MB)" % (made, SRC, src_mb, DST, dst_mb))
    print("[SANDBOX] env=test  kind=test  port=%d" % PORT)
    print("[SANDBOX] ★ 未碰 port 5000（本尊）／正式庫／真 129")
    print("[SANDBOX] http://127.0.0.1:%d" % PORT)
    sys.stdout.flush()

    from waitress import serve
    serve(app, host="127.0.0.1", port=PORT,
          threads=int(os.environ.get("ATLAS_THREADS", "8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
