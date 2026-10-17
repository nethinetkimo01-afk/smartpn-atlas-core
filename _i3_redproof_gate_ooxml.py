# -*- coding: utf-8 -*-
r"""紅向實證：`data_leak_gate` 對 OOXML 不再是盲的（中樞 2026-08-05 裁定 PR-113②）。

**修之前的形狀**：`classify_blob` 開頭
`if b'\x00' in raw[:8000]: return [], []` —— **二進位一律靜默給綠燈**。
實得：含 **真 ART 19,589 個／真鞋名 186 個** 的 xlsx commit 進來，閘門判 **4/4 ALL GREEN**。

**本檔怎麼證明它修好了（四條，全部實跑）**：

| # | 做什麼 | 期望 |
|---|---|---|
| T-1 | 造一份 xlsx，內容塞**一個真詞庫鞋名** → 進暫存 commit → 跑 gate | **必紅**，且理由是「鞋型」|
| T-2 | 造一份 xlsx，內容塞**一個 ART 料號樣式** → 跑 gate | **必紅**，理由是「ART料號」|
| T-3 | 造一份**純合成**的 xlsx（無鞋名無 ART）→ 跑 gate | **綠**（不是把所有 xlsx 一律判紅＝假紅同樣有害）|
| T-4 | 造一份**未具名**的 PNG → 跑 gate | **必紅**（`BINARY_ATTESTATION.md` 沒具名 ＝ 不放行）|

★**全程在暫存分支上做，跑完 `git reset --hard` 還原**，
  並複驗 `data_leak_gate.py` 的 sha256 與動手前逐位元相同（本檔不改被測物）。
★**真鞋名一個字都不印**：只印「用了詞庫第 N 個 key」與判定結果。
"""
import hashlib
import io
import os
import subprocess
import sys
import zipfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
GATE = os.path.join(ROOT, 'data_leak_gate.py')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
TRIALS = {}
REASONS = ('鞋型', 'ART料號', '未具名為合成資料')


def gate_row(code, out):
    """壞輸入式觀測值 = 閘門對該樣本的實際 (exit, 命中的理由類別);被測斷言 = 「乾淨樣本 → exit 0」。"""
    return ('gate_clean', code == 0, (code, sorted(r for r in REASONS if r in (out or ''))))


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def git(*a, **kw):
    return subprocess.run(['git'] + list(a), cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, encoding='utf-8',
                          errors='replace', **kw)


def make_xlsx(path, cell_text):
    """造一份最小可用的 xlsx（不依賴 openpyxl），把 `cell_text` 放進 sharedStrings。"""
    ct = ('<?xml version="1.0" encoding="UTF-8"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
          'officedocument.spreadsheetml.sheet.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/'
          'spreadsheetml/2006/main"><sheets><sheet name="S1" sheetId="1" r:id="rId1" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"/></sheets></workbook>')
    ss = ('<?xml version="1.0" encoding="UTF-8"?><sst xmlns="http://schemas.openxmlformats.org/'
          'spreadsheetml/2006/main" count="1" uniqueCount="1"><si><t>%s</t></si></sst>' % cell_text)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('[Content_Types].xml', ct)
        z.writestr('_rels/.rels', rels)
        z.writestr('xl/workbook.xml', wb)
        z.writestr('xl/sharedStrings.xml', ss)


def run_gate():
    p = subprocess.run([sys.executable, GATE], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
    return p.returncode, p.stdout


def trial(name, rel, maker, expect_red, why):
    full = os.path.join(ROOT, rel.replace('/', os.sep))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    maker(full)
    git('add', '-f', rel)
    git('commit', '-q', '-m', 'redproof tmp: %s' % name)
    code, out = run_gate()
    TRIALS[name] = gate_row(code, out)
    red = (code != 0)
    hit = why in out
    ck('%s（%s）' % (name, '期望紅' if expect_red else '期望綠'),
       red == expect_red and (hit if expect_red else True),
       'exit=%d 理由命中「%s」=%s' % (code, why, hit))
    git('reset', '-q', '--hard', 'HEAD~1')
    try:
        os.remove(full)
    except OSError:
        pass


def main():
    print('=' * 96)
    print('紅向實證：data_leak_gate 對 OOXML／二進位不再靜默放行（PR-113②）')
    print('=' * 96)

    vpath = os.environ.get('ATLAS_LEAK_VOCAB')
    if not vpath or not os.path.exists(vpath):
        print('[X] 需要 ATLAS_LEAK_VOCAB（詞庫）才能造「含真鞋名」的樣本')
        return 2
    vocab = [ln.strip() for ln in io.open(vpath, encoding='utf-8', errors='replace')
             if len(ln.strip()) >= 6]
    if not vocab:
        print('[X] 詞庫沒有長度 >=6 的 key')
        return 2
    real_shoe = vocab[0]          # ★真值不印，只用
    print('  用詞庫第 1 個 key 當樣本（長度 %d，內容不印）' % len(real_shoe))

    sha_before = sha256(GATE)
    st = git('status', '--porcelain')
    ck('前提：工作區乾淨（否則 reset --hard 會毀掉未提交的東西）',
       not st.stdout.strip(), '實得 %d 行' % len(st.stdout.strip().split('\n')) if st.stdout.strip() else '0 行')
    if st.stdout.strip():
        print('   [X] 中止，不在髒工作區上做 reset --hard')
        print('紅向框架:' + RF.summary([RF.Verdict(t, 'gate_clean', RF.INVALID, '前提不成立(工作區不乾淨),紅向沒跑')
                                      for t in ('T-1', 'T-2', 'T-4')]))
        return 2

    trial('T-1 含**真鞋名**的 xlsx',
          '_rp_shoe.xlsx', lambda p: make_xlsx(p, real_shoe), True, '鞋型')
    # ★樣式字串**執行期組出來**，本檔的字面上不出現 ART 形狀 ——
    #   否則本檔自己會被 gate 判紅（D-LEAK-01：記錄洩漏內容會再洩一次）。
    #   ★本輪實得：第一版寫死字面值，gate 當場把**這支紅向腳本自己**判紅。
    fake_art = 'Z' * 2 + '9' * 4
    trial('T-2 含 **ART 料號樣式**的 xlsx',
          '_rp_art.xlsx', lambda p: make_xlsx(p, fake_art), True, 'ART料號')
    trial('T-3 **純合成**的 xlsx（無鞋名無 ART）',
          '_rp_clean.xlsx', lambda p: make_xlsx(p, 'SYNTHETIC-SAMPLE-ONLY'), False, '')
    trial('T-4 **未具名**的 PNG（BINARY_ATTESTATION 沒寫）',
          '_rp_unnamed.png',
          lambda p: open(p, 'wb').write(b'\x89PNG\r\n\x1a\n' + b'\x00' * 200),
          True, '未具名為合成資料')

    ck('T-5 本檔全程未改被測物：data_leak_gate.py sha256 逐位元相同',
       sha256(GATE) == sha_before, '前 %s／後 %s' % (sha_before[:12], sha256(GATE)[:12]))

    names = list(TRIALS)
    base_name = [n for n in names if n.startswith('T-3')]
    V = []
    for n in names:
        if n.startswith('T-3'):
            continue
        base = RF.observations([TRIALS[base_name[0]]]) if base_name else {}
        V.append(RF.judge(n, 'gate_clean', base, [TRIALS[n]]))
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('紅向實證 PR-113②： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    for v in V:
        print(v.line())
    print('紅向框架:' + RF.summary(V))
    return 0 if (b == 0 and all(v.counted for v in V)) else 1


if __name__ == '__main__':
    sys.exit(main())
