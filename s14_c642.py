# -*- coding: utf-8 -*-
r"""★C-642 · ★【切版本之後送審送不出去】的第一段:★只量不改(D1 真畫面)。

★上一段(C-641)實得:editor 用版本下拉切回初版後按【送審】——★鈕按得到也按下去了,
  ★而 `/review/submit` 15 秒內★一次都沒發出,★狀態列是一句存檔失敗(樂觀鎖 409)。
★機制已在 SESSION_20260818_2250_RUN7 十節實查完:
  `submitReview()` = `if(!(await _flushBeforeStructural())) return;`
  `_flushBeforeStructural()` = `if(!gridDirty()) return true; return await saveAll()===true;`
★★本段要量的是【為什麼那一刻 gridDirty() 是真、★哪一格與 SHEET 對不上】——
  ★逐格印出來(D6 衍生判準:★不要只印 true/false)。

★★量法紀律
  ① ★探針只【讀】:用【頁面自己的】`colOfInput`／`POST_PREFIX`／`ALLOWANCE_DEFAULT`
     反查欄名 —— ★不另抄一份對照表(抄一份就是 D-42 的第二份表述)。
  ② ★★`READONLY`／`PENDING`／`LOCKED`／`STAGE_ID` 是 `let` 宣告 ⇒ ★★不在 window 上。
     ★C-641 的探針寫 `window.READONLY`,★取到的一律是 undefined ⇒ 印出來的 False
     ★是【探針的產物】,★不是實得。★這裡改用【裸名】讀 global lexical binding。
  ③ ★把每一個 `/api/...` 寫入請求的【post body】原樣記下來 —— ★要看得見它有沒有帶 stage_id。
"""
import json

import sim7_env as E
from s14_roles import _shot_el

# ★逐格探針:★用頁面自己的反查(不另抄一份);★只讀,不改 DOM
DIRTY_PROBE = r"""() => {
  const zr = {};
  (SHEET && SHEET.zones || []).forEach(z => { zr[z.zone] = {};
    (z.rows || []).forEach(r => { zr[z.zone][r.seq] = r; }); });
  const same = (a, b) => {
    const x = (a === null || a === undefined) ? '' : String(a).trim();
    const y = (b === null || b === undefined) ? '' : String(b).trim();
    if (x === y) return true;
    const nx = parseFloat(x), ny = parseFloat(y);
    return x !== '' && y !== '' && !isNaN(nx) && !isNaN(ny) && nx === ny;
  };
  const bad = [];
  document.querySelectorAll('tr[data-zone][data-seq]').forEach(tr => {
    const r = (zr[tr.dataset.zone] || {})[parseInt(tr.dataset.seq, 10)];
    tr.querySelectorAll('input:not([disabled])').forEach(el => {
      const v = (el.value || '').trim();
      const c0 = (el.className || '').split(/\s+/)[0];
      if (!r) {
        if (v !== '') bad.push({zone: tr.dataset.zone, seq: tr.dataset.seq, cls: c0,
                                key: '(this row is not in SHEET)', base: null, val: v,
                                why: 'blank-new-row has text'});
        return;
      }
      const key = colOfInput({className: c0}) ||
                  (c0.indexOf(POST_PREFIX.std) === 0 ? postKeyOf(c0) + '_std' : null) ||
                  (c0.indexOf(POST_PREFIX.act) === 0 ? postKeyOf(c0) + '_act' : null);
      if (!key) return;
      let base = r[key];
      const missing = !(key in r);
      if (key === 'allowance_pct' && (base === null || base === undefined || base === ''))
        base = ALLOWANCE_DEFAULT;
      if (!same(base, v)) bad.push({zone: tr.dataset.zone, seq: tr.dataset.seq, cls: c0,
                                    key: key, base: base, val: v,
                                    why: missing ? 'SHEET has no such key'
                                                 : 'SHEET has the key but value differs'});
    });
  });
  return {dirty: gridDirty(), n_bad: bad.length, cells: bad.slice(0, 40),
          stage_id: STAGE_ID,
          n_stage_opt: (document.getElementById('stage-sel') || {}).length || 0,
          seg: SEG, eolr: EOLR, readonly: READONLY, pending: PENDING, locked: LOCKED,
          n_rows_dom: document.querySelectorAll('tr[data-zone][data-seq]').length,
          n_rows_sheet: (SHEET && SHEET.zones || []).reduce(
              (a, z) => a + (z.rows || []).length, 0),
          sheet_stage_id: (SHEET || {}).stage_id};
}"""


def _msg(pg):
    return pg.evaluate("() => {const m = document.getElementById('msg');"
                       " return m ? (m.innerText || '').trim().slice(0, 260) : null;}")


def act19(br, rec):
    """★只量不改:★切版本那一刻 + 送審那一刻的【逐格 dirty】與【請求 body】。"""
    import s14_run as R
    import s3_verify as S3
    import sim7_act1 as A1
    A1.REC = rec
    out = []
    mid, _m2, _m3 = A1.run_act1(br)
    MID = int(mid)
    ZS, ZONE = 'stitching', '針車主流'
    NET = []                                       # ★每一個寫入請求的 body 原樣

    def watch(pg):
        def on_req(rq):
            if rq.method in ('POST', 'PUT', 'DELETE') and '/api/' in rq.url:
                try:
                    body = rq.post_data or ''
                except Exception:
                    body = '(read failed)'
                NET.append({'m': rq.method, 'url': rq.url.split('/api/')[-1],
                            'body': body[:400]})

        def on_res(rs):
            if rs.request.method in ('POST', 'PUT', 'DELETE') and '/api/' in rs.url:
                for it in reversed(NET):
                    if it.get('url') == rs.url.split('/api/')[-1] and 'status' not in it:
                        it['status'] = rs.status
                        try:
                            it['resp'] = rs.text()[:300]
                        except Exception:
                            it['resp'] = '(read failed)'
                        break

        pg.on('request', on_req)
        pg.on('response', on_res)

    def open_edit(p):
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, ZS),
               wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    def newseq(p):
        z = S3.read_zone(p, ZONE)
        nr = [r for r in (z['rows'] if z else []) if r['isnew']]
        return nr[-1]['seq'] if nr else None

    def type_row(p, nt, nm):
        sq = newseq(p)
        S3.type_cell(p, ZONE, sq, 'nt', nt)
        S3.type_cell(p, ZONE, sq, 'ap', 10)
        S3.type_cell(p, ZONE, sq, 'pn', nm)
        R._save(p)
        p.reload(wait_until='networkidle')
        p.wait_for_selector('table.zt[data-zone]', timeout=15000)

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    watch(pe)
    E.login(pe, 'editor')
    open_edit(pe)
    for nt, nm in ((30, '送審甲'), (45, '送審乙'), (60, '送審丙')):
        type_row(pe, nt, nm)

    # ★★M-0 ★三道存完、剛 reload 過 ⇒ ★這一刻【應該】不 dirty(★沒有這一格就沒有基準)
    m0 = pe.evaluate(DIRTY_PROBE)
    # ★★D5:M-0 與 M-2 的【表格】本來就一樣(★都是初版那三道)⇒ 只拍表格會逐位元相同,
    #   ★而那兩張就對那兩步不構成證據。★兩步真正的差別在【工具列】——
    #   M-0 版本下拉只有 1 個選項;M-2 有 2 個且選中初版、狀態列多一句「已儲存 4 道」。
    #   ⇒ ★這兩步改拍【含工具列的整頁】,★不是拍表格。
    E.shot(pe, 'S14_C642_M0_初版三道存完_含工具列')

    # ── 另存新檔【草稿版】+ 多打一道 ⇒ 它是最新那一版 ─────────────────────────
    saveas_note = ''
    try:
        pe.locator('#btn-save-as').first.click()
        pe.wait_for_selector('#atlas-dlg-ok', timeout=5000)
        pe.locator('#atlas-dlg input').first.click()
        pe.keyboard.type('草稿版', delay=5)
        pe.locator('#atlas-dlg-ok').first.click()
        pe.wait_for_function(
            "() => document.querySelectorAll('#stage-sel option').length >= 2", timeout=15000)
        pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
        sq = newseq(pe)
        S3.type_cell(pe, ZONE, sq, 'nt', 90)
        S3.type_cell(pe, ZONE, sq, 'ap', 10)
        S3.type_cell(pe, ZONE, sq, 'pn', '草稿丁')
        R._save(pe)
        pe.wait_for_function(
            "n => Array.from(document.querySelectorAll('table.zt tbody :is(input,select).pn'))"
            ".map(x => x.value).indexOf(n) >= 0", arg='草稿丁', timeout=10000)
    except Exception as ex:
        saveas_note = str(ex)[:180]

    # ★★M-1 ★草稿丁存完(saveAll 內部已 load())⇒ ★這一刻 dirty 是不是真?
    m1 = pe.evaluate(DIRTY_PROBE)
    m1_msg = _msg(pe)
    _shot_el(pe, 'table.zt[data-zone="%s"]' % ZONE, 'S14_C642_M1_草稿版四道存完')

    # ── ★★切版本回【初版】:★量【切的那一刻】發生什麼 ────────────────────────
    n_net_before = len(NET)
    first = pe.evaluate("() => Array.from(document.querySelectorAll('#stage-sel option'))"
                        ".filter(o => (o.textContent||'').indexOf('初版') >= 0)"
                        ".map(o => ({v: o.value, t: o.textContent}))")
    sid_before = m1.get('stage_id')
    if first:
        pe.locator('#stage-sel').first.select_option(first[0]['v'])
        try:
            pe.wait_for_function("v => String(STAGE_ID) === String(v)",
                                 arg=first[0]['v'], timeout=8000)
        except Exception:
            pass
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    m2 = pe.evaluate(DIRTY_PROBE)
    m2_msg = _msg(pe)
    switch_net = NET[n_net_before:]
    E.shot(pe, 'S14_C642_M2_切回初版之後_含工具列')

    # ── ★★送審:★量它到底有沒有發出 /review/submit ────────────────────────────
    n_net_sub = len(NET)
    sub_sent = False
    try:
        with pe.expect_response(lambda r: '/review/submit' in r.url, timeout=12000):
            pe.locator('#btn-submit-review').first.click()
            try:
                pe.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        sub_sent = True
    except Exception:
        pass
    pe.wait_for_timeout(1200)
    m3 = pe.evaluate(DIRTY_PROBE)
    m3_msg = _msg(pe)
    sub_net = NET[n_net_sub:]
    _shot_el(pe, '.top', 'S14_C642_M3_按完送審的狀態列')
    ce.close()

    # ── ★DB 那一頭:★每一版在該分區有幾道、★待審那一版是誰 ────────────────────
    stages = E.qdb("SELECT id, COALESCE(stage_name,''), COALESCE(is_approved,0) "
                   'FROM model_ie_stage WHERE model_id=? ORDER BY id', (MID,))
    per_stage = [(s[0], s[1], E.qdb(
        'SELECT COUNT(*) FROM model_ie_process WHERE model_id=? AND stage_id=? '
        'AND segment=? AND zone=?', (MID, s[0], ZS, ZONE))[0][0]) for s in stages]
    # ★★C-643:★送審那一列記的是【哪一版】—— ★`model_stage_id`(M045)與名字都要是畫面那一版
    pend = E.qdb("SELECT id, stage_id, model_stage_id, COALESCE(stage_name,'') "
                 "FROM ie_review WHERE status='pending' ORDER BY id DESC LIMIT 1")
    scr_sid = m3.get('stage_id')                     # ★按送審那一刻畫面上停的那一版
    scr_name = E.qdb('SELECT stage_name FROM model_ie_stage WHERE id=?', (scr_sid,))
    scr_name = scr_name[0][0] if scr_name else None
    rec_msid = pend[0][2] if pend else None
    rec_sname = pend[0][3] if pend else None
    latest_sid = E.qdb('SELECT MAX(id) FROM model_ie_stage WHERE model_id=?', (MID,))[0][0]
    # ★★D4:★基準要成立 —— ★畫面那一版 ★不能是最新那一版,★不然「記對」與「記成最新」一樣
    base_ok = (scr_sid is not None and latest_sid is not None
               and str(scr_sid) != str(latest_sid))
    ok_m4 = bool(base_ok and pend and str(rec_msid) == str(scr_sid)
                 and rec_sname == scr_name)
    rec.add('C642切版送審', 'M-4', '過' if ok_m4 else ('不過' if base_ok else '未取得證據'),
            '★基準:按送審那一刻畫面停在 stage_id=%s(「%s」)、★最新那一版 stage_id=%s '
            '⇒ ★畫面那一版 ≠ 最新 = %s;'
            '★★`ie_review` 實得:model_stage_id=%s(要 %s)、stage_name=%r(要 %r)、'
            'stage_id(header 路那一欄)=%s'
            % (scr_sid, scr_name, latest_sid, base_ok, rec_msid, scr_sid,
               rec_sname, scr_name, (pend[0][1] if pend else None)))

    def _cells(m):
        return '\n'.join('     · 分區 %s 第 %s 道 class=%s 欄=%s ★SHEET=%r ★畫面=%r(%s)'
                         % (c['zone'], c['seq'], c['cls'], c['key'], c['base'], c['val'],
                            c.get('why', '')) for c in m.get('cells', [])) or '     ·(沒有對不上的格)'

    ok = (m2.get('dirty') is False and sub_sent)
    rec.add('C642切版送審', 'M-1', '過' if ok else '不過',
            '★M-0(三道存完)dirty=%s／對不上 %d 格;★M-1(草稿丁存完)dirty=%s／%d 格;'
            '★★M-2(切回初版之後)dirty=%s／%d 格、STAGE_ID %s → %s(SHEET 那一版=%s);'
            '★★送審有沒有發出 /review/submit = %s;★狀態列「%s」;'
            '★切版本那一刻發出的請求 %s;★送審那一步發出的請求 %s'
            % (m0.get('dirty'), m0.get('n_bad'), m1.get('dirty'), m1.get('n_bad'),
               m2.get('dirty'), m2.get('n_bad'), sid_before, m2.get('stage_id'),
               m2.get('sheet_stage_id'), sub_sent, m3_msg,
               json.dumps(switch_net, ensure_ascii=False)[:700],
               json.dumps(sub_net, ensure_ascii=False)[:700]))

    out.append('### ★C-642 第一段(★只量不改):★切版本→送審 逐格量測')
    out.append('```')
    for tag, m, mg in (('M-0 初版三道存完', m0, None), ('M-1 草稿版四道存完', m1, m1_msg),
                       ('M-2 ★切回初版之後', m2, m2_msg), ('M-3 按完送審之後', m3, m3_msg)):
        out.append('★%s:dirty=%s／對不上 %d 格;STAGE_ID=%s;SHEET 那一版=%s;'
                   'DOM 列 %s／SHEET 列 %s;READONLY=%s PENDING=%s LOCKED=%s'
                   % (tag, m.get('dirty'), m.get('n_bad'), m.get('stage_id'),
                      m.get('sheet_stage_id'), m.get('n_rows_dom'), m.get('n_rows_sheet'),
                      m.get('readonly'), m.get('pending'), m.get('locked')))
        out.append(_cells(m))
        if mg:
            out.append('     ★狀態列「%s」' % mg)
    out.append('★★送審有沒有發出 /review/submit = %s' % sub_sent)
    out.append('★★切版本那一刻發出的請求:')
    for it in switch_net:
        out.append('     · %s %s HTTP %s body=%s resp=%s'
                   % (it['m'], it['url'], it.get('status'), it['body'], it.get('resp')))
    out.append('★★送審那一步發出的請求:')
    for it in sub_net:
        out.append('     · %s %s HTTP %s body=%s resp=%s'
                   % (it['m'], it['url'], it.get('status'), it['body'], it.get('resp')))
    out.append('★DB:每一版在【%s】有幾道 → %s' % (ZONE, per_stage))
    out.append('★★C-643 送審記到哪一版:★畫面停在 stage_id=%s(「%s」)、最新那一版 %s'
               % (scr_sid, scr_name, latest_sid))
    out.append('   ★`ie_review` 實得:model_stage_id=%s(要 %s)／stage_name=%r(要 %r)／'
               'stage_id(header 路)=%s ⇒ ★M-4 = %s'
               % (rec_msid, scr_sid, rec_sname, scr_name,
                  (pend[0][1] if pend else None), '過' if ok_m4 else '不過'))
    if saveas_note:
        out.append('★另存新檔那一步的例外:%s' % saveas_note)
    out.append('```')
    # ★★C-751:★落檔改走 `s14_run.write_result()` —— ★同一支、★同一套切節規則。
    #   ★病史:★這裡本來是 `open(..., 'a')` **追加**,★而 `out` 的第一行是 `### `(三級)
    #     ⇒ ★★這一段的結果會落進【當時的最後一節】裡面(★C-750 實得:落進「幕 2」),
    #     ★重跑則一直往下疊 —— ★★而 `s14_run.py` 的 `HEAD` 自己寫著
    #     「同一幕重跑 ⇒ 就地取代那一節,不追加(否則讀的人分不出哪一份是最後那一次)」。
    #   ★★不自己發明寫法:★`R` 就是本函式開頭已經 import 的那一支 `s14_run`。
    R.write_result('★C-642 · 切版本→送審 逐格量測(★只量不改)· M-1 ~ M-4', out)
    print('\n'.join(out))
    return 0 if (ok and ok_m4) else 1
