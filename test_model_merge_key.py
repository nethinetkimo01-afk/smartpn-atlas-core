# -*- coding: utf-8 -*-
"""test_model_merge_key.py — 編製表「取數鍵改 Model」的驗收（中樞令 2026-07-24 B①②③）。

驗三條規則，每條都在**真形狀資料**上跑（非合成），且每條都有紅向對照：
  ① 取數/對應鍵＝**Model**（ART→Model），鞋型名只是顯示
  ② 合併條件＝**同 Model 且 FOB 的 C/S/A 相同**；不同 Model 即使同鞋名**絕不合併**
  ③ 未指派 Model 的 ART **獨立列出**、標「未分類」，不與任何列合併

★資料來源（R10 口徑）：`D:\\smartpn-secrets\\sandbox\\me129_sandbox.db`（ME129 快照的可寫副本，
  repo 外）。本測試**複製一份到隔離工作檔**再動，正式庫/沙盒庫零寫入。真值不入 repo：
  本檔只斷言**數量與結構**，任何列印都不含鞋型名／ART。

跑法：python test_model_merge_key.py

★★ 警語（2026-07-31 A2 批加，**只加註解、一行判準都沒動**）：
   規則 ② 已被**中樞總單 A2／RULING-0728 裁定①**取代——
   現階段合併鍵 ＝ **(ART→所屬 Model) ＋ 是否外包 ＋ EOLR 設定**，**不管 FOB**。
   本檔的 ② 仍在驗舊規格（「同 Model 且 FOB 的 C/S/A 相同」），
   **對 A2 之後的產品碼會判紅——那是預期的，不是產品壞了。**

   ★**A2 批刻意不改本檔的判準**（D-32／R17：嚴禁改斷言判準去遷就批次）：
   本檔的來源庫 `D:\\smartpn-secrets\\sandbox\\me129_sandbox.db` **機器 B 沒有**
   → 改了也**跑不起來**，就無法用紅向證明「改的是規格、不是把斷言調鬆」。
   **改判準這件事本身排 `PENDING_RELEASE` P-38**，留給有沙盒庫的機器連同紅向一起做。
   A2 的實跑驗收在 `test_a2_merge_key_no_fob.py`（recon 基材 35 綠/0 紅）
   ＋ `_a2_redproof.py`（紅向 11 綠/0 紅）。
"""
import os
import shutil
import sqlite3
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
SRC_DB = os.environ.get('ATLAS_MODEL_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'model_key_test_%d.db' % os.getpid())

RESULTS = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


def _swap_src(db, fn_name, pairs):
    """紅向修理隊 C:把產品函式原始碼依 pairs 逐一 RF.replace_once(錨點必須恰好 1 次),
    exec 回 database 模組命名空間(行程內換函式)。回 (機制層錯誤或 None, 還原函式)。"""
    import inspect
    orig = getattr(db, fn_name)
    try:
        src = inspect.getsource(orig).replace('\r\n', '\n')
        for old, new in pairs:
            src = RF.replace_once(src, old, new)
        exec(compile(src, db.__file__, 'exec'), db.__dict__)
    except RF.RedInvalid as ex:
        return str(ex), (lambda: setattr(db, fn_name, orig))
    if getattr(db, fn_name) is orig:
        return '破壞沒下成功:%s 沒被換掉' % fn_name, (lambda: None)
    return None, (lambda: setattr(db, fn_name, orig))


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok), detail))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def rows_of(detail):
    return [m for lg in detail['leans'] for m in lg['models']]


def main():
    if not os.path.isfile(SRC_DB):
        print('[X] 找不到真形狀庫：%s（本機才有；R21 換機視同未測）' % SRC_DB)
        return 2
    shutil.copyfile(SRC_DB, WORK)
    for suf in ('-shm', '-wal'):
        try:
            os.remove(WORK + suf)
        except OSError:
            pass

    os.environ['ATLAS_DB'] = WORK
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db          # noqa: E402
    import migrate                 # noqa: E402

    conn = sqlite3.connect(WORK)
    migrate.apply_all(conn, verbose=False)      # 確保 M022（model / model_id / 審計表）在
    conn.commit()
    conn.row_factory = sqlite3.Row

    # ★ds04_orders 沒有 month 欄（訂單不分月）；month 只影響 EOLR 與手填值 → 取設定最多的那個月。
    month = (conn.execute("SELECT month FROM lean_eolr_settings GROUP BY month "
                          "ORDER BY COUNT(*) DESC LIMIT 1").fetchone() or ['2026-06'])[0]
    tot_qty = conn.execute('SELECT COALESCE(SUM(qty),0) FROM ds04_orders '
                           'WHERE COALESCE(is_deleted,0)=0').fetchone()[0]
    n_lean_art = conn.execute('SELECT COUNT(*) FROM (SELECT DISTINCT lean, art FROM ds04_orders '
                              'WHERE COALESCE(is_deleted,0)=0)').fetchone()[0]
    n_lean_name = conn.execute('SELECT COUNT(*) FROM (SELECT DISTINCT lean, model_name FROM ds04_orders '
                               'WHERE COALESCE(is_deleted,0)=0)').fetchone()[0]
    print('=' * 78)
    print('test_model_merge_key — 編製表取數鍵改 Model（真形狀資料）')
    print('=' * 78)
    print('工作副本：%s' % WORK)
    print('口徑：ds04 未刪訂單 (lean,ART) 組合 = %d；舊鍵 (lean,鞋名) 組合 = %d；總量 Σqty = %s'
          % (n_lean_art, n_lean_name, tot_qty))
    print('')

    # ── 前提：**本測試自己造出「尚未指派 Model」的起點**，不依賴來源庫當時的狀態 ──────
    # ★為什麼要主動重置（實得 2026-07-24）：沙盒庫已被 USER-SIM 跑過一次 derive → 帶著歸屬，
    #   於是「改造前應全未分類」這條前提在第二次跑時直接紅。**前提要由測試建立，不是碰運氣**
    #   （R6：測「X 情況下 Y」之前，先讓 X 真的成立並斷言它成立）。
    reset_n = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
    conn.execute('UPDATE ob_articles SET model_id=NULL')
    conn.execute("DELETE FROM model_transfer_log WHERE action='auto_ds02_fob'")
    conn.execute("DELETE FROM model")
    conn.commit()
    print('（前提重置：把工作副本的 %d 筆 Model 歸屬清成 NULL，並清掉自動指派的 Model 與軌跡）' % reset_n)
    pre_assigned = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
    print('── 階段 1：尚未挖對照（model_id 全空）→ 依規則③ 應**全部未分類、絕不合併** ' + '─' * 6)
    d0 = db.get_bianzhi_detail(month)
    check('取得編製表明細成功（月份 %s）' % month, d0.get('ok'), d0.get('error', '')[:120])
    r0 = rows_of(d0)
    check('①前提：改造前 ob_articles 沒有任何 Model 歸屬', pre_assigned == 0,
          'model_id 非空列數=%d' % pre_assigned)
    unc0 = [m for m in r0 if m.get('unclassified')]
    check('③未指派 Model → 每一列都標「未分類」', len(unc0) == len(r0),
          '未分類 %d / 全部 %d 列' % (len(unc0), len(r0)))
    check('③未分類的列**一列只有一顆 ART**（絕不與任何列合併）',
          all(len([a for a in (m['arts'] or '').split(',') if a]) == 1 for m in unc0),
          '最大 ART 數=%d' % max([len((m['arts'] or '').split(',')) for m in unc0] or [0]))
    check('③列數 == ds04 的 (lean,ART) 組合數（＝完全不合併）', len(r0) == n_lean_art,
          '實得 %d 列 vs (lean,ART)=%d' % (len(r0), n_lean_art))
    q0 = sum(m['qty'] or 0 for m in r0)
    check('零損失：不合併時總量與 ds04 相同', q0 == tot_qty, 'Σqty=%s vs %s' % (q0, tot_qty))

    # ── 階段 2：從 DS-02 報價表挖 Model↔ART 對照（D-54③ 先挖原始檔）───────────
    print('')
    print('── 階段 2：從 ds02_fob 挖 Model↔ART 對照並落格（可逆、留痕）' + '─' * 14)
    dry = db.derive_models_from_fob(dry_run=True)
    check('乾跑成功且不寫任何東西', dry.get('ok') and
          conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0] == 0,
          '乾跑預計建 %s 個 Model、指派 %s 顆 ART' % (dry.get('models_created'), dry.get('arts_assigned')))
    res = db.derive_models_from_fob(user='test:model_key')
    check('真跑成功', res.get('ok'), str({k: v for k, v in res.items() if k != 'conflicts'})[:220])
    n_model = conn.execute('SELECT COUNT(*) FROM model').fetchone()[0]
    n_assigned = conn.execute('SELECT COUNT(*) FROM ob_articles WHERE model_id IS NOT NULL').fetchone()[0]
    n_log = conn.execute("SELECT COUNT(*) FROM model_transfer_log WHERE action='auto_ds02_fob'").fetchone()[0]
    check('Model 表已建（來源＝ds02_fob.model_no 唯一鍵）', n_model >= 100, 'model 列數=%d' % n_model)
    check('每一筆自動指派都留了審計軌跡（可逆）', n_log == n_assigned and n_assigned > 0,
          '指派 %d 筆／log %d 筆' % (n_assigned, n_log))
    check('自動指派不覆蓋人的決定（本輪原本就全空 → 衝突數必為 0）', res.get('conflict_count') == 0,
          '衝突=%s' % res.get('conflict_count'))
    # 單型：再跑一次應 no-op
    res2 = db.derive_models_from_fob(user='test:model_key')
    check('單型：重跑一次 no-op（不重複指派、不重複建 Model）',
          res2.get('arts_assigned') == 0 and res2.get('models_created') == 0,
          '第二次：建 %s／指派 %s' % (res2.get('models_created'), res2.get('arts_assigned')))

    # ── 階段 3：改造後的合併行為 ────────────────────────────────────────────
    print('')
    print('── 階段 3：取數鍵＝Model 之後的合併行為（規則①②③）' + '─' * 18)
    d1 = db.get_bianzhi_detail(month)
    check('取得編製表明細成功', d1.get('ok'), d1.get('error', '')[:120])
    r1 = rows_of(d1)
    q1 = sum(m['qty'] or 0 for m in r1)
    check('零損失：合併後總量與 ds04 完全相同（合併只改分列，不改量）', q1 == tot_qty,
          'Σqty=%s vs %s' % (q1, tot_qty))
    check('①每一列都帶 Model 取數鍵或明確標未分類（沒有第三種狀態）',
          all(bool(m.get('model_key')) != bool(m.get('unclassified')) for m in r1),
          '列數=%d' % len(r1))
    unc1 = [m for m in r1 if m.get('unclassified')]
    check('③仍有未分類者 → 每列仍只有一顆 ART',
          all(len([a for a in (m['arts'] or '').split(',') if a]) == 1 for m in unc1),
          '未分類 %d 列' % len(unc1))

    # 逐列重算合併鍵，斷言「同列必同 Model 且同 C/S/A」
    # ★本檢查自己**獨立重算** ART→Model（不呼叫被測的 model_index），但必須用**同一條規則**：
    #   ① ob_articles.model_id（人指派）；② 該 ART 不在 ob_articles 時，ds02_fob.model_no 對到的 model。
    #   第一版只查 ①，於是「① 與 ② 混在同一列」被誤判成違規 14 列——**假紅**，而假紅會逼人去關斷言。
    art_model = {r['art']: r['model_id'] for r in conn.execute(
        'SELECT art, model_id FROM ob_articles WHERE model_id IS NOT NULL')}
    for r in conn.execute("SELECT f.art, m.id AS mid FROM ds02_fob f JOIN model m "
                          "ON m.model_key = f.model_no WHERE TRIM(COALESCE(f.model_no,'')) <> ''"):
        art_model.setdefault(r['art'], r['mid'])
    fob = {}
    for r in conn.execute('SELECT art, lc_cutting, lc_stitching, lc_assembly FROM ds02_fob'):
        vals = (r['lc_cutting'], r['lc_stitching'], r['lc_assembly'])
        fob[r['art']] = None if any(v is None for v in vals) else vals
    mixed_model, mixed_csa = [], []
    for m in r1:
        arts = [a for a in (m['arts'] or '').split(',') if a]
        if len(arts) < 2:
            continue
        mids = {art_model.get(a) for a in arts}
        sigs = {fob.get(a) for a in arts}
        if len(mids) > 1:
            mixed_model.append(len(arts))
        if len(sigs) > 1 or None in sigs:
            mixed_csa.append(len(arts))
    merged = [m for m in r1 if len([a for a in (m['arts'] or '').split(',') if a]) > 1]
    check('②任何一列都**不含兩個不同 Model**（不同 Model 絕不合併）', not mixed_model,
          '合併列 %d／違規 %d' % (len(merged), len(mixed_model)))
    check('②任何合併列的 FOB C/S/A **完全相同**（且沒有 C/S/A 未知者混進來）', not mixed_csa,
          '違規 %d' % len(mixed_csa))

    # ★紅向（規則②的核心）：同鞋名、不同 Model 的 ART，改造前被併成一列、改造後必分開
    same_name_multi = conn.execute('''
        SELECT d.lean, d.model_name, COUNT(DISTINCT a.model_id) nm, COUNT(DISTINCT d.art) na
        FROM ds04_orders d JOIN ob_articles a ON a.art = d.art
        WHERE COALESCE(d.is_deleted,0)=0 AND a.model_id IS NOT NULL
        GROUP BY d.lean, d.model_name HAVING nm > 1 ORDER BY nm DESC''').fetchall()
    check('★紅向②-前提：真資料裡確實存在「同鞋名、不同 Model」的群（否則本規則沒測到東西）',
          len(same_name_multi) > 0, '同名異 Model 的 (lean,鞋名) 群數=%d，最多一群含 %s 個 Model'
          % (len(same_name_multi), same_name_multi[0]['nm'] if same_name_multi else 0))
    # ★依 **ART 歸屬** 判，不依顯示名判：同一群裡的 ART 可能帶不同的 ds04 鞋名寫法，
    #   用顯示名去對會少算（第一版就是這樣誤判 2 群＝假紅）。
    def rows_covering(dd, lean, arts):
        want = set(arts)
        return [m for lg in dd['leans'] if lg['lean'] == lean for m in lg['models']
                if want & {a for a in (m['arts'] or '').split(',') if a}]

    def split_check(dd):
        bad_, n_ = [], 0
        for row in same_name_multi:
            arts = [r['art'] for r in conn.execute(
                'SELECT DISTINCT art FROM ds04_orders WHERE COALESCE(is_deleted,0)=0 '
                'AND lean=? AND model_name=?', (row['lean'], row['model_name']))]
            got = rows_covering(dd, row['lean'], arts)
            n_ += len(got)
            if len(got) < row['nm']:
                bad_.append((row['lean'], row['nm'], len(got)))
        return bad_, n_

    old_rows_for_those = len(same_name_multi)
    bad, new_rows_for_those = split_check(d1)
    check('★紅向②：這些群改造後**至少被拆成 Model 數那麼多列**（舊鍵只會有 1 列）',
          not bad, '違規群數=%d' % len(bad))
    check('★紅向②-對照數字：同一批群，舊鍵 %d 列 → 新鍵 %d 列（證明鍵真的換了）'
          % (old_rows_for_those, new_rows_for_those), new_rows_for_those > old_rows_for_those,
          '舊 %d → 新 %d' % (old_rows_for_those, new_rows_for_those))
    # 紅向②(紅向修理隊 C 改):原本「舊鍵 N 列」是測試自己假設的常數(恆等式)。改成真的讓產品在舊鍵下跑:
    #   把 database.model_merge_groups 的合併鍵由 ('M', model_id, is_out) 改回以 ds04 鞋型名為鍵
    #   (RF.replace_once 錨點唯一,行程內換函式),重跑 get_bianzhi_detail,用同一個 split_check 判。
    _mech2, _undo2 = _swap_src(db, 'model_merge_groups', [(
        "gkey, note = ('M', mi['model_id'], is_out), ''",
        "gkey, note = ('N', (row['model_name'] or '').strip(), is_out), ''")])
    _red2 = []
    try:
        if _mech2 is None:
            _dr = db.get_bianzhi_detail(month)
            _bad_r, _n_r = split_check(_dr)
            _red2 = [('紅向②拆列', not _bad_r, _n_r)]
            print('  紅向② 舊鍵(鞋型名)下:同一批群 %d 列、未拆開 %d 群' % (_n_r, len(_bad_r)))
    finally:
        _undo2()
    _v(RF.judge('紅向② 合併鍵退回鞋型名(壞版 model_merge_groups)', '紅向②拆列',
                RF.observations([('紅向②拆列', not bad, new_rows_for_those)]), _red2, _mech2))
    check('★紅向③-對照數字：改造前全未分類 %d 列 → 挖對照後未分類降到 %d 列（證明未分類不是恆真）'
          % (len(r0), len(unc1)), len(unc1) < len(r0), '%d → %d' % (len(r0), len(unc1)))
    # 紅向框架:正向 = 階段 1(無 Model 歸屬,「每列都未分類」成立);紅向 = 階段 3(挖了 Model 歸屬)同一斷言重跑
    _v(RF.judge('紅向③ 挖 Model 歸屬後「每列都未分類」', '③全未分類',
                RF.observations([('③全未分類', len(unc0) == len(r0), (len(unc0), len(r0)))]),
                [('③全未分類', len(unc1) == len(r1), (len(unc1), len(r1)))],
                None if n_assigned > 0 else '破壞沒下成功:derive_models_from_fob 指派 0 筆'))
    print('')
    print('列數變化：階段1（無 Model）%d 列 → 階段3（Model 為鍵）%d 列；舊鍵 (lean,鞋名) 為 %d 列'
          % (len(r0), len(r1), n_lean_name))
    print('未分類：%d 列（%.1f%%）；合併列：%d 列' % (len(unc1), 100.0 * len(unc1) / max(1, len(r1)),
                                                   len(merged)))

    # ── 階段 4：手填值改以**合併群鍵**為鍵（M023）──────────────────────────────
    print('')
    print('── 階段 4：手填值以群鍵為鍵（同名多列各存各的，不互相覆蓋）' + '─' * 12)
    split = None
    for lg in d1['leans']:
        by_name = {}
        for m in lg['models']:
            by_name.setdefault(m['model_name'], []).append(m)
        for nm, ms in by_name.items():
            if len(ms) >= 2 and all(m.get('group_key') for m in ms):
                split = (lg['lean'], nm, ms[:2])
                break
        if split:
            break
    check('階段4 前提：真資料裡找得到「同鞋名被拆成多列」的例子（否則本題沒測到東西）',
          split is not None, '找到：LEAN=%s，該名 %d 列' % (split[0], len(split[2])) if split else '無')
    if split:
        lean, nm, (rowA, rowB) = split
        check('階段4 前提：兩列的群鍵不同（鍵真的分得開）',
              rowA['group_key'] != rowB['group_key'],
              'A=%s… B=%s…' % (rowA['group_key'][:24], rowB['group_key'][:24]))
        r1 = db.set_bianzhi_group_manual(lean, rowA['group_key'], month, headcount=11, manager_mp=1)
        r2 = db.set_bianzhi_group_manual(lean, rowB['group_key'], month, headcount=22, manager_mp=2)
        check('階段4 兩列各自寫入手填值成功', r1.get('ok') and r2.get('ok'),
              '%s／%s' % (r1.get('ok'), r2.get('ok')))
        d2 = db.get_bianzhi_detail(month)
        got = {m['group_key']: m for lg in d2['leans'] if lg['lean'] == lean for m in lg['models']}
        gA, gB = got.get(rowA['group_key']), got.get(rowB['group_key'])
        check('階段4 重讀後 A 列＝11、B 列＝22（各存各的，沒有互相覆蓋）',
              gA and gB and gA['bianzhi'] == 11 and gB['bianzhi'] == 22,
              'A=%s B=%s' % (gA and gA['bianzhi'], gB and gB['bianzhi']))
        # ★協理給只在「該列有鎖定版 IE」時才會回值（沒鎖定版 → 全欄空，既有規矩）。
        #   找到的樣本若沒鎖定版，就據實改驗**落格值**（直接查表），不假裝端點會回它。
        if gA and gB and gA.get('has_locked') and gB.get('has_locked'):
            check('階段4 協理給也各自獨立（A=1、B=2）',
                  gA['xieligei'] == 1 and gB['xieligei'] == 2,
                  'A=%s B=%s' % (gA['xieligei'], gB['xieligei']))
        else:
            stored = {r['group_key']: r['manager_mp'] for r in conn.execute(
                'SELECT group_key, manager_mp FROM bianzhi_group_manual WHERE lean=? AND month=?',
                (lean, month))}
            check('階段4 協理給各自獨立（樣本列無鎖定版 → 端點依既有規矩不回值，改驗落格值）',
                  stored.get(rowA['group_key']) == 1 and stored.get(rowB['group_key']) == 2,
                  '落格 A=%s B=%s（口徑：直接查 bianzhi_group_manual）'
                  % (stored.get(rowA['group_key']), stored.get(rowB['group_key'])))
        # ★紅向：用**舊的、以鞋型名為鍵**的寫法寫一個值 → 分列後的兩列都**不得**沿用它
        #   （沿用就代表又回到「一個名字餵多列」的錯合併形狀）。
        _w99 = db.set_bianche_model_manual(lean, nm, month, manager_mp=99, headcount=99)
        d3 = db.get_bianzhi_detail(month)
        got3 = {m['group_key']: m for lg in d3['leans'] if lg['lean'] == lean for m in lg['models']}
        a3, b3 = got3.get(rowA['group_key']), got3.get(rowB['group_key'])
        # 紅向4(紅向修理隊 C 改):原本只是「舊鍵寫 99 後產品照設計不變」(觀測值不變,證不出會紅)。
        #   改成在產品碼上下破壞:get_bianzhi_detail 取手填值時不看群鍵(新表)、且拿掉「同名多列不猜」守衛,
        #   一律以 (lean, 鞋型名) 取舊表值(= 取數鍵退回鞋名的回歸)。正向 = 同一份資料(已寫 99)、原產品函式。
        _bo4 = RF.observations([('階段4各存各的', bool(a3 and b3 and a3['bianzhi'] == 11 and b3['bianzhi'] == 22),
                                 (a3 and a3['bianzhi'], b3 and b3['bianzhi']))])
        _mech4, _undo4 = _swap_src(db, 'get_bianzhi_detail', [
            ("gm = gmanual.get((lean, g['group_key']))", "gm = None"),
            ("legacy_key = (lean, solo[0]) if solo else None", "legacy_key = (lean, model)")])
        if _mech4 is None and not (_w99 or {}).get('ok', True):
            _mech4 = '破壞前提不成立:舊鍵寫入失敗 %s' % _w99
        _red4 = []
        try:
            if _mech4 is None:
                d4 = db.get_bianzhi_detail(month)
                got4 = {m['group_key']: m for lg in d4['leans'] if lg['lean'] == lean for m in lg['models']}
                a4, b4 = got4.get(rowA['group_key']), got4.get(rowB['group_key'])
                _red4 = [('階段4各存各的', bool(a4 and b4 and a4['bianzhi'] == 11 and b4['bianzhi'] == 22),
                          (a4 and a4['bianzhi'], b4 and b4['bianzhi']))]
        finally:
            _undo4()
        _v(RF.judge('紅向4 手填值鍵退回鞋型名(壞版 get_bianzhi_detail)', '階段4各存各的', _bo4, _red4, _mech4))
        check('★紅向4：以舊鍵（鞋型名）寫 99 → 分列後兩列都不受影響（仍 11／22）',
              a3 and b3 and a3['bianzhi'] == 11 and b3['bianzhi'] == 22,
              'A=%s B=%s（舊鍵值 99 沒有滲進來）' % (a3 and a3['bianzhi'], b3 and b3['bianzhi']))

    conn.close()
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)                      # ★真資料工作副本用畢即刪（入規27）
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
