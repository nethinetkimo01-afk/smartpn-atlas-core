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
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# ★紅向框架:量測站埠預設 5153(不撞別人的 5141);證據日期每輪自帶 tag,先刪舊檔 ⇒ 沒跑出來就是取不到。
os.environ.setdefault('SIM7_PORT', '5153')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
ORD = r'D:\smartpn-datacenter\DC\3_過程\劇本證據'


def run_act_inproc(act, step_prefix, date):
    """同一行程內跑 s14_run.main()(本檔原本的跑法),回 (rc, [(step, ok, actual)])。
    觀測值 = 該幕被測步驟寫進證據檔的畫面/庫實得(產品行為)。"""
    import sim7_env as E
    E.RUN_DATE = date
    E.SHOT = os.path.join(E.ORD, 'shots_%s' % date)
    out = os.path.join(E.ORD, 'S14_act%s_%s.json' % (act, date))
    if os.path.exists(out):
        os.remove(out)
    import s14_run as R
    sys.argv = [sys.argv[0], '--act', act, '--headless']
    try:
        rc = R.main()
    except SystemExit as ex:              # start_server 遇埠被佔會 SystemExit
        print('★s14_run 中斷:%s' % ex)
        rc = None
    rows = []
    if os.path.exists(out):
        for row in json.load(io.open(out, encoding='utf-8')):
            if str(row['step']).startswith(step_prefix) and row.get('act') != '一':
                rows.append((step_prefix, row['verdict'] == '過', str(row['actual'])))
    return rc, rows

import re                                 # noqa: E402

TGT = os.path.join(HERE, 'atlas_i18n.js')
STEP = 'R7-1'


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def main():
    orig = io.open(TGT, encoding='utf-8', newline='').read()
    h0 = sha(TGT)
    print('★被測物 atlas_i18n.js sha256(弄壞前) %s' % h0)

    m_mine = re.search(r"^(\s*)'list\.tag\.mine':\s*(\{[^}]*\}),\s*$", orig, re.M)
    m_not = re.search(r"^(\s*)'list\.tag\.not':\s*(\{[^}]*\}),\s*$", orig, re.M)
    mech = None
    if not (m_mine and m_not):
        mech = '找不到要弄壞的那兩行(list.tag.mine / list.tag.not)'
        broken = None
    else:
        old_line = orig[m_not.start():m_not.end() + 1]
        new_line = "%s'list.tag.not':  %s,\n" % (m_not.group(1), m_mine.group(2))
        try:
            broken = RF.replace_once(orig, old_line, new_line)   # 機制層:錨點恰好一處、換了要變
        except RF.RedInvalid as ex:
            mech, broken = str(ex), None
        print('★弄壞:`list.tag.not` %s → %s' % (m_not.group(2), m_mine.group(2)))

    # 紅向框架:先跑正向一輪取觀測值
    rc0, rows0 = run_act_inproc('32', STEP, 'rfE_c659_good')
    print('★★正向 RC = %s;%s' % (rc0, [(r[0], r[1]) for r in rows0]))

    rc, rows = 2, []
    try:
        if broken is not None:
            io.open(TGT, 'w', encoding='utf-8', newline='').write(broken)
            if sha(TGT) == h0:
                mech = '★★沒真的改到檔 ⇒ 紅向是假的'
            else:
                rc, rows = run_act_inproc('32', STEP, 'rfE_c659_bad')
    finally:
        io.open(TGT, 'w', encoding='utf-8', newline='').write(orig)

    h1 = sha(TGT)
    print('★★紅向 RC = %s(★期望 1 = 翻紅)' % rc)
    print('★被測物 atlas_i18n.js sha256(還原後) %s ⇒ ★逐位元相同 %s' % (h1, h1 == h0))
    v = RF.judge('C-659 list.tag.not 改成與 mine 同字', STEP, RF.observations(rows0), rows, mech)
    print(v.line())
    print('紅向框架:' + RF.summary([v]))
    return 0 if (v.counted and h1 == h0) else 1


if __name__ == '__main__':
    sys.exit(main())
