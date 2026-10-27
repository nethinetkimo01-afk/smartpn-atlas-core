# -*- coding: utf-8 -*-
"""第 18 批共用:產品檔小樹(git show HEAD:<檔>,不全樹 archive)、活碼口徑、函式本體、route 枚舉、探針資料讀取、表驅動判一道。"""
import copy
import io
import json
import os
import re
import subprocess
import tokenize

import redrun_common as R

P, F, X = R.P, R.F, R.X
DC = R.DC
PBOX = os.path.join(R.BOX, 'b18', 'probe')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
OUT02 = os.path.join(DC, '2_指令', '02_OUT.md')
TRACE = os.path.join(DC, '1_規格', 'M1_IE', '12_溯源表.md')
GOLD = os.path.join(DC, '1_規格', 'M1_IE', '13_GOLDEN_DATASET.md')
FILES = ['flask_backend/app.py', 'flask_backend/database.py', 'ie_model_edit.html', 'ie_list.html', 'review_queue.html',
         'atlas_i18n.js', 's14_k8e.py', 's14_roles.py']
ROLES = ('editor', 'manager', 'admin', 'viewer')


def head_files():
    out = {}
    for f in FILES:
        r = subprocess.run(['git', 'show', 'HEAD:' + f], cwd=R.ROOT, capture_output=True)
        out[f] = r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    return out


ANCHOR = head_files()


def docs():
    return {'spec': R.rd(R.SPEC).replace('\r\n', '\n'), 'gap': R.rd(GAP).replace('\r\n', '\n'), 'out02': R.rd(OUT02).replace('\r\n', '\n'),
            'trace': R.rd(TRACE).replace('\r\n', '\n'), 'gold': R.rd(GOLD).replace('\r\n', '\n')}


DOCS0 = docs()


def mask(src, whole_line=False):
    """tokenize 遮 COMMENT / STRING 的字元(預設);whole_line = 遮整行(對照組口徑)。"""
    lines = src.split('\n')
    m = [list(l) for l in lines]
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        toks = []
    for t in toks:
        if t.type in (tokenize.COMMENT, tokenize.STRING):
            (r0, c0), (r1, c1) = t.start, t.end
            for r in range(r0, r1 + 1):
                if r - 1 >= len(m):
                    break
                row = m[r - 1]
                if whole_line:
                    m[r - 1] = [' '] * len(row)
                    continue
                a = c0 if r == r0 else 0
                b = c1 if r == r1 else len(row)
                for i in range(a, min(b, len(row))):
                    row[i] = ' '
    return '\n'.join(''.join(r) for r in m)


def live_count(src, pat, whole_line=False):
    return mask(src, whole_line).count(pat)


def pyblock(src, name):
    m = re.search(r'(?m)^def %s\(' % re.escape(name), src)
    if not m:
        return None
    n = re.search(r'(?m)^(?:def |@|class )', src[m.end():])
    return src[m.start(): m.end() + (n.start() if n else len(src))]


def ndef(src, name):
    return len(re.findall(r'(?m)^def %s\(' % re.escape(name), src))


def js_live(src):
    return '\n'.join(l for l in src.split('\n') if not l.lstrip().startswith('//'))


def jsline(src, startswith):
    return [l for l in src.split('\n') if l.lstrip().startswith(startswith)]


ROUTE = re.compile(r"(?m)^@app\.route\((['\"])(?P<path>[^'\"]+)\1(?P<rest>[^\n]*)\)\s*\n(?:@[^\n]*\n)*def (?P<fn>\w+)\(")


def routes_calling(app, callee, whole_line=False):
    """app.py 每一支 @app.route 的本體(到下一個頂層 def / @)活碼裡叫得到 callee 的 → [(path, [methods], fn)]。"""
    mk = mask(app, whole_line)
    out = []
    for m in ROUTE.finditer(app):
        rest = m.group('rest')
        ms = re.findall(r"'(GET|POST|PUT|DELETE|PATCH)'", rest) or ['GET']
        nx = re.search(r'(?m)^(?:def |@)', app[m.end():])
        b0, b1 = m.end(), m.end() + (nx.start() if nx else len(app) - m.end())
        if callee in mk[b0:b1]:
            out.append((m.group('path'), ms, m.group('fn')))
    return out


def sec(text, head_re):
    sp = R.sec_span(text, head_re)
    return text[sp[0]:sp[1]] if sp else ''


def pload(var):
    p = os.path.join(PBOX, var, 'b18.json')
    if not os.path.exists(p):
        return None
    d = json.load(io.open(p, encoding='utf-8'))
    d['_variant'] = json.load(io.open(os.path.join(PBOX, var, 'variant.json'), encoding='utf-8'))
    return d


def btn(d, role, page, bid):
    """畫面那一顆 → (節點數, display, 寬, 高);page = 'edit' / 'ctx' / 'early'。"""
    rr = d['畫面'][role]
    lst = rr['edit 回來之前']['鈕'] if page == 'early' else rr[page]
    for r in lst:
        if r[0] == bid:
            return r[1], r[2], r[3], r[4]
    return None


def seen(d, role, page, bid):
    b = btn(d, role, page, bid)
    return bool(b and b[0] >= 1 and b[2] > 0 and b[3] > 0)


def http(d, role, tag):
    for h in d['HTTP']:
        if h['角色'] == role and h['格'] == tag:
            return h['http'], h['error']
    return None, None


def shots_dup(d):
    hs = []
    for rr in d['畫面'].values():
        for k, v in rr.items():
            if k.endswith('截圖') and '回來之前' not in k:     # /api/me 延遲那一張是 fail-open 反面量,不屬驗收那幾趟
                hs.append(v[1])
    return len(hs) - len(set(hs)), len(hs)


def same3(d, tables):
    out = {}
    for t in tables:
        a, b = d['層三 前'].get(t), d['層三 後'].get(t)
        out[t] = (a == b) if isinstance(a, list) else a
    return out


def pf(ok):
    return P if ok else F


def ctx_base(var='base'):
    return {'d': pload(var), 'files': dict(ANCHOR), 'doc': dict(DOCS0), 'opt': {}}


def apply(ctx, kind, arg):
    """一道破壞 → 新 ctx + 造上去的實得;造不上去 ⇒ AssertionError。"""
    c = {'d': ctx['d'], 'files': dict(ctx['files']), 'doc': dict(ctx['doc']), 'opt': dict(ctx['opt'])}
    if kind == 'var':
        d = pload(arg)
        if d is None:
            raise AssertionError('破壞造不上去:探針變體 %s 沒有落檔' % arg)
        if '錯' in d:
            raise AssertionError('破壞後那一趟探針程式崩:%s' % d['錯'])
        c['d'] = d
        return c, '探針變體 %s:%s' % (arg, d['_variant']['造上去'][:300])
    if kind in ('file', 'doc'):
        box = c['files'] if kind == 'file' else c['doc']
        made = []
        for key, old, new, cnt in arg:
            s = box[key]
            n = s.count(old) if cnt else 0
            if n != cnt:
                raise AssertionError('破壞造不上去:%s 裡「%s」命中 %d 處(要 %d)' % (key, old[:60], n, cnt))
            box[key] = s.replace(old, new) if cnt else s + new
            assert box[key] != s
            made.append('%s:「%s」→「%s」' % (key, old[:70], new[:70]))
        return c, ';'.join(made)
    if kind == 'fnfile':                      # (檔, 函式名, old, new):只在那一支函式本體裡替換一處
        key, fn, old, new = arg
        s = c['files'][key]
        b = pyblock(s, fn)
        if not b or b.count(old) != 1:
            raise AssertionError('破壞造不上去:%s %s() 本體裡「%s」命中 %d' % (key, fn, old, b.count(old) if b else -1))
        c['files'][key] = s.replace(b, b.replace(old, new), 1)
        return c, '%s %s() 本體:「%s」→「%s」' % (key, fn, old.strip(), new.strip())
    if kind == 'gauge':
        c['opt'].update(arg)
        return c, '量表參數 %s' % json.dumps(arg, ensure_ascii=False)
    if kind == 'data':
        c['d'] = copy.deepcopy(c['d'])
        arg(c['d'])
        return c, '探針落檔複本改一處(%s)' % arg.__doc__
    raise ValueError(kind)


def run_daos(gauge, rows):
    """rows = [(道名, kind, arg, 指定子項(1 起), 前置狀態檢查 fn(ctx)->(ok, 實得) 或 None, flip_on)]。"""
    base_ctx = ctx_base()
    base = R.run(lambda: (gauge(base_ctx), ''))
    out = []
    for row in rows:
        name, kind, arg, idx, need = row[:5]
        flip_on = row[5] if len(row) > 5 else (F,)
        idx0 = [i - 1 for i in idx]
        if kind == 'cant':
            out.append(R.cant(name, '', arg))
            continue
        if base[0] is not None and any(i >= len(base[0]) or base[0][i][1] != P for i in idx0):
            bad = [(i + 1, base[0][i][1] if i < len(base[0]) else '沒有') for i in idx0]
            dd = R.cant(name, '%s %s' % (kind, str(arg)[:120]), '基線本身不過,翻紅無從區分(基線子項 %s;實得 %s)'
                        % (bad, [base[0][i][2][:200] for i in idx0 if i < len(base[0])]))
            out.append(dd)
            continue
        try:
            c, made = apply(base_ctx, kind, arg)
        except AssertionError as e:
            out.append(R.cant(name, '%s' % kind, str(e)))
            continue
        if need:
            ok, got = need(c)
            if not ok:
                out.append(R.cant(name, made, '破壞後紅向欄要的狀態沒出現(判法第 3 步):%s' % got))
                continue
        br = R.run(lambda: (gauge(c), ''))
        out.append(R.dao(name, kind, base, br, idx0, made, flip_on))
    return out, base
