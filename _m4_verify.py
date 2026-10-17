# -*- coding: utf-8 -*-
r"""M-4 · 合併 / 解除 / 改合計人數。★只量不改。

Jim 逐字(M-4):
  實際人數格旁「合」-> 列出該分區所有工序 -> 勾選 -> 填合計人數
  合併後排在一起、序號不重編、實際人數合併成一格
  分區小計 = 未入群 + 各群合計(群只算一次);理論人數與標時一格不動
  合計人數旁「解除」-> 各道逐格回到合併前;序號不重排
  判準四件:可併 / 可解除 / 按鈕位置對 / 名稱就是「合」與「解除」
"""
import json
import os
import tempfile  # noqa: E402  E2:測試產物預設改暫存區
import sys

import sim7_env as E
import s3_verify as S3

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ZONE = '裁斷機'
# ★這一區★沒有【工序名】欄(★只有部件名)—— ★實得:三個環境掃出來的
#   input class 都只有 `part`。★挑選清單的名稱欄本來就會退到部件名。
# ★三道:實際人數 3 / 4 / 5 —— ★都不為 0(K=0 是恆綠,骨架二⑤)
ROWS = [
    {'mat_cat': 'PU', 'part_name': '鞋面A',
     'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 3},
    {'mat_cat': 'PU', 'part_name': '鞋面B',
     'layers_per_cut': 5, 'qty_per_pair': 2, 'cut_per_hour': 240,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 4},
    {'mat_cat': 'PU', 'part_name': '鞋面C',
     'layers_per_cut': 6, 'qty_per_pair': 1, 'cut_per_hour': 360,
     'interlock_cut': 2, 'allowance_pct': 12, 'actual_operators': 5},
]

# ── ★按鈕位置:★「合」在不在【實際人數那一格】裡面 ────────────────────────
BTN_POS = r"""(z) => {
  const t = document.querySelector('table.zt[data-zone="'+CSS.escape(z)+'"]');
  if(!t) return {err:'沒有這個分區'};
  const out = [];
  t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])').forEach(tr => {
    const b = tr.querySelector('button.btn-merge-row');
    if(!b) { out.push({seq:tr.dataset.seq, btn:false}); return; }
    const td = b.closest('td');
    out.push({seq: tr.dataset.seq, btn:true,
      text: (b.textContent||'').trim(),
      visible: b.offsetParent !== null,
      同格有實際人數input: !!(td && td.querySelector(':is(input,select).ac')),
      格內input的class: td ? [...td.querySelectorAll('input,select')].map(i=>i.className) : []});
  });
  return {rows: out};
}"""

UNMERGE_POS = r"""(z) => {
  const t = document.querySelector('table.zt[data-zone="'+CSS.escape(z)+'"]');
  if(!t) return {err:'沒有這個分區'};
  const out = [];
  t.querySelectorAll('td[data-group-cell]').forEach(td => {
    const b = td.querySelector('button.btn-unmerge');
    out.push({gid: td.getAttribute('data-group-cell'),
      rowspan: td.getAttribute('rowspan'),
      格內有合計人數input: !!td.querySelector(':is(input,select).ghc'),
      合計人數值: (td.querySelector(':is(input,select).ghc')||{}).value,
      解除鈕: !!b, text: b ? (b.textContent||'').trim() : '',
      visible: b ? (b.offsetParent !== null) : false});
  });
  return {cells: out};
}"""

# ── ★整張表的形狀:DOM 順序 / 序號 / 每列有沒有實際人數格 / 理論人數與標時 ──
SHAPE = r"""(z) => {
  const t = document.querySelector('table.zt[data-zone="'+CSS.escape(z)+'"]');
  if(!t) return {err:'沒有這個分區'};
  const rows = [...t.querySelectorAll('tbody tr[data-seq]:not([data-newrow])')]
    .map((tr,i) => ({
      dom: i, seq: tr.dataset.seq,
      有實際人數格: !!tr.querySelector(':is(input,select).ac'),
      實際人數: (tr.querySelector(':is(input,select).ac')||{}).value,
      標時: (tr.querySelector(':is(input,select).nt')||{}).value,
      標準工時: ((tr.querySelector('.st-out')||{}).textContent ||
                (tr.querySelector(':is(input,select).st-out')||{}).value || ''),
      理論人數: ((tr.querySelector('.th-out')||{}).textContent ||
                (tr.querySelector(':is(input,select).th-out')||{}).value || '')}));
  const acTd = t.querySelectorAll('td[data-group-cell]').length;
  const zac = document.querySelector('td[data-zone-ac="'+CSS.escape(z)+'"]');
  const zth = document.querySelector('td[data-zone-th="'+CSS.escape(z)+'"]');
  return {rows: rows, 群格數: acTd,
          分區實際人數小計: zac ? zac.textContent.trim() : null,
          分區理論人數小計: zth ? zth.textContent.trim() : null};
}"""

PICKER = r"""() => {
  const m = document.getElementById('merge-pick-mask');
  if(!m) return {open:false};
  const rs = [...m.querySelectorAll('tr[data-mpick-seq]')].map(tr => ({
    seq: tr.getAttribute('data-mpick-seq'),
    checked: !!(tr.querySelector(':is(input,select).mpick-ck')||{}).checked,
    name: (tr.querySelector('.mpick-name')||{}).textContent,
    act: (tr.querySelector('.mpick-act')||{}).textContent}));
  const e = document.getElementById('merge-pick-err');
  return {open:true, title:(document.getElementById('merge-pick-title')||{}).textContent,
          rows: rs, 有合計人數欄: !!document.getElementById('merge-pick-hc'),
          err: (e && e.style.display!=='none') ? (e.textContent||'') : ''};
}"""

DLG = r"""() => {
  const m = document.getElementById('atlas-dlg-mask');
  if(!m) return {open:false};
  return {open:true, title:(document.getElementById('atlas-dlg-title')||{}).textContent||'',
          msg:(document.getElementById('atlas-dlg-msg')||{}).textContent||''};
}"""


def groups(mid):
    return [list(r) for r in E.qdb(
        'SELECT g.id, g.segment, g.zone, g.seqs, h.eolr, h.headcount '
        'FROM model_ie_process_group g '
        'LEFT JOIN model_ie_group_headcount h ON h.group_id=g.id '
        'WHERE g.model_id=? ORDER BY g.id, h.eolr', (mid,))]


def acts(mid, eolr):
    return [list(r) for r in E.qdb(
        'SELECT p.seq, a.actual_operators FROM model_ie_row_actual a '
        'JOIN model_ie_process p ON p.id=a.row_id '
        'WHERE p.model_id=? AND a.eolr=? ORDER BY p.seq', (mid, eolr))]


def main():
    kv, log = E.seed()
    if kv is None:
        print('種不了帳號\n' + log[-800:])
        return 2
    print('隔離庫種子:%s' % kv)
    srv = E.start_server()
    rep = {}
# E2(2026-10-17 統籌紅線):測試產物預設不得寫進資料中心 ⇒ 沒設 SMARTPN_TEST_OUT 時落在暫存區
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(tempfile.gettempdir(), 'smartpn_test_out')), '_m4_verify_out.json')

    def dump():
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)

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
                print('真畫面建好 Model:%s' % mid)
                rep['model_id'] = mid

                ce = br.new_context(viewport={'width': 1900, 'height': 1080})
                ed = ce.new_page()
                E.login(ed, 'editor')
                url = '%s/ie-edit?model_id=%s&eolr=60&segment=cutting' % (E.BASE, mid)

                # ══ 佈置 · 逐格填三道(★真畫面逐字元打) ═══════════════════
                bad = []
                for i, row in enumerate(ROWS):
                    ed.goto(url, wait_until='networkidle')
                    ed.wait_for_timeout(1500)
                    z0 = S3.read_zone(ed, ZONE)
                    nr = [r for r in z0['rows'] if r['isnew']]
                    if not nr:
                        bad.append((i, '沒有可填的新列'))
                        break
                    seq = nr[-1]['seq']
                    for k, v in row.items():
                        ok, why = S3.type_cell(ed, ZONE, seq,
                                               S3.SRC_CLASS.get(k, 's-' + k), v)
                        if not ok:
                            bad.append((i, k, why))
                    ed.locator('#btn-save').click()
                    ed.wait_for_timeout(2200)
                rep['0_佈置_打不進去的格'] = bad
                ed.goto(url, wait_until='networkidle')
                ed.wait_for_timeout(1800)
                rep['0_佈置_DB實際人數'] = acts(mid, 60)

                # ══ 合併【之前】的形狀(★基準) ═══════════════════════════
                rep['1_合併前_形狀'] = ed.evaluate(SHAPE, ZONE)
                rep['1_合併前_合鈕位置'] = ed.evaluate(BTN_POS, ZONE)
                E.shot(ed, 'M4_1_合併前')

                # ══ 判準:名稱與位置 ═════════════════════════════════════
                bp = rep['1_合併前_合鈕位置'].get('rows', [])
                rep['★條4a_合鈕在實際人數格裡'] = (
                    bool(bp) and all(r.get('btn') and r.get('同格有實際人數input')
                                     for r in bp))
                rep['★條3a_合鈕的字就是「合」'] = (
                    sorted({r.get('text', '') for r in bp}) == ['合'])
                rep['1_合鈕的字'] = sorted({r.get('text', '') for r in bp})

                # ══ 條 1 · 可併:點「合」→ 清單 → 勾選 → 填合計人數 ══════
                seqs = [r['seq'] for r in rep['1_合併前_形狀']['rows']]
                s1 = seqs[0]
                mb = ed.locator('table.zt[data-zone="%s"] tr[data-seq="%s"] '
                                'button.btn-merge-row' % (ZONE, s1)).first
                S3.bring_into_view(ed, mb)
                mb.click()
                ed.wait_for_timeout(700)
                pk = ed.evaluate(PICKER)
                rep['2_清單'] = pk
                rep['2_清單列數'] = len(pk.get('rows', []))
                rep['2_該分區工序數'] = len(seqs)
                rep['★條1a_清單列出該分區所有工序'] = (
                    bool(pk.get('open')) and len(pk.get('rows', [])) == len(seqs))
                rep['★條1b_被按的那一列預設勾起來'] = any(
                    r['seq'] == s1 and r['checked'] for r in pk.get('rows', []))
                E.shot(ed, 'M4_2_合_挑選清單')
                # ★★勾【第三列】而不是第二列 —— ★第 1、2 道本來就相鄰,
                #   ★拿它們來量「合併後排在一起」是★恆綠(骨架二⑤:K=0 是恆綠)。
                #   ★實得:拿掉 `orderRowsByGroup` 這個突變★不翻紅 ⇒ 判準當時沒在量事情。
                #   ★改成 1+3(★中間夾著沒入群的第 2 道)⇒ ★不搬就排不在一起。
                ed.locator(':is(input,select).mpick-ck[data-mpick="%s"]' % seqs[2]).check()
                ed.locator('#merge-pick-hc').fill('5')
                E.shot(ed, 'M4_2b_勾兩道_填合計人數5')
                ed.locator('#merge-pick-ok').click()
                ed.wait_for_timeout(2500)
                rep['3_合併後_DB群'] = groups(mid)
                rep['★條1c_可併'] = bool(rep['3_合併後_DB群'])

                # ══ 條 2 · 合併後的形狀 ═════════════════════════════════
                rep['3_合併後_形狀'] = ed.evaluate(SHAPE, ZONE)
                rep['3_合併後_解除鈕'] = ed.evaluate(UNMERGE_POS, ZONE)
                E.shot(ed, 'M4_3_合併後')
                a0 = rep['1_合併前_形狀']['rows']
                a1 = rep['3_合併後_形狀']['rows']
                rep['★條2a_序號不重編'] = (sorted([r['seq'] for r in a0], key=int) ==
                                            sorted([r['seq'] for r in a1], key=int))
                gseq = {str(s1), str(seqs[2])}
                pos = sorted(r['dom'] for r in a1 if r['seq'] in gseq)
                rep['3_群內兩道的DOM位置'] = pos
                rep['★條2b_合併後排在一起'] = (len(pos) == 2 and pos[1] - pos[0] == 1)
                rep['★條2c_實際人數合併成一格'] = (
                    rep['3_合併後_形狀']['群格數'] == 1 and
                    all(not r['有實際人數格'] for r in a1 if r['seq'] in gseq))
                b4 = {r['seq']: (r['標時'], r['理論人數'], r['標準工時']) for r in a0}
                af = {r['seq']: (r['標時'], r['理論人數'], r['標準工時']) for r in a1}
                rep['★條2d_理論人數與標時一格不動'] = (b4 == af)
                rep['3_理論與標時_前'] = b4
                rep['3_理論與標時_後'] = af

                # ══ 條 5 · 分區小計 = 未入群 + 各群合計(群只算一次) ══════
                ungrouped = [float(r['實際人數']) for r in a1
                             if r['seq'] not in gseq and (r['實際人數'] or '').strip()]
                rep['5_未入群的實際人數'] = ungrouped
                rep['5_群的合計人數'] = 5.0
                rep['5_應得小計'] = sum(ungrouped) + 5.0
                rep['5_畫面小計'] = rep['3_合併後_形狀']['分區實際人數小計']
                try:
                    rep['★條5_分區小計對'] = abs(
                        float(rep['5_畫面小計']) - rep['5_應得小計']) < 1e-6
                except Exception:
                    rep['★條5_分區小計對'] = False

                # ══ 條 6 · 改合計人數 5 → 8 ═════════════════════════════
                hc = ed.locator('td[data-group-cell] :is(input,select).ghc').first
                S3.bring_into_view(ed, hc)
                hc.click()
                ed.keyboard.press('Control+A')
                # ★改成9不是8：未入群 4 + 8 = 12，而解除後 3+4+5 也是 12
                #   ⇒ ★條7d會在【解除根本沒生效】的情況下也維持綠（撞值恆綠）。
                #   4+9 = 13 ≠ 12 ⇒ 三個數字彼此不同。
                ed.keyboard.type('9', delay=20)
                ed.keyboard.press('Tab')
                ed.wait_for_timeout(2500)
                rep['6_改後_DB群'] = groups(mid)
                rep['6_改後_DB實際人數'] = acts(mid, 60)
                sh6 = ed.evaluate(SHAPE, ZONE)
                rep['6_改後_畫面小計'] = sh6['分區實際人數小計']
                rep['6_改後_應得小計'] = sum(ungrouped) + 9.0
                E.shot(ed, 'M4_4_改合計人數8')
                try:
                    rep['★條6a_改合計人數後小計跟著變'] = abs(
                        float(sh6['分區實際人數小計']) - rep['6_改後_應得小計']) < 1e-6
                except Exception:
                    rep['★條6a_改合計人數後小計跟著變'] = False
                rep['★條6b_群內各道實際人數一字不動'] = (
                    rep['6_改後_DB實際人數'] == rep['0_佈置_DB實際人數'])

                # ══ 條 7 · 可解除 ═══════════════════════════════════════
                uc = rep['3_合併後_解除鈕'].get('cells', [])
                rep['1_解除鈕的字'] = sorted({c.get('text', '') for c in uc})
                rep['★條3b_解除鈕的字就是「解除」'] = (
                    sorted({c.get('text', '') for c in uc}) == ['解除'])
                rep['★條4b_解除鈕在合計人數格裡'] = (
                    bool(uc) and all(c.get('解除鈕') and c.get('格內有合計人數input')
                                     for c in uc))
                ub = ed.locator('td[data-group-cell] button.btn-unmerge').first
                S3.bring_into_view(ed, ub)
                ub.click()
                ed.wait_for_timeout(800)
                rep['7_解除確認框'] = ed.evaluate(DLG)
                if rep['7_解除確認框'].get('open'):
                    ed.locator('#atlas-dlg-ok').click()
                ed.wait_for_timeout(2500)
                rep['7_解除後_DB群'] = groups(mid)
                rep['★條7a_可解除'] = (not rep['7_解除後_DB群'])
                sh7 = ed.evaluate(SHAPE, ZONE)
                rep['7_解除後_形狀'] = sh7
                E.shot(ed, 'M4_5_解除後')
                rep['7_解除後_DB實際人數'] = acts(mid, 60)
                rep['★條7b_各道逐格回到合併前'] = (
                    rep['7_解除後_DB實際人數'] == rep['0_佈置_DB實際人數'] and
                    [(r['seq'], r['實際人數']) for r in sh7['rows']] ==
                    [(r['seq'], r['實際人數']) for r in a0])
                rep['★條7c_序號不重排'] = (
                    [r['seq'] for r in sh7['rows']] == [r['seq'] for r in a0])
                rep['7_解除後_畫面小計'] = sh7['分區實際人數小計']
                rep['7_解除後_應得小計'] = sum(
                    float(r['實際人數']) for r in a0 if (r['實際人數'] or '').strip())
                try:
                    rep['★條7d_解除後小計回到合併前'] = abs(
                        float(sh7['分區實際人數小計']) -
                        rep['7_解除後_應得小計']) < 1e-6
                except Exception:
                    rep['★條7d_解除後小計回到合併前'] = False
            finally:
                try:
                    br.close()
                except Exception:
                    pass
    finally:
        dump()
        E.stop_server(srv)

    print('\n' + '=' * 66)
    ng = 0
    for k in sorted(k for k in rep if k.startswith('★')):
        v = rep[k]
        if v is not True:
            ng += 1
        print('%-46s %s' % (k, v))
    print('=' * 66)
    print('★不合 %d 條  → %s' % (ng, out))
    return 0 if ng == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
