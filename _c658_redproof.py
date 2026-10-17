# -*- coding: utf-8 -*-
r"""★C-658 · ★D3 紅向 —— ★弄壞 → ★必翻紅 → ★還原。

★★弄壞的是【★被測的那件事】,★不是判準本身:
  ★把 manager 在【再指派】對話框裡打的字,★從 `s7ed2`(★另一個 editor)
  ★換回 `s7ed`(★★原來那一個)—— ★★這正是 C-641 K-8 當時做的事
  (★那一輪指派回的是同一個人,★所以它★分不出「再指派得動」與「可以指派給【任何】人」)。

★★∴ 這一支紅向要證明的是:★★act31 的判準【★真的在量「換人」】,
   ★★而不是「只要指派動作成功就會綠」——
   ★若指派回同一個人也綠,★那 C-658 就是在重跑 C-641,★這一整段等於沒做。

★★期望:★RC = 1(★翻紅);★★還原 = ★不改任何檔(★本支只在【記憶體內】換掉那一個字串,
   ★被測物與 `s14_k9b.py` ★一行未動)⇒ ★還原後對 `s14_k9b.py` 取 sha256 逐位元相同。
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


import sim7_env as E                      # noqa: E402
import sim7_act1 as A1                    # noqa: E402

SRC = os.path.join(HERE, 's14_k9b.py')
STEP = 'R2-1'


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def main():
    h0 = sha(SRC)
    print('★被測物 s14_k9b.py sha256(弄壞前) %s' % h0)

    # 紅向框架:先跑正向(不換字)一輪取觀測值
    rc0, rows0 = run_act_inproc('31', STEP, 'rfE_c658_good')
    print('★★正向 RC = %s;%s' % (rc0, [(r[0], r[1]) for r in rows0]))

    # ★★弄壞:★再指派時打回【原來那個 editor】(= C-641 當時的做法)
    orig = A1.dlg_prompt
    hits = []

    def patched(pg, text, timeout=8000):
        t = str(text)
        if t == E.USERS['editor2']:
            t = E.USERS['editor']          # ★★s7ed2 → s7ed(★換回同一個人)
            hits.append(t)
        return orig(pg, t, timeout=timeout)

    A1.dlg_prompt = patched
    mech = None
    if A1.dlg_prompt is orig:              # 機制層:屬性換掉後必須不是原物件
        mech = 'dlg_prompt 沒換成功'
    try:
        rc, rows = run_act_inproc('31', STEP, 'rfE_c658_bad') if mech is None else (None, [])
    finally:
        A1.dlg_prompt = orig
    if mech is None and len(hits) != 1:
        mech = '弄壞處命中 %d 次(要恰好 1 次)—— 換字沒真的下到' % len(hits)

    h1 = sha(SRC)
    print('★★弄壞處實得:再指派打的字被換成 %s(命中 %d 次)' % (hits or ['(沒命中)'], len(hits)))
    print('★★紅向 RC = %s(★期望 1 = 翻紅)' % rc)
    print('★被測物 s14_k9b.py sha256(還原後) %s ⇒ 逐位元相同 %s'
          % (h1, h1 == h0))
    v = RF.judge('C-658 再指派打回原 editor(壞輸入)', STEP, RF.observations(rows0), rows, mech)
    print(v.line())
    print('紅向框架:' + RF.summary([v]))
    return 0 if (v.counted and h1 == h0) else 1


if __name__ == '__main__':
    sys.exit(main())
