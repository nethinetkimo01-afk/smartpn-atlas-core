# -*- coding: utf-8 -*-
"""第 21 批結果檔:呼叫 tools\\redrun_report.py 21 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪開場:依據 031 第四項 `python tools\\order_gate.py check 031 "第四項"` ⇒ exit 0(動手前跑);5140 station.db 開場雜湊 f07dd7e3384179f2。'
    'HEAD 由上一批的 22c52c4 換成 b1ce616(055 第二項那一刀,只動 tools)⇒ b07 HTTP 量表的舊落檔(b07_http_main 與七個破壞案)HEAD 對不上,'
    '原樣搬進 `D:\\smartpn-station\\沙盒\\032_recheck\\b21_舊HEAD落檔_20261027T1240\\`(沒刪、沒沿用),本輪全部重量。',
    '量測件(全部本輪重量,HEAD b1ce616):b07 HTTP 主趟 + 13 個破壞案(NOLOCK / ALWAYSLOCK / NOTXN / ALWAYSROLL / EVER200 / NOEXIST200 / ROLE200 / OKFALSE200 / REJ_BLANK / REJ_STORE_EMPTY / NOTE400 / EDCALL / DL_NOGATE;'
    'Flask test_client,不起服務,每趟收尾回頭查 5140 真庫 sha256 不變);瀏覽器(經 heavy.py run 4):b07 pr102 / vpages、b08 scan / ahttp / backup(main / LISTOPEN / NOGATE / FAKE)/ stage,'
    '再加 205 的兩個瀏覽器破壞案 PR_CANCEL / PR_BLANKNULL(redrun_probe.py 換樹)。DL_NOGATE 落檔了但沒用上(206 ① 基線本身不合)。',
    '工具自己的錯(照實記,判定以修後那一趟為準;結果 jsonl 每段取最後一筆):'
    '① 一次 Bash 誤打空的 heredoc,被 block_heredoc hook 擋下、沒執行;② 一次 Bash 開頭留了光禿禿的 `python -`(等 stdin)卡 2 分鐘,移背景後停掉,那一趟的改檔一個都沒做,改用 Edit 重做;'
    '③ 第 204 條第一趟:mini_dc 對【函式型破壞】的命中數比對寫錯(%d 吃到 None)⇒ 記【紅向程式錯(不計)】,修後重跑;'
    '④ 第 207 條第一趟:換掉 B8.need 之後 lambda 裡又呼叫 B8.need ⇒ 呼叫到自己、RecursionError ⇒ 四道記成跑不了(破壞後量測程式例外),是工具錯不是量表崩;改成先存原本那一支(B7_NEED0 / B8_NEED0)後 --redo 重跑;'
    '⑤ 第 202 條第一趟:ROLE200 / NOTE400 / EDCALL 三案還沒落檔就先跑 ⇒ 三道記【破壞造不上去】;等落檔後 --redo 重跑(同一份量表);第 206 條同時 --redo(③ 用到 b07_vpages)。',
    '交中樞:(a) 第 203 條 ③ 不翻紅:借來的 b07 seg11 ③【三案都量了】寫死判【過】;量表改成只跑 ㈠(㈡ ㈢ 當成照預期)⇒ ③ 仍過,而且 ② 由不合翻成過 —— 只跑 ㈠ 會把 ② 洗綠。'
    '(b) 第 204 條 ④ 不翻紅:10_SPEC 複本在 15-5-c 節尾加一句【按取消 ⇒ lock_history 0 列變動:本節宣告已修好、驗收過】⇒ ④ 仍過(那一格寫死【過】)。'
    '(c) 第 205 條 ④ 不翻紅:樹複本在 approveCurrentStage() 的 AtlasDialog.prompt({…}) 後加回 `|| \'\'` ⇒ ④ 仍過(④ 的 regex 只認前面不是「.」的 prompt(,AtlasDialog.prompt 只計總數、不檢查 `|| \'\'`);同一破壞 ⑤ 有效翻紅。'
    '(d) 第 205 條 ② PR_BLANKNULL 造不上去:前端改成留白送 note:null,瀏覽器實量 lock_history 最後一列 note 仍是空字串(text)⇒ 後端把 null 收成空字串,紅向欄要的【寫入 null】在前端那一層造不出來。'
    '(e) 第 207 條兩道不翻紅:① 母體與 viewer 量測列都清空 ⇒ ② 仍過(0 + 0 = 0,空桶恆綠),③ 還由不合翻成過;② 把一頁進得去的頁改記 http 403(算進進不去的、沒寫為什麼)⇒ ② 仍過(量表不要求寫原因)。'
    '(f) 第 210 條 ④ 不翻紅:10_SPEC 複本 15-6a-2-c 標題後加【打架已裁完】⇒ ④ 仍過(量表只看【裁:以【甲】為準】在不在);③ 只落節點數不落可見性 ⇒ 量表 KeyError 崩(記跑不了)。'
    '(g) 第 209 條【一般化段】③:量表 二③ 乙那一格寫死 0、判準只看甲 > 0 —— 紅向欄要的破壞(乙跳過不量)就是現狀,造不上去;【反證段】① 兩道要改 3_過程\\工具\\_c903_entry_map.py 判法,本輪沒造。'
    '(h) 第 201 條 ③④⑤、202 條 ①、203 條 ①②、204 條 ②、206 條 ①、207 條 ③④、208 條 二②③ / 四② / 四⑤ / 五①、209 條 三① / 四④ / 六②、210 條 三① / 四① 基線不合,實得與「查 · 已實作退回」第 7、8 批同型。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '21', '--wall',
       '12:33~12:59 共約 26 分(本機時鐘;結果 jsonl 第一筆 12:47:06、最後一筆 12:58:19):HTTP 主趟 1 分 + 13 個破壞案依序各約 1 分(背景);瀏覽器基線 9 件經 heavy 類 4 依序;205 兩個瀏覽器破壞案排在其後;10 段主程式分段跑(第 2 / 6 / 7 段 --redo 一次)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
