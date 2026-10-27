# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 1 批:在今天的 HEAD 樹複本上重跑「跑 · M1 紅向」量表的【基線那一趟】(不造破壞)。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`〈量表從哪來〉。
落檔沿用紅向線各批的落檔夾(`<沙盒>\\b11|b12|b13\\<kind>_base\\`);同一 HEAD 已跑過且 rc 0 就重用(各 infra 的 _redrun_done.json)。
用法:python tools/pending_225_b01_base.py <b11|b12|b13> <kind>
  b11:docs / api / ui     b12:docs / api / ui     b13:i18n / scan
瀏覽器那幾個(b11 ui / b12 ui / b13 i18n / b13 scan)經 heavy.py run 4 起。
"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
sys.path.insert(0, __import__('os').path.dirname(__file__))


def main():
    b, kind = sys.argv[1], sys.argv[2]
    if b == 'b11':
        import redrun_b11 as M
        f = {'docs': M.docs11, 'api': M.api11, 'ui': M.ui11}[kind]
    elif b == 'b12':
        import redrun_b12_infra as M
        f = {'docs': M.docs12, 'api': M.api12, 'ui': M.ui12}[kind]
    else:
        import redrun_b13_infra as M
        f = {'i18n': M.i18n13, 'scan': M.scan13}[kind]
    d, made, J = f('base')
    print('落檔夾', d)
    print('鍵', list(J)[:60] if isinstance(J, dict) else type(J))
    return 0 if J else 1


if __name__ == '__main__':
    sys.exit(main())
