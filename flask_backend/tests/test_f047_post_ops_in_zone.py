# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:★整檔(N-1 裁斷機 6 組、N-2 YINGHUI 2 組、N-5 D1 post ops、P2/S-*/T-* 皆以預設六組為前提)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ----------------------------------------------------------------------
# 【2026-10-19 改正 X-1/X-2(往來 003_中樞_五項裁定與包B範圍_20261019.md 第三項末段)】
#   中樞裁:「方向反了 …… f047 現行就是固定六組 …… 不是作廢,是紅向本身寫反了 → 改正紅向,使其咬住規格現行要求」。
#   查證:BT-29(8-4-3 動態增刪)已被 BT-38 取代 —— DC\1_規格\M1_IE\10_SPEC.md:4622「本節原文一個字都沒刪,現行以下面的 8-4-4 為準」;
#   現行 10_SPEC.md:4641「六組固定:印线/画线｜削皮｜贴补强｜涂边｜热压｜打磨(這一行的順序 = 欄的左到右順序)」、
#   :4642「每組三欄(標時 / 理論人數 / 實際人數)⇒ 18 欄」、:4643「沒有增、沒有刪、沒有折疊、不做動態」;
#   理論人數公式 10_SPEC.md:494「`postN_理論人數` | 公式 | `post標時 ÷ (3600 ÷ EOLR)` | 灰底鎖死;標時空則空」(本節其餘仍有效,:487)。
#   ⇒ X-1 = 裁斷機 post 組【恰好是那六組、照那個順序】;X-2 = D1 六組理論人數逐組 = 標時 ÷ (3600÷EOLR)、標時空則空。
#   紅向改成破壞打在產品碼(database.py,RF.replace_once 錨點恰好一次,行程內 exec 改過的原始碼,不動磁碟上的檔)。
#   寫入帳號改 editor(data_entry,已分派):manager 不能編 IE(10_SPEC.md 8-4-1 B2),admin 也被擋(app.py _require_ie_editor,C-983),原 mgr 帳號 P2 全 403。
#   其餘斷言(N-*/Z-*/T-*/S-*)一字未改。
# ======================================================================
r"""F-047：分區 IE 秒**必須含 post 橫向工序欄群** —— 逐格對 GOLDEN_DATASET_v2 §2。

★缺陷（中樞 2026-08-03 裁定，本檔即修復的斷言）：
  `get_model_ie_sheet` 逐列算出 `post_*_ops` 只餵給該格顯示，
  **沒有進 `zone_theory` / 分區小計** → 裁斷機分區 IE 秒實得 45.6（＝D1 36＋D2 9.6），
  而 v2 要 225.6（＋印线 120＋热压 60）。少算 80% 人力。
  真庫佐證（D:\atlas_psim129\...\atlas.db 實查 2026-08-03）：
  裁斷機 6031 列中 post_marking_std 有值 4369 列、post_heat_std 706 列 —— 不是邊角案例。

★紅向（不是說說，是可機械複驗的步驟）：
  把 database.py 裡 `z_ie_sec += float(sv)` / `z_theory += p_ops` 兩行刪掉再跑本檔，
  Z-1 裁斷機必紅（實得掉回 45.6）、Z-4 YINGHUI 必紅（實得掉回 11）。

★源頭欄取自中樞 2026-08-03 裁定②（取代 J-C007c-5 的反推），逐道列於 SRC 表。
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_OUT = os.environ.get('SMARTPN_TEST_OUT') or tempfile.gettempdir()
WORK = os.path.join(_OUT, 'f047_%d.db' % os.getpid())
R = []
OBS = []            # 紅向框架用:(fid, ok, 觀測值) —— 只收 X-1/X-2
CTRL = []           # 對照組結果(不計入)
FIXED6 = ['印线/画线', '削皮', '贴补强', '涂边', '热压', '打磨']     # 10_SPEC.md:4641 逐字(順序 = 欄的左到右)
# ── 紅向:破壞打在產品碼 database.py(行程內 exec 改過的原始碼;磁碟上的檔一字不動)──────────
#   X-1 紅:裁斷機 post 組清單少掉最後一組(不是六組)
#   X-2 紅:post 理論人數改成 標時 ÷ 3600(偏離 10_SPEC.md:494 的 ÷(3600÷EOLR))
RED = {
    'red_x1': ("'op_id': o['id'], 'seq': o['seq']} for o in dyn_ops]",
               "'op_id': o['id'], 'seq': o['seq']} for o in dyn_ops][:-1]"),
    'red_x2': ("p_ops = (sv / div) if sv is not None else None",
               "p_ops = (sv / 3600.0) if sv is not None else None"),
}


def serve_red(mode):
    """子行程入口:把 database.py 原始碼套上 RED[mode](RF.replace_once:錨點恰好一次、文字真的變了),
    exec 成 `database` 模組放進 sys.modules,再照常跑 serve.py。錨點不中 → exit 97(呼叫端判機制層無效)。"""
    import types, runpy
    os.chdir(FB); sys.path.insert(0, FB)
    p = os.path.join(FB, 'database.py')
    src = open(p, encoding='utf-8').read()
    try:
        src2 = RF.replace_once(src, *RED[mode])
    except RF.RedInvalid as e:
        sys.stderr.write('RedInvalid:%s\n' % e)
        raise SystemExit(97)
    mod = types.ModuleType('database'); mod.__file__ = p
    sys.modules['database'] = mod
    exec(compile(src2, p, 'exec'), mod.__dict__)
    runpy.run_path(os.path.join(FB, 'serve.py'), run_name='__main__')
COOKIE = {}
EOLR = 60
DIV = 3600.0 / EOLR          # ＝60


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def near(a, b, tol=1e-6):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def freeport(off=0):
    if os.environ.get('ATLAS_TEST_PORT'):        # 紅向修理隊:可指定埠(隊別埠範圍);正向用此埠、紅向依序 +1、+2
        return int(os.environ['ATLAS_TEST_PORT']) + off
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def req(base, path, method='GET', body=None):
    r = urllib.request.Request(base + path, method=method,
                               headers={'Content-Type': 'application/json'})
    if COOKIE.get('c'):
        r.add_header('Cookie', COOKIE['c'])
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(r, data, timeout=20) as f:
            sc = f.getheader('Set-Cookie')
            if sc:
                COOKIE['c'] = sc.split(';')[0]
            raw = f.read().decode('utf-8', 'replace')
            try:
                return f.status, json.loads(raw)
            except Exception:
                return f.status, raw
    except urllib.error.HTTPError as e:
        try:                                     # 失敗時把後端那句原因帶回來(fail-loud;判準不變)
            return e.code, {'_http_error': json.loads(e.read().decode('utf-8', 'replace')).get('error')}
        except Exception:
            return e.code, None


def wait_health(base, t=30):
    end = time.time() + t
    while time.time() < end:
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=3) as f:
                if f.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def sheet(base, mid, seg):
    _, j = req(base, '/api/model/%s/ie?eolr=%d&segment=%s' % (mid, EOLR, seg))
    return j or {}


def zone_of(sh, zname):
    for z in sh.get('zones', []):
        if z.get('zone') == zname:
            return z
    return {}


def put(base, mid, seg, zone, seq, **kw):
    b = {'eolr': EOLR, 'segment': seg, 'zone': zone, 'seq': seq}
    b.update(kw)
    return req(base, '/api/model/%s/ie_row' % mid, 'PUT', b)


# ── GOLDEN_DATASET_v2 的九道源頭欄（中樞裁定②；不是反推） ──────────────────
#   ★裁斷手工（type M）在現行系統 std_source='manual'、畫面只有「標時」欄，
#     沒有正常時間／寬放率兩欄 → D3/D4 以**標時**輸入，值 ＝ 中樞給的 正常×(1+寬放)：
#     D3 30.4×1.08 ＝ 32.832；D4 5.75×1.15 ＝ 6.6125。已記入 JIM_QUESTIONS 待裁。
SRC = [
    ('cutting', '裁斷機', 1, dict(part_name='D1', mat_cat='皮',
                                 qty_per_pair=12, layers_per_cut=4,
                                 cut_per_hour=300, interlock_cut=1,
                                 post_marking_std=120, post_heat_std=60)),
    ('cutting', '裁斷機', 2, dict(part_name='D2', mat_cat='布',
                                 qty_per_pair=8, layers_per_cut=6,
                                 cut_per_hour=250, interlock_cut=2)),
    ('cutting', '裁斷手工', 1, dict(process_name='D3', standard_time=32.832)),
    ('cutting', '裁斷手工', 2, dict(process_name='D4', standard_time=6.6125)),
    ('cutting', 'ATOM', 1, dict(part_name='D5', mat_cat='皮', standard_time=7.5)),
    ('cutting', 'YINGHUI', 1, dict(part_name='D6', mat_cat='布',
                                   standard_time=11, post_marking_std=45)),
    ('stitching', '電腦針車', 1, dict(process_name='S1', normal_time=12.5, allowance_pct=10)),
    ('stitching', '電腦針車', 2, dict(process_name='S2', normal_time=20.0, allowance_pct=15)),
    ('assembly', '成型主區', 1, dict(process_name='A1', normal_time=25.0, allowance_pct=8)),
]

# v2 §2 期望值：分區 IE 秒／雙（含 post 欄群）
EXP_SEC = {
    '裁斷機':   225.6,      # D1 36 ＋ D2 9.6 ＋ 印线 120 ＋ 热压 60
    '裁斷手工': 39.4445,    # D3 32.832 ＋ D4 6.6125
    'ATOM':     7.5,        # D5 手填
    'YINGHUI':  56.0,       # D6 11 ＋ 烘鞋垫 45
    '電腦針車': 36.75,      # S1 13.75 ＋ S2 23
    '成型主區': 27.0,       # A1 25×1.08
}
# ★不含 post 的值 —— 缺陷版會落在這裡。斷言必須把兩者分得開。
BROKEN_SEC = {'裁斷機': 45.6, 'YINGHUI': 11.0}


def build_db():
    """建一顆乾淨的測試庫(只建一次;每一輪複製一份用,正向/紅向起點相同)。"""
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')
    # ★寫入帳號:manager 不能編 IE(10_SPEC.md 8-4-1 B2);admin 也不行(app.py _require_ie_editor,C-983)⇒ 用 editor(data_entry)
    db.create_user('ed', '測試編輯', 'data_entry', 'uitest2026')


def run(mode, seed6=False):
    """mode = 'pos'(正向,產品原樣)或 RED 的鍵(破壞打在產品碼)。回 OBS(X-1/X-2 的 (fid, ok, 觀測值))。
    seed6=True ＝【對照組】:夾具直接在 model_post_op 種下規格那六組(模擬「產品照 8-4-4 給六組」),
    只用來證明 X-1/X-2 與兩個紅向在產品合規時分得開;★不計入正式判定(那是產品現狀,不是夾具)。"""
    global R, COOKIE
    R, COOKIE = [], {}
    del OBS[:]
    import shutil
    work = WORK + '.' + mode + ('.ctrl' if seed6 else '')
    shutil.copyfile(WORK, work)
    off = (0 if mode == 'pos' else (1 + sorted(RED).index(mode))) + (3 if seed6 else 0)
    port = freeport(off); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=work, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    if mode == 'pos':
        cmd = [sys.executable, '-u', 'serve.py']
    else:
        cmd = [sys.executable, '-u', os.path.abspath(__file__), '--serve-red', mode]
    errf = open(work + '.err', 'w+b')      # 不用 PIPE:服務 stderr 寫滿管道會卡住
    srv = subprocess.Popen(cmd, cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=errf)
    print('=' * 92)
    print('F-047［%s］：分區 IE 秒含 post 欄群　逐格對 GOLDEN_DATASET_v2 §2　port %d　EOLR=%d'
          % (mode, port, EOLR))
    print('=' * 92)
    try:
        up = wait_health(base)
        if not up and srv.poll() == 97:
            errf.seek(0)
            raise RF.RedInvalid((errf.read() or b'').decode('utf-8', 'replace').strip()[-300:])
        ck('P0 隔離 serve.py 起得來', up, base)
        req(base, '/api/login', 'POST', {'username': 'mgr', 'password': 'uitest2026'})
        _, j = req(base, '/api/model/create', 'POST',
                   {'model_key': 'GD-M1', 'display_name': 'GOLDEN'})
        mid = (j or {}).get('model_id')
        ck('P1 建 Model GD-M1', bool(mid), 'model_id=%s' % mid)
        # 建 Model = manager(app.py api_model_create → _require_manager_only);
        # 寫 IE = 只有 data_entry 且已分派(app.py _require_ie_editor「if u['role'] not in ('data_entry',)」、_require_model_assigned)。
        # 夾具:掛一顆 header + 一個 ART 到這個 Model,派給 ed(同 tests/seed_golden.py 的作法;只寫本輪暫存庫)
        _ctrl_ops = {}
        if mid:
            _c = sqlite3.connect(work)
            _h = _c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
                            " VALUES (?,?,?,datetime('now'),datetime('now'))", ('GOLDEN', EOLR, 6100)).lastrowid
            _c.execute('INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)', (_h, 'GD-ART-1', mid))
            _u = _c.execute("SELECT id FROM sys_users WHERE username='ed'").fetchone()[0]
            _c.execute("INSERT OR IGNORE INTO ie_assignments (header_id, user_id, assigned_at) VALUES (?,?,datetime('now'))", (_h, _u))
            if seed6:       # 對照組:規格六組(10_SPEC.md:4641 逐字、逐序),legacy_key 取產品 database.py _POST_GROUP_KEY
                for _i, (_nm, _k) in enumerate(zip(FIXED6, ['post_marking', 'post_skiving', 'post_attach',
                                                            'post_edge', 'post_heat', 'post_polish']), 1):
                    _ctrl_ops[_k] = _c.execute(
                        'INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active,created_by)'
                        ' VALUES (?,?,?,?,?,?,?,1,?)', (mid, 'cutting', '裁斷機', _i, _nm, None, _k, 'f047_ctrl')).lastrowid
            _c.commit(); _c.close()
        COOKIE.clear()
        req(base, '/api/login', 'POST', {'username': 'ed', 'password': 'uitest2026'})

        print('\n── 一、輸入九道源頭欄（中樞裁定②）──')
        okn, bad = 0, []
        for seg, zone, seq, kw in SRC:
            sc, _pj = put(base, mid, seg, zone, seq, **kw)
            if sc == 200:
                okn += 1
            else:
                bad.append('%s/%s seq%d→HTTP %s %s' % (seg, zone, seq, sc, (_pj or {}).get('_http_error') or ''))
        # ★不得無條件判綠：寫入筆數要真的數出來，失敗的逐筆點名（fail-loud）
        ck('P2 九道源頭欄全部寫入', okn == len(SRC),
           '成功 %d/%d%s' % (okn, len(SRC), ('；失敗：' + '／'.join(bad)) if bad else ''))
        if seed6 and _ctrl_ops:
            # 對照組夾具:有 model_post_op 時,post 標時存在長表(model_ie_post_value),由 post_values 寫入(database.py _ie_row_prepare)
            _d1 = dict(SRC[0][3]); _d1.pop('post_marking_std', None); _d1.pop('post_heat_std', None)
            _d1['post_values'] = [{'op_id': _ctrl_ops['post_marking'], 'std': 120},
                                  {'op_id': _ctrl_ops['post_heat'], 'std': 60}]
            _sc, _pj = put(base, mid, 'cutting', '裁斷機', 1, **_d1)
            print('  (對照組夾具)D1 以 post_values 寫入 印线 120、热压 60 → HTTP %s %s'
                  % (_sc, (_pj or {}).get('_http_error') or ''))

        print('\n── 二、分區 IE 秒逐格對（v2 §2）──')
        sheets = {s: sheet(base, mid, s) for s in ('cutting', 'stitching', 'assembly')}
        zone_seg = {'裁斷機': 'cutting', '裁斷手工': 'cutting', 'ATOM': 'cutting',
                    'YINGHUI': 'cutting', '電腦針車': 'stitching', '成型主區': 'assembly'}
        for i, (zn, exp) in enumerate(EXP_SEC.items(), 1):
            z = zone_of(sheets[zone_seg[zn]], zn)
            got = z.get('zone_ie_sec')
            ok = near(got, exp, 1e-6)
            extra = ''
            if zn in BROKEN_SEC:
                extra = '　★若實得 %.4f ＝ post 欄群沒進小計（缺陷版）' % BROKEN_SEC[zn]
            ck('Z-%d 分區 IE 秒 %s' % (i, zn), ok,
               '期望 %.6f／實得 %s%s' % (exp, got, extra))

        print('\n── 三、分區理論人數 ＝ 分區 IE 秒 ÷ (3600÷EOLR)（同源，兩格必須對得上）──')
        for i, (zn, exp) in enumerate(EXP_SEC.items(), 1):
            z = zone_of(sheets[zone_seg[zn]], zn)
            ck('T-%d 分區小計 %s' % (i, zn), near(z.get('zone_theory'), exp / DIV, 1e-6),
               '期望 %.6f／實得 %s' % (exp / DIV, z.get('zone_theory')))

        print('\n── 四、段合計 ＝ 該段各分區 IE 秒之和 ──')
        exp_cut = 225.6 + 39.4445 + 7.5 + 56.0
        ck('S-1 裁斷段 IE 秒合計', near(sheets['cutting'].get('seg_ie_sec'), exp_cut, 1e-6),
           '期望 %.4f／實得 %s' % (exp_cut, sheets['cutting'].get('seg_ie_sec')))
        ck('S-2 針車段 IE 秒合計', near(sheets['stitching'].get('seg_ie_sec'), 36.75, 1e-6),
           '期望 36.75／實得 %s' % sheets['stitching'].get('seg_ie_sec'))
        ck('S-3 成型段 IE 秒合計', near(sheets['assembly'].get('seg_ie_sec'), 27.0, 1e-6),
           '期望 27／實得 %s' % sheets['assembly'].get('seg_ie_sec'))

        print('\n── 五、「不一定都有」：沒有的 post 組不得出現（F-021／真庫實證）──')
        zc = zone_of(sheets['cutting'], '裁斷機')
        ck('N-1 裁斷機 post 組數 ＝ 6', len(zc.get('post_fields') or []) == 6,
           '實得 %d 組：%s' % (len(zc.get('post_fields') or []),
                              '／'.join(p['label'] for p in (zc.get('post_fields') or []))))
        zy = zone_of(sheets['cutting'], 'YINGHUI')
        ck('N-2 YINGHUI post 組數 ＝ 2（烘鞋垫／轉印鞋垫）',
           len(zy.get('post_fields') or []) == 2,
           '實得 %d 組：%s' % (len(zy.get('post_fields') or []),
                              '／'.join(p['label'] for p in (zy.get('post_fields') or []))))
        za = zone_of(sheets['cutting'], 'ATOM')
        ck('N-3 ATOM post 組數 ＝ 0（根本不畫，不是畫成 0）',
           len(za.get('post_fields') or []) == 0,
           '實得 %d 組' % len(za.get('post_fields') or []))
        r1 = next((r for r in zc.get('rows', []) if r.get('seq') == 1), {})
        r2 = next((r for r in zc.get('rows', []) if r.get('seq') == 2), {})
        ck('N-4 沒填的 post 是 None 不是 0（D2 全空）',
           r2.get('post_marking_std') is None and r2.get('post_heat_std') is None,
           'D2 印线=%s 热压=%s' % (r2.get('post_marking_std'), r2.get('post_heat_std')))
        ck('N-5 D1 的 post ops ＝ 標時÷60',
           near(r1.get('post_marking_ops'), 120 / DIV) and near(r1.get('post_heat_ops'), 60 / DIV),
           '印线 ops 期望 2.0／實得 %s；热压 ops 期望 1.0／實得 %s'
           % (r1.get('post_marking_ops'), r1.get('post_heat_ops')))

        print('\n── 六、現行規格 8-4-4:post 工序組固定六組(往來 003 第三項:改正紅向咬住現行要求)──')
        # X-1:10_SPEC.md:4641「六組固定:印线/画线｜削皮｜贴补强｜涂边｜热压｜打磨(這一行的順序 = 欄的左到右順序)」
        #      :4643「沒有增、沒有刪 …… 不做動態」⇒ 一個剛建、沒動過任何 post 清單的 Model,裁斷機就是這六組、這個順序。
        labels = [p.get('label') for p in (zc.get('post_fields') or [])]
        ok1 = labels == FIXED6
        OBS.append(('X-1', ok1, labels))
        ck('X-1 裁斷機 post 組 ＝ 固定六組且順序相同(10_SPEC.md:4641)', ok1,
           '期望 %s／實得 %d 組 %s' % ('｜'.join(FIXED6), len(labels), '｜'.join(map(str, labels))))
        # X-2:10_SPEC.md:494「postN_理論人數 = post標時 ÷ (3600 ÷ EOLR);標時空則空」,六組逐組量(D1 只填 印线 120、热压 60)。
        #   key 對照取自產品 database.py `_POST_GROUP_KEY`(組名 → 欄名前綴),組名是規格逐字。
        keymap = [('印线/画线', 'post_marking', 120), ('削皮', 'post_skiving', None), ('贴补强', 'post_attach', None),
                  ('涂边', 'post_edge', None), ('热压', 'post_heat', 60), ('打磨', 'post_polish', None)]
        got2, bad2 = {}, []
        for lab, k, std in keymap:
            v = r1.get(k + '_ops')
            got2[lab] = v
            exp = (std / DIV) if std is not None else None
            if not ((exp is None and v is None) or (exp is not None and near(v, exp))):
                bad2.append('%s 期望 %s 實得 %s' % (lab, exp, v))
        ok2 = not bad2
        OBS.append(('X-2', ok2, got2))
        ck('X-2 D1 六組理論人數逐組 ＝ 標時÷(3600÷EOLR)、標時空則空(10_SPEC.md:494)', ok2,
           '實得 %s%s' % (got2, ('；不符:' + '／'.join(bad2)) if bad2 else ''))
    except RF.RedInvalid:
        raise
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
        errf.close()
        for _f in (work, work + '.err'):
            try:
                os.remove(_f)
            except Exception:
                pass
    return list(OBS)


def main():
    build_db()
    try:
        pos = run('pos')
        R_pos = list(R)
        base = RF.observations(pos)
        print('\n' + '=' * 92)
        print('紅向:破壞打在產品碼 database.py(行程內;磁碟上的檔不動)')
        for mode, tg, nm in (('red_x1', 'X-1', 'X-1 裁斷機 post 組少一組(清單切掉最後一組)'),
                             ('red_x2', 'X-2', 'X-2 post 理論人數改成 標時÷3600')):
            mech, res = None, []
            try:
                res = run(mode)
            except RF.RedInvalid as e:
                mech = str(e)
            v = RF.judge(nm, tg, base, res, mech)
            VERDICTS.append(v)
            print('  ' + v.line())
        # ── 對照組(不計入):夾具種下規格六組 → 證明 X-1/X-2 在產品合規時會綠、兩個紅向在那時會有效翻紅 ──
        print('\n' + '=' * 92)
        print('對照組(不計入正式判定):夾具在 model_post_op 種下規格六組,模擬「產品照 8-4-4 給六組」')
        cpos = run('pos', seed6=True)
        cbase = RF.observations(cpos)
        for fid, ok, got in cpos:
            CTRL.append('[對照正向] %s %s 實得 %s' % (fid, '綠' if ok else '紅', got))
        for mode, tg, nm in (('red_x1', 'X-1', '對照 X-1 少一組'), ('red_x2', 'X-2', '對照 X-2 ÷3600')):
            mech, res = None, []
            try:
                res = run(mode, seed6=True)
            except RF.RedInvalid as e:
                mech = str(e)
            CTRL.append('[對照紅向] ' + RF.judge(nm, tg, cbase, res, mech).line())
    finally:
        try:
            os.remove(WORK)
        except Exception:
            pass
    R[:] = R_pos

    g = sum(1 for _, o in R if o); n = len(R)
    print('\n' + '=' * 92)
    print('F-047 合計：%d 綠 / %d 紅（共 %d 條）' % (g, n - g, n))
    for nm, o in R:
        if not o:
            print('  [紅] %s' % nm)
    print('=' * 92)
    print('紅向框架:' + RF.summary(VERDICTS))
    for ln in CTRL:
        print('  ' + ln)
    return 0 if g == n else 1


if __name__ == '__main__':
    if len(sys.argv) >= 3 and sys.argv[1] == '--serve-red':
        serve_red(sys.argv[2])
        sys.exit(0)
    sys.exit(main())
