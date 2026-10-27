# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 10 批(第 136~150 條 / 共 225)判定。判法 = `判法_先寫死_20261027.md`(一字不改)。

讀量表落檔(`D:\\smartpn-station\\沙盒\\p225\\b10\\b10_*.json`,`tools\\pending_225_b10_probe.py` 四段 pure / src / upd / upd2),
逐條拆子項記 過 / 不合 / 跑不了 → 判定;寫 `第10批_結果.jsonl`;另跑量表自檢紅向(記憶體複本,不動任何檔)。
141~143 (a)(b) 判準行照抄「查 · 已實作退回」第 20 批 `acc_032_recheck_b20.py` 第 293 條那一段(資料換成本輪重跑的 src289 落檔)。
用法:python tools/pending_225_b10.py [--show]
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
LIST = json.load(io.open(os.path.join(OUTD, '第10批_清單.json'), encoding='utf-8'))
BOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b10')
DAY = '2026-10-27'
P, F, X, N = '過', '不合', '跑不了', '沒跑(判定已定)'
GITHEAD = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
PRODHEAD = subprocess.run(['git', 'log', '-1', '--format=%h', '--', '.', ':!tools'], cwd=ROOT, capture_output=True, encoding='utf-8').stdout.strip()
LIVE0 = 'f07dd7e3384179f2'
GROUP = {136: 'A', 137: 'A', 138: 'B', 139: 'B', 140: 'B', 141: 'C', 142: 'C', 143: 'C', 144: 'D', 145: 'D',
         146: 'E', 147: 'E', 148: 'E', 149: 'G', 150: 'G'}


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def jl(p):
    return json.load(io.open(p, encoding='utf-8'))


def load():
    D = {k: jl(os.path.join(BOX, 'b10_%s.json' % k)) for k in ('pure', 'upd', 'upd2')}
    D['src'] = jl(os.path.join(BOX, 'b10_from_b20_src289.json'))
    return D


def pf(ok):
    return P if ok else F


def judge(D):
    pu, up, u2, src = D['pure'], D['upd'], D['upd2'], D['src']
    o = {}
    # ── A · 交付三關(136 / 137)──
    tabs = pu['136 (a) 5_產出\\更新包 驗收表(到第 3 層,檔名含「驗收」)']
    with1 = [t for t in tabs if t['含「第一關」且同一行有截圖 / 圖檔'] > 0]
    rep = pu['136 (b) 執行端回報(往來資料夾含 _已結案)']
    ja = pu['136 (c) 包 A2 Jim驗收清單_包A.md']
    o['A'] = [
        ('(a) 任一批的驗收表上,第一關有截圖證據', pf(len(tabs) > 0 and len(with1) == len(tabs)),
         '5_產出\\更新包 檔名含「驗收」的驗收表 %d 份,含「第一關」%d 份、「第一關」那一行有截圖 / 圖檔 %d 份(不論讀成「每一批」或「至少一批」都不成立)'
         % (len(tabs), sum(1 for t in tabs if t['含「第一關」']), len(with1))),
        ('(b) 回報裡明確寫「第一關過了 / 沒過 / 哪幾項沒做,原因」', pf(rep['份數'] > 0 and rep['含「第一關」的份數'] == rep['份數']),
         '往來資料夾(含 _已結案)執行端回報 %d 份,含「第一關」%d 份;出包那一則(001)%s' % (rep['份數'], rep['含「第一關」的份數'], J(rep['出包那一則(001)含「第一關」']))),
        ('(c) 交給 Jim 的東西,都已經有人在真畫面上做過一次', N,
         '另記:共享資料夾現行包 A2 的 Jim驗收清單_包A.md 含「第一關」%d、「真畫面 / 真的畫面」%d、截圖字樣 %d、「演練」%d'
         % (ja['含「第一關」'], ja['含「真畫面」/「真的畫面」'], ja['含截圖 / 圖檔字樣'], ja['含「演練」']))]
    # ── B · 取包與安裝一律先複製到本機(138~140)──
    g1, b2, h3, s4 = u2['趟 1 好包'], up['趟 2 壞包'], up['趟 3 改壞來源一個檔'], up['趟 4 空間不足']
    g1s = up['趟 1 好包']
    stg_full = [r for r in g1['本機暫存歷程'] if r[1] == '在' and r[2] == int(r[3].split()[-1]) and int(r[4].split()[-1]) == r[2]]
    cards = pu['138 (g) 操作卡']
    tri = {k: (v.get('前 15 行含「先」…「複製」…「本機」同一行', 0) > 0 and v.get('前 15 行含英文 copy', 0) > 0 and v.get('前 15 行含越文 sao chép', 0) > 0)
           for k, v in cards.items()}
    sp_line = s4['結果檔']['reason'] or ''
    o['B'] = [
        ('(a) 更新鈕按下去,畫面顯示「下載更新檔」這一步', pf(g1['#msg 歷程含']['下載更新檔'] > 0),
         '沙盒真瀏覽器 manager 按【更新】(好包含 400 MB 檔,upd2):#msg 歷程 %s;小包那一趟(upd 趟 1)這一步不到 1 秒、每秒取樣沒抓到'
         % J([h[1] for h in g1['#msg 歷程'][:3]])),
        ('(b) 本機暫存確實出現包的副本,雜湊與來源相同', pf(len(stg_full) > 0),
         '本機暫存(樹內 data\\update_stage)歷程 %s' % J(g1['本機暫存歷程'])),
        ('(c) 更新成功後,暫存被刪乾淨', pf(g1['結果檔']['ok'] is True and g1['收尾 本機暫存在不在'] is False and g1s['收尾 本機暫存在不在'] is False),
         '好包兩趟結果檔 ok,收尾暫存 都不在(upd2 / upd 趟 1)'),
        ('(d) 故意讓更新失敗 → 暫存保留,日誌寫明位置', pf(b2['結果檔']['ok'] is False and b2['收尾 本機暫存在不在'] and b2['收尾 本機暫存檔數'] > 0
                                             and len(b2['update_run.log 寫了暫存保留位置']) > 0),
         '壞包(app.py 一開頭就 raise)結果 %s;收尾暫存 %d 檔還在;update_run.log「暫存保留在 …update_stage(供查;下次更新前會清掉)」%d 行'
         % (b2['結果檔']['code'], b2['收尾 本機暫存檔數'], len(b2['update_run.log 寫了暫存保留位置']))),
        ('(e) 把本機空間塞到不足 → 複製前就停下來,報「空間不足,需要 N MB」', pf(s4['結果檔']['code'] == 'E-UPD-04' and '空間不足,需要' in sp_line
                                                          and s4['收尾 本機暫存在不在'] is False and not s4['程式 sha 與按之前不同的檔']
                                                          and s4['#msg 歷程含']['空間不足'] > 0),
         '保留空間設 %d MB(磁碟可用 %d MB;程式算「需要 = 包大小 + 保留」對可用,與真塞滿同一條判斷,沒有真的塞滿磁碟):結果 %s「%s」;'
         '暫存收尾不在、程式樹 0 檔變;畫面 #msg 有「空間不足」' % (s4['設定 tmp_reserve_mb'], s4['按之前 磁碟可用 MB'], s4['結果檔']['code'], sp_line[:30])),
        ('(f) 故意改壞來源的一個檔 → 雜湊不符,停下來不執行', pf(h3['結果檔']['code'] == 'E-UPD-05' and not h3['程式 sha 與按之前不同的檔'] and h3['站上有這一包的標記檔'] is False
                                                 and h3['health 前 → 後'][0][1] == h3['health 前 → 後'][1][1]),
         '包內容.json 寫好之後改壞一個檔:結果 %s「%s」;程式樹 0 檔變、站上沒有這一包的檔、批次 %s → %s'
         % (h3['結果檔']['code'], (h3['結果檔']['reason'] or '')[:24], h3['health 前 → 後'][0][1], h3['health 前 → 後'][1][1])),
        ('(g) 操作卡最前面有「先複製到本機再雙擊」這一句,三語都有', pf(all(tri.values())),
         '前 15 行有中文那一句 + 英文 copy + 越文 sao chép:%s;共享 上線第一天操作順序.md / 129現場驗收單.md 全檔「複製」各 %d / %d 處;現行包操作卡前 15 行中文 %d 句、英文 %d、越文 %d'
         % (J(tri), cards['共享 上線第一天操作順序.md'].get('全檔含「複製」'), cards['共享 129現場驗收單.md'].get('全檔含「複製」'),
            cards['共享 現行包 129上線操作卡.md'].get('前 15 行含「先」…「複製」…「本機」同一行'), cards['共享 現行包 129上線操作卡.md'].get('前 15 行含英文 copy'),
            cards['共享 現行包 129上線操作卡.md'].get('前 15 行含越文 sao chép')))]
    # ── C · 導入版與匯入判準(141~143)── 判準行照抄第 20 批 293
    tot = src['逐格合計(欄 → 數)']
    nt = tot['normal_time']
    cls = tot['標時 standard_time_calc 對 原始 standard_time']['分類(類 → 分區 → 格數)']
    hand = cls['原始有值、系統空'].get('裁斷手工', 0)
    cd = pu['141 (c)(d) 5140 複本']
    rg = pu['141 (g) 匯入報告']
    o['C'] = [
        ('(a) 每個 header 每一段工序列數與來源相同', pf(src['對得上「應取 EOLR」那一版的 Model 數'] == src['Model 數']),
         '%d 顆 Model 每段每分區列數 = 原始撈回檔(配對到 %d 列)' % (src['Model 數'], src['配對到的列 合計'])),
        ('(b) 人填欄位逐格與來源相同', pf(hand == 0 and nt['不同'] == 0),
         '比 %d 列:寬放率 %d 格不同、實際人數(EOLR 120 %d 格 / 60 %d 格)%d 格不同;舊系統人填的「裁斷手工 標準時間」原始有值、系統空 %d 格;「電腦針車 正常時間」原始有值、系統空 %d 格'
         % (src['配對到的列 合計'], tot['allowance_pct']['不同'], tot['actual_operators(EOLR 120)']['比的格'], tot['actual_operators(EOLR 60)']['比的格'],
            tot['actual_operators(EOLR 120)']['不同'] + tot['actual_operators(EOLR 60)']['不同'], hand, nt['不同'])),
        ('(c) 不比對段層人數與舊 MP', P, '本項是「不做」的規定;5140 複本 model_mp %d 列、model 表 *_mp 非空 %d 顆' % (cd['(d) model_mp 列數(舊系統段層 MP)'], cd['(c) model 表 *_mp 非空的 Model 數'])),
        ('(d) 資料庫裡沒有從舊系統搬來的計算結果', pf(all(v == 0 for v in cd['(d) 計算欄非空格數'].values()) and cd['(d) model_mp 列數(舊系統段層 MP)'] == 0
                                       and all(x[1] == 0 for x in cd['(d) 裁斷機 / 裁斷手工 / YINGHUI 正常時間非空'])),
         '5140 複本 model_ie_process %d 列:16 個計算欄非空 0 格;裁斷機 / 裁斷手工 / YINGHUI 正常時間非空 0;model_mp 0 列' % cd['model_ie_process 列數']),
        ('(e) 總表「—」、編輯頁「舊系統導入,尚未核准」', N, ''),
        ('(f) 指派 → 送審 → 核准 → 總表數字', N, ''),
        ('(g) 匯入報告寫明匯了幾筆、漏了幾筆、漏的原因', pf(rg['清空重匯報告 含「工序本體列數」'] and rg['含「缺漏 0」'] and rg['含漏的原因(唯一值重複)']),
         '`匯入報告_清空重匯_20261012.md` 有工序本體列數、缺漏 0、不匯的原因(唯一值重複)')]
    # ── D · 更新取包的共享認證(144 / 145)──
    t0 = up['趟 0 來源路徑不存在']
    bf = b2['收尾 manager 整頁含']
    o['D'] = [
        ('(a) 全庫、全檔、全日誌掃不到共享的帳號或密碼', X, '判準指向的東西沒寫明:那組共享帳密由 Jim 在 129 建立(條 1),執行端不知道是哪一組字串,掃不了(第 20 批 296 同一個理由)'),
        ('(b) 129 上按更新 → 全程不彈任何輸入帳密的視窗', X, '要碰 129(不碰 129)'),
        ('(c) 把 129 的認證刪掉 → 更新鈕變灰、提示「連不到更新路徑」', X, '要碰 129(不碰 129)'),
        ('(d) 取包中途把網路拔掉 → 更新中止、版本沒換、照原版跑、有錯誤編號', X, '要碰 129(不碰 129)'),
        ('(e) 錯誤訊息分得出「連不到 / 認證被拒」與「更新包壞了 / 健檢沒過」', pf('連不到更新路徑' in (t0.get('滑過提示') or '') and (bf['E-UPD-'] > 0 or bf['更新失敗'] > 0)),
         '取包前:來源路徑不存在 ⇒ 鈕 disabled、滑過「%s」;更新後健檢沒過(壞包,結果檔 %s「%s」)⇒ 收尾畫面 #msg 最後「%s」,整頁含「更新失敗」%d、「E-UPD-」%d、「健檢沒過」0 —— 使用者看不到是哪一種'
         % ((t0.get('滑過提示') or '').replace('\n', ' ')[:30], b2['結果檔']['code'], (b2['結果檔']['reason'] or '')[:22], b2['#msg 歷程'][-1][1], bf['更新失敗'], bf['E-UPD-'])),
        ('(f) 第 5 條查明結果寫回第二節,且 129 實際採用的做法與寫的一致', X, '要碰 129(不碰 129)')]
    # ── E · 更新對使用者友善(146~148)──
    gf = g1['收尾 manager 整頁含']
    vh = g1['viewer 那一頁歷程']
    anon = g1['不帶登入連 /ie-list 歷程']
    wait = [a for a in anon if a[1] == 503 and '系統更新中' in a[2]]
    o['E'] = [
        ('(a) 故意讓更新失敗 → 自己回滾、自己起來,使用者只看到「更新失敗,已恢復原版本」', pf(bf['更新失敗,已恢復原版本'] > 0 and b2['health 前 → 後'][1][0] == 200),
         '壞包:系統自己回滾、服務回來(health %s、批次 %s → %s);但畫面收尾停在「%s」,整頁含「更新失敗,已恢復原版本」%d、「已恢復原版本」%d'
         % (b2['health 前 → 後'][1][0], b2['health 前 → 後'][0][1], b2['health 前 → 後'][1][1], b2['#msg 歷程'][-1][1], bf['更新失敗,已恢復原版本'], bf['已恢復原版本'])),
        ('(b) 更新到一半強制斷電 → 重開機後自己回滾、自己起來', N, ''),
        ('(c) 三層都擋掉後 → 三語白話頁', N, ''),
        ('(d) 服務完全起不來時,那一頁仍然看得到', N, ''),
        ('(e) 更新前有倒數與「請先存檔」提示;更新中其他人看到白話等待頁', pf(g1['manager 整頁曾出現「請先存檔」(最多幾處)'] > 0 and any(len(v) > 3 and v[3] > 0 for v in vh) and len(wait) > 0),
         'upd2 好包:manager 頁「請先存檔」最多 %d 處;viewer 那一頁出現「請先存檔」%s、「系統更新中」%s;不帶登入連 /ie-list 換版那幾秒 503「%s」'
         % (g1['manager 整頁曾出現「請先存檔」(最多幾處)'], any(len(v) > 3 and v[3] > 0 for v in vh), any(len(v) > 4 and v[4] > 0 for v in vh), (wait[0][2][:60] if wait else ''))),
        ('(f) 更新完成後畫面自己恢復,不必重整、不必重新登入', pf(g1['頁面 load 次數'] >= 0 and g1['收尾 manager 頁 路徑'] == '/ie-list' and g1['收尾 manager 呼叫 /api/update/status'] == 200
                                             and gf['更新中'] == 0),
         'upd2 好包:頁面自己重載 %d 次、停在 %s、不重新登入打 API %s;但結果檔寫完再 30 秒,manager 整頁仍含「更新中」%d 處(#msg 最後一筆「%s」)'
         % (g1['頁面 load 次數'], g1['收尾 manager 頁 路徑'], g1['收尾 manager 呼叫 /api/update/status'], gf['更新中'], g1['#msg 歷程'][-1][1])),
        ('(g) 5140 以 service 模式真機按過一次更新成功,有截圖', pf(any('service' in x for x in (pu['149 (g) 5_產出\\更新事故 第一層'] or []))),
         '`5_產出\\更新事故\\真機驗收_20261009_第15批_service模式\\` 6 張截圖 + evidence.json(批次 14 → 15,`更新流程加固_驗收報告_20261009.md` 第三節);那是 2026-10-09 那一版程式,不是今天的 HEAD')]
    # ── G · 更新流程驗收與逾時(149 / 150)──
    k5 = up['趟 5 會卡住的包']
    kf = k5['收尾 manager 整頁含']
    m_all = '\n'.join(str(h[1]) for h in g1['#msg 歷程'] + b2['#msg 歷程'])
    o['G'] = [
        ('(a) 更新包上架前,有真機(5140)跑過的證據:更新前後健康頁、筆數、耗時', X,
         '判準指向的東西沒寫明:共享資料夾第一層現在沒有任何「第N批」更新包(只有 `作廢__暫停_第12批…`),唯一現行包 A2 是安裝包,條文沒寫安裝包算不算「更新包上架」;'
         '另記:第 14 / 15 批(2026-10-09)真機驗收證據在 `5_產出\\更新事故\\`(批次、逐步耗時、72 張表筆數相同),那兩批放的是驗收暫存夾、不是正式更新資料夾'),
        ('(b) 按更新鈕時,畫面看得到目前在哪一步', pf(all(s in m_all for s in ('下載更新檔', '倒數中', '備份資料庫', '檢查服務', '回滾'))),
         '#msg 歷程看得到:下載更新檔 / 倒數中,請先存檔 / 備份資料庫 / 檢查服務 / 回滾(upd2 好包 + 壞包)'),
        ('(c) 故意做一個會卡住的包 → 逾時自動中止、自動回滾、服務回到可用、畫面有錯誤編號', pf(k5['結果檔']['ok'] is False and k5['health 前 → 後'][1][0] == 200 and kf['E-UPD-'] > 0),
         'app.py 一 import 就睡著、起站 / 檢查上限設 20 秒:結果 %s「%s」,服務回來(health %s、批次 %s);畫面收尾停在「%s」,整頁含「E-UPD-」%d'
         % (k5['結果檔']['code'], (k5['結果檔']['reason'] or '')[:20], k5['health 前 → 後'][1][0], k5['health 前 → 後'][1][1], k5['#msg 歷程'][-1][1], kf['E-UPD-'])),
        ('(d) 換版期間看門狗不亂重啟;換完看門狗還活著', N, ''),
        ('(e) 維護模式超過總逾時會自動解除', N, ''),
        ('(f) 回滾後健康頁回得來、批次是舊批次、資料筆數不變', pf(b2['health 前 → 後'][1][0] == 200 and b2['health 前 → 後'][0][1] == b2['health 前 → 後'][1][1]
                                               and not b2['庫 列數不同的表(略過 activity_log / system_log / sessions / login_attempts)']
                                               and k5['health 前 → 後'][1][0] == 200 and k5['health 前 → 後'][0][1] == k5['health 前 → 後'][1][1]
                                               and not k5['庫 列數不同的表(略過 activity_log / system_log / sessions / login_attempts)']),
         '壞包 / 卡住包回滾後:health 200、批次 %s = 按之前、各表列數(略過四張 log 表)0 張不同' % b2['health 前 → 後'][1][1]),
        ('(g) 更新事故記錄查得到', pf(bool(pu['149 (g) 5_產出\\更新事故 第一層'])),
         '`5_產出\\更新事故\\` 第一層 %d 項(事故檔 %d 份)' % (len(pu['149 (g) 5_產出\\更新事故 第一層']), sum(1 for x in pu['149 (g) 5_產出\\更新事故 第一層'] if 'E-UPD' in x)))]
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

    def flip(tag, mut, g, idx, want):
        d2 = copy.deepcopy(D)
        mut(d2)
        got = judge(d2)[g][idx][1]
        res.append((tag, g, base[g][idx][1], got, got == want))

    def r1(d):
        for t in d['pure']['136 (a) 5_產出\\更新包 驗收表(到第 3 層,檔名含「驗收」)']:
            t['含「第一關」且同一行有截圖 / 圖檔'] = 1
    flip('R1 每份驗收表都有第一關截圖', r1, 'A', 0, P)

    def r2(d):
        r = d['pure']['136 (b) 執行端回報(往來資料夾含 _已結案)']
        r['含「第一關」的份數'] = r['份數']
    flip('R2 每份回報都寫第一關', r2, 'A', 1, P)

    def r3(d):
        d['upd2']['趟 1 好包']['#msg 歷程含']['下載更新檔'] = 0
    flip('R3 畫面沒出現下載更新檔', r3, 'B', 0, F)

    def r4(d):
        d['upd2']['趟 1 好包']['收尾 本機暫存在不在'] = True
    flip('R4 成功後暫存還在', r4, 'B', 2, F)

    def r5(d):
        d['upd']['趟 4 空間不足']['結果檔']['reason'] = '下載更新檔中途中斷'
    flip('R5 沒報空間不足', r5, 'B', 4, F)

    def r6(d):
        d['upd']['趟 3 改壞來源一個檔']['站上有這一包的標記檔'] = True
    flip('R6 改壞的包被執行了', r6, 'B', 5, F)

    def r7(d):
        for v in d['pure']['138 (g) 操作卡'].values():
            v.update({'前 15 行含「先」…「複製」…「本機」同一行': 1, '前 15 行含英文 copy': 1, '前 15 行含越文 sao chép': 1})
    flip('R7 操作卡三語都有', r7, 'B', 6, P)

    def r8(d):
        t = d['src']['逐格合計(欄 → 數)']
        t['normal_time']['不同'] = 0
        t['標時 standard_time_calc 對 原始 standard_time']['分類(類 → 分區 → 格數)']['原始有值、系統空']['裁斷手工'] = 0
    flip('R8 人填欄 0 格不同', r8, 'C', 1, P)

    def r9(d):
        d['upd']['趟 2 壞包']['收尾 manager 整頁含']['E-UPD-'] = 1
    flip('R9 健檢沒過時畫面有錯誤編號', r9, 'D', 4, P)

    def r10(d):
        d['upd']['趟 2 壞包']['收尾 manager 整頁含']['更新失敗,已恢復原版本'] = 1
    flip('R10 畫面寫「更新失敗,已恢復原版本」', r10, 'E', 0, P)

    def r11(d):
        d['upd']['趟 5 會卡住的包']['收尾 manager 整頁含']['E-UPD-'] = 1
    flip('R11 卡住包畫面有錯誤編號', r11, 'G', 2, P)

    def r12(d):
        d['upd']['趟 2 壞包']['health 前 → 後'][1][1] = 2
    flip('R12 回滾後批次不是舊批次', r12, 'G', 5, F)

    def r13(d):
        d['upd2']['趟 1 好包']['收尾 manager 整頁含']['更新中'] = 0
    flip('R13 成功後畫面不再寫更新中', r13, 'E', 5, P)
    return res


def main():
    D = load()
    for k in ('pure', 'upd', 'upd2', 'src'):
        assert D[k]['5140 開場']['station.db'][1] == LIVE0 and D[k]['5140 收尾']['station.db'][1] == LIVE0, k
    assert D['upd']['整段跑完'] and D['upd2']['整段跑完']
    assert D['pure']['產品碼 4e71533(沙盒樹那一版)→ HEAD 有變的檔'] == [] and D['pure']['本工作樹產品碼未提交改動'] == []
    o = judge(D)
    sc = selfcheck(D)
    print('量表自檢紅向:')
    for t in sc:
        print('  %s ⇒ %s 組:基線 %s → 破壞後 %s %s' % (t[0], t[1], t[2], t[3], '有效' if t[4] else '★無效'))
    print('  有效 %d / %d' % (sum(1 for t in sc if t[4]), len(sc)))
    rows, tally = [], {}
    for it in LIST['items']:
        n = int(it['n'])
        subs = o[GROUP[n]]
        v = verdict(subs)
        tally[v] = tally.get(v, 0) + 1
        rows.append({'n': n, 'id': it['id'], 'line': it['line'], '判定': v, '子項': {s[0]: [s[1], s[2]] for s in subs},
                     '量表落檔': '沙盒 p225\\b10\\b10_<pure|upd|upd2|from_b20_src289>.json(tools\\pending_225_b10_probe.py)',
                     '自立驗收欄': False, 'HEAD': PRODHEAD, 'git HEAD': GITHEAD, '日期': DAY})
        print('%3d %-44s %s  %s' % (n, it['id'][-44:], v, ' / '.join(s[1] for s in subs)))
    print('合計', tally)
    if '--show' in sys.argv:
        for g in sorted(o):
            print('==', g)
            for s in o[g]:
                print('  ', s[1], s[0], '|', s[2])
        return 0
    p = os.path.join(OUTD, '第10批_結果.jsonl')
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
