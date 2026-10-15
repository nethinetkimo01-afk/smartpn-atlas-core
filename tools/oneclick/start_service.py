# -*- coding: utf-8 -*-
"""start_service.py -- 啟動.bat 的本體:用現場既有的啟動鏈把服務帶起來(129部署基準 一-3:waitress serve.py + watchdog.py + ATLAS_PORT=5000)。
做法:呼叫現場自己的 flask_backend\\start.bat(它已顯式設 ATLAS_PORT、起 serve.py 與 watchdog.py;不新增、不改任何東西),
再自己查 port 是否在聽,印大字結果。已經在聽 → 不重起,直接印成功。
環境(僅供鏡像驗證 seam;現場不設):ATLAS_REPO(演練指定安裝目標)、ATLAS_PORT(預設 5000)、ATLAS_DRILL=1 時不改視窗顏色。
★安裝目標不寫死(工單第一項):用同資料夾安裝包裡的 _site_detect 偵測;判不出 / 多套 → 印出候選、不起任何東西。"""
import os
import socket
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = None                         # 安裝目標不寫死:main() 裡用同資料夾安裝包的 _site_detect 偵測(演練可用 ATLAS_REPO 指定)
PORT = int(os.environ.get('ATLAS_PORT') or '5000')
WAIT = int(os.environ.get('START_WAIT') or '75')


def listening(port=PORT):
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect(('127.0.0.1', port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def banner(lines, ok):
    if os.environ.get('ATLAS_DRILL') != '1' and os.name == 'nt':
        os.system('color 2F' if ok else 'color 4F')
    w = 62
    print('')
    print('█' * w)
    print('█' * w)
    for ln in [''] + lines + ['']:
        print('██  ' + ln)
    print('█' * w)
    print('█' * w)
    print('')
    sys.stdout.flush()


def _detect_root():
    import glob
    here = os.path.dirname(os.path.abspath(__file__))
    packs = [p for p in glob.glob(os.path.join(here, '安裝包_*')) if os.path.isdir(p) and not os.path.basename(p).startswith('作廢_')]
    if os.environ.get('ATLAS_REPO') and os.environ.get('ATLAS_DRILL') == '1':
        return os.path.abspath(os.environ['ATLAS_REPO']), []
    if len(packs) != 1:
        return None, ['同資料夾找到 %d 個安裝包(要剛好 1 個)' % len(packs)]
    sys.path.insert(0, packs[0])
    import _site_detect as site
    det = site.decide(PORT, confirm_paths=[os.path.join(here, site.CONFIRM_NAME)])
    if det['ok']:
        return det['root'], det['lines']
    if not det['listeners'] and len(det['candidates']) == 1:      # 沒人在聽、只有一套 → 就是它(啟動不換碼,沒有裝錯的風險)
        return det['candidates'][0]['root'], det['lines']
    return None, det['lines']


def main():
    global ROOT
    ROOT, why = _detect_root()
    for ln in why:
        print(ln)
    if not ROOT:
        banner(['判不出要起哪一套(見上方清單),請把這個畫面拍給中樞'], False)
        return 1
    print('129 啟動服務 %s  (port %d,現場 %s)' % (time.strftime('%Y-%m-%d %H:%M:%S'), PORT, ROOT))
    if listening():
        print('port %d 已經在聽,不重複啟動。' % PORT)
        banner(['服務已啟動,請開 http://ME129:5000'], True)
        return 0
    sb = os.path.join(ROOT, 'flask_backend', 'start.bat')
    if not os.path.isfile(sb):
        print('找不到現場啟動鏈 %s' % sb)
        banner(['服務起不來,請把這個畫面拍給中樞'], False)
        return 1
    print('用現場既有的啟動鏈:%s' % sb)
    subprocess.Popen(['cmd', '/c', sb], cwd=os.path.join(ROOT, 'flask_backend'), creationflags=0x00000008 | 0x00000200,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, ATLAS_PORT=str(PORT)))
    t0 = time.time()
    while time.time() - t0 < WAIT:
        if listening():
            print('port %d 已在聽(%.0f 秒)。' % (PORT, time.time() - t0))
            banner(['服務已啟動,請開 http://ME129:5000'], True)
            return 0
        time.sleep(2)
    print('等了 %d 秒,port %d 仍沒有人在聽。(服務啟動紀錄:%s)' % (WAIT, PORT, os.path.join(ROOT, 'flask_backend', 'flask_boot.log')))
    banner(['服務起不來,請把這個畫面拍給中樞'], False)
    return 1


if __name__ == '__main__':
    sys.exit(main())
