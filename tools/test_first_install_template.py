# -*- coding: utf-8 -*-
"""往來 004 第一項驗收:首裝例外.txt.範本(出包時 make_folder 產生)。
對一個已組好的【129上線_複製這個_*】資料夾跑;核可程式 oneclick_install.py 原檔複製到暫存區、只呼叫第 0 步(唯讀),什麼都不裝。
  P1 資料夾裡有 首裝例外.txt.範本,三行:本包 MANIFEST sha256 / Jim:同意首裝 / 日期 YYYY-MM-DD;sha256 與 MANIFEST 實算相符
  P2 改名成 首裝例外.txt → 第 0 步放行('exception')
  P3 範本不在雜湊清單裡(列了的話改名後第 1 步會找不到檔)
  R1 紅向:範本裡的 sha256 改一個字元(再改名)→ 第 0 步必須擋下並印出原因
  R2 紅向:只留 .範本、不改名 → 第 0 步必須擋下
兩個紅向過紅向框架(破壞前先斷言破壞生效;觀測值 = 第 0 步的結果)。
用法:python tools/test_first_install_template.py <129上線_複製這個_* 資料夾>
"""
import hashlib
import importlib.util
import io
import os
import re
import shutil
import sys
import tempfile
import time
from contextlib import redirect_stdout

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redframe as RF            # noqa: E402

TPL = '首裝例外.txt.範本'
EXC = '首裝例外.txt'
RES = []


def ck(fid, ok, got=''):
    RES.append((fid, bool(ok), got))
    print(('✓ ' if ok else '✗ ') + fid + ('' if ok else '   ← ' + str(got)[:300]))


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def step0(folder_copy, pack):
    """在暫存複本裡載入核可程式(HERE = 複本資料夾),只跑第 0 步;回 (結果, 印出的字)。"""
    spec = importlib.util.spec_from_file_location('oneclick_t%d' % time.monotonic_ns(), os.path.join(folder_copy, 'oneclick_install.py'))
    m = importlib.util.module_from_spec(spec)
    buf = io.StringIO()
    with redirect_stdout(buf):
        spec.loader.exec_module(m)
        try:
            r = m.step0_approval(pack)
        except m.Stop as e:
            r = 'stop:%s' % (getattr(e, 'detail', '') or str(e))
    return r, buf.getvalue()


def make_copy(src, tmp, name, tpl_text=None, rename=False):
    """複本只放第 0 步會讀的東西:核可程式、安裝包的 MANIFEST.json 與 approval.json、(範本或改名後的例外檔)。"""
    d = os.path.join(tmp, name)
    pk = next(x for x in os.listdir(src) if x.startswith('安裝包_') and os.path.isdir(os.path.join(src, x)))
    os.makedirs(os.path.join(d, pk))
    for f in ('MANIFEST.json', 'approval.json'):
        shutil.copyfile(os.path.join(src, pk, f), os.path.join(d, pk, f))
    shutil.copyfile(os.path.join(src, 'oneclick_install.py'), os.path.join(d, 'oneclick_install.py'))
    if tpl_text is not None:
        with open(os.path.join(d, EXC if rename else TPL), 'w', encoding='utf-8', newline='\r\n') as f:
            f.write(tpl_text)
    return d, os.path.join(d, pk)


def main():
    src = os.path.abspath(sys.argv[1])
    pk = next(x for x in os.listdir(src) if x.startswith('安裝包_') and os.path.isdir(os.path.join(src, x)))
    msha = sha(os.path.join(src, pk, 'MANIFEST.json'))
    tp = os.path.join(src, TPL)
    txt = open(tp, encoding='utf-8-sig').read() if os.path.isfile(tp) else ''
    lines = [l for l in txt.replace('\r\n', '\n').split('\n') if l.strip()]
    ok_date = len(lines) == 3 and bool(re.fullmatch(r'20\d\d-\d\d-\d\d', lines[2]))
    ck('P1 資料夾有 %s,三行 = MANIFEST sha256 / Jim:同意首裝(半形冒號,核可程式只認這個)/ 日期' % TPL,
       len(lines) == 3 and lines[0] == msha and lines[1] == 'Jim:同意首裝' and ok_date, lines)
    hl = open(os.path.join(src, '雜湊清單.txt'), encoding='utf-8-sig').read()
    ck('P3 範本不在雜湊清單裡', TPL not in hl and EXC not in hl, '')
    tmp = tempfile.mkdtemp(prefix='firstinst_')
    try:
        d, p = make_copy(src, tmp, 'ok', txt, rename=True)
        r, out = step0(d, p)
        ck('P2 改名成 %s → 第 0 步放行' % EXC, r == 'exception', (r, out[-300:]))
        base = RF.observations([('P2', r == 'exception', r)])
        vs = []
        # R1:sha256 改一個字元
        bad_sha = msha[:-1] + ('0' if msha[-1] != '0' else '1')
        mech = None
        try:
            bad_txt = RF.replace_once(txt, msha, bad_sha)
        except RF.RedInvalid as ex:
            mech, bad_txt = str(ex), txt
        d1, p1 = make_copy(src, tmp, 'r1', bad_txt, rename=True)
        assert sha(os.path.join(p1, 'MANIFEST.json')) == msha and bad_sha in open(os.path.join(d1, EXC), encoding='utf-8').read()
        r1, out1 = step0(d1, p1)
        v1 = RF.judge('R1 範本 sha256 改一個字元', 'P2', base, [('P2', r1 == 'exception', r1)], mech)
        vs.append(v1)
        ck('R1 紅向:sha256 改一個字元 → 第 0 步擋下並印原因(框架判有效)', v1.counted and r1.startswith('stop:') and '不是這個包' in out1, (v1.state, r1, out1[-200:]))
        # R2:只留 .範本
        d2, p2 = make_copy(src, tmp, 'r2', txt, rename=False)
        assert os.path.isfile(os.path.join(d2, TPL)) and not os.path.isfile(os.path.join(d2, EXC))
        r2, out2 = step0(d2, p2)
        v2 = RF.judge('R2 只留 .範本、不改名', 'P2', base, [('P2', r2 == 'exception', r2)])
        vs.append(v2)
        ck('R2 紅向:只留 .範本 → 第 0 步擋下(框架判有效)', v2.counted and r2.startswith('stop:'), (v2.state, r2))
        for v in vs:
            print('  ' + v.line())
        print('紅向框架:' + RF.summary(vs))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    bad = [x for x in RES if not x[1]]
    print('首裝例外範本:共 %d 條,沒過 %d' % (len(RES), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
