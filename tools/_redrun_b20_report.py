# -*- coding: utf-8 -*-
"""第 20 批結果檔:呼叫 tools\\redrun_report.py 20 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪是上一輪無聲死亡後的重做(死在【第 20 批:HTTP 主趟基線(b07_http main)】,最後心跳 10:00:03):開場把上一輪留在沙盒的半成品'
    '(b07_http_main / UNGROUP / SEQHOLE 的 .json / .db、b07_red_UNGROUP_1 / b07_red_SEQHOLE_1、b07_tree_22c52c4、b07_scan_main.json、b07_http_bk / b07_http_share)'
    '原樣搬進 `D:\\smartpn-station\\沙盒\\032_recheck\\b20_上一輪殘留_20261027T1000\\`(沒刪、沒沿用);第20批_清單.json 用 redrun_545_list.py --batch 20 重產,'
    'sha256 前 16 碼 073e37adc55c94ab 與上一輪那份相同(上一輪那份也複製一份進殘留資料夾);上一輪留在工作樹、沒 commit 的 tools\\redrun_b20_http.py(五個破壞案)逐行看過後沿用程式碼,'
    '本輪加 GHOST / ORPHAN 兩案;HTTP 主趟與七案全部本輪重跑(b07 HTTP 量表 = acc_032_recheck_b07_http.py 一字不改,Flask test_client,不起服務、不開瀏覽器;每趟收尾回頭查 5140 真庫 sha256 不變 = True)。',
    '工具自己的錯(照實記):① 本輪動手前沒有先跑 order_gate,到收尾前才補跑 `python tools\\order_gate.py check 031 "第四項"` ⇒ exit 0(可執行:031〈四 · 第四項:545 條紅向分批實跑〉三欄齊)—— 順序錯,結果沒變;'
    '② 一次 Bash 誤打空的 heredoc,被 block_heredoc hook 擋下、沒執行。',
    '工具自己的錯(量表 / 破壞,照實記,判定以修後那一趟為準;結果 jsonl 每段取最後一筆):'
    '③ 第 191 條 (一)③ 第一趟撈【引介句】沒扣本節自己的【驗收】段,而驗收段引了【寫規格的人】⇒ 破壞後仍撈得到、第一趟記成不翻紅是工具錯;扣掉驗收段後重跑 ⇒ 有效翻紅;'
    '④ 第 198 條 ④ 第一趟門檻字句撈到驗收段自己當反例引的【效能要達到 X】⇒ 基線誤判不合;改成扣驗收段後重跑 ⇒ 基線過、破壞後不合;'
    '⑤ 第 195 條 ③【多 1 列】第一趟 INSERT 漏了 machine_type.seq(NOT NULL)、第二趟造法描述把函式丟進字串 join ⇒ 兩趟都記【紅向程式錯(不計)】;改成複製最後一列後重跑 ⇒ 有效翻紅;'
    '⑥ 第 197、200 條第一趟:借來的 b07 seg04 / seg08 有幾項實得是 dict,共用的 R.dao 切片崩 ⇒ 記【紅向程式錯(不計)】;改成實得一律轉字串後重跑。',
    '交中樞:(a) 第 194 條 ③ 不翻紅:驗收 ③ 的反向案逐字【在任一張 IE 表加一個 `month` 欄 ⇒ ② 必翻紅】,而 ② 只拿 13-4-1 那張表的六個中文欄名去撞 PRAGMA,`month` 不在六名之內 ⇒ 沙盒真的加了 month(PRAGMA 實得加上 = True)② 仍 0 命中、仍過;'
    '驗收 ③ 自己的基線也因此不合(加 month 後 ② 沒翻紅;PRAGMA 還原逐格相同、三個路徑都回原狀)。照判法第 9 點沒改驗收。'
    '(b) 第 195 條 ④ 不翻紅:借來的 b07 seg02 ④ 那一格寫死判【過】;沙盒庫複本 DROP lock_history、量表那一欄改成不單列(= 併進命中 0)⇒ 仍過。'
    '(c) 第 196 條 ① ORPHAN(刪道不清 model_ie_row_actual / model_ie_post_actual)造不上去:主趟與破壞案的孤兒列都是 [0, 0] —— b07 HTTP 量表刪的那一道本來就沒有實際人數列;另 b07 HTTP 量表的【刪除道】那一列本身不量孤兒列(只量列數 / id / 其餘逐格 / 分區小計)。'
    '(d) 第 197 條 ③ SAVEAS_DEAD(另存最後一步恆丟例外):b07 HTTP 量表在前段建草稿版就要另存,另存 400 ⇒ 斷言崩、只落半份 b07_http_SAVEAS_DEAD.json.crash.json ⇒ 照判法記跑不了(破壞後量測程式崩,不是判不合)。'
    '(e) 第 198 條 ① 本節那張表【新表】那一格只寫【1 張】、沒有表名 ⇒ 版本層 / 欄位層兩張表存不存在量不到;② 07_GAP.md 撈不到 14-2-a / 稽核軌跡 / 欄位層 任一詞,而條文逐字【已列 3_過程\\07_GAP.md】⇒ 基線不合。'
    '(f) 第 191 條 (二)①②、(三)①、(四)①②③ 與第 192 條全部五項:驗收欄沒給母體的撈法、沒指名【那一次 / 那一圈 / 那一條 / 那一趟的落檔】⇒ 照實記量不到,沒有替它補母體。'
    '(g) 第 196 條 b07_list.json(瀏覽器量的【新增 Model】MP 三欄字面、【產能導出】viewer 鈕)本輪沒跑(類 4),那兩列基線 / 破壞後都記不合,不是本條任何一道的指定列。'
    '(h) 第 193 條 ⑤、第 195 條 ①②、第 196 條 ②③⑤、第 197 條 ①、第 199 條 ①②④、第 200 條 ①③⑤ 基線不合,實得與「查 · 已實作退回」第 6、7 批同。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '20', '--wall',
       '10:24~10:45 共約 21 分:HTTP 主趟 b07_http main 一趟(約 1 分)+ 破壞案七趟(UNGROUP / SEQHOLE / SAVEAS_HALF / SAVEAS_DEAD / MGR_WRITE / GHOST / ORPHAN,背景依序,每趟 1~3 分);'
       '10 段主程式三趟(第 1 / 5 / 7 / 8 / 10 段修量表後重跑、第 6 段等 GHOST / ORPHAN 落檔後跑)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
