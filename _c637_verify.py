# -*- coding: utf-8 -*-
"""★C-637 後端層先驗:`list_ie_models()` 只列【真的存在的 EOLR 版本】。
★★這一支是【工具/查詢層】的驗,★不是畫面證據 —— 畫面證據走 s14_run.py --act 9。
★用【上一輪真畫面跑出來的隔離庫】的複本(不動原檔、不種資料進被測庫)。
"""
import os, shutil, sqlite3, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    tempfile.gettempdir(), 'sim7_5140.db')
WORK = os.path.join(tempfile.gettempdir(), '_c637_work.db')
shutil.copyfile(SRC, WORK)
os.environ['ATLAS_DB'] = WORK
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import database as db
db.DB_PATH = WORK
for _n in ('DB', 'DBFILE', 'DB_FILE'):
    if hasattr(db, _n):
        setattr(db, _n, WORK)

def rows_of(mk):
    r = db.list_ie_models()
    for b in r['models']:
        if b['model_key'] == mk:
            return b
    return None

fails = []
def chk(tag, got, want):
    ok = (got == want)
    print(('★過  ' if ok else '★★不過') + ' %-28s 實得 %r  應為 %r' % (tag, got, want))
    if not ok:
        fails.append(tag)

print('== 被測庫 %s' % WORK)
c = sqlite3.connect(WORK)
ver = {r[0]: r[1] for r in c.execute(
    'SELECT p.model_id, a.eolr FROM model_ie_row_actual a '
    'JOIN model_ie_process p ON p.id=a.row_id GROUP BY p.model_id, a.eolr')}
print('== DB 上 row_actual 的版本分佈 %r' % ver)
print('== stage_approved %r' % list(c.execute('SELECT model_id,eolr FROM model_ie_stage_approved')))

# ① 只有 120 一版 → 一列
b1 = rows_of('GD-M1')
chk('GD-M1 列數(只有 120 一版)', len(b1['rows']), 1)
chk('GD-M1 那一列的 EOLR', [r['eolr'] for r in b1['rows']], [120])

# ② 一版都沒有(GD-M2 從頭到尾沒存過)→ 一列、EOLR None、三欄空白
b2 = rows_of('GD-M2')
chk('GD-M2 列數(0 版)', len(b2['rows']), 1)
chk('GD-M2 那一列的 EOLR', [r['eolr'] for r in b2['rows']], [None])
chk('GD-M2 三欄', [b2['rows'][0][s] for s in ('cutting', 'stitching', 'assembly')],
    [None, None, None])

# ③ ★基準不為 0(D4):GD-M1 那一列的針車欄有數字
st = b1['rows'][0]['stitching']
chk('GD-M1 針車欄不是 None(基準>0)', (st is not None and st > 0), True)

# ④ 兩版都有 → 兩列(★在【複本】上補一筆 60 的實際人數當 fixture,★不動被測產品庫)
rid = c.execute('SELECT p.id FROM model_ie_process p WHERE p.model_id=1 LIMIT 1').fetchone()[0]
c.execute('INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators,updated_by)'
          ' VALUES(?,?,?,?)', (rid, 60, 1.0, '_c637_fixture'))
c.commit()
b1b = rows_of('GD-M1')
chk('GD-M1 列數(60+120 兩版)', len(b1b['rows']), 2)
chk('GD-M1 兩列的 EOLR', [r['eolr'] for r in b1b['rows']], [60, 120])
c.close()

print('\n★★RC=%d;不過的項 %r' % (1 if fails else 0, fails))
sys.exit(1 if fails else 0)
