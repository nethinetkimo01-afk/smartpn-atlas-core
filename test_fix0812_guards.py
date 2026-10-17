# -*- coding: utf-8 -*-
r"""2026-08-12 補閘三處 ＋ J-11 路徑② 的斷言與紅向實證。

被驗的兩批：
  G  三處補閘（中樞指示收回後重排）
       G1 `/admin`（頁面級）            → `_require_manager`
       G2 `/api/ds02/upload`            → `_require_manager`
       G3 `/api/ds01/upload`            → `_require_manager`
  J11 Jim 2026-08-12 裁定「manager 不能改 IE 工序數字」的**路徑②**
       `/api/model/<id>/ie_row` PUT ／ `ie_rows` POST ／ `ie_row` DELETE
       `_require_editplus`（含 manager）→ `_require_ie_editor`（manager 403）
       ＋ 畫面層 `ie_model_edit.html` 的 `READONLY` 一併收 manager

## 對照組是這份測試的重點（不是附加項）

★J-11 的每一支都驗**兩個角色**：
   `manager` → **403**（裁定要的）
   `data_entry`（**且已分派**）→ **不是 403**（證明擋的是 manager，不是把所有人擋掉）
  只驗前者的話，一支 `return 403` 的壞閘會全綠 —— 那不是權限正確，是功能死了。
  ★本 repo 實得：`/api/ie/assignments_by_user` 就曾經整支掛 `_require_manager`
  → 編輯者查自己的分派也 403，F-031 在 API 層根本不可能成立（C-007c E-2b）。

★G 三支同樣配對照組：`read_only` → 403、`manager` → 不是 403。

用法：
    python test_fix0812_guards.py           # 綠向 + 紅向
    python test_fix0812_guards.py --green   # 只跑綠向（不動任何檔案）
"""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

# ★共用基礎設施從既有那支 import，不複製一份（D-42：同一件事不留兩份實作）
from test_fix0812_four import RF, tagless, rf_red, rf_dump, Server, Cli, FB, APP, nl, rd, wr  # noqa: E402

PW_ = 'guard0812pass'
R = []
MODEL_EDIT = os.path.join(ROOT, 'ie_model_edit.html')


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def seed(dbpath):
    """隔離庫 ＋ 四種角色 ＋ 一個 Model（含 ART）＋ 把該 Model 分派給 data_entry。

    ★分派這一步不能省：`_require_model_assigned` 對 `data_entry` 會驗分派，
      沒分派的話對照組會拿到 403，而那個 403 **不是** J-11 這條閘造成的 ——
      對照組一旦誤紅，會讓人以為「連 editor 都被擋了」而回頭把閘改鬆。
    """
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(dbpath + s)
        except OSError:
            pass
    code = (
        'import os,sqlite3,sys,json\n'
        'sys.path.insert(0,%r)\n'
        'os.environ["ATLAS_DB"]=%r\n'
        'import database as db, migrate\n'
        'db.init_db()\n'
        'c=sqlite3.connect(%r); migrate.apply_all(c,verbose=False); c.commit(); c.close()\n'
        'db.create_user("g8adm","陳管理","admin",%r)\n'
        'db.create_user("g8mgr","王經理","manager",%r)\n'
        'db.create_user("g8ed","林編輯","data_entry",%r)\n'
        'db.create_user("g8ro","黃唯讀","read_only",%r)\n'
        'mid=(db.create_model("G8-M1","G8-SHOE",user="g8adm") or {}).get("model_id")\n'
        'db.add_art_to_model(mid,"G8-ART-1",eolr=60,user="g8adm")\n'
        'c=sqlite3.connect(%r); c.row_factory=sqlite3.Row\n'
        'hid=c.execute("SELECT header_id FROM ob_articles WHERE model_id=?",(mid,)).fetchone()[0]\n'
        'uid=c.execute("SELECT id FROM sys_users WHERE username=?",("g8ed",)).fetchone()[0]\n'
        'c.close()\n'
        'db.set_ie_assignment(hid, uid)\n'
        'print("SEED:"+json.dumps({"model_id":mid,"header_id":hid,"ed_uid":uid,'
        '"assigned":db.user_is_assigned_model(mid,uid)}))\n'
        % (FB, dbpath, dbpath, PW_, PW_, PW_, PW_, dbpath)
    )
    import subprocess
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=240)
    out = (r.stdout or '') + (r.stderr or '')
    info = None
    for ln in out.split('\n'):
        if ln.startswith('SEED:'):
            info = json.loads(ln[5:])
    return info, out


def cli(base, user):
    c = Cli(base)
    st, _ = c.login(user, PW_)
    return c, st


def _req(c, method, path, body=None):
    import urllib.request
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(c.base + path, data=data,
                                 headers={'Content-Type': 'application/json'}, method=method)
    return c._do(req)


def probe_G(base, tag):
    """三處補閘：read_only 應 403、manager 應不是 403。"""
    ro, s1 = cli(base, 'g8ro')
    mg, s2 = cli(base, 'g8mgr')
    pre = (s1 == 200 and s2 == 200)
    out = {}
    # G1 頁面級（GET）
    out['G1_ro'] = _req(ro, 'GET', '/admin')[0]
    out['G1_mg'] = _req(mg, 'GET', '/admin')[0]
    # G2/G3 上傳（帶真的 multipart，不送空 body —— 空 body 會在 400 就返回，
    #        那樣「沒拿到 403」可能只是根本沒走到閘）
    for k, p in (('G2', '/api/ds02/upload'), ('G3', '/api/ds01/upload')):
        out[k + '_ro'] = ro.post_xlsx(p)[0]
        out[k + '_mg'] = mg.post_xlsx(p)[0]
    d = ('[%s] 前提 login(ro)=%s login(mgr)=%s ｜ ' % (tag, s1, s2) +
         ' ｜ '.join('%s ro=%s mgr=%s' % (k, out[k + '_ro'], out[k + '_mg']) for k in ('G1', 'G2', 'G3')))
    return pre, out, d


def probe_J11(base, mid, tag):
    """路徑②三支：manager 應 403、data_entry(已分派) 應不是 403。"""
    mg, s1 = cli(base, 'g8mgr')
    ed, s2 = cli(base, 'g8ed')
    pre = (s1 == 200 and s2 == 200)
    row = {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1,
           'part_name': 'G8-PART', 'normal_time': 12.0, 'allowance_pct': 10.0}
    calls = [
        ('PUT', 'PUT', '/api/model/%d/ie_row' % mid, row),
        ('POST', 'POST', '/api/model/%d/ie_rows' % mid, {'eolr': 60, 'segment': 'cutting', 'rows': [row]}),
        ('DELETE', 'DELETE', '/api/model/%d/ie_row' % mid,
         {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷機', 'seq': 1}),
    ]
    out = {}
    for name, m, p, b in calls:
        out[name + '_mg'] = _req(mg, m, p, b)
        out[name + '_ed'] = _req(ed, m, p, b)
    d = ('[%s] 前提 login(mgr)=%s login(ed)=%s ｜ ' % (tag, s1, s2) +
         ' ｜ '.join('%s mgr=%s%s ed=%s' % (n, out[n + '_mg'][0],
                                            ('「%s」' % _err(out[n + '_mg'][1])) if out[n + '_mg'][0] == 403 else '',
                                            out[n + '_ed'][0]) for n, _m, _p, _b in calls))
    mgr_all_403 = all(out[n + '_mg'][0] == 403 for n, _m, _p, _b in calls)
    ed_none_403 = all(out[n + '_ed'][0] != 403 for n, _m, _p, _b in calls)
    return pre, mgr_all_403, ed_none_403, d


def _err(body):
    try:
        return json.loads(body).get('error', '')[:40]
    except Exception:
        return body.strip()[:40]


def probe_front(base, tag):
    """畫面層：manager 開 /ie-edit 時，儲存鈕必須不可見（F-013②：看不到，不是點了被擋）。"""
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            for who, key in (('g8mgr', 'mgr'), ('g8ed', 'ed')):
                ctx = br.new_context(viewport={'width': 1400, 'height': 900})
                pg = ctx.new_page()
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.evaluate("""async () => { await fetch('/api/login',{method:'POST',
                    headers:{'Content-Type':'application/json'},
                    body:JSON.stringify({username:'%s',password:'%s'})}); }""" % (who, PW_))
                pg.goto(base + '/ie-edit?model_id=%s&eolr=60&segment=cutting' % MID, wait_until='networkidle')
                pg.wait_for_timeout(900)
                # ★AF 修(2026-10-17):合約已改 —— 10_SPEC.md(M1_IE)8-4-23 ⑤㈡ L8545-8546 逐字:
                #   「【存檔】/【另存新檔】/【送審】三顆★節點數 0(15-6a-2-c【二】:❌ = 入口節點數 0,**不是** display:none)」;
                #   產品 ie_model_edit.html C-1233 在 READONLY 時 `.remove()` 那顆鈕。舊探測只認 display:none,
                #   節點被拿掉時回 None → 正向就紅。改量【可見的 #btn-save 節點數】;前提改成「頁首畫得出來」(#btn-back 在)。
                out[key] = pg.evaluate(
                    "() => { if(!document.getElementById('btn-back')) return null;"
                    " return [...document.querySelectorAll('#btn-save')]"
                    ".filter(b => getComputedStyle(b).display !== 'none').length; }")
                ctx.close()
        finally:
            br.close()
    d = '[%s] 儲存鈕可見節點數 manager=%s ／ data_entry=%s（前者應 0、後者應 1）' % (tag, out.get('mgr'), out.get('ed'))
    return (out.get('mgr') is not None and out.get('ed') is not None), (out.get('mgr') == 0), (out.get('ed') == 1), d


# ══ 突變（紅向）══════════════════════════════════════════════════════════════
MUT = {
    # ★AF 修(2026-10-17):三處錨點 0 次 —— 閘還在,只是長相變了:
    #   G1 `/admin` 擋下改回 `_deny_page()`(C-972 / 43-6);G2/G3 收緊成 `_require_manager_only()`
    #   (權限總表第 36a 列:檔案匯入只有 manager)。錨點改指向現行那道閘。
    'G1': (APP,
           "def admin_page():\n    err = _require_manager()\n    if err: return _deny_page()   # C-972 / 43-6\n",
           "def admin_page():\n"),
    # ★G2／G3 的錨點必須含**該端點獨有**的那行註解。
    #   `err = _require_manager()\n    if err: return err` 這兩行在 app.py 裡出現數十次，
    #   拿它當錨點等於讓 replace 去猜要換哪一支（test_fix0812_four.py 的 R-F1 就是這樣
    #   把突變套到 /api/ds04/import 上，跑出一條紅得莫名其妙的紅）。
    'G2': (APP,
           '    #     `_require_manager`。同一件事（上傳 xlsx 覆寫主檔）不該兩條路兩種答案。\n'
           '    err = _require_manager_only()\n    if err: return err\n',
           '    #     `_require_manager`。同一件事（上傳 xlsx 覆寫主檔）不該兩條路兩種答案。\n'),
    'G3': (APP,
           '    #   —— 原無任何 `_require_*`，read_only 可覆寫主檔。\n'
           '    err = _require_manager_only()\n    if err: return err\n',
           '    #   —— 原無任何 `_require_*`，read_only 可覆寫主檔。\n'),
    # ★J11 不走這張表 —— 見下方 mutate_j11()（函式域限定，不靠全檔命中數）。
    # ★AF 修(2026-10-17):C-938(10_SPEC 8-4-10)把 admin 移出可編輯集合,判準現為 `['data_entry']`;舊錨點 0 次。
    'FRONT': (MODEL_EDIT,
              "READONLY = !me.user || !['data_entry'].includes(me.user.role);",
              "READONLY = !me.user || me.user.role==='read_only';"),
}


def mutate(key, expect_n=1):
    """紅向框架機制層:錨點要恰好命中 expect_n 處(寫死的期望值)、換了要變,否則 RF.RedInvalid。"""
    p, new, old = MUT[key]
    orig = rd(p)
    new, old = nl(new, orig), nl(old, orig)
    wr(p, RF.replace_n(orig, new, old, expect_n))
    return orig, p


# ══ J11 的突變：函式域限定 ═══════════════════════════════════════════════════
# ★為什麼不用上面那張表（實得 2026-08-12）：
#   原本靠「全檔 `err = _require_ie_editor()` 恰好命中 3 次」當錨點。U23 修正
#   （403 先於 404）在 `/api/ie/cell/save` 補了**第 4 個**呼叫點（app.py L820），
#   命中數 3→4 → `mutate()` 直接 RuntimeError，**整支測試在紅向段炸掉，
#   連前面已經跑綠的 30 幾項都拿不到 report()**（看起來像整組壞了，其實產品沒問題）。
#   「3」從來就不是判準 —— 判準是「**這三支端點各自有一道閘**」。
#   全檔計數是**快照**，別處一加閘就腐爛；函式域計數是**不變式**。
# ∴ 逐函式限定：每支函式域內必須**恰好 1 個**呼叫點（多或少都當紅），
#   別處再加幾道閘都不影響本條。
J11_FUNCS = ('api_model_ie_row', 'api_model_ie_rows_batch', 'api_model_ie_row_delete')
J11_CALL = 'err = _require_ie_editor()'
J11_CALL_OLD = 'err = _require_editplus()'


def _func_span(text, name):
    """回 (start, end)：`def <name>(` 行首 → 下一個頂層 `@app.route`／`def ` 之前。

    ★`(` 不可省：少了它 `api_model_ie_row` 會同時吃到 `api_model_ie_row_delete`。
    """
    key = '\ndef %s(' % name
    i = text.find(key)
    if i < 0:
        raise RF.RedInvalid('找不到函式 %s —— 端點被改名或刪了，本條失效' % name)
    if text.count(key) != 1:
        raise RF.RedInvalid('函式 %s 定義出現 %d 次(要恰好 1 次)' % (name, text.count(key)))
    s = i + 1
    e = len(text)
    for nxt in ('\n@app.route', '\ndef '):
        k = text.find(nxt, s + 1)
        if 0 <= k < e:
            e = k
    return s, e


def mutate_j11():
    """把三支端點的 `_require_ie_editor` 換回 `_require_editplus`（白名單含 manager）。

    ★不是換成不存在的名字 —— 那會變成 NameError→500，「非 403」是**炸出來的**，
      證不了「閘鬆掉會放 manager 進來」。`_require_editplus` 真的存在（app.py L162），
      所以這個突變是**回到 J-11 修正前的真實行為**。
    """
    orig = rd(APP)
    call, old = nl(J11_CALL, orig), nl(J11_CALL_OLD, orig)
    out = orig
    for fn in J11_FUNCS:
        s, e = _func_span(out, fn)
        seg = out[s:e]
        out = out[:s] + RF.replace_once(seg, call, old) + out[e:]   # 函式域內恰好 1 處(紅向框架機制層)
    wr(APP, out)
    return orig, APP


MID = None


VERDICTS = []


def main():
    global MID
    green_only = '--green' in sys.argv
    dbp = os.path.join(tempfile.gettempdir(), 'guard0812_%d.db' % os.getpid())
    print('=' * 100)
    print('2026-08-12 補閘三處 ＋ J-11 路徑②：綠向 + 紅向')
    print('隔離庫：%s' % dbp)
    print('=' * 100)
    info, log = seed(dbp)
    ck('P-0 前提：隔離庫 ＋ 四角色 ＋ Model ＋ **分派已生效**', bool(info) and info.get('assigned') is True,
       (json.dumps(info, ensure_ascii=False) if info else log.strip()[:250]))
    if not info:
        return 2
    MID = info['model_id']

    srv = Server(dbp)
    try:
        print('\n── 綠向（修正已套上） ──────────────────────────────────────────')
        ck('P-1 前提：隔離 serve.py 起得來', srv.start(), srv.base)

        pre, out, d = probe_G(srv.base, '綠')
        BASE = [('G1_ro', out['G1_ro'] == 403, out['G1_ro']), ('G2_ro', out['G2_ro'] == 403, out['G2_ro']),
                ('G3_ro', out['G3_ro'] == 403, out['G3_ro'])]   # 紅向框架:正向觀測值 = read_only 實得 HTTP 碼
        ck('G 前提：兩個角色都登得進去', pre, d)
        ck('G1  read_only 開 /admin → 403', out['G1_ro'] == 403)
        ck('G1  對照組 manager 開 /admin → 不是 403', out['G1_mg'] != 403)
        ck('G2  read_only 打 /api/ds02/upload → 403', out['G2_ro'] == 403)
        ck('G2  對照組 manager → 不是 403', out['G2_mg'] != 403)
        ck('G3  read_only 打 /api/ds01/upload → 403', out['G3_ro'] == 403)
        ck('G3  對照組 manager → 不是 403', out['G3_mg'] != 403)

        pre, a, b, d = probe_J11(srv.base, MID, '綠')
        BASE += [('J11-a', a, tagless(d)), ('J11-b', b, tagless(d))]
        ck('J11 前提：manager 與 data_entry 都登得進去', pre, d)
        ck('J11-a  manager 打 ie_row PUT／ie_rows POST／ie_row DELETE → **三支全 403**', a)
        ck('J11-b  對照組 data_entry(已分派) → 三支**全都不是 403**（證不是擋所有人）', b)

        pre, a, b, d = probe_front(srv.base, '綠')
        BASE += [('J11-c', a, tagless(d)), ('J11-d', b, tagless(d))]
        base_obs = RF.observations(BASE)
        ck('J11 畫面 前提：兩個角色的編輯頁頁首都畫得出來（#btn-back 在）', pre, d)
        ck('J11-c  manager 開 /ie-edit → 儲存鈕**看不到**（F-013②）', a)
        ck('J11-d  對照組 data_entry → 儲存鈕**看得到**', b)
        srv.stop()

        if green_only:
            return report()

        print('\n── 紅向：逐項抽掉修正，該條必須轉紅 ────────────────────────────')
        def run_g(k, ctrl):
            def run():
                sv = Server(dbp)
                try:
                    ck('R-%s 前提：server 起得來' % k, sv.start())
                    _pre, o2, d2 = probe_G(sv.base, '紅' + k)
                    print('        └─ %s' % d2)
                    if ctrl:
                        ck('R-%s  對照：%s 仍 403（證這條紅是這一處，不是整台壞了）' % (k, '／'.join(ctrl)),
                           all(o2[c + '_ro'] == 403 for c in ctrl))
                    return [(g + '_ro', o2[g + '_ro'] == 403, o2[g + '_ro']) for g in ('G1', 'G2', 'G3')]
                finally:
                    sv.stop()
            return run
        rf_red('R-G1 抽掉 /admin 的閘', 'G1_ro', base_obs, lambda: mutate('G1'), run_g('G1', []), ck, VERDICTS)
        rf_red('R-G2 抽掉 ds02/upload 的閘', 'G2_ro', base_obs, lambda: mutate('G2'), run_g('G2', ['G1', 'G3']), ck, VERDICTS)
        rf_red('R-G3 抽掉 ds01/upload 的閘', 'G3_ro', base_obs, lambda: mutate('G3'), run_g('G3', ['G1', 'G2']), ck, VERDICTS)

        # J11（三支一起換回 _require_editplus；函式域限定，見 mutate_j11）
        def run_j11():
            sv = Server(dbp)
            try:
                ck('R-J11 前提：server 起得來', sv.start())
                _pre, a2, b2, d2 = probe_J11(sv.base, MID, '紅J11')
                print('        └─ %s' % d2)
                ck('R-J11  對照組 data_entry 仍不是 403（證這條紅是 manager 那一格）', b2)
                return [('J11-a', a2, tagless(d2)), ('J11-b', b2, tagless(d2))]
            finally:
                sv.stop()
        rf_red('R-J11 換回 _require_editplus', 'J11-a', base_obs, mutate_j11, run_j11, ck, VERDICTS)

        # 畫面層
        def run_front():
            sv = Server(dbp)
            try:
                ck('R-FRONT 前提：server 起得來', sv.start())
                _pre, a2, b2, d2 = probe_front(sv.base, '紅FRONT')
                print('        └─ %s' % d2)
                ck('R-FRONT  對照組 data_entry 仍看得到', b2)
                return [('J11-c', a2, tagless(d2)), ('J11-d', b2, tagless(d2))]
            finally:
                sv.stop()
        rf_red('R-FRONT READONLY 改回只擋 read_only', 'J11-c', base_obs, lambda: mutate('FRONT'), run_front, ck, VERDICTS)

        print('\n── 還原後複驗 ──────────────────────────────────────────────────')
        s6 = Server(dbp); ck('P-2 前提：還原後 server 起得來', s6.start())
        _pre, out6, d6 = probe_G(s6.base, '還原')
        ck('G 還原後  三處 read_only 全 403、manager 全非 403',
           out6['G1_ro'] == out6['G2_ro'] == out6['G3_ro'] == 403 and
           out6['G1_mg'] != 403 and out6['G2_mg'] != 403 and out6['G3_mg'] != 403, d6)
        _pre, a, b, d = probe_J11(s6.base, MID, '還原')
        ck('J11 還原後  manager 全 403 ＋ data_entry 全非 403', a and b, d)
        _pre, a, b, d = probe_front(s6.base, '還原')
        ck('J11 畫面 還原後  manager 看不到、data_entry 看得到', a and b, d)
        s6.stop()
    finally:
        srv.stop()
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(dbp + s)
            except OSError:
                pass
    return report()


def report():
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 100)
    if VERDICTS:
        print('紅向框架:' + RF.summary(VERDICTS))
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 100)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    _rc = main()
    rf_dump(os.environ.get('RF_REPORT'), VERDICTS)
    sys.exit(_rc)
