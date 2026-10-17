#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
data_leak_gate 增量化（裁3）＋ pre-push 機械上鎖（裁4）自測，中樞裁決 D-55 附裁 2026-07-21。

背景（真實事件）：編輯一個「本來就含既有污染」的治理檔（HUB_PROTOCOL.md），整個檔變新 blob
→ 既有污染（早在 origin/main、已公開、非本次引入）被算進本次 push → fail-closed 誤擋。
中樞裁定：閘門不得豁免任何檔類型（豁免＝閘門失效），改為「只擋本次真正新增/修改的內容」。

全程使用**臨時 git repo**（非本工作區），合成假料號/假詞庫，不碰真庫、不改本工作樹歷史。

情境（對應交付規格 5 項）：
  1. 新增命中判紅   ：新增一行含 ART 樣式（2碼大寫英文＋4碼數字的合成假料號）→ 閘門非 0 擋。
  2. 既有命中不擋   ：該樣式已在 origin/main 基線、本次只改同檔別處 → exit 0 放行，
                      雜訊清單列出該條（blob hash + 路徑 + 類型 + 次數）。
  3. 消毒歸零       ：把既有命中從基線移除 → 雜訊清單該條消失。
  4. L4 絕對擋      ：.db 檔進 push → 非 0（不分新舊，增量邏輯不適用）。
  5. pre-push 鉤    ：gate 非 0 → hook 拒 push；gate 0 → hook 放行；
                      LEAK_GATE_BYPASS=1 → 放行且印警告。
  + 紅向實證        ：把「增量」關掉（DISABLE_INCREMENTAL=1，退回舊版整個新 blob 判紅）
                      重跑情境 2 → 斷言又被擋，證明「增量」真的是判紅口徑的變因，不是配飾。

跑法： python test_leak_gate_incremental.py
"""
import io
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
OBS = {}   # 各輪閘門 / 鉤子的實際 exit code(被測產品行為)
GATE_SRC = os.path.join(HERE, 'data_leak_gate.py')
HOOK_SRC = os.path.join(HERE, 'githooks', 'pre-push')
FAKE_ART = 'AB' + '1234'   # 合成假料號：2碼大寫英文＋4碼數字（真庫樣式，本身是假料）。
# ★拆成兩段字串相加：本檔原始碼本身絕不能出現連續的 ART 形狀字元，否則本檔自己會被
#   自己正在測的這支閘門判紅（data_leak_gate.py docstring 早有先例：範例寫死被自己擋下）。
results = []


def rec(msg, ok):
    results.append((msg, ok))
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def run_gate(cwd, *args, env=None):
    gate = os.path.join(cwd, 'data_leak_gate.py')
    if not os.path.isfile(gate):
        shutil.copy2(GATE_SRC, gate)
    return subprocess.run([sys.executable, gate, *args], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)


def run_hook(cwd, env=None):
    """直接執行 pre-push 鉤（sh 腳本），比照 git 呼叫 hook 時的方式：cwd=repo 根、無參數。"""
    hook = os.path.join(cwd, 'githooks', 'pre-push')
    os.makedirs(os.path.dirname(hook), exist_ok=True)
    if not os.path.isfile(hook):
        shutil.copy2(HOOK_SRC, hook)
        os.chmod(hook, 0o755)
    return subprocess.run(['sh', hook], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)


def git(cwd, *args, env=None):
    p = subprocess.run(['git', *args], cwd=cwd,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if p.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed (exit {p.returncode})\n"
            f"stdout: {p.stdout.decode('utf-8', 'replace')}\n"
            f"stderr: {p.stderr.decode('utf-8', 'replace')}")


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, 'sandbox_repo')
        os.makedirs(repo)
        genv = dict(os.environ,
                    GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t',
                    GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
        git(repo, 'init', '-q', env=genv)
        git(repo, 'checkout', '-q', '-b', 'main', env=genv)

        # ── 基線：governance.txt 已經「公開」含既有污染（ART 樣式）＋一段不相干內容 ──
        gov = os.path.join(repo, 'governance.txt')
        write(gov, f'既有裁決：料號 {FAKE_ART} 早已核准。\n不相干內容第一版。\n')
        git(repo, 'add', 'governance.txt', env=genv)
        git(repo, 'commit', '-qm', 'baseline: governance with existing ART pattern', env=genv)

        # 造「已 push」的 origin：對這個 baseline clone 一份 bare repo 當 remote。
        bare = os.path.join(tmp, 'origin.git')
        git(repo, 'clone', '-q', '--bare', repo, bare, env=genv)
        git(repo, 'remote', 'add', 'origin', bare, env=genv)
        git(repo, 'fetch', '-q', 'origin', env=genv)

        vocab = os.path.join(tmp, 'leak_vocab.txt')
        write(vocab, 'ZZFAKESHOEX\n')  # 本測不主要測鞋型，留一個假詞庫供 fail-closed 判斷用
        env_ok = dict(genv, ATLAS_LEAK_VOCAB=vocab)

        # ══════════════════════════════════════════════════════════════
        # 情境 1：新增命中判紅 —— 新增一行含 ART 樣式 → 閘門非 0 擋
        # ══════════════════════════════════════════════════════════════
        newfile = os.path.join(repo, 'new_leak.txt')
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        git(repo, 'commit', '-qm', 'scenario1: brand new file with ART pattern', env=genv)
        r1 = run_gate(repo, env=env_ok)
        out1 = r1.stdout.decode('utf-8', 'replace')
        OBS['g1'] = r1.returncode
        rec(f'情境1：新增行含 ART 樣式 → 閘門非 0 擋（實得 exit={r1.returncode}）', r1.returncode != 0)
        rec('情境1：輸出點名 L1 判紅', 'L1' in out1 and '❌' in out1)

        # 復原：把這顆「新增命中」commit reset 掉，回到乾淨 baseline，不讓它汙染後續情境。
        git(repo, 'reset', '-q', '--hard', 'origin/main', env=genv)

        # ══════════════════════════════════════════════════════════════
        # 情境 2：既有命中不擋 —— 本次只改同檔「別處」，既有 ART 那行原樣不動
        # ══════════════════════════════════════════════════════════════
        write(gov, f'既有裁決：料號 {FAKE_ART} 早已核准。\n不相干內容第二版（本次真的改動這裡）。\n')
        git(repo, 'add', 'governance.txt', env=genv)
        git(repo, 'commit', '-qm', 'scenario2: edit unrelated line only, ART line untouched', env=genv)
        r2 = run_gate(repo, env=env_ok)
        out2 = r2.stdout.decode('utf-8', 'replace')
        OBS['g2'] = r2.returncode
        rec(f'情境2：既有 ART 行未變動、只改別處 → exit 0 放行（實得 exit={r2.returncode}）',
            r2.returncode == 0)
        rec('情境2：雜訊清單列出 governance.txt（blob hash + 類型）',
            '雜訊清單' in out2 and 'governance.txt' in out2 and 'ART料號' in out2)
        # 雜訊清單那行要印出 blob= 開頭的 hash，不是空話
        rec('情境2：雜訊清單條目含 blob hash 標記',
            any('blob=' in line and 'governance.txt' in line for line in out2.splitlines()))
        # 不擋 push 的同時，L1 這項本身仍應是綠（因為判紅只看新增內容，這裡新增內容乾淨）
        rec('情境2：L1 判定仍為綠燈（新增內容本身乾淨）',
            any('✅' in line and 'L1' in line for line in out2.splitlines()))

        # ★紅向實證：把「增量」關掉，同一顆 commit 用舊口徑（整個新 blob）重新掃 → 應該又被擋。
        # 這證明情境2會綠不是巧合/斷言沒測到東西，而是「增量」邏輯真的把判紅範圍收斂了。
        env_disable_inc = dict(env_ok, DISABLE_INCREMENTAL='1')
        r2b = run_gate(repo, env=env_disable_inc)
        OBS['g2b'] = r2b.returncode
        rec(f'紅向實證：關掉增量邏輯（DISABLE_INCREMENTAL=1）→ 同一顆 commit 又被擋（實得 exit={r2b.returncode}）',
            r2b.returncode != 0)

        # ══════════════════════════════════════════════════════════════
        # 情境 3：消毒歸零 —— 把既有命中從基線移除 → 雜訊清單該條消失
        # ══════════════════════════════════════════════════════════════
        # 先把情境2的狀態「真的 push 掉」（模擬已送出去、origin/main 已吸收該版本——
        # 這是既有污染原本的定義：早在 origin/main、非本次引入）。
        # 沒有這一步的話，情境2那顆帶著未變動 ART 行的 commit 本身仍是「remote 沒有的新物件」，
        # 之後每次掃都還會再列出它一次，跟「消毒後歸零」想驗的東西是兩回事
        # （那個是「掃過範圍內每一顆歷史 commit」，這個是「同一路徑相對 origin/main 的既有/新增判定」）。
        git(repo, 'push', '-q', 'origin', 'main', env=genv)
        git(repo, 'fetch', '-q', 'origin', env=genv)

        write(gov, '既有裁決：料號已消毒移除。\n不相干內容第三版。\n')
        git(repo, 'add', 'governance.txt', env=genv)
        git(repo, 'commit', '-qm', 'scenario3: sanitize — remove the ART pattern entirely', env=genv)
        r3 = run_gate(repo, env=env_ok)
        out3 = r3.stdout.decode('utf-8', 'replace')
        OBS['g3'] = r3.returncode
        rec(f'情境3：消毒後 → 閘門綠 exit 0（實得 exit={r3.returncode}）', r3.returncode == 0)
        rec('情境3：雜訊清單不再提及 governance.txt（該條歸零）',
            not any('governance.txt' in line and 'blob=' in line for line in out3.splitlines()))
        rec('情境3：全文不再出現 ART料號 命中字樣（新舊皆無）', 'ART料號' not in out3)

        # ══════════════════════════════════════════════════════════════
        # 情境 4：L4 絕對擋 —— .db 檔進 push，不分新舊，增量邏輯不適用
        # ══════════════════════════════════════════════════════════════
        dbf = os.path.join(repo, 'sneaky.db')
        with open(dbf, 'wb') as f:
            f.write(b'SQLite format 3\x00fakefakefake')
        git(repo, 'add', '-f', 'sneaky.db', env=genv)
        git(repo, 'commit', '-qm', 'scenario4: sneak in a db file', env=genv)
        r4 = run_gate(repo, env=env_ok)
        out4 = r4.stdout.decode('utf-8', 'replace')
        OBS['g4'] = r4.returncode
        rec(f'情境4：.db 檔進 push → 閘門非 0 擋（實得 exit={r4.returncode}）', r4.returncode != 0)
        rec('情境4：輸出點名 L4 且指出檔名', 'L4' in out4 and 'sneaky.db' in out4)
        # 就算加 DISABLE_INCREMENTAL 逃生門也不該放行 L4（L4 與增量邏輯無關，維持絕對擋）
        r4b = run_gate(repo, env=dict(env_ok, DISABLE_INCREMENTAL='1'))
        OBS['g4b'] = r4b.returncode
        rec(f'情境4b：即使關掉增量邏輯，L4 仍絕對擋（實得 exit={r4b.returncode}）', r4b.returncode != 0)
        git(repo, 'reset', '-q', '--hard', 'HEAD~1', env=genv)  # 移除 db commit，避免影響情境5

        # ══════════════════════════════════════════════════════════════
        # 情境 5：pre-push 鉤機械上鎖
        # ══════════════════════════════════════════════════════════════
        # 5a：gate 非 0（沿用情境1的髒 commit 重放一次）→ hook 應拒 push（非 0）
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過（供hook測試）。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        git(repo, 'commit', '-qm', 'hook-test: dirty commit', env=genv)
        h_bad = run_hook(repo, env=env_ok)
        out_hbad = h_bad.stdout.decode('utf-8', 'replace')
        OBS['h_bad'] = h_bad.returncode
        rec(f'情境5a：gate 判紅 → pre-push 鉤拒 push（實得 exit={h_bad.returncode}）',
            h_bad.returncode != 0)
        rec('情境5a：鉤子輸出說明拒絕原因', '擋 push' in out_hbad or 'data_leak_gate' in out_hbad)

        git(repo, 'reset', '-q', '--hard', 'origin/main', env=genv)  # 回到乾淨狀態

        # 5b：gate 綠 → hook 放行（exit 0）
        h_ok = run_hook(repo, env=env_ok)
        OBS['h_ok'] = h_ok.returncode
        rec(f'情境5b：gate 綠 → pre-push 鉤放行（實得 exit={h_ok.returncode}）', h_ok.returncode == 0)

        # 5c：LEAK_GATE_BYPASS=1，即使是髒 commit 也放行，但要印警告
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過（供 bypass 測試）。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        git(repo, 'commit', '-qm', 'hook-test: dirty again for bypass test', env=genv)
        env_bypass = dict(env_ok, LEAK_GATE_BYPASS='1')
        h_bypass = run_hook(repo, env=env_bypass)
        out_bypass = h_bypass.stdout.decode('utf-8', 'replace')
        rec(f'情境5c：LEAK_GATE_BYPASS=1 → 即使髒 commit 也放行（實得 exit={h_bypass.returncode}）',
            h_bypass.returncode == 0)
        rec('情境5c：放行同時印出跳過警告', '警告' in out_bypass and 'LEAK_GATE_BYPASS' in out_bypass)
        git(repo, 'reset', '-q', '--hard', 'origin/main', env=genv)

        # 5d：fail-closed —— 未設 ATLAS_LEAK_VOCAB 且刻意指向不存在路徑 → 鉤子本身要拒
        env_novocab = dict(genv)
        env_novocab.pop('ATLAS_LEAK_VOCAB', None)
        env_novocab['ATLAS_LEAK_VOCAB'] = os.path.join(tmp, 'not_exist_vocab.txt')
        h_novocab = run_hook(repo, env=env_novocab)
        OBS['h_novocab'] = h_novocab.returncode
        rec(f'情境5d：詞庫檔不存在 → 鉤子 fail-closed 拒 push（實得 exit={h_novocab.returncode}）',
            h_novocab.returncode != 0)

    # ── 紅向框架 ──
    # 被測 gate_pass = 「閘門放行(exit 0)」;被測 hook_pass = 「pre-push 鉤放行(exit 0)」。
    # 紅向實證(DISABLE_INCREMENTAL)= 擾動產品開關,基準 = 同一顆 commit 的情境 2;
    # 情境 1 / 4 / 4b 為壞輸入式,基準取乾淨的情境 3;5a / 5d 的基準 = 5b(乾淨,鉤子放行)。
    def jg(nm, tgt, bkey, rkey):
        if bkey not in OBS:
            v = RF.Verdict(nm, tgt, RF.INVALID, '正向那一輪(%s)沒跑到,基準取不到' % bkey)
        else:
            base = RF.observations([(tgt, OBS[bkey] == 0, OBS[bkey])])
            red = [(tgt, OBS[rkey] == 0, OBS[rkey])] if rkey in OBS else []
            v = RF.judge(nm, tgt, base, red)
        VERDICTS.append(v); print('  ' + v.line(), flush=True)
        rec(f'{nm}:紅向框架判有效（{v.state}）', v.counted)
    jg('紅向實證:關掉增量 → 情境 2 同一顆 commit', 'gate_pass', 'g2', 'g2b')
    jg('紅向 情境 1:新增行含 ART 樣式', 'gate_pass', 'g3', 'g1')
    jg('紅向 情境 4:.db 檔進 push', 'gate_pass', 'g3', 'g4')
    jg('紅向 情境 4b:關增量下 .db 檔', 'gate_pass', 'g3', 'g4b')
    jg('紅向 情境 5a:gate 判紅 → 鉤子拒 push', 'hook_pass', 'h_ok', 'h_bad')
    jg('紅向 情境 5d:詞庫檔不存在 → 鉤子拒 push', 'hook_pass', 'h_ok', 'h_novocab')
    npass = sum(1 for _, ok in results if ok)
    nfail = len(results) - npass
    print(f"\n  合計 {npass} PASS / {nfail} FAIL / {len(results)} 項")
    if nfail:
        print('  失敗項目：')
        for msg, ok in results:
            if not ok:
                print(f'    ❌ {msg}')
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if nfail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
