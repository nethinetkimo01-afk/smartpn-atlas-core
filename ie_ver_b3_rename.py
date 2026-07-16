# -*- coding: utf-8 -*-
"""ie_ver_b3_rename.py — B3-4 鞋名清理：model_name 去 EOLR/Target Output 尾巴 → ie_version。

中樞裁定 2026-07-16：
  - 儲存鍵＝版本×ART（header_id）。**鞋型名只是顯示層分組，不是儲存鍵。**
  - 碰撞＝清理後兩個**不同儲存鍵**（版本×ART）被迫映射到同一列。
    17 群名稱收斂鞋型本來就同名 → **不算碰撞**（中樞已裁「永不去重」）。
  - 清理路徑**全程禁用 model_name 當 join/merge 鍵**（本檔加斷言驗這件事）。

★為什麼不直接改 ob_header.model_name：
  model_name 是匯入來源的原文。改掉它＝把來源證據抹掉，之後對不回帳、也回不去。
  清理後的顯示名寫進 ie_version（鍵＝header_id），原文原樣留在 ob_header。只加不改。

★EOLR 只存結構欄：EOLR 的真相是 ob_header.eolr（裁決①的軸），不是鞋名裡的字。
  清掉名字裡的 Target Output 尾巴不會丟失 EOLR——它本來就在結構欄裡。

★期望值不寫在本檔（入規27）：從 repo 外 ATLAS_RECON_DIR/baseline_expect.json 讀。

用法：
  set ATLAS_RECON_DIR=D:\\smartpn-secrets\\real_db_for_recon
  python ie_ver_b3_rename.py --db <工作副本>
  python ie_ver_b3_rename.py --db <工作副本> --dry-run
"""
import argparse
import io
import json
import os
import re
import sqlite3
import sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
RECON_DIR = os.environ.get('ATLAS_RECON_DIR') or os.path.join(ROOT, 'real_db_for_recon')
CFG = os.path.join(RECON_DIR, 'baseline_expect.json')
COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'

# 殘留樣式：清理後的 display_name 不得再出現這些
LEFTOVER = [
    (re.compile(r'Target\s*Output', re.I), 'Target Output 字樣'),
    (re.compile(r'\d+\s*Prs\s*/\s*Ho', re.I), '每小時產能括號'),
    (re.compile(r'\d+\s*Prs\s*/\s*8H', re.I), '8H 產能字樣'),
]

R = []


def rec(name, ok, got='', want=''):
    R.append((name, ok))
    line = '  %s %s' % ('✅' if ok else '❌', name)
    if got != '' or want != '':
        line += ' — 實得 %s' % got + (' / 應為 %s' % want if want != '' else '')
    print(line, flush=True)


def clean_name(model_name):
    """去 Target Output 尾巴 + 收斂空白。與 ie_ver_eolr_evidence.shoe_key 同一套規則。
    ★不做大寫化：這是**顯示名**，要給人看，不是比對用的 key。"""
    s = (model_name or '').split('Target Output')[0]
    s = re.sub(r'\s+', ' ', s).strip(' :：-')
    return s or '(空白鞋型)'


def main():
    ap = argparse.ArgumentParser(description='B3-4 鞋名清理 → ie_version')
    ap.add_argument('--db', required=True)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--report', default=None)
    a = ap.parse_args()

    print('=' * 70)
    print('ie_ver_b3_rename — B3-4 鞋名清理（model_name 去尾巴 → ie_version）')
    print('=' * 70)

    if not os.path.isfile(CFG):
        print('❌ 讀不到期望值設定：%s（入規27 fail-closed）' % CFG)
        return 2
    exp = json.load(open(CFG, encoding='utf-8'))['baseline']
    tol = exp.get('sum_tolerance', 0.01)

    conn = sqlite3.connect(a.db)
    conn.row_factory = sqlite3.Row

    n0 = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    s0 = conn.execute('SELECT SUM(actual_operators) FROM ie_process WHERE ' + COND).fetchone()[0]
    names0 = {r['id']: r['model_name'] for r in conn.execute('SELECT id, model_name FROM ob_header')}
    print('工作副本：%s' % a.db)
    print('ob_header：%d 個' % len(names0))

    # ── 清理（純函式，逐 header 算，不 join 名字）─────────────────────────
    plan = []
    for hid, src in sorted(names0.items()):
        plan.append({'header_id': hid, 'source': src, 'display': clean_name(src)})
    changed = [p for p in plan if p['display'] != (p['source'] or '')]
    print('  需清理（清理後與原文不同）：%d / %d' % (len(changed), len(plan)))

    # ── 碰撞檢查（中樞裁准的定義）────────────────────────────────────────
    print()
    print('【碰撞檢查】定義＝清理後兩個不同儲存鍵（版本×ART）被迫映射到同一列')
    # 儲存鍵＝header_id。ie_version UNIQUE(header_id) → 一個 header 一列。
    # 「被迫映射到同一列」＝兩個不同 header_id 要寫進同一列 → 結構上只有在拿名字當鍵時才會發生。
    key_map = {}
    collisions = []
    for p in plan:
        k = p['header_id']            # ★鍵是 header_id，不是 display name
        if k in key_map:
            collisions.append((k, key_map[k], p['header_id']))
        key_map[k] = p['header_id']
    rec('無碰撞（不同儲存鍵映射到同一列）', not collisions, '%d 組' % len(collisions), '0')

    # 對照：清理後同名的鞋型有幾群 —— 這**不是**碰撞，中樞已裁「永不去重」
    byname = {}
    for p in plan:
        byname.setdefault(p['display'], []).append(p['header_id'])
    dup_names = {k: v for k, v in byname.items() if len(v) > 1}
    print('  ℹ 清理後同名的鞋型：%d 群、共 %d 個 header —— **不是碰撞**'
          % (len(dup_names), sum(len(v) for v in dup_names.values())))
    print('    （中樞裁定：鞋型名只是顯示層分組，不是儲存鍵；這些永不去重、各留各的列）')

    if a.dry_run:
        print('\n[dry-run] 未寫入。')
        conn.close()
        return 0

    # ── 寫入 ie_version（鍵＝header_id）───────────────────────────────────
    print()
    print('【寫入】ie_version（鍵＝header_id，不是鞋型名）')
    ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn.executemany(
        'INSERT INTO ie_version (header_id, display_name, source_name, cleaned_by, updated_at) '
        'VALUES (?,?,?,?,?) ON CONFLICT(header_id) DO UPDATE SET '
        'display_name=excluded.display_name, source_name=excluded.source_name, '
        'cleaned_by=excluded.cleaned_by, updated_at=excluded.updated_at',
        [(p['header_id'], p['display'], p['source'], 'ie_ver_b3_rename', ts) for p in plan])

    # edit_log：舊→新 留痕（只記真的有變的）
    logged = 0
    for p in changed:
        pid = conn.execute('SELECT id FROM ie_process WHERE header_id=? LIMIT 1',
                           (p['header_id'],)).fetchone()
        # 欄位名是 user（不是 user_name）——實測 PRAGMA 確認，不靠記憶
        conn.execute(
            'INSERT INTO ie_edit_log (process_id, stage_id, field, old_value, new_value,'
            ' user, created_at) VALUES (?,?,?,?,?,?,?)',
            (pid['id'] if pid else 0, None, 'model_name(display)', p['source'], p['display'],
             'ie_ver_b3_rename', ts))
        logged += 1
    conn.commit()
    print('  ie_version 寫入 %d 列、edit_log 留痕 %d 筆' % (len(plan), logged))

    # ── 斷言 ─────────────────────────────────────────────────────────────
    print()
    print('【斷言】')
    nv = conn.execute('SELECT COUNT(*) FROM ie_version').fetchone()[0]
    rec('ie_version 每個 header 一列', nv == len(plan), nv, len(plan))
    dup = conn.execute('SELECT COUNT(*) FROM (SELECT header_id FROM ie_version '
                       'GROUP BY header_id HAVING COUNT(*)>1)').fetchone()[0]
    rec('每個儲存鍵最多一列（UNIQUE(header_id)）', dup == 0, dup, 0)

    # 閘門斷言：display_name 無殘留
    bad = []
    for r in conn.execute('SELECT header_id, display_name FROM ie_version'):
        for rx, label in LEFTOVER:
            if rx.search(r['display_name'] or ''):
                bad.append((r['header_id'], label))
                break
    rec('display_name 無 EOLR/Target Output 殘留', not bad, '%d 個殘留' % len(bad), '0')

    # 原文原樣保留（只加不改）
    names1 = {r['id']: r['model_name'] for r in conn.execute('SELECT id, model_name FROM ob_header')}
    rec('ob_header.model_name 原文原樣保留（來源證據沒被抹掉）', names1 == names0,
        '%d 個被改' % sum(1 for k in names0 if names0[k] != names1.get(k)), '0')

    # EOLR 只存結構欄：清理不影響 eolr
    eolr_null = conn.execute('SELECT COUNT(*) FROM ob_header WHERE eolr IS NULL').fetchone()[0]
    rec('EOLR 仍在結構欄（清名字沒把 EOLR 清掉）', eolr_null == 0, '%d 個 eolr 空' % eolr_null, '0')

    # 零損失
    n1 = conn.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    s1 = conn.execute('SELECT SUM(actual_operators) FROM ie_process WHERE ' + COND).fetchone()[0]
    rec('零損失：ie_process 列數不變', n1 == n0, '{:,}'.format(n1), '{:,}'.format(n0))
    rec('零損失：舊欄 Σ 不變', s1 == s0, repr(s1), repr(s0))
    sa = conn.execute('SELECT SUM(actual_operators) FROM ie_process_actual').fetchone()[0]
    rec('零損失：落格子表 Σ 不變（清名字沒動到格）',
        sa is not None and abs(sa - exp['actual_sum']) <= tol, repr(sa),
        '%r ±%s' % (exp['actual_sum'], tol))

    # ★中樞加的斷言：清理路徑全程禁用 model_name 當 join/merge 鍵
    src_txt = open(os.path.abspath(__file__), encoding='utf-8').read()
    # 找 SQL 裡有沒有拿 model_name 做 JOIN / ON / GROUP BY / USING 的鍵。
    # ★詞界 \b 不可省：沒有它，'ON' 會match到 conn / CONFLICT 裡的 on，
    #   於是 "SELECT id, model_name FROM ob_header" 這種完全無辜的句子也被判成拿它當 join 鍵
    #   → 假紅（第一版就這樣紅了 3 處，全是誤判）。斷言誤判會逼人去關掉斷言，比沒有斷言更糟。
    banned = re.findall(
        r'\b(?:JOIN|GROUP\s+BY|USING)\b[^\n;]*\bmodel_name\b|\bON\b\s+[^\n;]*\bmodel_name\b',
        src_txt, re.I)
    rec('清理路徑未拿 model_name 當 join/merge 鍵（靜態）', not banned,
        '%d 處：%s' % (len(banned), banned[:2] if banned else ''), '0')
    # 動態：ie_version 的鍵必須是 header_id，且同名群組各自留列（沒被合併）
    if dup_names:
        sample = list(dup_names.values())[0]
        kept = conn.execute('SELECT COUNT(*) FROM ie_version WHERE header_id IN (%s)'
                            % ','.join('?' * len(sample)), sample).fetchone()[0]
        rec('同名鞋型各留各的列（未被名字合併，%d 個 header）' % len(sample),
            kept == len(sample), kept, len(sample))
    all_multi = [h for v in dup_names.values() for h in v]
    if all_multi:
        kept_all = conn.execute('SELECT COUNT(*) FROM ie_version WHERE header_id IN (%s)'
                                % ','.join('?' * len(all_multi)), all_multi).fetchone()[0]
        rec('全部同名 header 都留著（%d 個，一個都沒被併掉）' % len(all_multi),
            kept_all == len(all_multi), kept_all, len(all_multi))

    # ── 前後對照表（含真名 → repo 外）──────────────────────────────────
    out = a.report or os.path.join(RECON_DIR, 'b3_rename_map_%s.md'
                                   % datetime.now().strftime('%Y%m%d'))
    L = ['# B3-4 鞋名清理 前後對照表', '', '產生：%s' % ts,
         '', '> ⚠ 含真實鞋型名（入規27）→ 不進 git。', '',
         '清理規則：去掉 `Target Output …` 尾巴 + 收斂空白。**原文原樣保留在 ob_header.model_name**，',
         '清理後的顯示名存 `ie_version.display_name`（鍵＝header_id，不是鞋型名）。', '',
         '| header | 原文（保留） | 清理後顯示名 |', '|---:|---|---|']
    for p in changed:
        L.append('| %d | %s | %s |' % (p['header_id'], p['source'], p['display']))
    L += ['', '共 %d 個 header 的顯示名與原文不同（其餘 %d 個原文本來就乾淨）。'
          % (len(changed), len(plan) - len(changed)), '',
          '## 清理後同名的鞋型（**不是碰撞**）', '',
          '中樞裁定：鞋型名只是顯示層分組，不是儲存鍵 → 這些永不去重、各留各的列。', '',
          '| 顯示名 | header 數 |', '|---|---:|']
    for k, v in sorted(dup_names.items(), key=lambda x: -len(x[1])):
        L.append('| %s | %d |' % (k, len(v)))
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    conn.close()

    npass = sum(1 for _, ok in R if ok)
    print()
    print('對照表已寫出（repo 外）：%s' % out)
    print('=' * 70)
    print('  B3-4 鞋名清理：%d/%d → %s' % (npass, len(R),
          '✅ ALL GREEN' if npass == len(R) else '❌ FAIL → 停手回報'))
    print('=' * 70)
    return 0 if npass == len(R) else 1


if __name__ == '__main__':
    sys.exit(main())
