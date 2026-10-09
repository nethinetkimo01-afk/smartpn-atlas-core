# -*- coding: utf-8 -*-
"""441 列對帳(二-2):動資料前的前置。
把「放模擬資料前」的備份庫(498 列)與現在的 5140 庫逐表比筆數,每個有差額的表列出:
  表名 / 備份筆數 / 現在筆數 / 差額 / 來源說明(對得上模擬資料 manifest、還是對得上我們自己的自驗登入/預覽,逐列歸類)
只讀兩顆庫;不改任何東西。結束碼 0=每一列來源都交代得出來;1=有來源不明的列(停止條件)。"""
import sqlite3, json, sys, os, re, collections
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BK = r'D:\smartpn-station\backup\模擬資料前_20261008\station.db'
LIVE = r'D:\smartpn-station\station.db'
MAN = r'D:\smartpn-datacenter\DC\5_產出\更新包\模擬資料_20261008\manifest.json'
SIM_AT = '2026-10-08 15:56:51'      # manifest made_at


def ro(p):
    return sqlite3.connect('file:' + p.replace('\\', '/') + '?mode=ro', uri=True)


a, b = ro(BK), ro(LIVE)
man = json.load(open(MAN, encoding='utf-8'))
added = {t: (len(n) if isinstance(n, (list, dict)) else n) for t, n in man['added'].items()}
tabs = [r[0] for r in b.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
rows = []
unknown = []
tot_old = tot_new = 0
for t in tabs:
    has_old = a.execute("select 1 from sqlite_master where type='table' and name=?", (t,)).fetchone()
    n0 = a.execute('select count(*) from "%s"' % t).fetchone()[0] if has_old else 0
    n1 = b.execute('select count(*) from "%s"' % t).fetchone()[0]
    tot_old += n0; tot_new += n1
    d = n1 - n0
    if d == 0:
        continue
    why = ''
    if t in added and added[t] == d:
        why = '模擬資料(manifest 記的新增列 %d,逐表相同)' % added[t]
    elif t in added:
        why = '模擬資料 manifest 記 %d,實際差 %d ⇒ 另有 %d 列來源要查' % (added[t], d, d - added[t]); unknown.append(t)
    elif t == 'activity_log':
        # 逐筆歸類:備份之後的每一筆都要說得出是誰、為什麼。判準:操作者必須是五個測試帳號之一(admin/manager/editor/viewer/未登入),
        # 類別只能是 login / review / import;時間分三段說明(都是我們自己的自動化操作,沒有真人)。
        BK_AT, SIM_END, TODAY = '2026-10-08 15:52:17', '2026-10-08 16:30:00', '2026-10-09 00:00:00'
        OK_ACT = {'admin', 'manager', 'editor', 'viewer', '(未登入)'}
        mx = a.execute('select max(id) from activity_log').fetchone()[0] or 0
        cats = collections.Counter(); bad = 0
        for cat, actor, role, act, at in b.execute('select category,actor,actor_role,action,at from activity_log where id>?', (mx,)):
            phase = ('A 模擬資料放入與驗證(10-08 15:52~16:30)' if at < SIM_END else
                     'B 10-08 晚上的自驗' if at < TODAY else 'C 今天(10-09)的自驗')
            kind = {'login': '登入/登出', 'review': '送審與核准(模擬資料放入時)', 'import': '導入表上傳預覽'}.get(cat, '★其他:' + cat)
            if actor not in OK_ACT or cat not in ('login', 'review', 'import') or at < BK_AT:
                bad += 1
            cats[(phase, kind)] += 1
        why = ';'.join('%s·%s %d' % (k[0][:1], k[1], v) for k, v in sorted(cats.items()))
        why += '(A=模擬資料放入與驗證 B=10-08 晚自驗 C=今天自驗;全是測試帳號的自動化操作)'
        if bad:
            why += ' ★有 %d 筆操作者或類別不在預期內' % bad
            unknown.append(t)
    elif t == 'summary_import_pending':
        why = '導入表「上傳預覽」暫存(我跑對齊自測時預覽了一份檔,預覽不寫正式表;此表 1 天後自動清;不在模擬資料 manifest 內)'
    else:
        why = '★來源不明'; unknown.append(t)
    rows.append((t, n0, n1, d, why))
print('| 表名 | 備份筆數 | 現在筆數 | 差額 | 來源說明 |\n|---|---:|---:|---:|---|')
for r in rows:
    print('| %s | %d | %d | %+d | %s |' % r)
print('| **合計(全庫 %d 張表)** | **%d** | **%d** | **%+d** | |' % (len(tabs), tot_old, tot_new, tot_new - tot_old))
exp = sum(added.values())
print('\n模擬資料 manifest 記的新增列合計 = %d;其餘差額 = %d' % (exp, (tot_new - tot_old) - exp))
print('來源不明的表:', unknown or '無')
# 非 manifest 表的「內容」有沒有被改動(只比對備份已有的列)
chg = []
for t in tabs:
    if t in ('activity_log',) or t in man.get('exclude_tables', []):
        continue
    if not a.execute("select 1 from sqlite_master where name=?", (t,)).fetchone():
        continue
    cols = [r[1] for r in a.execute('pragma table_info("%s")' % t)]
    ra = {r[0]: r for r in a.execute('select rowid,* from "%s"' % t)}
    for r in b.execute('select rowid,* from "%s"' % t):
        if r[0] in ra and ra[r[0]] != r:
            chg.append(t)
            break
mod = man.get('modified', {})
unexpl = [t for t in set(chg) if t not in mod]
print('備份已有的列被改過的表:', sorted(set(chg)) or '無', '|  manifest 有記「修改」的:', mod, '|  沒交代的:', unexpl or '無')
if unexpl:
    unknown += unexpl
sys.exit(1 if unknown else 0)
