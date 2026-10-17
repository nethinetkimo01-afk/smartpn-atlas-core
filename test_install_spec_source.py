# -*- coding: utf-8 -*-
"""C-1489:規格來源在任何啟動器下都成立(工單 20261015〈安裝目標路徑與開機自啟_129實戰缺陷〉缺陷五 / 三之一)。

在暫存的假安裝目標上(<根>\\flask_backend\\ie_excel_source.py + <根>\\spec\\IE_spec_Jim.xlsx)用安裝鏈同一支 verify_spec 驗:
  T1 帶變數 → 讀得到、解析得出欄位表
  T2 不帶變數(= 換另一個啟動器、沒人設)→ 仍讀 <根>\\spec 那一份
  T3 變數指到不存在的檔 → 驗證失敗(安裝必須停在這一步)
  T4 不帶變數、<根>\\spec 也沒有檔 → 驗證失敗(不得悄悄落到開發機路徑)
  T5 start.bat:沒人設變數、<根>\\spec 有檔 → 自動補上;已設 → 不覆蓋
  python test_install_spec_source.py             現行
  python test_install_spec_source.py --redproof  改前版本(cb1ce9a)的 ie_excel_source / start.bat:T2、T5 必紅
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

if getattr(sys.stdout, 'reconfigure', None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF       # noqa: E402  紅向框架(第十六項第 1 件)
sys.path.insert(0, os.path.join(ROOT, 'deploy_129'))
import _deploy_129 as dep   # noqa: E402

SPEC = r'D:\smartpn-datacenter\DC\1_規格\IE規格書_Jim版.xlsx'
OLD_REV = 'cb1ce9a'


def src_of(rel, old):
    if old:
        p = subprocess.run(['git', '-C', ROOT, 'show', '%s:%s' % (OLD_REV, rel)], capture_output=True)
        return p.stdout
    return open(os.path.join(ROOT, *rel.split('/')), 'rb').read()


def run(old=False, obs=None):
    res = []
    obs = [] if obs is None else obs
    base = tempfile.mkdtemp(prefix='specsrc_')

    def check(name, ok, got):
        res.append(ok)
        # 觀測值 = 被測程式(verify_spec / start.bat)的實際輸出;暫存路徑換成 <TMP>,免得每輪亂數路徑假裝「變了」
        g = str(got).replace(base.replace('\\', '\\\\'), '<TMP>').replace(base, '<TMP>')
        obs.append((name.split(' ')[0], ok, g))
        print('  [%s] %s — %s' % ('OK' if ok else 'NG', name, got))

    try:
        root = os.path.join(base, 'site')
        os.makedirs(os.path.join(root, 'flask_backend'))
        open(os.path.join(root, 'flask_backend', 'ie_excel_source.py'), 'wb').write(src_of('flask_backend/ie_excel_source.py', old))
        spec_dst = os.path.join(root, 'spec', 'IE_spec_Jim.xlsx')
        os.makedirs(os.path.dirname(spec_dst))
        shutil.copyfile(SPEC, spec_dst)
        check('前提:假安裝目標與規格檔都在', os.path.isfile(spec_dst), spec_dst)
        ok, d = dep.verify_spec(sys.executable, root, spec_dst, use_env=True)
        check('T1 帶變數 → 讀得到、解析得出欄位表', ok, d)
        ok, d = dep.verify_spec(sys.executable, root, spec_dst, use_env=False)
        check('T2 不帶變數(換另一個啟動器)→ 仍讀安裝目標底下那一份', ok, d)
        ok, d = dep.verify_spec(sys.executable, root, os.path.join(root, 'spec', 'no_such.xlsx'), use_env=True)
        check('T3 變數指到不存在的檔 → 驗證失敗', not ok, d)
        os.remove(spec_dst)
        ok, d = dep.verify_spec(sys.executable, root, spec_dst, use_env=False)
        check('T4 不帶變數、安裝目標也沒有檔 → 驗證失敗(不落到開發機路徑)', not ok, d)
        shutil.copyfile(SPEC, spec_dst)
        bat = src_of('flask_backend/start.bat', old).decode('ascii', 'replace')
        lines = [ln for ln in bat.splitlines() if 'ATLAS_IE_SPEC_XLSX' in ln and not ln.strip().upper().startswith(('REM', 'ECHO'))]
        probe = os.path.join(root, 'probe.bat')
        with open(probe, 'w', encoding='ascii', newline='\r\n') as f:
            f.write('@echo off\ncd /d "%~dp0"\n' + '\n'.join(lines) + '\necho SPEC=%ATLAS_IE_SPEC_XLSX%\n')
        env = {k: v for k, v in os.environ.items() if k.upper() != 'ATLAS_IE_SPEC_XLSX'}
        p = subprocess.run(['cmd', '/c', probe], capture_output=True, encoding='mbcs', errors='replace', env=env)
        got = (re.search(r'SPEC=(.*)', p.stdout or '') or [None, ''])[1].strip()
        p2 = subprocess.run(['cmd', '/c', probe], capture_output=True, encoding='mbcs', errors='replace', env=dict(env, ATLAS_IE_SPEC_XLSX=r'X:\keep.xlsx'))
        got2 = (re.search(r'SPEC=(.*)', p2.stdout or '') or [None, ''])[1].strip()
        check('T5 start.bat:沒人設 → 補上 <根>\\spec;已設 → 不覆蓋',
              os.path.normcase(got) == os.path.normcase(spec_dst) and got2 == r'X:\keep.xlsx', '沒人設→%r;已設→%r' % (got, got2))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    return res


def main():
    if '--redproof' in sys.argv:
        # 紅向框架:先跑正向(現行)取觀測值基準
        print('正向(現行,取觀測值基準)')
        obs0 = []
        run(old=False, obs=obs0)
        base_obs = RF.observations(obs0)
        # 機制層:改前版本兩支檔都要取得到,且至少一支與現行不同
        mech, diffs = None, []
        for rel in ('flask_backend/ie_excel_source.py', 'flask_backend/start.bat'):
            o = src_of(rel, True)
            if not o:
                mech = '改前版本 %s 取不到 %s' % (OLD_REV, rel)
            elif o != src_of(rel, False):
                diffs.append(rel)
        if mech is None and not diffs:
            mech = '改前版本 %s 的兩支檔與現行完全相同' % OLD_REV
        print('紅向:改前版本 %s 的 ie_excel_source.py / start.bat(與現行不同:%s)' % (OLD_REV, diffs))
        obs1 = []
        r = run(old=True, obs=obs1)
        red = [n for n, i in (('T2', 2), ('T5', 5)) if not r[i]]
        vs = [RF.judge('改前版本 %s → %s' % (OLD_REV, t), t, base_obs, obs1, mech) for t in ('T2', 'T5')]
        for v in vs:
            print('  ' + v.line())
        print('紅向結果:翻紅 %s(T2、T5 必須紅)' % '、'.join(red))
        print('紅向框架:' + RF.summary(vs))
        return 0 if (len(red) == 2 and all(v.counted for v in vs)) else 1
    r = run()
    print('%d/%d' % (r.count(True), len(r)))
    return 0 if all(r) else 1


if __name__ == '__main__':
    sys.exit(main())
