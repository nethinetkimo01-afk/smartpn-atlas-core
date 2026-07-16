# -*- coding: utf-8 -*-
"""ie_ver_b3_confirm_list.py — B3-7 樓面確認清單：落 ie_eolr_confirm + 產出交 Jim 的清單。

裁決①：eolr 欄為軸（assigned_eolr ＝ ob_header.eolr）。本檔不改任何既有資料，
只把「兩軸判定不一致 / 標題無法解析」的 header 挑出來落進 ie_eolr_confirm 待人工確認。

兩軸（判定規則與 ie_ver_eolr_evidence.py 同一套，不另立規則）：
  軸(a) eolr 欄  ：ob_header.eolr        → 這是軸（裁決①），落 assigned_eolr
  軸(b) 標題文字 ：model_name 解析       → 落 eolr_title，僅供對照
      R1 括號每小時雙數：'(120 Prs / Hour)' → 120
      R2 8 小時產能/8 ：'Target Output : 960 Prs / 8H' → 120
      皆無命中 → None（不可解析）

status：
  conflict   兩軸都判得出來但不一致 → 要 Jim 裁「這個 header 到底是 60 還 120」
  unparsable 標題判不出來（軸 b = None）→ 要 Jim 確認 eolr 欄可信
  ok         兩軸一致 → 不進清單（不勞煩 Jim）

★清單本身含真實鞋型名 → 報告落 repo 外（ATLAS_RECON_DIR），不進 git（入規27）。
★status 一律 pending，ruling 留空：本檔不替 Jim 做決定，只把該問的問題整理出來。

用法：
  set ATLAS_RECON_DIR=D:\\smartpn-secrets\\real_db_for_recon
  python ie_ver_b3_confirm_list.py --db <工作副本>
"""
import argparse
import io
import os
import re
import sqlite3
import sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
RECON_DIR = os.environ.get('ATLAS_RECON_DIR') or os.path.join(ROOT, 'real_db_for_recon')
COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'

R1 = re.compile(r'\((\d+)\s*Prs\s*/\s*Ho', re.I)
R2 = re.compile(r'Target\s*Output\s*:?\s*(\d+)\s*Prs\s*/\s*8H', re.I)


def axis_b(model_name):
    """標題文字判 EOLR。與 ie_ver_eolr_evidence.axis_b 同規則。"""
    m = R1.search(model_name or '')
    if m:
        return int(m.group(1)), 'R1(括號每小時)'
    m = R2.search(model_name or '')
    if m:
        v = int(m.group(1))
        return (v // 8 if v % 8 == 0 else round(v / 8, 2)), 'R2(8H產能/8)'
    return None, '無命中'


def main():
    ap = argparse.ArgumentParser(description='B3-7 樓面確認清單')
    ap.add_argument('--db', required=True)
    ap.add_argument('--report', default=None)
    a = ap.parse_args()

    print('=' * 70)
    print('ie_ver_b3_confirm_list — B3-7 樓面確認清單（落 ie_eolr_confirm + 出清單）')
    print('=' * 70)

    conn = sqlite3.connect(a.db)
    conn.row_factory = sqlite3.Row

    hdrs = conn.execute(
        'SELECT h.id, h.model_name, h.eolr FROM ob_header h '
        'WHERE h.id IN (SELECT DISTINCT header_id FROM ie_process WHERE ' + COND + ') '
        'ORDER BY h.id').fetchall()
    print('有 actual 的 header：%d' % len(hdrs))

    rows, n_ok, n_conf, n_unp = [], 0, 0, 0
    for h in hdrs:
        b, rule = axis_b(h['model_name'])
        col = h['eolr']
        col_i = int(col) if col is not None else None
        if b is None:
            status = 'unparsable'
            n_unp += 1
        elif col_i is not None and int(b) == col_i:
            status = 'ok'
            n_ok += 1
        else:
            status = 'conflict'
            n_conf += 1
        rows.append({'id': h['id'], 'name': h['model_name'], 'col': col_i,
                     'title': b, 'rule': rule, 'status': status})

    print('  兩軸一致（不進清單）      ：%d' % n_ok)
    print('  ❗衝突（要 Jim 裁）        ：%d' % n_conf)
    print('  ❗標題不可解析（要 Jim 確認）：%d' % n_unp)

    # 落表：只落需要人工確認的（ok 的不勞煩 Jim）。status=pending，ruling 留空。
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    need = [r for r in rows if r['status'] != 'ok']
    conn.executemany(
        'INSERT INTO ie_eolr_confirm (header_id, assigned_eolr, eolr_column, eolr_title,'
        ' ruling, status, note, created_at) VALUES (?,?,?,?,NULL,?,?,?) '
        'ON CONFLICT(header_id) DO UPDATE SET assigned_eolr=excluded.assigned_eolr,'
        ' eolr_column=excluded.eolr_column, eolr_title=excluded.eolr_title,'
        ' status=excluded.status, note=excluded.note',
        [(r['id'], r['col'] if r['col'] is not None else 0, r['col'],
          int(r['title']) if r['title'] is not None else None,
          'pending', '%s；標題判定規則=%s' % (r['status'], r['rule']), ts) for r in need])
    conn.commit()
    landed = conn.execute("SELECT COUNT(*) FROM ie_eolr_confirm WHERE status='pending'").fetchone()[0]
    print('  落 ie_eolr_confirm（status=pending，ruling 留空）：%d 筆' % landed)

    # ── 斷言 ────────────────────────────────────────────────────────────
    print()
    print('【斷言】')
    ok1 = landed == len(need)
    print('  %s 落表筆數 == 需確認筆數（%d）' % ('✅' if ok1 else '❌', len(need)))
    ok2 = conn.execute('SELECT COUNT(*) FROM (SELECT header_id FROM ie_eolr_confirm'
                       ' GROUP BY header_id HAVING COUNT(*)>1)').fetchone()[0] == 0
    print('  %s 每個 header 最多一筆（UNIQUE(header_id)）' % ('✅' if ok2 else '❌'))
    ok3 = conn.execute("SELECT COUNT(*) FROM ie_eolr_confirm WHERE ruling IS NOT NULL").fetchone()[0] == 0
    print('  %s ruling 全空（本檔不替 Jim 做決定）' % ('✅' if ok3 else '❌'))
    # 只加不改：確認清單不得動 ob_header / ie_process
    n = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    s = conn.execute('SELECT SUM(actual_operators) FROM ie_process WHERE ' + COND).fetchone()[0]
    print('  ℹ 只加不改：ie_process=%s  Σ=%r（本檔只 INSERT ie_eolr_confirm）' % (n, s))

    # ── 報告（含真名 → repo 外）─────────────────────────────────────────
    out = a.report or os.path.join(RECON_DIR, 'b3_confirm_list_%s.md'
                                   % datetime.now().strftime('%Y%m%d'))
    L = ['# B3-7 樓面確認清單（交 Jim 裁定）', '',
         '產生：%s' % ts,
         '', '> ⚠ 含真實鞋型名（入規27）→ 不進 git。送審前皆可改。', '',
         '## 怎麼看這張表', '',
         '每一列是一個「這雙鞋到底算 60 還是 120」需要你確認的 header。',
         '',
         '- **eolr 欄**：系統目前存的值（裁決①以此為軸）',
         '- **標題判定**：從鞋名裡的 Target Output 產能字樣推算出來的值',
         '- **conflict**：兩者不一致 → 請裁定以哪個為準',
         '- **unparsable**：鞋名裡沒有產能字樣、判不出來 → 請確認 eolr 欄的值可信',
         '',
         '你只要在「你的裁定」欄填 60 或 120（或註明保持原值）即可，不急，送審前都能改。',
         '',
         '| header | 鞋型名 | eolr 欄 | 標題判定 | 判定規則 | 狀態 | 你的裁定 |',
         '|---:|---|---:|---:|---|---|---|']
    for r in sorted(need, key=lambda x: (x['status'], x['id'])):
        L.append('| %d | %s | %s | %s | %s | %s | |' % (
            r['id'], r['name'], r['col'], r['title'] if r['title'] is not None else '—',
            r['rule'], '❗衝突' if r['status'] == 'conflict' else '❓不可解析'))
    L += ['', '## 統計', '',
          '| | 數量 |', '|---|---:|',
          '| 有 actual 的 header 總數 | %d |' % len(hdrs),
          '| 兩軸一致（無需確認） | %d |' % n_ok,
          '| ❗衝突 | %d |' % n_conf,
          '| ❓標題不可解析 | %d |' % n_unp,
          '| **需你確認合計** | **%d** |' % len(need), '']
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    conn.close()
    print()
    print('清單已寫出（repo 外）：%s' % out)
    print('=' * 70)
    return 0 if (ok1 and ok2 and ok3) else 1


if __name__ == '__main__':
    sys.exit(main())
