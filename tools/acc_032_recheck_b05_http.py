# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 5 批:HTTP 那一層的量測(Flask test_client,不開瀏覽器、不起服務)。

一趟做完(全部在沙盒:HEAD 的 git archive 樹複本 + station.db 線上複本(sqlite backup API)+ 沙盒內自建帳號):
  造母體:5140 複本 ie_review 0 列、通過帳 0 列(2026-10-25 實得)⇒ 走產品自己的 API 造:
    A  :分派 → editor 送審 → manager 通過(=【現在還是通過版】)
    W  :另一顆 分派 → 送審 → 通過 → 反審核(=【已經不是通過版】)
    X  :第三顆 通過(給 8-4-8-c-2 M1 / M5 按兩次)
    盲區:第四顆的 header 走 header 路送審 → 通過(model_stage_id 空)
  量:8-4-8-b-2 K0/K1/K2/K5/K6/K7/K8、8-4-8-c-1 ③④、8-4-8-c-2 M0~M5/M8、8-4-11 K0~K9、8-4-12【二】API 兩層、
      8-4-14-a V8~V10、8-4-15 ③ / L5~L8、8-4-16 ㈡㈢ / M5~M8、8-4-17 ①~③ / N5~N7 / N5b / N6b / N9、8-4-18【二】/ P5 / P6 / P8

紅向:--patch Bxx(8-4-8-b-3 R01~R04)/ Cxx(8-4-8-c-3 R01~R04)⇒ 樹複本另拷一份、只改那一處(assert 真的改到),同一趟量表重跑。

用法:python tools/acc_032_recheck_b05_http.py --out <json> [--patch BR01|...|CR04]
5140 本體、產品樹、DC 的 3_過程 一律不寫;收尾回頭實查真庫 sha256 沒變。
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tokenize

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
LIVE = r'D:\smartpn-station\station.db'
PW = 'b05-http-2026'
USERS = {'admin': ('b05_admin', 'admin'), 'manager': ('b05_manager', 'manager'),
         'editor': ('b05_editor', 'data_entry'), 'viewer': ('b05_viewer', 'read_only')}
ROLES = ('editor', 'manager', 'admin', 'viewer')
EOLR = 120
FAKE = 999999

# (檔, 原句, 改成) —— 8-4-8-b-3 / 8-4-8-c-3 各四案,逐字照那一行
PATCH = {
    'BR01': ('flask_backend/database.py', "            r['approval_void'] = void\n", "            r['approval_void'] = False\n"),
    'BR02': ('flask_backend/database.py', "            r['approval_void'] = void\n", "            r['approval_void'] = True\n"),
    'BR03': ('review_queue.html', "<span class=\"st st-${r.status}${r.approval_void?' st-approved-void':''}\">",
             "<span class=\"st st-${r.status}\">"),
    'BR04': ('flask_backend/database.py', "        new_id = cur.lastrowid\n",
             "        new_id = cur.lastrowid\n        conn.execute(\"UPDATE ie_review SET status='unapproved' WHERE id=?\", (review_id,))\n"),
    'CR01': ('flask_backend/database.py', "    if void:\n        # ★`conflict`", "    if False:\n        # ★`conflict`"),
    'CR02': ('flask_backend/database.py', "    if void:\n        # ★`conflict`", "    if True:\n        # ★`conflict`"),
    'CR03': ('review_queue.html', "(CAN_AUDIT_C1032() && r.status==='approved' && !r.approval_void)",
             "(CAN_AUDIT_C1032() && r.status==='approved')"),
    'CR04': ('flask_backend/database.py',
             "    if void:\n        # ★`conflict`",
             "    if void:\n        _rc = get_conn(); _rc.execute(\"INSERT INTO ie_review (header_id, stage_id, stage_name, status, submitted_by, submitted_at, reviewed_by, reviewed_at)"
             " VALUES (?,?,?,'unapproved',?,?,?,datetime('now'))\", (row['header_id'], row['stage_id'], row['stage_name'], row['submitted_by'], row['submitted_at'], reviewer or '')); _rc.commit(); _rc.close()\n"
             "        # ★`conflict`"),
}


def head():
    return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def tree():
    t = os.path.join(BOX, 'b05_tree_' + head())
    if not os.path.isfile(os.path.join(t, 'flask_backend', 'app.py')):
        tar = os.path.join(BOX, 'b05_tree.tar')
        r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT)
        if r.returncode != 0:
            raise SystemExit('git archive 失敗')
        os.makedirs(t, exist_ok=True)
        with tarfile.open(tar) as tf:
            tf.extractall(t)
        os.remove(tar)
    return t


def red_tree(case):
    base = tree()
    n = 1
    while os.path.exists(os.path.join(BOX, 'b05_red_%s_%d' % (case, n))):      # 舊的不刪(唯讀檔刪不掉),另開一份
        n += 1
    t = os.path.join(BOX, 'b05_red_%s_%d' % (case, n))
    shutil.copytree(base, t)
    rel, a, b = PATCH[case]
    p = os.path.join(t, rel)
    src = io.open(p, encoding='utf-8', newline='').read()
    if '\r\n' in src:                       # 跟著檔的換行
        a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
    n = src.count(a)
    assert n == 1, '%s:原句在 %s 命中 %d 處(要恰好 1)' % (case, rel, n)
    new = src.replace(a, b)
    assert new != src
    io.open(p, 'w', encoding='utf-8', newline='').write(new)
    assert sha(p) != sha(os.path.join(base, rel))
    return t


# ───────────── 碼層:活碼口徑(tokenize 遮 COMMENT / STRING 的字元,不遮整行)─────────────
def mask_code(src, strings=True):
    lines = src.split('\n')
    offs, o = [], 0
    for ln in lines:
        offs.append(o)
        o += len(ln) + 1
    b = list(src)
    kinds = (tokenize.COMMENT, tokenize.STRING) if strings else (tokenize.COMMENT,)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type in kinds:
                (r1, c1), (r2, c2) = tok.start, tok.end
                for k in range(offs[r1 - 1] + c1, offs[r2 - 1] + c2):
                    if k < len(b) and b[k] not in '\r\n':
                        b[k] = ' '
    except Exception:
        pass
    return ''.join(b)


def mask_whole_line(src):
    """對照組口徑:整行有 # 或字串就整行遮掉。"""
    out = []
    for ln in src.split('\n'):
        out.append('' if ('#' in ln or "'" in ln or '"' in ln) else ln)
    return '\n'.join(out)


ROUTE_RE = re.compile(r"""^@app\.route\((['"])(?P<path>[^'"]+)\1(?:\s*,\s*methods\s*=\s*\[(?P<m>[^\]]*)\])?""")


def routes(src):
    """逐支 @app.route:[{path, methods, def, start, end(行號,1 起), lines}]。"""
    L = src.split('\n')
    out = []
    i = 0
    while i < len(L):
        m = ROUTE_RE.match(L[i])
        if not m:
            i += 1
            continue
        decs = []
        while i < len(L) and L[i].startswith('@'):
            mm = ROUTE_RE.match(L[i])
            if mm:
                ms = [x.strip().strip('\'"') for x in (mm.group('m') or "'GET'").split(',') if x.strip()]
                decs.append((mm.group('path'), ms))
            i += 1
        if i >= len(L) or not L[i].startswith('def '):
            continue
        name = re.match(r'def\s+(\w+)', L[i]).group(1)
        st = i
        j = i + 1
        while j < len(L) and not (L[j] and not L[j][0].isspace() and not L[j].startswith('#')):
            j += 1
        for path, ms in decs:
            out.append({'path': path, 'methods': ms, 'def': name, 'start': st + 1, 'end': j})
        i = j
    return out


def gate_cells(src, call):
    """本體(活碼)真的叫得到 call 的 route,切到 (path, method);R1 / R2 走不到的列進盲區。"""
    live = mask_code(src).split('\n')
    raw = src.split('\n')
    cells, blind = [], []
    for r in routes(src):
        body = list(range(r['start'], r['end']))            # 0 起的行索引(def 那一行 +1 起)
        hits = [k for k in body if call in live[k]]
        if not hits:
            continue
        reach = set()
        for k in hits:
            ind = len(live[k]) - len(live[k].lstrip())
            only, excl = None, set()
            for p in range(k - 1, r['start'] - 1, -1):
                mm = re.match(r"(\s*)if request\.method\s*==\s*['\"](\w+)['\"]\s*:", raw[p])
                if not mm:
                    continue
                pind = len(mm.group(1))
                if pind < ind and only is None:
                    blk = [q for q in range(p + 1, k + 1) if live[q].strip()]
                    if all((len(live[q]) - len(live[q].lstrip())) > pind for q in blk):
                        only = mm.group(2)
                elif pind == ind:
                    q = p + 1
                    ret = False
                    while q < k and (not live[q].strip() or (len(live[q]) - len(live[q].lstrip())) > pind):
                        if re.match(r'\s*return\b', live[q]) and (len(live[q]) - len(live[q].lstrip())) == pind + 4:
                            ret = True
                        q += 1
                    if ret:
                        excl.add(mm.group(2))
            for mth in r['methods']:
                if (only is None or mth == only) and mth not in excl:
                    reach.add(mth)
        for mth in r['methods']:
            (cells if mth in reach else blind).append({'path': r['path'], 'method': mth, 'def': r['def'], 'lines': [h + 1 for h in hits]})
    return cells, blind


def fill(path, ids=None):
    ids = ids or {}

    def rep(m):
        return str(ids.get(m.group(1), FAKE))
    return re.sub(r'<(?:int:)?(\w+)>', rep, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--patch')
    a = ap.parse_args()
    live_sha0 = sha(LIVE)
    root = red_tree(a.patch) if a.patch else tree()
    tag = a.patch or 'main'
    sbx = os.path.join(BOX, 'b05_http_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(sbx + ext):
            os.remove(sbx + ext)
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(sbx)
    s0.backup(d0)
    d0.close()
    s0.close()
    os.environ.update({'ATLAS_DB': sbx, 'SKIP_SCHEMA_GUARD': '1',
                       'ATLAS_BACKUP_DIR': os.path.join(BOX, 'b05_http_bk'), 'ATLAS_BACKUP_SHARE': os.path.join(BOX, 'b05_http_share')})
    os.environ.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    for d in ('b05_http_bk', 'b05_http_share'):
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
    for role, (u, r) in USERS.items():
        x = db.create_user(u, u, r, PW)
        assert x.get('ok'), x
    from app import app
    app.config['TESTING'] = True
    out = {'head': head(), 'tree': root, 'patch': a.patch, 'sandbox': sbx, 'steps': [], 'm': {}}

    def q(sql, *args):
        cc = sqlite3.connect(sbx)
        cc.row_factory = sqlite3.Row
        try:
            return [dict(x) for x in cc.execute(sql, args)]
        finally:
            cc.close()

    def tables():
        return [r['name'] for r in q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    def snap(names=None):
        """逐表:列數 + 全表內容 sha256(逐列逐格)。"""
        s = {}
        cc = sqlite3.connect(sbx)
        try:
            for t in names or tables():
                rows = cc.execute('SELECT * FROM "%s"' % t).fetchall()
                s[t] = (len(rows), hashlib.sha256(repr(sorted(map(repr, rows))).encode('utf-8')).hexdigest()[:16])
        finally:
            cc.close()
        return s

    def snapdiff(s1, s2):
        return sorted(t for t in set(s1) | set(s2) if s1.get(t) != s2.get(t))

    uid = {role: q('SELECT id FROM sys_users WHERE username=?', u)[0]['id'] for role, (u, r) in USERS.items()}
    cli = {}
    for role, (u, r) in USERS.items():
        cl = app.test_client()
        rr = cl.post('/api/login', json={'username': u, 'password': PW})
        assert rr.status_code == 200 and (rr.get_json() or {}).get('ok'), (role, rr.status_code)
        cli[role] = cl

    def call(role, method, url, body=None, log=True):
        fn = getattr(cli[role], method.lower())
        rr = fn(url, json=body) if body is not None else fn(url)
        try:
            j = rr.get_json()
        except Exception:
            j = None
        if log:
            out['steps'].append({'who': role, 'call': '%s %s' % (method.upper(), url), 'body': body, 'http': rr.status_code,
                                 'resp': (json.dumps(j, ensure_ascii=False)[:300] if j is not None else rr.get_data(as_text=True)[:200])})
        return rr.status_code, (j if isinstance(j, dict) else {'_raw': j})

    # ── 候選 Model:有版本、有 header、有工序列 ──
    cands = q("SELECT m.id AS mid, (SELECT MIN(s.id) FROM model_ie_stage s WHERE s.model_id=m.id) AS sid,"
              " (SELECT MIN(a.header_id) FROM ob_articles a WHERE a.model_id=m.id) AS hid"
              " FROM model m WHERE EXISTS(SELECT 1 FROM model_ie_stage s WHERE s.model_id=m.id)"
              " AND EXISTS(SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND a.header_id IS NOT NULL"
              "            AND TRIM(COALESCE(a.art,''))<>'')"
              " ORDER BY m.id")[:10]
    # 指派前置條件要 model_key 非空;5140 複本 96 個 Model 的 model_key 全是 ''(2026-10-25 實得)⇒ 只在沙盒複本補
    cc = sqlite3.connect(sbx)
    for cnd in cands:
        cc.execute("UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", ('B05_M%d' % cnd['mid'], cnd['mid']))
    cc.commit()
    cc.close()
    out['沙盒補 model_key 的 Model'] = [cnd['mid'] for cnd in cands]
    assert len(cands) >= 5, '母體不成立:有版本又有 header 的 Model 只有 %d 個' % len(cands)

    def approve_flow(mid, sid):
        call('manager', 'post', '/api/model/%d/assign' % mid, {'user_id': uid['editor']})
        st, j = call('editor', 'post', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
        rid = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending' ORDER BY id DESC", sid)
        if not rid:
            return None, 'submit 沒建出 pending:%s %s' % (st, j)
        rid = rid[0]['id']
        st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {})
        if j.get('need_lock_confirm') or j.get('need_confirm'):
            st, j = call('manager', 'post', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
        ok = bool(q('SELECT 1 FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', mid, sid))
        return rid, ('ok' if ok else '通過帳沒有那一列:%s %s' % (st, j))

    pool = list(cands)
    picked = []
    for cnd in pool:
        rid, why = approve_flow(cnd['mid'], cnd['sid'])
        if why == 'ok':
            picked.append(dict(cnd, rid=rid))
        else:
            out.setdefault('造母體試過不成的', []).append({'mid': cnd['mid'], 'why': why})
        if len(picked) == 3:
            break
    assert len(picked) == 3, '母體不成立:通過得了的 Model 不到 3 個(%s)' % out.get('造母體試過不成的')
    A, W, X = picked
    used = {p['mid'] for p in picked}
    # W:反審核(8-4-8-b-2 K6 量這一按)
    keys = ['id', 'status', 'reviewed_by', 'reviewed_at', 'stage_name']
    rb = q('SELECT * FROM ie_review ORDER BY id')
    st, j = call('manager', 'post', '/api/ie/review/%d/unapprove' % W['rid'], {})
    ra = q('SELECT * FROM ie_review ORDER BY id')
    bmap = {r['id']: r for r in rb}
    out['m']['W 反審核'] = {'http': st, 'resp': j}
    out['K6'] = {'前列數': len(rb), '後列數': len(ra), '被改的列': [r['id'] for r in ra if r['id'] in bmap and r != bmap[r['id']]],
                 '多出來的列 status': [r['status'] for r in ra if r['id'] not in bmap],
                 'W 那一列 前': {k: bmap.get(W['rid'], {}).get(k) for k in keys},
                 'W 那一列 後': {k: ([r for r in ra if r['id'] == W['rid']] or [{}])[0].get(k) for k in keys}}
    # 盲區:第四顆的 header 走 header 路送審 → 通過
    blind_rid = None
    for cnd in pool:
        if cnd['mid'] in used:
            continue
        H = cnd['hid']
        call('manager', 'post', '/api/ie/%d/assign' % H, {'user_id': uid['editor']})
        call('editor', 'post', '/api/ie/review/submit', {'header_id': H, 'stage_id': None})
        ph = q("SELECT id FROM ie_review WHERE header_id=? AND status='pending' AND model_stage_id IS NULL", H)
        if ph:
            blind_rid = ph[0]['id']
            st, j = call('manager', 'post', '/api/ie/review/%d/approve' % blind_rid, {})
            if j.get('need_lock_confirm') or j.get('need_confirm'):
                call('manager', 'post', '/api/ie/review/%d/approve' % blind_rid, {'confirm': True, 'confirm_other': True})
            used.add(cnd['mid'])
            out['m']['盲區'] = {'model': cnd['mid'], 'header': H, 'review_id': blind_rid,
                              'status': q('SELECT status FROM ie_review WHERE id=?', blind_rid)[0]['status'],
                              'header 掛得到 Model': bool(q('SELECT 1 FROM ob_articles WHERE header_id=? AND model_id IS NOT NULL', H))}
            break
    out['m'].update({'A(現在還是通過版)': {k: A[k] for k in ('mid', 'sid', 'rid', 'hid')},
                     'W(已經不是)': {k: W[k] for k in ('mid', 'sid', 'rid', 'hid')},
                     'X(按兩次)': {k: X[k] for k in ('mid', 'sid', 'rid', 'hid')}})

    # ── 8-4-8-b-2(審核記錄那一份)──
    def hist():
        st, j = call('manager', 'get', '/api/ie/review/history', log=False)
        return {r['id']: r for r in (j.get('reviews') or [])}
    h = hist()
    out['8-4-8-b-2'] = {
        'K0': {'approved 且掛得到版本': sum(1 for r in h.values() if r.get('status') == 'approved' and r.get('model_stage_id') is not None),
               '現在還是': [i for i, r in h.items() if r.get('status') == 'approved' and r.get('model_stage_id') is not None and r.get('approval_void') is False],
               '已經不是': [i for i, r in h.items() if r.get('status') == 'approved' and r.get('approval_void') is True]},
        'K1': h.get(A['rid'], {}).get('approval_void'),
        'K2': h.get(W['rid'], {}).get('approval_void'),
        'K5 W 那一列 status(按後)': h.get(W['rid'], {}).get('status'),
        'K7': {'True': sum(1 for r in h.values() if r.get('approval_void') is True), 'False': sum(1 for r in h.values() if r.get('approval_void') is False)},
        'K8': {'列數': sum(1 for r in h.values() if r.get('status') == 'approved' and r.get('model_stage_id') is None),
               'approval_void': [r.get('approval_void') for r in h.values() if r.get('status') == 'approved' and r.get('model_stage_id') is None]},
        '全部列數': len(h)}

    # ── 8-4-8-c-2 M0~M5 / 8-4-8-c-1 ③ ──
    M = {}
    M['M0'] = out['8-4-8-b-2']['K0']
    r0, a0 = q('SELECT * FROM ie_review ORDER BY id'), q('SELECT * FROM model_ie_stage_approved ORDER BY rowid')
    st, j = call('manager', 'post', '/api/ie/review/%d/unapprove' % W['rid'], {})
    r1, a1 = q('SELECT * FROM ie_review ORDER BY id'), q('SELECT * FROM model_ie_stage_approved ORDER BY rowid')
    M['M2'] = {'http': st, 'ok': j.get('ok'), 'conflict': j.get('conflict'), 'error': j.get('error')}
    M['M3'] = {'前': len(r0), '後': len(r1), '逐格相同': r0 == r1}
    M['M4'] = {'前': len(a0), '後': len(a1), '逐列相同': a0 == a1}
    r2 = q('SELECT * FROM ie_review ORDER BY id')
    st1, j1 = call('manager', 'post', '/api/ie/review/%d/unapprove' % X['rid'], {})
    r3 = q('SELECT * FROM ie_review ORDER BY id')
    st2, j2 = call('manager', 'post', '/api/ie/review/%d/unapprove' % X['rid'], {})
    r4 = q('SELECT * FROM ie_review ORDER BY id')
    M['M1'] = {'http': st1, 'ok': j1.get('ok'), 'unlocked': j1.get('unlocked'), '新增列': len(r3) - len(r2)}
    M['M5'] = {'第一次': st1, '第二次': st2, '第二次 ok': j2.get('ok'), '第二次新增列': len(r4) - len(r3),
               '第二次被改的列': [x['id'] for x in r4 if x['id'] in {y['id']: 1 for y in r3} and x != {y['id']: y for y in r3}[x['id']]]}
    hb = hist()
    M['M8'] = {'盲區列數': sum(1 for r in hb.values() if r.get('status') == 'approved' and r.get('model_stage_id') is None),
               'approval_void': [r.get('approval_void') for r in hb.values() if r.get('status') == 'approved' and r.get('model_stage_id') is None]}
    out['8-4-8-c-2'] = M

    # 之後幾段的 id:A(通過版,鎖著)、W(曾通過)、X(已反審核)
    src_app = io.open(os.path.join(root, 'flask_backend', 'app.py'), encoding='utf-8', newline='').read().replace('\r\n', '\n')

    # ── 8-4-11 K0~K9(_require_ie_editor 那一族;一律打不存在的 model_id)──
    cells, blind = gate_cells(src_app, '_require_ie_editor(')
    s_before = snap()
    K = {'cells': cells, 'blind': blind, 'per': {}}
    for cl in cells:
        url = fill(cl['path'])
        body = {'cell_id': FAKE} if cl['path'] == '/api/ie/cell/save' else {}
        row = {}
        for role in ROLES:
            if cl['method'] == 'GET':
                stt, jj = call(role, 'get', url, log=False)
            else:
                stt, jj = call(role, cl['method'].lower(), url, body, log=False)
            row[role] = {'http': stt, 'error': jj.get('error')}
        K['per']['%s %s' % (cl['method'], cl['path'])] = row
    # K6:editor 打分派給他的那一顆(A 已通過鎖著 ⇒ 用 X:已反審核、分派仍在)⇒ 不是角色閘
    st6, j6 = call('editor', 'put', '/api/model/%d/ie_row' % X['mid'], {})
    K['K6'] = {'model': X['mid'], '分派在': bool(q('SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', uid['editor'], X['mid'])),
               'http': st6, 'error': j6.get('error')}
    st7, j7 = call('editor', 'get', '/api/model/%d/ie_import_sources' % X['mid'])
    K['K7'] = {'http': st7}
    s_after = snap()
    K['K8 異動的表'] = snapdiff(s_before, s_after)
    k9 = {}
    for t in tables():
        cols = [r['name'] for r in q('PRAGMA table_info("%s")' % t)]
        if 'model_id' in cols:
            n = q('SELECT COUNT(*) n FROM "%s" WHERE model_id=?' % t, FAKE)[0]['n']
            if n:
                k9[t] = n
    K['K9 model_id=999999 的列'] = k9
    out['8-4-11'] = K

    # ── 8-4-14-a V8~V10(真 review_id)──
    pend_rid = None
    for cnd in pool:
        if cnd['mid'] in used:
            continue
        call('manager', 'post', '/api/model/%d/assign' % cnd['mid'], {'user_id': uid['editor']})
        call('editor', 'post', '/api/model/%d/review/submit' % cnd['mid'], {'stage_id': cnd['sid'], 'eolr': EOLR})
        pr = q("SELECT id FROM ie_review WHERE model_stage_id=? AND status='pending'", cnd['sid'])
        if pr:
            pend_rid = pr[0]['id']
            used.add(cnd['mid'])
            out['m']['P(送審中)'] = {'mid': cnd['mid'], 'sid': cnd['sid'], 'rid': pend_rid}
            break
    rv0 = q('SELECT * FROM ie_review ORDER BY id')
    V = {}
    V['V8 GET queue'] = call('viewer', 'get', '/api/ie/review/queue')[0]
    V['V8 approve'] = call('viewer', 'post', '/api/ie/review/%d/approve' % pend_rid, {})[0] if pend_rid else None
    V['V8 reject'] = call('viewer', 'post', '/api/ie/review/%d/reject' % pend_rid, {'reason': 'B05'})[0] if pend_rid else None
    V['V8 unapprove'] = call('viewer', 'post', '/api/ie/review/%d/unapprove' % A['rid'], {})[0]
    V['V8 用的 review_id'] = {'approve / reject(pending)': pend_rid, 'unapprove(approved)': A['rid']}
    V['V9 manager GET queue'] = call('manager', 'get', '/api/ie/review/queue')[0]
    V['V10 ie_review 逐格相同'] = rv0 == q('SELECT * FROM ie_review ORDER BY id')
    out['8-4-14-a'] = V

    # ── 8-4-15 ③ / L5~L8(鎖定 / 解鎖四格)──
    ie_s = q('SELECT id, header_id FROM ie_stage ORDER BY id LIMIT 1')[0]
    lk_tables = ['ie_stage', 'model_ie_stage', 'lock_history', 'model_ie_stage_approved']
    sL0 = snap(lk_tables)
    real = {'model_id': A['mid'], 'header_id': ie_s['header_id'], 'stage_id': ie_s['id']}
    four = [('POST', '/api/model/<int:model_id>/lock'), ('DELETE', '/api/model/<int:model_id>/lock'),
            ('POST', '/api/ie/stages/<int:header_id>/<int:stage_id>/approve'), ('POST', '/api/ie/stages/<int:header_id>/unlock')]
    L = {'真 id': real, 'admin': {}, 'manager(假 id)': {}, 'editor': {}, 'viewer': {}}
    for mth, path in four:
        k = '%s %s' % (mth, path)
        L['admin'][k] = call('admin', mth.lower(), fill(path, real), {})[0]
        L['editor'][k] = call('editor', mth.lower(), fill(path, real), {})[0]
        L['viewer'][k] = call('viewer', mth.lower(), fill(path, real), {})[0]
    L['admin GET lock(真 id)'] = call('admin', 'get', fill('/api/model/<int:model_id>/lock', real))[0]
    sL1 = snap(lk_tables)
    for mth, path in four:
        L['manager(假 id)']['%s %s' % (mth, path)] = call('manager', mth.lower(), fill(path), {})[0]
    sL2 = snap(lk_tables)
    L['L8 異動的表(admin/editor/viewer 那幾趟)'] = snapdiff(sL0, sL1)
    L['L8 異動的表(manager 假 id 那一趟)'] = snapdiff(sL1, sL2)
    out['8-4-15'] = L

    # ── 8-4-16(送審 / 撤回四格;admin 真 id、對照組假 id)──
    sub4 = [('POST', '/api/model/<int:model_id>/review/submit'), ('POST', '/api/model/<int:model_id>/review/withdraw'),
            ('POST', '/api/ie/review/submit'), ('POST', '/api/ie/review/withdraw')]
    fam = ['ie_review', 'ie_review_cell_diff', 'model_ie_stage_approved']
    S0 = snap(fam)
    G = {'admin(真 id)': {}, 'editor(假 id)': {}, 'manager': {}, 'viewer': {}}
    realS = {'model_id': X['mid']}
    for mth, path in sub4:
        k = '%s %s' % (mth, path)
        bodyR = {'stage_id': X['sid'], 'eolr': EOLR} if 'model' in path else {'header_id': X['hid'], 'stage_id': None}
        bodyF = {'stage_id': FAKE, 'eolr': EOLR} if 'model' in path else {'header_id': FAKE, 'stage_id': FAKE}
        stx, jx = call('admin', 'post', fill(path, realS), bodyR)
        G['admin(真 id)'][k] = {'http': stx, 'error': jx.get('error')}
        stx, jx = call('manager', 'post', fill(path, realS), bodyR)
        G['manager'][k] = {'http': stx, 'error': jx.get('error')}
        stx, jx = call('viewer', 'post', fill(path, realS), bodyR)
        G['viewer'][k] = {'http': stx, 'error': jx.get('error')}
        stx, jx = call('editor', 'post', fill(path), bodyF)
        G['editor(假 id)'][k] = {'http': stx, 'error': jx.get('error')}
    G['admin GET review(真 id)'] = call('admin', 'get', '/api/model/%d/review' % X['mid'])[0]
    G['M8 異動的表'] = snapdiff(S0, snap(fam))
    st_, j_ = call('admin', 'put', '/api/model/%d/ie_row' % X['mid'], {'eolr': EOLR, 'stage_id': X['sid'], 'zone': 'Z', 'seq': 1})
    G['㈡ admin PUT ie_row'] = {'http': st_, 'error': j_.get('error')}
    st_, j_ = call('admin', 'post', '/api/ie/stages/%d/%d/delete' % (ie_s['header_id'], ie_s['id']), {})
    G['㈢ admin POST stages delete(真 id)'] = {'http': st_, 'error': j_.get('error')}
    out['8-4-16'] = G

    # ── 8-4-17(刪版;一律 999999)──
    allt = tables()
    D0 = snap(allt)
    N = {}
    for role in ROLES:
        stx, jx = call(role, 'post', '/api/ie/stages/%d/%d/delete' % (FAKE, FAKE), {})
        N['舊路 %s' % role] = {'http': stx, 'error': jx.get('error')}
        stx, jx = call(role, 'delete', '/api/model/%d/ie_stages/%d' % (FAKE, FAKE))
        N['活路 %s' % role] = {'http': stx, 'error': jx.get('error')}
    D1 = snap(allt)
    N['① 異動的表'] = snapdiff(D0, D1)
    N['② GET /api/model/5/ie_stages'] = {role: call(role, 'get', '/api/model/5/ie_stages')[0] for role in ROLES}
    N['N7 GET /api/model/<A>/ie_stages'] = {role: call(role, 'get', '/api/model/%d/ie_stages' % A['mid'])[0] for role in ROLES}
    out['8-4-17'] = N

    # ── 8-4-18【二】(四格 × 四角色,999999)──
    E0 = snap(allt)
    P = {}
    for role in ROLES:
        row = {}
        for i, (mth, path) in enumerate(sub4, 1):
            body = {'stage_id': FAKE, 'eolr': EOLR} if 'model' in path else {'header_id': FAKE, 'stage_id': FAKE}
            stx, jx = call(role, 'post', fill(path), body)
            row['G%d' % i] = stx
            row['G%d 訊息' % i] = jx.get('error')
        P[role] = row
    P['異動的表(只包 999999 那 16 發)'] = snapdiff(E0, snap(allt))
    E1 = snap(allt)
    P['GET /api/model/5/review'] = {role: call(role, 'get', '/api/model/5/review')[0] for role in ROLES}
    P['GET 那 4 發 異動的表(另記)'] = snapdiff(E1, snap(allt))
    out['8-4-18'] = P

    # ── 8-4-12【二】API 兩層(入口那一層在真畫面那一支)──
    T = {}
    s12a = snap(allt)
    # 編輯 IE / 存檔:PUT ie_row;另存:POST ie_stages;送審:review/submit —— manager / admin / viewer 不可(真 id = X)
    for role in ('manager', 'admin', 'viewer'):
        T['%s 編輯 IE(PUT ie_row)' % role] = call(role, 'put', '/api/model/%d/ie_row' % X['mid'], {'eolr': EOLR, 'stage_id': X['sid'], 'zone': 'Z', 'seq': 1, 'note': 'B05'})[0]
        T['%s 另存(POST ie_stages)' % role] = call(role, 'post', '/api/model/%d/ie_stages' % X['mid'], {'stage_name': 'B05', 'source_stage_id': X['sid']})[0]
        T['%s 送審(review/submit)' % role] = call(role, 'post', '/api/model/%d/review/submit' % X['mid'], {'stage_id': X['sid'], 'eolr': EOLR})[0]
    # 審核 / 駁回 / 通過 / 鎖定 / 反審核 —— editor / admin / viewer 不可
    for role in ('editor', 'admin', 'viewer'):
        T['%s 通過' % role] = call(role, 'post', '/api/ie/review/%d/approve' % pend_rid, {})[0] if pend_rid else None
        T['%s 駁回' % role] = call(role, 'post', '/api/ie/review/%d/reject' % pend_rid, {'reason': 'B05'})[0] if pend_rid else None
        T['%s 反審核' % role] = call(role, 'post', '/api/ie/review/%d/unapprove' % A['rid'], {})[0]
        T['%s 鎖定' % role] = call(role, 'post', '/api/model/%d/lock' % X['mid'], {})[0]
    # 系統維運(帳號)—— editor / manager / viewer 不可
    for role in ('editor', 'manager', 'viewer'):
        T['%s 帳號(POST /api/users)' % role] = call(role, 'post', '/api/users', {'username': 'b05x_' + role, 'display_name': 'x', 'role': 'read_only', 'password': 'b05-x-2026'})[0]
    T['不可那幾格打完 異動的表'] = snapdiff(s12a, snap(allt))
    # 可 的錨(同一輪):editor 另存 / manager 駁回 / admin 建帳號
    T['錨 editor 另存'] = call('editor', 'post', '/api/model/%d/ie_stages' % X['mid'], {'stage_name': 'B05錨', 'source_stage_id': X['sid']})[0]
    T['錨 manager 駁回'] = call('manager', 'post', '/api/ie/review/%d/reject' % pend_rid, {'reason': 'B05 錨'})[0] if pend_rid else None
    st_, j_ = call('admin', 'post', '/api/users', {'username': 'b05x_admin_anchor', 'display_name': 'x', 'role': 'manager', 'password': 'b05-x-2026'})
    T['錨 admin 建帳號(建 manager;帳號管理條 1:admin 只建 manager / agent)'] = {'http': st_, 'error': j_.get('error')}
    T['manager 建帳號那一發的回話'] = [s for s in out['steps'] if s['who'] == 'manager' and s['call'] == 'POST /api/users']
    out['8-4-12 二'] = T

    out['真庫 sha256 不變'] = sha(LIVE) == live_sha0
    io.open(a.out, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % a.out)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except AssertionError as e:
        print('BAD(母體或前提不成立):%s' % e)
        sys.exit(3)
