# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」(往來 032 第二項)第 12 批 15 條(第 166~180 條):逐條照驗收方式欄判(分段,一條一段)。

判法先寫死(第 1 批那一份,本批沿用、一字不改):DC\\5_產出\\032_往來\\查已實作退回\\判法_先寫死_20261024.md
清單:第12批_清單.json(tools/recheck_326_list.py --batch 12)。
結果:第12批_結果.jsonl(append;已跑完的段不重跑,除非產品碼 HEAD 變了)。

本批 15 條全是 10_SPEC 31-3 功能 08 / 14 / 15 / 16 / 18 / 26 / 28 / 29 / 30 / 33 / 35 / 36 / 39 / 40 / 41(畫面動線型)。
量測先由 tools/acc_032_recheck_b12_probe.py 分段量成落檔(經 heavy.py 類 4):
  9_待刪\\032_recheck\\b12_edit.json(14 / 15 / 16 / 18)、b12_ver.json(26 / 28 / 29)、b12_rev.json(30 / 33 / 35 / 36)、
  b12_del.json(08)、b12_exp.json + b12_exp2.json(39 / 40)、b12_bak.json(41);本支只讀那幾份判,不開瀏覽器。
本批自己的讀法(寫進結果檔):
  ① 驗收欄寫「★★G-xx 現在開著 ⇒ 現在量得到會紅」那一格 = 重量那個 G 的形狀:重現 ⇒ 不合;沒重現 ⇒ 過(另交中樞:G-xx 標記過期)
  ② 驗收欄用反引號點名一張表(例 `ie_stage`),而畫面那條動線根本不碰那一張(實作搬到另一張)⇒ 照字面量那一張:
     量得到而數字不對 ⇒ 不合;那一列本來就不在、判準拿到空母體 ⇒ 跑不了(判準指向的東西查不到),並在 got 附實際那一張的數字
用法:python tools/acc_032_recheck_b12.py [--seg N ...] [--redo] [--dry]
"""
import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b04 as B4            # noqa: E402  只借 DC 路徑
import acc_032_recheck_b09 as B9            # noqa: E402  只借 verdict / live_sha

DC = B4.DC
OUT = B4.OUT
BOX = B4.BOX
LIST = os.path.join(OUT, '第12批_清單.json')
RES = os.path.join(OUT, '第12批_結果.jsonl')
P, F, X = '過', '不合', '跑不了'
WHY_MOMENT = '判準指向的那一刻查不到'
WHY_THING = '判準指向的東西查不到'
TODAY = datetime.date.today().isoformat()


def ok(c):
    return P if c else F


def head():
    r = subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace').strip()


def J(seg):
    p = os.path.join(BOX, 'b12_%s.json' % seg)
    if not os.path.exists(p):
        raise RuntimeError('%s 不在:先跑 python tools/heavy.py run 4 b12_%s -- python tools/acc_032_recheck_b12_probe.py %s' % (p, seg, seg))
    d = json.load(io.open(p, encoding='utf-8'))
    if d.get('錯'):
        raise RuntimeError('b12_%s.json 帶著錯:%s' % (seg, d['錯'][:200]))
    return d


def tail(d):
    return '(量測 b12 落檔,樹 %s,真庫 sha256 不變 %s)' % (d['樹']['那一棵的 sha'], d.get('真庫 sha256 不變'))


def note_ok(n):
    return '實得:`第12批_結果.jsonl` 第 %d 段,%s;量測 9_待刪\\032_recheck\\b12_*.json(沙盒站、真瀏覽器)' % (n, TODAY)


# ───────────────── 166 · 功能 08 刪 Model ─────────────────
def seg01():
    d = J('del')
    f = d['功能08']
    subs = []
    u = f['① D:畫面刪']
    subs.append(('① 刪 → 該列消失 → 重整後仍然消失', ok(u.get('DELETE 狀態') == 200 and u.get('按完列表那一列還在') == 0 and u.get('重整後那一列還在') == 0),
                 '沙盒 manager 列表頁右鍵【刪除】→ 確認:DELETE %s、按完列表那一列 %s、重整後 %s(D = 有 IE 本體 %d 列 / 群組 %d / 群組人數 %d 的 Model;造情境:沙盒庫刪掉 %s 列分派、manager 照產品動線抽掉 ART %s)%s' %
                 (u.get('DELETE 狀態'), u.get('按完列表那一列還在'), u.get('重整後那一列還在'), d['挑的 model']['D(刪空 Model)']['np'], d['挑的 model']['D(刪空 Model)']['ng'],
                  d['挑的 model']['D(刪空 Model)']['nh'], f.get('造 D:沙盒庫刪掉分派列數(造情境,不是產品動線)'), f.get('造 D:抽掉 ART (status, ok)'), tail(d))))
    a, b = f['D 刪前四張表'], f['② D 刪後四張表']
    subs.append(('② 回頭查四張表:model 該列不在、model_ie_process 0 列、群組兩表各 0 列(同一交易)', ok(all(v == 0 for v in b.values()) and all(v > 0 for v in a.values())),
                 '刪前 %s → 刪後 %s' % (a, b)))
    e1, e2 = f['③ E1(通過版、ART 還在):畫面刪'], f['③ E2(通過版、ART 抽掉):畫面刪']
    subs.append(('③ 有通過版的 Model 走同一條路 ⇒ 擋下,且四張表一格不變', ok(e2.get('DELETE 狀態') != 200 and f['③ E2 四張表一格不變'] is True),
                 '有通過版、ART 已抽掉的那一顆(E2,只剩【通過版】這一個擋的理由):DELETE %s ok %s、重整後那一列 %s、四張表 %s → %s(一格不變 %s);'
                 '對照:有通過版、ART 還在的 E1 被【還有 ART】那一條擋下(DELETE %s、回應鍵 %s)—— 擋它的是 ART,不是通過版。後端 delete_model() 只看 ART 數' %
                 (e2.get('DELETE 狀態'), e2.get('DELETE ok'), e2.get('重整後那一列還在'), f['③ E2 刪前四張表'], f['③ E2 刪後四張表'], f['③ E2 四張表一格不變'],
                  e1.get('DELETE 狀態'), e1.get('DELETE 回應鍵'))))
    return subs, ''


# ───────────────── 167 · 功能 14 儲存格存檔 ─────────────────
def seg02():
    d = J('edit')
    f = d['功能14']
    subs = []
    subs.append(('① 填一格 → 存檔 → 重整 → 值還在', ok(f['重整後那一格的值'] == f['打的值'] and f['存檔寫入請求'] and f['存檔寫入請求'][0][2] == 200),
                 '沙盒 editor 編輯頁挑一格(%s)打 %s → 存檔 %s → 重整後 %s %s' % (f['挑的格(zone 只記序號)'], f['打的值'], f['存檔寫入請求'], f['重整後那一格的值'], tail(d))))
    others = [x for x in f['庫:同一區有變的格(seq, 欄)'] if not (x[0] == f['挑的格(zone 只記序號)']['seq'] and x[1] == f['挑的格(zone 只記序號)']['col'])]
    subs.append(('② 回頭查工序表:該格值 = 我打的字,且同一區其餘格一格都沒被改到', ok(f['庫:該格值 = 打的字'] and not others),
                 '該格 = 打的字 %s;同一區(%d 列)其餘被改到的格 %d 格,分布 %s;source 欄 %s(這是第一次存檔:畫面上顯示的預設值與正規化後的值整區一起寫回庫)' %
                 (f['庫:該格值 = 打的字'], f['同一區列數 / 格數'][0], len(others), f.get('庫:其餘有變的格 舊 → 新 分布(數字照印、文字只記型別;source 欄另記)'), f.get('庫:source 欄 舊 → 新'))))
    g = f['③ 打壞值存檔:紅框格數 / #msg class']
    subs.append(('③ 被紅框擋下後改對再存也一樣', ok(f['③ 打壞值存檔:寫入請求'][0][2] >= 400 and g[0] >= 1 and f['③ 打壞值後庫有沒有變'] == [] and
                                      f['③ 改對再存:重整後值 / 打的值'][0] == f['③ 改對再存:重整後值 / 打的值'][1] and f['③ 改對再存:庫該格 = 打的字 / 其餘有變的格'] == [True, []]),
                 '打壞值:%s、紅框 %d 格、#msg %s、畫面保留壞值 %s、庫沒變 %s;改對再存:%s、重整後 / 打的 %s、庫該格 = 打的字 / 其餘被改到 %s' %
                 (f['③ 打壞值存檔:寫入請求'], g[0], g[1], f['③ 打壞值後畫面那一格還是壞值(沒被重載沖掉)'], f['③ 打壞值後庫有沒有變'] == [], f['③ 改對再存:寫入請求'],
                  f['③ 改對再存:重整後值 / 打的值'], f['③ 改對再存:庫該格 = 打的字 / 其餘有變的格'])))
    subs.append(('④ G-81(被擋紅過的那一格再打字按存檔說已儲存、其實沒存)現在量得到會紅 —— 重量那個形狀', ok(f['③ 改對再存:庫該格 = 打的字 / 其餘有變的格'][0] is True),
                 '③ 那一趟就是 G-81 的形狀:被擋紅 → 改對 → 存檔 ⇒ 庫裡那一格 = 打的字 %s、重整後 = 打的 %s ⇒ G-81 的形狀沒有重現(07_GAP G-81 那一列仍開著 ⇒ 交中樞:標記過期)' %
                 (f['③ 改對再存:庫該格 = 打的字 / 其餘有變的格'][0], f['③ 改對再存:重整後值 / 打的值'])))
    return subs, ''


# ───────────────── 168 · 功能 15 批次存檔 ─────────────────
def seg03():
    d = J('edit')
    f = d['功能15']
    subs = []
    intercept = bool(f['① 按【返回】切走:原生對話框']) or f['① 按【返回】切走:頁內對話框(atlas-dlg)出現'] or bool(f['① 換網址:原生對話框(beforeunload)'])
    subs.append(('① 填一格不按存檔就切走 ⇒ 出現攔截 → 按取消留在原頁 → 值還在', ok(intercept and f['① 還在原頁']),
                 '沙盒 editor 填一格不存:按【返回】→ 原生對話框 %s、頁內對話框 %s、落在 %s;換網址 → beforeunload 對話框 %s、落在 %s;頁面掛 onbeforeunload %s(碼上 goBack() 直接換網址、沒有髒檢查);沒按存檔 ⇒ 庫那一區沒變 %s %s' %
                 (f['① 按【返回】切走:原生對話框'], f['① 按【返回】切走:頁內對話框(atlas-dlg)出現'], f['① 按【返回】之後落在'], f['① 換網址:原生對話框(beforeunload)'],
                  f['① 換網址之後落在'], f['頁面有沒有掛 beforeunload'], f['① 兩趟切走之後庫裡那一區有變的格(沒按存檔 ⇒ 應該 0)'] == [], tail(d))))
    c = f['② 連點兩次:POST ie_rows 筆數 / 狀態']
    subs.append(('② 連點兩次存檔 ⇒ 工序表只寫一次(列數與該列版本各 +1 不是 +2)', ok(c[0] == 1 and f['② 連點兩次:同一區列數 前後'][0] == f['② 連點兩次:同一區列數 前後'][1] and f['② 連點兩次:該格值 = 打的字']),
                 'dblclick 存檔鈕:POST ie_rows %d 筆(%s)、同一區列數 %s(改的是既有那一道,沒有多出一列)、該格 = 打的字 %s;列版本戳是內容雜湊(ie_row_version),一次寫入只變一次' %
                 (c[0], c[1], f['② 連點兩次:同一區列數 前後'], f['② 連點兩次:該格值 = 打的字'])))
    r3 = f['③ fault_at=1 那一趟 (status, ok, error_key)']
    subs.append(('③ fault_at 注入使中途失敗 ⇒ 整批不落地:一格都沒進庫', ok(r3[1] is False and f['③ 注入那一趟之後那一區有變的格'] == [] and f['③ 對照:兩道都進庫'] is True),
                 '沙盒站帶 ATLAS_ALLOW_FAULT_INJECT=1;同一區兩道 %s 一起送、fault_at=1:%s、那一區有變的格 %d;對照組同一包不注入:%s、兩道都進庫 %s(⇒ 那一包本來寫得進去,注入那一趟是真的整批回滾)' %
                 (f['③ 注入那一包:欄 / 道數 / 值'][:2], r3, len(f['③ 注入那一趟之後那一區有變的格']), f['③ 對照:同一包不注入 (status, ok) / 那一區有變的格'][0], f['③ 對照:兩道都進庫'])))
    return subs, ''


# ───────────────── 169 · 功能 16 樂觀鎖 ─────────────────
def seg04():
    d = J('edit')
    f = d['功能16']
    subs = []
    subs.append(('① 開兩個乾淨的瀏覽器 context(不是登出再登入)同開同一道', ok(f['兩個 context 各自登入(不是登出再登入)'] is True),
                 '兩個 new_context 各自登入同一個沙盒 editor、各自開同一顆 Model 編輯頁 %s' % tail(d)))
    b = f['B 存檔寫入']
    subs.append(('② A 先存成功;B 拿舊的 base_row_version 存 ⇒ 409', ok(f['A 存檔寫入'][0][2] == 200 and b and b[0][2] == 409),
                 'A %s → B %s、error_key %s' % (f['A 存檔寫入'], b, f['B 那一趟回應 error_key'])))
    m, e = f['B 畫面 #msg 全文(系統句;帳號是沙盒帳號)'], f['語言表那一句全文(st.savefail 包 err.conflict)']
    seq = (f.get('B 那一趟回應 error_args') or {}).get('seq')
    head_ = '存檔沒有成功：'
    composed = (head_ + '第 %s 道：' % seq + e[len(head_):]) if (e and e.startswith(head_)) else None
    subs.append(('③ B 畫面出現看得懂的提示(逐字比,不是【有紅字】)', ok(m is not None and m == composed and f['B 畫面 #msg class'] == 'msg err'),
                 'B 畫面 #msg 逐字 %r;語言表 st.savefail 包 err.conflict 那一句 %r;兩句只差定位前綴「第 %s 道：」(= 回應 error_args.seq,errText() 加的)⇒ 逐字 = 前綴 + 語言表那一句 %s;說了誰、幾分前、請重整、你打的還在畫面上' %
                 (m, e, seq, m == composed)))
    subs.append(('④ 回頭查該列:值 = A 寫的,B 打的字一格都沒進去', ok(f['④ 庫:該格值 = A 寫的 / = B 打的'] == [True, False]),
                 'A / B 打的 %s;庫 = A %s、= B %s' % (f['A / B 打的值'], f['④ 庫:該格值 = A 寫的 / = B 打的'][0], f['④ 庫:該格值 = A 寫的 / = B 打的'][1])))
    return subs, note_ok(4)


# ───────────────── 170 · 功能 18 欄間移動 ─────────────────
def seg05():
    d = J('edit')
    f = d['功能18']
    subs = []
    seq = f['Tab 逐次焦點']
    row = [x['title'] for x in seq if x and x.get('same_row') and x.get('title')]
    csvf = [x[0] for x in f['10_SPEC_欄位.csv 該區欄序(欄位名, 性質)'] if x[1] == '手填']
    sub_csv = [t for t in csvf if t in row]
    grey_hit = [x for x in seq if x and x.get('grey')]
    buttons = len([x for x in seq if x and x.get('tag') == 'BUTTON'])
    subs.append(('① 從第一個手填欄連按 Tab,逐次記焦點 ⇒ 順序等於 10_SPEC_欄位.csv 欄序,且灰底欄一個都沒被停過', ok(row == sub_csv and len(row) >= 5 and not grey_hit),
                 '沙盒 editor 第一列連按 Tab:停過的欄(依序)%s;CSV 該區手填欄(依序)%s —— 畫面上停得到的那幾欄與 CSV 子序列逐項相同 %s;CSV 手填而這一列停不到的 %s(序號不是輸入格、後製欄這一區沒畫);停在灰底格 %d 次;列尾插入 / 刪除鈕各停一次(%d 次,不是灰底欄)%s' %
                 (row, csvf, row == sub_csv, [t for t in csvf if t not in row], len(grey_hit), buttons, tail(d))))
    g = f['② 灰底格逐格(readOnly / disabled / tabIndex / 真打後值不變)']
    subs.append(('② 直接點灰底欄真打 ⇒ readOnly true / disabled true / tabIndex -1 / 值不變', ok(bool(g) and all(x['readOnly'] and x['disabled'] and x['tabIndex'] == -1 and x['值不變'] for x in g)),
                 '第一列灰底格 %d 格(class %s)逐格 (readOnly, disabled, tabIndex, 點了打 9 之後值不變):%s' % (len(g), [x['cls'] for x in g], [(x['readOnly'], x['disabled'], x['tabIndex'], x['值不變']) for x in g])))
    return subs, note_ok(5)


# ───────────────── 171 · 功能 26 版本切換 ─────────────────
def seg06():
    d = J('ver')
    f = d['功能26']
    subs = []
    subs.append(('① 切到另一版 ⇒ 工序列逐格換成那一版的值', ok(f['兩版那一格(庫)不同'] and f['① 切到 A:那一格 = A 版的值'] and f['① 切到 A:整張表(畫面字 sha)與 B 不同']),
                 '兩版那一格在庫裡不同 %s;切到 A:那一格 = A 版 %s、整張表與 B 不同 %s %s' % (f['兩版那一格(庫)不同'], f['① 切到 A:那一格 = A 版的值'], f['① 切到 A:整張表(畫面字 sha)與 B 不同'], tail(d))))
    subs.append(('② 切回原版逐格回到原值', ok(f['② 切回 B:那一格 = B 版的值'] and f['② 切回 B:整張表與一開始逐字相同']),
                 '切回 B:那一格 = B 版 %s、整張表與一開始逐字相同 %s' % (f['② 切回 B:那一格 = B 版的值'], f['② 切回 B:整張表與一開始逐字相同'])))
    subs.append(('③ 純唯讀 SELECT ⇒ 切換前後工序表一格不變、該次 0 筆寫入', ok(f['③ 切換那一段寫入請求'] == [] and f['③ 切換前後 A / B 工序列(列數, 逐格 sha)不變'] == [True, True]),
                 '切換那一段寫入請求 %s;A / B 工序列不變 %s' % (f['③ 切換那一段寫入請求'], f['③ 切換前後 A / B 工序列(列數, 逐格 sha)不變'])))
    m = f['④(8-4-12)manager 下拉看得見 / 選項數 / 庫裡版本數']
    subs.append(('④(已被 8-4-12 取代:manager 看得到版本下拉,列出所有版本)', ok(m[0] is True and m[1] == m[2]),
                 'manager 開同一頁:下拉看得見 %s、選項 %s = 庫裡版本 %s(驗收欄原 ④「manager 看不到」已標取代,照取代後那一句驗)' % tuple(m)))
    return subs, note_ok(6)


# ───────────────── 172 · 功能 28 建版本 ─────────────────
def seg07():
    d = J('ver')
    f = d['功能28']
    subs = []
    o0, o1 = f['建版前:下拉 / model_ie_stage 列數'], f['建版後:下拉 / model_ie_stage 列數']
    ui = (f['建版回應'] == 200 and o1[0] == o0[0] + 1 and f['新版 id 在下拉裡'] and f['重整後:下拉 / 新版還在'][1])
    ie = f['字面 ie_stage 列數(全表, 該 Model 的 header)建版前 / 後']
    lit = (ie[1][0] == ie[0][0] + 1)
    subs.append(('① 建版 ⇒ `ie_stage` +1 列 → 版本下拉多一項 → 重整仍在', ok(ui and lit),
                 '沙盒 editor 按【另存新版】填名 → %s;下拉 %d → %d、重整後 %s(畫面那一半都對 %s);★驗收欄點名的 `ie_stage`(header 層那一張,規格行寫 14-2 ie_stage INSERT / 15-3 /api/ie/stages/<h> POST)全表 / 該 Model 的 header:%s → %s、新版名字那一列 %d —— 沒有多一列;版本實際寫在 model_ie_stage(%d → %d)⇒ 照字面不合(本批讀法 ②)%s' %
                 (f['建版回應'], o0[0], o1[0], f['重整後:下拉 / 新版還在'], ui, ie[0], ie[1], f['字面 ie_stage 有沒有新版名字那一列'], o0[1], o1[1], tail(d))))
    subs.append(('② 新版的 is_approved = 0', ok(f['新版 is_approved'] == 0), 'model_ie_stage 新版那一列 is_approved = %s(ie_stage 沒有這一版的列)' % f['新版 is_approved']))
    return subs, '本條在 031 抽驗那 30 條裡,產品碼 HEAD 已不是 031 那一版 ⇒ 重跑'


# ───────────────── 173 · 功能 29 刪版本 ─────────────────
def seg08():
    d = J('ver')
    f = d['功能29']
    subs = []
    ui = (f['① 未通過版(B):刪鈕'] == 'visible' and f.get('① 刪版回應') == 200 and f['① 下拉 前 / 後'][1] == f['① 下拉 前 / 後'][0] - 1
          and f['① 重整後下拉 / B 還在'][1] is False and f['① model_ie_stage 該列 / 它的工序列'] == [0, 0])
    e0, e1 = f['① 字面 ie_stage 裡 B 那一版名字的列數(刪前)'], f['① 字面 ie_stage 裡 B 那一版名字的列數(刪後)']
    subs.append(('① 未通過的版本:刪版鈕看得見 → 按下去 → 下拉少一項 → 重整仍然少 → `ie_stage` 該列不在', (F if not ui else (X if e0 == 0 else ok(e1 == 0))),
                 '畫面那一半:刪鈕 %s → 確認 → DELETE %s、下拉 %s、重整後 %s、model_ie_stage 該列 / 工序列 %s(都對 %s);★`ie_stage` 那一格:這一版在 ie_stage 裡刪前 %d 列、刪後 %d 列 —— 本來就不在(model 層版本不寫 header 層那一張),判準拿到空母體 ⇒ %s(本批讀法 ②)%s' %
                 (f['① 未通過版(B):刪鈕'], f.get('① 刪版回應'), f['① 下拉 前 / 後'], f['① 重整後下拉 / B 還在'], f['① model_ie_stage 該列 / 它的工序列'], ui, e0, e1, WHY_THING, tail(d))))
    r2 = f['② 直打 DELETE (status, ok, 訊息)']
    subs.append(('② 已通過的版本:刪版鈕看不見,直打 DELETE ⇒ 409(訊息逐字含【已經審核通過過 不能刪除】)', ok(f['② 通過版(A):刪鈕'] in ('hidden', 'node0') and r2[0] == 409 and '已經審核通過過' in (r2[2] or '') and '不能刪除' in (r2[2] or '') and f['② A 列 / 工序列(列數, sha)不變'] == [1, True]),
                 '通過版 A:刪鈕 %s;直打 %s / %s、訊息 %r;A 列 / 工序列不變 %s' % (f['② 通過版(A):刪鈕'], r2[0], r2[1], r2[2], f['② A 列 / 工序列(列數, sha)不變'])))
    r3 = f['③ 直打 DELETE (status, ok, 訊息)']
    subs.append(('③ 通過後又反審核的版本仍然不可刪 —— 同樣 409,且該版與其工序列一格不變', ok(f['③ 反審核 (status, ok)'] == [200, True] and r3[0] == 409 and f['③ A 列 / 工序列(列數, sha)不變'] == [1, True]),
                 '反審核 %s;刪鈕 %s;直打 %s / %s;A 列 / 工序列不變 %s' % (f['③ 反審核 (status, ok)'], f['③ 反審核後的 A:刪鈕'], r3[0], r3[1], f['③ A 列 / 工序列(列數, sha)不變'])))
    s = f['④ 同一頁切換的刪鈕(那一刻選的是不是那一版)']
    subs.append(('④ 錨:同一頁同一顆鈕,另存的新版 can_delete true 看得見、切回通過版又看不見(同一刻切換)', ok([x[1] for x in s] == ['visible', 'hidden', 'visible'] and all(x[2] for x in s) and f['④ 後端 can_delete(新版 / 通過版)'] == [True, False]),
                 '同一頁依序:%s;後端 can_delete(新版, 通過版)= %s' % (s, f['④ 後端 can_delete(新版 / 通過版)'])))
    return subs, ''


# ───────────────── 174 · 功能 30 送審 ─────────────────
def seg09():
    d = J('rev')
    f = d['功能30']
    subs = []
    r1 = f['① 送審回應 (status, ok, count, header_ids = 這顆 Model 的 header)']
    subs.append(('① 右鍵【送審】⇒ 200 且 count 1 / header_ids = 我送的那顆 → ie_review +1 列 status = pending', ok(r1 == [200, True, 1, True] and f['① ie_review 列數 前 / 後;新列 status'][2] == ['pending'] and f['① 送的是哪一版(model_stage_id = v1)']),
                 '沙盒 editor 列表頁右鍵選單 %s → 送審 → 確認:%s;ie_review %s;送的是 v1 %s %s' % (f['editor 右鍵選單項'], r1, f['① ie_review 列數 前 / 後;新列 status'], f['① 送的是哪一版(model_stage_id = v1)'], tail(d))))
    subs.append(('② manager 的審核佇列看得到那一筆', ok(f['② manager 待審佇列看得到那一筆'] == 1), '/ie/reviews 待審佇列那一張卡(data-id = 那一筆)%s 張' % f['② manager 待審佇列看得到那一筆']))
    subs.append(('③ 送審完全不擋 ⇒ 造一顆有空格的版本送 ⇒ 照樣 200', ok(f['③ 送出去那一版的空格數(mat_cat / part_name 空)'] > 0 and r1[0] == 200),
                 '① 送出去的那一版本身就有 %d 格空(mat_cat / part_name)⇒ 照樣 200' % f['③ 送出去那一版的空格數(mat_cat / part_name 空)']))
    subs.append(('④ G-85(manager 右鍵選單上有【送審】而後端 403)現在量得到會紅 —— 重量那個形狀', ok(f['④ manager 右鍵選單有沒有【送審】'] is False and f['④ manager 直打 Model 路送審'] == 403),
                 'manager 右鍵選單有【送審】%s、直打 Model 路 %s ⇒ 前後兩份判準一致、G-85 的形狀沒有重現(07_GAP G-85 仍開著 ⇒ 交中樞:標記過期)' % (f['④ manager 右鍵選單有沒有【送審】'], f['④ manager 直打 Model 路送審'])))
    l5 = f['⑤ 鎖定期間:Model 路 (status, ok) / header 路 (status, ok) / ie_review 列數 前後']
    subs.append(('⑤ 鎖定期間送審要擋,兩條路各量一次(Model 路 / header 路 /api/ie/review/submit)', ok(l5[0][1] is False and l5[1][1] is False and l5[2][0] == l5[2][1]),
                 '通過鎖定之後:Model 路 %s(擋住)、★header 路 %s(送進去了,ie_review %d → %d)⇒ G-89 的形狀重現(header 路一個鎖定判斷都沒有);送進去那一筆已撤回 %s' %
                 (l5[0], l5[1], l5[2][0], l5[2][1], f.get('⑤ header 路送進去的那一筆撤回'))))
    return subs, '本條在 031 抽驗那 30 條裡,產品碼 HEAD 已不是 031 那一版 ⇒ 重跑'


# ───────────────── 175 · 功能 33 審核歷史 ─────────────────
def seg10():
    d = J('rev')
    f = d['功能33']
    subs = []
    c = f['① 畫面(該 Model header)列數 / 庫 ie_review 該 header 全部列數 / 庫各狀態']
    subs.append(('① 歷史列數 = ie_review 該 header 的全部列數(含 approved / rejected / withdrawn),逐列動作對得上', ok(c[0] == c[1] and f['① 畫面各狀態'] == c[2] and f['① 畫面 tr 數 = ROWS_H 列數'] and all(k in c[2] for k in ('approved', 'rejected', 'withdrawn'))),
                 '沙盒 manager /ie/reviews 審核記錄:該 Model header 的列 %d = 庫 %d;狀態分布 畫面 %s = 庫 %s;畫面 tr 數 = 資料列數 %s(這一趟造了 approved / unapproved / rejected / withdrawn 四種)%s' %
                 (c[0], c[1], f['① 畫面各狀態'], c[2], f['① 畫面 tr 數 = ROWS_H 列數'], tail(d))))
    t = f['② 第一筆:送審時間格 / 庫 UTC']
    try:
        a = datetime.datetime.strptime(t[0], '%Y-%m-%d %H:%M:%S')
        b = datetime.datetime.strptime(t[1], '%Y-%m-%d %H:%M:%S')
        dh = (a - b).total_seconds() / 3600
    except Exception:
        dh = None
    subs.append(('② 時區:庫裡存 UTC 而本機是 UTC+7 ⇒ 比對時間之前先換算', ok(dh == 7.0 and f['② 瀏覽器時區'] == 'Asia/Bangkok'),
                 '畫面送審時間 %s、庫 submitted_at %s(UTC)⇒ 差 %s 小時;瀏覽器時區 %s' % (t[0], t[1], dh, f['② 瀏覽器時區'])))
    r = f['③ 反審核後原來那一列仍是 approved、多一列 unapproved']
    subs.append(('③ 反審核是多留一列,不改掉原來那一列 ⇒ 歷史列數只增不減', ok(r[0] == 'approved' and r[1] >= 1), '原來那一列 status %s、unapproved 列 %s(功能 36 ② 同一趟)' % tuple(r)))
    return subs, note_ok(10)


# ───────────────── 176 · 功能 35 通過鎖定 ─────────────────
def seg11():
    d = J('rev')
    f = d['功能35']
    subs = []
    a = f['① 按【確認通過】']
    last = (a.get('每一趟') or [{}])[-1]
    subs.append(('① 按【通過】⇒ 200 且 locked 1 / review_id / stage_id / eolrs', ok(a.get('卡在佇列') and last.get('status') == 200 and last.get('locked') == 1 and last.get('review_id') and last.get('stage_id') and last.get('eolrs')),
                 '沙盒 manager /ie/reviews 那一張卡按【確認通過】→ 確認:%s %s' % (a.get('每一趟'), tail(d))))
    subs.append(('② 那一版在下拉裡變綠字', ok(f['② manager 下拉:v1 那一項是綠字(data-approved)'] is True), 'manager 編輯頁下拉 v1 那一項 data-approved / 綠字 %s' % f['② manager 下拉:v1 那一項是綠字(data-approved)']))
    m = f['③ 哪幾張表動了']
    subs.append(('③ ie_stage + lock_history + ie_review 同一交易三張都動(只動一張 = 紅)', ok(m['ie_stage(該 Model 的 header)'] and m['lock_history(該 Model 的 header)'] and m['ie_review(該 Model 的 header)']),
                 '通過前後(該 Model 的 header):%s;ie_review 那一列 %s;另 model_ie_stage_approved 列數 %s(model 層的通過記號)' % (m, f['③ ie_review 那一列 status'], f['③ model_ie_stage_approved 列數(該 Model)'])))
    s = f['④ editor 通過版:存檔鈕 看得見 / data-locked']
    subs.append(('④ editor 端該版變唯讀:存檔鈕看不見、鎖定橫幅出現、可改節點 0', ok(s[0] is False and f['④ editor 通過版:鎖定橫幅看得見'] and f['④ editor 通過版:可改節點(格子 input/select 沒 disabled 沒 readOnly)'] == 0),
                 'editor 開通過版:存檔鈕 (看得見, data-locked, disabled) %s;鎖定橫幅看得見 %s;可改節點 %d / 格子 %d(修正單 7a:鎖定版上格子與工具都按得動,存檔灰掉、靠【另存新版】)' %
                 (s, f['④ editor 通過版:鎖定橫幅看得見'], f['④ editor 通過版:可改節點(格子 input/select 沒 disabled 沒 readOnly)'], f['④ editor 通過版:格子總數'])))
    ch = f.get('⑤ 改過格:我改的格(分區 / 列 / 欄名 / 舊 → 新)') or []
    h2 = f.get('⑤ 改過格再通過那一列') or {}
    lines = h2.get('那一列 逐格差異格') or []
    parts = []
    for ln in lines:
        mm = re.match(r'^(.+?) 第(\d+)列 (.+?)：(.+?) → (.+)$', ln)
        parts.append(mm.groups() if mm else None)
    want = [(c['zone'], str(c['seq']), c['field'], c['old'], c['new']) for c in ch]
    h3 = f.get('⑤ 另存後第一次通過那一列(v2)') or {}
    subs.append(('⑤ 逐格差異欄:改過格再通過 ⇒ 每一行拆四塊(分區 / 第幾列 / 欄位名 / 舊值→新值)逐塊比;另存後第一次通過 ⇒ 破折號', ok(len(parts) == len(want) and want and all(p_ is not None for p_ in parts) and sorted(parts) == sorted(want) and h3.get('那一列 逐格差異格是破折號') is True),
                 '改的格 %s;改過再通過那一列 %d 行、拆四塊 %s、逐塊相同 %s;另存後第一次通過(v2)那一列是破折號 %s、cell_diffs %s 筆(兩種各量一次)' %
                 (want, len(lines), parts, sorted(parts) == sorted(want), h3.get('那一列 逐格差異格是破折號'), h3.get('那一列 cell_diffs 筆數'))))
    subs.append(('⑥ G-86(鎖定橫幅那一句寫的不是那一版的名字)現在量得到會紅 —— 重量那個形狀', ok(f['⑥ G-86:鎖定橫幅那一句含那一版的名字'] is True),
                 'editor 通過版的鎖定橫幅含那一版名字 %s(橫幅 %d 字、版名 %d 字)⇒ G-86 的形狀重現' % (f['⑥ G-86:鎖定橫幅那一句含那一版的名字'], f['⑥ 鎖定橫幅長度 / 那一版名字長度'][0], f['⑥ 鎖定橫幅長度 / 那一版名字長度'][1])))
    return subs, ''


# ───────────────── 177 · 功能 36 解鎖(反審核) ─────────────────
def seg12():
    d = J('rev')
    f = d['功能36']
    subs = []
    r = f['① 反審核回應 (status, ok, unlocked, unapproved_review_id = 那一筆)']
    ia = f['① is_approved:model_ie_stage(v1) / ie_stage(該 header 最新那一版)']
    subs.append(('① 按【反審核】⇒ 200 且 unlocked 1 / unapproved_review_id → ie_stage.is_approved → 0', ok(r[0] == 200 and r[2] == 1 and 'unapproved_review_id' in f['① 回應鍵'] and ia[1] == 0 and f['① 哪幾張表動了']['ie_stage(該 Model 的 header)']),
                 '沙盒 manager /ie/reviews 審核記錄那一列按【反審核】→ 確認:%s、回應鍵 %s;ie_stage(該 header 最新那一版)is_approved = %s、ie_stage 有動 %s(通過那一趟也動過它);model_ie_stage.is_approved = %s %s' %
                 (r[:3], f['① 回應鍵'], ia[1], f['① 哪幾張表動了']['ie_stage(該 Model 的 header)'], ia[0], tail(d))))
    r2 = f['② 原來那一列 status / ie_review 列數 前後 / 新列 status']
    subs.append(('② 原來那一列 ie_review 仍然是 approved —— 多留一列,不改掉原來那一列', ok(r2[0] == 'approved' and r2[1][1] == r2[1][0] + 1 and 'unapproved' in r2[2]), '原來那一列 %s;ie_review %s;新列 %s' % tuple(r2)))
    l3 = f.get('③ 再指派清單逐行逐字比') or {}
    subs.append(('③ 反審核後可再指派給任何 editor:清單逐行取帳號逐字比', ok(f['③ manager 右鍵:分派那一項 (在, disabled)'] == [True, False] and l3.get('集合相同') is True and l3.get('非 editor 數') == 0),
                 'manager 右鍵分派 (在, disabled) %s;框裡清單 %s 行 = 庫裡 editor %s 個、逐字比集合相同 %s、非 editor %s' % (f['③ manager 右鍵:分派那一項 (在, disabled)'], l3.get('清單行數'), l3.get('庫裡 editor 數'), l3.get('集合相同'), l3.get('非 editor 數'))))
    subs.append(('④ 但仍然不可刪(收回通過 ≠ 可以刪了)', ok(f['④ 反審核後刪 v1 (status, ok)'][0] == 409 and f['④ v1 列 / 工序列不變'] == [1, True]), '反審核後刪 v1 %s;v1 列 / 工序列不變 %s' % (f['④ 反審核後刪 v1 (status, ok)'], f['④ v1 列 / 工序列不變'])))
    return subs, note_ok(12)


# ───────────────── 178 · 功能 39 產能導出 ─────────────────
def seg13():
    d = J('exp')
    f = d['功能39']
    subs = []
    m, a = f['manager'], f['admin']
    # 碼上查:有沒有任何一頁畫 export_ie_capacity 那一份(把那 36 欄畫在畫面上)
    hits = []
    for fn in os.listdir(ROOT):
        if fn.endswith('.html'):
            s = io.open(os.path.join(ROOT, fn), encoding='utf-8', errors='replace').read()
            if 'export_ie_capacity' in s or ('/api/ie/export/capacity' in s and 'window.open' not in s.split('/api/ie/export/capacity')[0][-80:]):
                hits.append(fn)
    rg = subprocess.run(['git', 'grep', '-n', 'export_ie_capacity', 'HEAD', '--', 'flask_backend/app.py'], cwd=ROOT, capture_output=True).stdout.decode('utf-8', 'replace').strip().split('\n')
    subs.append(('① 以 manager / admin 按【產能導出】⇒ 真的產出檔 → 讀回來內容與畫面逐格相同', X,
                 '兩個角色都按得到(鈕上【%s】)、真的下載到檔 %s / %s、讀回來 %s;★【畫面】那一邊:沒有任何一頁把那 36 欄畫出來(列表頁表頭與匯出欄名逐字相同的只有 %s 欄;HEAD 根目錄 html 畫 export_ie_capacity 那一份的 %s 頁;app.py 呼叫 export_ie_capacity 的只有匯出那一支 %d 處)⇒ 判準指向的【畫面】查不到 ⇒ %s %s' %
                 (m.get('鈕上的字'), m.get('真的下載到檔'), a.get('真的下載到檔'), m.get('讀回來:頁籤 / 欄數 / 資料列數'), m.get('列表頁表頭與匯出欄名逐字相同的欄數 / 匯出欄數 / 列表頁表頭數'), len(hits), len([x for x in rg if x]), WHY_THING, tail(d))))
    w = f['② viewer 列表頁:字樣命中']
    subs.append(('② viewer 不得渲染:整頁掃【匯出 / 導出 / 下載 / Export / CSV / Excel】命中 0、下載連結 0;直打 ⇒ 403 且訊息逐字【無 導出 功能權限】', ok(sum(w.values()) == 0 and f['② viewer 列表頁:下載連結數(a[download] / href 含 export)'] == 0 and f['② viewer 直打 (status, 訊息)'][0] == 403),
                 'viewer 列表頁字樣 %s、下載連結 %s、匯出鈕看得見 %s;直打 %s ⇒ viewer 現在匯得出去(碼上註解:2026-10-07 Jim 裁、權限總表 35「四個角色都可匯出」;31-3 功能 39 這一條沒有標取代)' %
                 (w, f['② viewer 列表頁:下載連結數(a[download] / href 含 export)'], f['② viewer 列表頁:匯出鈕看得見'], f['② viewer 直打 (status, 訊息)'])))
    subs.append(('③ 錨:同一支端點用 manager 打回 200 / 400 不是 404', ok(f['③ manager 直打 status(不是 404)'] in (200, 400)), 'manager 直打 %s' % f['③ manager 直打 status(不是 404)']))
    return subs, '本條在 031 抽驗那 30 條裡,產品碼 HEAD 已不是 031 那一版 ⇒ 重跑'


# ───────────────── 179 · 功能 40 IE 表 Excel 匯出 ─────────────────
def seg14():
    d = J('exp')
    d2 = J('exp2')
    f = d['功能40']
    subs = []
    nb = f['① 本數 / model 數']
    subs.append(('① 一個 Model 一份 .xlsx(不是全庫一份)', ok(nb[0] == nb[1] and f['① 落點那一夾裡的 xlsx 數'] == nb[1] and not f['① 不同 Model 撞同一個檔名(本數 > 檔數)']),
                 '沙盒跑 daily_export.py(--db 沙盒庫複本、落點 = 我在沙盒庫 app_settings 指的那一夾):%s;本數 / Model 數 %s、那一夾 xlsx %s、撞檔名 %s %s' %
                 (f['跑一趟 daily_export(沙盒庫、落點 = 沙盒裡我指定的那一夾)'].get('ok'), nb, f['① 落點那一夾裡的 xlsx 數'], f['① 不同 Model 撞同一個檔名(本數 > 檔數)'], tail(d))))
    subs.append(('② 頁籤 / 分區 / 欄名 / 欄序逐格來自 IE規格書_Jim版.xlsx(改 Excel 一格 ⇒ 匯出跟著變)', ok(f['② 頁籤 = 規格書那四個頁籤'][0] == f['② 頁籤 = 規格書那四個頁籤'][1] and f['② 第一個裁斷分區:匯出欄名 = 規格書欄名'] and d2.get('匯出欄序跟著規格書變') and d2.get('資料跟著欄走(第 1 列兩欄的值對調)')),
                 '頁籤 %s = 規格書 %s;第一個裁斷分區欄名 = 規格書 %s;規格書複本對調【%s】【%s】兩格 ⇒ 匯出前 4 欄 %s → %s、第 1 列兩欄的值跟著對調 %s(改欄名一格 ⇒ 載入端拒讀「欄名沒有對應的系統欄」,不會安靜沿用舊的)' %
                 (f['② 頁籤 = 規格書那四個頁籤'][0], f['② 頁籤 = 規格書那四個頁籤'][1], f['② 第一個裁斷分區:匯出欄名 = 規格書欄名'], d2['對調的兩個欄名 / 頁上命中'][0][0], d2['對調的兩個欄名 / 頁上命中'][1][0],
                  d2.get('原檔跑出來 第一分區前 4 欄名'), d2.get('對調後跑出來 第一分區前 4 欄名'), d2.get('資料跟著欄走(第 1 列兩欄的值對調)'))))
    r3 = f['③ 公式格數 / 外部連結數(不靠系統就打得開)']
    z3 = f['③ 用 openpyxl 讀(不起 Flask、不連庫):分區數 / 第一分區欄數 / 第一分區資料列數']
    subs.append(('③ 打開匯出的檔不需要系統就看得懂(不啟動 Flask、不連 station.db,分區名 / 欄名 / 值都認得出來)', ok(r3 == [0, 0] and z3[0] > 0 and z3[1] > 0 and z3[2] > 0),
                 '公式格 %d、外部連結 %d;只用 openpyxl 讀(沒起 Flask、沒連庫):分區 %d、第一分區欄 %d、資料列 %d(值都是寫死的儲存格)' % (r3[0], r3[1], z3[0], z3[1], z3[2])))
    c4 = f['④ 畫面 vs 匯出:逐格相同 / 不同 / 畫面有而匯出沒有的列']
    subs.append(('④ 逐格與畫面上的值相同(兩邊都真的取一次,不得拿匯出 vs 資料庫頂替)', ok(c4[1] == 0 and c4[2] == 0),
                 '挑工序列最多的那一本(%s):manager 開真編輯頁(裁斷段)每一格 vs 匯出同分區同列同欄名:相同 %d / 不同 %d / 畫面有而匯出沒有的列 %d;不同的樣本 %s(畫面上的寬放率預設值、正常時間 / 標準時間公式欄,匯出那一格是空的 —— daily_export 註明公式欄本來就不存)' %
                 (f['挑來比的那一本'], c4[0], c4[1], c4[2], f['④ 不同的樣本(不記值,只記型態)'][:3])))
    sch = f['⑤ 排程(SMARTPN*)狀態']
    keeper = [x for x in sch if x.startswith('SMARTPN_KEEPER=')]
    subs.append(('⑤ 每天自動一次且落點由 manager 指定(backup.offsite_dir),路徑一個字不寫死', ok(f['⑤ 落點在我指定的那一夾底下'] and f['⑤ 站上 daily_export 狀態檔 last_ok_date'] == f['⑤ 今天']),
                 '落點:沙盒那一趟寫進我指定的那一夾底下 %s(路徑來自 app_settings,不寫死);★每天自動:站上狀態檔 last_ok_date = %s(今天 %s)、叫它的 %s ⇒ 現在沒有每天自動在跑' %
                 (f['⑤ 落點在我指定的那一夾底下'], f['⑤ 站上 daily_export 狀態檔 last_ok_date'], f['⑤ 今天'], keeper)))
    s6 = f['⑥ 沒設落點:ok / skip / 多出來的資料夾']
    subs.append(('⑥ 錨:那一格沒設 ⇒ 記 skip 而不得自己挑一個位置寫下去', ok(s6[1] == 'no-dir-setting' and not [x for x in s6[2] if not x.startswith('sbx.db')]),
                 '清空 backup.offsite_dir 再跑:ok %s、skip %s;沙盒裡多出來的只有 %s(庫的 wal / shm,沒有任何匯出夾)' % tuple(s6)))
    g = f['⑦ G-48:manager 打 /api/ie/export/<header_id> 三個 header 的 status']
    subs.append(('⑦ G-48(manager 按那顆鈕 /api/ie/export/<header_id> 三個 header 全回 400)現在量得到會紅 —— 重量那個形狀', ok(all(x == 200 for x in g)),
                 'manager 打三個 header %s ⇒ G-48 的形狀沒有重現(07_GAP G-48 仍開著 ⇒ 交中樞:標記過期)' % g))
    return subs, ''


# ───────────────── 180 · 功能 41 備份落點與還原權限 ─────────────────
def seg15():
    d = J('bak')
    f = d['功能41']
    subs = []
    v = {r: f['① / ④ / ⑤ %s 開 /backup-admin' % r] for r in ('manager', 'editor', 'viewer', 'admin')}
    subs.append(('① manager / editor / viewer 畫面上看不到還原入口(節點數 = 0;點了被擋不算)', ok(all(v[r]['還原入口節點(含 onclick 有還原字樣)'] == 0 for r in ('manager', 'editor', 'viewer'))),
                 '沙盒三個角色開 /backup-admin:還原入口節點 %s(admin 對照 %s)%s' % ({r: v[r]['還原入口節點(含 onclick 有還原字樣)'] for r in ('manager', 'editor', 'viewer')}, v['admin']['還原入口節點(含 onclick 有還原字樣)'], tail(d))))
    st = {r: f['② / ③ %s 直呼 POST /api/backup/restore (status, 四張表列數前後相同, 表清單相同)' % r] for r in ('manager', 'editor', 'viewer')}
    subs.append(('② 三個角色直呼還原那支 API ⇒ 403 / 405 / 409', ok(all(x[0] in (403, 405, 409) for x in st.values())), '直呼(帶真的備份檔名)status %s' % {r: x[0] for r, x in st.items()}))
    mk = {r: f['③ %s 呼叫前寫的標記列還在(被還原蓋掉就會不見)' % r] for r in ('manager', 'editor', 'viewer')}
    subs.append(('③ 回頭查 DB:那一趟之後庫沒有被蓋掉(不得只看回應碼)', ok(all(mk.values()) and all(x[1] and x[2] for x in st.values()) and f['④ admin 還原後:還原前才寫的標記列不見了'] is True),
                 '每個角色呼叫前在沙盒庫寫一列標記 ⇒ 呼叫後標記還在 %s、四張表列數與表清單不變 %s;選別度:admin 真的還原那一趟,還原前寫的標記列不見了 %s(⇒ 被蓋掉的話量得到)' %
                 (mk, {r: (x[1], x[2]) for r, x in st.items()}, f['④ admin 還原後:還原前才寫的標記列不見了'])))
    subs.append(('④ admin 進得去(不得只驗擋住了)', ok(v['admin']['還原入口看得見'] >= 1 and f['④ admin 直呼還原 (status, ok)'] == [200, True]),
                 'admin 開頁還原入口看得見 %s 顆;admin 真的還原 %s、標記列被蓋掉 %s' % (v['admin']['還原入口看得見'], f['④ admin 直呼還原 (status, ok)'], f['④ admin 還原後:還原前才寫的標記列不見了'])))
    subs.append(('⑤ /backup-admin 找不到任何指定本機落點的輸入格(0),而指定異地落點那一格找得到、存得住、重整後值還在', ok(all(v[r]['本機落點那一類輸入格(標籤含 本機 / DailyDbBackupDir / 第一個資料夾 / backup_dir)'] == 0 for r in v)
                                                                                     and v['manager']['異地落點輸入格(#offsite)在'] and f['⑤ manager 異地那一格:存檔回應'] == 200 and f['⑤ 重整後那一格的值 = 剛打的'] and f['⑤ 庫 app_settings 那一格 = 剛打的']),
                 '本機落點輸入格 %s;manager 那頁輸入格 %s;異地那一格:存檔 %s、訊息已儲存 %s、重整後值還在 %s、庫 app_settings 那一格 = 剛打的 %s' %
                 ({r: v[r]['本機落點那一類輸入格(標籤含 本機 / DailyDbBackupDir / 第一個資料夾 / backup_dir)'] for r in v}, v['manager']['輸入格(標籤)'], f['⑤ manager 異地那一格:存檔回應'],
                  f['⑤ 存完畫面訊息含已儲存'], f['⑤ 重整後那一格的值 = 剛打的'], f['⑤ 庫 app_settings 那一格 = 剛打的'])))
    subs.append(('⑥ 錨:⑤ 少的那一格是 Jim 裁掉的(ADD_R【三】)⇒ 不是缺口,下一個人不得補上去', ok(all(v[r]['本機落點那一類輸入格(標籤含 本機 / DailyDbBackupDir / 第一個資料夾 / backup_dir)'] == 0 for r in v)),
                 '四個角色的頁上本機落點輸入格都是 0(沒有人補上去)'))
    return subs, note_ok(15)


SEGS = {i: f for i, f in enumerate([seg01, seg02, seg03, seg04, seg05, seg06, seg07, seg08, seg09, seg10, seg11, seg12, seg13, seg14, seg15], 1)}


def done_map():
    m = {}
    if os.path.exists(RES):
        for ln in io.open(RES, encoding='utf-8'):
            if ln.strip():
                d = json.loads(ln)
                m[d['seg']] = d
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seg', type=int, nargs='*')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    items = json.load(io.open(LIST, encoding='utf-8'))['items']
    h = head()
    done = done_map()
    ls0 = B9.live_sha()
    for k in a.seg or sorted(SEGS):
        if not a.redo and not a.dry and k in done and done[k].get('head') == h and done[k]['verdict'] != '檢查程式錯(不計)':
            print('第 %d 段 / 共 %d 段:已跑過(%s),不重跑' % (k, len(items), done[k]['verdict']))
            continue
        it = items[k - 1]
        print('第 %d 段 / 共 %d 段:%s' % (k, len(items), it['id']), flush=True)
        try:
            subs, note = SEGS[k]()
        except Exception as e:
            import traceback
            subs, note = [('檢查程式', '程式錯', '%s: %s | %s' % (type(e).__name__, str(e)[:300], traceback.format_exc()[-900:]))], ''
        v = B9.verdict(subs) if all(s[1] in (P, F, X) for s in subs) else '檢查程式錯(不計)'
        rec = {'seg': k, 'n': it['n'], 'id': it['id'], 'line': it['line'], 'verdict': v, 'head': h,
               'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'subs': [{'k': s[0], 'r': s[1], 'got': s[2] if isinstance(s[2], str) else json.dumps(s[2], ensure_ascii=False, default=str)} for s in subs], 'note': note}
        for s in subs:
            print('   %s %s —— %s' % (s[1], s[0], str(s[2])[:1500]))
        print('   ⇒ %s%s' % (v, ('  註:' + note) if note else ''), flush=True)
        if not a.dry:
            io.open(RES, 'a', encoding='utf-8').write(json.dumps(rec, ensure_ascii=False) + '\n')
    ls1 = B9.live_sha()
    print('5140 真庫 sha256 前 16:開場 %s / 收尾 %s(不變 = %s)' % (ls0, ls1, ls0 == ls1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
