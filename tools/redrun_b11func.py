# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 5 批:在另一個行程裡跑「查 · 已實作退回」第 11 批的 probe func(acc_032_recheck_b11_probe.func),
只把它的樹(pick_tree)與落檔夾(BOX)換成 redrun 的複本;probe 本身一個字不改。
用法:python tools\\redrun_b11func.py <樹複本> <落檔夾>
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b11_probe as M   # noqa: E402


def main():
    root, box = sys.argv[1:3]
    os.makedirs(box, exist_ok=True)
    M.BOX = box
    h = M.head()
    M.pick_tree = lambda: (root, 'redrun:' + os.path.basename(root), h)
    return M.func() or 0


if __name__ == '__main__':
    sys.exit(main())
