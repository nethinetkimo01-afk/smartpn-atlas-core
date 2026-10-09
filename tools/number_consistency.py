# -*- coding: utf-8 -*-
"""數字一致性自檢(2026-10-07 加):全庫每一顆 Model、每一版、每個 EOLR 都跑,只讀、不寫庫。

  N1 總表每一格(裁斷/針車/成型/STF 的實際人數與理論人數)= 該 EOLR 通過版在編輯頁的段合計
  N2 同一 Model 同一版的 EOLR 60 與 120:理論人數呈固定比例(CSA 三段 1:2;STF 固定 190 → 相等)
  N3 區合計 = 該區各列相加(理論人數、IE 秒;段合計 = 各區相加)
  N4 編輯頁每一列的正常時間/標準時間/理論人數 = 照規格公式從庫裡原始欄手算的結果

  獨立手算:N4 只讀 model_ie_process 的原始欄,不呼叫 ie_row_derive/zone_rollup,
  所以兩邊不是同一支函式照抄自己。
用法:被 edit_page_selfcheck.py 呼叫;也可單跑 `python tools\\number_consistency.py`。
"""
import os
import sys
import sqlite3

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
STATION_DB = r'D:\smartpn-station\station.db'
os.environ.setdefault('ATLAS_DB', STATION_DB)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'flask_backend'))
import database as d   # noqa: E402

SEGS = ('cutting', 'stitching', 'assembly', 'stf')
EOLRS = (60, 120)
TOL = 1e-6


def _close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(float(a) - float(b)) <= TOL * max(1.0, abs(float(a)), abs(float(b)))


def _fmt(v):
    return 'None' if v is None else ('%.6f' % float(v))


ROW_EOLR_ZONES = {('assembly', '成型UV'), ('stf', '打粗'), ('stf', '水洗'), ('stf', '照射'), ('stf', '貼底')}   # 10_SPEC 37-3:逐列 EOLR,預設 190


def _div(eolr, seg, zone=None, raw=None):
    if (seg, zone) in ROW_EOLR_ZONES:
        e = (raw or {}).get('row_eolr')
        return 3600.0 / float(e or 190.0)
    return 3600.0 / (190.0 if seg == 'stf' else float(eolr))


def hand_row(raw, seg, zone, eolr):
    """從原始欄手算 (正常時間, 標準時間, 理論人數);算不出 → None。規格 C-310:標準時間 = 正常時間×(1+寬放%)。"""
    def f(k):
        v = raw.get(k)
        return None if v is None else float(v)
    nt = None
    if seg == 'cutting' and zone == '裁斷機':
        lay, qty, cph, il = f('layers_per_cut'), f('qty_per_pair'), f('cut_per_hour'), f('interlock_cut')
        if lay and qty and cph:
            nt = 3600.0 / cph / lay / (il or 1.0) * qty
    elif seg == 'cutting' and zone in ('ATOM', 'EMMA', 'Laser', 'YINGHUI'):
        mct, lay, qty = f('machine_cut_time'), f('layers_per_cut'), f('qty_per_pair')
        if mct is not None and lay and qty:
            nt = mct / lay * qty
    elif (seg, zone) == ('stitching', '電腦針車'):
        return 'skip'                       # 條件式 + 次道,手算會變成抄一遍實作;不比
    else:
        nt = f('normal_time')
    if zone == '其它直工':
        return (nt, None, None)
    if nt is None:
        return (None, None, None)
    ap = f('allowance_pct')
    st = nt * (1.0 + (10.0 if ap is None else ap) / 100.0)
    return (nt, st, st / _div(eolr, seg, zone, raw))


def run():
    """回 (list of (編號, 名稱, 筆數, 不符清單))。"""
    c = sqlite3.connect('file:%s?mode=ro' % os.environ['ATLAS_DB'].replace('\\', '/'), uri=True)
    c.row_factory = sqlite3.Row
    models = [(r['id'], r['model_key']) for r in c.execute('SELECT id, model_key FROM model ORDER BY id')]
    stages = {}
    for r in c.execute("SELECT id, model_id, stage_name FROM model_ie_stage WHERE stage_name NOT LIKE '~scratch~%' ORDER BY id"):
        stages.setdefault(r['model_id'], []).append((r['id'], r['stage_name']))
    approved = {(r['model_id'], r['eolr']): r['stage_id'] for r in c.execute('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved')}
    keyof = dict(models)
    n = {'N1': 0, 'N2': 0, 'N3': 0, 'N4': 0, 'N5': 0, 'N6': 0, 'N7': 0}
    bad = {'N1': [], 'N2': [], 'N3': [], 'N4': [], 'N5': [], 'N6': [], 'N7': []}

    # ── N1 總表 vs 編輯頁(通過版) ──
    lst = d.list_ie_models()
    for blk in lst['models']:
        mid = blk['model_id']
        for row in blk['rows']:
            e = row['eolr']
            sid = approved.get((mid, e))
            if e is None or sid is None:
                continue
            for seg in SEGS:
                sh = d.get_model_ie_sheet(mid, e, seg, sid)
                for what, lv, ev_ in (('實際人數', row['actual'][seg], sh['seg_actual']),
                                      ('理論人數', row['theory'][seg], sh['seg_theory'])):
                    # 編輯頁整段沒有任何列 → 0 與總表空白視為一致
                    if ev_ == 0 and lv is None:
                        n['N1'] += 1
                        continue
                    n['N1'] += 1
                    if not _close(lv, ev_):
                        bad['N1'].append('%s 版%s EOLR%s %s %s:總表 %s ≠ 編輯頁 %s' % (keyof[mid], sid, e, seg, what, _fmt(lv), _fmt(ev_)))

    # ── N5/N6/N7(2026-10-08 規格書修正單_20261008_總表頁簽與總結欄位):IE 總表的【人數 / PPH / 標時】頁簽 ──
    #   一律拿【編輯頁】(get_model_ie_sheet,通過版)那一邊各段合計當獨立的答案,逐列、逐段對。
    #   ★★防呆(不得改):60 與 120 的 PPH 相同、標時相同、人數成比例 = 正確結果。這裡【不】要求 60 與 120 不一樣,
    #     也不為了讓它們不一樣去動公式;STF 段除數固定(190)所以含 STF 的 PPH 兩個 EOLR 本來就可能不同 —— 那是資料,這裡只驗公式。
    import math
    summ = d.ie_summary()['rows']
    for r in summ:
        if not r['locked'] or r['eolr'] is None:
            continue
        sid = approved.get((r['model_id'], r['eolr']))
        if sid is None:
            continue
        sh = {seg: d.get_model_ie_sheet(r['model_id'], r['eolr'], seg, sid) for seg in SEGS}
        ea = {seg: sh[seg]['seg_actual'] for seg in SEGS}
        es = {seg: sh[seg]['seg_ie_sec'] for seg in SEGS}
        who = '%s/%s EOLR%s' % (r['model_key'], r['art'], r['eolr'])
        # N5 總表人數、標時 = 編輯頁各段合計(編輯頁整段沒有任何列 → 0 與總表「—」視為一致)
        for seg in SEGS:
            n['N5'] += 2
            for what, lv, ev_ in (('人數', r['hc'][seg], ea[seg]), ('標時', r['std'][seg], es[seg])):
                if (ev_ in (None, 0) and lv is None) or _close(lv, ev_):
                    continue
                bad['N5'].append('%s %s %s:總表 %s ≠ 編輯頁 %s' % (who, seg, what, _fmt(lv), _fmt(ev_)))
        # N6 CSA / C2B = 裁斷+針車+成型(+STF) 無條件進位到整數;其餘欄位不進位
        if None not in (ea['cutting'], ea['stitching'], ea['assembly']):
            raw_csa = ea['cutting'] + ea['stitching'] + ea['assembly']
            n['N6'] += 1
            if r['hc']['csa'] != math.ceil(round(raw_csa, 6)):
                bad['N6'].append('%s CSA:%s 進位應 %s,總表 %s' % (who, _fmt(raw_csa), math.ceil(round(raw_csa, 6)), r['hc']['csa']))
            if ea['stf'] is not None:
                raw_c2b = raw_csa + ea['stf']
                n['N6'] += 1
                if r['hc']['c2b'] != math.ceil(round(raw_c2b, 6)):
                    bad['N6'].append('%s C2B:%s 進位應 %s,總表 %s' % (who, _fmt(raw_c2b), math.ceil(round(raw_c2b, 6)), r['hc']['c2b']))
        # N7 PPH = EOLR ÷ 該段人數(未進位;分段 裁斷+針車 / 成型 / STF / CSA / C2B)
        den = {'cs': (None if None in (ea['cutting'], ea['stitching']) else ea['cutting'] + ea['stitching']), 'assembly': ea['assembly'], 'stf': ea['stf'],
               'csa': (None if None in (ea['cutting'], ea['stitching'], ea['assembly']) else ea['cutting'] + ea['stitching'] + ea['assembly']),
               'c2b': (None if None in (ea['cutting'], ea['stitching'], ea['assembly'], ea['stf']) else ea['cutting'] + ea['stitching'] + ea['assembly'] + ea['stf'])}
        for k, dv in den.items():
            n['N7'] += 1
            want = None if not dv else float(r['eolr']) / dv
            if not ((want is None and r['pph'][k] is None) or _close(want, r['pph'][k])):
                bad['N7'].append('%s PPH %s:EOLR %s ÷ 人數 %s = %s,總表 %s' % (who, k, r['eolr'], _fmt(dv), _fmt(want), _fmt(r['pph'][k])))

    # ── N2/N3/N4 逐版逐 EOLR ──
    for mid, mkey in models:
        for sid, sname in stages.get(mid, []):
            raw = {}
            for r in c.execute('SELECT * FROM model_ie_process WHERE model_id=? AND stage_id=?', (mid, sid)):
                raw[(r['segment'], r['zone'], r['seq'])] = dict(r)
            for seg in SEGS:
                sheets = {e: d.get_model_ie_sheet(mid, e, seg, sid) for e in EOLRS}
                # N2:固定比例(逐區;逐列 EOLR 的區不隨版本 EOLR 走 → 60 與 120 應相等;STF 段一律 190 → 相等)
                for z60, z120 in zip(sheets[60]['zones'], sheets[120]['zones']):
                    if z60['zone'] == '其它直工':
                        continue
                    n['N2'] += 1
                    fixed = seg == 'stf' or (seg, z60['zone']) in ROW_EOLR_ZONES
                    want = z60['zone_theory'] if fixed else z60['zone_theory'] * 2.0
                    if not _close(want, z120['zone_theory']):
                        bad['N2'].append('%s 版%s(%s) %s/%s:理論 60=%s、120=%s,應 120=%s' % (mkey, sid, sname, seg, z60['zone'], _fmt(z60['zone_theory']), _fmt(z120['zone_theory']), _fmt(want)))
                for e, sh in sheets.items():
                    tot_t = tot_s = 0.0
                    for z in sh['zones']:
                        rows = z['rows']
                        zt = zs = 0.0
                        for r in rows:
                            if r.get('theory_operators') is not None:
                                zt += float(r['theory_operators'])
                            if r.get('standard_time_calc') is not None:
                                zs += float(r['standard_time_calc'])
                            for k, v in r.items():
                                if v is None:
                                    continue
                                if k.endswith('_ops') and k.startswith(('post_', 'op')):
                                    zt += float(v)
                                if k.endswith('_std') and k.startswith(('post_', 'op')):
                                    zs += float(v)
                            # N4
                            hr = hand_row(raw.get((seg, z['zone'], r['seq']), {}), seg, z['zone'], e)
                            if hr != 'skip' and (seg, z['zone'], r['seq']) in raw:
                                n['N4'] += 1
                                for nm, hv, sv in (('正常時間', hr[0], r.get('normal_time_calc') if r.get('normal_time_calc') is not None else r.get('normal_time')),
                                                   ('標準時間', hr[1], r.get('standard_time_calc')),
                                                   ('理論人數', hr[2], r.get('theory_operators'))):
                                    if not _close(hv, sv):
                                        bad['N4'].append('%s 版%s EOLR%s %s/%s 第%s道 %s:手算 %s ≠ 編輯頁 %s' % (mkey, sid, e, seg, z['zone'], r['seq'], nm, _fmt(hv), _fmt(sv)))
                        n['N3'] += 2
                        if not _close(zt, z['zone_theory']) and not (rows == [] and not z['zone_theory']):
                            bad['N3'].append('%s 版%s EOLR%s %s/%s 區理論:各列相加 %s ≠ 區合計 %s' % (mkey, sid, e, seg, z['zone'], _fmt(zt), _fmt(z['zone_theory'])))
                        if not _close(zs, z['zone_ie_sec']) and not (rows == [] and not z['zone_ie_sec']):
                            bad['N3'].append('%s 版%s EOLR%s %s/%s 區IE秒:各列相加 %s ≠ 區合計 %s' % (mkey, sid, e, seg, z['zone'], _fmt(zs), _fmt(z['zone_ie_sec'])))
                        tot_t += float(z['zone_theory'] or 0)
                        tot_s += float(z['zone_ie_sec'] or 0)
                    n['N3'] += 2
                    if not _close(tot_t, sh['seg_theory']):
                        bad['N3'].append('%s 版%s EOLR%s %s 段理論:各區相加 %s ≠ 段合計 %s' % (mkey, sid, e, seg, _fmt(tot_t), _fmt(sh['seg_theory'])))
                    if not _close(tot_s, sh['seg_ie_sec']):
                        bad['N3'].append('%s 版%s EOLR%s %s 段IE秒:各區相加 %s ≠ 段合計 %s' % (mkey, sid, e, seg, _fmt(tot_s), _fmt(sh['seg_ie_sec'])))
    c.close()
    names = {'N1': '總表每格 = 該 EOLR 通過版編輯頁段合計', 'N2': '同版 EOLR 60/120 理論人數呈固定比例',
             'N3': '區合計 = 各列相加、段合計 = 各區相加', 'N4': '每列正常/標準時間、理論人數 = 規格公式手算',
             'N5': '總表人數/標時頁簽 = 該鎖定版編輯頁各段合計', 'N6': '人數頁簽 CSA/C2B 無條件進位(其餘不進位)', 'N7': 'PPH 頁簽 = EOLR ÷ 該段人數'}
    return [(k, names[k], n[k], bad[k]) for k in ('N1', 'N2', 'N3', 'N4', 'N5', 'N6', 'N7')]


if __name__ == '__main__' and '--json' in sys.argv:
    import json
    _res = run()
    print(json.dumps(_res, ensure_ascii=False))
    sys.exit(1 if any(r[3] for r in _res) else 0)

if __name__ == '__main__':
    tot_bad = 0
    for fid, name, cnt, bad in run():
        print('%s %s:比對 %d 格,不符 %d' % (fid, name, cnt, len(bad)))
        for b in bad:
            print('    ✗', b)
        tot_bad += len(bad)
    print('不符合計', tot_bad)
    sys.exit(1 if tot_bad else 0)
