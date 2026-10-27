# -*- coding: utf-8 -*-
"""第 24 批結果檔:呼叫 tools\\redrun_report.py 24 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪開場:依據 031 第四項 `python tools\\order_gate.py check 031 "第四項"` ⇒ exit 0(動手前跑);5140 station.db 開場雜湊 f07dd7e3384179f2,每一趟收尾相同。',
    '先跑十支借來量表的基線(`tools\\_redrun_b24_base.py`,只讀,落檔 沙盒\\redrun\\b24_base.jsonl),只對基線過的子項造破壞;基線不合 / 跑不了的子項那幾道由 go() 判跑不了。本批沒有瀏覽器段、沒有全樹掃描,沒有經 heavy.py 的重活。',
    '借量表對照:231~235 = acc_032_recheck_b09 seg07 / 08 / 09 / 14 / 15;236~240 = acc_032_recheck_b10 seg01~05。破壞一律造在 D:\\smartpn-station\\沙盒\\redrun\\b24\\ 底下的複本、或量表讀進來之後的深拷貝(10_SPEC 複本換 B4.SPEC、database.py 讀進來之後改一處、git 回傳深拷貝、C830 / C831 落檔深拷貝、子行程落檔深拷貝、樹複本)。',
    '標【這一道改的是報告怎麼寫 / 量法換成另一把尺】的道記跑不了(同第 23 批):紅向欄那一句破壞的是報告寫法或量法本身,在庫 / 程式樹 / 文件複本上造不出讓同一個驗收子項翻的輸入。',
    '236 §23-6 ①【6 條 GET 少打一條】:B·off 那一趟 cfg 拿掉一條之後,量表後段逐條取 6 條 route ⇒ KeyError 崩(不是判不合)⇒ 照判法記跑不了(破壞後量測程式例外),實得照列。',
    '工具自己的錯:第 3、4 段第一趟各判【不翻紅】,查實得都是我造破壞造錯 —— (a) 233 ② 改名時把每一支檔裡開頭是【ZONE_ALIAS = {】的行都當定義行留下,tools\\spec_vs_system.py L24 也是一行定義 ⇒ 會叫剩 2 處、量表照過;改成只留 flask_backend/database.py 那一行。(b) 234 ④ 換上去的那一行註解字面含【ie_excel_ok()】,量表找【同一行有 ie_excel_ok() 又有 公式】照樣找到;註解改掉。兩段改完 `--redo` 重跑,結果檔取每段最後一筆;第一趟那兩筆仍留在 jsonl(append 不覆寫)。'
    '另:修 233 那一處時有一次 Bash 誤打 heredoc,被 block_heredoc hook 擋下、沒執行,改用 Edit(第 22、23 批記過同一類錯,本批再犯)。',
    '交中樞:(a) 231 §21-4 四個子項基線全不合(get_model_ie_sheet 裡已經沒有【else: zones_order = ie_zones_for(seg)】那一行、EXCEL_ZONE_ORDER 那一道不在且 cutting 10 不是 9、ie_zones_with_source 已移除、error 是全形括號)⇒ 整條 11 道跑不了;'
    '(b) 232 ①(條文那 9 行是半形冒號逗號、5d6fadb 那一份是全形)、233 ①(那一刻工作樹查不到)③(三處註解逐字 0 處)、236 ④ (b)(/api/ie_zones 已被 C-835 收掉)基線不合 / 跑不了;234 §23-4 ①②③⑤ 前置不成立(5140 庫 snapshot 0 筆不是 3、C830 那一刻的起手庫不在)、235 ① ③ ④、237 ③ ④、238 ③、239 ⑤、240 ④ 基線本身不合,與「查 · 已實作退回」第 9、10 批同一組實得(C-831 / C-835 / C-836 之後碼改了、行號漂、母體數字變了);'
    '(c) 235 ② ㈠、237 ⑤、238 ① ⑤ 要碰 129 ⇒ 量不到 · 不碰 129;240 ② C-831 的量測 harness 不在 ⇒ 判準指向的東西查不到。本批沒有不翻紅的條。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '24', '--wall',
       '14:24~14:36 共約 12 分(本機時鐘;結果 jsonl 第一筆 14:31:54、最後一筆 14:35:04):先跑十支量表基線約 1 分;10 段主程式分三趟跑(1~5、3 / 4 --redo、6~10)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
