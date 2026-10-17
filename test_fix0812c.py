# -*- coding: utf-8 -*-
r"""件 2（匯出閘）＋ 件 3（前端 type G／EMMA）的斷言與紅向實證。

  E  匯出閘（B-2 格 27「Excel 匯出 viewer ❌」，Jim 2026-08-10 裁定）
       E1 `/api/ie/export/<id>`  → `_require_manager`
       E2 `/api/ds04/export`     → `_require_manager`
  G  前端 `CUTTING_ZONE_TYPE` 對齊後端（F-131 清 type G ＋ F-132 EMMA C→B）
       G1 前後端 `CUTTING_ZONE_TYPE` **逐鍵相同**
       G2 EMMA 的 post 欄群由 **0 組變 5 組**
       G3 前端 type G／同材共裁 殘留 **0**

★E 與 G 都配對照組：
   E：`read_only`→403、`manager`→**不是** 403（不是把所有人擋掉）
   G2：EMMA 變 5 組的同時，**ATOM／Laser 必須仍是 0 組**（證明改的是 EMMA 那一格，
       不是把整個 type 表改鬆）
"""
import json
import os
import re
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from test_fix0812_four import RF, tagless, rf_red, rf_dump, Server, Cli, APP, nl, rd, wr  # noqa: E402
from test_fix0812_guards import seed, PW_  # noqa: E402

CELL = os.path.join(ROOT, 'ie_cell_detail.html')
DB = os.path.join(ROOT, 'flask_backend', 'database.py')
R = []
VERDICTS = []   # 紅向框架


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name, ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def cli(base, user):
    c = Cli(base)
    st, _ = c.login(user, PW_)
    return c, st


def _get(c, path):
    import urllib.request
    return c._do(urllib.request.Request(c.base + path, method='GET'))


# ── 件 2 ──────────────────────────────────────────────────────────────────────
def probe_E(base, hid, tag):
    ro, s1 = cli(base, 'g8ro')
    mg, s2 = cli(base, 'g8mgr')
    pre = (s1 == 200 and s2 == 200)
    out = {}
    for k, p in (('E1', '/api/ie/export/%d' % hid), ('E2', '/api/ds04/export')):
        out[k + '_ro'] = _get(ro, p)[0]
        out[k + '_mg'] = _get(mg, p)[0]
    d = ('[%s] 前提 login(ro)=%s login(mgr)=%s ｜ ' % (tag, s1, s2) +
         ' ｜ '.join('%s ro=%s mgr=%s' % (k, out[k + '_ro'], out[k + '_mg']) for k in ('E1', 'E2')))
    return pre, out, d


# ── 件 3 ──────────────────────────────────────────────────────────────────────
def front_zone_type():
    m = re.search(r'const CUTTING_ZONE_TYPE = \{(.*?)\};', rd(CELL), re.S)
    if not m:
        return None
    return dict(re.findall(r"'([^']+)'\s*:\s*'([^']+)'", m.group(1)))


def back_zone_type():
    m = re.search(r'CUTTING_ZONE_TYPE = \{(.*?)\}', rd(DB), re.S)
    if not m:
        return None
    return dict(re.findall(r"'([^']+)'\s*:\s*'([^']+)'", m.group(1)))


def front_post_of(t):
    """前端 postFieldsOf(type) 的組數（不執行 JS，直接讀它的規則）。"""
    src = rd(CELL)
    m = re.search(r'function postFieldsOf\(type\)\s*\{(.*?)\n\}', src, re.S)
    if not m:
        return None
    body = m.group(1)
    pa = re.search(r'const POST_ALL\s*=\s*\[(.*?)\]', src, re.S)
    n_all = len(re.findall(r"'[^']+'", pa.group(1))) if pa else 0
    if re.search(r"type === '%s'\) return POST_ALL;" % t, body):
        return n_all
    mm = re.search(r"type === '%s'\) return POST_ALL\.slice\(0,\s*(\d+)\)" % t, body)
    if mm:
        return int(mm.group(1))
    mm = re.search(r"type === '%s'\) return \[([^\]]*)\]" % t, body)
    if mm:
        return len(re.findall(r"'[^']+'", mm.group(1)))
    return 0


def zone_post_groups(zone):
    zt = front_zone_type() or {}
    return front_post_of(zt.get(zone, 'A'))


def probe_G(tag):
    f, b = front_zone_type(), back_zone_type()
    pre = bool(f) and bool(b) and len(f) >= 5 and len(b) >= 5
    same = (f == b)
    diff = [] if same else sorted(
        set(f or {}) | set(b or {}),
        key=lambda k: k)
    diffs = [] if same else ['%s: 前=%s 後=%s' % (k, (f or {}).get(k, '（無）'), (b or {}).get(k, '（無）'))
                             for k in diff if (f or {}).get(k) != (b or {}).get(k)]
    emma = zone_post_groups('EMMA')
    atom = zone_post_groups('ATOM')
    laser = zone_post_groups('Laser')
    src = rd(CELL)
    residue = []
    for pat in (r"'同材共裁'\s*:", r"type === 'G'", r'gCells', r'recalcGongcai', r'cutting-\w+-g\['):
        for i, l in enumerate(src.split('\n')):
            s = l.strip()
            if s.startswith('//') or s.startswith('*'):
                continue
            if re.search(pat, l):
                residue.append('L%d %s' % (i + 1, s[:60]))
    d = ('[%s] 前端 %d 鍵／後端 %d 鍵，逐鍵相同=%s%s ｜ EMMA post=%s 組（應 5）'
         '／ATOM=%s、Laser=%s（對照組，應 0）｜ type G 殘留=%s'
         % (tag, len(f or {}), len(b or {}), same,
            ('；差異：' + '、'.join(diffs)) if diffs else '',
            emma, atom, laser, residue or '無'))
    return pre, same, (emma == 5 and atom == 0 and laser == 0), (not residue), d


# ── 突變 ──────────────────────────────────────────────────────────────────────
MUT = {
    'E1': (APP,
           '    #     → 若日後要讓矩陣帳號可導出，改掛 capacity 那一式即可，**列為待裁，不自行決定**。\n'
           '    err = _require_manager()\n    if err: return err\n',
           '    #     → 若日後要讓矩陣帳號可導出，改掛 capacity 那一式即可，**列為待裁，不自行決定**。\n'),
    'E2': (APP,
           '    #   read_only／viewer 可把整份排程訂單匯出帶走，違反 B-2 格 27。\n'
           '    err = _require_manager()\n    if err: return err\n',
           '    #   read_only／viewer 可把整份排程訂單匯出帶走，違反 B-2 格 27。\n'),
    'G_EMMA': (CELL, "'EMMA':'B'", "'EMMA':'C'"),
    'G_TYPEG': (CELL, "'轉印':'E'};", "'轉印':'E','同材共裁':'G'};"),
}


def mutate(key):
    """紅向框架機制層:錨點恰好一處、換了要變,否則 RF.RedInvalid。"""
    p, new, old = MUT[key]
    orig = rd(p)
    new, old = nl(new, orig), nl(old, orig)
    wr(p, RF.replace_once(orig, new, old))
    return orig, p


def main():
    green_only = '--green' in sys.argv
    dbp = os.path.join(tempfile.gettempdir(), 'fix0812c_%d.db' % os.getpid())
    print('=' * 100)
    print('件 2 匯出閘 ＋ 件 3 前端 type G／EMMA：綠向 + 紅向')
    print('=' * 100)
    info, log = seed(dbp)
    ck('P-0 前提：隔離庫 ＋ 四角色 ＋ Model', bool(info),
       json.dumps(info, ensure_ascii=False) if info else log.strip()[:250])
    if not info:
        return 2
    hid = info['header_id']

    srv = Server(dbp)
    try:
        print('\n── 綠向 ──────────────────────────────────────────────────────')
        ck('P-1 前提：隔離 serve.py 起得來', srv.start(), srv.base)
        pre, out, d = probe_E(srv.base, hid, '綠')
        BASE = [('E1_ro', out['E1_ro'] == 403, out['E1_ro']), ('E2_ro', out['E2_ro'] == 403, out['E2_ro'])]
        ck('E 前提：兩角色都登得進去', pre, d)
        ck('E1  read_only 打 /api/ie/export/<id> → 403', out['E1_ro'] == 403)
        ck('E1  對照組 manager → 不是 403', out['E1_mg'] != 403)
        ck('E2  read_only 打 /api/ds04/export → 403', out['E2_ro'] == 403)
        ck('E2  對照組 manager → 不是 403', out['E2_mg'] != 403)

        pre, same, post_ok, no_res, d = probe_G('綠')
        BASE += [('G1', same, tagless(d)), ('G2', post_ok, tagless(d)), ('G3', no_res, tagless(d))]
        base_obs = RF.observations(BASE)   # 紅向框架:正向觀測值
        ck('G 前提：前後端兩份 CUTTING_ZONE_TYPE 都解析得到', pre, d)
        ck('G1  前後端 CUTTING_ZONE_TYPE **逐鍵相同**', same)
        ck('G2  EMMA post ＝ 5 組；對照 ATOM／Laser 仍 0 組', post_ok)
        ck('G3  前端 type G／同材共裁 殘留 0（註解除外）', no_res)
        srv.stop()
        if green_only:
            return report()

        print('\n── 紅向 ──────────────────────────────────────────────────────')
        # ★AF 修(2026-10-17):R-E1【作廢待裁】,不跑、不計入 ——
        #   它要拿掉的那道閘(`/api/ie/export/<id>` 的 `_require_manager()`)在產品碼已不存在:
        #   commit ae923c1(C-1339,2026-10-09)把它換成 `_auth_user()` + `_unit_allowed('export', True)`;
        #   規格明文取代:DC\1_規格\M1_IE\權限總表.md L46(第 35 列「匯出 Excel(IE 匯出)」viewer 可、留記錄,
        #   Jim 2026-10-07 裁)與 L66(放寬只做 IE 匯出兩支)。正向的 E1「read_only → 403」同樣落後於合約(待裁)。
        print('  [作廢待裁] R-E1 抽掉 /api/ie/export/<id> 的閘:保護已不在(ae923c1;權限總表.md L46、L66),不計入')
        for key, label, idx in (('E2', '/api/ds04/export', 'E2'),):
            def run_e(key=key, idx=idx):
                s2 = Server(dbp)
                try:
                    ck('R-%s 前提：server 起得來' % key, s2.start())
                    _pre, out2, d2 = probe_E(s2.base, hid, '紅' + key)
                    print('        └─ %s' % d2)
                    # ★AF 修:原對照「E1 仍 403」已不成立(E1 依權限總表 L46 對 viewer 放行),改用 manager 那一格當對照
                    ck('R-%s  對照：manager 打同一支仍不是 403、伺服器活著（證是閘鬆了，不是整台壞）' % key,
                       isinstance(out2[idx + '_mg'], int) and out2[idx + '_mg'] != 403 and out2[idx + '_mg'] < 500)
                    return [(k + '_ro', out2[k + '_ro'] == 403, out2[k + '_ro']) for k in ('E1', 'E2')]
                finally:
                    s2.stop()
            rf_red('R-%s 抽掉 %s 的閘' % (key, label), idx + '_ro', base_obs, lambda key=key: mutate(key), run_e, ck, VERDICTS)

        def run_g():
            _pre, same2, post2, nores2, d2 = probe_G('紅')
            print('        └─ %s' % d2)
            return [('G1', same2, tagless(d2)), ('G2', post2, tagless(d2)), ('G3', nores2, tagless(d2))]
        rf_red('R-G_EMMA EMMA 改回 C', ['G1', 'G2'], base_obs, lambda: mutate('G_EMMA'), run_g, ck, VERDICTS)
        rf_red('R-G_TYPEG 把 同材共裁:G 加回去', ['G1', 'G3'], base_obs, lambda: mutate('G_TYPEG'), run_g, ck, VERDICTS)

        print('\n── 還原後複驗 ────────────────────────────────────────────────')
        s3 = Server(dbp)
        ck('P-2 前提：還原後 server 起得來', s3.start())
        _pre, out3, d3 = probe_E(s3.base, hid, '還原')
        ck('E 還原後  兩支 read_only 皆 403、manager 皆非 403',
           out3['E1_ro'] == 403 and out3['E2_ro'] == 403 and out3['E1_mg'] != 403 and out3['E2_mg'] != 403, d3)
        _pre, same4, post4, nores4, d4 = probe_G('還原')
        ck('G 還原後  逐鍵相同 ＋ EMMA 5 組 ＋ type G 殘留 0', same4 and post4 and nores4, d4)
        s3.stop()
    finally:
        srv.stop()
        for s in ('', '-shm', '-wal'):
            try:
                os.remove(dbp + s)
            except OSError:
                pass
    return report()


def report():
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 100)
    if VERDICTS:
        print('紅向框架:' + RF.summary(VERDICTS))
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 100)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    _rc = main()
    rf_dump(os.environ.get('RF_REPORT'), VERDICTS)
    sys.exit(_rc)
