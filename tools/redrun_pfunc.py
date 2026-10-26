# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」:在另一個行程裡跑「查 · 已實作退回」第 11 批以後的 probe(它們都借 b11 probe 的 pick_tree 取樹),
只把樹(pick_tree)、落檔夾(BOX)與指定的模組全域換成 redrun 的複本;probe 本身一個字不改。
用法:python tools\\redrun_pfunc.py <模組名> <函式名> <樹複本> <落檔夾> [全域名=值 ...]
  全域名 SRV_SRC 特別處理:沙盒站的庫來源(Srv.__init__ 的 src 預設值)換成那一個路徑。
"""
import importlib
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b11_probe as P11   # noqa: E402


def main():
    mod, fn, root, box = sys.argv[1:5]
    os.makedirs(box, exist_ok=True)
    M = importlib.import_module(mod)
    M.BOX = box
    h = P11.head()
    pick = lambda: (root, 'redrun:' + os.path.basename(root), h)   # noqa: E731
    P11.pick_tree = pick
    if hasattr(M, 'pick_tree'):
        M.pick_tree = pick
    for kv in sys.argv[5:]:
        k, v = kv.split('=', 1)
        if k == 'SRV_SRC':
            d = list(M.Srv.__init__.__defaults__)
            d[-1] = v
            M.Srv.__init__.__defaults__ = tuple(d)
        else:
            setattr(M, k, v)
    return getattr(M, fn)() or 0


if __name__ == '__main__':
    sys.exit(main())
