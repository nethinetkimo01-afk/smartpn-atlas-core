# -*- coding: utf-8 -*-
"""第 19 批第 181 條(§9-4-a ①)與第 187 條(§11-d ①~⑥)的沙盒庫量表(一趟一個變體,子行程起,換 import 不互相污染)。

量法逐字照「查 · 已實作退回」第 6 批 tools\\acc_032_recheck_b06_http.py 的 9-4-a / 11-d 兩段(一字不改的判法,只搬出來單獨跑):
  · HEAD 的 git archive 樹複本(D:\\smartpn-station\\沙盒\\redrun\\b19\\tree_<變體>)+ station.db 線上複本(sqlite backup API,唯讀開真庫)
  · 9-4-a:逐型打 model_review_precheck(),比【清掉那一格之後多出來的缺】(站上很多道本來就沒填完)
  · 11-d:manager 打 /api/ie/list_all 比 ob_header.eolr;沙盒跑一次 backfill_ie_version 再量 ②③④⑤;清空 ie_version 再比 ⑥
變體 = 在樹複本上逐字替換一處(PATCH,原句必須恰好 1 處),或在庫複本上掛一個 trigger(DBX)。
用法:python tools\\redrun_b19_db.py --var base|<PATCH 名>|<DBX 名> --out <json>
真庫只讀;收尾回頭量真庫 sha256 沒變。沙盒帳號密碼每趟隨機、不落檔。
"""
import argparse
import hashlib
import io
import json
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tarfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun', 'b19')
LIVE = r'D:\smartpn-station\station.db'
DBF = 'flask_backend/database.py'
PATCH = {
    # 181 ① B 裁斷橫向把【層數】從必填拿掉
    'p_nolayers': (DBF, "    CUT4 = (('layers_per_cut', '層數'), ('qty_per_pair', '片數'),\n", "    CUT4 = (('qty_per_pair', '片數'),\n"),
    # 181 ① 擋的訊息不指名那一欄的欄名
    'p_nolabel': (DBF, "                            'label': '／'.join(lab for _, lab in lack),\n", "                            'label': '有欄位未填',\n"),
    # 181 ① A / C / D 抽掉正常時間不擋
    'p_acd': (DBF, "            need = [('normal_time', '正常時間')]\n", "            need = []\n"),
    # 181 ② 反面:水蜘蛛整列全空被擋
    'p_spider': (DBF, "        if z == WATER_SPIDER:\n            continue ",
                 "        if z == WATER_SPIDER:\n            missing.append({'segment': seg, 'zone': z, 'seq': seq, 'field': 'actual_operators', 'label': '實際人數',"
                 " 'fields': ['actual_operators'], 'where': '水蜘蛛'}); seen.add(key)\n            continue "),
    # 181 ② 反面:名稱欄清空被擋
    'p_reqname': (DBF, "        lack = [(k, lab) for k, lab in need if not _filled(k)]\n",
                  "        lack = [(k, lab) for k, lab in need if not _filled(k)] + ([] if _filled('process_name') else [('process_name', '名稱欄')])\n"),
    # 187 ③ 同 display_name 的 N 筆被拆成兩個鞋名(display_name 接上 EOLR)
    'p_split': (DBF, "            disp, nr, reason = info['display_name'], 0, None\n", "            disp, nr, reason = '%s · %s' % (info['display_name'], r[2]), 0, None\n"),
    # 187 ⑤ 拆解回寫到 ob_header.model_name
    'p_writeback': (DBF, "            (r[0], disp, r[1], user, ts, nr, reason))\n        written += 1\n",
                    "            (r[0], disp, r[1], user, ts, nr, reason))\n        conn.execute('UPDATE ob_header SET model_name=? WHERE id=?', (disp, r[0]))\n        written += 1\n"),
}
DBX = {
    # 187 ⑥ 清空 ie_version 之後沒回到原狀(刪 ie_version 時 ob_header 那一列被改一格)
    't_norestore': "CREATE TRIGGER b19_norestore AFTER DELETE ON ie_version BEGIN UPDATE ob_header SET model_name = model_name || ' ' WHERE id = OLD.header_id; END",
}


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def tree(var):
    t = os.path.join(BOX, 'tree_%s' % var)
    if os.path.isdir(t):
        subprocess.run(['cmd', '/c', 'rmdir', '/s', '/q', t], capture_output=True)
    os.makedirs(t)
    tar = t + '.tar'
    r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT, capture_output=True)
    assert r.returncode == 0, r.stderr[-300:]
    with tarfile.open(tar) as tf:
        tf.extractall(t)
    os.remove(tar)
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--var', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    live0 = sha(LIVE)
    os.makedirs(BOX, exist_ok=True)
    root = tree(a.var)
    made = None
    if a.var in PATCH:
        f, old, new = PATCH[a.var]
        p = os.path.join(root, f)
        s = io.open(p, encoding='utf-8', newline='').read()
        crlf = '\r\n' in s
        o2, n2 = (old.replace('\n', '\r\n'), new.replace('\n', '\r\n')) if crlf else (old, new)
        assert s.count(o2) == 1, '破壞造不上去:%s 裡原句命中 %d 處' % (f, s.count(o2))
        s2 = s.replace(o2, n2)
        io.open(p, 'w', encoding='utf-8', newline='').write(s2)
        made = '%s:「%s」→「%s」' % (f, old.strip()[:120], new.strip()[:160])
    sbx = os.path.join(BOX, 'db_%s.db' % a.var)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(BOX, 'bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'share')})
    for d in ('bk', 'share'):
        os.makedirs(os.path.join(BOX, d), exist_ok=True)
    sys.path.insert(0, os.path.join(root, 'flask_backend'))
    sys.path.insert(0, root)
    import database as db
    import migrate
    assert os.path.abspath(db.DB_PATH).lower() == os.path.abspath(sbx).lower(), '沙盒閂沒關上:%s' % db.DB_PATH
    assert os.path.abspath(db.__file__).lower().startswith(os.path.abspath(root).lower()), db.__file__
    db.init_db()
    c = sqlite3.connect(sbx)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()
    if a.var in DBX:
        c = sqlite3.connect(sbx)
        c.execute(DBX[a.var])
        c.commit()
        c.close()
        made = '庫複本:%s' % DBX[a.var]
    pw = secrets.token_urlsafe(12)
    u = 'b19_mgr_' + secrets.token_hex(3)
    x = db.create_user(u, u, 'manager', pw)
    assert x.get('ok'), x
    from app import app
    app.config['TESTING'] = True
    cl = app.test_client()
    rr = cl.post('/api/login', json={'username': u, 'password': pw})
    assert rr.status_code == 200 and (rr.get_json() or {}).get('ok'), rr.status_code

    def q(sql, *args):
        cc = sqlite3.connect(sbx)
        cc.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in cc.execute(sql, args)]
        finally:
            cc.close()

    def xq(sql, *args):
        cc = sqlite3.connect(sbx)
        try:
            cur = cc.execute(sql, args)
            cc.commit()
            return cur.rowcount
        finally:
            cc.close()

    def snap(names):
        s = {}
        cc = sqlite3.connect(sbx)
        try:
            for t in names:
                rows = cc.execute('SELECT * FROM "%s"' % t).fetchall()
                s[t] = (len(rows), hashlib.sha256(repr(sorted(map(repr, rows))).encode('utf-8')).hexdigest()[:16])
        finally:
            cc.close()
        return s

    def snapdiff(s1, s2):
        return sorted(t for t in set(s1) | set(s2) if s1.get(t) != s2.get(t))

    out = {'var': a.var, 'made': made, 'tree': root, 'sandbox': sbx}
    # ═════════ 9-4-a ① ═════════(逐字照 b06_http 那一段)
    P = {}
    cand = q("SELECT model_id FROM model_ie_process WHERE zone='裁斷機' AND model_id IN (SELECT model_id FROM model_ie_process"
             " WHERE normal_time IS NOT NULL AND segment<>'cutting') GROUP BY model_id ORDER BY model_id")
    PRE_M = cand[0]['model_id'] if cand else None
    P['母體:有裁斷機列又有非裁斷段正常時間的 Model'] = PRE_M
    if PRE_M:
        sid = db._model_active_stage(db.get_conn(), PRE_M, None)
        P['stage_id'] = sid
        base = db.model_review_precheck(PRE_M)[0]
        P['基線缺幾格'] = len(base)
        bkey = {(m['segment'], m['zone'], m['seq'], tuple(m['fields'])) for m in base}

        def one(where, sets):
            bk = q('SELECT * FROM model_ie_process WHERE model_id=? AND stage_id=? AND %s' % where, PRE_M, sid)
            bk = [r for r in bk if (r['segment'], r['zone'], r['seq']) not in {(k[0], k[1], k[2]) for k in bkey}]
            if not bk:
                return {'母體': 0}
            r = bk[0]
            xq('UPDATE model_ie_process SET %s WHERE id=?' % sets, r['id'])
            m, w_ = db.model_review_precheck(PRE_M)
            cols_ = re.findall(r'(\w+)\s*=', sets)
            xq('UPDATE model_ie_process SET %s WHERE id=?' % ', '.join('%s=?' % k for k in cols_), *[r[k] for k in cols_], r['id'])
            back = db.model_review_precheck(PRE_M)[0]
            new = [x for x in m if (x['segment'], x['zone'], x['seq'], tuple(x['fields'])) not in bkey]
            return {'列': {'zone': r['zone'], 'seq': r['seq'], 'segment': r['segment']}, '擋': bool(new), 'missing(多出來的)': new[:2],
                    'warnings': w_, '還原後回到基線': len(back) == len(base), '原值': {k: r[k] for k in cols_}}
        for k, lab in (('layers_per_cut', '層數'), ('qty_per_pair', '片數'), ('cut_per_hour', '標準刀數'), ('interlock_cut', '連刀')):
            P['B 裁斷機 抽掉 %s(%s)' % (lab, k)] = one("zone='裁斷機'", '%s=NULL' % k)
        P['其餘結構 抽掉 正常時間'] = one("zone NOT IN ('裁斷機','裁斷手工','水蜘蛛') AND normal_time IS NOT NULL AND segment<>'cutting'", 'normal_time=NULL')
        nseq = q("SELECT COALESCE(MAX(seq),0)+1 n FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='stitching' AND zone='水蜘蛛'", PRE_M, sid)[0]['n']
        xq("INSERT INTO model_ie_process (model_id, eolr, segment, zone, seq, stage_id) VALUES (?,0,'stitching','水蜘蛛',?,?)", PRE_M, nseq, sid)
        m_ws, _ = db.model_review_precheck(PRE_M)
        new_ws = [x for x in m_ws if (x['segment'], x['zone'], x['seq'], tuple(x['fields'])) not in bkey]
        P['水蜘蛛 整列全空'] = {'沙盒補的列': {'zone': '水蜘蛛', 'seq': nseq}, '擋': bool(new_ws), 'missing(多出來的)': new_ws[:2]}
        xq("DELETE FROM model_ie_process WHERE model_id=? AND stage_id=? AND segment='stitching' AND zone='水蜘蛛' AND seq=?", PRE_M, sid, nseq)
        for k, lab in (('process_name', '名稱欄'), ('actual_operators', '實際人數'), ('part_name', '部件名稱'), ('machine', '機器'),
                       ('remark', '備註'), ('post_marking_std', 'post')):
            r1 = one("zone NOT IN ('水蜘蛛') AND %s IS NOT NULL AND TRIM(CAST(%s AS TEXT))<>''" % (k, k), '%s=NULL' % k)
            if r1.get('母體') == 0:
                r1 = one("zone NOT IN ('水蜘蛛') AND segment='stitching'", '%s=NULL' % k)
                r1['註'] = '整版沒有一列這一欄有值,用本來就空的列(= 清空狀態)'
            P['非必填 清空 %s(%s)' % (lab, k)] = r1
        # ④ 對照組:超界那一案(本節逐字:不擋,只警告)—— precheck 的 warnings 是否曾經非空
        P['warnings 全程'] = db.model_review_precheck(PRE_M)[1]
    out['9-4-a'] = P
    # ═════════ 11-d ═════════(逐字照 b06_http 那一段;list_all 用沙盒 manager)
    D = {}
    rr = cl.get('/api/ie/list_all')
    j = rr.get_json() or {}
    recs = j.get('records') or []
    hdr = {r['id']: r for r in q('SELECT id, eolr, model_name FROM ob_header')}
    D['列表 API http / 筆數'] = [rr.status_code, len(recs)]
    D['① EOLR != ob_header.eolr 的列'] = [(r.get('id'), r.get('eolr'), hdr.get(r.get('id'), {}).get('eolr')) for r in recs
                                          if r.get('id') in hdr and r.get('eolr') != hdr[r['id']]['eolr']][:10]
    D['① 有 header 可比的列'] = sum(1 for r in recs if r.get('id') in hdr)
    D['① 鞋名內「(N Prs」與 eolr 欄矛盾的 header'] = [h for h, r in hdr.items()
                                                    if re.search(r'\((\d+)\s*Prs', r['model_name'] or '') and
                                                    int(re.search(r'\((\d+)\s*Prs', r['model_name']).group(1)) != (r['eolr'] or 0)][:30]
    D['ie_version 列數(站複本)'] = q('SELECT COUNT(*) n FROM ie_version')[0]['n']
    D['ob_header 含 Target Output'] = q("SELECT COUNT(*) n FROM ob_header WHERE model_name LIKE '%Target Output%'")[0]['n']
    ob0 = snap(['ob_header'])
    cc = sqlite3.connect(sbx)
    cc.row_factory = sqlite3.Row
    bf = db.backfill_ie_version(cc)
    cc.commit()
    cc.close()
    D['backfill 回傳(unclean 只留 id)'] = dict(bf, unclean=[x['header_id'] for x in bf.get('unclean', [])])
    D['display_name ≠ ob_header 原文 的列'] = q('SELECT COUNT(*) n FROM ie_version v JOIN ob_header h ON h.id=v.header_id WHERE v.display_name <> h.model_name')[0]['n']
    D['② display_name 含 Target Output'] = q("SELECT COUNT(*) n FROM ie_version WHERE display_name LIKE '%Target Output%'")[0]['n']
    D['③ 同 display_name 多筆的組數'] = q('SELECT COUNT(*) n FROM (SELECT display_name FROM ie_version GROUP BY display_name HAVING COUNT(*)>1)')[0]['n']
    D['③ 各組筆數'] = sorted(r['k'] for r in q('SELECT COUNT(*) k FROM ie_version GROUP BY display_name HAVING COUNT(*)>1'))
    D['④ needs_review=1 的 header'] = [r['header_id'] for r in q('SELECT header_id FROM ie_version WHERE needs_review=1')]
    D['⑤ ob_header 前後異動'] = snapdiff(ob0, snap(['ob_header']))
    xq('DELETE FROM ie_version')
    D['⑥ 清空 ie_version 後 ob_header 異動'] = snapdiff(ob0, snap(['ob_header']))
    D['⑥ 清空後 ie_version 列數'] = q('SELECT COUNT(*) n FROM ie_version')[0]['n']
    out['11-d'] = D
    out['真庫 sha256 不變'] = sha(LIVE) == live0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s;真庫不變 %s' % (a.out, out['真庫 sha256 不變']))
    return 0 if out['真庫 sha256 不變'] else 1


if __name__ == '__main__':
    sys.exit(main())
