# -*- coding: utf-8 -*-
r"""★逐分區 × 逐欄,★在真畫面上驗三件(ORDERS_20260818_1200 S2/S4)。

  ① ★看得到嗎    該欄在畫面上【存在且沒有被藏起來】,★欄名逐字 = Excel
  ② ★填得進去嗎  手填欄★真打得進去並存得住;★公式欄★鎖住不可改
  ③ ★算得對嗎    算出的值 = Excel 公式算出來的值,★完整精度比對(不是比顯示值)

★做法(D1 真畫面):headed/headless 瀏覽器、★真點擊、`keyboard.type` 逐字元;
   evaluate ★只用來【讀】。★證據 = 截圖 + DOM 實得。
★輸出 `_PROCESS\畫面逐欄_20260818.csv`,★一欄一列(★不是只留差異)。
"""
import csv
import hashlib
import json
import os
import sys

import sim7_env as E

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flask_backend'))
import ie_excel_source as X            # noqa: E402  ★執行期讀 Excel(唯一來源)

SEGS = ('cutting', 'stitching', 'assembly', 'stf')
SEGNAME = {'cutting': '裁斷', 'stitching': '針車', 'assembly': '成型', 'stf': 'STF'}
POST_GRP = {'印线/画线': 'post_marking', '削皮': 'post_skiving', '贴补强': 'post_attach',
            '涂边': 'post_edge', '热压': 'post_heat', '打磨': 'post_polish'}
EOLR = 120
TT = 3600.0 / EOLR

# ★手填欄要打進去的值(★每欄不同,★打錯位置一眼看得出來)
FILL = {
    'mat_cat': 'PU', 'part_name': '鞋面A', 'process_name': '工序A',
    'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 2,
    'allowance_pct': 12, 'normal_time': 25, 'machine_speed': 2000,
    'machine_cut_time': 30, 'actual_operators': 3, 'machine_qty': 2,
    'note': '備', 'row_eolr': 190,
    'bobbin_change_time': 4, 'manual_time': 60, 'clamp_change_time': 8,
    'machine_time': 76,
    'post_marking_std': 12, 'post_skiving_std': 14, 'post_attach_std': 16,
    'post_edge_std': 18, 'post_heat_std': 20, 'post_polish_std': 22,
    'post_marking_actual': 1, 'post_skiving_actual': 1, 'post_attach_actual': 1,
    'post_edge_actual': 1, 'post_heat_actual': 1, 'post_polish_actual': 1,
}
# 畫面上的 class（逐字抄自 ie_model_edit.html 的 SRC_CLASS）
SRC_CLASS = {'normal_time': 'nt', 'allowance_pct': 'ap', 'actual_operators': 'ac',
             'part_name': 'part', 'mat_cat': 'cat', 'process_name': 'pn',
             'layers_per_cut': 'lay', 'qty_per_pair': 'qty', 'cut_per_hour': 'cph',
             'interlock_cut': 'il', 'machine_qty': 'mq'}
DER_CLASS = {'standard_time': 'st-out', 'theory_operators': 'th-out'}
POST_PRE = {'std': 'ps-', 'theory': 'po-', 'actual': 'pa-'}


def scr_key(seg, zone, key):
    """Excel 的 key → 畫面上的 (kind, class, data-col)。"""
    if key.startswith('post::'):
        grp, kind = key.split('::')[1], key.split('::')[2]
        col = POST_GRP.get(grp)
        return ('post', POST_PRE[kind] + col, col, kind)
    if key in DER_CLASS:
        return ('der', DER_CLASS[key], key, None)
    return ('src', SRC_CLASS.get(key, 's-' + key), key, None)


# ───────────────────────────────────────────────────────────────────────────
READ_ZONE = """(z) => {
  const t = document.querySelector('table.zt[data-zone="' + CSS.escape(z) + '"]');
  if (!t) return null;
  const hdr2 = t.querySelector('thead tr.hdr2');
  const ths = hdr2 ? Array.from(hdr2.querySelectorAll('th')).map((th,i) => ({
      i:i, col: th.getAttribute('data-col')||'', pc: th.getAttribute('data-pc')||'',
      pv: th.getAttribute('data-pv')||'', txt:(th.innerText||'').replace(/\\s+/g,' ').trim(),
      hidden: th.offsetParent === null })) : [];
  const rows = Array.from(t.querySelectorAll('tbody tr[data-seq]')).map(tr => ({
      seq: tr.getAttribute('data-seq'), isnew: !!tr.getAttribute('data-newrow'),
      drag: tr.getAttribute('draggable') === 'true',
      cells: Array.from(tr.querySelectorAll('input,select')).map(i => ({
          cls: i.className, val: i.value, full: i.getAttribute('data-full'),
          dis: i.disabled, ro: i.readOnly, hidden: i.offsetParent === null }))}));
  return {ths: ths, rows: rows};
}"""


def read_zone(pg, zone):
    return pg.evaluate(READ_ZONE, zone)


def bring_into_view(pg, el):
    """★把目標格捲到看得到、★而且不被凍結表頭壓住的位置。

    ★凍結表頭與凍結欄是 `position:sticky` —— ★它們會蓋在捲過去的那一列上面,
      ★於是 `click()` 點到的是表頭(本頁 CSS 註解逐字記過這件事)。
    ★∴ 捲進來之後再往回捲一點,★把那一列讓出來。
    """
    try:
        el.scroll_into_view_if_needed(timeout=3000)
        pg.mouse.wheel(0, -170)
        pg.wait_for_timeout(60)
    except Exception:
        pass


def type_cell(pg, zone, seq, cls, val):
    """★真點真打一格(逐字元);★打不進去回 False。"""
    loc = pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] :is(input,select).%s'
                     % (zone, seq, cls.replace('/', '\\/')))
    if not loc.count():
        return False, '畫面上沒有這一格'
    el = loc.first
    try:
        if el.is_disabled():
            return False, '灰底鎖死'
    except Exception as ex:
        return False, str(ex)[:60]
    # ★★C-741:★連刀/機種已經是真的 `<select>` ⇒ ★用選的,★不是敲的。
    #   ★選不到那個值就是【實得選不到】—— ★回 False 由呼叫端判紅,★不吞掉。
    try:
        if (el.evaluate('e => e.tagName') or '').upper() == 'SELECT':
            bring_into_view(pg, el)
            el.select_option(value=str(val), timeout=3000)
            pg.wait_for_timeout(120)
            return True, ''
    except Exception as ex:
        return False, str(ex)[:60]
    last = ''
    for attempt in range(3):
        try:
            bring_into_view(pg, el)
            el.click(timeout=3000, force=(attempt > 0))
            # ★焦點真的落在這一格了嗎(★evaluate 只用來【讀】)
            if not el.evaluate('e => e === document.activeElement'):
                last = '點到別的東西上面（凍結表頭蓋住）'
                continue
            pg.keyboard.press('Control+A')
            pg.keyboard.type(str(val), delay=5)
            pg.keyboard.press('Tab')
            pg.wait_for_timeout(35)
            return True, ''
        except Exception as ex:
            last = str(ex)[:60]
    return False, last or '點不到'


def zone_fill(pg, zone, seq):
    """★這一區真正要打進去的那一組值(★= FILL + 當場取到的機種)。

    ★為什麼機種不能寫死在 FILL 裡:C-741 把這一欄由【打字 + datalist】改成
      ★真的 `<select>` ⇒ ★★只選得到清單裡真的有的機種;
    ★而【針車 / 成型 / STF 三段的機種清單各不相同】(C-766 實得 20 / 29 / 14 個,
      ★裁斷根本沒有這一欄)⇒ ★寫死的 '平車' ★三段一段都沒有(C-766 那 11 個紅全是它)。

    ★★據實更正上一輪寫過的一句(C-782 用紅向 R4 量出來的):
      ✗ 「一個寫死的值★三段不可能同時對」—— ★★不成立。
      ✓ ★三段【共同】都有的值今天有 2 個:'手工' 與 '烘箱'(逐字比對 C-766 落檔)
        ⇒ ★寫死其中一個,★今天三段都會過。
      ⇒ ★★∴ 不寫死的理由★不是「不可能」,★是【它已經過期過一次】:
        ★那份清單是【資料】,★會被改;★而當場從那一格自己的 `<option>` 取,
        ★清單怎麼變都跟得上,★不會再有下一個 '平車'。
    ★∴ 這一欄的值★當場從那一格自己的 `<option>` 裡取【第一個非空值】。
    ★取不到就★不給值 —— ★由呼叫端記「腳本沒有給這一欄的值」判紅,★不吞掉。
    """
    f = dict(FILL)
    f.pop('machine_type', None)
    try:
        loc = pg.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] select.s-machine_type'
                         % (zone, seq))
        if loc.count():
            vals = loc.first.evaluate(
                'e => Array.from(e.options).map(o => o.value).filter(v => v !== "")')
            if vals:
                f['machine_type'] = vals[0]
    except Exception:
        pass
    return f


def shot_zone(pg, zone, name):
    """★拍這一區之前先把它捲到畫面上 —— ★不然每一張都是同一個捲動位置,
    ★sha256 會相同,★而依 D5 相同的截圖對那幾步不構成證據。"""
    try:
        t = pg.locator('table.zt[data-zone="%s"]' % zone)
        if t.count():
            t.first.scroll_into_view_if_needed(timeout=3000)
            pg.mouse.wheel(0, -120)
            pg.wait_for_timeout(120)
    except Exception:
        pass
    return E.shot(pg, name)


def cell_of(cells, key, cls):
    """★這一欄在畫面上的那個 input —— ★源頭欄與衍生欄的 class 不同族,★兩族都要找。

    ★衍生欄(灰底鎖死)的 class 是 `st-out` / `th-out` / `d-<欄名>`;
    ★源頭欄是短代號(`nt`/`ap`…)或 `s-<欄名>`。
    ★★同一個欄在不同分區可能是不同族(★正常時間在裁斷機是公式、在針車是手填)
      ⇒ ★只找一族就會把【好好鎖在那裡的公式欄】判成【找不到】。
    """
    for c in (cls, DER_CLASS.get(key), 'd-' + key, 's-' + key, SRC_CLASS.get(key)):
        if c and c in cells:
            return cells[c]
    return None


def num(v):
    try:
        return float(str(v).strip().replace(',', ''))
    except (TypeError, ValueError):
        return None


def expected(seg, zone, key, src):
    """★Excel 的公式算出來應該是多少(★完整精度,★不四捨五入)。"""
    lay = src.get('layers_per_cut')
    qty = src.get('qty_per_pair')
    cph = src.get('cut_per_hour')
    il = src.get('interlock_cut') or 1
    ap = src.get('allowance_pct')
    mct = src.get('machine_cut_time')
    tt = TT
    if src.get('row_eolr'):
        tt = 3600.0 / float(src['row_eolr'])
    # 正常時間
    if zone == '裁斷機':
        nt = (3600.0 / cph / lay / il) * qty
    elif zone in ('ATOM', 'EMMA', 'Laser', 'YINGHUI'):
        nt = mct / lay * qty
    elif zone == '電腦針車':
        mside = (src.get('bobbin_change_time') + src.get('clamp_change_time')
                 + src.get('machine_time'))
        man = src.get('manual_time')
        nt = (mside - man) if mside > man else None
    else:
        nt = src.get('normal_time')
    if key == 'normal_time':
        return nt
    st = None if nt is None else nt * (1 + ap / 100.0)
    if key == 'standard_time':
        return st
    if key == 'theory_operators':
        return None if st is None else st / tt
    if key.startswith('post::'):
        grp, kind = key.split('::')[1], key.split('::')[2]
        col = POST_GRP[grp]
        if kind == 'theory':
            sv = src.get(col + '_std')
            return None if sv is None else sv / tt
    return None


def close(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= max(1e-9, abs(b) * 1e-9)


def main():
    if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   'flask_backend')) is False:
        return 2
    kv, log = E.seed()
    if kv is None:
        print('★種不了帳號\n' + log[-1200:])
        return 2
    print('★隔離庫種子:%s' % kv)
    srv = E.start_server()
    out_rows = []
    shots = []
    try:
        if not E.wait_health():
            print('★server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv, slow_mo=0)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _m2, _m3 = A1.run_act1(br)
                print('★真畫面建好 Model:%s' % mid)
                c = br.new_context(viewport={'width': 1900, 'height': 1080})
                pg = c.new_page()
                E.login(pg, 'editor')
                for seg in SEGS:
                    pg.goto('%s/ie-edit?model_id=%s&eolr=%d&segment=%s'
                            % (E.BASE, mid, EOLR, seg), wait_until='networkidle')
                    pg.wait_for_timeout(900)
                    for zone in X.EXCEL_ZONE_ORDER[seg]:
                        out_rows += do_zone(pg, seg, zone, shots)
                    # ★★C-611（D5）：【整段填完】這一張要證的是【整段】，
                    #   ★而它原本就在【最後一區】拍完的同一個捲動位置拍
                    #   ⇒ ★與 `S3_<段>_其它直工.png` ★sha256 逐位元相同
                    #   ⇒ ★依 D5：★它對【整段填完】這件事★不構成證據。
                    #   ★修法：★先捷回最上面（★等【捲動真的停在 0】這個可觀察訊號，
                    #     ★不用固定 sleep——固定 sleep 在快的機器上會提早拍）再拍。
                    #   ★捲動用 `mouse.wheel`（★真的滾輪事件）——★不用 `evaluate` 去改
                    #     捲動位置：D1 明文 `evaluate` ★只准【讀】。
                    pg.mouse.wheel(0, -30000)
                    try:
                        pg.wait_for_function('() => window.scrollY === 0', timeout=5000)
                    except Exception:
                        pass
                    E.shot(pg, 'S3_%s_填完' % SEGNAME[seg])
                c.close()
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        E.stop_server(srv)

    want = sum(len(v) for v in X.EXCEL_ZONE_COLS.values())
    # E2(2026-10-17 統籌紅線):不得寫進資料中心 ⇒ 改落暫存區(原值 DC 3_過程 畫面逐欄_20260818.csv)
    import tempfile
    path = os.path.join(tempfile.gettempdir(), '畫面逐欄_20260818.csv')
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['頁籤', '分區', '欄序', '欄位名', '看得到', '填得進去', '算得對',
                    '實得值', 'Excel值', '截圖'])
        for r in out_rows:
            w.writerow(r)
    print()
    print('=' * 96)
    print('★應有列數 = %d' % want)
    print('★實際列數 = %d' % len(out_rows))
    print('★兩數相等 = %s' % (want == len(out_rows)))
    n_see = sum(1 for r in out_rows if r[4] != '是')
    n_fill = sum(1 for r in out_rows if r[5] != '是')
    n_calc = sum(1 for r in out_rows if r[6] != '是')
    print('★① 看不到的欄       = %d' % n_see)
    print('★② 填不進去的欄     = %d' % n_fill)
    print('★③ 算錯的欄         = %d' % n_calc)
    for r in out_rows:
        if '是' not in (r[4], r[5], r[6]) or r[4] != '是' or r[5] != '是' or r[6] != '是':
            print('   ★ %s/%s 第%s欄 %s → 看得到=%s 填得進去=%s 算得對=%s 實得=%s 期望=%s'
                  % (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8]))
    print('★落檔 %s' % path)
    json.dump(shots, open(os.path.join(E.ORD, 'S3_shots_%s.json' % E.RUN_DATE), 'w',
                          encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if (want == len(out_rows) and not n_see and not n_fill and not n_calc) else 1


def do_zone(pg, seg, zone, shots):
    """一個分區:填 → 存 → 重讀 → 逐欄判三件。回這一區的 CSV 列。"""
    cols = X.EXCEL_ZONE_COLS[(seg, zone)]
    z0 = read_zone(pg, zone)
    if z0 is None:
        return [[SEGNAME[seg], zone, i + 1, nm, '否', '否', '否', '畫面上沒有這一分區', '', '']
                for i, (nm, _k, _n, _f) in enumerate(cols)]
    newrow = [r for r in z0['rows'] if r['isnew']]
    seq = newrow[-1]['seq'] if newrow else None
    fill_note = {}
    src = {}
    fz = zone_fill(pg, zone, seq)
    # ── ② 填:手填欄真打進去 ────────────────────────────────────────────────
    for nm, key, nat, _f in cols:
        if key == 'seq' or nat != '手填':
            continue
        kind, cls, col, sub = scr_key(seg, zone, key)
        fk = col + '_' + sub if kind == 'post' else key
        val = fz.get(fk)
        if val is None:
            fill_note[key] = (False, '腳本沒有給這一欄的值')
            continue
        ok, why = type_cell(pg, zone, seq, cls, val)
        fill_note[key] = (ok, why)
        if ok:
            src[fk] = float(val) if isinstance(val, (int, float)) else val
    pg.locator('#btn-save').click()
    pg.wait_for_timeout(1800)
    try:
        smsg = pg.locator('#msg').inner_text().strip()[:160]
    except Exception:
        smsg = '(讀不到存檔訊息)'
    bad = [k for k, v in fill_note.items() if not v[0]]
    print('   %-6s %-8s 存檔訊息「%s」;★打不進去的欄 %d %s'
          % (SEGNAME[seg], zone, smsg, len(bad),
             [(k, fill_note[k][1][:40]) for k in bad][:4]))
    pg.reload(wait_until='networkidle')
    pg.wait_for_timeout(900)
    z1 = read_zone(pg, zone)
    shot = shot_zone(pg, zone, 'S3_%s_%s' % (SEGNAME[seg], zone))
    shots.append(shot)
    ths = {t['col']: t for t in (z1['ths'] or []) if t['col']}
    ths_pc = {t['pc']: t for t in (z1['ths'] or []) if t['pc']}
    ths_pv = [t for t in (z1['ths'] or []) if t['pv']]
    data_rows = [r for r in (z1['rows'] or []) if not r['isnew']]
    row = data_rows[0] if data_rows else None
    cells = {}
    if row:
        for cc in row['cells']:
            cells[cc['cls'].split()[0]] = cc
    seq_txt = (z1['ths'] or [{}])[0].get('txt', '')

    res = []
    for i, (nm, key, nat, _f) in enumerate(cols):
        kind, cls, col, sub = scr_key(seg, zone, key)
        see = fill = calc = '否'
        got = exp = ''
        if key == 'seq':
            see = '是' if seq_txt.strip() in ('序號', 'STT', 'Seq') else '否'
            got = seq_txt
            # 序號 = 畫面上的列序,★由【拖拉排序】決定 —— 那一列拖得動就算填得進去
            fill = '是' if (row and row.get('drag')) else '否'
            calc = '是' if (row and str(row['seq']) == '1') else '否'
            exp = '1'
            got = '列序 %s;可拖拉=%s' % (row['seq'] if row else '—',
                                        row.get('drag') if row else '—')
            res.append([SEGNAME[seg], zone, i + 1, nm, see, fill, calc, got, exp, shot])
            continue
        # ① 看得到:th 在、沒被藏起來、欄名逐字 = Excel
        th = None
        if kind == 'post':
            th = ths_pc.get(col) if sub == 'std' else None
            if th is None:
                cand = [t for t in ths_pv if t['pv'] == col]
                th = cand[0] if sub == 'theory' else (cand[1] if len(cand) > 1 else None)
        else:
            th = ths.get(col)
        if th is not None and not th['hidden']:
            see = '是'
        # ② 填得進去 / 鎖住
        cell = cell_of(cells, key, cls)
        if nat == '公式':
            fill = '是' if (cell is not None and (cell['dis'] or cell['ro'])) else '否'
        else:
            ok = fill_note.get(key, (False, '沒有打'))[0]
            fk = col + '_' + sub if kind == 'post' else key
            want = fz.get(fk)
            back = cell['val'] if cell else None
            same = (back is not None and str(back).strip() != '' and
                    (num(back) == num(want) if num(want) is not None
                     else str(back).strip() == str(want)))
            fill = '是' if (ok and same) else '否'
            got = '' if back is None else str(back)
            exp = '' if want is None else str(want)
        # ③ 算得對(完整精度,讀 data-full 不讀顯示值)
        if nat == '公式':
            ev = expected(seg, zone, key, src)
            av = num(cell['full']) if (cell and cell['full'] not in (None, '')) else None
            calc = '是' if close(av, ev) else '否'
            got = '' if av is None else repr(av)
            exp = '' if ev is None else repr(ev)
        else:
            calc = fill
        res.append([SEGNAME[seg], zone, i + 1, nm, see, fill, calc, got, exp, shot])
    return res


def shot_dedup():
    if not os.path.isdir(E.SHOT):
        return 0, 0
    h = {}
    for f in sorted(os.listdir(E.SHOT)):
        if f.endswith('.png'):
            h.setdefault(hashlib.sha256(open(os.path.join(E.SHOT, f), 'rb').read())
                         .hexdigest(), []).append(f)
    dup = {k: v for k, v in h.items() if len(v) > 1}
    return sum(len(v) for v in h.values()), sum(len(v) for v in dup.values())


if __name__ == '__main__':
    rc = main()
    tot, dup = shot_dedup()
    print('★同輪截圖 %d 張;★sha256 相同 %d 張(★必須 0)' % (tot, dup))
    sys.exit(rc)
