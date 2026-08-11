# ⚠️ 本目錄自 2026-08-11 起為**非權威副本**

## 權威在這裡

| 位置 | 角色 |
|---|---|
| **`D:\smartpn-datacenter\`** | ★**權威**。本機資料中心，可讀可寫。**它就是 `smartpn-status` 的工作樹** |
| GitHub `Jimforsmartpn/smartpn-status` | 遠端資料中心。新視窗用 raw URL 讀 |
| 兩者 | **同一個 git repo**。推 ＝ `git push`，拉 ＝ `git pull` |
| `00_HANDOFF/`（本目錄） | 工作 repo 內的副本，**離線備查用**。改這裡**不會**上架 |

**入口**：https://raw.githubusercontent.com/Jimforsmartpn/smartpn-status/main/INDEX.md

## 要上架一份檔，怎麼做

```cmd
cd /d D:\smartpn-datacenter
:: 直接編輯檔案，然後
git add <檔名>
git commit -m "<說明>"      :: ← pre-commit ＋ commit-msg 兩道閘門在這裡跑
git push origin main
:: 同輪必須在 INDEX.md 補一行（不得只推檔不補 INDEX）
```

**不要**再把檔案放進 `00_HANDOFF/` 然後期待它自己上去 —— 那條路已經拆掉了。

## 為什麼拆掉（實得，不是理論）

舊流程是 `00_HANDOFF/` →（`tools/status_push.py` 複製）→ status repo。

1. **複製有方向，而方向錯是靜默的。** 2026-08-11 實得：本機
   `中樞快問亂答紀錄_投訴用.md` 停在 7712 bytes、repo 上是中樞直推的 12665 bytes。
   複製方向是 `00_HANDOFF → repo`，∴ 下一次推 STATUS 就會**用舊版蓋掉新版、
   把第 12~14 次整段抹掉，而且不會有任何一條紅**。當時是加了一道 sha 守衛擋住的——
   但守衛只是讓它中止，**兩份不同步這件事本身沒有被消滅**。
2. **閘門長在推送腳本裡，繞過腳本就等於繞過閘門。** 實得：repo 上有 12 個檔是
   直推進來的，其中一份含 **7 個相異真 ART 料號**（形狀＝2碼英文+4碼數字）與
   **3 個真鞋名**、**1967／3730 行命中（52.7%）**，而閘門**一次都沒跑過它**。

改成「本機資料中心就是 repo 的工作樹」之後：
- 沒有複製 ⇒ 沒有方向 ⇒ **兩份不同步在結構上不可能發生**
- 閘門改掛 `.git/hooks/pre-commit` 與 `.git/hooks/commit-msg`
  ⇒ `git commit` 是唯一入口，**繞不過去**

## 閘門在哪、守什麼

| Hook | 守什麼 |
|---|---|
| `.git/hooks/pre-commit` | **索引區檔案內容**：真 ART 形狀 ＋ 鞋型詞庫（repo 外，279 詞） |
| `.git/hooks/commit-msg` | **commit 訊息本體** —— 訊息在 GitHub 上是公開可讀的 |

★`commit-msg` 那道是 2026-08-11 當天補的，起因是**本人犯的錯**：
止血 commit 的訊息為了說明「移除了哪些料號」而把料號逐一寫出來，
`pre-commit` 只掃檔案內容 ⇒ 全綠放行、push 成功。
**修洩漏的那一顆 commit 自己變成了洩漏。**
教訓：閘門守住了它看的那一面，洩漏就從它沒看的那一面出去。

★兩道 hook 都 **fail-closed**：詞庫找不到就擋，不是放行。
「掃不出來」與「掃過沒事」不是同一件事。

★hook 放在 `.git/hooks/`，**不是 repo 內容** ⇒ 不違反「公開 repo 只放狀態、
不含程式碼」的鐵則①。代價是它**不會隨 clone 帶走**：換機器要重裝
（`D:\smartpn-datacenter\.git\hooks\` 下兩個 `.py` ＋ 兩個 hook 檔）。
∴ 「用 GitHub Action 補一道不依賴本機的閘門」已列 `PENDING_RULINGS`。
