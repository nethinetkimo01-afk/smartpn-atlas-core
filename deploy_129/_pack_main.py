# -*- coding: utf-8 -*-
"""_pack_main.py — ME129 雙擊包主鏈（`deploy_129.bat` 唯一會呼叫的東西）。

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
import json
import os
import sys
import time
import urllib.error
import urllib.request

PACK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PACK)          # 用**本包內**自帶的驅動（自包裹，D-36）
import _deploy_129 as dep         # noqa: E402
import _credcheck as cc           # noqa: E402

# 正式名固定（B1 規格）。★seam：僅供鏡像演練隔離用，Jim 的操作卡上沒有這些變數。
BACKUP_TASK_NAME = os.environ.get('ATLAS_BACKUP_TASK_NAME') or 'Atlas 每日備份'
BACKUP_BAT_REL = os.path.join('flask_backend', 'atlas_backup_task.bat')
EXIT_NO_CRED = 4
# 更新鍵觸發後，等排程把結果寫進自檢頁的上限（秒）。排程是非同步的，等不到 ≠ 失敗，
# 但也**不准當成成功**——等不到就據實記「未取得結果」並用退出碼 3 讓它浮上來。
SELFCHECK_WAIT = int(os.environ.get('ATLAS_SELFCHECK_WAIT') or '300')


class Pack(dep.Deploy):

    def __init__(self, a):
        super().__init__(a)
        self.r['cred'] = {'state': None, 'detail': '', 'secs': None}
        self.r['schtask'] = {'ok': None, 'detail': '', 'skipped': False}
        self.r['nightly_schtask'] = {'ok': None, 'detail': '', 'skipped': False}
        self.r['selfcheck'] = {'result': None, 'reason': '', 'time': '', 'waited': None}

    # ── 0-6. 憑證自檢（★不再阻擋安裝；只查「日後自動更新」能力）──────────────────
    def cred_selfcheck(self):
        """**永遠回 True**（中樞紅字令 2026-07-24 根治）：本次安裝從包內程式樹(tree/)取碼，
        **零網路、零登入、零憑證**——憑證有沒有，**不影響安裝**。

        ★這一步只做一件事：查「**日後**自動更新（D-48 夜更）需要的鑰匙在不在」，並據實記錄。
          有 → 記綠；沒有 → 記一條**警告**（安裝照跑；日後夜更取不到新版時會乾淨失敗、寫自檢頁）。
        ★**舊行為（缺鑰匙就印卡、零動作退出 4）已作廢**：129 現場實戰證實那張卡叫人「移除憑證
          重跑」在非互動情境下**永遠不會彈登入視窗**，指引無效、白費 Jim 力氣（中樞令第 3 點）。
        ★seam（僅 ATLAS_DRILL=1）：`ATLAS_SIM_CRED=no_cred|unreachable|no_git` 強制狀態，供演練
          證「缺鑰匙時安裝照樣完成、只記警告」。
        """
        self.r['stage'] = 'cred'
        dep._emit('')
        dep._emit('  ── 憑證自檢（唯讀；只查日後自動更新的鑰匙，不影響本次安裝）' + '─' * 6)
        sim = os.environ.get('ATLAS_SIM_CRED') if os.environ.get('ATLAS_DRILL') == '1' else None
        if sim:
            state, detail, secs = sim, '（演練）強制狀態 %s' % sim, 0.0
        else:
            state, detail, secs = cc.probe(self.remote, branch=self.branch, cwd=self.root)
        self.r['cred'] = {'state': state, 'detail': detail, 'secs': secs}
        if state == 'ok':
            return self.step('0-6 憑證自檢：日後自動更新的鑰匙在（本次安裝本就不需要它）', True, detail)
        # 缺鑰匙／連不上 → **不阻擋安裝**，只記警告
        self.step('0-6 憑證自檢：%s（不影響本次安裝——碼在包內）' % state, True, detail)
        self.warn('日後自動更新需要 GitHub 鑰匙，這台目前取不到（%s）。**本次安裝照常完成**；'
                  '日後夜更取不到新版時會乾淨失敗並寫進「資料自檢」頁，不會亂動、不會彈窗。' % state)
        self.r['cred_for_update'] = state
        return True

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
        create = dep.run(['schtasks', '/create', '/tn', BACKUP_TASK_NAME, '/tr', '"%s"' % bat,
                          '/sc', 'daily', '/st', '02:00', '/f'], timeout=120)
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

    # ── N. D-48 每晚自動更新 schtask（非回滾步）────────────────────────────────
    def register_nightly_schtask(self):
        """以**現場使用者**身分（`/ru <user> /it`，非 SYSTEM）註冊每晚自動更新。

        ★這一步是**單一通道的前提**：更新鍵改成觸發這個排程，排程沒註冊 → 按鍵回 503
          `blocked_by=trigger`。所以它排在「更新鍵驗證」之前，順序不可對調。
        ★不 import nightly_update（本驅動只用標準庫、不 import flask）—— shell out 給
          服務那支 python 跑 `nightly_update.py --register`（它自己會 /query 驗且斷言非 SYSTEM）。
        """
        self.r['stage'] = 'nightly_schtask'
        dep._emit('')
        dep._emit('  ── 註冊 D-48 每晚自動更新 schtask（/ru <現場使用者> /it，非 SYSTEM）' + '─' * 6)
        py = os.path.join(self.root, 'flask_backend', 'nightly_update.py')
        if not os.path.isfile(py):
            self.r['nightly_schtask'] = {'ok': False, 'skipped': False,
                                         'detail': '橋後仍找不到 %s（不像已在含 D-48 的版本）' % py}
            self.step('N. 每晚更新 schtask', False, self.r['nightly_schtask']['detail'])
            self.warn('每晚更新 schtask 未註冊：找不到 %s → 請回報中樞。' % py)
            return False
        p = dep.run([self.r['python'], py, '--register', '--root', self.root], timeout=180)
        out = ((p.stdout or '') + (p.stderr or '')).strip()
        ok = p.returncode == 0
        self.r['nightly_schtask'] = {'ok': ok, 'skipped': False,
                                     'detail': out.splitlines()[-1][:200] if out else 'rc=%s' % p.returncode}
        self.step('N. 註冊+驗證每晚更新 schtask（rc=%s）' % p.returncode, ok,
                  self.r['nightly_schtask']['detail'])
        if not ok:
            self.warn('每晚更新 schtask 註冊/驗證未過 → 服務照跑；請回報中樞。')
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

            # ── ① 發佈閘 + fetch + 憑證鏈（GET，唯讀）──
            st, vs = self._get(opener, '/api/system/version_status')
            reason = (vs or {}).get('reason', '')
            gate_detail = ('HTTP %s　reason=%s　local=%s　approved=%s　remote=%s'
                           % (st, reason, (vs or {}).get('local_commit'),
                              (vs or {}).get('approved_commit'), (vs or {}).get('remote_commit')))
            aligned = (st == 200 and reason == 'already_current')
            self.r['gate_aligned'] = bool(aligned)
            self.step('8-2 發佈閘/fetch/憑證鏈：GET version_status → %s'
                      % ('已是最新（閘已對齊）' if aligned else reason or '(無)'), bool(aligned), gate_detail)
            if not aligned:
                self.warn('★發佈閘未判「已是最新」（reason=%s）——服務照跑、資料不動。'
                          'approved≠release 屬中樞放行範圍，不是本包能修的。' % (reason or '(無)'))

            # ── ② 真按更新鍵（POST）──
            prev = self._selfcheck_latest(opener)
            prev_time = (prev or {}).get('time', '')
            st, body = self._http(opener, '/api/system/update', {})
            trig_detail = ('HTTP %s　triggered=%s　task=%s　blocked_by=%s　msg=%s'
                           % (st, body.get('triggered'), body.get('task'), body.get('blocked_by'),
                              (body.get('message') or body.get('error') or '')[:90]))
            triggered = (st == 200 and body.get('triggered') is True)
            self.step('8-3 真按更新鍵：POST /api/system/update → 單一通道觸發排程', triggered, trig_detail)
            if not triggered:
                if body.get('blocked_by') == 'trigger':
                    self.warn('★更新鍵按下去回「排程叫不動」（503 blocked_by=trigger）——'
                              '多半是每晚更新排程沒註冊上（見上一步 N）。服務照跑、資料不動。')
                return self._verify_fail(trig_detail)

            # ── ③ 等排程真的跑完、看它寫下什麼 ──
            entry, waited = self._wait_selfcheck(opener, prev_time, SELFCHECK_WAIT)
            self.r['selfcheck'] = {'result': (entry or {}).get('result'),
                                   'reason': (entry or {}).get('reason', ''),
                                   'time': (entry or {}).get('time', ''), 'waited': waited}
            if not entry:
                self.r['verify_button'] = False
                self.r['verify_detail'] = trig_detail + '；等 %ss 未見新的自檢結果' % waited
                self.step('8-4 排程跑完並寫下結果（輪詢 /api/system/selfcheck）', False,
                          '等了 %ss 仍無新結果（★未取得結果 ≠ 失敗，但也不算成功）' % waited)
                self.warn('更新鍵已觸發，但 %ss 內沒等到排程結果。/it 排程需該使用者已登入才會跑——'
                          '請開自檢頁（系統 → 資料自檢）看稍後的結果。' % waited)
                return False
            res = entry.get('result')
            good = res in ('no-op', 'success')
            self.r['verify_button'] = bool(good)
            self.r['verify_detail'] = ('%s；自檢頁 result=%s reason=%s local=%s（等 %ss）'
                                       % (trig_detail, res, entry.get('reason'),
                                          entry.get('local_commit'), waited))
            self.step('8-4 排程真的跑完並寫下結果：result=%s（%s）'
                      % (res, '已最新／已更新' if good else '非成功態'), good,
                      self.r['verify_detail'])
            if not good:
                self.warn('★更新鍵鏈跑完但結果非成功態（result=%s reason=%s）——'
                          '系統仍在新版上跑；請拍照回報。' % (res, entry.get('reason')))
            return bool(good)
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

    def _selfcheck_latest(self, opener):
        st, body = self._get(opener, '/api/system/selfcheck')
        if st != 200 or not isinstance(body, dict):
            return None
        return body.get('latest')

    def _wait_selfcheck(self, opener, prev_time, limit):
        """輪詢到出現「時間不同於觸發前」的新結果為止。回 (entry or None, 等了幾秒)。"""
        t0 = time.time()
        while time.time() - t0 < limit:
            latest = self._selfcheck_latest(opener)
            if latest and latest.get('time') and latest.get('time') != prev_time:
                return latest, int(time.time() - t0)
            time.sleep(3)
        return None, int(time.time() - t0)

    # ── 主鏈 ────────────────────────────────────────────────────────────────
    def run_all(self):
        if self.dry:
            dep._emit('[dry-run] deploy_129 會做：憑證自檢（缺鑰匙 → 印補法卡、零動作退出 4）→')
            dep._emit('          偵測 python → 離線裝 wheels（--no-index）→ 用服務那支 python 驗 import →')
            dep._emit('          設 origin → checkout -B %s origin/%s（單型 no-op 亦可）→' % (self.branch, self.branch))
            dep._emit('          me129_first_update（備份→migrate→烙印→起服務→健康頁 %d）→ 清 0 byte 垃圾 →' % self.port)
            dep._emit('          註冊每日備份 schtask → 註冊 D-48 每晚更新 schtask（/ru 現場使用者 /it）→')
            dep._emit('          真按更新鍵（POST /api/system/update）→ 等排程跑完 → 讀自檢頁結果')
            dep._emit('          任一核心步失敗 → 自動回復安全態（HEAD/指紋/服務存活 == 進場前）+ 非 0')
            self.r['ok'] = True
            self.r['stage'] = 'dry_run'
            return self.r

        if not self.preflight():
            self.r['detail'] = '前置檢查不過（未動任何東西）：%s' % self.r['detail']
            return self.r

        # ★憑證自檢（永遠回 True；只記日後更新能力，不阻擋安裝——碼在包內）
        self.cred_selfcheck()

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
        self.r['detail'] = ('%s → %s，%s' % (self.r['anchor'][:7], dep.head_commit(self.root)[:7],
                                             dep.fp_str(post)))

        # 以下皆**非回滾步**（收尾設定 + 驗證）。順序不可對調：排程先註冊，更新鍵才觸發得動。
        self.register_backup_schtask()
        self.register_nightly_schtask()
        self.verify_update_button()
        return self.r


def main():
    import argparse
    ap = argparse.ArgumentParser(description='ME129 雙擊包主鏈（現場請改用 deploy_129.bat）')
    ap.add_argument('--root', default=dep.DEFAULT_REPO)
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--remote', default=dep.DEFAULT_REMOTE)
    ap.add_argument('--branch', default=dep.DEFAULT_BRANCH)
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
    _emit('deploy_129 — ME129 雙擊包（橋到核可版 + 備份/夜更排程 + 真按更新鍵驗證；失敗自動還原）')
    _emit('=' * 74)
    _emit('現場 repo ：%s' % a.root)
    _emit('DB        ：%s' % (a.db or os.path.join(a.root, 'flask_backend', 'data', 'atlas.db')))
    _emit('origin    ：%s' % a.remote)
    _emit('branch    ：%s　服務 port：%d' % (a.branch, a.port))
    mf = os.path.join(PACK, 'MANIFEST.json')
    if os.path.isfile(mf):
        try:
            with open(mf, encoding='utf-8') as f:
                m = json.load(f)
            _emit('本包      ：建於 %s，目標核可版 %s（來源 %s）'
                  % (m.get('built_at'), m.get('target_commit'), m.get('source_commit')))
        except Exception:
            pass
    _emit('')

    d = Pack(a)
    try:
        r = d.run_all()
    except Exception as e:
        _emit('')
        _emit('[X] 劇本外的例外：%r' % e)
        if d.r.get('anchor') and d.r.get('stage') not in ('cred', 'cred_missing', 'preflight'):
            d.restore('劇本外的例外：%r' % e)
        _emit('=' * 74)
        _emit('[X] 中止。請拍照整個視窗回報，不要再按第二次。')
        return 1

    _emit('')
    _emit('=' * 74)
    if r['ok'] and r['stage'] == 'dry_run':
        return 0
    # ★退出碼 4（憑證缺席＝零動作）已作廢（中樞紅字令根治）：碼在包內，缺鑰匙不再阻擋安裝。
    if r['ok']:
        _emit('[OK] 已橋到核可版 —— %s' % r['detail'])
        _emit('[OK] 系統已在新版上跑，可以照常使用。')
        sch = r.get('schtask') or {}
        nsch = r.get('nightly_schtask') or {}
        scc = r.get('selfcheck') or {}
        if sch.get('ok'):
            _emit('[OK] 每日備份排程已註冊並驗過（Atlas 每日備份，每天 02:00）。')
        else:
            _emit('[!] 每日備份排程未全過：%s —— 服務照跑，請回報。' % sch.get('detail'))
        if nsch.get('ok'):
            _emit('[OK] 每晚自動更新排程已註冊並驗過（以現場使用者身分執行，非 SYSTEM）。')
        else:
            _emit('[!] 每晚自動更新排程未全過：%s —— 服務照跑，請回報。' % nsch.get('detail'))
        if r.get('verify_button'):
            _emit('[OK] 更新鍵：腳本已**真的按過一次**，排程跑完回「%s」。'
                  % ('已是最新' if scc.get('result') == 'no-op' else '已更新'))
            _emit('     實得：%s' % r.get('verify_detail'))
            if sch.get('ok') and nsch.get('ok') and r.get('gate_aligned'):
                _emit('=' * 74)
                return 0
        else:
            _emit('[!] 更新鍵驗證未全過：%s' % (r.get('verify_detail') or '(無詳情)'))
            _emit('    ★這不代表橋接失敗：程式碼/資料庫/服務都已在新版上，系統可照常使用。')
        _emit('    請拍照整個視窗回報，照常使用系統，不要再按第二次。')
        _emit('=' * 74)
        return 3
    if r['restored'] and r['restore_ok']:
        _emit('[X] 沒有成功 —— 但已自動回復到進場前，系統維持原狀。')
        _emit('    原因：%s' % r['detail'])
        _emit('    請拍照整個視窗回報，不要再按第二次、不要自行修補。')
    elif r['restored']:
        _emit('[X] 失敗，且**還原斷言有紅** —— 請立刻回報，不要再按第二次。')
        _emit('    原因：%s' % r['detail'])
    else:
        _emit('[X] 中止（還沒動到程式碼/DB，系統維持原狀）：%s' % r['detail'])
    _emit('=' * 74)
    return 1


if __name__ == '__main__':
    sys.exit(main())
