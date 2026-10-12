# -*- coding: utf-8 -*-
"""量測輸出不得覆寫(中樞 20261012_0850 條 3):每份輸出帶時間戳檔名,前一份一律保留。

  from _outname import stamped
  path = stamped(os.path.join(OUT, '導入報告_OK.csv'))   # → 導入報告_OK_20261012_093015.csv(同秒再撞則加 _1、_2…)
  # ★絕不回傳已存在的路徑 ⇒ 不會蓋掉前一份
"""
import os
import time


def stamped(path):
    base, ext = os.path.splitext(path)
    ts = time.strftime('%Y%m%d_%H%M%S')
    p = '%s_%s%s' % (base, ts, ext)
    n = 0
    while os.path.exists(p):
        n += 1
        p = '%s_%s_%d%s' % (base, ts, n, ext)
    return p
