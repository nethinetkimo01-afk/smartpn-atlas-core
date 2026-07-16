# -*- coding: utf-8 -*-
"""hub_audit.py — 批次稽核（中樞職能內建化，D-21）。

用**乾淨 context 的稽核 subagent** 照中樞對帳方法複核一個批次：
只餵 HUB_PROTOCOL.md + 該批 STATUS 段落 + 證據，**不餵實作過程**（避免被說服）。

★為什麼要乾淨 context：
  實作者知道自己「本來想做什麼」，讀自己的 STATUS 時會自動把缺漏補進腦內，
  於是「寫得像有做」和「真的有做」看起來一模一樣。稽核者只能看到紙上寫的東西——
  這正是中樞對帳能抓到問題的原因。把實作過程餵進去，就等於把那層保護拆掉。

★全票制：任一紅或缺 → 整批不過。不過 → 修完重稽，不是解釋一下就過。

用法：
  python hub_audit.py --batch B1                     稽核 STATUS 裡的 B1 段
  python hub_audit.py --batch B1 --status-file X.md  指定 STATUS 檔（自測用）
  python hub_audit.py --list                         列出可稽核的批次段落
"""
import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
PROTOCOL = os.path.join(ROOT, 'HUB_PROTOCOL.md')
STATUS = os.path.join(ROOT, 'STATUS.md')

AUDIT_ITEMS = [
    ('A1', '每項都有實跑證據（不是「應該會」「已完成」）'),
    ('A2', '每項都有具體斷言 + 實得數字（不是「正常」）'),
    ('A3', '有紅向實證（抽掉修復會變紅；或說明為何結構上不可能）'),
    ('A4', '零損失斷言在場且期望值來自 repo 外（未寫死）'),
    ('A5', '無真名進 repo（leak gate 0-hit 有記錄）'),
    ('A6', '分流正確：②類動作（merge/release/129）沒有被自行執行'),
    ('A7', 'branch+commit 有記錄且可追'),
]

PROMPT = """你是**中樞稽核員**。你的立場：這批**沒有做到它宣稱的事**，你的工作是證明這一點。

你只會看到兩份東西：規則（HUB_PROTOCOL）與這批的 STATUS 紀錄（證據）。
你**看不到實作過程**——這是刻意的。你只能相信紙上寫的東西。
若紀錄寫得像有做、但拿不出實跑證據/實得數字，那就是**沒有**。

逐項判定下列稽核項，**全票制：任一紅或缺 → 整批不過**。

{items}

判定原則：
- 「已完成」「正常」「應該會」「將會」= **不構成證據** → 紅。
- 有斷言但沒有實得數字 = 紅（無法複核）。
- 沒有紅向實證，且沒有說明「為何結構上不可能做紅向實證」= 紅。
  （綠燈不等於證據：斷言若從未紅過，它可能根本沒在測東西。）
- 零損失斷言的期望值若寫死在程式碼裡（而非 repo 外設定檔）= 紅。
- 若這批自行做了 merge main / release 推進 / 碰 129 的動作 = 紅（該排隊待放行）。
- **可疑但無法否證的，判紅**：舉證責任在這批，不在你。

=== 規則（HUB_PROTOCOL.md）===
{protocol}

=== 這批的 STATUS 紀錄（唯一證據）===
{evidence}

輸出**嚴格 JSON**（不要 markdown 圍欄、不要其他文字）：
{{"items": [{{"id": "A1", "verdict": "PASS"|"FAIL", "reason": "<一句話，引用紀錄裡的具體字句或指出缺什麼>"}}, ...],
 "overall": "PASS"|"FAIL",
 "blocking": ["<不過的理由，逐條>"]}}
"""


def extract_batch(status_text, batch):
    """從 STATUS 抓出該批段落：從標題含 batch 的那行，到下一個同級標題為止。"""
    lines = status_text.splitlines()
    hits = [i for i, l in enumerate(lines)
            if re.match(r'^#{1,4}\s', l) and re.search(re.escape(batch), l, re.I)]
    if not hits:
        return None
    start = hits[0]
    level = len(re.match(r'^(#+)', lines[start]).group(1))
    end = len(lines)
    for j in range(start + 1, len(lines)):
        m = re.match(r'^(#+)\s', lines[j])
        if m and len(m.group(1)) <= level:
            end = j
            break
    return '\n'.join(lines[start:end])


def run_audit(protocol, evidence, batch):
    """把稽核任務丟給乾淨 context 的 subagent（claude -p，無對話歷史）。"""
    items = '\n'.join('  %s：%s' % (i, d) for i, d in AUDIT_ITEMS)
    prompt = PROMPT.format(items=items, protocol=protocol, evidence=evidence)
    # ★用 shutil.which 解析：Windows 上 claude 是 claude.cmd，而 subprocess 不吃 PATHEXT
    #   → 直接 ['claude',...] 會 FileNotFoundError（實測踩到），看起來像「沒裝」其實是裝了。
    exe = shutil.which('claude') or shutil.which('claude.cmd')
    if not exe:
        return None, 'claude CLI 不在 PATH，無法起乾淨 context 稽核員'
    try:
        # ★prompt 走 stdin 而不是命令列參數：Windows CreateProcess 命令列上限 ≈32,767 字元，
        #   而 HUB_PROTOCOL 的裁決帳本**每批都會長**——遲早撐爆，而且會以難懂的方式失敗。
        #   stdin 沒有這個上限。
        p = subprocess.run(
            [exe, '-p', '--output-format', 'text'],
            input=prompt, capture_output=True,
            encoding='utf-8', errors='replace', timeout=900)
    except FileNotFoundError:
        return None, 'claude CLI 執行失敗：%s' % exe
    except subprocess.TimeoutExpired:
        return None, '稽核逾時'
    out = (p.stdout or '').strip()
    # ★原始回覆一律留檔：解析失敗時看不到稽核員實際說了什麼＝無法診斷，
    #   只能瞎猜（第一版就是這樣，只拿到一行 JSONDecodeError）。
    raw_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.hub_audit_raw.txt')
    try:
        with open(raw_path, 'w', encoding='utf-8') as f:
            f.write('rc=%s\n\n--- stdout ---\n%s\n\n--- stderr ---\n%s' % (p.returncode, out, p.stderr))
    except OSError:
        pass
    obj = extract_json(out)
    if obj is None:
        return None, ('稽核員回覆不是可解析的 JSON（rc=%s）。原始回覆已留：%s\n     開頭：%s'
                      % (p.returncode, raw_path, out[:160].replace('\n', ' ')))
    return obj, None


def extract_json(out):
    """從回覆裡撈出 JSON 物件。容忍 markdown 圍欄與前後說明文字。

    ★不能用 re.search(r'\\{.*\\}', ...)：那會從**第一個** { 貪婪吃到**最後一個** }，
      只要回覆裡有任何說明文字帶大括號就整段爛掉。改成從每個 { 起算括號平衡。
    """
    if not out:
        return None
    s = re.sub(r'^```(?:json)?\s*|\s*```$', '', out.strip(), flags=re.M)
    for start in (i for i, c in enumerate(s) if c == '{'):
        depth, in_str, esc = 0, False, False
        for i in range(start, len(s)):
            c = s[i]
            if in_str:
                if esc:
                    esc = False
                elif c == '\\':
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == '{':
                depth += 1
            elif c == '}':
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(s[start:i + 1])
                    except ValueError:
                        break
                    if isinstance(obj, dict) and 'overall' in obj:
                        return obj
                    break
    return None


def main():
    ap = argparse.ArgumentParser(description='批次稽核（乾淨 context 全票制）')
    ap.add_argument('--batch', help='批名（會在 STATUS 標題裡找）')
    ap.add_argument('--status-file', default=STATUS)
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(PROTOCOL):
        print('❌ 找不到 %s' % PROTOCOL)
        return 2
    status_text = open(a.status_file, encoding='utf-8').read()

    if a.list:
        for l in status_text.splitlines():
            if re.match(r'^#{1,4}\s', l):
                print('  ' + l.strip())
        return 0
    if not a.batch:
        ap.print_help()
        return 2

    ev = extract_batch(status_text, a.batch)
    if not ev:
        print('❌ STATUS 裡找不到批次段落：%s（用 --list 看有哪些）' % a.batch)
        return 2

    print('=' * 70)
    print('hub_audit — 批次稽核：%s（乾淨 context、全票制）' % a.batch)
    print('=' * 70)
    print('證據長度：%d 字（只餵 HUB_PROTOCOL + 本段 STATUS，不餵實作過程）' % len(ev))
    print('稽核中…（起乾淨 context 稽核員）')
    print()

    res, err = run_audit(open(PROTOCOL, encoding='utf-8').read(), ev, a.batch)
    if err:
        print('❌ 稽核無法執行：%s' % err)
        print('   fail-closed：稽核跑不起來 ≠ 這批沒問題 → 視為不過。')
        return 2

    for it in res.get('items', []):
        print('  %s %s — %s' % ('✅' if it.get('verdict') == 'PASS' else '❌',
                                it.get('id'), it.get('reason', '')[:100]))
    overall = res.get('overall')
    print()
    print('=' * 70)
    if overall == 'PASS':
        print('  稽核結果：✅ PASS（全票）→ 可記入 STATUS 並繼續下一批')
    else:
        print('  稽核結果：❌ FAIL → 整批不過，修完重稽')
        for b in res.get('blocking', []):
            print('    - %s' % b)
    print('=' * 70)
    return 0 if overall == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
