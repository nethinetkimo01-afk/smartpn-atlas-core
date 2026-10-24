# -*- coding: utf-8 -*-
r"""往來 045 第一項第 4 點:sim129 那份 update_settings.json 改回預設(拿掉 field_lock 鍵,不靠改設定檔讓它能按)。
另:sim129 自己的測試包(_update_src\第17批_…)是用拿掉 field_lock 之前的程式出的 ⇒ 移到 <SIM>\_superseded_045\(移動,不刪),
    再用現行程式重出一份同批號的測試包(不給 129、不放 129 共享、不標已核准、不裝)。
不停任何行程(045 第四節)。用法:python tools\_045_sim129_reset.py
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
SIM = r'D:\smartpn-station-sim129'
SP = os.path.join(SIM, 'flask_backend', 'update_settings.json')
REPO_SP = os.path.join(os.path.dirname(HERE), 'flask_backend', 'update_settings.json')
SRC = os.path.join(SIM, '_update_src')
OLD = os.path.join(SIM, '_superseded_045')


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:12]


def main():
    before = json.load(open(SP, encoding='utf-8-sig'))
    print('sim129 設定檔(改前)sha', sha(SP), 'field_lock =', before.get('field_lock', '(沒有這個鍵)'))
    if 'field_lock' in before:
        before.pop('field_lock')
        json.dump(before, open(SP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    after = json.load(open(SP, encoding='utf-8-sig'))
    repo = json.load(open(REPO_SP, encoding='utf-8-sig'))
    print('sim129 設定檔(改後)sha', sha(SP), '有 field_lock 鍵:', 'field_lock' in after)
    diff = sorted(k for k in set(after) | set(repo) if after.get(k) != repo.get(k))
    print('與程式樹預設那份不同的鍵:', diff or '(無)')
    os.makedirs(OLD, exist_ok=True)
    for n in sorted(os.listdir(SRC)):
        if n.startswith('第17批_'):
            dst = os.path.join(OLD, n)
            if os.path.exists(dst):
                print('[X] 已有同名移出位置,不覆蓋:', dst)
                return 2
            shutil.move(os.path.join(SRC, n), dst)
            print('舊測試包移到:', dst)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'build_update_pack.py'), '--batch', '17', '--name', 'sim129更新鍵驗收_不給129',
                        '--out', SRC,
                        '--scope', 'sim129 更新鍵驗收用測試包(往來 034 第二、三項;往來 045 第一項拿掉 field_lock 後重出)。不給 129、不放 129 共享、不標已核准、不裝。'],
                       capture_output=True, encoding='utf-8', errors='replace')
    print('重出測試包 rc=%d\n%s%s' % (r.returncode, r.stdout[-2000:], r.stderr[-1500:]))
    print('更新來源內容:', os.listdir(SRC))
    return 0 if r.returncode == 0 and not diff else 1


if __name__ == '__main__':
    sys.exit(main())
