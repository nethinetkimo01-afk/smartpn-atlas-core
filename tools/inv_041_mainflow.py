# -*- coding: utf-8 -*-
"""往來 041 第二項第 1~3 點:5140 現用庫唯讀量(immutable 開,不寫 -shm/-wal)。

量:model 筆數與 model_key 空白數、指派筆數、各 model_ie_stage 狀態分佈、model_ie_stage_approved
(表或 view)筆數與定義、送審 / 審核相關 activity_log 筆數。結果印出並寫 json 到 argv[1]。
"""
import json
import sqlite3
import sys
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DB = r'D:\smartpn-station\station.db'


def main():
    c = sqlite3.connect('file:///' + urllib.parse.quote(DB.replace('\\', '/'), safe='/:') + '?mode=ro&immutable=1', uri=True)
    c.row_factory = sqlite3.Row
    out = {}
    objs = {r['name']: (r['type'], r['sql']) for r in c.execute("select name, type, sql from sqlite_master where name not like 'sqlite_%'")}
    out['model_total'] = c.execute('select count(*) from model').fetchone()[0]
    out['model_key_blank'] = c.execute("select count(*) from model where model_key is null or trim(model_key)=''").fetchone()[0]
    out['model_cols'] = [r[1] for r in c.execute('pragma table_info(model)')]
    out['model_sample'] = [dict(r) for r in c.execute('select id, model_key, display_name from model order by id limit 5')]
    for name in ('model_ie_stage_approved', 'model_ie_stage', 'assignment', 'model_assignment', 'header_assignment',
                 'ie_assignment', 'review', 'model_review'):
        if name in objs:
            t, sql = objs[name]
            out[name] = {'type': t, 'rows': c.execute('select count(*) from "%s"' % name).fetchone()[0], 'sql': (sql or '')[:600]}
    out['assign_like'] = {n: c.execute('select count(*) from "%s"' % n).fetchone()[0]
                          for n, (t, _s) in objs.items() if t == 'table' and 'assign' in n}
    if 'model_ie_stage' in objs:
        cols = [r[1] for r in c.execute('pragma table_info(model_ie_stage)')]
        out['model_ie_stage_cols'] = cols
        st = [x for x in cols if x in ('status', 'state', 'review_status')]
        if st:
            out['model_ie_stage_status'] = {str(r[0]): r[1] for r in c.execute('select "%s", count(*) from model_ie_stage group by 1' % st[0])}
    acts = {}
    ac = [r[1] for r in c.execute('pragma table_info(activity_log)')]
    out['activity_log_cols'] = ac
    # 欄名依實得:第 2 欄時間、第 3 欄類別、第 6 欄動作、第 8 欄結果(見 037 第一項讀到的列形)
    tcol, ccol, acol, rcol = ac[1], ac[2], ac[5], ac[7]
    for r in c.execute('select "%s", "%s", "%s", count(*) n, max("%s") last from activity_log group by 1,2,3 order by n desc'
                       % (ccol, acol, rcol, tcol)):
        acts['%s|%s|%s' % (r[0], r[1], r[2])] = [r['n'], r['last']]
    out['activity_log_groups'] = acts
    json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in out.items():
        print(k, json.dumps(v, ensure_ascii=False)[:900])


if __name__ == '__main__':
    main()
