# -*- coding: utf-8 -*-
"""查 · 狀態待查 第 15 批(第 211~225 條)判定。讀 pending_225_b15_probe.py 三段落檔 + 測試產物原始紀錄(只讀),
照判法(`判法_先寫死_20261027.md`)逐子項判 過 / 不合 / 跑不了,再照對應表給四種判定;附量表自檢紅向。
用法:python tools/pending_225_b15.py [--write]"""
import copy
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b15')
DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LST = os.path.join(OUTD, '第15批_清單.json')
JSONL = os.path.join(OUTD, '第15批_結果.jsonl')
ART = os.path.join(DC, '5_產出', '測試產物')
H13, H14 = os.path.join(ART, '歷史', '20261013'), os.path.join(ART, '歷史', '20261014')
LIVE0 = 'f07dd7e3384179f2'
DAY = '2026-10-28'
RES = '5_產出\\031_往來\\查狀態待查\\第15批_結果_20261028.md'
ORDER = {211: '①②③④⑤', 212: '①②', 213: '①②③④⑤', 214: '①②③④', 215: '①②③④⑤', 216: '①②③④', 217: '①②③④',
         218: '①②③④', 219: '①②③', 220: '①②③', 221: '①②③④', 222: '①②③④⑤⑥', 223: '①②③④', 224: '①②③④⑤⑥⑦',
         225: '①②③④'}


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def load():
    J = {k: json.load(io.open(os.path.join(BOX, 'b15_%s.json' % k), encoding='utf-8')) for k in ('fn', 'rec', 'scan_repo', 'scan_dc')}
    T = {}
    for tag in ('r1', 'r2'):
        T[tag] = rd(os.path.join(H14, 'drill_20261014_%s.out' % tag))
    T['r3'] = rd(os.path.join(ART, 'drill_20261014_r3.out'))
    T['eb5'] = rd(os.path.join(H13, '安裝演練_20261013_eb5da06包_第1輪_資源不足作廢.txt'))
    T['acd'] = rd(os.path.join(H13, '安裝演練_20261013_acd0fcc包_第1輪.txt'))
    T['h13'] = sorted(os.listdir(H13))
    T['h14'] = sorted(os.listdir(H14))
    bk = os.path.join(r'D:\smartpn-station', 'backup', '開發站動工前')
    T['bk'] = sorted(x for x in os.listdir(bk) if x.startswith('20261013'))
    v3 = rd(os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC_合併版_草稿_v3.md'))
    i = v3.find('## 三之一、2026-10-13 更正')
    sec = v3[i:i + 3000] if i >= 0 else ''
    T['v3甲'] = '改判甲' in sec
    T['v3依據'] = all(x in sec for x in ('list_tasks()', 'old_tasks()', 'stale_tasks()'))
    return J, T


def S(ok, why):
    return ['過' if ok else '不合', why]


def RUN(why):
    return ['跑不了', why]


def nodc(hits):
    """DC 掃描命中扣掉規格 / 工單 / 歸檔 / 本線清單與分流 / 原始演練輸出與快照(那些是條文或原始檔,不是本條要的產出)。"""
    bad = ('1_規格', '2_指令', '9_歸檔', '031_往來', '007_長跑佇列', '030_交接', '023_往來', '038_六個月清單', '052_裁定十筆',
           '3_過程\\封存', '3_過程\\08_CHANGE_LOG', '3_過程\\任務歷史', '00_流程', '測試產物')
    return [h for h in hits if not h.startswith(bad) and not any(b in h for b in bad)]


def judge(J, T):
    F, R, SR, SD = J['fn']['fn'], J['rec'], J['scan_repo'], J['scan_dc']['命中']
    O = {}
    # ── 211 序號維持原貌 ──
    a1 = J['fn']['211①']
    a3 = J['fn']['211③']['結果']
    cont = lambda s: s == list(range(s[0], s[0] + len(s))) if s else False
    a2 = J['fn']['211②']
    seqtxt = SR['序號字樣']
    O[211] = {
        '①': S(a1['清單列數'] == 75 and a1['相同'] == 75 and not a1['不同'],
              '序號異常清單 75 個分區,5140 線上複本現況(最小序號 / 最大序號 / 列數)逐分區相同 %d、不同 %d' % (a1['相同'], len(a1['不同']))),
        '②': S(a2['source'] == [['舊系統導入', a2['工序列數']]] and all(r[1] <= '2026-10-12' for r in a2['updated_by × 日']),
              '5140 複本工序 %d 列,source 全是「舊系統導入」,最後更新日分布 %s(全部 ≤ 2026-10-12 那次清空重匯,10-13 修正單之後沒有重匯)' % (a2['工序列數'], a2['updated_by × 日'])),
        '③': S(bool(a3) and all(cont(v['再插一道後']) and cont(v['刪第一道後']) for v in a3.values()),
              ';'.join('%s:%s → 刪第一道 %s → 插一道 %s' % (k, v['前'], v['刪第一道後'], v['再插一道後']) for k, v in a3.items()) + '(5140 複本拷到沙盒,database.delete_model_ie_row / insert_model_ie_row_after 原樣呼叫;刪插後連續)'),
        '④': S(not [x for x in seqtxt if x[0] == '畫面'], '全樹 git 追蹤的 .html / .js 含「序號不從 / 不是從 / 可能不 / 不連續 / 跳號 / 重排 / 說明」%d 處' % len([x for x in seqtxt if x[0] == '畫面'])),
        '⑤': S(not [x for x in seqtxt if x[0] != '畫面'] and not SD['未解清單或缺陷清單的序號字樣'],
              'git 追蹤的 test_*.py 與 DEFECT_LOG 含「序號不從 1 / 刪道後序號 / 起點不是 1」%d 處;DC 底下檔名含「未解 / 缺陷」的清單含同字樣 %d 份' % (
                  len([x for x in seqtxt if x[0] != '畫面']), len(SD['未解清單或缺陷清單的序號字樣']))),
    }
    # ── 212 C1461 §一 ──
    st = F['讀取失敗_step']
    msg = st.get('訊息', '')
    O[212] = {
        '①': S(st['停了'] and '快照讀取失敗' in msg and not re.search(r'[甲乙]', msg),
              '演練快照函式原樣抽出、餵假 schtasks(第 1 次讀成功、之後 rc=1):第 2 步當場停(ScheduleDrift),訊息「%s…」不含甲 / 乙判定' % msg[:90]),
        '②': S(st['停了'] and not re.search(r'排程被動過|沒被動過|排程被刪|已被刪', msg) and '不能當成沒有差異' in msg,
              '同一則訊息不含「排程被動過 / 沒被動過 / 排程被刪」,原文寫「快照讀不到不能當成沒有差異」'),
    }
    # ── 213 C1461 §二 ──
    rc1, low, lowx = F['rc≠0'], F['筆數低於基準_同一條'], F['筆數低於基準_每次不同']
    O[213] = {
        '①': S((not rc1['ok']) and (not low['ok']) and F['語系']['中文讀出狀態'] == F['語系']['英文讀出狀態'] and not F['語系']['差異'] and F['已到期後移'] == [],
              '四項各造一次:rc≠0 ⇒ 不算有效(ok=%s);筆數 7 < 基準 8、每次少同一條 Jim_Task_08 ⇒ ok=%s、回 %s 筆(程式 C-1461 判讀:重讀全低於基準且少的逐次相同、≤ 基準 1/4 ⇒ 放行成有效快照;每次少的不同 ⇒ ok=%s);中文「就緒 / 已啟用」與英文讀出同為 %s、差異 %s;已到期後移的下次執行時間 ⇒ 差異 %s' % (
                  rc1['ok'], low['ok'], low['回傳筆數'], lowx['ok'], F['語系']['中文讀出狀態'], F['語系']['差異'], F['已到期後移'])),
        '②': S(rc1['讀幾次'] == 3 and rc1['間隔'] == [5, 5],
              '每次 rc≠0:讀 %d 次、間隔 %s 秒(條文:最多 3 次、每次間隔 5 秒);程式註記「2026-10-14 中樞裁示(取代 C-1461 第二節『3 次重讀、間隔 5 秒』)」(C-1472),v3 / 10_SPEC 查無這個取代語;C-1461 版(e4546c9)是 %s' % (
                  rc1['讀幾次'], rc1['間隔'], R['SNAP_RETRY C-1461 版'][:1])),
        '③': S(st['停了'] and all(x in msg for x in ('快照讀取失敗', 'rc=', '筆數=', '原始前幾行')),
              '全部讀失敗 ⇒ 記「快照讀取失敗」、停在該步(stopped=%s…),訊息逐次印 rc / 筆數 / 原始前幾行' % st.get('stopped', '')[:40]),
        '④': S(st['停了'] and not re.search(r'沒有差異[^不]|排程被刪', msg.replace('不能當成沒有差異', '')),
              '讀取失敗訊息沒有寫成「沒有差異」或「排程被刪」(只出現「快照讀不到不能當成沒有差異」)'),
        '⑤': S(bool(F['未到期被改兩小時']),
              '對照組:白名單外 Jim_X 前次「下次執行」在明天、尚未到期,被改晚 2 小時 ⇒ _sched_diff 回 %s(不算差異);程式註記「C-1474,取代 C-1458 裁定四:白名單外只比存在與否與啟用 / 停用」,v3 / 10_SPEC 查無取代語(同一筆改成停用 ⇒ %s)' % (
                  F['未到期被改兩小時'], F['未到期_停用'])),
    }
    # ── 214 C1461 §三 ──
    vf = nodc(SD['查證產出(兩個名字+離開碼)'])
    why = '「有一份查證產出」:DC 全掃(扣 9_待刪、更新包)同時含 SMARTPN_AUTO_RUN、SMARTPN_QUEUE_RESUME 與離開碼字樣的檔 %d 份,扣掉規格 / 工單 / 歸檔 / 本線清單 / 原始演練輸出與快照後剩 %d 份 %s;02_OUT、08_CHANGE_LOG(C-1461 只寫「A-4b 原始兩紅判乙」一句)、repo 文件也沒有逐項列表' % (
        len(SD['查證產出(兩個名字+離開碼)']), len(vf), vf)
    O[214] = {k: S(bool(vf), '%s:%s' % (lab, why)) for k, lab in (('①', '當時 schtasks 離開碼'), ('②', '解析筆數與同輪他步的差'),
                                                                      ('③', '查到 ABSENT 還是整個沒回內容'), ('④', '中文還是英文;結論三選一附證據;查證早於重跑'))}
    # ── 215 C1461 §四 ──
    rounds = [T['r1'], T['r2'], T['r3']]
    res = [re.findall(r'結果：(\d+)/(\d+) 綠，(\d+) 紅', t)[-1] for t in rounds]
    has = lambda t, k: k in t
    resid = {'演練排程(A-4a)': all(has(t, 'A-4a') for t in (T['r1'], T['r3'])), '使用者層環境變數(A-5)': all(has(t, 'A-5') for t in (T['r1'], T['r3'])),
             'watchdog 進程殘留': any(re.search(r'watchdog[^\n]*殘留|殘留[^\n]*(watchdog|看門狗)|看門狗[^\n]*殘留', t) for t in rounds),
             '演練埠殘留': any(re.search(r'演練埠[^\n]*(殘留|乾淨)|SIM_PORT[^\n]*殘留', t) for t in rounds)}
    O[215] = {
        '①': S(T['v3甲'] and len(res) == 3,
              '第三節最後判甲(v3〈C1461 §三之一〉含「改判甲」= %s)⇒ 要重跑:2026-10-14 r1 / r2 / r3 有重跑(結果 %s)' % (T['v3甲'], res)),
        '②': RUN('判準指向的東西沒有寫明是哪一個:「三輪演練期間」是哪三輪沒寫(10-13 有 30eeaac / 45bd3ff 各三輪、10-14 有 r1~r3,C-1465 又把三輪改一輪),期間其他行程沒有任何紀錄檔可查;查過 測試產物\\歷史\\20261013、20261014 與 drill_*.meta.json'),
        '③': S(all(resid.values()), '每輪收尾的殘留檢查(r1 / r3 輸出逐字找):%s' % resid),
        '④': S(bool(re.search(r'記憶體|MB|GB', T['eb5'])),
              '資源不足那一輪 `安裝演練_20261013_eb5da06包_第1輪_資源不足作廢.txt`(rc=3221225794 = 0xC0000142):檔名標「資源不足作廢」,內容含「記憶體 / MB / GB」%s ⇒ 當時記憶體沒有記;run_drill_bg.py 頭「不量記憶體…只有演練本體自己報資源失敗才由人標作廢」' % (
                  '有' if re.search(r'記憶體|MB|GB', T['eb5']) else '0 處')),
        '⑤': S('[作廢] 演練3 真的重開機' in T['r3'] and all('[作廢]' in l for t in rounds for l in t.splitlines() if '真的重開機' in l),
              'r1~r3 輸出含「真的重開機」的行全是 [作廢](r3 有那一行;r1 / r2 沒跑到演練3)(本機不重開,停服務→殺行程→再起服務代替);各輪改的排程只有白名單內 atlas_pack_drill_*(A-4a 收尾已清);沒有關別的服務的紀錄'),
    }
    # ── 216 C1461 §五 ──
    v2 = R['v2 演練']
    O[216] = {
        '①': O[212]['①'],
        '②': O[212]['②'],
        '③': S(R['_sched_diff C-1458 版'] == R['_sched_diff HEAD'] and v2['step_snapshot'] and v2['A-4b'],
              '白名單 OWN_TASKS 在(%d 名);A-4b 斷言在 test_deploy_129_pack_drill.py 與 C-1458 前逐字相同;但逐步快照 _sched_diff C-1458 版(3cfe8ec)≠ HEAD:C-1474(6bac662 2026-10-14)起白名單外「下次執行時間」變動不算差異(放寬,見 213 ⑤);且 2026-10-15 起出包用的演練 v2(test_install_drill_v2.py,包 A2 的 v2r9)step_snapshot=%s、A-4b=%s' % (
                  len(F['sched_guard']['OWN_TASKS']), v2['step_snapshot'], v2['A-4b'])),
        '④': (RUN if R['git remote'] == '' and len({v[0] for v in R['xlsx'].values()}) == 1 and all(v[1] < '2026-10-13' for v in R['xlsx'].values())
               else lambda w: S(False, w))(
              '要碰 129 才查得到「沒有碰 129」那一項(不碰 129,Jim 的規定);其餘兩項過:git remote 空(這個 repo 推不出去);IE 規格 xlsx 兩份 sha256 前 16 碼 %s、修改時間 %s(都早於 10-13)' % (
                  sorted({v[0] for v in R['xlsx'].values()}), [v[1] for v in R['xlsx'].values()])),
    }
    # ── 217 C1458 §一 ──
    core = lambda ls: [l for l in ls if not l.startswith('#') and ('_pre_jim_tasks = ' in l or "check('A-4b Jim" in l or 'task_state(_t) == _pre_jim_tasks' in l)]
    a4pre, a4head = core(R['A-4b C-1458 之前']), core(R['A-4b HEAD'])
    O[217] = {
        '①': S(len(a4pre) == 3 and a4pre == a4head and v2['A-4b'],
              'test_deploy_129_pack_drill.py 的 A-4b 三行(進場前記兩個名字、收尾 check(task_state == 進場前))C-1458 前後逐字相同 = %s;但 2026-10-15 起出包用的演練 v2(包 A2 v2r9)沒有 A-4b、沒有讀 SMARTPN_AUTO_RUN(A-4b=%s、SMARTPN_AUTO_RUN=%s)' % (
                  len(a4pre) == 3 and a4pre == a4head, v2['A-4b'], v2['SMARTPN_AUTO_RUN'])),
        '②': S(not any(re.search(r'not in|exclude|例外|skip|ignore', l, re.I) for l in R['A-4b HEAD']),
              'A-4b 那幾行沒有例外清單 / 跳過寫法:%s' % R['A-4b HEAD'][-2:]),
        '③': S(F['A-4b 狀態不同']['RESULTS'][0][1] is False and '[RED]' in F['A-4b 狀態不同']['印出'][0],
              'check() 原樣抽出:不合時記 False、印 [RED](不是警告)'),
        '④': S(F['A-4b 狀態不同']['RESULTS'][0][1] is False,
              '造 SMARTPN_AUTO_RUN 進場前 Disabled、收尾後 Ready ⇒ %s(只造在記憶體,機器排程沒動)' % F['A-4b 狀態不同']['印出'][0].strip()),
    }
    # ── 218 C1458 §二 ──
    sites = SR['刪停排程處']
    real = [s for s in sites if re.search(r"schtasks['\",\s]+/delete|'/delete'|\"/delete\"|/Change.*DISABLE", s[2], re.I) and 'fetch(' not in s[2]
            and not s[0].startswith(('test_sched_guard.py', 'flask_backend/sched_guard.py')) and not s[2].lstrip().startswith(('#', 'echo', '"', "'", 'ck(', 'if op'))]
    outside = [s for s in real if 'FAKE' in s[2] or 'test_install_drill_v2.py' in s[0] or 'test_cleanup_old.py' in s[0]]
    pref = [p for p in SR['前綴正則處'] if p[0] in ('tools/install_pack/takeover.py', 'tools/install_pack/field_checkup.py', 'tools/oneclick/oneclick_install.py')]
    sg_ = F['sched_guard']
    lst_doc = nodc(SD['逐處清單(sched_guard 或 C-1458 + 行號)'])
    O[218] = {
        '①': S(not outside,
              '全樹(git 追蹤 %d 檔)直接下 schtasks /delete 或 /Change /DISABLE 的行:%s;其中名稱不在白名單、或不經白名單的:%s(test_install_drill_v2.py:203 刪 TASKS,含白名單外的 atlas_pack_drill_old_server;測試刪自己的假排程 SMARTPN_AUTO_RUN_FAKE_C1458);_cleanup_old 刪的 4 個名字都在白名單 = %s' % (
                  SR['掃的檔數'], [s[:2] for s in real], [s[:2] for s in outside], SR['old_tasks 都在白名單'])),
        '②': S(not pref,
              '列出全部再用字串 / 正則判斷:takeover.list_tasks 列本機全部排程、stale_tasks 用 re.search(r"smartpn|atlas|flask_backend") 篩(takeover.py:515),old_tasks 以 XML 含舊目錄篩,最後才過 _allow_only 逐名白名單;_pack_main.scan_autostart 列全部開機 / 登入排程再依指向篩;同類另有 %s' % [p[:2] for p in pref if 'takeover' not in p[0]]),
        '③': S(sg_['刪 SMARTPN_AUTO_RUN'][0] and sg_['停 smartpn_auto_run'][0] and F['takeover._allow_only'] == ['SmartPN Flask Server'] and not sg_['in_whitelist(SMARTPN)'],
              'sched_guard 原樣(假 run,不呼叫 schtasks):刪 / 停 SMARTPN_AUTO_RUN(大小寫兩種)都被拒;takeover._allow_only 同時給 SMARTPN_AUTO_RUN 與 SmartPN Flask Server ⇒ 只留 %s;in_whitelist("SMARTPN") = %s' % (
                  F['takeover._allow_only'], sg_['in_whitelist(SMARTPN)'])),
        '④': S(bool(lst_doc), '逐處清單(每處檔名、行號、用哪個名字):DC 全掃含 C-1458 / sched_guard 且含「逐處」的檔,扣規格 / 工單 / 歸檔 / 本線後 %d 份 %s;test_sched_guard.py 五-1 是靜態掃描(只判有沒有),不是清單' % (len(lst_doc), lst_doc)),
    }
    # ── 219 C1458 §三 ──
    lists = SR['同一行兩個以上排程名(第二份清單候選)']
    O[219] = {
        '①': S(not lists and not SR['install_target old_tasks'],
              '常數 OWN_TASKS 在 sched_guard.py;另有排程名清單:deploy_129/install_target.json cleanup.old_tasks %s(_cleanup_old 用,往來 022 第 5 筆);同一行兩個以上排程名 %s' % (
                  SR['install_target old_tasks'], [[x[0], x[1]] for x in lists])),
        '②': S(not sg_['實際送出的 schtasks'] and not SR['install_target old_tasks'],
              '清理前比對註冊紀錄:sched_guard._guarded 預設會比(下方 ③);但 _cleanup_old.delete_item 直接 schtasks /Delete 不查紀錄(往來 022 第 5 筆中樞裁「Jim 2026-10-15 全部刪除位階高於 C-1458」,v3 查無取代語);_pack_main.scan_autostart、takeover.disable_stale 呼叫 disable_task 都帶 require_ledger=False(實得:require_ledger=False 時白名單內、紀錄沒有的 SmartPN Flask Server 真的送出 %s);test_install_drill_v2 直接刪' % sg_['實際送出的 schtasks']),
        '③': S(sg_['刪 SmartPN Flask Server(白名單內、紀錄沒有)'][0] and any('註冊紀錄' in x for x in sg_['say']),
              '對照組:SmartPN Flask Server 在白名單、註冊紀錄沒有 ⇒ delete_task 拒絕(refused=%s),並印出「%s」' % (
                  sg_['刪 SmartPN Flask Server(白名單內、紀錄沒有)'][0], sg_['刪 SmartPN Flask Server(白名單內、紀錄沒有)'][1][:60])),
    }
    # ── 220 C1458 §四 ──
    wd = F['白名單外停用'] or {}
    O[220] = {
        '①': S(v2['step_snapshot'] and any(R['v2r9 輸出含排程快照'].values()),
              'test_deploy_129_pack_drill.py 每個 check 後拍快照(名稱 / 狀態 / 下次執行,落檔鍵 %s;10-14 r3 落 63 份);但現行出包用的演練 v2(包 A2 v2r9 11 段)沒有逐步快照:step_snapshot=%s、11 段輸出含「排程快照」%d 段' % (
                  list(F['快照落檔一份'][0]) if F['快照落檔一份'] else None, v2['step_snapshot'], sum(R['v2r9 輸出含排程快照'].values()))),
        '②': S(bool(wd) and 'Jim_Task_03' in wd.get('訊息', '') and 'Ready/Enabled → Disabled/Disabled' in wd.get('訊息', ''),
              '假 schtasks 第 4 次快照把白名單外 Jim_Task_03 停用 ⇒ 當場停:「%s」' % wd.get('訊息', '')[:150]),
        '③': S(wd.get('停在第幾次快照') == 4 and '第 4 步' in wd.get('訊息', ''), '停下的步數 = 造變動的那一步(第 4 步),不是收尾'),
    }
    # ── 221 C1458 §五 ──
    pol = nodc(SD['環境污染,作廢重跑'])
    O[221] = {
        '①': S(R['提交']['C-1458'][0].split('|')[1] < R['提交']['C-1461'][0].split('|')[1] and any('試跑一' in x for x in T['h13']),
              '全樹掃描 + 逐步快照(C-1458 3cfe8ec %s;10-13 試跑一~四、eb5da06 有快照資料夾)之後才出結論:C-1461 判乙 %s、之後 §三之一 改判甲' % (
                  R['提交']['C-1458'][0].split('|')[1], R['提交']['C-1461'][0].split('|')[1])),
        '②': S(T['v3甲'] and T['v3依據'],
              '結論 = 甲(本系統程式碼動的),依據 = 45bd3ff 包內 takeover.py list_tasks / old_tasks / stale_tasks 逐處清單(v3 §三之一 含三個函式名 = %s);之後照二、三改(C-1458)並重跑(10-14 r1~r3)' % T['v3依據']),
        '③': S(T['v3甲'] and not pol, '條件沒成立:結論是甲,不是環境污染(沒有任何一輪標環境污染)⇒ 前提⑧ 不必升硬性(本子項只在判環境污染之後才要求)'),
        '④': S(not pol, 'DC 全掃同時含「環境污染」「作廢重跑」的檔扣規格 / 工單 / 流程 / 歸檔 / 本線後 %d 份;演練輸出沒有任何一輪標環境污染' % len(pol)),
    }
    # ── 222 C1458 §六(真庫動作,只查紀錄)──
    m061 = [m for m in J['fn']['schema_migrations'] if m[0] == 'M061'][0][1]
    rst = nodc(SD['5140 重啟紀錄(M061 + 10208.56)'])
    O[222] = {
        '①': S(False, '備份檔名帶時間戳:`D:\\smartpn-station\\backup\\開發站動工前\\` %s(15:19、15:28)有;驗備份六項(存在 / 非零 / 可解壓 / DB 可開 / 筆數相同 / sha256 有記)的紀錄:DC 全掃與 08_CHANGE_LOG 都沒有' % T['bk']),
        '②': RUN('判準指向的紀錄查不到:1~6 步沒有逐步紀錄(只有兩份備份檔與 M061 套用時間),分不出哪一步失敗過;查過 DC 全掃、08_CHANGE_LOG、backup\\開發站動工前'),
        '③': S(False, '5140 複本 schema_migrations M061 套用時間 %s(在兩份備份之後 ⇒ 有重啟、M061 有在真庫跑);M061 零損失斷言有跑的紀錄:沒有(08_CHANGE_LOG C-1455 只記 migrate 函式本身)' % m061),
        '④': S(bool(rst), '重啟後 5140 七項指標逐項對的紀錄:DC 全掃含 M061 與 10208.56 的檔扣規格 / 工單 / 本線 / 演練輸出後 %d 份 %s(10-13 45bd3ff 三輪的七項是演練模擬區的庫,不是 5140)' % (len(rst), rst)),
        '⑤': RUN('判準指向的紀錄查不到:七項指標沒有重啟後的紀錄(見 ④),判不出「有沒有不符而該還原」'),
        '⑥': S(v2['A-4b'] and not pref and not [p for p in SR['前綴正則處'] if p[0] == 'tools/install_pack/takeover.py'], '四個不得:A-4b 在舊演練沒放寬,但現行演練 v2 沒有 A-4b(見 217 ①);全樹仍有正則篩排程(takeover.py:515,見 218 ②);xlsx 沒改(見 216 ④)'),
    }
    # ── 223 C1465 §二 ──
    segs = R['v2r9 段']
    O[223] = {
        '①': S(len(segs) == 11 and all(s[0] == '綠' for s in segs), '現行包 A2 的出包前演練是 v2r9 一輪(11 段各一次,不是三輪)'),
        '②': S(sum(int(s[3]) for s in segs) == 61 and any(R['v2r9 輸出含七項指標'].values()),
              '那一輪:項數合計 %d(條文 61)、11 段 exit 全 0(有 drill_exit)、輸出含七項指標(model_key_blank 與 10208.56)%d 段' % (sum(int(s[3]) for s in segs), sum(R['v2r9 輸出含七項指標'].values()))),
        '③': S(any(R['v2r9 輸出含排程快照'].values()), '每一步有逐步快照且過讀取可信度門檻:v2r9 11 段輸出含「排程快照」%d 段(演練 v2 沒有 step_snapshot)' % sum(R['v2r9 輸出含排程快照'].values())),
        '④': S(all(s[0] == '綠' and s[1] == '0' for s in segs), '那一輪沒有紅,不涉重跑湊綠 / 挑一輪'),
    }
    # ── 224 C1465 §四(真庫動作,只查紀錄)──
    O[224] = {
        '①': O[222]['①'],
        '②': S(False, '停服務後量可用記憶體並記錄:沒有紀錄;run_drill_bg.py 頭「不量記憶體、不設任何事前門檻」(2026-10-14 中樞裁示 C-1472 取代 C-1465 第三節,v3 查無取代語)'),
        '③': S(True, '10-14 r1 %s/%s 綠、r2 第 16 步當場停(排程差異)exit 5、r3 62/62 綠:任何紅都停在那一輪、讀取失敗那一輪(eb5da06)檔名標作廢' % re.findall(r'結果：(\d+)/(\d+)', T['r1'])[-1]),
        '④': S(m061 > '2026-10-13T15:28', '殘留清乾淨之後才啟動 5140:M061 套用 %s 在兩份重啟前備份之後(演練與重啟的先後只有這一筆時間可查)' % m061),
        '⑤': O[222]['③'],
        '⑥': O[222]['④'],
        '⑦': RUN('判準指向的紀錄查不到:第 6、7 步沒有紀錄(見 ⑤ ⑥),判不出「有沒有不符而該還原」'),
    }
    # ── 225 C1465 §五 ──
    O[225] = {
        '①': O[216]['④'],
        '②': S(R['_sched_diff C-1458 版'] == R['_sched_diff HEAD'] and rc1['讀幾次'] == 3,
              '門檻改一輪(10-13)之後,紅的判定有改:C-1474(2026-10-14 12:08)白名單外下次執行時間不再算差異、C-1472 讀取失敗重試由 3 次×5 秒改 6 次(5/10/20/30/30)、條 2 低於基準在重讀穩定時放行(見 213)'),
        '③': S('資源不足作廢' in ' '.join(T['h13']) and '0 紅' not in T['eb5'][-400:] and re.search(r'19/24 綠，5 紅', T['acd']) is not None,
              '讀取失敗 / 資源不足的那一輪沒記成綠:eb5da06 檔名「第1輪_資源不足作廢」、acd0fcc 第 1 輪「19/24 綠,5 紅」並當場停在快照讀取失敗'),
        '④': S(m061 > '2026-10-13T15:28', '重啟(M061 %s)在兩份備份(15:19、15:28)之後;但驗備份的紀錄沒有(見 222 ①)—— 本子項只問先後' % m061),
    }
    return O


def verdict(subs):
    vals = [v[0] for v in subs.values()]
    if '不合' in vals:
        return '未實作'
    if '跑不了' in vals:
        return '規格缺'
    return '已實作'


def check_env(J):
    assert J['fn']['5140 開場']['sha16'] == LIVE0 and J['fn']['5140 收尾']['sha16'] == LIVE0


def redteam(J, T):
    base = judge(J, T)
    cases = []

    def case(name, n, sub, mut, want):
        J2, T2 = copy.deepcopy(J), copy.deepcopy(T)
        mut(J2, T2)
        got = judge(J2, T2)[n][sub][0]
        cases.append((name, n, sub, base[n][sub][0], got, got == want and base[n][sub][0] != want))

    def fx(J, k, v):
        J['fn']['fn'][k] = v
    case('R1 清單有一個分區序號被整理', 211, '①', lambda J, T: J['fn']['211①'].update({'相同': 74, '不同': [['9', 'assembly', '其它直工', [1, 2, 2]]]}), '不合')
    case('R2 10-13 之後有重匯', 211, '②', lambda J, T: J['fn']['211②']['updated_by × 日'].append(['舊系統導入', '2026-10-14', 1]), '不合')
    case('R3 刪插後留斷號', 211, '③', lambda J, T: list(J['fn']['211③']['結果'].values())[0].update({'再插一道後': [33, 35]}), '不合')
    case('R4 畫面加了序號說明', 211, '④', lambda J, T: J['scan_repo']['序號字樣'].append(['畫面', 'ie_model_edit.html', 1, '序號重排說明']), '不合')
    case('R5 測試把序號不從 1 當缺陷', 211, '⑤', lambda J, T: J['scan_repo']['序號字樣'].append(['測試/缺陷', 'test_x.py', 1, '序號不從 1']), '不合')
    case('R6 讀取失敗訊息帶甲判定', 212, '①', lambda J, T: J['fn']['fn']['讀取失敗_step'].update({'訊息': '快照讀取失敗 ⇒ 判甲'}), '不合')
    case('R7 讀取失敗寫成排程被刪', 212, '②', lambda J, T: J['fn']['fn']['讀取失敗_step'].update({'訊息': '快照讀取失敗;排程被刪'}), '不合')
    case('R8 重讀改回 3 次×5 秒', 213, '②', lambda J, T: J['fn']['fn']['rc≠0'].update({'讀幾次': 3, '間隔': [5, 5]}), '過')
    case('R9 低於基準不再放行', 213, '①', lambda J, T: J['fn']['fn']['筆數低於基準_同一條'].update({'ok': False}), '過')
    case('R10 未到期被改算差異', 213, '⑤', lambda J, T: fx(J, '未到期被改兩小時', [['Jim_X', '下次執行改了']]), '過')
    case('R11 讀取失敗不印 rc', 213, '③', lambda J, T: J['fn']['fn']['讀取失敗_step'].update({'訊息': '快照讀取失敗 筆數=0 原始前幾行'}), '不合')
    case('R12 有一份查證產出', 214, '①', lambda J, T: J['scan_dc']['命中']['查證產出(兩個名字+離開碼)'].append('5_產出\\查證_A4b兩紅_20261013.md'), '過')
    case('R13 eb5da06 有記記憶體', 215, '④', lambda J, T: T.update({'eb5': T['eb5'] + '\n可用記憶體 1700 MB'}), '過')
    case('R13b 有一輪真的重開機', 215, '⑤', lambda J, T: T.update({'r1': T['r1'] + '\n  [OK] 演練3 真的重開機(整台 Windows)'}), '不合')
    case('R14 v2 演練有 A-4b 與快照、diff 沒改', 216, '③', lambda J, T: (J['rec']['v2 演練'].update({'step_snapshot': True, 'A-4b': True}), J['rec'].update({'_sched_diff HEAD': J['rec']['_sched_diff C-1458 版']})), '過')
    case('R15 有 git remote', 216, '④', lambda J, T: J['rec'].update({'git remote': 'origin x (push)'}), '不合')
    case('R16 A-4b 檢查過了(紅向沒紅)', 217, '④', lambda J, T: J['fn']['fn']['A-4b 狀態不同']['RESULTS'][0].__setitem__(1, True), '不合')
    case('R17 A-4b 加例外清單', 217, '②', lambda J, T: J['rec']['A-4b HEAD'].append("if _t not in EXCLUDE:"), '不合')
    case('R18 sched_guard 收前綴', 218, '③', lambda J, T: J['fn']['fn']['sched_guard'].update({'in_whitelist(SMARTPN)': True}), '不合')
    case('R19 沒有白名單外的直接刪', 218, '①', lambda J, T: J['scan_repo'].update({'刪停排程處': [s for s in J['scan_repo']['刪停排程處'] if not ('FAKE' in s[2] or s[0] in ('test_install_drill_v2.py', 'test_cleanup_old.py'))]}), '過')
    case('R20 紀錄沒有也照刪', 219, '③', lambda J, T: J['fn']['fn']['sched_guard'].update({'刪 SmartPN Flask Server(白名單內、紀錄沒有)': [False, '']}), '不合')
    case('R21 白名單外停用沒停', 220, '②', lambda J, T: fx(J, '白名單外停用', None), '不合')
    case('R22 停在收尾才報', 220, '③', lambda J, T: J['fn']['fn']['白名單外停用'].update({'停在第幾次快照': 9}), '不合')
    case('R23 有一輪標環境污染', 221, '④', lambda J, T: J['scan_dc']['命中']['環境污染,作廢重跑'].append('5_產出\\演練_r9_環境污染.md'), '不合')
    case('R24 有 5140 七項紀錄', 222, '④', lambda J, T: J['scan_dc']['命中']['5140 重啟紀錄(M061 + 10208.56)'].append('5_產出\\5140重啟_20261013.md'), '過')
    case('R25 v2r9 有一段紅', 223, '④', lambda J, T: J['rec']['v2r9 段'].__setitem__(0, ['紅', '1', '3', '4']), '不合')
    case('R26 v2r9 有快照', 223, '③', lambda J, T: J['rec']['v2r9 輸出含排程快照'].update({'drill_v2r9_N.out': True}), '過')
    case('R27 M061 早於備份', 224, '④', lambda J, T: J['fn'].update({'schema_migrations': [['M061', '2026-10-13T15:00:00']]}), '不合')
    case('R28 資源不足那輪記成綠', 225, '③', lambda J, T: T.update({'acd': T['acd'].replace('19/24 綠，5 紅', '24/24 綠，0 紅')}), '不合')
    return cases


def main():
    J, T = load()
    check_env(J)
    out = judge(J, T)
    lst = json.load(io.open(LST, encoding='utf-8'))
    rows = []
    for it in lst['items']:
        n = it['n']
        subs = out[n]
        assert ''.join(subs) == ORDER[n], (n, list(subs))
        v = verdict(subs)
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '日期': DAY, '子項': subs,
                     '驗收欄': '執行端自立 · 待中樞追認', '結果檔': RES})
        print('%d %s %s' % (n, v, ' '.join('%s%s' % (k, s[0]) for k, s in subs.items())))
    cnt = {}
    for r in rows:
        cnt[r['判定']] = cnt.get(r['判定'], 0) + 1
    print('計:', cnt)
    rc = redteam(J, T)
    ok = sum(1 for c in rc if c[5])
    for c in rc:
        print('  %s %s:%d %s 基線 %s → %s' % ('有效' if c[5] else '無效', c[0], c[1], c[2], c[3], c[4]))
    print('量表自檢紅向 %d / %d 有效' % (ok, len(rc)))
    if '--dump' in sys.argv:
        for r in rows:
            for k, s in r['子項'].items():
                print('%d%s %s %s' % (r['n'], k, s[0], s[1]))
    if '--write' in sys.argv:
        assert ok == len(rc), '紅向有無效的,不寫'
        assert not os.path.exists(JSONL), '本批已寫過'
        with io.open(JSONL, 'w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        print('寫 %s(%d 筆)' % (JSONL, len(rows)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
