# -*- coding: utf-8 -*-
"""中樞裁示 20261014 五 C1:帳號管理條 6「密碼不得寫進任何檔案或程式碼」勝 —— 安裝包不帶任何預設密碼、安裝不建 admin。
  一 追蹤檔(git ls-files)裡找不到舊初始密碼字面值
  二 make_db.py 建出的庫:sys_users = 0、model = 0,而且不需要任何密碼環境變數
  三 install_129.py 沒有任何 admin 登入檢查 / 預設密碼常數
  四 field_report 帳號項:0 帳號(剛裝完)過、jim 帳號(搬庫後)過、只有舊 admin 的庫不過
  五 紅向:把字面值放回任一追蹤檔的複本 → 一翻紅;make_db 建出一個 admin(行程內換 init_db,真的跑 make_db)→ 二翻紅
  python test_no_default_password.py"""
import os, subprocess, sys, tempfile, sqlite3
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
LIT = 'abcd' + '.1234'          # 拆開寫,本檔自己才不會命中
RES = []
def ck(n, ok, d=''):
    RES.append(bool(ok)); print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))

def scan(root, files):
    hit = []
    for f in files:
        p = os.path.join(root, f)
        try:
            b = open(p, 'rb').read()
        except Exception:
            continue
        if LIT.encode() in b:
            hit.append(f)
    return hit

files = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True).stdout.split(b'\0')
files = [f.decode('utf-8', 'replace') for f in files if f]
# git ls-files 對非 ASCII 檔名會跳脫;用 -z 已不跳脫
hit = scan(ROOT, files)
BASE_OBS = RF.observations([('一', not hit, hit)])   # 正向基準:掃描器對真實追蹤檔的實際輸出
ck('一 追蹤檔(%d 個)沒有舊初始密碼字面值' % len(files), not hit, hit)

# 紅向 2 用的「被弄壞的 make_db」:行程內把 database.init_db 換成「原 init_db + 種一個 admin」(= 產品退回種預設帳號),
#   再照常執行真的 flask_backend/make_db.py;沒換掉 → exit 97,紅向判無效(機制層)。產品檔不動。
RED_RUNNER = '''import os, runpy, sys
FB = %r
os.chdir(FB); sys.path.insert(0, FB)
import database as db
_orig = db.init_db
def _bad(*a, **k):
    r = _orig(*a, **k)
    c = db.get_conn()
    c.execute("INSERT INTO sys_users (username, display_name, role, password_hash, active) VALUES ('admin', 'admin', 'admin', 'x', 1)")
    c.commit(); c.close()
    return r
db.init_db = _bad
if db.init_db is _orig:
    sys.stderr.write('RedInvalid: init_db not replaced'); raise SystemExit(97)
runpy.run_path(os.path.join(FB, 'make_db.py'), run_name='__main__')
''' % os.path.join(ROOT, 'flask_backend')


def run_make_db(extra_env=None, broken=False):
    d = tempfile.mkdtemp(prefix='nodefpw_'); P = os.path.join(d, 'x.db')
    env = dict(os.environ, ATLAS_DB=P, PYTHONIOENCODING='utf-8', SKIP_SCHEMA_GUARD='1')
    env.pop('SMARTPN_ADMIN_PW', None)
    env.update(extra_env or {})
    script = os.path.join(ROOT, 'flask_backend', 'make_db.py')
    if broken:
        script = os.path.join(d, 'red_make_db.py')
        open(script, 'w', encoding='utf-8').write(RED_RUNNER)
    r = subprocess.run([sys.executable, script], cwd=os.path.join(ROOT, 'flask_backend'), env=env, capture_output=True, encoding='utf-8', errors='replace')
    n = None
    if os.path.exists(P):
        c = sqlite3.connect(P); n = (c.execute('select count(*) from sys_users').fetchone()[0], c.execute('select count(*) from model').fetchone()[0]); c.close()
    return r, n
r, n = run_make_db()
ck('二 make_db 不需任何密碼環境變數,exit 0', r.returncode == 0, (r.returncode, r.stdout[-200:], r.stderr[-200:]))
ck('二 建出的庫 sys_users = 0 且 model = 0', n == (0, 0), n)
r2, n2 = run_make_db({'SMARTPN_ADMIN_PW': 'whatever-123456'})
ck('二 即使環境有塞密碼也不建任何帳號(不讀它)', n2 == (0, 0), n2)
src = open(os.path.join(ROOT, 'tools', 'install_pack', 'install_129.py'), encoding='utf-8').read()
ck('三 install_129 沒有 DEFAULT_ADMIN_PW、沒有 admin 登入檢查、不再傳 SMARTPN_ADMIN_PW 值', 'DEFAULT_ADMIN_PW' not in src and "'username': 'admin'" not in src and 'SMARTPN_ADMIN_PW=' not in src)

# 四 field_report 帳號項(用複本庫跑判準那一行,不啟動任何東西)
fr = open(os.path.join(ROOT, 'tools', 'install_pack', 'field_report.py'), encoding='utf-8').read()
ck('四 field_report 判準 = 0 帳號且 0 Model,或有 jim 帳號(不再要求恰一個 admin)', "ok = (len(rows) == 0 and n_models == 0) or ('jim' in names)" in fr and "len(rows) == 1 and rows[0][1] == 'admin'" not in fr)

# 五 紅向
tmp = tempfile.mkdtemp(prefix='nodefpw_red_')
open(os.path.join(tmp, 'x.py'), 'w', encoding='utf-8').write("PW = '%s'\n" % LIT)
# 紅向 1(壞輸入式):同一支 scan() 對「含字面值的檔」→ 觀測值 = scan 的實際輸出,被測 = 一
hit_red = scan(tmp, ['x.py'])
v = RF.judge('五 紅向 1:字面值放回檔案', '一', BASE_OBS, [('一', not hit_red, hit_red)])
VERDICTS.append(v); print('  ' + v.line())
ck('五 紅向:字面值放回檔案 → 掃描翻紅(偵測得到),框架判有效', hit_red == ['x.py'] and v.counted, (hit_red, v.state))
# 紅向 2(紅向框架修理 D 隊:舊版是測試自己手造庫自己數 = 恆等式):真的跑 make_db,但行程內換掉 init_db 讓它種一個 admin
#   → 觀測值 = make_db 建出的庫的 (sys_users, model) 筆數,被測 = 二「建出的庫 sys_users = 0 且 model = 0」
r_red, n_red = run_make_db(broken=True)
mech = 'init_db 沒被換掉(exit 97)' if r_red.returncode == 97 else None
print('    (紅向那一輪)make_db exit=%s、庫筆數=%s、輸出=%s' % (r_red.returncode, n_red, (r_red.stdout + r_red.stderr).strip()[-160:]))
v = RF.judge('五 紅向 2:make_db 被換成會種 admin', '二', RF.observations([('二', n == (0, 0), n)]),
             [('二', n_red == (0, 0), n_red)], mech)
VERDICTS.append(v); print('  ' + v.line())
ck('五 紅向:make_db 種出 admin → 「sys_users=0」判準翻紅,框架判有效', v.counted, (n_red, v.state))
bad_n = [x for x in RES if not x]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad_n)))
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(1 if bad_n else 0)
