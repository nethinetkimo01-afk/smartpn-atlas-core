# -*- coding: utf-8 -*-
"""紅向實證:把每個修正【改回舊行為】(在複本上,不動工作樹),test_d_walk_fixes.py 對應項必翻紅;
且只有該缺陷的項翻紅(互斥),其餘仍綠 —— 證明斷言不是「調成永遠綠燈」。
紅向框架(工單 20261017 第十六項第 1 件):破壞走 RF.replace_once;先跑沒破壞的複本取正向觀測值,
每個紅向綁定「該缺陷自己的項」用 RF.judge 判;互斥(其他項不得紅)另外檢查。
  python test_d_walk_fixes_redproof.py"""
import os, re, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')

def rd(p): return open(p, encoding='utf-8').read()
def wr(p, s): open(p, 'w', encoding='utf-8', newline='').write(s)

sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402
import json  # noqa: E402


def sub(s, old, new):   # 紅向框架機制層:錨點恰好一處、換了要變,否則丟 RF.RedInvalid
    return RF.replace_once(s, old, new)

def m_d1(a, d, ie, mo):
    return sub(a, "model_name = hd.get('model_name') or 'model'", "model_name = result['model_name'] or 'model'"), d, ie, mo
def m_d2(a, d, ie, mo):
    return sub(a, "        return jsonify(r), code\n    return jsonify(r)", "        return jsonify(r)\n    return jsonify(r)"), d, ie, mo
def m_d3(a, d, ie, mo):
    return sub(a, "    # ★D-3(2026-10-14 中樞裁):原 C-644", "    elif _ie_submitted_only():\n        _sb = _model_submitted_stage(model_id)\n        if _sb is not None:\n            if _sid and int(_sid) != int(_sb):\n                return jsonify({'ok': False, 'error': '主管只看得到送審的那一版'}), 403\n            _sid = _sb\n    # ★D-3(2026-10-14 中樞裁):原 C-644"), d, ie, mo
def m_d4(a, d, ie, mo):
    # ★AF 修(2026-10-17):閘已從 inline `u['role'] not in ('manager',)` 收進 `_require_updater()`
    #   (權限總表第 31 列;規格條 16 現場鎖),舊錨點 0 次;改回舊行為 = 平時白名單放回 admin。
    # ★往來 045 第一項:field_lock 分支拿掉後,錨點改到新的那一行(破壞意思不變)
    a = sub(a, "    if not u or u['role'] != 'manager':\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})",
            "    if not u or u['role'] not in ('manager', 'admin'):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})")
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


def run_child(fn):
    """fn=None → 正向(沒破壞的複本)。回 (rows, mech_error, 中斷訊息)。"""
    tmp = tempfile.mkdtemp(prefix='dred_')
    try:
        fb = os.path.join(tmp, 'flask_backend')
        shutil.copytree(FB, fb, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups'))
        for h in ('ie_list.html', 'models.html'):
            shutil.copy2(os.path.join(ROOT, h), tmp)
        if fn is not None:
            try:
                a, d, ie, mo = fn(rd(os.path.join(fb, 'app.py')), rd(os.path.join(fb, 'database.py')), rd(os.path.join(tmp, 'ie_list.html')), rd(os.path.join(tmp, 'models.html')))
            except RF.RedInvalid as ex:
                return [], str(ex), ''
            wr(os.path.join(fb, 'app.py'), a); wr(os.path.join(fb, 'database.py'), d); wr(os.path.join(tmp, 'ie_list.html'), ie); wr(os.path.join(tmp, 'models.html'), mo)
        env = dict(os.environ, ATLAS_FB_DIR=fb, ATLAS_HTML_DIR=tmp, PYTHONIOENCODING='utf-8', RF_OBS='1')
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'test_d_walk_fixes.py')], env=env, capture_output=True, encoding='utf-8', errors='replace', cwd=ROOT)
        rows = [tuple(json.loads(l[6:])) for l in r.stdout.splitlines() if l.startswith('RFOBS	')]
        tail = '' if '共 ' in r.stdout else '子測試中斷:' + ((r.stderr.strip().splitlines() or ['?'])[-1][:200])
        return rows, None, tail
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


pos, _, ptail = run_child(None)
pos_fail = [r[0] for r in pos if not r[1]]
print('正向(沒破壞):%d 條斷言,紅 %d %s' % (len(pos), len(pos_fail), ptail))
base = RF.observations(pos)
VERDICTS, REPORT, excl_bad = [], [], 0
for tag, fn in CASES:
    # 被測斷言 = 該缺陷自己的項(名稱以 tag 開頭),不含「對照」「前置」
    target = [r[0] for r in pos if r[0].startswith(tag + ' ') and '對照' not in r[0] and '前置' not in r[0]]
    rows, merr, tail = run_child(fn)
    v = RF.judge(tag + ' 改回舊行為', target, base, rows, merr); VERDICTS.append(v)
    other = [r[0] for r in rows if not r[1] and not r[0].startswith(tag + ' ')]
    excl_bad += bool(other)
    print(v.line() + (('  ' + tail) if tail else '') + ('  ★互斥破:其他項也紅 %s' % other[:3] if other else ''))
    REPORT.append({'name': tag + ' 改回舊行為', 'target': target, 'state': v.state, 'why': v.why + ('(互斥破:其他項也紅 %s)' % other[:3] if other else '')})
print('紅向框架:' + RF.summary(VERDICTS))
if os.environ.get('RF_REPORT'):
    json.dump({'reds': REPORT}, open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
sys.exit(0 if (not pos_fail and not ptail and not excl_bad and all(v.counted for v in VERDICTS)) else 1)
