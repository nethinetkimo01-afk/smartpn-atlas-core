# -*- coding: utf-8 -*-
"""preflight 十一項 + dc_snapshot + 已讀行 的紅向(工單_20261017_制度合併與資料中心整理 第五、六、七、九項、第十五項 8)。
全在暫存區造一份假 DC 跑,真 DC 一個檔都不碰。每項:基線全過 → 下破壞 → 必須是「那一項」翻紅 → 還原 → 轉綠。
用法:python tools/test_preflight.py
"""
import datetime
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import preflight as P            # noqa: E402
import check_readline as CR      # noqa: E402
import redframe as RF            # noqa: E402

REAL = r'D:\smartpn-datacenter\DC'
RES = []
VERDICTS = []   # 紅向框架(第十六項第 1 件):每個紅向的有效 / 無效 / 沒紅


def ck(name, ok, got=''):
    RES.append((name, bool(ok)))
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(got)[:300]))


def w(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write(t)


def build(base):
    dc = os.path.join(base, 'DC')
    for f in P.MAIN:
        shutil.copyfile(os.path.join(REAL, f), os.path.join(dc, f) if os.path.isdir(dc) else (os.makedirs(dc) or os.path.join(dc, f)))
    w(os.path.join(dc, '1_規格', 'M1_IE', '10_SPEC.md'), '# 假規格\n')
    w(os.path.join(dc, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v2.md'), '# 假合併規格\n')
    w(os.path.join(dc, '1_規格', 'M2_編制表', '10_SPEC_合併版_草稿_v3.md'), '# 假合併規格\n')
    shutil.copyfile(os.path.join(REAL, '1_規格', '00_索引.md'), os.path.join(dc, '1_規格', '00_索引.md'))
    w(os.path.join(dc, '1_規格', '00_索引_逐節.md'), '# 逐節\n')
    subprocess.run([sys.executable, os.path.join(HERE, 'index_onepage.py'), '--dc', dc], capture_output=True)
    w(os.path.join(dc, '2_指令', '工單_測試.md'), '# 工單\n\n## 第一項 · 測試\n\n依 `10_SPEC.md` §5-7 做。\n')
    today = datetime.date.today().strftime('%Y%m%d')
    w(os.path.join(dc, '3_過程', 'dc_snapshot', today + '_result.json'), json.dumps({'day': today, 'line': 'x', 'red': []}))
    w(os.path.join(dc, '3_過程', '錯誤帳.md'), '# 錯誤帳\n\n## 中樞錯誤\n\n| # | 日期 | 錯了什麼 | 哪一類 | 擋它的閘 |\n|---|---|---|---|---|\n| 1 | d | x | 憑印象 | 先查後答 |\n')
    w(os.path.join(dc, '3_過程', '中樞判定帳.md'),
      '# 帳\n\n| # | 時間 | 模組 | 節次 | 依據 Jim 哪一句 | 判定 |\n|---|---|---|---|---|---|\n| 1 | t | M1_IE | `10_SPEC.md` §5-7 | 「照規格做」 | 顯示規則照 5-7 |\n')
    # 1_規格 所有檔的修改時間壓到索引之前一天,索引最新
    old = time.time() - 86400 * 2
    for root, _, files in os.walk(os.path.join(dc, '1_規格')):
        for f in files:
            os.utime(os.path.join(root, f), (old, old))
    now = time.time()
    os.utime(os.path.join(dc, '1_規格', '00_索引.md'), (now, now))
    return dc


def flips(dc, idx):
    res = P.run(dc)
    bad = [i + 1 for i, (ok, _) in enumerate(res) if not ok]
    return bad, res


def main():
    base = tempfile.mkdtemp(prefix='preflight_red_')
    try:
        dc = build(base)
        bad, res = flips(dc, None)
        ck('基線:假 DC 十一項全過(母體:五主檔、兩模組、一張工單、一筆判定、今天快照、一筆中樞錯誤)', bad == [], P.line(res))
        cases = []

        # 1 工單有一項沒有規格節次
        o = os.path.join(dc, '2_指令', '工單_測試.md')
        t0 = open(o, encoding='utf-8').read()
        cases.append((1, '工單多一項「## 第二項」沒有引用任何規格檔',
                      lambda: w(o, t0 + '\n## 第二項 · 憑空\n\n做一件規格沒寫的事。\n'), lambda: w(o, t0)))
        # 2 規格檔比索引新
        s = os.path.join(dc, '1_規格', 'M1_IE', '10_SPEC.md')

        def br2():
            tm = time.time() + 86400 * 2
            os.utime(s, (tm, tm))

        def fx2():
            tm = time.time() - 86400 * 2
            os.utime(s, (tm, tm))
        cases.append((2, '1_規格 有一檔修改日比 00_索引.md 新', br2, fx2))
        # 3 根目錄放一份同名檔(工單指定的紅向)
        dup = os.path.join(dc, '00_中樞必讀 (1).md')
        cases.append((3, '根目錄放一份同名檔「00_中樞必讀 (1).md」(工單指定)',
                      lambda: shutil.copyfile(os.path.join(dc, '00_中樞必讀.md'), dup), lambda: os.remove(dup)))
        # 4 模組兩份合併規格
        m2 = os.path.join(dc, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v9.md')

        def br4():
            w(m2, '# 第二份\n')
            tm = time.time() - 86400 * 2
            os.utime(m2, (tm, tm))
        cases.append((4, 'M1 底下多一份「10_SPEC_合併版_草稿_v9.md」', br4, lambda: os.remove(m2)))
        # 5 主檔混進 build 指紋
        st = os.path.join(dc, '00_現在狀態.md')
        s0 = open(st, encoding='utf-8').read()
        cases.append((5, '00_現在狀態.md 混進一行「build=82b1f19d8138」', lambda: w(st, s0 + '\nbuild=82b1f19d8138\n'), lambda: w(st, s0)))
        # 6 模組底下新增定案檔
        dn = os.path.join(dc, '1_規格', 'M2_編制表', '定案_20991231_測試.md')

        def br6():
            w(dn, '# 定案\n')
            tm = time.time() - 86400 * 2
            os.utime(dn, (tm, tm))
        cases.append((6, 'M2 底下新增「定案_20991231_測試.md」', br6, lambda: os.remove(dn)))
        # 7 索引改了、一頁版沒重產
        ix = os.path.join(dc, '1_規格', '00_索引.md')
        i0 = open(ix, encoding='utf-8').read()
        # 錨點 = 第一節標題那一行起到第一張表的分隔線(只用分隔線的話全檔有 5 處,框架判無效)
        m7 = re.search(r'^## 一、[^\n]*\n\n\|[^\n]*\n\|---\|---\|---\|---\|---\|\n', i0, re.M)
        sep = m7.group(0) if m7 else '(找不到第一節的表頭)'
        cases.append((7, '00_索引.md 第一節表頭下多一列而一頁版沒重產',
                      lambda: w(ix, RF.replace_once(i0, sep, sep + '| 新規格.md | 新 | x | 無 | 有效 |\n')), lambda: w(ix, i0)))
        # 8 判定帳一筆節次查不到
        jd = os.path.join(dc, '3_過程', '中樞判定帳.md')
        j0 = open(jd, encoding='utf-8').read()
        cases.append((8, '判定帳多一筆「節次」寫一個索引裡沒有的檔',
                      lambda: w(jd, j0 + '| 2 | t | M1_IE | `不存在的規格.md` §1 | 「x」 | y |\n'), lambda: w(jd, j0)))
        # 9 工單拿「較新」當取代理由
        snapf = os.path.join(dc, '3_過程', 'dc_snapshot', datetime.date.today().strftime('%Y%m%d') + '_result.json')
        snap0 = open(snapf, encoding='utf-8').read()
        cases.append((9, '今天的快照結果是紅(根目錄多檔)',
                      lambda: w(snapf, json.dumps({'day': 'x', 'line': 'x', 'red': ['根目錄多檔 [x]']})), lambda: w(snapf, snap0)))
        eb = os.path.join(dc, '3_過程', '錯誤帳.md')
        e0 = open(eb, encoding='utf-8').read()
        cases.append((11, '錯誤帳「中樞錯誤」多一筆「擋它的閘」空白',
                      lambda: w(eb, e0 + '| 2 | d | y | 過度結案 |  |\n'), lambda: w(eb, e0)))
        cases.append((10, '工單多一行「兩份條文以日期較新的為準,取代舊的」',
                      lambda: w(o, t0 + '\n兩份條文以日期較新的為準,取代舊的。\n'), lambda: w(o, t0)))

        base_obs = RF.observations([(i + 1, ok, why) for i, (ok, why) in enumerate(res)])
        for k, name, br, fx in cases:
            mech = None
            try:
                br()
            except RF.RedInvalid as ex:
                mech = str(ex)
            bad1, res1 = flips(dc, k)
            fx()
            bad2, res2 = flips(dc, k)
            v = RF.judge('preflight 第 %d 項:%s' % (k, name), k, base_obs, [(i + 1, ok, why) for i, (ok, why) in enumerate(res1)], mech)
            VERDICTS.append(v); print('  ' + v.line())
            ck('第 %d 項紅向:%s → 框架判有效、只有第 %d 項翻紅;還原後十一項全過' % (k, name, k), v.counted and bad1 == [k] and bad2 == [],
               '%s / 破壞後不過 %s / 還原後不過 %s / %s' % (v.state, bad1, bad2, P.line(res1)))

        # 第 10 項對照組:否定句與引號內引述不得誤紅
        w(o, t0 + '\n「較新蓋較舊」不構成取代依據。日期較新、有無紅向,都不構成取代依據。\n')
        bad3, res3 = flips(dc, 10)
        w(o, t0)
        ck('第 10 項對照組:「「較新蓋較舊」不構成取代依據」這類否定 / 引述句不誤紅', 10 not in bad3, P.line(res3))
        # 第 8 項母體:判定帳 0 筆時照實印「0 筆(母體空)」
        w(jd, j0.split('| 1 |')[0])
        ok8, why8 = P.c8(dc)
        w(jd, j0)
        ck('第 8 項:判定帳 0 筆時第一行照實印「0 筆(母體空)」,不只印「過」', ok8 and '母體空' in why8, why8)

        # dc_snapshot
        sd = os.path.join(base, 'snap')

        def snap(day):
            r = subprocess.run([sys.executable, os.path.join(HERE, 'dc_snapshot.py'), '--dc', dc, '--snapdir', sd, '--today', day],
                               capture_output=True, encoding='utf-8', errors='replace')
            return r.returncode, r.stdout
        snap('20991230')
        rc0, out0 = snap('20991231')
        ck('dc_snapshot 對照組:兩天之間沒動 → 新增 0 / 改名 0 / 變大 0、紅:無、exit 0', rc0 == 0 and '新增 0 / 改名 0 / 變大 0;紅:無' in out0, out0[:200])
        extra = os.path.join(dc, '00_多出來的.md')
        w(extra, 'x\n')
        w(st, s0 + '\n多一行讓主檔變大\n')
        w(os.path.join(dc, '1_規格', 'M1_IE', '新規格檔.md'), 'x\n')
        os.rename(os.path.join(dc, '2_指令', '工單_測試.md'), os.path.join(dc, '2_指令', '工單_改名後.md'))
        rc1, out1 = snap('21000101')
        v = RF.judge('dc_snapshot 紅向', 'snap', RF.observations([('snap', rc0 == 0, (rc0, out0.split('\n')[0]))]),
                     [('snap', rc1 == 0, (rc1, out1.split('\n')[0]))])
        VERDICTS.append(v); print('  ' + v.line())
        ck('dc_snapshot 紅向:框架判有效;根目錄多檔 / 主檔變大 / 1_規格 多檔 三種都標紅、exit 1;改名的工單判「改名」不判「新增」',
           rc1 == 1 and '根目錄多檔' in out1 and '主檔變大' in out1 and '1_規格 多檔' in out1 and '改名 2_指令' in out1 and '改名 1' in out1, out1[:400])
        os.remove(extra)
        w(st, s0)
        os.rename(os.path.join(dc, '2_指令', '工單_改名後.md'), o)

        # 已讀行
        d_must = datetime.date.fromtimestamp(os.path.getmtime(os.path.join(dc, '00_中樞必讀.md'))).isoformat()
        d_idx = datetime.date.fromtimestamp(os.path.getmtime(os.path.join(dc, '1_規格', '00_索引.md'))).isoformat()
        ok_a, _ = CR.check('已讀:中樞必讀 %s / 索引 %s' % (d_must, d_idx), dc)
        ok_b, why_b = CR.check('好的,我來處理這張工單', dc)
        ok_c, why_c = CR.check('已讀:中樞必讀 2000-01-01 / 索引 %s' % d_idx, dc)
        ck('已讀行:格式與兩個日期都對 → 過', ok_a)
        _, why_a = CR.check('已讀:中樞必讀 %s / 索引 %s' % (d_must, d_idx), dc)
        rb = RF.observations([('readline', ok_a, (ok_a, why_a))])
        for nm, okx, whyx in (('已讀行紅向:沒有已讀行', ok_b, why_b), ('已讀行紅向:舊日期', ok_c, why_c)):
            v = RF.judge(nm, 'readline', rb, [('readline', okx, (okx, whyx))])
            VERDICTS.append(v); print('  ' + v.line())
            ck(nm + ' → 框架判有效', v.counted, v.why)
        ck('已讀行紅向:第一行沒有已讀行 → 不過(未查即答)', not ok_b and '未查即答' in why_b, why_b)
        ck('已讀行紅向:印了舊日期(沒讀到最新版)→ 不過', not ok_c and '對不上' in why_c, why_c)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    ck('暫存假 DC 用完已刪', not os.path.exists(base), base)
    bad = [r for r in RES if not r[1]]
    print('=' * 60)
    print('preflight 紅向:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
