# -*- coding: utf-8 -*-
"""derive_models_from_fob 的唯一值跳過邏輯(工單 20261012_上線前修正與129安裝 第六項;防呆 v2 條 6):
  FOB 對照要把『未歸屬的 ART』掛到某個 Model 時,若該 Model 已有同 ART 同 EOLR → 先到先留,這一筆不掛、列入回報(不合併、不覆蓋、不讓整批失敗)。
  一 一般 ART 照常掛上;重複的那筆被跳過並指名保留的是哪個 header;庫內唯一值重複 = 0;整批 ok
  二 紅向 A:拿掉函式層的跳過邏輯、觸發器還在 → 資料庫兜底擋下(整批 ok=False),庫內仍無重複
  三 紅向 B:拿掉跳過邏輯 + 觸發器 → 真的建出重複(證明一的『不重複』不是永遠綠)
隔離:臨時庫。  python test_derive_fob_unique.py"""
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def judge(name, target, base_obs, red_rows, mech=None):
    v = RF.judge(name, target, base_obs, red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)


def rows_of(r, path):
    """被測行為:derive_models_from_fob 回傳的 ok、跳過筆數,與庫裡唯一值重複數。"""
    n = dup_count(path)
    return [('一-1', r.get('ok') is True, (r.get('ok'), r.get('unique_dup_count'))), ('一-5', n == 0, n)]


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


P = os.path.join(tempfile.mkdtemp(prefix='fobd_'), 'a.db')
os.environ['ATLAS_DB'] = P
os.environ['SKIP_SCHEMA_GUARD'] = '1'
import database as db  # noqa: E402
import migrate  # noqa: E402


def fresh(path, drop_triggers=False):
    for s in ('', '-wal', '-shm'):
        if os.path.exists(path + s):
            os.remove(path + s)
    db.DB_PATH = path
    migrate.DB = path
    db.init_db()
    c = sqlite3.connect(path); migrate.apply_all(c, verbose=False)
    if drop_triggers:
        for t in ('trg_ob_articles_unique_ins', 'trg_ob_articles_unique_upd', 'trg_ob_header_unique_eolr'):
            c.execute('DROP TRIGGER IF EXISTS ' + t)
    c.commit()
    # 場景:Model MD 已有 DV-1@60(header hA);另一個 header hB(同 60)有未歸屬的 DV-1(重複)與 DV-2(一般);FOB 把三筆都對到 MD
    md = db.create_model('MD', '丁鞋型', 'mgr')['model_id']
    rA = db.add_art_to_model(md, 'DV-1', 60, 'mgr')
    r = db.create_ie_record('DV-1', '丁鞋型', 60)
    hB = r['header_id']
    c.execute("insert or ignore into ob_articles(header_id, art) values(?,?)", (hB, 'DV-2'))
    for a_ in ('DV-1', 'DV-2'):
        c.execute("insert into ds02_fob(art, model_no, model_name) values(?,?,?)", (a_, 'MD', '丁鞋型'))
    c.commit(); c.close()
    return md, rA['header_id'], hB


def dup_count(path):
    c = sqlite3.connect(path)
    n = c.execute("select count(*) from (select 1 from ob_articles a join ob_header h on h.id=a.header_id where a.model_id is not null group by a.model_id,upper(trim(a.art)),h.eolr having count(*)>1)").fetchone()[0]
    c.close()
    return n


md, hA, hB = fresh(P)
r = db.derive_models_from_fob(user='t')
ck('一-1 整批 ok(重複的那筆不讓整批失敗)', r.get('ok') is True, r)
ck('一-2 重複的 DV-1 被跳過並列入回報,指名保留的是哪個 header', r.get('unique_dup_count') == 1 and r['unique_dup_skipped'][0]['existing']['header_id'] == hA and r['unique_dup_skipped'][0]['art'] == 'DV-1', r.get('unique_dup_skipped'))
c = sqlite3.connect(P)
mid_of = c.execute("select model_id from ob_articles where art='DV-2'").fetchone()[0]
ck('一-3 一般 ART(DV-2)照常掛上 Model MD', mid_of == md and r.get('arts_assigned') == 1, (mid_of, r.get('arts_assigned')))
ck('一-4 被跳過的那筆仍未歸屬(沒被合併、沒被覆蓋)', c.execute("select model_id from ob_articles where header_id=? and art='DV-1'", (hB,)).fetchone()[0] is None)
ck('一-5 庫內唯一值重複 = 0', dup_count(P) == 0, dup_count(P))
c.close()
base_obs = RF.observations(rows_of(r, P))

# 二 紅向 A:拿掉跳過邏輯,觸發器還在
P2 = os.path.join(tempfile.mkdtemp(prefix='fobd2_'), 'b.db')
os.environ['ATLAS_DB'] = P2
md2, hA2, hB2 = fresh(P2)
orig = db._unique_find
db._unique_find = lambda *a, **k: None
mechA = None if db._unique_find is not orig else '_unique_find 沒被換掉'
rr = db.derive_models_from_fob(user='t')
db._unique_find = orig
judge('二 紅向 A:拿掉函式層跳過邏輯(觸發器還在)', ('一-1', '一-5'), base_obs, rows_of(rr, P2), mechA)
ck('二 紅向 A:拿掉函式層跳過邏輯 → 資料庫觸發器兜底擋下(ok=False),庫內仍無重複', rr.get('ok') is False and dup_count(P2) == 0, (rr, dup_count(P2)))

# 三 紅向 B:拿掉跳過邏輯 + 觸發器
P3 = os.path.join(tempfile.mkdtemp(prefix='fobd3_'), 'c.db')
os.environ['ATLAS_DB'] = P3
md3, hA3, hB3 = fresh(P3, drop_triggers=True)
db._unique_find = lambda *a, **k: None
mechB = None if db._unique_find is not orig else '_unique_find 沒被換掉'
c = sqlite3.connect(P3)
if c.execute("select count(*) from sqlite_master where type='trigger' and name in ('trg_ob_articles_unique_ins','trg_ob_articles_unique_upd','trg_ob_header_unique_eolr')").fetchone()[0]:
    mechB = '觸發器沒拿掉'
c.close()
r3 = db.derive_models_from_fob(user='t')
db._unique_find = orig
judge('三 紅向 B:拿掉跳過邏輯 + 觸發器', '一-5', base_obs, rows_of(r3, P3), mechB)
ck('三 紅向 B:拿掉跳過邏輯與觸發器 → 真的建出重複(證明一的「不重複」不是永遠綠)', r3.get('ok') is True and dup_count(P3) == 1, (r3.get('ok'), dup_count(P3)))
print('=' * 50)
print('derive_models_from_fob 唯一值:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if all(RES) else 1)
