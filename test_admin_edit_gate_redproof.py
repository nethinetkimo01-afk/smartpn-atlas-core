# -*- coding: utf-8 -*-
"""紅向:把 admin 放回編輯閘(三處各自),test_admin_edit_gate.py 必翻紅;每處只動一個地方。"""
import os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__)); FB = os.path.join(ROOT, 'flask_backend')
def sub(s, o, n):
    assert s.count(o) == 1, o[:50]; return s.replace(o, n)
M = {
 '_can_edit_ie 放回 admin': lambda a: sub(a, "    if u['role'] == 'admin':\n        return False, (jsonify({'ok': False, 'error': 'admin 只能看,不能編輯 IE 工序資料'}), 403)", "    if u['role'] == 'admin':\n        return True, None"),
 '單元雙層閘放回「admin 一律 True」': lambda a: sub(sub(a, "if not _unit_allowed_edit('ie_edit', ok):", "if not _unit_allowed('ie_edit', ok):"), "if not _unit_allowed_edit('import', ok):", "if not _unit_allowed('import', ok):"),
 'can_edit 旗標放回 admin': lambda a: sub(a, "        u.get('role') == 'data_entry'      # 2026-10-14:admin 不可編輯(權限總表第 20 列)\n        and db.user_is_assigned_model(model_id, u.get('id')))", "        u.get('role') in ('admin', 'data_entry')\n        and (u.get('role') != 'data_entry' or db.user_is_assigned_model(model_id, u.get('id'))))"),
}
bad = 0
for tag, fn in M.items():
    tmp = tempfile.mkdtemp(prefix='agred_'); fb = os.path.join(tmp, 'flask_backend')
    shutil.copytree(FB, fb, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups'))
    p = os.path.join(fb, 'app.py'); a = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8', newline='').write(fn(a))
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'test_admin_edit_gate.py')], env=dict(os.environ, ATLAS_FB_DIR=fb, PYTHONIOENCODING='utf-8'), capture_output=True, encoding='utf-8', errors='replace', cwd=ROOT)
    reds = [l for l in r.stdout.splitlines() if l.startswith('✗')]
    ok = bool(reds) and '共 ' in r.stdout
    bad += (not ok)
    print('%s → 翻紅 %d 項(%s) %s' % (tag, len(reds), '; '.join(l[2:34] for l in reds[:3]), '✓ 紅向成立' if ok else '✗ 不成立'))
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if bad else 0)
