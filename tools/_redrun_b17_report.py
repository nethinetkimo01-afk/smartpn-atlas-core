# -*- coding: utf-8 -*-
"""第 17 批:呼叫 redrun_report.py 寫結果檔,帶本批的實測耗時與第三節【工具自己的錯 / 交中樞】幾則註(逐則照實)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
WALL = os.environ.get('B17_WALL', '')
NOTES = [
    '工具自己的錯 ①:開場對照「查 · 已實作退回」分段時,一則 Bash 指令誤帶 heredoc,被 hooks/block_heredoc.py 擋下,那一則沒有執行;改用 python -c。',
    '工具自己的錯 ②:改探針那一則指令開頭誤帶一個光禿禿的 `python -`(記憶檔已記過的坑),卡滿 120 秒被移到背景,TaskStop 停掉;那一則的兩處修改沒有寫進去,改用 Edit 重做。',
    '工具自己的錯 ③:找看板檔時用 Glob 對整棵 DC 樹找(約 7.7 萬檔,屬 A-4 封閉清單第 3 類),沒有經 heavy.py;20 秒逾時自己停了、沒有結果。違反 A-4,照實記;之後改成只列指名的三個資料夾。',
    '工具自己的錯 ④:161 探針第一趟用 SQL 直接把四道插進沙盒庫,畫面送審前那一次整段存檔撞樂觀鎖 409(診斷趟 submit_base_d_rows;不加四道的診斷趟 submit_base_d_norows 送得出去)'
    ' ⇒ 那一趟的基線不是產品的行為、是我造資料的方式錯;改成走 editor 自己的寫入口(PUT ie_row ×3 + POST ie_row 插空白道)後基線過(診斷趟 submit_base_d_api 與正式 submit_base)。三個診斷趟沒有拿來判定。',
    '工具自己的錯 ⑤:163 第一次 both / none 兩個變體放同一趟,外層 timeout 595 秒先到,none 那一趟的瀏覽器被砍(落檔記錯「Connection closed」);none 單獨重跑一趟(本檔取重跑那一份)。',
    '工具自己的錯 ⑥:判定第一趟輸出接了 `| head -60`,管線關掉後 python 被 SIGPIPE 砍在第 7 段,第 7~10 段沒有寫進結果檔;第二趟前台 590 秒逾時(第 7 段 _c1083_verify 每一案約 1 分);第三趟改背景跑完(本檔第 7~10 段取那一趟)。',
    '工具自己的錯 ⑦:第 7 段第二趟 V8 那一案我寫的 INSERT 用了 activity_log 沒有的欄(username)⇒ 整段記【紅向程式錯(不計)】;改成照表結構的欄後重跑。'
    '同一趟另有兩處我自己的錯(第三趟 --redo 修掉):V5 那一道的子項索引被本支加的【V5 口徑守】蓋掉(第二趟誤記不翻紅,其實量表 V5 子項 過→不合);'
    '【V2 把 s7view 算進母體】那一道沒有寫破壞、理由空白。本檔第 7 段取第三趟。',
    '工具自己的錯 ⑧:第 10 段【五】⑤(_c987_verify.py 在 DC 版本線兩顆 commit 的 sha256 相同)基線過,但本批沒有寫這一道的破壞(要改 DC 版本線,不在沙盒複本能造的範圍)⇒ 記跑不了,不是驗收的問題。',
    '交中樞 ①(161 §8-4-2):條文逐字【照回給畫面並圈出那幾格】;基線那一趟畫面字指名到格(過),但 .bad 圈出 0 格 —— 驗收欄量的是【畫面看得到缺哪幾格】⇒ 照驗收欄判,圈格那一半驗收欄沒有量。',
    '交中樞 ②(164 / 165 / 166 §8-4-7 系列):5140 station.db 現在 sys_users 13 列、manager / editor / viewer 三個帳號不在(admin 在;C-1468 刪、C-1481 不補),ie_assignments 105 列、64 → 77 張表'
    ' ⇒ 8-4-7 ①②、8-4-7b ①②③⑤、8-4-7c V1~V4 / V6 / V7 的基線都照字面不過、跑不了;8-4-7b ④ 的三支活工具(err_alarm.py、cell_compare.py、三支 SKILL.md)在產品樹找不到 ⇒ ④-乙 量不到。',
    '交中樞 ③(167 §8-4-7d,兩道不翻紅):驗收欄指名的量表 _c1083_verify.py 的 PAT 含 s7view、V2 應得仍寫 21(C-1095 已更正:s7view 不在母體、應得 20)'
    ' ⇒ 【把 s7view 算進母體 ⇒ 必判不合】那一道量表照判合(不翻紅);V8 寫死 add(..., True)(恆合)⇒ 庫複本多一列照判合(不翻紅)。照判法第 9 點:照實記,量表沒改。',
    '交中樞 ④(169 §8-4-8-c):紅向 ⑤【對版本線逐行比】驗收欄(照抄本節三選一判那幾句)沒有這一項 ⇒ 跑不了。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '17', '--wall', WALL]
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-2000:], r.stderr[-2000:])
sys.exit(r.returncode)
