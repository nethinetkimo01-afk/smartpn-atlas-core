# -*- coding: utf-8 -*-
"""往來 030 第四項 · 分層清冊:盤「同一件事有兩個以上現行說法、而且沒有取代標記」的候選(只盤不改)。

全量:DC\\1_規格\\ 底下所有文字規格檔(.md / .csv / .html / .txt);不抽樣。
「同一件事」的機械近似(候選,不是結論):兩段條文點名同一個識別字(反引號裡的名字、/api 路徑、snake_case 名),
  且①兩段都沒有取代標記(已被…取代 / 作廢 / 原文不刪 / 不再 / 已移除 …)、
  ②在那個識別字前後一行內,一邊是肯定語(必須 / 一律 / 要 / 改為 / 只能 …)、另一邊是否定語(不得 / 不再 / 取消 / 拿掉 / 不維護 …),
    或兩邊緊跟著不同的數字。
  點名同一識別字的段落超過 GENERIC 段 ⇒ 太常見(例 model_id),不拿來配對。
「哪一個是現行值」一律填【查不到判準】—— 030 第四項:第三種不得自己選一個;判是不是同一件事、哪一個現行,交中樞。

分段(_協定.md 五 A-4 第 5 條;030 第四項「每段一個規格檔」):
  第 1 段 = 建全部規格檔的段落索引;其後每段 = 一個規格檔(拿它的段落去配全索引);最後一段彙總成清冊 md。
  每段結果 append 進 jsonl;已跑完的段不重跑,除非本程式指紋或那個規格檔的內容指紋變了。
用法:python tools/inv_030_layers.py --out-dir <結果夾>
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
TEXT_EXT = ('.md', '.csv', '.html', '.txt')
HEAD = re.compile(r'^(#{1,5})\s+(.+?)\s*$')
IDENT = re.compile(r'`([A-Za-z_][\w./<>:-]{2,80})`|(/api/[\w/<>:.-]+)|\b([a-z][a-z0-9]*_[a-z0-9_]{2,60})\b')
REPL = re.compile(r'已被[^\n]{0,40}取代|作廢|原文不刪|已移除|不再使用|被本部取代|取代[::]|superseded', re.I)
POS = re.compile(r'必須|一律|只能|改為|改成|要設|應為|才算|=\s*\d')
NEG = re.compile(r'不得|不再|取消|拿掉|移除|不維護|不准|禁止|不要')
NUM = re.compile(r'(?<![\w.])(\d+(?:\.\d+)?)(?![\w.])')
GENERIC = 15
OUT_NAME = '分層清冊_候選.jsonl'


def sha(b):
    return hashlib.sha256(b).hexdigest()[:16]


def read_text(p):
    b = open(p, 'rb').read()
    for enc in ('utf-8-sig', 'cp950'):
        try:
            return b, b.decode(enc)
        except UnicodeDecodeError:
            continue
    return b, b.decode('utf-8', errors='replace')


def spec_files():
    out = []
    for d, _, fs in os.walk(SPEC):
        for f in sorted(fs):
            if f.lower().endswith(TEXT_EXT):
                out.append(os.path.join(d, f))
    return sorted(out)


def blocks(path):
    """把一個檔切成段落(以 # 標題切);回 [{file, line, head, lines:[(行號, 文字)], idents, repl}]。"""
    _, t = read_text(path)
    rel = os.path.relpath(path, DC)
    out, cur = [], None
    for i, ln in enumerate(t.split('\n'), 1):
        m = HEAD.match(ln)
        if m or cur is None:
            cur = {'file': rel, 'line': i, 'head': (m.group(2) if m else '(檔頭)')[:120], 'lines': []}
            out.append(cur)
        cur['lines'].append((i, ln))
    for b in out:
        ids = set()
        for _, ln in b['lines']:
            for g in IDENT.findall(ln):
                x = next((y for y in g if y), '')
                if x and not x.isdigit():
                    ids.add(x)
        b['idents'] = sorted(ids)
        b['repl'] = any(REPL.search(ln) for _, ln in b['lines'])
        b['id'] = '%s#%d' % (b['file'], b['line'])
    return out


def signals(b, ident):
    """識別字前後一行內的語氣與數字。"""
    ls = b['lines']
    pol, nums, where = set(), set(), None
    for k, (i, ln) in enumerate(ls):
        if ident in ln:
            win = ' '.join(x for _, x in ls[max(0, k - 1):k + 2])
            if POS.search(win):
                pol.add('+')
            if NEG.search(win):
                pol.add('-')
            nums |= set(NUM.findall(ln))
            if where is None:
                where = (i, ln.strip()[:160])
    return pol, nums, where


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out-dir', required=True)
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    me = sha(open(os.path.abspath(__file__), 'rb').read())
    res_p = os.path.join(a.out_dir, OUT_NAME)
    idx_p = os.path.join(a.out_dir, '_index.json')
    files = spec_files()
    total = len(files) + 2
    done = {}
    if os.path.exists(res_p):
        for ln in open(res_p, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                done[d['seg']] = d
    # 第 1 段:索引
    fp_all = sha(''.join(sha(open(f, 'rb').read()) for f in files).encode())
    print('第 1 段 / 共 %d 段:建索引' % total, flush=True)
    idx = None
    if os.path.exists(idx_p):
        j = json.load(open(idx_p, encoding='utf-8'))
        if j.get('me') == me and j.get('fp') == fp_all:
            idx = j['blocks']
    if idx is None:
        idx = []
        for f in files:
            for b in blocks(f):
                idx.append({k: b[k] for k in ('id', 'file', 'line', 'head', 'idents', 'repl')})
        json.dump({'me': me, 'fp': fp_all, 'blocks': idx}, open(idx_p, 'w', encoding='utf-8'), ensure_ascii=False)
    by_ident = {}
    for b in idx:
        for x in b['idents']:
            by_ident.setdefault(x, []).append(b['id'])
    # 第 2..N+1 段:每段一個規格檔
    cache = {}
    for n, f in enumerate(files, 2):
        rel = os.path.relpath(f, DC)
        fp = sha(open(f, 'rb').read())
        if n in done and done[n].get('me') == me and done[n].get('fp') == fp:
            continue
        print('第 %d 段 / 共 %d 段:%s' % (n, total, rel), flush=True)
        mine = blocks(f)
        cands = []
        for b in mine:
            if b['repl']:
                continue
            for x in b['idents']:
                others = by_ident.get(x, [])
                if len(others) > GENERIC or len(others) < 2:
                    continue
                pa, na, wa = signals(b, x)
                for oid in others:
                    if oid <= b['id']:
                        continue                      # 一對只記一次(id 小的那一邊記)
                    ofile, oline = oid.rsplit('#', 1)
                    if ofile not in cache:
                        cache[ofile] = {bb['id']: bb for bb in blocks(os.path.join(DC, ofile))}
                    ob = cache[ofile].get(oid)
                    if not ob or ob['repl']:
                        continue
                    pb, nb, wb = signals(ob, x)
                    pol_conf = ('+' in pa and '-' in pb and '-' not in pa) or ('-' in pa and '+' in pb and '-' not in pb)
                    num_conf = bool(na and nb and not (na & nb))
                    if pol_conf or num_conf:
                        cands.append({'thing': x, 'a': {'id': b['id'], 'head': b['head'], 'at': wa},
                                      'b': {'id': oid, 'head': ob['head'], 'at': wb},
                                      'why': ('語氣相反' if pol_conf else '') + ('數字不同' if num_conf else ''),
                                      'repl_mark': '兩邊都沒有', 'current': '查不到判準', 'basis': ''})
        rec = {'seg': n, 'file': rel, 'me': me, 'fp': fp, 'blocks': len(mine), 'cands': cands}
        open(res_p, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
        print('  段落 %d、候選 %d' % (len(mine), len(cands)), flush=True)
    # 最後一段:彙總
    print('第 %d 段 / 共 %d 段:彙總' % (total, total), flush=True)
    last = {}
    for ln in open(res_p, encoding='utf-8'):
        if ln.strip():
            d = json.loads(ln)
            last[d['seg']] = d
    rows = [c for d in sorted(last.values(), key=lambda d: d['seg']) for c in d['cands']]
    md = [
        '# 分層清冊(候選)· 往來 030 第四項',
        '',
        '> 機械產出(`tools\\inv_030_layers.py`,程式指紋 `%s`)。**候選不是結論**:兩段點名同一識別字、兩邊都沒取代標記、而語氣相反或數字不同。' % me,
        '> 「哪一個是現行值」一律【查不到判準】(030 第四項:第三種不得自己選一個)—— 是不是同一件事、哪一個現行,交中樞。只盤不改。',
        '> 已處理過的一處(EOLR 怎麼決定,往來 029 第二項)兩邊已有取代標記,不會出現在這裡。',
        '',
        '規格檔 %d 個;候選 %d 筆。' % (len(files), len(rows)),
        '',
        '| # | 這件事(共同識別字) | 說法 A(檔#段起行 · 行號 · 逐字一行) | 說法 B | 有無取代標記 | 哪一個是現行值 | 判準 | 為什麼列進來 |',
        '|---|---|---|---|---|---|---|---|',
    ]
    for k, c in enumerate(rows, 1):
        fa = '`%s` · L%s · %s' % (c['a']['id'], (c['a']['at'] or ['?'])[0], ((c['a']['at'] or ['', ''])[1] or '').replace('|', '/'))
        fb = '`%s` · L%s · %s' % (c['b']['id'], (c['b']['at'] or ['?'])[0], ((c['b']['at'] or ['', ''])[1] or '').replace('|', '/'))
        md.append('| %d | `%s` | %s | %s | %s | %s | %s | %s |' % (k, c['thing'], fa, fb, c['repl_mark'], c['current'], c['basis'] or '—', c['why']))
    open(os.path.join(a.out_dir, '分層清冊_20261024.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    print('清冊:%d 筆' % len(rows))
    return 0


if __name__ == '__main__':
    sys.exit(main())
