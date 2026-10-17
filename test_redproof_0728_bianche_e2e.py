#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_redproof_0728_bianche_e2e.py — RULING-0728 待修④(a) 的端到端紅向(紅向修理第二輪,2026-10-17)

★為什麼要有這一支:
  `test_redproof_0728.py` 的 ④a-1~④a-4 四條,比的全是**本檔自抄的判準副本**(old_detect / old_redproof /
  new_detect / oracle_detect),產品碼一行都沒跑 —— 紅向框架判【無效】(恆等式)。B 隊修理時寫明:
  要變有效,得另寫一支打 `/api/bianche`(編制表 C2B,「A 吃到 B 的數」= 污染偵測那條路)的端到端紅向。
  本檔就是那一支;原四條保留(它們記錄的是「判準本身追著自己跑」的歷史發現),但目的由本檔的紅向 V1 取代。

做什麼(全部隔離;不碰 5000/5040/5140/5797/129、不碰真資料、不寫資料中心):
  1. 在暫存目錄造兩份**合成沙箱庫**(名字一律明顯假:RFX假鞋 / RFART-* / RF-MDL-*):
       撞名庫:同鞋名 + 同 lean 底下掛兩個 Model(甲 44.574、乙 56.574)= 會被「鞋名當鍵」污染的形狀
       乾淨庫:同樣兩個 Model,但鞋名不同(不可能撞名)
  2. 起**隔離服務**(埠 5922~5925,用前先確認沒人在聽),登入後真打 `GET /api/bianche?month=…`。
  3. 偵測器 = **獨立 oracle**:每顆 ART 的期望 total_mp 取自種子常數(系統之外),逐列對端點回應。
  正向:撞名庫 / 乾淨庫上,端點逐列 == oracle(0 格不符);把同一份真回應的 A 灌成 A+B → oracle 抓到(對照)。
  紅向 V1:**破壞下在產品碼**——起服務的那個行程裡,用 RF.replace_once 把 `database._model_mp_map`
         的取數 SQL 改成「同鞋名所有 Model 的 MP 合計」(= 取數鍵退回鞋名、A 吃到 B 的數),再起服務真打端點。
         撞名庫上 oracle 必須翻紅(框架判有效)。
  對照(不計紅向):同一個破壞在乾淨庫上不顯形(證明撞名資料是必要基準);舊判準 old_detect / new_detect
         對**產品真的被污染**的回應仍回 0 格(④a-1 / ④a-3 的發現,這次是在真端點上重現)。

用法:python test_redproof_0728_bianche_e2e.py      (環境變數 SMARTPN_TEST_OUT 指暫存目錄;沒設就用系統暫存)
"""
import http.cookiejar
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

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402

MONTH = '2026-06'
PW = 'rf0728pw'
PORTS = {'pos_collide': 5922, 'red_collide': 5923, 'pos_clean': 5924, 'red_clean': 5925}
FORBIDDEN_PORTS = {5000, 5040, 5140, 5797}
assert not (set(PORTS.values()) & FORBIDDEN_PORTS)

OUT = os.environ.get('SMARTPN_TEST_OUT') or tempfile.gettempdir()
assert 'smartpn-datacenter' not in os.path.abspath(OUT).lower(), '不得寫資料中心'
WORK = tempfile.mkdtemp(prefix='rf0728_e2e_', dir=OUT if os.path.isdir(OUT) else None)

SHOE = 'RFX假鞋'
SHOE_OTHER = 'RFX假鞋-另款'
LEAN = 'RFLEAN-9'
# 種子 = oracle(系統之外的期望值):ART → 所屬 Model 的 C/S/A MP 合計
MODELS = {'jia': ('RF-MDL-JIA', 10.0, 20.0, 14.574),     # 44.574
          'yi': ('RF-MDL-YI', 12.0, 30.0, 14.574)}       # 56.574
ARTS = {'RFART-A01': 'jia', 'RFART-B01': 'yi', 'RFART-B02': 'yi'}
ORACLE = {a: round(sum(MODELS[m][1:]), 4) for a, m in ARTS.items()}

PASS = FAIL = 0
VERDICTS = []


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    print('[%s] %s　— %s' % ('OK' if cond else 'XX', name, detail))
    sys.stdout.flush()
    return bool(cond)


# ── 合成沙箱庫 ────────────────────────────────────────────────────────────────
SEED = r'''
import os, sys, sqlite3, json
FB, DBP, PW, SPEC = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
sys.path.insert(0, FB); os.chdir(FB)
os.environ['ATLAS_DB'] = DBP
import database as db, migrate
db.init_db()
c = sqlite3.connect(DBP); migrate.apply_all(c, verbose=False); c.commit(); c.close()
r = db.create_user('rfadmin', 'RF管理', 'admin', PW)
c = sqlite3.connect(DBP)
now = '2026-06-01T00:00:00'
mid = {}
for k, (key, shoe, cu, st, asm) in SPEC['models'].items():
    cur = c.execute("INSERT INTO model (model_key, display_name, cutting_mp, stitching_mp, assembly_mp) VALUES (?,?,?,?,?)",
                    (key, shoe, cu, st, asm))
    mid[k] = cur.lastrowid
hid = {}
for shoe in sorted(set(v[1] for v in SPEC['models'].values())):
    cur = c.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at, lean) VALUES (?,?,?,?,?,?)",
                    (shoe, 120, 1, now, now, SPEC['lean']))
    hid[shoe] = cur.lastrowid
for art, k in SPEC['arts'].items():
    shoe = SPEC['models'][k][1]
    c.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)", (hid[shoe], art, mid[k]))
    c.execute("INSERT INTO ds04_orders (dept, lean, model_name, art, order_no, qty, created_at) VALUES (?,?,?,?,?,?,?)",
              ('RF', SPEC['lean'], shoe, art, 'RF-ORD-' + art, 100, now))
c.commit()
print('SEEDOK ' + json.dumps({'models': mid, 'headers': hid, 'user': r.get('ok') if isinstance(r, dict) else r}))
'''


def seed(name, collide):
    p = os.path.join(WORK, '%s.db' % name)
    spec = {'lean': LEAN, 'arts': ARTS,
            'models': {k: (v[0], SHOE if (collide or k == 'jia') else SHOE_OTHER) + tuple(v[1:])
                       for k, v in MODELS.items()}}
    r = subprocess.run([sys.executable, '-c', SEED, FB, p, PW, json.dumps(spec, ensure_ascii=False)],
                       cwd=FB, capture_output=True, encoding='utf-8', errors='replace', timeout=600,
                       env=dict(os.environ, PYTHONIOENCODING='utf-8', ATLAS_DB=p))
    line = [ln for ln in (r.stdout or '').splitlines() if ln.startswith('SEEDOK ')]
    return p, (json.loads(line[0][7:]) if line else None), ((r.stdout or '') + (r.stderr or ''))[-800:]


# ── 隔離服務(可選擇在起服務的行程裡把產品函式換掉)────────────────────────────
LAUNCH = r'''
import os, sys, runpy, inspect
ROOT, FB, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF
os.chdir(FB); sys.path.insert(0, FB)
import database as db
if MODE == 'shoe_sum':
    orig = db._model_mp_map
    src = inspect.getsource(orig)
    try:
        src = RF.replace_once(src,
            "               m.cutting_mp, m.stitching_mp, m.assembly_mp, m.stock_mp\n",
            "               (SELECT SUM(m2.cutting_mp) FROM model m2 WHERE m2.display_name = m.display_name) AS cutting_mp,\n"
            "               (SELECT SUM(m2.stitching_mp) FROM model m2 WHERE m2.display_name = m.display_name) AS stitching_mp,\n"
            "               (SELECT SUM(m2.assembly_mp) FROM model m2 WHERE m2.display_name = m.display_name) AS assembly_mp,\n"
            "               (SELECT SUM(m2.stock_mp) FROM model m2 WHERE m2.display_name = m.display_name) AS stock_mp\n")
    except RF.RedInvalid as ex:
        sys.stderr.write('RedInvalid:%s\n' % ex); sys.stderr.flush(); raise SystemExit(97)
    exec(compile(src, db.__file__, 'exec'), db.__dict__)
    if db._model_mp_map is orig:
        sys.stderr.write('RedInvalid:_model_mp_map 沒被換掉\n'); sys.stderr.flush(); raise SystemExit(97)
    sys.stderr.write('REDPATCHED _model_mp_map\n'); sys.stderr.flush()
elif MODE != 'none':
    raise SystemExit('MODE?')
runpy.run_path(os.path.join(FB, 'serve.py'), run_name='__main__')
'''


def port_busy(port):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(('127.0.0.1', int(port))) == 0
    finally:
        s.close()


class Server:
    def __init__(self, dbp, port, mode):
        self.port, self.mode = port, mode
        self.base = 'http://127.0.0.1:%d' % port
        self.log = os.path.join(WORK, 'server_%d.log' % port)
        self.p = None
        self.err = None
        if port_busy(port):
            self.err = '埠 %d 已有人在聽,不跑(不沿用別人的服務)' % port
            return
        env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1',
                   PYTHONIOENCODING='utf-8', ATLAS_ENV='test', ATLAS_DB_KIND='test')
        self.fh = open(self.log, 'w', encoding='utf-8')
        self.p = subprocess.Popen([sys.executable, '-u', '-c', LAUNCH, ROOT, FB, mode], cwd=FB, env=env,
                                  stdout=self.fh, stderr=subprocess.STDOUT)
        t0 = time.time()
        while time.time() - t0 < 90:
            if self.p.poll() is not None:
                self.err = '服務起不來 rc=%s:%s' % (self.p.returncode, self.tail())
                return
            try:
                with urllib.request.urlopen(self.base + '/api/health', timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.5)
        else:
            self.err = '服務 90 秒內沒回 /api/health'
            return
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def text(self):
        try:
            self.fh.flush()
            return open(self.log, encoding='utf-8', errors='replace').read()
        except Exception:
            return ''

    def tail(self):
        return self.text()[-600:]

    def call(self, path, data=None):
        body = json.dumps(data).encode('utf-8') if data is not None else None
        req = urllib.request.Request(self.base + path, data=body, headers={'Content-Type': 'application/json'})
        try:
            with self.op.open(req, timeout=120) as f:
                return f.status, json.loads(f.read().decode('utf-8', 'replace') or '{}')
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read().decode('utf-8', 'replace') or '{}')
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {'error': str(e)}

    def stop(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()
            try:
                self.p.wait(15)
            except Exception:
                self.p.kill()
                self.p.wait(15)
        try:
            self.fh.close()
        except Exception:
            pass


def fetch_bianche(dbp, port, mode):
    """起服務 → 登入 → 真打 /api/bianche → 停服務。回 (rows, 錯誤, 是否真的下了破壞)。"""
    s = Server(dbp, port, mode)
    try:
        if s.err:
            return None, s.err, False
        st, lj = s.call('/api/login', {'username': 'rfadmin', 'password': PW})
        if st != 200 or not lj.get('ok') or lj.get('must_change_password'):
            return None, '登入失敗 status=%s %s' % (st, str(lj)[:200]), False
        st, bj = s.call('/api/bianche?month=%s' % MONTH)
        patched = 'REDPATCHED _model_mp_map' in s.text()   # 整份 log(這行在最前面,只看尾段會漏)
        if st != 200:
            return None, '/api/bianche status=%s %s' % (st, str(bj)[:200]), patched
        return [r for r in bj.get('rows', []) if r.get('art') in ARTS], None, patched
    finally:
        s.stop()


# ── 偵測器 ───────────────────────────────────────────────────────────────────
def oracle_detect(rows, tol=1e-6):
    """獨立 oracle:期望值 = 種子常數(系統之外),逐列對端點回的 total_mp;另驗三顆 ART 都在場。"""
    by = {r['art']: r for r in rows}
    hits = [(a, None, ORACLE[a]) for a in sorted(ORACLE) if a not in by]
    hits += [(a, round(float(by[a].get('total_mp') or 0), 4), ORACLE[a]) for a in sorted(ORACLE)
             if a in by and abs(float(by[a].get('total_mp') or 0) - ORACLE[a]) > tol]
    return hits


def obs_row(fid, rows):
    """被測斷言 → (fid, ok, 觀測值);觀測值 = 端點逐列 total_mp + oracle 不符清單。"""
    if rows is None:
        return []
    hits = oracle_detect(rows)
    return [(fid, not hits, {'totals': {r['art']: r.get('total_mp') for r in sorted(rows, key=lambda x: x['art'])},
                             'hits': hits})]


# 舊判準(逐字同 test_redproof_0728.py / test_model_key_bianche.py 修前修後),只當對照,不判紅向
def old_detect(groupA, groupB, cells):
    hits = []
    for row in groupA:
        for c in cells:
            va = row.get(c)
            if va in (None, 0):
                continue
            tot = sum(float(x.get(c) or 0) for x in groupA + groupB)
            if abs(float(va) - tot) < 1e-9 and len(groupA) + len(groupB) > 1 and tot != float(va or 0) * 1:
                hits.append((row.get('art'), c, va, tot))
    return hits


def new_detect(groupA, groupB, cells):
    hits = []
    for row in groupA:
        for c in cells:
            va = row.get(c)
            if va in (None, 0):
                continue
            sum_b = sum(float(x.get(c) or 0) for x in groupB)
            if sum_b == 0:
                continue
            tot = sum(float(x.get(c) or 0) for x in groupA + groupB)
            if abs(float(va) - tot) < 1e-9:
                hits.append((row.get('art'), c, va, tot))
    return hits


def split_ab(rows):
    return ([r for r in rows if ARTS[r['art']] == 'jia'], [r for r in rows if ARTS[r['art']] == 'yi'])


def main():
    print('=' * 76)
    print('test_redproof_0728_bianche_e2e — /api/bianche 端到端紅向(取代 ④a-1~④a-4 的恆等式)')
    print('暫存=%s　埠=%s　oracle=%s' % (WORK, sorted(PORTS.values()), ORACLE))
    print('=' * 76)
    db_c, info_c, log_c = seed('collide', True)
    db_k, info_k, log_k = seed('clean', False)
    ok('前提-1 撞名庫種好(同鞋名同 lean 兩個 Model)', bool(info_c) and info_c.get('user') is True
       and len(info_c.get('headers', {})) == 1, str(info_c) if info_c else log_c)
    ok('前提-2 乾淨庫種好(兩個 Model 鞋名不同)', bool(info_k) and info_k.get('user') is True
       and len(info_k.get('headers', {})) == 2, str(info_k) if info_k else log_k)
    if not (info_c and info_k):
        return finish()

    # ── 正向 ──
    pos_c, err, _ = fetch_bianche(db_c, PORTS['pos_collide'], 'none')
    ok('前提-3 撞名庫:隔離服務真打 /api/bianche 取到三顆 ART', pos_c is not None and len(pos_c) == 3,
       err or ['%s=%s' % (r['art'], r.get('total_mp')) for r in pos_c])
    pos_k, err, _ = fetch_bianche(db_k, PORTS['pos_clean'], 'none')
    ok('前提-4 乾淨庫:隔離服務真打 /api/bianche 取到三顆 ART', pos_k is not None and len(pos_k) == 3,
       err or ['%s=%s' % (r['art'], r.get('total_mp')) for r in pos_k])
    if pos_c is None or pos_k is None:
        return finish()
    base_c = obs_row('撞名-oracle', pos_c)
    base_k = obs_row('乾淨-oracle', pos_k)
    ok('撞名-oracle ★撞名庫:端點逐列 total_mp == 種子 oracle(同鞋名的兩個 Model 各算各的,A 沒吃到 B)',
       base_c[0][1], 'hits=%s' % base_c[0][2]['hits'])
    ok('乾淨-oracle 乾淨庫:端點逐列 total_mp == 種子 oracle', base_k[0][1], 'hits=%s' % base_k[0][2]['hits'])
    ok('前提-5 端點每列取數 Model 就是自己那個(model_id 兩個不同、mp_source=model)',
       len(set(r.get('model_id') for r in pos_c)) == 2 and all(r.get('mp_source') == 'model' for r in pos_c),
       [(r['art'], r.get('model_id'), r.get('mp_source')) for r in pos_c])

    # 對照(已污染資料):同一份**真回應**把 A 灌成 A+B → 同一支 oracle 必須抓到;舊判準照實記錄
    inj = [dict(r) for r in pos_c]
    a_rows, b_rows = split_ab(inj)
    a_rows[0]['total_mp'] = round(sum(float(r['total_mp']) for r in inj), 4)
    caught = oracle_detect(inj)
    ok('對照-1 已污染資料(真回應的 A 灌成 A+B):同一支 oracle 抓到且指名 A(不是永遠放行)',
       [h[0] for h in caught] == ['RFART-A01'], 'caught=%s' % caught)
    print('      (記錄)舊判準 old_detect 對同一份已污染資料抓到 %d 格、new_detect 抓到 %d 格'
          '(④a-1 / ④a-3:判準拿來比的合計跟著 A 一起變大,追著自己跑)'
          % (len(old_detect(a_rows, b_rows, ['total_mp'])), len(new_detect(a_rows, b_rows, ['total_mp']))))

    # ── 紅向 V1:破壞下在產品碼(起服務的行程裡換掉 _model_mp_map)──
    red_c, err, patched = fetch_bianche(db_c, PORTS['red_collide'], 'shoe_sum')
    mech = None if patched else ('破壞沒下成功(服務行程沒印 REDPATCHED):%s' % (err or ''))
    if red_c is None and mech is None:
        mech = '紅向那一輪端點沒取到:%s' % err
    v1 = RF.judge('V1 產品 MP 取數改成同鞋名合計(A 吃到 B 的數)', '撞名-oracle',
                  RF.observations(base_c), obs_row('撞名-oracle', red_c) if red_c is not None else [], mech)
    VERDICTS.append(v1)
    print('  ' + v1.line())
    if red_c is not None:
        print('      紅向那一輪端點:%s' % ['%s=%s' % (r['art'], r.get('total_mp')) for r in red_c])
        print('      紅向那一輪 oracle 不符:%s' % oracle_detect(red_c))
        a2, b2 = split_ab(red_c)
        ok('對照-2 (記錄④a-1/④a-3 在真端點上重現)產品真的被污染時,舊判準 old_detect / new_detect 仍回 0 格',
           len(old_detect(a2, b2, ['total_mp'])) == 0 and len(new_detect(a2, b2, ['total_mp'])) == 0,
           'old=%s new=%s' % (old_detect(a2, b2, ['total_mp']), new_detect(a2, b2, ['total_mp'])))
    ok('V1 ★紅向:產品取數鍵退回鞋名(同鞋名 MP 合計)→ 撞名-oracle 必須翻紅(紅向框架判有效)', v1.counted, v1.why)

    # 對照-3:同一個破壞在乾淨庫上不顯形 = 撞名資料是這條紅向的必要基準(不是任何資料都測得到)
    red_k, err, patched_k = fetch_bianche(db_k, PORTS['red_clean'], 'shoe_sum')
    same = red_k is not None and obs_row('乾淨-oracle', red_k) == base_k
    ok('對照-3 同一個破壞(已下成功=%s)在乾淨庫上端點輸出不變 —— 鞋名不撞就沒有東西可吃,撞名庫才測得到' % patched_k,
       patched_k and same, err or 'red=%s' % (['%s=%s' % (r['art'], r.get('total_mp')) for r in red_k] if red_k else None))
    return finish()


def finish():
    print('\n' + '=' * 76)
    print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
    print('紅向框架:' + RF.summary(VERDICTS))
    print('=' * 76)
    import shutil
    shutil.rmtree(WORK, ignore_errors=True)
    return 0 if (FAIL == 0 and VERDICTS and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
