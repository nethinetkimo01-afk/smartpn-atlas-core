# -*- coding: utf-8 -*-
"""紅向實證 D-129-05：實體抽掉修復 → 必須轉紅 → 還原 → sha256 逐位元複驗。

兩個突變各自對應修復的一半：
  M1 來源 header 改回「新建的空 header」 → 導入必為 0（原病）
  M2 eolr 改回硬編 60                    → 依 F-059 搬不到 120 那份 → 導入必為 0（第二半）

判準：`_qc5_model_setup_timing.py` 的 **T-3b（導入 >0 道）必須翻紅**。
若突變後仍綠 → 代表那段修復根本沒被測到，比沒改還糟。
"""
import hashlib, io, os, re, subprocess, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
DB_PY = os.path.join(ROOT, 'flask_backend', 'database.py')
QC5 = os.path.join(ROOT, '_qc5_model_setup_timing.py')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []

ORIG = open(DB_PY, encoding='utf-8').read()
SHA0 = hashlib.sha256(ORIG.encode('utf-8')).hexdigest()
print('修復版 database.py sha256 = %s' % SHA0)
print()

MUTANTS = [
    ('M1 來源 header 改回「新建的空 header」（原病）',
     "'WHERE UPPER(TRIM(p.art)) = UPPER(TRIM(?)) AND COALESCE(h.eolr, 60) = ? '\n"
     "        'AND p.header_id <> ? GROUP BY p.header_id ORDER BY n DESC, p.header_id LIMIT 1',\n"
     "        (art, eolr, header_id)).fetchone()",
     "'WHERE UPPER(TRIM(p.art)) = UPPER(TRIM(?)) AND COALESCE(h.eolr, 60) = ? '\n"
     "        'AND p.header_id = ? GROUP BY p.header_id ORDER BY n DESC, p.header_id LIMIT 1',\n"
     "        (art, eolr, header_id)).fetchone()"),
    ('M2 eolr 改回硬編 60（不再跟隨來源 ART）',
     'eolr_used = int(eolr) if eolr else (_infer_art_eolr(conn, a) or 60)',
     'eolr_used = int(eolr) if eolr else 60'),
]


def run_qc5():
    p = subprocess.run([sys.executable, QC5], cwd=ROOT, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=1800,
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    out = (p.stdout or '') + (p.stderr or '')
    m = re.search(r'\[(綠|紅)\] T-3b', out)
    imported = re.search(r'model_ie_process 導入後=(\d+)', out)
    return (m.group(1) if m else '?'), (imported.group(1) if imported else '?'), out


R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('　← %s' % detail) if detail else ''))


try:
    st, imp, _ = run_qc5()
    # 觀測值 = 真畫面跑完 model_ie_process 實際導入的道數(產品行為);被測斷言 = T-3b
    BASE = RF.observations([('T-3b', st == '綠', imp)]) if st != '?' else {}
    ck('R-0 基線：修復版 T-3b 是綠且導入 >0 道', st == '綠' and imp not in ('0', '?'),
       'T-3b=%s　導入=%s 道' % (st, imp))

    for label, old, new in MUTANTS:
        src = open(DB_PY, encoding='utf-8').read()
        try:
            broken = RF.replace_once(src, old, new)      # 機制層:錨點恰好一處、換了要變
        except RF.RedInvalid as ex:
            ck('%s：找得到要抽掉的那段碼' % label, False, '對不到字串 → 突變沒生效，這條不算數')
            VERDICTS.append(RF.judge(label, 'T-3b', BASE, [], str(ex)))
            continue
        open(DB_PY, 'w', encoding='utf-8', newline='').write(broken)
        try:
            st2, imp2, _ = run_qc5()
            VERDICTS.append(RF.judge(label, 'T-3b', BASE, [('T-3b', st2 == '綠', imp2)] if st2 != '?' else []))
            ck('★%s → T-3b **必須翻紅**（紅在該紅的斷言上）' % label,
               st2 == '紅' and imp2 == '0', 'T-3b=%s　導入=%s 道' % (st2, imp2))
        finally:
            open(DB_PY, 'w', encoding='utf-8', newline='').write(src)

finally:
    open(DB_PY, 'w', encoding='utf-8', newline='').write(ORIG)
    sha1 = hashlib.sha256(open(DB_PY, encoding='utf-8').read().encode('utf-8')).hexdigest()
    ck('Z 還原：database.py sha256 與突變前**逐位元相同**', sha1 == SHA0,
       '前 %s ／ 後 %s' % (SHA0[:16], sha1[:16]))

st3, imp3, _ = run_qc5()
ck('Z-2 還原後重跑：T-3b 回綠且導入 >0 道（證明還原是完整的）',
   st3 == '綠' and imp3 not in ('0', '?'), 'T-3b=%s　導入=%s 道' % (st3, imp3))

g = sum(1 for _, o in R if o)
print()
print('紅向結果：%d 綠 / %d 紅（共 %d 條）' % (g, len(R) - g, len(R)))
for v in VERDICTS:
    print(v.line())
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(0 if (g == len(R) and all(v.counted for v in VERDICTS)) else 1)
