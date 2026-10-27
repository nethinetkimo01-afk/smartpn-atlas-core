# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 2 批:紅向線沒量過的兩條,照驗收方式欄逐字自寫量表(不開瀏覽器)。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
  第 17 條 SPEC §5-9-5-3(C-998 驗收三點)
  第 25 條 SPEC §5-9-11(本節整節的驗收三樣)
落檔:`D:\\smartpn-station\\沙盒\\p225\\b02\\p225_b02_probe.json`({'判': {'17': {子項: [判, 實得]}, '25': {...}}, '註': {...}})。
用法:python tools/pending_225_b02_probe.py
"""
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import redrun_b13 as B13               # noqa: E402
import redrun_b15 as B15               # noqa: E402

P, F, X = R.P, R.F, R.X
OUTD = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b02')
ROW3 = 'MP(舊層 · 已被 IE 秒衍生取代)→'


def pf(ok):
    return P if ok else F


# ───────────── 第 17 條 · SPEC §5-9-5-3 ─────────────
def table_rows(sec):
    """節內第一張表的資料列(去掉表頭與分隔列)→ [[格...]]。"""
    rows, seen_sep = [], False
    for ln in sec.split('\n'):
        if not ln.startswith('|'):
            if seen_sep and rows:
                break
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
            seen_sep = True
            continue
        if seen_sep:
            rows.append(cells)
    return rows


def prod_count(lit):
    """HEAD 產品碼(tools\\ 以外的 .html / .js / .py)裡那一段字出現幾處。"""
    r = subprocess.run(['git', 'grep', '-c', '-F', lit, 'HEAD', '--', '*.html', '*.js', '*.py', ':!tools'],
                       cwd=R.ROOT, capture_output=True, encoding='utf-8', errors='replace')
    return sum(int(x.rsplit(':', 1)[1]) for x in r.stdout.split('\n') if x.strip())


def j17():
    """驗收(照抄原文)C-998 三點。
    ① 表上每一列都要有【人眼看:對不對】那一格(最後一格去掉 ★ * 空白後非空)⇒ 空著 = 不合;
    ② 第 3 列(MP(舊層 · 已被 IE 秒衍生取代)→)仍命中;紅向:把【所有 <label> 一律排除】那一版放回去 ⇒ 它必須消失。
       量:今天 HEAD 產品碼裡那一段字幾處、今天掃描基線(C-948 掃描器 · HEAD 樹複本沙盒站四角色全部頁,
       沙盒\\redrun\\b13\\scan_base\\b02_scan_c948.json)裡那一段字幾處;兩邊都 0 ⇒ 樣本不在系統上 ⇒ 母體查不到 ⇒ 跑不了(紅向那一半同);
    ③ 第一行逐字:5-9-4-3-d 那個 598 / 88 頁次 一個字都不改 —— 節內「寫在前面」那一行含
       「`5-9-4-3-d` 那個 **598 / 88 頁次** 的實得」與「一個字都不改」,且 C-910 落檔(DC 版本線 HEAD)合計 命中 598 / 不合 88。"""
    s = R.rd(R.SPEC)
    a, b = R.sec_span(s, r'5-9-5-3 ')
    sec = s[a:b]
    rows = table_rows(sec)
    empty = [r[0][:30] for r in rows if not re.sub(r'[★*\s]', '', r[-1] if r else '')]
    out = [('① 表上每一列都有【人眼看:對不對】那一格(空著 = 不合)',
            (pf(len(rows) >= 1 and not empty), '表 %d 列;最後一格各列 %s;空著的列 %s' % (len(rows), [re.sub(r'[★*]', '', r[-1])[:12] for r in rows], empty or '0')))]
    pc = prod_count(ROW3)
    scan = os.path.join(R.BOX, 'b13', 'scan_base', 'b02_scan_c948.json')
    done = os.path.join(R.BOX, 'b13', 'scan_base', '_redrun_done.json')
    sc = R.rd(scan).count(ROW3) if os.path.exists(scan) else None
    dn = json.load(io.open(done, encoding='utf-8')) if os.path.exists(done) else {}
    c910 = json.loads(B13.dc_show(B13.C910) or '{}')
    hist = sum(1 for h in (c910.get('命中字面') or []) if ROW3 in json.dumps(h, ensure_ascii=False))
    row3_in_tab = [r[0][:40] for r in rows if ROW3 in r[0]]
    if pc == 0 and sc == 0:
        v2 = (X, '母體查不到:那一段字在今天 HEAD 產品碼 %d 處、今天掃描基線(HEAD %s,rc %s)%d 處 ⇒ 樣本不在系統上,【仍命中】與紅向【放回去 ⇒ 必須消失】都量不到;'
                 '(另記:表第 3 列在 %s;C-910 落檔命中字面裡含它 %d 筆 —— 那是 2026-09 的歷史實得,不是今天的系統)' % (pc, dn.get('head'), dn.get('rc'), sc, row3_in_tab, hist))
    else:
        v2 = (X, '樣本在系統上(產品碼 %s 處 / 掃描基線 %s 處),但本量表沒寫【所有 <label> 一律排除】那一版的瀏覽器重掃 ⇒ 跑不了' % (pc, sc))
    out.append(('② 第 3 列仍命中;紅向:把【所有 <label> 一律排除】放回去 ⇒ 它必須消失', v2))
    first = [ln for ln in sec.split('\n')[1:] if ln.strip()][0] if sec else ''
    tot = c910.get('合計') or {}
    ok3 = ('`5-9-4-3-d` 那個 **598 / 88 頁次** 的實得' in first and '一個字都不改' in first
           and tot.get('命中合計') == 598 and tot.get('不合') == 88)
    out.append(('③ 第一行逐字:5-9-4-3-d 那個 598 / 88 頁次 一個字都不改',
                (pf(ok3), '節內第一行 %r;C-910 落檔合計 命中 %s / 不合 %s' % (first[:90], tot.get('命中合計'), tot.get('不合')))))
    return out


# ───────────── 第 25 條 · SPEC §5-9-11 ─────────────
ROWS_OLD = '    rows = [cut.classify(s) for s in lits]\n'
STEP1 = "            rec.update({'堆': 'D_純資料值', '樣板': MARK,"
STEP2 = "            rec.update({'堆': 'D_純資料值', '命中': False,"
STEP3 = '        if self.sent(fixed):\n'


def run_qie(tag, pairs=()):
    m = B15.qie(tag, pairs)
    rc, outp, tail = B15.qie_main(m)
    d = B15.jload(outp) if (os.path.exists(outp) and rc != 'Bad' and not str(rc).startswith('Bad')) else None
    return {'rc': rc, 'out': outp, 'tail': tail, 'd': d, 'changed': m._b15_changed}


def ctl_of(r):
    return [(c['#'][:1], c['過']) for c in ((r['d'] or {}).get('對照組') or [])]


def j25(base, extra, cases):
    """驗收(照抄原文)本節整節三樣:
    ① 逐堆合計 = 母體 216(工具自己 assert,對不上就炸掉):
       基線 = _c956_qie 文字複本(輸入改指沙盒:5140 唯讀複本 / HEAD 樹複本 corpus / 9_歸檔 那一份 C954)當場重跑 ⇒ rc 0、落檔 逐堆合計 = 母體種數 = 216;
       炸掉 = 同一支複本讓分類多算一種(rows 多 1 筆)⇒ 要 raise Bad 而且訊息是【逐堆合計 … ≠ 母體】那一道;
    ② 五個對照組走同一段 classify()(不另寫一份邏輯),全過:基線落檔 對照組 5 個都 過;controls() 原始碼裡五組都叫 cut.classify(、整支 def classify 只有 1 個;
    ③ 紅向:本節每一條切法各配一案,逐案翻紅 —— 切法 = 5-9-11-2 那張表的步一 / 步二 / 步三(三列);
       每案 = 該步【成立 ⇒ 判成】改判錯的堆(步一、步二 D → H_命中;步三 套原判準反過來),同一支重跑 ⇒ 要翻紅
       (對照組過的組數比基線少,且該步對應的那一組不過:步一 ② 資料值、步二 ⑤ 純數字、步三 ① 說明句)。"""
    if str(base['rc']).startswith('Bad'):
        why = ('母體查不到:基線那一趟工具自己的前提斷言就炸了(%s;沙盒庫 = 5140 station.db 唯讀線上複本)⇒ 逐堆 / 對照組 / 紅向三樣都量不到'
               % str(base['rc'])[:120])
        return [('① 逐堆合計 = 母體 216(工具自己 assert,對不上就炸掉)', (X, why)),
                ('② 五個對照組走同一段 classify()、全過', (X, why)),
                ('③ 紅向:本節每一條切法(5-9-11-2 步一 / 二 / 三)各配一案,逐案翻紅', (X, why + ';三案 rc %s' % [str(r['rc'])[:40] for _, r in cases]))]
    d = base['d'] or {}
    ok1a =base['rc'] == 0 and d.get('逐堆合計') == d.get('母體', {}).get('種數') == 216
    ok1b = str(extra['rc']).startswith('Bad') and '逐堆合計' in str(extra['rc']) and extra['changed']
    out = [('① 逐堆合計 = 母體 216(工具自己 assert,對不上就炸掉)',
            (pf(ok1a and ok1b), '基線 rc %s、逐堆 %s、逐堆合計 %s、母體種數 %s;多算一種那一趟 rc %r'
             % (base['rc'], d.get('逐堆'), d.get('逐堆合計'), d.get('母體', {}).get('種數'), str(extra['rc'])[:120])))]
    src = R.rd(os.path.join(B15.TOOLS, '_c956_qie.py'))
    cb = src[src.find('def controls('):src.find('\ndef ', src.find('def controls(') + 1)]
    ncls = cb.count('cut.classify(')
    ndef = len(re.findall(r'^\s*def classify\(', src, re.M))
    cg = ctl_of(base)
    ok2 = len(cg) == 5 and all(v is True for _, v in cg) and ncls == 5 and ndef == 1
    out.append(('② 五個對照組走同一段 classify()、全過',
                (pf(ok2), '基線對照組 %s(落檔自寫 %r);controls() 裡 cut.classify( %d 處;def classify %d 個' % (cg, d.get('對照組過'), ncls, ndef))))
    want = {'步一': '②', '步二': '⑤', '步三': '①'}
    nb = sum(1 for _, v in cg if v)
    res, allok = [], True
    for k, r in cases:
        c = ctl_of(r)
        n = sum(1 for _, v in c if v)
        tgt = dict(c).get(want[k])
        ok = r['changed'] and bool(c) and n < nb and tgt is False
        allok = allok and ok
        res.append('%s:複本改了 %s、rc %s、對照組 %s(過 %d / 基線 %d)、%s 那一組 %s ⇒ %s' % (k, r['changed'], r['rc'], c, n, nb, want[k], tgt, '翻紅' if ok else '★沒翻紅'))
    out.append(('③ 紅向:本節每一條切法(5-9-11-2 步一 / 二 / 三)各配一案,逐案翻紅', (pf(allok and len(cases) == 3), ';'.join(res))))
    return out


def main():
    os.makedirs(OUTD, exist_ok=True)
    J = {'判': {}, '註': {}, 'HEAD': R.head()}
    J['判']['17'] = {k: list(v) for k, v in j17()}
    B15.corpus_cached()      # corpus 那一份要在 stdout 被收起來之前載(工具開頭 sys.stdout.reconfigure,StringIO 沒有)
    base = run_qie('p225b02base')
    extra = run_qie('p225b02extra', [(ROWS_OLD, '    rows = [cut.classify(s) for s in lits] + [cut.classify(lits[0])]   # p225:多算一種\n')])
    cases = [('步一', run_qie('p225b02s1', [(STEP1, STEP1.replace("'D_純資料值'", "'H_命中'"))])),
             ('步二', run_qie('p225b02s2', [(STEP2, STEP2.replace("'D_純資料值'", "'H_命中'"))])),
             ('步三', run_qie('p225b02s3', [(STEP3, STEP3.replace('if self.', 'if not self.'))]))]
    J['判']['25'] = {k: list(v) for k, v in j25(base, extra, cases)}
    # 給第 26~28 條當註:今天重跑那一份落檔(基線)的路徑與幾個數(判定仍照判法用紅向線那支量表讀 9_歸檔 那一份)
    d = base['d'] or {}
    J['註']['今天重跑 C956 落檔'] = base['out']
    J['註']['今天重跑 數字'] = {'逐堆': d.get('逐堆'), '命中字面種數': d.get('命中字面種數'), '命中樣板種數': d.get('命中樣板種數'), '對照組過': d.get('對照組過')}
    p = os.path.join(OUTD, 'p225_b02_probe.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(J, ensure_ascii=False, indent=1, default=str))
    for n in ('17', '25'):
        print('=' * 6, n)
        for k, v in J['判'][n].items():
            print('   [%s] %s :: %s' % (v[0], k[:60], v[1][:400]))
    print('註', json.dumps(J['註'], ensure_ascii=False)[:600])
    print('落檔', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
