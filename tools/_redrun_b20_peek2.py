"""第 20 批:印 10_SPEC 13-1-a 子節(扣掉【驗收】段)、找 YINGHUI / 移印 / 轉印 零證據、F-131~133、水蜘蛛 Cutting。只讀。"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402

s = R.rd(R.SPEC).replace('\r\n', '\n')
a, b = R.sec_span(s, r'^### ★13-1-a')
body = s[a:b]
print('13-1-a 長度', len(body))
for blk in re.split(r'(?m)^(?=#### )', body):
    nv = blk.split('★★【驗收】')[0]
    print('-' * 30)
    print(nv[:1500])
for k in ('YINGHUI', '移印', '轉印'):
    hits = [ln[:160] for ln in s.split('\n') if k in ln and '零證據' in ln]
    print(k, len(hits), hits[:3])
c02 = R.rd(os.path.join(R.DC, '1_規格', '02_確認結果.md'))
for k in ('F-131', 'F-132', 'F-133', 'F-106', 'F-168', 'F-134'):
    print(k, [ln[:140] for ln in c02.split('\n') if re.match(r'^#+ .*' + k + r'\b', ln)][:2])
print('水蜘蛛+Cutting', [ln[:200] for ln in s.split('\n') if '水蜘蛛' in ln and 'Cutting' in ln][:5])
