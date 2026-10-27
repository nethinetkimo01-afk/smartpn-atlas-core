# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 3 批:紅向線沒量過的一條,照驗收方式欄逐字自寫量表(不開瀏覽器)。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
  第 31 條 SPEC §5-9-11-7(C-956 紅向 7 案)
  驗收欄逐字:★上表逐案 = `C956_紅向_實得.json` 的 `案`;★★翻紅 **7 之 7**。
  子項:
    ① 規格表的案號集合 = 落檔 `案` 的案號集合(逐案一一對上,不多不少)
    ② 逐案【破壞什麼 / rc / 判】三欄,規格表與落檔逐字相同
    ③ 逐案【咬到的那一行(原樣)】:規格表那一格(去掉反引號、去掉尾端空白)是落檔那一行的開頭(規格表標【原樣】,表格截斷在欄寬)
    ④ 翻紅 7 之 7:規格表 7 列每列判 = 翻紅,落檔 `合計` 翻紅 = 7、`案` 7 筆每筆判 = 翻紅
  落檔 = DC\\9_歸檔\\歷史實得_C編號\\C956_紅向_實得.json(原路徑 3_過程 那一份已搬走;3_過程 有沒有同名檔一併記)。
落檔:`D:\\smartpn-station\\沙盒\\p225\\b03\\p225_b03_probe.json`({'判': {'31': {子項: [判, 實得]}}})。
用法:python tools/pending_225_b03_probe.py
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402

P, F, X = R.P, R.F, R.X
OUTD = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b03')
LAND = os.path.join(R.DC, '9_歸檔', '歷史實得_C編號', 'C956_紅向_實得.json')
LAND_OLD = os.path.join(R.DC, '3_過程', 'C956_紅向_實得.json')


def pf(ok):
    return P if ok else F


def j31(spec_text, land):
    sp = R.sec_span(spec_text, r'5-9-11-7 ')
    if not sp:
        raise RuntimeError('10_SPEC 找不到 5-9-11-7 那一節')
    body = spec_text[sp[0]:sp[1]]
    rows = []
    for ln in body.split('\n'):
        m = re.match(r'^\| (R\d+) \|(.*)\|\s*$', ln)
        if m:
            cells = [c.strip() for c in m.group(2).split('|')]
            rows.append([m.group(1)] + cells)
    cases = land.get('案') or []
    sid = [r[0] for r in rows]
    lid = [c.get('#') for c in cases]
    out = [('① 規格表案號 = 落檔【案】案號(逐案一一對上)', (pf(sid == lid and len(sid) > 0), '規格表 %s;落檔 %s' % (sid, lid)))]
    L = {c.get('#'): c for c in cases}
    bad2, bad3 = [], []
    for r in rows:
        c = L.get(r[0])
        if c is None or len(r) < 5:
            bad2.append((r[0], '落檔沒有或規格列欄數不足 %d' % len(r)))
            bad3.append(r[0])
            continue
        s_what, s_rc, s_judge, s_line = r[1], r[2], r[3].replace('*', ''), r[4]
        if s_what != c.get('破壞什麼') or s_rc != str(c.get('rc')) or s_judge != c.get('判', '').replace('*', ''):
            bad2.append((r[0], [s_what, s_rc, s_judge], [c.get('破壞什麼'), c.get('rc'), c.get('判')]))
        sl = s_line.strip().strip('`').rstrip()
        if not (sl and c.get('咬到的那一行', '').startswith(sl)):
            bad3.append((r[0], sl[:80], c.get('咬到的那一行', '')[:80]))
    out.append(('② 逐案【破壞什麼 / rc / 判】規格表與落檔逐字相同', (pf(not bad2 and rows), '不同 %d 案 %s' % (len(bad2), bad2))))
    out.append(('③ 逐案【咬到的那一行(原樣)】規格表那一格是落檔那一行的開頭', (pf(not bad3 and rows), '對不上 %d 案 %s' % (len(bad3), bad3))))
    sflip = sum(1 for r in rows if len(r) > 3 and '翻紅' in r[3])
    lflip = sum(1 for c in cases if '翻紅' in c.get('判', ''))
    tot = (land.get('合計') or {}).get('★★翻紅')
    out.append(('④ 翻紅 7 之 7(規格表 / 落檔逐案 / 落檔合計)', (pf(len(rows) == 7 and sflip == 7 and len(cases) == 7 and lflip == 7 and tot == 7),
                                                       '規格表 %d 列翻紅 %d;落檔 %d 案翻紅 %d;落檔合計 %s' % (len(rows), sflip, len(cases), lflip, tot))))
    return out


def main():
    os.makedirs(OUTD, exist_ok=True)
    spec = R.rd(R.SPEC)
    land = json.load(io.open(LAND, encoding='utf-8'))
    subs, err = R.run(lambda: ([(k, v, g) for k, (v, g) in j31(spec, land)], ''))
    if subs is None:
        res = {'量表本身出錯': [X, err]}
    else:
        res = {k: [v, g] for k, v, g in subs}
    # 量表自己的紅向自檢(記憶體複本,不動落檔):R3 rc 1 → 9 ⇒ ② 必不合;拿掉 R7 ⇒ ① ④ 必不合;R2 咬到那一行改一字 ⇒ ③ 必不合
    red = {}
    import copy
    a = copy.deepcopy(land)
    a['案'][2]['rc'] = 9
    red['R3 rc → 9 ⇒ ② 不合'] = j31(spec, a)[1][1][0] == F
    b = copy.deepcopy(land)
    b['案'] = b['案'][:6]
    rb = j31(spec, b)
    red['拿掉 R7 ⇒ ① ④ 不合'] = rb[0][1][0] == F and rb[3][1][0] == F
    c = copy.deepcopy(land)
    c['案'][1]['咬到的那一行'] = c['案'][1]['咬到的那一行'].replace('說明句', '說明字')
    red['R2 咬到那一行改一字 ⇒ ③ 不合'] = j31(spec, c)[2][1][0] == F
    print('紅向自檢', red)
    out = {'判': {'31': res}, '紅向自檢': red, '註': {'31': '落檔 %s;3_過程 同名檔在不在 %s' % (LAND, os.path.exists(LAND_OLD))}, 'HEAD': R.head()}
    p = os.path.join(OUTD, 'p225_b03_probe.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    for k, v in res.items():
        print('[%s] %s :: %s' % (v[0], k, v[1][:300]))
    print('寫入', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
