# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」:在另一個行程裡跑「查 · 已實作退回」的量測 probe / http 工具,只把樹複本與落檔夾換掉。
(http 工具在行程內 import 產品的 database / app,同一行程換樹會吃到快取 ⇒ 每個樹複本一個行程。)
用法:python tools\\redrun_probe.py <模組名> <函式名 或 main> <樹複本> <落檔夾> [傳給 main 的參數 ...]
  例:python tools\\redrun_probe.py acc_032_recheck_b04_http main <tree> <box> --out <box>\\b04_http_main.json
"""
import importlib
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    mod_name, fn, root, box = sys.argv[1:5]
    rest = sys.argv[5:]
    m = importlib.import_module(mod_name)
    m.BOX = box
    m.tree = lambda: root
    extra = os.environ.get('REDRUN_PATCH')          # 另加的病(JSON:{案名: [檔, 原句, 改成]}),走工具自己的 red_tree(assert 恰好 1 處)
    if extra:
        import json
        tgt = m if hasattr(m, 'PATCH') else None
        if tgt is None:                              # probe 本身沒有 PATCH ⇒ 用它借的 http 模組那一份
            for v in vars(m).values():
                if getattr(v, 'PATCH', None) is not None and hasattr(v, 'red_tree'):
                    tgt = v
                    v.BOX = box
                    v.tree = lambda: root
        tgt.PATCH.update({k: tuple(v) for k, v in json.loads(extra).items()})
    for v in list(vars(m).values()):                 # probe 借的 http 模組:樹與落檔夾一起換
        if hasattr(v, 'red_tree') and hasattr(v, 'tree') and v is not m:
            v.BOX = box
            v.tree = lambda: root
    os.makedirs(box, exist_ok=True)
    if fn == 'main':
        sys.argv = [mod_name + '.py'] + rest
        return m.main() or 0
    if ':' in fn:                                    # review:BR01 ⇒ review('BR01')(b05 probe 的病案)
        f, arg = fn.split(':', 1)
        return getattr(m, f)(arg) or 0
    return getattr(m, fn)() or 0


if __name__ == '__main__':
    sys.exit(main())
