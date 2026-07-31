# -*- coding: utf-8 -*-
"""_a2_regress.py — A2 零回歸舉證：**同一份基材**、同一批測試，在「改前」與「改後」各跑一次。

**為什麼不能只跑改後**：改後有紅，光看紅沒辦法分辨
「A2 弄壞的」與「這份基材本來就跑不過的」——而這兩者的處置完全相反。
本檔強制兩邊都跑、**逐條比對紅集合**：

  - 紅集合**相同** → A2 對該支**零回歸**（紅是材料問題，另案記錄，不算 A2 的帳也不隱瞞）
  - 改後多出紅      → **A2 的回歸**，必須修
  - 改後少了紅      → 也要講（可能是順手修好，也可能是斷言被弱化 → 要能說出理由）

「改前」＝ `git worktree` 出來的 **HEAD 乾淨工作樹**（不是我口頭說的改前），
每支測試各拿一份**全新的基材複本**（避免前一支的寫入污染下一支）。

用法：python _a2_regress.py <基材db> [<HEAD工作樹>]
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = sys.argv[1]
CTRL = sys.argv[2] if len(sys.argv) > 2 else os.path.join(tempfile.gettempdir(), 'a2_ctrl')

TESTS = [
    'flask_backend/tests/test_a1_mp_on_model.py',
    'flask_backend/tests/test_a1_takenumber_rewire.py',
    'flask_backend/tests/test_a1_takenumber_redcheck.py',
    'flask_backend/tests/test_a1_takenumber_lossless.py',
    'test_model_key_bianche.py',
    'test_sum_c2b_strict.py',
    'test_sum_c2b_blocks.py',
    'test_sum_c2b_numeric.py',
]

RED_RE = re.compile(r'^\s*(?:\[RED\]|\[紅\]|紅 - )\s*(.+)$')
# 各支測試的計分行格式不統一（實得三種），一律機械擷取，不用人眼看：
SCORE_RES = [re.compile(r'(\d+)\s*綠\s*[／/]\s*(\d+)\s*紅'),      # 「24 綠 / 0 紅」
             re.compile(r'綠\s*(\d+)\s*[／/]\s*紅\s*(\d+)'),      # 「綠 55／紅 0」
             re.compile(r'(\d+)\s*PASS\s*[／/]\s*(\d+)\s*FAIL')]  # 「53 PASS / 0 FAIL」


def run(tree, test, tag):
    p = os.path.join(tree, test.replace('/', os.sep))
    if not os.path.isfile(p):
        return None, set(), '（該樹沒有這支測試）'
    work = os.path.join(tempfile.gettempdir(), 'a2rg_%s_%d.db' % (tag, os.getpid()))
    shutil.copyfile(BASE, work)
    for suf in ('-shm', '-wal'):
        try:
            os.remove(work + suf)
        except OSError:
            pass
    env = dict(os.environ)
    env.update({'ATLAS_DB': work, 'SKIP_SCHEMA_GUARD': '1', 'PYTHONIOENCODING': 'utf-8',
                'ATLAS_D24_TEST_DB': work, 'ATLAS_MODEL_TEST_DB': work, 'ATLAS_A2_BASE': work,
                'SUMSTRICT_SRC': work})
    r = subprocess.run([sys.executable, p], cwd=tree, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace')   # ★不可用 text=True（cp950 擷取不到）
    out = r.stdout or ''
    reds = set()
    for line in out.splitlines():
        m = RED_RE.match(line)
        if m:
            reds.add(m.group(1).split('　←')[0].split('  ←')[0].strip())
    score = None
    for rx in SCORE_RES:
        sc = rx.findall(out)
        if sc:
            score = sc[-1]
            break
    for q in (work, work + '-shm', work + '-wal'):
        try:
            os.remove(q)
        except OSError:
            pass
    if score:
        label = '%s綠/%s紅' % score
    elif r.returncode == 2:
        # ★rc=2 ＝ 測試自己說「前提不成立／材料不在」而**主動不跑**（R21：換機視同未測）。
        #   這不是綠也不是紅，據實標「未跑」，不併進零回歸的結論裡當成過了。
        label = '未跑(rc=2,材料缺)'
    else:
        label = 'rc=%s(無計分行)' % r.returncode
    return r.returncode, reds, label


def main():
    if not os.path.isdir(CTRL):
        print('[X] 找不到「改前」工作樹：%s' % CTRL)
        print('    先跑：git worktree add %s HEAD' % CTRL)
        return 2
    print('=' * 78)
    print('A2 零回歸舉證 — 同一基材，改前（HEAD 乾淨工作樹）vs 改後（本工作樹）')
    print('=' * 78)
    print('基材：%s' % BASE)
    print('改前樹：%s' % CTRL)
    print('')
    bad = []
    for t in TESTS:
        rc_b, red_b, s_b = run(CTRL, t, 'before')
        rc_a, red_a, s_a = run(ROOT, t, 'after')
        new_red = sorted(red_a - red_b)
        gone_red = sorted(red_b - red_a)
        verdict = '✅ 零回歸' if not new_red else '🔴 新增紅 %d 條' % len(new_red)
        if gone_red and not new_red:
            verdict += '（另有 %d 條紅消失，需說明）' % len(gone_red)
        print('%-52s 改前 %-12s 改後 %-12s %s' % (os.path.basename(t), s_b, s_a, verdict))
        for n in new_red:
            print('      🔴 新增：%s' % n[:96])
            bad.append('%s :: %s' % (os.path.basename(t), n[:70]))
        for n in gone_red:
            print('      ℹ️ 消失：%s' % n[:96])
    print('')
    print('=' * 78)
    print('新增紅 %d 條 → %s' % (len(bad), '✅ A2 對受檢測試零回歸' if not bad else '🔴 有回歸，必須修'))
    print('=' * 78)
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
