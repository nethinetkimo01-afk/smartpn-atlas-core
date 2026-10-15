# -*- coding: utf-8 -*-
"""C-1488:安裝目標「偵測 + 確認」(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉第一項)。

  S1 安裝鏈程式碼(非註解、非文件字串)沒有寫死的磁碟機路徑字串(備份落點 _backup_129 除外,那不是安裝路徑)
  S2 兩套安裝 + 有人在聽其中一套(命令列絕對路徑)→ 停手,且兩套路徑都印出來
  S3 現場在服務 A、包預設 B → 停手,印「現場在服務的是 A,包預設是 B,兩者不一致」
  S4 全新機器(沒人聽、沒有其他安裝)→ 用包內預設,並印出用的是哪一個
  S5 沒人聽但有兩套 → 停手
  S6 中樞確認檔 = 正在服務的 A、機器上兩套 → 採用 A
  S7 中樞確認檔 = B 但正在服務的是 A → 停手(確認檔壓不過現場事實)
  S8 只靠一條 ONSTART 排程指到的第二套,也會出現在候選清單(印出排程名)
  前提:假安裝目錄真的建出來(母體非空)
  python test_install_target_detect.py              驗現行
  python test_install_target_detect.py --redproof   ① 改前版本(cb1ce9a)S1 必紅 ② 把 decide 換成「永遠用預設路徑」(=寫死)S2/S3/S5/S7 必紅
"""
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'deploy_129'))
import _site_detect as site   # noqa: E402

CHAIN = ['deploy_129/_pack_main.py', 'deploy_129/_deploy_129.py', 'deploy_129/_rollback_129.py', 'deploy_129/_smoke_129.py',
         'deploy_129/_site_detect.py', 'flask_backend/me129_first_update.py',
         'tools/oneclick/oneclick_install.py', 'tools/oneclick/start_service.py']
OLD_REV = 'cb1ce9a'


def drive_literals(src):
    tree = ast.parse(src)
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and isinstance(node.body[0], ast.Expr) \
                and isinstance(getattr(node.body[0], 'value', None), ast.Constant) and isinstance(node.body[0].value.value, str):
            docs.add(id(node.body[0].value))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs \
                and re.match(r'^[A-Za-z]:[\\/]', node.value):
            out.append('第 %d 行 %r' % (node.lineno, node.value[:50]))
    return out


def mk_install(base, name):
    r = os.path.join(base, name)
    os.makedirs(os.path.join(r, 'flask_backend'), exist_ok=True)
    open(os.path.join(r, 'flask_backend', 'serve.py'), 'w').write('# fake\n')
    open(os.path.join(r, 'flask_backend', 'start.bat'), 'w').write('@echo off\n')
    return r


def scenarios(decide):
    res = []

    def check(name, ok, got):
        res.append(ok)
        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))

    base = tempfile.mkdtemp(prefix='detect_')
    try:
        A = mk_install(base, 'SmartPN_app')
        B = mk_install(base, 'atlas-core')
        C = mk_install(base, 'second_via_task')
        check('前提:三個假安裝都建出來', all(site.is_install(x) for x in (A, B, C)), base)
        cfg2 = {'default_root': B, 'port': 5000, 'known_roots': [A, B], '_path': 'cfg.json'}
        cfg1 = {'default_root': B, 'port': 5000, 'known_roots': [B], '_path': 'cfg.json'}
        lisA = [{'pid': 3140, 'exe': r'C:\X\python.exe', 'cmd': '"C:\\X\\python.exe" -u "%s\\flask_backend\\boot.py" run' % A}]
        txt = lambda d: '\n'.join(d['lines'])

        d = decide(5000, cfg=cfg2, tasks=[], lst=lisA)
        check('S2 兩套安裝 + 有人聽 A → 停手且兩套路徑都印出', not d['ok'] and A in txt(d) and B in txt(d), txt(d)[-160:])
        wd = r'C:\Users\u\AppData\Local\Programs\Python\Python314\python.exe %s\flask_backend\serve.py' % B
        check('S9 看門狗形狀的命令列(不加引號:直譯器路徑 + 空白 + 絕對 serve.py)→ 根目錄判成 B,不是「python.exe C:\…」',
              os.path.normcase(site.root_from_text(wd) or '') == os.path.normcase(B), site.root_from_text(wd))
        d = decide(5000, cfg=cfg1, tasks=[], lst=lisA)
        check('S3 服務 A ≠ 預設 B → 停手並印 A 與 B', not d['ok'] and ('現場在服務的是 %s' % A) in txt(d) and ('包預設是 %s' % B) in txt(d), txt(d)[-160:])
        d = decide(5000, cfg=cfg1, tasks=[], lst=[])
        check('S4 全新機器 → 用包內預設並印出', d['ok'] and d['root'] == os.path.normpath(B) and '包內預設路徑' in txt(d), d['root'])
        d = decide(5000, cfg=cfg2, tasks=[], lst=[])
        check('S5 沒人聽但兩套 → 停手', not d['ok'], txt(d)[-100:])
        cf = os.path.join(base, site.CONFIRM_NAME)
        json.dump({'root': A}, open(cf, 'w', encoding='utf-8'))
        d = decide(5000, cfg=cfg2, tasks=[], lst=lisA, confirm_paths=[cf])
        check('S6 確認檔 = 正在服務的 A → 採用 A', d['ok'] and d['root'] == os.path.normpath(A), d['root'])
        json.dump({'root': B}, open(cf, 'w', encoding='utf-8'))
        d = decide(5000, cfg=cfg2, tasks=[], lst=lisA, confirm_paths=[cf])
        check('S7 確認檔 = B 但正在服務的是 A → 停手', not d['ok'], txt(d)[-100:])
        task = {'name': 'SmartPN IE Server', 'enabled': True, 'triggers': ['boot'], 'command': r'C:\SmartPN\python\python.exe',
                'arguments': '"%s\\flask_backend\\boot.py" run' % C, 'workdir': '', 'user': 'S-1-5-18', 'runlevel': ''}
        d = decide(5000, cfg=cfg1, tasks=[task], lst=[])
        check('S8 ONSTART 排程指到的第二套出現在候選(印排程名)且停手', (not d['ok']) and C in txt(d) and 'SmartPN IE Server' in txt(d), txt(d)[-160:])
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return res


def static(read):
    bad = []
    for f in CHAIN:
        src = read(f)
        if src is None:
            continue
        for x in drive_literals(src):
            bad.append('%s %s' % (f, x))
    for b in bad:
        print('      ' + b)
    ok = not bad
    print('  [%s] S1 安裝鏈程式碼沒有寫死的磁碟機路徑字串 — 違規 %d 處' % ('OK' if ok else 'NG', len(bad)))
    return [ok]


def main():
    if '--redproof' in sys.argv:
        def read_old(f):
            p = subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (OLD_REV, f)], capture_output=True)
            return p.stdout.decode('utf-8', 'replace') if p.returncode == 0 else None
        print('紅向①:改前版本 %s 的安裝鏈(路徑寫死)' % OLD_REV)
        r1 = static(read_old)

        def hardcoded(port, cfg=None, explicit_root=None, confirm_paths=(), tasks=None, lst=None):
            return {'ok': True, 'root': os.path.normpath(cfg['default_root']), 'lines': ['(寫死:一律用預設路徑 %s)' % cfg['default_root']]}
        print('紅向②:decide 換成「永遠用預設路徑」')
        r2 = scenarios(hardcoded)
        need = {1: 'S2', 2: 'S3', 4: 'S5', 6: 'S7', 7: 'S8'}
        red = [need[i] for i in need if not r2[i]]
        print('紅向結果:① S1 %s;② 翻紅 %s' % ('紅' if not r1[0] else '綠(不合)', '、'.join(red)))
        return 0 if (not r1[0] and len(red) == len(need)) else 1

    def read(f):
        p = os.path.join(ROOT, *f.split('/'))
        return io.open(p, encoding='utf-8').read() if os.path.isfile(p) else None
    res = static(read) + scenarios(site.decide)
    print('%d/%d' % (res.count(True), len(res)))
    return 0 if all(res) else 1


if __name__ == '__main__':
    sys.exit(main())
