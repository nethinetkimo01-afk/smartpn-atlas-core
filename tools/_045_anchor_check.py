# -*- coding: utf-8 -*-
"""往來 045 第一項:兩支既有紅向(test_write_endpoint_policy_redproof「更新鍵放回 admin」、test_d_walk_fixes_redproof D-4)
改過的錨點,在現行 app.py 上過紅向框架機制層(恰好一處、替換後有變);舊錨點必須 0 處。只讀,不改任何檔。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402

a = open(os.path.join(ROOT, 'flask_backend', 'app.py'), encoding='utf-8').read()
OLD = "allowed = ('admin',) if _lock else ('manager',)"
NEW = ("    if not u or u['role'] != 'manager':\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})",
       "    if not u or u['role'] not in ('manager', 'admin'):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})")
ok = True
print('舊錨點出現次數:', a.count(OLD), '(要 0)')
ok &= a.count(OLD) == 0
try:
    b = RF.replace_once(a, NEW[0], NEW[1])
    print('新錨點:恰好 1 處、替換後有變 ⇒ 機制層過')
    print('替換後 _require_updater 放行 admin:', "u['role'] not in ('manager', 'admin')" in b)
except RF.RedInvalid as e:
    print('[X] 機制層不過:', e)
    ok = False
for f in ('test_write_endpoint_policy_redproof.py', 'test_d_walk_fixes_redproof.py'):
    t = open(os.path.join(ROOT, f), encoding='utf-8').read()
    print(f, '仍含舊錨點:', OLD in t)
    ok &= OLD not in t
print('結果:', '過' if ok else '不過')
sys.exit(0 if ok else 1)
