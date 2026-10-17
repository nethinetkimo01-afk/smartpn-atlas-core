# -*- coding: utf-8 -*-
"""規格書修正單_20261009_ART一對多Model的處置 條 2 / 驗收 (f):
同一個 ART 掛第二個 Model 時當場擋下,訊息指名它現在掛在哪一個;搬移(換家)不受影響。
隔離:臨時庫(不碰任何站的庫)。含紅向(把守門換成空函式,斷言必須變紅,證明斷言真的在測東西)。"""
import os, sys, tempfile, sqlite3, importlib

tmp = tempfile.mkdtemp(prefix='art1m_')
os.environ['ATLAS_DB'] = os.path.join(tmp, 'a.db')
os.environ['SKIP_SCHEMA_GUARD'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import database as db  # noqa: E402
import migrate  # noqa: E402

db.init_db()
c = sqlite3.connect(os.environ['ATLAS_DB']); migrate.apply_all(c, verbose=False); c.commit()
ids = {}
for k, n in (('M-A', '甲鞋型'), ('M-B', '乙鞋型')):
    ids[k] = c.execute("INSERT INTO model (model_key, display_name, created_by) VALUES (?,?,?)", (k, n, 't')).lastrowid
c.commit(); c.close()
R = []
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


def ck(name, ok, got=''):
    R.append(bool(ok)); print(('[OK]  ' if ok else '[RED] ') + name + ('' if ok else '   ← ' + str(got)[:300]))


r1 = db.add_art_to_model(ids['M-A'], 'TA-1', 60, 't')
ck('第一次把 TA-1 掛到甲鞋型:成功', r1.get('ok'), r1)
r2 = db.add_art_to_model(ids['M-B'], 'TA-1', 60, 't')
ck('再掛到乙鞋型:被擋(ok=False、code=ART_IN_OTHER_MODEL)', r2.get('ok') is False and r2.get('code') == 'ART_IN_OTHER_MODEL', r2)
# 紅向框架基準:「新 ART 先掛甲、再掛乙」那一步的產品回傳(紅向用同形狀的 TA-3 重做一次)
base_obs = RF.observations([('second', r2.get('code') == 'ART_IN_OTHER_MODEL', (r2.get('ok'), r2.get('code')))])
ck('訊息指名現在掛在「甲鞋型」', '甲鞋型' in (r2.get('error') or ''), r2)
ck('大小寫/空白不同也擋(ta-1 )', db.add_art_to_model(ids['M-B'], ' ta-1 ', 60, 't').get('code') == 'ART_IN_OTHER_MODEL')
c = sqlite3.connect(os.environ['ATLAS_DB'])
n = c.execute("select count(distinct model_id) from ob_articles where upper(trim(art))='TA-1'").fetchone()[0]
ck('擋下後庫裡 TA-1 仍只掛在 1 個 Model', n == 1, n)
r3 = db.add_art_to_model(ids['M-A'], 'TA-1', 60, 't')
ck('同一個 Model 重複新增:仍是原本的「已經有」訊息(不被新規則蓋掉)', r3.get('ok') is False and '已經有' in (r3.get('error') or ''), r3)
hid = c.execute("select header_id from ob_articles where art='TA-1'").fetchone()[0]
r4 = db.transfer_arts([{'art': 'TA-1', 'header_id': hid}], to_model_id=ids['M-B'], user='t')
ck('搬移(換家):成功,搬完只掛在乙鞋型', r4.get('ok') and c.execute("select model_id from ob_articles where art='TA-1'").fetchone()[0] == ids['M-B'], r4)
# 搬移造成「兩個 Model」要擋:TA-2 同時有兩列,分屬兩個 Model(模擬舊資料),只搬其中一列到第三個以外
db.add_art_to_model(ids['M-A'], 'TA-2', 60, 't')
c.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)", (hid, 'TA-2', ids['M-B'])); c.commit()
h2 = c.execute("select header_id from ob_articles where art='TA-2' and model_id=?", (ids['M-A'],)).fetchone()[0]
c.execute("INSERT INTO model (model_key, display_name, created_by) VALUES ('M-C','丙鞋型','t')"); c.commit()
mc = c.execute("select id from model where model_key='M-C'").fetchone()[0]
r5 = db.transfer_arts([{'art': 'TA-2', 'header_id': h2}], to_model_id=mc, user='t')
ck('搬移也守同一條:TA-2 另一列還在乙鞋型,把這列搬去丙鞋型 → 被擋並指名乙鞋型',
   r5.get('ok') is False and r5.get('code') == 'ART_IN_OTHER_MODEL' and '乙鞋型' in (r5.get('error') or ''), r5)
ck('被擋後這列仍在甲鞋型(整批回滾,沒有搬一半)', c.execute("select model_id from ob_articles where art='TA-2' and header_id=?", (h2,)).fetchone()[0] == ids['M-A'])
c.close()
# 紅向:把守門換成空函式 ⇒ 第二次掛上去必須成功(= 斷言會紅,證明上面那條「被擋」不是永遠綠)
orig = db._art_other_model
db._art_other_model = lambda *a, **k: None
mech = None if db._art_other_model is not orig else '_art_other_model 沒被換掉'
r6 = db.add_art_to_model(ids['M-A'], 'TA-3', 60, 't')
r7 = db.add_art_to_model(ids['M-B'], 'TA-3', 60, 't')
db._art_other_model = orig
ck('紅向:守門失效時,第二個 Model 會掛成功(斷言會紅)', r6.get('ok') and r7.get('ok'), (r6, r7))
v = RF.judge('紅向 守門換成空函式', 'second', base_obs,
             [('second', r7.get('code') == 'ART_IN_OTHER_MODEL', (r7.get('ok'), r7.get('code')))], mech)
print('  ' + v.line())
ck('紅向框架判有效:紅向 守門換成空函式', v.counted, v.why)
print('紅向框架:' + RF.summary([v]))
print('=' * 50)
print('通過 %d / %d' % (sum(R), len(R)))
sys.exit(0 if all(R) else 1)
