# -*- coding: utf-8 -*-
"""db_identity.py — DB 身分烙印與驗身（坑2-2）。

★為什麼有這支：
  2026-07-15 的稽核（verification/round_01）記錄了一次真實誤判：當時用「檔案大小≈78MB」
  當真庫判準，結論全錯——真庫其實只有 16MB，78MB 那批全是樣本庫（體積被 ie_sheet_data
  五十幾萬列灌大，與實際人數無關）。實測數字擺在一起就知道大小有多不可靠：

      樣本庫  ie_process   8,295 列 / actual header   3 / 82 MB
      真庫    ie_process  20,434 列 / actual header 140 / 16 MB

  **樣本庫比真庫大 5 倍**——拿大小判身分會 100% 判反。
  教訓寫死在這裡：**身分要用內容指標判，不能用檔案大小判。**

  而在此之前，系統根本沒有「這份 DB 是誰」的概念：把樣本庫放到 data/atlas.db，
  serve.py 照常開機、頁面照常顯示，只是所有數字都是樣本的。沒有人會發現。

烙印什麼（一張 db_identity 表，單列）：
  kind        production / sample / baseline / test
  db_uuid     這份 DB 的身分證（複製檔案會連 uuid 一起複製，用來在 log 裡辨識來源）
  branded_at  烙印時間
  metrics     烙印當下的內容指標（JSON）

驗身三關（fail-closed：不能舉證「是這個身分」＝不算過）：
  I1 有烙印       無 db_identity 表／無列 → 擋（未知身分一律不放行）
  I2 身分相符     kind != 期望（ATLAS_DB_KIND，預設 production）→ 擋 ← 這關擋下樣本庫冒充
  I3 內容指紋     現測指標 vs 烙印指標；**只准長大，不准縮水** → 縮水即擋

  ★I3 為什麼是「只准長大」而不是「必須相等」：
    正常匯入會讓列數增加，要求相等 ＝ 每次匯入都得重烙，沒人會照做，守門遲早被關掉。
    但「資料變少」在正式庫沒有正當理由——那是截斷、誤刪、或有人把小庫改名頂替上來。
    抓縮水既擋得住換庫，又不擋正常作業。真要縮（如清理重灌）走 --brand 重烙，留下時間戳。

  ★指標值不進 repo：metrics 是真實生產統計＝入規27 定義的真實生產資料，
    一律存在 DB 自己身上（DB 為 gitignored），本檔不寫死任何真實數字。

用法：
  python db_identity.py --show                      看目前 DB 的烙印
  python db_identity.py --brand production          烙印為正式庫
  python db_identity.py --brand sample --db X.db    把 X.db 烙印為樣本庫
  python db_identity.py --verify --expect production
"""
import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime

BASE = os.path.dirname(os.path.abspath(__file__))

KINDS = ('production', 'sample', 'baseline', 'test')

# 內容指標＝判身分的依據。挑「隨真實資料量變動、且樣本庫必然明顯較小」的量。
# 不含檔案大小（見上方教訓）。
METRIC_SQL = {
    'ie_process_rows':   'SELECT COUNT(*) FROM ie_process',
    'ob_header_rows':    'SELECT COUNT(*) FROM ob_header',
    'actual_headers':    ('SELECT COUNT(DISTINCT header_id) FROM ie_process '
                          'WHERE actual_operators IS NOT NULL AND actual_operators <> 0'),
    'actual_rows':       ('SELECT COUNT(*) FROM ie_process '
                          'WHERE actual_operators IS NOT NULL AND actual_operators <> 0'),
}

DDL = '''CREATE TABLE IF NOT EXISTS db_identity (
    id         INTEGER PRIMARY KEY CHECK(id = 1),
    kind       TEXT NOT NULL,
    db_uuid    TEXT NOT NULL,
    branded_at TEXT NOT NULL,
    metrics    TEXT NOT NULL
)'''


def default_db():
    return os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')


def expected_kind():
    return os.environ.get('ATLAS_DB_KIND', 'production')


def _emit(msg=''):
    """安全輸出：ME129 主控台是 cp950，print 中文/emoji 會 UnicodeEncodeError 炸掉。
    守門自己炸成 traceback ＝ 現場只看到堆疊、看不懂也沒有回頭路。同 release_gate._emit。"""
    try:
        print(msg)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def _ro(db_path):
    uri = 'file:' + db_path.replace('\\', '/') + '?mode=ro'
    c = sqlite3.connect(uri, uri=True)
    c.execute('PRAGMA query_only = ON')
    return c


def compute_metrics(conn):
    """現測內容指標。表不存在 → 該項記 None（缺表本身由 schema 守門負責報）。"""
    out = {}
    for k, sql in METRIC_SQL.items():
        try:
            v = conn.execute(sql).fetchone()[0]
            out[k] = int(v) if v is not None else 0
        except sqlite3.Error:
            out[k] = None
    return out


def read_identity(conn):
    try:
        r = conn.execute('SELECT kind, db_uuid, branded_at, metrics '
                         'FROM db_identity WHERE id = 1').fetchone()
    except sqlite3.Error:
        return None
    if not r:
        return None
    try:
        metrics = json.loads(r[3])
    except (ValueError, TypeError):
        metrics = {}
    return {'kind': r[0], 'db_uuid': r[1], 'branded_at': r[2], 'metrics': metrics}


def brand(db_path, kind, force=False):
    """把身分烙進 DB。回傳 (ok, msg)。"""
    if kind not in KINDS:
        return False, '未知身分 %r（可用：%s）' % (kind, '/'.join(KINDS))
    if not os.path.exists(db_path):
        return False, 'DB 不存在：%s' % db_path
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(DDL)
        cur = read_identity(conn)
        if cur and not force:
            return False, ('這份 DB 已烙印為 %s（%s）。要改身分或重新取指紋請加 --force。'
                           % (cur['kind'], cur['branded_at']))
        m = compute_metrics(conn)
        conn.execute('DELETE FROM db_identity')
        conn.execute('INSERT INTO db_identity (id, kind, db_uuid, branded_at, metrics) '
                     'VALUES (1, ?, ?, ?, ?)',
                     (kind, str(uuid.uuid4()),
                      datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                      json.dumps(m, ensure_ascii=False)))
        conn.commit()
        return True, '已烙印為 %s' % kind
    finally:
        conn.close()


def verify(db_path, expect=None):
    """驗身。回傳 (ok, problems, info)。fail-closed。"""
    expect = expect or expected_kind()
    if not os.path.exists(db_path):
        return False, ['DB 不存在：%s' % db_path], {}
    try:
        conn = _ro(db_path)
    except sqlite3.Error as e:
        return False, ['DB 開不起來：%s' % e], {}
    try:
        ident = read_identity(conn)
        # I1：未烙印 → 擋。「不知道這是誰」不等於「這是對的」。
        if not ident:
            return False, ['I1 這份 DB 沒有身分烙印（db_identity 缺表或無資料）'], {}
        problems = []
        # I2：身分不符 → 擋。這關擋下「樣本庫被擺到正式庫位置」。
        if ident['kind'] != expect:
            problems.append('I2 身分不符：這份 DB 烙印為 %s，但此處要求 %s'
                            % (ident['kind'], expect))
        # I3：內容指紋只准長大，不准縮水。
        now = compute_metrics(conn)
        for k, was in (ident['metrics'] or {}).items():
            got = now.get(k)
            if was is None or got is None:
                continue
            if got < was:
                problems.append('I3 內容指紋縮水：%s 烙印時 %s → 現在 %s（資料變少＝截斷／誤刪／換庫）'
                                % (k, was, got))
        return (not problems), problems, {'identity': ident, 'now': now}
    finally:
        conn.close()


def current_kind(db_path=None):
    """讀取目前 DB 已烙印的身分種類（production/sample/baseline/test）。

    用途：伺服器端環境判定信號（例：裁1 版本橫幅只在非 production 顯示）——這是
    「讀取目前 DB 已烙印 kind」的現成函式，呼叫端不必自己開連線、解 JSON。

    fail-safe：DB 不存在／未烙印／讀取例外 一律回傳 None，呼叫端應視為「不確定」
    （最保守處置＝當 production）。唯讀連線（_ro），不落地任何寫入、不動 db_identity 表。
    """
    db_path = db_path or default_db()
    if not os.path.exists(db_path):
        return None
    try:
        conn = _ro(db_path)
    except sqlite3.Error:
        return None
    try:
        ident = read_identity(conn)
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return ident['kind'] if ident else None


def guard_or_die(db_path, expect=None):
    """啟動時呼叫。身分不符 → 印明確訊息 + 處置指令 → 回 False（呼叫端 exit 3）。"""
    expect = expect or expected_kind()
    ok, problems, info = verify(db_path, expect)
    if ok:
        return True
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    line = '=' * 72
    _emit(line)
    _emit('[X] 拒絕啟動：DB 身分驗證失敗（db_identity guard）')
    _emit(line)
    _emit('  DB   ：%s' % db_path)
    _emit('  要求 ：%s（ATLAS_DB_KIND）' % expect)
    ident = (info or {}).get('identity')
    if ident:
        _emit('  實際 ：%s  烙印於 %s  uuid=%s' % (ident['kind'], ident['branded_at'], ident['db_uuid']))
    _emit('')
    for p in problems:
        _emit('  - %s' % p)
    _emit('')
    _emit('  為什麼擋：拿錯 DB 開機不會有任何錯誤畫面，只會讓整套系統顯示另一份資料的數字，')
    _emit('            而且沒有人會發現。寧可起不來，也不要安靜地給錯的人數。')
    _emit('')
    _emit('  處置：')
    _emit('    這確實是正式庫  → python flask_backend/db_identity.py --brand production --force')
    _emit('    這是樣本/測試庫 → 設 ATLAS_DB_KIND=sample，或改指回正式庫')
    _emit('    查目前烙印      → python flask_backend/db_identity.py --show')
    _emit(line)
    return False


def main():
    ap = argparse.ArgumentParser(description='DB 身分烙印與驗身')
    ap.add_argument('--db', default=None, help='目標 DB（預設 ATLAS_DB 或 data/atlas.db）')
    ap.add_argument('--brand', metavar='KIND', help='烙印為：%s' % '/'.join(KINDS))
    ap.add_argument('--force', action='store_true', help='覆蓋既有烙印')
    ap.add_argument('--verify', action='store_true', help='驗身')
    ap.add_argument('--expect', default=None, help='期望身分（預設 ATLAS_DB_KIND 或 production）')
    ap.add_argument('--show', action='store_true', help='顯示目前烙印與現測指標')
    a = ap.parse_args()

    db = a.db or default_db()
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    if a.brand:
        ok, msg = brand(db, a.brand, a.force)
        _emit(('[OK] ' if ok else '[X] ') + msg + '  → ' + db)
        return 0 if ok else 1

    if a.show:
        if not os.path.exists(db):
            _emit('[X] DB 不存在：%s' % db)
            return 2
        c = _ro(db)
        try:
            ident = read_identity(c)
            now = compute_metrics(c)
        finally:
            c.close()
        _emit('DB       ：%s' % db)
        if ident:
            _emit('身分     ：%s' % ident['kind'])
            _emit('uuid     ：%s' % ident['db_uuid'])
            _emit('烙印時間 ：%s' % ident['branded_at'])
            _emit('烙印指標 ：%s' % json.dumps(ident['metrics'], ensure_ascii=False))
        else:
            _emit('身分     ：(未烙印)')
        _emit('現測指標 ：%s' % json.dumps(now, ensure_ascii=False))
        return 0

    if a.verify:
        ok, problems, _info = verify(db, a.expect)
        if ok:
            _emit('[OK] 身分驗證通過：%s' % db)
            return 0
        _emit('[X] 身分驗證失敗：%s' % db)
        for p in problems:
            _emit('  - %s' % p)
        return 1

    ap.print_help()
    return 0


if __name__ == '__main__':
    sys.exit(main())
