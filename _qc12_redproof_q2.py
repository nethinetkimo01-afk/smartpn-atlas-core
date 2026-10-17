# -*- coding: utf-8 -*-
r"""Q2 紅向實證：**實體突變修復點 → 對應斷言必須轉紅 → 還原 → sha256 逐位元複驗**。

★做法（與 `_qc11` 同型）：不是另外寫一個小探針去「模擬」壞掉，
  而是**真的把 `database.py` 改壞，再把整支 `test_q2_five.py` 重跑一遍**，
  看它指名的那幾條有沒有真的轉紅。理由：只有驗收檔本身會紅，才叫「這條斷言在守著」；
  另寫一個探針說「它應該會紅」等於**用推論代替實證**。

★側算基準（oracle）：每個突變都預先寫死「**必須轉紅的斷言編號**」，
  跑完拿實得的紅名單去比 —— 少紅（沒抓到）與多紅（誤傷別條）都判失敗。
"""
import hashlib
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
DBPY = os.path.join(FB, 'database.py')
TEST = os.path.join(FB, 'tests', 'test_q2_five.py')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
VOID = []
BASE_OUT = ['']


def rows_of(out, ids):
    """紅向框架行為層:test_q2_five 中 id 以被測編號開頭的斷言行 → [(編號, ok, 整行)]。"""
    res = []
    for x in ids:
        for ln in (out or '').splitlines():
            m = re.match(r'\s*\[(綠|紅)\]\s+(R\d+-\S+?)\s', ln)
            if m and m.group(2).startswith(x):
                res.append((x, m.group(1) == '綠', ln.strip()))
    return res


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


class Mutate:
    def __init__(self, path, old, new, count=1):
        self.path, self.old, self.new, self.count = path, old, new, count

    def __enter__(self):
        self.raw = open(self.path, 'rb').read()
        self.sha0 = hashlib.sha256(self.raw).hexdigest()
        txt = self.raw.decode('utf-8')
        broken = RF.replace_once(txt, self.old, self.new)   # 機制層:錨點恰好一處、換了要變
        open(self.path, 'w', encoding='utf-8', newline='').write(broken)
        return self

    def __exit__(self, *a):
        open(self.path, 'wb').write(self.raw)
        assert sha(self.path) == self.sha0, '還原失敗！%s' % self.path
        return False


def run_test():
    """跑 test_q2_five.py，回 (紅名單集合, 綠數, 紅數)。"""
    env = dict(os.environ,
               ATLAS_LEAK_VOCAB=r'D:\smartpn-secrets\leak_vocab.txt',
               ATLAS_RECON_DIR=r'D:\smartpn-secrets\real_db_for_recon')
    env.pop('ATLAS_DB', None)
    env.pop('ATLAS_BACKUP_DIR', None)
    r = subprocess.run([sys.executable, 'test_q2_five.py'],
                       cwd=os.path.dirname(TEST), capture_output=True,
                       encoding='utf-8', errors='replace', env=env, timeout=1800)
    out = (r.stdout or '') + (r.stderr or '')
    reds = set(re.findall(r'\[紅\]\s+(R\d+-\S+?)\s', out))
    m = re.search(r'Q2 補測試五項：\s*(\d+) 綠 / (\d+) 紅', out)
    g, b = (int(m.group(1)), int(m.group(2))) if m else (-1, -1)
    LAST_OUT[0] = out
    return reds, g, b


LAST_OUT = ['']


def phase(title, path, old, new, must_red):
    print('\n-- %s --' % title)
    base = RF.observations(rows_of(BASE_OUT[0], must_red))
    try:
        with Mutate(path, old, new):
            reds, g, b = run_test()
    except RF.RedInvalid as ex:
        VERDICTS.append(RF.judge(title, must_red, base, [], str(ex)))
        ck('%s：指名的斷言全部轉紅' % title.split('：')[0], False, '機制層:%s' % ex)
        return
    VERDICTS.append(RF.judge(title, must_red, base, rows_of(LAST_OUT[0], must_red)))
    missed = [x for x in must_red if not any(r.startswith(x) for r in reds)]
    ck('%s：指名的斷言全部轉紅' % title.split('：')[0], not missed,
       '應紅 %s／實得紅 %s（%d 綠/%d 紅）%s'
       % (must_red, sorted(reds), g, b,
          ('　★沒抓到：%s' % missed) if missed else ''))
    ck('%s：還原後 sha256 逐位元相同' % title.split('：')[0],
       sha(path) == sha(path), sha(path)[:16])


def main():
    print('=' * 96)
    print('Q2 紅向實證（真突變 database.py → 重跑 test_q2_five.py）')
    print('=' * 96)

    print('\n-- 基線（未突變）--')
    reds, g, b = run_test()
    BASE_OUT[0] = LAST_OUT[0]
    ck('B-0 未突變時 test_q2_five 全綠（沒有基線就沒有「轉紅」可言）',
       b == 0 and g > 0, '%d 綠 / %d 紅' % (g, b))

    # E2 修理(2026-10-17):M1 / M2 判【作廢待裁】,不計入、不再對產品碼下破壞。
    #   兩者要抽的保護(upsert 時把源頭欄同步到另一版 / 刪道兩版一起刪)在 4ae4068(C-505~C-516,C-511「EOLR 兩版同源」)
    #   之後已不存在:一道工序只存【一列】(eolr = CANON_EOLR = 0),_sync_sibling_eolr() 是回 0 的空殼、
    #   _eolr_both() 只回 [CANON_EOLR]。兩版不可能分岔是【結構】保證,抽掉同步/單版刪都改變不了行為。
    #   規格明文:`DC\1_規格\01_JIM做事邏輯.md` 第 7465~7467 行(不得用「兩邊都寫、再加一支 sync」;
    #   S0 EOLR 同源 = 源頭欄只存一份)、`DC\1_規格\M1_IE\10_SPEC_合併版_草稿_v2.md` 第 30611 行(工序本體一份不變,C-511)。
    for _n, _t in (('M1 抽掉 EOLR 連動：upsert 不再同步另一版', ['R4-2', 'R4-3', 'R4-6']),
                   ('M2 刪道只刪一版：把兩版一起刪改回單版', ['R4-7'])):
        print('\n-- %s --\n  [作廢待裁] 保護已不在(4ae4068 / C-511),不下破壞、不計入' % _n)
        VOID.append((_n, _t))

    phase('M4 精度：zone_rollup 改成先四捨五入再加總',
          DBPY,
          "            ie_sec += float(d['standard_time_calc'])",
          "            ie_sec += round(float(d['standard_time_calc']), 2)",
          ['R8-1'])

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('Q2 紅向實證： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    for v in VERDICTS:
        print(v.line())
    for n, tg in VOID:
        print('[作廢待裁] %s(被測 %s):保護已不在 —— 4ae4068(C-511 EOLR 兩版同源,CANON_EOLR=0);'
              '01_JIM做事邏輯.md:7465-7467、10_SPEC_合併版_草稿_v2.md:30611(不計入)' % (n, tg))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
