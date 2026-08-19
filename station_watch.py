# -*- coding: utf-8 -*-
r"""常駐測試站的看門狗(Jim 2026-08-19 13:4x N-2:「★掛掉 → 自己重起,並在 _OUTBOX 記一行」)。

★每 60 秒問一次 `/api/health`(★逾時 20 秒);★不通 → ★重起 → ★在 `_OUTBOX` 記一行。
★★_OUTBOX 只寫【要 Jim 知道的】那一種,★一句話,★不附證據不附出處。
★★連續不通只記【第一次】那一行 —— ★否則他手機上會被同一件事洗版。
"""
import io
import os
import sys
import time
import traceback

# ★★C-684:★本支是用 `pythonw` 起的(★Jim:★不得開新 console、不得彈視窗)
#   ⇒ ★`sys.stdout` 是 **None**,★任何 print / reconfigure 都會在 import 當下炸掉,
#     ★而且★沒有任何畫面看得到它炸了(★第一版就是這樣:起來 2 秒後不見,站掛了沒人重起)。
#   ★∴ ★先把 stdout/stderr 接到檔案,★再 import 會 print 的東西。
WATCHLOG = r'D:\smartpn-station\watch.log'
os.makedirs(os.path.dirname(WATCHLOG), exist_ok=True)
_lf = io.open(WATCHLOG, 'a', encoding='utf-8', errors='replace', buffering=1)
sys.stdout = _lf
sys.stderr = _lf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import station                                             # noqa: E402

OUTBOX = r'D:\smartpn-datacenter\DC\_OUTBOX.md'
# ★★C-687(Jim 2026-08-19 16:1x P1/P4):★看板上「可驗」那幾行★不得在站沒開時還掛著網址。
#   ★★為什麼由【看門狗】來寫,★不是由 runner 寫:
#     ★runner 那邊的閘門(Ensure-Station / Write-Board)★已經改好了,★但★現在跑的那支
#     ★是 15:53 用【改前的檔】起的 ⇒ ★要整支重起才生效,★而重起它 = 砍掉正在跑的那一圈。
#   ★★Jim 逐字:「★P1 最先做 —— ★它不需要站起來,只是把假的字改掉。」
#   ★∴ ★看門狗每 60 秒探測完★順手把【可驗清單.md】寫成當下實得:
#     ★通   → 貼真正的可驗內容(可驗清單_內容.md)
#     ★不通 → ★只留一行「測試站未啟動,暫時無法驗」⇒ ★舊 runner 照貼也是【真的】
VERIFY_SRC = r'D:\smartpn-datacenter\DC\_PROCESS\可驗清單_內容.md'
VERIFY_OUT = r'D:\smartpn-datacenter\DC\_PROCESS\可驗清單.md'
DOWN_LINE = '★測試站未啟動,暫時無法驗 —— ★現在沒有可以點的網址(自己會一直重試)'


def write_verify(up):
    """★把可驗清單寫成【當下實得】。★站沒開就★不留網址。"""
    if up:
        try:
            body = io.open(VERIFY_SRC, encoding='utf-8').read()
        except OSError:
            return
    else:
        body = DOWN_LINE + '\n'
    try:
        cur = io.open(VERIFY_OUT, encoding='utf-8').read()
    except OSError:
        cur = None
    if cur != body:                      # ★沒變就不寫,★免得每 60 秒攪動 Drive 同步
        io.open(VERIFY_OUT, 'w', encoding='utf-8', newline='\n').write(body)


EVERY = 60
ROOT = os.path.dirname(os.path.abspath(__file__))
# ★★Jim N-2 逐字:「★寫完就更新過來」、「★不要等一整段做完才更新」
#   ⇒ ★不靠人記得 `restart`:★每 60 秒比一次【服務出去的碼】的最新 mtime 與【站起來的時間】,
#     ★碼比較新就自己重起。★站起來的時間 = `station.pid` 的 mtime(★start() 寫的就是它)。
WATCH_DIRS = (os.path.join(ROOT, 'flask_backend'), ROOT)
WATCH_EXT = ('.py', '.html', '.js')
SKIP_DIR = ('__pycache__', '.git', 'node_modules', 'deploy_129', '00_HANDOFF',
            'verification', 'nightly', 'docs', 'tests')


def newest_code_mtime():
    newest = 0.0
    for base in WATCH_DIRS:
        for d, dirs, files in os.walk(base):
            dirs[:] = [x for x in dirs if x not in SKIP_DIR]
            for f in files:
                if f.endswith(WATCH_EXT):
                    try:
                        newest = max(newest, os.path.getmtime(os.path.join(d, f)))
                    except OSError:
                        pass
            if base == ROOT:
                dirs[:] = []          # ★repo 根目錄只看第一層,★不整棵走
    return newest


def note(line):
    s = io.open(OUTBOX, encoding='utf-8').read()
    mark = '---\n\n'
    i = s.index(mark) + len(mark)
    blk = '## %s · 要你知道的\n\n%s\n\n' % (time.strftime('%Y-%m-%d %H:%M'), line)
    io.open(OUTBOX, 'w', encoding='utf-8', newline='\n').write(s[:i] + blk + s[i:])


_state = {'down': False}


def tick():
    """★一次檢查:通 → 什麼都不做;不通 → 重起 + (第一次才)在 _OUTBOX 記一行。"""
    ok, _msg = station.health()
    write_verify(ok)                     # ★★P1/P4:每一次探測完都把可驗清單寫成當下實得
    if ok:
        _state['down'] = False
        try:
            started = os.path.getmtime(station.PIDF)
        except OSError:
            return
        if newest_code_mtime() > started + 2:
            print('%s 碼比站新 → 重起' % time.strftime('%H:%M:%S'))
            station.stop()
            station.start()
        return
    try:
        station.stop()
        station.start()
        ok2, _ = station.health()
    except SystemExit:
        ok2 = False
    except Exception:
        ok2 = False                      # ★★起站丟任何例外都不得讓看門狗中斷(★16:0x 那次的根因)
    write_verify(ok2)
    if not _state['down']:
        # ★連續不通只記第一次 —— ★否則同一件事會把他手機洗版
        note('測試站剛才掛了,已經自己重起%s;網址和帳密沒變。'
             % ('成功' if ok2 else '失敗 —— 現在還開不起來'))
    _state['down'] = not ok2


def main():
    print('== watch 起於 %s ==' % time.strftime('%Y-%m-%d %H:%M:%S'))
    while True:
        try:
            tick()
        except Exception:
            traceback.print_exc()
        time.sleep(EVERY)


if __name__ == '__main__':
    sys.exit(main())
