# -*- coding: utf-8 -*-
"""boot.py — 129 開機/排程進入點(只用內附的 Python 跑;路徑一律由本檔位置推出,不寫死、不靠 PATH)。

  python boot.py run      開機自啟排程的動作:設環境 → 在前景跑看門狗(看門狗再起 serve.py:waitress)→ 並定期把當下連線位址寫成 連線位址.txt
  python boot.py backup   每日備份排程的動作:本機一份 + 共享一份(db_backup.backup)
  python boot.py address  只寫一次 連線位址.txt

為什麼 run 要【留在前景】而不是起完就退出:Windows 工作排程器結束動作時可能連帶收掉子行程;前景跑到底,排程器看到的就是「一直在跑」,
掛了由排程器的失敗重啟(1 分鐘)與看門狗(30 秒)兩層接手。
"""
import datetime
import json
import os
import socket
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))          # <ROOT>\app\flask_backend
APP = os.path.dirname(HERE)                                 # <ROOT>\app
ROOT = os.path.dirname(APP)                                 # <ROOT>
PORT = os.environ.get('ATLAS_PORT') or '5000'


def setup_env():
    os.environ.setdefault('ATLAS_PORT', PORT)
    os.environ.setdefault('ATLAS_UPDATE_MODE', 'service')
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
    spec = os.path.join(APP, 'spec', 'IE_spec_Jim.xlsx')
    if os.path.isfile(spec):
        os.environ.setdefault('ATLAS_IE_SPEC_XLSX', spec)       # 系統執行期讀的欄位規格(Excel);路徑不寫死在程式裡
    os.chdir(HERE)
    sys.path.insert(0, HERE)


def _share_dir():
    if os.environ.get('ATLAS_BACKUP_SHARE'):                    # 環境變數只給演練用(真機不設)
        return os.environ['ATLAS_BACKUP_SHARE'].strip()
    try:
        with open(os.path.join(HERE, 'backup_target.json'), encoding='utf-8-sig') as f:
            return (json.load(f).get('unc') or '').strip()
    except Exception:
        return ''


def address_text():
    """當下連線位址。電腦名稱與 IP 都不寫死,每次現抓。"""
    name = socket.gethostname()
    ips = []
    try:
        for ai in socket.getaddrinfo(name, None, socket.AF_INET):
            ip = ai[4][0]
            if not ip.startswith('127.') and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    lines = ['電腦名稱: %s' % name,
             '連線網址(用電腦名稱,IP 變了也不受影響): http://%s:%s' % (name, PORT)]
    for ip in ips:
        lines.append('目前 IP(僅供排查): http://%s:%s' % (ip, PORT))
    lines.append('寫入時間: %s' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    return '\r\n'.join(lines) + '\r\n'


def write_address():
    """寫一份到本機(一定成功)、一份到共享資料夾(連不上不影響開機,只記一行)。"""
    txt = address_text()
    ok_local = ok_share = False
    try:
        with open(os.path.join(ROOT, '連線位址.txt'), 'w', encoding='utf-8-sig') as f:
            f.write(txt)
        ok_local = True
    except Exception:
        pass
    share = _share_dir()
    if share.startswith('\\\\') or os.environ.get('ATLAS_BACKUP_SHARE'):
        box = {}

        def work():
            try:
                os.makedirs(share, exist_ok=True)
                with open(os.path.join(share, '連線位址.txt'), 'w', encoding='utf-8-sig') as f:
                    f.write(txt)
                box['ok'] = True
            except Exception as e:
                box['err'] = '%s: %s' % (type(e).__name__, e)
        t = threading.Thread(target=work, daemon=True)
        t.start()
        t.join(20)
        ok_share = bool(box.get('ok'))
        if not ok_share:
            try:
                import database as db
                db.log_system('warn', 'boot', '連線位址.txt 本機那份已寫好;共享資料夾目前寫不到(不算失敗,6 小時後自動再試):%s' % (box.get('err') or '逾時'))
            except Exception:
                pass
    return ok_local, ok_share


def _address_loop():
    time.sleep(60)               # 開機剛起來網路還沒穩,等一下再寫
    while True:
        try:
            write_address()
        except Exception:
            pass
        time.sleep(6 * 3600)     # IP 變了(DHCP)最多 6 小時內更新


def run():
    setup_env()
    threading.Thread(target=_address_loop, daemon=True).start()
    log = open(os.path.join(HERE, 'watchdog.log'), 'ab')
    p = subprocess.Popen([sys.executable, '-u', os.path.join(HERE, 'watchdog.py')], cwd=HERE,
                         stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    return p.wait()


def probe():
    """現場回報用:以【排程所用的身分(SYSTEM)】實際寫一個檔到共享資料夾、讀回、刪掉,結果寫 <ROOT>\field_probe_result.json。"""
    setup_env()
    host = socket.gethostname()
    res = {'at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'user': os.environ.get('USERNAME', '?'), 'host': host,
           'share': _share_dir(), 'write_ok': False, 'error': ''}
    try:
        d = res['share']
        if not (d.startswith('\\\\') or os.environ.get('ATLAS_BACKUP_SHARE')):
            raise RuntimeError('share path is not a UNC path')
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, '_probe_%s.txt' % host)
        with open(f, 'w', encoding='utf-8') as fh:
            fh.write('probe %s' % res['at'])
        with open(f, encoding='utf-8') as fh:
            ok = fh.read().startswith('probe')
        os.remove(f)
        res['write_ok'] = bool(ok)
    except Exception as e:
        res['error'] = ('%s: %s' % (type(e).__name__, e)).encode('ascii', 'replace').decode('ascii')[:300]
    with open(os.path.join(ROOT, 'field_probe_result.json'), 'w', encoding='utf-8') as fh:
        json.dump(res, fh)
    print(res)
    return 0 if res['write_ok'] else 1


def backup():
    setup_env()
    import db_backup
    try:
        r = db_backup.backup()
        print('backup ok:', r.get('path'), '|', r.get('share'))
        return 0
    except Exception as e:
        print('backup FAILED: %s: %s' % (type(e).__name__, e))
        return 1


if __name__ == '__main__':
    mode = (sys.argv[1] if len(sys.argv) > 1 else 'run').lower()
    if mode == 'run':
        sys.exit(run())
    if mode == 'backup':
        sys.exit(backup())
    if mode == 'probe':
        sys.exit(probe())
    if mode == 'address':
        setup_env()
        print(write_address())
        sys.exit(0)
    print('usage: boot.py run|backup|address|probe')
    sys.exit(2)
