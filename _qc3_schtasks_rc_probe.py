# -*- coding: utf-8 -*-
"""查點3 探針：schtasks /run 在「任務正在執行中」時的 rc 與訊息。

安全性：只建自己的 atlas_qc3_probe 任務、跑完自刪；不碰 129、不碰 SMARTPN_* 任何排程。
目的：證實 /api/system/update 回 503 blocked_by=trigger 的那條路
      （trigger_scheduled_update → schtasks /run rc!=0）在什麼狀況下會被觸發。
"""
import os, subprocess, sys, time, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

TN = 'atlas_qc3_probe'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import sched_guard as sg      # ★C-1458:建/刪排程只准逐名白名單 + 註冊紀錄
os.environ.setdefault('ATLAS_SCHED_LEDGER', os.path.join(os.environ.get('TEMP') or '.', 'atlas_qc_probe_sched_ledger.jsonl'))
SCRATCH = os.environ.get('QC3_DIR') or os.path.dirname(os.path.abspath(__file__))
BAT = os.path.join(SCRATCH, '_qc3_sleep.bat')
LOG = os.path.join(SCRATCH, '_qc3_sleep.log')
RUNAS = os.environ.get('USERDOMAIN', '') + '\\' + os.environ.get('USERNAME', '')


def sh(args):
    p = subprocess.run(args, capture_output=True, encoding='utf-8', errors='replace')
    return p.returncode, ((p.stdout or '') + (p.stderr or '')).strip()


def status():
    rc, out = sh(['schtasks', '/query', '/tn', TN, '/fo', 'list', '/v'])
    st = lr = ''
    for ln in out.splitlines():
        low = ln.lower()
        if low.startswith('status') or ln.startswith('狀態'):
            st = ln.split(':', 1)[-1].strip()
        if 'last result' in low or ln.startswith('上次執行結果'):
            lr = ln.split(':', 1)[-1].strip()
    return st, lr


with open(BAT, 'w', encoding='ascii', newline='\r\n') as f:
    f.write('@echo off\r\nping -n 26 127.0.0.1 >nul\r\necho done >> "%s"\r\nexit /b 0\r\n' % LOG)
try:
    os.remove(LOG)
except OSError:
    pass

print('探針任務 =', TN, '　執行體 = 25 秒 sleep')
print('RUNAS =', RUNAS)
print()

rc, out = sh(['schtasks', '/create', '/tn', TN, '/tr', '"%s"' % BAT,
              '/sc', 'daily', '/st', '23:58', '/ru', RUNAS, '/it', '/f'])
print('[建立] rc=%s  %s' % (rc, out[:160]))
sg.record_create(TN, who='_qc3', ok=(rc == 0))

rc1, out1 = sh(['schtasks', '/run', '/tn', TN])
print('[第1次 /run] rc=%s  %s' % (rc1, out1[:200]))
time.sleep(4)
st, lr = status()
print('   4 秒後狀態：Status=%r  LastResult=%r' % (st, lr))

rc2, out2 = sh(['schtasks', '/run', '/tn', TN])
print('[第2次 /run（前一次仍在跑）] rc=%s  %s' % (rc2, out2[:300]))
print()
print('★判定：第2次 rc %s 0 → %s'
      % ('!=' if rc2 != 0 else '==',
         'trigger_scheduled_update() 會回 False → 端點回 503 blocked_by=trigger'
         if rc2 != 0 else '不會造成 503（此假設被推翻）'))
print()

# 任務不存在時的 rc（另一個 503 來源，供對照）
sg.delete_task(lambda a: subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace'), TN, who='_qc3')
rc3, out3 = sh(['schtasks', '/run', '/tn', TN])
print('[對照：任務不存在時 /run] rc=%s  %s' % (rc3, out3[:200]))

# 收尾：確認已刪、清檔
rcq, _ = sh(['schtasks', '/query', '/tn', TN])
print('[收尾] 探針任務已刪除 =', rcq != 0)
for p in (BAT, LOG):
    try:
        os.remove(p)
    except OSError:
        pass
print('[收尾] 暫存檔已清')
