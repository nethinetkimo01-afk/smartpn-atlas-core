# -*- coding: utf-8 -*-
"""紅向:把個別端點的閘改回舊行為(在複本上),test_write_endpoint_policy.py 必翻紅且指名該端點;畫面入口改回舊判斷也要翻紅。"""
import glob, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
def sub(s, o, n):
    assert s.count(o) == 1, o[:60]; return s.replace(o, n)
def fn_swap(s, fn, old, new):
    i = s.index('def %s(' % fn); j = s.index(old, i); assert j - i < 6000
    return s[:j] + new + s[j + len(old):]
CASES = [
 ('ds04_add_order 放回 admin', 'flask_backend/app.py', lambda s: fn_swap(s, 'ds04_add_order', '_require_manager_only()', '_require_manager()'), 'ds04_add_order'),
 ('save_ob 放回 editplus(admin/manager 可)', 'flask_backend/app.py', lambda s: fn_swap(s, 'save_ob', '_require_ie_editor()', '_require_editplus()'), 'save_ob'),
 ('ie_cell_approve 放回 admin', 'flask_backend/app.py', lambda s: fn_swap(s, 'ie_cell_approve', '_require_manager_only()', '_require_manager()'), 'ie_cell_approve'),
 ('add_art(ds03) 放回 editplus', 'flask_backend/app.py', lambda s: fn_swap(s, 'add_art', '_require_art_adder()', '_require_editplus()'), 'add_art'),
 ('alloc_prefill 解封(放回 admin)', 'flask_backend/app.py', lambda s: fn_swap(s, 'alloc_prefill', 'return _closed_endpoint()', 'pass'), 'alloc_prefill'),
 ('recalc_cutting_apply 解封(放回 admin)', 'flask_backend/app.py', lambda s: fn_swap(s, 'recalc_cutting_apply_api', 'return _closed_endpoint()', 'pass'), 'recalc_cutting_apply_api'),
 ('更新鍵放回 admin', 'flask_backend/app.py', lambda s: sub(s, "allowed = ('admin',) if _lock else ('manager',)", "allowed = ('admin',) if _lock else ('manager', 'admin')"), '_probe_update_status'),
 ('ds04.html 寫入鈕放回 manage 群組(admin 看得到)', 'ds04.html', lambda s: sub(s, "write:{drop:['#btn-ver-create'", "manage:{drop:['#btn-ver-create'"), None),
 ('ie_detail 新增 ART 放回 canEdit', 'ie_detail.html', lambda s: sub(s, "if(AtlasRoleUI.canArtAdd()){", "if(AtlasRoleUI.canEdit()){"), None),
]
bad = 0
for tag, rel, fn, who in CASES:
    if os.environ.get('REDPROOF_ONLY') and os.environ['REDPROOF_ONLY'] not in tag:
        continue
    tmp = tempfile.mkdtemp(prefix='wpred_')
    shutil.copytree(os.path.join(ROOT, 'flask_backend'), os.path.join(tmp, 'flask_backend'), ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups', 'tests'))
    os.makedirs(os.path.join(tmp, 'tools'))
    shutil.copy2(os.path.join(ROOT, 'tools', 'scan_write_endpoints.py'), os.path.join(tmp, 'tools'))
    shutil.copy2(os.path.join(ROOT, 'test_write_endpoint_policy.py'), tmp)
    for f in glob.glob(os.path.join(ROOT, '*.html')) + glob.glob(os.path.join(ROOT, '*.js')):
        shutil.copy2(f, tmp)
    p = os.path.join(tmp, rel); s = open(p, encoding='utf-8').read()
    open(p, 'w', encoding='utf-8', newline='').write(fn(s))
    r = subprocess.run([sys.executable, os.path.join(tmp, 'test_write_endpoint_policy.py')], capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'), cwd=tmp)
    reds = [l for l in r.stdout.splitlines() if l.startswith('✗')]
    ok = bool(reds) and '共 ' in r.stdout and (who is None or any(who in l for l in reds))
    bad += (not ok)
    print('%s → 翻紅 %d 項 %s' % (tag, len(reds), '✓ 紅向成立' if ok else '✗ 不成立 ' + str(reds[:2])[:200]))
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if bad else 0)
