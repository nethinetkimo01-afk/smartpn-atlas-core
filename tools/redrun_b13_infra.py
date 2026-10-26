# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 13 批的跑法共用(落檔夾 b13;同 redrun_b12_infra 的 run_probe / probe2,量表換 redrun_b13_probe)。
用法(只跑基線,看各子項過不過):python tools\\redrun_b13_infra.py base i18n|scan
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
P13M = 'redrun_b13_probe'


def box(tag):
    return os.path.join(R.BOX, 'b13', tag)


def run_probe(mod, fn, tag, mutate=None, extra=()):
    """同 redrun_b12_infra.run_probe,落檔夾換成 b13。"""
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
    t = R.tree('b13_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-8000:], r.stderr[-6000:]))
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


def jfile(key, obj):
    """額外全域:key=<這一趟落檔夾裡的一份 json>(內容 obj)。"""
    def f(d, t):
        p = os.path.join(d, '_%s.json' % key.lower())
        io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False))
        return '%s=%s' % (key, p)
    return f


def i18n13(tag, m=None):
    return probe2(P13M, 'seg_i18n', 'b13_i18n.json', 'i18n_' + tag, m)


def scan13(tag, variant=None, subset=None, m=None):
    more = []
    if variant:
        more.append(jfile('VARIANT', variant))
    if subset:
        more.append(jfile('SUBSET', subset))
    return probe2(P13M, 'seg_scan', 'b02_scan_c948.json', 'scan_' + tag, m, more)


if __name__ == '__main__' and len(sys.argv) >= 3 and sys.argv[1] == 'base':
    f = {'i18n': i18n13, 'scan': scan13}[sys.argv[2]]
    d, made, J = f('base')
    print(d)
    print(json.dumps(J, ensure_ascii=False, indent=1, default=str)[:30000])
