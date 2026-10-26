# -*- coding: utf-8 -*-
"""往來 050 第二項:門鈴開場報待中樞裁存量 —— 直接測 doorbell.hub_pending / with_pending。

  Q-0 全部都有 N-裁 列 ⇒ 0 筆,現在在做原樣不加字
  Q-1 兩筆沒裁(往來 001 / 往來 047)⇒ 還剩 2 筆,最早第 2 筆,日期取 001 工單檔名 2026-10-19
  Q-2 段·項欄寫「已裁(…)」的主筆不算沒裁
  Q-3 最早那一筆沒寫「往來 NNN」⇒ 日期不明(不猜)
  Q-4 清單檔不存在 ⇒ 現在在做寫「待中樞裁清單讀不到」(不靜默當成 0)
  Q-5 工單已移 `_已結案` 資料夾 ⇒ 照樣取得到日期
  Q-6 真 DC 現行清單 ⇒ 印出(照實,不設期望值)
  Q-7 「卡在哪一項」(空轉警報用)把存量尾巴拿掉,沒尾巴的原樣
  紅向 RQ-1 拿掉「有 N-裁 列就不算」⇒ Q-0 翻紅;RQ-2 拿掉「已裁」判斷 ⇒ Q-2 翻紅;RQ-3 讀不到改回 0 筆 ⇒ Q-4 翻紅;
       RQ-4 尾巴不拿掉 ⇒ Q-7 翻紅
沙盒:DC\\9_待刪\\050_pending_<時間>\\。用法:python tools/test_050_pending.py
"""
import importlib.util
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'doorbell.py')
BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '050_pending_' + time.strftime('%Y%m%d_%H%M%S'))
REAL_DC = r'D:\smartpn-datacenter\DC'
HEAD = '# 待中樞裁\n\n| # | 段 · 項 | 問題 | 依據 | 目前 |\n|---|---|---|---|---|\n'


def load(path, tag, dc):
    os.environ['DOORBELL_DC'] = dc
    sys.path.insert(0, HERE)
    spec = importlib.util.spec_from_file_location('db_' + tag, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def mkdc(name, body, closed=False):
    dc = os.path.join(BOX, name)
    ch = os.path.join(dc, r'2_指令\00_中樞與執行端往來')
    os.makedirs(os.path.join(ch, '_已結案'))
    os.makedirs(os.path.join(dc, '5_產出'))
    open(os.path.join(ch, '_已結案' if closed else '', '001_中樞_復工_20261019.md'), 'w', encoding='utf-8').write('x')
    open(os.path.join(ch, '047_中樞_排除_20261025.md'), 'w', encoding='utf-8').write('x')
    if body is not None:
        open(os.path.join(dc, r'5_產出\待中樞裁_20261017起.md'), 'w', encoding='utf-8').write(HEAD + body)
    return dc


def cases(src, tag):
    r = []
    dc = mkdc(tag + '_q0', '| 1 | 往來 001 · a | q | b | c |\n| 1-裁 | 中樞裁定 | 要 | x | y |\n')
    db = load(src, tag + 'q0', dc)
    r.append(('Q-0', db.hub_pending() == (0, None, None) and db.with_pending('做 X') == '做 X', db.hub_pending()))
    dc = mkdc(tag + '_q1', '| 1 | 往來 001 · a | q | b | c |\n| 1-裁 | 裁 | x | y | z |\n'
              '| 2 | 往來 001 第八項 · b | q | b | c |\n| 3 | 往來 047 第一項 | q | b | c |\n')
    db = load(src, tag + 'q1', dc)
    w = db.with_pending('做 X')
    r.append(('Q-1', db.hub_pending() == (2, 2, '2026-10-19') and '還剩 2 筆,最早第 2 筆 2026-10-19' in w, w))
    dc = mkdc(tag + '_q2', '| 11 | 已裁(2026-10-19 中樞) | q | b | c |\n| 12 | 往來 047 第一項 | q | b | c |\n')
    db = load(src, tag + 'q2', dc)
    r.append(('Q-2', db.hub_pending() == (1, 12, '2026-10-25'), db.hub_pending()))
    dc = mkdc(tag + '_q3', '| 5 | 門鈴 · 收工行 | q | b | c |\n| 6 | 往來 047 | q | b | c |\n')
    db = load(src, tag + 'q3', dc)
    r.append(('Q-3', db.hub_pending() == (2, 5, '日期不明'), db.hub_pending()))
    dc = mkdc(tag + '_q4', None)
    db = load(src, tag + 'q4', dc)
    w = db.with_pending('做 X')
    r.append(('Q-4', db.hub_pending() is None and '待中樞裁清單讀不到' in w, w))
    dc = mkdc(tag + '_q5', '| 7 | 往來 001 · a | q | b | c |\n', closed=True)
    db = load(src, tag + 'q5', dc)
    r.append(('Q-5', db.hub_pending() == (1, 7, '2026-10-19'), db.hub_pending()))
    b = [db._bare(db.with_pending('做 X')), db._bare('做 Y'), db._bare('做 Z(待中樞裁還剩 3 筆,最早第 1 筆 日期不明;往來 050 第二項)')]
    r.append(('Q-7', b == ['做 X', '做 Y', '做 Z'], b))
    return r


def mutate(name, old, new):
    t = open(SRC, encoding='utf-8').read()
    assert t.count(old) == 1, (name, t.count(old))
    path = os.path.join(BOX, 'doorbell_%s.py' % name)
    open(path, 'w', encoding='utf-8').write(t.replace(old, new))
    return path


def main():
    os.makedirs(BOX)
    ok = True
    print('== 正向 ==')
    for k, good, got in cases(SRC, 'ok'):
        ok &= good
        print('%s %s  %s' % ('過' if good else '不過', k, got))
    db = load(SRC, 'real', REAL_DC)
    print('Q-6 真 DC:hub_pending() = %r;with_pending → %s' % (db.hub_pending(), db.with_pending('(示例)')))
    print('== 紅向(突變複本必須讓指定那一項翻紅)==')
    reds = [
        ('RQ-1', 'Q-0', 'n not in ruled and not main[n]', 'not main[n]'),
        ('RQ-2', 'Q-2', "n not in ruled and not main[n].startswith('已裁')", 'n not in ruled'),
        ('RQ-4', 'Q-7', "    return re.sub(r'[\\(", "    return doing or re.sub(r'[\\("),
        ('RQ-3', 'Q-4', "    except OSError:\n        return None\n    main, ruled", "    except OSError:\n        return 0, None, None\n    main, ruled"),
    ]
    for rid, target, old, new in reds:
        path = mutate(rid, old, new)
        res = dict((k, g) for k, g, _ in cases(path, rid))
        flipped = res[target] is False
        ok &= flipped
        print('%s %s:%s %s' % ('有效' if flipped else '無效', rid, target, '翻紅' if flipped else '沒翻紅'))
    os.environ.pop('DOORBELL_DC', None)
    shutil.rmtree(BOX, ignore_errors=True)
    print('沙盒已清:%s' % (not os.path.exists(BOX)))
    print('總結:%s' % ('全過' if ok else '有不過'))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
