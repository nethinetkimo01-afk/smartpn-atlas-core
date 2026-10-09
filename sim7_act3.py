# -*- coding: utf-8 -*-
r"""SIM 七幕 · 第三幕：兩版 EOLR（ORDERS_20260814_1800）。

3-1 切到 EOLR 60 → ★標時/寬放/片/層/刀/連刀/post標時【全部相同】（F-059）
3-2 理論人數全部 ×0.5（除數 30→60）；★STF 段不變（190 固定）
3-3 在 60 版填實際人數 → 與 120 版各自獨立，互不影響
紅向：改 60 版的源頭欄 → 120 版沒跟著變 → **必紅**（否則員工要填兩次）
"""
import sys

import sim7_env as E
from sim7_act2 import close, num, open_seg, read_row, save, src_cls, type_into

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '三'

SRC_KEYS = ['nt', 'ap', 'lay', 'qty', 'cph', 'il', 's-machine_cut_time',
            's-manual_time', 's-clamp_change_time', 's-machine_time',
            's-pairs_per_bobbin', 'part', 'pn']


def snap(pg, mid, seg, eolr):
    """整段逐格快照（只讀）：{分區:{seq:{class:value}}}。"""
    open_seg(pg, mid, seg, eolr)
    return pg.evaluate("""() => {
        const o = {};
        document.querySelectorAll('table.zt[data-zone]').forEach(t => {
            const z = t.getAttribute('data-zone'); o[z] = {};
            t.querySelectorAll('tr[data-zone][data-seq]').forEach(r => {
                if (r.getAttribute('data-newrow')) return;
                const c = {};
                r.querySelectorAll('input,select').forEach(i => { c[i.className] = i.value; });
                o[z][r.getAttribute('data-seq')] = c;
            });
        });
        return o;
    }""")


def run(br, mid, REC, mid2=None, mid3=None):
    """總驅動的統一介面：自己開 editor 的頁，跑完關掉。"""
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, 'editor')
    try:
        run_on_page(pg, mid, REC)
        E.shot(pg, '3_第三幕_EOLR60版')
    finally:
        c.close()


def run_on_page(pg, mid, REC):
    diffs, halves, bad_half, cnt = [], [], [], 0
    for seg in ('cutting', 'stitching', 'assembly', 'stf'):
        a = snap(pg, mid, seg, 120)
        b = snap(pg, mid, seg, 60)
        for z in a:
            for s in a[z]:
                if z not in b or s not in b[z]:
                    diffs.append('%s/%s/%s 在 60 版不存在' % (seg, z, s))
                    continue
                for k, v in a[z][s].items():
                    if k in SRC_KEYS or k.startswith('ps-'):
                        if b[z][s].get(k) != v:
                            diffs.append('%s/%s/%s %s：120=%s 60=%s'
                                         % (seg, z, s, k, v, b[z][s].get(k)))
                    if k == 'th-out':
                        t120, t60 = num(v), num(b[z][s].get(k))
                        if t120 and t60:
                            cnt += 1
                            halves.append((seg, z, s, t120, t60, round(t60 / t120, 4)))
                            want = 0.5 if seg != 'stf' else 1.0
                            if not close(t60 / t120, want, 0.01):
                                bad_half.append('%s/%s/%s 120版 %s → 60版 %s（比值 %.4f，'
                                                '期望 %.1f）' % (seg, z, s, t120, t60,
                                                                t60 / t120, want))
    REC.add(ACT, '3-1源頭欄相同', '過' if not diffs else '不過',
            '兩版逐格比對：源頭欄不同的有 %d 處 %s' % (len(diffs), diffs[:6]),
            '' if not diffs else '系統錯',
            'F-059／規格 1-3「兩版之間源頭欄完全相同，只有實際人數各填一組」；'
            '比的欄：標時來源(層/片/刀/連刀/正常/寬放)＋post 標時')
    stf_bad = [x for x in bad_half if x.startswith('stf')]
    csa_bad = [x for x in bad_half if not x.startswith('stf')]
    REC.add(ACT, '3-2理論×0.5', '過' if not csa_bad else '不過',
            'CSA 三段比對 %d 格；不是 ×0.5 的有 %d 格 %s' % (cnt, len(csa_bad), csa_bad[:4]),
            '' if not csa_bad else '系統錯',
            '規格 1-3：CSA 120→除數 30、60→除數 60')
    REC.add(ACT, '3-2STF不變', '過' if not stf_bad else '不過',
            'STF 段（EOLR 190 固定）跟著切版改變的有 %d 格 %s' % (len(stf_bad), stf_bad[:4]),
            '' if not stf_bad else '系統錯',
            '規格 1-3「STF ＝ 190 固定」：切 CSA 的 60/120 不該動到 STF 段的理論人數')

    # ── 3-3 實際人數各自獨立 ───────────────────────────────────────────────
    open_seg(pg, mid, 'stitching', 120)
    seq = pg.evaluate("""() => {
        const t = document.querySelector('table.zt[data-zone="主流"]');
        const rs = Array.from(t.querySelectorAll('tr[data-zone][data-seq]'))
            .filter(r => !r.getAttribute('data-newrow'));
        return rs.length ? rs[0].getAttribute('data-seq') : null; }""")
    r = pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % seq)
    type_into(pg, r, 'ac', 3)
    save(pg)
    ac120a = num((read_row(pg, '主流', seq) or {}).get('ac'))
    open_seg(pg, mid, 'stitching', 60)
    r60 = pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % seq)
    type_into(pg, r60, 'ac', 7)
    save(pg)
    ac60 = num((read_row(pg, '主流', seq) or {}).get('ac'))
    open_seg(pg, mid, 'stitching', 120)
    ac120b = num((read_row(pg, '主流', seq) or {}).get('ac'))
    ok33 = close(ac120a, 3) and close(ac60, 7) and close(ac120b, 3)
    REC.add(ACT, '3-3實際人數獨立', '過' if ok33 else '不過',
            '120 版填 3（實得 %s）→ 60 版填 7（實得 %s）→ 回頭看 120 版 實得 %s'
            % (ac120a, ac60, ac120b), '' if ok33 else '系統錯',
            '規格 1-3「只有實際人數各填一組」')

    # ── 紅向：改 60 版的源頭欄 → 120 版必須跟著變 ──────────────────────────
    open_seg(pg, mid, 'stitching', 60)
    before = num((read_row(pg, '主流', seq) or {}).get('nt'))
    r60 = pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % seq)
    type_into(pg, r60, 'nt', 26)
    save(pg)
    open_seg(pg, mid, 'stitching', 120)
    after120 = num((read_row(pg, '主流', seq) or {}).get('nt'))
    st120 = num((read_row(pg, '主流', seq) or {}).get('st-out'))
    ok = close(after120, 26)
    REC.add(ACT, '紅向·源頭欄同步', '過' if ok else '不過',
            '在 60 版把正常時間 %s 改成 26 → 120 版實得 %s（標時 %s）'
            % (before, after120, st120), '' if ok else '系統錯',
            '★規格 1-3／F-059：不同步＝員工要填兩次；判準落在**另一版真的變了**')
    # 還原，別污染第四幕
    open_seg(pg, mid, 'stitching', 60)
    type_into(pg, pg.locator('table.zt[data-zone="主流"] tr[data-seq="%s"]' % seq), 'nt', 25)
    save(pg)
    open_seg(pg, mid, 'stitching', 120)
    back = num((read_row(pg, '主流', seq) or {}).get('nt'))
    REC.add(ACT, '紅向還原', '過' if close(back, 25) else '不過',
            '改回 25 後 120 版實得 %s' % back, '', '第四幕從 S1＝25 的狀態接手')
