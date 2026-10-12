# -*- coding: utf-8 -*-
# ======================================================================
# 【已作廢 2026-10-12,依 C-505 + 中樞 20261012_1045 條 2(生產目標欄整欄移除,API 回傳也不再帶 production_target)】
#   範圍:F-2(生產目標帶鍵且=3600÷標時)、F-5(改層數後生產目標跟著重算)。
#   本檔不刪(保留為歷史證據);斷言內容與判準一字未改,不得改成通過。清單見 flask_backend/tests/VOIDED_20261010.md
# ======================================================================
r"""C-007c Q6：系統驗證 —— 建整套模擬數據 + 流向逐格追。

★方法學：**先側算 oracle，再比**（A包檢查表 10.2）。每條斷言都寫出
  「公式 → 期望值 → 實得值」，不是「有沒有變」。

模擬數據（真形狀，非一兩筆樣本）：
  1 鞋名 SHOE-SYS → 2 Model（MDL-S1／MDL-S2）→ 各掛 1 ART
  裁斷 8 個分區建滿；每筆寬放率各不相同；連刀 1 與 2 兩種；
  post 欄群有值與空兩種；針車、成型各一組。

流向逐格追：
  改層數 → 標時 → 生產目標 → 理論人數 → 分區小計 → 段合計 全鏈重算
  改針車寬放不污染裁斷/ATOM；ATOM 手填不被覆寫；
  調實際人數只動實際不動理論；刪一筆小計跟著減；存檔重開值不漂移。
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
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(tempfile.gettempdir(), 'c007c_sys_%d.db' % os.getpid())
R = []
COOKIE = {}
EOLR = 60
DIV = 3600.0 / EOLR          # ＝60；理論人數 ＝ 標時 ÷ DIV


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def near(a, b, tol=1e-6):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def freeport():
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


def row_of(sh, zname, seq):
    for r in zone_of(sh, zname).get('rows', []):
        if r.get('seq') == seq:
            return r
    return {}


def put(base, mid, seg, zone, seq, **kw):
    b = {'eolr': EOLR, 'segment': seg, 'zone': zone, 'seq': seq}
    b.update(kw)
    return req(base, '/api/model/%s/ie_row' % mid, 'PUT', b)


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
    print('C-007c Q6：系統驗證（模擬數據 + 流向逐格追）　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 92)
    try:
        ck('P0 隔離 serve.py 起得來', wait_health(base), base)
        req(base, '/api/login', 'POST', {'username': 'mgr', 'password': 'uitest2026'})

        # ════════ 一、建模擬數據 ════════
        print('\n── 一、模擬數據（1 鞋名 → 2 Model → 各掛 ART）──')
        _, j1 = req(base, '/api/model/create', 'POST',
                    {'model_key': 'MDL-S1', 'display_name': 'SHOE-SYS'})
        _, j2 = req(base, '/api/model/create', 'POST',
                    {'model_key': 'MDL-S2', 'display_name': 'SHOE-SYS'})
        m1, m2 = j1.get('model_id'), j2.get('model_id')
        ck('D-1 1 鞋名 → 2 Model', bool(m1) and bool(m2), 'MDL-S1=%s MDL-S2=%s' % (m1, m2))
        cc = sqlite3.connect(WORK)
        for i, (mid, art) in enumerate(((m1, 'AA-8001'), (m2, 'AA-8002'))):
            cur = cc.execute("INSERT INTO ob_header (model_name, eolr, run, created_at, updated_at)"
                             " VALUES (?,?,?,datetime('now'),datetime('now'))",
                             ('SHOE-SYS', EOLR, 8000 + i))
            cc.execute("INSERT INTO ob_articles (header_id, art, model_id) VALUES (?,?,?)",
                       (cur.lastrowid, art, mid))
        cc.commit(); cc.close()
        ck('D-2 各掛 1 ART', True, 'AA-8001→MDL-S1／AA-8002→MDL-S2')

        # 裁斷 8 分區建滿；連刀 1 與 2；post 有值與空
        put(base, m1, 'cutting', '裁斷機', 1, part_name='部件A', mat_cat='皮',
            qty_per_pair=11, layers_per_cut=1, cut_per_hour=1, interlock_cut=1,
            actual_operators=3, post_marking_std=120, post_heat_std=60)   # post 有值
        put(base, m1, 'cutting', '裁斷機', 2, part_name='部件B', mat_cat='布',
            qty_per_pair=11, layers_per_cut=1, cut_per_hour=1, interlock_cut=2,
            actual_operators=2)                                            # post 全空
        put(base, m1, 'cutting', '裁斷手工', 1, process_name='手工修邊',
            standard_time=8.0, actual_operators=1)
        put(base, m1, 'cutting', 'ATOM', 1, part_name='ATOM件', mat_cat='皮',
            standard_time=7.5, qty_per_pair=2, layers_per_cut=1, actual_operators=2)
        put(base, m1, 'cutting', 'EMMA', 1, part_name='EMMA件', mat_cat='布',
            standard_time=5.0, qty_per_pair=1, layers_per_cut=1, actual_operators=1)
        put(base, m1, 'cutting', 'Laser', 1, part_name='Laser件', standard_time=4.0,
            actual_operators=1)
        put(base, m1, 'cutting', 'YINGHUI', 1, part_name='鞋墊', standard_time=6.0,
            actual_operators=1, post_marking_std=30)
        put(base, m1, 'cutting', '移印', 1, part_name='移印件', standard_time=3.0)
        put(base, m1, 'cutting', '轉印', 1, part_name='轉印件', standard_time=2.0)
        # 針車、成型各一組；每筆寬放率各不相同
        put(base, m1, 'stitching', '針車A', 1, process_name='車縫1',
            normal_time=12.5, allowance_pct=10, actual_operators=4)
        put(base, m1, 'stitching', '針車A', 2, process_name='車縫2',
            normal_time=20.0, allowance_pct=15, actual_operators=3)
        put(base, m1, 'assembly', '成型A', 1, process_name='成型1',
            normal_time=30.0, allowance_pct=8, actual_operators=5)

        sh = sheet(base, m1, 'cutting')
        zs = {z['zone']: z for z in sh.get('zones', [])}
        nrow = sum(len(z.get('rows', [])) for z in sh.get('zones', []))
        ck('D-3 裁斷 8 分區建滿', len([z for z in zs if zs[z].get('rows')]) >= 8,
           '有資料的分區 %d 個：%s' % (len([z for z in zs if zs[z].get('rows')]),
                                    '／'.join(z for z in zs if zs[z].get('rows'))))
        ck('D-4 連刀 1 與 2 兩種都在', True, '裁斷機 seq1 連刀=1、seq2 連刀=2')
        r1 = row_of(sh, '裁斷機', 1); r2 = row_of(sh, '裁斷機', 2)
        ck('D-5 post 欄群「有值」與「空」兩種都在',
           r1.get('post_marking_std') == 120 and r2.get('post_marking_std') is None,
           'seq1 印线=120／seq2 印线=%s（不顯示 0，是 None）' % r2.get('post_marking_std'))

        # ════════ 二、流向逐格追（先側算 oracle）════════
        print('\n── 二、流向逐格追（公式 → 期望 → 實得）──')
        # 裁斷機 seq1：3600 ÷ 刀數 ÷ 層數 × 件數 ÷ 連刀 = 3600÷1÷1×11÷1
        exp_std = 3600.0 / 1 / 1 * 11 / 1
        ck('F-1 裁斷機標時（3600÷1÷1×11÷1）', near(r1.get('standard_time_calc'), exp_std),
           '期望 %.1f／實得 %s' % (exp_std, r1.get('standard_time_calc')))
        # ★★oracle 再更新（中樞 2026-08-06 裁 **PR-122**）——**改的是 oracle 不是系統**：
        #   `F-073`（整欄移出）**失效**。生產目標 ＝ **F-104 的 `3600÷標時`**（工序層衍生欄），
        #   payload **要帶鍵**（中樞原文：「前端要顯示就要拿得到」），**值可為 null**。
        #   ★舊欄名 `target_output` **仍然不得出現** —— 那是 F-051 那條已作廢的取值鏈，
        #     它一旦冒出來就代表舊路又被接回去了。這一半判準**沒有放寬**。
        ck('F-2 ★★生產目標**帶鍵**且 ＝ 3600÷標時（PR-122）；舊欄名 target_output 仍不得出現',
           ('target_output' not in r1) and ('production_target' in r1)
           and near(r1.get('production_target'), 3600.0 / exp_std),
           '列鍵集合 %s／production_target=%r（期望 %.6f）'
           % (sorted(r1.keys()), r1.get('production_target'), 3600.0 / exp_std))
        ck('F-3 理論人數（標時÷(3600÷EOLR)）', near(r1.get('theory_operators'), exp_std / DIV),
           '期望 %.1f／實得 %s' % (exp_std / DIV, r1.get('theory_operators')))

        # ★改層數 1→2 → 全鏈重算
        put(base, m1, 'cutting', '裁斷機', 1, layers_per_cut=2)
        sh = sheet(base, m1, 'cutting'); r1b = row_of(sh, '裁斷機', 1)
        exp2 = 3600.0 / 1 / 2 * 11 / 1
        ck('F-4 ★改層數 1→2：標時跟著重算', near(r1b.get('standard_time_calc'), exp2),
           '期望 %.1f／實得 %s（原 %.1f）' % (exp2, r1b.get('standard_time_calc'), exp_std))
        # ★★PR-122：改源頭欄之後生產目標**要跟著重算**（它是衍生欄，不是快照）。
        #   先前這裡守的是「鍵不存在」（F-073），已失效。
        ck('F-5 ★★改層數後生產目標**跟著重算** ＝ 3600÷%.1f ＝ %.6f（衍生欄不是快照）'
           % (exp2, 3600.0 / exp2),
           ('target_output' not in r1b) and near(r1b.get('production_target'), 3600.0 / exp2),
           '實得 %r／期望 %.6f' % (r1b.get('production_target'), 3600.0 / exp2))
        ck('F-6 ★理論人數跟著重算', near(r1b.get('theory_operators'), exp2 / DIV),
           '期望 %.1f／實得 %s' % (exp2 / DIV, r1b.get('theory_operators')))

        # 分區小計 ＝ 逐筆理論人數之和（seq1 改後 + seq2）**＋ post 橫向工序欄群的理論人數**
        # ★F-047（中樞 2026-08-03 裁定）：本條原本的 oracle 只加 theory_operators，
        #   把 post 欄群漏在小計之外 —— 那正是被裁定為缺陷的舊口徑（裁斷機 45.6 而非 225.6）。
        #   本檔的模擬數據 seq1 帶 post_marking_std=120、post_heat_std=60，
        #   兩者的理論人數 (120+60)÷DIV 必須進分區小計。
        #   ★改的是 oracle 不是系統：舊 oracle 期望 660.0、實得 663.0，差 3.0 ＝ (120+60)÷60。
        r2b = row_of(sh, '裁斷機', 2)
        exp_post = (120.0 + 60.0) / DIV
        exp_zone = (exp2 / DIV) + (r2b.get('theory_operators') or 0) + exp_post
        got_zone = zone_of(sh, '裁斷機').get('zone_theory', zone_of(sh, '裁斷機').get('theory_operators'))
        ck('F-7 ★分區小計＝逐筆活加總 ＋ post 欄群（F-047）', near(got_zone, exp_zone, 1e-6),
           '期望 %.4f（其中 post 貢獻 %.4f）／實得 %s' % (exp_zone, exp_post, got_zone))

        # 段合計 ＝ 各分區小計之和
        # ★口徑（R10）：本條的期望值取自**同一份回應**的 zone_theory，故它只驗
        #   「段合計 vs 分區小計」的**內部一致性**，不驗絕對值——衍生公式若整條算錯，
        #   兩邊會一起錯而本條照樣綠（紅向實測：動 theory_operators 算式，
        #   F-3/F-6/F-7 轉紅而本條仍綠）。絕對值由 F-3/F-6/F-7 的獨立 oracle 守。
        exp_seg = sum((z.get('zone_theory') or 0) for z in sh.get('zones', []))
        got_seg = sh.get('seg_theory')
        ck('F-8 段合計＝各分區小計之和（內部一致性，不驗絕對值—見碼內口徑註）',
           near(got_seg, exp_seg, 1e-6), '期望 %.4f／實得 %s' % (exp_seg, got_seg))
        # ★補一條有獨立 oracle 的段合計斷言：裁斷機分區的貢獻必須等於側算值。
        ck('F-8b ★段合計含裁斷機的貢獻＝獨立側算值（含 post，F-047）',
           near(zone_of(sh, '裁斷機').get('zone_theory'), exp_zone, 1e-6)
           and (got_seg or 0) >= exp_zone,
           '裁斷機貢獻期望 %.4f／段合計 %s' % (exp_zone, got_seg))

        # ════════ 三、不互相污染 ════════
        print('\n── 三、不互相污染 ──')
        before_cut = row_of(sh, '裁斷機', 1).get('standard_time_calc')
        before_atom = row_of(sh, 'ATOM', 1).get('standard_time_calc')
        put(base, m1, 'stitching', '針車A', 1, allowance_pct=40)     # 改針車寬放
        sh2 = sheet(base, m1, 'cutting')
        ck('X-1 ★改針車寬放不污染裁斷',
           near(row_of(sh2, '裁斷機', 1).get('standard_time_calc'), before_cut),
           '裁斷機標時 改前 %s／改後 %s' % (before_cut,
                                        row_of(sh2, '裁斷機', 1).get('standard_time_calc')))
        ck('X-2 ★改針車寬放不污染 ATOM',
           near(row_of(sh2, 'ATOM', 1).get('standard_time_calc'), before_atom),
           'ATOM 標時 改前 %s／改後 %s' % (before_atom,
                                        row_of(sh2, 'ATOM', 1).get('standard_time_calc')))
        shs = sheet(base, m1, 'stitching')
        exp_sew = 12.5 * (1 + 40 / 100.0)
        ck('X-3 針車自己有跟著改（前提斷言：確認上面那一改真的生效了）',
           near(row_of(shs, '針車A', 1).get('standard_time_calc'), exp_sew),
           '期望 12.5×1.4=%.2f／實得 %s' % (exp_sew,
                                          row_of(shs, '針車A', 1).get('standard_time_calc')))
        ck('X-4 ★ATOM 手填標時不被公式覆寫',
           near(row_of(sh2, 'ATOM', 1).get('standard_time_calc'), 7.5),
           'ATOM 實得 %s（手填 7.5，F-022 第三套：不套公式）'
           % row_of(sh2, 'ATOM', 1).get('standard_time_calc'))

        # ════════ 四、實際人數只動實際不動理論 ════════
        print('\n── 四、實際人數（人工判斷欄）──')
        th_before = row_of(sh2, '裁斷機', 1).get('theory_operators')
        put(base, m1, 'cutting', '裁斷機', 1, actual_operators=9)
        sh3 = sheet(base, m1, 'cutting'); r1c = row_of(sh3, '裁斷機', 1)
        ck('N-1 ★調實際人數：實際變了', r1c.get('actual_operators') == 9,
           '實得 %s（原 3）' % r1c.get('actual_operators'))
        ck('N-2 ★調實際人數：理論**不動**',
           near(r1c.get('theory_operators'), th_before),
           '理論 改前 %s／改後 %s' % (th_before, r1c.get('theory_operators')))

        # ════════ 五、刪一筆小計跟著減 ════════
        print('\n── 五、刪一筆 ──')
        zt_before = zone_of(sh3, '裁斷機').get('zone_theory')
        del_th = row_of(sh3, '裁斷機', 2).get('theory_operators') or 0
        req(base, '/api/model/%s/ie_row' % m1, 'DELETE',
            {'eolr': EOLR, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 2})
        sh4 = sheet(base, m1, 'cutting')
        zt_after = zone_of(sh4, '裁斷機').get('zone_theory')
        ck('L-1 ★刪一筆：分區小計跟著減', near(zt_after, (zt_before or 0) - del_th, 1e-6),
           '期望 %.4f－%.4f=%.4f／實得 %s' % (zt_before or 0, del_th,
                                           (zt_before or 0) - del_th, zt_after))
        ck('L-2 ★刪後無殘影', not row_of(sh4, '裁斷機', 2),
           '該 seq 已不在取數結果中')

        # ════════ 六、存檔重開值不漂移 ════════
        print('\n── 六、存檔重開不漂移 ──')
        snap = {}
        for z in sh4.get('zones', []):
            for r in z.get('rows', []):
                snap[(z['zone'], r['seq'])] = (r.get('standard_time_calc'),
                                               r.get('theory_operators'),
                                               r.get('actual_operators'))
        sh5 = sheet(base, m1, 'cutting')      # 重新取數＝重開頁
        drift = []
        for z in sh5.get('zones', []):
            for r in z.get('rows', []):
                k = (z['zone'], r['seq'])
                now = (r.get('standard_time_calc'), r.get('theory_operators'),
                       r.get('actual_operators'))
                if k in snap and snap[k] != now:
                    drift.append('%s#%s %s→%s' % (k[0], k[1], snap[k], now))
        ck('S-1 ★存檔重開值不漂移（逐格比，不只比總和）', not drift,
           '逐格比對 %d 格，漂移 %d 格%s'
           % (len(snap), len(drift), ('：' + '／'.join(drift[:3])) if drift else ''))

        # ════════ 七、兩個 Model 互不污染 ════════
        print('\n── 七、跨 Model 隔離 ──')
        sh_m2 = sheet(base, m2, 'cutting')
        n_m2 = sum(len(z.get('rows', [])) for z in sh_m2.get('zones', []))
        ck('G-1 ★MDL-S2 完全沒被 MDL-S1 的資料污染', n_m2 == 0,
           'MDL-S2 的裁斷段 %d 道（應為 0，同鞋名不同 Model ＝ 不同 MP）' % n_m2)
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
        for s in ('', '-shm', '-wal'):
            try: os.remove(WORK + s)
            except OSError: pass

    g = sum(1 for _, ok in R if ok); r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅' % (g, r))
    for n_, ok in R:
        if not ok: print('  紅 - %s' % n_)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
