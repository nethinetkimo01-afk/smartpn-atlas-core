# -*- coding: utf-8 -*-
"""sim_data.py -- 在 5140 常駐站放【模擬資料】讓 Jim 驗總表頁簽(2026-10-08 例外許可;驗完要清)。

  python tools\\sim_data.py seed     放模擬資料:走真的流程(分派 → 送審 → 核准),並把「庫裡多了什麼、改了什麼」逐表逐列記進 manifest.json,
                                    再產出 模擬資料清單.md
  python tools\\sim_data.py clean    照 manifest 清乾淨:新增的列刪掉、被改的格改回原值、被刪的列放回(用 rowid 對,不用猜)
  python tools\\sim_data.py status   看目前庫裡跟 manifest 還差多少(清完應為 0)

★放之前先備份(tools\\sim_backup.py,備份在 D:\\smartpn-station\\backup\\模擬資料前_20261008\\ 與共享)。
★不碰 GD-M1、不連 129;日誌類表(activity_log / error_log / system_log)與帳號表不納入逐列清除(日誌會自己過期)。
"""
import base64
import http.cookiejar
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = os.environ.get('SIM_BASE', 'http://127.0.0.1:5140')          # 環境變數只給演練用(先在複本上預演一遍放與清);正式跑不設
DB = os.environ.get('SIM_DB', r'D:\smartpn-station\station.db')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _live_guard import guard      # 放模擬資料 = 寫入:活的 5140 一律拒跑(要演練請設 SIM_BASE/SIM_DB 指向複本)
guard(BASE, DB, writes=True)
OUTDIR = os.environ.get('SIM_OUTDIR', r'D:\smartpn-datacenter\DC\5_產出\更新包\模擬資料_20261008')
MANIFEST = os.path.join(OUTDIR, 'manifest.json')
LIST_MD = os.path.join(OUTDIR, '模擬資料清單.md')
EXCLUDE = {'activity_log', 'error_log', 'system_log', 'sys_users', 'schema_migrations', 'summary_import_pending'}
PW = 'sim2026'


# ───────────────────────────── 庫快照 / 差異 ─────────────────────────────
def _val(v):
    return {'__b64': base64.b64encode(v).decode()} if isinstance(v, (bytes, bytearray)) else v


def _unval(v):
    return base64.b64decode(v['__b64']) if isinstance(v, dict) and '__b64' in v else v


def snapshot():
    c = sqlite3.connect(DB, timeout=30)
    snap = {}
    try:
        tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        for t in tabs:
            if t in EXCLUDE:
                continue
            try:
                cur = c.execute('SELECT rowid, * FROM "%s"' % t)
            except sqlite3.OperationalError:
                continue                                   # WITHOUT ROWID 之類:不納入
            cols = [d[0] for d in cur.description][1:]
            snap[t] = {'cols': cols, 'rows': {r[0]: [_val(x) for x in r[1:]] for r in cur}}
    finally:
        c.close()
    return snap


def diff(a, b):
    out = {'added': {}, 'removed': {}, 'modified': {}}
    for t in b:
        cols = b[t]['cols']
        ra = a.get(t, {'rows': {}})['rows']
        rb = b[t]['rows']
        for rid, row in rb.items():
            if rid not in ra:
                out['added'].setdefault(t, []).append({'rowid': rid, 'row': dict(zip(cols, row))})
            elif ra[rid] != row:
                out['modified'].setdefault(t, []).append({'rowid': rid, 'old': dict(zip(cols, ra[rid])), 'new': dict(zip(cols, row))})
        for rid, row in ra.items():
            if rid not in rb:
                out['removed'].setdefault(t, []).append({'rowid': rid, 'row': dict(zip(cols, row))})
    return out


# ───────────────────────────── HTTP ─────────────────────────────
class S:
    def __init__(self, user):
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        st, j = self.call('/api/login', {'username': user, 'password': PW})
        if st != 200 or not j.get('ok'):
            sys.exit('登入 %s 失敗:%s %s' % (user, st, j))
        self.user = user

    def call(self, path, body=None, method=None):
        req = urllib.request.Request(BASE + path, data=(json.dumps(body).encode() if body is not None else None),
                                     headers={'Content-Type': 'application/json'}, method=method or ('POST' if body is not None else 'GET'))
        try:
            with self.op.open(req, timeout=60) as r:
                t = r.read().decode('utf-8', 'replace')
                return r.status, json.loads(t)
        except urllib.error.HTTPError as e:
            t = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(t)
            except Exception:
                return e.code, {'raw': t[:300]}


def need(st, j, what):
    if st != 200 or j.get('ok') is False:
        sys.exit('★跑不下去,停:%s → HTTP %s %s' % (what, st, json.dumps(j, ensure_ascii=False)[:500]))
    print('  ✓ %s' % what)
    return j


# ───────────────────────────── 模擬資料內容 ─────────────────────────────
# 導入表(Jim 原 Excel 的編制人數 76.6 / 49.1 / 40.08;其餘是合理的假值)。這一輪直接寫進導入表那張表,不走匯入流程。
IMPORT = {
    ('GD-M3', 'A-301'):      dict(season='2026Q4', material='真皮', category='Casual', color='黑', mid_size='9', outsole_size='L', labor_count='59'),
    ('SIM-M1', 'SIM-A101'):  dict(season='2026Q4', material='網布', category='Running', color='白/藍', mid_size='9', outsole_size='M', labor_count='58'),
    ('SIM-M1', 'SIM-A102'):  dict(season='2026Q4', material='網布', category='Running', color='黑/灰', mid_size='9.5', outsole_size='M', labor_count='58'),
    ('SIM-M2', 'SIM-A201'):  dict(season='2027Q1', material='合成皮', category='Court', color='白', mid_size='8.5', outsole_size='S', labor_count='61'),
    ('SIM-M3', 'SIM-A301'):  dict(season='2027Q1', material='帆布', category='Lifestyle', color='米', mid_size='9', outsole_size='L', labor_count='60'),
}
HC = dict(hc_cs=76.6, hc_assembly=49.1, hc_stf=40.08)
SIM_MODELS = [  # (model_key, 鞋名, [ART], 縮放針車正常時間, 核准?, 帶不帶人工填的實際人數)
    # SIM-M1:不帶人工實際人數 → 實際人數 = 理論人數(沒被人工改過),拿來驗「60 與 120 人數成比例」那一組關係
    ('SIM-M1', 'SIM-SHOE-1', ['SIM-A101', 'SIM-A102'], 1.00, True, False),
    ('SIM-M2', 'SIM-SHOE-2', ['SIM-A201'], 1.25, True, True),
    ('SIM-M3', 'SIM-SHOE-3', ['SIM-A301'], 1.00, False, True),     # ★故意不核准:給 Jim 看「沒有鎖定版」那一列
]


def clone_stage(conn, src_model, src_stage, dst_model, name, scale_stitch, keep_actual=True):
    """把規格書範例列(GD-M3 的那一版)複製成另一個 Model 的新版;做法與 create_model_ie_stage 相同,只是跨 Model。"""
    conn.execute('INSERT INTO model_ie_stage (model_id, stage_name, is_approved, created_by) VALUES (?,?,0,?)', (dst_model, name, 'sim'))
    new_stage = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    cols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_process)') if r[1] != 'id']
    sel = ', '.join('"%s"' % c for c in cols)
    ph = ', '.join('?' * len(cols))
    idm = {}
    for r in conn.execute('SELECT id, %s FROM model_ie_process WHERE model_id=? AND stage_id=?' % sel, (src_model, src_stage)).fetchall():
        vals = [r[c] for c in cols]
        vals[cols.index('stage_id')] = new_stage
        vals[cols.index('model_id')] = dst_model
        if scale_stitch != 1.0 and r['segment'] == 'stitching' and vals[cols.index('normal_time')] is not None:
            vals[cols.index('normal_time')] = round(vals[cols.index('normal_time')] * scale_stitch, 4)
        conn.execute('INSERT INTO model_ie_process (%s) VALUES (%s)' % (sel, ph), vals)
        idm[r['id']] = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    for old, new in (idm.items() if keep_actual else []):
        conn.execute('INSERT OR IGNORE INTO model_ie_row_actual(row_id,eolr,actual_operators,updated_by,updated_at) '
                     'SELECT ?, eolr, actual_operators, updated_by, updated_at FROM model_ie_row_actual WHERE row_id=?', (new, old))
        conn.execute('INSERT OR IGNORE INTO model_ie_post_actual(row_id,post_op_id,legacy_key,eolr,act,updated_by,updated_at) '
                     'SELECT ?, post_op_id, legacy_key, eolr, act, updated_by, updated_at FROM model_ie_post_actual WHERE row_id=?', (new, old))
    pcols = [r[1] for r in conn.execute('PRAGMA table_info(model_ie_post_value)') if r[1] != 'id']
    psel = ', '.join('"%s"' % c for c in pcols)
    pph = ', '.join('?' * len(pcols))
    for r in conn.execute('SELECT %s FROM model_ie_post_value WHERE row_id IN (%s)' % (psel, ','.join('?' * len(idm))), tuple(idm)).fetchall():
        v = [r[c] for c in pcols]
        v[pcols.index('row_id')] = idm[r['row_id']]
        conn.execute('INSERT INTO model_ie_post_value (%s) VALUES (%s)' % (psel, pph), v)
    return new_stage, len(idm)


def approve_all(mgr, model_id, label):
    """manager 把這個 Model 的待審全部核准(走真的核准流程;第一趟若要確認就帶 confirm)。"""
    for _ in range(12):
        st, j = mgr.call('/api/ie/review/queue')
        pend = [r for r in (j.get('reviews') or []) if r.get('model_id') == model_id or r.get('header_id') in HIDS.get(model_id, [])]
        if not pend:
            return
        rv = pend[0]
        st, j = mgr.call('/api/ie/review/%d/approve' % rv['id'], {})
        if isinstance(j, dict) and j.get('need_lock_confirm'):
            st, j = mgr.call('/api/ie/review/%d/approve' % rv['id'], {'confirm': True})
        need(st, j, '核准 %s(送審 #%s)' % (label, rv['id']))
    sys.exit('★跑不下去,停:%s 的待審一直清不完' % label)


HIDS = {}


def seed():
    os.makedirs(OUTDIR, exist_ok=True)
    if os.path.exists(MANIFEST):
        sys.exit('已經有 manifest.json:%s —— 先 clean 再 seed(不重複放)' % MANIFEST)
    before = snapshot()
    mgr, ed = S('manager'), S('editor')
    st, j = mgr.call('/api/users')
    editor_id = [u['id'] for u in j['users'] if u['username'] == 'editor'][0]
    print('【一】GD-M3:照現有規格書資料送審 → 核准(EOLR 60、120 各一版)')
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    gd_stage = c.execute('SELECT id FROM model_ie_stage WHERE model_id=3 ORDER BY id LIMIT 1').fetchone()[0]
    HIDS[3] = [r[0] for r in c.execute('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=3')]
    c.close()
    need(*mgr.call('/api/model/3/assign', {'user_id': editor_id}), '分派 GD-M3 給 editor')
    for e in (60, 120):          # 一次送一個 EOLR、核准完再送下一個(同時送兩個,第二個會被「已在待審」擋下)
        need(*ed.call('/api/model/3/review/submit', {'stage_id': gd_stage, 'eolr': e}), 'editor 送審 GD-M3 EOLR %d(版本 #%d)' % (e, gd_stage))
        approve_all(mgr, 3, 'GD-M3 EOLR %d' % e)
    print('【二】模擬鞋型:建 Model → 掛 ART → 複製規格書範例列 → 分派 → 送審 → 核准(SIM-M3 故意不核准)')
    for key, shoe, arts, scale, do_appr, keep_act in SIM_MODELS:
        st, j = mgr.call('/api/model/create', {'model_key': key, 'display_name': shoe})
        need(st, j, '建 Model %s(鞋名 %s)' % (key, shoe))
        mid = j.get('model_id') or j.get('id')
        for a in arts:
            need(*mgr.call('/api/model/%d/add_art' % mid, {'art': a}), '  %s 掛 ART %s' % (key, a))
        c = sqlite3.connect(DB, timeout=30)
        c.row_factory = sqlite3.Row
        sid, n = clone_stage(c, 3, gd_stage, mid, '模擬資料_%s' % key, scale, keep_act)
        c.commit()
        HIDS[mid] = [r[0] for r in c.execute('SELECT DISTINCT header_id FROM ob_articles WHERE model_id=?', (mid,))]
        c.close()
        print('  ✓ %s 複製規格書範例列 %d 道(針車正常時間 ×%s;%s人工實際人數)→ 版本 #%d' % (key, n, scale, '帶' if keep_act else '不帶', sid))
        need(*mgr.call('/api/model/%d/assign' % mid, {'user_id': editor_id}), '  分派 %s 給 editor' % key)
        if do_appr:
            for e in (60, 120):
                need(*ed.call('/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': e}), '  editor 送審 %s EOLR %d' % (key, e))
                approve_all(mgr, mid, '%s EOLR %d' % (key, e))
        else:
            print('  — %s 不送審、不核准(保持草稿):總表上它會是「沒有鎖定版」的列' % key)
    print('【三】導入表(直接寫進導入表那張表,這一輪不走匯入流程)')
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    for (mk, art), v in IMPORT.items():
        mid = c.execute('SELECT id FROM model WHERE model_key=?', (mk,)).fetchone()[0]
        d = dict(v, **HC)
        cols = ['model_id', 'art', 'updated_at', 'updated_by'] + list(d)
        c.execute('INSERT INTO model_art_info (%s) VALUES (?,?,datetime(\'now\',\'localtime\'),?,%s)' % (','.join(cols), ','.join('?' * len(d))),
                  [mid, art, 'sim'] + list(d.values()))
        print('  ✓ 導入表 %s / %s' % (mk, art))
    c.commit()
    c.close()
    after = snapshot()
    d = diff(before, after)
    json.dump({'made_at': __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'db': DB, 'exclude_tables': sorted(EXCLUDE), **d},
              open(MANIFEST, 'w', encoding='utf-8'), ensure_ascii=False)
    write_list(d)
    print('完成。manifest:%s;清單:%s' % (MANIFEST, LIST_MD))


def write_list(d):
    def n(t):
        return len(d['added'].get(t, []))
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    L = ['# 模擬資料清單(2026-10-08 · 5140 · 驗完要清)', '',
         '> Jim 要先驗總表頁簽,需要畫面上有數字。這一輪**例外允許**在 5140 放模擬資料,**驗完照這份清單清乾淨**。',
         '> 放之前已備份整庫:本機 `D:\\smartpn-station\\backup\\模擬資料前_20261008\\station.db`、共享 `\\\\172.16.1.222\\ME_Storage\\ME Library\\IE系統備份\\模擬資料前_20261008\\station.db`(兩份 sha256 相同)。',
         '> **清的方法**:`python tools\\sim_data.py clean`(照 `manifest.json` 逐表逐列清:新增的刪掉、被改的改回原值),清完 `python tools\\sim_data.py status` 應該全是 0。',
         '> 清完後 5140 回到放之前的樣子(只有 GD-M3 一顆、沒有鎖定版)。日誌類表(activity_log / error_log / system_log)與帳號表不逐列清(日誌 90 天自動過期)。', '',
         '## 一、型體(Model)', '', '| 型體 | 鞋名 | ART | 狀態 | 備註 |', '|---|---|---|---|---|',
         '| GD-M3 | GD-SHOE-2 | A-301 | EOLR 60、120 各一版**已核准鎖定** | 這顆本來就在庫裡(規格書範例列);只是把它送審 → 核准,清的時候把核准記錄與送審記錄拿掉、鎖定拿掉,Model 本身與列都留著 |']
    for key, shoe, arts, scale, ok, keep_act in SIM_MODELS:
        L.append('| %s | %s | %s | %s | **模擬新增**(Model、ART、版本、列、送審記錄都是新的,清的時候整個拿掉)%s%s |' %
                 (key, shoe, '、'.join(arts), 'EOLR 60、120 各一版已核准鎖定' if ok else '**草稿,故意不核准**(總表上是「沒有鎖定版」那一列)',
                  ';針車正常時間 ×%s(讓數字跟別顆不同)' % scale if scale != 1.0 else '', '' if keep_act else ';不帶人工填的實際人數(實際人數 = 理論人數,拿來驗 60/120 人數成比例)'))
    L += ['', '## 二、導入表(model_art_info,直接寫入,沒走匯入流程)', '', '編制人數三欄用 Jim 原 Excel 的 **76.6 / 49.1 / 40.08**(CS / Assembly / Stockfitting);其餘是合理假值。', '',
          '| Model | ART | 季度 | Labor count | 材料類 | Category | 顏色 | 中碼數 | 大底碼 | 編制人數 CS / Assembly / Stockfitting |', '|---|---|---|---|---|---|---|---|---|---|']
    for (mk, art), v in IMPORT.items():
        L.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | 76.6 / 49.1 / 40.08 |' % (mk, art, v['season'], v['labor_count'], v['material'], v['category'], v['color'], v['mid_size'], v['outsole_size']))
    L += ['', '## 三、庫裡逐表新增 / 改動(來自 manifest.json,清的時候就是照這個)', '', '| 表 | 新增列數 | 改動列數 | 刪除列數 | 新增的 rowid(最多列 30 個) |', '|---|---|---|---|---|']
    tabs = sorted(set(d['added']) | set(d['modified']) | set(d['removed']))
    for t in tabs:
        ids = [x['rowid'] for x in d['added'].get(t, [])]
        L.append('| %s | %d | %d | %d | %s |' % (t, len(ids), len(d['modified'].get(t, [])), len(d['removed'].get(t, [])), ', '.join(str(i) for i in ids[:30]) + (' …' if len(ids) > 30 else '')))
    L += ['', '## 四、被改動的既有列(清的時候改回原值)', '']
    any_mod = False
    for t, items in sorted(d['modified'].items()):
        for it in items:
            any_mod = True
            ch = ['%s: %r → %r' % (k, it['old'][k], it['new'][k]) for k in it['new'] if it['old'].get(k) != it['new'][k]]
            L.append('- `%s` rowid=%s:%s' % (t, it['rowid'], ';'.join(ch)[:300]))
    if not any_mod:
        L.append('(沒有)')
    L += ['', '## 五、驗完怎麼清(三步)', '', '1. `python tools\\sim_data.py clean` —— 照 manifest 清;', '2. `python tools\\sim_data.py status` —— 應印「新增 0 / 改動 0 / 刪除 0」;', '3. 重新整理總表:只剩 GD-M3 一顆、沒有鎖定版。', '',
          '清不乾淨或要整個退回放之前的庫:用上面那份備份(停站 → 換檔 → 起站;細節見 `備份與還原.md`)。']
    open(LIST_MD, 'w', encoding='utf-8').write('\n'.join(L) + '\n')


def clean(dry=False):
    m = json.load(open(MANIFEST, encoding='utf-8'))
    c = sqlite3.connect(DB, timeout=60)
    try:
        n = {'added': 0, 'modified': 0, 'removed': 0}
        for t, items in m['added'].items():
            for it in items:
                c.execute('DELETE FROM "%s" WHERE rowid=?' % t, (it['rowid'],))
                n['added'] += 1
        for t, items in m['modified'].items():
            for it in items:
                cols = [k for k in it['new'] if it['old'].get(k) != it['new'][k]]
                c.execute('UPDATE "%s" SET %s WHERE rowid=?' % (t, ','.join('"%s"=?' % k for k in cols)), [_unval(it['old'][k]) for k in cols] + [it['rowid']])
                n['modified'] += 1
        for t, items in m['removed'].items():
            for it in items:
                cols = list(it['row'])
                c.execute('INSERT INTO "%s" (rowid,%s) VALUES (?,%s)' % (t, ','.join('"%s"' % k for k in cols), ','.join('?' * len(cols))), [it['rowid']] + [_unval(it['row'][k]) for k in cols])
                n['removed'] += 1
        if dry:
            c.rollback()
        else:
            c.commit()
        print('clean:刪新增 %(added)d 列、改回 %(modified)d 列、放回 %(removed)d 列' % n)
        if not dry:
            c.close()
            os.replace(MANIFEST, MANIFEST.replace('manifest.json', 'manifest_已清_%s.json' % __import__('time').strftime('%H%M%S')))
    finally:
        c.close()


def status():
    m = json.load(open(MANIFEST, encoding='utf-8'))
    c = sqlite3.connect(DB, timeout=30)
    left = 0
    for t, items in m['added'].items():
        for it in items:
            left += c.execute('SELECT COUNT(*) FROM "%s" WHERE rowid=?' % t, (it['rowid'],)).fetchone()[0]
    c.close()
    print('manifest 裡的新增列,庫裡還在的:%d(清完應為 0)' % left)


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    if mode == 'seed':
        seed()
    elif mode == 'clean':
        clean(dry='--dry' in sys.argv)
    elif mode == 'status':
        status()
    else:
        print(__doc__)
