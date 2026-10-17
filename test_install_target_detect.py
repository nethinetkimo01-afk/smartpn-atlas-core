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
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF         # noqa: E402  紅向框架(第十六項第 1 件)
ROWS = []                     # [(fid, ok, 被測產品行為實際值)]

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


def scenarios(decide_in):
    res = []
    last = {}

    def decide(*a, **k):
        d = decide_in(*a, **k)
        last['d'] = d
        return d

    def check(name, ok, got):
        res.append(ok)
        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))
        nb = lambda x: None if x is None else str(x).replace(base, '<base>')  # noqa: E731
        d = last.pop('d', None)
        obs = (d.get('ok'), nb(d.get('root')), nb('\n'.join(d.get('lines') or []))) if d is not None else nb(got)
        ROWS.append((name.split(' ')[0], ok, obs))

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
        # ── 第 4 步續裝(v2r4 劇本 S2 實得:服務是一鍵安裝第 4 步自己停的 → 重跑主鏈時沒人聽 + 另一套 → 原本停手)
        json.dump({'root': B}, open(cf, 'w', encoding='utf-8'))
        d = decide(5000, cfg=cfg2, tasks=[], lst=[], confirm_paths=[cf], explicit_root=B, resume=True)
        check('R1 續裝:沒人聽 + 另一套 A + 確認檔 = 指定 = B → 沿用 B,並印出另一套不動', d['ok'] and d['root'] == os.path.normpath(B)
              and '第 4 步續裝' in txt(d) and A in txt(d), txt(d)[-200:])
        d = decide(5000, cfg=cfg2, tasks=[], lst=[], confirm_paths=[cf], explicit_root=B, resume=False)
        check('R2 同樣情況但不是續裝(第 2 步語意)→ 照舊停手', not d['ok'], txt(d)[-100:])
        d = decide(5000, cfg=cfg2, tasks=[], lst=[], confirm_paths=[], explicit_root=B, resume=True)
        check('R3 續裝但沒有確認檔 → 照舊停手', not d['ok'], txt(d)[-100:])
        d = decide(5000, cfg=cfg2, tasks=[], lst=[], confirm_paths=[cf], explicit_root=A, resume=True)
        check('R4 續裝但確認檔(B)≠ 指定(A)→ 照舊停手', not d['ok'], txt(d)[-100:])
        d = decide(5000, cfg=cfg2, tasks=[], lst=lisA, confirm_paths=[cf], explicit_root=B, resume=True)
        check('R5 續裝但現場其實有人在服務 A(≠ B)→ 照舊停手(續裝不放寬「有人在聽」那一支)', not d['ok'], txt(d)[-100:])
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
    ROWS.append(('S1', ok, bad))
    print('  [%s] S1 安裝鏈程式碼沒有寫死的磁碟機路徑字串 — 違規 %d 處' % ('OK' if ok else 'NG', len(bad)))
    return [ok]


def main():
    if '--redproof' in sys.argv:
        def read_cur(f):
            p = os.path.join(ROOT, *f.split('/'))
            return io.open(p, encoding='utf-8').read() if os.path.isfile(p) else None
        verdicts = []
        print('正向基準(沒破壞)')
        ROWS.clear()
        static(read_cur)
        scenarios(site.decide)
        base_obs = RF.observations(ROWS)

        CALLS = [0]
        _real_decide = site.decide

        def _counted(*a, **k):
            CALLS[0] += 1
            return _real_decide(*a, **k)
        site.decide = _counted     # 計數:紅向那一輪被測程式 site.decide 真的有被呼叫嗎

        def judge(name, target, mech=None):
            if CALLS[0] == 0:
                print('  (紅向「%s」那一輪被測程式 site.decide 被呼叫 0 次 —— 整個換成測試自寫的版本,沒有被測產品的觀測值)' % name)
            rows = list(ROWS) if (CALLS[0] or target == 'S1') else []
            v = RF.judge(name, target, base_obs, rows, mech)
            verdicts.append(v)
            print('  ' + v.line())
            return v

        def read_old(f):
            p = subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (OLD_REV, f)], capture_output=True)
            return p.stdout.decode('utf-8', 'replace') if p.returncode == 0 else None
        print('紅向①:改前版本 %s 的安裝鏈(路徑寫死)' % OLD_REV)
        ROWS.clear()
        r1 = static(read_old)
        v1 = judge('① 改前版本 %s 的安裝鏈' % OLD_REV, 'S1')

        # 紅向②(2026-10-17 改):破壞下在產品碼 _site_detect.decide 上 —— 在「算完候選、還沒做任何停手判斷」那一行
        #   之後直接 r.update(ok=True, root=default) 回傳(= 安裝目標寫死成包內預設),其餘偵測照真的跑。
        #   原寫法是整個換成測試自寫的 hardcoded(),被測 decide 被呼叫 0 次(恆等式)。
        import inspect
        mech2 = None
        broken = None
        try:
            src2 = RF.replace_once(inspect.getsource(_real_decide),
                                   '    target = explicit_root and os.path.normpath(explicit_root)',
                                   '    target = explicit_root and os.path.normpath(explicit_root)\n'
                                   "    r.update(ok=True, root=default); lines.append('  (紅向②破壞:寫死一律用預設路徑 %s)' % default); return r")
            ns = dict(site.__dict__)
            exec(compile(src2, site.__file__, 'exec'), ns)
            broken = ns['decide']
            if broken is _real_decide:
                mech2 = 'decide 沒被換掉'
        except RF.RedInvalid as ex:
            mech2 = str(ex)

        def hardcoded(*a, **k):
            CALLS[0] += 1                      # 被測產品(改壞的 decide)真的被呼叫
            return broken(*a, **k)
        print('紅向②:decide 換成「永遠用預設路徑」(改產品 decide 本體)')
        ROWS.clear()
        CALLS[0] = 0
        r2 = scenarios(hardcoded) if broken else [True] * 16
        v2 = judge('② decide 換成永遠用預設路徑', ('S2', 'S3', 'S5', 'S7', 'S8'), mech2)
        need = {1: 'S2', 3: 'S3', 5: 'S5', 7: 'S7', 8: 'S8'}         # scenarios 結果順序:前提、S2、S9、S3、S4、S5、S6、S7、S8、R1…(C-1493 插入 S9 後索引未跟著挪,10-15 修)
        red = [need[i] for i in need if not r2[i]]
        print('紅向③:decide 的續裝放寬拿掉(resume 一律當 False)')
        ROWS.clear()
        CALLS[0] = 0
        r3 = scenarios(lambda *a, **k: site.decide(*a, **dict(k, resume=False)))
        red3 = not r3[9]                                             # R1 在 scenarios 結果的第 10 項
        v3 = judge('③ 續裝放寬拿掉(resume 一律 False)', 'R1')
        print('紅向結果:① S1 %s;② 翻紅 %s;③ R1 %s' % ('紅' if not r1[0] else '綠(不合)', '、'.join(red), '紅' if red3 else '綠(不合)'))
        print('紅向框架:' + RF.summary(verdicts))
        return 0 if (not r1[0] and len(red) == len(need) and red3 and all(v.counted for v in verdicts)) else 1

    def read(f):
        p = os.path.join(ROOT, *f.split('/'))
        return io.open(p, encoding='utf-8').read() if os.path.isfile(p) else None
    res = static(read) + scenarios(site.decide)
    print('%d/%d' % (res.count(True), len(res)))
    return 0 if all(res) else 1


if __name__ == '__main__':
    sys.exit(main())
