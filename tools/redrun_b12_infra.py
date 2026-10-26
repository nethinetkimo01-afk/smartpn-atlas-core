# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 12 批的跑法共用(落檔夾 b12;同 redrun_b11 的 run_probe / probe2,量表換 redrun_b12_probe)。
用法(只跑基線,看各子項過不過):python tools\\redrun_b12_infra.py base docs|api|ui
"""
import datetime
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import redrun_b09 as B09                # noqa: E402

PY = sys.executable
CACHE = {}
P12M = 'redrun_b12_probe'


def box(tag):
    return os.path.join(R.BOX, 'b12', tag)


def run_probe(mod, fn, tag, mutate=None, extra=()):
    """同 redrun_b11.run_probe,落檔夾換成 b12。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    mk = os.path.join(d, '_redrun_done.json')
    h = R.head()
    if os.path.exists(mk):
        m = json.load(io.open(mk, encoding='utf-8'))
        if m.get('head') == h and m.get('rc') == 0:
            made = m['made'] if isinstance(m['made'], str) else tuple(m['made'])
            print('   probe %s %s %s → 重用(%s 那一趟,rc=0)' % (mod[-9:], fn, tag, m.get('at')), flush=True)
            CACHE[tag] = (d, made, 0)
            return CACHE[tag]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b12_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    R.rmtree(t)
    if r.returncode == 0:
        io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': 0, 'made': made, 'mod': mod, 'fn': fn,
                                                             'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False))
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def probe2(mod, fn, out, tag, mutate=None, more=()):
    ex = [lambda d, t: B09.state_for(d, t), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')] + list(more)
    d, made, rc = run_probe(mod, fn, tag, mutate=mutate, extra=ex)
    return d, made, B09.jl(d, out)


def root_t(d, t):
    return 'ROOT=' + t


def kv(key, val_fn):
    """額外全域:key=val_fn(落檔夾, 樹)。"""
    return lambda d, t: '%s=%s' % (key, val_fn(d, t))


def doc_copy(key, src, old=None, new=None, count=1):
    """文件複本(放在這一趟的落檔夾);old→new 恰好 count 處。"""
    def f(d, t):
        p = os.path.join(d, '_%s_copy.md' % key)
        s = R.rd(src)
        if old is not None:
            assert s.count(old) == count, '破壞造不上去:%s 裡「%s」出現 %d 次' % (os.path.basename(src), old[:40], s.count(old))
            s = s.replace(old, new)
        R.wr(p, s)
        return '%s=%s' % (key, p)
    return f


def uimut(sqls):
    def f(d, t):
        p = os.path.join(d, '_uimut.json')
        io.open(p, 'w', encoding='utf-8').write(json.dumps({'sql': sqls}, ensure_ascii=False))
        return 'UIMUT=' + p
    return f


def docs12(tag, m=None, more=()):
    return probe2(P12M, 'seg_docs', 'b12_docs.json', 'docs_' + tag, m, [root_t] + list(more))


def api12(tag, m=None):
    return probe2(P12M, 'seg_api', 'b12_api.json', 'api_' + tag, m)


def ui12(tag, m=None, more=()):
    return probe2(P12M, 'seg_ui', 'b12_ui.json', 'ui_' + tag, m, list(more))


if __name__ == '__main__' and len(sys.argv) >= 3 and sys.argv[1] == 'base':
    f = {'docs': docs12, 'api': api12, 'ui': ui12}[sys.argv[2]]
    d, made, J = f('base')
    print(d)
    print(json.dumps(J, ensure_ascii=False, indent=1, default=str)[:60000])
