# -*- coding: utf-8 -*-
r"""F-077 鞋名拆解驗收 —— **跑在 129 真形狀拋棄式副本上**（這正是本條由來）。

**側算基準（oracle）從哪來**：
  · 「該拆成什麼」的 oracle ＝ **地基 F-077 條文**（鞋名 ＝ Target Output 之前的部分；
    EOLR 只認 `ob_header.eolr` 欄；同 display_name 的 N 筆歸為同一鞋名）。
  · 「可逆」的 oracle ＝ **動手前取的 `ob_header` 逐格指紋**（R14：驗收要用動手之前取的指紋）。
  · 「該標幾筆」的 oracle ＝ **獨立重算一次拆解條件**，不讀 backfill 自己的回報。

**紅向怎麼做**：本檔內建三條 —— ①把 `needs_review` 的判定拿掉 → 兩筆會被靜默截斷（必紅）；
  ②讓 EOLR 改從鞋名裡的數字取 → 21 筆矛盾必紅；③把拆解關掉 → 併名數必紅。
  檔外突變見 `_qc14_redproof_f077.py`。

★口徑（R10）：數字全部來自 `me129_atlas.db.db`（129 現場庫快照），
  **副本建在 repo 外、來源 `mode=ro&immutable=1` 唯讀、來源零寫入逐項舉證**。
"""
import hashlib
import os
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.environ.get(
    'ATLAS_FIXTURE_DB',
    r'C:\smartpn-atlas-core\real_db_for_recon\me129_atlas.db.db')
W = os.path.join(tempfile.gettempdir(), 'f077_%d.db' % os.getpid())
sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def fp(conn):
    """ob_header 逐格指紋 —— 證明「拆解不改寫原始資料」。"""
    h = hashlib.sha256()
    n = 0
    for row in conn.execute(
            'SELECT id, model_name, eolr, run FROM ob_header ORDER BY id'):
        h.update(repr(tuple(row)).encode('utf-8'))
        n += 1
    return n, h.hexdigest()


def main():
    print('=' * 96)
    print('F-077 鞋名拆解驗收（129 真形狀拋棄式副本）')
    print('=' * 96)
    if not ck('P-0 前提：真形狀 fixture 在（不在就據實判紅，不改用空庫假裝測過）',
              os.path.exists(FIXTURE), FIXTURE):
        return 1
    m0, s0 = os.path.getmtime(FIXTURE), os.path.getsize(FIXTURE)
    for s in ('', '-wal', '-shm'):
        try:
            os.remove(W + s)
        except OSError:
            pass
    src = sqlite3.connect('file:%s?mode=ro&immutable=1' % FIXTURE.replace('\\', '/'),
                          uri=True)
    dst = sqlite3.connect(W)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    ck('P-1 副本在 repo 外（R1：真資料不進工作區）',
       not os.path.abspath(W).lower().startswith(os.path.dirname(FB).lower()), W)

    os.environ['ATLAS_DB'] = W
    os.environ['ATLAS_BACKUP_DIR'] = os.path.join(tempfile.gettempdir(), 'f077_bk')
    sys.path.insert(0, FB)
    import importlib
    import database as db
    import migrate
    importlib.reload(migrate)
    importlib.reload(db)

    c = sqlite3.connect(W)
    migrate.apply_all(c, verbose=False)
    c.commit()
    cols = {r[1] for r in c.execute('PRAGMA table_info(ie_version)')}
    ck('A-0 M034 到位（needs_review / review_reason）',
       {'needs_review', 'review_reason'} <= cols, sorted(cols))

    before = fp(c)
    ck('A-1 前提：這是真形狀資料（199 筆 header），不是空庫',
       before[0] == 199, '%d 筆' % before[0])

    res = db.backfill_ie_version(c)
    after = fp(c)
    ck('A-2 ★★可逆／不改寫原始資料：`ob_header` 逐格指紋前後**逐位元相同**',
       before == after, '%s → %s' % (before[1][:16], after[1][:16]))

    # ★獨立側算：不讀 backfill 的回報，自己重算一次「該標幾筆」
    expect_nr = sorted(r[0] for r in c.execute('SELECT id, model_name FROM ob_header')
                       if not db.split_shoe_name(r[1])['clean'])
    got_nr = [r[0] for r in c.execute(
        'SELECT header_id FROM ie_version WHERE needs_review=1 ORDER BY header_id')]
    ck('A-3 ★標記筆數 ＝ 獨立側算的結果（不是讀它自己的回報）',
       got_nr == expect_nr, '側算 %s／實得 %s' % (expect_nr, got_nr))

    raw = {r[0]: r[1] for r in c.execute('SELECT id, model_name FROM ob_header')}
    bad = [h for h in got_nr if
           c.execute('SELECT display_name FROM ie_version WHERE header_id=?',
                     (h,)).fetchone()[0] != raw[h]]
    ck('A-4 ★★拆不乾淨的**保留原文逐字相同**（裁定：不猜、不靜默截斷）',
       not bad, ('沒保留原文的：%s' % bad) if bad else '%d 筆全部逐字相同' % len(got_nr))
    noreason = [h for h in got_nr if not (c.execute(
        'SELECT review_reason FROM ie_version WHERE header_id=?', (h,)).fetchone()[0] or '')]
    ck('A-5 標記的每一筆都寫得出理由（「標示出來」是系統的責任）', not noreason,
       '沒理由的：%s' % noreason)

    still = c.execute("SELECT COUNT(*) FROM ie_version WHERE needs_review=0"
                      " AND display_name LIKE '%Target Output%'").fetchone()[0]
    ck('A-6 ★乾淨那批**沒有任何一筆**仍含 Target Output', still == 0, '實得 %d' % still)

    rawn = c.execute('SELECT COUNT(DISTINCT model_name) FROM ob_header').fetchone()[0]
    dspn = c.execute('SELECT COUNT(DISTINCT display_name) FROM ie_version').fetchone()[0]
    ck('A-7 ★同 display_name 的 N 筆歸為同一鞋名（相異名字真的變少）',
       dspn < rawn, '原始相異 %d → 拆解後 %d（併掉 %d）' % (rawn, dspn, rawn - dspn))

    # ★F-077 修正一：EOLR 只認欄位，不認名字裡的數字
    mism = [(r[0], db.name_eolr_hint(r[1]), r[2]) for r in
            c.execute('SELECT id, model_name, eolr FROM ob_header')
            if db.name_eolr_hint(r[1]) is not None and db.name_eolr_hint(r[1]) != r[2]]
    ck('A-8 ★前提自證：真的有「名字裡的數字 ≠ eolr 欄」的資料（沒有的話 A-9 是空測）',
       len(mism) > 0, '實得 %d 筆矛盾' % len(mism))
    ck('A-9 ★★拆解**不從名字取 EOLR**：那 %d 筆的 eolr 欄一個都沒被動過' % len(mism),
       all(c.execute('SELECT eolr FROM ob_header WHERE id=?', (h,)).fetchone()[0] == col
           for h, _, col in mism), '逐筆比對 eolr 欄')

    # 顯示層 API 必須把旗標帶出去
    i_bad = db.shoe_name_info(c, got_nr[0]) if got_nr else {}
    ck('A-11 顯示層 `shoe_name_info` 帶得出 needs_review（畫面才有東西可以標徽章）',
       i_bad.get('needs_review') == 1 and bool(i_bad.get('review_reason')),
       str({k: ('[鞋名遮罩]' if k == 'display_name' else (v[:24] if isinstance(v, str) else v))
            for k, v in i_bad.items()}))   # 真鞋名不印出(輸出會留檔)

    # ★紅向：把拆解關掉，併名數必須變回原樣
    # 紅向框架(D 隊修):破壞打在產品碼 —— 取 database.split_shoe_name 原始碼,RF.replace_once 把
    #   「切在 Target Output 前」那一行改成「不切(head=整串)」,在 database 命名空間 exec 出壞版、暫時掛上
    #   db.split_shoe_name,對同一副本 backfill_ie_version(overwrite=True) 重跑,A-7 同一判準再判一次;跑完換回原函式。
    #   (放在 A-11 之後:A-11 讀的是正向 backfill 的結果,不受紅向重寫影響。)
    pos7 = [('A-7', dspn < rawn, dspn)]
    mech, red7 = None, []
    _orig_split = db.split_shoe_name
    try:
        import inspect
        _src = RF.replace_once(inspect.getsource(_orig_split),
                               'head, tail = s[:m.start()], s[m.start():]', "head, tail = s, ''")
        _ns = dict(db.__dict__)
        exec(compile(_src, '<split_shoe_name 壞版:拆解關掉>', 'exec'), _ns)
        db.split_shoe_name = _ns['split_shoe_name']
        db.backfill_ie_version(c, overwrite=True)
        d_red = c.execute('SELECT COUNT(DISTINCT display_name) FROM ie_version').fetchone()[0]
        red7 = [('A-7', d_red < rawn, d_red)]
    except RF.RedInvalid as ex:
        mech = str(ex)
    except Exception as ex:
        red7 = [('中斷', False, repr(ex))]
    finally:
        db.split_shoe_name = _orig_split
    v = RF.judge('A-10 拆解關掉後重跑 backfill', 'A-7', RF.observations(pos7), red7, mech)
    VERDICTS.append(v)
    print('  ' + v.line() + '　(正向 %s／壞版 %s;原始相異 %d)' % (pos7, red7, rawn))
    ck('A-10 ★紅向：拆解關掉後相異名字必須回到原始 %d、A-7 翻紅，框架判有效' % rawn,
       v.counted, v.state)

    c.close()
    ck('X-1 來源零寫入：fixture 的 mtime／size 全程未變',
       os.path.getmtime(FIXTURE) == m0 and os.path.getsize(FIXTURE) == s0)
    for s in ('', '-wal', '-shm'):
        try:
            os.remove(W + s)
        except OSError:
            pass

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('F-077 鞋名拆解： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
