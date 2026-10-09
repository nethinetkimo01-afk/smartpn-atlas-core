# -*- coding: utf-8 -*-
"""出【重算差異表.xlsx】(Jim 2026-10-09 10:11:「用重新計算的值,對比現有的值,跟我說是否有差異」)+ 驗收 (c) 逐格對帳。
  畫面原值 = 舊系統平鋪畫面那四欄(epph;/api/ie/list 的 cutting/stitching/assembly/stock)
  重算值   = 新系統自己的算法 get_model_mp_derived(實際人數優先、沒填才用理論)對【舊工序明細】重算出的四段人數
  差異 / 差異% 逐段列出;整列差異% = Σ|新−舊| ÷ Σ|舊| × 100;按差異% 由大到小排序。
  Jim 裁定跳過的兩筆排除(不進統計,另列一張)。沒有工序的 header、畫面原值是空的 header:不可比,另計,不補 0。
  (c) 新系統算出的段層人數 vs 舊系統 /api/ie/<id>/sum(同一個 EOLR):逐格比,對不上的逐筆列出原因。"""
import os, sys, json, re, collections, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
RAW = os.path.join(OUT, 'raw')
L = lambda *p: json.load(open(os.path.join(*p), encoding='utf-8'))
recs = L(RAW, 'ie_list.json')['records']
new = L(OUT, os.environ.get('DIFF_NEW', '重算結果_新系統.json'))['headers']
XLSX = os.environ.get('DIFF_XLSX', '重算差異表.xlsx')
STATJ = os.environ.get('DIFF_STAT', '')
tail = re.compile(r'\s*Target Output\s*:?.*$', re.I)
clean = lambda s: re.sub(r'\s+', ' ', tail.sub('', s)).strip()
SEG = ('cutting', 'stitching', 'assembly', 'stf')
SEGZ = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF(貼底)'}
OLD_KEY = {'cutting': 'cutting', 'stitching': 'stitching', 'assembly': 'assembly', 'stf': 'stock'}
OFFLINE = {'stitching': {'電腦針車', '折边'}, 'assembly': {'水蜘蛛', '成型UV'}}
EPS = 5e-4


def num(x):
    try:
        return None if x is None or x == '' else float(x)
    except Exception:
        return None


rows = []; excl = []; notcmp = []; cmpc = []
for r in recs:
    h = r['id']; nm = clean(r['model_name']); e = r['eolr']
    is1609 = '1609' in nm
    nv = new.get(str(h)) or new.get(h) or {}
    der = nv.get('derived')
    old4 = {sg: num(r.get(OLD_KEY[sg])) for sg in SEG}
    new4 = {sg: (num(der['seg'][sg]) if der else None) for sg in SEG} if der else {sg: None for sg in SEG}
    base = {'header_id': h, 'shoe': nm, 'model': nv.get('model_name') or 'H%d' % h, 'arts': r['arts'], 'eolr': e, 'old': old4, 'new': new4, 'is1609': is1609}
    if is1609:
        excl.append(base); continue
    if not der:
        base['why'] = nv.get('why') or '沒有任何工序明細(新系統:無IE資料,不補 0)'; notcmp.append(base); continue
    if all(v is None for v in old4.values()):
        base['why'] = '畫面原值四欄全空(source 為空字串;舊系統自己沒有這四個數字)'; notcmp.append(base); continue
    if all(v is None for v in new4.values()):
        base['why'] = '重算不出值:有工序列,但沒有任何一道有秒數或人數可加總(舊畫面四欄是 Excel 匯入的,工序明細只有骨架)→ 新系統顯示「無IE資料」,不補 0'; notcmp.append(base); continue
    segd = {}
    for sg in SEG:
        o, n_ = old4[sg], new4[sg]
        segd[sg] = None if (o is None and n_ is None) else abs((n_ or 0.0) - (o or 0.0))
    so = sum(abs(v or 0.0) for v in old4.values()); sd = sum(v or 0.0 for v in segd.values())
    base['segdiff'] = segd; base['diff'] = sd
    base['pct'] = (sd / so * 100.0) if so > 0 else None
    rows.append(base)
rows.sort(key=lambda x: (-(x['pct'] if x['pct'] is not None else -1), -x['diff']))

def bucket(x):
    if x['diff'] <= EPS * 4: return '完全相同'
    if x['pct'] is None: return '20% 以上'
    return '差 5% 以內' if x['pct'] <= 5 else ('差 5~20%' if x['pct'] <= 20 else '差 20% 以上')
stat = collections.Counter(bucket(x) for x in rows)
S = [('完全相同', stat['完全相同']), ('差 5% 以內(不含完全相同)', stat['差 5% 以內']), ('差 5~20%', stat['差 5~20%']), ('差 20% 以上', stat['差 20% 以上'])]
print('可比 %d 筆:' % len(rows), S, ' 不可比 %d(%s)' % (len(notcmp), dict(collections.Counter(x['why'][:12] for x in notcmp))), ' 排除 1609:', len(excl))

# ── (c) 新系統 vs 舊 sum(同 EOLR) ──
def old_rows(h, sg, e):
    c = L(RAW, 'header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
    return [(z['zone'], x) for z in c['zones'] if z['zone'] != '_summary' for x in z['rows']]

for r in recs:
    h = r['id']; e = r['eolr']; nm = clean(r['model_name'])
    if '1609' in nm: continue
    nv = new.get(str(h)) or {}; der = nv.get('derived')
    if not der: continue
    sm = L(RAW, 'header_%d' % h, 'sum_e%d.json' % e)
    for sg in ('cutting', 'stitching', 'assembly'):
        osum = num(sm[sg]['operators']); nseg = num(der['seg'][sg])
        rr = old_rows(h, sg, e)
        A = sum(num(x.get('actual_operators')) or 0 for z, x in rr)
        Aex = sum(num(x.get('actual_operators')) or 0 for z, x in rr if z not in OFFLINE.get(sg, ()))
        T = sum(num(x.get('theory_operators')) or 0 for z, x in rr)
        Tex = sum(num(x.get('theory_operators')) or 0 for z, x in rr if z not in OFFLINE.get(sg, ()))
        nth = num(der['theory'][sg]); nac = num(der['actual'][sg])
        ok = osum is not None and nseg is not None and abs(osum - nseg) <= 2e-3
        reason = ''
        if not ok:
            if nseg is None and not (osum or 0):
                reason = 'A 表示法不同:舊 sum 對沒有數字的段回 0.0;新系統回「無資料」(None,依 20261009MP取數 三不補 0)—不是算差'
            elif nseg is None:
                reason = 'D 新系統這段沒有可加總的人數(None);舊 sum=%s' % osum
            elif sg == 'cutting':
                reason = 'B 口徑不同:舊 sum 裁斷=理論人數優先(Σtheory=%.4f);新系統段值=實際人數優先(有實際人數就用實際=%s)' % (Tex, nac)
            elif abs(nseg - A) < 2e-3 and abs((osum or 0) - Aex) < 2e-3:
                reason = 'C 口徑不同:新系統段合計含外移分區(%s);舊 sum 排除它們(排除後 %.4f,含 %.4f)' % ('/'.join(sorted(OFFLINE[sg])), Aex, A)
            else:
                reason = 'E 未能歸因:舊 sum=%s;新=%s;新實際=%s 新理論=%s;舊列 Σactual 全=%.4f 排外移=%.4f' % (osum, nseg, nac, nth, A, Aex)
        cmpc.append({'header_id': h, 'shoe': nm, 'eolr': e, 'seg': sg, 'old_sum': osum, 'new': nseg, 'ok': ok, 'reason': reason})
nc_ok = sum(1 for x in cmpc if x['ok'])
print('(c) 逐格:%d 格(%d 個 header × 3 段);相同 %d;不同 %d' % (len(cmpc), len(cmpc) // 3, nc_ok, len(cmpc) - nc_ok))
rs = collections.Counter(x['reason'][:1] for x in cmpc if not x['ok'])
print('不同的原因分類(A 表示法 / B 裁斷口徑 / C 外移分區 / D 新沒有數字 / E 未歸因):', dict(rs))

# ── xlsx ──
wb = Workbook()
ws = wb.active; ws.title = '差異表'
hdr = ['鞋型(去尾巴)', 'Model(複本內暫名)', 'ART', 'EOLR',
       '原值·裁斷', '原值·針車', '原值·成型', '原值·貼底',
       '重算·裁斷', '重算·針車', '重算·成型', '重算·STF',
       '差異·裁斷', '差異·針車', '差異·成型', '差異·STF', '差異合計(絕對值)', '差異%']
ws.append(hdr)
for x in rows:
    ws.append([x['shoe'], x['model'], ', '.join(x['arts'][:6]) + (' …共%d個' % len(x['arts']) if len(x['arts']) > 6 else ''), x['eolr']] +
              [x['old'][s] for s in SEG] + [x['new'][s] for s in SEG] + [x['segdiff'][s] for s in SEG] + [round(x['diff'], 4), (round(x['pct'], 2) if x['pct'] is not None else None)])
fill = PatternFill('solid', fgColor='DDE6F5')
for c in ws[1]: c.font = Font(bold=True); c.fill = fill; c.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
for i, w in enumerate([34, 12, 38, 7] + [10] * 12 + [14, 10], 1): ws.column_dimensions[get_column_letter(i)].width = w
ws.freeze_panes = 'E2'
for row in ws.iter_rows(min_row=2):
    for c in row[4:]: c.number_format = '0.000'
    row[17].number_format = '0.00'
    row[3].alignment = Alignment(horizontal='right')
w2 = wb.create_sheet('統計')
w2.append(['類別', '筆數']); [w2.append(list(s)) for s in S]
w2.append(['可比合計', len(rows)]); w2.append([]); w2.append(['不可比(不進上面四類,不補值)', '筆數'])
nc = collections.Counter(x['why'] for x in notcmp)
for k, v in nc.items(): w2.append([k, v])
w2.append(['排除(Jim 10:10 裁定跳過的那兩筆)', len(excl)])
w2.append([]); w2.append(['定義'])
for t in ['畫面原值 = 舊系統平鋪畫面四欄(裁斷MP/針車MP/成型MP/貼底),來源是 Excel 匯入的 epph 欄位(/api/ie/list)。',
          '重算值 = 新系統 get_model_mp_derived 對舊工序明細重算的四段人數(實際人數優先,沒填才用理論人數);貼底在 STF 段。',
          '差異·各段 = |重算 − 原值|(原值是空的那段當 0 比,並在原值欄留空);差異合計 = 四段差異加總;差異% = 差異合計 ÷ 四段原值絕對值加總 × 100。',
          '完全相同 = 四段差異合計 ≤ 0.002;5% 以內 = 差異% ≤ 5(不含完全相同);5~20 = 5 < 差異% ≤ 20;20 以上 = 差異% > 20(原值合計為 0 者歸這一類)。',
          '重算用的是複本資料庫(station.db 的複本),每個舊 header 一個暫名 Model(H<舊 header 編號>),不合併、不去尾巴,以便逐 header 對比;★不是 5140。']:
    w2.append([t])
w2.column_dimensions['A'].width = 70
w3 = wb.create_sheet('不可比')
w3.append(['header', '鞋型(去尾巴)', 'EOLR', '原因', '原值·裁斷', '原值·針車', '原值·成型', '原值·貼底', '重算·裁斷', '重算·針車', '重算·成型', '重算·STF'])
for x in notcmp: w3.append([x['header_id'], x['shoe'], x['eolr'], x['why']] + [x['old'][s] for s in SEG] + [x['new'][s] for s in SEG])
w4 = wb.create_sheet('排除1609')
w4.append(['header', '鞋型', 'EOLR', '原值·裁斷', '原值·針車', '原值·成型', '原值·貼底', '重算·裁斷', '重算·針車', '重算·成型', '重算·STF'])
for x in excl: w4.append([x['header_id'], x['shoe'], x['eolr']] + [x['old'][s] for s in SEG] + [x['new'][s] for s in SEG])
w5 = wb.create_sheet('驗收c_新vs舊sum')
w5.append(['header', '鞋型', 'EOLR', '段', '舊 /sum 值', '新系統算出', '相同?', '不同的原因'])
for x in cmpc: w5.append([x['header_id'], x['shoe'], x['eolr'], SEGZ[x['seg']], x['old_sum'], x['new'], '是' if x['ok'] else '否', x['reason']])
w5.column_dimensions['H'].width = 100
for w in (w3, w4, w5):
    for c in w[1]: c.font = Font(bold=True); c.fill = fill
wb.save(os.path.join(OUT, XLSX))
json.dump({'stats': S, 'comparable': len(rows), 'not_comparable': len(notcmp), 'excluded_1609': len(excl), 'c_total': len(cmpc), 'c_same': nc_ok}, open(os.path.join(OUT, STATJ or '重算差異_統計.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('已存:', os.path.join(OUT, XLSX))
print('前 5 列(差異% 最大):', [(x['shoe'][:16], x['eolr'], round(x['pct'], 1) if x['pct'] is not None else None) for x in rows[:5]])
