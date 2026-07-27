# -*- coding: utf-8 -*-
"""test_sum_c2b_numeric.py — SUM_C2B 六區塊「空字串致 500」崩潰修復的驗收（2026-07-27，中樞嚴格測試標準）。

★真 bug（本檔由來）：真形狀資料的 `actual_operators` 有 41 列＝**空字串 `''`**（非 NULL），
   `get_ie_sum` 原碼 `t = actual`('') → `zone_ops += ''` → **TypeError → /api/ie/<id>/sum 回 500**
   （header 19 實測炸）。released a2e2e9d 同碼，本尊 5000 亦會炸。
   修：`_ie_num` 把 ''/非數字視同缺值(None)，與既有 NULL→不計入語意一致；**只防崩潰不改算對的值**。

驗（真形狀沙盒庫，唯讀複本；不印真名）：
  ① 全庫每個 header 的 get_ie_sum **零崩潰**（robustness，全值域）
  ② 曾崩潰的 header 19 現回**完整六區塊**（block1/四段/groups/pending/大底課留白）
  ③ ★紅向：把 `_ie_num` 換成 identity（＝抽掉修復）→ header 19 **必崩潰**（證修復是防崩本體、非恆綠）
  ④ `_ie_num` 單元全值域（''、None、int、float、數字字串、亂碼）
  ⑤ 逐格對側算 oracle：assembly 段人數 == 獨立 SQL 重算（同 offline 排除、同 _ie_num 口徑）
跑法：python test_sum_c2b_numeric.py
"""
import os, sys, io, shutil, sqlite3, tempfile
try: sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception: pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
SRC = os.environ.get('ATLAS_SUM_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'sum_numeric_%d.db' % os.getpid())
R = []
def rec(n, ok, d=''):
    R.append((n, bool(ok))); print(f"  {'[OK]' if ok else '[RED]'} {n}" + (f"　— {d}" if d else '')); return bool(ok)

def main():
    if not os.path.isfile(SRC):
        print('[X] 找不到真形狀庫：%s（本機才有；R21 換機視同未測）' % SRC); return 2
    shutil.copyfile(SRC, WORK)
    for suf in ('-shm', '-wal'):
        try: os.remove(WORK + suf)
        except OSError: pass
    os.environ['ATLAS_DB'] = WORK; os.environ['SKIP_SCHEMA_GUARD'] = '1'
    sys.path.insert(0, FB)
    import database as db
    conn = sqlite3.connect(WORK); conn.row_factory = sqlite3.Row

    print('=' * 74); print('test_sum_c2b_numeric — SUM_C2B 空字串致 500 修復（真形狀）'); print('=' * 74)

    # 前提：真形狀庫確實含 '' 的 actual_operators（否則本測試沒測到東西）
    n_empty = conn.execute("SELECT COUNT(*) c FROM ie_process WHERE typeof(actual_operators)='text' AND trim(actual_operators)=''").fetchone()['c']
    rec("前提：真形狀庫 actual_operators 確有空字串列（本 bug 的觸發資料在場）", n_empty > 0, f"空字串列數={n_empty}")

    # ── ① 全庫零崩潰 ──
    hids = [r['header_id'] for r in conn.execute('SELECT DISTINCT header_id FROM ie_process').fetchall()]
    crash = []; okn = 0
    for h in hids:
        try:
            d = db.get_ie_sum(h, 120)
            if d.get('ok'): okn += 1
        except Exception as e:
            crash.append((h, type(e).__name__))
    rec("① 全庫每個 header 的 get_ie_sum 零崩潰（robustness 全值域）",
        len(crash) == 0, f"header 數={len(hids)}　ok={okn}　崩潰={len(crash)}　{crash[:3]}")

    # ── ② header 19（曾崩潰）現回完整六區塊 ──
    d19 = db.get_ie_sum(19, 120)
    six_ok = (d19.get('ok') and isinstance(d19.get('block1'), dict) and len(d19['block1']) == 8
              and all(k in d19 for k in ('cutting', 'stitching', 'assembly', 'stf'))
              and isinstance(d19.get('groups'), dict) and isinstance(d19.get('pending_fields'), list))
    rec("② 曾崩潰的 header 19 現回完整六區塊（block1 8欄/四段/groups/pending）", six_ok,
        f"ok={d19.get('ok')} pending={len(d19.get('pending_fields') or [])}")
    stf = d19.get('stf') or {}
    rec("② header 19 大底課留白（stf 三值 None＋frozen）",
        stf.get('operators') is None and stf.get('pph') is None and stf.get('frozen') is True)

    # ── ③ ★紅向：抽掉 _ie_num（換 identity）→ header 19 必崩潰 ──
    orig = db._ie_num
    db._ie_num = lambda v: v   # 模擬「沒有數值強健化」＝修復前
    crashed = False
    try:
        db.get_ie_sum(19, 120)
    except TypeError:
        crashed = True
    finally:
        db._ie_num = orig
    rec("③ ★紅向：把 _ie_num 換成 identity（抽掉修復）→ header 19 必崩潰（證修復非恆綠）",
        crashed, "抽掉後 TypeError=%s" % crashed)
    # 還原後再確認 header 19 又好了（雙向）
    rec("③ 還原 _ie_num 後 header 19 又正常（雙向紅向）", db.get_ie_sum(19, 120).get('ok') is True)

    # ── ④ _ie_num 單元全值域 ──
    cases = [('', None), (None, None), (3, 3.0), (2.0, 2.0), ('4.5', 4.5), ('abc', None), ('  ', None), ('0', 0.0)]
    bad = [(inp, db._ie_num(inp), exp) for inp, exp in cases if db._ie_num(inp) != exp]
    rec("④ _ie_num 單元全值域（''/None/int/float/數字字串/亂碼/空白/'0'）", not bad, f"不符={bad}")

    # ── ⑤ 逐格對側算 oracle：assembly 人數 == 獨立 SQL 重算（同口徑）──
    #   get_ie_sum：assembly 段人數＝該段非 offline zone(水蜘蛛/成型UV) 的 actual 之和（_ie_num 口徑；actual 缺→0）
    OFF = ('水蜘蛛', '成型UV')
    hid5 = conn.execute("SELECT header_id FROM ie_process WHERE segment='assembly' AND actual_operators IS NOT NULL "
                        "GROUP BY header_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()['header_id']
    rows = conn.execute("SELECT zone, actual_operators FROM ie_process WHERE header_id=? AND segment='assembly' "
                        "AND (flag IS NULL OR flag!='deleted')", (hid5,)).fetchall()
    def _n(v):
        if v is None: return None
        if isinstance(v, (int, float)): return float(v)
        try:
            s = str(v).strip(); return float(s) if s else None
        except Exception: return None
    oracle = sum((_n(r['actual_operators']) or 0.0) for r in rows if r['zone'] not in OFF)
    got = (db.get_ie_sum(hid5, 120).get('assembly') or {}).get('operators')
    rec("⑤ 逐格對側算：assembly 人數 == 獨立 SQL 重算（同 offline 排除、同 _ie_num 口徑）",
        got is not None and abs(got - round(oracle, 4)) < 0.01, f"端點={got} vs 側算={round(oracle,4)}（header {hid5}）")

    conn.close()
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try: os.remove(p)
        except OSError: pass
    reds = [n for n, ok in R if not ok]
    print(''); print('=' * 74)
    for n in reds: print('  [RED] ' + n)
    print(f'{len(R)-len(reds)} 綠 / {len(reds)} 紅'); print('=' * 74)
    return 0 if not reds else 1

if __name__ == '__main__':
    sys.exit(main())
