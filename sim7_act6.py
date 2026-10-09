# -*- coding: utf-8 -*-
r"""SIM 七幕 · 第六幕：編制表取數（ORDERS_20260814_1900 S2，4 步）。

6-1 編制表讀 GD-M1 → 裁斷/針車/成型三欄 ＝ ★IE 表該段【實際人數】加總（不是理論人數）
6-2 改 IE 一格實際人數 → 重載編制表 → 該段 MP 跟著變
6-3 manager 重新鎖定新版本 → 編制表取【新版】
6-4 切回舊版本 → 編制表取【舊版】

★本輪只**記錄實得數字，不修**（工單「本輪不做的」＋ C-031 編制表暫停）。
★已知差異照工單原文預先標明，但仍以本輪真畫面實得為準：
  `zone_theory()` 不含 post（G-1）／`zone_actual()` 不看合併群（G-2）。
"""
import sys

import sim7_env as E
from sim7_act2 import num, open_seg, read_row, save, type_into
from sim7_act4 import seq_of

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ACT = '六'


def read_bianche(pg):
    """只讀畫面：把編制表裡出現的 Model 徽章與該列數字抓出來。"""
    pg.goto(E.BASE + '/bianche', wait_until='networkidle')
    pg.wait_for_timeout(3000)
    return pg.evaluate("""() => {
        const out = {badges: [], rows: [], err: null, bodyhead: ''};
        out.bodyhead = (document.body.innerText||'').replace(/\\n/g,' | ').slice(0, 300);
        document.querySelectorAll('.badge-model').forEach(b => {
            const tr = b.closest('tr');
            out.badges.push(b.textContent.trim());
            if (tr) out.rows.push({model: b.textContent.trim(),
                cells: Array.from(tr.querySelectorAll('td')).map(td=>td.textContent.trim())});
        });
        return out; }""")


def seg_actual_sum(mid, eolr=120):
    """IE 表該段【實際人數】加總 —— 直接從隔離庫側算，當獨立 oracle。"""
    rows = E.qdb('SELECT segment, COALESCE(SUM(actual_operators),0) FROM model_ie_process '
                 'WHERE model_id=? AND eolr=? GROUP BY segment', (mid, eolr))
    return {r[0]: r[1] for r in rows}


def run(br, mid, REC, mid2=None, mid3=None):
    c = br.new_context(viewport={'width': 1900, 'height': 1050})
    pg = c.new_page()
    E.login(pg, 'manager')
    try:
        # ── 6-1 ───────────────────────────────────────────────────────────
        b = read_bianche(pg)
        oracle = seg_actual_sum(mid)
        E.shot(pg, '6-1_編制表')
        hit = [r for r in b['rows'] if 'GD-M1' in r['model']]
        ds04 = E.qdb('SELECT COUNT(*) FROM ds04_orders')[0][0] if E.qdb(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='ds04_orders'"
        )[0][0] else -1
        no_ds04 = ('尚無 DS-04' in b['bodyhead']) or ds04 == 0
        REC.add(ACT, '6-1 編制表讀GD-M1', '不過',
                '編制表 /bianche 實得 Model 徽章 %s;GD-M1 命中 %d 列;'
                '★側算 oracle(隔離庫 Σactual_operators,EOLR120)＝%s;'
                '畫面首段文字「%s」;`ds04_orders` 實得 %d 筆'
                % (b['badges'][:8], len(hit), oracle, b['bodyhead'][:200], ds04),
                'BLOCKED' if no_ds04 else '系統錯',
                '★判準要落在**為什麼是 0 列**,不是只寫「取不到數」:畫面自己講了'
                '「尚無 DS-04 版本 / 0 筆訂單 / 0 LEAN」→ 編制表的取數鏈**起點是 DS-04 訂單匯入**,'
                '不是 IE 表。本輪禁止種資料進庫,而 `02_GOLDEN_DATASET` 五節的 O-1~O-4 四筆訂單'
                '**沒有真畫面匯入路徑可走**(匯入是 xlsx 上傳) → ∴ 標 BLOCKED,'
                '不判「編制表沒接 IE」—— 那會是沒有證據的指控。'
                '★另:C-031「編制表暫停」,本輪本來就不動它')

        # ── 6-2 改一格實際人數 → 重載 ─────────────────────────────────────
        open_seg(pg, mid, 'cutting')   # manager 進得去,但改不了 IE(規格 8-4)→ 用 editor
        ce = br.new_context(viewport={'width': 1900, 'height': 1050})
        pe = ce.new_page()
        E.login(pe, 'editor')
        open_seg(pe, mid, 'cutting')
        s = seq_of(pe, '裁斷機', 'D1')
        r = pe.locator('table.zt[data-zone="裁斷機"] tr[data-seq="%s"]' % s)
        before_or = seg_actual_sum(mid)
        type_into(pe, r, 'ac', 5)
        save(pe)
        after_or = seg_actual_sum(mid)
        got = num((read_row(pe, '裁斷機', s) or {}).get('ac'))
        ce.close()
        b2 = read_bianche(pg)
        hit2 = [x for x in b2['rows'] if 'GD-M1' in x['model']]
        up_moved = (before_or.get('cutting') != after_or.get('cutting'))
        REC.add(ACT, '6-2 改IE→編制表跟著變', '不過',
                '★上游真的動了:editor 把 D1 實際人數改成 5(畫面讀回 %s),隔離庫 Σactual '
                'cutting %s → %s(變動＝%s);★下游:重載編制表後 GD-M1 仍命中 %d 列'
                % (got, before_or.get('cutting'), after_or.get('cutting'), up_moved, len(hit2)),
                'BLOCKED',
                '★同 6-1:下游整張表在「尚無 DS-04」狀態,連 GD-M1 這一列都還沒出現,'
                '談不上「跟著變或不變」。★先證上游真的動了(8-5「判準定在下游真的動了」的前半),'
                '下游的判定等 DS-04 前置補齊後重跑')

        # ── 6-3 / 6-4 ────────────────────────────────────────────────────
        for step in ('6-3 重新鎖定取新版', '6-4 切回舊版取舊版'):
            REC.add(ACT, step, '不過',
                    '★前置不成立:第五幕 5-9「另存新檔」在 /ie-edit 沒有入口(見五幕 5-9),'
                    '產不出第二個版本 → 「取新版 vs 取舊版」無從比較',
                    '系統錯', '不假裝跑過;修完另存入口後這兩步才驗得了')

        # ── 已知差異:本輪只記錄實得,不修 ─────────────────────────────────
        # ★`model_ie_process` **沒有** theory_operators 欄(PRAGMA 實查:理論人數是衍生值,
        #   不落庫)→ 這裡記可落庫的兩個真值:Σ標時 與 Σ實際人數,理論由 Σ標時÷30 側算。
        std = E.qdb('SELECT COALESCE(SUM(standard_time),0) FROM model_ie_process '
                    'WHERE model_id=? AND eolr=120 AND segment=?', (mid, 'cutting'))[0][0]
        REC.add(ACT, '6-已知差異記錄', '過',
                '本輪隔離庫實得(供 G-1/G-2 追蹤):cutting 段 Σstandard_time＝%s'
                '(÷30 → 理論 %.4f,★不含 post 欄群)、Σactual_operators＝%s'
                % (std, (std or 0) / 30.0, after_or.get('cutting')), '',
                '工單「已知差異:zone_theory 不含 post(G-1)、zone_actual 不看合併群(G-2);'
                '★本輪只記錄實得數字,不修」')
    finally:
        c.close()
