# -*- coding: utf-8 -*-
r"""★C-642 紅向(D3):把本輪那兩個修法各自關掉 → ★M-1 必翻紅 → 還原 → sha256 逐位元相同。

★缺陷放法 = ★把 C-642 改的那兩件【拿掉】(★等於回到改之前那個行為),★不是改成別的東西。
  ① `gridDirty()` 裡的 `data-auto` 跳過  ⇒ ★拿掉 ⇒ gridDirty 結構上永遠是真
  ② 三支寫入請求的 `stage_id:STAGE_ID`  ⇒ ★拿掉 ⇒ 後端釘到「有效版本」⇒ 樂觀鎖 409
★判準:M-1 由【過】翻成【不過】(★而且 `送審有沒有發出 /review/submit` 要變 False)。
★★一律二進位讀寫(Windows 文字模式會把 LF 換成 CRLF ⇒ 還原後 sha256 對不上)。
★★還原放 `finally`(★C-640 那一輪的教訓:★還原那一步沒跑到,缺陷就留在碼上出貨)。
"""
import hashlib
import io
import json
import os
import subprocess
import sys

P = 'ie_model_edit.html'
OUT = r'D:\smartpn-datacenter\DC\3_過程\劇本證據\S14_act19_20260815.json'
# (好的, 壞的)
PAIRS = [
    ("      if(el.getAttribute('data-auto')==='1') return;\n"
     "      if(!r){ if(v!=='') dirty=true; return; }",
     "      if(!r){ if(v!=='') dirty=true; return; }"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,rows:rows,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,rows:rows})});"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,after_seq:seq,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,after_seq:seq})});"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,seq:seq,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,seq:seq})});"),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def run19():
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '19', '--headless'],
                       capture_output=True)
    v, actual = '(沒有輸出檔)', ''
    if os.path.exists(OUT):
        for row in json.load(io.open(OUT, encoding='utf-8')):
            if row['step'] == 'M-1':
                v, actual = row['verdict'], str(row['actual'])[:300]
    return r.returncode, v, actual


raw0 = io.open(P, 'rb').read()
h0 = sha(P)
s0 = raw0.decode('utf-8')
# ★★D6:照被測檔真正的換行把樣板轉一次(CRLF ⇔ LF)
NL = '\r\n' if raw0.count(b'\r\n') else '\n'
pairs = [(g.replace('\n', NL), b.replace('\n', NL)) for g, b in PAIRS]
print('★被測檔 %s sha256=%s;換行=%s' % (P, h0, 'CRLF' if NL == '\r\n' else 'LF'))
for good, _bad in pairs:
    n = s0.count(good)
    print('★好的樣板命中 %d 筆:%s' % (n, good.replace(NL, ' ⏎ ')[:90]))
    assert n == 1, '★樣板命中不是 1 筆 ⇒ ★先修工具,不要動被測物(D6)'

try:
    bad = s0
    for good, b in pairs:
        bad = bad.replace(good, b, 1)
    io.open(P, 'wb').write(bad.encode('utf-8'))
    print('★★缺陷已放進去(sha256=%s)→ 跑 act 19' % sha(P))
    rc, v, actual = run19()
    print('★★弄壞之後:RC=%d、M-1=%s' % (rc, v))
    print('   ★實得原文:%s' % actual)
    red = (v == '不過')
finally:
    io.open(P, 'wb').write(raw0)
    h1 = sha(P)
    print('★還原後 sha256=%s ⇒ ★逐位元相同 = %s' % (h1, h1 == h0))

rc2, v2, actual2 = run19()
print('★★還原之後重跑:RC=%d、M-1=%s' % (rc2, v2))
print('   ★實得原文:%s' % actual2)
print('★★紅向 = %s(★要 弄壞→不過、還原→過、sha256 相同)'
      % ('PASS' if (red and v2 == '過' and h1 == h0) else 'FAIL'))
sys.exit(0 if (red and v2 == '過' and h1 == h0) else 1)
