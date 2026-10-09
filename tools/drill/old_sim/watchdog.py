# -*- coding: utf-8 -*-
"""演練用的舊版看門狗替身:埠掛了就重新起 serve.py(跟真的一樣的行為——所以接手時必須先停它,再停主程式)。"""
import os, socket, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('ATLAS_PORT') or 5000)
def up():
    s = socket.socket(); s.settimeout(1)
    r = s.connect_ex(('127.0.0.1', PORT)); s.close(); return r == 0
child = None
while True:
    if not up() and (child is None or child.poll() is not None):
        child = subprocess.Popen([sys.executable, '-u', os.path.join(HERE, 'serve.py')], cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)
