# -*- coding: utf-8 -*-
"""往來 041 第一項第 2 點:第 2 輪起的掃描/替換啟動器。

第 1 輪掃描字串是從 IE交接說明.md 第 48 行當場取的;那一行已換掉,所以第 2 輪起改從
DC 版本線 HEAD 的同一行取(版本線不改寫,041 第一項第 3 點)。取出後只放進子行程環境變數
ATLAS_SCAN_TOKEN,不印、不寫檔;先比對指紋與第 1 輪 jsonl 的 fp 相同才跑。

用法:python tools/run_041_scan.py scan     → 經 heavy.py 類 1 跑 scan_041_pw.py
      python tools/run_041_scan.py fix <段名> [...]  → 跑 fix_041_replace.py
      python tools/run_041_scan.py fixall     → 對 jsonl 裡全部 seg 跑 fix(已處理的檔自動跳過)
      python tools/run_041_scan.py fixdocs    → 同 fixall,但 .py 與二進位命中不換(交中樞裁)
"""
import hashlib
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
REPO = r'D:\smartpn-datacenter'
OUTD = r'D:\smartpn-datacenter\DC\5_產出\041_往來'
SCAN = os.path.join(OUTD, '041第一項_密碼全掃_分段.jsonl')
FIX = os.path.join(OUTD, '041第一項_逐處處理.jsonl')
HERE = os.path.dirname(os.path.abspath(__file__))


def token():
    r = subprocess.run(['git', '-C', REPO, 'show', 'HEAD:DC/1_規格/IE交接說明.md'],
                       capture_output=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        print('版本線讀不到 IE交接說明.md(exit %d),不跑' % r.returncode)
        sys.exit(2)
    lines = r.stdout.replace('\r\n', '\n').split('\n')
    m = re.search(r'密碼\s*([^\s|)）]+)', lines[47]) if len(lines) > 47 else None
    if not m:
        print('版本線第 48 行找不到「密碼 <字>」,不跑')
        sys.exit(2)
    tok = m.group(1)
    fp = hashlib.sha256(tok.encode('utf-8')).hexdigest()[:12]
    fps = set()
    for ln in open(SCAN, encoding='utf-8'):
        d = json.loads(ln)
        if d.get('fp'):
            fps.add(d['fp'])
    if fps != {fp}:
        print('指紋對不上第 1 輪(本輪 %s,jsonl %s),不跑' % (fp, sorted(fps)))
        sys.exit(2)
    print('字串指紋 %s 與第 1 輪相同' % fp)
    return tok


def main():
    mode = sys.argv[1]
    env = dict(os.environ, ATLAS_SCAN_TOKEN=token())
    if mode == 'scan':
        cmd = [sys.executable, os.path.join(HERE, 'heavy.py'), 'run', '1', 'PW041_scan', '--',
               sys.executable, os.path.join(HERE, 'scan_041_pw.py'), SCAN]
    elif mode == 'fix':
        cmd = [sys.executable, os.path.join(HERE, 'fix_041_replace.py'), SCAN, FIX] + sys.argv[2:]
    elif mode in ('fixall', 'fixdocs'):
        segs = []
        for ln in open(SCAN, encoding='utf-8'):
            d = json.loads(ln)
            if d['kind'] == 'seg' and d['seg'] not in segs:
                segs.append(d['seg'])
        # fixdocs(第 4 輪):程式檔(.py)與二進位命中不換,另交中樞裁
        skip = ['--skip-ext', '.py', '--skip-binary'] if mode == 'fixdocs' else []
        cmd = [sys.executable, os.path.join(HERE, 'fix_041_replace.py')] + skip + [SCAN, FIX] + segs
    else:
        print('不認得的模式', mode)
        sys.exit(2)
    sys.exit(subprocess.run(cmd, env=env).returncode)


if __name__ == '__main__':
    main()
