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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
BASE_OBS = []   # 正向:(被測 id, ok, 產品取數輸出對改前快照的比對結果)


def _v(v):
    VERDICTS.append(v)
    print('  ' + v.line())
    return v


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

    def compare(b_rows, a_rows, keyf, oldk, newk):
        """回 (cells, real, mism, missing, samples)。抽成函式是為了能在**突變下再跑一次**：
        只證明「有東西可比」不夠，還要證明「legacy 真的被動過時這支測試會紅」。"""
        b_map = {}
        for r in b_rows:
            b_map.setdefault(keyf(r), []).append(r)
        cells = mism = missing = real = 0
        samples = []
        for i, ar in enumerate(a_rows):
            k = keyf(ar)
            cand = b_map.get(k)
            if not cand:
                missing += 1
                continue
            br = cand[min(i, len(cand) - 1)] if len(cand) > 1 else cand[0]
            for seg in SEGS:
                old = br.get(oldk % seg)
                new = ar.get(newk % seg)
                cells += 1
                if old is not None:
                    real += 1
                if (old is None) != (new is None) or (
                        old is not None and abs(float(old) - float(new)) > 1e-9):
                    mism += 1
                    if len(samples) < 3:
                        samples.append((k, seg, old, new))
        return cells, real, mism, missing, samples

    # (區段, 取數, 對列的鍵, 改前主欄名, 改後 legacy 欄名)
    SPECS = (
            ('csa', lambda: db.get_bianche_csa_data(before['month']),
             lambda r: (r['lean'], r['model_name'], r['arts']),
             '%s_ie_mp', '%s_legacy_ie_mp'),
            ('bianche', lambda: db.get_bianche_data(before['month']),
             lambda r: (r['lean'], r['art']),
             '%s_ie_mp', '%s_legacy_ie_mp'),
            # ★畫面主表（Jim 真正看到的那張）——改前主欄就叫 cutting/stitching/assembly
            ('detail', detail_rows,
             lambda r: (r['lean'], r['model_name'], r['arts']),
             '%s', '%s_legacy'))

    for tag, fn, keyf, oldk, newk in SPECS:
        b_rows = before.get(tag, {}).get('rows', [])
        a_rows = fn().get('rows', [])
        ck('2-%s-1 列數改接前後相同（沒有列被弄丟或多出來）' % tag,
           len(b_rows) == len(a_rows), '改前 %d／改後 %d' % (len(b_rows), len(a_rows)))
        cells, real, mism, missing, samples = compare(b_rows, a_rows, keyf, oldk, newk)
        ck('2-%s-2 每一列都對得上（無孤兒列）' % tag, missing == 0, '對不上 %d 列' % missing)
        BASE_OBS.append(('2-%s-3' % tag, mism == 0 and cells > 0, (mism, real, len(a_rows))))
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

    # ── ③ 紅向實證：證明「逐格對帳抓得到差異」，不只是「有東西可比」 ───────────
    print('\n【3】紅向：把 IE 原始資料動掉一格 → 零損失基準與逐格對帳都必須抓到')
    print('  （只證明有東西可比 ≠ 證明比得出差異。斷言若從未紅過，它可能根本沒在測東西。）')
    # 突變對象要挑「真的會出現在比對裡」的那一格：該 ie_process 列的 ART 必須有六月訂單，
    # 否則改了也不影響任何顯示列，紅向就變成在測空氣。
    conn = db.get_conn()
    victim = conn.execute('''
        SELECT ip.id AS id, ip.standard_time AS st FROM ie_process ip
        JOIN ob_articles oa ON oa.header_id = ip.header_id
        JOIN ds04_orders d ON d.art = oa.art AND COALESCE(d.is_deleted,0)=0
        WHERE ip.standard_time > 0 AND (ip.flag IS NULL OR ip.flag != 'deleted')
        LIMIT 1''').fetchone()
    conn.close()
    ck('3-0 找得到「有六月訂單」的 IE 工序可動（前提成立）', victim is not None,
       victim and (victim['id'], victim['st']))
    DELTA = 100.0

    # ── 3-基準(紅向修理隊 C 改):被測 1-2「改接只動讀取端,Σstandard_time 不變」──
    #   原寫法是測試自己 UPDATE 原始表、再用自己的 measure() 讀回 → 產品碼沒參與(恆等式)。
    #   改成:產品取數路徑(get_bianche_csa_data / get_bianche_data / get_bianzhi_detail)真的跑,
    #   正向 = 原產品函式;紅向 = 行程內把 database.get_bianche_csa_data 換成「會回寫原始表」的壞版
    #   (= 1-2 要防的回歸:讀取端偷改 IE 原始資料),跑完同一組產品取數後再量 Σstandard_time。
    def _run_reads_then_measure():
        for _t, _fn, _k, _o, _n in SPECS:
            _fn()
        _c = db.get_conn(); _m = measure(_c); _c.close()
        return _m['ie_std_time_sum']

    _pos12 = _run_reads_then_measure()
    BASE_OBS.append(('1-2', _pos12 == exp.get('ie_std_time_sum'), _pos12))
    ck('3-基準-正向 產品取數三路跑完後 Σstandard_time 仍等於期望(讀取端不寫原始表)',
       _pos12 == exp.get('ie_std_time_sum'), '實得 %s／期望 %s' % (_pos12, exp.get('ie_std_time_sum')))
    _orig_csa = db.get_bianche_csa_data

    def _bad_csa(*a, **k):        # 壞版:取數時順手把一格 IE 原始標時改掉
        _c = db.get_conn()
        _c.execute('UPDATE ie_process SET standard_time = standard_time + ? WHERE id=?', (DELTA, victim['id']))
        _c.commit(); _c.close()
        return _orig_csa(*a, **k)
    db.get_bianche_csa_data = _bad_csa
    _mech12 = None if db.get_bianche_csa_data is not _orig_csa else '破壞沒下成功:get_bianche_csa_data 沒被換掉'
    _red12 = []
    try:
        _rv = _run_reads_then_measure()
        _red12 = [('1-2', _rv == exp.get('ie_std_time_sum'), _rv)]
    except Exception as _e:
        print('  紅向 3-基準 中斷:', repr(_e)[:120])
    finally:
        db.get_bianche_csa_data = _orig_csa
        _c = db.get_conn()
        _c.execute('UPDATE ie_process SET standard_time = ? WHERE id=?', (victim['st'], victim['id']))
        _c.commit(); _c.close()
    _v(RF.judge('3-基準 讀取端回寫原始表(行程內換 get_bianche_csa_data)', '1-2',
                RF.observations([r for r in BASE_OBS if r[0] == '1-2']), _red12, _mech12))
    ck('3-基準 ★讀取端壞掉回寫原始表時,零損失基準 Σstandard_time 與期望不符',
       bool(_red12) and not _red12[0][1], '紅向下 %s／期望 %s' % (_red12 and _red12[0][2], exp.get('ie_std_time_sum')))

    conn = db.get_conn()
    _nmut = conn.execute('UPDATE ie_process SET standard_time = standard_time + ? WHERE id=?',
                         (DELTA, victim['id'])).rowcount
    conn.commit()
    conn.close()
    mut_ex = {}
    try:
        mut = {}
        for tag, fn, keyf, oldk, newk in SPECS:
            b_rows = before.get(tag, {}).get('rows', [])
            try:
                a_rows = fn().get('rows', [])
                mut[tag] = compare(b_rows, a_rows, keyf, oldk, newk)
            except Exception as e:
                mut[tag] = (0, 0, -1, 0, [str(e)[:60]])
                mut_ex[tag] = repr(e)[:120]     # 紅向框架:中斷 = 無效(原寫法 mism=-1 會被當成「抓到」)
                continue
            mut[tag + '__n'] = len(a_rows)
    finally:
        conn = db.get_conn()
        conn.execute('UPDATE ie_process SET standard_time = ? WHERE id=?',
                     (victim['st'], victim['id']))
        conn.commit()
        conn.close()

    _bo = RF.observations(BASE_OBS)
    for tag in [s[0] for s in SPECS]:
        _rr = [] if tag in mut_ex else [('2-%s-3' % tag, mut[tag][2] == 0 and mut[tag][0] > 0,
                                         (mut[tag][2], mut[tag][1], mut.get(tag + '__n')))]
        _vv = RF.judge('3-%s 動一格 IE 原始資料(standard_time +100)' % tag, '2-%s-3' % tag, _bo, _rr,
                       None if (victim is not None and _nmut == 1) else '破壞沒下成功:UPDATE 命中 %s 列' % _nmut)
        if tag in mut_ex:
            _vv.why = '紅向那一輪取數中斷(%s),照框架判無效(原寫法把中斷記成 mism=-1 算「抓到」)' % mut_ex[tag]
        _v(_vv)
    any_caught = False
    for tag in [s[0] for s in SPECS]:
        cells, real, mism, missing, samples = mut[tag]
        caught = mism != 0
        any_caught = any_caught or caught
        ck('3-%s ★動了一格 IE 原始資料後，逐格對帳抓到不符' % tag, caught,
           '不符 %d 格／比對 %d%s' % (mism, cells,
                                      ('　例：%s' % (samples[:1],)) if samples else ''))
    ck('3-any ★★至少一個區段抓得到（否則整支逐格對帳沒有偵測力）', any_caught)

    print('\n【4】突變還原後，基準與逐格對帳都回綠（證明剛才的紅是突變造成的，不是測試壞了）')
    conn = db.get_conn(); back = measure(conn); conn.close()
    ck('4-基準 還原後 Σstandard_time 回到期望值', back['ie_std_time_sum'] == exp['ie_std_time_sum'],
       '%s／期望 %s' % (back['ie_std_time_sum'], exp['ie_std_time_sum']))
    for tag, fn, keyf, oldk, newk in SPECS:
        b_rows = before.get(tag, {}).get('rows', [])
        cells, real, mism, missing, samples = compare(b_rows, fn().get('rows', []),
                                                      keyf, oldk, newk)
        ck('4-%s 還原後不符 0 格' % tag, mism == 0, '不符 %d／比對 %d' % (mism, cells))

    return _summary()


def _summary():
    print('\n' + '=' * 66)
    print('綠 %d／紅 %d' % (len(PASS), len(FAIL)))
    print('紅向框架:' + RF.summary(VERDICTS))
    for f in FAIL:
        print('  紅 -', f)
    print('=' * 66)
    return 1 if (FAIL or not all(v.counted for v in VERDICTS)) else 0


if __name__ == '__main__':
    sys.exit(main())
