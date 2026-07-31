# -*- coding: utf-8 -*-
r"""A1 取數改接【零損失 + 逐格對舊欄】——稽核 A4 要求的那一項。

改接把 434 列 CSA 裡 431 列的主欄變成 None。那到底是「換來源」還是「把值弄丟了」？
分不出來的話，這批就沒有對帳。本測試證明兩件事：

  ① **零損失**：改接只動讀取端，IE 原始資料一格都不該變
     （`ie_process` 列數／Σ`standard_time`／Σ`actual_operators`／`ob_articles` 列數／
       `ob_epph` 列數 五項基準，對 repo 外的期望檔逐項比）。
  ② **逐格對舊欄**（不只比總和——總和相等可能兩邊互相抵消）：
     改接前實跑的每一格主欄值，改接後必須**原封不動**出現在 `*_legacy_ie_mp` 欄。

改前快照＝改接**之前**實跑產出的真值（`probe_a1_takenumber_before.py --tag before`），
存 repo 外（含真 ART／真鞋名）。用 ATLAS_A1_BEFORE_SNAP 指路；**找不到就紅**，不靜默跳過
（跳過的話這支測試會在「沒有基準」時照樣全綠，那就是綠燈不等於證據）。

跑法：
  set ATLAS_DB=<隔離複本>
  set ATLAS_A1_BEFORE_SNAP=D:\smartpn-secrets\a1_evidence\_a1_snap_before.json
  python tests/test_a1_takenumber_lossless.py
"""
import os, sys, json, shutil, tempfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PASS, FAIL = [], []


def ck(name, cond, extra=''):
    (PASS if cond else FAIL).append(name)
    print('%s %s%s' % ('  [綠]' if cond else '  [紅]', name, ('  ← %s' % (extra,)) if extra else ''))
    return cond


# 期望檔預設放 repo 外（與快照同目錄）：第一次跑會**產生**它，之後每次跑都對它比。
DEFAULT_EVID = r'D:\smartpn-secrets\a1_evidence'
BASELINE = os.environ.get('ATLAS_A1_BASELINE') or os.path.join(DEFAULT_EVID, 'baseline_expect.json')
SNAP = os.environ.get('ATLAS_A1_BEFORE_SNAP') or os.path.join(DEFAULT_EVID, '_a1_snap_before.json')


def measure(conn):
    """五項零損失基準——都取自**原始資料表**，不取自被改的讀取函式。"""
    q = lambda s: conn.execute(s).fetchone()[0]
    return {
        'ie_process_rows':   q('SELECT COUNT(*) FROM ie_process'),
        'ie_std_time_sum':   round(q('SELECT COALESCE(SUM(standard_time),0) FROM ie_process'), 6),
        'ie_actual_op_sum':  round(q('SELECT COALESCE(SUM(actual_operators),0) FROM ie_process'), 6),
        'ob_articles_rows':  q('SELECT COUNT(*) FROM ob_articles'),
        'ob_epph_rows':      q('SELECT COUNT(*) FROM ob_epph'),
    }


def main():
    src = os.environ.get('ATLAS_DB')
    recon = os.path.join(os.environ.get('ATLAS_RECON_DIR', ''), 'atlas.db')
    if not src or not os.path.exists(src):
        src = recon
    assert os.path.exists(src), 'no source DB'
    assert os.path.abspath(src) != os.path.abspath(recon), '拒絕在 recon 本尊上跑'
    work = os.path.join(tempfile.gettempdir(), 'a1_lossless.db')
    shutil.copy2(src, work)
    os.environ['ATLAS_DB'] = work
    import database as db
    import migrate
    c = db.get_conn(); migrate.apply_all(c); c.close()
    print('測試 DB =', work)

    # ── ① 零損失：五項基準對 repo 外期望檔 ───────────────────────────────────
    print('\n【1】零損失：改接只動讀取端，IE 原始資料一格都不該變')
    conn = db.get_conn()
    now = measure(conn)
    conn.close()
    print('  實得基準 =', json.dumps(now, ensure_ascii=False))
    if not os.path.exists(BASELINE):
        os.makedirs(os.path.dirname(BASELINE), exist_ok=True)
        with open(BASELINE, 'w', encoding='utf-8') as f:
            json.dump(now, f, ensure_ascii=False, indent=1)
        ck('1-0 期望檔不存在 → 以本次實得建立基準（下次起才有比對力）', True, BASELINE)
        print('  ※ 首跑只建基準，1-1~1-5 的比對從第二次跑才具意義。')
    exp = json.load(open(BASELINE, encoding='utf-8'))
    for i, (k, label) in enumerate([
            ('ie_process_rows', 'ie_process 列數'),
            ('ie_std_time_sum', 'Σstandard_time'),
            ('ie_actual_op_sum', 'Σactual_operators'),
            ('ob_articles_rows', 'ob_articles 列數'),
            ('ob_epph_rows', 'ob_epph 列數（舊 MP 表原地保留，不清不改）')], 1):
        ck('1-%d %s 與期望一致' % (i, label), now.get(k) == exp.get(k),
           '實得 %s／期望 %s' % (now.get(k), exp.get(k)))

    # ── ② 逐格對舊欄：改前每一格主欄值 → 改後的 legacy 欄 ────────────────────
    print('\n【2】逐格對舊欄（不只比總和：總和相等可能兩邊互相抵消）')
    ok_snap = os.path.exists(SNAP)
    ck('2-0 ★改前快照在場（不在場就沒有基準，這支測試不准照樣綠）', ok_snap, SNAP)
    if not ok_snap:
        return _summary()
    before = json.load(open(SNAP, encoding='utf-8'))

    def detail_rows():
        d = db.get_bianzhi_detail(before['month'])
        # lean 在群組層、MP 在 model 層 → 攤平時把 lean 帶下來（對列的鍵要用到）
        return {'rows': [dict(m, lean=lg['lean'])
                         for lg in d.get('leans', []) for m in lg.get('models', [])]}

    SEGS = ('cutting', 'stitching', 'assembly')
    # (區段, 取數, 對列的鍵, 改前主欄名, 改後 legacy 欄名)
    for tag, fn, keyf, oldk, newk in (
            ('csa', lambda: db.get_bianche_csa_data(before['month']),
             lambda r: (r['lean'], r['model_name'], r['arts']),
             '%s_ie_mp', '%s_legacy_ie_mp'),
            ('bianche', lambda: db.get_bianche_data(before['month']),
             lambda r: (r['lean'], r['art']),
             '%s_ie_mp', '%s_legacy_ie_mp'),
            # ★畫面主表（Jim 真正看到的那張）——改前主欄就叫 cutting/stitching/assembly
            ('detail', detail_rows,
             lambda r: (r['lean'], r['model_name'], r['arts']),
             '%s', '%s_legacy')):
        b_rows = before.get(tag, {}).get('rows', [])
        a_rows = fn().get('rows', [])
        ck('2-%s-1 列數改接前後相同（沒有列被弄丟或多出來）' % tag,
           len(b_rows) == len(a_rows), '改前 %d／改後 %d' % (len(b_rows), len(a_rows)))
        b_map = {}
        for r in b_rows:
            b_map.setdefault(keyf(r), []).append(r)
        cells = mism = missing = real = 0     # real ＝ 改前非 None 的格＝**實質**比對
        samples = []
        for i, ar in enumerate(a_rows):
            k = keyf(ar)
            cand = b_map.get(k)
            if not cand:
                missing += 1
                continue
            br = cand[min(i, len(cand) - 1)] if len(cand) > 1 else cand[0]
            for seg in SEGS:
                old = br.get(oldk % seg)          # 改前的主欄＝舊算法值
                new = ar.get(newk % seg)          # 改後它應該原封不動在 legacy 欄
                cells += 1
                if old is not None:
                    real += 1
                if (old is None) != (new is None) or (
                        old is not None and abs(float(old) - float(new)) > 1e-9):
                    mism += 1
                    if len(samples) < 3:
                        samples.append((k, seg, old, new))
        ck('2-%s-2 每一列都對得上（無孤兒列）' % tag, missing == 0, '對不上 %d 列' % missing)
        ck('2-%s-3 ★逐格：改前主欄值全數原封不動保存在 legacy 欄' % tag,
           mism == 0 and cells > 0,
           '比對 %d 格（其中實質 %d 格）／不符 %d 格%s'
           % (cells, real, mism, ('　例：%s' % (samples,)) if samples else ''))
        # ★空比對防線：None 對 None 也會「相符」。實質格數 0 ＝ 上一條在比一堆 None，
        #   那它就不是證據。此時判紅，並要求換一份有鎖定版 IE 的快照重跑。
        ck('2-%s-4 ★★實質比對格數 > 0（None 對 None 不算對過帳）' % tag, real > 0,
           '實質 %d／總 %d 格%s' % (real, cells,
                                    '　← 這份快照在此區段是空比對，換有鎖定版 IE 的快照重跑'
                                    if real == 0 else ''))

    return _summary()


def _summary():
    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    for f in FAIL:
        print('  紅 -', f)
    print('=' * 66)
    return 1 if FAIL else 0


if __name__ == '__main__':
    sys.exit(main())
