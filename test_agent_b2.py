# -*- coding: utf-8 -*-
"""B 線第二批(工單_20261017_B線_agent骨架與IE總表修正 v2 · 第三項 + 第四項)驗收 —— 在【演練複本】上跑(tools/rehearsal.py),不動 5140。

第三項「來源」欄(規格書修正單_20261006_agent角色 條 4):
  S1 欄位在資料庫存在(ie_review.source、model_ie_process.source)
  S2 在界面上走一次:editor 在編輯頁按「送審」→ manager 在審核頁按「確認通過」;審核記錄頁有「來源」欄,人做的那幾筆顯示帳號名
  S3 歷史資料不得留空白:複本裡兩張表來源欄空白 0 列
  S4 M062:把舊列來源欄弄成空白再跑遷移 → 只有那幾列變「不可考」,其餘一格不動
第四項 agent 查詢記錄表(條 5):
  L1 manager、admin 頁面與 API 進得去;editor、viewer、agent 都 403
  L2 空表顯示「尚無記錄」,不是錯誤也不是空白頁
  L3 admin 在畫面上問一次(合成問題)→ manager 看得到那一筆,五欄(何時 / 誰觸發 / 問什麼 / 讀了哪些資料 / 回答摘要)都有字

用法:python test_agent_b2.py(正向 + 四個紅向)/ --only 正向
"""
import argparse
import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
BACKEND = os.path.join(ROOT, 'flask_backend')
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)

SHOTS = os.environ.get('B2_SHOTS') or os.path.join(tempfile.gettempdir(), 'b2_shots')
R4_HIT = []
FIVE = ('何時', '誰觸發', '問什麼', '讀了哪些資料', '回答摘要')

RED = {
    # 拿掉來源欄的觸發器 → 人做的那一筆來源不再是帳號名
    '紅向R1_來源觸發器拿掉': ("import sqlite3 as _q, os as _o\n_c = _q.connect(_o.environ['ATLAS_DB'])\n"
                        "for _t in ('trg_ie_review_source_ins', 'trg_ie_review_source_upd'):\n    _c.execute('DROP TRIGGER IF EXISTS ' + _t)\n"
                        "_c.commit(); _c.close()\n", 'S2'),
    # M062 不存在 → 空白列留空白
    '紅向R2_M062拿掉': ('', 'S4'),
    # 記錄頁放 editor 進來
    '紅向R3_記錄頁放editor': ("import sys as _s\n_A = _s.modules['app']\n_orig = _A._require_manager\n"
                          "def _rm():\n    u = _A._auth_user()\n    return None if (u and u.get('role') == 'data_entry') else _orig()\n"
                          "_A._require_manager = _rm\n", 'L1'),
    # 空表那一行不畫(= 空白頁)
    '紅向R4_空表不顯示字': ('', 'L2'),
}


def m062_check(src_db, drop_m062):
    """在複本的複本上:把幾列來源欄弄成空白、把 M062 的已套用記錄拿掉,重跑遷移;回 (空白列變不可考?, 其餘列未動?, 細節)。"""
    d = tempfile.mkdtemp(prefix='b2_m062_')
    db = os.path.join(d, 'm062.db')
    try:
        s = sqlite3.connect(src_db)
        t = sqlite3.connect(db)
        s.backup(t)
        s.close()
        ids_p = [r[0] for r in t.execute('SELECT id FROM model_ie_process ORDER BY id LIMIT 3')]
        ids_r = [r[0] for r in t.execute('SELECT id FROM ie_review ORDER BY id LIMIT 2')]
        t.execute("DROP TRIGGER IF EXISTS trg_mip_source_upd")      # 讓 UPDATE source 不被觸發器蓋回去(只在這份暫存庫)
        t.execute("UPDATE model_ie_process SET source='' WHERE id IN (%s)" % ','.join(map(str, ids_p)))
        if ids_r:
            t.execute("UPDATE ie_review SET source='  ' WHERE id IN (%s)" % ','.join(map(str, ids_r)))
        t.execute("DELETE FROM schema_migrations WHERE id='M062'")
        t.commit()

        def fp(c, where):
            h = hashlib.sha256()
            for r in c.execute('SELECT id, source FROM model_ie_process WHERE %s ORDER BY id' % where):
                h.update(repr(r).encode())
            return h.hexdigest()
        others = 'id NOT IN (%s)' % ','.join(map(str, ids_p))
        f0 = fp(t, others)
        t.close()
        code = ('import os,sys\nsys.path.insert(0,%r)\nos.environ["ATLAS_DB"]=%r\nimport migrate\n'
                '%s'
                'migrate.DB=%r\nmigrate.run()\n') % (BACKEND, db, ("migrate.MIGRATIONS[:] = [m for m in migrate.MIGRATIONS if m['id'] != 'M062']\n" if drop_m062 else ''), db)
        r = subprocess.run([sys.executable, '-c', code], capture_output=True, encoding='utf-8', errors='replace',
                           env=dict(os.environ, ATLAS_DB=db, PYTHONIOENCODING='utf-8'), timeout=300)
        t = sqlite3.connect(db)
        gp = [x[0] for x in t.execute('SELECT source FROM model_ie_process WHERE id IN (%s) ORDER BY id' % ','.join(map(str, ids_p)))]
        gr = [x[0] for x in t.execute('SELECT source FROM ie_review WHERE id IN (%s) ORDER BY id' % ','.join(map(str, ids_r)))] if ids_r else []
        f1 = fp(t, others)
        t.close()
        ok_blank = len(gp) == 3 and all(v == '不可考' for v in gp + gr)
        return ok_blank, f0 == f1, (gp, gr, len(ids_r), 'rc=%s' % r.returncode, r.stderr[-300:] if r.returncode else '')
    finally:
        shutil.rmtree(d, ignore_errors=True)


def run(mode, extra=''):
    res = []

    def ck(fid, name, ok, got=''):
        res.append((fid, name, bool(ok), str(got)[:600]))
        print(('  ✓ ' if ok else '  ✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:600]))

    shots = os.path.join(SHOTS, mode)
    os.makedirs(shots, exist_ok=True)
    with Rehearsal(extra_code=extra) as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db
        br = p.chromium.launch()

        def rw(sql, *a):
            c = sqlite3.connect(dbp)
            try:
                r = c.execute(sql, a).fetchall()
                c.commit()
                return r
            finally:
                c.close()

        def newpage():
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            if mode == '紅向R4_空表不顯示字':
                def fix(route):
                    r = route.fetch()
                    t = r.text()
                    old = "<td colspan=\"5\" style=\"color:#aaa\">尚無記錄</td>"
                    if old in t:                     # 403 拒絕頁沒有這一格 → 原樣放行(不在攔截器裡丟例外,否則請求會卡住)
                        R4_HIT.append(1)
                        t = RF.replace_once(t, old, '<td colspan="5"></td>')   # 紅向框架機制層
                    route.fulfill(response=r, body=t)
                pg.route(re.compile(r'/agent-log$'), fix)
            return pg

        def login(user, pw='sim2026'):
            pg = newpage()
            pg.goto(base + '/login')
            pg.fill('#username', user)
            pg.fill('#password', pw)
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|allocation|change-password)'), timeout=20000)
            pg.wait_for_load_state('networkidle')
            return pg

        def api(pg, m, path, body=None):
            return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b===null?undefined:JSON.stringify(b)});
                let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [m, path, body])

        def dlg_ok(pg, n=3):
            for _ in range(n):
                try:
                    pg.wait_for_selector('#atlas-dlg-ok', state='visible', timeout=4000)
                except Exception:
                    return
                pg.click('#atlas-dlg-ok')
                pg.wait_for_timeout(800)

        # ══ 第三項 ══
        cols = {t: [r[1] for r in rw('PRAGMA table_info(%s)' % t)] for t in ('ie_review', 'model_ie_process')}
        ck('S1', '來源欄在資料庫存在:ie_review.source、model_ie_process.source', all('source' in v for v in cols.values()), cols)

        # 界面上走一次送審 → 確認通過
        draft = rw("SELECT id FROM model_ie_stage WHERE model_id=? AND stage_name='演練草稿版' ORDER BY id DESC LIMIT 1", rh.model)[0][0]
        n_rv0 = rw("SELECT COUNT(*) FROM ie_review")[0][0]
        pe = login('editor')
        pe.goto(base + '/ie-edit?model_id=%d&eolr=60&segment=cutting&stage_id=%d' % (rh.model, draft))
        pe.wait_for_selector('#btn-submit-review', state='visible', timeout=20000)
        pe.click('#btn-submit-review')
        dlg_ok(pe)
        pe.wait_for_timeout(2500)
        pe.screenshot(path=os.path.join(shots, 'S2a_editor送審.png'), full_page=False)
        rv = rw("SELECT id, status, submitted_by, source FROM ie_review ORDER BY id DESC LIMIT 1")
        ck('S2a', 'editor 在編輯頁按「送審」→ ie_review 多一筆 pending、送審人 editor、來源 = editor',
           rw("SELECT COUNT(*) FROM ie_review")[0][0] == n_rv0 + 1 and rv and rv[0][1:] == ('pending', 'editor', 'editor'), rv)
        rid = rv[0][0] if rv else 0
        pm = login('manager')
        pm.goto(base + '/ie/reviews')
        pm.wait_for_selector('button.b-ok', timeout=15000)
        pm.locator('button.b-ok').first.click()
        dlg_ok(pm)
        pm.wait_for_timeout(2500)
        rv2 = rw("SELECT status, reviewed_by, source FROM ie_review WHERE id=?", rid)
        pm.goto(base + '/ie/reviews#hist')
        pm.wait_for_timeout(3000)
        heads = pm.evaluate("[...document.querySelectorAll('table.hist th')].map(t=>t.innerText.trim())")
        rows = pm.evaluate("[...document.querySelectorAll('table.hist tbody tr')].map(r=>[...r.cells].map(c=>c.innerText.trim()))")
        pm.screenshot(path=os.path.join(shots, 'S2b_manager審核記錄_來源欄.png'), full_page=True)
        ih, iw = (heads.index('來源') if '來源' in heads else -1), (heads.index('誰') if '誰' in heads else -1)
        human = [r for r in rows if len(r) > max(ih, iw) >= 0 and r[iw] not in ('', '—')]
        bad = [r for r in human if r[ih] != r[iw]]
        ck('S2', 'manager 在審核頁按「確認通過」→ 狀態 approved、審核人 manager、來源 = manager;審核記錄畫面有「來源」欄,人做的 %d 筆來源都 = 該列的帳號(誰)' % len(human),
           rv2 and rv2[0] == ('approved', 'manager', 'manager') and ih >= 0 and human and not bad and any(r[ih] == 'manager' for r in human),
           (rv2, heads, bad[:3], rows[:3]))
        blanks = {t: rw("SELECT COUNT(*) FROM %s WHERE TRIM(COALESCE(source,''))=''" % t)[0][0] for t in ('ie_review', 'model_ie_process')}
        totals = {t: rw("SELECT COUNT(*) FROM %s" % t)[0][0] for t in ('ie_review', 'model_ie_process')}
        dist = rw("SELECT source, COUNT(*) FROM model_ie_process GROUP BY source ORDER BY 2 DESC LIMIT 5")
        ck('S3', '歷史資料來源欄空白 0 列(總列數 %s;model_ie_process 來源前幾名 %s)' % (totals, [(a if a in ('舊系統導入', '系統導入', '不可考', 'editor', 'manager', 'agent') else '(其他帳號)', b) for a, b in dist]),
           all(v == 0 for v in blanks.values()) and totals['model_ie_process'] > 0, blanks)
        ok_blank, ok_rest, info = m062_check(dbp, mode == '紅向R2_M062拿掉')
        ck('S4', 'M062:把 3 列 model_ie_process(與 %s 列 ie_review)來源弄成空白再跑遷移 → 那幾列變「不可考」、其餘列來源逐格不變' % info[2], ok_blank and ok_rest, (ok_blank, ok_rest, info))

        # ══ 第四項 ══
        pa = login('admin')
        pv = login('viewer')
        ag_pw = 'Tmp-Agt-B2-01'
        api(pa, 'POST', '/api/users', {'username': 'agent_b2', 'display_name': 'B2驗收agent', 'role': 'agent', 'password': ag_pw})
        tmp = login('agent_b2', ag_pw)
        api(tmp, 'POST', '/api/me/password', {'old_password': ag_pw, 'new_password': 'Agt-Own-B2-Pass-99'})
        tmp.close()
        pg = login('agent_b2', 'Agt-Own-B2-Pass-99')
        acc = {}
        for n, x in (('admin', pa), ('manager', pm), ('editor', pe), ('viewer', pv), ('agent', pg)):
            acc[n] = (api(x, 'GET', '/api/agent/query_log')['s'], x.goto(base + '/agent-log').status)
        ck('L1', '查詢記錄:admin、manager 頁面與 API 都 200;editor、viewer、agent 都 403',
           acc == {'admin': (200, 200), 'manager': (200, 200), 'editor': (403, 403), 'viewer': (403, 403), 'agent': (403, 403)}, acc)
        rw("DELETE FROM agent_query_log")                       # 空表(只在複本)
        pm.goto(base + '/agent-log')
        pm.wait_for_timeout(2000)
        body = pm.evaluate("document.getElementById('body').innerText.trim()")
        page_txt = pm.evaluate("document.body.innerText")
        pm.screenshot(path=os.path.join(shots, 'L2_manager空表.png'), full_page=True)
        if mode == '紅向R4_空表不顯示字':
            assert R4_HIT, 'R4 破壞沒下成功:agent_log.html 從沒被換到空表那一格'
        ck('L2', '空表:manager 打開記錄頁,表內顯示「尚無記錄」;頁面有標題與五個欄名、沒有錯誤字樣',
           body == '尚無記錄' and all(h in page_txt for h in ('agent 查詢記錄',) + ('時間', '誰觸發', '問什麼', '讀了哪些資料', '回答摘要')) and not re.search('錯誤|失敗|讀不到|Error', page_txt),
           (body, page_txt[:200]))
        # 合成一筆:admin 在畫面上問(問題是合成字串,不含任何真資料)
        pa.goto(base + '/agent-log')
        pa.wait_for_selector('#ask-card', state='visible', timeout=8000)
        pa.fill('#q', 'B2合成問題:目前有幾個 Model?')
        pa.click('#ask')
        pa.wait_for_timeout(2000)
        db_row = rw("SELECT at, triggered_by, question, data_read, answer_summary FROM agent_query_log")
        pm.goto(base + '/agent-log')
        pm.wait_for_timeout(2000)
        cells = pm.evaluate("[...document.querySelectorAll('#body tr')].map(r=>[...r.cells].map(c=>c.innerText.trim()))")
        pm.screenshot(path=os.path.join(shots, 'L3_manager看合成一筆.png'), full_page=True)
        ck('L3', 'admin 在畫面上問一句合成問題 → 庫裡 1 筆;manager 畫面上 1 列、五欄(%s)都有字、誰觸發 = admin、問什麼 = 那一句' % ' / '.join(FIVE),
           len(db_row) == 1 and len(cells) == 1 and len(cells[0]) == 5 and all(cells[0]) and cells[0][1] == 'admin' and cells[0][2] == 'B2合成問題:目前有幾個 Model?',
           (db_row, cells))
        br.close()
    ck('Z', '演練複本用完已刪', getattr(rh, 'gone', False), rh.dir)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only')
    a = ap.parse_args()
    modes = [('正向', '', None)] + [(k, v[0], v[1]) for k, v in RED.items()]
    if a.only:
        modes = [m for m in modes if m[0] == a.only]
    verdict = {}
    VERDICTS, base_obs = [], {}
    for name, extra, expect_red in modes:
        print('=' * 70)
        print('【%s】' % name)
        try:
            res = run(name, extra)
        except Exception as ex:
            print('  ✗ 本段中斷:%s: %s' % (ex.__class__.__name__, str(ex)[:300]))
            res = [('中斷', str(ex)[:300], False, '')]
        fails = [r[0] for r in res if not r[2]]
        if expect_red is None:
            verdict[name] = (not fails, '共 %d 條,通過 %d,沒過 %s' % (len(res), len(res) - len(fails), fails or '0'))
            base_obs = RF.observations(res)
        else:   # 紅向框架:被測觀測值要跟正向不同才算數
            v = RF.judge(name, expect_red, base_obs, res); VERDICTS.append(v); print('  ' + v.line())
            verdict[name] = (v.counted, v.line())
    print('=' * 70)
    for k, (ok, msg) in verdict.items():
        print(('[OK] ' if ok else '[X]  ') + k + ':' + msg)
    print('紅向框架:' + RF.summary(VERDICTS))
    allok = all(v[0] for v in verdict.values())
    print('結論:', 'B 線第二批驗收全過(正向全綠、紅向各自翻紅)' if allok else '不成立')
    sys.exit(0 if allok else 1)


if __name__ == '__main__':
    main()
