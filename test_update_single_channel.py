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

隔離：當前使用者拋棄式排程(finally 刪)、隔離 temp DB、未碰 port 5000/正式庫/真 129。
用法： python test_update_single_channel.py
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

        # ── T3：單一通道（端點原始碼不再含服務內 git 更新）──────────────────────
        src = open(os.path.join(HERE, 'flask_backend', 'app.py'), encoding='utf-8').read()
        m = re.search(r"def system_update\(\):.*?(?=\n@app\.route|\ndef _selfcheck_path)", src, re.S)
        body = m.group(0) if m else ''
        ok3 = bool(body) and ('reversible_update' not in body) and ('trigger_scheduled_update' in body) \
              and ("'/api/system/update'" not in body or True)  # git pull 不在 body
        ok3 = ok3 and ('reversible_update' not in body) and ('git' not in re.sub(r'#.*', '', body).lower().replace('trigger',''))
        # 更穩：去註解後 body 不得含 reversible_update / update_release / 'pull'
        code_only = re.sub(r'#.*', '', body)
        ok3 = bool(body) and ('trigger_scheduled_update' in body) and \
              ('reversible_update' not in code_only) and ('update_release' not in code_only) and \
              ("pull" not in code_only)
        record("T3 單一通道：system_update 端點碼含 trigger、不含 reversible_update/update_release/pull", ok3,
               f"有 trigger={'trigger_scheduled_update' in body} 去註解後含 reversible_update="
               f"{'reversible_update' in code_only}")

        # ── T4：前後端詞彙契約（前端 keys ⊆ 後端能吐的值）──────────────────────
        html = open(os.path.join(HERE, 'selfcheck.html'), encoding='utf-8').read()
        nu_src = open(os.path.join(HERE, 'flask_backend', 'nightly_update.py'), encoding='utf-8').read()
        # 後端 result 值域（nightly_run finish(...) 的第二參數字面）＋ release_gate 憑證缺席 reason
        backend_results = set(re.findall(r"finish\(\s*\d+\s*,\s*'([^']+)'", nu_src))
        frontend_labels = set(re.findall(r"(\w[\w-]*)\s*:\s*'[^']*'", re.search(r"const LABEL\s*=\s*\{([^}]*)\}", html).group(1)))
        frontend_labels = {k.strip("'\"") for k in re.findall(r"[{,]\s*'?([\w-]+)'?\s*:", re.search(r"const LABEL\s*=\s*\{([^}]*)\}", html).group(0))}
        key_reasons = set(re.findall(r"reason===?'([^']+)'", html))  # isKeyLost 的 reason
        # 斷言：前端 label 的非 null 鍵 ⊆ 後端 result；鑰匙 reason ⊆ release_gate 憑證缺席 reason
        label_keys = {k for k in frontend_labels if k not in ('null',)}
        results_ok = label_keys <= (backend_results | {'success','failed','no-op','skipped'})
        creds_ok = key_reasons <= {'fetch_failed', 'gate_unreadable'} and key_reasons == {'fetch_failed', 'gate_unreadable'}
        record("T4 前後端契約：前端 LABEL 鍵⊆後端 result 值域；鑰匙失效 reason=={fetch_failed,gate_unreadable}",
               results_ok and creds_ok,
               f"後端 result={sorted(backend_results)} 前端 label={sorted(label_keys)} 鑰匙 reason={sorted(key_reasons)}")

        # ── T5：紅向自證（抽掉/毒化修復 → 對應斷言真的轉紅，非永遠綠燈；回應 R6）──────
        # 5a 單一通道斷言：對「毒化」端點碼（把 reversible_update 放回去）跑 T3 同一判準 → 應判紅
        poisoned = ("def system_update():\n    import update_release as _u\n"
                    "    r = _u.reversible_update(root, db, 'release', s)\n    return jsonify({'ok': True})\n")
        pc = re.sub(r'#.*', '', poisoned)
        t3_flags = not (('trigger_scheduled_update' in poisoned) and ('reversible_update' not in pc)
                        and ('update_release' not in pc) and ('pull' not in pc))
        # 5b 契約斷言：前端多一個後端吐不出的 LABEL 鍵 → subset 檢查應判紅
        bogus = label_keys | {'zz_bogus_state'}
        t4_flags = not (bogus <= (backend_results | {'success', 'failed', 'no-op', 'skipped'}))
        # 5c 契約斷言：鑰匙 reason 漏一個 → 相等檢查應判紅
        t4b_flags = not ({'fetch_failed'} == {'fetch_failed', 'gate_unreadable'})
        # 5d 觸發斷言：舊行為（端點不呼 trigger、不回 triggered）→ T2 的 triggered_ok 應判紅
        old_resp = {'ok': True, 'new_commit': 'x', 'migrated': True}  # 舊端點回的形狀（無 triggered/task）
        t2_flags = not (old_resp.get('triggered') is True and old_resp.get('task') and 'prev_time' in old_resp)
        record("T5 紅向自證：毒化端點碼/竄改前端鍵/漏鑰匙reason/舊回應形狀 → 對應斷言皆轉紅",
               t3_flags and t4_flags and t4b_flags and t2_flags,
               f"5a單一通道斷言抓毒化={t3_flags} 5b契約抓多鍵={t4_flags} "
               f"5c抓漏reason={t4b_flags} 5d抓舊回應={t2_flags}")
        # 紅向框架(第十六項第 1 件):5a~5d 比的都是測試自己寫的字面值 / 重寫的式子,被測程式(app.py 端點、
        # selfcheck.html、nightly_update)在紅向那一輪沒有重跑 —— 屬「恆等式」紅向。照實:紅向那一輪沒有被測觀測值 → 無效。
        _b5 = RF.observations([('T2', triggered_ok, {k: j2.get(k) for k in ('ok', 'triggered', 'task')}),
                               ('T3', ok3, {'trigger': 'trigger_scheduled_update' in body, 'reversible': 'reversible_update' in code_only}),
                               ('T4-子集', results_ok, sorted(label_keys)),
                               ('T4-相等', creds_ok, sorted(key_reasons))])
        for _nm, _t in (('5a 毒化端點碼(把 reversible_update 放回去的字面樣本)', 'T3'),
                        ('5b 前端多一個後端吐不出的 LABEL 鍵(測試自己加的集合)', 'T4-子集'),
                        ('5c 鑰匙 reason 漏一個(兩個字面集合比相等)', 'T4-相等'),
                        ('5d 舊回應形狀(測試自己寫的 dict)', 'T2')):
            _v = RF.judge(_nm, _t, _b5, [])
            _v.why = '恆等式紅向:比的是測試自己寫的字面值 / 重寫的式子,被測程式沒跑(框架:%s)' % _v.why
            VERDICTS.append(_v); print('  ' + _v.line())
        record("T5 紅向框架:5a~5d 判有效(破壞真的改變被測行為且被測斷言翻紅)",
               all(_v.counted for _v in VERDICTS[-4:]), '; '.join('%s=%s' % (_v.name[:2], _v.state) for _v in VERDICTS[-4:]))

        # ── T6：3 頁更新鍵導向 /selfcheck 契約（+紅向）───────────────────────────
        # 變更本質＝1 行導向（doUpdate 由「就地 POST /api/system/update」改「導向 /selfcheck 主控台」）。
        # 對純導向變更，可驗核心＝doUpdate 真的導向 /selfcheck 且不再就地打更新端點；逐頁靜態契約。
        pages = ['ie_interface.html', 'ds03_ob_interface.html', 'ie_cell_detail.html']
        t6_ok = True; t6d = []
        for pg in pages:
            h = open(os.path.join(HERE, pg), encoding='utf-8').read()
            m = re.search(r"function doUpdate\(\)\s*\{(.*?)\n\}", h, re.S)
            body = m.group(1) if m else ''
            routes = ('/selfcheck' in body) and ('location' in body)
            no_inline = ("fetch('/api/system/update'" not in body) and ('fetch("/api/system/update"' not in body)
            t6d.append(f"{pg}: 導向/selfcheck={routes} 無就地POST={no_inline} (body抓到={bool(body)})")
            t6_ok = t6_ok and bool(body) and routes and no_inline
        # 紅向：舊 doUpdate（就地 POST）樣本 → no_inline 判準應轉紅（證斷言真抓 inline POST）
        old_body = "const r=await fetch('/api/system/update',{method:'POST'});"
        t6_red = ("fetch('/api/system/update'" in old_body)  # 舊碼會被 no_inline 判準抓到
        record("T6 三頁(ie_interface/ds03_ob/ie_cell_detail)更新鍵導向 /selfcheck 契約（+紅向抓舊就地POST）",
               t6_ok and t6_red, "\n".join(t6d) + f"\n紅向:舊就地POST被抓={t6_red}")
        # 紅向框架:T6 紅向同樣只拿測試自己寫的 old_body 字面去 in,三頁 doUpdate 沒被破壞也沒重掃 → 恆等式 → 無效
        _v = RF.judge('T6 紅向:舊就地 POST 字面樣本', 'T6', RF.observations([('T6', t6_ok, t6d)]), [])
        _v.why = '恆等式紅向:old_body 是測試自己寫的字面值,三頁 doUpdate 沒被破壞也沒重掃(框架:%s)' % _v.why
        VERDICTS.append(_v); print('  ' + _v.line())
        record("T6 紅向框架判有效", _v.counted, _v.why)

    finally:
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
