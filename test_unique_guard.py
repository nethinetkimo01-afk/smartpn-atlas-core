# -*- coding: utf-8 -*-
"""防呆:Model + ART + EOLR 唯一值不得建出第二筆(規格書修正單_20261012_唯一值重複的匯入處置與防呆_v2 條 6;資料優先序 條 1、2)。

  一 各寫入路徑(函式層):建 Model / 掛 ART / ART 移轉 / 改 Model 編號 / 改 header EOLR → 唯一值已存在一律擋,訊息指名已存在於哪一筆
  二 資料庫兜底(觸發器 M059):直接 SQL 寫入也擋(INSERT / UPDATE model_id / UPDATE eolr)
  三 另存新檔、分區匯入:這兩條路不新增也不改 (Model, ART, EOLR);前後唯一值快照逐筆相同
  四 API 層:直呼 API 擋下回 409(不得 200),body 指名已存在於哪一筆;非重複照常 200
  五 畫面層:真瀏覽器,manager 在 ie-list 新增重複 ART / 建重複 Model → 畫面訊息指名已存在於哪一筆
  六 紅向:拿掉全部檢查(觸發器 + 函式檢查)→ 同樣的操作能建出重複(證明上面的「擋」不是永遠綠)
隔離:臨時庫 + 隔離 serve.py;不碰任何站的庫。
  python test_unique_guard.py
"""
import json as _j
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
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PW = 'uguard2026'
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def fresh_db(tag):
    p = os.path.join(tempfile.mkdtemp(prefix='uguard_%s_' % tag), 'a.db')
    return p


def snapshot(path):
    c = sqlite3.connect(path)
    r = sorted(c.execute("select a.model_id, upper(trim(a.art)), h.eolr, a.header_id from ob_articles a join ob_header h on h.id=a.header_id where a.model_id is not null").fetchall())
    c.close()
    return r


def dup_count(path):
    c = sqlite3.connect(path)
    n = c.execute("select count(*) from (select a.model_id, upper(trim(a.art)) k, h.eolr e, count(*) n from ob_articles a join ob_header h on h.id=a.header_id where a.model_id is not null group by 1,2,3 having n>1)").fetchone()[0]
    c.close()
    return n


def raw_header(path, eolr):
    c = sqlite3.connect(path)
    h = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('x',?,1,'t','t')", (eolr,)).lastrowid
    c.commit(); c.close()
    return h


def main():
    sys.path.insert(0, FB)
    P = fresh_db('a')
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(P); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    trg = [r[0] for r in sqlite3.connect(P).execute("select name from sqlite_master where type='trigger' and name like '%unique%'")]
    ck('前提:M059 三個唯一值觸發器都在', len(trg) == 3, trg)
    A = db.create_model('UG-A', '甲鞋型', 'mgr')['model_id']
    B = db.create_model('UG-B', '乙鞋型', 'mgr')['model_id']
    r = db.add_art_to_model(A, 'UG-1', 60, 'mgr')
    ck('前提:第一次掛 UG-1@60 成功', r.get('ok'), r)
    hA60 = r['header_id']

    # ── 一 函式層 ──
    r = db.add_art_to_model(A, 'ug-1 ', 60, 'mgr')
    ck('一-1 掛 ART:同 Model+ART+EOLR 再掛 → 擋,code=UNIQUE_DUP', r.get('ok') is False and r.get('code') == 'UNIQUE_DUP', r)
    e = r.get('error') or ''
    ck('一-1b 訊息指名已存在於哪一筆(Model 編號、鞋型、ART、EOLR、header)', all(x in e for x in ('UG-A', '甲鞋型', 'UG-1', 'EOLR 60', 'header #%d' % hA60)), e)
    ck('一-1c existing 欄位帶結構化資料', (r.get('existing') or {}).get('header_id') == hA60 and r['existing'].get('eolr') == 60, r)
    r = db.add_art_to_model(A, 'UG-1', 120, 'mgr')
    ck('一-2 同 Model 同 ART 不同 EOLR:既有規則仍擋(ART_DUP_IN_MODEL),且指名', r.get('ok') is False and r.get('code') == 'ART_DUP_IN_MODEL' and 'UG-A' in (r.get('error') or ''), r)
    r = db.create_model('UG-A', '別的', 'mgr')
    ck('一-3 建 Model:編號已存在 → 擋,code=MODEL_KEY_DUP,指名已存在的 Model', r.get('ok') is False and r.get('code') == 'MODEL_KEY_DUP' and '甲鞋型' in (r.get('error') or '') and 'model_id=%d' % A in (r.get('error') or ''), r)
    r = db.update_model(B, model_key='UG-A', user='mgr')
    ck('一-4 改 Model 編號撞名 → 擋,code=MODEL_KEY_DUP,指名', r.get('ok') is False and r.get('code') == 'MODEL_KEY_DUP' and '甲鞋型' in (r.get('error') or ''), r)
    # 移轉:A 已有 ZZ-1@60;另有一列未歸屬的 ZZ-1@60(舊資料形狀),搬進 A 會出現第二筆
    db.add_art_to_model(A, 'ZZ-1', 60, 'mgr')
    r0 = db.create_ie_record('ZZ-1', 'legacy', 60)
    r = db.transfer_arts([{'art': 'ZZ-1', 'header_id': r0['header_id']}], to_model_id=A, user='mgr')
    ck('一-5 ART 移轉:搬進去會讓目標 Model 出現第二筆 → 整批擋,code=UNIQUE_DUP,指名', r.get('ok') is False and r.get('code') == 'UNIQUE_DUP' and 'UG-A' in (r.get('error') or ''), r)
    ck('一-5b 被擋後那列仍未歸屬(沒搬一半)', sqlite3.connect(P).execute('select model_id from ob_articles where header_id=?', (r0['header_id'],)).fetchone()[0] is None)
    r = db.transfer_arts([{'art': 'ZZ-1', 'header_id': r0['header_id']}], new_model={'model_key': 'UG-B', 'display_name': 'x'}, user='mgr')
    ck('一-6 移轉時「新建 Model」撞編號 → 擋(不再默默改用既有那個),code=MODEL_KEY_DUP', r.get('ok') is False and r.get('code') == 'MODEL_KEY_DUP', r)
    # 改 EOLR:A 底下 QQ-1@60,另有 QQ-1@120(不同 EOLR 合法);把 120 那顆改成 60 → 擋
    db.add_art_to_model(A, 'QQ-1', 60, 'mgr')
    h120 = raw_header(P, 120)
    c = sqlite3.connect(P); c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (h120, 'QQ-1', A)); c.commit(); c.close()
    r = db.update_ie_header_eolr(h120, 60)
    ck('一-7 改 header EOLR 會造成重複 → 擋,code=UNIQUE_DUP,指名', r.get('ok') is False and r.get('code') == 'UNIQUE_DUP' and 'QQ-1' in (r.get('error') or '') and 'UG-A' in (r.get('error') or ''), r)
    ck('一-7b 被擋後 EOLR 仍是 120', sqlite3.connect(P).execute('select eolr from ob_header where id=?', (h120,)).fetchone()[0] == 120)
    r = db.update_ie_header_eolr(h120, 60) if False else db.add_art_to_model(B, 'UG-NEW', 60, 'mgr')
    ck('一-8 對照組:不重複的新 ART 照常成功', r.get('ok'), r)
    ck('一-9 全程庫內唯一值重複數 = 0', dup_count(P) == 0, dup_count(P))
    # ── 新 key:Model 欄為空(規格書修正單_Model欄匯空值 條 3)—— key = (空, ART, EOLR);Model 是 model.id,空字串的 Model 可以有很多筆 ──
    c = sqlite3.connect(P)
    b1 = c.execute("insert into model(model_key, display_name, created_by) values('', '空甲鞋', 'imp')").lastrowid
    b2 = c.execute("insert into model(model_key, display_name, created_by) values('', '空乙鞋', 'imp')").lastrowid
    c.commit(); c.close()
    ck('一-10 Model 欄為空的 Model 可以有很多筆(M060 部分唯一索引只管非空)', b1 and b2 and b1 != b2)
    rb = db.add_art_to_model(b1, 'BL-1', 60, 'mgr')
    ck('一-11 Model 欄為空的 Model 可掛 ART', rb.get('ok'), rb)
    rb2 = db.add_art_to_model(b1, 'bl-1 ', 60, 'mgr')
    ck('一-12 新 key (空,ART,EOLR):同一個空 Model 再掛同 ART+EOLR → 擋,指名『—』與鞋型名', rb2.get('code') == 'UNIQUE_DUP' and '—' in rb2.get('error', '') and '空甲鞋' in rb2.get('error', ''), rb2)
    rb3 = db.add_art_to_model(b2, 'BL-1', 60, 'mgr')
    ck('一-13 另一個空 Model 再掛同一個 ART → 擋(一個 ART 只能在一個 Model),指名現在掛在哪', rb3.get('code') == 'ART_IN_OTHER_MODEL' and '空甲鞋' in rb3.get('error', ''), rb3)
    rc = db.create_model('UG-A', '別的', 'mgr')
    ck('一-14 非空的 Model 編號仍不得重複(部分唯一索引)', rc.get('code') == 'MODEL_KEY_DUP', rc)
    c = sqlite3.connect(P)
    try:
        c.execute("insert into ob_articles(header_id, art, model_id) values(?,?,?)", (rb['header_id'], 'bl-1', b1)); c.commit(); got = None
    except sqlite3.IntegrityError as ex:
        got = str(ex)
    c.close()
    ck('一-15 觸發器對新 key 同樣兜底(直接 SQL 在空 Model 重複掛同 ART+EOLR 也擋)', got and 'UNIQUE_DUP' in got, got)
    ck('一-16 新 key 之後庫內唯一值重複數仍 = 0', dup_count(P) == 0, dup_count(P))

    # ── 二 資料庫兜底(直接 SQL,繞過函式檢查)──
    hX = raw_header(P, 60)
    c = sqlite3.connect(P)
    for label, sql, args in (
            ('INSERT 重複', "insert into ob_articles(header_id,art,model_id) values(?,?,?)", (hX, 'ug-1', A)),
    ):
        try:
            c.execute(sql, args); c.commit(); got = None
        except sqlite3.IntegrityError as ex:
            got = str(ex)
        ck('二-1 觸發器擋直接 %s(訊息帶 UNIQUE_DUP)' % label, got and 'UNIQUE_DUP' in got, got)
    c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,NULL)", (hX, 'UG-1')); c.commit()
    try:
        c.execute("update ob_articles set model_id=? where header_id=? and art='UG-1'", (A, hX)); c.commit(); got = None
    except sqlite3.IntegrityError as ex:
        got = str(ex)
    ck('二-2 觸發器擋直接 UPDATE model_id 造成重複', got and 'UNIQUE_DUP' in got, got)
    try:
        c.execute("update ob_header set eolr=60 where id=?", (h120,)); c.commit(); got = None
    except sqlite3.IntegrityError as ex:
        got = str(ex)
    ck('二-3 觸發器擋直接 UPDATE ob_header.eolr 造成重複', got and 'UNIQUE_DUP' in got, got)
    c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (hX, 'OTHER-1', B)); c.commit()
    ck('二-4 對照組:不重複的直接寫入不被擋', True)
    c.close()
    ck('二-5 兜底後庫內唯一值重複數仍 = 0', dup_count(P) == 0, dup_count(P))

    # ── 三 另存新檔、分區匯入:不動唯一值 ──
    snap0 = snapshot(P)
    s1 = db.create_model_ie_stage(A, '另存測試', None, 'mgr')
    try:
        s2 = db.import_model_ie_zone(B, 60, 'cutting', '裁斷機', A, user='mgr')
    except Exception as ex:                                     # noqa: BLE001
        s2 = {'ok': False, 'error': 'EXC %s' % ex}
    ck('三-1 另存新檔與分區匯入都執行過(結果不論成敗,不得丟例外)', isinstance(s1, dict) and isinstance(s2, dict) and 'EXC' not in str(s2.get('error', '')), (s1, s2))
    ck('三-2 兩條路前後:(Model, ART, EOLR) 唯一值快照逐筆相同——它們不新增也不修改唯一值', snapshot(P) == snap0, (len(snap0), len(snapshot(P))))

    # ── 四 API 層 + 五 畫面層(隔離 server)──
    from playwright.sync_api import sync_playwright
    db.create_user('mgr', '王經理', 'manager', PW)
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=P, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=2); break
            except Exception:
                time.sleep(0.5)
        rq = urllib.request.Request(base + '/api/login', method='POST', headers={'Content-Type': 'application/json'}, data=_j.dumps({'username': 'mgr', 'password': PW}).encode())
        with urllib.request.urlopen(rq) as f:
            ckie = (f.getheader('Set-Cookie') or '').split(';')[0]

        def call(path, method='POST', body=None):
            rq = urllib.request.Request(base + path, method=method, data=_j.dumps(body or {}).encode(), headers={'Content-Type': 'application/json', 'Cookie': ckie})
            try:
                with urllib.request.urlopen(rq) as f:
                    return f.status, _j.loads(f.read().decode())
            except urllib.error.HTTPError as ex:
                return ex.code, _j.loads(ex.read().decode() or '{}')
        st, j = call('/api/model/%d/add_art' % A, body={'art': 'UG-1', 'eolr': 60})
        ck('四-1 直呼 API 掛重複 ART → HTTP 409(不是 200),body 指名', st == 409 and j.get('ok') is False and 'UG-A' in (j.get('error') or '') and 'header #%d' % hA60 in (j.get('error') or ''), (st, j))
        st, j = call('/api/model/create', body={'model_key': 'UG-A', 'display_name': 'z'})
        ck('四-2 直呼 API 建重複 Model → 409,指名', st == 409 and j.get('code') == 'MODEL_KEY_DUP' and '甲鞋型' in (j.get('error') or ''), (st, j))
        st, j = call('/api/ie/transfer_art', body={'items': [{'art': 'ZZ-1', 'header_id': r0['header_id']}], 'to_model_id': A})
        ck('四-3 直呼 API 移轉造成重複 → 409,指名', st == 409 and j.get('code') == 'UNIQUE_DUP' and 'UG-A' in (j.get('error') or ''), (st, j))
        st, j = call('/api/model/%d' % B, method='PUT', body={'model_key': 'UG-A'})
        ck('四-4 直呼 API 改 Model 編號撞名 → 409,指名', st == 409 and j.get('code') == 'MODEL_KEY_DUP', (st, j))
        st, j = call('/api/ie/%d/update_eolr' % h120, body={'eolr': 60})
        ck('四-5 直呼 API 改 EOLR 造成重複 → 409,指名', st == 409 and j.get('code') == 'UNIQUE_DUP' and 'UG-A' in (j.get('error') or ''), (st, j))
        st, j = call('/api/model/%d/add_art' % B, body={'art': 'UG-OK', 'eolr': 60})
        ck('四-6 對照組:不重複的掛 ART → 200 且 ok', st == 200 and j.get('ok') is True, (st, j))
        ck('四-7 API 擋下之後庫內唯一值重複數仍 = 0', dup_count(P) == 0, dup_count(P))

        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_context(viewport={'width': 1500, 'height': 1000}).new_page()
            pg.goto(base + '/login', wait_until='domcontentloaded')
            pg.locator('#username').fill('mgr'); pg.locator('#password').fill(PW)
            pg.click('button[type=submit]'); pg.wait_for_timeout(1200)
            pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(1000)
            pg.evaluate('()=>{ctxAddArt(%d);}' % A)
            pg.wait_for_selector('#atlas-dlg-input')
            pg.fill('#atlas-dlg-input', 'UG-1')
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1200)
            txt = pg.locator('#msg').inner_text()
            ck('五-1 畫面:新增重複 ART → 提示指名已存在於哪一筆(Model、ART、EOLR、header),不是只說失敗',
               all(x in txt for x in ('UG-A', 'UG-1', 'EOLR 60', 'header #%d' % hA60)), txt)
            pg.evaluate("()=>{ctxNewModel('甲鞋型');}")
            pg.wait_for_selector('#atlas-dlg-input')
            pg.fill('#atlas-dlg-input', 'UG-A')
            pg.click('#atlas-dlg-ok'); pg.wait_for_timeout(1200)
            txt2 = pg.locator('#msg').inner_text()
            ck('五-2 畫面:建重複 Model → 提示指名已存在的 Model(編號、鞋型、model_id)', all(x in txt2 for x in ('UG-A', '甲鞋型', 'model_id=%d' % A)), txt2)
            br.close()
        ck('五-3 畫面操作後庫內唯一值重複數仍 = 0', dup_count(P) == 0, dup_count(P))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    # ── 六 紅向:拿掉全部檢查 → 重複能被建出來 ──
    # 紅向框架:正向基準 = 同一串動作在「檢查都在」的新庫跑一次(直接 SQL 那筆會被觸發器擋)
    PB = fresh_db('redbase')
    os.environ['ATLAS_DB'] = PB
    db.DB_PATH = PB
    migrate.DB = PB
    db.init_db()
    c = sqlite3.connect(PB); migrate.apply_all(c, verbose=False); c.commit(); c.close()
    mb = db.create_model('RD-A', 'r', 'mgr')['model_id']
    rb1 = db.add_art_to_model(mb, 'RD-1', 60, 'mgr')
    c = sqlite3.connect(PB)
    hb = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('x',60,1,'t','t')").lastrowid
    try:
        c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (hb, 'RD-1', mb)); c.commit(); blk = None
    except sqlite3.IntegrityError as ex:
        blk = 'UNIQUE_DUP' in str(ex)
    c.close()
    base_obs = RF.observations([('六-1', dup_count(PB) == 0, (bool(rb1.get('ok')), blk, dup_count(PB)))])
    P2 = fresh_db('red')
    c = sqlite3.connect(P2); c.close()
    os.environ['ATLAS_DB'] = P2
    db.DB_PATH = P2
    migrate.DB = P2
    db.init_db()
    c = sqlite3.connect(P2); migrate.apply_all(c, verbose=False)
    for t in ('trg_ob_articles_unique_ins', 'trg_ob_articles_unique_upd', 'trg_ob_header_unique_eolr'):
        c.execute('DROP TRIGGER IF EXISTS ' + t)
    c.commit(); c.close()
    orig = db._unique_find
    db._unique_find = lambda *a, **k: None
    mech = None if db._unique_find is not orig else '_unique_find 沒被換掉'
    if sqlite3.connect(P2).execute("select count(*) from sqlite_master where type='trigger' and name like '%unique%'").fetchone()[0]:
        mech = '唯一值觸發器沒拿掉'
    ma = db.create_model('RD-A', 'r', 'mgr')['model_id']
    r1 = db.add_art_to_model(ma, 'RD-1', 60, 'mgr')
    c = sqlite3.connect(P2)
    hh = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('x',60,1,'t','t')").lastrowid
    try:
        c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (hh, 'RD-1', ma)); c.commit(); rblk = None
    except sqlite3.IntegrityError as ex:
        rblk = 'UNIQUE_DUP' in str(ex)
    c.close()
    db._unique_find = orig
    v = RF.judge('六-1 拿掉觸發器與函式檢查', '六-1', base_obs, [('六-1', dup_count(P2) == 0, (bool(r1.get('ok')), rblk, dup_count(P2)))], mech)
    print('  ' + v.line())
    ck('紅向框架判有效:六-1 拿掉觸發器與函式檢查', v.counted, v.why)
    ck('六-1 紅向:拿掉觸發器與函式檢查 → 同 Model+ART+EOLR 真的能建出第二筆(證明上面的擋不是永遠綠)', r1.get('ok') and dup_count(P2) == 1, dup_count(P2))
    c = sqlite3.connect(P2); migrate.apply_all(c, verbose=False)
    c.executescript(''.join(s_ + ';' for m in migrate.MIGRATIONS if m['id'] == 'M059' for s_ in m['sql']))
    c.commit()
    try:
        c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (hh, 'RD-1-X', ma)); c.commit(); ok_after = True
    except sqlite3.IntegrityError:
        ok_after = False
    c.close()
    ck('六-2 把觸發器裝回去,不重複的寫入仍可(裝回只擋之後的重複,不回溯動既有列)', ok_after)

    print('=' * 50)
    print('唯一值防呆:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary([v]))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
