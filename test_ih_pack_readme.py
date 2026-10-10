# -*- coding: utf-8 -*-
r"""test_ih_pack_readme.py — I-H 出包的**附帶條件**守衛（中樞 PR-114）。

★這支守的不是「README 寫得好不好」，是**PR-114 那兩個不得省略的條件真的跟著包走**：
    ① 包內 README **寫明「截圖未經中樞審查」**
    ② 包內 README **附上截圖清單**

★為什麼要機械守而不是「寫了就算」（這條是規則不是潔癖）：
  包會**離開 repo**。寫在 STATUS／QUEUE_STATE 裡的「已註明」對收到包的人零效力——
  他手上只有那個資料夾。∴ 判準只能是「**建出來的包裡真的有這段字**」，
  而不是「repo 裡有一個檔案叫 README.md」。C-5/C-6 因此是**真的建一次包再去包裡讀**。

★截圖清單為什麼逐張比、不比數量（實得教訓 R25／隊列 6）：
  數量相同而內容漂移是**安靜的**——上一輪就發生過「目錄裡多一張紅向殘骸、數量還是對」。
  ∴ C-4 比**集合**：README 列的檔名集合 ≡ 兩批目錄的實際 .png 檔名集合，多一張少一張都紅。

跑法：python test_ih_pack_readme.py
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
BUILDER = os.path.join(ROOT, 'build_129_pack.py')
README = os.path.join(ROOT, 'deploy_129', 'README.md')
SHOT_DIRS = (os.path.join(os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物', 'screenshots_從repo移出_已具名合成_20261010', 'IG_20260806_states'),
             os.path.join(os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物', 'screenshots_從repo移出_已具名合成_20261010', 'IG_20260806_three_roles'))
# ★PR-114 原文用語。改字＝改的是「中樞授權的附帶條件」，不是文案 → 這裡寫死。
MUST_SAY = '截圖未經中樞審查'

R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  ← %s' % d) if d else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def pack_files_from_source():
    """從 build_129_pack.py 的 AST 取 PACK_FILES（**不 import、不執行 main**）。

    ★用 AST 不用 regex：路徑／字串常數靠 grep 判會被顯示層騙（R25 實得，
      `'/api/'` 曾被渲染成反斜線害上一棒記了一筆假缺陷）。
    """
    tree = ast.parse(open(BUILDER, encoding='utf-8').read())
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == 'PACK_FILES':
                    return tuple(ast.literal_eval(node.value))
    return None


def readme_text():
    return open(README, encoding='utf-8').read() if os.path.isfile(README) else ''


def shots_on_disk():
    got = set()
    for d in SHOT_DIRS:
        if os.path.isdir(d):
            got |= {f for f in os.listdir(d) if f.lower().endswith('.png')}
    return got


def shots_in_readme(txt):
    """README 裡以 `檔名.png` 形式列出的截圖（反引號包住的才算——散文提到不算清單）。"""
    return set(re.findall(r'`([^`]+?\.png)`', txt))


def main():
    print('=' * 74)
    print('test_ih_pack_readme — I-H 出包附帶條件（PR-114）守衛')
    print('=' * 74)

    txt = readme_text()
    ck('C-1 包來源目錄有 README.md', os.path.isfile(README),
       README if os.path.isfile(README) else '缺檔')

    pf = pack_files_from_source()
    ck('C-2 build_129_pack.PACK_FILES 含 README.md（不在清單＝建包時不會複製進去）',
       bool(pf) and 'README.md' in pf, 'PACK_FILES=%s' % (pf,))

    ck('C-3 ★README 寫明「%s」' % MUST_SAY, MUST_SAY in txt,
       '命中 %d 次' % txt.count(MUST_SAY))

    disk, listed = shots_on_disk(), shots_in_readme(txt)
    ck('C-4a 截圖清單非空（空清單會讓 C-4b 恆綠）', len(listed) > 0, '列出 %d 張' % len(listed))
    ck('C-4b ★README 的截圖清單 ≡ 目錄實際 .png（逐張比集合，不比數量）',
       bool(disk) and listed == disk,
       '目錄 %d 張／README %d 張；只在目錄=%s；只在README=%s'
       % (len(disk), len(listed), sorted(disk - listed)[:3], sorted(listed - disk)[:3]))

    # ── C-5／C-6：**真的建一次包**，到包裡去讀（判準是「包裡有」，不是「repo 裡有」）──
    out = tempfile.mkdtemp(prefix='ih_readme_pack_')
    env = dict(os.environ)
    env['PACK_RELEASE_REF'] = 'HEAD'      # 驗收/預建模式：不依賴閘門此刻是否已對齊
    p = subprocess.run([sys.executable, BUILDER, '--out', out, '--no-fetch'],
                       cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace',
                       env=env, timeout=1800)
    built_ok = (p.returncode == 0)
    ck('C-5a 建包器在本工作樹建得出包（前提；不成立則 C-5b/C-6 無意義）', built_ok,
       'exit=%s %s' % (p.returncode, ((p.stderr or p.stdout or '').strip()[-160:]) if not built_ok else ''))

    packed = os.path.join(out, 'README.md')
    in_pack = os.path.isfile(packed)
    ck('C-5b ★建出來的包裡真的有 README.md', in_pack, packed if in_pack else '包內無此檔')
    ck('C-5c ★包內 README 也寫明「%s」（比對的是包，不是 repo）' % MUST_SAY,
       in_pack and MUST_SAY in open(packed, encoding='utf-8').read())
    ck('C-5d ★包內 README 的截圖清單與 repo 同一份（逐位元）',
       in_pack and sha256(packed) == sha256(README),
       ('包內 %s' % sha256(packed)[:16]) if in_pack else '')

    mf = os.path.join(out, 'MANIFEST.json')
    man = json.load(open(mf, encoding='utf-8')) if os.path.isfile(mf) else {}
    ck('C-6 MANIFEST.files 收錄 README.md 且 sha256 對得上（可機械複核）',
       man.get('files', {}).get('README.md') == (sha256(packed) if in_pack else None),
       'MANIFEST=%s' % str(man.get('files', {}).get('README.md'))[:16])
    shutil.rmtree(out, ignore_errors=True)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('-' * 74)
    print('%d 綠 / %d 紅' % (g, b))
    return 1 if b else 0


if __name__ == '__main__':
    sys.exit(main())
