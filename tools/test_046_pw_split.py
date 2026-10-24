# -*- coding: utf-8 -*-
"""往來 046 第三項第 2 節 驗收:preflight 第 21 項把「受管檔案」與「更新包副本」分開計數。沙盒 DC\\9_待刪\\046_pw_<時間>\\。

  S-0 對照組:沙盒全乾淨 ⇒ exit 0
  S-1 只在沙盒 5_產出\\更新包\\ 放一次 ⇒ exit 1(範圍沒縮)、「受管檔案 0 檔、0 處」「更新包副本 1 檔、1 處」
  S-2 更新包放 1 檔、受管(3_過程)放 2 檔 ⇒ exit 1、「受管檔案 2 檔、2 處」「更新包副本 1 檔、1 處」(兩個數字分列,不合併成 3)
  S-3 只在受管放一次 ⇒ exit 1、「受管檔案 1 檔、1 處」「更新包副本 0 檔、0 處」
  RS-1 突變複本:更新包命中從 hits 濾掉(= 排除在掃描之外)⇒ S-1 變 exit 0 ⇒ 翻紅
  RS-2 突變複本:is_pack_copy 恆回 False(= 合併成一個數字)⇒ S-2 讀到「受管檔案 3 檔」⇒ 翻紅
★字串只從真秘密目錄在記憶體解開後寫進沙盒檔;每一格做完立刻刪檔;結束時再掃整個沙盒確認 0 處。
"""
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pw_presence as PP     # noqa: E402

BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '046_pw_' + time.strftime('%Y%m%d_%H%M%S'))


def run(tools, dc, tree):
    env = dict(os.environ, PW_TREE=tree)
    r = subprocess.run([sys.executable, os.path.join(tools, 'preflight.py'), '--dc', dc, '--items', '21'],
                       capture_output=True, encoding='utf-8', errors='replace', env=env)
    return r.returncode, (r.stdout + r.stderr).strip()[-400:]


def mutant(name, old, new):
    mt = os.path.join(BOX, name)
    os.makedirs(mt)
    for f in ('preflight.py', 'pw_presence.py'):
        shutil.copyfile(os.path.join(HERE, f), os.path.join(mt, f))
    s = open(os.path.join(mt, 'pw_presence.py'), encoding='utf-8').read()
    assert s.count(old) == 1, name
    open(os.path.join(mt, 'pw_presence.py'), 'w', encoding='utf-8').write(s.replace(old, new))
    return mt


def main():
    tok = PP.load()
    if tok is None:
        print('真秘密目錄解不開,測不了')
        return 2
    dc = os.path.join(BOX, 'DC')
    tree = os.path.join(BOX, 'tree')
    for d in PP.MANAGED:
        os.makedirs(os.path.join(dc, d))
        open(os.path.join(dc, d, 'a.md'), 'w', encoding='utf-8').write('# 乾淨\n')
    pack = os.path.join(dc, '5_產出', '更新包', 'SmartPN_Install_129')
    os.makedirs(pack)
    os.makedirs(tree)
    open(os.path.join(tree, 'x.py'), 'w', encoding='utf-8').write('print(1)\n')
    m1 = mutant('mut_exclude', '    if hits:\n        # 往來 046', '    hits = [(p, k) for p, k in hits if not is_pack_copy(dc, p)]\n    if hits:\n        # 往來 046')
    m2 = mutant('mut_merge', '    return os.path.normcase(os.path.abspath(p)).startswith(base)', '    return False')
    res = []

    def chk(t, ok, info):
        res.append((t, ok))
        print(('過  ' if ok else '紅  ') + t + ' | ' + info)

    def plant(path):
        open(path, 'wb').write(b'# x\n' + tok + b'\n')

    rc, o = run(HERE, dc, tree)
    chk('S-0 乾淨 exit 0', rc == 0, '%d %s' % (rc, o))

    pp = os.path.join(pack, 'plant.md')
    plant(pp)
    rc, o = run(HERE, dc, tree)
    rc1, o1 = run(m1, dc, tree)
    chk('S-1 只在更新包 exit 1、分列 0 / 1', rc == 1 and '受管檔案 0 檔、0 處' in o and '更新包副本 1 檔、1 處' in o, '%d %s' % (rc, o))
    chk('RS-1 紅向 更新包排除在外 ⇒ exit 0(S-1 翻紅,有效)', rc1 == 0, '%d %s' % (rc1, o1))

    q1, q2 = os.path.join(dc, '3_過程', 'p1.md'), os.path.join(dc, '3_過程', 'p2.md')
    plant(q1)
    plant(q2)
    rc, o = run(HERE, dc, tree)
    rc2, o2 = run(m2, dc, tree)
    chk('S-2 兩種都有 exit 1、分列 2 / 1', rc == 1 and '受管檔案 2 檔、2 處' in o and '更新包副本 1 檔、1 處' in o, '%d %s' % (rc, o))
    chk('RS-2 紅向 合併成一個數字 ⇒ 受管檔案 3 檔(S-2 翻紅,有效)', rc2 == 1 and '受管檔案 3 檔、3 處' in o2 and '更新包副本 0 檔' in o2, '%d %s' % (rc2, o2))

    os.remove(pp)
    os.remove(q2)
    rc, o = run(HERE, dc, tree)
    os.remove(q1)
    chk('S-3 只在受管 exit 1、分列 1 / 0', rc == 1 and '受管檔案 1 檔、1 處' in o and '更新包副本 0 檔、0 處' in o, '%d %s' % (rc, o))

    left = 0
    for dp, dns, fns in os.walk(BOX):
        for fn in fns:
            left += open(os.path.join(dp, fn), 'rb').read().count(tok)
    chk('沙盒收尾 0 處', left == 0, '沙盒全掃 %d 處' % left)
    n = sum(1 for _, ok in res if ok)
    print('\n%d / %d 過;沙盒 %s' % (n, len(res), BOX))
    return 0 if n == len(res) else 1


if __name__ == '__main__':
    sys.exit(main())
