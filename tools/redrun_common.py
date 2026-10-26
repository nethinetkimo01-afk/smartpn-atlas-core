# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」共用:判法 `5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`(一字不改)。

一道紅向 = 基線(沒破壞)跑一次驗收子項 → 在 `DC\\9_待刪\\redrun\\` 的複本上造破壞 → 斷言破壞真的造上去 → 再跑同一個子項 → 判:
  基線 過、破壞後 不合(指定的那一點)⇒ 有效翻紅;基線 過、破壞後仍 過 ⇒ 不翻紅;基線不是 過 ⇒ 跑不了(基線本身不過);
  量不到 / 破壞造不上去 ⇒ 跑不了(附原因)。一條的判定 = 各道最差(不翻紅 > 跑不了 > 有效翻紅)。
量測函式一律借「查 · 已實作退回」那一批原本的那一支(acc_032_recheck_bNN.segMM),只把它讀的路徑(模組全域)換成複本。
"""
import contextlib
import datetime
import hashlib
import inspect
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'redrun')
OUT = os.path.join(DC, '5_產出', '031_往來', '跑M1紅向')
LIVE = r'D:\smartpn-station\station.db'
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
P, F, X = '過', '不合', '跑不了'
OK, NOFLIP, CANT = '有效翻紅', '不翻紅', '跑不了'
RANK = {OK: 0, CANT: 1, NOFLIP: 2}


def head():
    """產品碼版本 = 最後一個動到 tools\\ 以外的 commit(判法「已跑完的段不重跑,除非產品碼 HEAD 變了」;只改量表不算)。"""
    r = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8')
    return r.stdout.strip()


def live_sha():
    h = hashlib.sha256()
    with open(LIVE, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:16]


def rd(p):
    return io.open(p, 'rb').read().decode('utf-8', 'replace')


def wr(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    io.open(p, 'w', encoding='utf-8', newline='').write(s)


def rmtree(p):
    def onerr(f, path, _):
        os.chmod(path, 0o666)
        f(path)
    shutil.rmtree(p, onerror=onerr)


def tree(tag):
    """HEAD 的 git archive 樹複本(每道一份,做完刪)。"""
    t = os.path.join(BOX, 'tree_%s_%s' % (tag, head()))
    if os.path.isdir(t):
        rmtree(t)
    os.makedirs(t)
    tar = t + '.tar'
    r = subprocess.run(['git', 'archive', '--format=tar', '-o', tar, 'HEAD'], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError('git archive 失敗:%s' % r.stderr[-300:])
    with tarfile.open(tar) as tf:
        tf.extractall(t)
    os.remove(tar)
    return t


def edit(path, old, new, count=1):
    """在複本上把 old 換成 new(old 必須恰好出現 count 次);回 (改前片段, 改後片段)。"""
    s = rd(path)
    n = s.count(old)
    if n != count and '\n' in old and s.count(old.replace('\n', '\r\n')) == count:   # git archive 出來的樹複本行尾是 CRLF
        old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
        n = count
    if n != count:
        raise AssertionError('破壞造不上去:%s 裡「%s」出現 %d 次(要 %d 次)' % (os.path.basename(path), old[:60], n, count))
    s2 = s.replace(old, new)
    assert s2 != s
    wr(path, s2)
    return old[:160], new[:160]


def spec_copy(tag, old, new, src=SPEC, count=1):
    """10_SPEC.md 複本 + 一處替換;回複本路徑。"""
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    os.makedirs(BOX, exist_ok=True)
    shutil.copyfile(src, p)
    edit(p, old, new, count)
    return p


def sec_span(text, head_re):
    """標題(# 開頭、符合 head_re)到下一個同級或更高標題為止 → (起字元位置, 迄字元位置);找不到 → None。"""
    import re
    pos, lines, start, lv = 0, text.split('\n'), None, None
    offs = []
    for ln in lines:
        offs.append(pos)
        pos += len(ln) + 1
    for i, ln in enumerate(lines):
        m = re.match(r'^(#+)\s', ln)
        if start is None:
            if m and re.search(head_re, ln):
                start, lv = i, len(m.group(1))
        elif m and len(m.group(1)) <= lv:
            return offs[start], offs[i]
    return (offs[start], len(text)) if start is not None else None


def spec_copy_sec(tag, head_re, old, new, count=1, src=SPEC):
    """10_SPEC.md 複本,只在 head_re 那一節裡把 old 換成 new(節內恰好 count 次)。"""
    s = rd(src)
    sp = sec_span(s, head_re)
    if not sp:
        raise AssertionError('破壞造不上去:找不到節「%s」' % head_re)
    a, b = sp
    body = s[a:b]
    n = body.count(old)
    if n != count:
        raise AssertionError('破壞造不上去:節「%s」裡「%s」出現 %d 次(要 %d 次)' % (head_re, old[:60], n, count))
    p = os.path.join(BOX, 'spec_%s.md' % tag)
    os.makedirs(BOX, exist_ok=True)
    wr(p, s[:a] + body.replace(old, new) + s[b:])
    return p


def spec_line(head_re, startswith, src=SPEC):
    """head_re 那一節裡以 startswith 開頭的那一整行(恰好 1 行,含換行)。"""
    s = rd(src)
    a, b = sec_span(s, head_re)
    hit = [ln for ln in s[a:b].split('\n') if ln.startswith(startswith)]
    if len(hit) != 1:
        raise AssertionError('破壞造不上去:節「%s」裡以「%s」開頭的行 %d 行' % (head_re, startswith[:40], len(hit)))
    return hit[0] + '\n'


@contextlib.contextmanager
def swap(mod, **kw):
    """暫時把量測模組的全域換掉(路徑換成複本);離開時換回來。"""
    old = {k: getattr(mod, k) for k in kw}
    for k, v in kw.items():
        setattr(mod, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(mod, k, v)


def patched(fn, pairs):
    """量測函式原始碼逐字替換後,在同一個模組命名空間重新定義(判準破壞用);每一對 old 必須恰好出現 1 次。"""
    src = getattr(fn, '_redrun_src', None) or textwrap.dedent(inspect.getsource(fn))
    for old, new in pairs:
        n = src.count(old)
        if n != 1:
            raise AssertionError('破壞造不上去:%s 原始碼裡「%s」出現 %d 次' % (fn.__name__, old[:60], n))
        src = src.replace(old, new)
    ns = fn.__globals__
    code = compile(src, '<redrun:%s>' % fn.__name__, 'exec')
    loc = {}
    exec(code, ns, loc)
    g = loc[fn.__name__]
    g._redrun_src = src                    # 再疊一次替換時(patched(patched(f)))原始碼從這裡拿
    return g


def run(fn):
    """跑一個量測函式 → {子項序號(0 起): (結果, 實得)};程式例外 ⇒ None + 訊息。"""
    try:
        subs, _ = fn()
    except BaseException as e:            # noqa: BLE001 —— 例外照實記,不吞
        return None, '%s: %s' % (type(e).__name__, str(e)[:400])
    return [(s[0], s[1], s[2]) for s in subs], ''


def judge(base, broken, idx, flip_on=(F,)):
    """base / broken = run() 的結果;idx = 指定的子項序號(list);flip_on = 破壞後算翻紅的結果
    (預設只有 不合;紅向欄逐字寫「必判…沒證」的那一種,量測回 跑不了 也算翻,由呼叫端明寫 flip_on=(F, X))。"""
    if base[0] is None:
        return CANT, '基線量測程式例外:%s' % base[1]
    bs = base[0]
    for i in idx:
        if i >= len(bs) or bs[i][1] != P:
            return CANT, '基線本身不過,翻紅無從區分(基線第 %d 子項 = %s)' % (i + 1, bs[i][1] if i < len(bs) else '沒有這一項')
    if broken[0] is None:
        return CANT, '破壞後量測程式例外(不是判不合,是程式崩):%s' % broken[1]
    ws = broken[0]
    got = [ws[i][1] if i < len(ws) else '沒有這一項' for i in idx]
    if all(g in flip_on for g in got):
        return OK, '指定子項 %s 基線過 → 破壞後 %s' % ([i + 1 for i in idx], got)
    if any(g == P for g in got):
        return NOFLIP, '指定子項 %s 破壞後仍過(%s)' % ([i + 1 for i in idx], got)
    return CANT, '指定子項破壞後 = %s(不是 過 也不是 不合)' % got


def flips(base, broken):
    """全部子項的基線 → 破壞後(附帶記其他子項有沒有跟著翻)。"""
    if base[0] is None or broken[0] is None:
        return None
    return ['%d:%s→%s' % (i + 1, b[1], (broken[0][i][1] if i < len(broken[0]) else '—')) for i, b in enumerate(base[0])]


def dao(name, how, base, broken, idx, made='', flip_on=(F,)):
    v, why = judge(base, broken, idx, flip_on)
    return {'道': name, '造法': how, '造上去': made, '指定子項': [i + 1 for i in idx], '判': v, '理由': why,
            '各子項 基線→破壞後': flips(base, broken),
            '破壞後 指定子項實得': [(broken[0][i][2][:500] if broken[0] and i < len(broken[0]) else broken[1]) for i in idx]}


def cant(name, how, why):
    return {'道': name, '造法': how, '造上去': '', '指定子項': [], '判': CANT, '理由': why, '各子項 基線→破壞後': None,
            '破壞後 指定子項實得': []}


def worst(daos):
    return max((d['判'] for d in daos), key=lambda v: RANK[v]) if daos else CANT


def done_map(res):
    m = {}
    if os.path.exists(res):
        for ln in io.open(res, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main(batch, segs, argv):
    """segs = {段號: (fn, 需不需要瀏覽器)}。--seg 指定段;已跑完(同 HEAD)的段不重跑。"""
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--nobrowser', action='store_true', help='只跑不開瀏覽器的段')
    ap.add_argument('--browser', action='store_true', help='只跑要開瀏覽器的段(經 heavy.py run 4 起)')
    a = ap.parse_args(argv)
    lst = json.load(io.open(os.path.join(OUT, '第%02d批_清單.json' % batch), encoding='utf-8'))['items']
    res = os.path.join(OUT, '第%02d批_結果.jsonl' % batch)
    h = head()
    done = done_map(res)
    todo = a.seg or sorted(segs)
    os.makedirs(BOX, exist_ok=True)
    s0 = live_sha()
    for k in todo:
        fn, br = segs[k]
        if (a.nobrowser and br) or (a.browser and not br):
            continue
        if not a.redo and k in done and done[k].get('head') == h and done[k]['判定'] != '紅向程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(lst), done[k]['判定']), flush=True)
            continue
        it = lst[k - 1]
        t0 = datetime.datetime.now()
        print('第 %d 段 / 共 %d 段:%s' % (k, len(lst), it['id']), flush=True)
        if it.get('jim'):
            daos, note = [], '【要 Jim 裁】(053 第一項:待中樞裁點名、驗收欄本身是要 Jim 裁的,推不出判準)'
            v = '【要 Jim 裁】'
        else:
            try:
                daos, note = fn()
                v = worst(daos)
            except BaseException as e:    # noqa: BLE001
                daos, note, v = [], '紅向程式本身錯(不計):%s: %s' % (type(e).__name__, str(e)[:500]), '紅向程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'red_line': it['red_line'], '判定': v,
               'head': h, 'at': t0.isoformat(timespec='seconds'),
               '秒': round((datetime.datetime.now() - t0).total_seconds(), 1), '道': daos, 'note': note}
        for d in daos:
            print('   [%s] %s —— %s;%s' % (d['判'], d['道'], d['理由'], d['各子項 基線→破壞後']), flush=True)
        print('   ⇒ %s(%s 秒)%s' % (v, rec['秒'], (';' + note) if note else ''), flush=True)
        io.open(res, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    s1 = live_sha()
    print('5140 station.db 開場 %s / 收尾 %s(相同 = 沒動到真庫:%s)' % (s0, s1, s0 == s1), flush=True)
    return 0 if s0 == s1 else 1
