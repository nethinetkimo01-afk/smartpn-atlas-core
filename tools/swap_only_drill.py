# -*- coding: utf-8 -*-
"""swap_only_drill.py —— 只重跑『演練 3:搬庫』(沿用上一輪留在 D:\atlas_psim129 的鏡像 129;診斷/補跑用,不取代整輪演練的結論)。
用法(環境變數同整輪演練):ATLAS_DRILL=1 ATLAS_DRILL_SWAP_DIR=<待搬庫> python tools\swap_only_drill.py"""
import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import test_deploy_129_pack_drill as D  # noqa: E402

assert os.environ.get('ATLAS_DRILL') == '1' and D.DRILL_SWAP_DIR, '要設 ATLAS_DRILL=1 與 ATLAS_DRILL_SWAP_DIR'
try:
    D.dep.stop_service(D.SIM_PORT, timeout=10)
    D.kill_sim_pythons()
    D.swap_phase(D.double_click, 'swap-only')
finally:
    D.dep.stop_service(D.SIM_PORT, timeout=20)
    D.kill_sim_pythons()
    D.cleanup_tasks()
reds = [(n, d) for n, ok, d in D.RESULTS if not ok]
for n, d in reds:
    print('  [RED] %s — %s' % (n, d))
print('只跑搬庫演練:%d/%d 綠,%d 紅' % (len(D.RESULTS) - len(reds), len(D.RESULTS), len(reds)))
sys.exit(1 if reds else 0)
