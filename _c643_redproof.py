# -*- coding: utf-8 -*-
r"""★C-643 紅向(D3):★送審記下【畫面上那一版】—— ★兩條路各弄壞一次,★M-4 都要翻紅。

★R1 前端不送 `stage_id`  ⇒ 後端退回「有效版本」⇒ ★記到最新那一版(草稿版)
★R2 後端收了但不用       ⇒ 同上 ——★這一條證的是【後端那一段真的在起作用】,
                            ★不是「前端送了就自然會對」
★★每一條:弄壞 → 跑 act 19 → M-4 必須【不過】→ ★還原(放 `finally`)→ sha256 逐位元相同。
★★D6 工具先驗:每個「好的樣板」命中必須 = 1,★不是 1 就先修工具,不動被測物。
"""
import hashlib
import io
import json
import os
import subprocess
import sys

OUT = r'D:\smartpn-datacenter\DC\3_過程\劇本證據\S14_act19_20260815.json'
CASES = [
    ('R1 前端不送 stage_id', 'ie_model_edit.html',
     ("    const r=await api('/api/model/'+MODEL_ID+'/review/submit',{method:'POST',\n"
      "      body:JSON.stringify({stage_id:STAGE_ID})});",
      "    const r=await api('/api/model/'+MODEL_ID+'/review/submit',{method:'POST',\n"
      "      body:'{}'});")),
    ('R2 後端收了不用', 'flask_backend/app.py',
     ("    return _ie_write_result(db.submit_model_review(model_id, u.get('username', ''),\n"
      "                                                   stage_id=_stage_arg(d)))",
      "    return _ie_write_result(db.submit_model_review(model_id, u.get('username', ''),\n"
      "                                                   stage_id=None))")),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run19():
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '19', '--headless'],
                       capture_output=True)
    v, actual = '(沒有輸出檔)', ''
    if os.path.exists(OUT):
        for row in json.load(io.open(OUT, encoding='utf-8')):
            if row['step'] == 'M-4':
                v, actual = row['verdict'], str(row['actual'])[:300]
    return r.returncode, v, actual


allok = True
for name, path, (good, bad) in CASES:
    raw0 = io.open(path, 'rb').read()
    h0 = hashlib.sha256(raw0).hexdigest()
    s0 = raw0.decode('utf-8')
    NL = '\r\n' if raw0.count(b'\r\n') else '\n'
    g, b = good.replace('\n', NL), bad.replace('\n', NL)
    n = s0.count(g)
    print('\n★★%s(%s;sha256=%s;換行=%s)' % (name, path, h0[:16], 'CRLF' if NL == '\r\n' else 'LF'))
    print('   ★好的樣板命中 %d 筆' % n)
    assert n == 1, '★命中不是 1 筆 ⇒ ★先修工具,不要動被測物(D6)'
    try:
        io.open(path, 'wb').write(s0.replace(g, b, 1).encode('utf-8'))
        rc, v, actual = run19()
        print('   ★弄壞之後:RC=%d、M-4=%s' % (rc, v))
        print('   ★實得原文:%s' % actual)
        red = (v == '不過')
    finally:
        io.open(path, 'wb').write(raw0)
        same = sha(path) == h0
        print('   ★還原後 sha256 逐位元相同 = %s' % same)
    allok &= (red and same)

rc2, v2, actual2 = run19()
print('\n★★還原之後重跑:RC=%d、M-4=%s' % (rc2, v2))
print('   ★實得原文:%s' % actual2)
print('★★紅向 = %s' % ('PASS' if (allok and v2 == '過') else 'FAIL'))
sys.exit(0 if (allok and v2 == '過') else 1)
