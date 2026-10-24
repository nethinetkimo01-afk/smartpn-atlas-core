# -*- coding: utf-8 -*-
"""紅向:把個別端點的閘改回舊行為(在複本上),test_write_endpoint_policy.py 必翻紅且指名該端點;畫面入口改回舊判斷也要翻紅。
紅向框架(工單 20261017 第十六項第 1 件):
  ① 機制層:sub 走 RF.replace_once;fn_swap 改成「函式定義恰好一處、只在該函式本體內換、錨點恰好一處」
     (原本只在 def 之後 6000 字內找第一處、沒查唯一)。
  ② 行為層:先跑沒破壞的複本取正向觀測值(子測試 RF_OBS=1),每個紅向綁定被測斷言 id 用 RF.judge 判;
     「指名該端點」另外檢查(看紅掉那幾條的實測值裡有沒有那支函式名)。"""
import glob, json, os, re, shutil, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402


def sub(s, o, n):   # 紅向框架機制層
    return RF.replace_once(s, o, n)


def fn_swap(s, fn, old, new):
    """只在 def fn( 的函式本體內換(本體 = def 起到下一個頂格 def/@/class 為止);
    函式定義要恰好一處、函式本體內錨點要恰好一處(RF.replace_once),否則 RF.RedInvalid。"""
    pat = re.compile(r'(?m)^def %s\(' % re.escape(fn))
    k = len(pat.findall(s))
    if k != 1:
        raise RF.RedInvalid('破壞沒下成功:函式 def %s( 出現 %d 次(要恰好 1 次)' % (fn, k))
    i = pat.search(s).start()
    m = re.compile(r'(?m)^(def |@|class )').search(s, i + 1)
    j = m.start() if m else len(s)
    return s[:i] + RF.replace_once(s[i:j], old, new) + s[j:]


CASES = [
 ('ds04_add_order 放回 admin', 'flask_backend/app.py', lambda s: fn_swap(s, 'ds04_add_order', '_require_manager_only()', '_require_manager()'), 'ds04_add_order'),
 ('save_ob 放回 editplus(admin/manager 可)', 'flask_backend/app.py', lambda s: fn_swap(s, 'save_ob', '_require_ie_editor()', '_require_editplus()'), 'save_ob'),
 ('ie_cell_approve 放回 admin', 'flask_backend/app.py', lambda s: fn_swap(s, 'ie_cell_approve', '_require_manager_only()', '_require_manager()'), 'ie_cell_approve'),
 ('add_art(ds03) 放回 editplus', 'flask_backend/app.py', lambda s: fn_swap(s, 'add_art', '_require_art_adder()', '_require_editplus()'), 'add_art'),
 ('alloc_prefill 解封(放回 admin)', 'flask_backend/app.py', lambda s: fn_swap(s, 'alloc_prefill', 'return _closed_endpoint()', 'pass'), 'alloc_prefill'),
 ('recalc_cutting_apply 解封(放回 admin)', 'flask_backend/app.py', lambda s: fn_swap(s, 'recalc_cutting_apply_api', 'return _closed_endpoint()', 'pass'), 'recalc_cutting_apply_api'),
 # ★往來 045 第一項:field_lock 分支拿掉後,錨點改到新的那一行(破壞意思不變:平時白名單放回 admin)
 ('更新鍵放回 admin', 'flask_backend/app.py', lambda s: sub(s, "    if not u or u['role'] != 'manager':\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})", "    if not u or u['role'] not in ('manager', 'admin'):\n        return jsonify({'ok': False, 'error': '只有主管(manager)可以使用更新鍵'})"), '_probe_update_status'),
 ('ds04.html 寫入鈕放回 manage 群組(admin 看得到)', 'ds04.html', lambda s: sub(s, "write:{drop:['#btn-ver-create'", "manage:{drop:['#btn-ver-create'"), None),
 ('ie_detail 新增 ART 放回 canEdit', 'ie_detail.html', lambda s: sub(s, "if(AtlasRoleUI.canArtAdd()){", "if(AtlasRoleUI.canEdit()){"), None),
]
T2, T3 = '2 實測能過閘的角色 == 政策(逐支;紅 = 列出哪支)', '3 admin 沒有在『表上沒給 admin』的端點過閘'
T_SPEC = '2 規格缺的 6 支:政策 = 封閉(五個角色全 403),實測也是'
TARGET = {   # 被測斷言 id(綁定;不再是任何一條 ✗ 都算)
    'ds04_add_order 放回 admin': [T2, T3], 'save_ob 放回 editplus(admin/manager 可)': [T2, T3],
    'ie_cell_approve 放回 admin': [T2, T3], 'add_art(ds03) 放回 editplus': [T2, T3],
    'alloc_prefill 解封(放回 admin)': [T2, T3, T_SPEC], 'recalc_cutting_apply 解封(放回 admin)': [T2, T3, T_SPEC],
    '更新鍵放回 admin': [T2, T3],
    'ds04.html 寫入鈕放回 manage 群組(admin 看得到)': ['4 畫面:ds04.html 寫入鈕走 write 群組(admin 不長出)'],
    'ie_detail 新增 ART 放回 canEdit': ['4 畫面:ie_detail.html 新增 ART 走 canArtAdd、移除 ART 走 canWrite'],
}


def obs_fid(n):
    return re.sub(r'共 \d+ 次', '共 # 次', n)   # 名稱裡帶次數的那條,fid 拿掉數字(值仍在觀測值裡)


def run_child(rel, fn):
    tmp = tempfile.mkdtemp(prefix='wpred_')
    try:
        shutil.copytree(os.path.join(ROOT, 'flask_backend'), os.path.join(tmp, 'flask_backend'), ignore=shutil.ignore_patterns('data', '__pycache__', '*.db', '*.db-*', 'backups', 'tests'))
        os.makedirs(os.path.join(tmp, 'tools'))
        shutil.copy2(os.path.join(ROOT, 'tools', 'scan_write_endpoints.py'), os.path.join(tmp, 'tools'))
        shutil.copy2(os.path.join(ROOT, 'test_write_endpoint_policy.py'), tmp)
        for f in glob.glob(os.path.join(ROOT, '*.html')) + glob.glob(os.path.join(ROOT, '*.js')):
            shutil.copy2(f, tmp)
        if fn is not None:
            p = os.path.join(tmp, rel); s = open(p, encoding='utf-8').read()
            try:
                s2 = fn(s)
            except RF.RedInvalid as ex:
                return [], str(ex), ''
            open(p, 'w', encoding='utf-8', newline='').write(s2)
        r = subprocess.run([sys.executable, os.path.join(tmp, 'test_write_endpoint_policy.py')], capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8', RF_OBS='1'), cwd=tmp)
        rows = []
        for l in r.stdout.splitlines():
            if l.startswith('RFOBS\t'):
                n, ok, got = json.loads(l[6:]); rows.append((obs_fid(n), ok, got))
        tail = '' if '共 ' in r.stdout else '子測試中斷:' + ((r.stderr.strip().splitlines() or ['?'])[-1][:200])
        return rows, None, tail
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


pos, _, ptail = run_child(None, None)
pos_fail = [r[0] for r in pos if not r[1]]
print('正向(沒破壞):%d 條斷言,紅 %d %s %s' % (len(pos), len(pos_fail), pos_fail[:3], ptail))
base = RF.observations(pos)
VERDICTS, REPORT, who_bad = [], [], 0
for tag, rel, fn, who in CASES:
    if os.environ.get('REDPROOF_ONLY') and os.environ['REDPROOF_ONLY'] not in tag:
        continue
    rows, merr, tail = run_child(rel, fn)
    v = RF.judge(tag, TARGET[tag], base, rows, merr); VERDICTS.append(v)
    named = who is None or any(who in json.dumps(r[2], ensure_ascii=False) for r in rows if not r[1])
    who_bad += (v.counted and not named)
    note = '' if named or not v.counted else '(紅了但沒指名 %s)' % who
    print(v.line() + (('  ' + tail) if tail else '') + note)
    REPORT.append({'name': tag, 'target': TARGET[tag], 'state': v.state, 'why': v.why + note})
print('紅向框架:' + RF.summary(VERDICTS))
if os.environ.get('RF_REPORT'):
    json.dump({'reds': REPORT}, open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
sys.exit(0 if (not pos_fail and not ptail and not who_bad and all(v.counted for v in VERDICTS)) else 1)
