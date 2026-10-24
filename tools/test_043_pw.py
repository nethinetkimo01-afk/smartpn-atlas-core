# -*- coding: utf-8 -*-
"""往來 043 第四項 紅向:preflight 第 21 項(密碼字串出現即紅)。沙盒 DC\\9_待刪\\043_pw_<時間>\\。

  W-0 對照組:沙盒 DC 五個受管夾 + 沙盒程式樹都乾淨 ⇒ `preflight --items 21` exit 0
  W-1 (043 紅向)在沙盒受管檔放一次那個字串 ⇒ exit 1;放在沙盒程式樹 ⇒ exit 1
  W-2 (043 紅向)拿掉 ⇒ exit 0
  W-3 秘密目錄讀不到(PW_DIR 指到空夾)⇒ exit 1(不能舉證「不含」)
  W-4 字串放在 9_待刪\\(不是受管)⇒ exit 0(範圍照 043 第四項列名)
  RW-1 突變複本:比對拿掉(k = 0)⇒ W-1 放了也 exit 0 ⇒ 翻紅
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

BOX = os.path.join(r'D:\smartpn-datacenter\DC\9_待刪', '043_pw_' + time.strftime('%Y%m%d_%H%M%S'))


def run(tools, dc, tree, pwdir=None):
    env = dict(os.environ, PW_TREE=tree)
    if pwdir:
        env['PW_DIR'] = pwdir
    r = subprocess.run([sys.executable, os.path.join(tools, 'preflight.py'), '--dc', dc, '--items', '21'],
                       capture_output=True, encoding='utf-8', errors='replace', env=env)
    return r.returncode, (r.stdout + r.stderr).strip()[-300:]


def main():
    tok = PP.load()
    if tok is None:
        print('真秘密目錄解不開,測不了')
        return 2
    dc = os.path.join(BOX, 'DC')
    tree = os.path.join(BOX, 'tree')
    for d in PP.MANAGED + ('9_待刪',):
        os.makedirs(os.path.join(dc, d))
        open(os.path.join(dc, d, 'a.md'), 'w', encoding='utf-8').write('# 乾淨\n')
    os.makedirs(tree)
    open(os.path.join(tree, 'x.py'), 'w', encoding='utf-8').write('print(1)\n')
    res = []

    def chk(t, ok, info):
        res.append((t, ok))
        print(('過  ' if ok else '紅  ') + t + ' | ' + info)

    def plant(path):
        open(path, 'wb').write(b'# x\n' + tok + b'\n')

    rc, o = run(HERE, dc, tree)
    chk('W-0 乾淨 exit 0', rc == 0, '%d %s' % (rc, o))
    p1 = os.path.join(dc, '3_過程', 'plant.md')
    plant(p1)
    rc, o = run(HERE, dc, tree)
    chk('W-1a 受管檔放一次 exit 1', rc == 1 and '1 檔' in o, '%d %s' % (rc, o))
    # RW-1:突變複本
    mt = os.path.join(BOX, 'mut_tools')
    os.makedirs(mt)
    for f in ('preflight.py', 'pw_presence.py'):
        shutil.copyfile(os.path.join(HERE, f), os.path.join(mt, f))
    s = open(os.path.join(mt, 'pw_presence.py'), encoding='utf-8').read()
    assert '                k = data.count(tok)\n' in s
    open(os.path.join(mt, 'pw_presence.py'), 'w', encoding='utf-8').write(s.replace('                k = data.count(tok)\n', '                k = 0\n'))
    rc_m, o_m = run(mt, dc, tree)
    os.remove(p1)
    rc, o = run(HERE, dc, tree)
    chk('W-2 拿掉 exit 0', rc == 0, '%d %s' % (rc, o))
    p2 = os.path.join(tree, 'plant.py')
    plant(p2)
    rc, o = run(HERE, dc, tree)
    os.remove(p2)
    chk('W-1b 程式樹放一次 exit 1', rc == 1, '%d %s' % (rc, o))
    empty = os.path.join(BOX, 'no_secret')
    os.makedirs(empty)
    rc, o = run(HERE, dc, tree, pwdir=empty)
    chk('W-3 秘密讀不到 exit 1', rc == 1 and '讀不到或解不開' in o, '%d %s' % (rc, o))
    p3 = os.path.join(dc, '9_待刪', 'plant.md')
    plant(p3)
    rc, o = run(HERE, dc, tree)
    os.remove(p3)
    chk('W-4 放在 9_待刪 不算受管 exit 0', rc == 0, '%d %s' % (rc, o))
    chk('RW-1 紅向 比對拿掉 ⇒ 放了也 exit 0(W-1a 翻紅,有效)', rc_m == 0, '%d %s' % (rc_m, o_m))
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
