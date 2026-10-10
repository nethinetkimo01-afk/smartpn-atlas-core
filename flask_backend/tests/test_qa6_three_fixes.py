# -*- coding: utf-8 -*-
r"""Q-A 第 6 項 前置：交接單列的四條「未修項」逐條收斂（真跑，非紙上）。

四條的實得處置（每一條都附命令輸出，見 commit message）：

  ① `unassign` 路由反斜線 → **帳錯，缺陷不存在**。
     `git log --all -S'\api\' -- flask_backend/app.py` 全歷史 0 命中；
     AST 掃全檔 200 條路由，含反斜線/控制字元者 0 條；端點實打 HTTP 200 且分派真的解除。
     ∴ 本檔把它**轉成回歸守衛**（U-1~U-4）——帳可以錯，但這個病往後不准真的發生。

  ② editor 存得進沒分派給自己的 Model → **真缺陷，已修**（`_require_model_assigned`）。
     修前實得：ed1 對沒分派給任何人的 Model PUT ie_row → **200，資料真的寫進 DB**。

  ③ `list_ie_models` 段【理論人數】 → **真缺陷，已修，且比帳上記的更重**：
     不只是「未含 post」——它連 F-022 的裁斷刀數公式都分派不到（呼叫 `ie_row_derive`
     沒帶 segment/zone），修前實得 編輯頁 `seg_theory=3.6` vs 列表頁 `theory[cutting]=None`。
     修法不是把補丁抄第二遍，是把算術收斂成 `zone_rollup()` 一份（D-42 單一表述律）。

  ④ F-049 正式失效 → **已完成，不重做**：`F-072` 已 append（`7940c45`），
     實作與驗收在 `ecd9a41`。本檔 F-1 只做機械複驗。

★對照組刻意留著（U-2／P-4／P-5／T-5）：斷言若從未紅過，它可能根本沒在測東西（R6）。
"""
import ast
import io
import json as _j
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
WORK = os.path.join(os.environ.get('TEMP', '/tmp'), 'qa6_%d.db' % os.getpid())
EOLR = 60
R = []

# 裁斷機第 1 道：本體走刀數公式 3600÷cph÷lay×qty÷il = 3600÷300÷4×12÷1 = 36 秒
D1 = dict(interlock_cut=1, layers_per_cut=4, qty_per_pair=12, cut_per_hour=300,
          post_marking_std=120.0, post_heat_std=60.0)
EXP_IE_SEC = 36.0 + 120.0 + 60.0            # 216 秒（F-047：post 欄群必進分區小計）
EXP_THEORY = EXP_IE_SEC / (3600.0 / EOLR)   # 3.6 人
AC_BODY, AC_MARK = 2.0, 3.5
EXP_ACTUAL = AC_BODY + AC_MARK              # 5.5 人（M032：post 實際人數也要進）


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def wait_health(base, t=30):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(base + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def call(base, path, method='GET', body=None, cookie=None):
    """回 (status, text)；4xx/5xx 不丟例外——狀態碼本身就是證據。"""
    h = {'Content-Type': 'application/json'}
    if cookie:
        h['Cookie'] = cookie
    data = _j.dumps(body).encode() if body is not None else None
    rq = urllib.request.Request(base + path, method=method, headers=h, data=data)
    try:
        with urllib.request.urlopen(rq) as f:
            return f.status, f.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', 'replace')


def login(base, u, p):
    rq = urllib.request.Request(base + '/api/login', method='POST',
                                headers={'Content-Type': 'application/json'},
                                data=_j.dumps({'username': u, 'password': p}).encode())
    with urllib.request.urlopen(rq) as f:
        return (f.getheader('Set-Cookie') or '').split(';')[0]


def db_row(mid):
    cc = sqlite3.connect(WORK)
    r = cc.execute('SELECT part_name,post_marking_std FROM model_ie_process '
                   'WHERE model_id=? AND eolr=? AND zone=? AND seq=1',
                   (mid, EOLR, '裁斷機')).fetchone()
    cc.close()
    return r


def setup():
    sys.path.insert(0, FB)
    os.environ['ATLAS_DB'] = WORK
    import database as db
    db.init_db()
    c = sqlite3.connect(WORK)
    import migrate
    migrate.apply_all(c, verbose=False); c.commit(); c.close()
    db.create_user('mgr', '王經理', 'manager', 'qa6pass2026')
    db.create_user('ed1', '甲編輯', 'data_entry', 'qa6pass2026')
    db.create_user('ro', '林唯讀', 'read_only', 'qa6pass2026')
    cc = sqlite3.connect(WORK)
    ids = {r[0]: r[1] for r in cc.execute('SELECT username,id FROM sys_users')}
    cc.close()
    mine = db.create_model('QA6-MINE', 'QA6-SHOE-A', 'mgr')['model_id']
    db.add_art_to_model(mine, 'QA6-ART-MINE', eolr=EOLR, user='mgr')
    other = db.create_model('QA6-OTHER', 'QA6-SHOE-B', 'mgr')['model_id']
    db.add_art_to_model(other, 'QA6-ART-OTHER', eolr=EOLR, user='mgr')
    # ★夾具修正 2026-10-10(依 BT-28~BT-32 + C-1390;夜間工單回歸):本測試的 D1 帶 post_marking_std/post_heat_std 寬欄值,
    #   原本靠『裁斷機預設六組』。ie_row 現在對『沒有該組的 Model』寫 post 值回 422(⑨第5條),所以夾具要像 manager 的設定動作一樣先建這兩組。
    #   只加組;不動任何斷言與期望值(P-5 仍是『分派後 ed1 存得進去 = 200』)。
    _cx = sqlite3.connect(WORK)
    for _m in (mine, other):
        for _i, (_k, _nm) in enumerate((('post_marking', '印线/画线'), ('post_heat', '热压')), start=1):
            _cx.execute('INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,legacy_key,active) VALUES(?,?,?,?,?,?,1)', (_m, 'cutting', '裁斷機', _i, _nm, _k))
    _cx.commit(); _cx.close()
    empty = db.create_model('QA6-EMPTY', 'QA6-SHOE-C', 'mgr')['model_id']   # 完全沒填的段
    db.add_art_to_model(empty, 'QA6-ART-EMPTY', eolr=EOLR, user='mgr')
    # ★底下**一個 ART 都沒有**的 Model：專門走 `user_is_assigned_model()` 的 fail-closed 分支。
    #   （紅向第一輪抓到的洞：原本三個 Model 全都掛了 ART，`not hids` 那條分支從未被走到
    #     → 把它改成 fail-open 竟然全綠 ＝ 那段防護當時根本沒有被測。）
    noart = db.create_model('QA6-NOART', 'QA6-SHOE-D', 'mgr')['model_id']
    db.assign_model_to_user(mine, ids['ed1'], user='mgr')
    db.assign_model_to_user(empty, ids['ed1'], user='mgr')
    return db, mine, other, empty, noart, ids


def main():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(WORK + s)
        except OSError:
            pass
    db, MINE, OTHER, EMPTY, NOART, IDS = setup()
    port = freeport(); base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=WORK, ATLAS_PORT=str(port),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    print('=' * 96)
    print('Q-A 第 6 項 前置：四條未修項逐條收斂　port %d　EOLR=%d' % (port, EOLR))
    print('=' * 96)

    # ═══════ U-3 先跑：它是**純靜態**檢查，刻意排在起服務之前 ═══════
    # ★紅向 ④ 實得教訓：U-3 原本排在 P0 之後。種一條反斜線路由會讓 serve.py 起不來，
    #   測試在走到 U-3 前就整個炸掉 → **守衛本身反而沒有執行**，紅向抽掉它也看不到 U-3 轉紅。
    #   「壞掉的東西讓檢查它的人跑不起來」是最糟的失效形狀：看起來只是服務掛了。
    #   ∴ 不依賴服務的檢查一律排在最前面。
    print('\n-- U-3（靜態，先於起服務）--')
    src = io.open(os.path.join(FB, 'app.py'), encoding='utf-8').read()
    bad_routes, n_routes = [], 0
    for node in ast.walk(ast.parse(src)):
        if (isinstance(node, ast.Call)
                and getattr(node.func, 'attr', None) == 'route'
                and node.args and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)):
            n_routes += 1
            v = node.args[0].value
            if '\\' in v or any(ord(c) < 32 for c in v):
                bad_routes.append((node.lineno, v))
    ck('U-3 ★機械守衛：全檔 route 路徑 0 條含反斜線/控制字元（帳上那個病不准真的發生）',
       n_routes > 0 and not bad_routes,
       '掃到 %d 條路由，違規 %r' % (n_routes, bad_routes))

    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ck('P0 隔離 serve.py 起得來（否則以下全是空測）', wait_health(base), base)
        mgr = login(base, 'mgr', 'qa6pass2026')
        ed1 = login(base, 'ed1', 'qa6pass2026')
        ro = login(base, 'ro', 'qa6pass2026')

        # ═══════ ① unassign：帳說「不可達」，實得可達 → 轉成回歸守衛 ═══════
        print('\n-- ① unassign 端點（交接單記為「反斜線 → 不可達」；實得＝帳錯）--')
        hid = db.get_assigned_header_ids(IDS['ed1'])[0]
        st, bd = call(base, '/api/ie/%d/unassign' % hid, 'POST', {'user_id': IDS['ed1']}, mgr)
        ck('U-1 ★unassign 端點可達（HTTP 200，不是 404/405）', st == 200,
           'HTTP %s %s' % (st, bd.strip()[:80]))
        after = db.get_assigned_header_ids(IDS['ed1'])
        ck('U-1b ★而且真的解除了分派（不是回 200 卻沒做事）', hid not in after,
           'ed1 分派 header：%r（呼叫前含 %d）' % (after, hid))
        db.set_ie_assignment(hid, IDS['ed1'])          # 還原，後面要用

        st404, _ = call(base, '/api/qa6_no_such_endpoint_at_all', 'GET', None, mgr)
        ck('U-2 對照組：真的不存在的端點會回 404（證明 U-1 的 200 有鑑別力）',
           st404 == 404, '實得 HTTP %s' % st404)

        stna, bdna = call(base, '/api/models', 'GET')   # 不帶 cookie
        ck('U-4 未登入打 /api/* 回 401 JSON（`_require_login` 的 "/api/" 前綴判斷真的生效）',
           stna == 401 and 'ok' in bdna, 'HTTP %s %s' % (stna, bdna.strip()[:80]))

        # ═══════ ② editor 只能編輯派給自己的（F-032 後端閘）═══════
        print('\n-- ② editor 對「沒分派給自己」的 Model 不得寫入（F-032）--')
        st, _ = call(base, '/api/model/%d/ie_row' % MINE, 'PUT',
                     dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                          part_name='本人的', **D1), ed1)
        ck('P-1 前提：ed1 對【有分派給自己】的 Model 存得進去（閘門不是把人全擋掉）',
           st == 200 and db_row(MINE) is not None, 'HTTP %s；DB %r' % (st, db_row(MINE)))

        st, bd = call(base, '/api/model/%d/ie_row' % OTHER, 'PUT',
                      dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                           part_name='別人的', **D1), ed1)
        ck('P-2 ★★ed1 對【沒分派給自己】的 Model PUT → 403', st == 403,
           'HTTP %s %s' % (st, bd.strip()[:90]))
        ck('P-2b ★★而且 DB 一個字都沒寫進去（403 不能只是嘴上拒絕）',
           db_row(OTHER) is None, 'DB 實得 %r（期望 None）' % (db_row(OTHER),))

        st, _ = call(base, '/api/model/%d/ie_row' % OTHER, 'DELETE',
                     dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1), ed1)
        ck('P-3 ★刪道同樣擋（刪比改更嚴重，不能只守 PUT）', st == 403, 'HTTP %s' % st)

        st, _ = call(base, '/api/model/%d/ie_row' % OTHER, 'PUT',
                     dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                          part_name='主管填的', **D1), mgr)
        ck('P-4 對照組：manager 對同一個 Model 存得進去（只擋 data_entry，不是擋所有人）',
           st == 200 and db_row(OTHER) is not None, 'HTTP %s；DB %r' % (st, db_row(OTHER)))

        db.assign_model_to_user(OTHER, IDS['ed1'], user='mgr')
        st, _ = call(base, '/api/model/%d/ie_row' % OTHER, 'PUT',
                     dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                          part_name='分派後', **D1), ed1)
        ck('P-5 ★對照組：主管分派之後 ed1 就存得進去了（閘門依分派，不是永遠拒絕）',
           st == 200, 'HTTP %s' % st)

        st, _ = call(base, '/api/model/%d/ie_row' % MINE, 'PUT',
                     dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                          part_name='唯讀想改', **D1), ro)
        ck('P-6 read_only 仍然 403（既有 `_require_editplus` 沒被弄壞）', st == 403,
           'HTTP %s' % st)

        # ★fail-closed 分支：Model 底下一個 ART 都沒有 → 沒有任何 header → 查不到分派。
        #   「查不到」在權限判斷必須當**沒有權限**；寫成 fail-open 就是把破洞留在
        #   最不顯眼的地方（紅向 ①-c 專門抽這一條）。
        st, bd = call(base, '/api/model/%d/ie_row' % NOART, 'PUT',
                      dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                           part_name='沒有ART的', **D1), ed1)
        ck('P-7 ★★fail-closed：Model 底下沒有任何 ART（查不到分派）→ 仍是 403，不是放行',
           st == 403, 'HTTP %s %s' % (st, bd.strip()[:70]))
        ck('P-7b ★而且 DB 沒有被寫進去', db_row(NOART) is None,
           'DB 實得 %r（期望 None）' % (db_row(NOART),))

        # ═══════ ③ 兩條路徑的段小計必須是同一個數 ═══════
        print('\n-- ③ 列表頁 vs 編輯頁：同一個段只准有一個數字（D-42 單一表述）--')
        call(base, '/api/model/%d/ie_row' % MINE, 'PUT',
             dict(eolr=EOLR, segment='cutting', zone='裁斷機', seq=1,
                  part_name='本人的', actual_operators=AC_BODY,
                  post_marking_act=AC_MARK, **D1), ed1)
        sheet = db.get_model_ie_sheet(MINE, EOLR, 'cutting')
        lst = db.list_ie_models()
        blk = [b for b in lst['models'] if b['model_id'] == MINE][0]
        r60 = [r for r in blk['rows'] if r['eolr'] == EOLR][0]
        s_th, l_th = sheet.get('seg_theory'), r60['theory'].get('cutting')
        s_ac, l_ac = sheet.get('seg_actual'), r60['actual'].get('cutting')

        ck('T-1 ★編輯頁 seg_theory ＝ F-047 口徑 %s（本體 36 ＋ 印线 120 ＋ 热压 60）÷60'
           % EXP_THEORY, s_th is not None and abs(s_th - EXP_THEORY) < 1e-9,
           '實得 %r' % s_th)
        ck('T-2 ★★列表頁 theory[cutting] ＝ 同一個數（修前實得 None）',
           l_th is not None and abs(l_th - EXP_THEORY) < 1e-9, '實得 %r' % l_th)
        ck('T-3 ★兩條路徑逐格相等（不是「兩邊都錯得一樣」——T-1 已釘死期望值）',
           s_th is not None and l_th is not None and abs(s_th - l_th) < 1e-9,
           'sheet=%r list=%r' % (s_th, l_th))
        ck('T-4 seg_ie_sec ＝ %s 秒' % EXP_IE_SEC,
           sheet.get('seg_ie_sec') is not None
           and abs(sheet['seg_ie_sec'] - EXP_IE_SEC) < 1e-9,
           '實得 %r' % sheet.get('seg_ie_sec'))
        ck('T-5 實際人數同口徑：兩條路徑都 ＝ %s（本體 %s ＋ 印线 %s，M032）'
           % (EXP_ACTUAL, AC_BODY, AC_MARK),
           s_ac is not None and l_ac is not None
           and abs(s_ac - EXP_ACTUAL) < 1e-9 and abs(l_ac - EXP_ACTUAL) < 1e-9,
           'sheet=%r list=%r' % (s_ac, l_ac))

        # ★★C-637（2026-08-18）：★這裡取列的方式【改了】—— ★不是缺陷，是★判準過期。
        #   ★舊寫法 `[r for r in rows if r['eolr'] == EOLR][0]` 預設「每個 Model 都有
        #   60/120 兩列」；★而 BT-16／C-100 已定案「EOLR 版本由操作員存檔時選擇、
        #   系統不自動生成」⇒ ★完全沒填過的 EMPTY 此刻 **0 版** ⇒ ★總表畫【一列、
        #   eolr = None】。★舊寫法在這種 Model 上會 IndexError（★實得：本輪抓到）。
        #   ★T-6 要驗的東西★沒有變：★沒填過的段回 None，★不是 0。
        eblk = [b for b in lst['models'] if b['model_id'] == EMPTY][0]
        e60 = eblk['rows'][0]
        ck('T-6 ★對照組：完全沒填過的段回 None 不是 0（沒填≠0 個人，補 0 會編出假數字）',
           len(eblk['rows']) == 1 and e60['eolr'] is None
           and e60['theory'].get('cutting') is None and e60['actual'].get('cutting') is None,
           '★0 版 → 列數 %d（★應 1）、EOLR %r（★應 None）；theory=%r actual=%r'
           % (len(eblk['rows']), e60['eolr'], e60['theory'].get('cutting'),
              e60['actual'].get('cutting')))

        # ═══════ ④ F-073 取代 F-072：生産目標整欄移出 IE 表 ═══════
        # ★沿革（不改寫歷史，只更新現行口徑）：F-049 判裁斷段沒這欄 → F-051 改判為排程表取值
        #   → F-072 令四分區補回 → **F-073（Jim 2026-08-04，依 F-062）整個移出全部段**。
        #   F-072 整條失效。本節原本斷言「欄組真的含生産目標」，現在**方向相反**。
        print('\n-- ④ F-073 取代 F-072：生産目標整欄移出 IE 表（機械複驗，不重造）--')
        lock = io.open(os.path.join(ROOT, '00_HANDOFF', '00_FOUNDATION_LOCK.md'),
                       encoding='utf-8').read()
        ck('F-1 地基檔有 F-073，且明記 F-072 整條失效',
           'F-073' in lock and 'F-072' in lock and '失效' in lock)
        cols = db.get_zone_cols('cutting', '裁斷機')
        ck('F-2 ★裁斷機欄組**不含**「生産目標」（F-073：月度資料不進地基，加回去必紅）',
           not any('生産目標' in str(c) or 'production_target' in str(c) for c in cols),
           '欄組 %d 欄 = %s' % (len(cols), list(cols)))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=8)
        except Exception:
            srv.kill()
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('Q-A 第 6 項前置 四條收斂結果： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
