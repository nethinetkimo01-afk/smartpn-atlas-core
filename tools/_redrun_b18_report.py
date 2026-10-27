# -*- coding: utf-8 -*-
"""第 18 批結果檔:呼叫 tools\\redrun_report.py 18 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '工具自己的錯(照實記):① 開場找 07_GAP / 02_OUT 位置時跑了一次 DC 全樹 find,沒經 heavy.py(A-4 封閉清單第 1 類),跑完才發現;之後一律單檔 grep。'
    '② 一次 Bash 誤打 heredoc,被 block_heredoc hook 擋下、沒執行。③ 一次指令開頭留了光禿禿的 `python - < /dev/null`,卡 2 分鐘,手動停掉,那一次的檔案替換沒做,改用 Edit 重做。',
    '工具自己的錯(量表 / 破壞,判定前修好、照實記):④ 第 176 條 5-9-13-13 那一句實際是【本節★沒有裁】,量表第一版沒去掉 ★ 判成找不到;⑤ 第 175 條 15-3 那 3 行第一版取到說明段最後一行;'
    '⑥ 第 177 條 ② 計分那一句的 regex 漏寫括號字面;⑦ 第 178 條 ① 第一版把裁斷機 D1 / D2 系統不回逐列標時判成不合,拆成 ①a(17 列)/ ①b(D1 / D2,量不到);'
    '⑧ 截圖重複第一版把 /api/me 延遲那四張(fail-open 反面量,不屬驗收那幾趟)算進去;⑨ 07_GAP 沒有 G-202~G-209 第一版判不合,改判跑不了(驗收欄另指的未解清單 / 00_待辦 本批沒查到在哪)。',
    '工具自己的錯(第 2 段第一趟不計):第 172 條 ⑥【_require_locker() 不是逐字 != \'manager\'】第一趟的破壞是在函式開頭加 return None —— 字面 != \'manager\' 沒動到,破壞不是紅向欄指定那一處,'
    '量表照過 ⇒ 第一趟記成不翻紅是工具錯,不是驗收恆綠;改成把本體那一句改成 not in (\'manager\', \'admin\') 重跑 ⇒ 有效翻紅。同型的 174 ⑧ 跑之前就改了。第 4 段第一趟 2 道指錯子項序號(20 → 19)、N8b 字面在 app.py 有 2 處,修後重跑。',
    '交中樞:(a) 本批基線不過的主因多數是規格數字 / 字面過期(172 鎖定兩格 410、【閘 2】8 處、route 5 格;174 _require_manager 呼叫點 55;175 遮整行 = 遮字元 = 1)與沙盒前置(假 id 被分派閘 403 ⇒ editor 那幾格【非 403】的對照組全部基線不過),照判法記跑不了,沒改驗收;'
    '(b) 07_GAP 沒有 G-202~G-209,這幾個編號的清單位置待中樞指;(c) 177 / 179 真畫面走幕沒有現行量表(sim7_act4 / act7 檔頭已作廢);180 7-6 / 7-7 本批沒做真畫面那一趟(下一輪可補),7-4 沙盒只有一個 editor 帳號,7-5 沙盒站不認 fault_at;'
    '(d) 180 7-1 紅向欄自己寫【要中樞裁 7-1 改看哪一格】(生產目標欄已整欄移除)。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '18', '--wall',
       '07:54~08:59 共約 65 分:瀏覽器探針經 heavy 類 4(base 1 趟 08:01~08:03、25 個變體 08:05~08:55 每趟約 2 分);HTTP 探針 4 趟;verify_spec92 複本 6 趟(各約 90 秒)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
