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
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
os.environ.setdefault('SIM7_DATE', '20260819_C658RED')

import sim7_env as E                      # noqa: E402
import sim7_act1 as A1                    # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 's14_k9b.py')


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def main():
    h0 = sha(SRC)
    print('★被測物 s14_k9b.py sha256(弄壞前) %s' % h0)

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

    import s14_run as R
    rc = R.main.__wrapped__() if hasattr(R.main, '__wrapped__') else None
    if rc is None:
        sys.argv = [sys.argv[0], '--act', '31', '--headless']
        rc = R.main()
    A1.dlg_prompt = orig

    h1 = sha(SRC)
    print('★★弄壞處實得:再指派打的字被換成 %s(命中 %d 次)' % (hits or ['(沒命中)'], len(hits)))
    print('★★紅向 RC = %s(★期望 1 = 翻紅)' % rc)
    print('★被測物 s14_k9b.py sha256(還原後) %s ⇒ 逐位元相同 %s'
          % (h1, h1 == h0))
    return 0 if (rc == 1 and h1 == h0 and len(hits) == 1) else 1


if __name__ == '__main__':
    sys.exit(main())
