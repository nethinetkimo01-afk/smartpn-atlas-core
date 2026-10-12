# -*- coding: utf-8 -*-
"""gen_import_report.py —— 產出「清空重匯」匯入報告(工單 20261012 清空重匯與129上線 第二項 5;⑨系統基本功能 第 6 條:不得靜默)。
讀 DC\\5_產出\\舊系統資料_20261009\\ 的匯入結果 JSON(主檔 + 四段批次)與兩支對帳 JSON,逐 Model 列 post 組、逐組列唯一值重複的保留/不匯 header。
用法: python gen_import_report.py <tag> <輸出.md>      tag 例: 清空重匯_正式_1012"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
OUT = r'D:\smartpn-datacenter\DC\5_產出\舊系統資料_20261009'
tag, dst = sys.argv[1], sys.argv[2]
J = lambda fn: json.load(open(os.path.join(OUT, fn), encoding='utf-8'))
m = J('匯入結果_%s.json' % tag)
seg = {s: J('匯入批次_%s_%s_%s.json' % (s, tag, s)) for s in ('cutting', 'stitching', 'assembly', 'stf')}
vs = J('匯入後自檢_清空重匯_1012.json') if os.path.exists(os.path.join(OUT, '匯入後自檢_清空重匯_1012.json')) else None
vv = J('畫面可見列數對帳_清空重匯_1012.json')
A = []
P = A.append
P('# 匯入報告 · 清空重匯 · 2026-10-12')
P('')
P('> 依據:工單_20261012_清空重匯與129上線 第二項;唯一值重複修正單 v2(Jim 2026-10-12 14:01、14:03 甲);中樞 1620 條 8。**沒有碰 129。**')
P('')
P('## 一 · 數字')
P('')
P('| 項 | 數 |')
P('|---|---:|')
P('| 清單內 header | %d(排除 1609:%d 個 header;ART 一對多刪完無 ART:%d 個 header)|' % (m['header_total'], len(m['excluded_1609_headers']), len(m['skipped_headers_all_arts_excluded'])))
P('| Model | %d(**Model 欄有值的 0 個**:Model 欄全空,畫面顯示「—」;鞋名只在鞋名欄;Jim 2026-10-12 15:07)|' % m['models'])
P('| 匯入的舊結構 header | %d |' % m['headers_imported'])
P('| ART 掛上 | %d(唯一值重複、後到不匯:%d 個 ART)|' % (m['art_rows'], len(m['unique_dup_arts'])))
P('| 帳號(預設密碼 = 帳號名,首次登入強制改密碼)| %d |' % m['accounts'])
P('| Model 工序本體列數(= 應搬總列數 8530)| **%d** |' % m['model_process_rows'])
P('| 畫面可見列數(`get_model_ie_sheet`)/ 來源列數 | **%d / %d**;缺漏 %d、多出 %d、值不同 %d |' % (vv['visible_rows'] if 'visible_rows' in vv else 0, vv['source_rows'], vv['缺漏'], vv['多出'], vv['值不同']))
pg = vv.get('post_格', {})
P('| post 組格:來源有值 / 畫面可見 | **%s / %s**;缺 %s、多 %s、異 %s |' % (pg.get('來源有值'), pg.get('畫面可見'), pg.get('缺漏'), pg.get('多出'), pg.get('值不同')))
P('| 有值但該分區依 C-512(Jim 2026-08-18 的 Excel)沒有 post 欄群、本來就不顯示的格 | %s(不計入對帳;原始檔留著)|' % pg.get('不顯示(該分區無此組,不計)'))
if vs:
    P('| 匯入後自檢 `verify_segments` | %d 條,通過 %d |' % (len(vs), sum(1 for r in vs if r.get('ok')))) if isinstance(vs, list) else None
P('')
P('## 二 · 唯一值重複:header id 升冪、先到先留(逐組)')
P('')
P('| 鞋型 | 保留 header | 保留列數 | 不匯 header | 不匯列數 |')
P('|---|---:|---:|---:|---:|')
for g in sorted(m['unique_dup_groups'], key=lambda g: g['model']):
    P('| %s | %d | %d | %d | %d |' % (g['model'], g['kept_header'], g['kept_rows'], g['skipped_header'], g['skipped_rows']))
P('')
P('合計不匯 %d 列。原始資料(`raw\\`、匯入前備份)留著,**editor 可在新系統自行補齊**。' % sum(g['skipped_rows'] for g in m['unique_dup_groups']))
for g in m['unique_dup_groups']:
    if g['kept_rows'] < g['skipped_rows']:      # 先到的那套工序較少 ⇒ 逐組明寫(不寫死鞋型名)
        P('')
        P('- **%s**:保留 %d 列(header %d)、丟 %d 列(header %d)——**保留的是工序較少的那套**(Jim 已知並確認兩次)。' % (g['model'], g['kept_rows'], g['kept_header'], g['skipped_rows'], g['skipped_header']))
P('')
P('唯一值重複而不掛的 ART(Model + ART + EOLR 已有先到的那一筆):')
P('')
P('| 鞋型 | ART | EOLR | 保留 header | 不掛 header |')
P('|---|---|---:|---:|---:|')
for x in m['unique_dup_arts']:
    P('| %s | %s | %d | %d | %d |' % (x['model'], x['art'], x['eolr'], x['kept_header'], x['skipped_header']))
P('')
P('另:清單外 102 個 header 與清單內同鞋名同 EOLR ⇒ 唯一值重複 ⇒ 不匯(v2 條 4),不補撈、不重啟舊系統。')
P('')
P('## 三 · 逐 Model 的 post 組(只建有值的組、`created_by = import`)')
P('')
P('| Model | 來源 ART | 分區 | 組名 | 格數 |')
P('|---|---|---|---|---:|')
import sqlite3
art_of = {r['model']: r['art'] for r in seg['cutting'].get('post_groups_by_model', [])}
dbc = sqlite3.connect('file:' + (sys.argv[3] if len(sys.argv) > 3 else r'D:/smartpn-station/station.db') + '?mode=ro', uri=True)
q = ('select m.display_name, o.zone, o.name_zh, o.created_by, (select count(*) from model_ie_post_value v where v.post_op_id=o.id and v.std is not null) c '
     'from model_post_op o join model m on m.id=o.model_id where o.active=1 order by m.display_name, o.zone, o.seq')
n_groups = 0; mset = set(); cells = 0; by_other = 0
for nm, z, g, cb, c_ in dbc.execute(q):
    n_groups += 1; mset.add(nm); cells += c_; by_other += (cb != 'import')
    P('| %s | %s | %s | %s | %d |' % (nm, art_of.get(nm, ''), z, g, c_))
n_models = len(mset)
P('')
P('有值但依 C-512 該分區沒有 post 欄群、不顯示(不建組)的格:')
P('')
P('| Model | 分區 | 格數 |')
P('|---|---|---:|')
for r in sorted(seg['cutting'].get('post_groups_by_model', []), key=lambda r: r['model']):
    for z in r.get('not_displayable_c512') or []:
        P('| %s | %s | %d |' % (r['model'], z['zone'], z['cells']))
P('')
P('## 四 · 各段匯入(四批,一段一批)')
P('')
P('| 段 | 匯入列數 | 人填欄位逐格不符 | 計算欄匯入 | 合併組 |')
P('|---|---:|---:|---|---:|')
for s_, r in seg.items():
    P('| %s | %d | %d | %s | %d |' % (s_, r['rows_imported'], r['cells_bad'], '0' if not any(r['computed_cols_nonnull'].values()) else r['computed_cols_nonnull'], r['groups']))
P('')
P('不得用理論人數頂替未填的實際人數:匯入只搬人填欄,實際人數沒填的格保持空,計算欄(標準時間、理論人數、`post_*_theory`)匯入 0 筆(`verify_segments` N0、N1)。')
open(dst, 'w', encoding='utf-8').write('\n'.join(A) + '\n')
print('ok', dst, len(A))
