# -*- coding: utf-8 -*-
"""往來 057 第 46 筆②驗收:5140 非 UNC 備份目的地那一筆由 error 改記 info,文字「測試站不寫共享備份(設計如此)」。
  I-1 ATLAS_BACKUP_SHARE = 本機路徑(5140 起站的樣子)⇒ copy_daily 記 info、文字逐字相同、不記 error
  I-2 對照組:不帶環境變數、backup_target.json 的 unc 空(129 設定壞掉的樣子)⇒ 照舊記 error「共享備份失敗…」
  RI-1 紅向:share_backup 複本拿掉那個分支 ⇒ I-1 翻紅;過紅向框架
不碰任何真庫、不寫檔(_log 換成記在記憶體)。用法:python tools/test_057_46_info.py
"""
import importlib.util
import os
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

SRC = os.path.join(os.path.dirname(HERE), 'flask_backend', 'share_backup.py')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'test057_46_' + time.strftime('%Y%m%dT%H%M%S'))


def load(path):
    spec = importlib.util.spec_from_file_location('sb_%d' % id(path), path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(path):
    m = load(path)
    logs = []
    m._log = lambda lv, msg: logs.append((lv, msg))
    m.conf = lambda: {'unc': (os.environ.get('ATLAS_BACKUP_SHARE') or '').strip(), 'keep_days': 30, 'daily': 'daily'}
    os.environ['ATLAS_BACKUP_SHARE'] = r'D:\smartpn-station\share_test'
    r1, l1 = m.copy_daily(r'D:\x.db'), list(logs)
    logs.clear()
    os.environ.pop('ATLAS_BACKUP_SHARE', None)
    r2, l2 = m.copy_daily(r'D:\x.db'), list(logs)
    return [('I-1', l1 == [('info', '測試站不寫共享備份(設計如此)')] and r1 == '測試站不寫共享備份(設計如此)', l1),
            ('I-2', len(l2) == 1 and l2[0][0] == 'error' and l2[0][1].startswith('共享備份失敗'), l2)]


os.makedirs(BOX)
try:
    base = run(SRC)
    for fid, ok, got in base:
        print(('✓' if ok else '✗'), fid, got)
    src = open(SRC, encoding='utf-8').read()
    red = RF.replace_once(src, "    if st == 'skip' and env_dst and not env_dst.startswith('\\\\\\\\'):\n",
                          "    if False and st == 'skip' and env_dst and not env_dst.startswith('\\\\\\\\'):\n")
    rp = os.path.join(BOX, 'share_backup.py')
    open(rp, 'w', encoding='utf-8').write(red)
    v = RF.judge('info 分支拿掉', 'I-1', RF.observations(base), run(rp))
    print(' ', v.state, getattr(v, 'why', ''))
    print(RF.summary([v]))
    ok = all(x[1] for x in base) and v.state == RF.VALID
finally:
    shutil.rmtree(BOX, ignore_errors=True)
print('沙盒已清:%s' % (not os.path.exists(BOX)))
sys.exit(0 if ok else 1)
