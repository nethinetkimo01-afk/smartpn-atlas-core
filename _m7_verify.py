# -*- coding: utf-8 -*-
r"""M-7 · S14 四個角色各走一遍。★只量不改。

Jim 逐字(任務清單 M-7):
  S14 四個角色各走一遍:用同一組資料輪流登入 editor / manager / viewer / admin;
  每個角色三件:①看得到什麼 ②按得動什麼 ③該擋的有沒有擋
    (節點數 0 + API 403/405/409 + 回頭查 DB 沒改);
  ★manager【不該看到】版本下拉框、編輯 IE 的入口;
  ★editor【不該看到】審核鈕、反審核、鎖定。

★★為什麼要另開一支(★不搬 K8 / K9 那幾幕的綠):
  ★K8(--act 24 等)量的是 editor、K9(--act 18~20)量的是 manager ——
  ★★而它們是【各自的資料集、各自的一輪】;
  ★M-7 逐字要的是「★★用【同一組資料】輪流登入」:
     ⇒ ★同一個 Model、★同一個時間點的狀態,★四個角色看到的東西才互相對得起來
     ⇒ ★「manager 看不到版本下拉」這種話,★只有在【editor 同時看得到】時才有意義
       (★不然可能是那一頁本來就沒有下拉)⇒ ★★對照組必須來自同一輪。

★★每一條都附【基準/對照組】:★基準為 0 或沒有對照組的一律當【恆綠】印出來並作廢(D4)。
★真畫面(D1);★API 只用在【驗閘】那一層(★三個數字的第 ②)。

用法:python _m7_verify.py [--headless]
"""
import json
import os
import sys

import s3_verify as S3
import sim7_env as E
from s14_roles import _fp_ie as _fp_ie_narrow


def _fp_full(mid):
    """★整張 `model_ie_process` ★逐欄 + 每版表的實際人數 —— ★不列舉欄名。

    ★★為什麼不用 `s14_roles._fp_ie()`:★它只取五個欄,★而本輪驗閘打的是
      `allowance_pct` ⇒ ★★不在它的指紋裡 ⇒ ★「DB 沒改」★對這支 API 是瞎的
      (★對照組 editor 寫成功了指紋卻不動 —— ★就是這樣抓到的)。
    """
    cols = [r[1] for r in E.qdb(
        "SELECT * FROM pragma_table_info('model_ie_process')")]
    sel = ', '.join("COALESCE(CAST(p.%s AS TEXT),'~')" % c for c in cols)
    rows = E.qdb(
        'SELECT %s, COALESCE(CAST(a.eolr AS TEXT),\'~\'),'
        " COALESCE(CAST(a.actual_operators AS TEXT),'~')"
        ' FROM model_ie_process p'
        ' LEFT JOIN model_ie_row_actual a ON a.row_id=p.id'
        ' WHERE p.model_id=? ORDER BY p.id, a.eolr' % sel, (mid,))
    return json.dumps([list(r) for r in rows], ensure_ascii=False)

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

EOLR = 120
SEG, ZONE = 'cutting', '裁斷機'
M1 = 'GD-M1'
OUT = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')), '_m7_verify_out.json')

ROWS = [
    {'mat_cat': 'PU', 'part_name': 'M7甲', 'layers_per_cut': 4, 'qty_per_pair': 2,
     'cut_per_hour': 300, 'interlock_cut': 1, 'allowance_pct': 10,
     'actual_operators': 3},
    {'mat_cat': 'PU', 'part_name': 'M7乙', 'layers_per_cut': 5, 'qty_per_pair': 2,
     'cut_per_hour': 250, 'interlock_cut': 1, 'allowance_pct': 10,
     'actual_operators': 4},
]

# ★一頁上「這個角色看得到 / 按得動什麼」—— ★一次問完,四個角色問同一組問題
PAGE = r"""() => {
  const vis = el => !!(el && el.offsetParent !== null);
  const q = s => document.querySelector(s);
  const sel = q('#stage-sel');
  return {
    可改格: Array.from(document.querySelectorAll('table.zt tbody input'))
              .filter(x => !x.disabled && !x.readOnly && x.offsetParent !== null).length,
    存檔鈕: vis(q('#btn-save')),
    另存鈕: vis(q('#btn-save-as')),
    送審鈕: vis(q('#btn-submit-review')),
    撤回鈕: vis(q('#btn-withdraw-review')),
    '★鎖定鈕': vis(q('#btn-approve-stage')),
    '★解鎖鈕': vis(q('#btn-unlock-stage')),
    刪版本鈕: vis(q('#btn-del-stage')),
    '★版本下拉_在DOM': !!sel,
    '★版本下拉_看得見': vis(sel),
    版本下拉_選項數: sel ? sel.options.length : -1,
    匯入鈕: Array.from(document.querySelectorAll('button.btn-import'))
              .filter(b => b.offsetParent !== null).length,
    合鈕: Array.from(document.querySelectorAll('button.btn-merge-row'))
            .filter(b => b.offsetParent !== null).length,
    分區表數: document.querySelectorAll('table.zt[data-zone]').length,
    工序名: Array.from(document.querySelectorAll('table.zt tbody :is(input,select).part'))
              .map(x => x.value).filter(v => v)
  };
}"""

LIST = r"""() => {
  const vis = el => !!(el && el.offsetParent !== null);
  const q = s => document.querySelector(s);
  return {
    新增鞋型鈕: vis(q('#btn-new-shoe')),
    '★導出鈕': vis(q('#btn-export')),
    列數: document.querySelectorAll('tr.mrow').length,
    我的標記: document.querySelectorAll('.tag-mine').length
  };
}"""

REVIEWS = r"""() => {
  const vis = el => !!(el && el.offsetParent !== null);
  return {
    待審卡: document.querySelectorAll('#panel-queue .qcard').length,
    '★審核鈕': Array.from(document.querySelectorAll('#panel-queue button'))
               .filter(vis).map(b => (b.innerText||'').trim()),
    明細列: document.querySelectorAll('#panel-hist table.hist tbody tr').length,
    '★反審核鈕': Array.from(document.querySelectorAll('#panel-hist button'))
                 .filter(vis).map(b => (b.innerText||'').trim())
  };
}"""


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    print('隔離庫種子:%s' % kv)
    srv = E.start_server()
    rep = {}

    def dump():
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)

    # ★★截圖存檔當下去重(D5):★與本輪已存的某張逐位元相同 ⇒ ★不另存,★據實記一行。
    _seen_shots = {}
    _shot_skip = []

    def shot(pg, name):
        import hashlib
        E.shot(pg, name)
        path = os.path.join(E.SHOT, name + '.png')
        try:
            with open(path, 'rb') as _f:
                h = hashlib.sha256(_f.read()).hexdigest()
        except Exception:
            return
        if h in _seen_shots:
            try:
                os.remove(path)
            except Exception:
                pass
            _shot_skip.append('%s ⇒ 與【%s】逐位元相同,★沒有另存' % (name, _seen_shots[h]))
        else:
            _seen_shots[h] = name

    try:
        if not E.wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless='--headless' in sys.argv)
            try:
                import sim7_act1 as A1
                A1.REC = E.Rec()
                mid, _2, _3 = A1.run_act1(br)
                MID = int(mid)
                rep['model_id'] = MID
                print('Model = %s' % MID)

                pages, ctxs = {}, {}
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    c = br.new_context(viewport={'width': 1900, 'height': 1000})
                    pg = c.new_page()
                    E.login(pg, role)
                    ctxs[role], pages[role] = c, pg

                edit_url = '%s/ie-edit?model_id=%s&eolr=%s&segment=%s' % (
                    E.BASE, MID, EOLR, SEG)

                def open_edit(pg):
                    pg.goto(edit_url, wait_until='networkidle')
                    try:
                        pg.wait_for_selector('table.zt[data-zone]', timeout=15000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(700)

                def open_list(pg):
                    pg.goto(E.BASE + '/ie-list', wait_until='networkidle')
                    pg.wait_for_timeout(1400)

                def open_reviews(pg):
                    pg.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
                    try:
                        pg.wait_for_selector('#main', state='visible', timeout=12000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(700)

                # ══ 前置 · editor 真打兩道(★同一組資料的起點)══════════════════
                pe = pages['editor']
                bad = []
                for row in ROWS:
                    open_edit(pe)
                    z0 = S3.read_zone(pe, ZONE)
                    nr = [r for r in (z0['rows'] if z0 else []) if r['isnew']]
                    if not nr:
                        bad.append('沒有可填的新列')
                        break
                    seq = nr[-1]['seq']
                    for k, v in row.items():
                        ok, why = S3.type_cell(pe, ZONE, seq,
                                               S3.SRC_CLASS.get(k, 's-' + k), v)
                        if not ok:
                            bad.append((k, why))
                    pe.locator('#btn-save').click()
                    pe.wait_for_timeout(2200)
                rep['前置_打不進去的格'] = bad
                rep['前置_DB列數'] = E.qdb(
                    'SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                    (MID,))[0][0]
                dump()

                # ══ 第一輪 · ★未送審狀態:四個角色各問同一組問題 ═══════════════
                snap1 = {}
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    pg = pages[role]
                    open_edit(pg)
                    e = pg.evaluate(PAGE)
                    shot(pg, 'M7_1_%s_編輯頁_未送審' % role)
                    open_list(pg)
                    l = pg.evaluate(LIST)
                    shot(pg, 'M7_1b_%s_IE總表' % role)
                    open_reviews(pg)
                    r = pg.evaluate(REVIEWS)
                    shot(pg, 'M7_1c_%s_送審審核頁' % role)
                    snap1[role] = {'編輯頁': e, 'IE總表': l, '審核頁': r}
                rep['A_未送審_四角色'] = snap1
                dump()

                # ══ ★該擋的:三個數字(節點數 0 + API + DB 沒改)═════════════════
                #   ★逐角色打【同一支寫入 API】—— ★對照組 = editor(他該過)
                blocked = {}
                # ★★每個角色打【不一樣的值】—— ★同一個值打第二次,DB 本來就不會變,
                #   ★那會讓「DB 沒改」變成廢話(★恆綠)。
                vals = {'editor': 11, 'manager': 21, 'viewer': 31, 'admin': 41}
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    fp0 = _fp_full(MID)
                    st, body = E.api_as(
                        role, 'PUT', '/api/model/%s/ie_row' % MID,
                        {'eolr': EOLR, 'segment': SEG, 'zone': ZONE, 'seq': 1,
                         'allowance_pct': vals[role]})
                    fp1 = _fp_full(MID)
                    blocked[role] = {'PUT ie_row': st, '打的值': vals[role],
                                     'DB有沒有改': fp0 != fp1,
                                     'body': str(body)[:120]}
                rep['B_直呼寫入API'] = blocked
                # ★★對照組必須【真的動得了 DB】—— ★不然這一層是瞎的(★本輪就是這樣抓到的)
                rep['★B_基準_對照組editor寫得進去且指紋看得到'] = bool(
                    blocked['editor']['PUT ie_row'] == 200
                    and blocked['editor']['DB有沒有改'])
                dump()

                # ══ ★editor 不該看到:審核鈕 / 反審核 / 鎖定 ═══════════════════
                ed = snap1['editor']
                mg = snap1['manager']
                rep['★E1_editor看不到審核鈕與反審核'] = bool(
                    not ed['審核頁']['★審核鈕'] and not ed['審核頁']['★反審核鈕'])
                rep['★E2_editor看不到鎖定'] = bool(not ed['編輯頁']['★鎖定鈕'])
                # ★對照組:manager 在【同一輪】真的看得到那些東西(★不然這條是恆綠)
                rep['★E_對照組(manager同輪看得到)'] = {
                    'manager審核頁鈕': mg['審核頁']['★審核鈕'],
                    'manager明細鈕': mg['審核頁']['★反審核鈕'],
                    '★說明': '★這一格要在【送審之後】才會有東西 ⇒ 見 C 段複驗'}

                # ══ ★manager 不該看到:版本下拉框 / 編輯 IE 的入口 ══════════════
                rep['★M1_manager看不到版本下拉'] = bool(
                    not mg['編輯頁']['★版本下拉_看得見'])
                rep['★M2_manager沒有編輯IE的入口'] = bool(
                    mg['編輯頁']['可改格'] == 0 and not mg['編輯頁']['存檔鈕']
                    and blocked['manager']['PUT ie_row'] in (403, 405, 409)
                    and not blocked['manager']['DB有沒有改'])
                rep['★M_對照組(editor同輪)'] = {
                    'editor版本下拉看得見': ed['編輯頁']['★版本下拉_看得見'],
                    'editor可改格': ed['編輯頁']['可改格'],
                    'editor存檔鈕': ed['編輯頁']['存檔鈕'],
                    'editor PUT': blocked['editor']['PUT ie_row']}
                rep['★M_基準不為0'] = bool(
                    ed['編輯頁']['★版本下拉_看得見'] and ed['編輯頁']['可改格'] > 0
                    and blocked['editor']['PUT ie_row'] == 200)

                # ══ ★viewer:只能看,不得帶出資料 ═══════════════════════════════
                vw = snap1['viewer']
                rep['★V1_viewer只能看'] = bool(
                    vw['編輯頁']['可改格'] == 0 and not vw['編輯頁']['存檔鈕']
                    and blocked['viewer']['PUT ie_row'] in (403, 405, 409)
                    and not blocked['viewer']['DB有沒有改'])
                rep['★V2_viewer不得帶出資料'] = bool(not vw['IE總表']['★導出鈕'])
                rep['★V_對照組(editor同輪導出鈕)'] = ed['IE總表']['★導出鈕']

                # ══ admin:★逐項記錄(Jim 逐字「看得到什麼、能做什麼,逐項記錄」)═
                ad = snap1['admin']
                rep['D_admin逐項記錄'] = {
                    '編輯頁': ad['編輯頁'], 'IE總表': ad['IE總表'], '審核頁': ad['審核頁'],
                    '直呼寫入API': blocked['admin'],
                    '★說明': '★Jim 對 admin 只說【逐項記錄】,★沒有說要擋 ⇒ ★不判過不過'}
                dump()

                # ══ C 段 · ★送審 → 通過:★讓 manager 那幾顆鈕真的出現(對照組成立)══
                open_edit(pe)
                st_sub = None
                try:
                    with pe.expect_response(lambda r: '/review/submit' in r.url,
                                            timeout=20000) as ri:
                        pe.locator('#btn-submit-review').first.click()
                        try:
                            pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                            pe.locator('#atlas-dlg-ok').first.click()
                        except Exception:
                            pass
                    st_sub = ri.value.status
                except Exception as ex:
                    st_sub = str(ex)[:120]
                pe.wait_for_timeout(1500)

                snap2 = {}
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    pg = pages[role]
                    open_reviews(pg)
                    snap2[role] = pg.evaluate(REVIEWS)
                    shot(pg, 'M7_2_%s_送審後的審核頁' % role)
                rep['C_送審後_審核頁'] = {'送審http': st_sub, '四角色': snap2}

                # ★★這一次才判得準:manager 有鈕、editor 沒有(★同一輪、同一份資料)
                rep['★E1_editor看不到審核鈕與反審核'] = bool(
                    not snap2['editor']['★審核鈕'] and not snap2['editor']['★反審核鈕'])
                rep['★E1_基準不為0'] = bool(snap2['manager']['★審核鈕'])
                rep['★V3_viewer看不到審核鈕'] = bool(not snap2['viewer']['★審核鈕'])

                pm = pages['manager']
                st_ap = None
                try:
                    open_reviews(pm)
                    with pm.expect_response(lambda r: '/approve' in r.url,
                                            timeout=15000) as ri:
                        pm.locator('#panel-queue .qcard button:has-text("確認通過")'
                                   ).first.click()
                        try:
                            pm.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                            pm.locator('#atlas-dlg-ok').first.click()
                        except Exception:
                            pass
                    st_ap = ri.value.status
                except Exception as ex:
                    st_ap = str(ex)[:120]
                pm.wait_for_timeout(1800)

                snap3 = {}
                for role in ('editor', 'manager', 'viewer', 'admin'):
                    pg = pages[role]
                    open_edit(pg)
                    snap3[role] = pg.evaluate(PAGE)
                    shot(pg, 'M7_3_%s_通過後的編輯頁' % role)
                rep['C_通過後_編輯頁'] = {'通過http': st_ap, '四角色': snap3}
                # ★★viewer 逐字「只看得到鎖定版」:通過(=鎖定)之後他看得到那一版的內容
                rep['★V4_viewer看得到鎖定版的內容'] = bool(
                    snap3['viewer']['分區表數'] > 0 and snap3['viewer']['工序名'])
                rep['★V4_基準不為0'] = bool(snap3['editor']['工序名'])
                rep['★E2_editor看不到鎖定'] = bool(
                    not snap3['editor']['★鎖定鈕'] and not snap3['editor']['★解鎖鈕'])
                rep['★M1_manager看不到版本下拉'] = bool(
                    not snap3['manager']['★版本下拉_看得見'])
                rep['★M1_基準不為0'] = bool(snap3['editor']['★版本下拉_看得見'])
                dump()

                # ══ D 段 · ★viewer 逐字「★只★看得到鎖定版」的【只】那一半 ═══════
                #   ★上面只驗了【看得到鎖定版】;★而這一輪只有一個版本
                #   ⇒ ★★沒有第二版可以被他【不該】看到 ⇒ 基準 0 ⇒ 那一半量不到
                #   ⇒ ★∴ 先讓 editor 真按【另存新檔】做出一個【沒有通過的草稿版】
                stages0 = [list(r) for r in E.qdb(
                    'SELECT id, stage_name FROM model_ie_stage WHERE model_id=?', (MID,))]
                saveas_err = ''
                try:
                    open_edit(pe)
                    pe.locator('#btn-save-as').first.click()
                    A1.dlg_prompt(pe, 'M7V2')
                    pe.wait_for_timeout(2200)
                except Exception as ex:
                    saveas_err = str(ex)[:150]
                stages1 = [list(r) for r in E.qdb(
                    'SELECT id, stage_name FROM model_ie_stage WHERE model_id=?', (MID,))]
                new_ids = [s[0] for s in stages1 if s[0] not in [x[0] for x in stages0]]
                v2 = new_ids[0] if new_ids else None
                appr = E.qdb('SELECT stage_id FROM model_ie_stage_approved'
                             ' WHERE model_id=?', (MID,))
                locked_sid = appr[0][0] if appr else None

                seen = {}
                for role in ('viewer', 'editor'):
                    pg = pages[role]
                    open_edit(pg)
                    seen[role] = pg.evaluate(
                        """() => {const s = document.getElementById('stage-sel');
                          return s ? {n: s.options.length,
                                      opts: Array.from(s.options).map(
                                        o => ({v: o.value,
                                               t: (o.text||'').trim()}))}
                                   : {n: -1, opts: []};}""")
                    shot(pg, 'M7_4_%s_有了第二版之後的版本下拉' % role)
                api = {}
                for role in ('viewer', 'editor'):
                    st, _b = E.api_as(role, 'GET',
                                      '/api/model/%s/ie?eolr=%s&segment=%s&stage_id=%s'
                                      % (MID, EOLR, SEG, v2))
                    api[role] = st
                rep['D_viewer只看得到鎖定版'] = {
                    '另存例外': saveas_err or '無', '版本表(前)': stages0,
                    '版本表(後)': stages1, '★草稿版id': v2, '★鎖定版id': locked_sid,
                    'viewer下拉': seen.get('viewer'), 'editor下拉(對照組)': seen.get('editor'),
                    '直呼API指名草稿版': api}
                # ★★基準:★真的做出了第二版、★而且它不是鎖定的那一版
                rep['★V5_基準不為0'] = bool(
                    v2 is not None and locked_sid is not None and v2 != locked_sid
                    and (seen.get('editor') or {}).get('n', 0) >= 2)
                # ★★判準:viewer 的下拉★列不到草稿版,★或 API 指名它被擋;
                #   ★而【對照組 editor】同一版看得到 ⇒ ★不是大家都被擋
                v_opts = [o['v'] for o in (seen.get('viewer') or {}).get('opts', [])]
                rep['★V5_viewer只看得到鎖定版'] = bool(
                    rep['★V5_基準不為0']
                    and (str(v2) not in v_opts
                         or api.get('viewer') in (403, 405, 409))
                    and api.get('editor') == 200)
                dump()
            finally:
                br.close()
    finally:
        E.stop_server(srv)

    rep['截圖_沒有另存的(與別張逐位元相同)'] = _shot_skip
    rep['截圖_實際留下幾張'] = len(_seen_shots)

    ks = [k for k in rep if k.startswith('★') and '基準' not in k
          and '對照組' not in k]
    ok = [k for k in ks if rep[k]]
    bad2 = [k for k in ks if not rep[k]]
    print('\n===== M-7 逐條 =====')
    for k in sorted(ks):
        print('%s %s' % ('過  ' if rep[k] else '★不過', k))
    for k in sorted([k for k in rep if k.startswith('★') and '基準' in k]):
        print('%s %s' % ('基準OK' if rep[k] else '★基準=0(恆綠)', k))
    print('過 %d · ★不過 %d' % (len(ok), len(bad2)))
    print('明細:%s' % OUT)
    dump()
    return 0 if not bad2 else 1


if __name__ == '__main__':
    sys.exit(main())
