# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 8 批(第 106~120 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
吃 `tools\\pending_225_b08_probe.py` 三段落檔(沙盒 `D:\\smartpn-station\\沙盒\\p225\\b08\\b08_<api|ui|pure>.json`)、
C-1262 / C-1299 兩支驗收工具在沙盒重跑的落檔(`_c1262_yanshou_out.json` / `C1299_52_真畫面.json`)、
往來 024 驗收工具 `acc_024_lock.py` 本輪沙盒那一趟(`acc024_summary.json`,51-3 / 51-4 / 51-5 用),
照每條驗收方式欄逐子項判 過 / 不合 / 跑不了,再照判法對應表算四種判定。
自檢紅向(記憶體複本,不動任何檔):
  R1 50-2 ④ headTop 改正值 ⇒ 106 ④ 翻不合;R2 02_OUT 那一則標題改成「要中樞裁」⇒ 106 ② 翻過;
  R3 第 51 部那一筆 .py 檔數改 0 ⇒ 108 ① 翻過;R4 024 g-1 改不過 ⇒ 109 ① 翻不合;
  R5 C-1299 J15 改過 ⇒ 112 ③ 翻過(若基線本來就是不合);R6 C-1320 那一則補上表格與 6 顆代號 ⇒ 113 ② 翻過;
  R7 53-8 形狀命中改 1 ⇒ 117 ① 翻過;R8 agent 新增 API 改 200 ⇒ 118 ② 翻不合;R9 問答框節點改 1 ⇒ 119 ① 翻不合;
  R10 (i) 空密碼登入改 200 ⇒ 120 (i) 翻不合。
用法:python tools/pending_225_b08.py [--show]   不帶 --show 就寫 `第08批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import copy
import io
import json
import re
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DCROOT = r'D:\smartpn-datacenter'
DC = os.path.join(DCROOT, 'DC')
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第08批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b08')
DAY = '2026-10-27'
P, F, X = '過', '不合', '跑不了'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
SELF_AUTH = {108, 118, 119}          # v3 驗收欄是「執行端補 · 執行端自立 · 待中樞追認」的


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:900]


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def load():
    D = {k: jl(os.path.join(BOX, 'b08_%s.json' % k)) for k in ('api', 'ui', 'pure')}
    D['c1262'] = jl(os.path.join(BOX, '_c1262_yanshou_out.json'))
    D['c1299'] = jl(os.path.join(BOX, 'C1299_52_真畫面.json'))
    D['acc024'] = jl(os.path.join(BOX, 'acc024_summary.json'))
    D['ui2'] = jl(os.path.join(BOX, 'b08_ui2.json'))
    return D


def judge(D):
    A, U, Q = D['api'], D['ui'], D['pure']
    o = {}
    # ── 106 · 50-2 ──
    q = Q['106 · 50-2']
    sh = q['① 兩段 sha']
    o2 = q['② 02_OUT 那一則']
    ent = [(k, e) for k, v in o2.items() if v for e in v['有【黏在頁籤列下方】的行(含所在那一則標題)']]
    ok2 = any('要中樞裁' in (e['所在那一則的標題'] or '') for _, e in ent)
    c62 = D['c1262']['rows']
    r502 = [x for x in c62 if x['sec'] == '50-2']
    ee = D['ui2']['50-2 ④ / 50-3 ie-edit model 4 cutting 1600×1000']
    e0, e1 = ee['捲前'], ee['捲到底(C-1262 to_bottom 同一段)']
    cut_before = next((t for t in e0['逐張表'] if t['data_zone'] == '裁斷機'), None)
    cut_after = next((t for t in e1['逐張表'] if t['data_zone'] == '裁斷機'), None)
    o[106] = [('① .ztwrap 與 .zt thead th 兩段刀前刀後 sha256 逐值相同', P if q['① 判'] else F,
               J('產品 git C-1262 513737e 刀前 / 刀後', sh['刀前'], sh['刀後'], '另記今天 HEAD', sh['今天 HEAD(另記)'])),
              ('② 02_OUT 那一則【要中樞裁 · 第九則〇【黏在頁籤列下方】vs 49-11】在檔', P if ok2 else F,
               J('有【黏在頁籤列下方】的那一則', ent, '那一刀時點 02_OUT 全檔【要中樞裁】字樣數',
                 o2['DC git 2a4f17e8:02_OUT.md']['全檔【要中樞裁】字樣數'])),
              ('③ 49-11 原文一個字不刪', P if q['③ 49-11'].get('刀前有、今天少了的行數') == 0 else F, J(q['③ 49-11'])),
              ('④ 刀後重量:捲到底時裁斷機欄頭 headTop 仍是負值', P if (cut_after and e1['doc']['scrollY'] > 0 and cut_after['欄頭top'] < 0) else F,
               J('補量:捲前 / 捲到底 scrollY', [e0['doc']['scrollY'], e1['doc']['scrollY']], '裁斷機那張表(data-zone=裁斷機)欄頭 top 捲前 / 捲到底',
                 [cut_before and cut_before['欄頭top'], cut_after and cut_after['欄頭top']],
                 '另記:C-1262 工具原樣量的是 DOM 第一張 table.zt,捲到底後那一張是浮動欄頭(zone', e1['逐張表'][0]['zone'], 'data-zone', e1['逐張表'][0]['data_zone'],
                 ')⇒ 它量到', D['c1262'].get('d502'), '不是裁斷機那一張;工具列', [(x['item'], x['ok']) for x in r502]))]
    # ── 107 · 50-3 ──
    r503 = [x for x in c62 if x['sec'] == '50-3']

    def it(pfx):
        xs = [x for x in r503 if x['item'].startswith(pfx)]
        return (P if xs and all(x['ok'] for x in xs) else F), J([(x['item'], x['got']) for x in xs])
    d503 = D['c1262'].get('d503') or {}
    bd = d503.get('badge') or []
    nob = '徽章節點 %d(補量 .pbadge 全頁 %d;產品碼 ie_model_edit.html 已無 pbadge —— C-1448 2026-10-13 依 BT-38 移除);同一趟組頭 %s' % (
        len(bd), e0['pbadge節點'], J(e0['組頭字']))
    frz = {c['txt']: c['span'] for c in ((d503.get('frz') or {}).get('cols') or [])}
    ok4 = (frz.get('序號') is not None and frz.get('序號') < 1 and frz.get('部件') is not None and frz.get('部件') < 1
           and (d503.get('colspan') or {}).get('bad') == 0)
    o[107] = [('① 印线/画线 徽章被蓋 0 px', F if not bd else it('①')[0], nob + ' ' + it('①')[1]),
              ('② elementFromPoint 打徽章中心命中自己', F if not bd else it('②')[0], nob + ' ' + it('②')[1]),
              ('③ 選別度:其餘組逐組仍 0 px', F if not bd else it('③')[0], '徽章 0 個 ⇒ 母體 0,不算過;' + it('③')[1]),
              ('④ colspan 契約不動 + 47-12 那兩欄(序號、部件)仍固定', P if ok4 else F,
               J('凍結欄散度', frz, 'colspan', d503.get('colspan'), '另記:C-1262 工具 ④-a 要「第 3 欄 > 100 px」,今天第 3 欄「材料」也凍結(散度 0.5)⇒ 工具列', it('④')[1][:300])),
              ('⑤ 陰性對照:徽章改回 static ⇒ ① 翻回不過', F if not bd else it('⑤')[0], '徽章 0 個 ⇒ 沒有東西可以改回 static;' + it('⑤')[1])]
    # ── 108 · 第51部(驗收欄自立)──
    q = Q['108 · 第51部']
    d2, s83 = q['② 10_SPEC 那一刀 diff'], q['② 8-3']
    o[108] = [('① 本刀產品碼 0 位元(那一筆變動檔裡沒有 .py .js .html)',
               P if q['① 判(照驗收欄括號字面:變動檔裡沒有 .py .js .html)'] else F,
               J('DC git', q['DC git 第 51 部第一次出現'][:60], q['① 那一筆變動檔']['檔數'], '.py/.js/.html',
                 q['① 那一筆變動檔']['.py/.js/.html 檔數'], '全在', sorted(set(x.split('/')[0] + '/' + x.split('/')[1][:12] for x in q['① 那一筆變動檔']['那幾支(前 12)'])),
                 '另記:產品 git 10-05 當天 commit', q['① 另記:產品 git 2026-10-05 當天的 commit'])),
              ('② 別節的字一個沒刪;8-3 fence 內逐字不變、只在 fence 外多一段',
               P if (d2['刪掉的行數'] == 0 and s83['fence 內逐字相同'] and s83['fence 外多出的行數'] > 0) else F, J(d2, s83))]
    # ── 109~111 · 51-3 / 51-4 / 51-5(往來 024 驗收工具本輪沙盒那一趟)──
    ck = {c['id']: c for c in D['acc024']['checks'] if c.get('phase') == '正向'}

    def a(i):
        c = ck.get(i)
        return (P if c and c['ok'] else F), J(i, c['got'] if c else '沒有這一項')
    o[109] = [('① 同一行先核准一筆 → 再送一筆 → manager 按核准 ⇒ 提示逐字出現',) + a('g-1')]
    o[110] = [('①② 按【是】⇒ 舊版不再是鎖定版、這一筆成為鎖定版',) + a('g-是'),
              ('③ 審核記錄同一筆看得到 誰 / 何時 / 原版本 → 新版本 四項齊',) + a('4')]
    g5 = [a('5-預設原因'), a('g-否'), a('5-看得到原因')]
    o[111] = [('① 這一筆狀態 = 駁回', a('g-否')[0], a('g-否')[1]),
              ('② 駁回原因預設逐字是本條那一句、manager 改得動', P if all(x[0] == P for x in g5) else F, ' / '.join(x[1] for x in g5)),
              ('③ 原鎖定版逐格不動(刀前刀後比:通過帳那幾列)', a('g-否')[0], a('g-否')[1])]
    # ── 112 · 52-2(C-1299 真畫面量表沙盒重跑)──
    jr = D['c1299']['判準']

    def jj(pfx):
        xs = [x for x in jr if x['no'].startswith(pfx)]
        return xs
    j07, j08, j10, j11, j15 = jj('J07'), jj('J08'), jj('J10'), jj('J11'), jj('J15')
    sm = lambda xs: J([(x['no'], x['過'], x['實得']) for x in xs])
    th2 = D['ui2']['52-2 ie-list th 分看得到 / 隱藏']
    o[112] = [('① 真的生出縱向捲軸(四角色)', P if j07 and all(x['過'] for x in j07) else F, sm(j07)),
              ('②④ 捲到最底 thead 每一顆在容器內、不合 0;捲前捲後 scrollTop 不同', P if (th2 and all(v['捲到底']['看得到又不合'] == 0 and v['捲到底']['看得到的'] > 0
                                                                              and v['捲到底']['scrollTop'] > v['捲前']['scrollTop'] for v in th2.values())) else F,
               J('補量(看得到的 th / 看得到又不合 / 隱藏的 / scrollTop 前→後)',
                 {r: (v['捲到底']['看得到的'], v['捲到底']['看得到又不合'], v['捲到底']['隱藏的'], [v['捲前']['scrollTop'], v['捲到底']['scrollTop']]) for r, v in th2.items()},
                 '另記:C-1299 工具 J08 把 display:none 的 22 顆頁簽欄(rect 0)也算進去 ⇒', [(x['no'], x['過'], x['實得']['欄頭']) for x in j08])),
              ('③ 頁首與那一列鈕整顆在視窗內且按得動;按重新載入畫面有變;viewer 的產能導出看不到點不到',
               P if (j10 and all(x['過'] for x in j10) and j15 and all(x['過'] for x in j15)) else F, sm(j10 + j15)),
              ('⑤ 陰性對照:thead th 壓回 static ⇒ ② 翻紅', P if j11 and all(x['過'] for x in j11) else F, sm(j11))]
    # ── 113 · 52-4 ──
    q = Q['113 · 52-4']
    b1 = q['① C-1303 備份']
    diffs = {k: v for k, v in b1.get('還原 vs 刪前 不同的表', {}).items() if k != 'sqlite_sequence'}
    ok1 = b1['存在'] and b1.get('sha 相同') and b1.get('還原 integrity_check') == 'ok' and not diffs
    c13, c20 = q['② C-1303 02_OUT'], q['C-1320 那一刀']
    ok2a = c13['那一則在'] and c13['刪掉的 12 顆名字逐顆在那一則裡'] == 12 and c13['有變的表逐張「| 表 | 前 | 後 |」在那一則裡'] == c13['有變的表數']
    ok2b = c20['02_OUT 那一則在'] and c20['那一則裡有逐表列數表格(| 表 | 字樣)'] and c20['被刪 6 顆的 Model 代號在那一則裡的顆數'] == 6
    pop = q['③ 母體(快照裡 created_at < 2026-08-07 或 created_by = jim 的 Model)']
    o[113] = [('① 刪之前備份檔存在、sha256 落檔;還原回去逐表列數與刪前相同', P if ok1 else F,
               J('C-1303 快照', b1['快照'], 'sha 相同', b1.get('sha 相同'), 'integrity', b1.get('還原 integrity_check'),
                 '表數(今天還原 / 落檔)', b1.get('還原後表數 / 落檔刪前表數'), '不同的表(sqlite_sequence 是量表排除的系統表)', b1.get('還原 vs 刪前 不同的表'),
                 '另記 C-1320 bk 夾在', c20['bk_c1320 夾'])),
              ('② 刪前 / 刪後逐表列數 + 被刪型體清單寫進 02_OUT', P if (ok2a and ok2b) else F,
               J('C-1303(a28f36b4)', c13, 'C-1320(ea5c50c6)', {k: c20[k] for k in ('那一則字數', '那一則裡有逐表列數表格(| 表 | 字樣)', '那一則裡有「刪前」「刪後」字樣', '被刪 6 顆的 Model 代號在那一則裡的顆數')})),
              ('③ 反面:Jim 的、8/7 之前就存在的型體列數不變', X if pop['母體數'] == 0 else (P if q['③ C-1303 落檔:留下那幾顆有變的'] == {} else F),
               J('母體(C-1303 刪前快照)', pop, '落檔「留下那幾顆有變的」', q['③ C-1303 落檔:留下那幾顆有變的'])),
              ('④ 分不出來的不刪、列進 02_OUT 並寫出個數', P if (q['④ C-1303 分不出來的']['那一則寫出個數'] and q['④ C-1303 分不出來的']['逐顆名字在那一則裡'] == q['④ C-1303 分不出來的']['留下不刪的個數(落檔)']) else F,
               J(q['④ C-1303 分不出來的']))]
    # ── 114 · 53-2 ──
    q = Q['114 · 53-2']
    fs = {k: v for k, v in q.items() if k.startswith('第')}
    bad_shape = [k for k, v in fs.items() if not (v['程式檔數'] >= 1 and v['驗收範圍.md 份數'] == 1)]
    bad_txt = [k for k, v in fs.items() if v.get('表上那一列') and v.get('difflib 逐行不同的行數') != 0]
    no_row = [k for k, v in fs.items() if not v.get('表上那一列')]
    o[114] = [('① 第N批_<日期> 夾存在,程式 ≥1 檔 + 驗收範圍.md 恰 1 份', P if (fs and not bad_shape) else F,
               J('夾數', len(fs), '不合', bad_shape, '逐夾(程式檔數, 份數)', {k: (v['程式檔數'], v['驗收範圍.md 份數']) for k, v in fs.items()})),
              ('② 驗收範圍.md 與分批驗收表該批那一列【範圍】【Jim 怎麼驗】difflib 逐行不同 = 0', F if bad_txt else (X if no_row else P),
               J('不同的夾', {k: (fs[k]['difflib 逐行不同的行數'], fs[k]['不同的(前 4)'][:2]) for k in bad_txt}, '表上沒有那一列的夾', no_row,
                 '相同的夾', [k for k, v in fs.items() if v.get('difflib 逐行不同的行數') == 0]))]
    # ── 115 · 53-6 ──
    q = Q['115 · 53-6 另記']
    why = '驗收欄寫「排兩包現場演練」—— 現場按更新鍵 = 要在真 5140(或 129)上動作(031 抽驗判法第 3 條第 1、2 種);另記:' + J(q)
    o[115] = [('① 第一次按 ⇒ 目前版本 = 第 N 批', X, why), ('② 第二次按 ⇒ 才變第 N+1 批', X, why),
              ('③ auto_backup 份數兩包各 +1', X, why)]
    # ── 116 · 53-7 ──
    q = Q['116 · 53-7']
    o[116] = [('① 本部對 129 0 位元:deploy_129 刀前刀後 sha 逐值相同', P if q['① 判'] else F, J(q['① deploy_129'])),
              ('② 驗收 = 中樞在 Jim 驗完 1~9 批之後那一則裡這一條點名得到', X,
               J('那一則指不到:往來中樞工單點名 53-7 的', q['② 往來中樞工單點名 53-7 的'], '分批驗收表 1~9 批狀態含 Jim 驗過的只有',
                 q['② 另記:分批驗收表 1~9 批狀態欄含「Jim 驗過」的批'], '另記 129取包修正單', q['② 另記:129取包修正單']))]
    # ── 117 · 53-8 ──
    q = Q['117 · 53-8']
    hit = sum((v or {}).get('形狀命中', 0) for k, v in q.items() if isinstance(v, dict))
    o[117] = [('① 02_OUT 與 00_看板 那一行以【第】起、【批可驗,按更新鍵,驗這幾步:】逐字在內 ⇒ 命中 ≥1', P if hit >= 1 else F,
               J('命中合計', hit, q))]
    # ── 118 · agent §一(驗收欄自立)──
    a1 = A['118 · agent §一']
    pg = a1['① 頁面']
    no_in = [p for p, v in pg.items() if v['agent']['HTTP'] != 200 or v['agent']['轉去登入頁']]
    same = all(v['agent']['HTTP'] == v['viewer']['HTTP'] for v in pg.values())
    wr = a1['② 寫入 API(agent)']
    wbad = [k for k, v in wr.items() if v['HTTP'] not in (401, 403, 410)]
    ua = U['自寫 ui']['agent']
    btn = {p: (v.get('寫入類鈕'), v.get('可鍵入格'), [x for x in v.get('id鈕', []) if x[2]]) for p, v in ua.items() if v.get('HTTP') == 200}
    btn_bad = {p: b for p, b in btn.items() if b[0] or b[2]}
    ql = a1['③ 查詢記錄']
    um = U['自寫 ui']['manager'].get('/agent-log', {})
    hv = a1['④ /api/ie/review/history(來源)']
    hu = D['ui2']['agent §一 第 4 條 審核記錄來源欄(畫面)']
    hist_ui = hu.get('agent') or {}
    hist_ok = bool(hist_ui.get('有來源欄的表')) and all(t['列數'] > 0 and t['來源與誰不同的列'] == 0 for t in hist_ui['有來源欄的表'])
    src_ok = hv['manager']['列數'] > 0 and all(s == rv for s, rv, sb in hv['manager']['逐列 (source, reviewer / submitted_by)'])
    ns = [v for k, v in a1.items() if k.startswith('⑤')][0]
    o[118] = [('① agent 登入所有頁面進得去', P if not no_in else F,
               J('進不去的頁(HTTP)', {p: pg[p]['agent']['HTTP'] for p in no_in}, '母體頁數', len(pg), 'agent 與 viewer 每頁 HTTP 都相同', same)),
              ('② 全部改不動(新增 / 修改 / 刪除 / 送審 / 核准 / 鎖定 / 反審核 / 匯入 打 API 都被擋)', P if (not wbad and not a1['② 打完前後逐表列數不同的表']) else F,
               J({k: (v['HTTP'], v['error']) for k, v in wr.items()}, '前後列數不同的表', a1['② 打完前後逐表列數不同的表'],
                 '對照組', a1['② 對照組 admin 新增機器名稱'], a1.get('② 對照組 manager 核准同一筆'))),
              ('③ 畫面上送審 / 核准 / 儲存鈕節點數 0', P if (btn and not btn_bad) else F, J('看得到的寫入類鈕(逐頁)', btn)),
              ('④ 查詢記錄頁 manager 看得到(admin 也看得到)', P if (ql['manager']['/api/agent/query_log'] == 200 and ql['manager']['/agent-log'] == 200 and
                                                         ql['admin']['/api/agent/query_log'] == 200 and ql['admin']['/agent-log'] == 200 and um.get('HTTP') == 200) else F,
               J({k: v for k, v in ql.items()}, 'manager 真畫面 /agent-log', {k: um.get(k) for k in ('HTTP', '網址', '表')})),
              ('⑤ 第 4 條:審核記錄顯示「來源」欄,人做的寫帳號名', P if (src_ok and hist_ok) else F,
               J('API(manager)', hv['manager'], '畫面(agent 開 /ie/reviews 審核記錄頁籤;沙盒庫 editor 送審 2 筆、manager 核准 1 駁回 1)',
                 hist_ui.get('有來源欄的表'), '沙盒庫', hu.get('ie_review'))),
              ('⑥ 第 6 條:agent 帳號存在時系統對外連線數 = 0', P if not ns['遠端不是本機的'] else F, J(ns))]
    # ── 119 · agent §二(驗收欄自立)──
    q = Q['119 · agent §二']
    qa = {r: {p: (v.get('問答框') or {}) for p, v in U['自寫 ui'][r].items() if v.get('問答框') is not None} for r in U['自寫 ui']}
    qa_bad = {r: {p: v for p, v in d.items() if v.get('問答框節點', 0) > 0} for r, d in qa.items()}
    qa_bad = {r: d for r, d in qa_bad.items() if d}
    o[119] = [('① IE 與編制表畫面上問答框節點數 0', P if (qa and not qa_bad) else F,
               J('逐角色逐頁(候選節點 / 問答框節點)', {r: {p: (v.get('候選節點'), v.get('問答框節點')) for p, v in d.items()} for r, d in qa.items()},
                 '檔案字面', q['IE / 編制表頁檔案字面'])),
              ('② 系統沒有送問答 API 的入口(對外呼叫 0、問答路由 0)',
               P if (not q['路由名含 qa / ask / chat / question / llm / ai 的'] and
                     all(re.search(r'http://(0\.0\.0\.0|%s)', x) for x in q['flask_backend 非註解行有外部網址 / AI SDK 字樣的'])) else F,
               J('非註解行網址(全是啟動時印出本機綁定位址 0.0.0.0 / 本機名稱)', q['flask_backend 非註解行有外部網址 / AI SDK 字樣的'], '問答路由', q['路由名含 qa / ask / chat / question / llm / ai 的'],
                 '另記 agent 路由(本機現算,不接 API)', q['路由名含 agent 的(另記)']))]
    # ── 120 · 帳號管理 §一(驗收節 (a)~(i))──
    a2 = A['120 · 帳號管理']
    U2 = U['自寫 ui']

    def btns(r):
        return (U2.get(r, {}).get('/admin/users') or {}).get('新增鈕字')
    o[120] = [('(a) admin 看得到建 manager、看不到建 editor / viewer;建一個 manager 成功',
               P if (a2['(a) admin can_create'] == ['manager', 'agent'] and a2['(a) admin 建 manager']['ok'] and
                     a2['(a) admin 直打建 data_entry']['HTTP'] == 403 and a2['(a) admin 直打建 read_only']['HTTP'] == 403 and
                     btns('admin') and not any(('編輯' in b or '唯讀' in b) for b in btns('admin'))) else F,
               J('can_create', a2['(a) admin can_create'], '畫面新增鈕', btns('admin'), a2['(a) admin 建 manager'],
                 a2['(a) admin 直打建 data_entry'], a2['(a) admin 直打建 read_only'])),
              ('(b) manager 建 editor、viewer 成功;沒有建 manager 的入口,直打 API 403',
               P if (a2['(b) manager 建 data_entry']['ok'] and a2['(b) manager 建 read_only']['ok'] and
                     a2['(b) manager 直打建 manager']['HTTP'] == 403 and 'manager' not in (a2['(b) manager can_create'] or []) and
                     btns('manager') is not None and not any('主管' in b or 'manager' in b.lower() for b in btns('manager'))) else F,
               J('can_create', a2['(b) manager can_create'], '畫面新增鈕', btns('manager'), a2['(b) manager 建 data_entry'],
                 a2['(b) manager 建 read_only'], a2['(b) manager 直打建 manager'])),
              ('(c) editor、viewer 完全沒有帳號管理入口,直打 API 403',
               P if all(a2['(c) %s 直打' % k]['GET /api/users'] == 403 and a2['(c) %s 直打' % k]['POST /api/users'] == 403 and
                        all((v.get('看得到的帳號管理入口') or 0) == 0 for v in U2.get(k, {}).values()) for k in ('editor', 'viewer')) else F,
               J({k: a2['(c) %s 直打' % k] for k in ('editor', 'viewer')}, '畫面上看得到的帳號管理入口(逐頁)',
                 {k: {p: v.get('看得到的帳號管理入口') for p, v in U2.get(k, {}).items()} for k in ('editor', 'viewer')})),
              ('(d) agent 只有 admin 建得出來、用得了;manager 直打 API 403',
               P if (a2['(d) admin 建 agent']['ok'] and a2['(d) manager 直打建 agent']['HTTP'] == 403 and
                     a2['(d) /api/agent/query 逐角色'] == {'admin': 200, 'manager': 403, 'editor': 403, 'viewer': 403, 'agent': 403}) else F,
               J(a2['(d) admin 建 agent'], a2['(d) manager 直打建 agent'], a2['(d) /api/agent/query 逐角色'])),
              ('(e) 停用一個 editor → 登不進去;先前送審、編輯的記錄照原樣還在',
               P if (a2['(e)'].get('停用前登入') == 200 and a2['(e)'].get('停用後登入') == 401 and
                     all(v[0] == v[1] for v in a2['(e)'].get('記錄筆數 停用前 / 停用後', {}).values()) and
                     a2['(e)'].get('記錄筆數 停用前 / 停用後', {}).get('ie_review.submitted_by', [0])[0] > 0) else F, J(a2['(e)'])),
              ('(f) 新帳號首次登入被強制改密碼;admin / manager 畫面上任何地方都看不到別人的密碼',
               P if (a2['(f) 新帳號首次登入']['must_change_password'] and a2['(f) 新帳號首次登入']['接著打 /api/ie_model_list'] == 403 and
                     all(not v['回應裡出現本趟密碼字串'] and v['含 password / hash 字樣的鍵'] == ['must_change_password'] for v in a2['(f) /api/users 回應'].values()) and
                     all(not (U2.get(r, {}).get('/admin/users') or {}).get('body 含本趟密碼', True) for r in ('admin', 'manager'))) else F,
               J(a2['(f) 新帳號首次登入'], {k: (v['含 password / hash 字樣的鍵'], v['回應裡出現本趟密碼字串']) for k, v in a2['(f) /api/users 回應'].items()},
                 '畫面 body 含本趟密碼', {r: (U2.get(r, {}).get('/admin/users') or {}).get('body 含本趟密碼') for r in ('admin', 'manager')})),
              ('(g) 帳號操作記錄查得到:誰建了誰、誰停用了誰、誰重設了誰的密碼',
               P if all({'create', 'disable', 'reset_password'} <= set(x['action'] for x in a2['(g) /api/account_log'][k]['本趟的(前 8)'])
                        for k in ('admin', 'manager')) else F,
               J({k: [(x['action'], x['actor'], x['target']) for x in v['本趟的(前 8)']] for k, v in a2['(g) /api/account_log'].items()})),
              ('(h) 上線清理後庫裡只有 Jim 的 admin 一個帳號,四個測試帳號全部登不進去', X,
               J('「上線清理後」那顆庫 = 129 上線那一刻(不碰 129);另記 5140 唯讀現撈依角色帳號數', a2['(h) 另記:5140 唯讀現撈帳號數(依角色)'])),
              ('(i) tongcai / dianno / dacu 已刪;只給帳號名一律登不進去;全系統沒有免密碼登入路徑',
               P if (all(v['沙盒庫裡筆數'] == 0 and v['帳號名 + 空密碼 登入'] == 401 and v['只給帳號名 登入'] == 401 for v in a2['(i)'].values()) and
                     all(v == 0 for v in a2['(i) 5140 唯讀現撈三個帳號筆數'].values()) and
                     'if not _check_pw(password' in (Q['120 · (i) 程式碼']['verify_login 原文'] or '')) else F,
               J(a2['(i)'], '5140 唯讀', a2['(i) 5140 唯讀現撈三個帳號筆數'], '產品碼出現處(全是單位名稱 / 註解)',
                 {k: Q['120 · (i) 程式碼'][k]['產品碼出現處數'] for k in ('tongcai', 'dianno', 'dacu')}))]
    return o


def verdict(n, subs):
    if any(s[1] == F for s in subs):
        return '未實作'
    if any(s[1] == X for s in subs):
        return '規格缺'
    return '已實作'


def selfcheck(D):
    base = judge(D)
    res = []

    def flip(tag, mut, n, idx, want):
        d2 = copy.deepcopy(D)
        mut(d2)
        got = judge(d2)[n][idx][1]
        res.append((tag, n, base[n][idx][1], got, got == want))

    def r1(d):
        for t in d['ui2']['50-2 ④ / 50-3 ie-edit model 4 cutting 1600×1000']['捲到底(C-1262 to_bottom 同一段)']['逐張表']:
            if t['data_zone'] == '裁斷機':
                t['欄頭top'] = 110.5
    flip('R1 50-2 ④ 裁斷機欄頭 headTop 改正值', r1, 106, 3, F)

    def r1b(d):
        d['ui2']['52-2 ie-list th 分看得到 / 隱藏']['viewer']['捲到底']['看得到又不合'] = 1
    flip('R1b 52-2 看得到的 th 不合 1 顆', r1b, 112, 1, F)

    def r2(d):
        e = d['pure']['106 · 50-2']['② 02_OUT 那一則']['DC git 2a4f17e8:02_OUT.md']['有【黏在頁籤列下方】的行(含所在那一則標題)']
        e[0]['所在那一則的標題'] = '## 2026-10-03 19:0x · 要中樞裁'
    flip('R2 那一則標題改成要中樞裁', r2, 106, 1, P)
    flip('R3 第51部那一筆 .py 檔數 0', lambda d: d['pure']['108 · 第51部'].update(
        {'① 判(照驗收欄括號字面:變動檔裡沒有 .py .js .html)': True}), 108, 0, P)

    def r4(d):
        for c in d['acc024']['checks']:
            if c['id'] == 'g-1':
                c['ok'] = False
    flip('R4 024 g-1 不過', r4, 109, 0, F)

    def r5(d):
        for x in d['c1299']['判準']:
            if x['no'].startswith('J15') or x['no'].startswith('J10'):
                x['過'] = True
    flip('R5 C-1299 J10 / J15 改過', r5, 112, 2, P)

    def r6(d):
        c = d['pure']['113 · 52-4']['C-1320 那一刀']
        c['那一則裡有逐表列數表格(| 表 | 字樣)'] = True
        c['被刪 6 顆的 Model 代號在那一則裡的顆數'] = 6
    flip('R6 C-1320 那一則補表格與代號', r6, 113, 1, P)

    def r7(d):
        d['pure']['117 · 53-8']['2_指令\\02_OUT.md']['形狀命中'] = 1
    flip('R7 53-8 命中 1', r7, 117, 0, P)

    def r8(d):
        d['api']['118 · agent §一']['② 寫入 API(agent)']['新增']['HTTP'] = 200
    flip('R8 agent 新增 200', r8, 118, 1, F)

    def r9(d):
        d['ui']['自寫 ui']['editor']['/ie-list']['問答框']['問答框節點'] = 1
    flip('R9 問答框節點 1', r9, 119, 0, F)

    def r10(d):
        d['api']['120 · 帳號管理']['(i)']['dacu']['帳號名 + 空密碼 登入'] = 200
    flip('R10 dacu 空密碼 200', r10, 120, 8, F)
    return res


def main():
    D = load()
    o = judge(D)
    sc = selfcheck(D)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ 第 %d 條:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    rows = []
    tally = {}
    for it in LIST['items']:
        n = it['n']
        v = verdict(n, o[n])
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in o[n]},
                     '量表落檔': '沙盒 p225\\b08\\b08_<api|ui|pure>.json(tools\\pending_225_b08_probe.py);'
                                 'C-1262 / C-1299 沙盒重跑 p225\\b08\\_c1262_yanshou_out.json / C1299_52_真畫面.json;'
                                 '往來 024 沙盒那一趟 p225\\b08\\acc024_summary.json',
                     '自立驗收欄': n in SELF_AUTH, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-34s %s  %s' % (n, it['id'][:34], v, ' / '.join('%s' % s[1] for s in o[n])))
    print('合計', tally)
    if '--show' in sys.argv:
        for r in rows:
            print(json.dumps(r, ensure_ascii=False)[:2500])
        return 0
    p = os.path.join(OUTD, '第08批_結果.jsonl')
    if os.path.exists(p):
        os.remove(p)
    with io.open(p, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(os.path.join(BOX, 'selfcheck.json'), 'w', encoding='utf-8').write(json.dumps({'自檢': sc}, ensure_ascii=False, indent=1, default=str))
    print('落檔', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
