# -*- coding: utf-8 -*-
r"""relay 桌面匯出前的外洩探針（`auto_resume.bat` 的 `:export` 呼叫它）。

★**為什麼這支要獨立成檔（F-151 的根治，不是繞過）**：
  原本它是 `auto_resume.bat` 裡的一行 `python -c "... print('hits=%d'%len(h)) ..."`。
  `.bat` 在**解析階段**就會把 `%d'%` 當成變數參照展開成空字串，
  送進 python 的是 `print('hits=len(h))` → `SyntaxError: unterminated string literal`
  → exit 1 → `:export` 把它當成「leak 沒過」。
  實得統計（2026-08-06 對 runner_log 逐行數）：**EXPORT SKIP 39 次／EXPORT WRITTEN 0 次**，
  桌面 `STATUS_auto.md` **從上線至今一次都沒有產生過**。
  ★方向是 fail-closed（**沒有外洩**），但那行訊息**在說謊** —— 它聽起來像 STATUS 有 leak，
  其實是探針自己炸了。**同 F-149 的形狀：量測方法把要量的東西弄不見。**

★**修法不是加跳脫字元**（`%%d`）—— 那只是讓這一次能跑，下一個在 .bat 裡寫字串的人
  會再踩一次。把程式碼移出 .bat，cmd 就永遠沒有機會解析它。
  （同一條教訓：`queue_resume_daily.bat` 檔頭的 R7 註解、`_bump_gate.py` 的
   「不經 PowerShell 管線取 blob」。）

退出碼：
  0 ＝ 詞庫命中 0 → 准許匯出
  1 ＝ 有命中 → 擋下（★不印命中的內容，只印顆數）
  2 ＝ 探針自己失敗（讀不到檔／import 不到閘門）→ ★**與 1 分開**，
       讓 log 分得出「真的有 leak」和「探針壞了」。這正是 F-151 沒分開才拖了 39 次沒人發現。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    src = os.environ.get('R00_EXPORT_SRC')
    if not src:
        print('probe: R00_EXPORT_SRC 未設定')
        return 2
    if not os.path.isfile(src):
        print('probe: 來源不存在 %s' % src)
        return 2
    try:
        sys.path.insert(0, os.getcwd())
        import data_leak_gate as G
    except Exception as e:
        print('probe: import data_leak_gate 失敗 %r' % (e,))
        return 2
    try:
        vocab, _ = G.load_shoe_vocab()
        with open(src, encoding='utf-8', errors='replace') as f:
            hits = G.scan_text(f.read(), vocab)
    except Exception as e:
        print('probe: 掃描失敗 %r' % (e,))
        return 2
    n = len(hits)
    print('hits=%d' % n)          # ★只印顆數，不印內容
    return 0 if n == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
