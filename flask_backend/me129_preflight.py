# -*- coding: utf-8 -*-
"""me129_preflight.py — ME129 首次更新前的體檢（純唯讀，零寫入）。

★為什麼有這支：
  首次更新是「唯一 Jim 親手按」的那一步，而 129 上的實況中樞看不到：庫裡到底缺哪些表、
  身分烙印過沒有、migrate 停在哪一支、內容指紋是不是真庫。這些不先量出來，首按就是
  在黑箱上動 DB——出事才發現「原來這台早就缺 M014 的表」。
  這支先把 129 的實況照一張相回報中樞，**它自己不做任何決定、也不改任何東西**。

零寫入是本檔的硬約束（不是風格）：
  - DB 一律 mode=ro + PRAGMA query_only=ON 開；連 schema_migrations 都只讀不建。
  - 不呼叫 database.init_db()／migrate.run()／db_identity.brand()——那三支都會寫。
    （init_db 每次都 executescript(schema.sql)＝會補表；體檢階段補表＝把要量的東西改掉。）
  - 唯一的寫入是報告檔本身，落在 repo 外／gitignored 路徑（見下）。

報告落點（入規27）：
  報告含鞋型數、ART 數、實際人數總和＝真實生產資料，**一律不進 git**。
  預設寫到 real_db_for_recon/（.gitignore 已全樹涵蓋）。要改路徑請自己確認該路徑不被追蹤。

用法（在 129 上）：
  python flask_backend\\me129_preflight.py
  python flask_backend\\me129_preflight.py --db D:\\path\\atlas.db --report D:\\out.md
"""
import argparse
import io
import json
import os
import sqlite3
import sys
from datetime import datetime
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(BASE, '..'))
sys.path.insert(0, BASE)

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ACTUAL_COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'


def _emit(msg=''):
    """安全輸出：ME129 主控台是 cp950，print 中文會 UnicodeEncodeError 炸掉。
    體檢腳本自己炸成 traceback＝現場什麼都量不到。同 release_gate._emit。"""
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        sys.stdout.write(msg.encode(enc, 'replace').decode(enc, 'replace') + '\n')


def ro(db_path):
    c = sqlite3.connect('file:' + db_path.replace('\\', '/') + '?mode=ro', uri=True)
    c.execute('PRAGMA query_only = ON')
    return c


def git(root, *args):
    try:
        p = subprocess.run(['git', *args], cwd=root, capture_output=True,
                           encoding='utf-8', errors='replace', timeout=60)
        return (p.stdout or '').strip() if p.returncode == 0 else f'(git {" ".join(args)} 失敗：{(p.stderr or "").strip()[:80]})'
    except Exception as e:
        return f'(git 不可用：{e})'


def probe_schema(db_path):
    """缺哪些表/欄——直接用開機守門那支，量的才是「開機會不會被擋」。"""
    import release_gate
    try:
        ok, problems, detail = release_gate.check_schema(db_path)
    except Exception as e:
        return {'ok': False, 'problems': [f'check_schema 自己炸了：{e}'], 'detail': {}}
    return {'ok': ok, 'problems': problems, 'detail': detail}


def probe_identity(db_path):
    """烙印狀態 + 現測指標。只讀，不烙。"""
    import db_identity
    c = ro(db_path)
    try:
        ident = db_identity.read_identity(c)
        now = db_identity.compute_metrics(c)
    finally:
        c.close()
    return {'identity': ident, 'now': now}


def probe_migrate(db_path):
    """migrate 走到哪一支 M：已套 / 未套（pending）逐一列出。

    ★不建表：schema_migrations 不存在就是「一支都沒套過」，不是錯誤——
      而且這正是要量的事實之一。用 ro 連線讀，缺表就回 applied=[]。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location('_mig_probe', os.path.join(BASE, 'migrate.py'))
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    all_ids = [m['id'] for m in getattr(mig, 'MIGRATIONS', [])]

    applied, table_exists = [], False
    c = ro(db_path)
    try:
        r = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
        table_exists = r is not None
        if table_exists:
            applied = [row[0] for row in c.execute('SELECT id FROM schema_migrations ORDER BY id')]
    finally:
        c.close()

    pending = [m for m in all_ids if m not in applied]
    return {'all': all_ids, 'applied': applied, 'pending': pending,
            'table_exists': table_exists,
            'last_applied': (sorted(applied)[-1] if applied else None)}


def probe_fingerprint(db_path):
    """庫內容指紋：ie_process 列數 / actual-header 數 / Σ actual_operators（+ integrity）。
    缺表 → 該項記 None（缺表本身由 schema 那節報，這裡不重複判死）。"""
    out = {}
    c = ro(db_path)
    try:
        try:
            out['integrity_check'] = c.execute('PRAGMA integrity_check(1)').fetchone()[0]
        except sqlite3.Error as e:
            out['integrity_check'] = f'讀不到：{e}'
        probes = {
            'ie_process_rows': 'SELECT COUNT(*) FROM ie_process',
            'ob_header_rows': 'SELECT COUNT(*) FROM ob_header',
            'actual_headers': f'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE {ACTUAL_COND}',
            'actual_rows': f'SELECT COUNT(*) FROM ie_process WHERE {ACTUAL_COND}',
            'distinct_art_with_actual': f'SELECT COUNT(DISTINCT art) FROM ie_process WHERE {ACTUAL_COND}',
            'actual_sum': f'SELECT SUM(actual_operators) FROM ie_process WHERE {ACTUAL_COND}',
        }
        for k, sql in probes.items():
            try:
                out[k] = c.execute(sql).fetchone()[0]
            except sqlite3.Error:
                out[k] = None
        tables = [r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        out['table_count'] = len(tables)
        out['tables'] = tables
    finally:
        c.close()
    return out


def build_report(db_path, stamp):
    """把四節事實組成報告文字。純函式（除了讀 DB），便於測試。"""
    L = []
    A = L.append
    A('# ME129 首次更新前體檢報告（me129_preflight，純唯讀）')
    A('')
    A(f'- 產生時間：{stamp}')
    A(f'- DB：`{db_path}`')
    A(f'- DB 大小：{os.path.getsize(db_path):,} bytes')
    A(f'- DB 最後修改：{datetime.fromtimestamp(os.path.getmtime(db_path)).strftime("%Y-%m-%d %H:%M:%S")}')
    A(f'- repo：`{ROOT}`')
    A(f'- HEAD：{git(ROOT, "rev-parse", "--short", "HEAD")}　branch：{git(ROOT, "rev-parse", "--abbrev-ref", "HEAD")}')
    A('')
    A('> ⚠ 本報告含真實生產統計（入規27）→ **不可 commit、不可貼進 repo**，只在本機/私訊傳給中樞。')
    A('')

    # ① schema
    A('## ① check_schema：缺哪些表/欄')
    s = probe_schema(db_path)
    d = s.get('detail') or {}
    A('')
    A(f'- 結果：{"✅ 過（現行程式配得上這份 DB）" if s["ok"] else "❌ 不過（首按前會被開機守門擋）"}')
    if d:
        # ★這兩個數的口徑不同，不標會被誤讀成「對不起來」：
        #   expected_tables 來自 expected_schema()（已濾掉 sqlite_ 內部表）；
        #   actual_tables 是 release_gate.actual_schema() 的原始表數，**含 sqlite_sequence**。
        #   ④ 的「使用者表數」才是與期望同口徑的那個數。
        A(f'- 期望表數（不含 sqlite_ 內部表）：{d.get("expected_tables")}')
        A(f'- 實際表數（含 sqlite_ 內部表，故可能比 ④ 多 1）：{d.get("actual_tables")}')
    if s['problems']:
        A(f'- 缺口 {len(s["problems"])} 項：')
        for p in s['problems']:
            A(f'  - {p}')
        A('')
        A('  → 這些正是 `me129_first_update.py` 的 migrate 段要自動補的（schema.sql 補表 + MIGRATIONS 補欄）。')
    else:
        A('- 無缺口。')
    A('')

    # ② identity
    A('## ② identity 烙印狀態')
    i = probe_identity(db_path)
    ident, now = i['identity'], i['now']
    A('')
    if not ident:
        A('- 烙印：**（未烙印）** → 開機 identity 守門會擋（I1）。')
        A('  → 首次更新會在 migrate 後執行一次性 `--brand production`（僅首次場合，中樞已裁）。')
    else:
        A(f'- 烙印：**{ident["kind"]}**　烙印於 {ident["branded_at"]}　uuid=`{ident["db_uuid"]}`')
        A(f'- 烙印當下指標：`{json.dumps(ident["metrics"], ensure_ascii=False)}`')
        A(f'- 現測指標：`{json.dumps(now, ensure_ascii=False)}`')
        shrink = [f'{k}: {v} → {now.get(k)}' for k, v in (ident['metrics'] or {}).items()
                  if v is not None and now.get(k) is not None and now[k] < v]
        A(f'- I3 指紋縮水檢查：{"✅ 無縮水" if not shrink else "❌ 縮水 → " + "; ".join(shrink)}')
        A('  → 已有烙印，首次更新**不會重烙**（不動既有身分）。')
    A('')

    # ③ migrate
    A('## ③ migrate 走到哪一支 M')
    m = probe_migrate(db_path)
    A('')
    A(f'- schema_migrations 表：{"存在" if m["table_exists"] else "**不存在**（一支都沒套過）"}')
    A(f'- 程式帶有的遷移：{len(m["all"])} 支')
    A(f'- 已套用：{len(m["applied"])} 支　最後一支：**{m["last_applied"] or "(無)"}**')
    if m['pending']:
        A(f'- 待套用 {len(m["pending"])} 支：{", ".join(m["pending"])}')
        A('  → 首次更新的 migrate 段會把這些補上。')
    else:
        A('- 待套用：無（已是最新）。')
    A('')

    # ④ 指紋
    A('## ④ 庫內容指紋')
    f = probe_fingerprint(db_path)
    A('')
    A(f'- integrity_check：{f["integrity_check"]}')
    A(f'- 使用者表數（不含 sqlite_ 內部表；與 ① 的期望表數同口徑）：**{f["table_count"]}**')
    A(f'- ie_process 列數：**{f["ie_process_rows"]:,}**' if isinstance(f['ie_process_rows'], int)
      else '- ie_process 列數：(缺表)')
    A(f'- ob_header 列數：{f["ob_header_rows"]:,}' if isinstance(f['ob_header_rows'], int)
      else '- ob_header 列數：(缺表)')
    A(f'- 有 actual 的 header 數（actual-header）：**{f["actual_headers"]}**'
      if f['actual_headers'] is not None else '- actual-header 數：(缺表)')
    A(f'- 有 actual 的相異 ART 數：{f["distinct_art_with_actual"]}'
      if f['distinct_art_with_actual'] is not None else '- 相異 ART：(缺表)')
    A(f'- actual 列數：{f["actual_rows"]:,}' if isinstance(f['actual_rows'], int)
      else '- actual 列數：(缺表)')
    A(f'- Σ actual_operators：**{f["actual_sum"]!r}**' if f['actual_sum'] is not None
      else '- Σ actual_operators：(缺表/無值)')
    A('')
    A('  → 中樞對帳看這三個數（ie_process 列數 / actual-header 數 / Σ）判這台是不是真庫。')
    A('    判準是內容，不是檔案大小（樣本庫曾比真庫大 5 倍，見 db_identity 開頭教訓）。')
    A('')

    # 綜合
    A('## ⑤ 綜合判讀（給中樞）')
    A('')
    unbranded = ident is None
    # ★這幾行刻意不用巢狀 f-string／同引號嵌套（PEP 701）：129 的 Python 版本未知，
    #   3.12 以下會直接 SyntaxError——體檢腳本在現場開不了，等於沒有體檢。
    schema_line = '是' if s['ok'] else '否 → 需 migrate 補 %d 項' % len(s['problems'])
    brand_line = '**是**（目前未烙印）' if unbranded else '否（已是 %s）' % ident['kind']
    A('- 首按前 schema 是否已就緒：%s' % schema_line)
    A('- 首按是否需一次性烙印：%s' % brand_line)
    A(f'- 首按後應斷言：表數 ≥ {d.get("expected_tables", "?")}、identity=production 過、/api/health 200')
    A('')
    A('本報告零寫入產生：DB 全程 mode=ro + query_only=ON；未呼叫 init_db／migrate.run／brand。')
    return '\n'.join(L) + '\n'


def main():
    ap = argparse.ArgumentParser(description='ME129 首次更新前體檢（純唯讀）')
    ap.add_argument('--db', default=None, help='目標 DB（預設 ATLAS_DB 或 flask_backend/data/atlas.db）')
    ap.add_argument('--report', default=None, help='報告輸出檔（預設 real_db_for_recon/me129_preflight_<stamp>.md）')
    a = ap.parse_args()

    db_path = a.db or os.environ.get('ATLAS_DB') or os.path.join(BASE, 'data', 'atlas.db')
    stamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    _emit('=' * 68)
    _emit('me129_preflight — ME129 首次更新前體檢（純唯讀，零寫入）')
    _emit('=' * 68)

    if not os.path.isfile(db_path):
        _emit(f'[X] 找不到 DB：{db_path}')
        _emit('    指定路徑：python flask_backend\\me129_preflight.py --db <路徑>')
        return 2

    try:
        report = build_report(db_path, stamp)
    except sqlite3.Error as e:
        _emit(f'[X] DB 開不起來/讀不到：{e}')
        _emit('    （若是 WAL 未收攏，唯讀開檔可能失敗——請先讓服務正常停下再跑。）')
        return 2

    out = a.report or os.path.join(ROOT, 'real_db_for_recon',
                                   'me129_preflight_%s.md' % datetime.now().strftime('%Y%m%d_%H%M%S'))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write(report)

    _emit(report)
    _emit('=' * 68)
    _emit(f'[OK] 報告已寫出：{out}')
    _emit('     此報告含真實生產統計 → 不要 commit，直接把檔案內容貼/傳給中樞。')
    _emit('=' * 68)
    return 0


if __name__ == '__main__':
    sys.exit(main())
