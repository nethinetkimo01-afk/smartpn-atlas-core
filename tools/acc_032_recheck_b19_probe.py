# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 19 批(第 271~285 條)量測工具。沿用第 13 批的沙盒站 / 重灌樣本(model 98 / stage 88)。

本批:修正單_20261004(Excel 四頁籤公式)/ 20261005_更新鍵 / 20261005_鎖定 / 20261007_129取包 / 中樞裁示_20261014 §五 C1 /
      中樞裁示_20261012_0850 條 1 / 20261007_機器名稱 §一~§三 / 20261007_預設版本與資料清理 / 20261008_總表頁簽與總結欄位 五條。
分段(每段一份落檔 `b19_<段>.json`,在 BOX):
  calc 271:Excel 本身重算的結果(`b19_xlcalc.ps1` 對【複本】跑 CalculateFull,EOLR 60 / 120 各一份)× 沙盒站 GET /api/model/98/ie
       逐分區逐列逐格比;先比輸入(樣本的輸入 = Excel 那一列的輸入才比輸出)
  base 不開站:5140 庫 sha / 行程起始(開場);02_OUT / 交接說明 現撈;275 ③④⑤⑥;276 包 A2 manifest 逐檔 sha;280 ④⑤⑥;274 字面
  api  沙盒站 API:277~279 (b)(c)(d)(e)(f);281~285 (k)(l)(m)(n);273 第 2b 條
  ui   (類 4)沙盒站真瀏覽器:273 第 1 / 7 / 8 條;277~279 (a)(a2);281~285 (a)(b)(c)(d)(h)(i)(m);271 ⑪;280 ①②③
  end  5140 庫 sha / 行程起始(收尾)
不截圖;落檔只記數字、布林、我自己建的名字與值。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/acc_032_recheck_b19_probe.py <calc|base|api|ui|end>
"""
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402
import acc_032_recheck_b18_probe as P18    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B19唯讀', 'read_only')
LIVE = P13.LIVE
XLSX = os.path.join(DC, '1_規格', 'IE規格書_Jim版.xlsx')
SEG_OF_SHEET = {'2': 'cutting', '3': 'stitching', '4': 'assembly', '5': 'stf'}
fp5140 = P18.fp5140


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


# ══ calc · 271 ═══════════════════════════════════════════════════════════════
def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _eq(a, b):
    fa, fb = _num(a), _num(b)
    if fa is not None and fb is not None:
        return abs(fa - fb) <= 1e-9 * max(1.0, abs(fa), abs(fb))
    return (a in (None, '') and b in (None, '')) or str(a) == str(b)


def xl_blocks(cells):
    """Excel 一頁 → [{zone, hdr:{col:名}, rows:[{col:(值,公式,文字)}], tot:{col:值}|None}];分區起點 = A 欄「■ 分區:」那一列,
    欄名列 = 起點 +2,資料列到「分區合計」(沒有合計列的分區到下一個起點或頁尾)。"""
    grid = {}
    for c in cells:
        grid.setdefault(int(c['r']), {})[int(c['c'])] = (c['v'], c['f'], c['t'])
    starts = [r for r in sorted(grid) if str(grid[r].get(1, ('',))[0]).startswith('■ 分區:')]
    last = max(grid)
    out = []
    for i, s in enumerate(starts):
        end = (starts[i + 1] - 1) if i + 1 < len(starts) else last
        zone = str(grid[s][1][0]).split(':', 1)[1].strip()
        hdr = {c: re.sub(r'[\r\n]+', '', str(v[0])).strip() for c, v in grid.get(s + 2, {}).items()}
        rows, tot = [], None
        for r in range(s + 3, end + 1):
            g = grid.get(r, {})
            if any(str(v[0]) == '分區合計' for v in g.values()) or (
                    1 not in g and g and all(str(v[1]).startswith('=SUM(') for v in g.values())):
                # 其它直工 的合計列沒有「分區合計」字樣,只有 =SUM(…)(裁斷 C78 / STF C39)
                tot = {c: v[0] for c, v in g.items()}
                break
            if g:
                rows.append({c: v for c, v in g.items()})
        out.append({'zone': zone, 'hdr': hdr, 'rows': rows, 'tot': tot, 'start_row': s})
    return out


def feed(srv, mid, XS):
    """271「逐分區拿 Excel 那一列的輸入值餵系統」:editor 走 POST /api/model/<id>/ie_rows(畫面【儲存】那一支),
    每一段一次;Excel 空白的輸入格送 None(清掉樣本原值),後製每組送 {op_id, std, act}。回每次的 status / ok / saved。"""
    mgr = Client(srv, 'manager')
    ed = one(srv.db, "SELECT id FROM sys_users WHERE username='editor'")
    res = {'分派': mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]}
    e = Client(srv, 'editor')
    for eolr in (60, 120):
        xl = json.load(io.open(os.path.join(BOX, 'b19_xlcalc_%d.json' % eolr), encoding='utf-8'))
        for sh, seg in SEG_OF_SHEET.items():
            st, j = e.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, eolr, seg))
            sz = {z['zone']: z for z in j['zones']}
            rows = []
            for b in xl_blocks(xl[sh]):
                z = sz.get(b['zone'])
                if z is None:
                    continue
                lab = {p['label']: p for p in (z.get('post_fields') or [])}
                for xr in b['rows']:
                    row = {'eolr': eolr, 'segment': seg, 'zone': b['zone']}
                    pv = {}
                    for c, name in b['hdr'].items():
                        v, f, t = xr.get(c, (None, '', ''))
                        if str(f).startswith('='):
                            continue
                        if '_' in name and name.rsplit('_', 1)[1] in XS.POST_SUFFIX:
                            lb, suf = name.rsplit('_', 1)
                            if lb in lab:
                                d = pv.setdefault(lb, {'op_id': lab[lb]['op_id'], 'std': None, 'act': None})
                                d[{'標準時間': 'std', '實際人數': 'act'}.get(suf, 'x')] = v
                            continue
                        k = XS.COLMAP.get(name)
                        if k and k != 'machine_type':
                            row[k] = v
                    for lb in lab:
                        pv.setdefault(lb, {'op_id': lab[lb]['op_id'], 'std': None, 'act': None})
                    if pv:
                        row['post_values'] = [{k2: v2 for k2, v2 in d.items() if k2 != 'x'} for d in pv.values()]
                    srow = [x for x in z['rows'] if x.get('seq') == row.get('seq')]
                    if srow:
                        row['base_row_version'] = srow[0].get('row_version')
                    rows.append(row)
            st, j = e.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': eolr, 'segment': seg, 'rows': rows})
            res['EOLR %d %s' % (eolr, seg)] = {'status': st, 'ok': j.get('ok'), 'saved': j.get('saved'),
                                                'error': j.get('error'), '送出列數': len(rows)}
    return res


def seg_calc(fed=False):
    P13.seg_banner(1, 1, 'calc' + ('_fed' if fed else ''))
    sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
    import ie_excel_source as XS    # 只借 COLMAP / POST_SUFFIX(欄名 → 鍵的對照),不呼叫解析
    stt = P13.state()
    out = {'5140 開場': fp5140(), 'xlsx sha16': fsha(XLSX)[:16], '比對': {}}
    srv = Srv(stt['root'], 6031, 'b19calc', src=stt['seed_db'])
    try:
        mid = stt['nm'][0]
        if fed:
            out['餵入'] = feed(srv, mid, XS)
        mgr = Client(srv, 'manager')
        for eolr in (60, 120):
            xl = json.load(io.open(os.path.join(BOX, 'b19_xlcalc_%d.json' % eolr), encoding='utf-8'))
            res = {}
            for sh, seg in SEG_OF_SHEET.items():
                st, j = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s' % (mid, eolr, seg))
                assert st == 200 and j.get('ok'), (seg, eolr, st)
                sz = {z['zone']: z for z in j['zones']}
                for b in xl_blocks(xl[sh]):
                    key = '%s/%s' % (seg, b['zone'])
                    z = sz.get(b['zone'])
                    r = {'Excel 列數': len(b['rows']), '系統有這個分區': z is not None}
                    if z is None:
                        res[key] = r
                        continue
                    srows = {int(x['seq']): x for x in z['rows'] if x.get('seq') is not None}
                    lab2key = {p['label']: p['key'] for p in (z.get('post_fields') or [])}
                    r['系統列數'] = len(srows)
                    in_bad, out_bad, out_ok, out_cells = [], [], 0, []
                    for xr in b['rows']:
                        seqv = xr.get(min(b['hdr']), (None,))[0]
                        seq = int(_num(seqv)) if _num(seqv) is not None else None
                        sr = srows.get(seq)
                        for c, name in b['hdr'].items():
                            v, f, t = xr.get(c, (None, '', ''))
                            if name == '序號':
                                continue
                            if '_' in name and name.rsplit('_', 1)[1] in XS.POST_SUFFIX:
                                lab, suf = name.rsplit('_', 1)
                                k = '%s_%s' % (lab2key.get(lab, '?' + lab), {'std': 'std', 'theory': 'ops', 'actual': 'act'}[XS.POST_SUFFIX[suf]])
                            else:
                                k = XS.COLMAP.get(name, '?' + name)
                            if sr is None:
                                (out_bad if str(f).startswith('=') else in_bad).append({'seq': seq, '欄': name, 'Excel': t, '系統': '沒有這一列'})
                                continue
                            if str(f).startswith('='):
                                sv = sr.get(k + '_calc') if sr.get(k + '_calc') is not None else sr.get(k)
                                exp = None if t == '—' else v
                                cell = {'seq': seq, '欄': name, '鍵': k, 'Excel': exp, 'Excel 文字': t, '系統': sv,
                                        '系統 存值': sr.get(k), '系統 _calc': sr.get(k + '_calc')}
                                out_cells.append(cell)
                                if _eq(exp, sv):
                                    out_ok += 1
                                else:
                                    out_bad.append(cell)
                            else:
                                sv = sr.get(k)
                                if k == 'machine_type':
                                    continue    # 機台名稱是下拉(另驗),不算輸入格
                                if not _eq(v, sv):
                                    in_bad.append({'seq': seq, '欄': name, '鍵': k, 'Excel': v, '系統': sv})
                    r['輸入不同'] = in_bad
                    r['輸出相同格數'] = out_ok
                    r['輸出不同'] = out_bad
                    if b['tot'] is not None:
                        tot = b['tot']
                        exp = {'標時': None, '理論': None, '實際': 0.0}
                        for c, name in b['hdr'].items():
                            tv = _num(tot.get(c))
                            if name == '標準時間(秒/雙)':
                                exp['標時'] = tv
                            elif name == '理論人數':
                                exp['理論'] = tv
                            elif name == '實際人數' or name.endswith('_實際人數'):
                                exp['實際'] += (tv or 0.0)
                        got = {'標時': z.get('zone_ie_sec'), '理論': z.get('zone_theory'), '實際': z.get('zone_actual')}
                        r['分區合計 Excel'] = exp
                        r['分區合計 系統'] = got
                        r['分區合計 不同'] = [k for k in exp if exp[k] is not None and not _eq(exp[k], got[k])]
                    res[key] = r
                sysonly = [zn for zn in sz if zn not in {b['zone'] for b in xl_blocks(xl[sh])}]
                res['%s 系統有、Excel 沒有的分區' % seg] = sysonly
            out['比對']['EOLR %d' % eolr] = res
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b19_calc_fed.json' if fed else 'b19_calc.json', out)
    return 0


# ══ base · 不開站 ═════════════════════════════════════════════════════════════
PACK_A2 = os.path.join(DC, '5_產出', '更新包', '129上線_複製這個_20261019_包A2', '安裝包_20261019_2f8c39c_包A最小包')


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def blob_id(p):
    b = open(p, 'rb').read()
    return hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()


def seg_base():
    P13.seg_banner(1, 1, 'base')
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', 'ac58814', 'HEAD', '--', '.', ':!tools')
    out['產品碼 ac58814(第 18 批量的那一版)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
    # ── 272 ① 開發站埠寫在 02_OUT 與 IE交接說明 ──
    o2 = os.path.join(DC, '2_指令', '02_OUT.md')
    hx = os.path.join(DC, '1_規格', 'IE交接說明.md')
    out['272 ①'] = {'02_OUT 含 5150 的行數': sum('5150' in l for l in rd(o2).splitlines()),
                    'IE交接說明 含 5150 的行數': sum('5150' in l for l in rd(hx).splitlines()),
                    '_start_dev_5150.cmd 在': os.path.isfile(os.path.join(ROOT, '_devstation', '_start_dev_5150.cmd'))}
    # ── 272 ③④ / 274 畫面字面(ie_list.html 是畫更新鈕與提示的那一頁)──
    il = rd(os.path.join(ROOT, 'ie_list.html'))
    out['274 / 272 ie_list.html 字面處數'] = {w: il.count(w) for w in (
        '可更新:', '有新版:', '已是最新', '已更新到第', '更新失敗,已退回第', '資料未動', '目前版本:')}
    b18u = json.load(io.open(os.path.join(BOX, 'b18_upd.json'), encoding='utf-8'))
    out['第 18 批 upd 段實得(同一份產品碼)'] = {
        '沒有新包 manager 提示': b18u['53-3 沒有新包']['manager']['滑過提示']['text'],
        '沒有新包 manager disabled': b18u['53-3 沒有新包']['manager']['disabled'],
        '有新包 manager 提示': b18u['53-3 有新包 manager']['滑過提示']['text'],
        '正案收尾提示': b18u['53-4 正案']['收尾滑過提示']['text'],
        '正案 已更新到第 N 批 處數': b18u['53-4 正案']['畫面字 已更新到第 N 批(#msg 歷程)'],
        '反案收尾提示': b18u['53-4 反案']['收尾滑過提示']['text'],
        '反案 更新失敗已退回 處數': b18u['53-4 反案']['畫面字 更新失敗,已退回第 X 批,資料未動(#msg 歷程)'],
        '正案之後 manager 提示': b18u['53-3 正案之後 manager 滑過提示']['text']}
    # ── 275 ──
    import pw_presence as PW
    tok = PW.load()
    assert tok, '讀不到秘密目錄的比對字串 ⇒ 不能舉證'
    def hits(rel):
        b = open(os.path.join(ROOT, rel), 'rb').read()
        return b.count(tok)
    dbl = open(os.path.join(ROOT, 'flask_backend', 'database.py'), 'rb').read().split(b'\n')
    dbhit = [i + 1 for i, l in enumerate(dbl) if tok in l]
    ctx = []
    for n in dbhit:
        for k in range(max(0, n - 6), n):
            m = re.match(rb'\s*([A-Za-z_][A-Za-z0-9_]*)\s*=', dbl[k])
            if m:
                ctx.append((n, k + 1, m.group(1).decode()))
    inst = 'tools/install_pack/install_129.py'
    it = rd(os.path.join(ROOT, inst))
    out['275'] = {
        '④ database.py 含舊初始密碼的行': dbhit, '④ 那幾行往上 6 行內的指派名': ctx,
        '③ install_129.py 含舊初始密碼處數': hits(inst),
        '③ install_129.py 含 /api/login 處數': it.count('/api/login'),
        '③ install_129.py 含 admin 處數': it.lower().count('admin'),
        '⑥ git ls-files 命中 drill_install / drill_update / first_gate_1008':
            [x for x in git('ls-files')[1].splitlines() if re.search(r'drill_install|drill_update|first_gate_1008', x)],
        '⑥ 根目錄檔名命中': [x for x in os.listdir(ROOT) if re.search(r'drill_install|drill_update|first_gate_1008', x)]}
    r = subprocess.run([sys.executable, 'test_no_default_password.py'], cwd=ROOT, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=900)
    out['275']['⑤ test_no_default_password'] = {'rc': r.returncode, '✓': r.stdout.count('✓ '), '✗': r.stdout.count('✗ '),
                                                 '尾': r.stdout[-600:]}
    # ── 276 包 A2:MANIFEST 逐檔 sha256、總 manifest、包內 git 歷史、包內外(blob id 對 2f8c39c)──
    man = json.load(io.open(os.path.join(PACK_A2, 'MANIFEST.json'), encoding='utf-8'))
    files = man.get('files') or {}
    bad, n = [], 0
    for rel, want in files.items():
        p = os.path.join(PACK_A2, rel.replace('/', os.sep))
        n += 1
        w = want if isinstance(want, str) else (want.get('sha256') if isinstance(want, dict) else None)
        if not os.path.isfile(p) or fsha(p) != w:
            bad.append(rel)
    msha_txt = rd(os.path.join(PACK_A2, 'MANIFEST.sha256')).split()[0]
    hist = []
    for dp, dn, fn in os.walk(PACK_A2):
        hist += [os.path.relpath(os.path.join(dp, f), PACK_A2) for f in fn if f.lower().endswith(('.bundle', '.pack', '.idx'))]
        hist += [os.path.relpath(os.path.join(dp, x), PACK_A2) for x in dn if x.lower() == '.git']
    rc, lt = git('-c', 'core.quotepath=off', 'ls-tree', '-r', '2f8c39c')
    gid = {l.split('\t', 1)[1]: l.split()[2] for l in lt.splitlines() if '\t' in l}
    tg = man.get('tree_git_ids') or {}
    in_out_bad = [rel for rel, g in tg.items() if gid.get(rel) != g]
    tree_bad = []
    for rel in tg:
        p = os.path.join(PACK_A2, 'tree', rel.replace('/', os.sep))
        if not os.path.isfile(p) or blob_id(p) != tg[rel]:
            tree_bad.append(rel)
    dp_src = rd(os.path.join(PACK_A2, '_deploy_129.py'))
    out['276'] = {'MANIFEST files 項數': n, 'sha256 對不上 / 不在': bad[:20], '對不上數': len(bad),
                  'MANIFEST.sha256 = 實算': msha_txt == fsha(os.path.join(PACK_A2, 'MANIFEST.json')),
                  'git_history_in_pack': man.get('git_history_in_pack'), '包內 .bundle/.pack/.idx/.git': hist,
                  'tree_git_ids 項數': len(tg), '包內 tree 檔 blob ≠ 記錄': len(tree_bad), '記錄 ≠ 產品 git 2f8c39c 那一版': len(in_out_bad),
                  '_deploy_129.py 含 git bundle verify 呼叫': len(re.findall(r"\[\s*'git'\s*,\s*'bundle'", dp_src)),
                  '_deploy_129.py 0-5 逐份對 MANIFEST': '0-5 包完整性：逐份對 MANIFEST.json 記的 sha256' in dp_src}
    # ── 280 ⑤ number_consistency.py 跑在 5140 庫的線上複本(sqlite backup)──
    cp = os.path.join(BOX, 'b19_nc_copy.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(cp)
    s0.backup(d0)
    d0.close()
    s0.close()
    nc = rd(os.path.join(ROOT, 'tools', 'number_consistency.py'))
    assert nc.count("STATION_DB = r'D:\\smartpn-station\\station.db'") == 1
    tmp = os.path.join(BOX, 'b19_nc_tool.py')
    io.open(tmp, 'w', encoding='utf-8').write(nc.replace("STATION_DB = r'D:\\smartpn-station\\station.db'", 'STATION_DB = %r' % cp)
                                              .replace("os.path.dirname(os.path.abspath(__file__)), '..', 'flask_backend'",
                                                       "%r" % os.path.join(ROOT, 'flask_backend')))
    env = dict(os.environ, ATLAS_DB=cp, SKIP_SCHEMA_GUARD='1')
    r = subprocess.run([sys.executable, tmp], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=900)
    out['280 ⑤ number_consistency(5140 複本)'] = {'rc': r.returncode, '行': [l for l in r.stdout.splitlines() if re.match(r'N\d|不符合計', l)]}
    out['280 ⑥ 5140 複本'] = {
        'model 筆數': one(cp, 'SELECT COUNT(*) FROM model'),
        '名稱像測試的 model(只記筆數)': one(cp, """SELECT COUNT(*) FROM model WHERE
              upper(COALESCE(model_name,'')) LIKE '%TEST%' OR COALESCE(model_name,'') LIKE '%測試%'
              OR upper(COALESCE(model_name,'')) LIKE '%DEMO%' OR COALESCE(model_name,'') LIKE '%樣本%'
              OR upper(COALESCE(model_name,'')) LIKE 'C8%' OR upper(COALESCE(model_name,'')) LIKE 'C9%'
              OR upper(COALESCE(model_name,'')) LIKE 'C10%'""") if 'model_name' in [x['name'] for x in q(cp, 'PRAGMA table_info(model)')] else '沒有 model_name 欄',
        'model 欄': [x['name'] for x in q(cp, 'PRAGMA table_info(model)')]}
    os.remove(cp)
    os.remove(tmp)
    out['5140 收尾'] = fp5140()
    save('b19_base.json', out)
    return 0


# ══ api · 沙盒站 API ══════════════════════════════════════════════════════════
def seg_api():
    P13.seg_banner(1, 1, 'api')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6032, 'b19api', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        ce, cv, ca = Client(srv, 'editor'), Client(srv, 'viewer'), Client(srv, 'admin')
        # ── 273 第 2b 條:送審後 ART 組成變了 ⇒ 核准被擋,提示逐字 ──
        r273 = {'送審前 ART 組成筆數': one(db, 'SELECT COUNT(DISTINCT art) FROM ob_articles WHERE model_id=?', mid)}
        st, j = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': 60})
        r273['送審'] = [st, j.get('ok'), j.get('error')]
        ids = [rv.get('id') for rv in (mgr.call('GET', '/api/ie/review/queue')[1].get('reviews') or [])
               if str(rv.get('model_stage_id')) == str(sid)]
        r273['佇列裡這一版的送審筆數'] = len(ids)
        hid = one(db, 'SELECT header_id FROM ob_articles WHERE model_id=? LIMIT 1', mid)
        c = sqlite3.connect(db)
        c.execute('INSERT INTO ob_articles(header_id, art, model_id) VALUES(?,?,?)', (hid, 'B19-ART-X', mid))
        c.commit()
        c.close()
        r273['加一個 ART 之後 組成筆數'] = one(db, 'SELECT COUNT(DISTINCT art) FROM ob_articles WHERE model_id=?', mid)
        aps = []
        for i in ids:
            st, j = mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})
            aps.append({'status': st, 'ok': j.get('ok'), 'art_changed': j.get('art_changed'), 'error': j.get('error')})
        r273['核准'] = aps
        want = 'ART 組成已變更,請重新送審'
        r273['提示逐字相同'] = [a['error'] == want for a in aps]
        r273['提示含「ART 組成已變更」且含「請重新送審」'] = [bool(a['error']) and 'ART 組成已變更' in a['error'] and '請重新送審' in a['error'] for a in aps]
        r273['核准後 model_ie_stage_approved 列數'] = one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)
        out['273 第 2b 條'] = r273
        # ── 277~279 機器名稱 ──
        m = {}
        st, j = mgr.call('GET', '/api/machine_types/admin')
        opts = j.get('options') or []
        m['admin 清單筆數'] = len(opts)
        ref = [o for o in opts if (o.get('ref_count') or 0) > 0 and o.get('active')]
        unref = [o for o in opts if not (o.get('ref_count') or 0)]
        m['被引用筆數'] = len(ref)
        m['未被引用筆數'] = len(unref)
        R = ref[0]
        m['被引用那一筆'] = {'id': R['id'], 'segment': R['segment'], 'ref_count': R['ref_count']}
        rows_ref = q(db, "SELECT model_id, eolr, segment, zone, seq, stage_id, machine_type, machine FROM model_ie_process "
                         "WHERE machine_type=? OR machine_type=? LIMIT 3", str(R['id']), R['name_zh'])
        m['引用它的列(鍵)'] = [{k: v for k, v in x.items() if k not in ('machine_type', 'machine')} for x in rows_ref]
        m['引用列 machine_type 存的是 id'] = [x['machine_type'] == str(R['id']) for x in rows_ref]
        def grouped_ids():
            g = mgr.call('GET', '/api/machine_types?grouped=1')[1].get('by_segment') or {}
            return {s: [x['id'] for x in v] for s, v in g.items()}
        g0 = grouped_ids()
        m['(a) 第二層筆數 = 該段啟用筆數'] = {s: [len(v), sum(1 for o in opts if o['segment'] == s and o.get('active'))] for s, v in g0.items()}
        # (b) 新增一筆 → 下拉當場有
        st, j = mgr.call('POST', '/api/machine_types', {'segment': R['segment'], 'seq': 999, 'name_zh': 'B19新機', 'name_vi': 'B19 may moi'})
        new_id = j.get('id') or one(db, "SELECT id FROM machine_type WHERE name_zh='B19新機'")
        m['(b) 新增'] = [st, j.get('ok'), j.get('error')]
        m['(b) 新增後下拉有它'] = new_id in grouped_ids().get(R['segment'], [])
        # (c) 改名
        st, j = mgr.call('PUT', '/api/machine_types/%d' % R['id'], {'name_zh': R['name_zh'] + 'B19'})
        m['(c) 被引用改名'] = [st, j.get('ok'), j.get('error')]
        m['(c) 提示逐字「名稱已被引用,不可修改」'] = j.get('error') == '名稱已被引用,不可修改'
        m['(c) 被引用那一筆名稱沒變'] = one(db, 'SELECT name_zh FROM machine_type WHERE id=?', R['id']) == R['name_zh']
        st, j = mgr.call('PUT', '/api/machine_types/%d' % new_id, {'name_zh': 'B19新機改'})
        m['(c) 未被引用改名'] = [st, j.get('ok'), j.get('error'), one(db, 'SELECT name_zh FROM machine_type WHERE id=?', new_id)]
        # (d) 停用被引用 → 下拉沒有;舊資料照常顯示原名;復原
        st, j = mgr.call('PUT', '/api/machine_types/%d' % R['id'], {'active': 0})
        m['(d) 停用被引用'] = [st, j.get('ok'), j.get('error')]
        m['(d) 停用後下拉還有它'] = R['id'] in grouped_ids().get(R['segment'], [])
        shown = []
        for x in rows_ref[:2]:
            st2, jj = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s%s' % (
                x['model_id'], x['eolr'], x['segment'], ('&stage_id=%d' % x['stage_id']) if x['stage_id'] else ''))
            zz = [z for z in (jj.get('zones') or []) if z['zone'] == x['zone']]
            rr = [r for r in (zz[0]['rows'] if zz else []) if r.get('seq') == x['seq']]
            mt = rr[0].get('machine_type') if rr else None
            shown.append({'status': st2, '列在': bool(rr), '顯示的 machine_type 值 = 原 id 或原名': mt in (R['id'], str(R['id']), R['name_zh']),
                          '帶得出原名(machine / label 欄含原名)': bool(rr) and any(R['name_zh'] in str(v) for v in rr[0].values())})
        m['(d) 停用後 引用列'] = shown
        st, j = mgr.call('PUT', '/api/machine_types/%d' % R['id'], {'active': 1})
        m['(d) 復原啟用'] = [st, j.get('ok')]
        m['(d) 復原後下拉有它'] = R['id'] in grouped_ids().get(R['segment'], [])
        # (e) 刪除
        st, j = mgr.call('DELETE', '/api/machine_types/%d' % R['id'])
        m['(e) 刪被引用'] = [st, j.get('ok'), j.get('error')]
        m['(e) 提示含「改用停用」'] = '改用停用' in str(j.get('error'))
        m['(e) 被引用那一筆還在'] = one(db, 'SELECT COUNT(*) FROM machine_type WHERE id=?', R['id'])
        st, j = mgr.call('DELETE', '/api/machine_types/%d' % new_id)
        m['(e) 刪未被引用'] = [st, j.get('ok'), j.get('error'), one(db, 'SELECT COUNT(*) FROM machine_type WHERE id=?', new_id)]
        # (f) editor / viewer 進得去、改不動
        f = {}
        for role, cl in (('editor', ce), ('viewer', cv)):
            rq = urllib_get(srv, cl, '/admin/machine-types')
            st1, j1 = cl.call('GET', '/api/machine_types/admin')
            st2, j2 = cl.call('POST', '/api/machine_types', {'segment': R['segment'], 'seq': 998, 'name_zh': 'B19不該進', 'name_vi': 'x'})
            st3, _ = cl.call('PUT', '/api/machine_types/%d' % R['id'], {'name_zh': 'x'})
            st4, _ = cl.call('DELETE', '/api/machine_types/%d' % R['id'])
            f[role] = {'頁面': rq, 'admin 清單': [st1, j1.get('can_edit')], 'POST': st2, 'PUT': st3, 'DELETE': st4}
        f['B19不該進 筆數'] = one(db, "SELECT COUNT(*) FROM machine_type WHERE name_zh='B19不該進'")
        m['(f)'] = f
        out['277~279'] = m
        # ── 281~285 (l)(m) ──
        im = {}
        for role, cl in (('editor', ce), ('viewer', cv), ('manager', mgr), ('admin', ca)):
            st1, _ = cl.call('GET', '/api/summary/import/template')
            st2, _ = cl.call('POST', '/api/summary/import/commit', {'token': 'x', 'mode': 'skip'})
            st3, j3 = cl.call('GET', '/api/summary/import/log')
            im[role] = {'template': st1, 'commit': st2, 'log': st3}
            if role == 'manager':
                im['log 形狀'] = {k: (type(v).__name__ if not isinstance(v, list) else ['list', len(v), sorted(v[0].keys()) if v and isinstance(v[0], dict) else None]) for k, v in j3.items()} if isinstance(j3, dict) else str(type(j3))
        out['281~285 (l)(m) API'] = im
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b19_api.json', out)
    return 0


# ══ ui · (類 4)沙盒站真瀏覽器 ═════════════════════════════════════════════════
JS_LIST = r"""()=>{
  const tabs=[...document.querySelectorAll('#grid thead tr.tabrow button, #grid thead tr.tabrow [data-gtab]')].map(b=>b.textContent.trim()).filter(Boolean);
  const after=tr=>{ const c=[...tr.children]; const i=c.findIndex(td=>td.classList.contains('eolr-cell')); return i<0?[]:c.slice(i+1); };
  const rows=[...document.querySelectorAll('#grid tbody tr.mrow[data-model]')];
  const nl=rows.filter(tr=>tr.getAttribute('data-locked')==='0');
  const lk=rows.filter(tr=>tr.getAttribute('data-locked')==='1');
  const nd=(cells)=>cells.filter(td=>td.textContent.trim()!=='—').length;
  let hNon=0,hAll=0; nl.forEach(tr=>{const c=after(tr); hAll+=c.length; hNon+=nd(c);});
  // (i) 未導入前:Eff 兩欄、效率對比頁簽(eff)、鞋型資訊頁簽(info)、季度、Labor count
  let iNon=0,iAll=0; const iSamp=[];
  rows.forEach(tr=>{ const c=[...tr.querySelectorAll('td.effcsa-cell,td.effc2b-cell,td.season-cell,td.labor-cell,td.g-eff,td.g-info')];
    iAll+=c.length; c.forEach(td=>{ if(td.textContent.trim()!=='—'){ iNon++; if(iSamp.length<5) iSamp.push(td.className+'|'+(td.getAttribute('data-g')||'')); } }); });
  const g0=rows[0]?after(rows[0]).map(td=>(td.getAttribute('data-g')||'')+'/'+td.className).slice(0,6):[];
  return {頁簽:tabs, 列數:rows.length, 沒鎖定版列數:nl.length, 有鎖定版列數:lk.length, '沒鎖定版列 值格數':hAll, '沒鎖定版列 不是—的格數':hNon,
          '(i) 格數':iAll, '(i) 不是—的格數':iNon, '(i) 不是—的樣本(class|g)':iSamp, '第一列 eolr 之後前 6 格(g/class)':g0,
          '#btn-summary-import':document.querySelectorAll('#btn-summary-import').length, '#btn-summary-log':document.querySelectorAll('#btn-summary-log').length};
}"""


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6033, 'b19ui', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        # 277 (d) 補量:引用列挑 EOLR 60 / 120 的
        opts = mgr.call('GET', '/api/machine_types/admin')[1].get('options') or []
        refrow = None
        for o in opts:
            if not (o.get('ref_count') and o.get('active')):
                continue
            rr = q(db, "SELECT model_id, eolr, segment, zone, seq, stage_id FROM model_ie_process WHERE machine_type=? AND eolr IN (60,120) "
                       "AND stage_id IS NOT NULL LIMIT 1", o['name_zh'])
            if rr:
                refrow, R = rr[0], o
                break
        d = {'引用列(鍵)': refrow, '機器 id': R['id'] if refrow else None}
        if refrow:
            def show():
                st2, jj = mgr.call('GET', '/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (
                    refrow['model_id'], refrow['eolr'], refrow['segment'], refrow['stage_id']))
                zz = [z for z in (jj.get('zones') or []) if z['zone'] == refrow['zone']]
                rr = [r for r in (zz[0]['rows'] if zz else []) if r.get('seq') == refrow['seq']]
                return {'列在': bool(rr), 'machine_type = 原名': bool(rr) and rr[0].get('machine_type') == R['name_zh']}
            d['停用前'] = show()
            d['停用'] = mgr.call('PUT', '/api/machine_types/%d' % R['id'], {'active': 0})[0]
            g = mgr.call('GET', '/api/machine_types?grouped=1')[1]
            d['停用後 新資料下拉(by_segment)有它'] = R['id'] in [x['id'] for x in (g.get('by_segment') or {}).get(R['segment'], [])]
            d['停用後 舊資料'] = show()
            d['復原'] = mgr.call('PUT', '/api/machine_types/%d' % R['id'], {'active': 1})[0]
            g = mgr.call('GET', '/api/machine_types?grouped=1')[1]
            d['復原後 下拉有它'] = R['id'] in [x['id'] for x in (g.get('by_segment') or {}).get(R['segment'], [])]
            d['復原後 舊資料'] = show()
        out['277 (d) 補量'] = d
        grouped = mgr.call('GET', '/api/machine_types?grouped=1')[1].get('by_segment') or {}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ── 281~285 列表頁 ──
            L = {}
            for role in ('editor', 'viewer', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                pg.wait_for_timeout(1500)
                L[role] = pg.evaluate(JS_LIST)
                ctx.close()
            out['281~285 列表頁'] = L
            # ── 277~279 編輯頁兩層下拉(editor)──
            E = {}
            ctx, pg = P13.login_pg(br, srv, 'editor')
            for seg in ('stitching', 'assembly', 'stf', 'cutting'):
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=%s' % (mid, seg), wait_until='domcontentloaded')
                pg.wait_for_timeout(6000)
                r = pg.evaluate("""()=>{ const s=document.querySelector('select.mt-seg'); const tr=s?s.closest('tr'):null;
                    const m=tr?tr.querySelector('select.s-machine_type'):null;
                    return {'mt_seg 節點':document.querySelectorAll('select.mt-seg').length, 's_machine_type 節點':document.querySelectorAll('select.s-machine_type').length,
                      第一格兩個下拉:!!(s&&m&&s.closest('td')===m.closest('td')), 第一層選項:s?[...s.options].map(o=>o.value):null, 第一層值:s?s.value:null,
                      第一層預設:s?s.getAttribute('data-defseg'):null, 第二層選項數不含空白:m?[...m.options].filter(o=>o.value!=='').length:null}; }""")
                if r['mt_seg 節點']:
                    sw = {}
                    for other in r['第一層選項']:
                        sw[other] = pg.evaluate("""(v)=>{ const s=document.querySelector('select.mt-seg'); s.value=v; s.dispatchEvent(new Event('change',{bubbles:true}));
                            const m=s.closest('tr').querySelector('select.s-machine_type'); return [...m.options].filter(o=>o.value!=='').length; }""", other)
                    r['切段後第二層選項數'] = sw
                    r['該段啟用筆數(grouped)'] = {k: len(v) for k, v in grouped.items()}
                E[seg] = r
            # (a2) 針車頁第一層切 Assembly → 第二層選一台 → 儲存 → 重整
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(6000)
            pick = pg.evaluate("""()=>{ const s=document.querySelector('select.mt-seg'); const tr=s.closest('tr');
                s.value='Assembly'; s.dispatchEvent(new Event('change',{bubbles:true}));
                const m=tr.querySelector('select.s-machine_type'); const o=[...m.options].filter(o=>o.value!=='')[1];
                m.value=o.value; m.dispatchEvent(new Event('change',{bubbles:true})); m.dispatchEvent(new Event('input',{bubbles:true}));
                return {zone:s.getAttribute('data-zone'), seq:s.getAttribute('data-seq'), 選的:o.value}; }""")
            pg.once('dialog', lambda dl: dl.accept())
            pg.click('#btn-save')
            pg.wait_for_timeout(5000)
            a2 = {'選': {'zone_is_set': bool(pick['zone']), 'seq': pick['seq'], '選的是 Assembly 段的機器': pick['選的'] in [x['name_zh'] for x in grouped.get('Assembly', [])]}}
            a2['庫裡那一列'] = [dict(x) for x in q(db, "SELECT machine_type=? AS 同名, machine_segment FROM model_ie_process WHERE model_id=? AND eolr=60 "
                                                     "AND segment='stitching' AND zone=? AND seq=? AND stage_id=?", pick['選的'], mid, pick['zone'], int(pick['seq']), sid)]
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(6000)
            a2['重整後'] = pg.evaluate("""(a)=>{ const s=document.querySelector('select.mt-seg[data-zone="'+a.zone+'"][data-seq="'+a.seq+'"]');
                if(!s) return '找不到那一格'; const m=s.closest('tr').querySelector('select.s-machine_type');
                return {第一層:s.value, 第二層是那台:m.value===a.v}; }""", {'zone': pick['zone'], 'seq': pick['seq'], 'v': pick['選的']})
            E['(a2)'] = a2
            # (b) manager 新增一筆 → editor 重整編輯頁第二層當場選得到
            mgr.call('POST', '/api/machine_types', {'segment': 'Stitching', 'seq': 997, 'name_zh': 'B19新針車機', 'name_vi': 'B19 may'})
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(6000)
            E['(b) 新增後編輯頁第二層有它'] = pg.evaluate("""()=>{ const s=[...document.querySelectorAll('select.mt-seg')].find(x=>x.value==='Stitching');
                if(!s) return '沒有第一層是 Stitching 的格'; const m=s.closest('tr').querySelector('select.s-machine_type');
                return [...m.options].some(o=>o.value==='B19新針車機'); }""")
            ctx.close()
            # (f) 維護畫面:editor / viewer 進得去但沒有新增 / 儲存鈕;manager 對照
            F = {}
            for role in ('editor', 'viewer', 'manager'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/admin/machine-types', wait_until='domcontentloaded')
                pg.wait_for_timeout(3000)
                F[role] = pg.evaluate("""()=>({path:location.pathname, 列數:document.querySelectorAll('tbody tr').length,
                    新增鈕:[...document.querySelectorAll('button')].filter(b=>b.textContent.includes('新增')).length,
                    儲存鈕:[...document.querySelectorAll('button')].filter(b=>b.textContent.includes('儲存')).length})""")
                ctx.close()
            E['(f) 維護畫面'] = F
            out['277~279 畫面'] = E
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b19_ui.json', out)
    return 0


def seg_ui_d():
    """277~279 (d) 補量:ui 段找不到 EOLR 60 / 120 的引用列(庫裡引用列都是 eolr 0 的舊列,GET 讀不到)⇒
    editor 先在 model 98 針車頁第 1 道存一台 Stitching 段的機器(走 POST ie_rows),再停用它:
    新資料下拉選不到、舊資料(那一道)API 與畫面照常顯示原名;復原啟用後回到原狀。"""
    P13.seg_banner(1, 1, 'ui_d')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6034, 'b19uid', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        ce = Client(srv, 'editor')
        g = mgr.call('GET', '/api/machine_types?grouped=1')[1]['by_segment']
        M = g['Stitching'][0]
        st, j = ce.call('GET', '/api/model/%d/ie?eolr=60&segment=stitching' % mid)
        z = j['zones'][0]
        r0 = z['rows'][0]
        st, j = ce.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': 60, 'segment': 'stitching', 'rows': [
            {'eolr': 60, 'segment': 'stitching', 'zone': z['zone'], 'seq': r0['seq'], 'machine_type': M['name_zh'],
             'machine_segment': 'Stitching', 'base_row_version': r0.get('row_version')}]})
        out['存一台'] = [st, j.get('ok'), j.get('error')]
        ref = [o for o in mgr.call('GET', '/api/machine_types/admin')[1]['options'] if o['id'] == M['id']][0]
        out['那一台 ref_count'] = ref.get('ref_count')

        def api_show():
            jj = mgr.call('GET', '/api/model/%d/ie?eolr=60&segment=stitching' % mid)[1]
            rr = [r for r in jj['zones'][0]['rows'] if r.get('seq') == r0['seq']]
            return rr[0].get('machine_type') == M['name_zh'] if rr else '列不在'

        def ids():
            return [x['id'] for x in mgr.call('GET', '/api/machine_types?grouped=1')[1]['by_segment']['Stitching']]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')

            def ui_show():
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=stitching' % mid, wait_until='domcontentloaded')
                pg.wait_for_timeout(6000)
                return pg.evaluate("""(a)=>{ const ss=[...document.querySelectorAll('select.s-machine_type')];
                    const m=ss.find(x=>x.closest('tr').querySelector('select.mt-seg[data-seq="'+a.seq+'"][data-zone="'+a.zone+'"]'));
                    const other=ss.find(x=>x!==m);
                    return {那一道顯示原名:!!m && m.value===a.v && [...m.options].some(o=>o.value===a.v && o.selected),
                            別的道下拉有它:!!other && [...other.options].some(o=>o.value===a.v)}; }""",
                                   {'seq': str(r0['seq']), 'zone': z['zone'], 'v': M['name_zh']})
            out['停用前'] = {'API 舊資料原名': api_show(), '下拉有它': M['id'] in ids(), '畫面': ui_show()}
            out['停用'] = mgr.call('PUT', '/api/machine_types/%d' % M['id'], {'active': 0})[0]
            out['停用後'] = {'API 舊資料原名': api_show(), '下拉有它': M['id'] in ids(), '畫面': ui_show()}
            out['復原'] = mgr.call('PUT', '/api/machine_types/%d' % M['id'], {'active': 1})[0]
            out['復原後'] = {'API 舊資料原名': api_show(), '下拉有它': M['id'] in ids(), '畫面': ui_show()}
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b19_ui_d.json', out)
    return 0


def seg_ui280():
    """280 ①②③:沙盒造「同一個 Model 同一 EOLR 有通過版、也有較新的草稿」——
    editor 送審 → manager 核准(model 98 / stage 88 / EOLR 60)→ editor 另存新版(草稿)並把草稿裁斷機第 1 道實際人數改掉;
    ① editor 開編輯頁預設選中哪一版;② IE 總表那一列人數頁簽 = 通過版還是草稿;③ 下拉 / 標題上兩版各標什麼。"""
    P13.seg_banner(1, 1, 'ui280')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6035, 'b19u280', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})
        ce = Client(srv, 'editor')
        st, j = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': 60})
        ids = [rv.get('id') for rv in (mgr.call('GET', '/api/ie/review/queue')[1].get('reviews') or []) if str(rv.get('model_stage_id')) == str(sid)]
        ap = [mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})[0] for i in ids]
        out['造通過版'] = {'送審': st, '核准': ap, 'approved 列': one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=? AND stage_id=?', mid, sid)}
        st, j = ce.call('POST', '/api/model/%d/ie_stages' % mid, {'stage_name': 'B19草稿', 'source_stage_id': sid, 'eolr': 60})
        nsid = j.get('stage_id') or j.get('id') or one(db, "SELECT MAX(id) FROM model_ie_stage WHERE model_id=?", mid)
        out['另存新版'] = [st, j.get('ok'), j.get('error'), nsid != sid]
        jj = ce.call('GET', '/api/model/%d/ie?eolr=60&segment=cutting&stage_id=%d' % (mid, nsid))[1]
        z = [x for x in jj['zones'] if x['zone'] == '裁斷手工'][0]
        r0 = z['rows'][0]
        st, j = ce.call('POST', '/api/model/%d/ie_rows' % mid, {'eolr': 60, 'segment': 'cutting', 'stage_id': nsid, 'rows': [
            {'eolr': 60, 'segment': 'cutting', 'zone': '裁斷手工', 'seq': r0['seq'], 'actual_operators': 9,
             'base_row_version': r0.get('row_version')}]})
        out['改草稿 裁斷手工第 1 道實際人數 → 9'] = [st, j.get('ok'), j.get('error')]
        appr_seg = mgr.call('GET', '/api/model/%d/ie?eolr=60&segment=cutting&stage_id=%d' % (mid, sid))[1].get('seg_actual')
        draft_seg = mgr.call('GET', '/api/model/%d/ie?eolr=60&segment=cutting&stage_id=%d' % (mid, nsid))[1].get('seg_actual')
        out['裁斷段實際人數 通過版 / 草稿'] = [appr_seg, draft_seg]
        stg = ce.call('GET', '/api/model/%d/ie_stages?eolr=60' % mid)[1]
        out['ie_stages'] = {'active_stage_id': stg.get('active_stage_id'), 'approved_stage_id': stg.get('approved_stage_id'),
                            '版本': [{'id': s['id'], 'badge': s.get('badge'), '是草稿那一版': s['id'] == nsid, '是通過版': s['id'] == sid} for s in stg.get('stages') or []]}
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % mid, wait_until='domcontentloaded')
            pg.wait_for_timeout(7000)
            r = pg.evaluate("""(a)=>{ const s=document.getElementById('stage-sel');
                return {STAGE_ID:(typeof STAGE_ID!=='undefined')?STAGE_ID:null, 下拉值:s?s.value:null,
                  下拉選項:s?[...s.options].map(o=>({v:o.value, t:o.textContent})):null}; }""", {})
            r['預設選中草稿'] = str(r['STAGE_ID']) == str(nsid) or str(r['下拉值']) == str(nsid)
            r['預設選中通過版'] = str(r['STAGE_ID']) == str(sid) or str(r['下拉值']) == str(sid)
            r['草稿選項標「草稿」'] = [('草稿' in o['t']) for o in (r['下拉選項'] or []) if o['v'] == str(nsid)]
            r['通過版選項標「已核准」'] = [('已核准' in o['t']) for o in (r['下拉選項'] or []) if o['v'] == str(sid)]
            for o in r['下拉選項'] or []:
                o['t'] = o['t'].replace('B19草稿', '<B19草稿>')
            out['① ③ editor 編輯頁'] = r
            pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
            pg.wait_for_selector('#grid tr.mrow', timeout=30000)
            pg.wait_for_timeout(1500)
            out['② IE 總表 model 98 EOLR 60 人數頁簽 裁斷'] = pg.evaluate("""(m)=>{ const tr=document.querySelector('#grid tr.mrow[data-model="'+m+'"][data-eolr="60"]');
                if(!tr) return '找不到那一列'; const td=tr.querySelector('td[data-g="hc.cutting"]'); return {值:td?td.textContent.trim():null, locked:tr.getAttribute('data-locked')}; }""", mid)
            ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b19_ui280.json', out)
    return 0


def urllib_get(srv, cl, path):
    import urllib.request
    try:
        r = cl.op.open(urllib.request.Request(srv.base + path), timeout=60)
        b = r.read()
        return [r.status, len(b), r.geturl().replace(srv.base, '')]
    except Exception as e:
        return [getattr(e, 'code', None), 0, repr(e)[:80]]


SEGS = {'calc': seg_calc, 'calc_fed': lambda: seg_calc(True), 'base': seg_base, 'api': seg_api, 'ui': seg_ui, 'ui_d': seg_ui_d, 'ui280': seg_ui280, 'end': lambda: save('b19_end.json', {'5140 收尾': fp5140()}) and 0}

if __name__ == '__main__':
    sys.exit(SEGS[sys.argv[1]]())
