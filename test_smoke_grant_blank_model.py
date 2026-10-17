# -*- coding: utf-8 -*-
"""冒煙五條的臨時 editor 分派在『Model 欄全空』的庫上要成立(夜間工單 20261012 演練 3 實得的真缺陷):
  指派前置條件(Model 與 ART 都要有)上線後,Model 欄匯空值的庫裡沒有任何型體可經指派 API 派出去;
  原本冒煙走 `assign_model_to_user` ⇒ 冒煙3-0 紅 ⇒ ⑦ 判紅 ⇒ 129 首裝被自己的冒煙擋掉並自動還原。
  一 冒煙的 _grant 在 Model 欄為空、有 ART 的庫上成功分派(寫 ie_assignments),_revoke 逐列刪乾淨
  二 對照:同一個 Model 走指派 API 函式 → 仍被擋(code=ASSIGN_PRECONDITION)——指派前置條件那道閘一個字沒放寬
  三 紅向:把 _grant 換回舊作法(走指派 API 函式)→ 在這種庫上分派失敗(證明一的成功是新作法帶來的)
隔離:臨時庫。  python test_smoke_grant_blank_model.py"""
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'deploy_129'))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))


db = os.path.join(tempfile.mkdtemp(prefix='smk_'), 's.db')
os.environ['ATLAS_DB'] = db
os.environ['SKIP_SCHEMA_GUARD'] = '1'
import _smoke_129 as S  # noqa: E402
import database as d  # noqa: E402
import migrate  # noqa: E402

d.init_db()
c = sqlite3.connect(db); migrate.apply_all(c, verbose=False)
m = c.execute("insert into model(model_key,display_name,created_by) values('','空鞋','imp')").lastrowid
h = c.execute("insert into ob_header(model_name,eolr,run,created_at,updated_at) values('空鞋',60,1,'t','t')").lastrowid
c.execute("insert into ob_articles(header_id,art,model_id) values(?,?,?)", (h, 'SM-1', m)); c.commit(); c.close()
d.create_user(S.ROLES[1][0], '冒煙', 'data_entry', 'Tmp-Smoke-123x')
o = object.__new__(S.Smoke)
o.root, o.db, o.py, o.granted_hids = ROOT, db, sys.executable, []


def n_asg():
    x = sqlite3.connect(db)
    n = x.execute('select count(*) from ie_assignments').fetchone()[0]
    x.close()
    return n


g = o._grant(m)
base_obs = RF.observations([('grant', g == [h] and n_asg() == 1, (g, n_asg()))])
ck('一-1 Model 欄為空的庫:冒煙 _grant 成功分派(回 header_id 清單)', g == [h] and n_asg() == 1, (g, n_asg()))
ok_r, det = o._revoke()
ck('一-2 _revoke 逐列刪乾淨(分派列回到 0)', ok_r and n_asg() == 0, (ok_r, det, n_asg()))
uid = [u for u in d.list_users() if u['username'] == S.ROLES[1][0]][0]['id']
r = d.assign_model_to_user(m, uid)
ck('二 對照:同一個 Model 走指派 API 函式 → 仍被擋(指派前置條件那道閘沒被放寬)', r.get('code') == 'ASSIGN_PRECONDITION' and n_asg() == 0, r)


# 紅向(2026-10-17 改):破壞下在產品碼 Smoke._grant 本體 —— 把它產生的子行程程式裡「直接查 ob_articles 拿 header_id」
#   那一段換回舊作法「走指派 API 函式 assign_model_to_user,成功才拿 header_ids」,其餘(子行程、寫入、回傳解析)照真的跑。
#   原寫法是整個換成測試自寫的 old_grant(),被測 _grant 一行都沒跑(恆等式)。
import inspect  # noqa: E402
import textwrap  # noqa: E402
orig = S.Smoke._grant
mech = None
try:
    _src = RF.replace_once(textwrap.dedent(inspect.getsource(orig)),
                           """'hids=[x[0] for x in c.execute("SELECT DISTINCT header_id FROM ob_articles WHERE model_id=?",(%r,)).fetchall()] if u else [];'""",
                           """'_r0=d.assign_model_to_user(%r,u[0]["id"]) if u else {};hids=(_r0.get("header_ids") or []) if _r0.get("ok") else [];'""")
    _ns = dict(S.__dict__)
    exec(compile(_src, S.__file__, 'exec'), _ns)
    S.Smoke._grant = _ns['_grant']
    if S.Smoke._grant is orig:
        mech = 'Smoke._grant 沒被換掉'
except RF.RedInvalid as ex:
    mech = str(ex)
o2 = object.__new__(S.Smoke)
o2.root, o2.db, o2.py, o2.granted_hids = ROOT, db, sys.executable, []
g2 = o2._grant(m) if not mech else None
red_rows = [('grant', g2 == [h] and n_asg() == 1, (g2, n_asg()))] if not mech else []
S.Smoke._grant = orig
v = RF.judge('三 _grant 換回舊作法(走指派 API 函式)', 'grant', base_obs, red_rows, mech)
print('  ' + v.line())
ck('紅向框架判有效:三 _grant 換回舊作法', v.counted, v.why)
ck('三 紅向:換回舊作法 → 在 Model 欄全空的庫上分派失敗(證明一的成功是新作法帶來的)', g2 == [] and n_asg() == 0, (g2, n_asg()))
print('=' * 50)
print('冒煙分派(Model 欄全空):共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
print('紅向框架:' + RF.summary([v]))
sys.exit(0 if all(RES) else 1)
