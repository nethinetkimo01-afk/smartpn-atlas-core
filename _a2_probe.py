# -*- coding: utf-8 -*-
"""_a2_probe.py — A2 前置探測：本機（機器 B）recon 基材上，合併鍵三個成分各自的真形狀。

**只讀，不改任何東西。** 目的是在動 `model_merge_groups()` 之前，先知道
「改前／改後對照表」到底測得出什麼、測不出什麼——**測不出來就據實列未驗項**（R6），
不捏造 Model 歸屬、不補 `ds02_fob`（那是拿系統輸出餵輸入）。

用法：python _a2_probe.py <基材db>
"""
import io
import os
import sqlite3
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

db = sys.argv[1]
c = sqlite3.connect(db)
c.row_factory = sqlite3.Row


def one(sql, *a):
    r = c.execute(sql, a).fetchone()
    return r[0] if r else None


def tables():
    return {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


T = tables()
print('=' * 78)
print('A2 前置探測 — 合併鍵三成分（ART→Model／是否外包／EOLR）在本機基材上的真形狀')
print('=' * 78)
print('基材：%s（%.1f MB）' % (db, os.path.getsize(db) / 1048576.0))
print('')

print('── ① ART→Model 這一維（合併鍵第一成分）' + '─' * 30)
print('  ds04_orders 未刪列數                = %s' % one('SELECT COUNT(*) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'))
print('  ds04 相異 (lean, art) 組合          = %s' % one(
    'SELECT COUNT(*) FROM (SELECT DISTINCT lean, art FROM ds04_orders WHERE COALESCE(is_deleted,0)=0)'))
print('  ds04 相異 (lean, model_name) 組合   = %s  ← 更舊的鍵（鞋名）' % one(
    'SELECT COUNT(*) FROM (SELECT DISTINCT lean, model_name FROM ds04_orders WHERE COALESCE(is_deleted,0)=0)'))
print('  ds04 Σqty                           = %s' % one('SELECT COALESCE(SUM(qty),0) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'))
print('  model 表列數                        = %s' % (one('SELECT COUNT(*) FROM model') if 'model' in T else 'X 無此表'))
print('  ob_articles 列數                    = %s' % (one('SELECT COUNT(*) FROM ob_articles') if 'ob_articles' in T else 'X 無此表'))
print('  ob_articles.model_id 非 NULL 列數   = %s  ← ①「人指派」的歸屬' % (
    one('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL') if 'ob_articles' in T else 'X'))
print('  ds02_fob 列數                       = %s' % (one('SELECT COUNT(*) FROM ds02_fob') if 'ds02_fob' in T else 'X 無此表'))
print('  ds02_fob.model_no 非空列數          = %s  ← ②「來源檔對照」的歸屬' % (
    one("SELECT COUNT(*) FROM ds02_fob WHERE TRIM(COALESCE(model_no,'')) <> ''") if 'ds02_fob' in T else 'X'))
print('')

print('── ② 是否外包 這一維（合併鍵第二成分；★現行不在鍵裡，只做 MAX 聚合）' + '─' * 6)
rows = c.execute('''SELECT COALESCE(is_outsource_upper,0) v, COUNT(*) n
                    FROM ds04_orders WHERE COALESCE(is_deleted,0)=0
                    GROUP BY 1 ORDER BY 1''').fetchall()
for r in rows:
    print('  is_outsource_upper=%s → %s 列' % (r['v'], r['n']))
print('  ★同一 (lean,art) 底下**外包旗標不一致**的組數 = %s  ← 非 0 才代表 MAX 會吃掉資訊' % one('''
    SELECT COUNT(*) FROM (SELECT lean, art FROM ds04_orders WHERE COALESCE(is_deleted,0)=0
                          GROUP BY lean, art HAVING COUNT(DISTINCT COALESCE(is_outsource_upper,0)) > 1)'''))
print('')

print('── ③ EOLR 這一維（合併鍵第三成分；由 lean+month 決定，不是 ART 屬性）' + '─' * 8)
if 'lean_eolr_settings' in T:
    for r in c.execute('SELECT month, COUNT(*) n, GROUP_CONCAT(DISTINCT eolr) es '
                       'FROM lean_eolr_settings GROUP BY month ORDER BY month'):
        print('  month=%s → %s 條線有設定，EOLR 取值={%s}' % (r['month'], r['n'], r['es']))
    print('  ★同一 (month,lean) 是否唯一 EOLR：重複組數 = %s（0＝lean 決定 EOLR）' % one(
        'SELECT COUNT(*) FROM (SELECT month, lean FROM lean_eolr_settings '
        'GROUP BY month, lean HAVING COUNT(DISTINCT eolr) > 1)'))
else:
    print('  X 無 lean_eolr_settings 表')
print('  ds04 相異 lean = %s：%s' % (
    one('SELECT COUNT(DISTINCT lean) FROM ds04_orders WHERE COALESCE(is_deleted,0)=0'),
    ','.join(str(r[0]) for r in c.execute(
        'SELECT DISTINCT lean FROM ds04_orders WHERE COALESCE(is_deleted,0)=0 ORDER BY lean'))))
print('')

print('── ④ 既有手填值（改鍵會不會讓它們對不上＝零損失風險）' + '─' * 20)
for t in ('bianzhi_group_manual', 'bianche_model_manual'):
    if t in T:
        print('  %-22s 列數 = %s' % (t, one('SELECT COUNT(*) FROM %s' % t)))
        if t == 'bianzhi_group_manual':
            for r in c.execute("SELECT SUBSTR(group_key,1,2) k, COUNT(*) n FROM bianzhi_group_manual GROUP BY 1"):
                print('      群鍵前綴 %-4s → %s 列' % (r['k'], r['n']))
    else:
        print('  %-22s X 無此表' % t)
c.close()
print('=' * 78)
