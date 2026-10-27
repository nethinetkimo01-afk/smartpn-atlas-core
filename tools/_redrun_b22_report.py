# -*- coding: utf-8 -*-
"""第 22 批結果檔:呼叫 tools\\redrun_report.py 22 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪開場:依據 031 第四項 `python tools\\order_gate.py check 031 "第四項"` ⇒ exit 0(動手前跑);5140 station.db 開場雜湊 f07dd7e3384179f2,每一趟收尾相同。',
    '量測件(本輪重量,HEAD 15e9672;上一批的 b08 落檔是 b1ce616,HEAD 對不上不沿用):瀏覽器經 heavy.py run 4 —— b08 scan(219 / 220 用)、b08 gates(218 用,17-1 七關真畫面);兩件真庫 sha256 不變。'
    'gates 第 6 關(送審 → 駁回 → 改 → 核准 → 鎖定)本輪實得【過】= False(核准那一步 activity_log 記【失敗:ART 組成已變更】)⇒ 218 ② 基線不合。',
    '211 §16-2 / 212 §16-3 / 216 §16-8 / 217 §第十七部 沒有「查 · 已實作退回」的量表可借,照驗收方式欄逐字自寫:四條驗收欄的母體(【那一份工單】/【這一圈】的步驟 / 哪一支排程、哪一份落檔、哪一份日誌)都沒指名 ⇒ 各子項照實記量不到,沒有替它補母體(同第 20 批 j192 的處理)。'
    '215 §16-7 自寫 j215:量的是 10_SPEC 16-7 那張表本身(① 10 之 10、② 標題【只有兩種可以停】+ 會停的列恰 2、⑤ 對照組),③ ④ 的【本圈 SESSION / 開場活性落檔】沒指名照實記量不到。',
    '218 §17-1 ③ 三道:b08_gates.json 深拷貝改第 7 關一格後,【三層過】照 acc_032_recheck_b08_probe.gates 那一行原式重算(probe 原式:入口節點數總和 0、可填格空、API 全在 403/405/409、DB 前後相同);量表 ② ③ 只讀 probe 算好的布林,不重算,所以只改原始數字不重算會測不到 —— 這一點照實寫在這裡。',
    '工具自己的錯(照實記,判定以修後那一趟為準;結果 jsonl 每段取最後一筆):'
    '① 一次 Bash 誤留空的 heredoc,被 block_heredoc hook 擋下、沒執行;② 一次 Bash 開頭又留了光禿禿的 `python -`(等 stdin),卡到 600 秒移背景後停掉,那一趟的改檔一個都沒做,改用 Edit 重做(第 21 批記過同一個錯,本批再犯);'
    '③ 215 第一趟:j215 讀表最後一欄只剝 ** 沒剝 ★,第 10 列【★停(唯一)】判成對不上 ⇒ 基線 ① 假紅、三道誤記跑不了;改成 ★ / ** 都剝(同 B8.flat)後 --redo;'
    '④ 213 第一趟:【只挑幾條代表】那一道用 B8.CASES[:3],量表少出三列 ⇒ ⑦ 的位置錯開、記成跑不了;改成六條照量、⑦ 只取前三條代表後 --redo;'
    '⑤ 219 第一趟:⑤ 那一道用 R.sec_span 找 8-4-8 的節範圍,跟借來量表的 sect_tree(含子節)範圍不同 ⇒ 節內撈不到 /ie/reviews、記破壞造不上去;改用 B8.sect_tree 同一支定位後 --redo。',
    '交中樞:(a) 第 219 條 ① 不翻紅:10_SPEC 複本把 19-1 表上 /ie/matrix 那一列整列刪掉 ⇒ ① 仍過 —— 借來的 b08 seg11 把 7 列寫死在量表裡(OLD7),不讀表,表上母體被收窄量不到。'
    '(b) 第 220 條 ③ 基線不合:落款(2026-08-23)之後新加的 html/js 鏈結裡指到舊路的 3 處(ie_list.html /ie/reviews、/ie/reviews#hist,review_queue.html /ie/…)⇒ 兩道跑不了;實得與「查 · 已實作退回」第 8 批同型。'
    '(c) 第 218 條 ① 基線不合:15 個節次在 00_索引.md 撈不到 12 個(只撈得到 8-4、2-2、5-6)。'
    '(d) 第 218 條 ② 一道【元素存在但按了畫面不變】要拿破壞過的樹重跑 gates 瀏覽器量測,本輪沒跑(記跑不了)。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '22', '--wall',
       '13:24~13:43 共約 19 分(本機時鐘;結果 jsonl 第一筆 13:30:51、最後一筆 13:42:26):瀏覽器 b08 scan、gates 經 heavy 類 4 依序;10 段主程式分段跑(第 3 / 5 / 9 段 --redo 一次)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
