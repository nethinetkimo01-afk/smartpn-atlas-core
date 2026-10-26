# -*- coding: utf-8 -*-
"""第 8 批:各條借的判定函式在那一刻落檔上先跑一次(只讀,看基線子項)。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_032_recheck_b14 as B14   # noqa: E402
import acc_032_recheck_b15 as B15   # noqa: E402
import acc_032_recheck_b16 as B16   # noqa: E402
import acc_032_recheck_b17 as B17   # noqa: E402

for nm, f in (('71 i210', B14.i210), ('72 i212', B15.i212), ('73 i215', B15.i215), ('74 i219', B15.i219),
              ('75 i225', B15.i225), ('76 i227', B16.i227), ('77 i238', B16.i238), ('78 i239', B16.i239),
              ('79 i242', B17.i242), ('80 i243', B17.i243)):
    print('=====', nm)
    try:
        for x in f():
            print('  [%s] %s\n      %s' % (x['結果'], x['項'][:150], str(x['got'])[:600]))
    except Exception as e:
        print('  例外', type(e).__name__, e)
