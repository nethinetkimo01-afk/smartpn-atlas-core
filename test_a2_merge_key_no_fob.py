# -*- coding: utf-8 -*-
"""test_a2_merge_key_no_fob.py — A2「合併鍵拿掉 FOB」的驗收（中樞總單 A2／裁定①）。

驗的規格（一字對一字）：

> 現階段合併／取值的唯一鍵 ＝ **(ART→所屬 Model) ＋ 是否外包 ＋ EOLR 設定。就這三個。**
> 同 Model 同外包同 EOLR ＝ 同一組，**不管 FOB**。

## 這支測試怎麼避免「拿系統對系統」

**兩套鍵都由本檔自己重算**（`_gkey_old` / `_gkey_new`，直接讀 `ds04_orders` /
`ob_articles` / `ds02_fob`），然後拿產品端點的實際分列去對：

  - 產品 **必須等於新鍵**（改對了）
  - 產品 **必須不等於舊鍵**（真的換了，不是我在自說自話）

第二條是關鍵：只驗第一條的話，「本檔算錯」與「產品改對了」長得一模一樣。
而且只要有人把 FOB 加回鍵裡，第二條**立刻紅**——這條斷言有守衛的對象。

## 紅向：每條主張都要證明它會紅（CLAUDE.md 坑#2／#3）

「同 Model 同外包但 FOB 不同 → 併成一列」這句話，若不做破壞實驗，
在「所有東西都併成一列」的爛實作下也會綠。故每條都配**對照組 ＋ 兩種破壞**：
換 Model（該紅）、翻外包旗標（該紅）、改 FOB 值（**該綠**——證明 FOB 真的沒影響了）。

## 材料與資料外洩

材料＝ recon 隔離複本（機器 B 沒有 `me129_sandbox.db`；見 `00_HANDOFF/MACHINES.md`）。
Model 歸屬走產品路徑 `transfer_arts()` 指派、FOB 值灌 `ds02_fob`——★**這是受控輸入，
不是業務真相**：本檔測的是**演算法在同一輸入下的行為**，不宣稱任何鞋型真的該併在一起。
（真形狀的 Model 維度在本機是空的：`model` 0 列、`ds02_fob` 0 列 → 見 §0 據實列出。）
全檔只印結構與數量，ART／鞋型名一律以別名代稱，**真值不出現在輸出**。

跑法：
    set ATLAS_A2_BASE=<基材db>        （預設用 recon 複本現造，見 _a2_base.py）
    python test_a2_merge_key_no_fob.py
"""
import io
import os
import shutil
import sqlite3
import sys
import tempfile

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
# ★`ATLAS_A2_FB`：把受測的 `database.py` 指到**拋棄式突變副本**用的（紅向實證，見 `_a2_redproof.py`）。
#   預設就是 repo 內的正本；突變一律只寫副本，正本 sha256 前後可舉證相同。
FB = os.environ.get('ATLAS_A2_FB') or os.path.join(ROOT, 'flask_backend')
BASE = os.environ.get('ATLAS_A2_BASE')
MONTH = os.environ.get('ATLAS_A2_MONTH', '2026-06')
WORK = os.path.join(tempfile.gettempdir(), 'a2_merge_key_%d.db' % os.getpid())

RESULTS = []
ALIAS = {}
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def pair_obs(detail, a, b):
    """紅向框架觀測值:產品端點(get_bianzhi_detail)給 A1、A2 的實際群鍵與是否同列。"""
    la, ma = row_of(detail, a)
    lb, mb = row_of(detail, b)
    return ('§2①同列', same_row(detail, a, b), [(ma or {}).get('group_key'), (mb or {}).get('group_key'), la == lb])


def verdict(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def ck(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def al(art):
    """ART → 別名（真值永不出現在輸出）。"""
    return ALIAS.get(art, '·')


# ── 兩套鍵的獨立重算（本檔自己算，不呼叫 model_merge_groups） ────────────────
def _sides(conn, vclause, vparams):
    midx = {}
    for r in conn.execute('SELECT a.art, a.model_id FROM ob_articles a JOIN model m ON m.id=a.model_id '
                          'WHERE a.model_id IS NOT NULL'):
        midx[r['art']] = r['model_id']
    for r in conn.execute("SELECT f.art, m.id mid FROM ds02_fob f JOIN model m "
                          "ON m.model_key=f.model_no WHERE TRIM(COALESCE(f.model_no,'')) <> ''"):
        midx.setdefault(r['art'], r['mid'])
    csa = {}
    for r in conn.execute('SELECT art, lc_cutting, lc_stitching, lc_assembly FROM ds02_fob'):
        v = (r['lc_cutting'], r['lc_stitching'], r['lc_assembly'])
        csa[r['art']] = None if any(x is None for x in v) else v
    rows = conn.execute(
        '''SELECT lean, art, SUM(qty) qty, MAX(is_outsource_upper) is_out
           FROM ds04_orders WHERE COALESCE(is_deleted,0)=0''' + vclause +
        ''' GROUP BY lean, art''', vparams).fetchall()
    old, new = {}, {}
    for r in rows:
        art, mid, io_ = r['art'], midx.get(r['art']), int(r['is_out'] or 0)
        if mid is None:
            ko = kn = ('U', art)
        else:
            sig = csa.get(art)
            ko = ('M', mid, sig) if sig is not None else ('M?', mid, art)
            kn = ('M', mid, io_)
        old.setdefault((r['lean'], ko), []).append(art)
        new.setdefault((r['lean'], kn), []).append(art)
    return ({(l, frozenset(a)) for (l, _), a in old.items()},
            {(l, frozenset(a)) for (l, _), a in new.items()})


def prod_shape(detail):
    return {(lg['lean'], frozenset(a for a in (m['arts'] or '').split(',') if a))
            for lg in detail['leans'] for m in lg['models']}


def rows_of(detail):
    return [m for lg in detail['leans'] for m in lg['models']]


def row_of(detail, art):
    for lg in detail['leans']:
        for m in lg['models']:
            if art in [a for a in (m['arts'] or '').split(',') if a]:
                return lg['lean'], m
    return None, None


def same_row(detail, a, b):
    la, ma = row_of(detail, a)
    lb, mb = row_of(detail, b)
    return bool(ma and mb and la == lb and ma['group_key'] == mb['group_key'])


def main():
    base = BASE
    if not base or not os.path.isfile(base):
        print('[X] 找不到基材：ATLAS_A2_BASE=%s' % base)
        print('    先跑：python _a2_base.py <recon複本> <基材db>（R21：換機視同未測，不假裝跑過）')
        return 2
    shutil.copyfile(base, WORK)
    for suf in ('-shm', '-wal'):
        try:
            os.remove(WORK + suf)
        except OSError:
            pass
    os.environ['ATLAS_DB'] = WORK
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db          # noqa: E402

    conn = sqlite3.connect(WORK)
    conn.row_factory = sqlite3.Row
    vclause, vparams = db.version_where(conn)

    print('=' * 78)
    print('test_a2_merge_key_no_fob — 合併鍵 ＝ (ART→Model) + 是否外包 + EOLR（拿掉 FOB）')
    print('=' * 78)
    print('工作副本：%s　月份：%s' % (WORK, MONTH))

    tot_qty = conn.execute('SELECT COALESCE(SUM(qty),0) FROM ds04_orders '
                           'WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    n_lean_art = conn.execute('SELECT COUNT(*) FROM (SELECT DISTINCT lean, art FROM ds04_orders '
                              'WHERE COALESCE(is_deleted,0)=0)').fetchone()[0]

    # ── §0 材料據實揭露（能證什麼／不能證什麼）───────────────────────────────
    print('')
    print('── §0 材料據實揭露 ' + '─' * 56)
    n_model = conn.execute('SELECT COUNT(*) FROM model').fetchone()[0]
    n_fob = conn.execute('SELECT COUNT(*) FROM ds02_fob').fetchone()[0]
    n_asg = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
    print('  真形狀實得：model %d 列／ds02_fob %d 列／model_id 非空 %d 列；'
          'ds04 (lean,ART)=%d、Σqty=%s' % (n_model, n_fob, n_asg, n_lean_art, tot_qty))
    ck('§0 前提：本機真形狀的 Model 維度是空的 → §1 只能證零損失/無回歸，證不了鍵換了'
       '（據實揭露，不拿 §1 的綠當鍵換了的證據）',
       n_model == 0 and n_fob == 0 and n_asg == 0,
       'model=%d fob=%d assigned=%d' % (n_model, n_fob, n_asg))

    # ── §1 真形狀：零損失與無回歸 ────────────────────────────────────────────
    print('')
    print('── §1 真形狀（recon 原樣）：零損失與無回歸 ' + '─' * 33)
    d0 = db.get_bianzhi_detail(MONTH)
    ck('端點取得成功', d0.get('ok'), str(d0.get('error', ''))[:140])
    r0 = rows_of(d0)
    q0 = sum(m['qty'] or 0 for m in r0)
    ck('§1 零損失：Σqty == ds04 原始總量', q0 == tot_qty, 'Σqty=%s vs %s' % (q0, tot_qty))
    ck('§1 覆蓋不漏：列數 == ds04 的 (lean,ART) 組合數（無 Model → 全部不合併）',
       len(r0) == n_lean_art, '%d 列 vs %d' % (len(r0), n_lean_art))
    ck('§1 全部落「未分類」且一列一顆 ART',
       all(m.get('unclassified') for m in r0)
       and all(len([a for a in (m['arts'] or '').split(',') if a]) == 1 for m in r0),
       '未分類 %d/%d' % (sum(1 for m in r0 if m.get('unclassified')), len(r0)))
    ck('§1 沒有任何列還帶舊群鍵格式 `|csa:`（FOB 已不在鍵裡）',
       not [m for m in r0 if '|csa:' in (m.get('group_key') or '')],
       '帶 |csa: 的列數=%d' % len([m for m in r0 if '|csa:' in (m.get('group_key') or '')]))

    # ── §2 受控輸入：建立可分辨兩套鍵的材料 ──────────────────────────────────
    print('')
    print('── §2 受控輸入（Model 走 transfer_arts()／FOB 為實驗變因）' + '─' * 18)
    cand = conn.execute(
        '''SELECT d.lean, d.art, MAX(a.header_id) hid,
                  MAX(COALESCE(d.is_outsource_upper,0)) is_out
           FROM ds04_orders d JOIN ob_articles a ON a.art=d.art
           WHERE COALESCE(d.is_deleted,0)=0
           GROUP BY d.lean, d.art HAVING is_out=0 ORDER BY d.lean, d.art''').fetchall()
    by_lean = {}
    for r in cand:
        by_lean.setdefault(r['lean'], []).append(r)
    lean, picks = None, None
    for L, rs in sorted(by_lean.items()):
        if len(rs) >= 6:
            lean, picks = L, rs[:6]
            break
    if not ck('§2 前提：同一條線上找得到 ≥6 顆「在 ds04 且在 ob_articles 且外包=0」的 ART',
              bool(picks), '找到 %d 顆' % (len(picks) if picks else 0)):
        conn.close()
        return _finish()
    arts = [r['art'] for r in picks]
    for i, a in enumerate(arts):
        ALIAS[a] = 'A%d' % (i + 1)
    conn.close()

    mres = db.create_model('A2T_X', display_name='A2測試用', user='test:a2')
    ck('§2 建 Model 成功（走產品 create_model）', mres.get('ok'), str(mres)[:120])
    mid_x = mres.get('model_id')
    tres = db.transfer_arts([{'art': r['art'], 'header_id': r['hid']} for r in picks[:3]],
                            to_model_id=mid_x, user='test:a2')
    ck('§2 指派 A1/A2/A3 到同一 Model（走產品 transfer_arts）',
       tres.get('ok') and tres.get('count') == 3, '指派 %s 筆' % tres.get('count'))
    # ★A4/A5 → 另一個 Model `A2T_W`，兩顆 FOB **完全相同**：這是 `fob_csa` 的**正對照**。
    #   沒有它，「混值 → None」那條在「fob_csa 永遠回 None」的爛實作下也會綠（＝恆真）。
    wres = db.create_model('A2T_W', display_name='A2測試用W', user='test:a2')
    mid_w = wres.get('model_id')
    wt = db.transfer_arts([{'art': r['art'], 'header_id': r['hid']} for r in picks[3:5]],
                          to_model_id=mid_w, user='test:a2')
    ck('§2 指派 A4/A5 到另一個 Model（`fob_csa` 的正對照組）',
       wres.get('ok') and wt.get('ok') and wt.get('count') == 2, '指派 %s 筆' % wt.get('count'))
    # A6 不指派 → 保持未分類（對照）
    c = sqlite3.connect(WORK)
    c.row_factory = sqlite3.Row
    # FOB：A1 有值、A2 有**不同**值、A3 查不到 → 舊鍵下必是三列（M/M/M?）
    c.execute('INSERT INTO ds02_fob (art, lc_cutting, lc_stitching, lc_assembly) VALUES (?,?,?,?)',
              (arts[0], 1.0, 2.0, 3.0))
    c.execute('INSERT INTO ds02_fob (art, lc_cutting, lc_stitching, lc_assembly) VALUES (?,?,?,?)',
              (arts[1], 9.0, 9.0, 9.0))
    # A4/A5：**同一組值**（5/6/7）→ 該群的 fob_csa 必須回這組值，不是 None
    for a in (arts[3], arts[4]):
        c.execute('INSERT INTO ds02_fob (art, lc_cutting, lc_stitching, lc_assembly) VALUES (?,?,?,?)',
                  (a, 5.0, 6.0, 7.0))
    c.commit()

    d1 = db.get_bianzhi_detail(MONTH)
    ck('§2 端點取得成功', d1.get('ok'), str(d1.get('error', ''))[:140])
    r1 = rows_of(d1)
    q1 = sum(m['qty'] or 0 for m in r1)
    ck('§2 零損失：Σqty 不因合併而改變', q1 == tot_qty, 'Σqty=%s vs %s' % (q1, tot_qty))
    all_arts = sorted(a for m in r1 for a in (m['arts'] or '').split(',') if a)
    ck('§2 覆蓋不漏：ART 集合仍是 ds04 的全部 (lean,ART)', len(all_arts) == n_lean_art,
       '%d vs %d' % (len(all_arts), n_lean_art))

    # ★核心：產品 == 新鍵 且 產品 != 舊鍵
    c2 = sqlite3.connect(WORK)
    c2.row_factory = sqlite3.Row
    s_old, s_new = _sides(c2, vclause, vparams)
    c2.close()
    ps = prod_shape(d1)
    ck('★§2 產品分列 == **本檔獨立重算的新鍵**（改對了）', ps == s_new,
       '產品 %d 列／新鍵 %d 列／差異 %d' % (len(ps), len(s_new), len(ps ^ s_new)))
    ck('★§2 產品分列 **!= 舊鍵**（鍵真的換了；有人把 FOB 加回去這條就紅）', ps != s_old,
       '舊鍵 %d 列／與產品差異 %d' % (len(s_old), len(ps ^ s_old)))

    ck('§2① 同 Model 同外包但 **FOB 值不同**（A1/A2）→ 併成同一列（＝拿掉 FOB 的定義性差異）',
       same_row(d1, arts[0], arts[1]),
       '群鍵 A1=%s' % (row_of(d1, arts[0])[1] or {}).get('group_key'))
    ck('§2② 同 Model 同外包但 **FOB 查不到**（A3，舊鍵會落 `M?`）→ 也併進同一列',
       same_row(d1, arts[0], arts[2]), '同列成員=%s'
       % ','.join(sorted(al(a) for a in (row_of(d1, arts[0])[1] or {}).get('arts', '').split(',') if a)))
    ck('§2③ 全庫沒有任何 `M?` 形狀殘留（該形狀只為「FOB 查不到」而存在）',
       not [m for m in r1 if (m.get('group_key') or '').startswith('M?')], '')
    ck('§2④ 未指派 Model 的 A6 仍自己一列、仍標未分類（不受本次改動影響）',
       (row_of(d1, arts[5])[1] or {}).get('unclassified') and
       len([a for a in (row_of(d1, arts[5])[1] or {}).get('arts', '').split(',') if a]) == 1, '')
    ck('§2⑤ 合併列的群鍵形狀 == `M:<model_key>|out:<0|1>`',
       all((m.get('group_key') or '').startswith('M:') and '|out:' in m['group_key']
           for m in r1 if not m.get('unclassified')), '')
    # ★`fob_csa` 這一維要**兩條一起**才有意義（一正一反）：
    #   只有 ⑥ → 「永遠回 None」的爛實作也會綠；只有 ⑦ → 「永遠拿第一顆」的爛實作也會綠。
    ck('§2⑥ 混了不同 FOB 值的列（A1/A2/A3），端點 `fob_csa` 給 **None**'
       '（不拿其中一顆的值冒充整列）',
       (row_of(d1, arts[0])[1] or {}).get('fob_csa') is None,
       'fob_csa=%s' % ((row_of(d1, arts[0])[1] or {}).get('fob_csa'),))
    ck('★§2⑦ **正對照**：同群 FOB 值完全相同（A4/A5 都是 5/6/7）→ 端點 `fob_csa` 回 **[5.0, 6.0, 7.0]**'
       '（沒有這條，⑥ 在「永遠回 None」下也會綠）',
       (row_of(d1, arts[3])[1] or {}).get('fob_csa') == [5.0, 6.0, 7.0],
       'fob_csa=%s（同列成員 %s）' % ((row_of(d1, arts[3])[1] or {}).get('fob_csa'),
                                     ','.join(sorted(al(a) for a in
                                              (row_of(d1, arts[3])[1] or {}).get('arts', '').split(',') if a))))

    # ── §3 紅向：對照組 ＋ 兩種該紅的破壞 ＋ 一種該綠的破壞 ────────────────────
    print('')
    print('── §3 紅向實證（對照組 ＋ 兩破壞該紅 ＋ 一破壞該綠）' + '─' * 22)
    ck('§3 對照組：未破壞時 A1/A2 同列（不成立的話下面證不出因果）',
       same_row(d1, arts[0], arts[1]), '')
    base_pair = [pair_obs(d1, arts[0], arts[1])]

    # 破壞 A：把 A2 搬到別的 Model → 必須分開
    m2 = db.create_model('A2T_Y', display_name='A2測試用2', user='test:a2')
    tA = db.transfer_arts([{'art': picks[1]['art'], 'header_id': picks[1]['hid']}],
                          to_model_id=m2['model_id'], user='test:a2')
    dA = db.get_bianzhi_detail(MONTH)
    verdict('§3 破壞A:A2 換到別的 Model', '§2①同列', base_pair, [pair_obs(dA, arts[0], arts[1])],
            None if (m2.get('ok') and tA.get('ok') and tA.get('count') == 1) else '破壞沒下成功:transfer_arts 沒搬成 %s' % tA)
    ck('★§3 破壞A：A2 換到別的 Model → **分開**（證明「同列」真的在檢查 Model）',
       not same_row(dA, arts[0], arts[1]), '')
    db.transfer_arts([{'art': picks[1]['art'], 'header_id': picks[1]['hid']}],
                     to_model_id=mid_x, user='test:a2')
    ck('§3 破壞A 還原後回到同列', same_row(db.get_bianzhi_detail(MONTH), arts[0], arts[1]), '')

    # 破壞 B：翻 A2 的外包旗標 → 必須分開（證明「是否外包」真的在鍵裡）
    c3 = sqlite3.connect(WORK)
    _nB = c3.execute('UPDATE ds04_orders SET is_outsource_upper=1 WHERE lean=? AND art=? '
                     'AND COALESCE(is_deleted,0)=0', (lean, arts[1])).rowcount
    c3.commit()
    dB = db.get_bianzhi_detail(MONTH)
    verdict('§3 破壞B:只翻 A2 的外包旗標', '§2①同列', base_pair, [pair_obs(dB, arts[0], arts[1])],
            None if _nB > 0 else '破壞沒下成功:UPDATE 外包旗標命中 0 列')
    ck('★§3 破壞B：只翻 A2 的外包旗標 → **分開**（證明「是否外包」真的在新鍵裡）',
       not same_row(dB, arts[0], arts[1]), '')
    qB = sum(m['qty'] or 0 for m in rows_of(dB))
    ck('§3 破壞B 期間仍零損失（分列不改量）', qB == tot_qty, 'Σqty=%s vs %s' % (qB, tot_qty))
    c3.execute('UPDATE ds04_orders SET is_outsource_upper=0 WHERE lean=? AND art=? '
               'AND COALESCE(is_deleted,0)=0', (lean, arts[1]))
    c3.commit()
    ck('§3 破壞B 還原後回到同列', same_row(db.get_bianzhi_detail(MONTH), arts[0], arts[1]), '')

    # 破壞 C：改 A2 的 FOB 值 → **必須仍同列**（證明 FOB 真的沒有影響力了）
    c3.execute('UPDATE ds02_fob SET lc_cutting=777, lc_stitching=888, lc_assembly=999 WHERE art=?',
               (arts[1],))
    c3.commit()
    dC = db.get_bianzhi_detail(MONTH)
    ck('★§3 破壞C：把 A2 的 FOB 值改得天差地遠 → **仍然同列**（FOB 已無影響力）',
       same_row(dC, arts[0], arts[1]), '')
    # 破壞 C2：把 A2 的 FOB 整列刪掉（回到「查不到」）→ 仍須同列（舊鍵會落 M? 分開）
    c3.execute('DELETE FROM ds02_fob WHERE art=?', (arts[1],))
    c3.commit()
    dC2 = db.get_bianzhi_detail(MONTH)
    ck('★§3 破壞C2：把 A2 的 FOB 整列刪掉（舊鍵會落 `M?` 而分列）→ **仍然同列**',
       same_row(dC2, arts[0], arts[1]), '')
    c3.execute('INSERT INTO ds02_fob (art, lc_cutting, lc_stitching, lc_assembly) VALUES (?,?,?,?)',
               (arts[1], 9.0, 9.0, 9.0))
    c3.commit()
    c3.close()

    # ── §4 手填值零損失：舊群鍵格式的落格值不得被安靜弄丟 ──────────────────────
    print('')
    print('── §4 手填值零損失（舊群鍵 `|csa:` 落格值）' + '─' * 32)
    c4 = sqlite3.connect(WORK)
    c4.row_factory = sqlite3.Row
    old_gk = 'M:A2T_X|csa:1.0/2.0/3.0'          # ← A2 之前的群鍵格式
    c4.execute('INSERT INTO bianzhi_group_manual (lean, group_key, month, headcount, manager_mp, '
               'updated_by, updated_at) VALUES (?,?,?,?,?,?,datetime("now"))',
               (lean, old_gk, MONTH, 33, 7, 'test:a2'))
    c4.commit()
    d4 = db.get_bianzhi_detail(MONTH)
    _, mrow = row_of(d4, arts[0])
    base4 = [('§4沿用', all(m.get('bianzhi') == 33 for m in rows_of(d4) if m.get('model_key') == 'A2T_X'),
              [(m.get('bianzhi'), bool(m.get('manual_ambiguous'))) for m in rows_of(d4) if m.get('model_key') == 'A2T_X'])]
    n_rows_x = len([m for m in rows_of(d4) if m.get('model_key') == 'A2T_X'])
    ck('§4 前提：A2T_X 在新鍵下只有一列（唯一 → 才敢沿用舊值）', n_rows_x == 1,
       'A2T_X 列數=%d' % n_rows_x)
    ck('★§4 舊群鍵格式的手填值**被沿用**（33），沒有被安靜弄丟',
       mrow and mrow.get('bianzhi') == 33, 'bianzhi=%s' % (mrow or {}).get('bianzhi'))
    ck('§4 協理給也一起沿用（7）', mrow and mrow.get('xieligei') == 7,
       'xieligei=%s' % (mrow or {}).get('xieligei'))

    # ★紅向：讓 A2T_X 在新鍵下變成兩列（翻 A2 外包）→ **不得**沿用，且要標 ambiguous
    _n4 = c4.execute('UPDATE ds04_orders SET is_outsource_upper=1 WHERE lean=? AND art=? '
                     'AND COALESCE(is_deleted,0)=0', (lean, arts[1])).rowcount
    c4.commit()
    d5 = db.get_bianzhi_detail(MONTH)
    xrows = [m for m in rows_of(d5) if m.get('model_key') == 'A2T_X']
    verdict('§4 翻外包讓 A2T_X 變兩列', '§4沿用', base4,
            [('§4沿用', all(m.get('bianzhi') == 33 for m in xrows), [(m.get('bianzhi'), bool(m.get('manual_ambiguous'))) for m in xrows])],
            None if _n4 > 0 else '破壞沒下成功:UPDATE 外包旗標命中 0 列')
    ck('★§4 紅向前提：翻外包後 A2T_X 變成 2 列', len(xrows) == 2, '列數=%d' % len(xrows))
    ck('★§4 紅向：對到多列時**不猜、不沿用、不平均分**（兩列都沒拿到 33）',
       all(m.get('bianzhi') != 33 for m in xrows),
       'bianzhi=%s' % [m.get('bianzhi') for m in xrows])
    ck('★§4 紅向：據實標 `manual_ambiguous` 要求重填（不是留白裝沒事）',
       all(m.get('manual_ambiguous') for m in xrows),
       'ambiguous=%s' % [m.get('manual_ambiguous') for m in xrows])
    c4.execute('UPDATE ds04_orders SET is_outsource_upper=0 WHERE lean=? AND art=? '
               'AND COALESCE(is_deleted,0)=0', (lean, arts[1]))
    c4.commit()

    # ★新鍵落格的值優先於舊格式（避免舊值蓋掉新值）
    db.set_bianzhi_group_manual(lean, (row_of(db.get_bianzhi_detail(MONTH), arts[0])[1] or {})
                                .get('group_key'), MONTH, headcount=44, manager_mp=8)
    d6 = db.get_bianzhi_detail(MONTH)
    ck('§4 新群鍵落格值優先（44 蓋過舊格式的 33）',
       (row_of(d6, arts[0])[1] or {}).get('bianzhi') == 44,
       'bianzhi=%s' % (row_of(d6, arts[0])[1] or {}).get('bianzhi'))
    c4.close()

    return _finish()


def _finish():
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)                      # 真資料工作副本用畢即刪（入規27）
        except OSError:
            pass
    reds = [n for n, ok, _ in RESULTS if not ok]
    print('')
    print('=' * 78)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(RESULTS) - len(reds), len(reds)))
    print('紅向框架:' + RF.summary(VERDICTS))
    print('=' * 78)
    return 0 if (not reds and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
