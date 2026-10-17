# -*- coding: utf-8 -*-
"""test_no_bare_subprocess_encoding.py — 讓「裸 text=True 讀 subprocess」這類 cp950 錯結構性絕種。

★這條閘門的由來（中樞裁 2026-07-18，D-32 授權；cp950 家族**第二次**咬人）：
  第一次：`head_commit()` 用系統預設編碼讀 git → cp950 解碼失敗 → 回空字串 → 回滾錨點掉成 ''。
  第二次（本批）：`release_gate._git` 用 `text=True` 讀 `git show origin/main:RELEASE_GATE.json`。
    git 對 blob 輸出 **UTF-8 原始位元組**（治理 gate 開頭「發」＝ 0xe7 0x99 0xbc）。129 是 cp950
    → `text=True`（系統預設）解 UTF-8 為 cp950 → UnicodeDecodeError → _git 回 rc=1 → gov_gate None
    → check_release 回 gate_unreadable → 更新鍵 403。**在非-cp950 的模擬機上不重現**（R21）→ 只在真
    129 咬 → 這正是「按點名掃修不乾淨、要按類別掃」的教科書案例（R25）。

★這條**不是**修單點：它掃**全庫每一個 subprocess 呼叫點**，把整個缺陷類別擋在庫外——
  任何人日後再寫一個「裸 text=True」的 subprocess 讀取，這條就紅，PR 進不來。
  「表述必須是不變式／機械枚舉」（R25）：判準 ＝ AST 枚舉每個 subprocess.* Call，不是搜字串
  （搜字串會被規則原文／註解裡的 `text=True` 誤傷——test_handoff_generator 的 8c 就踩過）。

判準（機械，兩條不變式）：
  A. 任一 subprocess.{run,Popen,call,check_call,check_output} 呼叫，若啟用文字模式
     （text=True 或 universal_newlines=True）**必須同時**給 encoding= → 否則裸解碼＝系統預設＝ cp950。
  B. 任一 subprocess.* 呼叫若給了 encoding=，其值必須是 'utf-8'（禁 cp950/big5/系統預設別名）。
  （只給 capture_output、不解碼 → 回 bytes，本閘不管；由呼叫端自己 decode 時另負責。）

跑法：python test_no_bare_subprocess_encoding.py   （exit 0 全綠 / 1 有裸點或紅向失敗）
"""
import ast
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # 本閘自己也守 R7
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
SUBPROCESS_FUNCS = {'run', 'Popen', 'call', 'check_call', 'check_output'}
# 掃描範圍外的目錄：.git（非源碼）、.claude（其他 agent 的拋棄式 worktree）、快取、離線 wheel、venv。
SKIP_DIRS = {'.git', '.claude', '__pycache__', 'wheels', 'node_modules', '.venv', 'venv', 'cleanpy'}

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''),
          flush=True)
    return bool(ok)


def _is_subprocess_call(node):
    """node 是 subprocess.run(...) / subprocess.Popen(...) 之類的 Call 嗎？回傳函式名 or None。

    只認 `subprocess.<func>(...)` 形式（Attribute）。裸 import 的 `run(...)` 不認——本庫一律
    走 `subprocess.run`，若日後有人 `from subprocess import run` 再擴充；寧可漏認也不誤認別的 run。
    """
    if not isinstance(node, ast.Call):
        return None
    f = node.func
    if isinstance(f, ast.Attribute) and f.attr in SUBPROCESS_FUNCS:
        base = f.value
        if isinstance(base, ast.Name) and base.id == 'subprocess':
            return f.attr
    return None


def _const_true(kw):
    return isinstance(kw.value, ast.Constant) and kw.value.value is True


def scan_source(src):
    """回傳違規清單 [(lineno, kind, detail)]。kind ∈ {'bare_text','bad_encoding'}。"""
    viol = []
    tree = ast.parse(src)
    for node in ast.walk(tree):
        fn = _is_subprocess_call(node)
        if not fn:
            continue
        kws = {kw.arg: kw for kw in node.keywords if kw.arg}
        text_mode = ('text' in kws and _const_true(kws['text'])) or \
                    ('universal_newlines' in kws and _const_true(kws['universal_newlines']))
        enc = kws.get('encoding')
        has_enc = enc is not None
        if text_mode and not has_enc:
            viol.append((node.lineno, 'bare_text',
                         'subprocess.%s(text/universal_newlines=True 但無 encoding=) → 系統預設(cp950)解碼' % fn))
        if has_enc and isinstance(enc.value, ast.Constant):
            v = (enc.value.value or '')
            if isinstance(v, str) and v.replace('-', '').lower() not in ('utf8',):
                viol.append((enc.value.lineno, 'bad_encoding',
                             "subprocess.%s(encoding=%r) → 只允許 'utf-8'" % (fn, v)))
    return viol


def iter_py_files():
    for root, ds, fs in os.walk(ROOT):
        ds[:] = [d for d in ds if d not in SKIP_DIRS]
        for fn in fs:
            if fn.endswith('.py'):
                yield os.path.join(root, fn)


def main():
    print('=' * 70)
    print('test_no_bare_subprocess_encoding — 裸 text=True subprocess 類別滅絕閘（R7／R25）')
    print('=' * 70)

    # ── 紅向實證：先證明「偵測器真的會抓」，否則全綠可能只是偵測器壞了（假綠）──
    bad_snippet = ("import subprocess\n"
                   "subprocess.run(['git','show','x'], capture_output=True, text=True)\n")
    good_snippet = ("import subprocess\n"
                    "subprocess.run(['git','show','x'], capture_output=True,\n"
                    "               encoding='utf-8', errors='replace')\n")
    cp950_snippet = ("import subprocess\n"
                     "subprocess.run(['x'], capture_output=True, encoding='cp950')\n")
    # 紅向框架(壞輸入式):被測斷言 'scan:clean' = 「偵測器判這段原始碼零違規」;
    #   觀測值 = 偵測器對該段原始碼實際回的違規種類(排序)。正向 = good_snippet;紅向 = 壞片段。
    def kinds(src):
        return sorted(k for _, k, _ in scan_source(src))
    g_kinds = kinds(good_snippet)
    base = RF.observations([('scan:clean', g_kinds == [], g_kinds)])
    check('紅向-2 偵測器對「text=True + encoding=utf-8」放行（證明非永遠紅；本條是紅向框架的正向基準）',
          g_kinds == [], '合成好例違規=%s' % g_kinds)
    for tag, src, want in (('紅向-1 偵測器對「裸 text=True」回報違規（證明非永遠綠）', bad_snippet, 'bare_text'),
                           ('紅向-3 偵測器對「encoding=cp950」回報違規（B 條：只允許 utf-8）', cp950_snippet, 'bad_encoding')):
        mech, red_res, r_kinds = None, [], []
        try:
            r_kinds = kinds(src)
            red_res = [('scan:clean', r_kinds == [], r_kinds)]
        except Exception as ex:   # 中斷 = 無效
            mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
        v = RF.judge(tag.split(' ')[0], 'scan:clean', base, red_res, mech)
        VERDICTS.append(v)
        print('  ' + v.line())
        check(tag, v.counted and want in r_kinds, '框架 %s／偵測器回 %s' % (v.state, r_kinds))

    # ── 全庫掃 ──
    total_files = 0
    all_viol = []
    for p in iter_py_files():
        total_files += 1
        try:
            src = open(p, 'r', encoding='utf-8', errors='replace').read()
        except Exception as e:
            all_viol.append((p, 0, 'read_error', str(e)))
            continue
        try:
            for lineno, kind, detail in scan_source(src):
                all_viol.append((p, lineno, kind, detail))
        except SyntaxError as e:
            # 語法錯本身也該紅（壞檔進不了庫）——但那是別的閘的事；這裡據實記，不吞。
            all_viol.append((p, e.lineno or 0, 'syntax_error', str(e)[:120]))

    for p, ln, kind, detail in all_viol:
        print('    [X] %s:%s  (%s) %s' % (os.path.relpath(p, ROOT), ln, kind, detail))
    check('全庫每個 subprocess 呼叫點：零裸 text=True、零非 utf-8 編碼（類別掃，AST 枚舉非搜字串）',
          not all_viol, '掃 %d 個 .py 檔，違規 %d 處' % (total_files, len(all_viol)))

    reds = [n for n, ok, _ in RESULTS if not ok]
    print('=' * 70)
    print('%d 綠 / %d 紅' % (sum(1 for _, ok, _ in RESULTS if ok), len(reds)))
    print('=' * 70)
    return 0 if not reds else 1


if __name__ == '__main__':
    _rc = main()
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(_rc)
