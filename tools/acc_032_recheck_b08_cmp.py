# -*- coding: utf-8 -*-
"""第 8 批從頭重做(上一輪 07:16 無聲死亡)之後:比對第 08批_結果.jsonl 裡【上一輪那一組】與【本輪重做那一組】。

每段取 at 早於 --cut 的最後一筆 = 上一輪;at 晚於 --cut 的最後一筆 = 本輪重做。
逐段比 verdict 與每個子項的 (k, r);got 只列出不同的數目(時間、路徑、截圖 sha 每輪本來就會變,不當判準)。

用法:python tools/acc_032_recheck_b08_cmp.py --cut 2026-10-25T07:30:00
"""
import argparse
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
RES = os.path.join(r'D:\smartpn-datacenter\DC', '5_產出', '032_往來', '查已實作退回', '第08批_結果.jsonl')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cut', required=True)
    ap.add_argument('--old-before', default=None, help='上一輪那一組只取 at 早於此時刻的(跳過本輪中途作廢的那一趟)')
    a = ap.parse_args()
    old, new = {}, {}
    for ln in io.open(RES, encoding='utf-8'):
        if not ln.strip():
            continue
        d = json.loads(ln)
        if d['verdict'] == '檢查程式錯(不計)':
            continue
        if d['at'] >= a.cut:
            new[d['seg']] = d
        elif not a.old_before or d['at'] < a.old_before:
            old[d['seg']] = d
    same_v = same_s = 0
    for k in range(1, 16):
        o, n = old.get(k), new.get(k)
        if not o or not n:
            print('第 %d 段:缺(上一輪 %s / 本輪 %s)' % (k, bool(o), bool(n)))
            continue
        so = [(s['k'], s['r']) for s in o['subs']]
        sn = [(s['k'], s['r']) for s in n['subs']]
        gd = sum(1 for x, y in zip(o['subs'], n['subs']) if x['got'] != y['got'])
        v_ok = o['verdict'] == n['verdict']
        s_ok = so == sn
        same_v += v_ok
        same_s += s_ok
        print('第 %2d 段 %-18s 判定 %s → %s %s;子項 %d / %d 結果%s;got 字面不同 %d 格' % (
            k, n['id'], o['verdict'], n['verdict'], '相同' if v_ok else '★不同', len(so), len(sn),
            '逐項相同' if s_ok else '★不同', gd))
        if not s_ok:
            for x in sorted(set(so) ^ set(sn)):
                print('     差:%s %s(%s)' % (x[0], x[1], '上一輪' if x in so else '本輪'))
    print('判定相同 %d / 15;子項結果逐項相同 %d / 15' % (same_v, same_s))
    return 0 if same_v == 15 else 1


if __name__ == '__main__':
    sys.exit(main())
