# -*- coding: utf-8 -*-
"""_pack_main.py — ME129 雙擊包主鏈（`deploy_129.bat` 唯一會呼叫的東西）。

★★2026-10-15(工單〈安裝目標路徑與開機自啟_129實戰缺陷〉第五項,主鏈去 git 化):
  129 沒有 git —— 本鏈【一次 git 呼叫都沒有】。下文 ①憑證自檢 與 ③D-48 每晚自動更新 schtask 已自主鏈移除
  (前者問 GitHub 鑰匙、後者每晚跑 git pull,在 129 必然失敗;Jim 已於 10-15 10:53 停用該排程)。
  版本識別 = 包名 + MANIFEST sha256。更新改走換版式更新鍵(共享資料夾取包,不走 git)。

＝ `_deploy_129.py` 的部署/回滾鏈（沿用，未改一個位元）＋ 本檔加的四件事：

  ① **憑證自檢**（`_credcheck`）—— 動任何東西之前先問「這台有沒有鑰匙」；沒有就整頁印
     繁中「30 秒補法」、**零動作**退出（碼 4）。舊行為是跑到第 5 步 fetch 才炸 → 回滾 →
     一長串紅字，看起來像「包壞了」，實際是「缺一把鑰匙」。**錯的診斷比沒有診斷更貴。**
  ② **每日備份 schtask**（單型 /f、免提權、不帶 /rl highest）
  ③ **D-48 每晚自動更新 schtask**（`/ru <現場使用者> /it`，非 SYSTEM ＝ 認證根治）
  ④ **更新鍵路徑自動驗證（單一通道版）**—— 見 `verify_update_button`。

★為什麼 ④ 要重寫（這是本次重建的核心，不是潤飾）：
  中樞 2026-07-20 把更新鍵**單一通道化**——`/api/system/update` **不再在服務進程內跑 git**
  （服務身分 ＝ SYSTEM，沒有現場使用者的 GCM 憑證 → `unable to get password` → 更新永遠失敗），
  改成**觸發 D-48 的 ie5 排程**（`schtasks /run`）由它跑同一條可逆安全鏈。
  舊版本包的第 8 步還在斷言「POST 回 200 且 reason=already_current」——那是**單一通道之前**的
  合約。拿舊斷言去驗新碼，結果是**一台部署得好好的機器被印成 [!] 驗證未過**（退出碼 3），
  現場會以為出事。→ 本檔把第 8 步改成驗**真正的新鏈**：
    8-2 GET  /api/system/version_status  → 發佈閘/fetch/憑證鏈通，且判「已是最新」
    8-3 POST /api/system/update          → 單一通道**真的觸發**排程（200 triggered）
    8-4 GET  /api/system/selfcheck 輪詢  → 排程真的跑完並寫下結果（no-op／success）
  ＝ **真按了一次更新鍵，並且看著它跑完**，而不是「打一個端點看它回什麼字」。

★三態退出碼（.bat 依此分流；與舊包同合約，只多一個 4）：
  0  橋到核可版成功 ＋ 兩個 schtask 註冊驗過 ＋ 更新鍵端到端驗過
  3  橋成功（系統已在新版上跑、可照常用），但收尾項（schtask／更新鍵驗證）未全過
  1  橋失敗（已自動回復安全態）／劇本外例外
  2  演練參數誤用
  4  **憑證缺席／連不上 —— 零動作**（螢幕上已印出補法卡）
"""
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request

PACK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PACK)          # 用**本包內**自帶的驅動（自包裹，D-36）
import _deploy_129 as dep         # noqa: E402

# 正式名固定（B1 規格）。★seam：僅供鏡像演練隔離用，Jim 的操作卡上沒有這些變數。
BACKUP_TASK_NAME = os.environ.get('ATLAS_BACKUP_TASK_NAME') or 'Atlas 每日備份'
BACKUP_BAT_REL = os.path.join('flask_backend', 'atlas_backup_task.bat')
# 開機自啟(第三項):本系統自己的名(在 sched_guard.OWN_TASKS 白名單內)。演練 seam 可換名。
AUTOSTART_TASK_NAME = os.environ.get('ATLAS_AUTOSTART_TASK_NAME') or 'Atlas 開機自啟'
EXIT_NO_CRED = 4
# 更新鍵觸發後，等排程把結果寫進自檢頁的上限（秒）。排程是非同步的，等不到 ≠ 失敗，
# 但也**不准當成成功**——等不到就據實記「未取得結果」並用退出碼 3 讓它浮上來。
SELFCHECK_WAIT = int(os.environ.get('ATLAS_SELFCHECK_WAIT') or '300')


class Pack(dep.Deploy):

    def __init__(self, a):
        super().__init__(a)
        self.r['schtask'] = {'ok': None, 'detail': '', 'skipped': False}
        self.r['autostart_scan'] = None
        self.r['autostart'] = {'ok': None, 'detail': ''}
        self.r['selfcheck'] = {'result': None, 'reason': '', 'time': '', 'waited': None}

    # ── S. 每日備份 schtask（單型、免提權；非回滾步）────────────────────────────
    def register_backup_schtask(self):
        """單型註冊「Atlas 每日備份」每日 02:00 → 真 `/query` 驗它註冊上去。

        ★非回滾步：橋接已成功、服務已在新版上跑。因為「備份排程沒註冊上」就把一台**好好的**
          機器回滾掉，是拿確定的好狀態換未知 —— 不做。失敗 → 記警告 + 退出碼 3 讓它浮上來。
        ★不帶 `/rl highest`：129 沒有提權路徑（實得：提權死於首命令 WinError 2）；
          備份跑的是 db_backup.py（讀 DB、寫使用者可寫的備份區），本就不需管理員權限。
        ★`schtasks` 輸出在 129 是 cp950 —— 本函式只斷言 rc 與 **ASCII 子字串**（.bat 檔名），
          故中文糊掉不影響判定。
        """
        self.r['stage'] = 'backup_schtask'
        dep._emit('')
        dep._emit('  ── 註冊每日備份 schtask（單型冪等 /f；免提權）' + '─' * 18)
        bat = os.path.join(self.root, BACKUP_BAT_REL)
        if not os.path.isfile(bat):
            self.r['schtask'] = {'ok': False, 'skipped': False,
                                 'detail': '橋後仍找不到 %s（不像已在核可版上）' % bat}
            self.step('S. 每日備份 schtask', False, self.r['schtask']['detail'])
            self.warn('備份 schtask 未註冊：找不到 %s → 請回報中樞。' % bat)
            return False
        sys.path.insert(0, os.path.join(self.root, 'flask_backend'))      # 橋接之後樹已經在;排程白名單那唯一一份就在樹裡(C-1458)
        import sched_guard as _sg
        create, _refused, _msg = _sg.create_task(
            lambda a: dep.run(a, timeout=120),
            ['schtasks', '/create', '/tn', BACKUP_TASK_NAME, '/tr', '"%s"' % bat, '/sc', 'daily', '/st', '02:00', '/f'],
            who='pack_main.backup_schtask', say=dep._emit)
        if _refused:
            self.r['schtask'] = {'ok': False, 'skipped': False, 'detail': _msg}
            self.step('S-1 註冊 schtask(白名單)', False, _msg)
            self.warn('備份 schtask 名稱不在白名單內,未註冊:%s' % _msg)
            return False
        if create.returncode != 0:
            msg = (create.stderr or create.stdout or '').strip()[-200:]
            self.r['schtask'] = {'ok': False, 'skipped': False,
                                 'detail': 'schtasks /create rc=%s：%s' % (create.returncode, msg)}
            self.step('S-1 註冊 schtask（單型 /f）', False, self.r['schtask']['detail'])
            self.warn('備份 schtask 註冊失敗（rc=%s）→ 服務照跑；請回報中樞。' % create.returncode)
            return False
        self.step('S-1 註冊 schtask（單型 /f，daily 02:00，免提權）', True, BACKUP_TASK_NAME)
        q = dep.run(['schtasks', '/query', '/tn', BACKUP_TASK_NAME, '/fo', 'list', '/v'], timeout=120)
        points_to_bat = 'atlas_backup_task.bat' in (q.stdout or '')
        ok = q.returncode == 0 and points_to_bat
        self.r['schtask'] = {'ok': ok, 'skipped': False,
                             'detail': 'query rc=%s，指向 atlas_backup_task.bat=%s'
                                       % (q.returncode, points_to_bat)}
        self.step('S-2 驗證 schtask 已註冊且指向 atlas_backup_task.bat（真 /query）', ok,
                  self.r['schtask']['detail'])
        if not ok:
            self.warn('備份 schtask 驗證未過（%s）→ 服務照跑；請回報中樞。' % self.r['schtask']['detail'])
        return ok

    # ── A. 本機自啟點清單 + 處置(工單第二項;不用推論,真的列舉)──────────────────
    def scan_autostart(self):
        """列出所有【開機 / 登入】觸發的排程,逐條看動作指向哪一個安裝根:
        指向本次安裝目標 → 保留;指向別處且名字在 C-1458 白名單內(本系統自己註冊的)→ 停用並印出;
        不在白名單 → 只報不動。輸出「本機自啟點清單」:排程名 / 指向路徑 / 身分 / 狀態 / 處置。"""
        self.r['stage'] = 'autostart_scan'
        dep._emit('')
        dep._emit('  ── A. 本機自啟點清單(開機 / 登入觸發的排程,逐條列舉;不靠推論)' + '─' * 6)
        sys.path.insert(0, os.path.join(self.root, 'flask_backend'))
        import sched_guard as _sg
        try:
            tasks = dep.site.list_tasks()
        except Exception as e:                                       # noqa: BLE001
            self.warn('列舉排程失敗:%r → 自啟點清單未產出,請回報。' % (e,))
            return False
        rows = []
        tgt = dep.site.norm(self.root)
        for t in tasks:
            if not set(t['triggers']) & {'boot', 'logon'}:
                continue
            if t['name'].lstrip('\\') == AUTOSTART_TASK_NAME:
                continue
            to = dep.site.task_target(t)
            act = (t.get('command') or '') + ' ' + (t.get('arguments') or '')
            state = '啟用' if t['enabled'] else '停用'
            if to and dep.site.norm(to) == tgt:
                how = '保留(指向本次安裝目標)'
            elif not t['enabled']:
                how = '不動(本來就停用)'
            elif to and _sg.in_whitelist(t['name'].lstrip('\\')):
                q = _sg.disable_task(lambda a: dep.run(a, timeout=120), t['name'].lstrip('\\'), who='pack_main.scan_autostart',
                                     say=dep._emit, require_ledger=False)
                okd = q is not None and getattr(q, 'returncode', 1) == 0
                how = '已停用(白名單內、指向別套 %s)' % to if okd else '停用失敗(白名單內、指向別套)'
                state = '停用' if okd else state
            else:
                how = '只報不動(%s)' % ('不在白名單' if to else '指向不是 Atlas 安裝')
            rows.append((t['name'].lstrip('\\'), to or act.strip()[:80], t.get('user') or '-', state, how))
        self.r['autostart_scan'] = rows
        dep._emit('    | 排程名 | 指向 | 身分 | 狀態 | 處置 |')
        for r_ in rows:
            dep._emit('    | %s | %s | %s | %s | %s |' % r_)
        if not rows:
            dep._emit('    (本機沒有其他開機 / 登入觸發的排程)')
        return self.step('A. 本機自啟點清單 %d 條(逐條列舉 + 依白名單處置)' % len(rows), True,
                         '停用 %d、保留 %d、只報 %d' % (sum('已停用' in x[4] for x in rows), sum('保留' in x[4] for x in rows),
                                                   sum('只報' in x[4] for x in rows)))

    # ── B. 新套註冊開機自啟並驗證(工單第三項)───────────────────────────────
    def register_autostart(self):
        """為【本次安裝目標】註冊開機自啟:動作 = 服務那支 python 跑 <根>\\flask_backend\\boot.py run
        (boot.py 是現行開機進入點:設環境含規格來源 → 前景跑看門狗 → 看門狗起 serve.py)。
        身分 = SYSTEM。依據:服務要在沒人登入時起來;129 舊套「SmartPN IE Server」已實證 SYSTEM + 開機觸發可行;
        註冊需系統管理員 → 安裝開頭 0-2 已檢查提權(停 SYSTEM 起的服務同樣靠這個提權,不互相打架)。
        註冊後立刻 /query /XML 逐欄驗。★依 129部署基準 四-A:不得把「已註冊」寫成「開機會自己跑」。"""
        self.r['stage'] = 'autostart'
        dep._emit('')
        dep._emit('  ── B. 新套註冊開機自啟(SYSTEM / 開機時)+ /query 驗證' + '─' * 14)
        boot = os.path.join(self.root, 'flask_backend', 'boot.py')
        py = self.r.get('python')
        if not os.path.isfile(boot) or not py:
            self.r['autostart'] = {'ok': False, 'detail': '找不到 %s 或服務直譯器' % boot}
            return self.step('B. 開機自啟', False, self.r['autostart']['detail'])
        sys.path.insert(0, os.path.join(self.root, 'flask_backend'))
        import sched_guard as _sg
        drill = os.environ.get('ATLAS_DRILL') == '1' and os.environ.get('ATLAS_ALLOW_NONADMIN') == '1' and not dep.is_admin()
        tr = '"%s" "%s" run' % (py, boot)
        if drill:     # 演練 seam:非管理員無法建 SYSTEM / ONSTART;改目前使用者、一次性觸發,只驗註冊與欄位
            argv = ['schtasks', '/create', '/tn', AUTOSTART_TASK_NAME, '/tr', tr, '/sc', 'once', '/st', '23:59', '/f']   # 不帶 /sd:日期格式隨系統語系而變(實得 yyyy/mm/dd),帶了反而建不起來
            why = '(演練)目前使用者、一次性觸發:只驗註冊與 /query 欄位;SYSTEM + 開機觸發只能在 129 驗'
        else:
            argv = ['schtasks', '/create', '/tn', AUTOSTART_TASK_NAME, '/tr', tr, '/sc', 'onstart', '/ru', 'SYSTEM', '/rl', 'HIGHEST', '/f']
            why = 'SYSTEM:服務要在沒人登入時起來;129 舊套 SmartPN IE Server 已實證 SYSTEM + 開機觸發可行;需提權(0-2 已查)'
        dep._emit('    身分選擇:%s' % why)
        create, refused, msg = _sg.create_task(lambda a: dep.run(a, timeout=120), argv, who='pack_main.autostart', say=dep._emit)
        if refused or create is None or create.returncode != 0:
            d_ = msg if refused else ('rc=%s %s' % (getattr(create, 'returncode', '?'), ((getattr(create, 'stderr', '') or getattr(create, 'stdout', '') or '').strip())[-160:]))
            self.r['autostart'] = {'ok': False, 'detail': d_}
            return self.step('B-1 註冊開機自啟「%s」' % AUTOSTART_TASK_NAME, False, d_)
        self.step('B-1 註冊開機自啟「%s」' % AUTOSTART_TASK_NAME, True, tr)
        t = [x for x in dep.site.list_tasks() if x['name'].lstrip('\\') == AUTOSTART_TASK_NAME]
        if not t:
            self.r['autostart'] = {'ok': False, 'detail': '註冊後 /query 查不到'}
            return self.step('B-2 /query 驗證', False, '註冊後 /query 查不到「%s」' % AUTOSTART_TASK_NAME)
        t = t[0]
        c_cmd = dep.site.norm(t['command'].strip('"')) == dep.site.norm(py)
        c_arg = dep.site.norm(boot) in dep.site.norm(t['arguments'].replace('"', '')) and 'run' in t['arguments']
        c_en = t['enabled']
        c_trig = ('time' in t['triggers'] or 'calendar' in t['triggers']) if drill else ('boot' in t['triggers'])
        c_user = True if drill else (t.get('user') or '').upper() in ('S-1-5-18', 'SYSTEM', 'NT AUTHORITY\\SYSTEM')
        ok = c_cmd and c_arg and c_en and c_trig and c_user
        det = '程式=%s(%s)　參數=%s(%s)　觸發=%s(%s)　身分=%s(%s)　狀態=%s' % (
            t['command'], 'OK' if c_cmd else 'X', t['arguments'], 'OK' if c_arg else 'X', '/'.join(t['triggers']), 'OK' if c_trig else 'X',
            t.get('user') or '-', 'OK' if c_user else 'X', '啟用' if c_en else '停用')
        self.r['autostart'] = {'ok': ok, 'detail': det}
        self.step('B-2 /query /XML 逐欄驗:存在、指向本次目標的 boot.py、身分、觸發、啟用', ok, det)
        dep._emit('    ★已註冊 ≠ 開機會自己跑:需要有人在 129 重開機驗一次服務自己起來(129部署基準 四-A)。')
        return ok

    # ── 8. 更新鍵路徑自動驗證（★單一通道版）──────────────────────────────────
    def _get(self, opener, path):
        req = urllib.request.Request('http://127.0.0.1:%d%s' % (self.port, path), method='GET')
        try:
            with opener.open(req, timeout=60) as resp:
                return resp.status, json.loads(resp.read().decode('utf-8', 'replace'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')
            try:
                return e.code, json.loads(body)
            except Exception:
                return e.code, {'_raw': body[:300]}
        except Exception as e:
            return None, {'_err': repr(e)}

    def verify_update_button(self):
        """**真按一次更新鍵，並看著它跑完**（D-35：把 Jim 的第二個動作變成腳本的動作）。

        單一通道下這條鏈是：
          POST /api/system/update → `schtasks /run` 觸發 ie5 排程 → 排程跑 nightly_update
          → 走可逆安全鏈（發佈閘→備份→pull→migrate→開機守門→起服務）→ 寫 nightly_selfcheck.json
          → 前端／本步輪詢 /api/system/selfcheck 看結果。

        ★三個事實分開判，不合成一個綠紅（R10 口徑）：
          ① 發佈閘/憑證/fetch 鏈通不通（GET version_status）
          ② 更新鍵**觸發**得了嗎（POST update → 200 triggered ＝ 排程在、schtasks 叫得動）
          ③ 排程**真的跑完了嗎**、結果是什麼（輪詢 selfcheck）
        合成一個的話，②的問題（排程沒註冊）會被誤讀成「更新鍵壞了」——而那是錯的診斷。

        ★本步**不觸發回滾**：部署已經成功（程式碼在新版、DB 已 migrate、健康頁 200）。
          驗證沒過就把好機器回滾掉，是拿確定的好狀態換未知的原因。
        """
        self.r['stage'] = 'verify_button'
        dep._emit('')
        dep._emit('  ── 更新鍵路徑自動驗證（單一通道：真按 → 觸發排程 → 等結果）' + '─' * 8)

        import http.cookiejar
        import secrets
        user = 'deploy129_verify'
        pw = secrets.token_urlsafe(24)

        try:
            c = self._sys_user('create', user, pw)
            if "'ok': True" not in (c.stdout or ''):
                return self._verify_fail('建不出臨時驗證帳號：%s'
                                         % ((c.stdout or '') + (c.stderr or '')).strip()[-200:])
            opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            st, body = self._http(opener, '/api/login', {'username': user, 'password': pw})
            if st != 200 or not body.get('ok'):
                return self._verify_fail('臨時帳號登入失敗：status=%s body=%s' % (st, body))
            self.step('8-1 真 HTTP 登入（臨時 manager 帳號）', True, 'status=200')

            # ── ① 換版流程的更新鍵狀態(GET /api/update/status,唯讀;★不走 git、不觸發排程、不輪詢)──
            #    【2026-10-12 中樞 20261012_0940 條 3】129 更新通道不走 git:舊的 8-2 發佈閘/fetch/憑證鏈、8-3 觸發 D-48 夜更、
            #    8-4 輪詢 selfcheck 一律作廢(GitHub 已停用,那條鏈不可能成立)。改驗『換版流程的鈕可用』+『版本由指紋判』。
            st, us = self._get(opener, '/api/update/status')
            okst = (st == 200 and isinstance(us, dict) and us.get('running') is False)
            self.step('8-2 換版流程更新鍵狀態：GET /api/update/status → %s'
                      % ('可用(未在更新中)' if okst else 'HTTP %s' % st), bool(okst),
                      'HTTP %s　running=%s　current=%s　available=%s' % (
                          st, (us or {}).get('running') if isinstance(us, dict) else None,
                          (us or {}).get('current') if isinstance(us, dict) else None,
                          bool((us or {}).get('available')) if isinstance(us, dict) else None))
            # ── ② 版本由 MANIFEST 的程式樹逐檔 sha256 推算的 build 指紋判(不用 git)──
            exp, got = None, None
            try:
                with io.open(os.path.join(dep.PACK, 'MANIFEST.json'), encoding='utf-8') as f:
                    man = json.load(f)
                sys.path.insert(0, os.path.join(self.root, 'flask_backend'))
                import version_info as _vi
                exp = _vi.fingerprint_of({k[5:]: v for k, v in (man.get('files') or {}).items() if k.startswith('tree/')})
                hst, hb = self._get(opener, '/api/health')
                got = (hb or {}).get('build') if isinstance(hb, dict) else None
            except Exception as e:                                   # noqa: BLE001
                self.warn('版本指紋比對出錯:%r' % (e,))
            vok = bool(exp) and exp == got
            self.step('8-3 版本由指紋判(不用 git)：健康頁 build == MANIFEST 程式樹推算指紋', vok,
                      '健康頁 build=%s　MANIFEST 推算=%s' % (got, exp))
            good = bool(okst and vok)
            self.r['verify_button'] = good
            self.r['verify_detail'] = '更新鍵狀態可用=%s；build 指紋相符=%s(換版式,不走 git)' % (okst, vok)
            self.r['gate_aligned'] = bool(vok)
            if not good:
                self.warn('★換版式驗證未全過(%s)——部署已成功、服務照跑、資料不動;請拍照回報。' % self.r['verify_detail'])
            return good
        except Exception as e:
            return self._verify_fail('驗證過程劇本外例外：%r' % e)
        finally:
            try:
                d = self._sys_user('delete', user)
                out = (d.stdout or '')
                gone = 'REMAIN:0' in out
                self.step('8-5 臨時驗證帳號已刪除（斷言殘留數 == 0）', gone,
                          out.strip()[-120:] or (d.stderr or '').strip()[-120:])
                if not gone:
                    self.warn('★臨時帳號 %s 可能仍在 DB 裡 → 請回報中樞手動移除。' % user)
            except Exception as e:
                self.step('8-5 臨時驗證帳號已刪除', False, '刪除時例外：%r' % e)

    # ── 主鏈 ────────────────────────────────────────────────────────────────
    def run_all(self):
        if self.dry:
            dep._emit('[dry-run] deploy_129 會做(不用 git、不連網):偵測 python → 離線裝 wheels（--no-index）→ 用服務那支 python 驗 import →')
            dep._emit('          停服務 → 從包內程式樹逐檔換碼(先備份被換掉的檔)→')
            dep._emit('          me129_first_update --no-git（備份→migrate→烙印→起服務→健康頁 %d）→ 冒煙 → 完整性 → 清 0 byte 垃圾 →' % self.port)
            dep._emit('          註冊每日備份 schtask → 驗換版式更新鍵狀態與 build 指紋')
            dep._emit('          任一核心步失敗 → 自動回復安全態（程式碼逐檔雜湊/DB 指紋/服務存活 == 進場前）+ 非 0')
            self.r['ok'] = True
            self.r['stage'] = 'dry_run'
            return self.r

        if not self.preflight():
            self.r['detail'] = '前置檢查不過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # ── ② 多地備份 ＋ 四項驗證（129_CUTOVER_PLAN 第一部）──
        # ★失敗**不還原**：它跑在停服務與換碼之前，現場一根手指都還沒動。
        if not self.multisite_backup():
            self.r['detail'] = '②多地備份四項驗證未過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # ★★步驟表吃父類的 `core_sequence()`，**不在這裡再抄一份**（R25）。
        #   2026-08-07 實得：這裡原本抄了一份，於是八步在真正的雙擊路徑上是死碼，
        #   而 pack drill 照樣 87/87 全綠。抄一份的代價就是那個綠。
        for fn in self.core_sequence():
            if not fn():
                self.restore(self.r['detail'])
                return self.r

        self.clean_junk()
        self.install_rollback()

        post = dep.fingerprint(self.db)
        self.r['post'] = post
        self.r['ok'] = True
        self.r['stage'] = 'done'
        self.r['detail'] = '換上 %s，%s' % (dep.pack_label(), dep.fp_str(post))

        # 以下皆**非回滾步**（收尾設定 + 驗證）。
        self.register_backup_schtask()
        self.scan_autostart()
        self.register_autostart()
        self.verify_update_button()
        return self.r


def main():
    import argparse
    ap = argparse.ArgumentParser(description='ME129 雙擊包主鏈（現場請改用 deploy_129.bat）')
    ap.add_argument('--root', default=None, help='不給 = 依 _site_detect 偵測現場正在服務的那一套(演練/一鍵安裝會給)')
    ap.add_argument('--confirm', default=None, help='中樞的安裝目標確認檔(安裝目標確認.json)')
    ap.add_argument('--resume', action='store_true', help='一鍵安裝第 4 步續裝(服務是它自己停的;目標已在第 2 步定案,需 --root 與確認檔一致)')
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--port', type=int, default=dep.DEFAULT_PORT)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--simulate-fail', default=None, choices=dep.FAIL_STAGES)
    ap.add_argument('--log', default=os.environ.get('ATLAS_DEPLOY_LOG') or
                    os.path.join(PACK, 'deploy_129_last_run.log'))
    a = ap.parse_args()

    dep._LOG = None
    try:
        dep._LOG = open(a.log, 'w', encoding='utf-8', errors='replace')
    except Exception:
        dep._LOG = None

    if a.simulate_fail and os.environ.get('ATLAS_DRILL') != '1':
        dep._emit('[X] --simulate-fail 是演練參數，需同時設 ATLAS_DRILL=1。正式請跑 deploy_129.bat。')
        return 2

    _emit = dep._emit
    _emit('=' * 74)
    _emit('deploy_129 — ME129 雙擊包（包內程式樹換碼 + 備份排程 + 更新鍵狀態驗證；不用 git、不連網；失敗自動還原）')
    _emit('=' * 74)
    _emit('安裝目標  ：%s' % a.root)
    _emit('DB        ：%s' % (a.db or os.path.join(a.root, 'flask_backend', 'data', 'atlas.db')))
    _emit('本包      ：%s　服務 port：%d' % (dep.pack_label(), a.port))
    mf = os.path.join(PACK, 'MANIFEST.json')
    if os.path.isfile(mf):
        try:
            with open(mf, encoding='utf-8') as f:
                m = json.load(f)
            _emit('          建於 %s，批次 %s' % (m.get('built_at'), m.get('batch') or '-'))
        except Exception:
            pass
    _emit('')

    # ── 0-0 安裝目標偵測(工單第一項):偵測結果與包內預設 / 指定路徑不一致、或機器上有多套 → 停手,什麼都不動 ──
    _emit('  ── 0-0 安裝目標偵測(現場正在服務的是哪一套)' + '─' * 20)
    try:
        det = dep.site.decide(a.port, explicit_root=a.root,
                              confirm_paths=[a.confirm, os.path.join(os.path.dirname(PACK), dep.site.CONFIRM_NAME)],
                              resume=bool(a.resume and a.root))
    except Exception as e:                                           # noqa: BLE001
        _emit('  [X] 偵測過程例外:%r → 停手(什麼都沒動)' % (e,))
        return 5
    for ln in det['lines']:
        _emit(ln)
    if not det['ok']:
        _emit('=' * 74)
        _emit('[X] 停在安裝目標偵測(什麼都沒動):請把這個畫面拍給中樞裁定要裝哪一套。')
        _emit('=' * 74)
        return 5
    a.root = det['root']
    _emit('')

    d = Pack(a)
    try:
        r = d.run_all()
    except Exception as e:
        _emit('')
        _emit('[X] 劇本外的例外：%r' % e)
        if d.r.get('anchor') and d.r.get('stage') not in ('preflight',):
            d.restore('劇本外的例外：%r' % e)
        _emit('=' * 74)
        _emit('[X] 中止。請拍照整個視窗回報，不要再按第二次。')
        return 1

    _emit('')
    _emit('=' * 74)
    if r['ok'] and r['stage'] == 'dry_run':
        return 0
    if r['ok']:
        _emit('[OK] 已換上本包 —— %s' % r['detail'])
        _emit('[OK] 系統已在新版上跑，可以照常使用。')
        sch = r.get('schtask') or {}
        if sch.get('ok'):
            _emit('[OK] 每日備份排程已註冊並驗過（Atlas 每日備份，每天 02:00）。')
        else:
            _emit('[!] 每日備份排程未全過：%s —— 服務照跑，請回報。' % sch.get('detail'))
        _emit('[i] 每晚自動更新(走 git)已自安裝鏈移除;之後更新請用畫面上的更新鍵(共享資料夾取包)。')
        ast_ = r.get('autostart') or {}
        if ast_.get('ok'):
            _emit('[OK] 開機自啟已註冊並以 /query 驗過(%s)。★需要有人重開機驗一次服務自己起來。' % AUTOSTART_TASK_NAME)
        else:
            _emit('[!] 開機自啟未全過:%s —— 服務照跑,請回報。' % ast_.get('detail'))
        if r.get('verify_button'):
            _emit('[OK] 更新鍵與版本:%s' % r.get('verify_detail'))
            if sch.get('ok') and r.get('gate_aligned') and (r.get('autostart') or {}).get('ok'):
                _emit('=' * 74)
                return 0
        else:
            _emit('[!] 更新鍵/版本驗證未全過：%s' % (r.get('verify_detail') or '(無詳情)'))
            _emit('    ★這不代表安裝失敗：程式碼/資料庫/服務都已在新版上，系統可照常使用。')
        _emit('    請拍照整個視窗回報，照常使用系統，不要再按第二次。')
        _emit('=' * 74)
        return 3
    if r['restored'] and r['restore_ok']:
        _emit('[X] 沒有成功 —— 但已自動回復到進場前，系統維持原狀。')
        _emit('    原因：%s' % r['detail'])
        _emit('    請拍照整個視窗回報，不要再按第二次、不要自行修補。')
    elif r['restored']:
        _emit('[X] 失敗，且還原失敗:%s —— 請立刻回報，不要再按第二次。' % '；'.join(r.get('restore_fail') or ['(未列出)']))
        _emit('    原因：%s' % r['detail'])
    else:
        _emit('[X] 中止（還沒動到程式碼/DB，系統維持原狀）：%s' % r['detail'])
    _emit('=' * 74)
    return 1


if __name__ == '__main__':
    sys.exit(main())
