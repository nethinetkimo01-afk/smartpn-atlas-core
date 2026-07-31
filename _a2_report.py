# -*- coding: utf-8 -*-
"""_a2_report.py — 產出 A2 交件用的改前／改後對照表（**產生式，禁手改**）。

把 `_a2_compare.py` **兩個方向各跑一次**，合成一份可交件的 markdown：

  ① 改前碼（`git worktree` 出來的 HEAD 乾淨樹）＋ `--expect=old` → 產品必須 == 舊側
  ② 改後碼（本工作樹）　　　　　　　　　　＋ `--expect=new` → 產品必須 == 新側

**兩個方向都要**：只跑 ② 的話，「本檔的重算寫錯了」與「產品改對了」長得一模一樣；
只跑 ① 的話，證不了改動生效。方向相反才是證據。

用法：python _a2_report.py <基材db> <HEAD工作樹> <輸出md>
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE, CTRL, OUT = sys.argv[1], sys.argv[2], sys.argv[3]


def run(fb, expect, tag):
    work = os.path.join(tempfile.gettempdir(), 'a2rp_%s_%d.db' % (tag, os.getpid()))
    shutil.copyfile(BASE, work)
    for suf in ('-shm', '-wal'):
        try:
            os.remove(work + suf)
        except OSError:
            pass
    part = os.path.join(tempfile.gettempdir(), 'a2rp_%s_%d.md' % (tag, os.getpid()))
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    if fb:
        env['ATLAS_A2_FB'] = fb
    else:
        env.pop('ATLAS_A2_FB', None)
    r = subprocess.run([sys.executable, os.path.join(ROOT, '_a2_compare.py'), work,
                        '--expect=%s' % expect, part],
                       cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace')   # ★不可用 text=True（cp950 擷取不到）
    with io.open(part, encoding='utf-8') as f:
        md = f.read()
    for q in (work, work + '-shm', work + '-wal', part):
        try:
            os.remove(q)
        except OSError:
            pass
    print('  %-34s rc=%d' % (tag, r.returncode))
    return r.returncode, md


def head_sha(tree):
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=tree,
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                       encoding='utf-8', errors='replace')
    return (r.stdout or '').strip() or '?'


def main():
    print('產生 A2 對照表（兩個方向各跑一次）…')
    rc_b, md_b = run(os.path.join(CTRL, 'flask_backend'), 'old', '改前碼 --expect=old')
    rc_a, md_a = run(None, 'new', '改後碼 --expect=new')

    hdr = [
        '# A2 改前／改後對照表 —— 合併鍵拿掉 FOB（中樞總單 A2／裁定①）',
        '',
        '> ★**本檔為產生式，禁手改**：由 `python _a2_report.py <基材db> <HEAD工作樹> <本檔>` 當場產生。',
        '> 過期了就重跑，不要手寫（D-42／R25：手寫的事實會腐爛，而讀的人不知道它爛了）。',
        '',
        '中樞裁定①（原文）：',
        '',
        '> 現階段合併／取值的唯一鍵 ＝ **(ART→所屬 Model) ＋ 是否外包 ＋ EOLR 設定。就這三個。**',
        '> 同 Model 同外包同 EOLR ＝ 同一組，**不管 FOB**。',
        '',
        '## 為什麼要兩個方向各跑一次',
        '',
        '| 跑法 | 受測的碼 | 期望 | 實得 |',
        '|---|---|---|---|',
        '| ① | **改前**（HEAD 乾淨工作樹 `%s`）| 產品 == **舊側** | rc=%d → **%s** |'
        % (head_sha(CTRL), rc_b, '✅ 通過' if rc_b == 0 else '🔴 失敗'),
        '| ② | **改後**（本工作樹 `%s`）| 產品 == **新側** | rc=%d → **%s** |'
        % (head_sha(ROOT), rc_a, '✅ 通過' if rc_a == 0 else '🔴 失敗'),
        '',
        '只跑 ② → 「我的重算寫錯了」與「產品改對了」長得一模一樣；',
        '只跑 ① → 證不了改動生效。**方向相反才是證據。**',
        '',
        '---',
        '',
        '# ① 改前碼跑出來的對照表（`--expect=old`）',
        '',
    ]
    body = hdr + [md_b, '', '---', '', '# ② 改後碼跑出來的對照表（`--expect=new`）', '', md_a]
    with io.open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(body).replace('\n\n\n\n', '\n\n') + '\n')
    print('')
    print('[已寫出] %s' % OUT)
    print('兩個方向：改前 rc=%d／改後 rc=%d → %s' % (rc_b, rc_a,
          '✅ 都通過' if rc_b == 0 and rc_a == 0 else '🔴 有失敗，本表不可交件'))
    return 0 if (rc_b == 0 and rc_a == 0) else 1


if __name__ == '__main__':
    sys.exit(main())
