# -*- coding: utf-8 -*-
"""紅向:把 admin 放回編輯閘(三處各自),test_admin_edit_gate.py 必翻紅;每處只動一個地方。
紅向框架(工單 20261017 第十六項第 1 件):
  ① 機制層:破壞一律走 RF.replace_once(錨點恰好一處、換了要變),否則該紅向判無效。
  ② 行為層:先跑一輪沒破壞的複本取正向觀測值(子測試 RF_OBS=1 時每條斷言印出被測回應),
     每個紅向綁定被測斷言 id,用 RF.judge 判(不再是「任何一條 ✗ 都算紅」)。"""
import json, os, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__)); FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402

EPS = ['stages POST', 'cell/save', 'cell/add_row', 'cell/delete_row', 'cell/insert_row', 'cell/save_group',
       'cell/update_group', 'cell/delete_group', 'import/apply']
ADMIN_403 = ['admin %s → 403' % e for e in EPS]
M = [
 ('_can_edit_ie 放回 admin',
  lambda a: RF.replace_once(a, "    if u['role'] == 'admin':\n        return False, (jsonify({'ok': False, 'error': 'admin 只能看,不能編輯 IE 工序資料'}), 403)", "    if u['role'] == 'admin':\n        return True, None"),
  ADMIN_403),
 ('單元雙層閘放回「admin 一律 True」',
  lambda a: RF.replace_once(RF.replace_once(a, "if not _unit_allowed_edit('ie_edit', ok):", "if not _unit_allowed('ie_edit', ok):"), "if not _unit_allowed_edit('import', ok):", "if not _unit_allowed('import', ok):"),
  ['admin cell/save → 403', 'admin import/apply → 403']),
 ('can_edit 旗標放回 admin',
  lambda a: RF.replace_once(a, "        u.get('role') == 'data_entry'      # 2026-10-14:admin 不可編輯(權限總表第 20 列)\n        and db.user_is_assigned_model(model_id, u.get('id')))", "        u.get('role') in ('admin', 'data_entry')\n        and (u.get('role') != 'data_entry' or db.user_is_assigned_model(model_id, u.get('id'))))"),
  ['三層③:admin 開編輯頁 → can_edit=false(畫面唯讀,不長出編輯入口)']),
]


def run_child(fn):
    """fn=None → 正向(沒破壞的複本)。回 (rows, mech_error, 尾巴訊息)。"""
    tmp = tempfile.mkdtemp(prefix='agred_'); fb = os.path.join(tmp, 'flask_backend')
    try:
        shutil.copytree(FB, fb, ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups'))
        p = os.path.join(fb, 'app.py'); a = open(p, encoding='utf-8').read()
        if fn is not None:
            try:
                a2 = fn(a)
            except RF.RedInvalid as ex:
                return [], str(ex), ''
            open(p, 'w', encoding='utf-8', newline='').write(a2)
        r = subprocess.run([sys.executable, os.path.join(ROOT, 'test_admin_edit_gate.py')],
                           env=dict(os.environ, ATLAS_FB_DIR=fb, PYTHONIOENCODING='utf-8', RF_OBS='1'),
                           capture_output=True, encoding='utf-8', errors='replace', cwd=ROOT)
        rows = []
        for l in r.stdout.splitlines():
            if l.startswith('RFOBS\t'):
                n, ok, got = json.loads(l[6:]); rows.append((n, ok, got))
        tail = '' if '共 ' in r.stdout else '子測試中斷:' + ((r.stderr.strip().splitlines() or ['?'])[-1][:200])
        return rows, None, tail
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


pos, perr, ptail = run_child(None)
pos_fail = [r[0] for r in pos if not r[1]]
print('正向(沒破壞):%d 條斷言,紅 %d %s' % (len(pos), len(pos_fail), ptail or ''))
base = RF.observations(pos)
VERDICTS, REPORT = [], []
for tag, fn, target in M:
    rows, merr, tail = run_child(fn)
    v = RF.judge(tag, target, base, rows, merr); VERDICTS.append(v)
    print(v.line() + (('  ' + tail) if tail else ''))
    REPORT.append({'name': tag, 'target': target, 'state': v.state, 'why': v.why})
print('紅向框架:' + RF.summary(VERDICTS))
if os.environ.get('RF_REPORT'):
    json.dump({'reds': REPORT, 'pos_ok': not pos_fail and not ptail}, open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
sys.exit(0 if (not pos_fail and not ptail and all(v.counted for v in VERDICTS)) else 1)
