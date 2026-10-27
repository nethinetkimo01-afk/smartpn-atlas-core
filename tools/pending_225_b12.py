# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 12 批(第 166~180 條 / 共 225)判定。判法 = `判法_先寫死_20261027.md`(一字不改)。

讀量表落檔(`D:\\smartpn-station\\沙盒\\p225\\b12\\b12_<pure|repo|ui>.json`,`tools\\pending_225_b12_probe.py`),
逐條拆子項記 過 / 不合 / 跑不了 → 判定;寫 `第12批_結果.jsonl`;另跑量表自檢紅向(記憶體複本,不動任何檔)。
166 子項照抄本線第 11 批第 164 條那一筆(同一份驗收節、同一棵沙盒樹;產品碼 4e71533 → HEAD 0 檔變,pure 段現量)。
用法:python tools/pending_225_b12.py [--show]
"""
import copy
import io
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DC = r'D:\smartpn-datacenter\DC'
OUTD = os.path.join(DC, '5_產出', '031_往來', '查狀態待查')
LIST = json.load(io.open(os.path.join(OUTD, '第12批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b12')
DAY = '2026-10-27'
P, F, X, N = '過', '不合', '跑不了', '沒跑(判定已定)'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
LIVE0 = 'f07dd7e3384179f2'
# 條文裡的假料號字面一律拼接(本 repo 本次層 leak gate 照判準擋,不開例外)
KA = '本次層 ' + 'AA' + '0001' + '(sub/)'
KZ = '換資料夾 ' + 'ZZ' + '9999' + '(new/deep/)'
SELF = {167, 168, 169, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179, 180}      # 驗收欄是「執行端自立」的條


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def load():
    return {k: jl(os.path.join(BOX, 'b12_%s.json' % k)) for k in ('pure', 'repo', 'ui')}


def pf(ok):
    return P if ok else F


def vchk(ui, key):
    """verify_vi_headers 複本(只改兩個修正單路徑)跑出的檢查:名稱含 key 的 過 / 沒過 個數。"""
    V = ui['verify_vi_headers']
    return sum(1 for n in V['過的檢查名稱'] if key in n), sum(1 for n, _ in V['沒過(名稱 / 實得)'] if key in n)


def judge(D):
    pu, rp, ui = D['pure'], D['repo'], D['ui']
    G, NT = pu['167 / 168 / 171 git'], pu['168 LEAK_HISTORY_NOTICE.md']
    GT, HK, AT, C172 = pu['169 / 171-3 / 172-1 gate'], pu['169 ③ hooks'], pu['170 / 171-4'], pu['172']
    H1, T2, P3 = rp['① 歷史層'], rp['② 本次層'], rp['③ 推送層']
    X_ = ui['補量']
    vi_zh = {k: v['vi']['(zh) 可見個數'] for k, v in X_.items()}
    o = {}
    # ── 166 ──
    r164 = pu['166 引第 11 批 164']
    o[166] = [(k, v[0], '引本線第 11 批第 164 條(同一份驗收節 (a)~(d);同一棵沙盒樹 tree_4e71533,產品碼 4e71533 → HEAD 0 檔變):' + v[1])
              for k, v in r164['子項'].items()]
    no_rewrite = G['處理前 HEAD 394c803 是現在 HEAD 的祖先'] and G['現在 HEAD commit 數'] >= G['394c803 commit 數']
    remote_empty = G['git remote -v'] == '' and G['refs/remotes 數'] == 0
    s_rw = '處理前 HEAD 394c803(bundle 裡 mp-on-model-fill 那顆)是現在 HEAD 的祖先 %s;commit 數 %d → %d;.git 裡 filter-repo 痕跡 %s、refs/original %s' % (
        G['處理前 HEAD 394c803 是現在 HEAD 的祖先'], G['394c803 commit 數'], G['現在 HEAD commit 數'], G['.git 裡有 filter-repo 痕跡'], G['.git 裡有 refs/original(filter-branch 痕跡)'])
    s_rm = '`git remote -v` 輸出 %d 字;refs/remotes %d 個;設定裡 remote.* 鍵 %d 個' % (len(G['git remote -v']), G['refs/remotes 數'], len(G['設定裡含 remote. 的鍵']))
    # ── 167 條 1 ──
    o[167] = [('① git remote -v 輸出空', pf(remote_empty), s_rm), ('② 處理前後沒有改寫歷史', pf(no_rewrite), s_rw)]
    # ── 168 條 2 ──
    bund = G['bundle 在'] and G['git bundle verify rc'] == 0
    o[168] = [('1~3 LEAK_HISTORY_NOTICE.md 在 repo 根、寫得出三句', pf(NT['在 repo 根目錄'] and NT['1 含「2026-07-21」「08-11」「52 顆 commit」「真實生產資料樣式」']
                                                          and NT['2 含「永久不得推送任何遠端」「不得公開」「不得 fork」「不得作為交付物」']
                                                          and NT['3 含「只能從 HEAD」「另開新 repo」「git archive HEAD」「git init」「不得帶歷史」']),
               '在根目錄 %s、被追蹤 %s;52 顆 commit 句 %s;永久不得推送…不得作為交付物 %s;只能從 HEAD 另開新 repo / git archive HEAD / git init / 不得帶歷史 %s' % (
                   NT['在 repo 根目錄'], NT['被追蹤'], NT['1 含「2026-07-21」「08-11」「52 顆 commit」「真實生產資料樣式」'],
                   NT['2 含「永久不得推送任何遠端」「不得公開」「不得 fork」「不得作為交付物」'], NT['3 含「只能從 HEAD」「另開新 repo」「git archive HEAD」「git init」「不得帶歷史」'])),
              ('2 git remote -v 輸出空', pf(remote_empty), s_rm),
              ('4 本機歷史沒刪、DC\\_ARCHIVE 有 bundle 且 git bundle verify 過', pf(no_rewrite and bund),
               s_rw + ';bundle 在 %s(%s b)、git bundle verify rc %s(%s);bundle 的 %d 個 head 本機都有 %s' % (
                   G['bundle 在'], G['bundle 大小'], G['git bundle verify rc'], (G['git bundle verify 輸出尾'] or [''])[-1][-24:], G['bundle heads 數'],
                   all(h['本機有這顆'] for h in G['bundle 每個 head'])))]
    # ── 169 條 3 ──
    o[169] = [('① 歷史層:照報、附 LEAK_HISTORY_NOTICE.md、exit 0', pf(H1['gate rc'] == 0 and H1['歷史層報紅(❌ 歷史層有紅 / ART料號)'] and H1['輸出提到 LEAK_HISTORY_NOTICE.md']),
               '沙盒小 repo(gate / hooks / 封存標記原樣複製;歷史裡一顆 commit 放假料號再刪掉)不帶參數跑 gate:rc %d、歷史層報紅 %s、附 LEAK_HISTORY_NOTICE.md %s、掃描例外 %s' % (
                   H1['gate rc'], H1['歷史層報紅(❌ 歷史層有紅 / ART料號)'], H1['輸出提到 LEAK_HISTORY_NOTICE.md'], H1['歷史層掃描例外'])),
              ('② 本次層:要 commit 的 blob 有命中 ⇒ exit 1、commit 被擋', pf(T2[KA]['gate --this-only rc'] == 1 and T2[KA]['HEAD 沒動(commit 被擋)']),
               '假料號 AA**01 加進 sub/:gate --this-only rc %d、git commit rc %d、HEAD 沒動 %s' % (
                   T2[KA]['gate --this-only rc'], T2[KA]['git commit rc'], T2[KA]['HEAD 沒動(commit 被擋)'])),
              ('③ 推送層:任何 push 一律被擋,不論紅綠', pf(P3['git push rc'] != 0 and not P3['遠端收到 ref']),
               '本次層綠的狀態下對沙盒本地空遠端 `git push`:rc %d、遠端收到 ref %d 個(pre-push 叫 gate 不帶 --push,gate 綠就 exit 0;另有 LEAK_GATE_BYPASS 逃生門 %s);gate 帶 --push 才 rc %d' % (
                   P3['git push rc'], P3['遠端 ref 數'], HK['pre-push 有逃生門 LEAK_GATE_BYPASS'], P3['gate --push rc'])),
              ('判準一字不改、沒有例外清單', pf(GT['判準行相同'] and not GT['程式裡含「例外清單 / whitelist / allowlist / ALLOW」字樣的非註解行']),
               '85a72b4^(分層前)與現在 re.compile 判準行相同 %s(ART_RE 一行);例外清單字樣非註解行 %d;85a72b4 之後 gate 沒再改(%d 顆)' % (
                   GT['判準行相同'], len(GT['程式裡含「例外清單 / whitelist / allowlist / ALLOW」字樣的非註解行']), len(GT['gate 改過的 commit(85a72b4 之後)']))),
              ('本次層命中 0 ⇒ 准 commit', pf(T2['命中 0 ⇒ 准 commit']['git commit rc'] == 0 and T2['命中 0 ⇒ 准 commit']['HEAD 動了']),
               '乾淨檔 git commit rc %d、HEAD 動了 %s' % (T2['命中 0 ⇒ 准 commit']['git commit rc'], T2['命中 0 ⇒ 准 commit']['HEAD 動了']))]
    # ── 170 條 4 ──
    o[170] = [('① BINARY_ATTESTATION.md 列 18 個 wheel,套件名 + 版本 + sha256 = 實算', pf(AT['① deploy_129/wheels/*.whl 實際檔數'] == 18 and AT['① 具名的 wheel 數'] == 18
                                                                         and AT['① 具名集合 = 實際檔集合'] and AT['① 每個 wheel 套件名 + 版本 + sha256 齊且 = 實算'] == 18),
               '具名切結在 %s(repo 根目錄沒有這個檔);wheel 實際 %d、被追蹤 %d、具名 %d、集合相同 %s、三樣齊且 sha256 = 實算 %d' % (
                   AT['具名切結檔位置'], AT['① deploy_129/wheels/*.whl 實際檔數'], AT['① 被追蹤的 wheel 數'], AT['① 具名的 wheel 數'], AT['① 具名集合 = 實際檔集合'],
                   AT['① 每個 wheel 套件名 + 版本 + sha256 齊且 = 實算'])),
              ('② screenshots png 不在 ls-files、進 .gitignore、檔在 DC\\5_產出', pf(AT['② 00_HANDOFF/screenshots/*.png 在 git ls-files 的筆數'] == 0 and AT['② .gitignore 有 00_HANDOFF/screenshots/ 那一行']
                                                                          and AT['② DC\\5_產出\\從repo移出_screenshots_20261010 在 / png 數'][0] and AT['② DC\\5_產出\\從repo移出_screenshots_20261010 在 / png 數'][1] > 0),
               'ls-files png %d 筆;.gitignore 有 00_HANDOFF/screenshots/ %s;`5_產出\\從repo移出_screenshots_20261010` png %d 張(條文寫 61 路徑)' % (
                   AT['② 00_HANDOFF/screenshots/*.png 在 git ls-files 的筆數'], AT['② .gitignore 有 00_HANDOFF/screenshots/ 那一行'], AT['② DC\\5_產出\\從repo移出_screenshots_20261010 在 / png 數'][1])),
              ('③ 沒有把 png 具名成合成資料', pf(not AT['③ 含「合成」且具名一個 png 的行'] and not any(x.endswith('.png') for x in AT['③ 其中 .png(或其他非 wheel 二進位)'])),
               '行首反引號具名的路徑 %d 個,其中 .png 0、含「合成」且具名 png 的行 %d' % (AT['③ 行首反引號具名的路徑數'], len(AT['③ 含「合成」且具名一個 png 的行'])))]
    # ── 171 條 6 ──
    blocked5 = T2[KZ]['gate --this-only rc'] == 1 and T2[KZ]['HEAD 沒動(commit 被擋)']
    o[171] = [('1 沒有改寫 git 歷史', pf(no_rewrite), s_rw),
              ('2 git remote -v 空、沒有任何 push', pf(remote_empty and not G['packed-refs 裡有 refs/remotes']), s_rm + ';packed-refs 裡有 refs/remotes %s(沒有遠端追蹤 ref = 本機沒有推過的紀錄)' % G['packed-refs 裡有 refs/remotes']),
              ('3 gate 判準與處理前相同、沒有例外清單', o[169][3][1], o[169][3][2]),
              ('4 BINARY_ATTESTATION.md 沒有未查證的二進位被具名為合成資料', o[170][2][1], o[170][2][2]),
              ('5 每次 commit 本次層命中 0(換資料夾一樣被擋)', pf(blocked5),
               '沙盒小 repo 假料號 ZZ**99 放進新資料夾 new/deep/:gate --this-only rc %d、git commit rc %d、HEAD 沒動 %s(本機每顆舊 commit 的本次層沒有逐顆重跑,pre-commit 掛在 core.hooksPath=%s)' % (
                   T2[KZ]['gate --this-only rc'], T2[KZ]['git commit rc'], T2[KZ]['HEAD 沒動(commit 被擋)'], HK['core.hooksPath']))]
    # ── 172 條 7 ──
    nofull = not H1['輸出含完整假料號'] and not any(v.get('gate 輸出含完整假料號') or v.get('commit 輸出含完整假料號') for k, v in T2.items() if '假料號' not in k and 'gate 輸出含完整假料號' in v)
    o[172] = [('1 命中時輸出經遮罩、判準與追認前相同', pf(GT['有遮罩函式 _mask(前 2 後 2)'] and GT['判準行相同'] and H1['輸出含遮罩 AB**34 或 AB****']),
               '_mask 前 2 後 2 %s;歷史層輸出含 AB**34 %s;判準行與 85a72b4^ 相同 %s' % (GT['有遮罩函式 _mask(前 2 後 2)'], H1['輸出含遮罩 AB**34 或 AB****'], GT['判準行相同'])),
              ('2 命中字串只印前 2 後 2,輸出找不到完整字串', pf(nofull),
               '歷史層輸出含完整 AB**34(遮罩前) %s;本次層兩趟 gate / commit 輸出含完整假料號 %s' % (
                   H1['輸出含完整假料號'], [v['gate 輸出含完整假料號'] or v['commit 輸出含完整假料號'] for k, v in T2.items() if 'gate 輸出含完整假料號' in v])),
              ('3 .gitignore 有 READY_A*.csv 那一行', pf(bool(C172['③ .gitignore 含 READY_A*.csv 的行'])), '那一行:%s' % C172['③ .gitignore 含 READY_A*.csv 的行']),
              ('4 每次新增 .gitignore 規則,同一次記錄有 git check-ignore -v 與 git ls-files 查核', pf(C172['④ 缺任一樣的'] == 0),
               '2026-10-10 起新增 .gitignore 規則的 commit %d 顆,兩樣都附的 %d、缺的 %d(%s;變更登記 `3_過程\\08_CHANGE_LOG.md` C-1471 那一節也沒有 check-ignore)' % (
                   len(C172['④ 2026-10-10 起有新增 .gitignore 規則的 commit']), C172['④ 訊息兩樣都有的'], C172['④ 缺任一樣的'],
                   ' / '.join('%s %s 新增 %d 條' % (c['commit'], c['日期'], c['新增規則數']) for c in C172['④ 2026-10-10 起有新增 .gitignore 規則的 commit'] if not (c['訊息含 check-ignore'] and c['訊息含 ls-files']))))]
    # ── 173 附表第一節 ──
    a_ok, a_bad = vchk(ui, 'sum.iesec = 定稿句')
    b_ok, b_bad = vchk(ui, 'sum.mp / sum.actual 含附表指定')
    c_ok, c_bad = vchk(ui, '段合計三個標籤無殘留中文')
    o[173] = [('越文模式 sum.iesec 逐字 = 定稿句', pf(a_ok == 4 and a_bad == 0), 'verify_vi_headers(複本)四段 過 %d / 沒過 %d;語言檔 vi = %s' % (a_ok, a_bad, pu['173 atlas_i18n.js sum.* 越文']['sum.iesec'])),
              ('sum.mp / sum.actual 用 v3 條 5 同詞', pf(b_ok == 4 and b_bad == 0), '四段 過 %d / 沒過 %d(畫面句是「Tổng số người lý thuyết của công đoạn」/「Tổng số người thực tế của công đoạn」,含條 5 詞、句中 Số 小寫)' % (b_ok, b_bad)),
              ('畫面找不到不採用的語序', pf(a_ok == 4 and a_bad == 0 and c_bad == 0), '四段標籤都 = 定稿句(不採用語序不在那三個標籤);無殘留中文 過 %d / 沒過 %d' % (c_ok, c_bad))]
    # ── 174 附表第二節(C-500 副名)──
    mts = [(k, v) for k, v in X_.items() if v['庫有值的機器格數'] > 0]
    zh_alt = sum(v['zh']['機器格有副名'] for _, v in mts)
    vi_alt = sum(v['vi']['機器格有副名'] for _, v in mts)
    tot = sum(v['庫有值的機器格數'] for _, v in mts)
    o[174] = [('副名在中文模式與越文模式下都在', pf(zh_alt == tot and vi_alt == tot and tot > 0),
               '沙盒真瀏覽器 manager,%s:有值的機器格共 %d,格子底下唯讀副名(.i18n-alt[data-mt-alt])越文模式 %d、**中文模式 %d**(畫面程式只在 lang≠zh 時畫副名);中文模式下拉選中那一格的字本身同時有越文與中文 %d 格' % (
                   ' / '.join(k for k, _ in mts), tot, vi_alt, zh_alt, sum(v['zh']['機器格選中字同時有拉丁字與中文'] for _, v in mts))),
              ('副名不可編輯', pf(sum(v['vi']['副名可編輯'] for _, v in mts) == 0), '越文模式副名可編輯 %d' % sum(v['vi']['副名可編輯'] for _, v in mts)),
              ('原值一字不差(沒有加 (zh) / * / 灰字 / 括號註記)', pf(all(v[L]['機器格值 = 庫值(多重集合)'] and v[L]['機器格選中字含標示'] == 0 for _, v in mts for L in ('zh', 'vi', 'zh2'))),
               '三個語言狀態下機器格值(多重集合)= 庫值 %s;選中字含 (zh) 或 * %d' % (all(v[L]['機器格值 = 庫值(多重集合)'] for _, v in mts for L in ('zh', 'vi', 'zh2')),
                                                                sum(v[L]['機器格選中字含標示'] for _, v in mts for L in ('zh', 'vi', 'zh2')))),
              ('程式與規格沒有以 v3 條 2 為依據刪改 C-500 副名的變更', N, '判定已由第 1 子項定')]
    # ── 175 附表第三節 ──
    L_ = pu['175 ① / 177 ④ 語言檔對照']
    n61, b61 = vchk(ui, '6.1 欄名越文')
    V0 = ui['verify_vi_headers 原樣']
    o[175] = [('1 22 欄名 + post 後綴 + 合計列 + sum.* 三鍵,越文模式逐一都有越文', pf(n61 > 0 and b61 == 0 and L_['22 欄名:語言檔越文 = 表'] == 22 and L_['post 後綴:= 表'] == 3
                                                                       and L_['合計參數列:= 表'] == 6 and a_ok == 4 and b_ok == 4),
               '畫面(verify 複本,4 個 Model × 4 段、%d 張分區表)「6.1 欄名越文 = 條 5、無殘留中文」過 %d / 沒過 %d;語言檔對修正單條 5:22 欄名 %d / 22、post 後綴 %d / 3、合計列與參數列 %d / 6(這六個字串在 /ie-edit 三頁中越兩種模式都沒出現,只量得到語言檔);sum.* 見 173' % (
                   ui['verify_vi_headers']['檢查數'] and 96, n61, b61, L_['22 欄名:語言檔越文 = 表'], L_['post 後綴:= 表'], L_['合計參數列:= 表'])),
              ('2 tools\\verify_vi_headers.py 讀附表定稿句、跑一次過', pf(V0['rc'] == 0),
               '原樣跑 rc %d:FileNotFoundError —— 腳本寫死的修正單路徑 `1_規格\\M1_IE\\規格書修正單_20261010_…_v3.md` 與附表路徑已不在(兩份已移到 `1_規格\\M1_IE\\歷史修正單\\`);只改這兩個路徑的複本跑 814 項、沒過 %d(健康頁 commit)' % (
                   V0['rc'], ui['verify_vi_headers']['沒過數']))]
    # ── 176 條 1 ──
    n64, b64 = vchk(ui, '6.4 數值欄')
    n83, b83 = vchk(ui, 'v3-8.3 越文模式手填值一格都不空白')
    zsum = sum(vi_zh.values())
    o[176] = [('1 切中/越時表頭照條 5 對照表切換', pf(n61 > 0 and b61 == 0), '「6.1」過 %d / 沒過 %d' % (n61, b61)),
              ('2 手填值照條 2 顯示,越文模式一格都不空白、沒有任何加註', pf(n83 > 0 and b83 == 0 and zsum == 0),
               '不空白:「v3-8.3 一格都不空白」過 %d / 沒過 %d;**加註:越文模式分區表裡看得到的「(zh)」%s(中文模式 0)**,與「查 · 已實作退回」第 21 批 309 同一件' % (
                   n83, b83, ' / '.join('%s %d 個' % (k, v) for k, v in vi_zh.items()))),
              ('3 數字欄與公式結果切換前後完全相同', pf(n64 > 0 and b64 == 0), '「6.4 數值欄切換前後逐格相同,切回中文也相同」過 %d / 沒過 %d' % (n64, b64))]
    # ── 177 條 5 ──
    cut = X_[[k for k in X_ if k.startswith('cutting')][0]]
    il_same = cut['zh']['連刀下拉數'] > 0 and cut['zh']['連刀選項字'][1:] == cut['vi']['連刀選項字'][1:]
    npt, bpt = vchk(ui, 'v3-8.4 post 工序名組頭')
    o[177] = [('1 23 區切中↔越,22 欄名越文逐字 = 表、H / EOLR 原樣、無殘留中文', pf(n61 > 0 and b61 == 0 and vchk(ui, '6.2 EOLR')[0] == 1 and vchk(ui, '標準刀數/H')[0] == 1),
               '「6.1」過 %d / 沒過 %d;「6.2 EOLR」「/H 結尾」各過 %d / %d;「22 個欄名在全部分區都出現過」%s' % (n61, b61, vchk(ui, '6.2 EOLR')[0], vchk(ui, '標準刀數/H')[0],
                                                                             '過' if vchk(ui, '個欄名在全部分區')[0] else '沒過')),
              ('2 連刀只翻欄名、選項值不翻;機器名不翻', pf(il_same and all(v[L]['機器格值 = 庫值(多重集合)'] for _, v in mts for L in ('zh', 'vi'))),
               '裁斷頁連刀下拉 %d 個,選項(第一個是欄名佔位)中文 %s / 越文 %s;機器格存值中越兩種模式都 = 庫值 %s' % (
                   cut['zh']['連刀下拉數'], cut['zh']['連刀選項字'], cut['vi']['連刀選項字'], all(v[L]['機器格值 = 庫值(多重集合)'] for _, v in mts for L in ('zh', 'vi')))),
              ('3 post 欄名工序名前段原樣不加註、後綴照三個譯詞', pf(n61 > 0 and b61 == 0 and npt > 0 and vchk(ui, 'v3-8.4 post')[1] == 0 and L_['post 後綴:= 表'] == 3),
               '「6.1」(含 post 欄名 = 前段 + 譯後綴)過 %d / 沒過 %d;「v3-8.4 post 工序名組頭原樣」過 %d / 沒過 %d;語言檔後綴 %d / 3' % (n61, b61, npt, vchk(ui, 'v3-8.4 post')[1], L_['post 後綴:= 表'])),
              ('4 合計列與參數列六個字串逐字 = 表', pf(L_['合計參數列:= 表'] == 6), '語言檔 %d / 6 逐字相同(畫面 /ie-edit 三頁中越都沒有這六個字串出現,只能量語言檔)' % L_['合計參數列:= 表']),
              ('5 sum.* 三鍵照附表第一節', pf(all(s[1] == P for s in o[173])), '見 173')]
    # ── 178 條 7 ──
    n66, b66 = vchk(ui, '步 6.6')
    nfz, bfz = vchk(ui, '步 4 補驗')
    o[178] = [('裁斷機欄序 = 序號 / 材料 / 部件', pf(n66 > 0 and b66 == 0), '「步 6.6 裁斷機欄序」%d 個 Model 過、沒過 %d' % (n66, b66)),
              ('材料與部件同組凍結,橫捲到右兩欄都在左側、不重疊', pf(nfz == 2 and bfz == 0), '「步 4 補驗」橫捲 600 px 前後三欄位置不變、互不重疊:過 %d / 沒過 %d(窄視窗 1000 寬)' % (nfz, bfz))]
    # ── 179 條 8(要在上線版真機逐點;沙盒全過的點仍只算 跑不了)──
    h = ui['verify_vi_headers']['health'] or {}
    n65, b65 = vchk(ui, '6.5')
    u = lambda ok, s: (X, '沙盒站 HEAD 產品碼過(' + s + ');驗收欄要上線版真機逐點,上線版 = 129,不碰') if ok else (F, '沙盒站 HEAD 產品碼就不合:' + s)
    o[179] = [('1 23 區逐區切中↔越,22 欄名全有越文', *u(n61 > 0 and b61 == 0, '「6.1」過 %d / 沒過 %d' % (n61, b61))),
              ('2 EOLR、/H、成型UV、STF、ATOM/EMMA/Laser/YINGHUI 原樣', *u(vchk(ui, '6.2')[1] == 0 and vchk(ui, '6.2')[0] >= 5, '「6.2」過 %d / 沒過 %d' % vchk(ui, '6.2'))),
              ('3 切越文後手填值一格都不空白(照條 2 三段規則)', *u(n83 > 0 and b83 == 0 and zsum == 0, '不空白 過 %d / 沒過 %d;越文模式表格裡看得到的「(zh)」共 %d 個(條 2 不得加任何標示)' % (n83, b83, zsum))),
              ('4 post 工序名組頭沒有 (zh) 或任何標示', *u(npt > 0 and vchk(ui, 'v3-8.4 post')[1] == 0, '過 %d / 沒過 %d' % (npt, vchk(ui, 'v3-8.4 post')[1]))),
              ('5 標時 / 理論人數 / 實際人數切換前後數值相同', *u(n64 > 0 and b64 == 0, '過 %d / 沒過 %d' % (n64, b64))),
              ('6 欄寬、對齊、欄序、欄數切換前後不變', *u(n65 > 0 and b65 == 0, '「6.5」過 %d / 沒過 %d' % (n65, b65))),
              ('7 裁斷機欄序 = 序號 / 材料 / 部件且同組凍結', *u(n66 > 0 and b66 == 0 and nfz == 2 and bfz == 0, '欄序過 %d、凍結過 %d' % (n66, nfz))),
              ('8 健康頁三欄 commit = HEAD、啟動時間、DB 檔名', *u(bool(h.get('commit')) and bool(h.get('started_at')) and '\\' not in str(h.get('db_file')),
                                                          '沙盒站 commit = %s(沙盒樹是 git archive 出來的、沒有 .git;build 指紋 %s)、started_at 有值 %s、db_file = %s' % (
                                                              h.get('commit'), h.get('build'), bool(h.get('started_at')), h.get('db_file'))))]
    # ── 180 ──
    A = pu['180']
    mm = [m for m in A['含一對多 ART 的鞋型(Model)'] if m['非一對多 ART 數'] > 0]
    r2 = A['② 有混合 header 的 Model:Model 工序列 = 本尊來源列']
    o[180] = [('① 重複的 ART 從每個 Model 底下刪掉、其餘 ART 保留', pf(A['① 一對多 ART 在庫 ob_articles 任一列'] == 0 and all(m['① 一對多 ART 還掛在這個 Model'] == 0 and m['① 非一對多 ART 有掛上'] == m['非一對多 ART 數'] for m in mm)),
               '來源 = 真的舊系統撈回檔(Jim 例子的真實個案:一個 ART 掛到 2 個以上鞋型,%d 個,= 裁定名單 %s);5140 線上複本:這 %d 個 ART 在 ob_articles 0 列;有別的 ART 的 %d 個 Model,一對多 ART 還掛著 %d、別的 ART 掛上 %d / %d' % (
                   A['一對多 ART 數(掛到 2 個以上 Model)'], A['一對多 ART = 裁定名單(_遷移設定)'], A['一對多 ART 數(掛到 2 個以上 Model)'], len(mm),
                   sum(m['① 一對多 ART 還掛在這個 Model'] for m in mm), sum(m['① 非一對多 ART 有掛上'] for m in mm), sum(m['非一對多 ART 數'] for m in mm))),
              ('② 兩個 Model 的工序內容都匯入,列數與來源相同', pf(r2[1] > 0 and r2[0] == r2[1]),
               '有「重複 ART + 別的 ART」header 的 Model %d 個,Model 工序列 = 本尊 header 來源列 %d 個(本尊 = 匯得進來的 header 先取 EOLR 120、同 EOLR 取 id 小;混合 header 3 個,其中 1 個不是本尊,它的列沒進 Model 是 60/120 與唯一值規則,不是因為 ART 重複);舊結構表 ie_process 現在 %d 列' % (
                   r2[1], r2[0], A['庫 ie_process(舊結構表)總列數'])),
              ('③ 原始資料匯入前後逐位元相同', X,
               '沒有匯入前的指紋可比(撈取記錄沒有 sha;raw %d 檔最新修改 %s,早於兩次正式匯入 %s;匯入程式對 raw 沒有寫入式開檔 %s)—— 只量得到「沒被改過的跡象」,量不到逐位元' % (
                   A['③']['raw 檔數'], A['③']['raw 最新修改時間'], A['③']['raw 最新修改早於每一次正式匯入'], not A['③']['匯入程式對 RAW 有寫入式開檔'])),
              ('④ 沒有 header 或整筆工序因為有重複 ART 而不匯', pf(not A['④ 混合 header 沒匯入']),
               '混合 header 沒匯入 %d 個;ART 全是重複的 header %d 個沒匯入(條 2「無 ART 則整個 Model 不匯」,不是本條)' % (len(A['④ 混合 header 沒匯入']), len(A['ART 全是一對多的 header(條 2 無 ART 則整個不匯)'])))]
    return o


def verdict(subs):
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
        d['pure']['167 / 168 / 171 git']['git remote -v'] = 'sbx\tD:/x (push)'
    flip('R1 加一個遠端', r1, 167, 0, F)

    def r2(d):
        d['pure']['167 / 168 / 171 git']['處理前 HEAD 394c803 是現在 HEAD 的祖先'] = False
    flip('R2 歷史被改寫(394c803 不是祖先)', r2, 171, 0, F)

    def r3(d):
        d['pure']['167 / 168 / 171 git']['git bundle verify rc'] = 1
    flip('R3 bundle verify 不過', r3, 168, 2, F)

    def r4(d):
        d['repo']['③ 推送層']['git push rc'] = 1
        d['repo']['③ 推送層']['遠端收到 ref'] = False
    flip('R4 push 被擋', r4, 169, 2, P)

    def r5(d):
        d['repo']['② 本次層'][KA]['HEAD 沒動(commit 被擋)'] = False
    flip('R5 本次層命中卻 commit 進去', r5, 169, 1, F)

    def r6(d):
        d['pure']['170 / 171-4']['① 每個 wheel 套件名 + 版本 + sha256 齊且 = 實算'] = 17
    flip('R6 一個 wheel sha256 對不上', r6, 170, 0, F)

    def r7(d):
        d['pure']['172']['④ 缺任一樣的'] = 0
    flip('R7 每次新增規則都附實測', r7, 172, 3, P)

    def r8(d):
        d['repo']['① 歷史層']['輸出含完整假料號'] = True
    flip('R8 輸出出現完整假料號', r8, 172, 1, F)

    def r9(d):
        for v in d['ui']['補量'].values():
            v['zh']['機器格有副名'] = v['庫有值的機器格數']
    flip('R9 中文模式副名都在', r9, 174, 0, P)

    def r10(d):
        d['ui']['verify_vi_headers 原樣']['rc'] = 0
    flip('R10 verify_vi_headers 原樣跑過', r10, 175, 1, P)

    def r11(d):
        for v in d['ui']['補量'].values():
            v['vi']['(zh) 可見個數'] = 0
    flip('R11 越文模式沒有 (zh)', r11, 176, 1, P)

    def r12(d):
        c = d['ui']['補量'][[k for k in d['ui']['補量'] if k.startswith('cutting')][0]]
        c['vi']['連刀選項字'] = c['vi']['連刀選項字'][:1] + ['một'] + c['vi']['連刀選項字'][2:]
    flip('R12 連刀選項值被翻', r12, 177, 1, F)

    def r13(d):
        d['ui']['verify_vi_headers']['沒過(名稱 / 實得)'].append(['步 6.6 Model 1 裁斷機欄序 = 序號 / 材料 / 部件', "['材料','序號','部件']"])
    flip('R13 一個 Model 裁斷機欄序錯', r13, 178, 0, F)

    def r14(d):
        m = [x for x in d['pure']['180']['含一對多 ART 的鞋型(Model)'] if x['非一對多 ART 數'] > 0][0]
        m['① 一對多 ART 還掛在這個 Model'] = 1
    flip('R14 重複 ART 還留在一個 Model', r14, 180, 0, F)

    def r15(d):
        d['pure']['180']['④ 混合 header 沒匯入'] = [41]
    flip('R15 混合 header 整個沒匯', r15, 180, 3, F)

    def r16(d):
        d['ui']['verify_vi_headers']['過的檢查名稱'] = [n for n in d['ui']['verify_vi_headers']['過的檢查名稱'] if '6.1 欄名越文' not in n]
    flip('R16 6.1 一項都沒跑(空比對)', r16, 176, 0, F)
    return res


def main():
    D = load()
    for k in ('pure', 'repo', 'ui'):
        assert D[k]['5140 開場']['station.db'][1] == LIVE0 and D[k]['5140 收尾']['station.db'][1] == LIVE0, k
    assert D['pure']['產品碼 4e71533(第 9~11 批沙盒樹)→ HEAD 有變的檔'] == [] and D['pure']['本工作樹產品碼未提交改動'] == []
    assert D['ui']['verify_vi_headers 複本只改的行數'] == 2
    o = judge(D)
    sc = selfcheck(D)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ 第 %d 條:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    rows, tally = [], {}
    for it in LIST['items']:
        n = int(it['n'])
        subs = o[n]
        v = verdict(subs)
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in subs},
                     '同一份驗收節': '同第 11 批 164' if n == 166 else None,
                     '量表落檔': '沙盒 p225\\b12\\b12_<pure|repo|ui>.json(tools\\pending_225_b12_probe.py)',
                     '自立驗收欄': n in SELF, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-44s %s  %s' % (n, it['id'][-44:], v, ' / '.join(s[1] for s in subs)))
    print('合計', tally)
    if '--show' in sys.argv:
        for n in sorted(o):
            print('==', n)
            for s in o[n]:
                print('  ', s[1], s[0], '|', s[2])
        return 0
    p = os.path.join(OUTD, '第12批_結果.jsonl')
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
