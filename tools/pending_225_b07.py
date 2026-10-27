# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 7 批(第 91~105 條)判定工具。
判法:`5_產出\\031_往來\\查狀態待查\\判法_先寫死_20261027.md`(一字不改)。
吃 `tools\\pending_225_b07_probe.py` 三段落檔(沙盒 `D:\\smartpn-station\\沙盒\\p225\\b07\\b07_<api|ui|pure>.json`),
照每條驗收方式欄逐子項判 過 / 不合 / 跑不了,再照判法對應表算四種判定。
47-4(第 103 條,及第 101 條 v3 驗收欄第二段):C-1112 的判準 `_c1112_judge.py` 原樣在沙盒跑(SRC 指 DC git 9b257b4f 那一版 10_SPEC,
  因為它寫死 47-2 八條的行號;八條框內原文與今天逐位元相同 —— 見第 101 條 ①),吃今天沙盒重跑的 `_c1112_verify_out.json`。
自檢紅向(記憶體複本,不動任何檔):R1 41-3 cutting 改回 ok:False ⇒ 91 ③ 翻不合;R2 viewer 匯出鈕藏起 + API 403 ⇒ 93 ② 翻過;
R3 eolr=190 改成 200 且多 1 筆 ⇒ 97 ③ 翻不合;R4 46-2 那一行數字改 3 ⇒ 98 ③ 翻不合;R5 裁斷機 post 欄數改 18 ⇒ 102 ② 翻過;
R6 49-4 相同對數改 0 ⇒ 105 ③ 翻過;R7 分區小計值層改成等於顯示層 ⇒ 95 ② 翻不合。
用法:python tools/pending_225_b07.py [--show]   不帶 --show 就寫 `第07批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import copy
import io
import json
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
LIST = json.load(io.open(os.path.join(OUTD, '第07批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b07')
DAY = '2026-10-27'
P, F, X = '過', '不合', '跑不了'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
SELF_AUTH = {100}          # v3 驗收欄是「執行端補 · 執行端自立 · 待中樞追認」的


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:900]


def load():
    return {k: json.load(io.open(os.path.join(BOX, 'b07_%s.json' % k), encoding='utf-8')) for k in ('api', 'ui', 'pure')}


def c1112_judge():
    """C-1112 判準原樣在沙盒跑:SRC = DC git 9b257b4f 那一版 10_SPEC(它寫死八條行號);IN = 今天沙盒重跑那一份。"""
    box = os.path.join(BOX, 'c1112_judge')
    sd = os.path.join(box, 'DC', '1_規格', 'M1_IE')
    os.makedirs(sd, exist_ok=True)
    b = subprocess.run(['git', 'show', '9b257b4f:DC/1_規格/M1_IE/10_SPEC.md'], cwd=DCROOT, capture_output=True).stdout
    io.open(os.path.join(sd, '10_SPEC.md'), 'wb').write(b)
    jp = os.path.join(DC, '3_過程', '工具', '_c1112_judge.py')
    outp = os.path.join(BOX, '_c1112_judge_out.json')
    r = subprocess.run([sys.executable, jp, '--in', os.path.join(BOX, '_c1112_verify_out.json'), '--out', outp], cwd=box,
                       capture_output=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    res = json.load(io.open(outp, encoding='utf-8')) if r.returncode == 0 and os.path.exists(outp) else None
    return {'rc': r.returncode, 'tail': (r.stdout + r.stderr)[-3000:], '落檔': res}


def judge(D, K):
    A, U, Q = D['api'], D['ui'], D['pure']
    o = {}
    E = U['editor 裁斷 / 針車']
    # 91 §41-3
    cut, sti = E['cutting']['逐表'], E['stitching']['逐表']
    ok1 = cut and all(t['機台欄處數'] == 0 and t['機台下拉顆數'] == 0 for t in cut) and any(t['機台下拉顆數'] > 0 for t in sti)
    a3 = A['41-3 ③']
    o[91] = [('① 裁斷那幾張表表頭逐欄印出來,機台那一欄處數 0', P if ok1 else F,
              J('裁斷表數', len(cut), [(t['zone_attr'], t['機台欄處數'], t['機台下拉顆數'], len(t['表頭逐欄'])) for t in cut],
                '對照組 針車', [(t['zone_attr'], t['機台欄處數'], t['機台下拉顆數']) for t in sti])),
             ('② 現撈對照表裡裁斷那一格是空的 + 印檔與行', P if Q['41-3 ②']["'cutting': None 那一行"] else F, J(Q['41-3 ②'])),
             ('③ 反面:餵對不上的段 ⇒ 成功 + 空清單', P if all(a3[k]['HTTP'] == 200 and a3[k]['ok'] is True and a3[k]['options 數'] == 0 for k in ('cutting', 'no_such_seg'))
              and a3['stitching']['options 數'] > 0 else F, J(a3))]
    # 92 §42-3
    t3 = Q['42-3']['三條']
    red = Q['42-3']['③ 改鬆之後']
    o[92] = [('① 32-5 條三與 36-4 條三 與錨逐位元比,差 0', P if t3['32-5 條三']['逐位元相同'] and t3['36-4 條三']['逐位元相同'] else F,
              J('錨', Q['42-3']['錨'], {k: [t3[k]['今天 sha'], t3[k]['錨 sha']] for k in ('32-5 條三', '36-4 條三')})),
             ('② 40-3 逐位元比', P if t3['40-3']['逐位元相同'] else F, J('錨', Q['42-3']['錨'][0][:8], t3['40-3']['今天 sha'], t3['40-3']['錨 sha'])),
             ('③ 反面:三條之一改鬆 ⇒ 這一格必須翻紅', P if red['改鬆真的下成(文字不同)'] and not red['32-5 條三 與錨仍逐位元相同(要 False)'] else F, J(red))]
    # 93 §43-3
    V, M = U['viewer 那兩頁'], U['manager 那兩頁']
    ex = A['43-3 匯出 API']['逐角色']
    ok1 = V['/ie-list']['HTTP'] == 200 and V['/ie-list']['列數'] > 0 and V['/ie-edit']['HTTP'] == 200 and V['/ie-edit']['有數字的格'] > 0
    hid = (not V['/ie-list']['匯出鈕看得到']) and (not V['點匯出鈕'].get('點了')) and ex['viewer']['/api/ie/export/capacity'] == 403
    o[93] = [('① viewer 開那兩頁 HTTP 200 且畫面真的有資料', P if ok1 else F,
              J('/ie-list', V['/ie-list']['HTTP'], '列數', V['/ie-list']['列數'], '/ie-edit(model 4)', V['/ie-edit'],
                '編輯頁畫面字', '載入失敗:這個型體還沒有鎖定版;唯讀帳號只看得到鎖定版(截圖 viewer_ie-edit.png;5140 現庫 is_approved=1 的版本 0 個)')),
             ('② 匯出鈕 看不到 · 按不到 · API 403 三層都印', P if hid else F,
              J('看得到', V['/ie-list']['匯出鈕看得到'], '鈕字', V['/ie-list']['匯出鈕字'], '點了開新分頁', V['點匯出鈕'],
                'viewer 打 /api/ie/export/capacity', ex['viewer']['/api/ie/export/capacity'])),
             ('③ 成對:該過的角色(manager)當對照組要 200', P if ex['manager']['/api/ie/export/capacity'] == 200 else F,
              J('manager', ex['manager'], 'editor', ex['editor'], 'viewer', ex['viewer'], '複製整表那一路', '兩頁上找不到「複製 / Copy」鈕(匯出類鈕字:%s)' % M['/ie-edit']['匯出類鈕字']))]
    # 94 §43-5
    q5 = Q['43-5']
    o[94] = [('① 那 19 格逐格印【Excel 空 · 系統填理論人數】', X,
              J('跑不了(判準指向的母體查不到):對照表那一支要 C879-STD 有合併群的樣本', q5['①② 對照表今天跑得起來嗎'],
                '歸檔舊落檔', q5['①② 歸檔落檔 C913_對照表_實得.json(舊實得,只記不判)']['tally'],
                '舊落檔有沒有那一類', q5['①② 歸檔落檔 C913_對照表_實得.json(舊實得,只記不判)']['有沒有【Excel 空 · 系統填理論人數】這一類'])),
             ('② 對照表分母與錨上逐字相同', X, J('跑不了:同 ①(今天產不出對照表,分母無從現量)')),
             ('③ 那一節與錨比差 0 位元', P if q5['③ 逐位元相同'] else F, J('錨', q5['③ 錨'], q5['③ 今天 sha'], q5['③ 錨 sha'], q5['③ 行數 今天/錨']))]
    # 95 §43-9
    q9 = Q['43-9']
    zv = [z for z in E['值那一層 /api/model/4/ie cutting']['zones'] if z['zone'] == '裁斷機'][0]
    zd = [z for z in E['cutting']['分區小計兩層'] if z['th'] == '裁斷機'][0]
    two = zv['zone_theory'] is not None and str(zd['顯示']) != str(zv['zone_theory'])
    o[95] = [('① 現讀那一路產品碼,印有沒有取位那一行', P if not q9['① zone_rollup 內 round( 行(非註解)'] and not q9['① 該函式內碰到 z_actual / z_theory / zone_ 的 round( 行'] else F,
              J('zone_rollup L%s round 行' % q9['① zone_rollup 起行'], q9['① zone_rollup 內 round( 行(非註解)'], '輸出 zone_actual L%s' % q9['① 輸出 zone_actual 那一行'],
                '所在函式 round 行', q9['① 該函式內碰到 z_actual / z_theory / zone_ 的 round( 行'], '該函式全部 round 行數', q9['① 該函式內全部 round( 行數'])),
             ('② 同一格比值那一層與顯示那一層兩個數', P if two else F, J('裁斷機 分區小計 理論人數:值層(API)', zv['zone_theory'], '顯示層(td[data-zone-th])', zd['顯示'])),
             ('③ 點名本題動的是哪一支函式', P if q9['③ 輸出 zone_actual 所在函式'] and q9['① zone_rollup 起行'] else F,
              J(q9['③ 輸出 zone_actual 所在函式'], 'zone_rollup L%s' % q9['① zone_rollup 起行']))]
    # 96 §44-4-d(v3 驗收欄只抄到標題「★**驗收**(…本節只立條文)」,本文在條文逐字的 ``` 裡 ⇒ 照抽驗判法第 1 條,跑條文那三條)
    c7 = Q['44-4-d']
    L7 = c7.get('落檔') or {}
    o[96] = [('① 紅向:admin_b 加一個 .click( 而 claim 仍全 state ⇒ 要翻紅', P if (L7.get('①紅向_admin_b加click') or {}).get('判') == '合(翻紅)' else F,
              J((L7.get('①紅向_admin_b加click') or {}).get('基線'), (L7.get('①紅向_admin_b加click') or {}).get('破壞後'))),
             ('② 紅向:有動作的工具 claim 全改 state ⇒ 要翻紅', P if (L7.get('②紅向_claim全改state') or {}).get('判') == '合(翻紅)' else F,
              J({k: v for k, v in (L7.get('②紅向_claim全改state') or {}).items()})),
             ('③ 對照組:11 支逐支現數,兩堆都 > 0', P if (L7.get('③對照組_兩堆') or {}).get('判') == '合' else F,
              J('有動作', (L7.get('③對照組_兩堆') or {}).get('有動作'), '純觀察', (L7.get('③對照組_兩堆') or {}).get('純觀察'), 'rc', c7['rc'],
                '沙盒複本跑前跑後逐位元相同', c7['沙盒複本跑前跑後逐位元相同']))]
    # 97 §45-3
    q53 = Q['45-3']
    f1 = q53['①']
    ok1 = len(f1) == 6 and all(v['今天找到'] and v['今天找到'][0]['與 C-995 記的相同'] for v in f1.values())
    a53 = A['45-3 ③']
    ok3 = (a53.get('對照組 eolr=60', {}).get('HTTP') == 200 and a53['對照組 eolr=60']['剛寫進去的 eolr60 / 7.0 列']
           and a53.get('eolr=190', {}).get('HTTP') == 400 and a53.get('eolr=190 筆數 前→後') == [0, 0])
    o[97] = [('① 那份逐份印 路徑 / bytes / sha256', P if ok1 else F,
              J({k: [(x['路徑'].replace(DC, 'DC'), x['bytes'], x['sha256']) for x in v['今天找到']] for k, v in f1.items()})),
             ('② 那 6 筆由 DB 現撈,id 與落檔逐個相同', X,
              J('跑不了(判準指向的母體今天不存在):「刪之前」那一刻的庫已不在 —— C-995 已依裁定刪掉;今天 5140 唯讀現撈 eolr=190', q53['② 5140 唯讀現撈 eolr=190'],
                'id 767~772', q53['② 5140 唯讀現撈 id 767~772'], 'C-995 落檔記的刪前現撈', q53['② C-995 落檔記的刪前現撈'])),
             ('③ 反面:回頭再走一次那條路,要存不進去', P if ok3 else F,
              J('沙盒庫', a53.get('沙盒庫補一筆分派'), '對照組 eolr=60', a53.get('對照組 eolr=60', {}).get('HTTP'), a53.get('對照組 eolr=60', {}).get('全表列數 前→後'),
                'eolr=190', a53.get('eolr=190'), '筆數 前→後', a53.get('eolr=190 筆數 前→後')))]
    # 98 §46-2
    q62 = Q['46-2']
    o[98] = [('① 對 _c991_step12_ 那一族機械枚舉,印份數', P if q62['① 族 glob 份數'] > 0 else F,
              J('族 glob', q62['① 族 glob 份數'], '有【開場斷言 = 某物必須不存在/為空】形狀的', q62['① 族裡有【開場斷言 = 某物必須不存在/為空】形狀的'])),
             ('② 可翻:另造一支同形狀走查工具 ⇒ 數字跟著變大', P if q62['② 沙盒複本加一支同形狀假工具後:族 glob / 形狀'][1] == len(q62['① 族裡有【開場斷言 = 某物必須不存在/為空】形狀的']) + 1 else F,
              J('沙盒複本加一支後 族 glob / 形狀', q62['② 沙盒複本加一支同形狀假工具後:族 glob / 形狀'])),
             ('③ 這一行的數字與枚舉值逐字相同', P if q62['③ 46-2 那一行寫的數字'] == str(len(q62['① 族裡有【開場斷言 = 某物必須不存在/為空】形狀的'])) else F,
              J('46-2 寫', q62['③ 46-2 那一行寫的數字'], '枚舉(有那個形狀的)', len(q62['① 族裡有【開場斷言 = 某物必須不存在/為空】形狀的']),
                '另記:族 glob 是', q62['① 族 glob 份數']))]
    # 99 §46-3
    q63 = Q['46-3']
    o[99] = [('① 現讀那一支 OFFDIR 必須帶本趟時戳', P if any('_RUNTAG' in l and 'OFFDIR' in l for l in q63['① OFFDIR 那幾行']) and any(l.startswith('_RUNTAG = time.strftime') for l in q63['① OFFDIR 那幾行']) else F,
              J(q63['① OFFDIR 那幾行'])),
             ('② 磁碟上 bk_c991_mgr 那一族仍在,一個不少', P if all(q63['② 46-3 點名的三個'].values()) else F, J(q63['② 46-3 點名的三個'], '整族', q63['② 磁碟上 bk_c991_mgr 那一族'])),
             ('③ 開場斷言那一行與錨比差 0 位元', P if q63['③ 與錨一逐位元相同'] and q63['③ 與錨二逐位元相同'] else F,
              J('錨一 _C1018_ORIG', q63['③ 與錨一逐位元相同'], '錨二 DC git be2fbaaa', q63['③ 與錨二逐位元相同']))]
    # 100 §第47部(驗收欄自立:驗收缺要 Jim 裁)
    o[100] = [('驗收方式欄是「驗收缺…要 Jim 裁」,沒有可跑的判準', X, J('v3 驗收欄逐字:本條只有部標題與三行依據,判準在各子節 47-x'))]
    # 101 §47-2(v3 驗收欄兩段:①~④ + 「四個分區真畫面截圖…」)
    q72 = Q['47-2']
    k12 = K['落檔'] or {}
    tl = k12.get('合計') or {}
    ng = tl.get('NG', 0)
    o[101] = [('① 出處現切(或歸檔後現址)與本節框內逐位元比,差 0', P if q72['① 出處同一段(用內容切)逐位元 = 本節框內'] else F,
               J('出處那一版 DC git', q72['① 出處那一版'], '現在的 01_IN.md 還有沒有', q72['① 現在的 01_IN.md 裡還有沒有這段'],
                 '用內容切相同', q72['① 出處同一段(用內容切)逐位元 = 本節框內'], '照行號 L60~84 相同', q72['① 出處 L60~84 逐位元 = 本節框內'], q72['① sha 本節框 / 出處段'])),
              ('② 框內三個子標題是出處內文,不得各自補【驗收】', P if all(q72['② 三個子標題在框內'].values()) and not q72['② 框內有沒有【驗收】字樣'] else F,
               J(q72['② 三個子標題在框內'], '框內有【驗收】', q72['② 框內有沒有【驗收】字樣'])),
              ('③ 八條逐條在 47-4 以下找得到一把尺', P if all(v > 0 for v in q72['③ 47-4 以下逐條提到的處數'].values()) and q72['③ 47-7 逐條實得那一段在'] else F,
               J(q72['③ 47-4 以下逐條提到的處數'], '47-7 逐條實得', q72['③ 47-7 逐條實得那一段在'])),
              ('④ 47-12 現查真的有那一則裁定', P if q72['④ 47-12']['在'] and q72['④ 47-12']['含 C-1248'] else F, J(q72['④ 47-12'])),
              ('⑤(v3 第二段)四個分區真畫面截圖逐條對照八條 + IE 表與編制表並排', F if ng else (P if tl else X),
               J('C-1112 判準(_c1112_judge 原樣)吃今天沙盒重跑', tl, 'rc', K['rc']))]
    # 102 §47-3
    q73 = Q['47-3']
    cm = [t for t in cut if t['zone_attr'] == '裁斷機']
    pc = cm[0]['post欄數'] if cm else None
    cl = q73['③ ⑨ 逐句在 47-2 裡有沒有']
    o[102] = [('① 從出處現切那兩行,與本節框內逐位元比', P if q73['① 逐位元相同(去掉框內縮排前後空白以外不動)'] else F,
               J('出處 DC git', q73['① 出處那一版'], q73['① 出處那兩行'])),
              ('② 真畫面上現數裁斷機 post 那一群欄數,與這一句(18 欄)逐字相同', P if pc == 18 else F,
               J('沙盒真畫面 model 4 裁斷機', 'post 組', cm[0]['post組名'] if cm else None, 'post 欄數', pc)),
              ('③ 反面:47-2 那一段與 ⑨ 逐字取交集,⑨ 不得多出任何限制', F,
               J('⑨「裁斷機 post 18 欄分兩塊放同一分區」= 無條件分兩塊;47-2 是「放不下就分兩塊(前 12 欄一塊、post 18 欄一塊)」—— ⑨ 拿掉了「放不下就」那個條件 ⇒ 多出一個限制(放得下也要分)',
                 '47-2 那一句原文在', q73['③ 47-2 那一句原文'], '逐句機械比(只供參考,措辭不同不算限制)', cl))]
    # 103 §47-4
    segs = (k12.get('分區') or {})
    ngrows = {s: [x['子條'] for x in rows if x['判'] == 'NG'] for s, rows in segs.items()}
    o[103] = [('四個分區真畫面截圖,逐條對照上面八條', F if ng else (P if tl else X),
               J('C-1112 判準原樣吃今天沙盒重跑(model 4、editor、1600x1000)合計', tl, '逐分區 NG 子條', ngrows)),
              ('IE 表與編制表並排看,表頭、格線、字型、列高一致', X,
               J('跑不了(判準指向的東西沒寫明):「並排看一致」沒有寫明比哪一張編制表、哪幾個量;C-1112 也只量了第一條'))]
    # 104 §48-2
    q8 = Q['48-2']
    o[104] = [('六條逐條在開工那一則指令裡點名得到', X,
               J('跑不了(判準指向的東西查不到):2_指令 底下 %d 份 .md 點名 48-2 / 第 48 部 / C-1254 的 0 份' % q8['① 2_指令 掃了幾份 .md'], q8['① 2_指令 底下點名 48-2 / 第 48 部 / C-1254 的指令檔'])),
              ('開工之前本部實作 0 位元(deploy_129 與那幾支 html sha 與落檔當天相同)', X,
               J('跑不了:開工時點指不到(同上),「之前」無從界定;另記產品 git deploy_129 ≤10-02 最後一顆', q8['② 產品 git:deploy_129 落檔當天(≤10-02)最後一顆'],
                 '最新一顆', q8['② 產品 git:deploy_129 最新一顆'], '「那幾支 html」本節沒有點名是哪幾支'))]
    # 105 §49-4
    q9b = Q['49-4']
    o[105] = [('① 重截後兩張 sha256 不同', P if q9b['① 兩張不同'] else F, J(q9b['那一輪資料夾'].replace(DC, 'DC'), q9b['① 駁回後 / 核准後(viewport)sha'])),
              ('② 兩張 innerText 分別含【駁回】與【通過】', P if q9b['② 駁回後那一頁 innerText 含【駁回】'] and q9b['② 核准後那一頁 innerText 含【通過】'] else F,
               J('駁回', q9b['② 駁回後那一頁 innerText 含【駁回】'], '通過', q9b['② 核准後那一頁 innerText 含【通過】'])),
              ('③ 同一輪全部截圖兩兩比 sha256 相同的對數 = 0', P if q9b['③ 同一輪全部截圖兩兩 sha 相同的對數'] == 0 else F,
               J('張數', q9b['張數'], '相同對數', q9b['③ 同一輪全部截圖兩兩 sha 相同的對數'], q9b['③ 相同的那幾對'], '49-12 記的那兩張在', sorted(set(q9b['49-12 那兩張今天在哪一個資料夾']))))]
    return o


def verdict(n, subs):
    if any(s[1] == F for s in subs):
        return '未實作'
    if any(s[1] == X for s in subs):
        return '規格缺'
    return '已實作'


def selfcheck(D, K):
    base = judge(D, K)
    res = []

    def flip(tag, mut, n, idx, want):
        d2 = copy.deepcopy(D)
        mut(d2)
        got = judge(d2, K)[n][idx][1]
        res.append((tag, n, base[n][idx][1], got, got == want))

    flip('R1 cutting 改回 ok:False', lambda d: d['api']['41-3 ③']['cutting'].update(ok=False), 91, 2, F)

    def r2(d):
        d['ui']['viewer 那兩頁']['/ie-list']['匯出鈕看得到'] = False
        d['ui']['viewer 那兩頁']['點匯出鈕'] = {'點了': False}
        d['api']['43-3 匯出 API']['逐角色']['viewer']['/api/ie/export/capacity'] = 403
    flip('R2 viewer 匯出三層都擋', r2, 93, 1, P)

    def r3(d):
        d['api']['45-3 ③']['eolr=190']['HTTP'] = 200
        d['api']['45-3 ③']['eolr=190 筆數 前→後'] = [0, 1]
    flip('R3 eolr=190 存得進去', r3, 97, 2, F)
    flip('R4 46-2 那一行改 3', lambda d: d['pure']['46-2'].update({'③ 46-2 那一行寫的數字': '3'}), 98, 2, F)

    def r5(d):
        for t in d['ui']['editor 裁斷 / 針車']['cutting']['逐表']:
            if t['zone_attr'] == '裁斷機':
                t['post欄數'] = 18
    flip('R5 裁斷機 post 欄數 18', r5, 102, 1, P)
    flip('R6 49-4 相同對數 0', lambda d: d['pure']['49-4'].update({'③ 同一輪全部截圖兩兩 sha 相同的對數': 0}), 105, 2, P)

    def r7(d):
        for z in d['ui']['editor 裁斷 / 針車']['值那一層 /api/model/4/ie cutting']['zones']:
            if z['zone'] == '裁斷機':
                z['zone_theory'] = 2.8
    flip('R7 分區小計值層 = 顯示層', r7, 95, 1, F)
    return res


def main():
    D = load()
    K = c1112_judge()
    o = judge(D, K)
    sc = selfcheck(D, K)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ 第 %d 條:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    print('C-1112 判準 rc %s 合計 %s' % (K['rc'], (K['落檔'] or {}).get('合計')))
    rows = []
    tally = {}
    for it in LIST['items']:
        n = it['n']
        v = verdict(n, o[n])
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in o[n]},
                     '量表落檔': '沙盒 p225\\b07\\b07_<api|ui|pure>.json(tools\\pending_225_b07_probe.py);47-4 判準 沙盒 p225\\b07\\_c1112_judge_out.json',
                     '自立驗收欄': n in SELF_AUTH, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-16s %s  %s' % (n, it['id'], v, ' / '.join('%s' % s[1] for s in o[n])))
    print('合計', tally)
    if '--show' in sys.argv:
        for r in rows:
            print(json.dumps(r, ensure_ascii=False)[:1800])
        return 0
    p = os.path.join(OUTD, '第07批_結果.jsonl')
    if os.path.exists(p):
        os.remove(p)
    with io.open(p, 'a', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    io.open(os.path.join(BOX, 'selfcheck.json'), 'w', encoding='utf-8').write(json.dumps({'自檢': sc, 'C1112': K}, ensure_ascii=False, indent=1, default=str))
    print('落檔', p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
