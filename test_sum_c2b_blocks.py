# -*- coding: utf-8 -*-
"""test_sum_c2b_blocks.py — SUM_C2B 六區塊的驗收（中樞裁定 2026-07-24 隊列第 2 項）。

★本檔存在的理由是稽核判紅（A3）：六區塊「渲染出來了」不構成證據——
  **沒有紅向的斷言，可能只是把畫面調成永遠有東西**。這裡逐條證明它會紅。

驗（真形狀沙盒庫，唯讀複本；不印真名）：
  ① 六區塊資料都在（block1／四段／block3_offline／groups／pending_fields）
  ② 大底課（STF）**留白**：stf 三值 None＋frozen；groups.stockfitting／c2b、total 皆 pending
  ③ ★**關鍵區分**：STF **有資料**卻**刻意不顯示**（側算 ie_process 得 stf 人數 > 0）
     —— 若不做這條，「空白」與「本來就沒資料」長得一模一樣
  ④ ★紅向：「待定義」不是全表恆定 —— cutting／stitching／assembly 與 CSA **必須有數字**
  ⑤ ★紅向：block3（Offline Labor）不是恆有內容 —— 對沒有外移工序的 header 必須是空的
  ⑥ pending_fields 是**單一清單**且逐項對得上留白位置（7 項）

跑法：python test_sum_c2b_blocks.py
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
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
FB = os.path.join(ROOT, 'flask_backend')
SRC_DB = os.environ.get('ATLAS_SUM_TEST_DB') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'
WORK = os.path.join(tempfile.gettempdir(), 'sumc2b_test_%d.db' % os.getpid())
R = []


def check(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def red(name, tid, base_row, red_fn):
    """紅向框架:base_row = 正向 (tid, ok, 產品實際值);red_fn() 回紅向同形狀列(None = 沒跑到)。中斷 = 無效。"""
    mech, red_res = None, []
    try:
        r = red_fn()
        red_res = [r] if r is not None else []
    except Exception as ex:
        mech = '中斷 %s: %s' % (ex.__class__.__name__, ex)
    v = RF.judge(name, tid, RF.observations([base_row]), red_res, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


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
    import database as db

    conn = sqlite3.connect(WORK)
    conn.row_factory = sqlite3.Row
    # 取一個「四段都有資料」的 header 當樣本（不寫死 id）
    hid = conn.execute(
        "SELECT header_id FROM ie_process WHERE segment='stf' AND actual_operators > 0 "
        "GROUP BY header_id ORDER BY COUNT(*) DESC LIMIT 1").fetchone()
    print('=' * 74)
    print('test_sum_c2b_blocks — SUM_C2B 六區塊（真形狀，唯讀複本）')
    print('=' * 74)
    check('前提：找得到一個**大底課有資料**的 header（本測試的核心區分靠它）', bool(hid),
          'header_id=%s' % (hid['header_id'] if hid else None))
    if not hid:
        return 1
    hid = hid['header_id']
    d = db.get_ie_sum(hid, 120)

    # ── ① 六區塊資料都在 ────────────────────────────────────────────────
    print('')
    print('── ① 六區塊資料齊 ' + '─' * 44)
    check('①block1（表頭資訊）在且欄位齊 8 項', isinstance(d.get('block1'), dict)
          and len(d['block1']) == 8, '欄位=%d' % len(d.get('block1') or {}))
    check('①block2 四段都在（cutting／stitching／assembly／stf）',
          all(k in d for k in ('cutting', 'stitching', 'assembly', 'stf')))
    check('①block3_offline 在（list）', isinstance(d.get('block3_offline'), list),
          '%d 筆' % len(d.get('block3_offline') or []))
    check('①block4 groups 五列都在',
          all(k in (d.get('groups') or {}) for k in
              ('cut_stitch', 'assembly', 'stockfitting', 'csa', 'c2b')))
    check('①pending_fields 是單一清單', isinstance(d.get('pending_fields'), list),
          '%d 項' % len(d.get('pending_fields') or []))

    # ── ② 大底課留白 ────────────────────────────────────────────────────
    print('')
    print('── ② 大底課（STF）留白：不取數、不推算、不預設值 ' + '─' * 18)
    stf = d['stf']
    check('②stf 三值皆 None 且標 frozen',
          stf['operators'] is None and stf['pph'] is None and stf['tct_sum'] is None
          and stf.get('frozen') is True, str({k: stf[k] for k in ('operators', 'pph', 'tct_sum')}))
    check('②groups.stockfitting／c2b 皆 pending（不是 0）',
          d['groups']['stockfitting'].get('pending') and d['groups']['c2b'].get('pending')
          and d['groups']['stockfitting']['mp'] is None and d['groups']['c2b']['mp'] is None)
    check('②Block2 總計 pending（含大底課 → 不用少算一段的值頂替）',
          d['total'].get('pending') and d['total']['pph'] is None)

    # ── ③ ★關鍵區分：有資料卻刻意不顯示 ────────────────────────────────
    print('')
    print('── ③ ★關鍵區分：STF **有資料**，是我們刻意不顯示 ' + '─' * 16)
    row = conn.execute(
        "SELECT COUNT(*) n, SUM(actual_operators) ops, SUM(standard_time) t "
        "FROM ie_process WHERE header_id=? AND segment='stf' "
        "AND (flag IS NULL OR flag!='deleted')", (hid,)).fetchone()
    check('③側算：這個 header 的大底課**確實有資料**（列數>0 且人數>0）',
          (row['n'] or 0) > 0 and (row['ops'] or 0) > 0,
          'stf 列數=%s 人數合計=%s 工時合計=%s' % (row['n'], round(row['ops'] or 0, 2),
                                                 round(row['t'] or 0, 1)))
    check('③但端點回的是 None ⇒ **「空白」是裁定造成的，不是沒有資料**',
          (row['ops'] or 0) > 0 and d['stf']['operators'] is None)

    # ── ④ ★紅向：待定義不是全表恆定 ────────────────────────────────────
    print('')
    print('── ④ ★紅向：「待定義」不是全表恆定 ' + '─' * 28)
    nums = {k: d[k]['operators'] for k in ('cutting', 'stitching', 'assembly')}
    # 紅向框架:被測斷言「該段留白(值為 None)」;觀測值 = get_ie_sum 同一次回傳裡的實際值。
    #   正向 = 大底課(stf.operators,裁定留白);紅向 = 切/針/成三段 operators + CSA mp/pph(不該留白)。
    _stf = d['stf']['operators']
    _csa = d['groups']['csa']
    _vals4 = [nums['cutting'], nums['stitching'], nums['assembly'], _csa['mp'], _csa['pph']]
    v4 = red('④★紅向：切/針/成 + CSA', '④留白', ('④留白', _stf is None, _stf),
             lambda: ('④留白', all(x is None for x in _vals4), _vals4))
    check('④紅向框架判有效（留白只在大底課，切/針/成/CSA 有數字）', v4.counted, '框架 %s' % v4.state)
    check('④cutting／stitching／assembly **都有數字**（非 None）',
          all(v is not None for v in nums.values()), str({k: round(v, 2) if v else v
                                                          for k, v in nums.items()}))
    check('④CSA（不含大底課）算得出來 ⇒ 留白是**針對性**的，不是整張表都不算',
          d['groups']['csa']['mp'] is not None and d['groups']['csa']['pph'] is not None,
          'CSA mp=%s pph=%s' % (d['groups']['csa']['mp'], d['groups']['csa']['pph']))

    # ── ⑤ ★紅向：block3 不是恆有內容 ───────────────────────────────────
    print('')
    print('── ⑤ ★紅向：Offline Labor 區不是恆有內容 ' + '─' * 24)
    OFF = ('電腦針車', '折边', '水蜘蛛', '成型UV')
    cand = conn.execute(
        "SELECT header_id FROM ie_process WHERE (flag IS NULL OR flag!='deleted') "
        "GROUP BY header_id HAVING SUM(CASE WHEN zone IN (%s) THEN 1 ELSE 0 END)=0 "
        "AND COUNT(*) > 20 LIMIT 1" % ','.join('?' * len(OFF)), OFF).fetchone()
    # 紅向框架(壞輸入式):被測斷言「block3 有內容」;觀測值 = get_ie_sum 對該 header 實際回的 block3 筆數。
    #   正向 = 樣本 header(有外移工序);紅向 = 沒有外移工序的 header(找不到 = 沒跑到 = 無效)。
    _n3 = len(d.get('block3_offline') or [])

    def _red5():
        if not cand:
            return None
        _m = len(db.get_ie_sum(cand['header_id'], 120).get('block3_offline') or [])
        return ('⑤block3有內容', _m > 0, _m)
    v5 = red('⑤★紅向：無外移工序的 header', '⑤block3有內容', ('⑤block3有內容', _n3 > 0, _n3), _red5)
    check('⑤紅向框架判有效（block3 照資料走，不是恆有）', v5.counted, '框架 %s' % v5.state)
    if cand:
        d2 = db.get_ie_sum(cand['header_id'], 120)
        check('⑤對一個**沒有外移工序**的 header：block3 是空的（證明它照資料走）',
              d2.get('block3_offline') == [], 'header=%s block3=%s'
              % (cand['header_id'], len(d2.get('block3_offline') or [])))
        check('⑤而樣本 header 的 block3 有內容（兩相對照 ⇒ 不是恆空也不是恆有）',
              len(d.get('block3_offline') or []) > 0, '%d 筆' % len(d.get('block3_offline') or []))
    else:
        check('⑤找不到「無外移工序」的 header → 據實記為無法對照（不假裝測到）', False,
              '真形狀庫裡每個 header 都有外移工序')

    # ── ⑥ pending 清單逐項對得上 ───────────────────────────────────────
    print('')
    print('── ⑥ 待定義清單逐項對得上留白位置 ' + '─' * 28)
    pf = d.get('pending_fields') or []
    need = ['Block1', 'Block2 大底課', 'Block2 總計', 'Block4']
    hit = [k for k in need if any(k in x for x in pf)]
    check('⑥清單涵蓋所有留白位置（Block1 三欄／Block2 大底課／Block2 總計／Block4）',
          len(hit) == len(need), '涵蓋=%s／共 %d 項' % (hit, len(pf)))
    check('⑥清單**只有一份**（在回傳的 pending_fields，不散在各處）',
          isinstance(pf, list) and len(pf) >= 5)

    conn.close()
    for p in (WORK, WORK + '-shm', WORK + '-wal'):
        try:
            os.remove(p)
        except OSError:
            pass
    reds = [n for n, ok in R if not ok]
    print('')
    print('=' * 74)
    for n in reds:
        print('  [RED] ' + n)
    print('%d 綠 / %d 紅' % (len(R) - len(reds), len(reds)))
    print('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    _rc = main()
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(_rc)
