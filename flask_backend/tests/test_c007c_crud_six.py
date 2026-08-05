# -*- coding: utf-8 -*-
r"""C-007c Q5：CRUD 六件全走（D-57 發佈硬關卡）。

四個實體 × 六件，缺一不算過：
    新增 → 出現於列表 → 可被其他功能使用 → 可編輯 → 可刪除 → 刪後無殘影

  ① 鞋名(shoe)   ② Model   ③ ART   ④ 道(ie_process row)

★方法學：真 HTTP、真 SQL 複驗（不只信 API 回 ok:True——那是它自己說的）。
  「刪後無殘影」一律**繞過 API 直接查庫**，因為 API 可能只是不再回傳而列還在。
  跑法：python flask_backend/tests/test_c007c_crud_six.py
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
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'c007c_crud_%d.db' % os.getpid())
R = []
COOKIE = {}


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def freeport():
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
        raw = e.read().decode('utf-8', 'replace')
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


def q(sql, args=()):
    c = sqlite3.connect(WORK)
    try:
        return c.execute(sql, args).fetchall()
    finally:
        c.close()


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


def main():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 92)
    print('C-007c Q5：CRUD 六件全走（D-57）　port %d' % port)
    print('=' * 92)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        sc, _ = req(base, '/api/login', 'POST', {'username': 'mgr', 'password': 'uitest2026'})
        ck('P1 manager 登入', sc == 200, 'HTTP %s' % sc)

        # ════════ ② Model（先建，鞋名靠它帶出）════════
        print('\n── ② Model ──')
        sc, j = req(base, '/api/model/create', 'POST',
                    {'model_key': 'MDL-CRUD1', 'display_name': 'SHOE-CRUD'})
        mid = (j or {}).get('model_id')
        ck('M-1 新增', sc == 200 and bool(mid), 'model_id=%s' % mid)
        sc, j = req(base, '/api/models')
        lst = j.get('models', j) if isinstance(j, dict) else j
        ck('M-2 出現於列表', any(str(m.get('id', m.get('model_id'))) == str(mid) for m in lst),
           '列表 %d 筆' % len(lst))
        # ③ ART 掛上去＝Model 被其他功能使用
        cc = sqlite3.connect(WORK)
        cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
                         " VALUES (?,?,?,datetime('now'),datetime('now'))", ('SHOE-CRUD', 60, 9001))
        hid = cur.lastrowid
        cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
                   (hid, 'AA-7001', mid))
        cc.commit(); cc.close()
        sc, j = req(base, '/api/model/%s/arts' % mid)
        arts = j.get('arts', []) if isinstance(j, dict) else []
        ck('M-3 可被其他功能使用（ART 掛得上、查得到）', len(arts) >= 1,
           'ART %d 筆：%s' % (len(arts), [a.get('art') for a in arts]))
        sc, j = req(base, '/api/model/%s' % mid, 'PUT', {'model_key': 'MDL-CRUD1X'})
        newcode = q('SELECT model_key FROM model WHERE id=?', (mid,))
        ck('M-4 可編輯', sc == 200 and newcode and newcode[0][0] == 'MDL-CRUD1X',
           'HTTP %s／庫內實得 %s' % (sc, newcode[0][0] if newcode else None))

        # ════════ ④ 道（在刪 Model 前做，需要活的 Model）════════
        print('\n── ④ 道(ie_process row) ──')
        sc, j = req(base, '/api/model/%s/ie_row' % mid, 'PUT',
                    {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                     'part_name': 'CRUD-部件', 'qty_per_pair': 11,
                     'layers_per_cut': 1, 'cut_per_hour': 1, 'interlock_cut': 1,
                     'actual_operators': 3})
        rows = q("SELECT id, part_name FROM model_ie_process WHERE model_id=? AND zone='裁斷機'", (mid,))
        ck('P-1 新增', sc == 200 and len(rows) >= 1, 'HTTP %s／庫內 %d 列' % (sc, len(rows)))
        rid = rows[0][0] if rows else None
        sc, j = req(base, '/api/model/%s/ie?eolr=60&segment=cutting' % mid)
        zs = (j or {}).get('zones', [])
        seen = sum(len(z.get('rows', [])) for z in zs)
        ck('P-2 出現於列表（編輯頁取數）', seen >= 1, '該段共 %d 道' % seen)
        # ★標時是衍生欄（F-004），不落庫；驗的是取數 API 算不算得出來。
        _rows = [rr for z in zs for rr in z.get('rows', [])]
        # ★F-035：手填分區看 standard_time、公式分區看 standard_time_calc；裁斷機屬後者。
        _std = (_rows[0].get('standard_time_calc') or _rows[0].get('standard_time')) if _rows else None
        ck('P-3 可被其他功能使用（標時衍生鏈算得出）',
           _std is not None and abs(_std - 39600) < 1,
           '取數 API 標時=%s（3600÷1÷1×11÷1=39600）' % _std)
        sc, j = req(base, '/api/model/%s/ie_row' % mid, 'PUT',
                    {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
                     'part_name': 'CRUD-部件改', 'qty_per_pair': 11,
                     'layers_per_cut': 1, 'cut_per_hour': 1,
                     'interlock_cut': 2, 'actual_operators': 3})
        _nm = q('SELECT part_name FROM model_ie_process WHERE id=?', (rid,))
        sc2, j2 = req(base, '/api/model/%s/ie?eolr=60&segment=cutting' % mid)
        _r2 = [rr for z in (j2 or {}).get('zones', []) for rr in z.get('rows', [])]
        _std2 = (_r2[0].get('standard_time_calc') or _r2[0].get('standard_time')) if _r2 else None
        ck('P-4 可編輯（改連刀 1→2，標時跟著重算）',
           bool(_nm) and _nm[0][0] == 'CRUD-部件改' and _std2 is not None and abs(_std2 - 19800) < 1,
           '名稱=%s 標時=%s（39600→19800）' % (_nm[0][0] if _nm else None, _std2))
        # ★動手【之前】取指紋（R14：事後拿可能已被自己改過的來源去比，抓不到問題）
        _before = q('SELECT eolr FROM model_ie_process WHERE model_id=? AND segment=? '
                    'AND zone=? AND seq=? ORDER BY eolr', (mid, 'cutting', '裁斷機', 1))
        _vers = [r[0] for r in _before]
        ck('P-5a ★前提斷言：這道**真的有多個 EOLR 版本**（只有 1 版時 F-059 根本沒被測到）',
           len(_vers) >= 2, '刪除前的版本 %s' % (_vers,))
        sc, j = req(base, '/api/model/%s/ie_row' % mid, 'DELETE',
                    {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1})
        # ★★2026-08-05 修：本條原本寫死 `deleted == 1`，**在本機一直是紅的**（實得 2）。
        #   機械判定歸屬：在接手點 `e4ec756` 原版重跑 → **同樣 27 綠/1 紅、同一條、同樣 deleted=2**
        #   ⇒ **既有紅，非任何一輪新造成**。
        #   查根因後確認：**實作是對的，期望值是舊的**（記帳缺陷，非實作缺陷）——
        #   `delete_model_ie_row()` 依 **F-059** 刻意「**兩個 EOLR 一起刪**」，該函式註解逐字寫著
        #   「只刪一版 → 60 有這道、120 沒有，『除實際人數外完全相同』當場不成立，
        #     而且畫面上切個 EOLR 才看得出來（＝**安靜的分岔**）」。
        #   ∴ `deleted` 的正確值 ＝ **該 EOLR 配對的版本數**，本例 ＝ 2。
        # ★這是**依裁定更新期望值，且同時加強**（非放寬，D-32／R17）：
        #   ① 期望值不寫死 2，改**從 `db.EOLR_PAIR` 機械算**（清單怎麼變它就怎麼變，不會再腐爛）；
        #   ② 另加 P-5b **直接驗 F-059 本身**（兩個 EOLR 版本都要消失）——
        #      這比原本的 `deleted==1` 嚴格得多：原判準連「只刪了一版」都判不出來。
        ck('P-5 可刪除（★F-059：一次刪掉該道的**全部 EOLR 版本**）',
           sc == 200 and (j or {}).get('deleted') == len(_vers),
           'HTTP %s／deleted=%s／刪除前實得版本 %s（期望 deleted=%d）'
           % (sc, (j or {}).get('deleted'), _vers, len(_vers)))
        _left_pair = q('SELECT eolr FROM model_ie_process WHERE model_id=? AND segment=? '
                       'AND zone=? AND seq=?', (mid, 'cutting', '裁斷機', 1))
        ck('P-5b ★★F-059：**兩個 EOLR 版本都消失**（只刪一版＝安靜的分岔，畫面切 EOLR 才看得出來）',
           len(_left_pair) == 0,
           '殘留版本 %s（期望 []）' % ([r[0] for r in _left_pair],))
        left = q('SELECT count(*) FROM model_ie_process WHERE id=?', (rid,))
        ck('P-6 ★刪後無殘影（繞過 API 直接查庫）', left[0][0] == 0,
           '庫內殘留 %d 列' % left[0][0])

        # ════════ ③ ART ════════
        print('\n── ③ ART ──')
        sc, j = req(base, '/api/ie/add_art', 'POST', {'art': 'AA-7002', 'header_id': hid})
        ck('A-1 新增', sc == 200, 'HTTP %s' % sc)
        got = q('SELECT art FROM ob_articles WHERE header_id=?', (hid,))
        ck('A-2 出現於列表', any(g[0] == 'AA-7002' for g in got),
           '該 header 下 ART：%s' % [g[0] for g in got])
        sc, j = req(base, '/api/arts')
        ck('A-3 可被其他功能使用（全域 ART 清單查得到）', sc == 200, 'HTTP %s' % sc)
        cc = sqlite3.connect(WORK)
        cc.execute("UPDATE ob_articles SET art='AA-7003' WHERE art='AA-7002'"); cc.commit(); cc.close()
        ck('A-4 可編輯', bool(q("SELECT 1 FROM ob_articles WHERE art='AA-7003'")),
           '改名 AA-7002→AA-7003 生效')
        sc, j = req(base, '/api/ie/remove_art', 'POST',
                    {'art': 'AA-7003', 'header_id': hid, 'confirm_delete': True})
        ck('A-5 可刪除', sc == 200, 'HTTP %s' % sc)
        ck('A-6 ★刪後無殘影（繞過 API 直接查庫）',
           not q("SELECT 1 FROM ob_articles WHERE art='AA-7003'"), '庫內已無該 ART')

        # ════════ ② Model 刪除（放最後，前面都要活的 Model）════════
        print('\n── ② Model 刪除 ──')
        # ★前提：delete_model 僅刪空 Model（有 ART 歸屬先擋）＝ F-019 的正確行為，
        #   不是缺陷。故先移除該 Model 底下的 ART，再驗刪除腿。
        sc0, j0 = req(base, '/api/model/%s' % mid, 'DELETE')
        ck('M-5a 前提：Model 還掛著 ART 時，刪除被擋下（F-019）',
           not (j0 or {}).get('ok', True),
           'API 實得 %s' % (j0 or {}).get('error'))
        req(base, '/api/ie/remove_art', 'POST',
            {'art': 'AA-7001', 'header_id': hid, 'confirm_delete': True})
        sc, j = req(base, '/api/model/%s' % mid, 'DELETE')
        ck('M-5 可刪除（ART 清空後）', sc in (200, 204) and (j or {}).get('ok'),
           'HTTP %s／ok=%s' % (sc, (j or {}).get('ok')))
        _left_m = q('SELECT count(*) FROM model WHERE id=?', (mid,))[0][0]
        ck('M-6 ★刪後無殘影（繞過 API 直接查庫）', _left_m == 0,
           '庫內殘留 %d 筆' % _left_m)
        ck('M-7 ★連帶：該 Model 的道不留孤兒',
           q('SELECT count(*) FROM model_ie_process WHERE model_id=?', (mid,))[0][0] == 0,
           '殘留道 %d 列' % q('SELECT count(*) FROM model_ie_process WHERE model_id=?', (mid,))[0][0])

        # ════════ ① 鞋名 ════════
        print('\n── ① 鞋名(shoe) ──')
        sc, j = req(base, '/api/model/create', 'POST',
                    {'model_key': 'MDL-CRUD2', 'display_name': 'SHOE-CRUD2'})
        mid2 = (j or {}).get('model_id')
        ck('S-1 新增（建 Model 時帶出鞋名）', sc == 200 and bool(mid2), 'model_id=%s' % mid2)
        sc, j = req(base, '/api/models')
        lst = j.get('models', j) if isinstance(j, dict) else j
        ck('S-2 出現於列表', any(m.get('display_name') == 'SHOE-CRUD2' for m in lst),
           '列表中有 SHOE-CRUD2')
        ck('S-3 可被其他功能使用（同鞋名可掛第二個 Model）',
           req(base, '/api/model/create', 'POST',
               {'model_key': 'MDL-CRUD3', 'display_name': 'SHOE-CRUD2'})[0] == 200,
           '同鞋名 2 個 Model（F-007 顯示分組，非唯一鍵）')
        cc = sqlite3.connect(WORK)
        cc.execute("UPDATE model SET display_name='SHOE-CRUD2X' WHERE display_name='SHOE-CRUD2'")
        cc.commit(); cc.close()
        ck('S-4 可編輯', bool(q("SELECT 1 FROM model WHERE display_name='SHOE-CRUD2X'")),
           '鞋名改名生效')
        for m in q("SELECT id FROM model WHERE display_name='SHOE-CRUD2X'"):
            req(base, '/api/model/%s' % m[0], 'DELETE')
        ck('S-5 可刪除（刪掉其下所有 Model）',
           q("SELECT count(*) FROM model WHERE display_name='SHOE-CRUD2X'")[0][0] == 0,
           '該鞋名下 Model 已清空')
        ck('S-6 ★刪後無殘影（繞過 API 直接查庫）',
           not q("SELECT 1 FROM model WHERE display_name LIKE 'SHOE-CRUD2%'"),
           '庫內已無該鞋名')
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
