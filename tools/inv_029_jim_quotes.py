# -*- coding: utf-8 -*-
"""往來 029 第三項 · 盤點「標著 Jim 逐字、卻指不出原始出處」的條文(只盤點,不改規格、不標作廢)。

全量:DC\\1_規格\\ 底下所有文字規格檔(.md / .csv / .html;.xlsx / .svg 是 Jim 原檔 / 圖,不是條文,列在跳過清單)。
不抽樣、不只掃含「鎖定」的條文。
標記字樣(029 逐字「至少涵蓋」):`Jim` + `逐字`、`Jim YYYY-MM-DD`、`來源:Jim`、`依 Jim`、`出處:Jim`(冒號全形 / 半形都算)。
每一筆查它指不指得到 DC\\2_指令\\ 底下的原始檔:
  - 宣稱的原話 = 標記那一行裡、標記之後第一對「」(或『』)裡的字;
  - 原話(去空白與 markdown 記號後)在 2_指令 某檔裡找得到 ⇒ 指得到(檔名 + 行號);只在往來資料夾的工單裡找得到另註明;
  - 找不到原話,但有日期、且 2_指令 有檔名帶那個日期的檔 ⇒ 指得到但原話對不上(附那幾個檔名);
  - 都沒有 ⇒ 指不到。
  - 標記那一行沒有「」原話可比 ⇒ 判定照上兩條(只能用日期),原始檔欄註明「無原話可比」。

分段(_協定.md 五 A-4 第 5 條;029 第三項「分段跑,每段一個規格檔,段間落檔」):
  第 1 段 = 建 2_指令 索引;其後每段 = 一個規格檔。每段結果 append 進 jsonl;已跑完的段不重跑,
  除非本程式指紋或那個規格檔的內容指紋變了。最後一段把 jsonl 彙總成結果 md。
用法:python tools/inv_029_jim_quotes.py --out-dir <結果夾>
重活:類 1(全樹掃描)⇒ 一律經 tools\\heavy.py run 1 起。
"""
import argparse
import hashlib
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
SPEC = os.path.join(DC, '1_規格')
SRC = os.path.join(DC, '2_指令')
CH = os.path.join(SRC, '00_中樞與執行端往來')
TEXT_EXT = ('.md', '.csv', '.html', '.txt')
MARK = re.compile(r'Jim[^\n]{0,12}逐字|Jim\s*\d{4}-\d{2}-\d{2}|來源\s*[::]\s*Jim|依\s*Jim|出處\s*[::]\s*Jim')
DATE = re.compile(r'(\d{4})-(\d{2})-(\d{2})')
QUOTE = re.compile(r'[「『]([^「」『』\n]{2,400})[」』]')
HEAD = re.compile(r'^(#{1,4})\s+(.+?)\s*$')


def sha(b):
    return hashlib.sha256(b).hexdigest()[:16]


def squash(s):
    return re.sub(r'[\s★*`>~_|]', '', s or '')


def read_text(p):
    b = open(p, 'rb').read()
    for enc in ('utf-8-sig', 'cp950'):
        try:
            return b, b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b, b.decode('utf-8', errors='replace')


def build_index():
    idx = []
    for d, _, fs in os.walk(SRC):
        for f in sorted(fs):
            p = os.path.join(d, f)
            if not f.lower().endswith(TEXT_EXT):
                continue
            _, t = read_text(p)
            idx.append({'rel': os.path.relpath(p, DC), 'in_channel': os.path.normcase(d) == os.path.normcase(CH),
                        'lines': [squash(x) for x in t.split('\n')]})
    return idx


def find_quote(idx, q):
    sq = squash(q)
    if len(sq) < 2:
        return []
    hits = []
    for f in idx:
        for i, ln in enumerate(f['lines'], 1):
            if sq in ln:
                hits.append((f['rel'], i, f['in_channel']))
                break
    return hits


def date_files(idx, ymd):
    y, m, d = ymd
    keys = ('%s%s%s' % (y, m, d), '%s-%s-%s' % (y, m, d))
    return [f['rel'] for f in idx if any(k in os.path.basename(f['rel']) for k in keys)]


def scan_file(p, idx):
    _, t = read_text(p)
    out = []
    head = ''
    for i, ln in enumerate(t.split('\n'), 1):
        h = HEAD.match(ln)
        if h:
            head = h.group(2)[:80]
        for m in MARK.finditer(ln):
            tail = ln[m.start():]
            dm = DATE.search(ln[max(0, m.start() - 40):m.end() + 40])
            qm = QUOTE.search(ln, m.end())
            quote = qm.group(1) if qm else ''
            ymd = dm.groups() if dm else None
            hits = find_quote(idx, quote) if quote else []
            src_hits = [h for h in hits if not h[2]]
            ch_hits = [h for h in hits if h[2]]
            dfs = date_files(idx, ymd) if ymd else []
            if src_hits or ch_hits:
                verdict = '指得到'
                use = (src_hits or ch_hits)[0]
                src = '%s 行 %d%s' % (use[0], use[1], '' if src_hits else '(只在往來工單裡找得到)')
            elif dfs:
                verdict = '指得到但原話對不上'
                src = ('無原話可比;' if not quote else '') + '同日期的檔:' + '、'.join(dfs[:5])
            else:
                verdict = '指不到'
                src = '無原話可比' if not quote else ''
            out.append({'file': os.path.relpath(p, DC), 'line': i, 'head': head,
                        'date': '-'.join(ymd) if ymd else '', 'marker': m.group(0), 'quote': quote,
                        'source': src, 'verdict': verdict, 'context': tail[:160]})
            break                                   # 一行只算一筆(同一行多個標記寫同一句)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', required=True)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    me = sha(open(os.path.abspath(__file__), 'rb').read())
    jl = os.path.join(a.out_dir, 'inv029_segments.jsonl')
    done = {}
    if os.path.exists(jl):
        for ln in open(jl, encoding='utf-8'):
            r = json.loads(ln)
            if r.get('tool') == me:
                done[r['seg']] = r
    files, skipped = [], []
    for d, _, fs in os.walk(SPEC):
        for f in sorted(fs):
            p = os.path.join(d, f)
            (files if f.lower().endswith(TEXT_EXT) else skipped).append(p)
    files.sort()
    total = len(files) + 1
    print('第 1 段 / 共 %d 段:建 2_指令 索引' % total, flush=True)
    idx = build_index()
    print('  2_指令 文字檔 %d 個' % len(idx), flush=True)
    for n, p in enumerate(files, 2):
        rel = os.path.relpath(p, DC)
        fp = sha(open(p, 'rb').read())
        key = rel
        if key in done and done[key].get('fp') == fp:
            print('第 %d 段 / 共 %d 段:%s(已跑過,跳過)' % (n, total, rel), flush=True)
            continue
        print('第 %d 段 / 共 %d 段:%s' % (n, total, rel), flush=True)
        rows = scan_file(p, idx)
        rec = {'seg': key, 'fp': fp, 'tool': me, 'n': len(rows), 'rows': rows}
        with open(jl, 'a', encoding='utf-8', newline='\n') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        done[key] = rec
    allrows = [r for k in sorted(done) if k in {os.path.relpath(p, DC) for p in files} for r in done[k]['rows']]
    cnt = {}
    for r in allrows:
        cnt[r['verdict']] = cnt.get(r['verdict'], 0) + 1
    md = os.path.join(a.out_dir, 'inv029_盤點表.md')
    with open(md, 'w', encoding='utf-8', newline='\n') as f:
        f.write('# 029 第三項 · 標著 Jim 逐字的條文盤點(全量;只盤點不改)\n\n')
        f.write('> 由 `tools\\inv_029_jim_quotes.py`(指紋 `%s`)產生。規格檔 %d 個(文字檔全掃);跳過 %d 個非文字檔:%s。2_指令 文字檔 %d 個。\n\n'
                % (me, len(files), len(skipped), '、'.join(os.path.relpath(x, DC) for x in skipped), len(idx)))
        f.write('合計 %d 筆:%s\n\n' % (len(allrows), ' / '.join('%s %d' % (k, v) for k, v in sorted(cnt.items()))))
        f.write('| 規格檔 | 條號 / 行號 | 標成哪一天的 Jim 逐字 | 宣稱的原話 | 原始檔 | 判定 |\n|---|---|---|---|---|---|\n')
        for r in allrows:
            cell = lambda s: (s or '').replace('|', '\\|').replace('\n', ' ')
            f.write('| %s | %s 行 %d | %s | %s | %s | %s |\n' % (
                cell(r['file']), cell(r['head']), r['line'], r['date'] or '(無日期)', cell(r['quote'][:120]) or '(無「」原話)',
                cell(r['source']), r['verdict']))
    print('彙總:%d 筆 %s → %s' % (len(allrows), cnt, md), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
