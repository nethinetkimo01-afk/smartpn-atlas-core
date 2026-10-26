# -*- coding: utf-8 -*-
"""第 12 批量表小修:118 ④ 改數全部有值的 MP 格(不是抽樣前 12 格)。只改 tools 底下兩支量表,每處替換恰好一次。"""
import io

P = r'D:\smartpn-mp-model-wt\tools\redrun_b12_probe.py'
s = io.open(P, encoding='utf-8').read()
for a, b in (("  const mp=[]; let bad0=0, badfmt=0, cells=0;", "  const mp=[]; let bad0=0, badfmt=0, cells=0, nonnull=0;"),
             ("      if((v===null||v===undefined||v==='') && tx!=='—') bad0++;",
              "      if(!(v===null||v===undefined||v==='')) nonnull++;\n      if((v===null||v===undefined||v==='') && tx!=='—') bad0++;"),
             ("rows_per_model:per, mp_cells:cells,", "rows_per_model:per, mp_cells:cells, mp_nonnull:nonnull,")):
    if b in s:
        continue
    assert s.count(a) == 1, a
    s = s.replace(a, b)
io.open(P, 'w', encoding='utf-8', newline='').write(s)

P = r'D:\smartpn-mp-model-wt\tools\redrun_b12.py'
s = io.open(P, encoding='utf-8').read()
for a, b in (("    smp = e.get('mp_sample') or []\n    nv = [x for x in smp if x[4] not in (None, '', '(無此列)')]\n", ''),
             ("and e.get('mp_bad_format') == 0 and bool(nv)),", "and e.get('mp_bad_format') == 0 and (e.get('mp_nonnull') or 0) > 0),"),
             ("'MP 格 %s;該顯—而顯別的 %s;格式不合 %s;有值的格(抽樣前 12 格裡)%d' % (e.get('mp_cells'), e.get('mp_null_not_dash'), e.get('mp_bad_format'), len(nv))",
              "'MP 格 %s;有值的格 %s;該顯—而顯別的 %s;格式不合 %s' % (e.get('mp_cells'), e.get('mp_nonnull'), e.get('mp_null_not_dash'), e.get('mp_bad_format'))")):
    if a not in s and (not b or b in s):
        continue
    assert s.count(a) == 1, a
    s = s.replace(a, b)
io.open(P, 'w', encoding='utf-8', newline='').write(s)
print('ok')
