# -*- coding: utf-8 -*-
"""C-1481:station.py 的 seed 不得補任何帳號(中樞裁 2026-10-15;防 10-14 刪帳號裁定 C-1468 被 start 推翻)。

  python test_station_seed_no_accounts.py              驗現行 station.py(必須全綠)
  python test_station_seed_no_accounts.py --redproof   拿改前版本(git cb1ce9a:station.py,有補帳號)跑同一組斷言,必須翻紅

只在暫存資料夾的新庫上跑,不碰 D:\\smartpn-station\\station.db、不碰 5140 / 129。
"""
import importlib.util
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF       # noqa: E402  紅向框架(第十六項第 1 件)
OLD_REV = 'cb1ce9a'


def load(path, home):
    spec = importlib.util.spec_from_file_location('station_under_test_%d' % id(home), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.FB = FB                       # 改前版本放在暫存夾,flask_backend 仍指 repo 那份
    m.HOME = home
    m.DB = os.path.join(home, 'station.db')
    return m


def users(dbp):
    c = sqlite3.connect(dbp)
    try:
        return sorted(r[0] for r in c.execute('select username from sys_users'))
    finally:
        c.close()


def add_user(dbp, name):
    src = ('import os,sys;sys.path.insert(0,%r);os.environ["ATLAS_DB"]=%r;import database as db;'
           'db.init_db();r=db.create_user(%r,"既有帳號","read_only","Xx-%s-2026long");print(r)' % (FB, dbp, name, name))
    p = subprocess.run([sys.executable, '-c', src], cwd=FB, capture_output=True, encoding='utf-8', errors='replace', timeout=180)
    if p.returncode != 0 or "'ok': False" in (p.stdout or ''):
        raise SystemExit('前提失敗:建既有帳號不成:' + (p.stderr or '')[-400:])


def run(station_path, obs=None):
    res = []
    obs = [] if obs is None else obs

    def check(name, ok, got):
        res.append(ok)
        if not name.startswith('前提'):
            obs.append((name.split(' ')[0], ok, got))   # 觀測值 = SEED 字面計數 / seed 後庫裡實際帳號清單

        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))

    home = tempfile.mkdtemp(prefix='seedtest_')
    try:
        m = load(station_path, home)
        src = m.SEED
        check('S1 SEED 字面沒有 create_user / INSERT INTO sys_users', 'create_user' not in src and 'insert into sys_users' not in src.lower(),
              'create_user 出現 %d 次' % src.count('create_user'))
        m.seed()
        check('前提:seed 真的建出了庫與 sys_users 表(不是空跑)', os.path.exists(m.DB) and users(m.DB) is not None, m.DB)
        u0 = users(m.DB)
        check('S2 新庫 seed 後帳號數 = 0', u0 == [], u0)
        # S3:模擬 10-14 刪帳號後的庫 —— 不經 seed 建庫,只放一個既有帳號,再 seed
        m.DB = os.path.join(home, 'existing.db')
        add_user(m.DB, 'keepme')
        before = users(m.DB)
        check('前提:既有帳號真的建進去了(不經 seed)', before == ['keepme'], before)
        m.seed()
        after = users(m.DB)
        check('S3 已有帳號的庫再 seed:帳號逐名不變(不補、不刪)', after == before, after)
        m.seed()
        check('S4 連跑兩次仍不變', users(m.DB) == before, users(m.DB))
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return res


def main():
    if '--redproof' in sys.argv:
        tmp = tempfile.mkdtemp(prefix='seedold_')
        try:
            p = subprocess.run(['git', '-C', ROOT, 'show', '%s:station.py' % OLD_REV], capture_output=True)
            if p.returncode != 0 or b'create_user' not in p.stdout:
                print('前提失敗:取不到改前版本或它沒有補帳號')
                return 2
            old = os.path.join(tmp, 'station.py')
            open(old, 'wb').write(p.stdout)
            # 紅向框架:先跑正向(現行)取觀測值基準;機制層:改前版本必須與現行不同
            print('正向(現行,取觀測值基準)')
            obs0 = []
            run(os.path.join(ROOT, 'station.py'), obs0)
            base_obs = RF.observations(obs0)
            mech = None if p.stdout != open(os.path.join(ROOT, 'station.py'), 'rb').read() else '改前版本與現行 station.py 完全相同'
            print('紅向:改前版本 %s:station.py(含補帳號)' % OLD_REV)
            obs1 = []
            res = run(old, obs1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        red = res.count(False)
        vs = [RF.judge('改前版本 %s → %s' % (OLD_REV, t), t, base_obs, obs1, mech) for t in ('S1', 'S2', 'S3')]
        for v in vs:
            print('  ' + v.line())
        print('紅向結果:%d 項翻紅(S1、S2、S3 都要紅,前提要綠)' % red)
        print('紅向框架:' + RF.summary(vs))
        return 0 if (not res[0] and not res[2] and not res[4] and res[3] and all(v.counted for v in vs)) else 1
    res = run(os.path.join(ROOT, 'station.py'))
    print('%d/%d' % (res.count(True), len(res)))
    return 0 if all(res) else 1


if __name__ == '__main__':
    sys.exit(main())
