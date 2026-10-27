# -*- coding: utf-8 -*-
"""第 19 批結果檔:呼叫 tools\\redrun_report.py 19 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪是上一輪無聲死亡後的重做(死在【第 18 批做完(commit 4c96788);下一件 第 19 批】):開場查第 19 批沒有任何清單 / 結果檔 / 工具留下,整批從頭做,沒有沿用任何半成品。',
    '工具自己的錯(照實記):① 開場找 3872.5209 / order_check 時在工作樹跑了一次 grep -r(全樹,沒經 heavy.py,A-4 封閉清單第 1 類),超過 2 分鐘被移到背景,當場停掉;'
    '之後一次對 DC 版本線的 git grep(全 DC 追蹤檔)也超時移背景、當場停掉;之後一律 git ls-files 篩檔名 + 單檔 grep。② 一次 Bash 誤打 heredoc,被 block_heredoc hook 擋下、沒執行。'
    '③ 產清單那一步在 bash -c 裡用 python 讀中文路徑,編碼錯讀不到(清單本身已由 redrun_545_list.py 落檔,不影響)。',
    '工具自己的錯(量表 / 破壞,照實記,判定以修後那一趟為準;結果 jsonl 每段取最後一筆):④ 第 189 條 ③ 抽數 regex 第一版把負向 lookahead 放在小數點後面,四個數全撈成 None —— 在只印基線的預跑(tools\\_redrun_b19_base.py)就抓到,沒進結果檔;'
    '⑤ 第 184 條 ④ 第一趟量表扣【本節自己】寫成前綴比對 `## 11-a`,把破壞造出來的 `## 11-a2` 也扣掉 ⇒ 第一趟記成不翻紅是工具錯,不是驗收恆綠;改成只扣 `## 11-a` 那一節本身後重跑 ⇒ 有效翻紅;'
    '⑥ 第 181 條 ②【名稱欄清空被擋】那一道,破壞後別的案(B 裁斷機四欄、其餘結構)母體 0(該 Model 每一列都缺名稱 ⇒ 全進基線缺)沒有【擋】鍵,量表前兩趟 KeyError 崩 ⇒ 改成母體 0 那一案算沒量到(不是過)後重跑 ⇒ 有效翻紅'
    '(破壞後【名稱欄】那一案實得 擋 = True,同時 B 四欄記【母體 0】,兩件都照列在實得裡)。',
    '交中樞:(a) 第 187 條 ③ 不翻紅:借來的第 6 批 seg10 判法只量【同 display_name 多筆的組數 ≥ 1】,沙盒把 display_name 接上 EOLR(同名 N 筆拆成兩個鞋名)後組數 14 → 8 仍 ≥ 1 ⇒ 判準對【拆掉一部分】是恆綠;照判法第 9 點沒改驗收。'
    '(b) 第 187 條 ①② 紅向欄指的 21 筆「(N Prs」矛盾 / 含 Target Output 是 129 快照的數,5140 庫複本兩者都是 0 筆 ⇒ 破壞造不出可翻的列;⑤ 沙盒 backfill 後 display_name 與 ob_header 原文 0 列不同 ⇒ 【拆解回寫】造不出異動;④ 基線本身不過(5140 ie_version 0 列、backfill_ie_version 產品碼沒有呼叫點、列表頁沒有「待確認」徽章 —— 第 6 批已記)。'
    '(c) 第 185 條 ① M2 合併規格沒有【輸出欄】清單、④ 加進 11-b 的那一顆是 107 筆一起收的(93188fd9,其中 M2_編制表 6 檔)分不出這一刀;② 3-3-b 那一式逐字 0 處(3-3-b 寫半形 =)、全半形正規化後 1 處,判準照正規化。'
    '(d) 第 190 條三條基線都指不到東西:【現況與規格不符】逐筆清單查不到;order_check.py 本輪實跑 rc=3【母體不可信:五份檔少一份 2_指令\\03_派工.md】;基線2 沒凍結過(14_進度看板)。'
    '(e) 第 184 條 ① 驗收欄沒給倒推鏈 / 交付清單 / 工單 / 可測清單的封閉清單,執行端照字面取 175 份(2_指令 全部 .md、3_過程\\工單、1_規格 / 3_過程 檔名含 倒推 / 交付 / 可測 / 清單),命中 0;母體口徑待中樞追認。'
    '(f) 第 181 條 ② test_t1 本輪重跑仍 35 綠 / 16 紅 / 5 作廢(A-4e / f / h 紅,C-450 送審不擋);④ precheck warnings 恆空、產品碼「超界」0 處 —— 與第 6 批同。第 182 條 ② 兩張表 5140 已存在(那一句已過期)、第 188 / 189 條 O17 指不出哪一份真檔 —— 與第 6 批同。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '19', '--wall',
       '09:25~09:50 共約 25 分:沙盒庫量表 tools\\redrun_b19_db.py base + 8 變體(每趟約 12 秒);test_t1 經 heavy 類 4 一趟(09:40 落檔);10 段主程式兩趟(第 1 / 4 / 7 段修量表後重跑)']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
