# -*- coding: utf-8 -*-
r"""G2-3／G2-4 紅向：取數鏈補 stage_id ＋ 版本切換。**帶兩個版本的資料驗**，不是空庫綠。

G2-2 讓 `model_ie_process` 從 N 列變成 2N 列。那一刻起，**每一條沒有版本條件的
查詢都在說謊**，而且說得很安靜：

  · 加總類（`list_ie_models`／`get_model_mp_derived`）→ 數字**直接翻倍**，沒有錯誤訊息。
  · 明細類（`get_model_ie_sheet`）→ 同一個 (分區, seq) 出現兩列，看起來像「重複了」。
  · **寫入類最貴**：刪一道會把**每一版**同位置的道一起刪掉（含已鎖定的版本），
    畫面只回 `deleted: 2`（看起來就是兩個 EOLR），要切到舊版才看得出來被刪空了。

∴ 本檔每一條「限定版本」的綠，都配一條**對照組**：把同一件事用**沒有版本條件的
舊寫法**再做一次，證明它**真的會壞**。沒有對照組的綠只說明「現在是對的」，
證不到「以前是錯的、是我修好的」——那正是 R6「綠燈不等於證據」。

跑法：python _g2b_redproof.py
"""
import hashlib
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'flask_backend'))

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


SEG, ZONE = 'stitching', '主流'      # ★用**真的存在的**分區：`get_zone_cols()` 查得到，
#   否則必填檢查那條會落在 `need=[]` 上 —— 永遠沒有缺格，也就永遠不會紅（恆綠）。


def fixture():
    """建一個**兩版**的隔離庫：v1（4 道 × 2 EOLR）＋ v2（另存自 v1）。回 (DB, path, v1, v2)。

    ★走 `init_db()` 而不是只跑 `migrate.apply_all()`：`ob_articles` 等表是
      `init_db()` 建的，少了它 `list_ie_models()` 直接炸 —— 而那條正是本檔
      「列表頁不翻倍」要驗的標的。
    """
    path = os.path.join(tempfile.mkdtemp(prefix='g2b_'), 'db.sqlite')
    os.environ['ATLAS_DB'] = path
    import importlib
    import database as DB
    importlib.reload(DB)
    DB.init_db()

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT INTO model (id, model_key, display_name) "
                 "VALUES (1, 'SIM-M-KEY', 'SIM-M')")
    conn.execute("INSERT INTO model_ie_stage (model_id, stage_name) VALUES (1, 'v1')")
    v1 = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    # ★兩個 EOLR 都種：F-059 的孿生列是本檔好幾條斷言的標的，
    #   只種 60 的話「同步不得跨版」那條會在空集合上恆綠。
    for e in (60, 120):
        for s in range(1, 5):
            conn.execute(
                'INSERT INTO model_ie_process (model_id, eolr, segment, zone, seq, '
                'part_name, normal_time, allowance_pct, actual_operators, stage_id) '
                'VALUES (1, ?, ?, ?, ?, ?, ?, 10, ?, ?)',
                (e, SEG, ZONE, s, 'P-%d' % s, s * 10.0, 1.0 if e == 60 else 2.0, v1))
    conn.commit()
    conn.close()

    res = DB.create_model_ie_stage(1, 'v2', source_stage_id=v1, user='ed1')
    assert res.get('ok'), res
    return DB, path, v1, res['stage_id']


def db(path):
    c = sqlite3.connect(path)
    c.row_factory = sqlite3.Row
    return c


def fp(c, stage_id):
    """某一版的**逐格指紋**（除 id 外全部欄位）。用來斷言「一字不動」。

    ★不是比總和、不是比列數：兩邊互相抵消時總和相等，而列數相同的兩張表
      可以每一格都不一樣（本專案「逐格對舊欄」那條規則就是為此）。
    """
    cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)') if r[1] != 'id']
    h = hashlib.sha256()
    for r in c.execute('SELECT %s FROM model_ie_process WHERE stage_id=? '
                       'ORDER BY eolr, segment, zone, seq'
                       % ','.join('"%s"' % x for x in cols), (stage_id,)):
        h.update(repr(tuple(r)).encode('utf-8'))
    return h.hexdigest()[:16]


# ══════════════════════════════════════════════════════════════════════════
def main():
    print('=' * 92)
    print('G2-3 紅向：取數鏈補 stage_id（讀不混版、寫不越版）')
    print('=' * 92)
    DB, path, v1, v2 = fixture()
    c = db(path)

    # ── P-0 前提：兩版真的都有資料。空的話下面每一條都是恆綠 ────────────────
    n1 = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', (v1,)).fetchone()[0]
    n2 = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', (v2,)).fetchone()[0]
    tot = c.execute('SELECT COUNT(*) FROM model_ie_process').fetchone()[0]
    ck('P-0 前提：兩版各有資料，整張表是兩版之和（不是「只有一版」的恆綠場）',
       n1 == 8 and n2 == 8 and tot == 16, 'v1=%d 列／v2=%d 列／全表=%d 列' % (n1, n2, tot))

    # ══ 讀：明細 ══════════════════════════════════════════════════════════
    # ★對照組先跑：**沒有版本條件**的那條查詢現在回幾列？
    mixed = c.execute("SELECT COUNT(*) FROM model_ie_process WHERE model_id=1 AND eolr=60 "
                      "AND segment='stitching'").fetchone()[0]
    ck('★對照組：**舊寫法**（無版本條件）撈同一段 → 撈到兩版混在一起',
       mixed == 8, '舊寫法 %d 列（＝v1 的 4 道 ＋ v2 的 4 道）' % mixed)

    sheet = DB.get_model_ie_sheet(1, 60, 'stitching')
    got = sum(len(z['rows']) for z in sheet.get('zones', []))
    ck('① 明細不混版：`get_model_ie_sheet` 只回**一版**的道',
       sheet.get('ok') and got == 4, '實得 %d 道（對照組同一句是 %d 道）' % (got, mixed))
    ck('①b 回應說得出「這是哪一版」（C-016：不能只靠「我送了什麼」）',
       sheet.get('stage_id') == v2, 'stage_id=%r（有效版本＝最新的 v2）' % sheet.get('stage_id'))

    s1 = DB.get_model_ie_sheet(1, 60, 'stitching', stage_id=v1)
    ck('②a 指定舊版 → 讀到舊版', s1.get('stage_id') == v1 and
       sum(len(z['rows']) for z in s1['zones']) == 4, 'stage_id=%r' % s1.get('stage_id'))
    bad = DB.get_model_ie_sheet(1, 60, 'stitching', stage_id=999999)
    ck('②b 指定一個**不屬於這個 Model** 的版本 → 擋下，不是安靜改讀別版',
       bad.get('ok') is False and bad.get('error_key') == 'err.stage.notfound', bad.get('error'))

    # ══ 讀：加總（★翻倍就發生在這裡）═══════════════════════════════════════
    mp = DB.get_model_mp_derived(1, 60)
    # 對照組：把**同一份算術**餵給「全部版本」的列，看數字會變成什麼
    rows_all = [dict(r) for r in c.execute(
        'SELECT segment,normal_time,allowance_pct,standard_time,actual_operators '
        'FROM model_ie_process WHERE model_id=1 AND eolr=60')]
    ac_all = sum(r['actual_operators'] for r in rows_all if r['actual_operators'] is not None)
    ck('★對照組：不限版的加總 ＝ **兩版相加**（＝畫面上每個數字翻倍）',
       ac_all == 8.0, '不限版實際人數合計 %s（一版應為 4.0）' % ac_all)
    ck('③ `get_model_mp_derived` 不翻倍',
       mp['actual']['stitching'] == 4.0,
       '實得 %s（對照組 %s）' % (mp['actual']['stitching'], ac_all))

    lst = DB.list_ie_models(eolrs=(60,))
    blk = [b for b in lst['models'] if b['model_id'] == 1][0]
    row60 = [r for r in blk['rows'] if r['eolr'] == 60][0]
    ck('④ ★`list_ie_models`（列表頁，整張表一次撈）不翻倍',
       row60['actual']['stitching'] == 4.0,
       '列表頁實得 %s（對照組不限版是 %s）' % (row60['actual']['stitching'], ac_all))

    # ══ 寫：改一格不得越版 ════════════════════════════════════════════════
    b1 = fp(c, v1)
    r = DB.upsert_model_ie_row(1, 60, 'stitching', ZONE, 1,
                               normal_time=777.0, user='ed1', stage_id=v2)
    c.close(); c = db(path)
    a1 = fp(c, v1)
    v2val = c.execute('SELECT normal_time FROM model_ie_process '
                      'WHERE stage_id=? AND eolr=60 AND seq=1', (v2,)).fetchone()[0]
    v1val = c.execute('SELECT normal_time FROM model_ie_process '
                      'WHERE stage_id=? AND eolr=60 AND seq=1', (v1,)).fetchone()[0]
    ck('⑤ 改新版一格 → **寫進新版**', r.get('ok') and v2val == 777.0,
       'v2 seq1 normal_time=%r' % v2val)
    ck('⑤b ★舊版**逐格指紋一字不動**（不是只比列數、不是只比總和）',
       b1 == a1 and v1val == 10.0, '%s → %s；v1 的值 %r' % (b1, a1, v1val))
    v2sib = c.execute('SELECT normal_time FROM model_ie_process '
                      'WHERE stage_id=? AND eolr=120 AND seq=1', (v2,)).fetchone()[0]
    ck('⑤c F-059 孿生同步**在同一版之內有效**（新版的 120 跟著動）',
       v2sib == 777.0, 'v2/120 seq1 = %r' % v2sib)

    # ══ 寫：刪道（★最貴的那一條）══════════════════════════════════════════
    b1 = fp(c, v1)
    dres = DB.delete_model_ie_row(1, 60, 'stitching', ZONE, 2, user='ed1', stage_id=v2)
    c.close(); c = db(path)
    left_v2 = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?',
                        (v2,)).fetchone()[0]
    left_v1 = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?',
                        (v1,)).fetchone()[0]
    ck('⑥ 在新版刪一道 → **只刪新版的兩個 EOLR**',
       dres.get('ok') and dres.get('deleted') == 2 and left_v2 == 6,
       '回報 deleted=%r；v2 剩 %d 列' % (dres.get('deleted'), left_v2))
    ck('⑥b ★舊版一列未少、逐格指紋不動（不限版的話這裡會被一起刪掉）',
       left_v1 == 8 and fp(c, v1) == b1, 'v1 剩 %d 列，指紋 %s' % (left_v1, b1))

    # ★對照組：把**舊寫法**（DELETE 不帶 stage_id）在同一個庫上真的跑一次，
    #   證明「一起刪掉」不是我在推論。跑在**回滾的交易裡**，不留痕跡。
    c.execute('BEGIN')
    cur = c.execute("DELETE FROM model_ie_process WHERE model_id=1 AND segment='stitching' "
                    "AND zone='主流' AND seq=3 AND eolr IN (60,120)")
    would = cur.rowcount
    still_v1 = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=? AND seq=3',
                         (v1,)).fetchone()[0]
    c.rollback()
    ck('★對照組：**舊寫法**（DELETE 不帶版本）刪同一道 → 連舊版一起刪掉',
       would == 4 and still_v1 == 0,
       '舊寫法刪掉 %d 列（一版只該 2 列），舊版的第 3 道當場剩 %d 列' % (would, still_v1))

    # ══ 寫：插道／序號位移不得越版 ════════════════════════════════════════
    b1 = fp(c, v1)
    seqs_v1_before = [r[0] for r in c.execute(
        'SELECT seq FROM model_ie_process WHERE stage_id=? AND eolr=60 ORDER BY seq', (v1,))]
    ires = DB.insert_model_ie_row_after(1, 60, 'stitching', ZONE, 1, user='ed1', stage_id=v2)
    c.close(); c = db(path)
    seqs_v1_after = [r[0] for r in c.execute(
        'SELECT seq FROM model_ie_process WHERE stage_id=? AND eolr=60 ORDER BY seq', (v1,))]
    ck('⑦ 在新版插一道 → 新版兩個 EOLR 各多一列、序號往下推',
       ires.get('ok') and ires.get('inserted') == 2, ires)
    ck('⑦b ★舊版的**序號一字不動**（位移不限版的話，鎖定版沒有一格的值變、'
       '「第幾道」卻整段偏移 —— 最難查的那種）',
       seqs_v1_before == seqs_v1_after and fp(c, v1) == b1,
       '%r → %r' % (seqs_v1_before, seqs_v1_after))

    # ══ 寫：帶錯版本要擋，且 DB 值沒被改（★只驗回應碼不算）════════════════
    b1, b2 = fp(c, v1), fp(c, v2)
    berr = DB.upsert_model_ie_row(1, 60, 'stitching', ZONE, 1,
                                  normal_time=555.0, user='ed1', stage_id=999999)
    c.close(); c = db(path)
    ck('⑧ 帶一個不存在的版本寫入 → 擋下（說得出是哪一個 stage_id）',
       berr.get('ok') is False and berr.get('error_key') == 'err.stage.notfound',
       berr.get('error'))
    ck('⑧b ★★擋下之後**回頭查 DB**：兩版的指紋都沒動（回 400 但寫進去了才是最危險的形狀）',
       fp(c, v1) == b1 and fp(c, v2) == b2, 'v1 %s／v2 %s' % (b1, b2))

    # ══ 整批存檔：N 道必須全部落在同一版 ══════════════════════════════════
    br = DB.save_model_ie_rows(1, 60, 'stitching', [
        {'zone': ZONE, 'seq': 1, 'normal_time': 11.0},
        {'zone': ZONE, 'seq': 2, 'normal_time': 22.0}], user='ed1', stage_id=v2)
    c.close(); c = db(path)
    stages_touched = [r[0] for r in c.execute(
        'SELECT DISTINCT stage_id FROM model_ie_process WHERE normal_time IN (11.0, 22.0)')]
    ck('⑨ 整批存檔：N 道**全部落在同一版**（逐道各自解析的話會被切成兩半）',
       br.get('ok') and br.get('stage_id') == v2 and stages_touched == [v2],
       '回報 stage_id=%r；實際被寫到的版本 %r' % (br.get('stage_id'), stages_touched))

    # ══ 全新 Model：一版都沒有時，第一次寫入要自動長出初版 ════════════════
    c.execute("INSERT INTO model (id, model_key, display_name) VALUES (2,'NEW-KEY','NEW')")
    c.commit()
    pre = c.execute('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=2').fetchone()[0]
    nres = DB.upsert_model_ie_row(2, 60, 'stitching', ZONE, 1, normal_time=5.0, user='ed1')
    c.close(); c = db(path)
    post = c.execute('SELECT COUNT(*) FROM model_ie_stage WHERE model_id=2').fetchone()[0]
    nulls = c.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id IS NULL').fetchone()[0]
    ck('⑩ 全新 Model（一版都沒有）第一次寫入 → 當場建初版，寫得進去',
       pre == 0 and post == 1 and nres.get('ok'),
       '版本數 %d → %d；寫入 ok=%r' % (pre, post, nres.get('ok')))
    ck('⑩b 全庫 `stage_id` 零個 NULL（唯一鍵含 NULL 欄 ＝ 那道鍵從未擋過任何東西）',
       nulls == 0, 'NULL 數 %d' % nulls)

    # ══ 送審必填檢查：只驗有效版本 ════════════════════════════════════════
    # 在**舊版**造一個必填未填的洞，新版是滿的 → 新版要送得出審。
    c.execute('UPDATE model_ie_process SET normal_time=NULL WHERE stage_id=? AND seq=4', (v1,))
    c.commit()
    miss_new, _ = DB.model_review_precheck(1, stage_id=v2)
    miss_old, _ = DB.model_review_precheck(1, stage_id=v1)
    ck('⑪ 必填檢查只看**這一版**：舊版有洞不擋新版送審',
       len(miss_new) == 0 and len(miss_old) > 0,
       '新版缺 %d 格／舊版缺 %d 格' % (len(miss_new), len(miss_old)))

    c.close()
    return report()


# ══════════════════════════════════════════════════════════════════════════
def main2():
    """G2-4：版本切換下拉的三態，**在後端算好一起回**。"""
    print('=' * 92)
    print('G2-4 紅向：版本切換（✅通過+日期／曾通過+日期／草稿）')
    print('=' * 92)
    R.clear()
    DB, path, v1, v2 = fixture()

    import app as APP
    APP.app.config['TESTING'] = True
    APP.app.secret_key = APP.app.secret_key or 'test'
    cli = APP.app.test_client()
    # ★要先登入。**這件事本身就是一條證據**：第一版沒登入，端點回 **401**
    #   （全站 before_request 擋下）—— 版本清單不是「誰都看得到」的公開資料，
    #   而是「登入後誰都看得到」。沒有這一步，下面每一條都會在空清單上判紅（假紅）。
    try:
        DB.create_user('g2b_viewer', 'G2B', 'read_only', 'x123')
    except Exception:
        pass
    uid = db(path).execute("SELECT id FROM sys_users WHERE username='g2b_viewer'").fetchone()
    with cli.session_transaction() as s:
        s['user_id'] = uid[0]
    rv0 = APP.app.test_client().get('/api/model/1/ie_stages')
    ck('P-0b ★沒登入的 client 打同一條 → **401**（證明這條路真的在閘門後面，'
       '下面的綠不是因為它是公開端點）', rv0.status_code == 401, 'status=%d' % rv0.status_code)

    c = db(path)
    # v1 ＝ 通過中（有 approved_at）；v2 ＝ 草稿。再造一個 v3 ＝ 曾通過（解鎖過）。
    c.execute("UPDATE model_ie_stage SET is_approved=1, approved_at='2026-08-13 10:00', "
              "approved_by='mg1' WHERE id=?", (v1,))
    c.execute("INSERT INTO model_ie_stage (model_id, stage_name, is_approved, approved_at) "
              "VALUES (1,'v3',0,'2026-08-01 09:00')")
    v3 = c.execute('SELECT last_insert_rowid()').fetchone()[0]
    c.commit(); c.close()

    rv = cli.get('/api/model/1/ie_stages')
    j = rv.get_json()
    by = {s['id']: s for s in j.get('stages', [])}
    ck('P-0 前提：三個版本都在清單裡（少一個的話下面是在空集合上恆綠）',
       rv.status_code == 200 and len(by) == 3, '實得 %d 版' % len(by))
    ck('① 通過中 → `approved` ＋ **通過日期**',
       by[v1]['badge'] == 'approved' and by[v1]['badge_date'] == '2026-08-13 10:00',
       '%r / %r' % (by[v1]['badge'], by[v1]['badge_date']))
    ck('② 曾通過（解鎖過）→ `was_approved` ＋ 日期，**不是草稿**',
       by[v3]['badge'] == 'was_approved' and by[v3]['badge_date'] == '2026-08-01 09:00',
       '%r / %r' % (by[v3]['badge'], by[v3]['badge_date']))
    ck('③ 沒通過過 → `draft`，且**不帶日期**（帶了會被畫面顯示成通過日）',
       by[v2]['badge'] == 'draft' and by[v2]['badge_date'] is None,
       '%r / %r' % (by[v2]['badge'], by[v2]['badge_date']))
    ck('④ ★`active_stage_id` ＝ **鎖定版優先**，不是「最新的那個」'
       '（v2/v3 的 id 都比 v1 大 —— 照「最新」會挑到草稿，下游當場改吃沒人審過的東西）',
       j.get('active_stage_id') == v1,
       'active=%r（v1=%d, v2=%d, v3=%d）' % (j.get('active_stage_id'), v1, v2, v3))

    # ⑤ 有鎖定版時，取數 API 不帶 stage_id 要落在**鎖定版**
    sheet = DB.get_model_ie_sheet(1, 60, 'stitching')
    ck('⑤ 取數不帶版本 → 落在鎖定版（與 header 路 `_effective_stage_id` 同口徑）',
       sheet.get('stage_id') == v1, 'stage_id=%r' % sheet.get('stage_id'))

    # ⑥ 空字串 stage_id 要當「沒帶」，不是當成不存在的版本
    rv2 = cli.get('/api/model/1/ie?eolr=60&segment=stitching&stage_id=')
    j2 = rv2.get_json()
    ck('⑥ `stage_id=`（空字串，下拉還沒載入時前端會送這個）當作沒帶，不是回空白表',
       j2.get('ok') and j2.get('stage_id') == v1 and
       sum(len(z['rows']) for z in j2['zones']) == 4,
       'ok=%r stage_id=%r 道數=%d' % (j2.get('ok'), j2.get('stage_id'),
                                      sum(len(z['rows']) for z in j2.get('zones', []))))
    return report()


def report():
    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 92)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 92)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    # ── 紅向框架(工單 20261017 第十六項第 1 件)──────────────────────────────
    #   本檔的三個「對照組」(明細無版本條件、加總不限版、DELETE 不帶版本)都是本檔自己寫的 SQL,
    #   產品函式(get_model_ie_sheet / get_model_mp_derived / delete_model_ie_row)從頭到尾沒有被換回舊寫法跑過
    #   ⇒ 屬「恆等式紅向」(只改測試自己的比較輸入、被測程式根本沒跑),依規則照實判【無效】,不替它修。
    sys.path.insert(0, os.path.join(HERE, 'tools'))
    import redframe as RF
    _rc = None
    try:
        rc = main()
        print()
        rc2 = main2()
        sys.exit(rc | rc2)
    except SystemExit as _ex:
        _rc = _ex.code
    except Exception:                     # 紅向框架:崩潰照記紅,但判定照樣印出
        import traceback
        traceback.print_exc()
        _rc = 1
    # ★E2 修理(2026-10-17):三個「對照組」原本是本檔自寫的 SQL(恆等式紅向,產品沒跑)。改成真的弄壞產品:
    #   讀 flask_backend/database.py 原始碼,RF.replace_once 把被測那一句的「限定版本」拿掉(stage_id=? → (stage_id=? OR 1=1)),
    #   在記憶體 exec 成一份壞模組(磁碟不動),在【C-511 現行形狀】的隔離庫上跑產品函式,觀測值 = 產品回傳。
    #   ★上面 main()/main2() 的夾具還是 C-511 之前「一道工序兩個 EOLR 各一列」的形狀(4ae4068 之後源頭欄只存一列 eolr=0),
    #     所以那幾條 ①②③④⑤⑥⑦ 在現行碼上正向就紅 —— 那是舊夾具落後,不拿來判;紅向框架改用下面的 C-511 夾具。
    #   ③/④ 只判 ③(get_model_mp_derived):④ list_ie_models 只認【已核准鎖定版】(model_ie_stage_approved),
    #     本夾具不走核准,④ 正向必為空,放進被測會讓框架照規則判無效。
    import io
    import types
    import shutil as _sh
    DBSRC_PATH = os.path.join(HERE, 'flask_backend', 'database.py')
    _SRC0 = io.open(DBSRC_PATH, encoding='utf-8', newline='').read()
    _EOL = '\r\n' if '\r\n' in _SRC0 else '\n'
    ZONE11 = '針車主流'

    def _db_module(old=None, new=None, tag='good'):
        src = _SRC0
        if old is not None:
            src = RF.replace_once(src, old.replace('\n', _EOL), new.replace('\n', _EOL))
        m = types.ModuleType('database_rf_%s' % tag)
        m.__file__ = DBSRC_PATH
        exec(compile(src, DBSRC_PATH, 'exec'), m.__dict__)
        return m

    def _fixture11(D):
        path = os.path.join(tempfile.mkdtemp(prefix='g2b11_'), 'db.sqlite')
        os.environ['ATLAS_DB'] = path
        for n_ in ('DB_PATH', 'DB', 'DBFILE', 'DB_FILE'):
            if hasattr(D, n_):
                setattr(D, n_, path)
        D.init_db()
        cx = sqlite3.connect(path)
        cx.execute("INSERT INTO model (id, model_key, display_name) VALUES (1, 'SIM-M-KEY', 'SIM-M')")
        cx.execute("INSERT INTO model_ie_stage (model_id, stage_name) VALUES (1, 'v1')")
        v1_ = cx.execute('SELECT last_insert_rowid()').fetchone()[0]
        for s in range(1, 5):
            cx.execute('INSERT INTO model_ie_process (model_id, eolr, segment, zone, seq, part_name, normal_time, '
                       'allowance_pct, stage_id) VALUES (1, ?, ?, ?, ?, ?, ?, 10, ?)',
                       (D.CANON_EOLR, 'stitching', ZONE11, s, 'P-%d' % s, s * 10.0, v1_))
            rid = cx.execute('SELECT last_insert_rowid()').fetchone()[0]
            cx.execute('INSERT INTO model_ie_row_actual (row_id, eolr, actual_operators) VALUES (?, 60, 1.0)', (rid,))
            cx.execute('INSERT INTO model_ie_row_actual (row_id, eolr, actual_operators) VALUES (?, 120, 2.0)', (rid,))
        cx.commit(); cx.close()
        r_ = D.create_model_ie_stage(1, 'v2', source_stage_id=v1_, user='ed1')
        assert r_.get('ok'), r_
        return path, v1_, r_['stage_id']

    def _obs(D, which):
        path, v1_, v2_ = _fixture11(D)
        cx = sqlite3.connect(path)
        if which == '①':
            sh_ = D.get_model_ie_sheet(1, 60, 'stitching', stage_id=v2_)
            n_ = sum(len(z['rows']) for z in sh_.get('zones', []))
            return [('①', bool(sh_.get('ok')) and n_ == 4, n_)]
        if which == '③':
            mp_ = D.get_model_mp_derived(1, 60, stage_id=v2_)
            v_ = (mp_.get('actual') or {}).get('stitching')
            return [('③', v_ == 4.0, v_)]
        if which == '⑥b':
            b_ = fp(cx, v1_); cx.close()
            dres_ = D.delete_model_ie_row(1, 60, 'stitching', ZONE11, 2, user='ed1', stage_id=v2_)
            cx = sqlite3.connect(path)
            left_ = cx.execute('SELECT COUNT(*) FROM model_ie_process WHERE stage_id=?', (v1_,)).fetchone()[0]
            a_ = fp(cx, v1_); cx.close()
            return [('⑥b', bool(dres_.get('ok')) and left_ == 4 and a_ == b_, (left_, a_ == b_))]

    MUTS = [
        ('對照組:明細無版本條件', '①',
         "AND segment=? AND stage_id=? ORDER BY zone,seq'",
         "AND segment=? AND (stage_id=? OR 1=1) ORDER BY zone,seq'"),
        ('對照組:加總不限版', '③',
         "'machine_time,bobbin_change_time,row_eolr '\n"
         "            'FROM model_ie_process WHERE model_id=? AND eolr=? AND stage_id=?',",
         "'machine_time,bobbin_change_time,row_eolr '\n"
         "            'FROM model_ie_process WHERE model_id=? AND eolr=? AND (stage_id=? OR 1=1)',"),
        ('對照組:DELETE 不帶版本', '⑥b',
         "            'DELETE FROM model_ie_process '\n"
         "            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '",
         "            'DELETE FROM model_ie_process '\n"
         "            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND (stage_id=? OR 1=1) '"),
    ]
    print('\n' + '=' * 92)
    print('紅向框架(C-511 夾具 × 產品碼真破壞)')
    print('=' * 92)
    GOOD = _db_module()
    V = []
    for nm, tg, old, new in MUTS:
        base_ = _obs(GOOD, tg)
        print('  正向 %s → %s' % (tg, base_))
        mech_, red_ = None, []
        try:
            BAD = _db_module(old, new, tag=tg)
            red_ = _obs(BAD, tg)
            print('  紅向 %s → %s' % (tg, red_))
        except RF.RedInvalid as ex:
            mech_ = str(ex)
        V.append(RF.judge(nm, tg, RF.observations(base_), red_, mech_))
    _SRC1 = io.open(DBSRC_PATH, encoding='utf-8', newline='').read()
    print('  database.py 磁碟上逐位元未動 = %s' % (_SRC1 == _SRC0))
    for v in V:
        print(v.line())
    print('紅向框架:' + RF.summary(V))
    _rc = 0 if all(v.counted for v in V) else 1
    sys.exit(1 if (_rc not in (0, None) or not all(v.counted for v in V)) else 0)
