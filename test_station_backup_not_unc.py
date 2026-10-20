# -*- coding: utf-8 -*-
r"""往來 022 第一項第 32 筆(中樞裁定 2026-10-20):5140 起站的備份目的地 = D:\smartpn-station\share_test\,不得是 UNC。

  python test_station_backup_not_unc.py              驗現行 station.py(必須全綠)
  python test_station_backup_not_unc.py --redproof   把 station.py 的目的地改回真共享 UNC,跑同一組斷言,必須翻紅

不起真站:Popen / seed / health / _busy 全換成假的,只看 start() 會把什麼環境交給 serve.py。
不碰 D:\smartpn-station\station.db、不碰 5140 / 129、不連共享。
"""
import importlib.util
import os
import shutil
import sys
import tempfile

if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
STATION = os.path.join(ROOT, 'station.py')
# 紅向用的 UNC:本機迴路上一個不存在的共享(不連真共享 172.16.1.222;建資料夾會立刻失敗,不會寫到任何地方)
REAL_UNC = '\\\\127.0.0.1\\no_such_share_022\\IE系統備份'
LINE = "BACKUP_SHARE = os.path.join(HOME, 'share_test')"


class FakeP:
    pid = 4242

    def poll(self):
        return None


def load(path, home):
    spec = importlib.util.spec_from_file_location('station_bk_%d' % id(home), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(path):
    res = []

    def check(name, ok, got):
        res.append((name, ok))
        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))

    home = tempfile.mkdtemp(prefix='stbk_')
    try:
        m = load(path, home)
        m.HOME, m.DB = home, os.path.join(home, 'station.db')
        m.PIDF, m.LOG = os.path.join(home, 'station.pid'), os.path.join(home, 'station.log')
        m.PORT = 59022                      # 不碰真 5140(start() 開頭會對 PORT 做備援頁檢查)
        if m.BACKUP_SHARE.startswith(r'D:\smartpn-station'):
            m.BACKUP_SHARE = os.path.join(home, 'share_test')   # 不在真的 D:\smartpn-station 建資料夾
        calls = []
        m._busy = lambda: False
        m.seed = lambda: calls.append('seed')
        m.health = lambda: (True, 'fake')
        m.subprocess.Popen = lambda *a, **k: (calls.append(('popen', k.get('env'))), FakeP())[1]
        try:
            import update_common  # noqa: F401
        except Exception:
            pass
        err = ''
        try:
            m.start()
        except (SystemExit, OSError) as e:
            err = str(e)
        pops = [c for c in calls if isinstance(c, tuple)]
        env = pops[0][1] if pops else {}
        dest = (env or {}).get('ATLAS_BACKUP_SHARE', '')
        check('B1 起站交給 serve.py 的 ATLAS_BACKUP_SHARE 有值且不是 UNC', bool(dest) and not dest.startswith('\\\\'),
              'ATLAS_BACKUP_SHARE=%r;擋下訊息=%r' % (dest, err[:80]))
        check('B2 目的地就是 station.py 定的 share_test(資料夾名 share_test)', os.path.basename(dest.rstrip('\\/')) == 'share_test', dest)
        check('B3 serve.py 真的被叫起來了(不是因為被擋而沒有環境可看)', len(pops) == 1, '%d 次' % len(pops))
        # B4:把目的地換成 UNC,start() 必須不起站
        calls.clear()
        m.BACKUP_SHARE = REAL_UNC
        err2 = ''
        try:
            m.start()
        except (SystemExit, OSError) as e:
            err2 = str(e)
        pops2 = [c for c in calls if isinstance(c, tuple)]
        check('B4 目的地是 UNC ⇒ 不起站(serve.py 0 次)、訊息寫明不得是 UNC', not pops2 and 'UNC' in err2, '%d 次;%r' % (len(pops2), err2[:80]))
    finally:
        shutil.rmtree(home, ignore_errors=True)
    return res


def main():
    print('== 現行 station.py ==')
    cur = run(STATION)
    ok = all(o for _, o in cur)
    if '--redproof' not in sys.argv:
        print('結果:%d / %d 過' % (sum(o for _, o in cur), len(cur)))
        return 0 if ok else 1
    src = open(STATION, encoding='utf-8').read()
    if src.count(LINE) != 1:
        print('紅向前提失敗:station.py 找不到目的地那一行'); return 2
    tmp = tempfile.mkdtemp(prefix='stbk_red_')
    try:
        p = os.path.join(tmp, 'station.py')
        # 紅向:目的地改回真共享 UNC,且把 UNC 擋拿掉(只留「目的地是什麼就交什麼」)—— 等於回到第 32 筆之前的行為
        bad = src.replace(LINE, 'BACKUP_SHARE = %r' % REAL_UNC).replace(
            "if not d or d.replace('/', '\\\\').startswith('\\\\\\\\'):", 'if not d:').replace(
            'os.makedirs(share, exist_ok=True)', 'pass  # 紅向:不真的去建 UNC 資料夾,讓 B1 看的是交出去的值')
        if bad.count('if not d:') != 1:
            print('紅向前提失敗:UNC 擋那一行沒換到'); return 2
        open(p, 'w', encoding='utf-8').write(bad)
        print('== 紅向:目的地改回 UNC、UNC 擋拿掉 ==')
        red = run(p)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    flipped = [n for (n, o), (_, r) in zip(cur, red) if o and not r]
    print('現行全綠:%s;紅向翻紅:%s' % (ok, [f.split(' ')[0] for f in flipped]))
    valid = ok and any(f.startswith('B1') for f in flipped) and any(f.startswith('B4') for f in flipped)
    print('紅向判定:%s' % ('有效(B1、B4 都翻紅)' if valid else '無效'))
    return 0 if valid else 1


if __name__ == '__main__':
    sys.exit(main())
