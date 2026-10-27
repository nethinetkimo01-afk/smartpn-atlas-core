# -*- coding: utf-8 -*-
"""第 25 批結果檔:呼叫 tools\\redrun_report.py 25 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪開場:依據 031 第四項。第一次 `python tools\\order_gate.py check 031 "M1"` ⇒ exit 2(標題片段對不到執行項,沒有動手);改用 `check 031 "545 條紅向分批實跑"` ⇒ exit 0 才開工。5140 station.db 開場雜湊 f07dd7e3384179f2,每一趟收尾相同。',
    '先跑七支借來量表的基線(`tools\\_redrun_b25_base.py`,只讀,落檔 沙盒\\redrun\\b25_base.jsonl)與三支自寫量表 + R2 的基線(`tools\\_redrun_b25_jbase.py`,只讀),只對基線過的子項造破壞;基線不合 / 跑不了的子項那幾道由 go() 判跑不了。本批沒有瀏覽器段;245 R2 那一道複製 HEAD 樹複本 1,323 個檔(不到 A-4 第 3 類 1 萬檔門檻),沒有經 heavy.py 的重活。',
    '借量表對照:241 / 242 / 243 / 245 / 246 / 247 = acc_032_recheck_b10 seg07 / 08 / 09 / 11 / 12 / 13;249 = acc_032_recheck_b11 seg01。244 §25-4、248 §26-6、250 §27-1 不在「查 · 已實作退回」那 326 條裡、沒有現成量表 ⇒ 照驗收方式欄逐字自寫 j244 / j248 / j250(同第 23 批 222 的做法)。破壞一律造在 D:\\smartpn-station\\沙盒\\redrun\\b25\\ 底下的複本、或量表讀進來之後的深拷貝(10_SPEC 複本換 B4.SPEC、07_GAP 複本換 B10.GAP、語言表沙盒複本、git show 回傳深拷貝、C831 / C832 / C833 落檔深拷貝或全文多一格、HEAD 樹複本)。',
    '標【這一道改的是報告怎麼寫 / 量法換成另一把尺】的道記跑不了(同第 23、24 批)。',
    '工具自己的錯:(a) 開工查 §25-4 的落檔時,我在 Bash 直接對整個 DC 樹跑了一次 grep -r(全樹掃描,屬 A-4 第 1 類重活,應經 heavy.py),跑到 120 秒逾時轉背景,我發現後當場停掉,沒有跑完、結果沒有用;之後改成只讀點名的幾份落檔。'
    '(b) j250 ③ 第一版取 ctxLock() 函式體最後一行(那是 catch),量成不合;看原碼 loadAll(); 是 try 區塊 }catch( 之前那一句,量法改成取那一句,改完才開跑主程式(只動到基線試跑)。'
    '(c) 第 2 段第一趟【三個呼叫端任一支不接】判不翻紅,查實是我造錯:j.notice 改成 j.noticeB25 仍含 j.notice 字樣;改成 j.nB25otice 後 `--redo` 重跑翻紅。'
    '(d) 第 8 段第一趟 ③ ⑤ 兩道破壞造不上去:我用的是去掉 ★ 之後的字面,10_SPEC 原文帶 ★★;另 j248 ⑤ 量的是整節,驗收欄 ⑤ 自己就引了那一句 ⇒ 本文那一句拿掉也照樣找得到(自寫量表會恆綠)。字面改成原文、量法改成只量【驗收】之前的本文,`--redo` 重跑翻紅。第一趟那幾筆仍留在 jsonl(append 不覆寫),結果檔取每段最後一筆。'
    '(e) 收尾 commit 時有一次 Bash 誤打 heredoc 寫 commit 訊息,被 block_heredoc hook 擋下、沒執行,改用 Write 寫訊息檔再 git commit -F(第 22~24 批記過同一類錯,本批再犯)。',
    '交中樞:(a) 243 §第二十五部 ②【errText() 與檔上那一段差一個字】:換一個字、長度不變 ⇒ 不翻紅(照實記);C831 落檔只記了 errtext_src_len(長度),量表只能比長度 ⇒ 這一把尺分不出同長度的改字;多一個字那一道有效翻紅。'
    '(b) 250 §27-1 ①【引得到】基線不合:27-1 引的是「`render()` / `applyRoleUI()` 是替身 ⇒ `loadAll()` 之後…本輪沒有量。」,26-9 L-2 現查是「`render()` 與 `applyRoleUI()` 是替身(只記被叫到幾次)—— `loadAll()` 之後…本輪沒有量。」,不是逐字相同(去空白後 0 處)。'
    '(c) 248 §26-6 ④ 基線不合:C833_實得 loadfail_zh = 「載入失敗：HTTP 500」(全形冒號),條文寫「載入失敗:HTTP 500」(半形);換成半形才相同。'
    '(d) 245 §25-6 ① 基線不合(HEAD lock_model() 回的那一包沒有 error_args 鍵)、⑤ 基線不合(HEAD review_queue.html AtlasDialog.alert 標題有三個仍硬編中文:反審核失敗 / 通過失敗 / 駁回失敗),與「查 · 已實作退回」第 10 批同一組實得。'
    '(e) 244 §25-4 ③ ④:C832 落檔只記了差異鍵名,三列 A / B 兩趟 code_dir 的值與逐鍵比的那把尺(C-832 harness)都不在 ⇒ 判準指向的東西查不到。'
    '(f) 241 §24-7 四個子項基線全跑不了(C-831 修補器不在、量的是那一刻工作樹);242 ④、243 ④ ⑥、246 ① ④、247 ① ② ④、249 ③後半 ④ 量不到 · 不碰 129 或 harness 不在,與第 10、11 批同。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '25', '--wall',
       '14:54~15:10 約 16 分(本機時鐘;結果 jsonl 第一筆 15:07 起、最後一筆 15:09):讀十條紅向欄與借來量表、寫主程式與三支自寫量表約 12 分;基線約 1 分;10 段主程式分四趟跑(1~5、2 --redo、6~10、8 --redo)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-2500:], r.stderr[-1500:])
sys.exit(r.returncode)
