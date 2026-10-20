# -*- coding: utf-8 -*-
"""preflight 十六項 + dc_snapshot + 已讀行 的紅向(工單_20261017_制度合併與資料中心整理 第五、六、七、九項、第十五項 8;
工單_20261017_48小時無人看管_預防優先 預防一~五:第 12~16 項)。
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
TR = []


def _tr_line(cmd):
    ts = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')
    return json.dumps({'timestamp': ts, 'message': {'content': [{'type': 'tool_use', 'name': 'Bash', 'input': {'command': cmd}}]}})
PK_SHAS = []
CITE_OK = '- 依 `假引用來源.md` 第 4 行的「未填顯示紅字未填,零顯示灰色零」做。'
ORDER0 = ('# 工單\n\n## 第一項 · 測試\n\n依 `10_SPEC.md` §5-7 做,照判定帳 #1。\n' + CITE_OK + '\n\n'
          '## 第二項 · 只引索引條號\n\n依索引 `1-01` 做。\n')
CHAN0 = ('# 往來測試\n\n## 第一項 · 測試\n\n| 欄 | 內容 |\n|---|---|\n| **模組** | B 線 |\n'
         '| **規格節次** | `10_SPEC.md` §5-7 |\n| **依據 Jim 哪一句** | 2099-12-31「照規格做」 |\n\n做一件事。\n')
M2_SPEC = ('# 假合併規格\n\n## 條號:a1 §一\n\n- **類型**:規則 — 測試\n- **狀態**:狀態待查\n'
           '- **驗收方式**:驗收缺 — 原文沒有驗收標示段,本條屬規則\n- **紅向**:紅向缺\n- **條文逐字**:x\n\n'
           '## 條號:a1 §二\n\n- **類型**:紀錄 — 測試\n- **條文逐字**:y\n\n'
           '## 條號:a1 §三\n\n- **驗收方式**:沒標類型那條的驗收\n- **紅向**:紅向缺(沒標類型那條)\n- **條文逐字**:w\n\n'
           '## 六欄表\n\n| 條號 | 類型 | 條文逐字 | 出處 | 驗收方式 | 紅向 | 狀態 |\n|---|---|---|---|---|---|---|\n'
           '| T-1 | 規則 | z | Jim | 照抄 | 紅向缺 | 未實作 |\n| T-2 | 紀錄 | r | Jim |  |  |  |\n')


def today_s():
    return datetime.date.today().strftime('%Y%m%d')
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
    w(os.path.join(dc, '1_規格', 'M2_編制表', '10_SPEC_合併版_草稿_v3.md'), M2_SPEC)
    w(os.path.join(dc, '1_規格', 'M1_IE', '假引用來源.md'), '# 假引用來源\n\n第三行沒有東西\n第四行:未填顯示紅字未填,零顯示灰色零。\n')
    shutil.copyfile(os.path.join(REAL, '1_規格', '00_索引.md'), os.path.join(dc, '1_規格', '00_索引.md'))
    w(os.path.join(dc, '1_規格', '00_索引_逐節.md'), '# 逐節\n')
    subprocess.run([sys.executable, os.path.join(HERE, 'index_onepage.py'), '--dc', dc], capture_output=True)
    w(os.path.join(dc, '2_指令', '工單_測試.md'), ORDER0)
    w(os.path.join(dc, '2_指令', '00_中樞與執行端往來', '001_中樞_測試_20991231.md'), CHAN0)
    w(os.path.join(dc, '3_過程', '引用補註.md'), '# 引用補註\n\n| 工單 | 行 | 該行開頭 | 引用檔 | 行號 | 說明 |\n|---|---|---|---|---|---|\n')
    w(os.path.join(dc, '3_過程', '閘自檢', today_s() + '.json'), json.dumps({'day': today_s(), 'gates': 3, 'runs': [], 'red': []}))
    # 17 封閉清單:暫存 git repo 兩個 commit(基底 + 清單內那一個),包的 MANIFEST 指清單內那一個
    repo = os.path.join(base, 'pkrepo')
    os.makedirs(repo)
    g = lambda *a: subprocess.run(['git', '-C', repo] + list(a), capture_output=True, encoding='utf-8').stdout.strip()
    g('init', '-q')
    g('config', 'user.email', 't@t')
    g('config', 'user.name', 't')
    for nm in ('base', 'item1', 'extra'):
        w(os.path.join(repo, nm + '.txt'), nm)
        g('add', '.')
        g('commit', '-q', '-m', nm)
    shas = g('log', '--format=%h', '--abbrev=7').split()[::-1]          # base, item1, extra
    w(os.path.join(dc, '5_產出', '更新包', '包清單', '包T.json'),
      json.dumps({'包': 'T', 'repo': repo, 'base_commit': shas[0], 'manifest': '5_產出/更新包/T/MANIFEST.json',
                  'items': [{'#': 1, '項目': '清單內那一項', 'commits': [shas[1]]}]}, ensure_ascii=False))
    w(os.path.join(dc, '5_產出', '更新包', 'T', 'MANIFEST.json'), json.dumps({'target_commit': g('rev-parse', shas[1])}))
    PK_SHAS[:] = shas
    # 18 禁止 heredoc:假的對話紀錄資料夾,一筆不含 heredoc 的 Bash 指令(時間 = 現在)
    tdir = os.path.join(base, 'transcripts')
    os.environ['PREFLIGHT_TRANSCRIPTS'] = tdir
    TR[:] = [os.path.join(tdir, 's.jsonl'), _tr_line('python tools/x.py')]
    w(TR[0], TR[1] + '\n')
    # 3 全位置:假共享資料夾;歷史層 _歷史包 裡放一個作廢_(對照組:歷史層不看,基準要綠)
    share = os.path.join(base, 'share')
    os.environ['ATLAS_SHARE_UPDATE_DIR'] = share
    w(os.path.join(share, '129現場驗收單.md'), '# x\n')
    w(os.path.join(share, '_歷史包', '作廢_舊包', 'a.txt'), 'x\n')
    w(os.path.join(dc, '5_產出', '_歷史', '作廢_舊結果.md'), '# x\n')
    # 19 事實表:兩件中樞裁定(埠、網址)+ 一件待確認(不比對);乾淨層一行寫對的網址(對照組:對的值不紅)
    w(os.path.join(dc, '00_事實表.md'), '# 00_事實表\n\n| # | 事 | 現行值 | 確認狀態 | 出處 | 其他已知版本(髒) |\n|---|---|---|---|---|---|\n'
      '| 2a | 129 的正式入口埠 | `5000` | `中樞裁定` | 假出處 | 無 |\n'
      '| 2b | 129 的正式入口網址 | `http://ME129:5000` | `中樞裁定` | 假出處 | 無 |\n'
      '| 4 | 129 的資料庫位置 |  | `待確認` | 無 | 無 |\n')
    with open(os.path.join(dc, '00_中樞工作法.md'), 'a', encoding='utf-8', newline='\n') as f:
        f.write('\n員工書籤 http://ME129:5000\n')
    # 檢查點:結果檔先寫、狀態檔後寫(狀態檔寫到子項名稱)
    w(os.path.join(dc, '5_產出', '測試子項結果.md'), '# 結果\n')
    w(os.path.join(dc, '3_過程', '檢查點帳.md'), '# 檢查點帳\n\n| # | 完成時間 | 子項 | 結果檔 | Drive 檔 id |\n|---|---|---|---|---|\n'
      '| 1 | t | 測試子項甲 | `5_產出/測試子項結果.md` | 1AbCdEfGhIjKlMnOp |\n')
    tm = time.time() - 3600
    os.utime(os.path.join(dc, '5_產出', '測試子項結果.md'), (tm, tm))
    with open(os.path.join(dc, '00_現在狀態.md'), 'a', encoding='utf-8', newline='\n') as f:
        f.write('\n做完測試子項甲,下一項是測試子項乙,不等誰。\n')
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
        ck('基線:假 DC 十六項全過(母體:五主檔、兩模組、一張工單、一筆判定、今天快照、一筆中樞錯誤、一筆檢查點、'
           '一筆引用、兩條規則條文〔區塊式 + 表格式〕、一處判定引用、今天閘自檢)', bad == [], P.line(res))
        ck('基線母體非空:第 12~15 項都不是「母體空」',
           all('母體空' not in res[k - 1][1] for k in (12, 13, 14, 15)), [res[k - 1][1] for k in (12, 13, 14, 15)])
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
        # 3 全位置(往來 005 第三項指定的紅向:任一位置現行層放 作廢_ → 翻紅,移走轉綠)
        v5 = os.path.join(dc, '5_產出', '作廢_測試結果.md')
        cases.append((3, '②5_產出 現行層放一個「作廢_測試結果.md」(005 第三項指定)', lambda: w(v5, '# x\n'), lambda: os.remove(v5)))
        sv = os.path.join(os.environ['ATLAS_SHARE_UPDATE_DIR'], '_暫停_第99批')
        cases.append((3, '①共享資料夾現行層多一個「_暫停_第99批」資料夾', lambda: os.makedirs(sv), lambda: os.rmdir(sv)))
        sh0 = os.environ['ATLAS_SHARE_UPDATE_DIR']

        def br3s():
            os.environ['ATLAS_SHARE_UPDATE_DIR'] = sh0 + '_連不上'

        def fx3s():
            os.environ['ATLAS_SHARE_UPDATE_DIR'] = sh0
        cases.append((3, '①共享資料夾連不上 → 記「未檢查」,不得當過', br3s, fx3s))
        # 4 模組兩份合併規格
        m2 = os.path.join(dc, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v9.md')

        def br4():
            w(m2, '# 第二份\n')
            tm = time.time() - 86400 * 2
            os.utime(m2, (tm, tm))
        cases.append((4, 'M1 底下多一份「10_SPEC_合併版_草稿_v9.md」', br4, lambda: os.remove(m2)))
        m2b = os.path.join(dc, '1_規格', 'M2_編制表', 'M2_編制表_合併規格.md')

        def br4b():
            w(m2b, '# 收成後的合併規格\n')
            tm = time.time() - 86400 * 2
            os.utime(m2b, (tm, tm))
        cases.append((4, 'M2 收成出「M2_編制表_合併規格.md」卻沒把草稿 v3 改名作廢(兩份)', br4b, lambda: os.remove(m2b)))
        # 5 主檔混進 build 指紋
        st = os.path.join(dc, '00_現在狀態.md')
        s0 = open(st, encoding='utf-8').read()
        cases.append((5, '00_現在狀態.md 混進一行「build=82b1f19d8138」', lambda: w(st, s0 + '\nbuild=82b1f19d8138\n'), lambda: w(st, s0)))
        eb5 = os.path.join(dc, '3_過程', '錯誤帳.md')
        cases.append((5, '3_過程 的帳混進一個 NUL(heredoc 把 \\00 吃成八進位,2026-10-19 實得)',
                      lambda: w(eb5, open(eb5, encoding='utf-8').read() + 'x `DC' + chr(0) + '_y`\n'),
                      lambda: w(eb5, open(eb5, encoding='utf-8').read().replace('x `DC' + chr(0) + '_y`\n', ''))))
        cases.append((5, '00_現在狀態.md 反引號路徑裡混進控制字元(heredoc 把 \\2026 吃成八進位)',
                      lambda: w(st, s0 + '\n見 `5_產出' + chr(0x82) + '61017_預防`\n'), lambda: w(st, s0)))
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
        cases.append((1, '工單第二項只引一個一頁索引裡沒有的條號 `9-99`',
                      lambda: w(o, RF.replace_once(t0, '依索引 `1-01` 做。', '依索引 `9-99` 做。')), lambda: w(o, t0)))
        # 7b 索引條號位移:第 1 節中間插一列,繞過工具直接把一頁版重產成新內容(條號基準沒跟著動)
        ixf = os.path.join(dc, '1_規格', '00_索引.md')
        onef = os.path.join(dc, '1_規格', '00_索引_一頁.md')
        ix0, one0 = open(ixf, encoding='utf-8').read(), open(onef, encoding='utf-8').read()
        sys.path.insert(0, HERE)
        import index_onepage as IO

        def br7b():
            L = ix0.split('\n')
            first = next(i for i, l in enumerate(L) if l.startswith('| M1_IE'))
            L.insert(first, '| M1_IE\\插隊.md | 插在中間 | x | 無 | 有效 |')
            t = '\n'.join(L)
            w(ixf, t)
            w(onef, IO.build(t))
            tm = time.time()
            os.utime(ixf, (tm, tm))

        def fx7b():
            w(ixf, ix0)
            w(onef, one0)
            tm = time.time()
            os.utime(ixf, (tm, tm))
        cases.append((7, '索引第 1 節中間插一列、一頁版跟著重產(條號位移)', br7b, fx7b))
        # 12 檢查點
        rf = os.path.join(dc, '5_產出', '測試子項結果.md')
        rf0 = open(rf, encoding='utf-8').read()

        def old_rf():
            tm = time.time() - 3600
            os.utime(rf, (tm, tm))
        cases.append((12, '檢查點最後一筆的結果檔不見了', lambda: os.remove(rf), lambda: (w(rf, rf0), old_rf())))

        def br12b():
            tm = time.time() + 3600
            os.utime(rf, (tm, tm))
        cases.append((12, '結果檔比 00_現在狀態.md 新(做完沒寫狀態)', br12b, old_rf))
        # 13 引用驗證
        cases.append((13, '引用的行號改成第 40 行(檔只有 4 行)',
                      lambda: w(o, RF.replace_once(t0, '第 4 行的', '第 40 行的')), lambda: w(o, t0)))
        cases.append((13, '引用的片段改成原檔沒有的字',
                      lambda: w(o, RF.replace_once(t0, '零顯示灰色零', '零顯示藍色零')), lambda: w(o, t0)))
        cases.append((13, '工單多一行宣稱「原文寫…」卻沒附行號',
                      lambda: w(o, t0 + '- `假引用來源.md` 原文寫「未填顯示紅字未填」。\n'), lambda: w(o, t0)))
        # 14 條文源頭擋
        ms = os.path.join(dc, '1_規格', 'M2_編制表', '10_SPEC_合併版_草稿_v3.md')

        def keep_old(f):
            tm = time.time() - 86400 * 2
            os.utime(f, (tm, tm))
        cases.append((14, '區塊式規則條文的「紅向」欄留空白',
                      lambda: (w(ms, RF.replace_once(M2_SPEC, '- **紅向**:紅向缺\n- **條文逐字**:x', '- **紅向**:\n- **條文逐字**:x')), keep_old(ms)),
                      lambda: (w(ms, M2_SPEC), keep_old(ms))))
        cases.append((14, '沒標類型的條文「驗收方式」欄留空白(沒標類型當規則查)',
                      lambda: (w(ms, RF.replace_once(M2_SPEC, '- **驗收方式**:沒標類型那條的驗收', '- **驗收方式**:')), keep_old(ms)),
                      lambda: (w(ms, M2_SPEC), keep_old(ms))))
        msn = os.path.join(dc, '1_規格', 'M2_編制表', 'M2_編制表_合併規格.md')
        msv = os.path.join(dc, '1_規格', 'M2_編制表', '10_SPEC_合併版_草稿_v3_已收成合併規格_作廢.md')

        def br14n():
            os.rename(ms, msv)
            w(msn, RF.replace_once(M2_SPEC, '- **紅向**:紅向缺\n- **條文逐字**:x', '- **紅向**:\n- **條文逐字**:x'))
            keep_old(msn)
            keep_old(msv)

        def fx14n():
            os.remove(msn)
            os.rename(msv, ms)
            keep_old(ms)
        cases.append((14, '收成改名成「M2_編制表_合併規格.md」(草稿改名作廢)後,紅向欄留空白也要抓到', br14n, fx14n))
        cases.append((14, '表格式規則條文的「驗收方式」格留空白',
                      lambda: (w(ms, RF.replace_once(M2_SPEC, '| Jim | 照抄 |', '| Jim |  |')), keep_old(ms)),
                      lambda: (w(ms, M2_SPEC), keep_old(ms))))
        # 19 事實表(往來 006 第四項指定:乾淨檔寫一個與事實表不同的埠 → 翻紅;改回去轉綠)
        wf = os.path.join(dc, '00_中樞工作法.md')
        wf0 = open(wf, encoding='utf-8').read()
        cases.append((19, '乾淨檔 00_中樞工作法.md 寫「http://ME129:5001」(與事實表埠 5000 不同,006 指定)',
                      lambda: w(wf, wf0 + '另一處寫 http://ME129:5001\n'), lambda: w(wf, wf0)))
        ff = os.path.join(dc, '00_事實表.md')
        ff0 = open(ff, encoding='utf-8').read()
        cases.append((19, '事實表埠那一列改成 5001(乾淨層原本對的 5000 變成不同)',
                      lambda: w(ff, RF.replace_once(ff0, '| `5000` |', '| `5001` |')), lambda: w(ff, ff0)))
        # 15 判定三欄擋
        cases.append((15, '工單引用判定帳沒有的 #9',
                      lambda: w(o, RF.replace_once(t0, '照判定帳 #1', '照判定帳 #9')), lambda: w(o, t0)))
        cases.append((15, '判定帳多一筆「依據」空白的 #2,工單引用它(第 8 項也同時紅)',
                      lambda: (w(jd, j0 + '| 2 | t | M1_IE | `10_SPEC.md` §5-7 |  | z |\n'), w(o, RF.replace_once(t0, '照判定帳 #1', '照判定帳 #2'))),
                      lambda: (w(jd, j0), w(o, t0)), [8, 15]))
        # 15c 往來 022 第一項第 1 筆:工單寫「中樞裁」當出處、判定帳沒有這一筆
        cases.append((15, '工單多一行「出處「中樞裁 + 2099-12-31 + 依位階」」,判定帳沒有寫這一行',
                      lambda: w(o, t0 + '\n出處「中樞裁 + 2099-12-31 + 依位階」。\n'), lambda: w(o, t0)))
        # 15b 往來指令一項缺三欄之一
        chf = os.path.join(dc, '2_指令', '00_中樞與執行端往來', '001_中樞_測試_20991231.md')
        cases.append((15, '往來指令檔第一項拿掉「依據 Jim 哪一句」那一行(往來協定四:三欄缺一該項無效)',
                      lambda: w(chf, RF.replace_once(CHAN0, '| **依據 Jim 哪一句** | 2099-12-31「照規格做」 |\n', '')), lambda: w(chf, CHAN0)))
        # 17 封閉清單:包的目標改指清單外的 commit
        mf = os.path.join(dc, '5_產出', '更新包', 'T', 'MANIFEST.json')
        mf0 = open(mf, encoding='utf-8').read()
        cases.append((17, '包的目標 commit 改成清單外多一個 commit 的那一版(封閉清單多一項)',
                      lambda: w(mf, json.dumps({'target_commit': PK_SHAS[2]})), lambda: w(mf, mf0)))
        # 18 禁止 heredoc:紀錄裡多一筆用 heredoc 寫檔的指令
        cases.append((18, '對話紀錄多一筆 heredoc 寫檔(python - <<EOF)',
                      lambda: w(TR[0], TR[1] + '\n' + _tr_line("python - <<'EOF'\nopen('a','w').write('x')\nEOF") + '\n'),
                      lambda: w(TR[0], TR[1] + '\n')))
        # 16 閘自檢
        gs = os.path.join(dc, '3_過程', '閘自檢', today_s() + '.json')
        gs0 = open(gs, encoding='utf-8').read()
        cases.append((16, '今天的閘自檢有一道閘沒翻紅',
                      lambda: w(gs, json.dumps({'day': 'x', 'gates': 3, 'runs': [], 'red': ['閘 X:沒翻紅']})), lambda: w(gs, gs0)))

        base_obs = RF.observations([(i + 1, ok, why) for i, (ok, why) in enumerate(res)])
        for case in cases:
            k, name, br, fx = case[:4]
            exp = case[4] if len(case) > 4 else [k]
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
            ck('第 %d 項紅向:%s → 框架判有效、翻紅的恰好是 %s;還原後十六項全過' % (k, name, exp), v.counted and bad1 == exp and bad2 == [],
               '%s / 破壞後不過 %s / 還原後不過 %s / %s' % (v.state, bad1, bad2, P.line(res1)))

        # 第 10 項對照組:否定句與引號內引述不得誤紅
        w(o, t0 + '\n「較新蓋較舊」不構成取代依據。日期較新、有無紅向,都不構成取代依據。\n')
        bad3, res3 = flips(dc, 10)
        w(o, t0)
        ck('第 10 項對照組:「「較新蓋較舊」不構成取代依據」這類否定 / 引述句不誤紅', 10 not in bad3, P.line(res3))
        # 第 15 項對照組(往來 022 第一項第 1 筆):流程用語不誤紅;判定帳寫明「檔名 L行號」後轉綠
        w(o, t0 + '\n要中樞裁 → 寫進待中樞裁。等中樞裁定。**中樞裁:搬。** 工單寫「中樞裁」卻沒進判定帳。依中樞裁示。\n')
        bad4, res4 = flips(dc, 15)
        ck('第 15 項對照組:待/要/等中樞裁、中樞裁定/裁示、「中樞裁:」、引號裡的「中樞裁」不誤紅', 15 not in bad4, P.line(res4))
        n_o = len(t0.split('\n')) + 1
        w(o, t0 + '\n出處「中樞裁 + 2099-12-31 + 依位階」。\n')
        bad5, _ = flips(dc, 15)
        w(jd, j0 + '| 2 | t | M1_IE | `10_SPEC.md` §5-7 | 「照規格做」 | 補登 工單_測試.md 行%d |\n' % n_o)
        bad6, res6 = flips(dc, 15)
        w(jd, j0)
        w(o, t0)
        ck('第 15 項:「中樞裁」當出處先紅,判定帳補一筆寫「工單_測試.md 行%d」後轉綠' % n_o, 15 in bad5 and 15 not in bad6, P.line(res6))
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
        # 往來 022 第一項第 15 筆:主檔變大 30% 以內只記不紅(對照組);變大 50% 必須紅
        nb0 = len(s0.encode('utf-8'))
        w(st, s0 + '\n多一行\n')
        rcs, outs = snap('21000101')
        nbs = len(open(st, encoding='utf-8').read().encode('utf-8'))
        ck('dc_snapshot 對照組:主檔只變大 %d→%d b(%.0f%%,30%% 以內)→ 記進「變大 1」、紅:無、exit 0' % (nb0, nbs, (nbs - nb0) * 100.0 / nb0),
           nbs > nb0 and nbs <= nb0 * 1.3 and rcs == 0 and '變大 1;紅:無' in outs, outs[:200])
        extra = os.path.join(dc, '00_多出來的.md')
        w(extra, 'x\n')
        w(st, s0 + '\n多一行\n' + 'x' * (nbs // 2 + 1) + '\n')
        nb1 = len(open(st, encoding='utf-8').read().encode('utf-8'))
        ck('dc_snapshot 紅向前提:主檔比前一次快照變大 50%% 以上(%d→%d b)' % (nbs, nb1), nb1 >= nbs * 1.5, (nbs, nb1))
        w(os.path.join(dc, '1_規格', 'M1_IE', '新規格檔.md'), 'x\n')
        os.rename(os.path.join(dc, '2_指令', '工單_測試.md'), os.path.join(dc, '2_指令', '工單_改名後.md'))
        rc1, out1 = snap('21000102')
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
        def _ro(func, path, exc):                       # git 物件檔唯讀:拿掉唯讀再刪
            os.chmod(path, 0o666)
            func(path)
        if sys.version_info >= (3, 12):
            shutil.rmtree(base, onexc=_ro)
        else:
            shutil.rmtree(base, onerror=_ro)
    ck('暫存假 DC 用完已刪', not os.path.exists(base), base)
    bad = [r for r in RES if not r[1]]
    print('=' * 60)
    print('preflight 紅向:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
    print('紅向框架:' + RF.summary(VERDICTS))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
