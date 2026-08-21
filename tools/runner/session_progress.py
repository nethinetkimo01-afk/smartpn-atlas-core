# -*- coding: utf-8 -*-
r"""A1-1：一個 A 項做完 → 推 STATUS（進度＋心跳）＋ 寫 `_next_session.txt`。

★這支要解的形狀（ORDERS_20260813_0800 A1-1）：
  一輪約 1 小時就會 context 滿，今天會撞很多次。撞到不是故障，是**正常運作** ——
  前提是**交接資訊留在檔案上**。留在腦子裡的東西，session 一結束就等於沒有。
  ∴ 每完成一項就把三件事寫成檔：做到第幾項、最後活動時間、下一棒該接什麼。

★為什麼 `_next_session.txt` 不能用 STATUS 的「下一項」欄頂替：
  STATUS 的欄位是**給中樞看的狀態**（結構化、每輪被覆寫）；
  `_next_session.txt` 是**給下一棒的一句話**——它要能講「已經做到哪、
  有什麼坑、不要重做什麼」，那是敘述不是狀態。混在一起的下場是
  兩個讀者都拿到半份自己要的東西。

★行號的已知落差（據實記錄，不假裝一致）：
  工單說 STATUS「第 2 行寫進度、第 4 行寫紅燈、第 7 行寫心跳」，
  但 STATUS 的九欄順序是 Jim 2026-08-10 **定死**的（`status_push.FIELDS`：
  更新時間／現在在跑／進度／上一項實得／⛔紅燈／下一項／待裁事項／
  上次執行的ORDERS／心跳），改序會違反那條裁定。
  處置：**不改序**，改成讓「第 2 行」也帶得到進度 —— `現在在跑` 一律以
  「第 N/12 項」開頭。∴ 按欄名讀或按行號讀，兩種讀法都拿得到進度，
  而且沒有任何一份文件被推翻。差異本身寫進 STATUS 待裁，留給 Jim 一次看。
"""
import argparse
import os
import subprocess
import sys
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
DC = r'D:\smartpn-datacenter'
NEXT = os.path.join(DC, '_next_session.txt')
STATUS_PUSH = os.path.join(WORK, 'tools', 'status_push.py')
# ★順序＝ORDERS_20260813_0900 內容區的順序，**不是** A 編號的數字序。
#   工單刻意把 A3 排在 A11 之後、A13 最後。照數字排會讓「第 N 項」指到別的東西，
#   而 `_next_session.txt` 與 STATUS 的進度都靠這個 N 對齊。
ITEMS = ['A0', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10', 'A11',
         'A3', 'A12', 'A13']


def write_next(done_item, next_item, text, path=NEXT):
    """給下一棒的一句話。★格式由工單 A0-1 定死：

        已完成到 <項>|下一項 <項>|<一句話交代>

    ★覆寫不追加（工單明文「覆蓋不追加」）：追加的話下一棒得自己判哪一句才是
      現在的，而「判斷交接資訊」正是交接最不該出現的工作。
    ★第一行就是那個三段式，時間戳放第二行 —— 讀的人（與腳本）第一行就拿得到答案。
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    stamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %z')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('已完成到 %s|下一項 %s|%s\n' % (done_item, next_item,
                                            ' '.join(text.strip().split())))
        f.write('（寫於 %s）\n' % stamp)
    return path


def push(progress, now, last, red, nxt, pending):
    cmd = [sys.executable, STATUS_PUSH, '--now', now, '--progress', progress,
           '--last', last, '--red', red, '--next', nxt, '--pending', pending,
           '--no-git']
    p = subprocess.run(cmd, cwd=WORK, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=900)
    out = p.stdout.decode('utf-8', 'replace')
    print(out[-500:])
    return p.returncode


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--item', required=True,
                    help='剛完成（或正在做）的項目代號，例：A1')
    ap.add_argument('--last', required=True, help='該項的實得（要有數字）')
    ap.add_argument('--next', required=True, dest='nxt', help='下一項是什麼')
    ap.add_argument('--next-session', required=True,
                    help='給下一棒的一句話（會寫進 _next_session.txt）')
    ap.add_argument('--red', default='無')
    ap.add_argument('--pending', default='無')
    ap.add_argument('--done', action='store_true',
                    help='這一項已完成（否則視為進行中）')
    a = ap.parse_args(argv)

    n = ITEMS.index(a.item) + 1 if a.item in ITEMS else 0
    word = '完成' if a.done else '進行中'
    progress = ('第 %d/%d 項%s（%s）；順序＝%s'
                % (n, len(ITEMS), word, a.item, '→'.join(ITEMS)))
    # ★「現在在跑」＝ STATUS 第 2 行，刻意讓它也帶進度（見檔頭「行號的已知落差」）
    now = '第 %d/%d 項%s：%s' % (n, len(ITEMS), word, a.item)

    rc = push(progress, now, a.last, a.red, a.nxt, a.pending)
    p = write_next(a.item if a.done else '（%s 進行中）' % a.item,
                   a.nxt, a.next_session)
    print('✅ 已寫 %s' % p)
    print('✅ 進度：%s' % progress)
    return rc


if __name__ == '__main__':
    sys.exit(main())
