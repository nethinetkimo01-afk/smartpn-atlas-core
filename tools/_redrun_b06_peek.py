# -*- coding: utf-8 -*-
"""唯讀:5140 庫 model_ie_post_actual 的建表句與索引(第 6 批第 58 條拿掉表級閂用)。用法:python tools\\_redrun_b06_peek.py"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
print(c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='model_ie_post_actual'").fetchone()[0])
for r in c.execute("SELECT name, sql FROM sqlite_master WHERE tbl_name='model_ie_post_actual' AND type<>'table'"):
    print(r)
c.close()
