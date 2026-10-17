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


def main_v2():
    """★E2 修理(2026-10-17):原 main() 是「把樣本 commit 進工作樹 → 跑整支閘門 → reset --hard」。兩個問題:
      ① 閘門已改成三層(本次層只掃【staged】、歷史層照報不照擋,data_leak_gate.main),commit 之後樣本不在 staged
         ⇒ 本次層 0 命中、exit 0,T-1/T-4 的觀測值與乾淨樣本 T-3 一模一樣(框架判無效)、T-2 判沒紅 —— 是本檔落後於閘門合約;
      ② 真鞋名樣本被寫成 commit、還要求工作區乾淨才能 reset --hard(髒工作區直接中止)。
    ⇒ 改成在行程內呼叫【產品的本次層】data_leak_gate.this_layer(vocab):只把「取 staged 清單」與「git cat-file 取 blob」
      這兩個 git I/O 換成本檔造的樣本(不碰 git、不寫 commit、不落檔),判斷邏輯(classify_blob 的 OOXML 拆解 / ART / 鞋型 /
      未具名二進位 與 T-L1~T-L5)全是產品原碼。觀測值 = 本次層各條判準的結果;被測斷言 gate_clean = 本次層全過。"""
    import importlib.util
    import tempfile
    print('=' * 96)
    print('紅向實證(v2):data_leak_gate 本次層對 OOXML/二進位不靜默放行(行程內呼叫產品 this_layer)')
    print('=' * 96)
    vpath = os.environ.get('ATLAS_LEAK_VOCAB')
    if not vpath or not os.path.exists(vpath):
        print('[X] 需要 ATLAS_LEAK_VOCAB(詞庫)才能造「含真鞋名」的樣本')
        print('紅向框架:' + RF.summary([]))
        return 2
    sha_before = sha256(GATE)
    spec = importlib.util.spec_from_file_location('dlg_i3', GATE)
    dlg = importlib.util.module_from_spec(spec)
    bak_o, bak_e = sys.stdout, sys.stderr
    try:
        spec.loader.exec_module(dlg)
    finally:
        g_o = sys.stdout
        sys.stdout, sys.stderr = bak_o, bak_e
        if g_o is not bak_o:
            try:
                g_o.detach()
            except Exception:
                pass
    vocab, _vp = dlg.load_shoe_vocab()
    if not vocab or vocab == 'IN_WORKTREE':
        print('[X] 閘門讀不到詞庫')
        print('紅向框架:' + RF.summary([]))
        return 2
    long_keys = [s for s in vocab if len(s) >= 6]
    real_shoe = long_keys[0] if long_keys else sorted(vocab)[0]       # ★真值不印,只用
    print('  用詞庫一個 key 當樣本(長度 %d,內容不印)' % len(real_shoe))
    tmpd = tempfile.mkdtemp(prefix='i3v2_')

    def blob_of(maker):
        fp_ = os.path.join(tmpd, 'b.bin')
        maker(fp_)
        raw_ = open(fp_, 'rb').read()
        os.remove(fp_)
        return raw_

    fake_art = 'Z' * 2 + '9' * 4
    SAMPLES = [
        ('T-3 **純合成**的 xlsx(無鞋名無 ART)', '_rp_clean.xlsx', blob_of(lambda q: make_xlsx(q, 'SYNTHETIC-SAMPLE-ONLY'))),
        ('T-1 含**真鞋名**的 xlsx', '_rp_shoe.xlsx', blob_of(lambda q: make_xlsx(q, real_shoe))),
        ('T-2 含 **ART 料號樣式**的 xlsx', '_rp_art.xlsx', blob_of(lambda q: make_xlsx(q, fake_art))),
        ('T-4 **未具名**的 PNG(BINARY_ATTESTATION 沒寫)', '_rp_unnamed.png',
         b'\x89PNG\r\n\x1a\n' + b'\x00' * 200),
    ]
    orig_git, orig_staged = dlg.git, dlg.staged_entries
    rows = {}
    try:
        for name, rel, raw in SAMPLES:
            sha_ = 'e2' + hashlib.sha1(raw).hexdigest()[2:]

            def _git(*a, _raw=raw, _sha=sha_):
                if a[:2] == ('cat-file', '-p') and a[2] == _sha:
                    return _raw
                return orig_git(*a)
            dlg.git = _git
            dlg.staged_entries = (lambda _rel=rel, _sha=sha_: [(_rel, _sha)])
            if dlg.git is orig_git or dlg.staged_entries is orig_staged:
                raise RF.RedInvalid('git / staged_entries 沒換成功')
            dlg.THIS_R = []
            buf = io.StringIO()
            import contextlib
            with contextlib.redirect_stdout(buf):
                ok_ = dlg.this_layer(vocab)
            fails = sorted(n.split(' ')[0] for n, o in dlg.THIS_R if not o)
            rows[name] = ('gate_clean', bool(ok_), fails)
            ck('%s:本次層 %s' % (name, '全過' if ok_ else '擋下'), (name.startswith('T-3')) == bool(ok_),
               '未過的判準 %s' % fails)
    finally:
        dlg.git, dlg.staged_entries = orig_git, orig_staged
        try:
            os.rmdir(tmpd)
        except OSError:
            pass
    ck('T-5 全程未改被測物:data_leak_gate.py sha256 逐位元相同', sha256(GATE) == sha_before)
    base = RF.observations([rows[SAMPLES[0][0]]])
    V = [RF.judge(n, 'gate_clean', base, [rows[n]]) for n, _r, _b in SAMPLES[1:]]
    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 96)
    print('紅向實證 PR-113②(v2): %d 綠 / %d 紅' % (g, b))
    print('=' * 96)
    for v in V:
        print(v.line())
    print('紅向框架:' + RF.summary(V))
    return 0 if (b == 0 and all(v.counted for v in V)) else 1


if __name__ == '__main__':
    # ★E2:舊 main()(commit + reset --hard)保留原文不刪,但不再是預設;要跑舊版帶 --legacy-commit。
    sys.exit(main() if '--legacy-commit' in sys.argv else main_v2())
