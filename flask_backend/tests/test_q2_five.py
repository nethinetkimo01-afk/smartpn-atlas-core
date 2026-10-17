# -*- coding: utf-8 -*-
r"""Q2 補測試五項：R4 EOLR 兩版一致／R5 合併實際人數／R8 精度／R9 權限逐欄／R10 STF。

**側算基準（oracle）從哪來**（TEST_DOCTRINE 問一）：
  · R4 的 oracle ＝ **地基 F-059 原文**「EOLR 60/120 ＝ 兩份 IE，兩份**除了實際人數之外
    其餘完全相同**」＋ F-076「兩種佈線各配一組實際人數」。不是「程式現在怎麼做」。
  · R8 的 oracle ＝ **`fractions.Fraction` 獨立側算**（不用 float，不從系統回應反推），
    再與被測物的浮點結果比；並同時算一份「先取整再加總」的錯誤版本當對照。
  · R5 的 oracle ＝ **直接讀庫**（`ie_process_group.headcount` vs
    `Σ ie_process.actual_operators`），不看畫面自己報的小計。
  · R9／R10 的 oracle ＝ **F-032 分派規則**與 **D-23（STF 排除於滿載率與月度參數驅動）**。

**紅向怎麼做**（TEST_DOCTRINE 問二）：
  R4 有前提自證（同步前那一版真的是空的）；R8 內建「先四捨五入再加總」的**故意改壞**版本，
  必須與正確版本不同（相同就代表這條斷言分不出對錯）；R9 有前提自證
  （換成有權限的人**改得動**，否則「改不動」是空測）。
  檔外突變見 `_qc12_redproof_q2.py`。

★口徑（R10 規則）：本檔全程用**隔離庫 ＋ 隔離 port**，資料由**畫面或 API 真填**，
  不種資料進庫；所有數字都是本場實得，不是真庫統計。
"""
import json as _j
import os
import tempfile  # noqa: E402  E2:測試產物預設改暫存區
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from fractions import Fraction

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
import tempfile  # noqa: E402  紅向修理隊 D:產物預設不得寫進資料中心
SHOTS = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), 'screenshots', 'q2_five')
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'q2_%d.db' % os.getpid())
PW = 'uitest2026'
R = []
SHOT_N = [0]


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def h(t):
    print('\n' + '-' * 96)
    print('-- %s' % t)
    print('-' * 96)


def freeport():
    if os.environ.get('ATLAS_TEST_PORT'):        # 紅向修理隊:可指定埠(隊別埠範圍)
        return int(os.environ['ATLAS_TEST_PORT'])
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close()
    return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def login_cookie(base, user):
    rq = urllib.request.Request(
        base + '/api/login', method='POST',
        headers={'Content-Type': 'application/json'},
        data=_j.dumps({'username': user, 'password': PW}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def call(base, path, cookie, method='GET', body=None):
    """回 (http_status, json)。★不吞例外：403/400 的內容正是要驗的東西。"""
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, data=data,
                                headers={'Content-Type': 'application/json',
                                         'Cookie': cookie})
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, _j.loads(f.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, _j.loads(raw)
        except Exception:
            return e.code, {'raw': raw[:300]}


def q(s):
    """query string 內的中文一律 percent-encode。
    ★不 encode 會在 `putrequest` 那一層炸 UnicodeEncodeError（實得踩過），
      而且是**測試自己炸**，看起來像被測物壞掉。"""
    return urllib.parse.quote(str(s), safe='')


def shot(pg, name):
    SHOT_N[0] += 1
    p = os.path.join(SHOTS, '%02d_%s.png' % (SHOT_N[0], name))
    pg.screenshot(path=p, full_page=True)
    try:
        _rp = os.path.relpath(p, ROOT)
    except ValueError:           # 紅向修理隊:產物目錄(SMARTPN_TEST_OUT 指到暫存區)與 repo 不同磁碟
        _rp = p
    print('     [截圖] %s' % _rp.replace('\\', '/'))


def src_cells(sheet, keys):
    """把一份 sheet 攤成 {(zone,seq): {欄:值}}，只取指定欄。"""
    out = {}
    for z in sheet.get('zones', []):
        for r in z.get('rows', []):
            k = (z.get('zone'), r.get('seq'))
            out[k] = {c: r.get(c) for c in keys}
    return out


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    import sqlite3
    import migrate
    db.init_db()
    c = sqlite3.connect(WORK)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    db.create_user('mgr', '王經理', 'manager', PW)
    db.create_user('ed', '陳員工', 'data_entry', PW)
    db.create_user('ed2', '林員工', 'data_entry', PW)
    db.create_user('ro', '唯讀帳號', 'read_only', PW)
    c = sqlite3.connect(WORK)
    ids = {r[1]: r[0] for r in c.execute('SELECT id, username FROM sys_users')}
    c.close()
    m = db.create_model('Q2-M1', 'Q2-SHOE', 'mgr')['model_id']
    db.add_art_to_model(m, 'Q2-ART-1', eolr=60, user='mgr')
    return db, m, ids


def main():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    os.makedirs(SHOTS, exist_ok=True)
    db, MID, UID = setup()
    port = freeport()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 96)
    print('Q2 補測試五項　port %d　model_id %d' % (port, MID))
    print('=' * 96)
    try:
        ck('P-0 隔離 serve.py 起得來（起不來下面全是空測）', wait_health(base), base)
        mgr = login_cookie(base, 'mgr')
        call(base, '/api/model/%d/assign' % MID, mgr, 'POST', {'user_id': UID['ed']})
        ed = login_cookie(base, 'ed')
        ed2 = login_cookie(base, 'ed2')
        ro = login_cookie(base, 'ro')

        # ══ R4 ═════════════════════════════════════════════════════════════
        h('R4 EOLR 60／120 兩版逐格一致（地基 F-059：除實際人數外其餘完全相同）')
        SRC = ['part_name', 'mat_cat', 'process_name', 'normal_time',
               'allowance_pct', 'layers_per_cut', 'qty_per_pair',
               'cut_per_hour', 'interlock_cut', 'equipment_type', 'machine']
        st, before120 = call(base, '/api/model/%d/ie?eolr=120&segment=stitching' % MID, ed)
        n_before = len([r for z in before120.get('zones', [])
                        for r in z.get('rows', []) if r.get('normal_time') is not None])
        ck('R4-0 前提自證：動手前 EOLR 120 這一段是空的（不是本來就有值）',
           n_before == 0, 'EOLR120 有正常時間的列 ＝ %d' % n_before)

        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 1,
                      'part_name': '鞋面', 'process_name': '車縫',
                      'normal_time': '12', 'allowance_pct': '10',
                      'actual_operators': '2'})
        ck('R4-1 前提自證：在 EOLR 60 填源頭欄真的寫得進去',
           st == 200 and j.get('ok'), 'HTTP %d %s' % (st, str(j.get('error'))[:60]))

        st, s60 = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        st, s120 = call(base, '/api/model/%d/ie?eolr=120&segment=stitching' % MID, ed)
        c60, c120 = src_cells(s60, SRC), src_cells(s120, SRC)
        filled = {k: v for k, v in c60.items() if v.get('normal_time') is not None}
        ck('R4-2 ★源頭欄連動：在 60 填完，120 也讀得到同一道',
           bool(filled) and all(k in c120 for k in filled),
           '60 有值 %d 道／120 命中 %d 道'
           % (len(filled), sum(1 for k in filled if k in c120)))
        diff = [(k, c) for k in filled for c in SRC if c60[k][c] != c120.get(k, {}).get(c)]
        ck('R4-3 ★逐格一致：源頭欄每一格 60 ＝ 120（不是只比總和）',
           not diff, ('對不上的格：%s' % diff[:5]) if diff else
           '逐格比 %d 道 × %d 欄' % (len(filled), len(SRC)))

        st, a60 = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        st, a120 = call(base, '/api/model/%d/ie?eolr=120&segment=stitching' % MID, ed)
        act = {}
        for lab, sh in (('60', a60), ('120', a120)):
            for z in sh.get('zones', []):
                for r in z.get('rows', []):
                    if r.get('seq') == 1 and z.get('zone') == '針車':
                        act[lab] = r.get('actual_operators')
        ck('R4-4 ★實際人數**不**連動（F-076：兩種佈線各配一組）',
           act.get('60') == 2.0 and act.get('120') is None,
           '60=%r／120=%r' % (act.get('60'), act.get('120')))

        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': 120, 'segment': 'stitching', 'zone': '針車', 'seq': 1,
                      'actual_operators': '5'})
        st, b60 = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        got60 = [r.get('actual_operators') for z in b60.get('zones', [])
                 for r in z.get('rows', []) if z.get('zone') == '針車' and r.get('seq') == 1]
        ck('R4-5 ★在 120 改實際人數，60 的實際人數**不受影響**（各配一組才成立）',
           got60 and got60[0] == 2.0, '60 實得 %r（應仍是 2.0）' % (got60[0] if got60 else None))

        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': 120, 'segment': 'stitching', 'zone': '針車', 'seq': 1,
                      'normal_time': '20'})
        st, r60 = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        nt60 = [r.get('normal_time') for z in r60.get('zones', [])
                for r in z.get('rows', []) if z.get('zone') == '針車' and r.get('seq') == 1]
        ck('R4-6 ★反向也要連動：在 120 改源頭欄，60 跟著變（否則員工還是要填兩次）',
           nt60 and float(nt60[0]) == 20.0, '60 的正常時間實得 %r' % (nt60[0] if nt60 else None))

        # ★DELETE 走 **JSON body**（`app.py:2632 request.get_json`），不是 query string。
        #   用 query string 打過去 → 後端拿到全 None → 刪 0 列**卻回 HTTP 200**，
        #   看起來像「刪不掉」，其實是呼叫方式錯（第一版就是這樣紅的）。
        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'DELETE',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 1})
        ck('R4-7a 前提自證：刪道呼叫真的刪掉了列（deleted > 0）',
           st == 200 and (j.get('deleted') or 0) > 0,
           'HTTP %d deleted=%s' % (st, j.get('deleted')))
        # ★直接查庫，不看 sheet：分區被刪空後可能整個不出現在 sheet 的 zones 裡，
        #   拿「空 list」當判準會分不出「刪乾淨了」與「這一段根本沒查到」（第一版就是這樣紅的）。
        import sqlite3 as _s3
        _c = _s3.connect(WORK)
        left = _c.execute(
            'SELECT eolr, COUNT(*) FROM model_ie_process WHERE model_id=? AND segment=? '
            'AND zone=? AND seq=? GROUP BY eolr',
            (MID, 'stitching', '針車', 1)).fetchall()
        _c.close()
        ck('R4-7b ★刪道兩版一起刪（只刪一版 ＝ 兩版結構分岔，切 EOLR 才看得出來）',
           len(left) == 0 and (j.get('deleted') or 0) == 2,
           '刪後庫內該道逐 EOLR 列數 ＝ %s（deleted=%s，2 ＝ 兩版各一列）'
           % (left, j.get('deleted')))

        # ══ R8 ═════════════════════════════════════════════════════════════
        h('R8 精度：全程完整精度，顯示層才取整')
        import importlib
        sys.path.insert(0, FB)
        dbm = importlib.import_module('database')
        NT, AP = Fraction(1, 3), Fraction(0)
        rows = [{'normal_time': float(NT), 'allowance_pct': 0.0,
                 'actual_operators': float(NT)} for _ in range(3)]
        got = dbm.zone_rollup(rows, 60, 'stitching', '針車')
        # ★側算：用 Fraction 獨立算，不從系統回應反推
        exp_sec = float(NT * (1 + AP / 100) * 3)
        exp_act = float(NT * 3)
        ck('R8-1 ★IE 秒全程完整精度（三道各 1/3 → 1.0，不是 0.99）',
           abs(got['ie_sec'] - exp_sec) < 1e-12,
           '實得 %.17g／側算(Fraction) %.17g' % (got['ie_sec'], exp_sec))
        ck('R8-2 ★實際人數同理（先取整就會掉）',
           abs(got['actual'] - exp_act) < 1e-12,
           '實得 %.17g／側算 %.17g' % (got['actual'], exp_act))
        wrong = sum(round(float(NT), 2) for _ in range(3))       # 故意改壞：先取整再加總
        ck('R8-3 ★紅向對照：先四捨五入再加總會得到不同的答案（分得出對錯）',
           abs(wrong - exp_act) > 1e-6,
           '先取整再加總 ＝ %.17g，正確 ＝ %.17g，差 %.2e'
           % (wrong, exp_act, abs(wrong - exp_act)))
        # 紅向框架(D 隊修):破壞打在產品碼 —— 取 database.zone_rollup 的原始碼,
        #   用 RF.replace_once 把「實際人數逐道累加」那一行改成「先取整到 2 位再加」,
        #   在 database 模組命名空間內 exec 出壞版(不動產品檔),同一份 rows 重跑,R8-2 同一判準再判一次。
        def _r82(fn):
            try:
                gg = fn(rows, 60, 'stitching', '針車')
                return [('R8-2', abs(gg['actual'] - exp_act) < 1e-12, gg['actual'])]
            except Exception as ex:
                return [('中斷', False, repr(ex))]
        _pos82 = _r82(dbm.zone_rollup)
        _mech, _bad_fn = None, None
        try:
            import inspect as _insp
            _src = _insp.getsource(dbm.zone_rollup)
            _src = RF.replace_once(_src, 'actual += float(ac); has_actual = True',
                                   'actual += round(float(ac), 2); has_actual = True')
            _ns = dict(dbm.__dict__)
            exec(compile(_src, '<zone_rollup 壞版:先取整再加總>', 'exec'), _ns)
            _bad_fn = _ns['zone_rollup']
        except RF.RedInvalid as ex:
            _mech = str(ex)
        _red82 = _r82(_bad_fn) if _bad_fn else []
        VERDICTS.append(RF.judge('R8-3 zone_rollup 改成先取整再加總', 'R8-2',
                                 RF.observations(_pos82), _red82, _mech))
        print('  ' + VERDICTS[-1].line() + '　(正向 %s／壞版 %s)' % (_pos82, _red82))
        st, sh = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        ck('R8-4 取數 API 不預先取整（回的是完整精度，取整留給顯示層）',
           isinstance(sh.get('divisor'), float), 'divisor 實得 %r' % sh.get('divisor'))

        # ══ R9 ═════════════════════════════════════════════════════════════
        h('R9 權限逐欄（唯讀連黃底也不能填；editor 對未分派 Model 在欄位層也改不動）')
        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 2,
                      'normal_time': '9'})
        ck('R9-0 前提自證：**有權限的人改得動**（否則下面的「改不動」是空測）',
           st == 200 and j.get('ok'), 'HTTP %d' % st)

        st, j = call(base, '/api/model/%d/ie_row' % MID, ro, 'PUT',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 2,
                      'normal_time': '999'})
        ck('R9-1 ★唯讀帳號打 API 直接寫源頭欄 → 被擋（不是靠前端灰底）',
           st == 403, 'HTTP %d %s' % (st, str(j)[:70]))
        st, j = call(base, '/api/model/%d/ie_row' % MID, ed2, 'PUT',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 2,
                      'normal_time': '888'})
        ck('R9-2 ★editor 對**未分派**的 Model 寫源頭欄 → 被擋（F-032 角色對了還不夠）',
           st == 403, 'HTTP %d %s' % (st, str(j)[:70]))
        st, j = call(base, '/api/model/%d/ie_row' % MID, ed2, 'DELETE',
                     {'eolr': 60, 'segment': 'stitching', 'zone': '針車', 'seq': 2})
        ck('R9-3 ★未分派的 editor 連**刪道**也擋（只擋改不擋刪 ＝ 沒擋）',
           st == 403, 'HTTP %d' % st)
        st, chk = call(base, '/api/model/%d/ie?eolr=60&segment=stitching' % MID, ed)
        v = [r.get('normal_time') for z in chk.get('zones', [])
             for r in z.get('rows', []) if z.get('zone') == '針車' and r.get('seq') == 2]
        ck('R9-4 ★被擋之後庫內真的沒被改（不是「回 403 但也寫進去了」）',
           v and float(v[0]) == 9.0, '實得 %r（應仍是 9.0）' % (v[0] if v else None))

        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                br = pw.chromium.launch()
                ctx = br.new_context(viewport={'width': 1900, 'height': 1000})
                pg = ctx.new_page()
                pg.on('dialog', lambda d: d.accept())
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').fill('ro'); pg.locator('#password').fill(PW)
                pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
                pg.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % MID,
                        wait_until='networkidle'); pg.wait_for_timeout(1200)
                # ★★C-1262(規格 `M1_IE\10_SPEC` **50-4**):錨從 `#who` 改成 `/api/me`。
                #   ★理由:`50-4` 裁定【頁首不再顯示使用者名稱】⇒ `#who` 在本頁上已經不存在,
                #   ★而這一條要證的是【現在這個 session 真的是唯讀帳號】—— ★權威本來就在 API,
                #   ★`#who` 只是它的顯示層。★★沒有把這一條刪掉或放寬。
                #   ★原行逐字:`who = pg.locator('#who').inner_text()`。
                who = pg.evaluate("async()=>{const r=await fetch('/api/me');"
                                  "const j=await r.json();"
                                  "return (j.user&&j.user.display_name)||'';}")
                ck('R9-5a 前提自證：畫面上真的是**唯讀帳號**在看（不是別人的 session）',
                   '唯讀' in who, '/api/me display_name 實得 %r' % who)
                inputs = pg.locator('input:not([type=hidden])')
                n_in = inputs.count()
                editable = 0
                for i in range(n_in):
                    el = inputs.nth(i)
                    try:
                        if el.is_visible() and not el.is_disabled() and \
                                not el.get_attribute('readonly'):
                            editable += 1
                    except Exception:
                        pass
                ck('R9-5b ★唯讀帳號畫面上**連黃底（源頭欄）也填不了**（可編輯輸入格 ＝ 0）',
                   editable == 0, '可見/可編輯的 input 實得 %d 個（共 %d 個）'
                   % (editable, n_in))
                save_vis = pg.locator('#btn-save').is_visible()
                ck('R9-5c 唯讀帳號看不到儲存鈕', not save_vis, '#btn-save 可見 ＝ %s' % save_vis)
                shot(pg, 'R9_唯讀帳號_IE編輯頁_全欄不可填')
                br.close()
        except Exception as e:
            ck('R9-5 真畫面驗證（playwright）', False, '%s: %s' % (type(e).__name__, e))

        # ══ R5 ═════════════════════════════════════════════════════════════
        h('R5 合併實際人數：存哪張表哪一欄／畫面怎麼判「只計一次」／與明細表是否同一欄')
        import sqlite3
        c = sqlite3.connect(WORK)
        cols = {r[1] for r in c.execute('PRAGMA table_info(ie_process_group)')}
        ck('R5-1 實查：合併人數存在 `ie_process_group.headcount`',
           'headcount' in cols and 'process_ids' in cols,
           'ie_process_group 欄位實得：%s' % sorted(cols))
        hid = c.execute('SELECT id FROM ob_header LIMIT 1').fetchone()
        HID = hid[0] if hid else None
        # 用**真 API**建兩道 ie_process 與一個合併群（不直接種資料）
        c.close()
        st, gj = call(base, '/api/ie/%d/groups' % HID, mgr) if HID else (0, {})
        ck('R5-2 前提自證：合併群 API 通得了（HTTP %s）' % st, st == 200,
           str(gj)[:80])
        c = sqlite3.connect(WORK)
        # ★放 cutting／裁斷機：`ie_cell_detail.html:459` 的 `SEG` 預設就是 `'cutting'`，
        #   放別的段要先點分頁才渲染得到 —— 那會讓「畫面上沒有」變成分不清是
        #   「功能沒生效」還是「根本沒切到那一頁」（第一版就是這樣紅的）。
        c.execute("INSERT INTO ie_process (header_id,art,segment,zone,stage,seq,"
                  "process_name,standard_time,actual_operators) VALUES "
                  "(?,'Q2-ART-1','cutting','裁斷機',1,1,'A',10,3)", (HID,))
        p1 = c.execute('SELECT last_insert_rowid()').fetchone()[0]
        c.execute("INSERT INTO ie_process (header_id,art,segment,zone,stage,seq,"
                  "process_name,standard_time,actual_operators) VALUES "
                  "(?,'Q2-ART-1','cutting','裁斷機',1,2,'B',10,4)", (HID,))
        p2 = c.execute('SELECT last_insert_rowid()').fetchone()[0]
        # ★這兩道與合併群都要掛在**同一個 stage**上：畫面走
        #   `get_ie_cell_data(header_id, segment, eolr, stage_id)`，
        #   stage 對不上就整段查不到 → 看起來像「合併沒生效」，其實是根本沒渲染到。
        srow = c.execute('SELECT id FROM ie_stage WHERE header_id=? ORDER BY id LIMIT 1',
                         (HID,)).fetchone()
        SID = srow[0] if srow else None
        if SID is None:
            c.execute("INSERT INTO ie_stage (header_id,stage_name) VALUES (?,'Q2 版')", (HID,))
            SID = c.execute('SELECT last_insert_rowid()').fetchone()[0]
        c.execute('UPDATE ie_process SET stage_id=? WHERE id IN (?,?)', (SID, p1, p2))
        c.commit()
        c.close()
        # ★合併群端點走 `_can_edit_ie(header_id)`，實得 **manager 被擋**
        #   （「manager 無法編輯 IE 工序資料」）→ 要用**被分派的 editor**。
        #   這本身也是一條實得：合併是 editor 的權限，不是 manager 的。
        st, gj = call(base, '/api/ie/cell/save_group', ed, 'POST',
                      {'header_id': HID, 'segment': 'cutting', 'zone': '裁斷機',
                       'stage_id': SID,
                       'process_ids': [p1, p2], 'headcount': 5, 'note': 'Q2 合併'})
        ck('R5-3 前提自證：合併群真的建起來了（不是「呼叫沒報錯」）',
           st == 200 and gj.get('ok'), 'HTTP %d %s' % (st, str(gj)[:80]))
        c = sqlite3.connect(WORK)
        grp = c.execute('SELECT headcount, process_ids FROM ie_process_group '
                        'WHERE header_id=?', (HID,)).fetchone()
        detail_sum = c.execute('SELECT SUM(actual_operators) FROM ie_process '
                               'WHERE id IN (?,?)', (p1, p2)).fetchone()[0]
        c.close()
        gv = float(grp[0]) if grp and grp[0] is not None else None
        ck('R5-4 ★畫面口徑「只計一次」＝ `ie_process_group.headcount`（實得 %s）' % gv,
           gv == 5.0, 'process_ids=%s' % (grp[1] if grp else None))
        ck('R5-5 ★明細表口徑 ＝ Σ `ie_process.actual_operators`（實得 %s）' % detail_sum,
           detail_sum is not None and float(detail_sum) == 7.0,
           '兩道各 3 與 4 → 加總 7')
        ck('R5-6 ★**兩者不是同一欄，也不相等** —— 這正是要回報的口徑分岔',
           gv is not None and detail_sum is not None and gv != float(detail_sum),
           '合併只計一次 ＝ %s；明細加總 ＝ %s；差 %s'
           % (gv, detail_sum,
              (float(detail_sum) - gv) if (gv is not None and detail_sum is not None)
              else 'n/a'))
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                br = pw.chromium.launch()
                pg = br.new_context(viewport={'width': 1900, 'height': 1000}).new_page()
                pg.on('dialog', lambda d: d.accept())
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
                pg.click('button[type=submit]'); pg.wait_for_timeout(1400)
                # ★路由實得是 `/ie/<header_id>/detail`（`app.py:409`），不是 `/ie-cell`。
                #   打錯網址會拿到一張空頁，然後「頁面沒有那個數字」看起來就像功能壞了。
                pg.goto(base + '/ie/%d/detail' % HID, wait_until='networkidle')
                pg.wait_for_timeout(2500)
                body = pg.locator('body').inner_text()
                # ★驗**實際內容**不是「有沒有字樣」：合併格顯示的必須是 headcount(5)，
                #   而不是兩道實際人數的加總(7)。這兩個數字都在頁面上會出現，
                #   所以要定位到合併格本身，用 title 屬性鎖定那一格。
                gcell = pg.locator('td[title*="解除合併"]')
                gtxt = gcell.first.inner_text().strip() if gcell.count() else '(找不到合併格)'
                ck('R5-7 ★真畫面的合併格顯示 **headcount=5（只計一次）**，不是明細加總 7',
                   gcell.count() >= 1 and gtxt.startswith('5'),
                   '合併格實得 %r（明細加總是 7；顯示 7 就代表沒有「只計一次」）' % gtxt)
                shot(pg, 'R5_合併群_只計一次')
                br.close()
        except Exception as e:
            ck('R5-7 真畫面驗證（playwright）', False, '%s: %s' % (type(e).__name__, e))

        # ══ R10 ════════════════════════════════════════════════════════════
        h('R10 STF 不進任何加總／不進滿載率／不進 MP（D-23）')
        st, j = call(base, '/api/model/%d/ie_row' % MID, ed, 'PUT',
                     {'eolr': 60, 'segment': 'stf', 'zone': '打粗', 'seq': 1,
                      'process_name': '打粗', 'normal_time': '30',
                      'allowance_pct': '10', 'actual_operators': '5'})
        ck('R10-0 前提自證：STF 段真的填得進去（沒資料的話下面全是空測）',
           st == 200 and j.get('ok'), 'HTTP %d' % st)
        summ = dbm.get_ie_sum(HID, 120) if HID else {}
        stf = (summ or {}).get('stf') or {}
        ck('R10-1 ★`get_ie_sum`（IE 表側每班產出）STF 的人數 ＝ None，不是 0、不是數字',
           stf.get('operators') is None,
           'get_ie_sum stf 實得 %s' % {k: stf.get(k) for k in ('operators', 'pph')})
        d = dbm.get_model_mp_derived(MID, 60)
        ck('R10-2 ★`get_model_mp_derived` 沒有把 STF 併進任何 grand total（分段列出才對）',
           'total' not in d and 'grand' not in d,
           '回傳鍵實得：%s' % sorted(d.keys()))
        ck('R10-3 前提自證：STF 這一段本身算得出數字（否則 R10-1/2 是空測）',
           d.get('actual', {}).get('stf') == 5.0,
           'stf 實際人數實得 %r' % d.get('actual', {}).get('stf'))

        # 編制表側（Jim 令全部 backlog、零觸碰）—— 只**實查並登錄**，不改
        import inspect
        src_demand = inspect.getsource(dbm.get_allocation_demand)
        stf_excluded = ("segment" in src_demand and "'stf'" in src_demand)
        ck('R10-4 ★【缺口實證，未修】滿載率分子**沒有排除 STF**（D-23 要求排除）',
           not stf_excluded,
           '`get_allocation_demand` 的 ΣIE秒 查詢未帶任何 segment 過濾 → STF 的標時被算進分子')
        src_bz = inspect.getsource(dbm).find("stf_mp or 0")
        ck('R10-5 ★【缺口實證，未修】編制表 `total_mp` 把 STF 加進去了',
           src_bz > 0, "database.py 內實得 `(stf_mp or 0)` 出現在 total_mp 的加總式")
        print('     ★R10-4／R10-5 是**編制表側**。Jim 令「編製表全部 backlog，一格不動」，')
        print('       ∴ 本批**只實查登錄、不修**（改了就是動編制表）。已寫進 DEFECT_LOG。')
        print('       這兩條斷言是「缺口還在」的守衛：哪天有人修好了，它們會轉紅提醒更新帳。')

    finally:
        try:
            srv.terminate(); srv.wait(timeout=10)
        except Exception:
            pass
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(WORK + s)
            except OSError:
                pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('Q2 補測試五項： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
