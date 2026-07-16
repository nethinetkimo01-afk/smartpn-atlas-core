# -*- coding: utf-8 -*-
"""ie_ver_b3_land.py — B3 落格：實際人數 → ie_process_actual（版本×ART×EOLR 一格一列）。

中樞裁定 2026-07-16：
  1. 儲存模型＝版本×ART×EOLR。今日真資料下等同 版本×ART（每 ART 恰一 EOLR）；
     將來同一 ART 真的上兩種產線，第二列自然出現——**不合併、不去重**。
  2. 17 個「名稱收斂鞋型」永不去重；鞋型名只是顯示層分組，不是儲存鍵。
  3. 斷言＝每（版本,ART）每 EOLR ≤1 列；96 個受影響 header 零觸碰、零損失。

★為什麼是「只加不改」：
  ie_process.actual_operators **保留不動**。舊欄留著才有東西可對帳（零丟值斷言＝
  子表逐格 vs 舊欄），也才回得去。B3 不 DROP、不 UPDATE 任何既有欄位。

★期望值不寫在本檔（入規27）：
  20,434 / 140 / 76,357.19 是真庫統計＝真實生產資料，一律從 repo 外的
  ATLAS_RECON_DIR/baseline_expect.json 讀。讀不到 → exit 2（不能舉證＝不算過）。

用法：
  set ATLAS_RECON_DIR=D:\\smartpn-secrets\\real_db_for_recon
  python ie_ver_b3_land.py --db <工作副本>            落格（寫入隔離副本）
  python ie_ver_b3_land.py --db <工作副本> --dry-run  只算不寫
"""
import argparse
import io
import json
import os
import sqlite3
import sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
RECON_DIR = os.environ.get('ATLAS_RECON_DIR') or os.path.join(ROOT, 'real_db_for_recon')
CFG = os.path.join(RECON_DIR, 'baseline_expect.json')
COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'

R = []


def rec(name, ok, got='', want=''):
    R.append((name, ok))
    line = '  %s %s' % ('✅' if ok else '❌', name)
    if got != '' or want != '':
        line += ' — 實得 %s' % got + (' / 應為 %s' % want if want != '' else '')
    print(line, flush=True)


def metrics(conn):
    """零丟值對帳用的三個數（永遠從 ie_process 舊欄算，那是真相基準）。"""
    return (conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0],
            conn.execute('SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + COND).fetchone()[0],
            conn.execute('SELECT SUM(actual_operators) FROM ie_process WHERE ' + COND).fetchone()[0])


def main():
    ap = argparse.ArgumentParser(description='B3 落格：實際人數 → ie_process_actual')
    ap.add_argument('--db', required=True, help='工作副本（絕不指向基準庫本身/正式庫）')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    print('=' * 70)
    print('ie_ver_b3_land — B3 落格：實際人數 → 版本×ART×EOLR 一格一列')
    print('=' * 70)

    if not os.path.isfile(CFG):
        print('❌ 讀不到期望值設定：%s' % CFG)
        print('   入規27：真庫統計不進 git。設 ATLAS_RECON_DIR 指向 repo 外的目錄。')
        print('   fail-closed：沒有期望值就無法舉證零丟值 → 擋下。')
        return 2
    exp = json.load(open(CFG, encoding='utf-8'))['baseline']
    tol = exp.get('sum_tolerance', 0.01)

    if not os.path.isfile(a.db):
        print('❌ 找不到工作副本：%s' % a.db)
        return 2
    print('工作副本：%s' % a.db)
    print()

    conn = sqlite3.connect(a.db)
    conn.row_factory = sqlite3.Row

    # ── 前置：這份副本必須就是基準庫（不然落格落到別的庫上） ──────────────
    print('【前置】確認工作副本＝基準庫')
    n0, h0, s0 = metrics(conn)
    rec('ie_process 總列數', n0 == exp['ie_process_rows'], '{:,}'.format(n0),
        '{:,}'.format(exp['ie_process_rows']))
    rec('有 actual 的 header 數', h0 == exp['headers_with_actual'], h0, exp['headers_with_actual'])
    rec('actual 總和', s0 is not None and abs(s0 - exp['actual_sum']) <= tol, repr(s0),
        '%r ±%s' % (exp['actual_sum'], tol))
    if not all(ok for _, ok in R):
        print('\n❌ 工作副本不是基準庫 → 停手（不在不明的庫上落格）')
        return 1

    # ── 96 個受影響 header 的「零觸碰」基準快照（裁定 3）─────────────────
    # 名稱收斂同名 → 多 header 的那 17 群，共 96 個 header。裁定：永不去重、零觸碰。
    # 落格前先把它們的簽章記下來，落格後逐一比對。
    import re

    def shoe_key(v):
        key = re.split(r'Target\s*Output', str(v or ''), flags=re.I)[0]
        return re.sub(r'\s+', ' ', key).strip().upper()

    hdrs = conn.execute(
        'SELECT id, model_name FROM ob_header WHERE id IN '
        '(SELECT DISTINCT header_id FROM ie_process WHERE ' + COND + ')').fetchall()
    groups = {}
    for r in hdrs:
        groups.setdefault(shoe_key(r['model_name']), []).append(r['id'])
    multi_hdrs = sorted(hid for hids in groups.values() if len(hids) > 1 for hid in hids)

    def sig(hid):
        r = conn.execute(
            'SELECT COUNT(*), ROUND(SUM(standard_time),6), COUNT(DISTINCT process_name),'
            ' ROUND(SUM(actual_operators),6) FROM ie_process WHERE header_id=?', (hid,)).fetchone()
        return tuple(r)

    before_sig = {hid: sig(hid) for hid in multi_hdrs}
    print()
    print('【裁定3】名稱收斂鞋型：%d 群多 header、共 %d 個 header → 落格後須逐一零觸碰'
          % (sum(1 for v in groups.values() if len(v) > 1), len(multi_hdrs)))

    # ── 落格 ────────────────────────────────────────────────────────────
    print()
    print('【落格】ie_process.actual_operators → ie_process_actual(process_id, eolr)')
    src = conn.execute(
        'SELECT p.id AS pid, p.actual_operators AS ao, h.eolr AS eolr, p.header_id AS hid '
        'FROM ie_process p JOIN ob_header h ON h.id = p.header_id '
        'WHERE p.' + COND).fetchall()
    print('  來源格數（actual 非空非零）：{:,}'.format(len(src)))

    no_eolr = [r['pid'] for r in src if r['eolr'] is None]
    if no_eolr:
        # EOLR 是格的座標；沒有座標就不知道該落哪一格 → 停手，不猜。
        print('  ❌ 有 %d 列的 header 沒有 eolr → 無法決定落哪一格，停手' % len(no_eolr))
        return 1

    if a.dry_run:
        print('  [dry-run] 會寫入 %d 列，未實際寫入' % len(src))
        conn.close()
        return 0

    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn.executemany(
        'INSERT INTO ie_process_actual (process_id, eolr, actual_operators, updated_at) '
        'VALUES (?,?,?,?) ON CONFLICT(process_id, eolr) DO UPDATE SET '
        'actual_operators=excluded.actual_operators, updated_at=excluded.updated_at',
        [(r['pid'], int(r['eolr']), r['ao'], ts) for r in src])
    conn.commit()
    landed = conn.execute('SELECT COUNT(*) FROM ie_process_actual').fetchone()[0]
    print('  已落格：{:,} 列'.format(landed))

    # ── 斷言 ────────────────────────────────────────────────────────────
    print()
    print('【零丟值斷言】')
    rec('落格列數 == 來源格數', landed == len(src), '{:,}'.format(landed), '{:,}'.format(len(src)))
    rec('落格列數 == 基準 actual_count', landed == exp['actual_count'],
        '{:,}'.format(landed), '{:,}'.format(exp['actual_count']))
    s_land = conn.execute('SELECT SUM(actual_operators) FROM ie_process_actual').fetchone()[0]
    rec('Σ 子表 == 基準 Σ（逐格加總無丟值）',
        s_land is not None and abs(s_land - exp['actual_sum']) <= tol, repr(s_land),
        '%r ±%s' % (exp['actual_sum'], tol))

    # 逐格比對：子表每一格都要等於舊欄（不是只比總和——總和相等可能兩邊互相抵消）
    mism = conn.execute(
        'SELECT COUNT(*) FROM ie_process_actual a JOIN ie_process p ON p.id = a.process_id '
        'WHERE a.actual_operators IS NOT p.actual_operators').fetchone()[0]
    rec('逐格比對：每一格 == 舊欄（非只比總和）', mism == 0, '%d 格不符' % mism, '0')

    # 裁定 3-a：每（版本,ART）每 EOLR ≤1 列 —— UNIQUE(process_id,eolr) 已結構保證，
    # 但仍真查一次：結構約束若哪天被改掉，斷言要先叫。
    dup = conn.execute('SELECT COUNT(*) FROM (SELECT process_id, eolr FROM ie_process_actual '
                       'GROUP BY process_id, eolr HAVING COUNT(*) > 1)').fetchone()[0]
    rec('每（版本,ART）每 EOLR ≤ 1 列', dup == 0, '%d 組重複' % dup, '0')

    art_eolr = conn.execute(
        'SELECT COUNT(*) FROM (SELECT p.art FROM ie_process_actual a '
        'JOIN ie_process p ON p.id = a.process_id GROUP BY p.art '
        'HAVING COUNT(DISTINCT a.eolr) > 1)').fetchone()[0]
    rec('每 ART 恰一 EOLR（今日真資料；>1 非錯誤，代表真上兩產線）',
        art_eolr == 0, '%d 個 ART 有多 EOLR' % art_eolr, '0（今日）')

    # 裁定 3-b：96 個受影響 header 零觸碰
    changed = [hid for hid in multi_hdrs if sig(hid) != before_sig[hid]]
    rec('名稱收斂的 %d 個 header 零觸碰（未去重、未改標時/工序）' % len(multi_hdrs),
        not changed, '%d 個被動到' % len(changed), '0')

    # 只加不改：ie_process 三項指標必須與落格前完全相同
    n1, h1, s1 = metrics(conn)
    rec('只加不改：ie_process 列數不變', n1 == n0, '{:,}'.format(n1), '{:,}'.format(n0))
    rec('只加不改：actual-header 數不變', h1 == h0, h1, h0)
    rec('只加不改：舊欄 Σ 不變（未 UPDATE 任何既有欄）', s1 == s0, repr(s1), repr(s0))

    # 空即空不繼承：view 的每個 (process, eolr) 格，沒落格的必須是 NULL
    leak = conn.execute(
        'SELECT COUNT(*) FROM v_ie_process_cell v WHERE v.actual_operators IS NOT NULL '
        'AND NOT EXISTS (SELECT 1 FROM ie_process_actual a WHERE a.process_id = v.process_id '
        'AND a.eolr = v.eolr)').fetchone()[0]
    rec('空即空不繼承（未落格的格子是 NULL，不繼承鄰格）', leak == 0, '%d 格憑空有值' % leak, '0')

    cells = conn.execute('SELECT COUNT(*) FROM v_ie_process_cell').fetchone()[0]
    filled = conn.execute('SELECT COUNT(*) FROM v_ie_process_cell WHERE actual_operators IS NOT NULL').fetchone()[0]
    rec('格子必有（每 process 都有 60/120 兩格可填）', cells == n1 * 2,
        '{:,} 格'.format(cells), '{:,} 格（{:,}×2）'.format(n1 * 2, n1))
    print('     （其中有值 {:,} 格、空 {:,} 格 —— 空格是正常的：每 ART 今日只屬一個 EOLR）'
          .format(filled, cells - filled))

    conn.close()
    npass = sum(1 for _, ok in R if ok)
    print()
    print('=' * 70)
    print('  B3 落格：%d/%d → %s' % (npass, len(R),
          '✅ ALL GREEN（零丟值，可續 B3-3/4/7）' if npass == len(R)
          else '❌ FAIL → 停手回報中樞，不得續跑'))
    print('=' * 70)
    return 0 if npass == len(R) else 1


if __name__ == '__main__':
    sys.exit(main())
