# -*- coding: utf-8 -*-
"""build_install_pack.py -- 做 129 一次性上線包(自包裹:Python 環境 + 相依套件 + 程式 + 安裝程式;安裝時零網路零登入零憑證)。

輸出資料夾(預設):D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\SmartPN_Install_129\\
    INSTALL_129.bat          純 ASCII(建包時機械驗證,有任何非 ASCII 位元組就中止)
    installer\\install_129.py
    payload\\python\\...       可攜式 Python(取自本機已裝的同版本,只拿需要的)+ 已解開的相依套件
    payload\\app\\...          程式(flask_backend + 前端頁 + 規格 Excel 的副本)
    payload\\MANIFEST.json    每個檔的 sha256(安裝程式逐項核對,空清單一律不接受)
用法:python tools\\build_install_pack.py [--out 資料夾]
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, '..'))
PYHOME = os.path.dirname(sys.executable)
OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129'
SPEC_XLSX = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'
WHEELS = os.path.join(REPO, 'deploy_129', 'wheels')
BASE_BATCH = 11
LEAK_VOCAB = os.environ.get('ATLAS_LEAK_VOCAB', r'D:\smartpn-secrets\leak_vocab.txt')

SKIP_LIB = {'site-packages', 'test', 'tests', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'lib2to3', 'pydoc_data', '__pycache__', 'venv'}
SKIP_DLL = {'_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll'}
APP_SKIP_DIRS = {'tests', 'test_output', 'backup', 'data', '__pycache__', 'wheels', 'node_modules', '.git'}
APP_SKIP_EXT = {'.pyc', '.log', '.db', '.db-wal', '.db-shm', '.bak'}
# 與 build_update_pack 同口徑：暫存／探針檔不得進安裝包（CHG-20261119-10）
_SCRATCH_NAME_RE = re.compile(r'^(_tmp_|tmp_|scratch_)', re.I)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def copy_runtime(dst):
    os.makedirs(dst)
    for f in ('python.exe', 'pythonw.exe', 'python3.dll', 'LICENSE.txt'):
        if os.path.exists(os.path.join(PYHOME, f)):
            shutil.copy2(os.path.join(PYHOME, f), dst)
    for f in os.listdir(PYHOME):
        if f.lower().startswith(('python3', 'vcruntime', 'msvcp', 'concrt', 'vccorlib')) and f.lower().endswith('.dll'):
            shutil.copy2(os.path.join(PYHOME, f), dst)
    os.makedirs(os.path.join(dst, 'DLLs'))
    for f in os.listdir(os.path.join(PYHOME, 'DLLs')):
        if f not in SKIP_DLL:
            shutil.copy2(os.path.join(PYHOME, 'DLLs', f), os.path.join(dst, 'DLLs', f))
    shutil.copytree(os.path.join(PYHOME, 'Lib'), os.path.join(dst, 'Lib'),
                    ignore=lambda d, names: [n for n in names if n in SKIP_LIB or n.endswith('.pyc')])
    sp = os.path.join(dst, 'Lib', 'site-packages')
    os.makedirs(sp, exist_ok=True)
    tag = 'cp%d%d' % sys.version_info[:2]
    n = 0
    for w in sorted(os.listdir(WHEELS)):
        m = re.search(r'-(cp\d+)-', w)
        if m and m.group(1) != tag:
            continue                                  # 只裝與這支 Python 同版本的二進位 wheel
        with zipfile.ZipFile(os.path.join(WHEELS, w)) as z:
            z.extractall(sp)
        n += 1
    return n


def tracked_and_new():
    out = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=REPO,
                         capture_output=True).stdout.split(b'\0')
    return [x.decode('utf-8') for x in out if x]


def copy_app(dst):
    os.makedirs(dst)
    n = 0
    for rel in tracked_and_new():
        parts = rel.replace('\\', '/').split('/')
        top = parts[0]
        keep = (top == 'flask_backend') or (len(parts) == 1 and parts[0].endswith(('.html', '.js')))
        if not keep:
            continue
        if any(p in APP_SKIP_DIRS for p in parts[:-1]) or os.path.splitext(parts[-1])[1].lower() in APP_SKIP_EXT:
            continue
        if _SCRATCH_NAME_RE.match(parts[-1]) or parts[-1].endswith(('.tmp.py', '.tmp.html')):
            continue
        src = os.path.join(REPO, *parts)
        if not os.path.isfile(src):
            continue
        d = os.path.join(dst, *parts)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(src, d)
        n += 1
    # 規格條 16:129 的更新鈕在 5140 用 service 模式真機按過成功之前,不得交給現場的人按 ⇒ 安裝包出廠 field_lock=true
    #(只有 admin 能按)。條 15 滿足後,由 Jim 的指示改這一個旗標,不必改程式。
    # ★【作廢 · 往來 045 第一項】上面兩行註解查不到條文(條 16 沒有「只有 admin 能按」這句),原文不刪。
    #   照 2-05 條 6:只有 manager 看得到、按得動 ⇒ 出廠不再寫 field_lock;程式也已不讀這個鍵。
    _us = os.path.join(dst, 'flask_backend', 'update_settings.json')
    if os.path.isfile(_us):
        _d = json.load(open(_us, encoding='utf-8-sig'))
        if _d.pop('field_lock', None) is not None:
            json.dump(_d, open(_us, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.makedirs(os.path.join(dst, 'spec'), exist_ok=True)
    shutil.copy2(SPEC_XLSX, os.path.join(dst, 'spec', 'IE_spec_Jim.xlsx'))      # ASCII 檔名:啟動腳本裡不得出現非 ASCII
    os.makedirs(os.path.join(dst, 'flask_backend', 'data'), exist_ok=True)       # 空的資料夾;庫在安裝時才建
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=REPO, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=REPO, capture_output=True, text=True).stdout.strip())
    with open(os.path.join(dst, 'VERSION.json'), 'w', encoding='utf-8') as f:
        json.dump({'batch': BASE_BATCH, 'built_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'source_commit': head,
                   'source_dirty': dirty}, f, ensure_ascii=False)
    return n


def leak_scan(app_dir):
    if not os.path.exists(LEAK_VOCAB):
        return None
    vocab = [l.strip() for l in open(LEAK_VOCAB, encoding='utf-8', errors='replace') if l.strip() and not l.startswith('#')]
    hits = []
    for dp, dn, fn in os.walk(app_dir):
        for f in fn:
            if os.path.splitext(f)[1].lower() not in ('.py', '.html', '.js', '.json', '.md', '.txt', '.csv', '.sql', '.bat'):
                continue
            try:
                t = open(os.path.join(dp, f), encoding='utf-8', errors='ignore').read()
            except Exception:
                continue
            for v in vocab:
                if v in t:
                    hits.append((os.path.relpath(os.path.join(dp, f), app_dir), 'vocab-hit'))
                    break
    return hits


def main():
    out = OUT
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]
    if os.path.exists(out):
        def _rw(fn, path, exc):                  # Python 安裝目錄裡的檔案帶唯讀屬性;不先去掉就刪不掉
            os.chmod(path, 0o700)
            fn(path)
        shutil.rmtree(out, onerror=_rw)
    pay = os.path.join(out, 'payload')
    os.makedirs(pay)
    print('1) 可攜式 Python(取自 %s)…' % PYHOME)
    nw = copy_runtime(os.path.join(pay, 'python'))
    print('   解開相依套件 wheel %d 個' % nw)
    print('2) 程式…')
    na = copy_app(os.path.join(pay, 'app'))
    print('   程式檔 %d 個' % na)
    hits = leak_scan(os.path.join(pay, 'app'))
    print('3) 洩漏掃描(詞庫在):%s' % ('略過(沒有詞庫檔)' if hits is None else ('命中 %d' % len(hits))))
    if hits:
        print('   ', hits[:10])
        sys.exit(3)
    bad_db = [f for dp, dn, fn in os.walk(pay) for f in fn if f.lower().endswith(('.db', '.db-wal', '.db-shm', '.sqlite'))]
    if bad_db:
        print('包裡不得有資料庫檔:', bad_db[:5])
        sys.exit(3)
    print('4a) BUILD.json(版本標示:批次號 + 程式檔指紋,執行時由程式自己比對)…')
    sys.path.insert(0, os.path.join(REPO, 'flask_backend'))
    import version_info as _vi
    _fp = _vi.compute(os.path.join(pay, 'app'))['fingerprint']
    with open(os.path.join(pay, 'app', 'flask_backend', 'BUILD.json'), 'w', encoding='utf-8') as f:
        json.dump({'batch': BASE_BATCH, 'fingerprint': _fp, 'built_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}, f, ensure_ascii=False)
    print('   批次 %s 指紋 %s' % (BASE_BATCH, _fp))
    print('4) MANIFEST…')
    files = {}
    for sub in ('python', 'app'):
        base = os.path.join(pay, sub)
        for dp, dn, fn in os.walk(base):
            for f in fn:
                p = os.path.join(dp, f)
                files[(sub + '/' + os.path.relpath(p, base).replace('\\', '/'))] = sha(p)
    assert files, '母體為空'
    with open(os.path.join(pay, 'MANIFEST.json'), 'w', encoding='utf-8') as f:
        json.dump({'built_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'batch': BASE_BATCH, 'count': len(files), 'files': files}, f)
    print('   %d 個檔逐一記 sha256' % len(files))
    print('5) 安裝程式…')
    os.makedirs(os.path.join(out, 'installer'))
    shutil.copy2(os.path.join(HERE, 'install_pack', 'install_129.py'), os.path.join(out, 'installer'))
    bat = os.path.join(out, 'INSTALL_129.bat')
    shutil.copy2(os.path.join(HERE, 'install_pack', 'INSTALL_129.bat'), bat)
    shutil.copy2(os.path.join(HERE, 'install_pack', '操作卡_現場兩個動作.html'), out)                       # 一頁繁體中文操作卡(現場兩個動作:雙擊、UAC 按是)
    a4 = os.path.join(os.path.dirname(SPEC_XLSX), 'M1_IE', '故障應變_A4提示.html')
    if os.path.exists(a4):
        shutil.copy2(a4, out)                                                                              # 放 129 旁邊的 A4 三行提示
    shutil.copy2(os.path.join(HERE, 'install_pack', 'field_report.py'), os.path.join(out, 'installer'))
    shutil.copy2(os.path.join(HERE, '..', 'flask_backend', 'sched_guard.py'), os.path.join(out, 'installer'))     # ★排程白名單那唯一一份(C-1458):安裝端用同一份,不手寫第二份
    shutil.copy2(os.path.join(HERE, 'install_pack', 'takeover.py'), os.path.join(out, 'installer'))           # 接手舊版(5000 被七月舊版佔住時)
    shutil.copy2(os.path.join(HERE, 'install_pack', 'field_checkup.py'), os.path.join(out, 'installer'))      # 裝之前先跑的體檢(只讀)
    shutil.copy2(os.path.join(HERE, 'install_pack', 'FIELD_CHECKUP.bat'), out)
    shutil.copy2(os.path.join(HERE, 'install_pack', '現場體檢.bat'), out)
    shutil.copy2(os.path.join(HERE, 'install_pack', 'FIELD_REPORT.bat'), out)
    shutil.copy2(os.path.join(HERE, 'install_pack', '現場回報.bat'), out)                                    # 裝完跑一次:把 6 項現場事實寫成一個檔存到共享
    accept = os.path.join(os.path.dirname(SPEC_XLSX), 'M1_IE', '129現場驗收單.md')
    shutil.copy2(accept, out)
    shutil.copy2(os.path.join(os.path.dirname(accept), '上線第一天操作順序.md'), out)
    for b in (bat, os.path.join(out, 'FIELD_REPORT.bat'), os.path.join(out, '現場回報.bat'), os.path.join(out, 'FIELD_CHECKUP.bat'), os.path.join(out, '現場體檢.bat')):
        raw = open(b, 'rb').read()
        nonascii = [i for i, x in enumerate(raw) if x > 127]
        assert not nonascii, '%s 含非 ASCII 位元組(位置 %s)——cp950 會把它當命令' % (os.path.basename(b), nonascii[:5])
    print('   五支 .bat 非 ASCII 位元組 = 0(機械驗證)')
    for dp, dn, fn in os.walk(out):              # 複製來的檔案去掉唯讀屬性(安裝/清理才不會卡)
        for f in fn:
            try:
                os.chmod(os.path.join(dp, f), 0o600 | 0o100)
            except OSError:
                pass
    size = sum(os.path.getsize(os.path.join(dp, f)) for dp, dn, fn in os.walk(out) for f in fn)
    print('完成:%s  共 %d 檔、%.1f MB' % (out, len(files) + 3, size / 1048576))


if __name__ == '__main__':
    main()
