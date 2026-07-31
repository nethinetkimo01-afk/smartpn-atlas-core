# -*- coding: utf-8 -*-
"""_a82_fixture.py — A8-2：在隔離沙盒上建「同鞋名異 Model」的**輸入資料**，讓 ④(a) 的
`test_model_key_bianche.py` ③ 段跑得起來（機器 B 無 me129_sandbox.db，recon 基材 model 列數＝0）。

★**這是 fixture，不是 oracle——差別是本批被稽核的關鍵**：
  ・**期望值（oracle）** 仍由 `test_model_key_bianche.py` 自己從 `ie_process` 側算（`side_calc`），
    本檔**一個期望值都不提供**，也不碰任何斷言判準。
  ・本檔建的是**源頭欄**：Model 的 C/S/A MP 與「ART 屬於哪個 Model」——
    依 D-25 二分律，這兩者本來就是**人填**的（manager 在三層 CRUD 畫面做的事）。
    本檔完全走**產品自己的 manager API**（`/api/model/create`、`/api/ie/transfer_art`），
    不直接 INSERT——直接寫表只證明 SQLite 會存數字。
  ・受檢的是 `detect_pollution` 這支偵測器：③-1 拿真資料跑要「乾淨」、③-4 拿注入資料跑
    同一支要「抓到」。**注入是測試自己做的，與本檔無關。**

為何不用 `/api/model/derive_from_fob`（那才是真形狀來源）：本基材 `ds02_fob` **實得 0 列**，
挖不出東西。據實記錄，不假裝有。

用法：LAYOUT_BASE=http://127.0.0.1:5401 python _a82_fixture.py
"""
import http.cookiejar
import io
import json
import os
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.request

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = os.environ.get('LAYOUT_BASE', 'http://127.0.0.1:5401')
DB = os.environ.get('SANDBOX_DST', os.path.join(tempfile.gettempdir(), 'layout_sandbox_5401.db'))
MONTH = os.environ.get('E2E_MONTH', '2026-06')

_cj = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cj))


def call(path, data=None, method=None):
    body = json.dumps(data).encode('utf-8') if data is not None else None
    req = urllib.request.Request(BASE + path, data=body,
                                 headers={'Content-Type': 'application/json'})
    if method:
        req.get_method = lambda: method
    try:
        with _op.open(req, timeout=180) as f:
            return f.status, json.loads(f.read().decode('utf-8', 'replace') or '{}')
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode('utf-8', 'replace') or '{}')
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {'error': str(e)}


def ro(sql, args=()):
    c = sqlite3.connect('file:%s?mode=ro' % DB, uri=True)
    try:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args)]
    finally:
        c.close()


s, _ = call('/api/login', {'username': 'jim', 'password': 'admin123'})
print('登入 status =', s)
assert s == 200, '登入失敗，後面全是空的'

# ── 選材：同 (鞋名, lean) 底下、且**在當月編製表裡查得到**的 ART ≥ 4 個 ──────────────
s, bj = call('/api/bianche?month=%s' % MONTH)
brows = bj.get('rows', [])
print('編製表 %s 取得 %d 列' % (MONTH, len(brows)))
in_bianche = {(r.get('art'), r.get('lean')) for r in brows}

pairs = ro('''SELECT h.model_name shoe, h.lean lean, oa.art art, oa.header_id hid
              FROM ob_articles oa JOIN ob_header h ON h.id = oa.header_id''')
groups = {}
for p in pairs:
    if (p['art'], p['lean']) in in_bianche:
        groups.setdefault((p['shoe'], p['lean']), []).append(p)

cands = sorted([(k, v) for k, v in groups.items() if len(v) >= 4],
               key=lambda kv: -len(kv[1]))
print('同(鞋名,lean)且全在編製表、ART>=4 的組數 =', len(cands))
if not cands:
    print('[FAIL-LOUD] 基材裡找不到可用素材：需要同一(鞋名,lean)底下 >=4 個「在編製表裡」的 ART。')
    print('            指名缺什麼：這是**真形狀資料**的缺口，不可捏造 → 據實列未驗項。')
    sys.exit(2)

(shoe, lean), items = cands[0]
# 去重（同 art 可能多列）
seen, uniq = set(), []
for it in items:
    if it['art'] not in seen:
        seen.add(it['art']); uniq.append(it)
half = len(uniq) // 2
grpA, grpB = uniq[:half], uniq[half:]
print('選定：鞋名=%s… lean=%s｜A 組 %d 個 ART / B 組 %d 個 ART（不相交）'
      % (str(shoe)[:12], lean, len(grpA), len(grpB)))

# ── 建兩個 Model（走 manager API），帶**不同**的 C/S/A MP（源頭欄，人填）─────────────
made = []
for tag, mp in (('A', (3.0, 5.0, 7.0)), ('B', (11.0, 13.0, 17.0))):
    s, j = call('/api/model/create', {
        'model_key': '_A82FIX_%s' % tag, 'display_name': '_A82FIX_%s' % tag,
        'cutting_mp': mp[0], 'stitching_mp': mp[1], 'assembly_mp': mp[2]})
    print('建 Model %s → status=%s ok=%s id=%s' % (tag, s, j.get('ok'), j.get('id') or j.get('model_id')))
    if not (j.get('ok') or j.get('id')):
        print('   回應：', json.dumps(j, ensure_ascii=False)[:300])
    made.append(j.get('id') or j.get('model_id'))

midA, midB = made
assert midA and midB, '建 Model 失敗，後面都是空的'

# ── 指派 ART（走 manager API transfer_art，非直接 INSERT）─────────────────────────
for mid, grp, tag in ((midA, grpA, 'A'), (midB, grpB, 'B')):
    s, j = call('/api/ie/transfer_art', {
        'to_model_id': mid,
        'items': [{'art': g['art'], 'header_id': g['hid']} for g in grp]})
    print('指派 %d 個 ART → Model %s：status=%s 回應=%s'
          % (len(grp), tag, s, json.dumps(j, ensure_ascii=False)[:160]))

# ── 驗證 fixture 真的落地（前提斷言：沒落地就別跑下一支）──────────────────────────
n_model = ro('SELECT COUNT(*) c FROM model')[0]['c']
n_assigned = ro('SELECT COUNT(*) c FROM ob_articles WHERE model_id IS NOT NULL')[0]['c']
multi = ro('''SELECT h.model_name shoe, h.lean lean, COUNT(DISTINCT oa.model_id) k
              FROM ob_articles oa JOIN ob_header h ON h.id=oa.header_id
              WHERE oa.model_id IS NOT NULL
              GROUP BY h.model_name, h.lean HAVING k > 1''')
print('')
print('fixture 落地實得：model 列數=%d｜已掛 model_id 的 ART=%d｜同鞋名異 Model 的組數=%d'
      % (n_model, n_assigned, len(multi)))
sys.exit(0 if (n_model >= 2 and len(multi) >= 1) else 3)
