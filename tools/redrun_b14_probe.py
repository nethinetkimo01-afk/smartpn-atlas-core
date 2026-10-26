# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 14 批量測工具(瀏覽器那幾段;第 131 / 133 / 134 / 137 條)。

由 tools\\redrun_b14.py(經 heavy.py run 4)另起行程呼叫;一趟一個落檔夾,落檔名照「查 · 已實作退回」第 2 批
(acc_032_recheck_b02 讀的那幾份:b02_scan_c948.json / b02_scan_extra.json / b02_red_c948.json / b02_red_meta.json),
量表本身(C-948 掃描器 `_c948_whitelist.py`、C-948 紅向 `_c948_red.py`)照原樣,只把站、帳號、庫、落檔換成沙盒。

  python tools\\redrun_b14_probe.py <段> <落檔夾> <樹複本> [<變體.json>]
  段:scan  C-948 掃描器四角色全部頁(W.main 原樣)+ /ie-edit、/ie/reviews 整頁可見文字(四角色)+ /models data-c6 三個對照
       red   C-948 紅向(_c948_red.main 原樣;變體可指定只跑哪幾案)
       c6    只做 /models data-c6 三個對照(admin)
  變體.json:{"scanner": [[舊, 新, 次數], ...](掃描器原始碼複本逐處替換,old 要恰好出現那麼多次), "cases": ["R2", ...]}
落檔只記數字、布林、畫面上的字(沙盒站、5140 線上複本);沙盒帳號為 lc_acceptance 在複本裡自建,不碰 5140 本體。
"""
import glob
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import types

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
DC = r'D:\smartpn-datacenter\DC'
TOOLS_DC = os.path.join(DC, '3_過程', '工具')
sys.path.insert(0, TOOLS_DC)
import acc_032_recheck_b02_probe as B2P    # noqa: E402

ORDER = B2P.ORDER
JIM_NOW = B2P.JIM_NOW
LIVE = r'D:\smartpn-station\station.db'
TEXT_PAGES = ['/ie-edit', '/ie/reviews']


def live_sha():
    h = hashlib.sha256()
    with open(LIVE, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()[:16]


def load_scanner(box, variant):
    """C-948 掃描器;variant = [[old, new, count], ...] ⇒ 原始碼複本逐處替換後另存再載入(同 redrun_b13_probe.load_scanner)。"""
    s = io.open(os.path.join(TOOLS_DC, '_c948_whitelist.py'), encoding='utf-8').read()
    made = []
    for old, new, cnt in variant:
        n = s.count(old)
        assert n == cnt, '破壞造不上去:掃描器原始碼裡「%s」出現 %d 次(要 %d 次)' % (old[:60], n, cnt)
        s = s.replace(old, new)
        made.append([old[:160], new[:160]])
    d = os.path.join(box, 'scanner')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, '_c948_whitelist_b14.py')
    io.open(p, 'w', encoding='utf-8').write(s)
    spec = importlib.util.spec_from_file_location('c948_b14_%d' % len(made), p)
    W = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(W)
    return W, made, p


def c6_controls(W, pg, srv, rule):
    pg.goto(srv.base + '/models', wait_until='domcontentloaded', timeout=20000)
    pg.wait_for_timeout(W.WAIT_MS)
    t = '這一段是 data-c6 對照組用的說明句子,長度也夠'
    pg.main_frame.evaluate(B2P.JS_C6, {'t': t, 'k': {'_b02_c6_empty': 0, '_b02_c6_7': 1, '_b02_c6_3': 2}})
    rows, _ = W.scan(pg, rule)
    mine = {}
    for r in rows:
        for k in ('_b02_c6_empty', '_b02_c6_7', '_b02_c6_3'):
            if r['text'] == t + '(' + k + ')':
                mine[k] = {'hit': bool(r.get('hit')), 'white': r.get('white')}
    return mine


def main():
    seg, box, root = sys.argv[1:4]
    var = json.load(io.open(sys.argv[4], encoding='utf-8')) if len(sys.argv) > 4 else {}
    os.makedirs(box, exist_ok=True)
    assert os.path.isfile(os.path.join(root, 'flask_backend', 'app.py')), '樹複本不在:%s' % root
    B2P.BOX = box
    s0 = live_sha()
    W, made, wp = load_scanner(box, var.get('scanner') or [])
    import _c885_page_scan as PS
    LA, srv = B2P.start({'scan': 5961, 'red': 5962, 'c6': 5963}[seg], root)
    meta = {'段': seg, 'tree': root, 'base': srv.base, '掃描器變體': made, '掃描器': wp, '5140 開場': s0}
    try:
        B2P.wire(W, LA, srv)
        rule = W.read_rule()
        if seg == 'scan':
            W.OUT = os.path.join(box, 'b02_scan_c948.json')
            W.SHOT = os.path.join(box, 'b02_shots')
            if os.path.isdir(W.SHOT):
                shutil.rmtree(W.SHOT)
            PS.APP = os.path.join(root, 'flask_backend', 'app.py')
            PS.OUT = os.path.join(box, 'b02_pages.json')
            W.SCAN_JSON = PS.OUT

            def fake_run(*a, **k):
                PS.main()
                return types.SimpleNamespace(returncode=0, stderr=b'', stdout=b'')
            W.subprocess = types.SimpleNamespace(run=fake_run)
            rc = W.main()
            meta['掃描器 rc'] = rc
            print('掃描器 rc=%s(1 = 有不合頁,不是量表錯)' % rc, flush=True)
        from playwright.sync_api import sync_playwright
        extra = {'整頁文字': {}, 'c6對照': None}
        with sync_playwright() as p:
            br = p.chromium.launch()
            if seg == 'scan':
                for role in ORDER:
                    ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                    pg = ctx.new_page()
                    st = W.login(pg, role)
                    extra['整頁文字'][role] = {'登入碼': st, 'pages': {}}
                    for u in TEXT_PAGES:
                        try:
                            pg.goto(srv.base + u, wait_until='domcontentloaded', timeout=20000)
                            pg.wait_for_timeout(W.WAIT_MS)
                            txt = '\n'.join(f.evaluate(B2P.JS_TEXT) or '' for f in pg.frames)
                        except Exception as e:     # noqa: BLE001
                            txt = None
                            extra['整頁文字'][role]['pages'][u + ' ✗'] = '%s: %s' % (type(e).__name__, str(e)[:160])
                        extra['整頁文字'][role]['pages'][u] = {'到站': pg.url.replace(srv.base, ''), 'text': txt}
                    if role == 'admin':
                        extra['c6對照'] = c6_controls(W, pg, srv, rule)
                    ctx.close()
            elif seg == 'c6':
                ctx = br.new_context(viewport={'width': 1440, 'height': 900})
                pg = ctx.new_page()
                meta['登入碼'] = W.login(pg, 'admin')
                extra['c6對照'] = c6_controls(W, pg, srv, rule)
                ctx.close()
            br.close()
        if seg in ('scan', 'c6'):
            io.open(os.path.join(box, 'b02_scan_extra.json'), 'w', encoding='utf-8').write(json.dumps(extra, ensure_ascii=False, indent=1))
            print('c6 對照 %s' % extra['c6對照'], flush=True)
        if seg == 'red':
            import _c948_red as R8
            R8.W = W                                  # 紅向用的掃描器 = 這一趟載入的那一支(變體或原樣)
            if var.get('cases'):
                R8.CASES = [c for c in R8.CASES if c[0][:2] in var['cases']]
                assert R8.CASES, '變體指定的案一個都對不上'
            before = {c[1]: hashlib.sha256(open(os.path.join(root, c[1]), 'rb').read()).hexdigest() for c in R8.CASES}
            R8.PROD = root
            R8.BASE = srv.base
            R8.ORIG, got = B2P.orig_dir('b02_c948_orig', 'C948_ORIG')
            R8.FIXED = os.path.join(box, 'b02_c948_fixed')
            if os.path.isdir(R8.FIXED):
                shutil.rmtree(R8.FIXED)
            R8.OUT = os.path.join(box, 'b02_red_c948.json')
            if os.path.exists(R8.OUT):
                os.remove(R8.OUT)
            try:
                rc = R8.main()
            except R8.Bad as e:
                rc = 'Bad: %s' % e
            print('c948 紅向 rc=%s' % rc, flush=True)
            meta['c948'] = {'rc': rc, 'orig': got, 'out': R8.OUT, '案': [c[0] for c in R8.CASES]}
            meta['樹複本收尾 sha256 與改前相同'] = {f: hashlib.sha256(open(os.path.join(root, f), 'rb').read()).hexdigest() == h
                                        for f, h in before.items()}
            io.open(os.path.join(box, 'b02_red_meta.json'), 'w', encoding='utf-8').write(json.dumps(meta, ensure_ascii=False, indent=1, default=str))
    finally:
        srv.stop()
    meta['5140 收尾'] = live_sha()
    io.open(os.path.join(box, 'b14_probe_meta_%s.json' % seg), 'w', encoding='utf-8').write(json.dumps(meta, ensure_ascii=False, indent=1, default=str))
    print('5140 開場 %s / 收尾 %s' % (s0, meta['5140 收尾']), flush=True)
    return 0 if s0 == meta['5140 收尾'] else 9


if __name__ == '__main__':
    sys.exit(main())
