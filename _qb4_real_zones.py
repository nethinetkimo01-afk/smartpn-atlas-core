# -*- coding: utf-8 -*-
r"""用**程式碼真正在用的分區常數**重算影響面（更正我先前自己假設的分區分組）。唯讀。"""
import json
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FIX = os.environ.get('ATLAS_FIXTURE_DB',
                     r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
c = sqlite3.connect('file:%s?mode=ro' % FIX.replace('\\', '/'), uri=True)
c.row_factory = sqlite3.Row

# ★ database.py:6123-6127 原文常數，不是我自己分的
CUTTING_ZONES = {'裁斷機', '裁斷手工', 'ATOM', 'Laser', 'EMMA', 'YINGHUI'}
STITCH_ZONES = {'電腦針車', '折边'}
ASSEMBLY_ZONES = {'成型主區', '成型UV', '水蜘蛛'}
STF_ZONES = {'打粗', '照射'}

groups = {}
for g in c.execute('SELECT id, header_id, zone, process_ids, headcount FROM ie_process_group'):
    try:
        pids = set(json.loads(g['process_ids'] or '[]'))
    except Exception:
        pids = set()
    groups.setdefault((g['header_id'], g['zone']), []).append(
        {'gid': g['id'], 'hc': g['headcount'], 'pids': pids})

rows = c.execute("SELECT id, header_id, zone, standard_time, actual_operators "
                 "FROM ie_process WHERE (flag IS NULL OR flag!='deleted')").fetchall()
by = {}
for r in rows:
    by.setdefault((r['header_id'], r['zone']), []).append(r)


def calc(zoneset):
    scr = bn = 0.0
    for k, rs in by.items():
        if k[1] not in zoneset:
            continue
        gs = groups.get(k, [])
        pid2g = {p: g for g in gs for p in g['pids']}
        seen = set()
        for r in rs:
            a = r['actual_operators'] or 0
            bn += float(a)
            g = pid2g.get(r['id'])
            if g:
                if g['gid'] not in seen:
                    seen.add(g['gid'])
                    if g['hc'] is not None:
                        scr += float(g['hc'])
            else:
                scr += float(a)
    return scr, bn


print('=' * 92)
print('用 database.py:6123-6127 的**原文常數**重算（更正先前我自己假設的分區分組）')
print('=' * 92)
print('%-34s %10s %13s %10s' % ('分區集合', '畫面口徑', '編製表舊口徑', '差'))
tot_s = tot_b = 0.0
for name, zs in (('STITCH_ZONES 電腦針車/折边', STITCH_ZONES),
                 ('ASSEMBLY_ZONES 成型主區/UV/水蜘蛛', ASSEMBLY_ZONES),
                 ('STF_ZONES 打粗/照射', STF_ZONES)):
    s, b = calc(zs)
    tot_s += s; tot_b += b
    print('%-34s %10.2f %13.2f %+10.2f' % (name, s, b, s - b))
print('%-34s %10.2f %13.2f %+10.2f' % ('★三者合計（編製表真的會取實際人數的）', tot_s, tot_b, tot_s - tot_b))
print('   倍數 = %s' % ('%.2f 倍' % (tot_s / tot_b) if tot_b else '編製表舊口徑為 0，無法算倍數'))

s, b = calc(CUTTING_ZONES)
print('\n（對照）CUTTING_ZONES 走 zone_theory 不取實際人數，本差額不影響它：畫面 %.2f／逐列 %.2f'
      % (s, b))
print('\n※ 註：以上未套「鎖定版」過濾。編製表另有 is_approved=1 過濾，')
print('   129 真庫 196 個 stage 只有 1 個 approved → 編製表實跑只看 124/9280 列。')
c.close()
print('=' * 92)
