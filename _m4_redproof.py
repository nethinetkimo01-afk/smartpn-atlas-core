# -*- coding: utf-8 -*-
r"""M-4 紅向:★證明 `_m4_verify.py` 的判準【不是恆綠】。

★兩個突變(★一次一個,做完立刻還原並比 sha256):
  A 拿掉 C-623 那一段(★把合併群的合計人數加進分區小計)
    → 期望 ★條5 與 ★條6a 翻紅
  B 把 `orderRowsByGroup(z.rows, gmap)` 換成 `z.rows`(★不把群搬到一起)
    → 期望 ★條2b 翻紅

★判準:★每個突變都必須至少讓【指定的那幾條】變 False;
      ★還原後 sha256 與原檔★逐位元相同,★且 `_m4_verify.py` 再度全過。
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
TGT = os.path.join(HERE, 'ie_model_edit.html')
BAK = TGT + '.m4red.bak'

MUT_A_FROM = """  document.querySelectorAll('table.zt[data-zone]').forEach(t=>{
    const z=t.getAttribute('data-zone');
    t.querySelectorAll('td[data-group-cell] :is(input,select).ghc').forEach(inp=>{
      const raw=((inp.value||'')+'').trim();
      if(raw==='') return;
      const v=parseFloat(raw);
      if(!isNaN(v)&&v>=0){ zAc[z]=(zAc[z]||0)+v; segAc+=v; hasAc=true; }
    });
  });
  document.querySelectorAll('td[data-zone-th]').forEach(td=>{"""
MUT_A_TO = """  document.querySelectorAll('td[data-zone-th]').forEach(td=>{"""

MUT_B_FROM = '  const rows = orderRowsByGroup(z.rows, gmap);'
MUT_B_TO = '  const rows = z.rows;'

MUTS = [
    ('A 拿掉「合併群的合計人數進分區小計」', MUT_A_FROM, MUT_A_TO,
     ['★條5_分區小計對', '★條6a_改合計人數後小計跟著變']),
    ('B 不把群內的列搬到一起', MUT_B_FROM, MUT_B_TO,
     ['★條2b_合併後排在一起']),
]


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def run_verify():
    r = subprocess.run([sys.executable, '_m4_verify.py', '--headless'],
                       cwd=HERE, capture_output=True, timeout=1500)
    txt = (r.stdout or b'').decode('utf-8', 'replace')
    red = set()
    for line in txt.splitlines():
        if line.startswith('★') and ' False' in line:
            red.add(line.split()[0])
    return r.returncode, red, txt


def main():
    h0 = sha(TGT)
    print('原檔 sha256 = %s' % h0)
    shutil.copy2(TGT, BAK)
    ok_all = True
    try:
        for name, a, b, expect in MUTS:
            with io.open(TGT, encoding='utf-8') as f:
                t = f.read()
            if t.count(a) != 1:
                print('[X] %s:錨點命中 %d 次(要 1 次)⇒ 這個突變沒打進去'
                      % (name, t.count(a)))
                ok_all = False
                continue
            with io.open(TGT, 'w', encoding='utf-8', newline='') as f:
                f.write(t.replace(a, b))
            rc, red, _ = run_verify()
            hit = [e for e in expect if e in red]
            good = (len(hit) == len(expect))
            ok_all = ok_all and good
            print('[%s] %s' % ('過' if good else 'X', name))
            print('     期望翻紅 %s' % expect)
            print('     實得翻紅 %s' % sorted(red))
            shutil.copy2(BAK, TGT)
            h1 = sha(TGT)
            same = (h1 == h0)
            ok_all = ok_all and same
            print('     還原後 sha256 %s ⇒ 與原檔逐位元相同 = %s' % (h1, same))
        # ★最後再全跑一次:★還原之後必須再度全過
        rc, red, _ = run_verify()
        print('\n★還原後重跑 _m4_verify:returncode=%d、翻紅 %s' % (rc, sorted(red)))
        ok_all = ok_all and rc == 0 and not red
    finally:
        if os.path.exists(BAK):
            shutil.copy2(BAK, TGT)
            os.remove(BAK)
    print('\n★紅向總判定:%s' % ('過' if ok_all else '不合'))
    return 0 if ok_all else 1


if __name__ == '__main__':
    sys.exit(main())
