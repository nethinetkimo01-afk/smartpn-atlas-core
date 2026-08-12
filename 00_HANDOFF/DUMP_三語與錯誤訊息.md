# DUMP · 三語字典與錯誤訊息全集

**產生**：`python dump_i18n_errors.py`（**產生式**，禁手抄；D-42／R25）
**用途**：規格書自檢卡住的三樣 —— 完整 i18n 字典／欄名三語對照／錯誤訊息全集
**讀法**：中樞自用。★**查不到的一律寫「查無」，本檔不編任何翻譯。**

## 來源檔指紋（行號一律以此組 SHA 為準）

| 檔 | SHA256 |
|---|---|
| `atlas_i18n.js` | `ef91fb46c27781a9c96dc014b17e44fe868922180f830120f6f7744f945146e4` |
| `ie_model_edit.html` | `241ef865ef5e03e1b52696ecb17358d6d1d6ea3db93f29cfe11bb754dd4cf279` |
| `ie_cell_detail.html` | `0b7461c0c2ae6092c64a73d137bfed248071799afdbd87b65aa2d6d77bb74ddd` |
| `flask_backend/app.py` | `bd917b6d4ad619f720940e21c84e70eddfb986fb30fcb84d09f34224fc6d1e2d` |
| `00_HANDOFF/IE_系統欄位清單.csv` | `859eb5bb2fb50786ed920233bda766cc56be9e694a6a1e837ce0ca1ef847fd9a` |
| `00_HANDOFF/欄位字典.csv` | `8fb4ee7adbd8cc78d27291480499bfedbcd658dba79c8ee85ddcf498a2c8ac48` |

★**以 python 逐行實讀，未用 grep**：`ie_model_edit.html` 含 **4 個 NUL 位元組**（L316／L323，刻意當快照鍵分隔符）→ **grep 判為 binary 會靜默跳過整支檔案**。

---

## 一、`AtlasI18n` 完整字典（`var T`，198 條，逐條）

### 1-0 ★先講一件會影響整份規格的事：**兩頁不共用字典**

| | `ie_model_edit.html`（`/ie-edit`） | `ie_cell_detail.html`（`/ie/<id>/detail`） |
|---|---|---|
| 引入 `atlas_i18n.js` | **是** | **否** |
| `AtlasI18n` 出現次數 | 82 | **0** |
| 語言機制 | `AtlasI18n.t(key)` 查字典 | **自有一套**：`LANG` ＋ `applyLangUI()` ＋ 元素上的 `data-zh`／`data-vi` 屬性 |
| 支援語言 | zh／en／vi | **只有 zh／vi** —— L473 `LANG = (_storedLang === 'en') ? 'zh' : _storedLang;` 註解逐字：`// ie_cell only supports ZH/VI`（選 en 會被**靜默降級**成 zh）|
| 字典在哪 | `atlas_i18n.js` | **查無字典**。越南文來自**資料本身**（`td.name[data-zh][data-vi]`，值由後端帶出）＋ 硬寫在 HTML 裡的 `SEG_COL_LABELS` **1 條** |

★∴ 「`ie_cell_detail.html` 的完整 i18n 字典」——**查無**。它沒有 key→zh/en/vi 的對照表，
  只有 `setLang()`（L1919-1938）就地把 `td.name` 的 `data-vi` 換上去、把 `th[data-seg-th]` 的 `data-<lang>` 換上去；全頁 `data-zh` 只出現 **5** 次。
  `ie_model_edit.html` L465-466 那句「與 `ie_cell_detail` 走同一份語言表」**與現況不符**（該檔已自成一套）。

### 1-1 `atlas_i18n.js` 的三個結構

| 結構 | 位置 | 條數 | 形狀 |
|---|---|---:|---|
| `var T` | L29 起 | 198 | `'key': {zh,en,vi}` ← **主字典，即下表** |
| `var ZONE` | L430 起 | 18 | `'<中文分區名>': {en,vi}` ← **key 本身就是 zh**（見 1-3）|
| `var NAMES` | L24 | 3 | 語言切換器自己的顯示名（中文／English／Tiếng Việt）|

用量：`ie_model_edit.html` 用到 **53** 個 key；`ie_cell_detail.html` 用到 **0** 個（＝不使用）。

✅ `ie_model_edit.html` 用到的 **53** 個靜態 key **全部**在字典裡（無 `⟪key⟫` 缺字風險）。

另有 **3** 組**動態組鍵**（`AtlasI18n.t('<前綴>'+變數)`）：`col.`、`seg.`、`std.`
★這些**不是缺字** —— 實際 key 由執行時串出來（如 `col.` + 欄名 → `col.part_name`）。本檔第一版曾把它們誤報成三個缺字，已更正。

三語完整度：zh 缺 **0**／en 缺 **0**／vi 缺 **0**。

### 1-2 `var T` 主字典全 198 條

| key | zh | en | vi | 編輯頁用 |
|---|---|---|---|:---:|
| `btn.back` | ← 返回 | ← Back | ← Quay lại | ✅ |
| `btn.save` | 儲存 | Save | Lưu | ✅ |
| `btn.saving` | 儲存中… | Saving… | Đang lưu… | ✅ |
| `btn.reload` | 重新載入 | Reload | Tải lại | ✅ |
| `btn.retry` | 重新連線 | Reconnect | Kết nối lại | ✅ |
| `btn.expandall` | 展開／收合全部工序欄 | Expand / collapse all post columns | Mở / thu gọn toàn bộ cột công đoạn sau | ✅ |
| `btn.togglepost` | 點一下展開／收合這一組 | Click to expand / collapse this group | Bấm để mở / thu gọn nhóm này |  |
| `lang.label` | 語言 | Language | Ngôn ngữ |  |
| `seg.cutting` | 裁斷 | Cutting | Chặt |  |
| `seg.stitching` | 針車 | Stitching | May |  |
| `seg.assembly` | 成型 | Assembly | Gò |  |
| `seg.stf` | STF | STF | STF |  |
| `col.process_name` | 工序／流程名稱 | Process Name | Tên công đoạn |  |
| `col.part_name` | 部件名稱 | Part Name | Tên chi tiết |  |
| `col.mat_cat` | 材料類別 | Material Type | Loại vật liệu |  |
| `col.layers_per_cut` | 層數 | Layers | Số lớp |  |
| `col.qty_per_pair` | 片數 | Pcs / Pair | Số miếng |  |
| `col.cut_per_hour` | 標準刀數/H | Cuts / Hour | Số dao/giờ |  |
| `col.interlock_cut` | 連刀 | Interlock | Dao liên |  |
| `col.machine_type` | 設備種類 | Machine Type | Loại máy |  |
| `col.normal_time` | 正常時間 | Normal Time | Thời gian thường |  |
| `col.allowance_pct` | 寬放% | Allowance % | Hệ số nới % |  |
| `col.machine` | 機器名稱 | Machine | Tên máy |  |
| `col.machine_qty` | 機器數量 | Machine Qty | Số lượng máy |  |
| `col.note` | 備註 | Remark | Ghi chú |  |
| `col.standard_time` | 標準時間 | Standard Time | Thời gian tiêu chuẩn |  |
| `col.production_target` | 生産目標 | Production Target | Mục tiêu sản lượng |  |
| `col.theory_operators` | 理論人數 | Theoretical MP | Nhân lực lý thuyết |  |
| `col.actual_operators` | 實際人數 | Actual MP | Nhân lực thực tế |  |
| `col.eolr` | 目標產能 | Target Output | Năng suất mục tiêu |  |
| `col.machine_speed` | 機器速度 | Machine Speed | Tốc độ máy |  |
| `col.machine_cut_time` | 機器切割時間 | Machine Cut Time | T.gian máy cắt |  |
| `col.cut_machine_operators` | 裁斷機所需人數 | Cutting Machine MP | Nhân lực máy chặt |  |
| `col.pairs_per_bobbin` | 雙/每次 | Pairs / Bobbin | Đôi / lần |  |
| `col.manual_time` | 手工時間 | Manual Time | T.gian thủ công |  |
| `col.clamp_change_time` | 換夾板 | Clamp Change | Đổi kẹp |  |
| `col.machine_time` | 機器時間 | Machine Time | T.gian máy |  |
| `col.bobbin_change_time` | 換線芯時間 | Bobbin Change Time | T.gian đổi suốt |  |
| `col.total_machine_time` | 總共時間 | Total Machine Time | Tổng t.gian máy |  |
| `col.machine_efficiency` | 機器效率 | Machine Efficiency | Hiệu suất máy |  |
| `col.seq` | # | # | # | ✅ |
| `col.post_std` | 標時 | Std Time | T.gian TC | ✅ |
| `hdr.frozen` | 凍結區 | Frozen | Vùng cố định | ✅ |
| `hdr.main` | 主計算區 | Main area | Vùng tính chính | ✅ |
| `zone.posts` | 橫向工序： | Post processes:  | Công đoạn sau:  | ✅ |
| `zone.noposts` | （此分區無後製工序欄） | (no post-process columns in this zone) | (khu vực này không có cột công đoạn sau) | ✅ |
| `zone.stdsrc` | 　｜標時來源： |   \|  Std time source:  |   \|  Nguồn t.gian TC:  | ✅ |
| `std.formula_cut` | 刀數公式 | Cut-count formula | Công thức số dao |  |
| `std.manual` | 手填 | Manual entry | Nhập tay |  |
| `std.formula_allowance` | 正常×(1+寬放) | Normal × (1 + allowance) | Thường × (1 + nới) |  |
| `std.unknown` | ？ | ? | ? |  |
| `zone.iesec` | 分區 IE 秒  | Zone IE sec  | Giây IE khu  | ✅ |
| `zone.subtotal` | 　｜　分區小計 → |   \|  Zone subtotal → |   \|  Cộng khu → | ✅ |
| `sum.iesec` | 本段 IE 秒／雙 合計 | Segment IE sec / pair total | Tổng giây IE / đôi của công đoạn | ✅ |
| `sum.mp` | 本段 理論人數 合計 | Segment theoretical MP total | Tổng nhân lực lý thuyết của công đoạn | ✅ |
| `sum.actual` | 本段 實際人數 合計（各筆活加總） | Segment actual MP total (live sum) | Tổng nhân lực thực tế của công đoạn (cộng động) | ✅ |
| `sum.divnote` | （除數 3600÷{eolr} = {div}） | (divisor 3600÷{eolr} = {div}) | (số chia 3600÷{eolr} = {div}) | ✅ |
| `legend.yellow` | 黃底 | Yellow | Nền vàng | ✅ |
| `legend.grey` | 灰底 | Grey | Nền xám | ✅ |
| `legend.body` | ＝<b>你要填的</b>（正常時間、寬放%、片數、層數、標準刀數、連刀、實際人數）； | = <b>fields you fill in</b> (normal time, allowance %, pcs, layers, cuts/hour, interlock, actual MP); | = <b>ô bạn phải nhập</b> (thời gian thường, % nới, số miếng, số lớp, số dao/giờ, dao liên, nhân lực thực tế); | ✅ |
| `legend.body2` | ＝<b>改不了</b>：標準時間與理論人數是<b>系統算的</b>。 | = <b>read-only</b>: standard time and theoretical MP are <b>computed by the system</b>. | = <b>không sửa được</b>: thời gian tiêu chuẩn và nhân lực lý thuyết do <b>hệ thống tính</b>. | ✅ |
| `legend.formula` | 算法：標準時間依分區而定（裁斷機走刀數公式、針車類＝正常×(1+寬放%)、ATOM 類直接手填）；理論人數＝標準時間÷(3600÷EOLR)。 | Formulas: standard time depends on the zone (cutting machine = cut-count formula, stitching = normal × (1 + allowance %), ATOM = manual); theoretical MP = standard time ÷ (3600 ÷ EOLR). | Công thức: thời gian tiêu chuẩn tuỳ khu vực (máy chặt = công thức số dao, may = thường × (1 + % nới), ATOM = nhập tay); nhân lực lý thuyết = thời gian tiêu chuẩn ÷ (3600 ÷ EOLR). | ✅ |
| `legend.dash` | 沒有值顯示「—」，不顯示 0。 | Empty values show “—”, never 0. | Không có giá trị thì hiện “—”, không hiện 0. | ✅ |
| `legend.bands` | 版面分兩段（看底色）： | The sheet has two bands (see shading):  | Bảng chia hai vùng (xem nền màu):  | ✅ |
| `legend.frozen` | ＝序號與部件名稱，橫向捲動時貼左不動。 | = sequence no. and part name; stay pinned to the left while scrolling sideways. | = số thứ tự và tên chi tiết, luôn dính bên trái khi cuộn ngang. | ✅ |
| `legend.main` | ＝源頭欄 ＋ 標時／生産目標／理論人數／實際人數，常駐可見；再往右才是可收合的橫向工序欄群。 | = source fields + std time / production target / theoretical MP / actual MP, always visible;  | = cột nguồn + t.gian TC / mục tiêu sản lượng / NL lý thuyết / NL thực tế, luôn hiển thị;  | ✅ |
| `legend.readonly` | <b>唯讀帳號</b>：這一頁只能看，不能改。（黃底＝別人要填的、灰底＝系統算的；你兩種都改不了） | <b>Read-only account</b>: this page is view-only. (Yellow = for others to fill, grey = system-computed; you can change neither.) | <b>Tài khoản chỉ xem</b>: trang này chỉ để xem, không sửa được. (Nền vàng = người khác nhập, nền xám = hệ thống tính; bạn không sửa được cả hai.) | ✅ |
| `ph.manual_judge` | 人工判斷 | Manual judgement | Đánh giá thủ công | ✅ |
| `ph.allowance` | {col}（預設 {n}） | {col} (default {n}) | {col} (mặc định {n}) | ✅ |
| `tip.derived` | 公式算出來的，不能手改 | Computed by formula — not editable | Do công thức tính — không sửa được | ✅ |
| `tip.theory` | 理論人數＝公式算的，不能手改 | Theoretical MP is computed — not editable | Nhân lực lý thuyết do công thức tính — không sửa được | ✅ |
| `tip.normaltime` | 正常時間＝3600÷刀數÷層數×片數÷連刀，不能手改 | Normal time = 3600 ÷ cuts ÷ layers × pcs ÷ interlock — not editable | Thời gian thường = 3600 ÷ số dao ÷ số lớp × số miếng ÷ dao liên — không sửa được | ✅ |
| `tip.post_theory` | {p} 理論人數＝公式算的，不能手改 | {p} theoretical MP is computed — not editable | Nhân lực lý thuyết của {p} do công thức tính — không sửa được | ✅ |
| `tip.badge` | 點一下展開／收合這一組 | Click to expand / collapse this group | Bấm để mở / thu gọn nhóm này | ✅ |
| `tip.nopost` | 這一組沒有值（點一下也可以展開來填） | This group has no value (click to expand and fill it in) | Nhóm này chưa có giá trị (bấm để mở và nhập) | ✅ |
| `tip.machine` | 機種字典：{name} | Machine dictionary: {name} | Từ điển loại máy: {name} | ✅ |
| `st.loading` | 載入中… | Loading… | Đang tải… | ✅ |
| `st.nomodel` | 這個鞋型還沒有 Model。 | This shoe type has no Model yet. | Kiểu giày này chưa có Model. | ✅ |
| `st.nomodel2` | IE 表掛在 Model 底下，要先由主管建一個 Model 才填得了。 | The IE sheet lives under a Model — a manager must create one first. | Bảng IE nằm dưới Model — quản lý phải tạo Model trước thì mới nhập được. | ✅ |
| `st.noassign` | 目前沒有分派給你的型體，請聯絡 manager | No models are assigned to you — please contact your manager | Hiện chưa có Model nào được giao cho bạn — vui lòng liên hệ quản lý |  |
| `st.loadfail` | 這一頁載入失敗。 | This page failed to load. | Trang này tải không thành công. | ✅ |
| `st.loadfail2` | 載入失敗：{e} | Load failed: {e} | Tải thất bại: {e} | ✅ |
| `st.saved` | 已儲存 {n} 道（EOLR {eolr}／{seg}） | Saved {n} operations (EOLR {eolr} / {seg}) | Đã lưu {n} công đoạn (EOLR {eolr} / {seg}) | ✅ |
| `st.savefail` | 沒有存進去：{e} | Not saved: {e} | Chưa lưu được: {e} | ✅ |
| `st.nothing` | 沒有要存的列 | Nothing to save | Không có dòng nào để lưu | ✅ |
| `st.offline` | 📴 目前連不上伺服器，這一頁的修改**還沒有存進去**。 | 📴 The server is unreachable — changes on this page are **not saved yet**. | 📴 Không kết nối được máy chủ — thay đổi trên trang này **chưa được lưu**. | ✅ |
| `st.locked` | 🔒 這是【鎖定版】—— 下游編制表就是從這一版取數，所以改不動也刪不掉。要修改請找主管解鎖。（鎖定的版本：{v}） | 🔒 This is a **locked version** — the downstream manning sheet reads from it, so it cannot be edited or deleted. Ask a manager to unlock. (Locked stage: {v}) | 🔒 Đây là **bản đã khoá** — bảng biên chế lấy số từ bản này nên không sửa, không xoá được. Hãy nhờ quản lý mở khoá. (Bản đã khoá: {v}) | ✅ |
| `st.locked_unnamed` | 未命名 | unnamed | chưa đặt tên | ✅ |
| `st.rejected` | ⛔ <b>這一版被駁回了。</b>　原因：{r}　—— 改完可以再送一次審。 | ⛔ <b>This version was rejected.</b>  Reason: {r}  — you can resubmit after fixing it. | ⛔ <b>Bản này đã bị trả lại.</b>  Lý do: {r}  — sửa xong có thể gửi duyệt lại. | ✅ |
| `st.reject_noreason` | (對方沒有填原因) | (no reason given) | (không nêu lý do) | ✅ |
| `st.nomodelid` | 缺 model_id：本頁只能從列表雙擊某個 Model 進來（MP 只能按 Model 編輯） | Missing model_id: open this page by double-clicking a Model in the list (MP is edited per Model) | Thiếu model_id: hãy mở trang này bằng cách bấm đúp vào một Model trong danh sách (MP chỉ sửa theo Model) | ✅ |
| `err.rowprefix` | 第 {i} 道： | Row {i}:  | Công đoạn {i}:  | ✅ |
| `err.mp.fullwidth` | {f} 請用半形數字（實得「{v}」，看起來是全形或含中文字元）。把輸入法切成半形再打一次。 | {f} must use half-width digits (got “{v}”, looks full-width or contains Chinese characters). Switch your IME to half-width and type it again. | {f} phải dùng chữ số nửa chiều rộng (nhận được “{v}”, có vẻ là chữ số toàn chiều rộng hoặc chứa ký tự tiếng Trung). Hãy chuyển bộ gõ sang nửa chiều rộng rồi nhập lại. |  |
| `err.mp.notnumber` | {f} 必須是數字（實得 {v}） | {f} must be a number (got {v}) | {f} phải là số (nhận được {v}) |  |
| `err.mp.invalid` | {f} 不是有效數字（實得 {v}） | {f} is not a valid number (got {v}) | {f} không phải là số hợp lệ (nhận được {v}) |  |
| `err.mp.negative` | {f} 不可為負（實得 {v}） | {f} cannot be negative (got {v}) | {f} không được âm (nhận được {v}) |  |
| `err.row.badsegment` | 段別不合法（實得 {v}） | Invalid segment (got {v}) | Công đoạn không hợp lệ (nhận được {v}) |  |
| `err.row.nozone` | 分區必填 | Zone is required | Bắt buộc chọn khu vực |  |
| `err.row.badshape` | 第 {i} 道格式不對（實得 {v}） | Row {i} has the wrong shape (got {v}) | Công đoạn {i} sai định dạng (nhận được {v}) |  |
| `err.post.badshape` | post_values 第 {i} 項格式不對 | post_values item {i} has the wrong shape | Mục {i} của post_values sai định dạng |  |
| `err.post.noopid` | post_values 第 {i} 項缺 op_id | post_values item {i} is missing op_id | Mục {i} của post_values thiếu op_id |  |
| `err.norows` | 沒有要存的道 | No operations to save | Không có công đoạn nào để lưu |  |
| `err.locked` | 這是**鎖定版**，不能改（鎖定版 ＝ 下游編制表的取數來源）。要修改請先請主管解鎖。鎖定的版本：{v} | This is a **locked version** and cannot be changed (the downstream manning sheet reads from it). Ask a manager to unlock it first. Locked stage: {v} | Đây là **bản đã khoá**, không sửa được (bảng biên chế lấy số từ bản này). Hãy nhờ quản lý mở khoá trước. Bản đã khoá: {v} |  |
| `err.conflict` | 這一道在你編輯的期間被別人改過了（{seg}段／{z}／第 {seq} 道）。最後修改者：{who}，時間：{when}。請先重新載入看他改了什麼，再決定要不要覆蓋。 | Someone else changed this operation while you were editing ({seg} / {z} / row {seq}). Last edited by {who} at {when}. Reload first to see what changed, then decide whether to overwrite. | Công đoạn này đã bị người khác sửa trong lúc bạn đang nhập ({seg} / {z} / công đoạn {seq}). Người sửa cuối: {who}, lúc {when}. Hãy tải lại để xem họ đã đổi gì rồi mới quyết định có ghi đè hay không. |  |
| `err.rolledback` | 存檔沒有完成，**整筆已還原**，庫裡沒有留下半套資料。原因：{why}。請重新載入後再存一次。 | The save did not complete — **the whole batch was rolled back**, so no half-written data remains. Reason: {why}. Reload and save again. | Việc lưu chưa hoàn tất — **toàn bộ đã được hoàn tác**, không còn dữ liệu dở dang. Lý do: {why}. Hãy tải lại rồi lưu lại. |  |
| `err.incomplete` | 這些格子還沒填，先填完再送審：{cells}。 | These cells are still empty — fill them in before submitting for review: {cells}. | Những ô này chưa nhập — hãy điền xong rồi mới gửi duyệt: {cells}. |  |
| `list.title` | IE 鞋型列表 | IE Shoe List | Danh sách kiểu giày IE |  |
| `list.tab.ie` | IE 表 | IE Sheet | Bảng IE |  |
| `list.tab.bz` | 編製表 | Manning Sheet | Bảng biên chế |  |
| `list.search` | 搜尋 鞋名 / Model / ART… | Search shoe / Model / ART… | Tìm kiểu giày / Model / ART… |  |
| `list.newshoe` | ＋ 新增鞋型 | + New shoe type | + Thêm kiểu giày |  |
| `list.reload` | 重新載入 | Reload | Tải lại |  |
| `list.export` | 產能導出 | Export capacity | Xuất năng lực |  |
| `list.hint` | <b>左鍵雙擊 model 那一格 → 進入編輯</b>；<b>右鍵 → 開操作選單</b>。MP（灰底）＝ <b>IE 該段【實際人數】加總 － 移出 MP（勾走部件的【理論人數】加總）</b>（F-052），只能在編輯頁改。 | <b>Double-click the model cell to edit</b>; <b>right-click for the action menu</b>. MP (grey) = <b>sum of Actual MP for that segment − MP moved out (sum of Theoretical MP for parts ticked away)</b> (F-052); editable only on the edit page. | <b>Bấm đúp vào ô model để sửa</b>; <b>bấm chuột phải để mở menu thao tác</b>. MP (nền xám) = <b>tổng Nhân lực thực tế của công đoạn − MP chuyển đi (tổng Nhân lực lý thuyết của các chi tiết đã tích chuyển)</b> (F-052); chỉ sửa được ở trang chỉnh sửa. |  |
| `list.col.mine` | 我的 | Mine | Của tôi |  |
| `list.col.shoe` | 鞋名 | Shoe | Kiểu giày |  |
| `list.col.model` | model | Model | Model |  |
| `list.col.art` | ART | ART | ART |  |
| `list.col.eolr` | eolr | EOLR | EOLR |  |
| `list.tag.mine` | 分派給我 | Assigned to me | Giao cho tôi |  |
| `list.tag.not` | 非我維護 | Not mine | Không phải của tôi |  |
| `list.tag.unassigned` | 未指派 | Unassigned | Chưa giao |  |
| `list.noart` | （尚未掛） | (none attached) | (chưa gắn) |  |
| `list.nomodel` | （這個鞋型還沒有 Model —— 右鍵 →「在此鞋型新增 Model」） | (This shoe type has no Model yet — right-click → “Add a Model to this shoe type”) | (Kiểu giày này chưa có Model — bấm chuột phải → “Thêm Model cho kiểu giày này”) |  |
| `list.empty` | 目前沒有資料。 | No data yet.  | Hiện chưa có dữ liệu.  |  |
| `list.empty.mgr` | 按「＋ 新增鞋型」開始。 | Click “+ New shoe type” to start. | Bấm “+ Thêm kiểu giày” để bắt đầu. |  |
| `list.empty.ed` | 請等 manager 分派型體給你。 | Wait for your manager to assign models to you. | Hãy chờ quản lý giao Model cho bạn. |  |
| `list.mine.some` | manager 分派給你 {n} 個型體（標「分派給我」那幾列就是你今天要做的）。 | Your manager assigned you {n} model(s) — the rows tagged “Assigned to me” are today’s work. | Quản lý đã giao cho bạn {n} Model — những dòng có nhãn “Giao cho tôi” là việc hôm nay. |  |
| `list.mine.none` | 目前沒有型體分派給你 —— 其他鞋型你看得到，但改不了。 | No models are assigned to you — you can see the other shoe types but cannot change them. | Hiện chưa có Model nào được giao cho bạn — bạn xem được các kiểu giày khác nhưng không sửa được. |  |
| `list.tip.readonly` | 這個型體沒有分派給你，看得到但改不了 | This model is not assigned to you — visible but read-only | Model này không giao cho bạn — xem được nhưng không sửa được |  |
| `list.tip.entry` | 雙擊進入編輯（只有 Model 這一格可以） | Double-click to edit (only this Model cell is the entry point) | Bấm đúp để sửa (chỉ ô Model này là lối vào) |  |
| `list.err.entry` | 只能從 Model 進入編輯：請雙擊 model 那一格（鞋名層／ART 層不開放改 MP） | Editing starts from the Model only: double-click the model cell (the shoe and ART levels cannot change MP) | Chỉ vào sửa từ Model: hãy bấm đúp ô model (cấp kiểu giày / ART không sửa được MP) |  |
| `ctx.addart` | 新增 ART | Add ART | Thêm ART |  |
| `ctx.review` | 送審 | Submit for review | Gửi duyệt |  |
| `ctx.newmodel` | 在此鞋型新增 Model | Add a Model to this shoe type | Thêm Model cho kiểu giày này |  |
| `ctx.assign` | 分派給編輯者 | Assign to an editor | Giao cho người nhập |  |
| `ctx.transfer` | 批次移轉 ART | Bulk-transfer ARTs | Chuyển hàng loạt ART |  |
| `ctx.manage` | Model 管理 | Manage Model | Quản lý Model |  |
| `ctx.lock` | 鎖定（設為 trusted source） | Lock (make it the trusted source) | Khoá (đặt làm nguồn tin cậy) |  |
| `ctx.unlock` | 解鎖 | Unlock | Mở khoá |  |
| `ctx.delete` | 刪除 Model | Delete Model | Xoá Model |  |
| `ctx.viewonly` | 查看（唯讀帳號沒有可改的動作） | View only (a read-only account has no actions) | Chỉ xem (tài khoản chỉ xem không có thao tác nào) |  |
| `dlg.ok` | 確認 | OK | Xác nhận |  |
| `dlg.cancel` | 取消 | Cancel | Huỷ |  |
| `dlg.leave` | 這一頁有還沒存的修改，確定要離開嗎？ | This page has unsaved changes. Leave anyway? | Trang này còn thay đổi chưa lưu. Vẫn rời đi chứ? |  |
| `dlg.leave_t` | 還沒存檔 | Unsaved changes | Chưa lưu |  |
| `dlg.newmodel.t` | 在鞋型「{shoe}」底下新增 Model | Add a Model under shoe type “{shoe}” | Thêm Model cho kiểu giày “{shoe}” |  |
| `dlg.newmodel.l` | Model 唯一鍵 | Model unique key | Khoá duy nhất của Model |  |
| `dlg.newmodel.p` | 自己命名（例如 OQR44） | Name it yourself (e.g. OQR44) | Tự đặt tên (ví dụ OQR44) |  |
| `dlg.newmodel.h` | 系統不會幫你產生編號、不會猜、不會給預設值——你打什麼它就是什麼。唯一的硬規定：不可空白、不可跟已存在的 Model 重複。 | The system will not generate, guess, or default the number — it is exactly what you type. The only hard rules: not blank, and not a duplicate of an existing Model. | Hệ thống không tự sinh, không đoán, không đặt giá trị mặc định — bạn gõ gì thì là cái đó. Quy định cứng duy nhất: không được để trống và không được trùng với Model đã có. |  |
| `dlg.create` | 建立 | Create | Tạo |  |
| `msg.model.ok` | 已建 Model {k}（鞋型 {shoe}） | Model {k} created (shoe type {shoe}) | Đã tạo Model {k} (kiểu giày {shoe}) |  |
| `msg.model.fail` | 建 Model 失敗：{e} | Failed to create Model: {e} | Tạo Model thất bại: {e} |  |
| `msg.nomodel` | 沒有指定 Model，無法{act} | No Model selected — cannot {act} | Chưa chọn Model — không thể {act} |  |
| `act.review` | 送審 | submit for review | gửi duyệt |  |
| `act.lock` | 鎖定 | lock | khoá |  |
| `act.unlock` | 解鎖 | unlock | mở khoá |  |
| `act.assign` | 分派 | assign | giao việc |  |
| `act.addart` | 新增 ART | add an ART | thêm ART |  |
| `dlg.review.t` | 送審 | Submit for review | Gửi duyệt |  |
| `dlg.review.m` | 確定把這張 IE 表送審？\n送出後 manager 會在待審佇列看到。 | Submit this IE sheet for review?\nOnce sent, your manager will see it in the review queue. | Gửi bảng IE này đi duyệt?\nSau khi gửi, quản lý sẽ thấy nó trong hàng chờ duyệt. |  |
| `msg.review.ok` | 已送審 —— manager 的待審佇列（/ie/reviews）已收到 | Submitted — it is now in the manager’s review queue (/ie/reviews) | Đã gửi duyệt — hàng chờ của quản lý (/ie/reviews) đã nhận |  |
| `msg.review.fail` | 送審失敗：{e} | Submit failed: {e} | Gửi duyệt thất bại: {e} |  |
| `dlg.lock.t` | 設為鎖定版 | Make this the locked version | Đặt làm bản khoá |  |
| `dlg.lock.m` | 確定把這張 IE 表設為【鎖定版】？\n\n鎖定後編輯者改不動也刪不掉，下游編制表會從這一版取數。\n要再修改必須由主管解鎖。 | Make this IE sheet the **locked version**?\n\nOnce locked, editors can neither change nor delete it, and the downstream manning sheet reads from this version.\nA manager must unlock it before it can be changed again. | Đặt bảng IE này làm **bản khoá**?\n\nSau khi khoá, người nhập không sửa và không xoá được, còn bảng biên chế sẽ lấy số từ bản này.\nMuốn sửa lại thì quản lý phải mở khoá. |  |
| `msg.lock.ok` | 已鎖定 —— 這一版成為 trusted source（{n} 個 header） | Locked — this version is now the trusted source ({n} headers) | Đã khoá — bản này trở thành nguồn tin cậy ({n} header) |  |
| `msg.lock.fail` | 鎖定失敗：{e} | Lock failed: {e} | Khoá thất bại: {e} |  |
| `dlg.unlock.t` | 解鎖 | Unlock | Mở khoá |  |
| `dlg.unlock.m` | 確定解鎖？\n解鎖後編輯者可以再改，下游取數會跟著變。 | Unlock this?\nEditors will be able to change it again, and downstream figures will follow. | Mở khoá?\nNgười nhập sẽ sửa lại được, và số liệu phía sau sẽ thay đổi theo. |  |
| `msg.unlock.ok` | 已解鎖 —— 編輯者可以再改了（{n} 個 header） | Unlocked — editors can change it again ({n} headers) | Đã mở khoá — người nhập sửa lại được ({n} header) |  |
| `msg.unlock.fail` | 解鎖失敗：{e} | Unlock failed: {e} | Mở khoá thất bại: {e} |  |
| `msg.noeditor` | 目前沒有編輯者帳號可分派 | There is no editor account to assign to | Hiện không có tài khoản người nhập nào để giao |  |
| `dlg.assign.t` | 分派給編輯者 | Assign to an editor | Giao cho người nhập |  |
| `dlg.assign.l` | 編輯者帳號 | Editor account | Tài khoản người nhập |  |
| `dlg.assign.h` | 可分派的編輯者：\n{list} | Editors you can assign to:\n{list} | Những người nhập có thể giao:\n{list} |  |
| `dlg.assign.ok` | 分派 | Assign | Giao |  |
| `dlg.assign.bad` | 找不到編輯者「{v}」，請照上面的清單輸入 | No editor named “{v}” — pick one from the list above | Không tìm thấy người nhập “{v}” — hãy chọn theo danh sách ở trên |  |
| `msg.assign.ok` | 已分派給 {who}（他的列表頁會標「分派給我」） | Assigned to {who} (their list page will tag it “Assigned to me”) | Đã giao cho {who} (trang danh sách của họ sẽ hiện nhãn “Giao cho tôi”) |  |
| `msg.assign.fail` | 分派失敗：{e} | Assign failed: {e} | Giao việc thất bại: {e} |  |
| `dlg.addart.t` | 新增 ART | Add ART | Thêm ART |  |
| `dlg.addart.l` | ART 料號 | ART number | Mã ART |  |
| `dlg.addart.p` | 照原料號填 | Enter it exactly as the original | Nhập đúng như mã gốc |  |
| `dlg.addart.h` | ★第一個掛上去的 ART 會決定這個 Model 的 IE 表內容（F-079）；之後掛進來的只掛歸屬、內容不導入。所以先掛哪一個請刻意選。 | The **first** ART attached decides this Model’s IE sheet content (F-079); later ones only attach ownership and import nothing. So choose the first one deliberately. | ART **đầu tiên** được gắn sẽ quyết định nội dung bảng IE của Model này (F-079); những ART sau chỉ gắn quyền sở hữu, không nhập nội dung. Vì vậy hãy chọn cái đầu tiên một cách có chủ ý. |  |
| `dlg.add` | 新增 | Add | Thêm |  |
| `msg.addart.first` | 已新增 ART {a}（★第一個掛上的 ART —— 它的內容成為這個 Model 的 IE 表本體，導入 {n} 道） | ART {a} added (the **first** ART — its content becomes this Model’s IE sheet; {n} operations imported) | Đã thêm ART {a} (ART **đầu tiên** — nội dung của nó trở thành bảng IE của Model này; đã nhập {n} công đoạn) |  |
| `msg.addart.more` | 已新增 ART {a}（第 2 個以後的 ART：只掛歸屬指標，IE 表本體維持第一個 ART 那份，一格不變） | ART {a} added (from the 2nd ART on: ownership only — the IE sheet stays exactly as the first ART’s, unchanged) | Đã thêm ART {a} (từ ART thứ 2 trở đi: chỉ gắn quyền sở hữu — bảng IE giữ nguyên của ART đầu tiên, không đổi ô nào) |  |
| `msg.addart.fail` | 新增 ART 失敗：{e} | Failed to add ART: {e} | Thêm ART thất bại: {e} |  |
| `dlg.delmodel.t` | 刪除 Model | Delete Model | Xoá Model |  |
| `dlg.delmodel.m` | 確定刪除 Model「{k}」？\n底下若還有 ART 會被擋。 | Delete Model “{k}”?\nIt will be blocked if any ART is still attached. | Xoá Model “{k}”?\nSẽ bị chặn nếu vẫn còn ART gắn bên dưới. |  |
| `dlg.delete` | 刪除 | Delete | Xoá |  |
| `msg.del.ok` | 已刪除 Model {k} | Model {k} deleted | Đã xoá Model {k} |  |
| `msg.del.fail` | 刪除失敗：{e} | Delete failed: {e} | Xoá thất bại: {e} |  |
| `dlg.newshoe.t` | 新增鞋型 | New shoe type | Thêm kiểu giày |  |
| `dlg.newshoe.l` | 鞋型名 | Shoe type name | Tên kiểu giày |  |
| `dlg.newshoe.p` | 輸入鞋型名 | Enter the shoe type name | Nhập tên kiểu giày |  |
| `dlg.newshoe.h` | 建了第一個 Model 之後這個鞋型才會真正存在。同名鞋型是允許的（F-007：一個鞋名底下可以有多個 Model），但同名時請用 Model 唯一鍵把它們分開。 | The shoe type only really exists once its first Model is created. Duplicate names are allowed (F-007: one shoe name can have several Models), but use the Model unique key to tell them apart. | Kiểu giày chỉ thực sự tồn tại sau khi tạo Model đầu tiên. Trùng tên là được phép (F-007: một tên giày có thể có nhiều Model), nhưng hãy dùng khoá duy nhất của Model để phân biệt. |  |
| `msg.newshoe.dup` | 已新增鞋型「{s}」——★這個鞋名已經存在，依 F-007 同名是允許的，請用不同的 Model 唯一鍵把它們分開（建了第一個 Model 才會真正存在） | Shoe type “{s}” added — this name already exists; F-007 allows duplicates, so tell them apart with different Model unique keys (it only really exists once the first Model is created) | Đã thêm kiểu giày “{s}” — tên này đã tồn tại; F-007 cho phép trùng, hãy phân biệt bằng khoá duy nhất của Model khác nhau (chỉ thực sự tồn tại sau khi tạo Model đầu tiên) |  |
| `msg.newshoe.ok` | 已新增鞋型「{s}」（建了第一個 Model 才會真正存在） | Shoe type “{s}” added (it only really exists once the first Model is created) | Đã thêm kiểu giày “{s}” (chỉ thực sự tồn tại sau khi tạo Model đầu tiên) |  |

### 1-3 `var ZONE` 分區名三語全 18 條（key ＝ zh）

| zh（＝key）| en | vi |
|---|---|---|
| 裁斷機 | Cutting Machine | Máy chặt |
| 裁斷手工 | Manual Cutting | Chặt thủ công |
| ATOM | ATOM | ATOM |
| EMMA | EMMA | EMMA |
| Laser | Laser | Laser |
| YINGHUI | YINGHUI | YINGHUI |
| 移印 | Pad Printing | In pad |
| 轉印 | Heat Transfer | In chuyển nhiệt |
| 主流 | Main Line | Chuyền chính |
| 支流 | Branch Line | Chuyền nhánh |
| 折边 | Edge Folding | Gấp mép |
| 電腦針車 | Computer Stitching | May vi tính |
| 成型主區 | Assembly Main | Khu gò chính |
| 成型UV | Assembly UV | Gò UV |
| 打粗 | Roughing | Mài nhám |
| 貼底 | Sole Attaching | Dán đế |
| 照射 | UV Irradiation | Chiếu UV |
| 水洗 | Washing | Rửa |

---

## 二、196 個欄名的三語對照

**「196」的出處已確認** ＝ `00_HANDOFF/IE_系統欄位清單.csv` 的資料列數 ＝ **196 列**（不含表頭）。欄位：`分頁`／`分區`／`欄位名(系統)`／`性質`／`型別`／`公式原文`／`來源參照`

### 2-1 現有的三語來源共三處（沒有第四處）

| 來源 | 條數 | 三語 | 說明 |
|---|---:|---|---|
| `atlas_i18n.js` 的 `col.*` | 30 | **zh/en/vi 齊全** | 編輯頁 `ie_model_edit.html` 的表頭（`colTitle(c)` → `AtlasI18n.t('col.'+c)`）|
| `ie_cell_detail.html` 的 `COL_LABELS` | 13 | **只有 zh** | 明細頁表頭；`SEG_COL_LABELS` 另有 **1** 條三語覆蓋（僅 STF 段）|
| `00_HANDOFF/欄位字典.csv` | 46 | **zh/en/vi 齊全** | 欄位ID／欄位名(中)(越)(英)／模組／性質／型別 |

### 2-2 ★結論：**沒有「其餘 183 個欄名」——那 183 是重複計數**

★**「196 個欄名」是誤讀，本檔據實更正**：`IE_系統欄位清單.csv` 的 **%d 列**不是 196 個欄名，而是 **（分頁 × 分區 × 欄位）的組合**——
同一個欄位在幾個分區出現，就佔幾列。去重後只有 **26 個相異系統欄名**。

證據（重複次數最高的幾個）：`actual_operators`×20、`standard_time`×18、`production_target`×18、`theory_operators`×18、`eolr`×18、`note`×16

∴ **「其餘 183 個在哪」——不存在那 183 個。** 196 列 − 26 個相異欄名 = 170 列是同名欄位在不同分區的重複出現，不是另外 183 個欄名。

- **有三語**：**26** 個
- **查無三語**：**0** 個（全數有三語來源）

★**本檔不替任何欄名編翻譯**（R6：測不出來就不要假裝測得出來）。

<details><summary>🔴 查無三語的欄名全列（0 個）</summary>


</details>

<details><summary>✅ 有三語的欄名（26 個）</summary>

| 系統欄名 | 來源 |
|---|---|
| `actual_operators` | `atlas_i18n.js col.actual_operators` ＋ `欄位字典.csv` |
| `allowance_pct` | `atlas_i18n.js col.allowance_pct` ＋ `欄位字典.csv` |
| `bobbin_change_time` | `atlas_i18n.js col.bobbin_change_time` ＋ `欄位字典.csv` |
| `clamp_change_time` | `atlas_i18n.js col.clamp_change_time` ＋ `欄位字典.csv` |
| `cut_machine_operators` | `atlas_i18n.js col.cut_machine_operators` ＋ `欄位字典.csv` |
| `cut_per_hour` | `atlas_i18n.js col.cut_per_hour` ＋ `欄位字典.csv` |
| `eolr` | `atlas_i18n.js col.eolr` ＋ `欄位字典.csv` |
| `interlock_cut` | `atlas_i18n.js col.interlock_cut` ＋ `欄位字典.csv` |
| `layers_per_cut` | `atlas_i18n.js col.layers_per_cut` ＋ `欄位字典.csv` |
| `machine_cut_time` | `atlas_i18n.js col.machine_cut_time` ＋ `欄位字典.csv` |
| `machine_efficiency` | `atlas_i18n.js col.machine_efficiency` ＋ `欄位字典.csv` |
| `machine_speed` | `atlas_i18n.js col.machine_speed` ＋ `欄位字典.csv` |
| `machine_time` | `atlas_i18n.js col.machine_time` ＋ `欄位字典.csv` |
| `machine_type` | `atlas_i18n.js col.machine_type` ＋ `欄位字典.csv` |
| `manual_time` | `atlas_i18n.js col.manual_time` ＋ `欄位字典.csv` |
| `mat_cat` | `atlas_i18n.js col.mat_cat` ＋ `欄位字典.csv` |
| `normal_time` | `atlas_i18n.js col.normal_time` ＋ `欄位字典.csv` |
| `note` | `atlas_i18n.js col.note` ＋ `欄位字典.csv` |
| `pairs_per_bobbin` | `atlas_i18n.js col.pairs_per_bobbin` ＋ `欄位字典.csv` |
| `part_name` | `atlas_i18n.js col.part_name` ＋ `欄位字典.csv` |
| `process_name` | `atlas_i18n.js col.process_name` ＋ `欄位字典.csv` |
| `production_target` | `atlas_i18n.js col.production_target` ＋ `欄位字典.csv` |
| `qty_per_pair` | `atlas_i18n.js col.qty_per_pair` ＋ `欄位字典.csv` |
| `standard_time` | `atlas_i18n.js col.standard_time` ＋ `欄位字典.csv` |
| `theory_operators` | `atlas_i18n.js col.theory_operators` ＋ `欄位字典.csv` |
| `total_machine_time` | `atlas_i18n.js col.total_machine_time` ＋ `欄位字典.csv` |

</details>

### 2-3 `COL_LABELS` 全 13 條（只有中文，逐條）

| key | zh | en | vi |
|---|---|---|---|
| `seq` | # | **查無** | **查無** |
| `process_name` | 工序名稱 | **查無** | **查無** |
| `part_name` | 部件/素材 | **查無** | **查無** |
| `cut_per_hour` | 刀數/H | **查無** | **查無** |
| `qty_per_pair` | 件數/雙 | **查無** | **查無** |
| `layers_per_cut` | 層數 | **查無** | **查無** |
| `equipment_type` | 設備種類 | **查無** | **查無** |
| `normal_time` | 正常時間 | **查無** | **查無** |
| `allowance_pct` | 寬放% | **查無** | **查無** |
| `standard_time` | 標準時間 | **查無** | **查無** |
| `production_target` | 生産目標 | **查無** | **查無** |
| `theory_operators` | 理論人數 | **查無** | **查無** |
| `actual_operators` | 實際人數 | EOLR=190 Actual operators（僅 STF 段） | EOLR=190 Số người thực tế（僅 STF 段） |

★`ie_cell_detail.html` L1421 `lbl = COL_LABELS[col] || col;` —— **字典沒有的欄，畫面直接顯示原始 key**（如 `machine_speed`），不是空白也不報錯。

---

## 三、錯誤訊息字串全集（285 條）

**三語覆蓋：4／285 條走 `AtlasI18n`（1.4%）；其餘 281 條是寫死的字面字串。**

★**後端 `jsonify` 的 `error` 一律無三語**（後端沒有語言層，訊息直接落到畫面） —— 這是全站三語最大的缺口：使用者操作失敗時看到的那一句，永遠是中文。

| 檔 | 條數 | 走 AtlasI18n | 寫死 |
|---|---:|---:|---:|
| `admin_users.html` | 10 | 0 | 10 |
| `allocation.html` | 18 | 0 | 18 |
| `backup_admin.html` | 2 | 0 | 2 |
| `bianche.html` | 18 | 0 | 18 |
| `ds03_ob_interface.html` | 3 | 0 | 3 |
| `ds04.html` | 26 | 0 | 26 |
| `eolr_settings.html` | 1 | 0 | 1 |
| `equipment_types_admin.html` | 2 | 0 | 2 |
| `flask_backend/app.py` | 78 | 0 | 78 |
| `ie_cell_detail.html` | 49 | 0 | 49 |
| `ie_detail.html` | 3 | 0 | 3 |
| `ie_interface.html` | 21 | 0 | 21 |
| `ie_list.html` | 8 | 4 | 4 |
| `ie_model_edit.html` | 2 | 0 | 2 |
| `login.html` | 2 | 0 | 2 |
| `models.html` | 30 | 0 | 30 |
| `recalc_cutting_admin.html` | 8 | 0 | 8 |
| `review_queue.html` | 4 | 0 | 4 |

### `admin_users.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 200 | showMsg() | 功能權限已更新 | **無** |
| 286 | showModalErr() | 帳號不能空白 | **無** |
| 287 | showModalErr() | 帳號不能包含空格 | **無** |
| 288 | showModalErr() | 顯示名稱不能空白 | **無** |
| 289 | showModalErr() | 請選擇角色 | **無** |
| 290 | showModalErr() | 新帳號必須設定密碼 | **無** |
| 291 | showModalErr() | 密碼至少3個字元 | **無** |
| 307 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({ | **無** |
| 313 | showMsg() | 帳號「${uname}」已刪除 | **無** |
| 456 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({ | **無** |

### `allocation.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 232 | alert | 存不進去： | **無** |
| 431 | showToast() | 唯讀，無法修改 | **無** |
| 432 | showToast() | 已鎖定，無法修改 | **無** |
| 438 | showToast() | 錯誤:  | **無** |
| 447 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'重新預填', | **無** |
| 450 | showToast() | 預填完成：${r.inserted} 筆 | **無** |
| 451 | showToast() | 錯誤:  | **無** |
| 455 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'設為外移', | **無** |
| 458 | showToast() | 已更新 ${r.updated} 筆為外移 | **無** |
| 459 | showToast() | 錯誤:  | **無** |
| 465 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'解鎖', message:`解鎖 ${month}？`, okText:'解鎖'})) return; | **無** |
| 467 | showToast() | 已解鎖 | **無** |
| 468 | showToast() | 錯誤:  | **無** |
| 470 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'鎖定月份', | **無** |
| 474 | showToast() | ${month} 已鎖定 | **無** |
| 475 | showToast() | 錯誤:  | **無** |
| 485 | showToast() | 已切換：${r.name} | **無** |
| 486 | showToast() | 登入失敗:  | **無** |

### `backup_admin.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 176 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({ | **無** |
| 183 | AtlasDialog.prompt | const typed = await AtlasDialog.prompt({ | **無** |

### `bianche.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 309 | showToast() | 🔒  | **無** |
| 494 | showToast() | 已儲存 | **無** |
| 494 | showToast() | 儲存失敗 | **無** |
| 699 | showToast() | 已儲存 | **無** |
| 700 | showToast() | 儲存失敗 | **無** |
| 709 | showToast() | 已儲存 | **無** |
| 710 | showToast() | 儲存失敗 | **無** |
| 721 | showToast() | 已儲存 | **無** |
| 722 | showToast() | 儲存失敗： | **無** |
| 731 | AtlasDialog.prompt | const name = await AtlasDialog.prompt({ | **無** |
| 747 | showToast() | 上傳中… | **無** |
| 755 | AtlasDialog.alert | if (r.note) await AtlasDialog.alert({title:'匯入提醒', message:r.note}); | **無** |
| 757 | AtlasDialog.alert | } else await AtlasDialog.alert({title:'DS-04 匯入失敗', message:String(r.error\|\|'（後端未回傳原因）')}); | **無** |
| 783 | showToast() | 已儲存 | **無** |
| 784 | showToast() | 儲存失敗 | **無** |
| 790 | showToast() | ⚠ 只能填數字 | **無** |
| 814 | showToast() | 導入完成 | **無** |
| 815 | alert | 導入失敗:  | **無** |

### `ds03_ob_interface.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 1004 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({ | **無** |
| 1083 | alert | Load failed:  | **無** |
| 1114 | alert | Load failed: server offline | **無** |

### `ds04.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 231 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'解鎖', | **無** |
| 237 | showToast() | 已解鎖 | **無** |
| 238 | alert | 解鎖失敗:  | **無** |
| 240 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'鎖定月份資料', | **無** |
| 247 | showToast() | ${month} 已確認鎖定 | **無** |
| 248 | alert | 鎖定失敗:  | **無** |
| 293 | alert | 切換版本失敗： | **無** |
| 302 | AtlasDialog.alert | await AtlasDialog.alert({title:'尚無版本', | **無** |
| 309 | AtlasDialog.prompt | const wd = await AtlasDialog.prompt({ | **無** |
| 314 | AtlasDialog.prompt | const dh = await AtlasDialog.prompt({ | **無** |
| 323 | AtlasDialog.alert | if (!r.ok) { await AtlasDialog.alert({title:'存不進去', message:String(r.error\|\|'（後端未回傳原因）')}); return; } | **無** |
| 331 | AtlasDialog.alert | await AtlasDialog.alert({title:'尚無版本', | **無** |
| 335 | AtlasDialog.prompt | const name = await AtlasDialog.prompt({ | **無** |
| 343 | AtlasDialog.alert | if (!r.ok) { await AtlasDialog.alert({title:'改名失敗', message:String(r.error\|\|'（後端未回傳原因）')}); return; } | **無** |
| 344 | showToast() | 已改名 | **無** |
| 353 | AtlasDialog.alert | await AtlasDialog.alert({title:'沒有可刪的版本', | **無** |
| 360 | AtlasDialog.prompt | const pick = await AtlasDialog.prompt({ | **無** |
| 368 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'刪除版本', | **無** |
| 375 | AtlasDialog.alert | if (!rr.ok) { await AtlasDialog.alert({title:'刪不掉', message:String(rr.error\|\|'（後端未回傳原因）')}); return; } | **無** |
| 376 | showToast() | 已刪版 | **無** |
| 551 | alert | 本月已鎖定，無法新增 | **無** |
| 595 | alert | 錯誤:  | **無** |
| 599 | AtlasDialog.alert | if(_locked){ await AtlasDialog.alert({title:'本月已鎖定', message:'本月已鎖定，無法刪除'}); return; } | **無** |
| 600 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'刪除製令', | **無** |
| 603 | showToast() | 已刪除 | **無** |
| 604 | AtlasDialog.alert | else { await AtlasDialog.alert({title:'刪除失敗', message:String(r.error\|\|'（後端未回傳原因）')}); } | **無** |

### `eolr_settings.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 150 | showToast() | ${lean}  ${month}  EOLR = ${val}  ✓ | **無** |

### `equipment_types_admin.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 112 | AtlasDialog.prompt | const nn=await AtlasDialog.prompt({ | **無** |
| 131 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({ | **無** |

### `flask_backend/app.py`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 145 | jsonify error | 需要管理員權限 | **無** |
| 152 | jsonify error | 需要管理員或主管權限 | **無** |
| 159 | jsonify error | 需要編輯員或管理員權限（送審） | **無** |
| 166 | jsonify error | 需要編輯以上權限 | **無** |
| 190 | jsonify error | 請先登入 | **無** |
| 192 | jsonify error | manager 無法編輯 IE 工序資料 | **無** |
| 194 | jsonify error | 需要編輯以上權限 | **無** |
| 214 | jsonify error | 請先登入 | **無** |
| 220 | jsonify error | 這個型體沒有分派給你，不能編輯（請主管先分派） | **無** |
| 266 | jsonify error | 請先登入 | **無** |
| 270 | jsonify error | manager 無法編輯 IE 工序資料 | **無** |
| 275 | jsonify error | 此鞋型未指派給你，無法編輯 | **無** |
| 276 | jsonify error | 您沒有編輯權限 | **無** |
| 295 | jsonify error | 無「{db.UNIT_LABELS.get(unit, unit)}」功能權限 | **無** |
| 322 | jsonify error | 請求無法處理（{type(e).__name__}） | **無** |
| 360 | jsonify error | 請先登入 | **無** |
| 558 | jsonify error | 請先登入 | **無** |
| 561 | jsonify error | user_id required | **無** |
| 582 | jsonify error | name param required | **無** |
| 593 | jsonify error | art and header_id required | **無** |
| 615 | jsonify error | art and model_name required | **無** |
| 617 | jsonify error | eolr must be 60 or 120 | **無** |
| 623 | jsonify error | openpyxl not installed | **無** |
| 730 | jsonify error | openpyxl not installed | **無** |
| 1028 | jsonify error | source_header_id required | **無** |
| 1041 | jsonify error | 缺少必要參數 | **無** |
| 1048 | jsonify error | 來源與目標為同一鞋型 | **無** |
| 1059 | jsonify error | header_id required | **無** |
| 1073 | jsonify error | unknown user | **無** |
| 1099 | jsonify error | admin only | **無** |
| 1123 | jsonify error | not logged in | **無** |
| 1128 | jsonify error | item not found | **無** |
| 1132 | jsonify error | forbidden: {u['unit']} cannot edit {item.get('target_unit')} | **無** |
| 1162 | jsonify error | openpyxl not installed | **無** |
| 1255 | jsonify error | openpyxl not installed | **無** |
| 1258 | jsonify error | unknown unit | **無** |
| 1310 | jsonify error | art is required | **無** |
| 1336 | jsonify error | art and header_id required | **無** |
| 1360 | jsonify error | art is required | **無** |
| 1392 | jsonify error | No file uploaded | **無** |
| 1395 | jsonify error | Empty filename | **無** |
| 1421 | jsonify error | No file uploaded | **無** |
| 1424 | jsonify error | Empty filename | **無** |
| 1460 | jsonify error | analyze_ds04 module not available | **無** |
| 1469 | jsonify error | file parameter required | **無** |
| 1478 | jsonify error | analyze_ds05 module not available | **無** |
| 1482 | jsonify error | file parameter required | **無** |
| 1491 | jsonify error | analyze_gongcai module not available | **無** |
| 1500 | jsonify error | file parameter required | **無** |
| 1502 | jsonify error | group parameter required | **無** |
| 1521 | jsonify error | openpyxl not available | **無** |
| 1524 | jsonify error | file field required | **無** |
| 1550 | jsonify error | ART column not found | **無** |
| 1692 | jsonify error | 異地資料夾無法寫入：{e} | **無** |
| 1695 | jsonify error | 頻率只能是 daily 或 every12h | **無** |
| 1699 | jsonify error | 保留天數必須是數字 | **無** |
| 1701 | jsonify error | 保留天數需在 1~3650 之間 | **無** |
| 1734 | jsonify error | 需二次確認（confirm=true） | **無** |
| 1739 | jsonify error | 找不到這份備份（只能還原清單內的備份） | **無** |
| 1873 | jsonify error | openpyxl 未安裝 | **無** |
| 1883 | jsonify error | 匯入進行中，請稍候再試 | **無** |
| 2045 | jsonify error | openpyxl not installed | **無** |
| 2099 | jsonify error | 無權建立管理員帳號 | **無** |
| 2116 | jsonify error | 無權設定管理員角色 | **無** |
| 2119 | jsonify error | 無權修改管理員帳號 | **無** |
| 2136 | jsonify error | 帳號不存在 | **無** |
| 2138 | jsonify error | admin 帳號不受矩陣限制（永遠全部） | **無** |
| 2140 | jsonify error | 無權修改管理員帳號 | **無** |
| 2144 | jsonify error | units 需為陣列 | **無** |
| 2167 | jsonify error | 無權刪除管理員帳號 | **無** |
| 2323 | jsonify error | openpyxl not installed | **無** |
| 2425 | jsonify error | openpyxl not installed | **無** |
| 2427 | jsonify error | file required | **無** |
| 2480 | jsonify error | admin only | **無** |
| 2493 | jsonify error | admin only | **無** |
| 2511 | jsonify error | 帳號或密碼錯誤 | **無** |
| 2994 | jsonify error | 請先登入 | **無** |
| 3162 | jsonify error | 自檢紀錄讀取失敗：%s | **無** |

### `ie_cell_detail.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 687 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'送審', | **無** |
| 695 | AtlasDialog.alert | if (j.ok) { await AtlasDialog.alert({title:'已送審', message:'已送審，等待經理審核'}); loadReviewStatus(); } | **無** |
| 696 | AtlasDialog.alert | else await AtlasDialog.alert({title:'送審失敗', message:String(j.error \|\| '（後端未回傳原因）')}); | **無** |
| 700 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'撤回送審', | **無** |
| 708 | AtlasDialog.alert | if (j.ok) { await AtlasDialog.alert({title:'已取消審核', message:'已取消審核'}); loadReviewStatus(); } | **無** |
| 709 | AtlasDialog.alert | else await AtlasDialog.alert({title:'取消失敗', message:String(j.error \|\| '（後端未回傳原因）')}); | **無** |
| 713 | AtlasDialog.alert | if (!STAGE) { await AtlasDialog.alert({title:'請先選擇版本', message:'請先選擇版本'}); return; } | **無** |
| 714 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'設為鎖定版', | **無** |
| 719 | AtlasDialog.prompt | const note = await AtlasDialog.prompt({ | **無** |
| 729 | AtlasDialog.alert | if (j.ok) { await AtlasDialog.alert({title:'已設為鎖定版 🔒', message:'已設為鎖定版 🔒'}); await reloadStages(STAGE.id); } | **無** |
| 730 | AtlasDialog.alert | else await AtlasDialog.alert({title:'操作失敗', message:String(j.error \|\| '（後端未回傳原因）')}); | **無** |
| 808 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'有未儲存的修改', | **無** |
| 857 | AtlasDialog.alert | if (STAGE.is_approved) { await AtlasDialog.alert({title:'這是鎖定版', message:'這是鎖定版，請先解鎖再刪除'}); return; } | **無** |
| 858 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'刪除版本', | **無** |
| 863 | AtlasDialog.alert | if (!j.ok) { await AtlasDialog.alert({title:'刪除失敗', message:String(j.error \|\| '（後端未回傳原因）')}); return; } | **無** |
| 864 | AtlasDialog.alert | await AtlasDialog.alert({title:'已刪除版本 ✓', message:'已刪除版本 ✓'}); | **無** |
| 898 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'解鎖版本', | **無** |
| 903 | AtlasDialog.alert | if (j.ok) { await AtlasDialog.alert({title:'已解鎖 ✓', message:'已解鎖 ✓'}); await reloadStages(STAGE.id); } | **無** |
| 904 | AtlasDialog.alert | else await AtlasDialog.alert({title:'解鎖失敗', message:String(j.error \|\| '（後端未回傳原因）')}); | **無** |
| 1338 | alert | 新增失敗:  | **無** |
| 2211 | alert | 請輸入工序名稱 | **無** |
| 2234 | AtlasDialog.confirm | if (!await AtlasDialog.confirm({title:'刪除工序', | **無** |
| 2243 | alert | 刪除失敗:  | **無** |
| 2303 | alert | 請填寫正確人數 | **無** |
| 2312 | alert | 更新失敗:  | **無** |
| 2324 | alert | 解除失敗:  | **無** |
| 2363 | alert | 請選擇至少一道工序 | **無** |
| 2364 | alert | 請填寫人數 | **無** |
| 2366 | alert | 請填寫正確人數 | **無** |
| 2377 | alert | 儲存失敗:  | **無** |
| 2387 | alert | 儲存失敗:  | **無** |
| 2394 | alert | 鎖定版不能覆蓋，請用「另存新階段」建立新版本 | **無** |
| 2402 | alert | 儲存失敗:  | **無** |
| 2415 | alert | 鎖定版不能覆蓋，請用「另存新階段」建立新版本 | **無** |
| 2422 | alert | 儲存失敗:  | **無** |
| 2517 | alert | 提交完成：${ok} 項成功，${fail} 項失敗 | **無** |
| 2524 | AtlasDialog.alert | if (count === 0) { await AtlasDialog.alert({title:'沒有修改項目', message:'目前沒有修改項目'}); return; } | **無** |
| 2525 | AtlasDialog.confirm | if (await AtlasDialog.confirm({ | **無** |
| 2542 | alert | 鎖定版不能覆蓋未存的修改，請改用「另存新階段」。未存修改已保留。 | **無** |
| 2566 | alert | 有 ${fail} 項未存修改儲存失敗，已保留、未執行後續操作。請檢查後重試。 | **無** |
| 2574 | alert | 鎖定版不能覆蓋，請用「另存新階段」建立新版本 | **無** |
| 2618 | AtlasDialog.prompt | const name = await AtlasDialog.prompt({ | **無** |
| 2637 | alert | 建立失敗:  | **無** |
| 2695 | alert | 請輸入工序名稱 | **無** |
| 2712 | alert | 新增失敗:  | **無** |
| 2877 | AtlasDialog.confirm | if (await AtlasDialog.confirm({title:'覆蓋現有工序', | **無** |
| 2887 | alert | 匯入失敗： | **無** |
| 2889 | showToast() | 已匯入 ${d.imported_count} 道工序 ✓ | **無** |
| 2892 | alert | 匯入失敗： | **無** |

### `ie_detail.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 574 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({ | **無** |
| 583 | alert | 已移除最後一個 ART，鞋型記錄已刪除，返回列表 | **無** |
| 588 | alert | 伺服器離線 | **無** |

### `ie_interface.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 612 | alert | 這個 Model 的 MP 沒有存進去：\n | **無** |
| 623 | alert | 這個 Model 的 MP 沒有存進去： | **無** |
| 765 | AtlasDialog.prompt | const art = await AtlasDialog.prompt({ | **無** |
| 774 | AtlasDialog.alert | else await AtlasDialog.alert({title:'新增失敗', message:String(j.error\|\|'（後端未回傳原因）')}); | **無** |
| 781 | alert | 此鞋型查無 ART | **無** |
| 790 | alert | 此鞋型查無 ART | **無** |
| 811 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'移除 ART', | **無** |
| 823 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'這是最後一個 ART', | **無** |
| 831 | AtlasDialog.alert | else if(err) await AtlasDialog.alert({title:'移除失敗', message:String(err)}); | **無** |
| 843 | AtlasDialog.prompt | const eolrStr = await AtlasDialog.prompt({ | **無** |
| 854 | AtlasDialog.alert | else await AtlasDialog.alert({title:'修改失敗', message:String(j.error\|\|'（後端未回傳原因）')}); | **無** |
| 859 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'刪除鞋型', | **無** |
| 865 | AtlasDialog.alert | else await AtlasDialog.alert({title:'刪除失敗', message:String(j.error\|\|'（後端未回傳原因）')}); | **無** |
| 978 | alert | 請選擇帳號 | **無** |
| 983 | alert | 指派失敗： | **無** |
| 1071 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'刪除 Model', | **無** |
| 1127 | alert | 請先勾選至少一個 ART 晶片 | **無** |
| 1140 | alert | 無可移轉的 ART/header | **無** |
| 1199 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'移轉 ART 歸屬', | **無** |
| 1258 | alert | 目前無 IE 產能資料可導出 | **無** |
| 1265 | alert | 導出失敗： | **無** |

### `ie_list.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 320 | AtlasDialog.prompt | const key = await AtlasDialog.prompt({ | **無** |
| 342 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:AtlasI18n.t('dlg.review.t'), | ✅ |
| 355 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:AtlasI18n.t('dlg.lock.t'), | ✅ |
| 366 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:AtlasI18n.t('dlg.unlock.t'), | ✅ |
| 383 | AtlasDialog.prompt | const pick = await AtlasDialog.prompt({ | **無** |
| 405 | AtlasDialog.prompt | const art = await AtlasDialog.prompt({ | **無** |
| 425 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:AtlasI18n.t('dlg.delmodel.t'), | ✅ |
| 441 | AtlasDialog.prompt | const s = await AtlasDialog.prompt({ | **無** |

### `ie_model_edit.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 167 | badnote | <div id="badnote" class="badnote" style="display:none"></div> | **無** |
| 1009 | badnote | const n=$('badnote'); if(n){ n.style.display='none'; n.textContent=''; } | **無** |

### `login.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 60 | showMsg() | 登入成功，正在跳轉… | **無** |
| 76 | showMsg() | 無法連接伺服器 | **無** |

### `models.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 96 | msg() | 載入失敗： | **無** |
| 191 | msg() | 已存：Model # | **無** |
| 195 | msg() | 沒有存進去： | **無** |
| 203 | msg() | 請先填鞋型名 | **無** |
| 206 | msg() | 已新增鞋型「 | **無** |
| 217 | msg() | 請填 Model 唯一鍵 | **無** |
| 220 | msg() | 已建 Model  | **無** |
| 222 | msg() | 建 Model 失敗： | **無** |
| 233 | msg() | 已建 Model  | **無** |
| 235 | msg() | 建 Model 失敗： | **無** |
| 241 | msg() | MP 已存 | **無** |
| 242 | msg() | 存 MP 失敗： | **無** |
| 245 | AtlasDialog.prompt | const k=await AtlasDialog.prompt({ | **無** |
| 251 | msg() | 已改鍵 | **無** |
| 252 | msg() | 改鍵失敗： | **無** |
| 255 | msg() | 此 Model 底下還有  | **無** |
| 256 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'刪除 Model', | **無** |
| 258 | msg() | 已刪 Model | **無** |
| 259 | msg() | 刪 Model 失敗： | **無** |
| 262 | AtlasDialog.prompt | const n=await AtlasDialog.prompt({ | **無** |
| 269 | msg() | 鞋名已改（ | **無** |
| 270 | msg() | 改鞋名失敗： | **無** |
| 273 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'刪除鞋名', | **無** |
| 275 | msg() | 鞋名已刪（空） | **無** |
| 276 | msg() | 刪鞋名失敗： | **無** |
| 288 | msg() | 已掛  | **無** |
| 289 | msg() | 掛 ART 失敗： | **無** |
| 292 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({title:'解除 ART 歸屬', | **無** |
| 296 | msg() | 已抽掉  | **無** |
| 297 | msg() | 抽掉失敗： | **無** |

### `recalc_cutting_admin.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 104 | showMsg() | ok | **無** |
| 109 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({ | **無** |
| 118 | showMsg() | busy | **無** |
| 120 | showMsg() | ok | **無** |
| 121 | showMsg() | ok | **無** |
| 140 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({ | **無** |
| 148 | showMsg() | busy | **無** |
| 150 | showMsg() | ok | **無** |

### `review_queue.html`

| 行號 | 種類 | 原文 | 三語 |
|---:|---|---|:---:|
| 121 | AtlasDialog.confirm | if(!await AtlasDialog.confirm({ | **無** |
| 128 | AtlasDialog.alert | if(!j.ok){ await AtlasDialog.alert({title:'通過失敗', message:String(j.error\|\|'（後端未回傳原因）')}); return; } | **無** |
| 136 | AtlasDialog.prompt | const reason = await AtlasDialog.prompt({ | **無** |
| 144 | AtlasDialog.alert | if(!j.ok){ await AtlasDialog.alert({title:'駁回失敗', message:String(j.error\|\|'（後端未回傳原因）')}); return; } | **無** |

