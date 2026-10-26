# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 15 批 · 第 150 條 §5-9-13-3 的瀏覽器量表(經 heavy.py run 4 起)。
照 acc_032_recheck_b03_probe.red975 原樣量(_c975_red.py R1~R9 + /bianche × admin 沙盒站掃描器),
只把掃描器(_c953_whitelist 的 JS_SCAN / walk)換成沙盒複本,每個變體一個落檔夾(b03_red975.json + b03_red975_meta.json):
  base  :原樣
  anc   :① c7class 拿掉【只認直接父層】—— 往祖先找 data-c6="7"
  noc7  :② c7class 拿掉【data-c7 節次在允許清單】那一行
  nobr  :③ c7class 拿掉【不含半形 / 全形括號】那一行
  nolist:④ walk 不帶【第 7 類排除逐條原文】(只拿掉逐條那一格,排除數照留)
①②③ 只影響 R 案(DOM 那幾案),第④條那一格沿用 base 那一趟;④ 只影響掃描器那一格,R 案沿用 base 那一趟。
用法:python tools\\redrun_b15_probe.py <落檔根>
"""
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b03_probe as PB   # noqa: E402  (它會把 ROOT、DC\3_過程\工具 加進 sys.path)

import _c953_whitelist as W               # noqa: E402
import _c975_red as CR                    # noqa: E402

ROOT_OUT = sys.argv[1]
ANC_OLD = "    if (el.getAttribute('data-c6') !== '7') return null;\n    const c7 = el.getAttribute('data-c7');\n"
ANC_NEW = ("    let a = el;\n    while (a && a.getAttribute && a.getAttribute('data-c6') !== '7') a = a.parentElement;   // redrun:認祖先\n"
           "    if (!a || !a.getAttribute) return null;\n    const c7 = a.getAttribute('data-c7');\n")
NOC7_OLD = "    if (!c7 || o.c7allow.indexOf(c7) < 0) return null;\n"
NOBR_OLD = "    if (/[()（）]/.test(raw)) return null;\n"
JS0 = W.JS_SCAN
VARS = {'anc': ('_c953_whitelist.JS_SCAN 複本 c7class:data-c6="7" 改成往祖先找(拿掉只認直接父層)', ANC_OLD, ANC_NEW),
        'noc7': ('_c953_whitelist.JS_SCAN 複本 c7class:拿掉 data-c7 節次在允許清單那一行', NOC7_OLD, ''),
        'nobr': ('_c953_whitelist.JS_SCAN 複本 c7class:拿掉不含括號那一行', NOBR_OLD, '')}


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def save(d, name, obj):
    os.makedirs(d, exist_ok=True)
    io.open(os.path.join(d, name), 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1))


def red(tag, js):
    """_c975_red.main() 原樣跑一次(JS_SCAN 換成 js)→ 落檔 <根>\\<tag>\\b03_red975.json。"""
    d = os.path.join(ROOT_OUT, tag)
    os.makedirs(d, exist_ok=True)
    W.JS_SCAN = js
    CR.SANDBOX = os.path.join(d, '_c975_spec_sandbox.md')
    CR.OUT = os.path.join(d, 'b03_red975.json')
    try:
        print('=== %s:_c975_red.py(R1~R9)===' % tag, flush=True)
        rc = CR.main()
    finally:
        W.JS_SCAN = JS0
    return rc


def d4():
    """/bianche × admin 沙盒站掃描器兩趟:原樣、不帶第 7 類排除逐條原文(nolist)。"""
    root = PB.tree()
    LA, srv = PB.start(5947, root)
    runs = {}
    try:
        PB.wire(W, LA, srv, root)
        orig_build, orig_walk, orig_roles = W.build_muti, W.walk, W.ROLES
        W.ROLES = [(LA.USERS['admin'][0], 'admin')]

        def build_one():
            m = orig_build()
            m['pages'] = [x for x in m['pages'] if x['url'] == '/bianche']
            m['本支要走的頁'] = len(m['pages'])
            return m
        W.build_muti = build_one
        for tag, drop in (('原樣', False), ('nolist', True)):
            def walk(pg, item, role, rule, shots, _drop=drop):
                rec = orig_walk(pg, item, role, rule, shots)
                if _drop:
                    rec.pop('C975 第7類排除', None)     # 只拿掉逐條原文那一格;排除數照留
                return rec
            W.walk = walk
            W.OUT = os.path.join(ROOT_OUT, '_d4_%s.json' % ('orig' if not drop else 'nolist'))
            W.SHOT = os.path.join(ROOT_OUT, '_d4_shots_%s' % ('orig' if not drop else 'nolist'))
            if os.path.isdir(W.SHOT):
                shutil.rmtree(W.SHOT)
            try:
                rc2 = W.main()
            except W.Bad as e:
                rc2 = 'Bad: %s' % e
            d = json.load(io.open(W.OUT, encoding='utf-8')) if os.path.exists(W.OUT) else {}
            rows = (d.get('角色', {}).get('admin', {}) or {}).get('rows') or []
            runs[tag] = {'rc': rc2, '判': [r.get('判') for r in rows], '合計': d.get('合計'),
                         '第7類排除字面 種數': len(d.get('C975 第7類排除字面') or []),
                         '第7類排除字面': [x.get('字面') for x in (d.get('C975 第7類排除字面') or [])]}
            print('%s rc=%s 判=%s 合計第7類排除數 %s 逐條 %s 種' % (tag, rc2, runs[tag]['判'], (runs[tag]['合計'] or {}).get('C975 第7類排除數'),
                                                           runs[tag]['第7類排除字面 種數']), flush=True)
        W.build_muti, W.walk, W.ROLES = orig_build, orig_walk, orig_roles
    finally:
        srv.stop()
    return runs


def main():
    tempfile.tempdir = PB.BOX = os.path.join(ROOT_OUT, '_pb')
    os.makedirs(PB.BOX, exist_ok=True)
    s0 = sha(CR.REAL_SPEC)
    meta = {}
    rc = red('base', JS0)
    meta['base'] = {'造法': '原樣', '造上去': '原樣', '造上去了': True, 'rc': rc}
    for v, (how, old, new) in VARS.items():
        n = JS0.count(old)
        if n != 1:
            meta[v] = {'造法': how, '造上去': '破壞造不上去:JS_SCAN 裡那一段出現 %d 次' % n, '造上去了': False}
            continue
        js = JS0.replace(old, new)
        rcv = red(v, js)
        meta[v] = {'造法': how, '造上去': 'JS_SCAN 複本與原樣不同 %s(%d → %d 字)' % (js != JS0, len(JS0), len(js)), '造上去了': js != JS0, 'rc': rcv}
    runs = d4()
    s1 = sha(CR.REAL_SPEC)
    head = PB.head()
    base_meta = {'head': head, '_c975_red rc': meta['base']['rc'], '10_SPEC sha256 改前': s0, '10_SPEC sha256 收尾': s1,
                 '第④條': {'原樣': runs['原樣'], '拿掉第④條': runs['nolist']}}
    save(os.path.join(ROOT_OUT, 'base'), 'b03_red975_meta.json', base_meta)
    for v in VARS:
        if os.path.exists(os.path.join(ROOT_OUT, v, 'b03_red975.json')):
            save(os.path.join(ROOT_OUT, v), 'b03_red975_meta.json', base_meta)
    nl = os.path.join(ROOT_OUT, 'nolist')
    os.makedirs(nl, exist_ok=True)
    shutil.copyfile(os.path.join(ROOT_OUT, 'base', 'b03_red975.json'), os.path.join(nl, 'b03_red975.json'))
    save(nl, 'b03_red975_meta.json', dict(base_meta, **{'第④條': {'原樣': runs['nolist'], '拿掉第④條': runs['nolist']}}))
    o, d = runs['原樣'], runs['nolist']
    meta['nolist'] = {'造法': '_c953_whitelist.walk 複本:每頁那一筆拿掉「C975 第7類排除」(逐條原文)那一格,排除數照留;/bianche × admin 沙盒站',
                      '造上去': '逐條原文 %d → %d 種;合計第 7 類排除數 %s → %s' % (o['第7類排除字面 種數'], d['第7類排除字面 種數'],
                                                                     (o['合計'] or {}).get('C975 第7類排除數'), (d['合計'] or {}).get('C975 第7類排除數')),
                      '造上去了': d['第7類排除字面 種數'] == 0 and o['第7類排除字面 種數'] > 0}
    save(ROOT_OUT, 'variants.json', meta)

    def onerr(f, p, _):
        os.chmod(p, 0o666)
        f(p)
    shutil.rmtree(PB.BOX, onerror=onerr)
    print('10_SPEC sha256 改前 = 收尾:%s' % (s0 == s1), flush=True)
    return 0 if s0 == s1 else 1


if __name__ == '__main__':
    sys.exit(main())
