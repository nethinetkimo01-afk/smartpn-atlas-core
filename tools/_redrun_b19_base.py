# -*- coding: utf-8 -*-
"""第 19 批:只印各條量表的基線(不寫結果檔),先抓量表自己的錯。"""
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import redrun_b19 as B   # noqa: E402

for n, g in ((181, B.j181), (182, B.j182), (184, B.j184), (185, B.j185), (186, B.j186), (187, B.j187), (188, B.j188), (189, B.j189), (190, B.j190)):
    try:
        for name, res, got in g(B.ctx0()):
            print(n, '[%s]' % res, name[:50], '::', got[:260])
    except Exception as e:  # noqa: BLE001
        import traceback
        print(n, '量表崩', traceback.format_exc()[-800:])
