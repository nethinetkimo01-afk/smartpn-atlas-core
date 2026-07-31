# -*- coding: utf-8 -*-
"""_a2_compare.py — A2「合併鍵拿掉 FOB」的**改前／改後對照表**（中樞裁定②第②項明文前置）。

**為什麼一定要先有這張表**：這次改的是「哪些訂單被併成同一列」。併多併少，畫面上都是
一張看起來很正常的表——**沒有對照表，Jim 沒有辦法分辨「修好了」與「弄壞了」**。

## 這支怎麼做到「獨立」（不是拿系統對系統）

本檔**自己重算**兩套合併鍵，不呼叫被測的 `model_merge_groups()` 來產生任何一側：

  舊鍵（現行產品碼）：`('M', model_id, FOB的(C,S,A))` ／ `('M?', model_id, art)` ／ `('U', art)`
  新鍵（中樞裁定①）：`('M', model_id, 是否外包)`                              ／ `('U', art)`

然後**拿舊側去對現行產品函式**（`model_merge_groups()`）——逐群比對，必須一格不差。
對得上，才證明「本檔理解的舊行為 ＝ 產品真的在做的事」；對不上就是本檔算錯，表不可信。
（改完碼之後，同一支再跑一次：這時要**新側**對得上產品，舊側對不上。方向相反＝鍵真的換了。）

## 兩段材料，口徑分開寫，不混為一談

- **§1 真形狀**：recon 隔離複本原樣（機器 B 實得：`model` 0 列、`ds02_fob` 0 列
  → **ART→Model 這一維在本機是空的**）。這段能證的是**零損失與無回歸**，
  **證不了鍵換了**——據實寫成未驗，不假裝。
- **§2 受控輸入**：Model 歸屬走產品路徑 `transfer_arts()` 指派，FOB C/S/A 灌進 `ds02_fob`。
  ★**這一段的 Model 分組與 FOB 值是「受控輸入」，不是業務真相**——它測的是
  **演算法在同一輸入下的差異**，不可拿來宣稱任何鞋型真的該併在一起。
  舊演算法沒有 FOB 資料就**根本跑不出 `M` 群**，不灌就沒有對照組可言。

## 資料外洩

全檔只印**結構與數量**：ART／鞋型名一律以 `A1`…`An` 別名代稱，真值不出現在輸出。

用法：python _a2_compare.py <基材db> [輸出md]
"""
import io
import os
import shutil
import sqlite3
import sys

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
# ★`ATLAS_A2_FB`：把受測的 `database.py` 指到別的樹（改前 ＝ `git worktree` 出來的 HEAD 乾淨樹）。
#   對照表要能**兩個方向各跑一次**，就得能同時對到改前碼與改後碼。
FB = os.environ.get('ATLAS_A2_FB') or os.path.join(ROOT, 'flask_backend')
BASE = sys.argv[1]
OUT = None
# ★`--expect=old|new`：現在的產品碼應該與**哪一側**一致。
#   改碼前跑 `--expect=old`（證明本檔理解的舊行為＝產品在做的事）；
#   改碼後跑 `--expect=new`（證明鍵真的換了）。**兩次都要跑，方向必須相反**——
#   只跑一次的話，「本檔算錯」與「產品改對了」長得一模一樣。
EXPECT = 'old'
for a in sys.argv[2:]:
    if a.startswith('--expect='):
        EXPECT = a.split('=', 1)[1]
    else:
        OUT = a
assert EXPECT in ('old', 'new'), '--expect 只能是 old 或 new'

LINES = []


def emit(s=''):
    print(s)
    LINES.append(s)


# ── 兩套鍵的獨立實作（本檔自己算，不呼叫產品） ────────────────────────────────
def _midx(conn):
    """ART → model_id。與產品 `model_index()` **同一條規則**（① 人指派 ② ds02_fob 對照）。
    ★這裡刻意重寫而非呼叫產品：對照表的兩側都靠產品算，就變成拿系統對系統。"""
    idx = {}
    for r in conn.execute('SELECT a.art, a.model_id FROM ob_articles a '
                          'WHERE a.model_id IS NOT NULL AND EXISTS'
                          '(SELECT 1 FROM model m WHERE m.id=a.model_id)'):
        idx[r['art']] = r['model_id']
    for r in conn.execute("SELECT f.art, m.id mid FROM ds02_fob f JOIN model m "
                          "ON m.model_key = f.model_no WHERE TRIM(COALESCE(f.model_no,'')) <> ''"):
        idx.setdefault(r['art'], r['mid'])
    return idx


def _csa(conn):
    idx = {}
    for r in conn.execute('SELECT art, lc_cutting, lc_stitching, lc_assembly FROM ds02_fob'):
        v = (r['lc_cutting'], r['lc_stitching'], r['lc_assembly'])
        idx[r['art']] = None if any(x is None for x in v) else v
    return idx


def _orders(conn, vclause, vparams):
    return conn.execute(
        '''SELECT lean, art, SUM(qty) AS qty, MAX(is_outsource_upper) AS is_out
           FROM ds04_orders WHERE COALESCE(is_deleted,0)=0''' + vclause +
        ''' GROUP BY lean, art ORDER BY lean, art''', vparams).fetchall()


def build(conn, rule, vclause, vparams):
    """rule ∈ {'old','new'} → {(lean,gkey): {'arts':[...], 'qty':n}}，不呼叫產品。"""
    midx, csa = _midx(conn), _csa(conn)
    groups = {}
    for row in _orders(conn, vclause, vparams):
        lean, art = row['lean'], row['art']
        mid = midx.get(art)
        if mid is None:
            gkey = ('U', art)
        elif rule == 'old':
            sig = csa.get(art)
            gkey = ('M', mid, sig) if sig is not None else ('M?', mid, art)
        else:
            gkey = ('M', mid, int(row['is_out'] or 0))
        g = groups.setdefault((lean, gkey), {'arts': [], 'qty': 0})
        g['arts'].append(art)
        g['qty'] += (row['qty'] or 0)
    return groups


def shape(groups):
    """把群集合壓成**不含真值**的可比較形狀：{(lean, frozenset(arts)): qty}"""
    return {(lean, frozenset(g['arts'])): g['qty'] for (lean, _), g in groups.items()}


def kinds(groups):
    d = {'M': 0, 'M?': 0, 'U': 0}
    for (_, gkey) in groups:
        d[gkey[0]] += 1
    return d


def merged_rows(groups):
    return sum(1 for g in groups.values() if len(g['arts']) > 1)


def section(conn, title, vclause, vparams, prod_groups):
    old = build(conn, 'old', vclause, vparams)
    new = build(conn, 'new', vclause, vparams)
    n_lean_art = sum(len(g['arts']) for g in old.values())
    q_old = sum(g['qty'] for g in old.values())
    q_new = sum(g['qty'] for g in new.values())
    ko, kn = kinds(old), kinds(new)

    # ★把兩側都對回產品現行輸出：期望的那一側必須一格不差，另一側必須**不同**
    #   （兩側都對得上 ＝ 這份材料根本分不開兩套鍵，那這張表什麼都沒證到）。
    prod_shape = {(g['lean'], frozenset(g['arts'])): g['qty'] for g in prod_groups.values()}
    hit_old, hit_new = (prod_shape == shape(old)), (prod_shape == shape(new))
    same_as_prod = hit_new if EXPECT == 'new' else hit_old

    emit('### %s' % title)
    emit('')
    emit('| 指標 | 改前（現行：Model＋FOB C/S/A）| 改後（新鍵：Model＋是否外包）|')
    emit('|---|---:|---:|')
    emit('| 合併後列數 | **%d** | **%d** |' % (len(old), len(new)))
    emit('| 其中 `M`（已併／可併）| %d | %d |' % (ko['M'], kn['M']))
    emit('| 其中 `M?`（有 Model 但 FOB 查不到→不敢併）| %d | **%d**（此形狀依裁定①消失）|' % (ko['M?'], kn['M?']))
    emit('| 其中 `U`（未指派 Model→未分類）| %d | %d |' % (ko['U'], kn['U']))
    emit('| 真的含 ≥2 顆 ART 的列 | %d | %d |' % (merged_rows(old), merged_rows(new)))
    emit('| 覆蓋的 (lean,ART) 組合 | %d | %d |' % (n_lean_art, sum(len(g['arts']) for g in new.values())))
    emit('| **Σqty（零損失）** | **%s** | **%s** |' % (q_old, q_new))
    emit('')
    emit('- 零損失：Σqty 改前 == 改後 → **%s**（%s vs %s）'
         % ('✅ 相同' if q_old == q_new else '🔴 不同', q_old, q_new))
    emit('- 覆蓋不漏：改前後 ART 集合完全相同 → **%s**'
         % ('✅ 相同' if
            sorted(a for g in old.values() for a in g['arts']) ==
            sorted(a for g in new.values() for a in g['arts']) else '🔴 不同'))
    emit('- ★**現行產品函式 `model_merge_groups()` 逐群比對**（期望與 **%s側** 一致）：'
         '　舊側 %s ／ 新側 %s → **%s**'
         % ('新' if EXPECT == 'new' else '舊',
            '一致' if hit_old else '不一致', '一致' if hit_new else '不一致',
            '✅ 符合期望' if same_as_prod else '🔴 不符期望 → 本表不可信／或改碼沒生效'))
    emit('')
    return old, new, same_as_prod


def main():
    work = os.path.join(os.environ.get('TEMP', '.'), 'a2_cmp_%d.db' % os.getpid())
    shutil.copyfile(BASE, work)
    os.environ['ATLAS_DB'] = work
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db          # noqa: E402

    conn = sqlite3.connect(work)
    conn.row_factory = sqlite3.Row
    vclause, vparams = db.version_where(conn)

    emit('# A2 改前／改後對照表 — 合併鍵拿掉 FOB（中樞裁定①）')
    emit('')
    emit('> **改前**：`(\'M\', model_id, FOB的(C,S,A))` ／ `(\'M?\', model_id, art)` ／ `(\'U\', art)`')
    emit('> **改後**：`(\'M\', model_id, 是否外包)` ／ `(\'U\', art)`　←「就這三個」的第三個(EOLR)見 §3')
    emit('')
    emit('本表由 `_a2_compare.py` 當場產生（**產生式，禁手改**）。')
    emit('材料＝ `%s` 的隔離複本，**recon 本尊零寫入**。' % os.path.basename(BASE))
    emit('全表只有結構與數量，ART／鞋型名以別名代稱，**真值不出現**。')
    emit('')

    # ── §1 真形狀 ────────────────────────────────────────────────────────────
    emit('## §1 真形狀（recon 隔離複本原樣）')
    emit('')
    n_model = conn.execute('SELECT COUNT(*) FROM model').fetchone()[0]
    n_assigned = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
    n_fob = conn.execute('SELECT COUNT(*) FROM ds02_fob').fetchone()[0]
    emit('**先講這段材料能證什麼、不能證什麼**（機器 B 實得，非引述）：')
    emit('')
    emit('| 合併鍵成分的來源 | 本機實得列數 |')
    emit('|---|---:|')
    emit('| `model` 表 | **%d** |' % n_model)
    emit('| `ob_articles.model_id` 非 NULL | **%d** |' % n_assigned)
    emit('| `ds02_fob` | **%d** |' % n_fob)
    emit('')
    if n_model == 0 and n_fob == 0:
        emit('→ **ART→Model 這一維在本機是空的**：每顆 ART 都落 `U`（未分類），')
        emit('　改前改後**必然**一模一樣。這段能證的是**零損失與無回歸**，')
        emit('　**證不了「鍵換了」**——那要 §2 的受控輸入。★據實寫，不拿這段的綠當成鍵換了的證據。')
        emit('')
    _, _, ok1 = section(conn, '§1 對照（真形狀）',
                        vclause, vparams,
                        db.model_merge_groups(conn)[1])

    # ── §2 受控輸入 ──────────────────────────────────────────────────────────
    emit('## §2 受控輸入（Model 歸屬走產品路徑 `transfer_arts()`；FOB 值為實驗變因）')
    emit('')
    emit('★**這一段的 Model 分組與 FOB C/S/A 是「受控輸入」，不是業務真相。**')
    emit('它測的是**演算法在同一輸入下的差異**，不得用來宣稱任何鞋型真的該併在一起。')
    emit('舊演算法沒有 FOB 資料**根本跑不出 `M` 群** → 不給輸入就沒有對照組。')
    emit('')

    # 取 6 顆**同一條線、外包旗標同為 0** 的 ART 當受控樣本（用別名列印，真值不出現）。
    # ★為什麼要挑同外包：①②兩條判讀的**前提**就是「外包相同」——前提不成立時它們什麼都沒測到。
    #   外包這一維改用 §2b 的**受控突變**單獨驗，一次只動一個變因。
    cand = conn.execute(
        '''SELECT d.lean, d.art, MAX(a.header_id) hid,
                  MAX(COALESCE(d.is_outsource_upper,0)) is_out
           FROM ds04_orders d JOIN ob_articles a ON a.art = d.art
           WHERE COALESCE(d.is_deleted,0)=0
           GROUP BY d.lean, d.art
           HAVING is_out = 0
           ORDER BY d.lean, d.art''').fetchall()
    by_lean = {}
    for r in cand:
        by_lean.setdefault(r['lean'], []).append(r)
    pick_lean, picks = None, None
    for lean, rs in sorted(by_lean.items()):
        if len(rs) >= 6:
            pick_lean, picks = lean, rs[:6]
            break
    if not picks:
        emit('🔴 **前提不成立**：找不到同一條線上有 ≥6 顆「同時在 ds04 與 ob_articles、且外包旗標=0」的 ART')
        emit('　→ §2 無法建立，**據實列為未驗**（R6：測不出來就不要假裝測得出來）。')
        conn.close()
        return 1

    alias = {r['art']: 'A%d' % (i + 1) for i, r in enumerate(picks)}
    emit('樣本：同一條線上的 6 顆 ART（別名 %s），**外包旗標一律實得 0**（挑出來的，不是改出來的）。'
         % '／'.join(alias[r['art']] for r in picks))
    emit('')
    emit('| 別名 | 指派 Model | 是否外包（**真資料實得，未改**）| FOB C/S/A（受控變因）|')
    emit('|---|---|---:|---|')

    # Model X: A1,A2,A3（FOB 值刻意不同／查不到）／Model Y: A4,A5（外包突變組）／A6 留未分類
    plan = [('X', (1.0, 2.0, 3.0)), ('X', (9.0, 9.0, 9.0)), ('X', None),
            ('Y', None), ('Y', None), (None, None)]
    outs = {r['art']: r['is_out'] for r in picks}
    assert set(outs.values()) == {0}, '樣本外包旗標必須全 0（前提，不成立就不該往下跑）'
    conn.close()

    made = {}
    for (r, (mk, sig)) in zip(picks, plan):
        if mk is None:
            continue
        if mk not in made:
            res = db.create_model('A2CMP_%s' % mk, display_name='A2對照用', user='test:a2_compare')
            assert res.get('ok'), res
            made[mk] = res['model_id']
        res = db.transfer_arts([{'art': r['art'], 'header_id': r['hid']}],
                               to_model_id=made[mk], user='test:a2_compare')
        assert res.get('ok') and res.get('count') == 1, res

    c2 = sqlite3.connect(work)
    c2.row_factory = sqlite3.Row
    for (r, (mk, sig)) in zip(picks, plan):
        if sig is not None:
            c2.execute('INSERT INTO ds02_fob (art, lc_cutting, lc_stitching, lc_assembly) VALUES (?,?,?,?)',
                       (r['art'],) + sig)
    c2.commit()
    for (r, (mk, sig)) in zip(picks, plan):
        emit('| %s | %s | %d | %s |' % (
            alias[r['art']], ('A2CMP_%s' % mk) if mk else '（不指派→未分類）',
            outs[r['art']], ('%s' % (sig,)) if sig else '（查不到）'))
    emit('')

    old2, new2, ok2 = section(c2, '§2 對照（受控輸入；★這是「鍵換了」的證據所在）',
                              vclause, vparams, db.model_merge_groups(c2)[1])

    # 逐樣本落位（別名，不含真值）
    def where(groups):
        m = {}
        for (lean, gkey), g in groups.items():
            if lean != pick_lean:
                continue
            for a in g['arts']:
                if a in alias:
                    m[alias[a]] = (gkey[0], frozenset(alias.get(x, '·') for x in g['arts']))
        return m

    wo, wn = where(old2), where(new2)
    emit('**逐樣本落位（同一條線內）**')
    emit('')
    emit('| 別名 | 改前：形狀／同列成員 | 改後：形狀／同列成員 |')
    emit('|---|---|---|')
    for r in picks:
        a = alias[r['art']]
        fo, fn = wo.get(a), wn.get(a)
        emit('| %s | `%s` ／ {%s} | `%s` ／ {%s} |' % (
            a, fo[0] if fo else '—', ','.join(sorted(fo[1])) if fo else '—',
            fn[0] if fn else '—', ','.join(sorted(fn[1])) if fn else '—'))
    emit('')

    # 判讀（機械，不靠人看）
    def same_row(x, y, w):
        return x in w and y in w and w[x][1] == w[y][1]

    verdicts = [
        ('①同 Model 同外包但 **FOB 值不同**（A1 vs A2）→ 改前分列、改後合併'
         '　＝**拿掉 FOB 的定義性差異**',
         (not same_row('A1', 'A2', wo)) and same_row('A1', 'A2', wn)
         and outs[picks[0]['art']] == outs[picks[1]['art']] == 0),
        ('②同 Model 同外包但 **FOB 查不到（舊鍵落 `M?`）**（A3 vs A1）→ 改前一顆一列、改後合併',
         (not same_row('A1', 'A3', wo)) and same_row('A1', 'A3', wn)
         and wo.get('A3', ('', ''))[0] == 'M?'),
        ('③`M?` 這個形狀在改後**完全消失**（它只為「FOB 查不到」而存在）',
         kinds(new2)['M?'] == 0 and kinds(old2)['M?'] > 0),
        ('④未指派 Model 者改前改後**都**自己一列（未分類不受本次改動影響）',
         wo.get('A6', ('', ''))[0] == 'U' and wn.get('A6', ('', ''))[0] == 'U'
         and len(wn.get('A6', ('', frozenset()))[1]) == 1),
        ('⑤零損失：Σqty 與 ART 集合改前 == 改後',
         sum(g['qty'] for g in old2.values()) == sum(g['qty'] for g in new2.values())
         and sorted(a for g in old2.values() for a in g['arts'])
         == sorted(a for g in new2.values() for a in g['arts'])),
    ]
    emit('**判讀（機械判定，不是看圖說故事）**')
    emit('')
    for name, ok in verdicts:
        emit('- %s **%s**' % (name, '✅' if ok else '🔴'))
    emit('')

    # ── §2b 外包這一維：受控突變（一次只動一個變因）────────────────────────
    emit('### §2b 「是否外包」真的進了鍵嗎 —— 受控突變（一次只動一個變因）')
    emit('')
    emit('A4／A5 同屬 `A2CMP_Y`、FOB 都查不到、外包實得都是 0。')
    emit('**只把 A5 的 `is_outsource_upper` 翻成 1**，其餘一切不動，看兩套鍵各自怎麼反應：')
    emit('')
    art4, art5 = picks[3]['art'], picks[4]['art']
    ctrl_o = same_row('A4', 'A5', wo)          # 對照組：突變前
    ctrl_n = same_row('A4', 'A5', wn)
    c2.execute('UPDATE ds04_orders SET is_outsource_upper=1 WHERE lean=? AND art=? '
               'AND COALESCE(is_deleted,0)=0', (pick_lean, art5))
    c2.commit()
    old3, new3 = build(c2, 'old', vclause, vparams), build(c2, 'new', vclause, vparams)
    wo3, wn3 = where(old3), where(new3)
    mut_o = same_row('A4', 'A5', wo3)          # 突變後
    mut_n = same_row('A4', 'A5', wn3)
    emit('| 情況 | 改前（舊鍵）A4/A5 同列？| 改後（新鍵）A4/A5 同列？|')
    emit('|---|---|---|')
    emit('| 對照組：A5 外包 = 0（原樣）| %s | %s |'
         % ('是' if ctrl_o else '否', '**是**' if ctrl_n else '否'))
    emit('| 突變：A5 外包 = 1 | %s | %s |'
         % ('是' if mut_o else '否', '否' if not mut_n else '**是**'))
    emit('')
    q_old3 = sum(g['qty'] for g in old3.values())
    q_new3 = sum(g['qty'] for g in new3.values())
    verdicts += [
        ('⑥**對照組**：同 Model 同外包（都 0）→ 改後合併成一列（不合併的話 ⑦ 就證不出因果）',
         ctrl_n and not ctrl_o),
        ('⑦**突變**：只把 A5 外包翻成 1 → 改後**立刻拆開**＝是否外包**真的在新鍵裡**',
         not mut_n),
        ('⑧**反向對照**：同一個突變下，**舊鍵兩種情況都不合併**＝舊鍵對外包無感，'
         '⑦ 的差異來自新鍵而非資料變動本身',
         (not ctrl_o) and (not mut_o)),
        ('⑨突變後仍零損失（Σqty 改前 == 改後）',
         q_old3 == q_new3 == sum(g['qty'] for g in new2.values())),
    ]
    for name, ok in verdicts[-4:]:
        emit('- %s **%s**' % (name, '✅' if ok else '🔴'))
    emit('')
    c2.execute('UPDATE ds04_orders SET is_outsource_upper=0 WHERE lean=? AND art=? '
               'AND COALESCE(is_deleted,0)=0', (pick_lean, art5))
    c2.commit()
    emit('（突變只寫隔離複本，跑完即還原；recon 本尊全程零寫入。）')
    emit('')

    # ── §3 第三個成分：EOLR ──────────────────────────────────────────────────
    c3 = sqlite3.connect(work)
    c3.row_factory = sqlite3.Row
    dup = c3.execute('SELECT COUNT(*) FROM (SELECT month, lean FROM lean_eolr_settings '
                     'GROUP BY month, lean HAVING COUNT(DISTINCT eolr) > 1)').fetchone()[0]
    n_set = c3.execute('SELECT COUNT(*) FROM lean_eolr_settings').fetchone()[0]
    n_lean = c3.execute('SELECT COUNT(DISTINCT lean) FROM ds04_orders '
                        'WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    mixed_out = c3.execute('''SELECT COUNT(*) FROM (SELECT lean, art FROM ds04_orders
        WHERE COALESCE(is_deleted,0)=0 GROUP BY lean, art
        HAVING COUNT(DISTINCT COALESCE(is_outsource_upper,0)) > 1)''').fetchone()[0]
    c3.close()
    emit('## §3 第三個成分「EOLR 設定」為什麼不另外進 gkey（保守預設，D-31 已記錄）')
    emit('')
    emit('| 事實（本機實得）| 值 |')
    emit('|---|---:|')
    emit('| `lean_eolr_settings` 列數 | %d |' % n_set)
    emit('| ds04 相異 `lean` 數 | %d |' % n_lean)
    emit('| 同一 `(month, lean)` 對到 **多個** EOLR 的組數 | **%d** |' % dup)
    emit('')
    emit('- EOLR 是 **`(lean, month)` 的設定**（`lean_eolr_settings`），不是 ART 的屬性；')
    emit('　產品端一律 `eolr = eolr_map.get(lean, 120)`。上表 `dup=%d` ＝ **lean 唯一決定 EOLR**。' % dup)
    emit('- 合併鍵的外層本來就是 `lean`（`groups[(lean, gkey)]`）→ **同一列必然同 EOLR**，')
    emit('　「同 Model 同外包同 EOLR ＝ 同一組」這條**已經被滿足**。')
    emit('- 反過來「不同 lean 但 EOLR 相同就該併」則**不採**（保守預設）：那會把不同產線併成一列，')
    emit('　牴觸畫面以 lean 分段的結構，且屬「錯合併」——**寧可不合併，不可錯合併**（產品碼原註）。')
    emit('　★新鍵是舊鍵的**更細切分**方向，不會製造出新的錯合併。')
    emit('- `model_merge_groups(conn)` **不接 month 參數**，函式內拿不到 EOLR；要進鍵得先改簽章，')
    emit('　那是另一題。**本批不動**，據實記錄。')
    emit('')
    emit('## §4 本批**不順手改**的兩件事（記錄，不夾帶）')
    emit('')
    emit('1. 同一 `(lean, ART)` 底下**外包旗標不一致**的組數 ＝ **%d**（真資料實得）。' % mixed_out)
    emit('   現行以 `MAX(is_outsource_upper)` 收斂成一個值，**A2 沿用不動**——')
    emit('   改成「依外包分列」會讓同一顆 ART 出現在同一條線的兩列，而下游 `_mv()` 是')
    emit('   **逐 ART 加總移出量**（`database.py:5176`）→ 會**重複計算**。那是另一題。')
    emit('   ★列入 `JIM_QUESTIONS`：同一 ART 同線同時有外包與非外包訂單，該分列還是取 MAX？')
    emit('2. FOB 相關欄位（`fob_csa` 端點欄、`_fob_csa_index()`）**只加不改**：鍵不再用它，')
    emit('   但欄位與函式原地保留（R2），未來分析層要接得回去。')
    emit('')

    reds = [n for n, ok in verdicts if not ok] + \
           ([] if ok1 else ['§1 產品輸出不符期望（--expect=%s）' % EXPECT]) + \
           ([] if ok2 else ['§2 產品輸出不符期望（--expect=%s）' % EXPECT])
    emit('---')
    emit('')
    emit('**對照表結論**：判讀 %d 條，🔴 %d 條。' % (len(verdicts) + 2, len(reds)))
    for r in reds:
        emit('- 🔴 %s' % r)
    if not reds:
        emit('- 改前／改後差異**完全落在預期形狀上**：`M?` 消失、FOB 不再影響分列、')
        emit('  未分類與 Σqty 不受影響。可以進入改碼。')

    for p in (work, work + '-shm', work + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass

    if OUT:
        with io.open(OUT, 'w', encoding='utf-8') as f:
            f.write('\n'.join(LINES) + '\n')
        print('\n[對照表已寫出] %s' % OUT)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
