#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
data_leak_gate 增量化（裁3）＋ pre-push 機械上鎖（裁4）自測，中樞裁決 D-55 附裁 2026-07-21。

背景（真實事件）：編輯一個「本來就含既有污染」的治理檔（HUB_PROTOCOL.md），整個檔變新 blob
→ 既有污染（早在 origin/main、已公開、非本次引入）被算進本次 push → fail-closed 誤擋。
中樞裁定：閘門不得豁免任何檔類型（豁免＝閘門失效），改為「只擋本次真正新增/修改的內容」。

★合約更新（C-1383 / 85a72b4，LEAK_HISTORY_NOTICE.md:10）：閘門分三層 ——
  歷史層（本次變更之前已存在的 commit）照報不照擋；本次層（staged，這次 commit 要新增/修改的內容）一律擋；
  推送層（--push 或範圍參數）無條件擋。判準（ART_RE / 詞庫 / L3 / L4 / L5 / 增量）一字未改。
  ∴ 會影響 exit code 的只有本次層：凡是要證明「閘門會擋」的情境，壞輸入一律 **staged 不 commit**，
  才會進到會擋的那一層（2026-10-17 紅向修理隊 D 依此改寫；舊版在 commit 後才跑閘門，壞輸入落在
  歷史層，exit 0 與乾淨相同 → 紅向框架判無效）。歷史層的增量/雜訊清單照報行為另以輸出斷言驗。

全程使用**臨時 git repo**（非本工作區），合成假料號/假詞庫，不碰真庫、不改本工作樹歷史。

情境：
  1. 新增命中判紅   ：staged 新檔含 ART 樣式（合成假料號）→ 本次層擋（exit 1）。
  2. 既有命中不擋   ：該樣式已在 HEAD、本次只改同檔別處（staged）→ 本次層 exit 0；
                      commit 後歷史層雜訊清單列出該條（blob hash + 路徑 + 類型 + 次數）。
  3. 消毒歸零       ：把既有命中從基線移除 → 雜訊清單該條消失。
  4. L4 絕對擋      ：staged .db 檔 → 本次層擋（不分新舊，增量邏輯不適用）。
  5. pre-push 鉤    ：gate 非 0 → hook 拒 push；gate 0 → hook 放行；
                      LEAK_GATE_BYPASS=1 → 放行且印警告。
  + 紅向實證        ：在沙箱的閘門複本上把「增量」拿掉（RF.replace_once：新增行判定改成整檔判定），
                      重跑情境 2 → 本次層被擋，證明「增量」真的是判紅口徑的變因，不是配飾。
                      歷史層的 DISABLE_INCREMENTAL 逃生門另驗：同一顆 commit 歷史層 L1 照報出紅。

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
NOINC_NAME = '_gate_noinc.py'   # 沙箱內「拿掉增量」的閘門複本(untracked,不會被 staged 掃到)
NOINC_ANCHOR = 'added_text = added_lines_text(old_text, new_text)'
results = []


def rec(msg, ok):
    results.append((msg, ok))
    print(f"  {'PASS' if ok else 'FAIL'} — {msg}", flush=True)


def run_gate(cwd, *args, env=None, gate_name='data_leak_gate.py'):
    gate = os.path.join(cwd, gate_name)
    if not os.path.isfile(gate):
        shutil.copy2(GATE_SRC, gate)
    return subprocess.run([sys.executable, gate, *args], cwd=cwd,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)


def make_noinc_gate(cwd):
    """機制層破壞:在沙箱的閘門複本上把「只看新增行」改成「整檔都算新增」(拿掉增量)。
    錨點必須恰好命中一次,否則 RedInvalid(紅向無效,不安靜放過)。產品原檔不動。"""
    with open(GATE_SRC, encoding='utf-8', newline='') as f:
        src = f.read()
    bad = RF.replace_once(src, NOINC_ANCHOR, 'added_text = new_text  # 紅向:拿掉增量(整檔都算新增)')
    with open(os.path.join(cwd, NOINC_NAME), 'w', encoding='utf-8', newline='') as f:
        f.write(bad)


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
    mech_noinc = None
    with tempfile.TemporaryDirectory() as tmp:
        repo = os.path.join(tmp, 'sandbox_repo')
        os.makedirs(repo)
        genv = dict(os.environ,
                    GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t',
                    GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')
        git(repo, 'init', '-q', env=genv)
        git(repo, 'checkout', '-q', '-b', 'main', env=genv)
        # 閘門複本先放進沙箱並加進 .git/info/exclude(閘門以 __file__ 目錄當 ROOT;複本是 untracked 不被 staged 掃)
        with open(os.path.join(repo, '.git', 'info', 'exclude'), 'a', encoding='utf-8') as f:
            f.write('data_leak_gate.py\n' + NOINC_NAME + '\ngithooks/\n')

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

        try:
            make_noinc_gate(repo)
        except RF.RedInvalid as ex:
            mech_noinc = str(ex)
            print(f'  機制層:{mech_noinc}', flush=True)

        # ══════════════════════════════════════════════════════════════
        # 正向基準：staged 一個乾淨新檔 → 本次層 exit 0(壞輸入式紅向的對照組,同一層、同一種動作)
        # ══════════════════════════════════════════════════════════════
        write(os.path.join(repo, 'clean_new.txt'), '這是乾淨的新檔，沒有任何料號樣式。\n')
        git(repo, 'add', 'clean_new.txt', env=genv)
        r0 = run_gate(repo, env=env_ok)
        OBS['g0'] = r0.returncode
        rec(f'正向基準：staged 乾淨新檔 → 本次層 exit 0（實得 exit={r0.returncode}）', r0.returncode == 0)
        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)

        # ══════════════════════════════════════════════════════════════
        # 情境 1：新增命中判紅 —— staged 新檔含 ART 樣式 → 本次層擋
        # ══════════════════════════════════════════════════════════════
        newfile = os.path.join(repo, 'new_leak.txt')
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        r1 = run_gate(repo, env=env_ok)
        out1 = r1.stdout.decode('utf-8', 'replace')
        OBS['g1'] = r1.returncode
        rec(f'情境1：staged 新增行含 ART 樣式 → 本次層擋 exit 1（實得 exit={r1.returncode}）', r1.returncode == 1)
        rec('情境1：輸出點名本次層 T-L1 判紅且指出 new_leak.txt',
            any('❌' in ln and 'T-L1' in ln for ln in out1.splitlines()) and 'new_leak.txt' in out1)
        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)

        # ══════════════════════════════════════════════════════════════
        # 情境 2：既有命中不擋 —— 本次只改同檔「別處」（staged），既有 ART 那行原樣不動
        # ══════════════════════════════════════════════════════════════
        write(gov, f'既有裁決：料號 {FAKE_ART} 早已核准。\n不相干內容第二版（本次真的改動這裡）。\n')
        git(repo, 'add', 'governance.txt', env=genv)
        r2s = run_gate(repo, env=env_ok)
        out2s = r2s.stdout.decode('utf-8', 'replace')
        OBS['g2'] = r2s.returncode
        rec(f'情境2：staged 只改別處、既有 ART 行未動 → 本次層 exit 0 放行（實得 exit={r2s.returncode}）',
            r2s.returncode == 0)
        rec('情境2：本次層 T-L1 綠（增量:只看新增行）',
            any('✅' in ln and 'T-L1' in ln for ln in out2s.splitlines()))
        # ★紅向實證(機制層):沙箱閘門複本拿掉增量 → 同一份 staged 內容重掃 → 應該被擋
        if mech_noinc is None:
            r2n = run_gate(repo, env=env_ok, gate_name=NOINC_NAME)
            OBS['g2n'] = r2n.returncode
            rec(f'紅向實證：拿掉增量(整檔判定)→ 同一份 staged 內容被本次層擋（實得 exit={r2n.returncode}）',
                r2n.returncode == 1)

        git(repo, 'commit', '-qm', 'scenario2: edit unrelated line only, ART line untouched', env=genv)
        r2 = run_gate(repo, env=env_ok)
        out2 = r2.stdout.decode('utf-8', 'replace')
        rec(f'情境2(歷史層)：commit 後重掃 → exit 0（歷史層照報不照擋；實得 exit={r2.returncode}）',
            r2.returncode == 0)
        rec('情境2：雜訊清單列出 governance.txt（blob hash + 類型）',
            '雜訊清單' in out2 and 'governance.txt' in out2 and 'ART料號' in out2)
        rec('情境2：雜訊清單條目含 blob hash 標記',
            any('blob=' in line and 'governance.txt' in line for line in out2.splitlines()))
        rec('情境2：歷史層 L1 判定為綠燈（新增內容本身乾淨）',
            any('✅' in line and 'L1 無新增' in line for line in out2.splitlines()))
        # 歷史層的 DISABLE_INCREMENTAL 逃生門:同一顆 commit 用舊口徑(整個新 blob)→ 歷史層 L1 照報出紅
        env_disable_inc = dict(env_ok, DISABLE_INCREMENTAL='1')
        r2b = run_gate(repo, env=env_disable_inc)
        out2b = r2b.stdout.decode('utf-8', 'replace')
        rec('歷史層：DISABLE_INCREMENTAL=1 → 同一顆 commit 歷史層 L1 照報出紅（照報不照擋）',
            any('❌' in line and 'L1 無新增' in line for line in out2b.splitlines()) and r2b.returncode == 0)

        # ══════════════════════════════════════════════════════════════
        # 情境 3：消毒歸零 —— 把既有命中從基線移除 → 雜訊清單該條消失
        # ══════════════════════════════════════════════════════════════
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
        # 情境 4：L4 絕對擋 —— staged .db 檔，不分新舊，增量邏輯不適用
        # ══════════════════════════════════════════════════════════════
        dbf = os.path.join(repo, 'sneaky.db')
        with open(dbf, 'wb') as f:
            f.write(b'SQLite format 3\x00fakefakefake')
        git(repo, 'add', '-f', 'sneaky.db', env=genv)
        r4 = run_gate(repo, env=env_ok)
        out4 = r4.stdout.decode('utf-8', 'replace')
        OBS['g4'] = r4.returncode
        rec(f'情境4：staged .db 檔 → 本次層擋 exit 1（實得 exit={r4.returncode}）', r4.returncode == 1)
        rec('情境4：輸出點名 T-L4 且指出檔名',
            any('❌' in ln and 'T-L4' in ln for ln in out4.splitlines()) and 'sneaky.db' in out4)
        # 就算增量被拿掉(閘門複本),L4 仍絕對擋(L4 與增量邏輯無關)
        if mech_noinc is None:
            r4b = run_gate(repo, env=env_ok, gate_name=NOINC_NAME)
            OBS['g4b'] = r4b.returncode
            rec(f'情境4b：拿掉增量的閘門複本下，L4 仍絕對擋（實得 exit={r4b.returncode}）', r4b.returncode == 1)
        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)
        if os.path.exists(dbf):
            os.remove(dbf)

        # ══════════════════════════════════════════════════════════════
        # 情境 5：pre-push 鉤機械上鎖(鉤子以預設參數呼叫閘門 → 本次層決定 exit)
        # ══════════════════════════════════════════════════════════════
        # 5a：gate 非 0（staged 髒檔）→ hook 應拒 push（非 0）
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過（供hook測試）。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        h_bad = run_hook(repo, env=env_ok)
        out_hbad = h_bad.stdout.decode('utf-8', 'replace')
        OBS['h_bad'] = h_bad.returncode
        rec(f'情境5a：gate 判紅 → pre-push 鉤拒 push（實得 exit={h_bad.returncode}）',
            h_bad.returncode != 0)
        rec('情境5a：鉤子輸出說明拒絕原因', '擋 push' in out_hbad)

        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)  # 回到乾淨狀態

        # 5b：gate 綠(staged 乾淨檔)→ hook 放行（exit 0）
        write(os.path.join(repo, 'clean_new.txt'), '這是乾淨的新檔，沒有任何料號樣式。\n')
        git(repo, 'add', 'clean_new.txt', env=genv)
        h_ok = run_hook(repo, env=env_ok)
        OBS['h_ok'] = h_ok.returncode
        rec(f'情境5b：gate 綠 → pre-push 鉤放行（實得 exit={h_ok.returncode}）', h_ok.returncode == 0)
        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)

        # 5c：LEAK_GATE_BYPASS=1，即使是髒 staged 也放行，但要印警告
        write(newfile, f'剛剛引入的新料號 {FAKE_ART} 從沒出現過（供 bypass 測試）。\n')
        git(repo, 'add', 'new_leak.txt', env=genv)
        env_bypass = dict(env_ok, LEAK_GATE_BYPASS='1')
        h_bypass = run_hook(repo, env=env_bypass)
        out_bypass = h_bypass.stdout.decode('utf-8', 'replace')
        rec(f'情境5c：LEAK_GATE_BYPASS=1 → 即使髒 staged 也放行（實得 exit={h_bypass.returncode}）',
            h_bypass.returncode == 0)
        rec('情境5c：放行同時印出跳過警告', '警告' in out_bypass and 'LEAK_GATE_BYPASS' in out_bypass)
        git(repo, 'reset', '-q', '--hard', 'HEAD', env=genv)

        # 5d：fail-closed —— 刻意指向不存在的詞庫路徑 → 鉤子本身要拒
        env_novocab = dict(genv)
        env_novocab['ATLAS_LEAK_VOCAB'] = os.path.join(tmp, 'not_exist_vocab.txt')
        h_novocab = run_hook(repo, env=env_novocab)
        OBS['h_novocab'] = h_novocab.returncode
        rec(f'情境5d：詞庫檔不存在 → 鉤子 fail-closed 拒 push（實得 exit={h_novocab.returncode}）',
            h_novocab.returncode != 0)

    # ── 紅向框架 ──
    # 被測 gate_pass = 「閘門放行(exit 0)」;被測 hook_pass = 「pre-push 鉤放行(exit 0)」。
    # 拿掉增量 = 機制層破壞(沙箱閘門複本 RF.replace_once),基準 = 同一份 staged 內容的情境 2;
    # 情境 1 / 4 / 4b 為壞輸入式,基準取「staged 乾淨新檔」(g0,同一層同一動作);5a / 5d 的基準 = 5b。
    def jg(nm, tgt, bkey, rkey, mech=None):
        if bkey not in OBS:
            v = RF.Verdict(nm, tgt, RF.INVALID, '正向那一輪(%s)沒跑到,基準取不到' % bkey)
        else:
            base = RF.observations([(tgt, OBS[bkey] == 0, OBS[bkey])])
            red = [(tgt, OBS[rkey] == 0, OBS[rkey])] if rkey in OBS else []
            v = RF.judge(nm, tgt, base, red, mech)
        VERDICTS.append(v); print('  ' + v.line(), flush=True)
        rec(f'{nm}:紅向框架判有效（{v.state}）', v.counted)
    jg('紅向實證:關掉增量 → 情境 2 同一顆 commit', 'gate_pass', 'g2', 'g2n', mech_noinc)
    jg('紅向 情境 1:新增行含 ART 樣式', 'gate_pass', 'g0', 'g1')
    jg('紅向 情境 4:.db 檔進 push', 'gate_pass', 'g0', 'g4')
    jg('紅向 情境 4b:關增量下 .db 檔', 'gate_pass', 'g0', 'g4b', mech_noinc)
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
