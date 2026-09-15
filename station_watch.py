# -*- coding: utf-8 -*-
r"""常駐測試站的看門狗(Jim 2026-08-19 13:4x N-2:「★掛掉 → 自己重起,並在 _OUTBOX 記一行」)。

★每 60 秒問一次【站在不在】:★㈠ 5140 有沒有 LISTENING ★㈡ `/api/health` 200(★逾時 20 秒)
  —— ★兩個★任一不成立 → ★重起 → ★在 `_OUTBOX` 記一行。
★★C-1041(`G-215`):★★不看程式碼 mtime(★規格 `DC\1_規格\測試站規格.md` **3-2d-2**)。
★★_OUTBOX 只寫【要 Jim 知道的】那一種,★一句話,★不附證據不附出處。
★★連續不通只記【第一次】那一行 —— ★否則他手機上會被同一件事洗版。
"""
import io
import os
import re                                                  # ★C-1069(`G-218`):`note()` 的錨改用正規式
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

OUTBOX = r'D:\smartpn-datacenter\DC\2_指令\02_OUT.md'
# ★★C-687(Jim 2026-08-19 16:1x P1/P4):★看板上「可驗」那幾行★不得在站沒開時還掛著網址。
#   ★★為什麼由【看門狗】來寫,★不是由 runner 寫:
#     ★runner 那邊的閘門(Ensure-Station / Write-Board)★已經改好了,★但★現在跑的那支
#     ★是 15:53 用【改前的檔】起的 ⇒ ★要整支重起才生效,★而重起它 = 砍掉正在跑的那一圈。
#   ★★Jim 逐字:「★P1 最先做 —— ★它不需要站起來,只是把假的字改掉。」
#   ★∴ ★看門狗每 60 秒探測完★順手把【可驗清單.md】寫成當下實得:
#     ★通   → 貼真正的可驗內容(可驗清單_內容.md)
#     ★不通 → ★只留一行「測試站未啟動,暫時無法驗」⇒ ★舊 runner 照貼也是【真的】
VERIFY_SRC = r'D:\smartpn-datacenter\DC\3_過程\可驗清單_內容.md'
VERIFY_OUT = r'D:\smartpn-datacenter\DC\3_過程\可驗清單.md'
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
# ★★C-1041(`G-215`)· 2026-09-14 ★中樞裁定★逐字:
#   【看門狗只看【5140 有沒有 LISTENING】,不看程式碼 mtime。
#     程式碼變了要重起 → 由紅向自己在還原完之後明確叫一次重起,不靠看門狗猜。
#     理由:看門狗的職責是「站掛了叫起來」,不是「程式變了自動重啟」,兩件混在一起就會互踢。】
#   ⇒ ★★【比程式碼時間 → 重起】那一整段(★它的三個常數 ＋ 那一支走檔案樹的函式)
#     ★與 `C-1041` 第一刀那個【量測閂】★★一起拿掉。
#   ★★為什麼:★紅向/驗收每一案都寫被監看的檔 ⇒ ★時間戳一律換成現在 ⇒ ★看門狗 60 秒內必定
#     重起一次,★落在下一趟量測中途 ⇒ `ERR_CONNECTION_REFUSED` ⇒ ★★假綠 ⇒ ★連續四圈孤兒圈。
#   ★規格:`DC\1_規格\測試站規格.md` **3-2d-2**(★條文 ＋ 驗收 W1~W7 ＋ 紅向 R1~R3)。
#   ★★本段★刻意★不把那幾個舊名字寫出來 —— ★規格 W4 逐字要它們在本檔★各 0 次,
#     ★而【註解自己滿足了判準】是庫裡逐字記過的一型。


# ★★C-1069(`G-218`)· 規格 `DC\1_規格\測試站規格.md` **3-2d-2b** ㈠㈡ —— ★★三選一判是③【系統寫錯】:
#   ★舊版的錨★靠【`02_OUT` 裡碰巧有某個字面】,★而 `C-999` 補了那張【開放問題狀態表】之後
#     ★整份★找不到那個序列 ⇒ `ValueError: substring not found` ⇒ ★★站救回來了(`W3` 合),
#     ★★而【在 `_OUTBOX` 記一行】★一個位元都沒寫出去(★`C-1055` ★真的跑出來的)。
#   ★★㈠ ★兩條路★都要有:★路一 有 `^## ` ⇒ 插在【★第一個】之前(`02_OUT` 逐字【最新在最上面】);
#     ★路二 ★一個 `^## ` 都沒有 ⇒ ★接在★檔尾。★★缺一 = ★下一個【substring not found】。
#   ★★㈡ ★整支包 `try` —— ★【救站】是 Jim `N-2` 的★主條,【記一行】是★附條
#     ⇒ ★★附條炸掉★★不得讓 `tick()` 中斷(★中斷 ⇒ `_state['down']` 停在舊值 ⇒
#       【連續不通只記第一次】那一條★跟著死);★★而★寫不進去★要在 `watch.log` 留一行(★★不得靜默)。
_OUT_ANCHOR_RE = re.compile(r'(?m)^## ')


def note(line):
    try:
        s = io.open(OUTBOX, encoding='utf-8').read()
        m = _OUT_ANCHOR_RE.search(s)
        blk = '## %s · 要你知道的\n\n%s\n\n' % (time.strftime('%Y-%m-%d %H:%M'), line)
        if m:                                              # ★路一
            head, tail = s[:m.start()], s[m.start():]
        else:                                              # ★路二:接在檔尾
            head, tail = s, ''
            if not head.endswith('\n\n'):                  # ★否則 `##` 會接在別人那一行尾巴
                head += '\n' if head.endswith('\n') else '\n\n'
        io.open(OUTBOX, 'w', encoding='utf-8', newline='\n').write(head + blk + tail)
    except Exception:
        # ★★寫不進去★不得靜默(★規格 3-2d-2b ㈡)—— ★而主條(救站)★已經做完了
        print('%s note() 寫不進 02_OUT ★附條炸掉,不拖垮主條' % time.strftime('%H:%M:%S'))
        traceback.print_exc()


_state = {'down': False}


def tick():
    """★一次檢查:站在 → 什麼都不做;站不在 → 重起 + (第一次才)在 _OUTBOX 記一行。

    ★★【站在不在】★兩個都要成立(★規格 `測試站規格.md` **3-2d-2** ①②):
      ㈠ `station._listen_pid()` —— ★誰在聽 5140(★問作業系統,★不問 pid 檔)
      ㈡ `station.health()` —— `/api/health` **200**(★Jim **N-2** 本來就有的那一條)
    ★★兩個都要 = ★更嚴,★不是更鬆:★只看 ㈠ ⇒ 站在聽卻每一發都 500 會被判成活;
      ★只看 ㈡ ⇒ ★裁定逐字那一句【只看 LISTENING】就沒有落地。
    """
    lp = station._listen_pid()
    ok, _msg = station.health()
    up = bool(lp) and ok
    write_verify(up)                     # ★★P1/P4:每一次探測完都把可驗清單寫成當下實得
    if up:
        _state['down'] = False
        return
    print('%s 站不在(LISTENING=%s · health=%s) → 重起'
          % (time.strftime('%H:%M:%S'), lp, ok))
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
