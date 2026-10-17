# -*- coding: utf-8 -*-
"""工單 20261015 第十項(Jim 2026-10-15 15:06)自測:一鍵安裝第 0 步核可狀態 + approve_pack.py + 出包寫 approval.json。
  G1 包裡沒有 approval.json → 停在第 0 步          G2 狀態「未核准」→ 停在第 0 步
  G3 已核准且綁定這一包 → 往下                      G4 已核准但 MANIFEST sha256 是別包的 → 停
  G5 已核准但包名 ≠ 安裝包資料夾名 → 停             G6 已核准但驗收者/日期/範圍有空 → 停
  G7 未核准 + 有效 首裝例外.txt → 依例外往下        G8 例外寫的 sha256 不是這一包 → 停
  G9 例外沒有「Jim:」那句話 → 停                   G10 例外沒有日期 → 停
  G11 整支 main():未核准 → exit 10、畫面印 Jim 那句話、什麼都沒動(沒有主鏈紀錄/進場前庫備份/後續步驟)
  G12 approve_pack.py:核准後第 0 步放行、雜湊清單 approval.json 那行 == 實算;資料夾有別的檔被改 → 拒絕核准
  G13 出包(build_129_pack.write_approval)寫的記錄預設「未核准」、綁 MANIFEST sha256、gate_manifest 不把它算成多出來的檔
紅向(--redproof):①第 0 步換成什麼都不做 ⇒ G2 / G11 必須紅;②approve_pack 不核其餘雜湊 ⇒ G12 必須紅。
紅向框架(工單 20261017 第十六項第 1 件):先跑正向取觀測值;① 換掉後斷言 step0_approval 真的不是原物件,
② 對 approve_pack.py 的【暫存複本】走 RF.replace_once(錨點恰好一處;approve_pack.py 本身一個字不動);
RF.judge 比對被測斷言(G2/G11、G12)的實得值(第 0 步回傳/畫面、main 退出碼、核准子行程結果)。"""
import hashlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'oneclick'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402
RES = []
OBS = []      # 紅向框架:(fid, ok, got);got = 被測行為實得值(各斷言的 d)
MECH = []     # 紅向框架:破壞沒下成功的原因
MSG = '這一版尚未經 Jim 驗收,不得裝到正式機。請先完成驗收。'


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    OBS.append((n.split(' ')[0], bool(ok), d))
    print('  [%s] %s%s' % ('OK' if ok else 'NG', n, '' if ok else '   ← ' + str(d)[:400]))


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def mk(base, status='未核准', bind=None, name=None, fields=True):
    d = tempfile.mkdtemp(dir=base)
    pk = os.path.join(d, '安裝包_test')
    os.makedirs(pk)
    open(os.path.join(pk, '_pack_main.py'), 'w').write('raise SystemExit(99)\n')
    open(os.path.join(pk, 'MANIFEST.json'), 'w').write('{"files": {"x": "y"}}')
    msha = sha(os.path.join(pk, 'MANIFEST.json'))
    rec = {'包名': name or '安裝包_test', 'MANIFEST sha256': bind or msha, '驗收者': 'Jim' if fields else '', '驗收日期': '2026-10-16' if fields else '',
           '驗收範圍': '演練自測' if fields else '', '狀態': status}
    json.dump(rec, open(os.path.join(pk, 'approval.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    open(os.path.join(d, 'other.txt'), 'w').write('a')
    lines = ['h', ''] + ['%s  %s' % (sha(os.path.join(d, r)), r.replace(os.sep, '/')) for r in
                         (os.path.join('安裝包_test', 'MANIFEST.json'), os.path.join('安裝包_test', 'approval.json'), 'other.txt')] + ['x', 'y']
    open(os.path.join(d, '雜湊清單.txt'), 'w', encoding='utf-8-sig').write('\n'.join(lines) + '\n')
    return d, pk, msha


def load(red=None):
    for m in ('oneclick_install',):
        sys.modules.pop(m, None)
    oc = importlib.import_module('oneclick_install')
    if red == 1:
        orig = oc.step0_approval
        oc.step0_approval = lambda pack: 'approved'
        if getattr(oc, 'step0_approval') is orig:   # 紅向框架:屬性換掉式要斷言真的換掉了
            MECH.append('破壞沒下成功:oneclick_install.step0_approval 仍是原物件')
    return oc


def gate(oc, d, pk):
    oc.HERE = d
    buf = io.StringIO()
    try:
        with redirect_stdout(buf):
            r = oc.step0_approval(pk)
        return r, buf.getvalue()
    except oc.Stop as s:
        return ('stop', s.n, s.reason), buf.getvalue()


def main(red=None):
    RES.clear(); OBS.clear(); MECH.clear()
    base = tempfile.mkdtemp(prefix='apgate_')
    oc = load(red)
    try:
        d, pk, msha = mk(base)
        os.remove(os.path.join(pk, 'approval.json'))
        r, _ = gate(oc, d, pk)
        ck('G1 沒有 approval.json → 停在第 0 步', r == ('stop', 0, MSG), r)
        d, pk, msha = mk(base)
        r, out = gate(oc, d, pk)
        ck('G2 未核准 → 停在第 0 步、原因就是 Jim 那句話', r == ('stop', 0, MSG) and '未核准' in out, (r, out[-200:]))
        d, pk, msha = mk(base, '已核准')
        r, _ = gate(oc, d, pk)
        ck('G3 已核准且綁定這一包 → 往下', r == 'approved', r)
        d, pk, msha = mk(base, '已核准', bind='0' * 64)
        r, _ = gate(oc, d, pk)
        ck('G4 已核准但 MANIFEST sha256 是別包的 → 停', r == ('stop', 0, MSG), r)
        d, pk, msha = mk(base, '已核准', name='安裝包_別的')
        r, _ = gate(oc, d, pk)
        ck('G5 已核准但包名 ≠ 資料夾名 → 停', r == ('stop', 0, MSG), r)
        d, pk, msha = mk(base, '已核准', fields=False)
        r, _ = gate(oc, d, pk)
        ck('G6 已核准但驗收者/日期/範圍有空 → 停', r == ('stop', 0, MSG), r)
        d, pk, msha = mk(base)
        open(os.path.join(d, '首裝例外.txt'), 'w', encoding='utf-8').write('包 sha256:%s\nJim:我同意這一包先首裝\n日期:2026-10-16\n' % msha)
        r, out = gate(oc, d, pk)
        ck('G7 未核准 + 有效 首裝例外.txt → 依例外往下(且畫面寫明不等於已核准)', r == 'exception' and '不等於已核准' in out, (r, out[-200:]))
        open(os.path.join(d, '首裝例外.txt'), 'w', encoding='utf-8').write('包 sha256:%s\nJim:我同意\n日期:2026-10-16\n' % ('a' * 64))
        r, out = gate(oc, d, pk)
        ck('G8 例外寫的 sha256 不是這一包 → 停', r == ('stop', 0, MSG) and '不是這個包的' in out, (r, out[-200:]))
        open(os.path.join(d, '首裝例外.txt'), 'w', encoding='utf-8').write('包 sha256:%s\n日期:2026-10-16\n' % msha)
        r, out = gate(oc, d, pk)
        ck('G9 例外沒有「Jim:」那句話 → 停', r == ('stop', 0, MSG) and 'Jim:' in out, (r, out[-200:]))
        open(os.path.join(d, '首裝例外.txt'), 'w', encoding='utf-8').write('包 sha256:%s\nJim:我同意\n' % msha)
        r, out = gate(oc, d, pk)
        ck('G10 例外沒有日期 → 停', r == ('stop', 0, MSG) and '沒有日期' in out, (r, out[-200:]))
        # G11 整支 main
        d, pk, msha = mk(base)
        oc.HERE = d
        before = set(os.listdir(d))
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = oc.main()
        out = buf.getvalue()
        new = sorted(set(os.listdir(d)) - before)
        ck('G11 整支 main():未核准 → exit 10、畫面印 Jim 那句話、什麼都沒動(只多一份一鍵安裝紀錄,沒有第 1 步以後)',
           rc == 10 and MSG in out and '[第 1/6 步]' not in out and all(f.startswith('一鍵安裝紀錄_') for f in new), (rc, new, out[-300:]))
        # G12 approve_pack
        d, pk, msha = mk(base)
        ap = [sys.executable, os.path.join(ROOT, 'tools', 'oneclick', 'approve_pack.py'), '--folder', d, '--by', 'Jim', '--date', '2026-10-16',
              '--scope', '演練自測', '--drill']
        if red == 2:
            src = open(os.path.join(ROOT, 'tools', 'oneclick', 'approve_pack.py'), encoding='utf-8').read()
            try:   # 紅向框架機制層:只改暫存複本,錨點恰好一處、換了要變
                src = RF.replace_once(src, "raise SystemExit('[X] 雜湊清單 %s 不符 → 不核准' % m.group(2))", 'pass')
            except RF.RedInvalid as ex:
                MECH.append(str(ex))
            tmpap = os.path.join(base, 'approve_pack_red.py')
            open(tmpap, 'w', encoding='utf-8').write(src)
            ap[1] = tmpap
        p = subprocess.run(ap, capture_output=True, encoding='utf-8', errors='replace')
        r, _ = gate(oc, d, pk)
        line = [ln for ln in open(os.path.join(d, '雜湊清單.txt'), encoding='utf-8-sig').read().splitlines() if ln.endswith('安裝包_test/approval.json')]
        ok_a = p.returncode == 0 and r == 'approved' and line == ['%s  安裝包_test/approval.json' % sha(os.path.join(pk, 'approval.json'))]
        d2, pk2, _ = mk(base)
        open(os.path.join(d2, 'other.txt'), 'w').write('tampered')
        p2 = subprocess.run(ap[:3] + [d2] + ap[4:], capture_output=True, encoding='utf-8', errors='replace')
        st2 = json.load(open(os.path.join(pk2, 'approval.json'), encoding='utf-8'))['狀態']
        ck('G12 approve_pack:核准後第 0 步放行、雜湊清單那行 == 實算;別的檔被改過 → 拒絕核准(狀態仍未核准)',
           ok_a and p2.returncode != 0 and st2 == '未核准', (p.returncode, r, line, p2.returncode, st2, p.stdout[-200:], p2.stdout[-200:]))
        # G13 出包寫記錄
        sys.path.insert(0, ROOT)
        import build_129_pack as bp
        out_d = os.path.join(base, '安裝包_20261015_test')
        os.makedirs(os.path.join(out_d, 'tree'))
        open(os.path.join(out_d, 'tree', 'a.py'), 'w').write('x')
        files = {'tree/a.py': sha(os.path.join(out_d, 'tree', 'a.py'))}
        tl = ''.join('%s\t%s\n' % (k[5:], files[k]) for k in sorted(files))
        json.dump({'files': files, 'tree_files': 1, 'tree_manifest_sha256': hashlib.sha256(tl.encode()).hexdigest(), 'approval_file': 'approval.json'},
                  open(os.path.join(out_d, 'MANIFEST.json'), 'w', encoding='utf-8'))
        ms = sha(os.path.join(out_d, 'MANIFEST.json'))
        open(os.path.join(out_d, 'MANIFEST.sha256'), 'w').write('%s *MANIFEST.json\n' % ms)
        rec = bp.write_approval(out_d, ms)
        okg, probs = bp.gate_manifest(out_d)
        ck('G13 出包寫的 approval.json:狀態「未核准」、包名 == 資料夾名、綁 MANIFEST sha256;gate_manifest 照樣全過',
           rec['狀態'] == '未核准' and rec['包名'] == '安裝包_20261015_test' and rec['MANIFEST sha256'] == ms and okg, (rec, probs))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    n = sum(ok for _, ok in RES)
    print('第十項核可自測:共 %d 項,通過 %d,不合 %d' % (len(RES), n, len(RES) - n))
    return 0 if n == len(RES) else 1


if __name__ == '__main__':
    if '--redproof' in sys.argv:
        print('── 正向(沒破壞)──')
        rc0 = main()
        base_obs = RF.observations(list(OBS))
        VERDICTS = []
        for k, need, name in ((1, ['G2', 'G11'], '①第 0 步什麼都不做'), (2, ['G12'], '②approve_pack 不核其餘雜湊')):
            print('\n── 紅向 %s ──' % name)
            rows = []
            try:
                main(red=k)
                rows = list(OBS)
            except Exception as ex:   # noqa: BLE001  中斷 = 觀測值取不到 = 無效
                print('  (紅向中斷:%s: %s)' % (ex.__class__.__name__, str(ex)[:200]))
            mech = '; '.join(MECH) if MECH else None
            if mech:
                rows = []
            v = RF.judge(name, need, base_obs, rows, mech)
            VERDICTS.append(v)
            print('  ' + v.line())
        print('\n紅向框架:' + RF.summary(VERDICTS))
        if os.environ.get('RF_REPORT'):
            json.dump({'reds': [{'name': v.name, 'target': v.target, 'state': v.state, 'why': v.why} for v in VERDICTS], 'pos_rc': rc0},
                      open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
        sys.exit(0 if rc0 == 0 and all(v.counted for v in VERDICTS) else 1)
    sys.exit(main())
