# -*- coding: utf-8 -*-
"""更新鍵單一通道化 — 驗收（中樞 2026-07-20 四項缺口的 delta 驗證）。

本檔只驗**本批改動**（端點觸發路徑＋前後端契約＋單一通道）；更新鏈四場景（成功/已最新/
中途失敗退回指紋不變/憑證缺席）由既有 test_d48_nightly_drill.py 33/33 覆蓋（nightly_run 未動）。

真根因（中樞）：舊 /api/system/update 在服務身分內跑 git → 無憑證必失敗。本批改為觸發 D-48
ie5 排程（有憑證）跑同一條鏈；前端輪詢 /api/system/selfcheck 顯示。

驗項：
  T1 未註冊排程 → 端點 503 blocked_by=trigger（明講，不靜默當成功）
  T2 真 schtasks 機制鏡像：註冊拋棄式排程(當前使用者)→ 端點觸發(schtasks /run)→ 排程真的跑並
     寫出新 selfcheck → 端點回 triggered+prev_time、輪詢見得到新結果（按鍵→觸發→結果可輪詢，全鏈真跑）
  T3 單一通道：/api/system/update 端點原始碼不再含 reversible_update / 服務內 git pull
  T4 前後端詞彙契約：前端 isKeyLost 的 reason 與 LABEL 的 result 鍵，皆在 nightly_run 真能吐的值域內
  ★未驗項（鏡像模不到，收案）：SYSTEM→ie5 的 /it 跨身分觸發、/it 需 ie5 已登入才跑、補鑰匙 UI 在真 129。

  T2-端點 端點觸發路徑（不建排程）：只把 nightly_update 模組裡的 subprocess 換成假 schtasks（/run 回 rc=0、
     其餘指令一律拒絕），端點 system_update 與 trigger_scheduled_update 本體照真跑。
  T6 三頁 doUpdate 導向 /selfcheck、不就地 POST。

紅向(紅向框架 tools/redframe.py;2026-10-17 修理隊 C 改造):破壞一律下在產品碼上,同一支判準重跑,交框架判 ——
  5a app.py system_update 換回 reversible_update(RF.replace_once 改 app.py 原文)→ T3
  5b selfcheck.html LABEL 多一個後端吐不出的鍵(改 selfcheck.html 原文)→ T4-子集
  5c selfcheck.html isKeyLost 漏 gate_unreadable(改 selfcheck.html 原文)→ T4-相等
  5d app.py system_update 退回舊回應形狀(改 app.py 原文中的函式 → 編譯 → 換掉 view function 真打端點)→ T2-端點
     (另跑一輪「未改原文照樣編譯換上」當對照組,觀測值必須與正向完全相同,證明換函式機制本身不改行為)
  T6r ie_interface.html doUpdate 換回就地 POST(改 ie_interface.html 原文)→ T6

隔離：當前使用者拋棄式排程(finally 刪)、隔離 temp DB、未碰 port 5000/正式庫/真 129。
用法： python test_update_single_channel.py                 （含 T2 真 schtasks 鏡像:會建拋棄式排程）
       python test_update_single_channel.py --no-real-sched （沙箱:不建/不刪任何排程;T2 列未驗,其餘照跑）
"""
import os, sys, json, time, tempfile, subprocess, sqlite3, re
try: sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'flask_backend'))
os.environ['SKIP_SCHEMA_GUARD'] = '1'
os.environ.setdefault('ATLAS_DB', os.path.join(tempfile.mkdtemp(prefix='upd_'), 'a.db'))

import database as db
import nightly_update as nu
from app import app

SCPATH = os.path.join(HERE, 'flask_backend', 'data', 'nightly_selfcheck.json')
TASK   = 'atlas_update_single_channel_test'      # ★固定名(C-1458:排程白名單逐名,不得用 pid 之類動態名)
sys.path.insert(0, os.path.join(HERE, 'flask_backend'))
import sched_guard as sg                                  # noqa: E402
os.environ['ATLAS_SCHED_LEDGER'] = os.path.join(tempfile.gettempdir(), 'atlas_update_single_channel_sched_ledger.jsonl')


def _sg_run(a):
    return subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace', timeout=60)

sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF                                     # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []

REAL_SCHED = '--no-real-sched' not in sys.argv   # 沙箱:不建/不刪任何排程

RESULTS = []
def record(t, ok, d=""):
    RESULTS.append((t, ok)); print(f"\n{'[PASS]' if ok else '[FAIL]'} — {t}")
    for ln in str(d).splitlines():
        if ln.strip(): print("     " + ln)

def _client_as(role):
    db.init_db()
    try: db.create_user('mgr_t', 'MgrT', role, 'm123')
    except Exception: pass
    uid = sqlite3.connect(db.DB_PATH).execute("SELECT id FROM sys_users WHERE username='mgr_t'").fetchone()
    app.secret_key = app.secret_key or 'test'
    cl = app.test_client()
    if uid:
        with cl.session_transaction() as s: s['user_id'] = uid[0]
    return cl

def main():
    # 快照 selfcheck（測後還原/清）
    prev_file = None
    if os.path.isfile(SCPATH):
        prev_file = open(SCPATH, encoding='utf-8').read()
    cl = _client_as('manager')

    try:
        # ── T1：未註冊排程 → 端點 503 明講 ─────────────────────────────────────
        nu.NIGHTLY_TASK_NAME = 'SmartPN-NOEXIST-%d' % os.getpid()
        r = cl.post('/api/system/update')
        j = r.get_json() or {}
        ok1 = (r.status_code == 503 and j.get('ok') is False and j.get('blocked_by') == 'trigger'
               and 'schtasks' in (j.get('error') or '').lower() and j.get('service') == 'running')
        record("T1 未註冊排程→端點 503 blocked_by=trigger 明講(不靜默當成功)、服務照跑", ok1,
               f"status={r.status_code} ok={j.get('ok')} blocked_by={j.get('blocked_by')} err={str(j.get('error'))[:90]}")

        if REAL_SCHED:
            # ── T2：真 schtasks 機制鏡像（註冊→端點觸發→排程真跑寫結果→輪詢見得到）─────
            # 拋棄式排程的動作＝寫一筆 success selfcheck（模擬 nightly_run 完成）。當前使用者、免提權。
            # ★用全路徑 python + 腳本檔（避開排程環境無 shim PATH）；bat 內單引號路徑，免 /tr 雙引號地獄。
            pyf = os.path.join(tempfile.gettempdir(), 'upd_task_%d.py' % os.getpid())
            with open(pyf, 'w', encoding='utf-8') as f:
                f.write(
                    "import json,datetime,os\n"
                    "p=r'''%s'''\n"
                    "os.makedirs(os.path.dirname(p),exist_ok=True)\n"
                    "json.dump({'latest':{'result':'success','ok':True,'reason':'',\n"
                    " 'time':datetime.datetime.now().strftime('%%Y-%%m-%%d %%H:%%M:%%S.%%f'),\n"
                    " 'new_commit':'mirror_sha','local_commit':'mirror_sha','detail':'mirror throwaway task'},\n"
                    " 'history':[]}, open(p,'w',encoding='utf-8'))\n" % SCPATH
                )
            bat = os.path.join(tempfile.gettempdir(), 'upd_task_%d.bat' % os.getpid())
            with open(bat, 'w', encoding='utf-8') as f:
                f.write('@echo off\r\n"%s" "%s"\r\n' % (sys.executable, pyf))
            # 建拋棄式排程（/sc ONCE 未來時間；不真等它，靠 /run 立即觸發）
            cr, _refused, _msg = sg.create_task(_sg_run, ['schtasks', '/create', '/tn', TASK, '/tr', '"%s"' % bat,
                                                           '/sc', 'ONCE', '/st', '23:59', '/f'], who='test_update_single_channel')
            if _refused:
                raise AssertionError(_msg)
            registered = cr.returncode == 0
            # 清掉舊 selfcheck 以便偵測「新結果」
            if os.path.isfile(SCPATH): os.remove(SCPATH)
            prev_snapshot = nu.read_selfcheck_latest(SCPATH)   # None
            nu.NIGHTLY_TASK_NAME = TASK
            r2 = cl.post('/api/system/update')
            j2 = r2.get_json() or {}
            triggered_ok = (r2.status_code == 200 and j2.get('ok') is True and j2.get('triggered') is True
                            and j2.get('task') == TASK and 'prev_time' in j2)
            # 輪詢：排程 /run 非同步 → 等 selfcheck 出現新 latest（模擬前端輪詢）
            seen = None
            for _ in range(30):  # ~15s
                time.sleep(0.5)
                lt = nu.read_selfcheck_latest(SCPATH)
                if lt and lt.get('time'):
                    seen = lt; break
            polled_ok = bool(seen and seen.get('result') == 'success' and seen.get('new_commit') == 'mirror_sha')
            record("T2 真 schtasks 鏡像：註冊→端點 schtasks /run 觸發→排程真跑寫結果→輪詢見新 success",
                   registered and triggered_ok and polled_ok,
                   f"registered={registered} 端點triggered={triggered_ok}(ok={j2.get('ok')} task={j2.get('task')}) "
                   f"輪詢見結果={polled_ok}(result={ (seen or {}).get('result') })")
        else:
            print("\n[未驗] — T2 真 schtasks 鏡像:--no-real-sched 沙箱模式不建排程,本輪未跑(端點觸發路徑由 T2-端點 真跑)")

        # ── 讀產品原文(T3/T4/T6 的判準與紅向都吃這幾份原文;紅向在原文上 RF.replace_once 下破壞,同一支判準重跑)──
        app_src = open(os.path.join(HERE, 'flask_backend', 'app.py'), encoding='utf-8').read()
        html = open(os.path.join(HERE, 'selfcheck.html'), encoding='utf-8').read()
        nu_src = open(os.path.join(HERE, 'flask_backend', 'nightly_update.py'), encoding='utf-8').read()
        pages = ['ie_interface.html', 'ds03_ob_interface.html', 'ie_cell_detail.html']
        page_src = {pg: open(os.path.join(HERE, pg), encoding='utf-8').read() for pg in pages}

        def check_t3(src):
            m = re.search(r"def system_update\(\):.*?(?=\n@app\.route|\ndef _selfcheck_path)", src, re.S)
            body = m.group(0) if m else ''
            code_only = re.sub(r'#.*', '', body)
            flags = {'body': bool(body), 'trigger': 'trigger_scheduled_update' in body,
                     'reversible': 'reversible_update' in code_only, 'update_release': 'update_release' in code_only,
                     'pull': 'pull' in code_only}
            ok = flags['body'] and flags['trigger'] and not (flags['reversible'] or flags['update_release'] or flags['pull'])
            return ok, flags

        def check_t4(html_s, nu_s):
            backend_results = set(re.findall(r"finish\(\s*\d+\s*,\s*'([^']+)'", nu_s))
            mlab = re.search(r"const LABEL\s*=\s*\{([^}]*)\}", html_s)
            frontend_labels = {k.strip("'\"") for k in re.findall(r"[{,]\s*'?([\w-]+)'?\s*:", mlab.group(0))} if mlab else set()
            key_reasons = set(re.findall(r"reason===?'([^']+)'", html_s))  # isKeyLost 的 reason
            label_keys = {k for k in frontend_labels if k not in ('null',)}
            results_ok = bool(label_keys) and label_keys <= (backend_results | {'success', 'failed', 'no-op', 'skipped'})
            creds_ok = key_reasons == {'fetch_failed', 'gate_unreadable'}
            return results_ok, creds_ok, sorted(backend_results), sorted(label_keys), sorted(key_reasons)

        def check_t6(srcs):
            ok_all, det = True, []
            for pg in pages:
                m = re.search(r"function doUpdate\(\)\s*\{(.*?)\n\}", srcs[pg], re.S)
                body = m.group(1) if m else ''
                routes = ('/selfcheck' in body) and ('location' in body)
                no_inline = ("fetch('/api/system/update'" not in body) and ('fetch("/api/system/update"' not in body)
                det.append(f"{pg}: 導向/selfcheck={routes} 無就地POST={no_inline} (body抓到={bool(body)})")
                ok_all = ok_all and bool(body) and routes and no_inline
            return ok_all, det

        # ── T2-端點：端點觸發路徑真跑(不建排程)──────────────────────────────────
        # 只換 nightly_update 模組裡的 subprocess:schtasks /run 回 rc=0,其他指令一律拒絕(防誤建/誤刪排程)。
        # 端點 system_update、nu.trigger_scheduled_update、nu.read_selfcheck_latest 全是產品本體。
        FAKE_TASK = 'atlas_fake_trigger_never_registered'
        calls = []

        def _fake_run(argv, **kw):
            calls.append(list(argv))
            if list(argv[:2]) != ['schtasks', '/run']:
                raise AssertionError('假 schtasks 只接受 /run,拒絕:%r' % (argv,))
            return subprocess.CompletedProcess(argv, 0, 'SUCCESS: fake run', '')

        import types
        ep = next((r.endpoint for r in app.url_map.iter_rules() if r.rule == '/api/system/update'), None)
        orig_view = app.view_functions.get(ep)

        def hit_endpoint():
            del calls[:]
            real_sp = nu.subprocess
            nu.subprocess = types.SimpleNamespace(run=_fake_run, CompletedProcess=subprocess.CompletedProcess)
            nu.NIGHTLY_TASK_NAME = FAKE_TASK
            try:
                rr = cl.post('/api/system/update')
            finally:
                nu.subprocess = real_sp
            jj = rr.get_json() or {}
            obs = {'status': rr.status_code, 'ok': jj.get('ok'), 'triggered': jj.get('triggered'),
                   'task': jj.get('task'), 'has_prev_time': 'prev_time' in jj, 'poll': jj.get('poll'),
                   'schtasks_calls': [c[:2] for c in calls]}
            ok = (rr.status_code == 200 and jj.get('ok') is True and jj.get('triggered') is True
                  and jj.get('task') == FAKE_TASK and 'prev_time' in jj and len(calls) == 1)
            return ok, obs

        def compile_view(src_fn):
            """把 app.py 原文中的 system_update 函式(可能已被破壞)編譯在 app 模組的 globals 副本裡,換上 view function。"""
            import app as app_mod
            ns = dict(app_mod.__dict__)
            exec(compile(src_fn, 'app.py:system_update(紅向編譯)', 'exec'), ns)
            fn = ns['system_update']
            if fn is orig_view:
                raise RF.RedInvalid('破壞沒下成功:view function 仍是原物件')
            app.view_functions[ep] = fn

        m_fn = re.search(r"def system_update\(\):.*?(?=\n# ── D-48|\ndef _selfcheck_path)", app_src, re.S)
        fn_src = m_fn.group(0) if m_fn else ''
        t2e_ok, t2e_obs = hit_endpoint()
        record("T2-端點 端點觸發路徑真跑(假 schtasks /run rc=0、不建排程):回 triggered/task/prev_time、只呼一次 /run",
               t2e_ok, json.dumps(t2e_obs, ensure_ascii=False))

        # ── T3：單一通道（端點原始碼不再含服務內 git 更新）──────────────────────
        ok3, f3 = check_t3(app_src)
        record("T3 單一通道：system_update 端點碼含 trigger、不含 reversible_update/update_release/pull", ok3, f"{f3}")

        # ── T4：前後端詞彙契約（前端 keys ⊆ 後端能吐的值）──────────────────────
        results_ok, creds_ok, br_, lk_, kr_ = check_t4(html, nu_src)
        record("T4 前後端契約：前端 LABEL 鍵⊆後端 result 值域；鑰匙失效 reason=={fetch_failed,gate_unreadable}",
               results_ok and creds_ok, f"後端 result={br_} 前端 label={lk_} 鑰匙 reason={kr_}")

        # ── T6：3 頁更新鍵導向 /selfcheck 契約 ───────────────────────────────────
        t6_ok, t6d = check_t6(page_src)
        record("T6 三頁(ie_interface/ds03_ob/ie_cell_detail)更新鍵導向 /selfcheck 契約", t6_ok, "\n".join(t6d))

        def obs_all(app_s, html_s, nu_s, pg_s, t2e):
            o3, fl3 = check_t3(app_s)
            r4, c4, _b, lk, kr = check_t4(html_s, nu_s)
            o6, d6 = check_t6(pg_s)
            return [('T2-端點', t2e[0], t2e[1]), ('T3', o3, fl3), ('T4-子集', r4, lk), ('T4-相等', c4, kr), ('T6', o6, d6)]

        base = RF.observations(obs_all(app_src, html, nu_src, page_src, (t2e_ok, t2e_obs)))

        # ── T5：紅向(破壞下在產品原文上,同一支判準重跑,交框架判)──────────────────
        def red_text(name, target, which, old, new):
            mech, res = None, []
            try:
                a_s, h_s, p_s = app_src, html, dict(page_src)
                if which == 'app':
                    a_s = RF.replace_once(app_src, old, new)
                elif which == 'html':
                    h_s = RF.replace_once(html, old, new)
                else:
                    p_s[which] = RF.replace_once(page_src[which], old, new)
                res = obs_all(a_s, h_s, nu_src, p_s, (t2e_ok, t2e_obs))
            except RF.RedInvalid as ex:
                mech = str(ex)
            v = RF.judge(name, target, base, res, mech)
            VERDICTS.append(v); print('  ' + v.line())
            return v

        red_text('5a 毒化端點碼(app.py system_update 換回 reversible_update)', 'T3', 'app',
                 "        ok, detail = _nu.trigger_scheduled_update()\n",
                 "        import update_release as _u\n        ok, detail = _u.reversible_update(os.path.dirname(__file__), db, 'release', scpath)\n")
        red_text('5b 前端多一個後端吐不出的 LABEL 鍵(selfcheck.html 原文)', 'T4-子集', 'html',
                 "skipped:'等待中樞核可', null:'尚無紀錄'};",
                 "skipped:'等待中樞核可', zz_bogus_state:'假狀態', null:'尚無紀錄'};")
        red_text('5c 鑰匙 reason 漏一個(selfcheck.html isKeyLost 拿掉 gate_unreadable)', 'T4-相等', 'html',
                 "|| L.reason==='gate_unreadable')", ")")
        red_text('T6 紅向:ie_interface.html doUpdate 換回就地 POST', 'T6', 'ie_interface.html',
                 "window.location.href = '/selfcheck';",
                 "const r=await fetch('/api/system/update',{method:'POST'});")

        # 5d:改 app.py 原文中的 system_update → 編譯 → 換上 view function → 真打端點
        #     先跑對照組(原文不改照樣編譯換上):觀測值必須與正向完全相同,否則換函式機制本身就會改行為 → 5d 不可信
        ctl_ok, ctl_obs = None, None
        try:
            compile_view(fn_src)
            ctl_ok, ctl_obs = hit_endpoint()
        finally:
            app.view_functions[ep] = orig_view
        ctl_same = RF.observations([('T2-端點', ctl_ok, ctl_obs)]).get('T2-端點') == base.get('T2-端點')
        record("T5 對照組:未改原文照樣編譯換上 → T2-端點觀測值與正向完全相同(換函式機制不改行為)",
               bool(fn_src) and ctl_same, json.dumps(ctl_obs, ensure_ascii=False))
        mech5d, res5d = None, []
        try:
            if not ctl_same:
                raise RF.RedInvalid('對照組觀測值與正向不同,換函式機制本身會改行為')
            bad_fn = RF.replace_once(fn_src, "        return jsonify({'ok': True, 'triggered': True,\n",
                                     "        return jsonify({'ok': True, 'new_commit': 'x', 'migrated': True,\n")
            compile_view(bad_fn)
            o, ob = hit_endpoint()
            res5d = [('T2-端點', o, ob)]
            print('     5d 破壞後端點回:%s' % json.dumps(ob, ensure_ascii=False))
        except RF.RedInvalid as ex:
            mech5d = str(ex)
        finally:
            app.view_functions[ep] = orig_view
        v = RF.judge('5d 端點退回舊回應形狀(app.py system_update 不回 triggered)', 'T2-端點', base, res5d, mech5d)
        VERDICTS.append(v); print('  ' + v.line())
        record("T5 紅向框架:5a/5b/5c/5d/T6 紅向皆判有效(破壞真的改變被測行為且被測斷言翻紅)",
               all(_v.counted for _v in VERDICTS), '; '.join('%s=%s' % (_v.name[:3], _v.state) for _v in VERDICTS))

    finally:
        if REAL_SCHED:
            sg.delete_task(_sg_run, TASK, who='test_update_single_channel')
        for _f in ('bat', 'pyf'):
            try:
                _p = locals().get(_f)
                if _p and os.path.exists(_p): os.remove(_p)
            except Exception: pass
        # 還原 selfcheck 檔
        try:
            if prev_file is not None:
                open(SCPATH, 'w', encoding='utf-8').write(prev_file)
            elif os.path.isfile(SCPATH):
                os.remove(SCPATH)
        except Exception: pass

    p = sum(1 for _, ok in RESULTS if ok); t = len(RESULTS)
    print("\n" + "=" * 66)
    print(f"更新鍵單一通道化驗收：{p}/{t} " + ("GREEN 全綠" if p == t else "RED 有紅"))
    print('紅向框架:' + RF.summary(VERDICTS))
    print("★未驗項（鏡像模不到，收案）：①SYSTEM→ie5 /it 跨身分觸發 ②/it 需 ie5 已登入才跑")
    print("  ③補鑰匙 GitHub 登入 UI 在真 129 — 皆待 129 現場實證。")
    print("=" * 66)
    return 0 if p == t else 1

if __name__ == '__main__':
    sys.exit(main())
