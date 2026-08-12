# -*- coding: utf-8 -*-
r"""U22／U23／件 4 的斷言與紅向實證。

  V1  `ie_list.html`：viewer 看不到「產能導出」鈕（F-013②：❌ 是**看不到**，不是點了被擋）
  V2  `/api/ie/cell/save`：**權限檢查排在存在性檢查之前**（中樞 2026-08-12 裁）
       —— `read_only` 打**不存在**的 id 也要 **403**（不是 404），否則 404/403 差異＝存在性探測器
  V3  `/api/bianche/export`：`_require_manager`

★每項都配對照組：V1 manager 必須看得到；V2 打存在的 id 也要 403；V3 manager 不是 403。
"""
import json
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from test_fix0812_four import Server, Cli, APP, nl, rd, wr  # noqa: E402
from test_fix0812_guards import seed, PW_  # noqa: E402

LIST_HTML = os.path.join(ROOT, 'ie_list.html')
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('\n        └─ %s' % d) if d else ''))
    return bool(ok)


def cli(base, u):
    c = Cli(base)
    st, _ = c.login(u, PW_)
    return c, st


def _post(c, path, body):
    import urllib.request
    return c._do(urllib.request.Request(c.base + path, data=json.dumps(body).encode(),
                                        headers={'Content-Type': 'application/json'}, method='POST'))


def _get(c, path):
    import urllib.request
    return c._do(urllib.request.Request(c.base + path, method='GET'))


def probe_api(base, tag):
    ro, s1 = cli(base, 'g8ro')
    mg, s2 = cli(base, 'g8mgr')
    o = {}
    o['V2_missing'] = _post(ro, '/api/ie/cell/save', {'cell_id': 999999})[0]
    o['V2_exist'] = _post(ro, '/api/ie/cell/save', {'cell_id': 1})[0]
    o['V3_ro'] = _get(ro, '/api/bianche/export?month=2026-06')[0]
    o['V3_mg'] = _get(mg, '/api/bianche/export?month=2026-06')[0]
    d = ('[%s] 前提 login ro=%s mgr=%s ｜ cell/save 不存在id→%s、存在id→%s（皆應 403）'
         ' ｜ bianche/export ro=%s（應 403）mgr=%s（應非 403）'
         % (tag, s1, s2, o['V2_missing'], o['V2_exist'], o['V3_ro'], o['V3_mg']))
    return (s1 == 200 and s2 == 200), o, d


def probe_ui(base, tag):
    from playwright.sync_api import sync_playwright
    out = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            for who, key in (('g8ro', 'viewer'), ('g8mgr', 'manager')):
                c = br.new_context(viewport={'width': 1400, 'height': 900})
                pg = c.new_page()
                pg.goto(base + '/login', wait_until='domcontentloaded')
                pg.locator('#username').click(); pg.keyboard.type(who)
                pg.locator('#password').click(); pg.keyboard.type(PW_)
                pg.locator('#btnLogin').click(); pg.wait_for_timeout(1200)
                pg.goto(base + '/ie-list', wait_until='networkidle'); pg.wait_for_timeout(900)
                out[key] = pg.evaluate(
                    "() => { const b=document.getElementById('btn-export');"
                    " return b ? (getComputedStyle(b).display !== 'none' ? 1 : 0) : 0; }")
                c.close()
        finally:
            br.close()
    d = '[%s] 「產能導出」鈕可見數：viewer=%s（應 0）／manager=%s（應 1）' % (tag, out.get('viewer'), out.get('manager'))
    return (out.get('viewer') == 0), (out.get('manager') == 1), d


MUT = {
    'V1': (LIST_HTML,
           "  const ex=$('btn-export'); if(ex) ex.style.display = CAN_EDIT()? '':'none';\n", ''),
    'V2': (APP, '    err = _require_ie_editor()\n    if err: return err\n'
                '    hid = db.get_header_id_by_process(cell_id)\n',
                '    hid = db.get_header_id_by_process(cell_id)\n'),
    'V3': (APP, '    #   違反 B-2 格 27「Excel 匯出 viewer ❌」。\n'
                '    err = _require_manager()\n    if err: return err\n',
                '    #   違反 B-2 格 27「Excel 匯出 viewer ❌」。\n'),
}


def mutate(k):
    p, new, old = MUT[k]
    o = rd(p)
    new, old = nl(new, o), nl(old, o)
    n = o.count(new)
    if n != 1:
        raise RuntimeError('突變錨點命中 %d 次（%s），必須唯一' % (n, k))
    wr(p, o.replace(new, old, 1))
    return o, p


def main():
    dbp = os.path.join(tempfile.gettempdir(), 'fix0812d_%d.db' % os.getpid())
    print('=' * 96)
    print('U22 導出鈕 ／ U23 403-before-404 ／ bianche 匯出閘：綠向 + 紅向')
    print('=' * 96)
    info, log = seed(dbp)
    ck('P-0 前提：隔離庫 ＋ 四角色', bool(info), json.dumps(info, ensure_ascii=False) if info else log[:200])
    if not info:
        return 2
    srv = Server(dbp)
    try:
        print('\n── 綠向 ──')
        ck('P-1 server 起得來', srv.start(), srv.base)
        pre, o, d = probe_api(srv.base, '綠')
        ck('API 前提：兩角色都登得進去', pre, d)
        ck('V2-a  read_only 打**不存在**的 cell_id → 403（不是 404）', o['V2_missing'] == 403)
        ck('V2-b  對照：read_only 打**存在**的 cell_id → 也是 403（兩者不可分辨）',
           o['V2_exist'] == 403 and o['V2_missing'] == o['V2_exist'])
        ck('V3-a  read_only 打 /api/bianche/export → 403', o['V3_ro'] == 403)
        ck('V3-b  對照組 manager → 不是 403', o['V3_mg'] != 403)
        a, b, d = probe_ui(srv.base, '綠')
        ck('V1-a  viewer 看不到「產能導出」鈕（節點可見數 = 0）', a, d)
        ck('V1-b  對照組 manager 看得到（= 1）', b)
        srv.stop()

        print('\n── 紅向 ──')
        o1, p1 = mutate('V1')
        try:
            a2, b2, d2 = probe_ui(srv.base if False else _restart(dbp), '紅V1')
            ck('R-V1  抽掉鈕的角色收斂 → 「viewer 看不到」必須轉紅', not a2, d2)
            ck('R-V1  對照 manager 仍看得到', b2)
        finally:
            wr(p1, o1)
        for k, label, key in (('V2', 'cell/save 的前置角色閘', 'V2_missing'),
                              ('V3', 'bianche/export 的閘', 'V3_ro')):
            o1, p1 = mutate(k)
            try:
                s2 = Server(dbp)
                ck('R-%s 前提：server 起得來' % k, s2.start())
                _pre, o2, d2 = probe_api(s2.base, '紅' + k)
                ck('R-%s  抽掉 %s → 該條必須轉紅' % (k, label), o2[key] != 403, d2)
                s2.stop()
            finally:
                wr(p1, o1)

        print('\n── 還原後複驗 ──')
        s3 = Server(dbp)
        ck('P-2 還原後 server 起得來', s3.start())
        _pre, o3, d3 = probe_api(s3.base, '還原')
        ck('還原後 V2／V3 皆回綠',
           o3['V2_missing'] == 403 and o3['V2_exist'] == 403 and o3['V3_ro'] == 403 and o3['V3_mg'] != 403, d3)
        a4, b4, d4 = probe_ui(s3.base, '還原')
        ck('還原後 V1 回綠', a4 and b4, d4)
        s3.stop()
    finally:
        srv.stop()
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(dbp + s)
            except OSError:
                pass
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 96)
    print('%d 綠 / %d 紅  （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 96)
    return 0 if r == 0 else 1


_SRV = []


def _restart(dbp):
    s = Server(dbp)
    s.start()
    _SRV.append(s)
    return s.base


if __name__ == '__main__':
    sys.exit(main())
