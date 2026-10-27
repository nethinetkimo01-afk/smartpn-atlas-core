# -*- coding: utf-8 -*-
"""第 23 批結果檔:呼叫 tools\\redrun_report.py 23 + 本批的牆鐘 / 工具自己的錯 / 交中樞(文字寫在這裡,不在命令列跳脫)。"""
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
NOTES = [
    '本輪開場:依據 031 第四項 `python tools\\order_gate.py check 031 "第四項"` ⇒ exit 0(動手前跑);5140 station.db 開場雜湊 f07dd7e3384179f2,每一趟收尾相同。',
    '量測件(本輪重量,HEAD aa16816;上一批的 b08 scan 是 15e9672,HEAD 對不上不沿用):b08 scan 經 `heavy.py run 4 b23_b08scan` 起(exit 0),222 ① ㈡ 那 7 頁真畫面用它;'
    'b08 樹複本 b08_tree_aa16816(git archive)本輪新建;b09 樹複本 b09_tree_aa16816 / b09_tree_5d6fadb 沿用沙盒裡已有的(git archive,同 sha)。',
    '222 §第二十部 沒有「查 · 已實作退回」的量表可借(它當時是狀態待查,不在 326 條裡),照驗收方式欄逐字自寫 j222:'
    '① ㈠ C-827 那一輪(5d6fadb..fc74882^)產品 commit 數、㈡ b08_scan.json admin 那 7 頁 http 200 且沒有被導走;② 那一輪落檔 = 9_歸檔\\歷史實得_C編號\\C827_實得_20260823.json 裡截圖字面數;'
    '③ C-827 那一支 _c827_xls.py 原樣跑在 HEAD 樹複本與塞了一條 getattr 動態呼叫的紅向樹;④ 量不到 · 不碰 129;⑤ ㈠ C-825 交付物檔在 DC 裡查不到、㈡ C-825 那兩支今天重算三頁合計 5(≠ 11)⇒ 基線不合。',
    '標【這一道改的是報告怎麼寫 / 量法換成另一把尺】的 6 道(222 ① ④、225 ③ ④、226 ⑤、227 ④ 各一道)記跑不了:紅向欄那一句破壞的是報告寫法或量法本身,在庫 / 程式樹 / 文件複本上造不出讓同一個驗收子項翻的輸入。',
    '225 §20-4 ④【產品碼差 > 0】那一道同時翻了 ③(③ 的上線鏈三支也是用同一個 5d6fadb..fc74882^ commit 數判),照實記在各子項 基線→破壞後。',
    '工具自己的錯:本批 10 段第一趟就跑完,沒有 --redo;一次 python -c 讀清單 json 用 cp950 印到終端機崩(UnicodeEncodeError),改 PYTHONIOENCODING=utf-8 重印,沒動到任何檔;收尾 commit 那一次 Bash 用了 heredoc 寫訊息,被 block_heredoc hook 擋下、沒執行,改用 Write 寫訊息檔再 git commit -F(第 22 批記過同一類錯,本批再犯)。',
    '交中樞:(a) 第 226 條 §20-5 ④ 不翻紅:HEAD 樹複本把 get_model_ie_sheet()(L7708~)裡唯一一個 `if not ie_excel_ok():`(L7733)改成 `if False:`(紅向樹 grep 實得:L7733 = `if False:   # B23:拿掉入口那一道擋`)⇒ B 格仍回 err.spec.unreadable —— '
    'C-836(L7864~L7868)把分區清單改成一律問 ie_zones_for()、問不出來丟 IeSpecUnavailable 也回同一句同一個 error_key,入口有第二道 ⇒ ④ 只量結果、分不出是哪一道擋的;【20-5 ④ 對照組】這一格量的已經不是條文點名的那一行。'
    '(b) 第 229 條 §21-1-b ②【少查一處】不翻紅:紅向樹把 ZZ假分區甲 放進 ZONES_FALLBACK,量表 fb 那一步少查 ZONES_FALLBACK ⇒ ② 仍過 —— 借來的 b09 seg05 只要求 Excel key 與 CUTTING_ZONES_SPEC 讀得到,沒要求 ZONES_FALLBACK 真的讀到(沒讀到那一處命中數就是 0)。'
    '(c) 第 224 條 §20-3 R-6、第 230 條 §21-3 R-7 驗收本身要在 129 上開 /ie-edit ⇒ 整條跑不了(同 §20-3 / §21-3 併待中樞裁第 63 筆)。'
    '(d) 第 221 條 ① ② 、223 條 ① ③ ④、225 條 ② ⑤、226 條 ① ② ③ ⑤、227 條 ① ② ③、228 條 ① ②、229 條 ① ③ ⑤ 基線本身不合(與「查 · 已實作退回」第 8、9 批同一組實得:C-830 / C-836 之後三支改成讀不到就回 None / 丟錯、ie_zones_with_source 已移除、行號漂移、母體數字變了)⇒ 那幾道翻紅無從區分。',
]
cmd = [sys.executable, os.path.join(HERE, 'redrun_report.py'), '23', '--wall',
       '13:55~14:08 共約 13 分(本機時鐘;結果 jsonl 第一筆 14:04:11、最後一筆 14:07:16):b08 scan 經 heavy 類 4 先跑;10 段主程式分三趟跑(4/10/1/3、2/5/9/8、6/7),沒有 --redo']
for n in NOTES:
    cmd += ['--note', n]
r = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:], r.stderr[-1500:])
sys.exit(r.returncode)
