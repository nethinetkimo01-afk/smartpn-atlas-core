/* atlas_i18n.js —— IE 表三語層（I-B1，IE_UI_SPEC.md §六）
 *
 * ★為什麼是一個獨立檔而不是塞進頁面裡（D-42 帳本單一表述律）：
 *   文字先前**全硬編**在 `ie_model_edit.html` 的 `COL_META`／`#legend`／狀態訊息裡。
 *   一份文字硬編在版面裡，等於「同一個字串的權威表述長在版面上」——
 *   第二個頁面要用同一批字時只能再抄一份，而**抄的那份必然先過期**。
 *   ∴ 語言表是**唯一表述**：版面一律 `AtlasI18n.t(key)` 取字，**不得再出現任何硬編中文字面**。
 *
 * ★涵蓋（IE_UI_SPEC §六，逐條）：
 *   欄位標題／按鈕／對話框／錯誤訊息／分區名／狀態文字／工序名 `process_name_vi`／
 *   機種名 `machine_type.name_vi`。
 * ★不涵蓋：使用者輸入的文字、備註內容 —— 那些是**資料**，翻譯它們等於改資料。
 *
 * ★降級規則（§六末行）：**無 vi 值 → 顯示 zh 並標示**（淡色括號），**不空白**。
 *   空白是最壞的形狀：使用者看不出「這一格沒有越文」與「這一格本來就沒東西」的差別。
 *
 * ★missing key 一律 **fail-loud**（回 `⟪key⟫`）而不是靜默退回中文：
 *   靜默退回中文會讓「這個字忘了翻」與「這個字本來就是中文」長得一模一樣
 *   —— 同 R6「綠燈不等於證據」的形狀，缺陷會安靜地留在畫面上。
 */
(function () {
  'use strict';
  var LANGS = ['zh', 'en', 'vi'];
  var NAMES = { zh: '中文', en: 'English', vi: 'Tiếng Việt' };
  var STORE_KEY = 'ie_lang';          // ★IE_UI_SPEC §六指定的鍵名，不得改
  var DEFAULT = 'zh';


  /* ══ ★欄名中→越 單一對照表(規格書修正單_20261010_欄名中越對照與語言切換範圍_v2 條 4,全文照抄)══════
   *   ★鍵 = 中文欄名(Excel 資料頁籤表頭那個字),值 = 越文。★集中這一處,版面與各分區模板一律經 `t('col.*')` 取字,
   *   不得在別處另寫越文欄名。
   *   ★條 1:只換【欄位名稱(表頭)】;手填的值(流程名、部件名、材料、機器名稱、post 工序名…)原樣顯示,一字不翻。
   *   ★條 2(英文不翻):欄名裡本來就是英文/代號/型號的部分原樣保留(EOLR、TT、H、UV、STF、ATOM/EMMA/Laser/YINGHUI);
   *         混合欄名只換中文段(例:「標準刀數/H」→「Số nhát chặt chuẩn/H」,H 不得改成 giờ)。
   *         判準由 `colVi()` 實作:查表有 → 用表;查不到而整串沒有任何中日韓字(純英文/代號)→ 原樣;
   *         查不到又含中文 → 回 ⟪col:原字⟫(fail-loud,不靜默退回中文)。
   *   ★不在本表範圍(條 3):分區名、頁籤名、按鈕文字;ATOM/EMMA/Laser/YINGHUI 任何一批都不翻。
   *   ★不得因切換語言寫資料庫(語言只存 localStorage('ie_lang'))。 */
  var COL_VI = {
    '序號': 'STT',
    '材料': 'Vật liệu',
    '部件': 'Chi tiết',
    '流程': 'Công đoạn',
    '層數': 'Số lớp',
    '片數/雙': 'Số miếng/đôi',
    '標準刀數/H': 'Số nhát chặt chuẩn/H',
    '連刀': 'Ghép dao',
    '寬放率%': 'Tỷ lệ phụ trội %',
    '正常時間 (秒/雙)': 'Thời gian bình thường (giây/đôi)',
    '標準時間(秒/雙)': 'Thời gian chuẩn (giây/đôi)',
    '理論人數': 'Số người lý thuyết',
    '實際人數': 'Số người thực tế',
    '機器速度': 'Tốc độ máy',
    '機器切割時間': 'Thời gian máy cắt',
    '機器數量': 'Số lượng máy',
    '所用工具/機器名稱': 'Dụng cụ / Tên máy sử dụng',
    'EOLR': 'EOLR',
    '換線芯時間(秒/雙)': 'Thời gian đổi chỉ / suốt (giây/đôi)',
    '手工时间': 'Thời gian thủ công',
    '换夹板': 'Đổi gá kẹp',
    '机器时间': 'Thời gian máy',
    /* post 群組欄名:前段是手填工序名(不翻),只翻後綴;顯示例「削皮_Thời gian chuẩn」 */
    '_標準時間': '_Thời gian chuẩn',
    '_理論人數': '_Số người lý thuyết',
    '_實際人數': '_Số người thực tế',
    /* 合計列與參數列文字 */
    '分區合計': 'Tổng phân khu',
    '本頁合計': 'Tổng trang',
    '標時合計(跳過水蜘蛛列)': 'Tổng thời gian chuẩn (bỏ dòng tiếp liệu)',
    '理論人數合計(含入水蜘蛛列)': 'Tổng số người lý thuyết (gồm dòng tiếp liệu)',
    '實際人數合計(含入水蜘蛛列)': 'Tổng số người thực tế (gồm dòng tiếp liệu)',
    'TT': 'TT',
    '默認190': 'Mặc định 190'
  };
  /* 畫面上 post 群組第二層表頭是通用的「標時」(工序名在第一層):它就是 `_標準時間` 那個後綴 */
  var POST_STD_ZH = '標時';
  var CJK = /[\u3400-\u9fff\uf900-\ufaff]/;
  function colVi(zh) {
    var z = String(zh === undefined || zh === null ? '' : zh);
    if (z === POST_STD_ZH) return COL_VI['_標準時間'].replace(/^_/, '');
    if (Object.prototype.hasOwnProperty.call(COL_VI, z)) return COL_VI[z];
    var m = /^(.+?)(_標準時間|_理論人數|_實際人數)$/.exec(z);          // post 群組欄名:工序名原樣 + 後綴
    if (m) return m[1] + COL_VI[m[2]];
    if (!CJK.test(z)) return z;                                          // 條 2:純英文/代號原樣
    return null;
  }

  /* ══ 靜態文字（三語齊備；缺一個就是缺陷，不做隱性退回）══════════════════ */
  var T = {
    /* —— 按鈕 —— */
    'st.legacy_draft': { zh: '舊系統導入,尚未核准', en: 'Imported from old system, not yet approved',
                       vi: 'Nhập từ hệ thống cũ, chưa được duyệt' },
    'btn.back':      { zh: '← 返回',   en: '← Back',   vi: '← Quay lại' },
    'btn.save':      { zh: '儲存',     en: 'Save',     vi: 'Lưu' },
    'btn.saving':    { zh: '儲存中…',  en: 'Saving…',  vi: 'Đang lưu…' },
    'btn.reload':    { zh: '重新載入', en: 'Reload',   vi: 'Tải lại' },
    'btn.retry':     { zh: '重新連線', en: 'Reconnect', vi: 'Kết nối lại' },
    'btn.expandall': { zh: '展開／收合全部工序欄', en: 'Expand / collapse all post columns',
                       vi: 'Mở / thu gọn toàn bộ cột công đoạn sau' },
    'btn.togglepost': { zh: '點一下展開／收合這一組', en: 'Click to expand / collapse this group',
                        vi: 'Bấm để mở / thu gọn nhóm này' },
    'lang.label':    { zh: '語言',     en: 'Language', vi: 'Ngôn ngữ' },
    /* —— 05 部二節 #6#7 送審／撤回（03 部 C1：pending 時兩鈕互換）—— */
    'btn.submit_review':   { zh: '送審', en: 'Submit for review', vi: 'Gửi duyệt' },
    'btn.withdraw_review': { zh: '取消審核', en: 'Withdraw', vi: 'Huỷ gửi duyệt' },
    'ask.submit':   { zh: '確定把這一版送審？送出後這一版會凍結，四個角色都不能改，直到主管審完或你自己撤回。',
                      en: 'Submit this version for review? It freezes for everyone until reviewed or withdrawn.',
                      vi: 'Gửi bản này đi duyệt? Bản này sẽ bị khoá cho đến khi được duyệt hoặc bạn huỷ gửi.' },
    'ask.withdraw': { zh: '確定撤回送審？撤回後這一版回到草稿，你就可以繼續改。',
                      en: 'Withdraw the review request? The version returns to draft and becomes editable.',
                      vi: 'Huỷ gửi duyệt? Bản này quay lại bản nháp và có thể chỉnh sửa.' },
    'st.submitted': { zh: '已送審（{n} 張表），這一版現在凍結', en: 'Submitted for review ({n} sheets); this version is now frozen',
                      vi: 'Đã gửi duyệt ({n} bảng); bản này hiện bị khoá' },
    'st.withdrawn': { zh: '已撤回送審（{n} 張表），這一版回到草稿，可以改了',
                      en: 'Review withdrawn ({n} sheets); back to draft and editable',
                      vi: 'Đã huỷ gửi duyệt ({n} bảng); quay lại bản nháp, có thể sửa' },
    /* —— 05 部五節 鎖定版的行為（A6 鎖定／解鎖，manager 專屬）—— */
    'btn.lock':     { zh: '🔒 設為鎖定版', en: '🔒 Set as locked version',
                      vi: '🔒 Đặt làm bản khoá' },
    'btn.unlock':   { zh: '🔓 解鎖', en: '🔓 Unlock', vi: '🔓 Mở khoá' },
    'ask.lock':     { zh: '確定把這一版設為鎖定版？鎖定後**四個角色都不能改**，而且下游編制表會拿它當取數來源。',
                      en: 'Set this version as the locked version? Nobody can edit it afterwards, and downstream sheets read from it.',
                      vi: 'Đặt bản này làm bản khoá? Sau đó không ai sửa được, và bảng hạ nguồn sẽ lấy số từ đây.' },
    'ask.unlock':   { zh: '確定解鎖？解鎖後這一版回到草稿，可以再修改。',
                      en: 'Unlock? The version returns to draft and becomes editable again.',
                      vi: 'Mở khoá? Bản này quay lại bản nháp và có thể sửa lại.' },
    'st.locked_ok':   { zh: '已設為鎖定版（{n} 張表），這一版現在四個角色都不能改',
                        en: 'Locked ({n} sheets); nobody can edit this version now',
                        vi: 'Đã khoá ({n} bảng); hiện không ai sửa được bản này' },
    'st.unlocked_ok': { zh: '已解鎖（{n} 張表），這一版回到草稿，可以改了',
                        en: 'Unlocked ({n} sheets); back to draft and editable',
                        vi: 'Đã mở khoá ({n} bảng); quay lại bản nháp, có thể sửa' },
    'st.pending':   { zh: '這一版正在送審中，四個角色都不能改（送審者：{who}，時間：{when}）。要修改請先按「取消審核」。',
                      en: 'This version is under review and is frozen for all roles (by {who} at {when}). Withdraw it first to edit.',
                      vi: 'Bản này đang chờ duyệt và bị khoá với mọi vai trò ({who}, {when}). Hãy huỷ gửi duyệt trước khi sửa.' },
    /* —— 03 部 A4 增刪道（`btn-ins`「插」在**下方**插入／`btn-del`「×」刪該道）——
       ★鈕面上的字（`btn.ins`／`btn.del`）與舊世代 `ie_cell_detail.html` **逐字相同**：
         同一件事在兩套界面上長得一樣，人才不必學兩次。 */
    'btn.ins':       { zh: '插',       en: '+',        vi: '+' },
    'btn.del':       { zh: '×',        en: '×',        vi: '×' },
    'tip.ins':       { zh: '在此列下方插入工序', en: 'Insert a row below this one',
                       vi: 'Chèn một công đoạn bên dưới dòng này' },
    'tip.del':       { zh: '刪除這一道', en: 'Delete this row', vi: 'Xoá công đoạn này' },
    'ask.delrow':    { zh: '確定刪除第 {n} 道？此操作無法復原，之後的序號會自動往前遞補。',
                       en: 'Delete row {n}? This cannot be undone; later rows are renumbered.',
                       vi: 'Xoá công đoạn {n}? Không thể hoàn tác; các dòng sau sẽ được đánh số lại.' },
    'st.rowins':     { zh: '已在第 {n} 道下方插入一道（後面 {m} 道序號已重排）',
                       en: 'Inserted a row below row {n} ({m} later rows renumbered)',
                       vi: 'Đã chèn một dòng dưới công đoạn {n} ({m} dòng sau được đánh số lại)' },
    /* —— ★A-2/A-3/A-4(中樞 2026-10-13 10:15):刪道/刪版確認、合計人數驗證 —— */
    'st.locked_typing': { zh: '這一版已鎖定:你在畫面上改的內容還沒存,要按「另存新版」才會存成新的草稿;不按直接離開,修改不會留下。',
                       en: 'This version is locked: what you type here is not saved yet. Press "Save as new version" to keep it as a new draft; leaving without it discards the changes.',
                       vi: 'Phiên bản này đã khoá: nội dung bạn nhập chưa được lưu. Nhấn "Lưu bản mới" để giữ thành bản nháp mới; rời trang mà không nhấn sẽ mất thay đổi.' },
    'st.saveas_dup': { zh: '已另存新版「{name}」,現在編輯的是新版(你取的名字「{asked}」已有版本在用,系統自動加了編號)',
                       en: 'Saved as new version "{name}"; you are now editing it (the name "{asked}" was already taken, so a number was added)',
                       vi: 'Đã lưu bản mới "{name}"; bạn đang chỉnh sửa bản này (tên "{asked}" đã có nên hệ thống tự thêm số)' },
    'row.pulled':    { zh: '↑ 併入 {g}', en: '↑ in {g}', vi: '↑ nhóm {g}' },
    'tip.pulled':    { zh: '這一道的原序號是 {n}。因為它併在合併群 {g} 裡,所以顯示在該群第一道的下面(不在原本的位置)。',
                       en: 'The original number of this row is {n}. It is merged into group {g}, so it is shown right under the first row of that group (not in its original position).',
                       vi: 'Số thứ tự gốc của dòng này là {n}. Vì thuộc nhóm gộp {g} nên được hiển thị ngay dưới dòng đầu của nhóm (không ở vị trí ban đầu).' },
    'st.rowdel_ungrouped': { zh: '已刪除第 {n} 道（後面 {m} 道序號已重排）。已解除合併群 {g}，各道恢復原本的實際人數。',
                       en: 'Deleted row {n} ({m} later rows renumbered). Merged group {g} was dissolved; each row shows its own headcount again.',
                       vi: 'Đã xoá công đoạn {n} ({m} dòng sau được đánh số lại). Đã huỷ nhóm gộp {g}; mỗi dòng hiện lại nhân lực ban đầu của nó.' },
    'ask.delrow.ok': { zh: '刪除', en: 'Delete', vi: 'Xoá' },
    'ask.delstage.t': { zh: '刪除這一版', en: 'Delete this version', vi: 'Xoá phiên bản này' },
    'ask.delstage':  { zh: '要刪除版本「{name}」（{state}）嗎？\n這一版共有 {k} 道資料（四個頁籤合計）會一併刪掉。\n刪除後不可復原。',
                       en: 'Delete version "{name}" ({state})?\nIts {k} rows (all four tabs) will be deleted with it.\nThis cannot be undone.',
                       vi: 'Xoá phiên bản "{name}" ({state})?\n{k} dòng dữ liệu của phiên bản (cả bốn tab) sẽ bị xoá cùng.\nKhông thể hoàn tác.' },
    'st.hcnan':      { zh: '合計人數要填數字（你填的是「{v}」），沒有存，已還原為 {old}。留空 = 清掉這一版的合計人數。',
                       en: 'Headcount must be a number (you entered "{v}"); not saved, restored to {old}. Blank clears this version\'s total.',
                       vi: 'Tổng số người phải là số (bạn nhập "{v}"); chưa lưu, đã khôi phục {old}. Để trống để xoá tổng của phiên bản này.' },
    'st.hcneg':      { zh: '合計人數不能是負數（你填的是 {v}），沒有存，已還原為 {old}。',
                       en: 'Headcount cannot be negative (you entered {v}); not saved, restored to {old}.',
                       vi: 'Tổng số người không được âm (bạn nhập {v}); chưa lưu, đã khôi phục {old}.' },
    'st.rowdel':     { zh: '已刪除第 {n} 道（後面 {m} 道序號已重排）',
                       en: 'Deleted row {n} ({m} later rows renumbered)',
                       vi: 'Đã xoá công đoạn {n} ({m} dòng sau được đánh số lại)' },
    /* —— ★★C-052（2026-08-15，G-29）加一組 post 工序 ——
       D-4 第 3 題裁定：`post_fields_of()` 只是「新建時先給幾組」，不是上限。
       ★真檔實得 5／6／7 組，而且組別也不同（型體-C 有「强式片皮」「擦膠」）
         ⇒ 組名**不得寫死**，一律由使用者輸入。 */
    /* ★★C-055（2026-08-15，G-33）版本下拉 ＋ 另存新檔（規格 8-2）。
       ★三態徽章的字在這裡，**判斷在後端**（`badge`）—— 前端只翻譯，不重判。 */
    'btn.saveas':    { zh: '另存新版',  en: 'Save as new version',  vi: 'Lưu thành bản mới' },
    'ask.saveas':    { zh: '這一版要叫什麼名字？',
                       en: 'Name this new version:',
                       vi: 'Đặt tên cho bản mới này:' },
    'ph.saveas':     { zh: '例如：8月改版、試作版',
                       en: 'e.g. Aug revision, trial',
                       vi: 'ví dụ: bản sửa tháng 8, bản thử' },
    'hint.saveas':   { zh: '名字由你自己取,不是系統流水號。新版是【草稿】,'
                           + '以現在這一版為底整組複製過去,原版一個字都不會動。',
                       en: 'You name it yourself (not an auto number). The new version is a '
                           + 'draft copied from the current one; the original is untouched.',
                       vi: 'Bạn tự đặt tên (không phải số tự động). Bản mới là bản nháp sao '
                           + 'chép từ bản hiện tại; bản gốc không thay đổi.' },
    'st.saveas':     { zh: '已另存新版「{name}」,現在編輯的是新版',
                       en: 'Saved as new version "{name}"; you are now editing it',
                       vi: 'Đã lưu bản mới "{name}"; bạn đang chỉnh sửa bản này' },
    'stage.unnamed': { zh: '未命名版本 #{id}', en: 'Unnamed version #{id}',
                       vi: 'Bản chưa đặt tên #{id}' },
    /* ★★C-653（S14 K8 E-15／裁定 5，Jim 2026-08-18）刪除一個【未通過】的版。
       ★這一顆只在後端算出 `can_delete` 時才出現 —— 文字不帶「不能刪」那半邊，
         因為那半邊使用者根本看不到入口（F-013②）。 */
    'btn.delstage':  { zh: '刪除這一版', en: 'Delete this version',
                       vi: 'Xoá bản này' },
    'st.delstage':   { zh: '已刪除這一版', en: 'Version deleted',
                       vi: 'Đã xoá bản này' },
    'st.delstagefail': { zh: '沒有刪掉：{e}', en: 'Not deleted: {e}',
                       vi: 'Chưa xoá được: {e}' },
    'stage.badge.approved':     { zh: '✅ 已核准', en: '✅ Approved', vi: '✅ Đã duyệt' },
    'stage.badge.was_approved': { zh: '曾通過',  en: 'Was approved', vi: 'Đã từng duyệt' },
    'stage.badge.draft':        { zh: '草稿',    en: 'Draft',       vi: 'Bản nháp' },
    /* ★★C-057（2026-08-15，G-27）未分派橫幅。訊息要**說得出解法**（請主管分派），
       不是只說「沒有權限」—— F-026-4：說得出為什麼，而且說得出怎麼修。 */
    'bar.unassigned': { zh: '這個型體還沒有分派給你，所以是唯讀的。要編輯請先請主管把它分派給你。',
                        en: 'This model is not assigned to you, so it is read-only. '
                            + 'Ask your supervisor to assign it to you first.',
                        vi: 'Model này chưa được giao cho bạn nên chỉ đọc. '
                            + 'Hãy nhờ quản lý giao model này cho bạn trước.' },
    'btn.addpost':   { zh: '＋工序組',  en: '+ Group',  vi: '+ Nhóm' },
    'tip.addpost':   { zh: '在這個分區加一組橫向工序（第 7、第 8 組…）',
                       en: 'Add a post-process group to this zone (7th, 8th…)',
                       vi: 'Thêm một nhóm công đoạn sau cho khu vực này (nhóm 7, 8…)' },
    'ask.addpost':   { zh: '在「{z}」加一組橫向工序，名稱是？',
                       en: 'Name of the new post-process group in "{z}"?',
                       vi: 'Tên nhóm công đoạn sau mới trong "{z}"?' },
    'ph.addpost':    { zh: '例如：强式片皮、擦膠',
                       en: 'e.g. skiving (heavy), cementing',
                       vi: 'ví dụ: lạng da, quét keo' },
    'hint.addpost':  { zh: '加完之後這一組會多出「標時／理論人數／實際人數」三欄；'
                           + '分區小計與頁籤合計會自動含入。',
                       en: 'The group adds three columns (std time / theoretical / actual); '
                           + 'zone and tab subtotals include it automatically.',
                       vi: 'Nhóm này sẽ thêm ba cột (thời gian chuẩn / lý thuyết / thực tế); '
                           + 'tổng khu vực và tổng tab tự động tính vào.' },
    'st.postadd':    { zh: '已新增工序組「{name}」（第 {n} 組）',
                       en: 'Added post-process group "{name}" (group {n})',
                       vi: 'Đã thêm nhóm công đoạn "{name}" (nhóm {n})' },

    /* —— ★C-110（2026-08-16，B1／G-37）實際人數合併 —— */
    'tip.mergesel':  { zh: '點序號可選取這一道，選兩道以上再按「合併人數」',
                       en: 'Click the row number to select; pick 2+ rows then "Merge headcount"',
                       vi: 'Bấm số dòng để chọn; chọn từ 2 dòng rồi bấm "Gộp nhân lực"' },
    'btn.merge':     { zh: '合', en: 'Merge', vi: 'Gộp' },
    'tip.merge':     { zh: '把選取的幾道合成一個群組，實際人數【只計一次】',
                       en: 'Merge the selected rows into one group; headcount counts once',
                       vi: 'Gộp các dòng đã chọn thành một nhóm; nhân lực chỉ tính một lần' },
    'ask.merge':     { zh: '把「{z}」的第 {seqs} 道合成一個群組，合計實際人數是？',
                       en: 'Merge rows {seqs} in "{z}" into one group. Total actual headcount?',
                       vi: 'Gộp các dòng {seqs} trong "{z}" thành một nhóm. Tổng nhân lực thực tế?' },
    'ph.merge':      { zh: '例如：2',  en: 'e.g. 2',  vi: 'ví dụ: 2' },
    'hint.merge':    { zh: '這個數字是【人手填的】，不套任何公式；'
                           + '分區小計會用它取代群內各道的實際人數（只計一次）。'
                           + '理論人數與標準時間完全不受影響。'
                           + '兩個 EOLR 版本各填各的，這裡填的是目前這一版。',
                       en: 'Hand-entered, no formula. The zone subtotal uses this instead of the '
                           + 'members\' individual headcounts (counted once). Theoretical headcount '
                           + 'and standard time are unaffected. Each EOLR version has its own value.',
                       vi: 'Nhập tay, không có công thức. Tổng khu vực dùng số này thay cho nhân lực '
                           + 'từng dòng (chỉ tính một lần). Nhân lực lý thuyết và thời gian chuẩn '
                           + 'không đổi. Mỗi phiên bản EOLR có số riêng.' },
    /* —— ★C-622（Jim 2026-08-18，S7 逐字 5-3）合併挑選清單 —— */
    'mpick.title':   { zh: '合併實際人數 —— 「{z}」',
                       en: 'Merge actual headcount — "{z}"',
                       vi: 'Gộp nhân lực thực tế — "{z}"' },
    'mpick.ck':      { zh: '勾選', en: 'Pick', vi: 'Chọn' },
    'mpick.seq':     { zh: '序號', en: 'No.', vi: 'STT' },
    'mpick.name':    { zh: '工序／部件名', en: 'Process / part name', vi: 'Công đoạn / chi tiết' },
    'mpick.act':     { zh: '目前實際人數', en: 'Current actual headcount', vi: 'Nhân lực hiện tại' },
    'mpick.hclabel': { zh: '合計實際人數（這一版）',
                       en: 'Total actual headcount (this version)',
                       vi: 'Tổng nhân lực thực tế (phiên bản này)' },
    'mpick.ok':      { zh: '確定', en: 'OK', vi: 'Xác nhận' },
    'mpick.cancel':  { zh: '取消', en: 'Cancel', vi: 'Huỷ' },
    'st.mergemin':   { zh: '至少要選兩道才能合併（點序號選取）',
                       en: 'Select at least two rows to merge (click row numbers)',
                       vi: 'Cần chọn ít nhất hai dòng để gộp (bấm số dòng)' },
    'st.merged':     { zh: '已合併第 {seqs} 道（群組 #{n}）',
                       en: 'Merged rows {seqs} (group #{n})',
                       vi: 'Đã gộp các dòng {seqs} (nhóm #{n})' },
    'zone.group':    { zh: '　合併 {seqs} ＝ {n} 人',
                       en: '　Merged {seqs} = {n}',
                       vi: '　Gộp {seqs} = {n}' },
    'btn.unmerge':   { zh: '解除', en: 'Unmerge', vi: 'Bỏ gộp' },
    'tip.unmerge':   { zh: '解除這個合併群；群內各道原本的實際人數一字不動',
                       en: 'Dissolve this group; members\' own headcounts are left untouched',
                       vi: 'Tách nhóm này; nhân lực từng dòng giữ nguyên' },
    'ask.unmerge':   { zh: '要解除群組 #{id} 嗎？群內各道原本的實際人數不會被改動。',
                       en: 'Dissolve group #{id}? Members\' own headcounts stay unchanged.',
                       vi: 'Tách nhóm #{id}? Nhân lực từng dòng giữ nguyên.' },
    'st.unmerged':   { zh: '已解除群組 #{id}',
                       en: 'Group #{id} dissolved',
                       vi: 'Đã tách nhóm #{id}' },

    /* —— ★C-633（Jim 2026-08-18，S8 逐字）分區匯入 —— */
    'btn.import':    { zh: '匯入', en: 'Import', vi: 'Nhập' },
    'tip.import':    { zh: '從別的鞋型匯入這個分區的工序；接在現有的後面，原本的一格都不動',
                       en: 'Import this zone’s processes from another shoe; appended after the '
                           + 'existing rows, none of which are touched',
                       vi: 'Nhập công đoạn của khu vực này từ giày khác; thêm vào sau '
                           + 'các dòng hiện có, không sửa dòng nào' },
    'imp.title':     { zh: '匯入「{z}」—— 從別的鞋型',
                       en: 'Import "{z}" — from another shoe',
                       vi: 'Nhập "{z}" — từ giày khác' },
    'imp.qlabel':    { zh: '用【鞋名】或【ART】或【Model】找',
                       en: 'Search by shoe name, ART or Model',
                       vi: 'Tìm theo tên giày, ART hoặc Model' },
    'imp.qph':       { zh: '打鞋名、ART 或 Model', en: 'Type shoe name, ART or Model',
                       vi: 'Nhập tên giày, ART hoặc Model' },
    'imp.find':      { zh: '找', en: 'Search', vi: 'Tìm' },
    'imp.h.shoe':    { zh: '鞋名', en: 'Shoe', vi: 'Giày' },
    'imp.h.model':   { zh: 'Model', en: 'Model', vi: 'Model' },
    'imp.h.art':     { zh: 'ART', en: 'ART', vi: 'ART' },
    'imp.h.n':       { zh: '這個分區筆數', en: 'Rows in this zone', vi: 'Số dòng khu vực này' },
    'imp.h.hit':     { zh: '找到的方式', en: 'Matched by', vi: 'Khớp theo' },
    'imp.empty':     { zh: '沒有找到符合「{q}」的鞋型',
                       en: 'No shoe matches "{q}"', vi: 'Không tìm thấy giày khớp "{q}"' },
    'imp.typing':    { zh: '請先輸入鞋名／ART／Model 再按「找」',
                       en: 'Type a shoe name / ART / Model first, then press Search',
                       vi: 'Hãy nhập tên giày / ART / Model rồi bấm Tìm' },
    'imp.hint':      { zh: '匯入的那幾筆會接在現有 {n} 筆的後面；原本的一格都不動。'
                           + '標準時間與理論人數由這一版自己算；合併群不會帶過來。',
                       en: 'Imported rows are appended after the existing {n} rows; none of the '
                           + 'existing cells change. Standard time and theoretical headcount are '
                           + 'recomputed by this version; merge groups are not carried over.',
                       vi: 'Các dòng nhập sẽ thêm sau {n} dòng hiện có; không ô nào bị '
                           + 'sửa. Thời gian chuẩn và nhân lực lý thuyết do phiên bản này '
                           + 'tự tính; nhóm gộp không được mang theo.' },
    'imp.pick':      { zh: '請先在清單上選一個來源',
                       en: 'Pick a source from the list first',
                       vi: 'Hãy chọn một nguồn trong danh sách' },
    'imp.zero':      { zh: '這個來源的「{z}」分區是 0 筆，選它匯不到東西',
                       en: 'That source has 0 rows in "{z}" — nothing would be imported',
                       vi: 'Nguồn này có 0 dòng ở "{z}" — không có gì để nhập' },
    'imp.ok':        { zh: '執行匯入', en: 'Import', vi: 'Nhập' },
    'imp.cancel':    { zh: '取消', en: 'Cancel', vi: 'Huỷ' },
    'st.importing':  { zh: '匯入中…', en: 'Importing…', vi: 'Đang nhập…' },
    'st.imported':   { zh: '已從「{src}」匯入 {n} 筆：{a} → {b} 筆（新的序號 {f}…{l}）',
                       en: 'Imported {n} rows from "{src}": {a} → {b} rows (new nos. {f}…{l})',
                       vi: 'Đã nhập {n} dòng từ "{src}": {a} → {b} dòng (STT mới {f}…{l})' },
    'mp.missing':    { zh: '有 {n} 列未填實際人數', en: '{n} row(s) without actual headcount', vi: 'Có {n} dòng chưa nhập số người thực tế' },
    'st.imppost':    { zh: '有 {n} 格未匯入:目標 Model 沒有對應的工序組\n缺的組:{g}\n要匯入請先在目標 Model 建立這些工序組,再重匯',
                       en: '{n} cells were not imported: the target Model has no matching process group\nMissing groups: {g}\nTo import them, first create these process groups in the target Model, then import again',
                       vi: 'Có {n} ô chưa được nhập: Model đích chưa có nhóm công đoạn tương ứng\nNhóm còn thiếu: {g}\nĐể nhập, hãy tạo các nhóm công đoạn này trong Model đích trước, rồi nhập lại' },

    /* —— ★C-123（2026-08-16，B1／G-5）改合計人數 —— */
    /*    規格第六部逐字：「★直接點合併列的『合計人數』格改（黃底手填）」＋「不另開對話框」。
          ∴ 這裡是**就地輸入框**，不是 prompt —— 與合併（要先問一次）刻意不同。 */
    'tip.grouphc':   { zh: '直接改這個數字（黃底手填）；群內各道原本的實際人數一字不動',
                       en: 'Edit this number in place (hand-entered). Members\' own headcounts stay untouched',
                       vi: 'Sửa trực tiếp số này (nhập tay). Nhân lực từng dòng giữ nguyên' },
    'zone.grouppre': { zh: '　合併 {seqs} ＝ ', en: '　Merged {seqs} = ', vi: '　Gộp {seqs} = ' },
    'zone.grouppost':{ zh: ' 人', en: '', vi: '' },
    'st.hcsaved':    { zh: '群組 #{id} 的合計人數已改為 {n}（群內各道實際人數未動）',
                       en: 'Group #{id} headcount set to {n} (members\' own headcounts untouched)',
                       vi: 'Nhân lực nhóm #{id} đổi thành {n} (nhân lực từng dòng giữ nguyên)' },
    'st.hcbad':      { zh: '合計人數要填數字（留空 = 清掉這一版的合計人數）',
                       en: 'Headcount must be a number (blank clears it for this version)',
                       vi: 'Nhân lực phải là số (để trống sẽ xoá giá trị của phiên bản này)' },

    /* —— 製程段（頁籤）—— */
    'seg.cutting':   { zh: '裁斷', en: 'Cutting',   vi: 'Chặt' },
    'seg.stitching': { zh: '針車', en: 'Stitching', vi: 'May' },
    'seg.assembly':  { zh: '成型', en: 'Assembly',  vi: 'Gò' },
    'seg.stf':       { zh: 'STF',  en: 'STF',       vi: 'STF' },

    /* —— 欄位標題（COL_META）——
       ★★C-310（2026-08-17）：★zh 一律改成【Jim 在 Excel 上打的那個字】。
       ★依據 BT-17（Excel ＝ 規格書本體）+ BT-18（不一致 → 改系統）
              + `01_JIM做事邏輯` 7-2 C2③ 逐字
              「★上面每一個字,★是不是【現場的人會看到的那個字】?」
       ★★為什麼不是「換個同義詞而已」（★這一段是本次改動的理由,不是風格說明）：
          Jim 打開系統要拿它對他自己的 Excel。★欄名不一樣,他★對不起來 ——
          「材料類別」vs「材料」、「片數」vs「片數/雙」、「設備種類」vs「所用工具/機器名稱」
          ★每一個都要他在腦子裡轉一次,★而 C1 已經定死:★他說不好用 ＝ 不合格。
       ★★`en` / `vi` ★一個字不動:Jim 改的是中文那一欄,★沒有動英越 ⇒ 依「一格不動」不碰。
       ★逐條的【改前 → 改後】記在 `_PROCESS\08_CHANGE_LOG` C-310。 */
    'col.process_name':      { zh: '流程', en: 'Process Name', vi: 'Tên công đoạn' },
    'col.part_name':         { zh: '部件', en: 'Part Name',       vi: 'Tên chi tiết' },
    'col.mat_cat':           { zh: '材料', en: 'Material Type',   vi: 'Loại vật liệu' },
    'col.layers_per_cut':    { zh: '層數',     en: 'Layers',          vi: 'Số lớp' },
    'col.qty_per_pair':      { zh: '片數/雙',  en: 'Pcs / Pair',      vi: 'Số miếng' },
    'col.cut_per_hour':      { zh: '標準刀數/H', en: 'Cuts / Hour',   vi: 'Số dao/giờ' },
    'col.interlock_cut':     { zh: '連刀',     en: 'Interlock',       vi: 'Dao liên' },
    'col.machine_type':      { zh: '所用工具/機器名稱', en: 'Machine Type',    vi: 'Loại máy' },
    'col.normal_time':       { zh: '正常時間 (秒/雙)', en: 'Normal Time',     vi: 'Thời gian thường' },
    'col.allowance_pct':     { zh: '寬放率%',  en: 'Allowance %',     vi: 'Hệ số nới %' },
    'col.machine':           { zh: '機器名稱', en: 'Machine',         vi: 'Tên máy' },
    'col.machine_qty':       { zh: '機器數量', en: 'Machine Qty',     vi: 'Số lượng máy' },
    'col.standard_time':     { zh: '標準時間(秒/雙)', en: 'Standard Time',   vi: 'Thời gian tiêu chuẩn' },
    'col.theory_operators':  { zh: '理論人數', en: 'Theoretical MP',  vi: 'Nhân lực lý thuyết' },
    'col.actual_operators':  { zh: '實際人數', en: 'Actual MP',       vi: 'Nhân lực thực tế' },
    // ★Q1（Jim 2026-08-10）A 批補欄：標準格式的「目標產能(EOLR)」。
    //   語言表沒有這一鍵 → 表頭會渲染成 `⟪col.eolr⟫`（`colTitle()` 的缺鍵形狀），
    //   ∴ 補欄清單與補語言表**必須同一輪**，少一邊就是畫面上一格問號。
    'col.eolr':              { zh: '目標產能', en: 'Target Output',   vi: 'Năng suất mục tiêu' },
    // ★★C-321(BT-23)：★逐列 EOLR 是【另一欄】—— ★Jim 在 Excel 上的欄名逐字就是「EOLR」。
    //   ★`col.eolr`(版本鍵)的 zh 還原成「目標產能」:★它不是 Jim 那一欄,★不該頂用他的字。
    'col.row_eolr':          { zh: 'EOLR', en: 'EOLR',            vi: 'EOLR' },
    // ★Q4 B 批補欄（M036）。中文一律取自 `IE_標準格式.csv` 的「欄位名(中)」，不自己編。
    'col.machine_speed':         { zh: '機器速度', en: 'Machine Speed', vi: 'Tốc độ máy' },
    'col.machine_cut_time':      { zh: '機器切割時間', en: 'Machine Cut Time', vi: 'T.gian máy cắt' },
    'col.cut_machine_operators': { zh: '裁斷機所需人數', en: 'Cutting Machine MP', vi: 'Nhân lực máy chặt' },
    'col.pairs_per_bobbin':      { zh: '雙/每次', en: 'Pairs / Bobbin', vi: 'Đôi / lần' },
    'col.manual_time':           { zh: '手工时间', en: 'Manual Time', vi: 'T.gian thủ công' },
    'col.clamp_change_time':     { zh: '换夹板', en: 'Clamp Change', vi: 'Đổi kẹp' },
    'col.machine_time':          { zh: '机器时间', en: 'Machine Time', vi: 'T.gian máy' },
    // ★三個公式欄（中文取自標準格式「欄位名(中)」，不自己編）
    'col.bobbin_change_time':    { zh: '換線芯時間(秒/雙)', en: 'Bobbin Change Time', vi: 'T.gian đổi suốt' },
    'col.total_machine_time':    { zh: '總共時間', en: 'Total Machine Time', vi: 'Tổng t.gian máy' },
    'col.machine_efficiency':    { zh: '機器效率', en: 'Machine Efficiency', vi: 'Hiệu suất máy' },
    // ★★C-450/C-451（Jim 2026-08-17 親答 Q1/Q2）新增的字。
    //   ★中文是【現場的人會看到的那個字】(C-277);en/vi 一併給,★不留 ⟪缺鍵⟫。
    'btn.delpost':   { zh: '刪除這一組', en: 'Delete group', vi: 'Xoá nhóm' },
    'tip.delpost':   { zh: '停用這一組後製工序（已填的值不會消失）',
                       en: 'Disable this post group (existing values are kept)',
                       vi: 'Vô hiệu hoá nhóm này (giá trị đã nhập vẫn giữ)' },
    'ask.delpost':   { zh: '要停用「{name}」這一組嗎？（{z}）已填的值不會消失。',
                       en: 'Disable group "{name}" in {z}? Existing values are kept.',
                       vi: 'Vô hiệu hoá nhóm "{name}" ({z})? Giá trị đã nhập vẫn giữ.' },
    'st.postdel':    { zh: '已停用「{name}」', en: 'Group "{name}" disabled',
                       vi: 'Đã vô hiệu hoá "{name}"' },
    'st.delpost_noid': { zh: '這一組還沒有編號，無法停用（請先重新載入）',
                         en: 'This group has no id yet; reload first',
                         vi: 'Nhóm này chưa có mã; hãy tải lại' },
    'note.incomplete': { zh: '這些格子還沒填（仍然送得出審，請自行判斷）：{cells}。',
                         en: 'Still empty (submitted anyway, your call): {cells}.',
                         vi: 'Còn trống (vẫn đã gửi duyệt, bạn tự quyết): {cells}.' },
    'col.seq':               { zh: '序號', en: '#', vi: '#' },
    'col.post_std':          { zh: '標時', en: 'Std Time', vi: 'T.gian TC' },

    /* —— 表頭分組／分區標題列 —— */
    /* ★★P-3（中樞第三次退回，2026-08-07）：這兩個鍵**不再畫成表頭**。
       它們是**區段說明，不是欄位標題** —— 不對應任何一欄的內容，卻以表頭形式
       每個分區重現一次、一頁重現九次，白白佔掉九列高度。
       改由頁頂黃底說明列（`ie_model_edit.html::renderLegend`）**整頁講一次**。
       ★留鍵不留在表頭：兩段的**名字**仍要對人講（說明列、日後的操作卡都要用），
         而同一個名字只准有一份權威表述（D-42／R25）→ 名字留這裡，
         描述另放 `legend.frozen`／`legend.main`，兩者在說明列組起來。
       ★原 `hdr.main` 把整句描述塞在名字裡，正是「一個鍵講兩件事」——
         那也是它當初被畫成一整列表頭的原因。 */
    'hdr.frozen': { zh: '凍結區', en: 'Frozen', vi: 'Vùng cố định' },
    'hdr.main':   { zh: '主計算區', en: 'Main area', vi: 'Vùng tính chính' },
    'zone.posts':    { zh: '橫向工序：', en: 'Post processes: ', vi: 'Công đoạn sau: ' },
    'zone.nopostsyet': { zh: '尚未建立工序組,可在此新增', en: 'No process groups yet. You can add one here.',
                         vi: 'Chưa có nhóm công đoạn. Có thể thêm tại đây.' },
    // 唯讀/未分派者看到的版本:只陳述事實,不提動作(原因由頁首「未分派」橫幅說明)。中樞 20261010_1450 條 4 定稿
    'zone.nopostsyet_ro': { zh: '尚未建立工序組', en: 'No process groups yet.',
                         vi: 'Chưa có nhóm công đoạn.' },
    'zone.noposts':  { zh: '（此分區無後製工序欄）', en: '(no post-process columns in this zone)',
                       vi: '(khu vực này không có cột công đoạn sau)' },
    'zone.stdsrc':   { zh: '　｜標時來源：', en: '  |  Std time source: ',
                       vi: '  |  Nguồn t.gian TC: ' },
    'std.formula_cut':       { zh: '刀數公式', en: 'Cut-count formula', vi: 'Công thức số dao' },
    'std.manual':            { zh: '手填', en: 'Manual entry', vi: 'Nhập tay' },
    'std.formula_allowance': { zh: '正常×(1+寬放)', en: 'Normal × (1 + allowance)',
                               vi: 'Thường × (1 + nới)' },
    // ★★C-1289（規格書修正單_20261004 第 4 條 · `10_SPEC` 2-3）：ATOM / EMMA / Laser /
    //   YINGHUI 四區的【標時來源】★不再是「待定」—— 後端早就回 `formula_machine`
    //   （`database.py` C-320），★是前端那張白名單漏了它 ⇒ 一路掉到 `std.unknown`。
    //   Excel 公式原文 `=F28/C28*E28`：正常 ＝ 機器切割時間 ÷ 層數 × 片數。
    'std.formula_machine':   { zh: '機器切割時間÷層數×片數', en: 'Machine-cut time ÷ layers × pcs',
                               vi: 'T.gian cắt máy ÷ số lớp × số miếng' },
    'std.unknown':           { zh: '待定', en: '?', vi: '?' },
    'zone.iesec':    { zh: '分區 IE 秒 ', en: 'Zone IE sec ', vi: 'Giây IE khu ' },
    'zone.subtotal': { zh: '　｜　分區小計 →', en: '  |  Zone subtotal →',
                       vi: '  |  Cộng khu →' },

    /* —— 段合計列 —— */
    'sum.iesec':  { zh: '本段 IE 秒／雙 合計', en: 'Segment IE sec / pair total',
                    vi: 'Tổng thời gian chuẩn IE của công đoạn (giây/đôi)' },       // ★v3 附表第一節定稿(C-1380):單位括號置句尾
    'sum.mp':     { zh: '本段 理論人數 合計', en: 'Segment theoretical MP total',
                    vi: 'Tổng số người lý thuyết của công đoạn' },
    'sum.actual': { zh: '本段 實際人數 合計',
                    en: 'Segment actual MP total',
                    vi: 'Tổng số người thực tế của công đoạn' },
    'sum.divnote': { zh: '（除數 3600÷{eolr} = {div}）', en: '(divisor 3600÷{eolr} = {div})',
                     vi: '(số chia 3600÷{eolr} = {div})' },

    /* —— 說明列（#legend）—— */
    'ph.manual_judge': { zh: '人工判斷', en: 'Manual judgement', vi: 'Đánh giá thủ công' },
    'ph.allowance':    { zh: '{col}（預設 {n}）', en: '{col} (default {n})', vi: '{col} (mặc định {n})' },
    'tip.derived':     { zh: '公式算出來的，不能手改', en: 'Computed by formula — not editable',
                         vi: 'Do công thức tính — không sửa được' },
    'tip.theory':      { zh: '理論人數＝公式算的，不能手改',
                         en: 'Theoretical MP is computed — not editable',
                         vi: 'Nhân lực lý thuyết do công thức tính — không sửa được' },
    'tip.normaltime':  { zh: '正常時間＝3600÷刀數÷層數×片數÷連刀，不能手改',
                         en: 'Normal time = 3600 ÷ cuts ÷ layers × pcs ÷ interlock — not editable',
                         vi: 'Thời gian thường = 3600 ÷ số dao ÷ số lớp × số miếng ÷ dao liên — không sửa được' },
    'tip.post_theory': { zh: '{p} 理論人數＝公式算的，不能手改',
                         en: '{p} theoretical MP is computed — not editable',
                         vi: 'Nhân lực lý thuyết của {p} do công thức tính — không sửa được' },
    'tip.badge':       { zh: '點一下展開／收合這一組', en: 'Click to expand / collapse this group',
                         vi: 'Bấm để mở / thu gọn nhóm này' },
    'tip.nopost':      { zh: '這一組沒有值（點一下也可以展開來填）',
                         en: 'This group has no value (click to expand and fill it in)',
                         vi: 'Nhóm này chưa có giá trị (bấm để mở và nhập)' },
    'tip.machine':     { zh: '機種字典：{name}', en: 'Machine dictionary: {name}',
                         vi: 'Từ điển loại máy: {name}' },
    /* ★★C-741（2026-08-21，E8／G-32）：連刀與機種換成真的 `<select>` 之後，
       ★庫裡的現值**有可能不在清單裡**（舊資料／別段的機種名）。
       ★那一個值**一定要留一個 option 給它** —— 不留的話瀏覽器會自己跳到第一個 option，
         ＝**使用者沒有動過、值卻被畫面換掉**，而按下存檔就落庫（靜默改值）。
       ★∴ 補的那一個要**看得出來它不在清單裡**，不是安靜地混在裡面。 */
    'opt.offlist':     { zh: '{v}（不在清單）', en: '{v} (not in list)',
                         vi: '{v} (không có trong danh sách)' },

    /* —— 狀態層（IE_UI_SPEC §五，十一種）—— */
    'st.loading':   { zh: '載入中…', en: 'Loading…', vi: 'Đang tải…' },
    'st.nomodel':   { zh: '這個鞋型還沒有 Model。', en: 'This shoe type has no Model yet.',
                      vi: 'Kiểu giày này chưa có Model.' },
    'st.nomodel2':  { zh: 'IE 表掛在 Model 底下，要先由主管建一個 Model 才填得了。',
                      en: 'The IE sheet lives under a Model — a manager must create one first.',
                      vi: 'Bảng IE nằm dưới Model — quản lý phải tạo Model trước thì mới nhập được.' },
    'st.noassign':  { zh: '目前沒有分派給你的型體，請聯絡 manager',
                      en: 'No models are assigned to you — please contact your manager',
                      vi: 'Hiện chưa có Model nào được giao cho bạn — vui lòng liên hệ quản lý' },
    'st.loadfail':  { zh: '這一頁載入失敗。', en: 'This page failed to load.',
                      vi: 'Trang này tải không thành công.' },
    'st.loadfail2': { zh: '載入失敗：{e}', en: 'Load failed: {e}', vi: 'Tải thất bại: {e}' },
    'st.saved':     { zh: '已儲存 {n} 道（EOLR {eolr}／{seg}）',
                      en: 'Saved {n} operations (EOLR {eolr} / {seg})',
                      vi: 'Đã lưu {n} công đoạn (EOLR {eolr} / {seg})' },
    'st.lockedsave':{ zh: '這一版已經通過審核，不能直接覆蓋。要修改請按「另存新版」。',
                      en: 'This version is approved and cannot be overwritten. Use “Save as new version” to make changes.',
                      vi: 'Bản này đã được duyệt nên không thể ghi đè. Hãy dùng “Lưu thành bản mới” để sửa.' },
    'st.mergeready':{ zh: '已選 {n} 列，再按一次「合」就合併。',
                      en: '{n} rows selected — press Merge again to merge them.',
                      vi: 'Đã chọn {n} dòng — bấm Gộp lần nữa để gộp.' },
    'st.reordered': { zh: '{z} 的順序已更新。', en: 'Order updated for {z}.',
                      vi: 'Đã cập nhật thứ tự cho {z}.' },
    /* ★規格 `錯誤處理.md` 條 1:存檔失敗 = 當場一句白話 + 資料還在畫面上 + 可再按一次 */
    'st.savefail':  { zh: '存檔沒有成功：{e}。你剛才打的資料還在畫面上，可以再按一次儲存。',
                      en: 'Save did not succeed: {e}. What you typed is still on screen — press Save again.',
                      vi: 'Lưu chưa thành công: {e}. Dữ liệu bạn vừa nhập vẫn còn trên màn hình, hãy bấm Lưu lại.' },
    'st.nothing':   { zh: '沒有要存的列', en: 'Nothing to save', vi: 'Không có dòng nào để lưu' },
    /* ★規格 `錯誤處理.md` 條 2:連不上伺服器 = 頂端紅帶「連線中斷,請稍候」+ 自動重試 + 不跳視窗 */
    'st.offline':   { zh: '連線中斷，請稍候',
                      en: 'Connection lost — please wait',
                      vi: 'Mất kết nối — vui lòng đợi' },
    // ★★C-1293(規格 `M1_IE\10_SPEC` **51-7**):★下面那一鍵 `st.locked` ★**已被取代**
    //   —— ★原文一個字不刪(★它還留著三語,★而★不再有人叫它);★橫幅改叫下面新增的兩鍵。
    //   ★依據:`51-7` 逐字【鎖定版頁頂橫幅:editor 看到「本版已核准鎖定,要修改請找主管反審核」;
    //     manager、viewer 看到「本版已核准鎖定」。不得對 manager 顯示「請找主管」。】
    //   ★★為什麼非改不可:舊那一句寫的是【要修改請找主管**解鎖**】,★而 `51-1` 這一刀
    //     已經把【解鎖】那顆鈕拿掉 ⇒ ★舊文案指著一個★畫面上已經不存在的動作。
    //   ★★中文★逐字(★`🔒` 也沒加 —— ★Jim 那兩句裡沒有);★en / vi 是★呈現決定(中樞自己做)。
    'st.locked_editor': { zh: '本版已核准鎖定,修改請用另存新版',
                      en: 'This version is approved and locked. To change it, use Save as new version.',
                      vi: 'Bản này đã được duyệt và khoá. Muốn sửa, hãy dùng Lưu thành bản mới.' },
    'st.locked_other': { zh: '本版已核准鎖定,修改請用另存新版',
                      en: 'This version is approved and locked. To change it, use Save as new version.',
                      vi: 'Bản này đã được duyệt và khoá. Muốn sửa, hãy dùng Lưu thành bản mới.' },
    'st.locked':    { zh: '🔒 這是【鎖定版】—— 下游編制表就是從這一版取數，所以改不動也刪不掉。要修改請找主管解鎖。（鎖定的版本：{v}）',
                      en: '🔒 This is a **locked version** — the downstream manning sheet reads from it, so it cannot be edited or deleted. Ask a manager to unlock. (Locked stage: {v})',
                      vi: '🔒 Đây là **bản đã khoá** — bảng biên chế lấy số từ bản này nên không sửa, không xoá được. Hãy nhờ quản lý mở khoá. (Bản đã khoá: {v})' },
    'st.locked_unnamed': { zh: '未命名', en: 'unnamed', vi: 'chưa đặt tên' },
    'st.rejected':  { zh: '⛔ <b>這一版被駁回了。</b>　原因：{r}　—— 改完可以再送一次審。',
                      en: '⛔ <b>This version was rejected.</b>  Reason: {r}  — you can resubmit after fixing it.',
                      vi: '⛔ <b>Bản này đã bị trả lại.</b>  Lý do: {r}  — sửa xong có thể gửi duyệt lại.' },
    'st.reject_noreason': { zh: '(對方沒有填原因)', en: '(no reason given)',
                            vi: '(không nêu lý do)' },
    /* ★C-975(規格 10_SPEC 5-9-13-4 實例三 / 5-9-13-10 #4):第 7 類第 ③ 條【不得夾帶說明】
       ⇒ 三語各去掉那一段括號夾註;★指名缺哪一項那一句一個字不改,16-4-a 仍然滿足。 */
    'st.nomodelid': { zh: '缺 model_id：本頁只能從列表雙擊某個 Model 進來',
                      en: 'Missing model_id: open this page by double-clicking a Model in the list',
                      vi: 'Thiếu model_id: hãy mở trang này bằng cách bấm đúp vào một Model trong danh sách' },

    /* —— 後端錯誤句（隊列 5b：`database.py::IeInputError` 的代碼）——
       ★中文欄一律**與後端原句逐字相同**（同一件事只有一份權威表述，D-42）；
         en/vi 是同一句話的另一種語言，不是另一套說法。
       ★帶不出代碼的舊訊息 → 畫面照顯示後端原句（不空白、不亂猜）。 */
    'err.rowprefix':     { zh: '第 {i} 道：', en: 'Row {i}: ', vi: 'Công đoạn {i}: ' },
    'err.mp.fullwidth':  { zh: '{f} 請用半形數字（目前輸入「{v}」，看起來是全形或含中文字元）。把輸入法切成半形再打一次。',
                           en: '{f} must use half-width digits (got “{v}”, looks full-width or contains Chinese characters). Switch your IME to half-width and type it again.',
                           vi: '{f} phải dùng chữ số nửa chiều rộng (nhận được “{v}”, có vẻ là chữ số toàn chiều rộng hoặc chứa ký tự tiếng Trung). Hãy chuyển bộ gõ sang nửa chiều rộng rồi nhập lại.' },
    'err.mp.notnumber':  { zh: '{f} 必須是數字（目前輸入 {v}）', en: '{f} must be a number (got {v})',
                           vi: '{f} phải là số (nhận được {v})' },
    'err.mp.invalid':    { zh: '{f} 不是有效數字（目前輸入 {v}）', en: '{f} is not a valid number (got {v})',
                           vi: '{f} không phải là số hợp lệ (nhận được {v})' },
    'err.mp.negative':   { zh: '{f} 不可為負（目前輸入 {v}）', en: '{f} cannot be negative (got {v})',
                           vi: '{f} không được âm (nhận được {v})' },
    'err.row.badsegment': { zh: '段別不合法（目前輸入 {v}）', en: 'Invalid segment (got {v})',
                            vi: 'Công đoạn không hợp lệ (nhận được {v})' },
    'err.row.nozone':    { zh: '分區必填', en: 'Zone is required', vi: 'Bắt buộc chọn khu vực' },
    'err.row.badshape':  { zh: '第 {i} 道格式不對（目前輸入 {v}）',
                           en: 'Row {i} has the wrong shape (got {v})',
                           vi: 'Công đoạn {i} sai định dạng (nhận được {v})' },
    'err.post.badshape': { zh: 'post_values 第 {i} 項格式不對',
                           en: 'post_values item {i} has the wrong shape',
                           vi: 'Mục {i} của post_values sai định dạng' },
    'err.post.noopid':   { zh: 'post_values 第 {i} 項缺 op_id',
                           en: 'post_values item {i} is missing op_id',
                           vi: 'Mục {i} của post_values thiếu op_id' },
    'err.norows':        { zh: '沒有要存的道', en: 'No operations to save',
                           vi: 'Không có công đoạn nào để lưu' },
    'err.locked':        { zh: '這是**鎖定版**，不能改（鎖定版 ＝ 下游編制表的取數來源）。要修改請先請主管解鎖。鎖定的版本：{v}',
                           en: 'This is a **locked version** and cannot be changed (the downstream manning sheet reads from it). Ask a manager to unlock it first. Locked stage: {v}',
                           vi: 'Đây là **bản đã khoá**, không sửa được (bảng biên chế lấy số từ bản này). Hãy nhờ quản lý mở khoá trước. Bản đã khoá: {v}' },
    /* ★規格 `錯誤處理.md` 條 3:兩人同改同一版,後存的被擋 */
    'err.conflict':      { zh: '這一版已被 {who} 在 {mins} 分前改過,請重整',
                           en: 'This version was changed by {who} {mins} min ago — please reload.',
                           vi: 'Phiên bản này đã được {who} sửa cách đây {mins} phút — vui lòng tải lại.' },
    'err.rolledback':    { zh: '存檔沒有完成，**整筆已還原**，庫裡沒有留下半套資料。原因：{why}。請重新載入後再存一次。',
                           en: 'The save did not complete — **the whole batch was rolled back**, so no half-written data remains. Reason: {why}. Reload and save again.',
                           vi: 'Việc lưu chưa hoàn tất — **toàn bộ đã được hoàn tác**, không còn dữ liệu dở dang. Lý do: {why}. Hãy tải lại rồi lưu lại.' },
    /* ★★C-831（G-79 R-3）：`err.spec.unreadable` 先前**不在這張表裡** ——
       `errText()` 拿不到代碼就退回後端原句，而原句帶著 Windows 路徑與
       `FileNotFoundError`（C-831 把本檔與 `errText()` 真的跑起來量過，三語都是同一句）。
       ★三句都講【怎麼辦】，不講【哪個檔開不起來】；技術細節留在 `spec_error`（不上畫面）。 */
    'err.spec.unreadable': { zh: '規格來源目前讀不到,IE 欄位表暫時不能顯示。系統不會改用另一份欄位定義。請通知管理員把規格檔放回位置;放好之後重新整理本頁即可,不必重開系統。',
                           en: 'The specification source cannot be read right now, so the IE column sheet cannot be shown. The system will NOT fall back to a different column definition. Please tell an administrator to put the specification file back in place; once it is there, just refresh this page — no need to restart the system.',
                           vi: 'Hiện không đọc được nguồn quy cách nên chưa hiển thị được bảng cột IE. Hệ thống sẽ KHÔNG tự đổi sang một bộ định nghĩa cột khác. Vui lòng báo quản trị viên đặt lại tệp quy cách về đúng vị trí; sau khi đặt xong chỉ cần tải lại trang này, không cần khởi động lại hệ thống.' },
    'err.spec.snapshot': { zh: '這一版已經通過了。但是規格來源讀不到,所以【這一次改了哪幾格】與【下一次比對用的基準】都沒有寫成。請通知管理員把規格檔放回位置,再請他把這一版反審核後重新通過一次。',
                           en: 'This version has been approved. However, the specification source cannot be read, so neither “which cells changed this time” nor “the baseline for the next comparison” was written. Please tell an administrator to put the specification file back in place, then ask them to un-approve and re-approve this version.',
                           vi: 'Bản này đã được duyệt. Tuy nhiên không đọc được nguồn quy cách nên cả “lần này đã sửa những ô nào” lẫn “mốc so sánh cho lần sau” đều chưa được ghi. Vui lòng báo quản trị viên đặt lại tệp quy cách về đúng vị trí, rồi nhờ họ huỷ duyệt và duyệt lại bản này.' },
    'err.snapshot.failed': { zh: '這一版已經通過了。但是【這一次改了哪幾格】與【下一次比對用的基準】沒有寫成(原因:{why})。請通知管理員,再請他把這一版反審核後重新通過一次。',
                           en: 'This version has been approved. However, “which cells changed this time” and “the baseline for the next comparison” were not written (reason: {why}). Please tell an administrator, then ask them to un-approve and re-approve this version.',
                           vi: 'Bản này đã được duyệt. Tuy nhiên “lần này đã sửa những ô nào” và “mốc so sánh cho lần sau” chưa được ghi (lý do: {why}). Vui lòng báo quản trị viên, rồi nhờ họ huỷ duyệt và duyệt lại bản này.' },
    'err.incomplete':    { zh: '這些格子還沒填，先填完再送審：{cells}。',
                           en: 'These cells are still empty — fill them in before submitting for review: {cells}.',
                           vi: 'Những ô này chưa nhập — hãy điền xong rồi mới gửi duyệt: {cells}.' },

    /* ══ 列表頁 `ie_list.html`（I-B1 §六：三語各一張截圖要含列表頁）══════════ */
    'list.title':    { zh: 'IE 鞋型列表', en: 'IE Shoe List', vi: 'Danh sách kiểu giày IE' },
    'list.tab.ie':   { zh: 'IE 表', en: 'IE Sheet', vi: 'Bảng IE' },
    'list.tab.bz':   { zh: '編製表', en: 'Manning Sheet', vi: 'Bảng biên chế' },
    'list.search':   { zh: '搜尋 鞋名 / Model / ART…', en: 'Search shoe / Model / ART…',
                       vi: 'Tìm kiểu giày / Model / ART…' },
    'list.newshoe':  { zh: '＋ 新增鞋型', en: '+ New shoe type', vi: '+ Thêm kiểu giày' },
    'list.reload':   { zh: '重新載入', en: 'Reload', vi: 'Tải lại' },
    'list.export':   { zh: '產能導出', en: 'Export capacity', vi: 'Xuất năng lực' },
    /* ★★C-928(規格 8-4-8):★審核佇列【入口】。★舊頁 ie_interface.html L150 那一顆
       是寫死的中文,★而本尊 ie_list.html 走三語 ⇒ ★字放這裡,★不在 HTML 裡寫死。 */
    'list.reviewq':  { zh: '🗂 審核佇列', en: '🗂 Review queue', vi: '🗂 Hàng chờ duyệt' },
    // ★★C-1031(規格 8-4-13):★【審核記錄】那一顆的字 —— ★三語一次給齊
    //   (★庫裡記過:i18n 的 fail-loud 佔位會滿足【有字】判準 ⇒ 不得只給 zh)。
    'list.reviewhist': { zh: '📜 審核記錄', en: '📜 Review history', vi: '📜 Lịch sử duyệt' },
    'list.col.mine': { zh: '我的', en: 'Mine', vi: 'Của tôi' },
    'list.col.shoe': { zh: '鞋名', en: 'Shoe', vi: 'Kiểu giày' },
    'list.col.model': { zh: 'Model', en: 'Model', vi: 'Model' },
    'list.col.art':  { zh: 'ART', en: 'ART', vi: 'ART' },
    'list.col.eolr': { zh: 'EOLR', en: 'EOLR', vi: 'EOLR' },
    /* ★2026-10-08 規格書修正單_20261008_總表頁簽與總結欄位:固定區新增欄 + 五個頁簽 + 各頁簽欄名(三語一次給齊) */
    'list.col.season': { zh: '季度', en: 'Season', vi: 'Mùa' },
    'list.col.labor': { zh: 'Labor count', en: 'Labor count', vi: 'Labor count' },
    'list.col.effcsa': { zh: 'Eff CSA', en: 'Eff CSA', vi: 'Eff CSA' },
    'list.col.effc2b': { zh: 'Eff C2B', en: 'Eff C2B', vi: 'Eff C2B' },
    'list.gtab.hc': { zh: '人數', en: 'Headcount', vi: 'Nhân số' },
    'list.gtab.pph': { zh: 'PPH', en: 'PPH', vi: 'PPH' },
    'list.gtab.std': { zh: '標時', en: 'Standard time', vi: 'Thời gian chuẩn' },
    'list.gtab.eff': { zh: '效率對比', en: 'Efficiency compare', vi: 'So sánh hiệu suất' },
    'list.gtab.info': { zh: '鞋型資訊', en: 'Shoe info', vi: 'Thông tin giày' },
    'sum.csa': { zh: 'CSA', en: 'CSA', vi: 'CSA' },
    'sum.c2b': { zh: 'C2B', en: 'C2B', vi: 'C2B' },
    'sum.cs_st': { zh: '裁斷+針車', en: 'Cutting+Stitching', vi: 'Chặt+May' },
    'sum.stdtotal': { zh: '四部門總標時', en: 'Total std time (4 depts)', vi: 'Tổng thời gian chuẩn (4 bộ phận)' },
    'sum.hc_cs': { zh: '編制人數 CS', en: 'Planned HC CS', vi: 'Định biên CS' },
    'sum.hc_asm': { zh: '編制人數 Assembly', en: 'Planned HC Assembly', vi: 'Định biên Assembly' },
    'sum.hc_stf': { zh: '編制人數 Stockfitting', en: 'Planned HC Stockfitting', vi: 'Định biên Stockfitting' },
    'sum.epph_csa': { zh: 'E-PPH CSA', en: 'E-PPH CSA', vi: 'E-PPH CSA' },
    'sum.epph_c2b': { zh: 'E-PPH C2B', en: 'E-PPH C2B', vi: 'E-PPH C2B' },
    'sum.diff_csa': { zh: 'Diff CSA', en: 'Diff CSA', vi: 'Diff CSA' },
    'sum.diff_c2b': { zh: 'Diff C2B', en: 'Diff C2B', vi: 'Diff C2B' },
    'sum.material': { zh: '材料類', en: 'Material', vi: 'Vật liệu' },
    'sum.category': { zh: 'Category', en: 'Category', vi: 'Category' },
    'sum.color': { zh: '顏色', en: 'Color', vi: 'Màu' },
    'sum.last_no': { zh: '楦号', en: 'Last no.', vi: 'Số phom' },
    'sum.outsole_tooling': { zh: '底模模号', en: 'Outsole tooling', vi: 'Mã số đế' },
    'sum.ie_number': { zh: 'IE編號', en: 'IE no.', vi: 'Mã số IE' },
    'sum.midsize': { zh: '中碼數', en: 'Mid size', vi: 'Size giữa' },
    'sum.outsole': { zh: '大底碼', en: 'Outsole size', vi: 'Size đế' },
    /* ★2026-10-08 導入表畫面字面(10-08b 第四節 19:繁中 / English / Tiếng Việt 一次給齊) */
    'imp.btn': { zh: '匯入導入表', en: 'Import data sheet', vi: 'Nhập bảng dữ liệu' },
    'imp.btn.log': { zh: '匯入記錄', en: 'Import history', vi: 'Lịch sử nhập' },
    'imp.close': { zh: '關閉', en: 'Close', vi: 'Đóng' },
    'imp.title': { zh: '匯入導入表(鞋型資訊 / 編制人數 / Labor count / 季度)', en: 'Import data sheet (shoe info / planned headcount / Labor count / season)', vi: 'Nhập bảng dữ liệu (thông tin giày / định biên / Labor count / mùa)' },
    'imp.intro1': { zh: '一張 Excel(.xlsx)供應全部外部資料。第一列是欄名,一列一個 Model + ART,欄名一字不差、順序不限、多出來的欄忽略:', en: 'One Excel file (.xlsx) supplies all external data. Row 1 holds the column names, one Model + ART per row; names must match exactly, any order, extra columns are ignored:', vi: 'Một tệp Excel (.xlsx) cung cấp toàn bộ dữ liệu bên ngoài. Hàng 1 là tên cột, mỗi hàng một Model + ART; tên cột phải khớp từng chữ, thứ tự tùy ý, cột thừa bị bỏ qua:' },
    'imp.intro2': { zh: '必要欄只有 Model 與 ART;其餘欄缺了就那一格不導入;空白格不會清掉庫裡的舊值。上傳只會先看預覽,不會寫入。', en: 'Only Model and ART are required; a missing column just means that cell is not imported; blank cells never erase existing values. Uploading only shows a preview — nothing is written yet.', vi: 'Chỉ Model và ART là bắt buộc; thiếu cột nào thì ô đó không được nhập; ô trống không xóa giá trị cũ. Tải lên chỉ xem trước, chưa ghi gì.' },
    'imp.template': { zh: '下載空白範本', en: 'Download blank template', vi: 'Tải mẫu trống' },
    'imp.go': { zh: '上傳並預覽', en: 'Upload and preview', vi: 'Tải lên và xem trước' },
    'imp.reading': { zh: '讀取中…', en: 'Reading…', vi: 'Đang đọc…' },
    'imp.choosefirst': { zh: '請先選一個 .xlsx 檔', en: 'Please choose an .xlsx file first', vi: 'Vui lòng chọn tệp .xlsx trước' },
    'imp.sum': { zh: '檔案 {f}:共 {t} 列;對上 {m} 列、未對上 {u} 列;會改動 {c} 格(其中覆蓋舊值 {o} 格、新填 {n} 格)。', en: 'File {f}: {t} rows; {m} matched, {u} not matched; {c} cells would change ({o} overwrite existing values, {n} newly filled).', vi: 'Tệp {f}: {t} hàng; khớp {m}, không khớp {u}; sẽ thay đổi {c} ô ({o} ghi đè giá trị cũ, {n} điền mới).' },
    'imp.missingcols': { zh: '檔案裡沒有這些欄,那幾格不導入:{c}', en: 'These columns are not in the file, so those cells are not imported: {c}', vi: 'Tệp không có các cột này nên các ô đó không được nhập: {c}' },
    'imp.ignoredcols': { zh: '多出來的欄(忽略):{c}', en: 'Extra columns (ignored): {c}', vi: 'Cột thừa (bỏ qua): {c}' },
    'imp.dups': { zh: '有 {n} 列的 Model + ART 重複出現,以最後一列為準。', en: '{n} rows repeat a Model + ART; the last one wins.', vi: 'Có {n} hàng lặp lại Model + ART; lấy hàng cuối cùng.' },
    'imp.bad': { zh: '有 {n} 格格式不對,已跳過:{list}', en: '{n} cells have a bad format and were skipped: {list}', vi: '{n} ô sai định dạng và đã bị bỏ qua: {list}' },
    'imp.bad.item': { zh: '第 {row} 列「{col}」{value}', en: 'row {row} "{col}" {value}', vi: 'hàng {row} "{col}" {value}' },
    'imp.unm.title': { zh: '未對上(系統裡沒有這個 Model + ART;不會建立新 Model,匯入時跳過):', en: 'Not matched (no such Model + ART in the system; no new Model is created, these rows are skipped):', vi: 'Không khớp (hệ thống không có Model + ART này; không tạo Model mới, các hàng này bị bỏ qua):' },
    'imp.th.row': { zh: '檔案第幾列', en: 'Row in file', vi: 'Hàng trong tệp' },
    'imp.th.why': { zh: '原因', en: 'Reason', vi: 'Lý do' },
    'imp.th.field': { zh: '欄位', en: 'Field', vi: 'Trường' },
    'imp.th.oldnew': { zh: '舊值 → 新值', en: 'Old → new', vi: 'Cũ → mới' },
    'imp.chg.title': { zh: '哪些格會變(舊值 → 新值):', en: 'Which cells change (old → new):', vi: 'Những ô sẽ thay đổi (cũ → mới):' },
    'imp.chg.partial': { zh: '(只列前 {a} 格,共 {b} 格)', en: ' (first {a} of {b} cells shown)', vi: ' (hiển thị {a} trong {b} ô)' },
    'imp.act.title': { zh: '已有值的格要怎麼處理?(本階段不做逐格勾選)', en: 'What to do with cells that already have a value? (no per-cell choice in this phase)', vi: 'Xử lý các ô đã có giá trị thế nào? (giai đoạn này chưa chọn từng ô)' },
    'imp.ow': { zh: '整批覆蓋並匯入', en: 'Overwrite all and import', vi: 'Ghi đè toàn bộ và nhập' },
    'imp.sk': { zh: '整批跳過已有值的格(只補空的)並匯入', en: 'Skip cells that already have a value (fill empty ones only) and import', vi: 'Bỏ qua ô đã có giá trị (chỉ điền ô trống) và nhập' },
    'imp.cancel': { zh: '取消(什麼都不寫)', en: 'Cancel (write nothing)', vi: 'Hủy (không ghi gì)' },
    'imp.nochange': { zh: '沒有任何格需要改動,不用匯入。', en: 'No cell needs to change; nothing to import.', vi: 'Không có ô nào cần thay đổi; không cần nhập.' },
    'imp.committing': { zh: '匯入中(先自動備份整庫)…', en: 'Importing (the whole database is backed up first)…', vi: 'Đang nhập (sao lưu toàn bộ cơ sở dữ liệu trước)…' },
    'imp.done': { zh: '匯入完成:對上 {m} 列、未對上 {u} 列、改了 {c} 格;匯入前備份:{b}。', en: 'Import finished: {m} rows matched, {u} not matched, {c} cells changed; backup taken before import: {b}.', vi: 'Nhập xong: khớp {m} hàng, không khớp {u}, đã đổi {c} ô; bản sao lưu trước khi nhập: {b}.' },
    'imp.done.skipped': { zh: '、跳過 {s} 格(已有值)', en: ', {s} cells skipped (already had a value)', vi: ', bỏ qua {s} ô (đã có giá trị)' },
    'imp.done.log': { zh: '已留匯入記錄。', en: 'An import record was kept.', vi: 'Đã lưu lịch sử nhập.' },
    'imp.log.title': { zh: '匯入記錄', en: 'Import history', vi: 'Lịch sử nhập' },
    'imp.loading': { zh: '載入中…', en: 'Loading…', vi: 'Đang tải…' },
    'imp.log.none': { zh: '還沒有匯入過。', en: 'Nothing has been imported yet.', vi: 'Chưa nhập lần nào.' },
    'imp.log.sum': { zh: '{at} · {who}({role}) · {file} · 對上 {m} 列、未對上 {u} 列、改了 {c} 格({mode})', en: '{at} · {who} ({role}) · {file} · {m} matched, {u} not matched, {c} cells changed ({mode})', vi: '{at} · {who} ({role}) · {file} · khớp {m}, không khớp {u}, đổi {c} ô ({mode})' },
    'imp.log.mode.ow': { zh: '整批覆蓋', en: 'overwrite all', vi: 'ghi đè toàn bộ' },
    'imp.log.mode.sk': { zh: '整批跳過已有值', en: 'skip existing values', vi: 'bỏ qua giá trị đã có' },
    'imp.log.nochg': { zh: '沒有改動的格。', en: 'No cell was changed.', vi: 'Không có ô nào thay đổi.' },
    'imp.log.unm': { zh: '未對上:{list}', en: 'Not matched: {list}', vi: 'Không khớp: {list}' },
    'imp.why.nomodel': { zh: '系統裡沒有這個 Model', en: 'No such Model in the system', vi: 'Hệ thống không có Model này' },
    'imp.why.noart': { zh: '這個 Model 底下沒有掛這個 ART', en: 'This ART is not attached to that Model', vi: 'ART này chưa được gắn vào Model đó' },
    'imp.why.badnum': { zh: '不是有效的數字,這一格不導入', en: 'Not a valid number; this cell is not imported', vi: 'Không phải số hợp lệ; ô này không được nhập' },
    'imp.why.nokey': { zh: 'Model 或 ART 是空的,這一列跳過', en: 'Model or ART is empty; this row is skipped', vi: 'Model hoặc ART bị trống; bỏ qua hàng này' },
    'imp.err.generic': { zh: '發生錯誤,沒有寫入任何東西', en: 'Something went wrong; nothing was written', vi: 'Đã xảy ra lỗi; chưa ghi gì' },
    'imp.err.parse': { zh: '讀不懂這個檔案:{e}', en: 'Cannot read this file: {e}', vi: 'Không đọc được tệp này: {e}' },
    'imp.err.notxlsx': { zh: '請選一個 Excel 檔(.xlsx)', en: 'Please choose an Excel file (.xlsx)', vi: 'Vui lòng chọn tệp Excel (.xlsx)' },
    'imp.err.toobig': { zh: '檔案太大(上限 5 MB)', en: 'File too large (limit 5 MB)', vi: 'Tệp quá lớn (tối đa 5 MB)' },
    'imp.err.mode': { zh: '請選「整批覆蓋」或「整批跳過」', en: 'Please choose "overwrite all" or "skip existing"', vi: 'Vui lòng chọn "ghi đè toàn bộ" hoặc "bỏ qua giá trị đã có"' },
    'imp.err.nopending': { zh: '找不到這次的預覽(可能已經確認過、或已過期)。請重新上傳檔案。', en: 'This preview was not found (already confirmed or expired). Please upload the file again.', vi: 'Không tìm thấy bản xem trước này (đã xác nhận hoặc hết hạn). Vui lòng tải tệp lên lại.' },
    'imp.err.backup': { zh: '匯入前自動備份沒成功,所以沒有匯入任何東西({e})', en: 'The automatic backup before import failed, so nothing was imported ({e})', vi: 'Sao lưu tự động trước khi nhập không thành công nên chưa nhập gì ({e})' },
    'imp.err.rollback': { zh: '匯入失敗,整筆都沒有寫入({e})', en: 'Import failed; nothing was written ({e})', vi: 'Nhập thất bại; chưa ghi gì ({e})' },
    /* ★2026-10-19 LC 成本表(往來 008 / 009 / 010;2-10b 條 19 三語一次給齊)。欄名是原檔 A~L 第 2 列逐字,各語言都不翻 */
    'lc.entry': { zh: 'LC 成本表', en: 'LC cost table', vi: 'Bảng chi phí LC' },
    'lc.title': { zh: 'LC 成本表 · 查詢', en: 'LC cost table · Search', vi: 'Bảng chi phí LC · Tra cứu' },
    'lc.back': { zh: '← 返回 IE 清單', en: '← Back to IE list', vi: '← Quay lại danh sách IE' },
    'lc.q.go': { zh: '查詢', en: 'Search', vi: 'Tra cứu' },
    'lc.q.clear': { zh: '清除條件', en: 'Clear', vi: 'Xóa điều kiện' },
    'lc.q.hint': { zh: '三個條件任一可空,可併用;都是「包含」比對,不分大小寫。', en: 'Any of the three may be empty and they can be combined; each is a case-insensitive “contains” match.', vi: 'Có thể để trống bất kỳ điều kiện nào và kết hợp được; đều so khớp “có chứa”, không phân biệt hoa thường.' },
    'lc.count': { zh: '符合 {n} 筆 / 全部 {t} 筆', en: '{n} match / {t} in total', vi: 'Khớp {n} / tổng {t}' },
    'lc.loading': { zh: '載入中…', en: 'Loading…', vi: 'Đang tải…' },
    'lc.none': { zh: '沒有符合的資料。', en: 'No matching rows.', vi: 'Không có dữ liệu phù hợp.' },
    'lc.btn.import': { zh: '匯入 LC 成本表', en: 'Import LC cost table', vi: 'Nhập bảng chi phí LC' },
    'lc.btn.log': { zh: 'LC 匯入記錄', en: 'LC import history', vi: 'Lịch sử nhập LC' },
    'lc.imp.title': { zh: '匯入 LC 成本表', en: 'Import LC cost table', vi: 'Nhập bảng chi phí LC' },
    'lc.imp.intro1': { zh: '上傳的格式與流程與導入表同一套:Excel(.xlsx),欄名一字不差、順序不限、多出來的欄忽略。欄名列放第 1 列(品牌原檔第 1 列是分組標題時,第 2 列也認)。一列一個 Model + Article ID:', en: 'Same upload format and flow as the data sheet: Excel (.xlsx), exact column names, any order, extra columns ignored. Column names go in row 1 (row 2 is also accepted when row 1 of the brand file is a group title). One row per Model + Article ID:', vi: 'Định dạng và quy trình tải lên giống bảng dữ liệu: Excel (.xlsx), tên cột chính xác, thứ tự tùy ý, cột thừa bị bỏ qua. Tên cột ở hàng 1 (nếu hàng 1 của tệp hãng là tiêu đề nhóm thì hàng 2 cũng được chấp nhận). Mỗi hàng một Model + Article ID:' },
    'lc.imp.intro2': { zh: '比對後:表裡沒有的新增、值不同的更新;這次檔案沒有的列不刪、不清值。Model 空白或 Update Outsole Tooling = 00000 的列不匯入。上傳只會先看預覽,不會寫入;檔案本身不保存。', en: 'After comparing: rows not yet in the table are added and rows with different values are updated; rows missing from this file are neither deleted nor cleared. Rows with a blank Model or Update Outsole Tooling = 00000 are not imported. Uploading only shows a preview and writes nothing; the file itself is not kept.', vi: 'Sau khi so sánh: hàng chưa có thì thêm, hàng khác giá trị thì cập nhật; hàng không có trong tệp lần này không bị xóa, không bị xóa giá trị. Hàng có Model trống hoặc Update Outsole Tooling = 00000 không được nhập. Tải lên chỉ xem trước, chưa ghi; tệp không được lưu lại.' },
    'lc.imp.sum': { zh: '檔案 {f}(欄名在第 {h} 列):共 {t} 列;新增 {a} 列、更新 {u} 列({c} 格)、無變動 {s} 列;表裡有而這次沒提供 {np} 列(不刪、不清值)。', en: 'File {f} (column names in row {h}): {t} rows; {a} added, {u} updated ({c} cells), {s} unchanged; {np} rows in the table are not in this file (not deleted, not cleared).', vi: 'Tệp {f} (tên cột ở hàng {h}): {t} hàng; thêm {a}, cập nhật {u} ({c} ô), không đổi {s}; {np} hàng có trong bảng nhưng lần này không có (không xóa, không xóa giá trị).' },
    'lc.imp.excluded': { zh: '依規則沒匯入:Model 空白 {m} 列、Update Outsole Tooling = 00000 {z} 列。', en: 'Not imported by rule: {m} rows with a blank Model, {z} rows with Update Outsole Tooling = 00000.', vi: 'Không nhập theo quy tắc: {m} hàng Model trống, {z} hàng Update Outsole Tooling = 00000.' },
    'lc.imp.notinie': { zh: '其中 {n} 列的 Model + Article ID 系統裡還沒有:照樣存進 LC 表,IE 總表等 Model 建起來才接得上(不會建立新 Model)。', en: '{n} of them have a Model + Article ID not yet in the system: they are still stored in the LC table and will link to the IE list once the Model exists (no new Model is created).', vi: 'Trong đó {n} hàng có Model + Article ID chưa có trong hệ thống: vẫn lưu vào bảng LC, khi Model được tạo sẽ nối với danh sách IE (không tạo Model mới).' },
    'lc.imp.added.title': { zh: '會新增的列:', en: 'Rows to be added:', vi: 'Các hàng sẽ được thêm:' },
    'lc.imp.np.title': { zh: '本次未提供(表裡有、這次檔案沒有;不刪、不清值、不標作廢):', en: 'Not provided this time (in the table but not in this file; not deleted, not cleared, not voided):', vi: 'Lần này không cung cấp (có trong bảng nhưng không có trong tệp; không xóa, không xóa giá trị, không đánh dấu hủy):' },
    'lc.th.inie': { zh: 'IE 總表已有', en: 'In IE list', vi: 'Đã có trong IE' },
    'lc.yes': { zh: '是', en: 'Yes', vi: 'Có' },
    'lc.no': { zh: '還沒有', en: 'Not yet', vi: 'Chưa có' },
    'lc.imp.onlylog': { zh: '這次沒有任何列要新增或更新;確認的話只留一筆匯入記錄,資料一格都不動。', en: 'Nothing to add or update this time; confirming only keeps an import record and changes no data.', vi: 'Lần này không có hàng nào cần thêm hoặc cập nhật; xác nhận chỉ lưu một bản ghi nhập, không thay đổi dữ liệu.' },
    'lc.imp.commit': { zh: '確認匯入', en: 'Confirm import', vi: 'Xác nhận nhập' },
    'lc.imp.done': { zh: '匯入完成:新增 {a} 列、更新 {u} 列({c} 格)、無變動 {s} 列、本次未提供 {np} 列(沒動);匯入前備份:{b}。', en: 'Import finished: {a} added, {u} updated ({c} cells), {s} unchanged, {np} not provided (untouched); backup taken before import: {b}.', vi: 'Nhập xong: thêm {a}, cập nhật {u} ({c} ô), không đổi {s}, không cung cấp {np} (không động tới); sao lưu trước khi nhập: {b}.' },
    'lc.log.sum': { zh: '{at} · {who}({role}) · {file} · 新增 {a} 列、更新 {u} 列、改了 {c} 格、本次未提供 {np} 列({mode})', en: '{at} · {who} ({role}) · {file} · {a} added, {u} updated, {c} cells changed, {np} not provided ({mode})', vi: '{at} · {who} ({role}) · {file} · thêm {a}, cập nhật {u}, đổi {c} ô, không cung cấp {np} ({mode})' },
    'lc.why.noart': { zh: 'Article ID 是空的,這一列跳過', en: 'Article ID is empty; this row is skipped', vi: 'Article ID trống; bỏ qua hàng này' },
    'list.tag.mine': { zh: '分派給我', en: 'Assigned to me', vi: 'Giao cho tôi' },
    'list.tag.not':  { zh: '非我維護', en: 'Not mine', vi: 'Không phải của tôi' },
    'list.tag.unassigned': { zh: '未指派', en: 'Unassigned', vi: 'Chưa giao' },
    'list.noart':    { zh: '（尚未掛）', en: '(none attached)', vi: '(chưa gắn)' },
    // 往來 020 · 10_SPEC §5-2-F 固定區欄位篩選:篩選鈕 / 面板四件 / 「(空白)」/ 工具列「清除全部篩選」
    'flt.tip':       { zh: '篩選', en: 'Filter', vi: 'Lọc' },
    'flt.blank':     { zh: '(空白)', en: '(Blanks)', vi: '(Trống)' },
    'flt.all':       { zh: '全選', en: 'Select all', vi: 'Chọn tất cả' },
    'flt.clear':     { zh: '清除', en: 'Clear', vi: 'Bỏ chọn' },
    'flt.search':    { zh: '搜尋值…', en: 'Search values…', vi: 'Tìm giá trị…' },
    'flt.ok':        { zh: '確定', en: 'OK', vi: 'Đồng ý' },
    'flt.cancel':    { zh: '取消', en: 'Cancel', vi: 'Hủy' },
    'flt.clearall':  { zh: '清除全部篩選', en: 'Clear all filters', vi: 'Xóa tất cả bộ lọc' },
    'flt.nomatch':   { zh: '沒有符合篩選條件的列。', en: 'No rows match the filters.', vi: 'Không có dòng nào khớp bộ lọc.' },
    'list.nomodel':  { zh: '（這個鞋型還沒有 Model —— 右鍵 →「在此鞋型新增 Model」）',
                       en: '(This shoe type has no Model yet — right-click → “Add a Model to this shoe type”)',
                       vi: '(Kiểu giày này chưa có Model — bấm chuột phải → “Thêm Model cho kiểu giày này”)' },
    'list.empty':    { zh: '目前沒有資料。', en: 'No data yet. ', vi: 'Hiện chưa có dữ liệu. ' },
    'list.empty.mgr': { zh: '按「＋ 新增鞋型」開始。', en: 'Click “+ New shoe type” to start.',
                        vi: 'Bấm “+ Thêm kiểu giày” để bắt đầu.' },
    'list.empty.ed': { zh: '請等 manager 分派型體給你。',
                       en: 'Wait for your manager to assign models to you.',
                       vi: 'Hãy chờ quản lý giao Model cho bạn.' },
    'list.tip.readonly': { zh: '這個型體沒有分派給你，看得到但改不了',
                           en: 'This model is not assigned to you — visible but read-only',
                           vi: 'Model này không giao cho bạn — xem được nhưng không sửa được' },
    'list.tip.entry': { zh: '雙擊進入編輯（只有 Model 這一格可以）',
                        en: 'Double-click to edit (only this Model cell is the entry point)',
                        vi: 'Bấm đúp để sửa (chỉ ô Model này là lối vào)' },
    /* ★★C-936（規格 8-4-9）：被角色閘擋下來時畫面上那一句。
       ★裁十二題 第 6 題逐字【該擋的頁不得顯示 API 回的 JSON 原文，改成一句話】
       ⇒ ★這裡寫的是**給使用者看的一句話**，不放節次號、不放 role 代碼。 */
    'list.tip.noedit': { zh: '你這個角色不能編輯 IE 明細表',
                         en: 'Your role cannot edit the IE sheet',
                         vi: 'Vai trò của bạn không sửa được bảng IE' },
    'list.err.role':   { zh: '編輯是編輯員的事：你這個角色不能進 IE 編輯頁',
                         en: 'Editing belongs to the editor role — your role cannot open the IE editor',
                         vi: 'Việc sửa thuộc về nhân viên biên tập — vai trò của bạn không mở được trang sửa IE' },
    'list.err.entry': { zh: '只能從 Model 進入編輯：請雙擊 model 那一格（鞋名層／ART 層不開放改 MP）',
                        en: 'Editing starts from the Model only: double-click the model cell (the shoe and ART levels cannot change MP)',
                        vi: 'Chỉ vào sửa từ Model: hãy bấm đúp ô model (cấp kiểu giày / ART không sửa được MP)' },
    /* —— 右鍵選單 —— */
    'ctx.addart':   { zh: '新增 ART', en: 'Add ART', vi: 'Thêm ART' },
    'ctx.review':   { zh: '送審', en: 'Submit for review', vi: 'Gửi duyệt' },
    'ctx.newmodel': { zh: '在此鞋型新增 Model', en: 'Add a Model to this shoe type',
                      vi: 'Thêm Model cho kiểu giày này' },
    'ctx.assign':   { zh: '分派給編輯者', en: 'Assign to an editor', vi: 'Giao cho người nhập' },
    // 指派前置條件(Jim 2026-10-12 15:10):Model 或 ART 為空 ⇒ 入口顯示不可用並說明原因,不得靜默不可點
    'ctx.assign.no.model': { zh: '分派給編輯者(不可用:Model 為空)', en: 'Assign (unavailable: Model is empty)', vi: 'Giao (không dùng được: Model trống)' },
    'ctx.assign.no.art':   { zh: '分派給編輯者(不可用:沒有 ART)', en: 'Assign (unavailable: no ART)', vi: 'Giao (không dùng được: chưa có ART)' },
    'msg.assign.blocked.model': { zh: '不可指派:這一筆沒有 Model(Model 為空)。請先到 Model 管理補上 Model,再指派。', en: 'Cannot assign: this row has no Model (Model is empty). Add a Model in Model management first.', vi: 'Không thể giao: dòng này chưa có Model (Model trống). Hãy bổ sung Model trong phần Quản lý Model trước.' },
    'msg.assign.blocked.art':   { zh: '不可指派:這個 Model 底下沒有 ART(ART 為空)。請先新增 ART,再指派。', en: 'Cannot assign: this Model has no ART (ART is empty). Add an ART first.', vi: 'Không thể giao: Model này chưa có ART (ART trống). Hãy thêm ART trước.' },
    'ctx.transfer': { zh: '批次移轉 ART', en: 'Bulk-transfer ARTs', vi: 'Chuyển hàng loạt ART' },
    'ctx.manage':   { zh: 'Model 管理', en: 'Manage Model', vi: 'Quản lý Model' },
    'ctx.lock':     { zh: '鎖定（設為 trusted source）', en: 'Lock (make it the trusted source)',
                      vi: 'Khoá (đặt làm nguồn tin cậy)' },
    'ctx.unlock':   { zh: '解鎖', en: 'Unlock', vi: 'Mở khoá' },
    'ctx.delete':   { zh: '刪除 Model', en: 'Delete Model', vi: 'Xoá Model' },
    /* ★§五「權限不足」：入口**不顯示**（不是顯示後禁用）。唯讀帳號只剩這一行。 */
    /* ★10_SPEC 52-5(中樞第十五則):editor 對【沒派給他】的列按右鍵 ⇒ 逐字「此型體未分派給你」;
       「唯讀帳號沒有可改的動作」那一句只給 viewer / agent(兩句不得共用一個字串) */
    'ctx.notassigned': { zh: '此型體未分派給你', en: 'This model is not assigned to you', vi: 'Model này chưa được giao cho bạn' },
    'ctx.viewonly': { zh: '查看（唯讀帳號沒有可改的動作）',
                      en: 'View only (a read-only account has no actions)',
                      vi: 'Chỉ xem (tài khoản chỉ xem không có thao tác nào)' },

    /* —— 對話框（AtlasDialog 共用元件的按鈕字）—— */
    'dlg.ok':     { zh: '確認', en: 'OK',     vi: 'Xác nhận' },
    'dlg.cancel': { zh: '取消', en: 'Cancel', vi: 'Huỷ' },
    'dlg.leave':  { zh: '這一頁有還沒存的修改，確定要離開嗎？',
                    en: 'This page has unsaved changes. Leave anyway?',
                    vi: 'Trang này còn thay đổi chưa lưu. Vẫn rời đi chứ?' },
    'dlg.leave_t': { zh: '還沒存檔', en: 'Unsaved changes', vi: 'Chưa lưu' },
    /* ★★C-832（G-79 R-3 收尾 L-5）：審核頁【通過了，而帳沒記成】那一框的**標題**。
       ★內文已經從這張表來（`err.spec.snapshot`／`err.snapshot.failed`），
       標題再硬編一句中文的話，換成 en／vi 時會出現**半頁翻譯**的框。 */
    'dlg.approved_partial.t': { zh: '通過了，但有一件要處理',
                       en: 'Approved — but one thing needs attention',
                       vi: 'Đã duyệt — nhưng còn một việc cần xử lý' },

    /* ══ 列表頁的對話框（§六「對話框」）══════════════════════════════════════
       ★半頁翻譯比不翻更糟：使用者會以為「這裡沒翻＝這裡壞了」。∴ 連提示段落一起收。 */
    'dlg.newmodel.t':  { zh: '在鞋型「{shoe}」底下新增 Model', en: 'Add a Model under shoe type “{shoe}”',
                         vi: 'Thêm Model cho kiểu giày “{shoe}”' },
    'dlg.newmodel.l':  { zh: 'Model 唯一鍵', en: 'Model unique key', vi: 'Khoá duy nhất của Model' },
    'dlg.newmodel.p':  { zh: '自己命名（例如 OQR44）', en: 'Name it yourself (e.g. OQR44)',
                         vi: 'Tự đặt tên (ví dụ OQR44)' },
    'dlg.newmodel.h':  { zh: '系統不會幫你產生編號、不會猜、不會給預設值——你打什麼它就是什麼。唯一的硬規定：不可空白、不可跟已存在的 Model 重複。',
                         en: 'The system will not generate, guess, or default the number — it is exactly what you type. The only hard rules: not blank, and not a duplicate of an existing Model.',
                         vi: 'Hệ thống không tự sinh, không đoán, không đặt giá trị mặc định — bạn gõ gì thì là cái đó. Quy định cứng duy nhất: không được để trống và không được trùng với Model đã có.' },
    'dlg.create':      { zh: '建立', en: 'Create', vi: 'Tạo' },
    'msg.model.ok':    { zh: '已建 Model {k}（鞋型 {shoe}）', en: 'Model {k} created (shoe type {shoe})',
                         vi: 'Đã tạo Model {k} (kiểu giày {shoe})' },
    'msg.model.fail':  { zh: '建 Model 失敗：{e}', en: 'Failed to create Model: {e}',
                         vi: 'Tạo Model thất bại: {e}' },
    'msg.nomodel':     { zh: '沒有指定 Model，無法{act}', en: 'No Model selected — cannot {act}',
                         vi: 'Chưa chọn Model — không thể {act}' },
    'act.review':      { zh: '送審', en: 'submit for review', vi: 'gửi duyệt' },
    'act.lock':        { zh: '鎖定', en: 'lock', vi: 'khoá' },
    'act.unlock':      { zh: '解鎖', en: 'unlock', vi: 'mở khoá' },
    'act.assign':      { zh: '分派', en: 'assign', vi: 'giao việc' },
    'act.addart':      { zh: '新增 ART', en: 'add an ART', vi: 'thêm ART' },
    'dlg.review.t':    { zh: '送審', en: 'Submit for review', vi: 'Gửi duyệt' },
    'dlg.review.m':    { zh: '確定把這張 IE 表送審？\n送出後 manager 會在待審佇列看到。',
                         en: 'Submit this IE sheet for review?\nOnce sent, your manager will see it in the review queue.',
                         vi: 'Gửi bảng IE này đi duyệt?\nSau khi gửi, quản lý sẽ thấy nó trong hàng chờ duyệt.' },
    'msg.review.ok':   { zh: '已送審 —— manager 的待審佇列（/ie/reviews）已收到',
                         en: 'Submitted — it is now in the manager’s review queue (/ie/reviews)',
                         vi: 'Đã gửi duyệt — hàng chờ của quản lý (/ie/reviews) đã nhận' },
    'msg.review.fail': { zh: '送審失敗：{e}', en: 'Submit failed: {e}', vi: 'Gửi duyệt thất bại: {e}' },
    'dlg.lock.t':      { zh: '設為鎖定版', en: 'Make this the locked version', vi: 'Đặt làm bản khoá' },
    'dlg.lock.m':      { zh: '確定把這張 IE 表設為【鎖定版】？\n\n鎖定後編輯者改不動也刪不掉，下游編制表會從這一版取數。\n要再修改必須由主管解鎖。',
                         en: 'Make this IE sheet the **locked version**?\n\nOnce locked, editors can neither change nor delete it, and the downstream manning sheet reads from this version.\nA manager must unlock it before it can be changed again.',
                         vi: 'Đặt bảng IE này làm **bản khoá**?\n\nSau khi khoá, người nhập không sửa và không xoá được, còn bảng biên chế sẽ lấy số từ bản này.\nMuốn sửa lại thì quản lý phải mở khoá.' },
    'msg.lock.ok':     { zh: '已鎖定 —— 這一版成為 trusted source（{n} 個 header）',
                         en: 'Locked — this version is now the trusted source ({n} headers)',
                         vi: 'Đã khoá — bản này trở thành nguồn tin cậy ({n} header)' },
    'msg.lock.fail':   { zh: '鎖定失敗：{e}', en: 'Lock failed: {e}', vi: 'Khoá thất bại: {e}' },
    'dlg.unlock.t':    { zh: '解鎖', en: 'Unlock', vi: 'Mở khoá' },
    'dlg.unlock.m':    { zh: '確定解鎖？\n解鎖後編輯者可以再改，下游取數會跟著變。',
                         en: 'Unlock this?\nEditors will be able to change it again, and downstream figures will follow.',
                         vi: 'Mở khoá?\nNgười nhập sẽ sửa lại được, và số liệu phía sau sẽ thay đổi theo.' },
    'msg.unlock.ok':   { zh: '已解鎖 —— 編輯者可以再改了（{n} 個 header）',
                         en: 'Unlocked — editors can change it again ({n} headers)',
                         vi: 'Đã mở khoá — người nhập sửa lại được ({n} header)' },
    'msg.unlock.fail': { zh: '解鎖失敗：{e}', en: 'Unlock failed: {e}', vi: 'Mở khoá thất bại: {e}' },
    'msg.noeditor':    { zh: '目前沒有編輯者帳號可分派', en: 'There is no editor account to assign to',
                         vi: 'Hiện không có tài khoản người nhập nào để giao' },
    'dlg.assign.t':    { zh: '分派給編輯者', en: 'Assign to an editor', vi: 'Giao cho người nhập' },
    'dlg.assign.l':    { zh: '編輯者帳號', en: 'Editor account', vi: 'Tài khoản người nhập' },
    'dlg.assign.h':    { zh: '可分派的編輯者：\n{list}', en: 'Editors you can assign to:\n{list}',
                         vi: 'Những người nhập có thể giao:\n{list}' },
    'dlg.assign.ok':   { zh: '分派', en: 'Assign', vi: 'Giao' },
    'dlg.assign.bad':  { zh: '找不到編輯者「{v}」，請照上面的清單輸入',
                         en: 'No editor named “{v}” — pick one from the list above',
                         vi: 'Không tìm thấy người nhập “{v}” — hãy chọn theo danh sách ở trên' },
    'msg.assign.ok':   { zh: '已分派給 {who}（他的列表頁會標「分派給我」）',
                         en: 'Assigned to {who} (their list page will tag it “Assigned to me”)',
                         vi: 'Đã giao cho {who} (trang danh sách của họ sẽ hiện nhãn “Giao cho tôi”)' },
    'msg.assign.fail': { zh: '分派失敗：{e}', en: 'Assign failed: {e}', vi: 'Giao việc thất bại: {e}' },
    'dlg.addart.t':    { zh: '新增 ART', en: 'Add ART', vi: 'Thêm ART' },
    'dlg.addart.l':    { zh: 'ART 料號', en: 'ART number', vi: 'Mã ART' },
    'dlg.addart.p':    { zh: '照原料號填', en: 'Enter it exactly as the original', vi: 'Nhập đúng như mã gốc' },
    'dlg.addart.h':    { zh: '第一個掛上去的 ART 會決定這個 Model 的 IE 表內容;之後掛進來的只掛歸屬、內容不導入。請留意先掛哪一個。',
                         en: 'The first ART attached decides this Model’s IE sheet content; later ones only attach ownership and import nothing. Please choose the first one with care.',
                         vi: 'ART đầu tiên được gắn sẽ quyết định nội dung bảng IE của Model này; những ART sau chỉ gắn quyền sở hữu, không nhập nội dung. Hãy chọn cái đầu tiên một cách cẩn thận.' },
    'dlg.add':         { zh: '新增', en: 'Add', vi: 'Thêm' },
    'msg.addart.first': { zh: '已新增 ART {a}（第一個掛上的 ART —— 它的內容成為這個 Model 的 IE 表本體，導入 {n} 道）',
                          en: 'ART {a} added (the **first** ART — its content becomes this Model’s IE sheet; {n} operations imported)',
                          vi: 'Đã thêm ART {a} (ART **đầu tiên** — nội dung của nó trở thành bảng IE của Model này; đã nhập {n} công đoạn)' },
    'msg.addart.more': { zh: '已新增 ART {a}（第 2 個以後的 ART：只掛歸屬指標，IE 表本體維持第一個 ART 那份，一格不變）',
                         en: 'ART {a} added (from the 2nd ART on: ownership only — the IE sheet stays exactly as the first ART’s, unchanged)',
                         vi: 'Đã thêm ART {a} (từ ART thứ 2 trở đi: chỉ gắn quyền sở hữu — bảng IE giữ nguyên của ART đầu tiên, không đổi ô nào)' },
    'msg.addart.fail': { zh: '新增 ART 失敗：{e}', en: 'Failed to add ART: {e}', vi: 'Thêm ART thất bại: {e}' },
    'dlg.delmodel.t':  { zh: '刪除 Model', en: 'Delete Model', vi: 'Xoá Model' },
    'dlg.delmodel.m':  { zh: '確定刪除 Model「{k}」？\n底下若還有 ART 會被擋。',
                         en: 'Delete Model “{k}”?\nIt will be blocked if any ART is still attached.',
                         vi: 'Xoá Model “{k}”?\nSẽ bị chặn nếu vẫn còn ART gắn bên dưới.' },
    'dlg.delete':      { zh: '刪除', en: 'Delete', vi: 'Xoá' },
    'msg.del.ok':      { zh: '已刪除 Model {k}', en: 'Model {k} deleted', vi: 'Đã xoá Model {k}' },
    'msg.del.fail':    { zh: '刪除失敗：{e}', en: 'Delete failed: {e}', vi: 'Xoá thất bại: {e}' },
    'dlg.newshoe.t':   { zh: '新增鞋型', en: 'New shoe type', vi: 'Thêm kiểu giày' },
    'dlg.newshoe.l':   { zh: '鞋型名', en: 'Shoe type name', vi: 'Tên kiểu giày' },
    'dlg.newshoe.p':   { zh: '輸入鞋型名', en: 'Enter the shoe type name', vi: 'Nhập tên kiểu giày' },
    'dlg.newshoe.h':   { zh: '建了第一個 Model 之後這個鞋型才會真正存在。同名鞋型是允許的（一個鞋名底下可以有多個 Model），但同名時請用 Model 唯一鍵把它們分開。',
                         en: 'The shoe type only really exists once its first Model is created. Duplicate names are allowed (one shoe name can have several Models), but use the Model unique key to tell them apart.',
                         vi: 'Kiểu giày chỉ thực sự tồn tại sau khi tạo Model đầu tiên. Trùng tên là được phép (một tên giày có thể có nhiều Model), nhưng hãy dùng khoá duy nhất của Model để phân biệt.' },
    'msg.newshoe.dup': { zh: '已新增鞋型「{s}」——這個鞋名已經存在，同名是允許的，請用不同的 Model 唯一鍵把它們分開（建了第一個 Model 才會真正存在）',
                         en: 'Shoe type “{s}” added — this name already exists; duplicates are allowed, so tell them apart with different Model unique keys (it only really exists once the first Model is created)',
                         vi: 'Đã thêm kiểu giày “{s}” — tên này đã tồn tại; được phép trùng, hãy phân biệt bằng khoá duy nhất của Model khác nhau (chỉ thực sự tồn tại sau khi tạo Model đầu tiên)' },
    'msg.newshoe.ok':  { zh: '已新增鞋型「{s}」（建了第一個 Model 才會真正存在）',
                         en: 'Shoe type “{s}” added (it only really exists once the first Model is created)',
                         vi: 'Đã thêm kiểu giày “{s}” (chỉ thực sự tồn tại sau khi tạo Model đầu tiên)' }
  };

  /* ══ 分區名（§六「分區名」）══════════════════════════════════════════════
     ★分區名是**系統定義的枚舉**（`ie_zones_for()` 的清單），不是使用者輸入 → 屬涵蓋範圍。
     ★清單外的分區（真庫自己長出來的）→ 走 `dyn()` 降級：顯示原名並標示，**不吞掉**。 */
  var ZONE = {
    '裁斷機':   { en: 'Cutting Machine', vi: 'Máy chặt' },
    '裁斷手工': { en: 'Manual Cutting',  vi: 'Chặt thủ công' },
    'ATOM':     { en: 'ATOM',            vi: 'ATOM' },
    'EMMA':     { en: 'EMMA',            vi: 'EMMA' },
    'Laser':    { en: 'Laser',           vi: 'Laser' },
    'YINGHUI':  { en: 'YINGHUI',         vi: 'YINGHUI' },
    '移印':     { en: 'Pad Printing',    vi: 'In pad' },
    '轉印':     { en: 'Heat Transfer',   vi: 'In chuyển nhiệt' },
    '主流':     { en: 'Main Line',       vi: 'Chuyền chính' },
    '支流':     { en: 'Branch Line',     vi: 'Chuyền nhánh' },
    '折边':     { en: 'Edge Folding',    vi: 'Gấp mép' },
    '電腦針車': { en: 'Computer Stitching', vi: 'May vi tính' },
    '成型主區': { en: 'Assembly Main',   vi: 'Khu gò chính' },
    '成型UV':   { en: 'Assembly UV',     vi: 'Gò UV' },
    '打粗':     { en: 'Roughing',        vi: 'Mài nhám' },
    '貼底':     { en: 'Sole Attaching',  vi: 'Dán đế' },
    '照射':     { en: 'UV Irradiation',  vi: 'Chiếu UV' },
    '水洗':     { en: 'Washing',         vi: 'Rửa' }
  };

  /* ══ 實作 ════════════════════════════════════════════════════════════════ */
  var cur = null;
  var subs = [];

  function normalize(l) { return LANGS.indexOf(l) >= 0 ? l : null; }

  function lang() {
    if (cur) return cur;
    var v = null;
    try { v = window.localStorage.getItem(STORE_KEY); } catch (e) { v = null; }
    cur = normalize(v) || DEFAULT;
    return cur;
  }

  function setLang(l) {
    var n = normalize(l);
    if (!n) return lang();
    cur = n;
    // ★持久化（§六指定 `localStorage('ie_lang')`）。**寫不進去要看得見**：
    //   無痕模式/停用儲存時 localStorage 會丟例外，靜默吞掉 ＝ 重整後語言默默跳回中文，
    //   而使用者只會覺得「這個功能有時候會壞」。∴ 記在旗標上，由呼叫端決定怎麼講。
    try { window.localStorage.setItem(STORE_KEY, n); API.persisted = true; }
    catch (e) { API.persisted = false; }
    for (var i = 0; i < subs.length; i++) { try { subs[i](n); } catch (e) {} }
    try {
      window.dispatchEvent(new CustomEvent('atlas-lang-change', { detail: { lang: n } }));
    } catch (e) {}
    return n;
  }

  function fill(s, vars) {
    if (!vars) return s;
    return String(s).replace(/\{(\w+)\}/g, function (m, k) {
      return (vars[k] === undefined || vars[k] === null) ? m : String(vars[k]);
    });
  }

  // ★靜態字：三語齊備。查不到 key ＝ **缺陷**，回一個看得見的記號（fail-loud），
  //   **不靜默退回中文** —— 退回中文會讓「忘了翻」與「本來就是中文」長得一樣。
  function t(k, vars) {
    var e = T[k];
    if (!e) return '⟪' + k + '⟫';
    // ★欄名(col.*)的越文只有一個來源:上面的 COL_VI(鍵 = 該欄的中文名)。查得到就用它,蓋過各鍵舊的 vi 字。
    if (k.indexOf('col.') === 0 && lang() === 'vi' && e.zh !== undefined) {
      var cv = colVi(e.zh);
      if (cv !== null) return fill(cv, vars);
    }
    var v = e[lang()];
    if (v === undefined || v === null || v === '') return '⟪' + k + '⟫';
    return fill(v, vars);
  }

  // ★動態字（資料庫來的名稱：工序名／機種名／清單外分區名）。
  //   規則（§六末行）：**無該語言的值 → 顯示 zh 並標示，不空白**。
  function dyn(m) {
    m = m || {};
    var zh = (m.zh === undefined || m.zh === null) ? '' : String(m.zh);
    var l = lang();
    var v = (m[l] === undefined || m[l] === null) ? '' : String(m[l]).trim();
    if (l === 'zh') return { text: zh, fb: false, lang: 'zh' };
    if (v !== '') return { text: v, fb: false, lang: l };
    return { text: zh, fb: true, lang: 'zh' };      // 降級：顯示中文本文
  }

  var MARK = '(zh)';                 // ★降級標示：淡色括號（§六「並標示」）
  function dynText(m) { var d = dyn(m); return d.fb ? (d.text + ' ' + MARK) : d.text; }
  function dynHtml(m, escFn) {
    var d = dyn(m);
    var e = escFn || function (s) { return s; };
    return d.fb ? (e(d.text) + '<span class="i18n-fb">' + MARK + '</span>') : e(d.text);
  }

  function zone(z) {
    var raw = (z === undefined || z === null) ? '' : String(z);
    var e = ZONE[raw];
    // ★清單裡沒有的分區＝真庫自己長出來的 → 當動態字降級（顯示原名 + 標示），
    //   **不得吞掉也不得回空**（D-1 fail-loud 同一精神：缺口要看得見）。
    return dyn(e ? { zh: raw, en: e.en, vi: e.vi } : { zh: raw });
  }
  function zoneText(z) { var d = zone(z); return d.fb ? (d.text + ' ' + MARK) : d.text; }
  function zoneHtml(z, escFn) {
    var d = zone(z);
    var e = escFn || function (s) { return s; };
    return d.fb ? (e(d.text) + '<span class="i18n-fb">' + MARK + '</span>') : e(d.text);
  }

  function onChange(fn) { if (typeof fn === 'function') subs.push(fn); }

  // 語言切換器（三顆鈕，樣式沿用頁面既有的 .eolr-sw 開關，不另發明一套）
  function switcherHtml() {
    var l = lang();
    var h = '<span class="muted" data-i18n-lang-label>' + t('lang.label') + '</span>' +
            '<span class="eolr-sw" id="langsw">';
    for (var i = 0; i < LANGS.length; i++) {
      var k = LANGS[i];
      h += '<button type="button" id="lang-' + k + '" data-lang="' + k + '"' +
           (k === l ? ' class="on"' : '') +
           ' onclick="AtlasI18n.setLang(\'' + k + '\')">' + NAMES[k] + '</button>';
    }
    return h + '</span>';
  }
  function syncSwitcher() {
    var sw = document.getElementById('langsw');
    if (!sw) return;
    var l = lang();
    var bs = sw.querySelectorAll('button[data-lang]');
    for (var i = 0; i < bs.length; i++) {
      bs[i].className = (bs[i].getAttribute('data-lang') === l) ? 'on' : '';
    }
    var lb = document.querySelector('[data-i18n-lang-label]');
    if (lb) lb.textContent = t('lang.label');
  }

  var API = {
    LANGS: LANGS, NAMES: NAMES, STORE_KEY: STORE_KEY, MARK: MARK,
    _broken: false, persisted: true,
    lang: lang, setLang: setLang, t: t,
    dyn: dyn, dynText: dynText, dynHtml: dynHtml,
    zone: zone, zoneText: zoneText, zoneHtml: zoneHtml,
    onChange: onChange, switcherHtml: switcherHtml, syncSwitcher: syncSwitcher,
    // 供測試與稽核用：語言表的規模（移除語言表 → 這個數會掉，紅向①靠它機械判定）
    _keys: function () { return Object.keys(T); },
    _zones: function () { return Object.keys(ZONE); }
  };
  onChange(syncSwitcher);
  window.AtlasI18n = API;

  // ★降級標示的樣式（淡色括號）跟著元件走，版面不必各自定義一次（D-42）
  try {
    // ★B-1(中樞 2026-10-13 10:15):資料庫存的送審/審核時間是 UTC(`datetime('now')`),畫面直接顯示會與本地差幾小時
    //   (實測差 7 小時)。顯示時一律轉成瀏覽器本地時間;解析不了的原樣回傳,不丟字。
    window.atlasLocalTime = function (s) {
      if (!s) return s;
      var m = String(s).match(/^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2}):(\d{2})/);
      if (!m) return s;
      var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]));
      if (isNaN(d.getTime())) return s;
      var p = function (n) { return (n < 10 ? '0' : '') + n; };
      return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' + p(d.getSeconds());
    };
    var st = document.createElement('style');
    st.textContent = '.i18n-fb{color:#a9b3c6;font-size:.85em;margin-left:2px;font-weight:400}';
    (document.head || document.documentElement).appendChild(st);
  } catch (e) {}
})();
