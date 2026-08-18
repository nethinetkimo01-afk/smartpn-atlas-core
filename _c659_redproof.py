# -*- coding: utf-8 -*-
r"""★C-659 · ★D3 紅向 —— ★弄壞 → ★必翻紅 → ★還原(★還原後 sha256 逐位元相同)。

★★弄壞的是【被測的那件事】,★不是判準:
  ★把 `atlas_i18n.js` 的 `list.tag.not`(★非我維護)三語★都改成與 `list.tag.mine` ★一模一樣的字
  ⇒ ★★畫面上【我的】與【非我】★印出同一個字 ⇒ ★★使用者★分不出來 ⇒ 「標示清楚」★不成立。

★★這一支要證明的是:★act32 的判準③【★兩種狀態的字不相同】★★真的在量東西 ——
  ★若把兩邊的字改成一樣它★還是綠,★那條判準就是【★恆綠】,★裁定 7 那一列的綠★不算數。
  (★09 第 29/30 次:★恆綠的綠與沒測是同一件事。)

★★期望:★RC = **1**(翻紅);★還原後 `atlas_i18n.js` sha256 ★逐位元相同。
"""
import hashlib
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
os.environ.setdefault('SIM7_DATE', '20260819_C659RED')

HERE = os.path.dirname(os.path.abspath(__file__))
TGT = os.path.join(HERE, 'atlas_i18n.js')


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def main():
    orig = io.open(TGT, encoding='utf-8', newline='').read()
    h0 = sha(TGT)
    print('★被測物 atlas_i18n.js sha256(弄壞前) %s' % h0)

    m_mine = re.search(r"^(\s*)'list\.tag\.mine':\s*(\{[^}]*\}),\s*$", orig, re.M)
    m_not = re.search(r"^(\s*)'list\.tag\.not':\s*(\{[^}]*\}),\s*$", orig, re.M)
    if not (m_mine and m_not):
        print('★★找不到要弄壞的那兩行 ⇒ ★先修這一支,不要動被測物(D6)')
        return 2
    broken = orig[:m_not.start()] + \
        "%s'list.tag.not':  %s,\n" % (m_not.group(1), m_mine.group(2)) + \
        orig[m_not.end() + 1:]
    print('★弄壞:`list.tag.not` %s → %s' % (m_not.group(2), m_mine.group(2)))

    rc = 2
    try:
        io.open(TGT, 'w', encoding='utf-8', newline='').write(broken)
        assert sha(TGT) != h0, '★★沒真的改到檔 ⇒ 紅向是假的'
        sys.argv = [sys.argv[0], '--act', '32', '--headless']
        import s14_run as R
        rc = R.main()
    finally:
        io.open(TGT, 'w', encoding='utf-8', newline='').write(orig)

    h1 = sha(TGT)
    print('★★紅向 RC = %s(★期望 1 = 翻紅)' % rc)
    print('★被測物 atlas_i18n.js sha256(還原後) %s ⇒ ★逐位元相同 %s' % (h1, h1 == h0))
    return 0 if (rc == 1 and h1 == h0) else 1


if __name__ == '__main__':
    sys.exit(main())
