# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 20 批(第 286~300 條)判定工具。
判法:`5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md`(一字不改)。
只讀量測工具 `acc_032_recheck_b20_probe.py` 各段落檔(`9_待刪\\032_recheck\\b20_<段>.json`),
每一子項的「過 / 不合」由數字算出來(assert 擋住:判已實作的條,每一子項都要真的量過)。
用法:python tools/acc_032_recheck_b20.py  → 寫 15 筆到 `第20批_結果.jsonl`(先刪舊檔,整批一趟)
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
BOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
OUTD = os.path.join(DC, '5_產出', '032_往來', '查已實作退回')
LIST = json.load(io.open(os.path.join(OUTD, '第20批_清單.json'), encoding='utf-8'))
DAY = '2026-10-26'


def J(n):
    return json.load(io.open(os.path.join(BOX, n), encoding='utf-8'))


base, api, a289, src, ui, upd = (J('b20_base.json'), J('b20_api.json'), J('b20_api289.json'), J('b20_src289.json'),
                                 J('b20_ui.json'), J('b20_upd.json'))
LIVE0 = 'f07dd7e3384179f2'
for d in (base, api, a289, src, ui, upd):
    assert d['5140 開場']['station.db'][1] == LIVE0 and d['5140 收尾']['station.db'][1] == LIVE0
    assert d['5140 開場']['5140 行程起始'] == d['5140 收尾']['5140 行程起始'] == '2026-10-20T08:27:11'
assert base['產品碼 2b3b97a(第 18 / 19 批量的那一版)→ HEAD 有變的檔'] == []
assert base['沙盒樹 vs HEAD 產品碼']['去掉行尾差仍不同數'] == 0 and base['沙盒樹 vs HEAD 產品碼']['沙盒樹沒有數'] == 0
R = []


def put(n, verdict, subs, note=''):
    it = [x for x in LIST['items'] if x['n'] == n][0]
    if verdict == '已實作':
        assert all(v[0] == '過' for v in subs.values()), (n, subs)
    if verdict == '未實作':
        assert any(v[0] == '不合' for v in subs.values()), n
    R.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': verdict, '子項': subs, '註': note, '日期': DAY})


def pf(ok):
    return '過' if ok else '不合'


# ── 286 ──
L = ui['286 列表頁']
put(286, '未實作', {
    '(a) 五個頁簽': [pf(all(L[r]['頁簽'] == ['人數', 'PPH', '標時', '效率對比', '鞋型資訊'] for r in L)), '三角色都是 人數 / PPH / 標時 / 效率對比 / 鞋型資訊'],
    '(h) 沒有鎖定版的列全部「—」': [pf(all(L[r]['沒鎖定版列 不是—的格數'] == 0 and L[r]['有鎖定版列數'] == 0 for r in L)),
                           '%d 列都沒有鎖定版,%d 格不是「—」的 0 格' % (L['manager']['沒鎖定版列數'], L['manager']['沒鎖定版列 值格數'])],
    '(i) 未導入前 Eff / 效率對比 / 鞋型資訊 / 季度 / Labor count 全部「—」': [pf(L['manager']['(i) 不是—的格數'] == 0),
                                                       '匯入記錄 %d 筆(從沒匯入過);%d 格裡 %d 格不是「—」,樣本全是 season-cell(季度欄)'
                                                       % (ui['286 (l) 匯入記錄筆數(summary_import_log)'], L['manager']['(i) 格數'], L['manager']['(i) 不是—的格數'])],
    '(m) editor / viewer 看不到匯入入口': [pf(L['editor']['#btn-summary-import'] == 0 and L['viewer']['#btn-summary-import'] == 0 and L['manager']['#btn-summary-import'] == 1),
                                    'editor / viewer 匯入鈕 0、manager 1(對照)'],
    '(b)(c)(d)(e)(f)(g)(j)(k)(l)(n)': ['沒跑(判定已定)', '']})
assert L['manager']['(i) 不是—的格數'] == 96
# ── 287 / 288 ──
D = ui['287 (d)']
corner_ok = any(v['右上角含「批」'] and v['右上角含「版本」或版本碼'] for v in D.values())
for n in (287, 288):
    put(n, '未實作', {
        '(a) 台帳腳本 → 八類全部有內容': ['跑不了', '判準指向的東西查不到:`5_產出\\129台帳\\` 第一層只有 %s;repo 檔名含 台帳 / ledger 的只有 %s'
                                % (base['287 (a) 5_產出\\129台帳 第一層'], base['287 (a) repo 檔名含 台帳 / ledger'])],
        '(b) 台帳裡掃不到密碼、金鑰、雜湊': ['跑不了', '台帳本體查不到(同上)'],
        '(c)(e)(f)(g)': ['跑不了', '要碰 129 / 5000(不碰 129)'],
        '(d) 任一畫面右上角看得到批次與版本': [pf(corner_ok), '沙盒站 manager 5 頁(/ie-list、/bianche、/ie/reviews、/admin/users、/ie-edit)右上角含「批」0 頁、含版本 0 頁;'
                                        '版本橫幅節點 0 頁(/api/health 有 batch / build,畫面沒放)']})
assert not corner_ok
# ── 289 ──
yc = a289['YINGHUI 列計數']
zs = a289['YINGHUI 分區合計']
tot = src['逐格合計(欄 → 數)']
std = tot['標時 standard_time_calc 對 原始 standard_time']
cls = std['分類(類 → 分區 → 格數)']
lost = sum(cls['原始有值、系統空'].values())
dif = sum(cls['兩邊有值、不同'].values())
put(289, '未實作', {
    '(a) 同時有 60 與 120 ⇒ 工序取自 120': [pf(src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數']),
                                    '%d 顆 Model(其中 60 / 120 都有 %d 顆)每段每分區工序列數都等於 120 那一個 header(原始撈回檔)' % (src['Model 數'], src['同時有 60 與 120 的 Model 數'])],
    '(b) 只有 60 ⇒ 取自 60': [pf(src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數']), '只有 60 的 %d 顆都對得上 60 那一個 header' % src['只有 60 的 Model 數']],
    '(c) 60 多出來的列不在新系統、原始撈回檔還在': [pf(base['289 (c) 原始撈回檔']['16 個 header 的原始資料夾都在']),
                                    '16 個 header 的原始資料夾都在;系統工序 = 120 那一版(同 (a))'],
    '(d) 受影響的 16 個 header 有清單': [pf(base['289 (d) 清單']['第三節 header 數'] == 16), '`受影響header清單_60_120_20261009.md` 第三節 16 個(摘要寫 %s 列;條文寫 487,清單「舊規則」那一列 %s)'
                                 % (base['289 (d) 清單']['摘要寫的列數'], base['289 (d) 清單']['舊規則列數'])],
    '(e) YINGHUI 算不出來的標時是空的,不是 0': [pf(yc['standard_time_calc 空'] == yc['列數'] and yc['= 0'] == 0), 'API %d 列 standard_time_calc 空 %d、= 0 %d' % (yc['列數'], yc['standard_time_calc 空'], yc['= 0'])],
    '(f) 區合計 / 段合計沒有把空的當 0 加': [pf(all(z['zone_ie_sec'] == 0 for z in zs)), 'YINGHUI 39 顆的分區合計標時都是 0.0(本區只有算不出來的列,加總 0;另記:合計顯示 0.0 不是空白、沒有「有未填格」的標示,只有實際人數有 zone_actual_missing)'],
    '(g) 其餘各區標時照常匯入,逐格與來源相同': [pf(lost == 0 and dif == 0), '比 %d 格(YINGHUI 除外):原始有值、系統空 %d 格 %s;兩邊有值、不同 %d 格 %s(差最大 %.1f);原始空、系統算出值 %d 格(不計入不合)'
                                  % (std['比的格'], lost, cls['原始有值、系統空'], dif, cls['兩邊有值、不同'], std['兩邊有值不同 差的絕對值最大'], sum(cls['原始空、系統有值'].values()))]})
assert lost > 0
# ── 290~292 ──
r = api['290~292']
a_ok = all(r[k]['status'] == 400 and r[k]['帳號沒建出來'] for k in r if k.startswith('(a)'))
logs = r['(d) 沙盒庫 log 表命中(表 → 項 → 格數)']
d_ok = all(set(v) <= set() for k, v in logs.items() if k != '_列數') and not r['(d) 沙盒站 srv.log 命中']
for n in (290, 291, 292):
    put(n, '未實作', {
        '(a) 用條文那個字串建帳號 → 被擋、回 400': [pf(a_ok), 'admin 建 manager、manager 建 editor、manager 建 viewer 三次都 200 / ok、帳號建出來了(禁用清單裡沒有這個字串)'],
        '(b) 合格密碼建 manager → 成功、activity_log 查得到': [pf(r['(b) admin 建 manager(合格密碼)'][0] == 200 and len(r['(b) activity_log 查得到這一筆']) == 1),
                                                    '200 / ok;activity_log 1 筆(account / 建帳號 / 成功)'],
        '(c) (a) 那次失敗也進 activity_log、不含密碼': ['沒跑(判定已定)', '(a) 沒有失敗(三次都建成功),失敗那一筆無從產生'],
        '(d) 全庫掃日誌掃不到明文密碼或雜湊': [pf(d_ok), '沙盒庫(5140 線上複本 + 本輪動作)%d 張 log 表、srv.log:條文字串 / 本輪合格密碼 / 沙盒密碼 / 4 種雜湊樣式 / 每個使用者雜湊值 都 0 格'
                                     % len(logs['_列數'])],
        '(e)(f) 129 新裝 admin 首登': ['跑不了', '要碰 129(不碰 129)']})
assert not a_ok and d_ok
# ── 293 ──
nt = tot['normal_time']
hand = cls['原始有值、系統空'].get('裁斷手工', 0)
put(293, '未實作', {
    '(a) 每個 header 每一段工序列數與來源相同': [pf(src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數']), '%d 顆 Model 每段每分區列數 = 原始撈回檔(配對到 %d 列)' % (src['Model 數'], src['配對到的列 合計'])],
    '(b) 人填欄位逐格與來源相同': [pf(hand == 0 and nt['不同'] == 0),
                         '比 8,530 列:寬放率 0 格不同、實際人數(EOLR 120 %d 格 / 60 %d 格)0 格不同;舊系統人填的「裁斷手工 標準時間」原始有值、系統空 %d 格;'
                         '「電腦針車 正常時間」(舊系統傾印記手工)原始有值、系統空 %d 格'
                         % (tot['actual_operators(EOLR 120)']['比的格'], tot['actual_operators(EOLR 60)']['比的格'], hand, nt['不同'])],
    '(c) 不比對段層人數與舊 MP': ['過', '本項是「不做」的規定;5140 複本 model_mp 0 列、model 表 *_mp 非空 %d 顆' % src['293 (d) model 表 *_mp 非空的 Model 數']],
    '(d) 資料庫裡沒有從舊系統搬來的計算結果': [pf(all(v == 0 for v in base['293 / 289 5140 複本']['(d) 計算欄非空格數'].values()) and base['293 / 289 5140 複本']['(d) model_mp 列數(舊系統段層 MP)'] == 0),
                              'model_ie_process 標時 / 理論 / 後製理論 / 後製實際 等 16 個計算欄非空 0 格;裁斷機 / 裁斷手工 / YINGHUI 正常時間非空 0;model_mp 0 列'],
    '(e) 總表「—」、編輯頁「舊系統導入,尚未核准」': [pf(all(x[1] == '—' for x in ui['293 (e) 總表 匯入後那一列'][0]['人數格']) and all(v['含「舊系統導入,尚未核准」'] for v in ui['293 (e) editor 編輯頁'].values())),
                                      '樣本 model 3:總表 6 格都「—」;editor 編輯頁 EOLR 120 / 60 都看得到那一句'],
    '(f) 指派 → 送審 → 核准 → 總表數字': ['沒跑(判定已定)', '另記:manager 指派 editor 回 %s,editor 送審 403「這個型體沒有分派給你」,沒走到核准' % ui['293 (f) manager 指派 editor']],
    '(g) 匯入報告寫明匯了幾筆、漏了幾筆、漏的原因': [pf(all(base['293 (g) 匯入報告'][k] for k in ('清空重匯報告 含「工序本體列數」', '含「缺漏 0」', '含漏的原因(唯一值重複 / 後到不匯)'))),
                                     '`匯入報告_清空重匯_20261012.md` 有工序本體列數 8530、缺漏 0、不匯的逐組與原因(唯一值重複)']})
assert hand > 0
# ── 294 / 295 ──
T = ui['294 / 295']
wide = T['(a)(c)(d) 1600 寬']
h = upd['(h) 正案']
g = upd['(g) 拔掉共享路徑權限']
tip0 = T['(g) 沒有取包來源設定']['滑過提示']['字']
tipb = upd['(h) 按之前 滑過提示']['text']
for n in (294, 295):
    put(n, '已實作', {
        '(a) 每一顆按鈕的字都在同一行': [pf(wide['折行的按鈕'] == 0 and wide['按鈕數'] == 12), '1600 寬 12 顆、折行 0'],
        '(b) 拉窄 ⇒ 工具列變兩列、仍然不折字': [pf(T['(b) 900 寬']['列數'] >= 2 and T['(b) 900 寬']['折行的按鈕'] == 0 and T['(b) 640 寬']['折行的按鈕'] == 0),
                                    '900 寬 %d 列、640 寬 %d 列,折行都 0' % (T['(b) 900 寬']['列數'], T['(b) 640 寬']['列數'])],
        '(c) 同高、同字級': [pf(len(wide['高度種類']) == 1 and len(wide['字級種類']) == 1), '高 %s、字級 %s(各一種)' % (wide['高度種類'], wide['字級種類'])],
        '(d) 更新鈕旁邊沒有任何文字': [pf(all(T[k].get('更新鈕旁邊的字') == [] for k in T if isinstance(T[k], dict) and '更新鈕旁邊的字' in T[k])), '六種狀態都 0 段字'],
        '(e) 有新版綠色按得動;沒有新版灰色點了沒反應': [pf(T['(e) 有新版(第99批)']['更新鈕']['go'] and not T['(e) 有新版(第99批)']['更新鈕']['disabled']
                                         and T['(e) 連得到、沒有新版']['更新鈕']['disabled'] and T['(e) 連得到、沒有新版']['點下去之後 apply 請求數'] == 0
                                         and T['(e) 連得到、沒有新版']['點下去之後 對話框數'] == 0),
                                      '有新版 %s / enabled;沒有新版 %s / disabled,點下去 apply 請求 0、對話框 0' % (T['(e) 有新版(第99批)']['更新鈕']['底色'], T['(e) 連得到、沒有新版']['更新鈕']['底色'])],
        '(f) 滑過顯示目前版本與有無新版': [pf('目前版本' in tipb and '有新版' in tipb and '目前版本' in tip0), '「%s」;連不到時「%s」' % (tipb.replace('\n', ' / '), tip0.replace('\n', ' / '))],
        '(g) 拔掉共享路徑權限 ⇒ 灰、提示「連不到更新路徑」': [pf(g['鈕'][0] is True and 'go' not in g['鈕'][1] and '連不到更新路徑' in g['滑過提示']['text'] and g['本機列得出(應被拒)'] is False),
                                          'icacls deny 讀取後:disabled、底色 %s、提示「%s」;路徑不存在 / 沒設定也灰' % (g['鈕底色'], g['滑過提示']['text'].replace('\n', ' / '))],
        '(h) 按下更新到健檢完成之間鈕一直按不動': [pf(h['結果檔']['ok'] and h['結果檔寫完之前 鈕是 enabled 的取樣次數'] == 0 and all(x[1] is True for x in h['鈕狀態歷程(秒, disabled, class)'])),
                                     '真瀏覽器按【更新】:%.1f 秒起 disabled + busy,結果檔寫完 %.1f 秒、健檢 200 %.1f 秒,之後 20 秒仍 disabled;每 0.5 秒取樣 enabled 0 次'
                                     % (h['鈕狀態歷程(秒, disabled, class)'][0][0], h['結果檔寫完(秒)'], h['健檢 200(秒)'])],
        '(i) editor / viewer 看不到更新鈕': [pf(T['(i) editor #btn-update 節點'] == 0 and T['(i) viewer #btn-update 節點'] == 0 and wide['更新鈕']['在']), 'editor / viewer 節點 0;manager 1(對照)']})
# ── 296 / 297 ──
u18 = base['第 18 批 upd 段實得']
for n in (296, 297):
    put(n, '未實作', {
        '(a) 全庫全檔全日誌掃不到共享帳密': ['跑不了', '判準指向的東西沒有寫明:那組帳密由 Jim 在 129 的認證管理員建立(條 1),執行端不知道是哪一組字串,無從比對'],
        '(b)(c)(d)(f)': ['跑不了', '要碰 129(不碰 129)'],
        '(e) 錯誤訊息分得出「連不到 / 認證被拒」與「更新包壞了 / 健檢沒過」': ['不合', '取包前:提示分得出(E-UPD-01「連不到更新路徑」/ E-UPD-02「(認證被拒 E-UPD-02)」,本批 ui / upd 段實得);'
                                                       '更新後失敗:結果檔有「%s」(%s),但畫面停在「%s」,畫面含「更新失敗」%d 處(第 18 批 upd 段實得,同一份產品碼)'
                                                       % (u18['反案 結果檔 ok / code / reason'][2], u18['反案 結果檔 ok / code / reason'][1], u18['反案 收尾滑過提示'], u18['反案 畫面含「更新失敗」'])]})
# ── 298 ──
put(298, '未實作', {
    '(a) 更新失敗 ⇒ 使用者只看到「更新失敗,已恢復原版本」': ['不合', '產品碼「更新失敗,已恢復原版本」%d 檔、「已恢復原版本」%d 檔;第 18 批實得壞包:畫面停在「%s」'
                                         % (len(base['298 / 296 產品碼字面']['更新失敗,已恢復原版本']), len(base['298 / 296 產品碼字面']['已恢復原版本']), u18['反案 收尾滑過提示'])],
    '(g) 5140 以 service 模式真機按過一次更新成功,有截圖': ['不合', '`5_產出` 第一層名稱含 5140 且含 更新 的只有 %s(事故檔);sim129 真機一按那一列在等 %s'
                                            % (base['299 (a) 5_產出 第一層名稱含 5140 且含 更新'], base['299 (a) 00_任務順序 sim129 / 更新鍵那一列在等誰'][0])],
    '(b)~(f)': ['沒跑(判定已定)', '']})
# ── 299 ──
put(299, '未實作', {
    '(a) 更新包上架前有真機(5140)跑過的證據': ['不合', '包 A2 已在共享資料夾;真機證據查到的只有 %s(事故檔);sim129 真機一按在等 %s'
                                  % (base['299 (a) 5_產出 第一層名稱含 5140 且含 更新'], base['299 (a) 00_任務順序 sim129 / 更新鍵那一列在等誰'][0])],
    '(b) 畫面看得到目前在哪一步': ['過', '第 18 批 upd 段 #msg 歷程「更新中:備份資料庫 / 停止服務 / 檢查服務」(同一份產品碼)'],
    '(c)(d)(e)(f)(g)': ['沒跑(判定已定)', '']})
# ── 300 ──
put(300, '未實作', {
    '(a)~(i)': ['跑不了', '封存包、封存說明、還原、5000 埠、防火牆、重開機都在 129 或共享上(不碰 129)'],
    '(j) `08_CHANGE_LOG.md` 查得到這一筆': [pf(base['300 (j) 08_CHANGE_LOG 含「白名單」且含「新埠 / 5001」的行'] > 0),
                                   '`3_過程\\08_CHANGE_LOG.md` + 封存三份:標題含舊系統 / 129 封存的 %d 筆都不是封存執行那一筆(C-1351 是修正單補編帳「只補帳」);含「白名單」且含新埠的行 0'
                                   % len(base['300 (j) CHANGE_LOG 標題列含 舊系統 / 129 封存'])]})

assert sorted(x['n'] for x in R) == list(range(286, 301))
p = os.path.join(OUTD, '第20批_結果.jsonl')
if os.path.exists(p):
    os.remove(p)
with io.open(p, 'a', encoding='utf-8') as f:
    for x in sorted(R, key=lambda x: x['n']):
        f.write(json.dumps(x, ensure_ascii=False) + '\n')
cnt = {}
for x in R:
    cnt[x['判定']] = cnt.get(x['判定'], 0) + 1
print('寫 %s:%d 筆;%s' % (p, len(R), cnt))
