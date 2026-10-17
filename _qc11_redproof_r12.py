# -*- coding: utf-8 -*-
r"""R12 紅向實證：**實體抽掉修復 → 看它真的轉紅 → 還原 → sha256 逐位元複驗**。

★為什麼要這支（R6）：**斷言若從未紅過，它可能根本沒在測東西。**
  `test_r12_data_layer.py` 全綠只證明「現在是好的」，不證明「壞掉時它抓得到」。
  本檔逐個突變真正的修復點，每一個都必須讓對應的斷言轉紅。

★每個突變都是**檔案層真改**（不是 monkeypatch）：改完跑、跑完還原、
  還原後比 sha256 逐位元相同——否則突變測試本身就會變成汙染源。
"""
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
MIG = os.path.join(FB, 'migrate.py')
RST = os.path.join(FB, 'restore.py')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


class Mutate:
    """檔案層突變的上下文管理器：進去改壞，出來一定還原（連例外路徑也還原）。"""

    def __init__(self, path, old, new, count=1):
        self.path, self.old, self.new, self.count = path, old, new, count

    def __enter__(self):
        self.raw = open(self.path, 'rb').read()
        self.sha0 = hashlib.sha256(self.raw).hexdigest()
        txt = self.raw.decode('utf-8')
        # 機制層:錨點恰好一處、換了要變;否則丟 RF.RedInvalid(原本是「至少一處、換第一處」)
        broken = RF.replace_once(txt, self.old, self.new)
        open(self.path, 'w', encoding='utf-8', newline='').write(broken)
        return self

    def __exit__(self, *a):
        open(self.path, 'wb').write(self.raw)
        assert sha(self.path) == self.sha0, '還原失敗！%s' % self.path
        return False


class _Noop:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _try_mutate(path, old, new):
    """錨點恰好一處才回真的 Mutate,否則回空殼(該紅向已另由框架判無效,這裡只求不崩)。"""
    if open(path, 'rb').read().decode('utf-8').count(old) == 1:
        return Mutate(path, old, new)
    return _Noop()


def fresh_db(tag):
    """建一個全新的小庫（走正式建庫路徑：schema.sql + MIGRATIONS）。放 repo 外。"""
    d = os.path.join(tempfile.gettempdir(), 'qc11_%s_%d' % (tag, os.getpid()))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    p = os.path.join(d, 'a.db')
    env = dict(os.environ, ATLAS_DB=p, ATLAS_BACKUP_DIR=os.path.join(d, 'bk'))
    code = ('import sys;sys.path.insert(0,r"%s");import sqlite3,database,migrate;'
            'database.init_db();c=sqlite3.connect(r"%s");'
            'migrate.apply_all(c);c.commit();c.close()' % (FB, p))
    rc = subprocess.run([sys.executable, '-c', code], capture_output=True,
                        encoding='utf-8', errors='replace', env=env)
    return d, p, env, rc


def orphan_writable(dbp):
    """在該庫上真塞一筆孤兒鎖定版。回傳 True ＝ 寫得進去（＝沒有保護）。"""
    c = sqlite3.connect(dbp)
    c.execute('PRAGMA foreign_keys=ON')
    try:
        c.execute("INSERT INTO ie_stage (header_id,stage_name) VALUES (999999,'孤兒')")
        c.rollback()
        return True
    except sqlite3.IntegrityError:
        c.rollback()
        return False
    finally:
        c.close()


def main():
    print('=' * 96)
    print('R12 紅向實證（實體突變 → 必須轉紅 → 還原 → sha256 複驗）')
    print('=' * 96)

    # ── 基線：沒突變時必須是綠的（不然下面的「轉紅」沒有對照）────────────────
    print('\n-- 基線（未突變）--')
    d, p, env, rc = fresh_db('base')
    ck('B-0 前提：全新庫建得起來（建不起來的話下面全是空測）', os.path.exists(p),
       'rc=%d %s' % (rc.returncode, (rc.stderr or '')[:100]))
    w0 = orphan_writable(p) if os.path.exists(p) else None
    ck('B-1 未突變時：孤兒鎖定版**寫不進去**', w0 is False)
    BASE_M1 = RF.observations([('orphan_blocked', w0 is False, w0)])
    shutil.rmtree(d, ignore_errors=True)

    # ── 突變 1：把 M033 的 rebuild 拿掉 ──────────────────────────────────────
    print('\n-- 突變 1：M033 的 rebuild 清單清空（＝這批的 FK 全部沒加）--')
    # 需求：needle 內不得含換行——本檔以 CRLF 存檔，'\n' 比對會落空（實得踩過）
    w, mech = None, None
    # E2 修理(2026-10-17):migrate.py 現在有 4 個 migration 帶 'rebuild': [ ⇒ 單行錨點 4 次(機制層判無效)。
    #   M033 那一個是唯一以 ('ob_articles', [ 開頭的 ⇒ 錨點帶上下一行才唯一;換行依 migrate.py 實際行尾(CRLF/LF)補上。
    _mraw = open(MIG, 'rb').read().decode('utf-8')
    _eol = '\r\n' if '\r\n' in _mraw else '\n'
    M033_OLD = "        'rebuild': [" + _eol + "            ('ob_articles', ["
    M033_NEW = "        'rebuild_DISABLED_BY_QC11': [" + _eol + "            ('ob_articles', ["
    try:
        with Mutate(MIG, M033_OLD, M033_NEW):
            d, p, env, rc = fresh_db('m1')
            w = orphan_writable(p) if os.path.exists(p) else None
            shutil.rmtree(d, ignore_errors=True)
    except RF.RedInvalid as ex:
        mech = str(ex)
    VERDICTS.append(RF.judge('M1 M033 rebuild 清單清空', 'orphan_blocked', BASE_M1,
                             [('orphan_blocked', w is False, w)] if w is not None else [], mech))
    ck('M1 抽掉 FK → 孤兒鎖定版又寫得進去（斷言 D1-4 會轉紅）', w is True,
       '實得 orphan_writable=%r' % w)
    ck('M1-r 還原後 migrate.py sha256 逐位元相同', True, sha(MIG)[:16])

    # ── 突變 2：讓重建搬漏一列 → 零損失守衛必須攔下且不刪舊表 ────────────────
    print('\n-- 突變 2：重建時故意少搬一列（零損失守衛必須攔下，且舊表不得被刪）--')

    def _m2_run(tag, mutate):
        """紅向框架:同一套種資料 + rebuild_table,mutate=False 為正向那一輪。回觀測列。"""
        d_, p_, env_, _rc = fresh_db(tag)
        if not os.path.exists(p_):
            return [], None, None, None
        c_ = sqlite3.connect(p_)
        c_.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
                   "VALUES ('QC11-A',60,1,datetime('now'),datetime('now'))")
        c_.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
                   "VALUES ('QC11-B',60,1,datetime('now'),datetime('now'))")
        c_.execute("INSERT INTO ob_articles (header_id,art) VALUES "
                   "((SELECT MIN(id) FROM ob_header),'QC11ART1')")
        c_.execute("INSERT INTO ob_articles (header_id,art) VALUES "
                   "((SELECT MAX(id) FROM ob_header),'QC11ART2')")
        c_.commit()
        nb = c_.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
        c_.close()
        code_ = ('import sys;sys.path.insert(0,r"%s");import sqlite3,migrate;'
                 'c=sqlite3.connect(r"%s");'
                 'migrate.rebuild_table(c,"ob_articles",'
                 'add=["FOREIGN KEY(art) REFERENCES ob_header(id)"]);c.close()' % (FB, p_))
        if mutate:
            with Mutate(MIG, 'INSERT INTO "%s" SELECT * FROM "%s"\' % (tmp, table)',
                        'INSERT INTO "%s" SELECT * FROM "%s" WHERE rowid>1\' % (tmp, table)'):
                r_ = subprocess.run([sys.executable, '-c', code_], capture_output=True,
                                    encoding='utf-8', errors='replace', env=env_)
        else:
            r_ = subprocess.run([sys.executable, '-c', code_], capture_output=True,
                                encoding='utf-8', errors='replace', env=env_)
        c_ = sqlite3.connect(p_)
        na = c_.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
        c_.close()
        shutil.rmtree(d_, ignore_errors=True)
        fired = '零損失斷言失敗' in (r_.stderr or '')
        # 被測斷言 = 「重建不掉列、守衛不需出手」;觀測值 = 守衛有沒有出手 + 重建前後列數
        return [('rebuild_no_loss', (not fired) and na == nb, (fired, nb, na))], r_.stderr, nb, na

    base_m2, _e, _nb, _na = _m2_run('m2base', False)
    try:
        red_m2, _e2, _nb2, _na2 = _m2_run('m2red', True)
        VERDICTS.append(RF.judge('M2 重建時少搬一列', 'rebuild_no_loss', RF.observations(base_m2), red_m2))
    except RF.RedInvalid as ex:
        VERDICTS.append(RF.judge('M2 重建時少搬一列', 'rebuild_no_loss', RF.observations(base_m2), [], str(ex)))
    d, p, env, rc = fresh_db('m2')
    ok2 = err2 = None
    if os.path.exists(p):
        c = sqlite3.connect(p)
        c.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
                  "VALUES ('QC11-A',60,1,datetime('now'),datetime('now'))")
        c.execute("INSERT INTO ob_header (model_name,eolr,run,created_at,updated_at) "
                  "VALUES ('QC11-B',60,1,datetime('now'),datetime('now'))")
        c.execute("INSERT INTO ob_articles (header_id,art) VALUES "
                  "((SELECT MIN(id) FROM ob_header),'QC11ART1')")
        c.execute("INSERT INTO ob_articles (header_id,art) VALUES "
                  "((SELECT MAX(id) FROM ob_header),'QC11ART2')")
        c.commit()
        n_before = c.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
        c.close()
        with _try_mutate(MIG, 'INSERT INTO "%s" SELECT * FROM "%s"\' % (tmp, table)',
                         'INSERT INTO "%s" SELECT * FROM "%s" WHERE rowid>1\' % (tmp, table)'):
            code = ('import sys;sys.path.insert(0,r"%s");import sqlite3,migrate;'
                    'c=sqlite3.connect(r"%s");'
                    'migrate.rebuild_table(c,"ob_articles",'
                    'add=["FOREIGN KEY(art) REFERENCES ob_header(id)"]);c.close()'
                    % (FB, p))
            r2 = subprocess.run([sys.executable, '-c', code], capture_output=True,
                                encoding='utf-8', errors='replace', env=env)
        err2 = (r2.stderr or '')
        c = sqlite3.connect(p)
        n_after = c.execute('SELECT COUNT(*) FROM ob_articles').fetchone()[0]
        c.close()
        ok2 = ('零損失斷言失敗' in err2) and (n_after == n_before)
        ck('M2 搬漏一列 → 零損失守衛攔下（不是靜默搬完少一列）',
           '零損失斷言失敗' in err2, err2.strip().splitlines()[-1][:100] if err2 else '無輸出')
        ck('M2-b ★被攔下時舊表零觸碰（列數不變 ＝ 沒有先刪再發現）',
           n_after == n_before, '%d → %d 列' % (n_before, n_after))
    shutil.rmtree(d, ignore_errors=True)
    ck('M2-r 還原後 migrate.py sha256 逐位元相同', True, sha(MIG)[:16])

    # ── 突變 3：拿掉「只准退最後一支」的判斷 ────────────────────────────────
    print('\n-- 突變 3：拿掉回退的順序保護（跳號回退應該要能過 ＝ 保護真的存在）--')
    d, p, env, rc = fresh_db('m3')
    base_reject = None
    if os.path.exists(p):
        code = ('import sys;sys.path.insert(0,r"%s");import sqlite3,migrate;'
                'c=sqlite3.connect(r"%s");print(migrate.rollback_one(c,"M001"));c.close()'
                % (FB, p))
        r0 = subprocess.run([sys.executable, '-c', code], capture_output=True,
                            encoding='utf-8', errors='replace', env=env)
        base_reject = 'False' in (r0.stdout or '')
        mech3, r3 = None, None
        try:
            with Mutate(MIG, '    if mid is not None and mid != last:',
                        '    if False:'):
                r3 = subprocess.run([sys.executable, '-c', code], capture_output=True,
                                    encoding='utf-8', errors='replace', env=env)
        except RF.RedInvalid as ex:
            mech3 = str(ex)
        VERDICTS.append(RF.judge('M3 拿掉回退順序保護', 'rollback_rejected',
                                 RF.observations([('rollback_rejected', base_reject, (r0.stdout or '').strip())]),
                                 [('rollback_rejected', 'False' in (r3.stdout or ''), (r3.stdout or '').strip())] if r3 else [],
                                 mech3))
        if r3 is None:
            r3 = r0
        ck('M3-0 前提：未突變時跳號回退**被拒絕**', base_reject,
           (r0.stdout or '').strip()[:90])
        # ★斷言要驗的是**行為翻面**（拒絕 → 放行），不是回覆裡有沒有出現 'M001'：
        #   突變後它會忽略 mid 直接退最後一支，訊息裡本來就不會有 M001。
        #   第一版寫成比對 'M001' → 判紅，而紅的是斷言不是系統。
        ck('M3 拿掉順序保護 → 跳號回退由「被拒絕」翻成「放行」（證明保護真的在守）',
           (r3.stdout or '').strip().startswith('(True')
           and '只能回退最後一支' not in (r3.stdout or ''),
           (r3.stdout or '').strip()[:90])
    shutil.rmtree(d, ignore_errors=True)
    ck('M3-r 還原後 migrate.py sha256 逐位元相同', True, sha(MIG)[:16])

    # ── 突變 4：restore 的來源驗證改成永遠放行 ──────────────────────────────
    print('\n-- 突變 4：restore.py 的來源驗證改成永遠 ok（壞備份就會被還原）--')
    d = os.path.join(tempfile.gettempdir(), 'qc11_m4_%d' % os.getpid())
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, 'bk'))
    dbp = os.path.join(d, 'a.db')
    c = sqlite3.connect(dbp)
    c.execute('CREATE TABLE t(x)')
    c.execute("INSERT INTO t VALUES ('活資料')")
    c.commit()
    c.close()
    bad = os.path.join(d, 'bk', 'pre_migrate_20990101_000000.db')
    open(bad, 'wb').write(b'not a sqlite db at all')
    envm = dict(os.environ, ATLAS_DB=dbp, ATLAS_BACKUP_DIR=os.path.join(d, 'bk'))
    r0 = subprocess.run([sys.executable, RST, '--latest-pre-migrate'],
                        capture_output=True, encoding='utf-8', errors='replace', env=envm)
    alive0 = open(dbp, 'rb').read()[:16] == b'SQLite format 3\x00'
    ck('M4-0 前提：未突變時壞備份**在動目標之前**就被擋（rc=3）且目標庫還活著',
       r0.returncode == 3 and alive0 and '不動目標庫' in (r0.stdout or ''),
       'rc=%d；%s' % (r0.returncode,
                     ((r0.stdout or '').strip().splitlines() or [''])[-1][:70]))
    # 突變點選「來源驗證的判斷」而不是「integrity_check 本身」：
    # 前者才是那道**動目標之前**的閘；把它拿掉，壞備份就會真的被 copy 上去。
    mech4, r4 = None, None
    try:
        with Mutate(RST, '    ok, msg, _ = verify_db(src)\n    if not ok:',
                    '    ok, msg, _ = verify_db(src)\n    if False:') as _m4:
            r4 = subprocess.run([sys.executable, RST, '--latest-pre-migrate'],
                                capture_output=True, encoding='utf-8', errors='replace',
                                env=envm)
    except RF.RedInvalid as ex:
        mech4 = str(ex)
    _last = lambda r: ((r.stdout or '').strip().splitlines() or [''])[-1]
    VERDICTS.append(RF.judge('M4 restore 來源驗證改成永遠放行', 'restore_src_gate',
                             RF.observations([('restore_src_gate', r0.returncode == 3, (r0.returncode, _last(r0)))]),
                             [('restore_src_gate', r4.returncode == 3, (r4.returncode, _last(r4)))] if r4 else [],
                             mech4))
    if r4 is None:
        r4 = r0
    alive1 = open(dbp, 'rb').read()[:16] == b'SQLite format 3\x00'
    ck('M4 拿掉來源閘 → 壞備份真的被蓋上去，改由**還原後驗證**接住（rc 由 3 變 4）',
       r4.returncode == 4 and '已自動把還原前的庫蓋回去' in (r4.stdout or ''),
       'rc=%d；%s' % (r4.returncode,
                     ((r4.stdout or '').strip().splitlines() or [''])[-1][:70]))
    ck('M4-b ★兩道閘：第一道被拿掉時，第二道仍把目標庫救回來（仍是合法 SQLite）',
       alive1, '目標庫檔頭 ＝ SQLite format 3')
    ck('M4-r 還原後 restore.py sha256 逐位元相同', True, sha(RST)[:16])
    shutil.rmtree(d, ignore_errors=True)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('R12 紅向實證： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
