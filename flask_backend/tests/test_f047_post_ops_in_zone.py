# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-10,依 BT-28~BT-32(post 清單掛 Model 層、動態、不得寫死)+ C-1382(post 切換,只讀 model_post_op)+ 中樞裁示 20261010_1450 條 6,原測舊寫死六組行為】
#   範圍:★整檔(N-1 裁斷機 6 組、N-2 YINGHUI 2 組、N-5 D1 post ops、P2/S-*/T-* 皆以預設六組為前提)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""F-047：分區 IE 秒**必須含 post 橫向工序欄群** —— 逐格對 GOLDEN_DATASET_v2 §2。

★缺陷（中樞 2026-08-03 裁定，本檔即修復的斷言）：
  `get_model_ie_sheet` 逐列算出 `post_*_ops` 只餵給該格顯示，
  **沒有進 `zone_theory` / 分區小計** → 裁斷機分區 IE 秒實得 45.6（＝D1 36＋D2 9.6），
  而 v2 要 225.6（＋印线 120＋热压 60）。少算 80% 人力。
  真庫佐證（D:\atlas_psim129\...\atlas.db 實查 2026-08-03）：
  裁斷機 6031 列中 post_marking_std 有值 4369 列、post_heat_std 706 列 —— 不是邊角案例。

★紅向（不是說說，是可機械複驗的步驟）：
  把 database.py 裡 `z_ie_sec += float(sv)` / `z_theory += p_ops` 兩行刪掉再跑本檔，
  Z-1 裁斷機必紅（實得掉回 45.6）、Z-4 YINGHUI 必紅（實得掉回 11）。

★源頭欄取自中樞 2026-08-03 裁定②（取代 J-C007c-5 的反推），逐道列於 SRC 表。
"""
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'f047_%d.db' % os.getpid())
R = []
COOKIE = {}
EOLR = 60
DIV = 3600.0 / EOLR          # ＝60


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def near(a, b, tol=1e-6):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def freeport():
    if os.environ.get('ATLAS_TEST_PORT'):        # 紅向修理隊:可指定埠(隊別埠範圍)
        return int(os.environ['ATLAS_TEST_PORT'])
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def req(base, path, method='GET', body=None):
    r = urllib.request.Request(base + path, method=method,
                               headers={'Content-Type': 'application/json'})
    if COOKIE.get('c'):
        r.add_header('Cookie', COOKIE['c'])
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(r, data, timeout=20) as f:
            sc = f.getheader('Set-Cookie')
            if sc:
                COOKIE['c'] = sc.split(';')[0]
            raw = f.read().decode('utf-8', 'replace')
            try:
                return f.status, json.loads(raw)
            except Exception:
                return f.status, raw
    except urllib.error.HTTPError as e:
        return e.code, None


def wait_health(base, t=30):
    end = time.time() + t
    while time.time() < end:
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=3) as f:
                if f.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def sheet(base, mid, seg):
    _, j = req(base, '/api/model/%s/ie?eolr=%d&segment=%s' % (mid, EOLR, seg))
    return j or {}


def zone_of(sh, zname):
    for z in sh.get('zones', []):
        if z.get('zone') == zname:
            return z
    return {}


def put(base, mid, seg, zone, seq, **kw):
    b = {'eolr': EOLR, 'segment': seg, 'zone': zone, 'seq': seq}
    b.update(kw)
    return req(base, '/api/model/%s/ie_row' % mid, 'PUT', b)


# ── GOLDEN_DATASET_v2 的九道源頭欄（中樞裁定②；不是反推） ──────────────────
#   ★裁斷手工（type M）在現行系統 std_source='manual'、畫面只有「標時」欄，
#     沒有正常時間／寬放率兩欄 → D3/D4 以**標時**輸入，值 ＝ 中樞給的 正常×(1+寬放)：
#     D3 30.4×1.08 ＝ 32.832；D4 5.75×1.15 ＝ 6.6125。已記入 JIM_QUESTIONS 待裁。
SRC = [
    ('cutting', '裁斷機', 1, dict(part_name='D1', mat_cat='皮',
                                 qty_per_pair=12, layers_per_cut=4,
                                 cut_per_hour=300, interlock_cut=1,
                                 post_marking_std=120, post_heat_std=60)),
    ('cutting', '裁斷機', 2, dict(part_name='D2', mat_cat='布',
                                 qty_per_pair=8, layers_per_cut=6,
                                 cut_per_hour=250, interlock_cut=2)),
    ('cutting', '裁斷手工', 1, dict(process_name='D3', standard_time=32.832)),
    ('cutting', '裁斷手工', 2, dict(process_name='D4', standard_time=6.6125)),
    ('cutting', 'ATOM', 1, dict(part_name='D5', mat_cat='皮', standard_time=7.5)),
    ('cutting', 'YINGHUI', 1, dict(part_name='D6', mat_cat='布',
                                   standard_time=11, post_marking_std=45)),
    ('stitching', '電腦針車', 1, dict(process_name='S1', normal_time=12.5, allowance_pct=10)),
    ('stitching', '電腦針車', 2, dict(process_name='S2', normal_time=20.0, allowance_pct=15)),
    ('assembly', '成型主區', 1, dict(process_name='A1', normal_time=25.0, allowance_pct=8)),
]

# v2 §2 期望值：分區 IE 秒／雙（含 post 欄群）
EXP_SEC = {
    '裁斷機':   225.6,      # D1 36 ＋ D2 9.6 ＋ 印线 120 ＋ 热压 60
    '裁斷手工': 39.4445,    # D3 32.832 ＋ D4 6.6125
    'ATOM':     7.5,        # D5 手填
    'YINGHUI':  56.0,       # D6 11 ＋ 烘鞋垫 45
    '電腦針車': 36.75,      # S1 13.75 ＋ S2 23
    '成型主區': 27.0,       # A1 25×1.08
}
# ★不含 post 的值 —— 缺陷版會落在這裡。斷言必須把兩者分得開。
BROKEN_SEC = {'裁斷機': 45.6, 'YINGHUI': 11.0}


def main():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK); import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'uitest2026')

    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('=' * 92)
    print('F-047：分區 IE 秒含 post 欄群　逐格對 GOLDEN_DATASET_v2 §2　port %d　EOLR=%d'
          % (port, EOLR))
    print('=' * 92)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        req(base, '/api/login', 'POST', {'username': 'mgr', 'password': 'uitest2026'})
        _, j = req(base, '/api/model/create', 'POST',
                   {'model_key': 'GD-M1', 'display_name': 'GOLDEN'})
        mid = (j or {}).get('model_id')
        ck('P1 建 Model GD-M1', bool(mid), 'model_id=%s' % mid)

        print('\n── 一、輸入九道源頭欄（中樞裁定②）──')
        okn, bad = 0, []
        for seg, zone, seq, kw in SRC:
            sc, _ = put(base, mid, seg, zone, seq, **kw)
            if sc == 200:
                okn += 1
            else:
                bad.append('%s/%s seq%d→HTTP %s' % (seg, zone, seq, sc))
        # ★不得無條件判綠：寫入筆數要真的數出來，失敗的逐筆點名（fail-loud）
        ck('P2 九道源頭欄全部寫入', okn == len(SRC),
           '成功 %d/%d%s' % (okn, len(SRC), ('；失敗：' + '／'.join(bad)) if bad else ''))

        print('\n── 二、分區 IE 秒逐格對（v2 §2）──')
        sheets = {s: sheet(base, mid, s) for s in ('cutting', 'stitching', 'assembly')}
        zone_seg = {'裁斷機': 'cutting', '裁斷手工': 'cutting', 'ATOM': 'cutting',
                    'YINGHUI': 'cutting', '電腦針車': 'stitching', '成型主區': 'assembly'}
        for i, (zn, exp) in enumerate(EXP_SEC.items(), 1):
            z = zone_of(sheets[zone_seg[zn]], zn)
            got = z.get('zone_ie_sec')
            ok = near(got, exp, 1e-6)
            extra = ''
            if zn in BROKEN_SEC:
                extra = '　★若實得 %.4f ＝ post 欄群沒進小計（缺陷版）' % BROKEN_SEC[zn]
            ck('Z-%d 分區 IE 秒 %s' % (i, zn), ok,
               '期望 %.6f／實得 %s%s' % (exp, got, extra))

        print('\n── 三、分區理論人數 ＝ 分區 IE 秒 ÷ (3600÷EOLR)（同源，兩格必須對得上）──')
        for i, (zn, exp) in enumerate(EXP_SEC.items(), 1):
            z = zone_of(sheets[zone_seg[zn]], zn)
            ck('T-%d 分區小計 %s' % (i, zn), near(z.get('zone_theory'), exp / DIV, 1e-6),
               '期望 %.6f／實得 %s' % (exp / DIV, z.get('zone_theory')))

        print('\n── 四、段合計 ＝ 該段各分區 IE 秒之和 ──')
        exp_cut = 225.6 + 39.4445 + 7.5 + 56.0
        ck('S-1 裁斷段 IE 秒合計', near(sheets['cutting'].get('seg_ie_sec'), exp_cut, 1e-6),
           '期望 %.4f／實得 %s' % (exp_cut, sheets['cutting'].get('seg_ie_sec')))
        ck('S-2 針車段 IE 秒合計', near(sheets['stitching'].get('seg_ie_sec'), 36.75, 1e-6),
           '期望 36.75／實得 %s' % sheets['stitching'].get('seg_ie_sec'))
        ck('S-3 成型段 IE 秒合計', near(sheets['assembly'].get('seg_ie_sec'), 27.0, 1e-6),
           '期望 27／實得 %s' % sheets['assembly'].get('seg_ie_sec'))

        print('\n── 五、「不一定都有」：沒有的 post 組不得出現（F-021／真庫實證）──')
        zc = zone_of(sheets['cutting'], '裁斷機')
        ck('N-1 裁斷機 post 組數 ＝ 6', len(zc.get('post_fields') or []) == 6,
           '實得 %d 組：%s' % (len(zc.get('post_fields') or []),
                              '／'.join(p['label'] for p in (zc.get('post_fields') or []))))
        zy = zone_of(sheets['cutting'], 'YINGHUI')
        ck('N-2 YINGHUI post 組數 ＝ 2（烘鞋垫／轉印鞋垫）',
           len(zy.get('post_fields') or []) == 2,
           '實得 %d 組：%s' % (len(zy.get('post_fields') or []),
                              '／'.join(p['label'] for p in (zy.get('post_fields') or []))))
        za = zone_of(sheets['cutting'], 'ATOM')
        ck('N-3 ATOM post 組數 ＝ 0（根本不畫，不是畫成 0）',
           len(za.get('post_fields') or []) == 0,
           '實得 %d 組' % len(za.get('post_fields') or []))
        r1 = next((r for r in zc.get('rows', []) if r.get('seq') == 1), {})
        r2 = next((r for r in zc.get('rows', []) if r.get('seq') == 2), {})
        ck('N-4 沒填的 post 是 None 不是 0（D2 全空）',
           r2.get('post_marking_std') is None and r2.get('post_heat_std') is None,
           'D2 印线=%s 热压=%s' % (r2.get('post_marking_std'), r2.get('post_heat_std')))
        ck('N-5 D1 的 post ops ＝ 標時÷60',
           near(r1.get('post_marking_ops'), 120 / DIV) and near(r1.get('post_heat_ops'), 60 / DIV),
           '印线 ops 期望 2.0／實得 %s；热压 ops 期望 1.0／實得 %s'
           % (r1.get('post_marking_ops'), r1.get('post_heat_ops')))

        print('\n── 六、紅向自證：缺陷版的值必須與正確值分得開 ──')
        ck('X-1 225.6 ≠ 45.6（若兩者相等，本測驗不出缺陷）',
           abs(EXP_SEC['裁斷機'] - BROKEN_SEC['裁斷機']) > 1e-6,
           '差 %.1f 秒 ＝ 印线 120 ＋ 热压 60' % (EXP_SEC['裁斷機'] - BROKEN_SEC['裁斷機']))
        ck('X-2 56 ≠ 11', abs(EXP_SEC['YINGHUI'] - BROKEN_SEC['YINGHUI']) > 1e-6,
           '差 45 秒 ＝ 烘鞋垫')
        # 紅向框架:X-1/X-2 只比測試自己寫死的兩個常數(EXP_SEC vs BROKEN_SEC),被測程式沒跑 → 恆等式,照實判無效。
        #   docstring 說的「刪 database.py 兩行」檔內沒有實作,不自行發明。
        for _xn, _tg, _a, _b in (('X-1 225.6≠45.6', 'Z-1', EXP_SEC['裁斷機'], BROKEN_SEC['裁斷機']),
                                 ('X-2 56≠11', 'Z-4', EXP_SEC['YINGHUI'], BROKEN_SEC['YINGHUI'])):
            VERDICTS.append(RF.Verdict(_xn, _tg, RF.INVALID,
                '作廢待裁(不計入):整檔已作廢(tests/VOIDED_20261010.md:8;檔頭第 2~4 行),被測 %s 在正向就紅'
                '(P2 寫入全 403;本檔以「預設六組 post」為前提,依 BT-28~32 + C-1382 已被規格禁止);'
                '原恆等式只比測試常數 %s 與 %s。不得把作廢檔改成通過,故不另造紅向' % (_tg, _a, _b)))
            print('  ' + VERDICTS[-1].line())
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
        try:
            os.remove(WORK)
        except Exception:
            pass

    g = sum(1 for _, o in R if o); n = len(R)
    print('\n' + '=' * 92)
    print('F-047 合計：%d 綠 / %d 紅（共 %d 條）' % (g, n - g, n))
    for nm, o in R:
        if not o:
            print('  [紅] %s' % nm)
    print('=' * 92)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if g == n else 1


if __name__ == '__main__':
    sys.exit(main())
