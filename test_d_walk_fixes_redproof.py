# -*- coding: utf-8 -*-
"""紅向實證:把每個修正【改回舊行為】(在複本上,不動工作樹),test_d_walk_fixes.py 對應項必翻紅;
且只有該缺陷的項翻紅(互斥),其餘仍綠 —— 證明斷言不是「調成永遠綠燈」。
  python test_d_walk_fixes_redproof.py"""
import os, re, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')

def rd(p): return open(p, encoding='utf-8').read()
def wr(p, s): open(p, 'w', encoding='utf-8', newline='').write(s)

def sub(s, old, new):
    assert s.count(old) == 1, (old[:60], s.count(old))
    return s.replace(old, new)

def m_d1(a, d, ie, mo):
    return sub(a, "model_name = hd.get('model_name') or 'model'", "model_name = result['model_name'] or 'model'"), d, ie, mo
def m_d2(a, d, ie, mo):
    return sub(a, "        return jsonify(r), code\n    return jsonify(r)", "        return jsonify(r)\n    return jsonify(r)"), d, ie, mo
def m_d3(a, d, ie, mo):
    return sub(a, "    # ★D-3(2026-10-14 中樞裁):原 C-644", "    elif _ie_submitted_only():\n        _sb = _model_submitted_stage(model_id)\n        if _sb is not None:\n            if _sid and int(_sid) != int(_sb):\n                return jsonify({'ok': False, 'error': '主管只看得到送審的那一版'}), 403\n            _sid = _sb\n    # ★D-3(2026-10-14 中樞裁):原 C-644"), d, ie, mo
def m_d4(a, d, ie, mo):
    a = sub(a, "u['role'] not in ('manager',):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})", "u['role'] not in ('manager', 'admin'):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})")
    ie = sub(ie, "if(!ME || ME.role!=='manager') return;   // D-4", "if(!ME || (ME.role!=='manager' && ME.role!=='admin')) return;   // D-4")
    return a, d, ie, mo
def m_d5(a, d, ie, mo):
    a = sub(a, "    if not u or u['role'] != 'manager':\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以做這件事'})", "    if not u or u['role'] not in ('admin', 'manager'):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以做這件事'})")
    a = sub(a, "if not u or u['role'] not in ('manager', 'data_entry'):", "if not u or u['role'] not in ('admin', 'manager', 'data_entry'):")
    ie = sub(ie, "CAN_MODEL_WRITE = ()=>ME.role==='manager'", "CAN_MODEL_WRITE = ()=>['admin','manager'].includes(ME.role)")
    return a, d, ie, mo
def m_d9(a, d, ie, mo):
    d = sub(d, "        for _rid in _rids:\n            conn.execute('DELETE FROM model_ie_row_actual WHERE row_id=?', (_rid,))\n            conn.execute('DELETE FROM model_ie_post_actual WHERE row_id=?', (_rid,))\n", "")
    return a, d, ie, mo

CASES = [('D-1', m_d1), ('D-2', m_d2), ('D-3', m_d3), ('D-4', m_d4), ('D-5', m_d5), ('D-9', m_d9)]
bad = 0
for tag, fn in CASES:
    tmp = tempfile.mkdtemp(prefix='dred_')
    fb = os.path.join(tmp, 'flask_backend')
    shutil.copytree(FB, fb, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups'))
    for h in ('ie_list.html', 'models.html'):
        shutil.copy2(os.path.join(ROOT, h), tmp)
    a, d, ie, mo = fn(rd(os.path.join(fb, 'app.py')), rd(os.path.join(fb, 'database.py')), rd(os.path.join(tmp, 'ie_list.html')), rd(os.path.join(tmp, 'models.html')))
    wr(os.path.join(fb, 'app.py'), a); wr(os.path.join(fb, 'database.py'), d); wr(os.path.join(tmp, 'ie_list.html'), ie); wr(os.path.join(tmp, 'models.html'), mo)
    env = dict(os.environ, ATLAS_FB_DIR=fb, ATLAS_HTML_DIR=tmp, PYTHONIOENCODING='utf-8')
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'test_d_walk_fixes.py')], env=env, capture_output=True, encoding='utf-8', errors='replace', cwd=ROOT)
    reds = [l for l in r.stdout.splitlines() if l.startswith('✗')]
    if '共 ' not in r.stdout:   # 沒跑到結尾 = 腳本中斷,不能算「翻紅」
        print('  (腳本中斷)', (r.stderr.strip().splitlines() or ['?'])[-1][:200]); reds = ['✗ 腳本中斷 其他']
    mine = [l for l in reds if (tag in l)]
    other = [l for l in reds if tag not in l]
    ok = bool(mine) and not other
    bad += (not ok)
    print('%s 改回舊行為 → 翻紅 %d 項(%s) / 其他項紅 %d  %s' % (tag, len(mine), '; '.join(l[2:40] for l in mine[:2]), len(other), '✓ 紅向成立' if ok else '✗ 紅向不成立 ' + str(other[:3])))
    shutil.rmtree(tmp, ignore_errors=True)
print('紅向不成立 %d 項' % bad)
sys.exit(1 if bad else 0)
