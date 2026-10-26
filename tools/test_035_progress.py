# -*- coding: utf-8 -*-
"""往來 035 第二項(043 線二第 2~4 步)驗收:進度四行 / 空轉警報 / 入口檔活不活。

每一格在 DC\\9_待刪\\035_prog_<時間>\\ 底下自己的暫存 DC 跑真的 doorbell.py 一輪(DOORBELL_DISPATCH=none)。
  P-1 第一輪:00_心跳.md 八行、順序 時間/狀態/現在在做/上一輪結果/進度/上一次數字往前走/連續幾輪沒動/現在在做;
      進度 0 / 8(兩條線 5 + 3)、連續 0、上一次往前走 = 本輪時間;jsonl 一筆
  P-2 把甲線還剩幾步 5→4 再跑一輪 ⇒ 進度 1 / 8、上一次往前走 = 這一輪、連續 0
  P-3 再連跑 3 輪不動 ⇒ 連續 3;要Jim出手.md 有 progress_stalled「未撤」一則;心跳狀態「需要 Jim 介入:甲」;
      demoted = [甲];下一輪派工先派乙(甲排到最後)
  P-4 甲 4→3 再跑一輪 ⇒ 那一則從要Jim出手.md 撤掉、搬進 要Jim出手_已撤.md(有撤的時間與實得);demoted 清空;派回甲
  P-5 要Jim出手.md 放一則 key = no_such_key ⇒ ask_review raise;往來 052 第 83 筆起:例外照實記進心跳帳(有 KeyError 與 key 名)、收工照寫、行程 0
  P-6 入口檔:00_任務順序.md mtime 改成 49 小時前 ⇒ 心跳帳「入口檔判死 00_任務順序.md」;對照組(剛寫過)沒有那一行
  P-7 00_心跳.md 狀態「收工」、mtime 35 分鐘前 ⇒ 不判死(兩輪之間隔一個間隔);45 分鐘前 ⇒ 判死
  紅向 RP-1 心跳拿掉進度四行 ⇒ P-1;RP-2 門檻改 99 ⇒ P-3;RP-3 未知 key 不 raise(當成成立)⇒ P-5;
       RP-4 入口檔檢查拿掉 ⇒ P-6;RP-5 排到最後拿掉 ⇒ P-3;RP-6 撤銷拿掉(永遠不成立)⇒ P-4
用法:python tools/test_035_progress.py
"""
import json
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'doorbell.py')
BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '035_prog_' + time.strftime('%Y%m%d_%H%M%S'))


def table(a, b):
    return ('# 任務順序\n\n## 現在的位置\n\n| 急 | 線 | 到哪 | 還剩幾步 | 下一件事 | 在等誰 |\n|---|---|---|---|---|---|\n'
            '| 3 | **甲** | x | %d | y | 執行端 |\n| 5 | **乙** | x | %d | y | 執行端 |\n\n## 別的\n' % (a, b))


class Env:
    def __init__(self, name, script):
        self.root = os.path.join(BOX, name)
        self.dc = os.path.join(self.root, 'DC')
        os.makedirs(os.path.join(self.dc, '2_指令', '00_中樞與執行端往來'))
        os.makedirs(os.path.join(self.dc, '3_過程'))
        self.lock = os.path.join(self.root, 'lock')
        self.script = script
        self.k = 0

    def q(self, a, b):
        open(os.path.join(self.dc, '00_任務順序.md'), 'w', encoding='utf-8').write(table(a, b))

    def run(self):
        self.k += 1
        t = '2026-10-24T%02d:%02d:00+07:00' % (10 + self.k // 60, self.k % 60)
        env = dict(os.environ, DOORBELL_DC=self.dc, DOORBELL_LOCKDIR=self.lock, DOORBELL_DISPATCH='none',
                   DOORBELL_NOW=t, DOORBELL_CURRENT=os.path.join(self.root, 'cur.json'),
                   DOORBELL_PREFLIGHT=os.path.join(HERE, 'preflight.py'))
        r = subprocess.run([sys.executable, self.script], capture_output=True, encoding='utf-8', errors='replace', env=env)
        return t, r

    def heart(self):
        return open(os.path.join(self.dc, '00_心跳.md'), encoding='utf-8').read()

    def ledger(self):
        try:
            return open(os.path.join(self.dc, '3_過程', '心跳帳.md'), encoding='utf-8').read()
        except OSError:
            return ''

    def read(self, rel):
        try:
            return open(os.path.join(self.dc, rel), encoding='utf-8').read()
        except OSError:
            return ''

    def demoted(self):
        try:
            return json.load(open(os.path.join(self.lock, 'demoted.json'), encoding='utf-8'))
        except (OSError, ValueError):
            return []


def keys(h):
    return [ln.split(':', 1)[0] for ln in h.strip().split('\n')]


def cases(script):
    res = []

    def chk(tag, ok, info):
        res.append((tag, bool(ok), info))

    e = Env('main_%d' % len(os.listdir(BOX)), script)
    e.q(5, 3)
    t1, r = e.run()
    h = e.heart()
    chk('P-1', keys(h) == ['時間', '狀態', '現在在做', '上一輪結果', '進度', '上一次數字往前走', '連續幾輪沒動', '現在在做']
        and '進度:總計 0 / 8' in h and '連續幾輪沒動:0' in h and ('上一次數字往前走:' + t1) in h
        and len(e.read(r'3_過程\進度_輪_歷史.jsonl').strip().split('\n')) == 1, h.replace('\n', ' / ') + r.stderr[-300:])
    e.q(4, 3)
    t2, r = e.run()
    h = e.heart()
    chk('P-2', '進度:總計 1 / 8' in h and ('上一次數字往前走:' + t2) in h and '連續幾輪沒動:0' in h, h.replace('\n', ' / '))
    for _ in range(3):
        t, r = e.run()
    h = e.heart()
    ask = e.read(r'3_過程\要Jim出手.md')
    t, r = e.run()                    # 第 4 輪不動:看派工順序
    lg = e.ledger()
    last_open = [ln for ln in lg.split('\n') if '| 開工 | 佇列:' in ln][-1:]
    chk('P-3', '連續幾輪沒動:3' in h and '狀態:需要 Jim 介入:甲' in h and '| progress_stalled |' in ask and '| 未撤 |' in ask
        and e.demoted() == ['甲'] and last_open and '佇列:乙' in last_open[0],
        '心跳 %s;要Jim出手含 stalled=%s;demoted=%s;第 4 輪開工 %s' % (h.replace('\n', ' / '), '| progress_stalled |' in ask,
                                                                    e.demoted(), last_open))
    e.q(3, 3)
    t, r = e.run()
    ask = e.read(r'3_過程\要Jim出手.md')
    done = e.read(r'3_過程\要Jim出手_已撤.md')
    lg = e.ledger()
    t, r = e.run()
    lg2 = e.ledger()
    last_open = [ln for ln in lg2.split('\n') if '| 開工 | 佇列:' in ln][-1:]
    chk('P-4', 'progress_stalled' not in ask and '| progress_stalled |' in done and '連續幾輪沒動 = 0' in done
        and e.demoted() == [] and last_open and '佇列:甲' in last_open[0],
        '要Jim出手含 stalled=%s;已撤含=%s;demoted=%s;下一輪開工 %s' % ('progress_stalled' in ask, '| progress_stalled |' in done,
                                                                 e.demoted(), last_open))

    e5 = Env('raise_%d' % len(os.listdir(BOX)), script)
    e5.q(5, 3)
    open(os.path.join(e5.dc, '3_過程', '要Jim出手.md'), 'w', encoding='utf-8').write(
        '| 編號 | 訊息逐字 | 機械判準 key | 出處 | 撤了沒 |\n|---|---|---|---|---|\n| J-009 | 測試訊息 | no_such_key | 測試 | 未撤 |\n')
    t, r = e5.run()
    # 往來 052 第 83 筆取代「行程非 0」:ask_review 的例外照實記進心跳帳(KeyError + key 名),收工心跳照樣寫
    lg5 = [ln for ln in e5.ledger().split('\n') if '收場 ask_review 例外' in ln]
    chk('P-5', r.returncode == 0 and len(lg5) == 1 and 'KeyError' in lg5[0] and 'no_such_key' in lg5[0]
        and '狀態:收工' in e5.heart(),
        'rc=%d;心跳帳例外行 %s;心跳收工=%s' % (r.returncode, lg5, '狀態:收工' in e5.heart()))

    e6 = Env('entry_%d' % len(os.listdir(BOX)), script)
    e6.q(5, 3)
    t, r = e6.run()
    ctl = 'entry 判死 00_任務順序.md 行數(剛寫過)=%d' % e6.ledger().count('入口檔判死 | 00_任務順序.md')
    qpath = os.path.join(e6.dc, '00_任務順序.md')
    old = time.time() - 49 * 3600
    os.utime(qpath, (old, old))
    t, r = e6.run()
    n_after = e6.ledger().count('入口檔判死 | 00_任務順序.md')
    chk('P-6', ctl.endswith('=0') and n_after == 1, '%s;改成 49 小時前之後 = %d' % (ctl, n_after))

    e7 = Env('heart_%d' % len(os.listdir(BOX)), script)
    e7.q(5, 3)
    t, r = e7.run()                   # 收場狀態:收工(這一輪開場心跳檔還不存在 ⇒ 記一行「不存在」,下面只算之後多出來的)
    n0 = e7.ledger().count('入口檔判死 | 00_心跳.md')
    hp = os.path.join(e7.dc, '00_心跳.md')
    a = time.time() - 35 * 60
    os.utime(hp, (a, a))
    os.utime(os.path.join(e7.dc, '00_任務順序.md'), None)
    t, r = e7.run()
    n35 = e7.ledger().count('入口檔判死 | 00_心跳.md') - n0
    b = time.time() - 45 * 60
    os.utime(hp, (b, b))
    t, r = e7.run()
    n45 = e7.ledger().count('入口檔判死 | 00_心跳.md') - n0
    chk('P-7', n35 == 0 and n45 == 1, '收工 35 分鐘前判死行數 %d(期望 0);45 分鐘前之後 %d(期望 1)' % (n35, n45))

    # 043 第五項第 4 點:每 10 輪寫一行;連續 3 次寫不出可驗產出(檢查點帳沒新增)⇒ 警報
    ckh = '| 序 | 時間 | 子項 | 結果檔 | Drive |\n|---|---|---|---|---|\n| 1 | t | 起點 | x | y |\n'
    for tag, add_at in (('P-8', None), ('P-9', 25)):
        e8 = Env('ten_%s_%d' % (tag, len(os.listdir(BOX))), script)
        e8.q(5, 3)
        ck = os.path.join(e8.dc, '3_過程', '檢查點帳.md')
        open(ck, 'w', encoding='utf-8').write(ckh)
        for i in range(1, 31):
            if i == add_at:
                open(ck, 'a', encoding='utf-8').write('| 2 | t | 第 %d 輪補的一筆 | x | y |\n' % i)
            e8.run()
        lg = e8.ledger()
        ten = [ln for ln in lg.split('\n') if '| 十輪產出 |' in ln]
        ask = e8.read(r'3_過程\要Jim出手.md')
        if tag == 'P-8':
            chk('P-8', len(ten) == 3 and '連續寫不出 3 次' in ten[-1] and '| ten_rounds_no_output |' in ask,
                '十輪行 %d 行,最後 %s;要Jim出手含 ten=%s' % (len(ten), ten[-1:] , '| ten_rounds_no_output |' in ask))
        else:
            chk('P-9', len(ten) == 3 and '連續寫不出 0 次' in ten[-1] and 'ten_rounds_no_output' not in ask,
                '十輪行 %d 行,最後 %s;要Jim出手含 ten=%s' % (len(ten), ten[-1:], 'ten_rounds_no_output' in ask))
    return res


MUTS = [
    ('RP-7 十輪寫不出不叫(門檻改 99)', 'P-8', 'k >= 3 and k % 3 == 0', 'k >= 99 and k % 3 == 0'),
    ('RP-8 有新增檢查點也當寫不出', 'P-9', '    k = 0 if new else k + 1', '    k = k + 1'),
    ('RP-1 心跳拿掉進度四行', 'P-1', ' + progress_lines(doing)   # 035 第二項第 1 點', ''),
    ('RP-2 門檻改 99', 'P-3', 'STALL_ROUNDS = 3 ', 'STALL_ROUNDS = 99 '),
    ('RP-3 未知 key 不 raise(當成成立)', 'P-5',
     "        if r[2] not in CHECKS:\n            raise KeyError(",
     "        if r[2] not in CHECKS:\n            gone.append((r, 'x'))\n            continue\n            raise KeyError("),
    ('RP-4 入口檔檢查拿掉', 'P-6', '    entry_check()                                     # 035', '    pass  # '),
    ('RP-5 排到最後拿掉', 'P-3', '            q = [x for x in q if x not in d] + [x for x in q if x in d]', '            pass'),
    ('RP-6 撤銷拿掉(永遠不成立)', 'P-4',
     "    'progress_stalled': lambda ctx: (ctx['streak'] < STALL_ROUNDS,",
     "    'progress_stalled': lambda ctx: (False and ctx['streak'] < STALL_ROUNDS,"),
]


def main():
    os.makedirs(BOX, exist_ok=True)
    base = cases(SRC)
    for t, ok, info in base:
        print(('過  ' if ok else '紅  ') + t + ' | ' + info)
    s = open(SRC, encoding='utf-8').read()
    red = []
    for title, target, a, b in MUTS:
        if a not in s:
            red.append((title, False, '突變錨點找不到'))
            continue
        d = os.path.join(BOX, 'mut_' + title.split()[0])
        os.makedirs(d, exist_ok=True)
        mp = os.path.join(d, 'doorbell.py')
        open(mp, 'w', encoding='utf-8').write(s.replace(a, b, 1))
        got = cases(mp)
        flipped = [t for t, ok, _ in got if not ok]
        red.append((title, target in flipped, '翻紅:%s' % flipped))
    for title, ok, info in red:
        print(('  [有效翻紅] ' if ok else '  [無效] ') + title + ' | ' + info)
    nb = sum(1 for _, ok, _ in base if ok)
    nr = sum(1 for _, ok, _ in red if ok)
    print('\n正向 %d / %d;紅向有效 %d / %d;沙盒 %s' % (nb, len(base), nr, len(red), BOX))
    return 0 if nb == len(base) and nr == len(red) else 1


if __name__ == '__main__':
    sys.exit(main())
