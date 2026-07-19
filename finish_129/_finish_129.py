# -*- coding: utf-8 -*-
"""_finish_129.py — ME129「收官」包驅動（finish_129.bat 唯一會呼叫的東西）。

★背景：129 已成功部署 9c1e8e6（雙擊免提權全綠）。但 9c1e8e6 的 release_gate._git 用 text=True，
  在 cp950 的 129 上讀不了治理 gate（UTF-8 blob）→ 更新鍵 403 gate_unreadable（殘項①），且
  git 無非互動旗標 → GCM 帳號選擇視窗迴圈（殘項②）；每日備份 schtask 也尚未註冊（殘項③）。
  本包把 129 從 9c1e8e6 橋到**已修的 release（FIX_SHA）**、註冊+驗證每日備份 schtask、末了真 HTTP
  按一次更新鍵驗它回「已是最新／200」。任一核心步失敗＝自動回復安全態、服務不掉。

★姿勢：**雙擊免提權**（129 的提權路徑死於首命令 WinError 2＝已確認）。故：
  - finish_129.bat 不要求「以系統管理員身分執行」。
  - 每日備份 schtask 用 `schtasks /create ... /f`（單型冪等）**但不帶 /rl highest**
    ——實測（機器A 非提權）：plain rc=0、/rl highest rc=1（需提權）。備份跑的是 db_backup.py，
    讀 DB＋寫使用者可寫的備份區，本就不需管理員權限 → 去掉 /rl highest 不損功能。
    此為對 B1 規格（原寫 /rl highest）的**據實偏離**，理由：129 無提權路徑。

★三態退出碼（.bat 依此分流；與 deploy_129 同合約）：
  0  橋到 FIX_SHA 成功 + 備份 schtask 註冊且驗過 + 更新鍵真 HTTP 回「已是最新／200」
  3  橋成功（系統已在已修版上跑），但「備份 schtask」或「更新鍵驗證」未全過 —— 服務照跑可用
  1  橋失敗（已自動回復安全態）／劇本外例外
  2  演練參數誤用

CLI（Jim 不會用到；全演練/測試用）：見 _deploy_129.py，本檔全數繼承。
"""
import os
import sys

PACK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PACK)          # 用**本包內**自帶的 _deploy_129.py（自包裹，D-36）
import _deploy_129 as dep         # noqa: E402

# 正式名固定為「Atlas 每日備份」（B1 規格）。★seam（僅供演練隔離用，Jim 的操作卡上沒有這個變數）：
# ATLAS_BACKUP_TASK_NAME 可覆寫，讓鏡像演練註冊一個 drill 名、跑完自刪，不碰到真機的排程。
BACKUP_TASK_NAME = os.environ.get('ATLAS_BACKUP_TASK_NAME') or 'Atlas 每日備份'
BACKUP_BAT_REL = os.path.join('flask_backend', 'atlas_backup_task.bat')


class Finish(dep.Deploy):
    """＝ deploy_129 的橋接/驗證鏈，加一步「註冊+驗證每日備份 schtask」。

    橋接目標仍是 origin/release（治理放行後＝ FIX_SHA）——單型：已在目標即 no-op。
    first_update 會重啟服務到新版 → 之後 verify_update_button 打到的就是**已修的 gate 碼**，
    在 cp950 上讀治理 gate 不再爆 → 回「已是最新／200」。
    """

    def __init__(self, a):
        super().__init__(a)
        self.r['schtask'] = {'ok': None, 'detail': '', 'skipped': False}
        self.r['nightly_schtask'] = {'ok': None, 'detail': '', 'skipped': False}

    # ── 新步：註冊+驗證每日備份 schtask（單型、免提權；非回滾步）──
    def register_backup_schtask(self):
        """單型註冊 `Atlas 每日備份` 每日 02:00 → 驗證真的註冊上去（schtasks /query）。

        ★非回滾步（同 verify_update_button 的判準）：橋接已成功、服務已在新版上跑。因為「備份排程
          沒註冊上」就把一台**好好的、已在已修版上的機器**回滾掉，是拿確定的好狀態換未知——不做。
          註冊失敗 → 記警告、以退出碼 3 讓它浮上來，服務照跑。
        ★schtasks 輸出在 129 是 cp950；本函式只斷言 rc 與 **ASCII 子字串**（.bat 檔名），
          故 encoding='utf-8', errors='replace' 安全（要比的字全是 ASCII，中文糊掉不影響判定）。
        """
        self.r['stage'] = 'backup_schtask'
        _emit = dep._emit
        _emit('')
        _emit('  ── 註冊每日備份 schtask（單型冪等 /f；免提權，不帶 /rl highest）' + '─' * 12)
        bat = os.path.join(self.root, BACKUP_BAT_REL)
        if not os.path.isfile(bat):
            self.r['schtask'] = {'ok': False, 'skipped': False,
                                 'detail': '橋後仍找不到 %s（不像已在已修 release 上）' % bat}
            self.step('S. 每日備份 schtask', False, self.r['schtask']['detail'])
            self.warn('備份 schtask 未註冊：找不到 %s → 請回報中樞。' % bat)
            return False

        tr = '"%s"' % bat            # 引號包住路徑（防路徑含空白）
        create = dep.run(['schtasks', '/create', '/tn', BACKUP_TASK_NAME, '/tr', tr,
                          '/sc', 'daily', '/st', '02:00', '/f'], timeout=120)
        if create.returncode != 0:
            msg = (create.stderr or create.stdout or '').strip()[-200:]
            self.r['schtask'] = {'ok': False, 'skipped': False, 'detail': 'schtasks /create rc=%s：%s'
                                 % (create.returncode, msg)}
            self.step('S-1 註冊 schtask（單型 /f）', False, self.r['schtask']['detail'])
            self.warn('備份 schtask 註冊失敗（rc=%s）→ 服務照跑；請回報中樞。' % create.returncode)
            return False
        self.step('S-1 註冊 schtask（單型 /f，daily 02:00，免提權）', True, BACKUP_TASK_NAME)

        # 驗證：真的查得到，且 Task To Run 指向我們的 .bat（ASCII 子字串，cp950 不影響）。
        q = dep.run(['schtasks', '/query', '/tn', BACKUP_TASK_NAME, '/fo', 'list', '/v'], timeout=120)
        out = (q.stdout or '')
        points_to_bat = 'atlas_backup_task.bat' in out
        ok = q.returncode == 0 and points_to_bat
        self.r['schtask'] = {'ok': ok, 'skipped': False,
                             'detail': 'query rc=%s，指向 atlas_backup_task.bat=%s' % (q.returncode, points_to_bat)}
        self.step('S-2 驗證 schtask 已註冊且指向 atlas_backup_task.bat（真 /query）', ok,
                  self.r['schtask']['detail'])
        if not ok:
            self.warn('備份 schtask 驗證未過（%s）→ 服務照跑；請回報中樞。' % self.r['schtask']['detail'])
        return ok

    # ── 新步：註冊 D-48 每晚自動更新 schtask（非回滾步；shell out 給 nightly_update.py）──
    def register_nightly_schtask(self):
        """註冊「SmartPN 每晚自動更新」每晚固定時段 schtask，以**現場使用者**身分（/ru <user> /it，
        非 SYSTEM）走完整安全鏈。

        ★非回滾步（同 register_backup_schtask / verify_update_button 的判準）：橋接已成功、服務已在
          新版跑。排程沒註冊上不該把一台好機器回滾掉。失敗 → 記警告、以退出碼 3 讓它浮上來。
        ★不 import nightly_update（本驅動只用標準庫、不 import flask，見 .bat 註解）——改 shell out
          給服務那支 python 跑 `nightly_update.py --register`（它自己會驗 /query 且斷言非 SYSTEM）。
        ★seam：ATLAS_NIGHTLY_TASK_NAME / ATLAS_NIGHTLY_RUNAS 可覆寫（演練用 drill 名 + 現用戶）。
        """
        self.r['stage'] = 'nightly_schtask'
        _emit = dep._emit
        _emit('')
        _emit('  ── 註冊 D-48 每晚自動更新 schtask（/ru <現場使用者> /it，非 SYSTEM）' + '─' * 8)
        py = os.path.join(self.root, 'flask_backend', 'nightly_update.py')
        if not os.path.isfile(py):
            self.r['nightly_schtask'] = {'ok': False, 'skipped': False,
                                         'detail': '橋後仍找不到 %s（不像已在含 D-48 的版本）' % py}
            self.step('N. 每晚更新 schtask', False, self.r['nightly_schtask']['detail'])
            self.warn('每晚更新 schtask 未註冊：找不到 %s → 請回報中樞。' % py)
            return False
        p = dep.run([self.r['python'], py, '--register', '--root', self.root], timeout=180)
        out = (p.stdout or '') + (p.stderr or '')
        ok = p.returncode == 0
        self.r['nightly_schtask'] = {'ok': ok, 'skipped': False,
                                     'detail': out.strip().splitlines()[-1][:200] if out.strip() else 'rc=%s' % p.returncode}
        self.step('N. 註冊+驗證每晚更新 schtask（rc=%s）' % p.returncode, ok,
                  self.r['nightly_schtask']['detail'])
        if not ok:
            self.warn('每晚更新 schtask 註冊/驗證未過 → 服務照跑；請回報中樞。')
        return ok

    # ── 重寫主鏈：deploy 的順序 + 在收尾插入 schtask 註冊 ──
    def run_all(self):
        if self.dry:
            dep._emit('[dry-run] finish_129 會做：偵測 python → 驗 import（缺才離線補裝）→ 設 origin →')
            dep._emit('          checkout -B release origin/release（橋到已修 FIX_SHA；單型 no-op 亦可）→')
            dep._emit('          me129_first_update（備份→migrate→brand→重啟→健康頁 %d）→ 清 0 byte 垃圾 →' % self.port)
            dep._emit('          註冊+驗證每日備份 schtask（單型 /f、免提權、不帶 /rl highest）→')
            dep._emit('          按鍵路徑自動驗證：真 HTTP 打 /api/system/update，預期「已是最新／200」')
            dep._emit('          任一核心步失敗 → 自動回復安全態 + 非 0；schtask／驗證未過 → 退出碼 3（橋仍成功）')
            self.r['ok'] = True
            self.r['stage'] = 'dry_run'
            return self.r

        if not self.preflight():
            self.r['detail'] = '前置檢查不過（未動任何東西）：%s' % self.r['detail']
            return self.r

        for fn in (self.detect, self.deps, self.verify_import, self.set_remote, self.bridge,
                   self.first_update):
            if not fn():
                self.restore(self.r['detail'])
                return self.r

        self.clean_junk()

        # 橋接到此已成功、服務已在已修版上跑。以下皆**非回滾步**（收尾設定＋驗證）。
        post = dep.fingerprint(self.db)
        self.r['post'] = post
        self.r['ok'] = True
        self.r['stage'] = 'done'
        self.r['detail'] = ('%s → %s，%s' % (self.r['anchor'][:7], dep.head_commit(self.root)[:7],
                                             dep.fp_str(post)))

        self.register_backup_schtask()      # 殘項③
        self.register_nightly_schtask()     # D-48：每晚自動更新排程
        self.verify_update_button()         # 殘項①②的實證：更新鍵真 HTTP → 已是最新／200
        return self.r


def main():
    import argparse
    ap = argparse.ArgumentParser(description='ME129 收官包驅動（現場請改用 finish_129.bat）')
    ap.add_argument('--root', default=dep.DEFAULT_REPO)
    ap.add_argument('--db', default=os.environ.get('ATLAS_DB'))
    ap.add_argument('--remote', default=dep.DEFAULT_REMOTE)
    ap.add_argument('--branch', default=dep.DEFAULT_BRANCH)
    ap.add_argument('--port', type=int, default=dep.DEFAULT_PORT)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--simulate-fail', default=None, choices=dep.FAIL_STAGES)
    ap.add_argument('--log', default=os.environ.get('ATLAS_DEPLOY_LOG') or
                    os.path.join(PACK, 'finish_129_last_run.log'))
    a = ap.parse_args()

    dep._LOG = None
    try:
        dep._LOG = open(a.log, 'w', encoding='utf-8', errors='replace')
    except Exception:
        dep._LOG = None

    if a.simulate_fail and os.environ.get('ATLAS_DRILL') != '1':
        dep._emit('[X] --simulate-fail 是演練參數，需同時設 ATLAS_DRILL=1。正式收官請跑 finish_129.bat。')
        return 2

    _emit = dep._emit
    _emit('=' * 70)
    _emit('finish_129 — ME129 收官包（橋到已修 release + 備份排程 + 更新鍵驗證；全自動、失敗自動還原）')
    _emit('=' * 70)
    _emit('現場 repo ：%s' % a.root)
    _emit('DB        ：%s' % (a.db or os.path.join(a.root, 'flask_backend', 'data', 'atlas.db')))
    _emit('origin    ：%s' % a.remote)
    _emit('branch    ：%s　服務 port：%d' % (a.branch, a.port))
    _emit('')

    d = Finish(a)
    try:
        r = d.run_all()
    except Exception as e:
        _emit('')
        _emit('[X] 劇本外的例外：%r' % e)
        if d.r.get('anchor'):
            d.restore('劇本外的例外：%r' % e)
        _emit('=' * 70)
        _emit('[X] 收官中止。請拍照整個視窗回報，不要再按第二次。')
        return 1

    _emit('')
    _emit('=' * 70)
    if r['ok'] and r['stage'] == 'dry_run':
        return 0
    if r['ok']:
        _emit('[OK] 橋到已修 release 成功 —— %s' % r['detail'])
        _emit('[OK] 系統已在**已修版**上跑，可以照常用。')
        sch = r.get('schtask') or {}
        nsch = r.get('nightly_schtask') or {}
        vb, ga = r.get('verify_button'), r.get('gate_aligned')
        if sch.get('ok'):
            _emit('[OK] 每日備份 schtask 已註冊並驗過（Atlas 每日備份，daily 02:00）。')
        else:
            _emit('[!] 每日備份 schtask 未全過：%s —— 服務照跑，請回報中樞。' % sch.get('detail'))
        if nsch.get('ok'):
            _emit('[OK] 每晚自動更新 schtask 已註冊並驗過（SmartPN 每晚自動更新，/ru 現場使用者、非 SYSTEM）。')
        else:
            _emit('[!] 每晚自動更新 schtask 未全過：%s —— 服務照跑，請回報中樞。' % nsch.get('detail'))
        if vb and ga:
            _emit('[OK] 更新鍵路徑驗證：通過 —— 真 HTTP 打了更新鍵同一端點，回「已是最新／200」。')
            _emit('     → 殘項①（gate_unreadable）②（GCM 迴圈）已在此實證修好：cp950 讀治理 gate 不再爆、零彈窗。')
            _emit('     實得：%s' % r.get('verify_detail'))
            if sch.get('ok') and nsch.get('ok'):
                _emit('=' * 70)
                return 0
        elif vb:
            _emit('[!] 更新鍵路徑：鏈可用但發佈閘尚未對齊（approved≠release）——請回報中樞推進閘門。')
            _emit('    實得：%s' % r.get('verify_detail'))
        else:
            _emit('[!] 更新鍵路徑驗證未通過：%s' % (r.get('verify_detail') or '(無詳情)'))
            _emit('    ★這不代表橋接失敗：程式碼/DB/服務都已在已修版上，系統可照常使用。')
        _emit('    請拍照整個視窗回報，照常使用系統，不要再按第二次 finish_129.bat。')
        _emit('=' * 70)
        return 3
    if r['restored'] and r['restore_ok']:
        _emit('[X] 收官沒有成功 —— 但已自動回復到進場前，系統維持原狀。')
        _emit('    原因：%s' % r['detail'])
        _emit('    請拍照整個視窗回報，不要再按第二次、不要自行修補。')
    elif r['restored']:
        _emit('[X] 收官失敗，且**還原斷言有紅** —— 請立刻回報，不要再按第二次。')
        _emit('    原因：%s' % r['detail'])
    else:
        _emit('[X] 收官中止（還沒動到程式碼/DB，系統維持原狀）：%s' % r['detail'])
    _emit('=' * 70)
    return 1


if __name__ == '__main__':
    sys.exit(main())
