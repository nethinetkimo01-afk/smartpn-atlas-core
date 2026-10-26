# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 7 批起:在另一個行程裡跑「查 · 已實作退回」第 14 批以後的 probe。

為什麼不直接用 redrun_pfunc.py:第 14 批 probe(acc_032_recheck_b14_probe)的沙盒站(Srv)、落檔(save)、
狀態檔(state)、量表複本(mk_tools / SRC_TOOLS)讀的都是【第 13 批模組 P13 的全域】;只換 b14 模組自己的 BOX
⇒ 落檔會寫回 `9_待刪\\032_recheck\\`(「查 · 已實作退回」的證據檔)。本支把 BOX 與指定全域在 b14 模組與 P13 兩邊一起換。
probe 本身一個字不改。
用法:python tools\\redrun_pfunc2.py <模組名> <函式名> <樹複本> <落檔夾> [全域名=值 ...]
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
import acc_032_recheck_b13_probe as P13   # noqa: E402


def main():
    mod, fn, root, box = sys.argv[1:5]
    os.makedirs(box, exist_ok=True)
    M = importlib.import_module(mod)
    mods = [M] if M is P13 else [M, P13]
    h = P11.head()
    pick = lambda: (root, 'redrun:' + os.path.basename(root), h)   # noqa: E731
    P11.pick_tree = pick
    for m in mods:
        m.BOX = box
        if hasattr(m, 'pick_tree'):
            m.pick_tree = pick
    for kv in sys.argv[5:]:
        k, v = kv.split('=', 1)
        if k == 'SRV_SRC':
            d = list(P13.Srv.__init__.__defaults__)
            d[-1] = v
            P13.Srv.__init__.__defaults__ = tuple(d)
        else:
            for m in mods:
                setattr(m, k, v)
    assert all(m.BOX == box for m in mods) and P13.BOX == box, '落檔夾沒換成功 ⇒ 不跑(會寫回 032_recheck)'
    return getattr(M, fn)() or 0


if __name__ == '__main__':
    sys.exit(main())
