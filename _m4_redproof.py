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
sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
os.environ.setdefault('SIM7_PORT', '5153')   # 量測站埠:不撞別人的 5141
VERDICTS = []


# 被測判準 → _m4_verify 證據檔裡該判準依據的產品實得(畫面/DB 的值)
EVID = {'★條5_分區小計對': '5_畫面小計', '★條6a_改合計人數後小計跟著變': '6_改後_畫面小計',
        '★條2b_合併後排在一起': '3_群內兩道的DOM位置'}
RF_OUT = os.path.join(os.environ.get('TEMP', HERE), 'rfE_m4')


def rows_of(txt, ids):
    """紅向框架行為層:被測判準 → [(id, ok, (判準行, 證據檔裡的產品實得))]。"""
    import json
    rep = {}
    try:
        rep = json.load(io.open(os.path.join(RF_OUT, '_m4_verify_out.json'), encoding='utf-8'))
    except Exception:
        pass
    res = []
    for line in (txt or '').splitlines():
        if line.startswith('★') and line.split()[0] in ids:
            k = line.split()[0]
            res.append((k, ' False' not in line, (line.strip(), rep.get(EVID.get(k, ''), '(證據檔沒有)'))))
    return res

# E2 修理(2026-10-17):錨點跟著產品碼走 —— 選擇器 `:is(input,select).ghc` 已收斂成共用常數 CELL_TAG
#   (`'td[data-group-cell] '+CELL_TAG+'.ghc'`),舊錨點 0 次;其餘逐字相同,破壞不變。
MUT_A_FROM = """  document.querySelectorAll('table.zt[data-zone]').forEach(t=>{
    const z=t.getAttribute('data-zone');
    t.querySelectorAll('td[data-group-cell] '+CELL_TAG+'.ghc').forEach(inp=>{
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
    os.makedirs(RF_OUT, exist_ok=True)
    try:
        os.remove(os.path.join(RF_OUT, '_m4_verify_out.json'))   # 先刪 ⇒ 沒跑出來就是取不到
    except OSError:
        pass
    r = subprocess.run([sys.executable, '_m4_verify.py', '--headless'],
                       cwd=HERE, capture_output=True, timeout=1500,
                       env=dict(os.environ, SMARTPN_TEST_OUT=RF_OUT, PYTHONIOENCODING='utf-8'))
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
    rc0, red0, txt0 = run_verify()               # 紅向框架:正向(沒破壞)那一輪
    ALLIDS = [e for m in MUTS for e in m[3]]
    base_rows = rows_of(txt0, ALLIDS)
    print('★正向 _m4_verify:returncode=%d、翻紅 %s' % (rc0, sorted(red0)))
    try:
        for name, a, b, expect in MUTS:
            with io.open(TGT, encoding='utf-8') as f:
                t = f.read()
            try:
                broken = RF.replace_once(t, a, b)    # 機制層:錨點恰好一處、換了要變
            except RF.RedInvalid as ex:
                print('[X] %s:錨點命中 %d 次(要 1 次)⇒ 這個突變沒打進去'
                      % (name, t.count(a)))
                VERDICTS.append(RF.judge(name, expect, RF.observations(base_rows), [], str(ex)))
                ok_all = False
                continue
            with io.open(TGT, 'w', encoding='utf-8', newline='') as f:
                f.write(broken)
            rc, red, txt = run_verify()
            VERDICTS.append(RF.judge(name, expect, RF.observations(base_rows), rows_of(txt, expect)))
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
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (ok_all and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
