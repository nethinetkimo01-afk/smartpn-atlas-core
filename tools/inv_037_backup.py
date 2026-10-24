# -*- coding: utf-8 -*-
r"""往來 037 第一項:5140 備份實況(唯讀)。

- 列出候選備份資料夾裡的 .db:份數、最新一份的日期與大小。
- 抽各夾最新一份 + 全部候選裡最新的一份,用唯讀 + immutable 開檔跑 PRAGMA integrity_check(不寫 -shm/-wal)。
- 共享 `每日備份\` 與 `歷史備份_一次性複製\` 只列檔(os.scandir),不寫入。
輸出 json 到 argv[1]。
"""
import datetime
import json
import os
import sqlite3
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
STATION = r'D:\smartpn-station'
EXTRA = [r'D:\smartpn-mp-model-wt\flask_backend\data\auto_backup',
         r'D:\smartpn-mp-model-wt\flask_backend\backup',
         r'D:\smartpn-datacenter\DC\5_產出\backup']
SHARE = r'\\172.16.1.222\ME_Storage\ME Library\IE系統備份'
SHARE_SUB = ['每日備份', '歷史備份_一次性複製']


def ts(t):
    return datetime.datetime.fromtimestamp(t).strftime('%Y-%m-%d %H:%M:%S')


def integ(p):
    uri = 'file:' + urllib.parse.quote(p.replace('\\', '/')) + '?mode=ro&immutable=1'
    try:
        c = sqlite3.connect(uri, uri=True, timeout=5)
        r = c.execute('PRAGMA integrity_check').fetchall()
        n = c.execute("select count(*) from sqlite_master where type='table'").fetchone()[0]
        c.close()
        return {'integrity': [x[0] for x in r][:5], 'tables': n}
    except Exception as e:
        return {'error': repr(e)}


def scan_dir(d, recursive):
    out = {}
    walker = os.walk(d) if recursive else [(d, [], [f for f in os.listdir(d)])]
    for root, _ds, fs in walker:
        for f in fs:
            if f.lower().endswith('.db'):
                p = os.path.join(root, f)
                st = os.stat(p)
                out.setdefault(root, []).append((st.st_mtime, st.st_size, p))
    return out


def main():
    res = {'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds'), 'folders': [], 'share': {}}
    groups = {}
    groups.update(scan_dir(STATION, True))
    for d in EXTRA:
        if os.path.isdir(d):
            groups.update(scan_dir(d, False))
    allf = []
    for root, items in sorted(groups.items()):
        items.sort()
        m, s, p = items[-1]
        allf.extend(items)
        res['folders'].append({'folder': root, 'count': len(items), 'newest': os.path.basename(p),
                               'newest_mtime': ts(m), 'newest_size': s, 'oldest_mtime': ts(items[0][0])})
    allf.sort()
    checks = {}
    for f in res['folders']:
        p = os.path.join(f['folder'], f['newest'])
        f['check'] = checks.setdefault(p, integ(p))
    res['newest_overall'] = {'path': allf[-1][2], 'mtime': ts(allf[-1][0]), 'size': allf[-1][1]} if allf else None
    live = os.path.join(STATION, 'station.db')
    res['live'] = {'path': live, 'mtime': ts(os.stat(live).st_mtime), 'size': os.stat(live).st_size}
    for sub in SHARE_SUB:
        p = os.path.join(SHARE, sub)
        try:
            ents = [(e.stat().st_mtime, e.stat().st_size, e.name) for e in os.scandir(p) if e.is_file()]
            ents.sort()
            res['share'][sub] = {'reachable': True, 'files': len(ents),
                                 'list': [{'name': n, 'mtime': ts(m), 'size': s} for m, s, n in ents[-40:]]}
        except Exception as e:
            res['share'][sub] = {'reachable': False, 'error': repr(e)}
    json.dump(res, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for f in res['folders']:
        print(f['count'], f['newest_mtime'], f['newest_size'], f['folder'], f['newest'], f['check'])
    print('最新一份', res['newest_overall'])
    print('現用庫', res['live'])
    for k, v in res['share'].items():
        print('共享', k, v.get('reachable'), v.get('files'), v.get('error', ''), [x['name'] + ' ' + x['mtime'] for x in v.get('list', [])[-3:]])


if __name__ == '__main__':
    main()
