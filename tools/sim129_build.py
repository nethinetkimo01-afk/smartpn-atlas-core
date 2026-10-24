# -*- coding: utf-8 -*-
r"""往來 034 第二、三項:建非 git 的模擬 129 樹 D:\smartpn-station-sim129\、起獨立埠服務、放更新包(到「等人按」為止)。

結構照 129 安裝目標(install_target.json default_root = C:\smartpn-atlas-core;安裝包 copy_app 的版面):
  <SIM>\*.html|*.js、<SIM>\flask_backend\*、<SIM>\spec\IE_spec_Jim.xlsx、<SIM>\VERSION.json、<SIM>\flask_backend\data\atlas.db
各站自己的設定(本站專用,不碰 129 的共享):
  update_source.json → \\127.0.0.1\D$\smartpn-station-sim129\_update_src(本機迴路 UNC)
  backup_target.json → \\127.0.0.1\D$\smartpn-station-sim129\_fake_share
  測試庫 app_settings backup.offsite_dir → <SIM>\_offsite(複本原本指 5140 的 bk_mgr_b_082101,不改會把備份寫進 5140 的資料夾)
測試庫 = station.db 的線上一致複本(sqlite backup API,來源唯讀開),不與 5140 共用。
起站 = start_sim129.bat(純 ASCII):ATLAS_PORT=5300 → boot.py run(看門狗在前景,再起 serve.py;更新模式 service,同 129)。
  用 WMI Win32_Process.Create 起,脫離本行程(本輪結束不會被一起收掉)。
更新包 = 正式工具 build_update_pack.py --batch 17,輸出到 <SIM>\_update_src(不放 129 共享、不標已核准)。
用法:python tools\sim129_build.py build | start | status
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SIM = r'D:\smartpn-station-sim129'
PORT = 5300
STATION_DB = r'D:\smartpn-station\station.db'
UNC_SIM = r'\\127.0.0.1\D$\smartpn-station-sim129'
PY = sys.executable
BATCH = 17
PACK_NAME = 'sim129更新鍵驗收_不給129'


def health(timeout=3):
    try:
        return json.loads(urllib.request.urlopen('http://127.0.0.1:%d/api/health' % PORT, timeout=timeout).read().decode('utf-8'))
    except Exception as e:
        return {'error': repr(e)}


def counts(dbp):
    c = sqlite3.connect('file:///' + urllib.parse.quote(dbp.replace('\\', '/'), safe='/:') + '?mode=ro', uri=True)
    out = {t: c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
           for t in ('model', 'model_ie_stage', 'model_ie_process', 'ob_articles', 'ie_assignments', 'sys_users', 'lc_cost')
           if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()}
    c.close()
    return out


def build():
    be = os.path.join(SIM, 'flask_backend')
    dbp = os.path.join(be, 'data', 'atlas.db')
    if os.path.exists(SIM) and not os.path.isfile(dbp):
        print('已存在但沒有測試庫(不明狀態),不覆蓋:', SIM)
        return 2
    if not os.path.exists(SIM):
        sys.path.insert(0, HERE)
        import build_install_pack as B
        n = B.copy_app(SIM)
        print('程式檔 %d 個 → %s' % (n, SIM))
        src = sqlite3.connect('file:///' + urllib.parse.quote(STATION_DB.replace('\\', '/'), safe='/:') + '?mode=ro', uri=True)
        dst = sqlite3.connect(dbp)
        src.backup(dst)
        src.close()
        dst.close()
    else:
        print('程式樹與測試庫已在(上一段建好),從設定檔那一步接')
    g = subprocess.run(['git', '-C', SIM, 'rev-parse', '--show-toplevel'], capture_output=True, encoding='utf-8', errors='replace')
    print('git 判定:rc=%d(非 0 = 不在任何 git 工作樹底下)%s' % (g.returncode, (g.stdout or g.stderr).strip()[:120]))
    if g.returncode == 0:
        print('[X] 落在 git 工作樹底下,停')
        return 2
    for d in ('_update_src', '_fake_share', '_offsite'):
        os.makedirs(os.path.join(SIM, d), exist_ok=True)
    dst = sqlite3.connect(dbp)
    dst.execute("UPDATE app_settings SET value=? WHERE key='backup.offsite_dir'", (os.path.join(SIM, '_offsite'),))
    dst.commit()
    print('測試庫 → %s;異地備份改指 %s' % (dbp, dst.execute("SELECT value FROM app_settings WHERE key='backup.offsite_dir'").fetchone()))
    dst.close()
    print('筆數', counts(dbp), '/ 5140 現用庫', counts(STATION_DB))
    # 各站自己的設定檔不在 copy_app 裡(安裝時另放)⇒ 拿程式樹那一份當範本,改成本站的值
    for f in ('update_source.json', 'backup_target.json'):
        if not os.path.isfile(os.path.join(be, f)):
            shutil.copy2(os.path.join(REPO, 'flask_backend', f), os.path.join(be, f))
    us = json.load(open(os.path.join(be, 'update_source.json'), encoding='utf-8-sig'))
    us['unc'] = os.path.join(UNC_SIM, '_update_src')
    us['drive_letter_note'] = 'sim129 測試站專用(往來 034 第二項):本機迴路 UNC,不碰 129 的共享資料夾'
    json.dump(us, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    bt = json.load(open(os.path.join(be, 'backup_target.json'), encoding='utf-8-sig'))
    bt['unc'] = os.path.join(UNC_SIM, '_fake_share')
    bt['drive_letter_note'] = 'sim129 測試站專用(往來 034 第二項):本機假共享,不碰真的共享資料夾'
    json.dump(bt, open(os.path.join(be, 'backup_target.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    bat = ('@echo off\r\n'
           'rem sim129 test station (034 item 2). Port 5300. Not 129, not 5140.\r\n'
           'set "ATLAS_PORT=%d"\r\n'
           'set "PYTHONIOENCODING=utf-8"\r\n'
           'cd /d "%s\\flask_backend"\r\n'
           '"%s" boot.py run\r\n') % (PORT, SIM, PY)
    open(os.path.join(SIM, 'start_sim129.bat'), 'w', encoding='ascii', newline='').write(bat)
    mk = ('@echo off\r\n'
          'rem 034 item 3: create one admin account on the sim129 test station. You type the account and password yourself.\r\n'
          'rem No password is stored in this file or in any log.\r\n'
          'chcp 65001 >nul\r\n'
          'setlocal\r\n'
          'set "ATLAS_DB=%s\\flask_backend\\data\\atlas.db"\r\n'
          'set "PYTHONIOENCODING=utf-8"\r\n'
          '"%s" "D:\\smartpn-station\\mk_test_account.py"\r\n'
          'echo.\r\n'
          'pause\r\n') % (SIM, PY)
    open(os.path.join(SIM, 'make_test_account_sim129.bat'), 'w', encoding='ascii', newline='').write(mk)
    r = subprocess.run([PY, os.path.join(HERE, 'build_update_pack.py'), '--batch', str(BATCH), '--name', PACK_NAME,
                        '--out', os.path.join(SIM, '_update_src'),
                        '--scope', 'sim129 更新鍵驗收用測試包(往來 034 第二、三項)。不給 129、不放 129 共享、不標已核准、不裝。'],
                       capture_output=True, encoding='utf-8', errors='replace')
    print('出測試包 rc=%d\n%s%s' % (r.returncode, r.stdout[-1500:], r.stderr[-1500:]))
    return 0 if r.returncode == 0 else 1


def start():
    h = health()
    if 'error' not in h:
        print('埠 %d 已有服務在聽,不重起' % PORT, h)
        return 0
    cmd = 'cmd.exe /c "%s"' % os.path.join(SIM, 'start_sim129.bat')
    ps = ("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine='%s'; CurrentDirectory='%s'}; "
          "'' + $r.ReturnValue + '|' + $r.ProcessId") % (cmd.replace("'", "''"), SIM)
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, encoding='utf-8', errors='replace')
    print('WMI 起站:', r.stdout.strip(), r.stderr.strip()[:300])
    for _ in range(90):
        time.sleep(2)
        h = health()
        if 'error' not in h:
            print('健康頁', h)
            return 0
    print('[X] 180 秒內健康頁沒回來', h)
    return 1


def status():
    print('健康頁', health())
    print('測試庫筆數', counts(os.path.join(SIM, 'flask_backend', 'data', 'atlas.db')))
    print('更新來源內容', os.listdir(os.path.join(SIM, '_update_src')))
    return 0


if __name__ == '__main__':
    sys.exit({'build': build, 'start': start, 'status': status}[sys.argv[1]]())
