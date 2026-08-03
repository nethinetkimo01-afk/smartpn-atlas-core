# FEATURE_INVENTORY — 系統現有功能全表（機械枚舉，**產生式**）

> ★**本檔由 `flask_backend/tests/gen_feature_inventory.py` 產生，禁手改**
> （手維的清單必然先腐爛，而讀的人不知道它爛了 — D-42／R25）。
> 要更新：重跑產生器。要改內容：改產生器。

> ★**F-032 鐵律**：判斷某功能存不存在，**一律先查本檔**；
> 禁止靠「沒印象」推論為「系統沒有」——那會導致重造已存在的功能、
> 並破壞 Jim 已驗過的成果。


產生時間：2026-08-03 09:15　來源：`flask_backend/app.py`（2888 行）


**統計**：頁面路由 **26** 條／API 路由 **171** 條／HTML 檔 **23** 個／僅全域登入守門 **107** 條


---

## 一、頁面路由（使用者直接開的網址）

| 路徑 | methods | 權限守門 | 函式 | 說明 |
|---|---|---|---|---|
| `/` | GET | 需登入（session） | `index():339` | ★C-007c 修：根路徑原本**直接送 DS-03 且無登入守門**—— |
| `/admin` | GET | 僅全域登入守門 | `admin_page():1246` |  |
| `/admin/equipment-types` | GET | manager+（admin/manager） | `equipment_types_page():802` |  |
| `/admin/recalc-cutting` | GET | admin only | `recalc_cutting_page():841` |  |
| `/admin/users` | GET | manager+（admin/manager） | `admin_users_page():1940` |  |
| `/allocation` | GET | 僅全域登入守門 | `allocation_page():402` |  |
| `/app` | GET | 需登入（session） | `app_shell():367` |  |
| `/backup-admin` | GET | 僅全域登入守門 | `backup_admin_page():1515` |  |
| `/bianche` | GET | 僅全域登入守門 | `bianche_page():1632` |  |
| `/download/<path:filename>` | GET | 僅全域登入守門 | `download_test_output():2033` |  |
| `/ds03` | GET | 需登入（session） | `ds03_page():356` | DS-03 OB 表（原本掛在根路徑上的那一頁，功能零觸碰，只是換了門牌）。 |
| `/ds04` | GET | 僅全域登入守門 | `ds04_page():1502` |  |
| `/eolr-settings` | GET | 僅全域登入守門 | `eolr_settings_page():1506` |  |
| `/ie` | GET | 僅全域登入守門 | `ie_interface():377` |  |
| `/ie-edit` | GET | 需登入（session） | `page_ie_edit():2552` | 畫面 B：IE 表編輯（只能從列表雙擊某個 Model 進來）。 |
| `/ie-list` | GET | 需登入（session） | `page_ie_list():2544` | 畫面 A：IE 鞋型列表（查詢頁）。 |
| `/ie/<int:header_id>` | GET | 僅全域登入守門 | `ie_detail():381` |  |
| `/ie/<int:header_id>/detail` | GET | 僅全域登入守門 | `ie_cell_detail():385` |  |
| `/ie/<int:header_id>/sum` | GET | 僅全域登入守門 | `ie_sum_page():884` |  |
| `/ie/cutting` | GET | 僅全域登入守門 | `ie_cutting_page():398` |  |
| `/ie/matrix` | GET | 僅全域登入守門 | `ie_matrix_page():394` |  |
| `/ie/reviews` | GET | 僅全域登入守門 | `ie_reviews_page():389` |  |
| `/login` | GET | 僅全域登入守門 | `login_page():2349` |  |
| `/models` | GET | 僅全域登入守門 | `models_page():2430` | 三層 CRUD（鞋名/Model/ART）維護畫面（SPEC_bianche_IE §1.4；中樞 2026-07-29 |
| `/selfcheck` | GET | 僅全域登入守門 | `selfcheck_page():2874` |  |
| `/version_banner.js` | GET | 僅全域登入守門 | `version_banner_js():323` |  |

## 二、僅靠全域登入守門的路由（＝沒有額外角色限制；F-015② 檢查點）

> ★這些**不是無守門**：全站有全域 @app.before_request _require_login
> （app.py:284），未登入時 API 回 401、頁面回登入頁（實測證實）。
> 本節列的是「登入後任何角色都能打」的路由——要看的是**該不該**
> 對角色再設限，而不是它有沒有守門。

| 路徑 | methods | 函式 | 說明 |
|---|---|---|---|
| `/admin` | GET | `admin_page():1246` |  |
| `/allocation` | GET | `allocation_page():402` |  |
| `/api/allocation/check` | POST | `alloc_check():998` |  |
| `/api/allocation/csa_mp` | GET | `alloc_csa_mp():1016` |  |
| `/api/allocation/demand` | GET | `allocation_demand():2074` | 勾選表需求人數／移出人數（月度參數缺 → fail-loud 指名）。 |
| `/api/allocation/export` | GET | `alloc_export():1133` |  |
| `/api/allocation/export_ref` | GET | `alloc_export_ref():1039` | Download reference xlsx — format differs per unit type. |
| `/api/allocation/fix_defaults` | POST | `alloc_fix_defaults():2337` | Admin: set all non-裁斷機 items to is_checked=1 for a month. |
| `/api/allocation/items` | GET | `alloc_items():985` |  |
| `/api/allocation/leans` | GET | `alloc_leans():972` |  |
| `/api/allocation/lock` | GET | `alloc_lock_get():2321` |  |
| `/api/allocation/lock` | POST | `alloc_lock_post():2325` |  |
| `/api/allocation/login` | POST | `alloc_login():949` |  |
| `/api/allocation/logout` | POST | `alloc_logout():958` |  |
| `/api/allocation/me` | GET | `alloc_me():963` |  |
| `/api/allocation/parts` | GET | `alloc_parts():1024` |  |
| `/api/allocation/prefill` | POST | `alloc_prefill():976` |  |
| `/api/allocation/units` | GET | `alloc_units():968` |  |
| `/api/arts` | GET | `api_arts_list():2425` | 所有 ART（供三層 CRUD UI 掛 ART 選單）。?unassigned=1 只回未掛 Model 的。 |
| `/api/bianche` | GET | `get_bianche():1870` |  |
| `/api/bianche/csa` | GET | `bianche_csa():2044` |  |
| `/api/bianche/dept/<dept>` | GET | `bianche_dept():2154` |  |
| `/api/bianche/export` | GET | `bianche_export_xlsx():2181` |  |
| `/api/bianche/import_manual` | POST | `bianche_import_manual():2270` | Import xlsx: only read 協理給/編制/本月編制 columns. |
| `/api/bianche/lean_hc` | GET | `bianche_lean_hc_get():2168` |  |
| `/api/bianzhi/can_edit` | GET | `bianzhi_can_edit():656` |  |
| `/api/bianzhi/detail` | GET | `bianzhi_detail():1648` |  |
| `/api/bianzhi/flow_state` | GET | `bianzhi_flow_state():1638` |  |
| `/api/bianzhi/summary` | GET | `bianzhi_summary():1643` |  |
| `/api/ds01/list` | GET | `list_ds01():1310` |  |
| `/api/ds01/upload` | POST | `upload_ds01():1279` |  |
| `/api/ds02/epph` | GET | `get_epph():1237` |  |
| `/api/ds02/list` | GET | `list_ds02():1304` |  |
| `/api/ds02/upload` | POST | `upload_ds02():1254` |  |
| `/api/ds03/list` | GET | `list_ob():1194` |  |
| `/api/ds03/load` | GET | `load_ob():1185` |  |
| `/api/ds04/analyze` | GET | `ds04_analyze():1318` |  |
| `/api/ds04/export` | GET | `ds04_export():1903` |  |
| `/api/ds04/filters` | GET | `ds04_filters():1899` |  |
| `/api/ds04/lock` | GET | `get_ds04_lock():1835` |  |
| `/api/ds04/orders` | GET | `ds04_orders():1888` |  |
| `/api/ds04/version/current` | GET | `ds04_version_current():2085` | 現用版 + **月度參數缺項清單**（fail-loud 的資料來源：缺什麼要指名）。 |
| `/api/ds04/versions` | GET | `ds04_versions():2080` | 版本清單（供版本選單）。登入由全域 before_request 守門。 |
| `/api/ds05/analyze` | GET | `ds05_analyze():1336` |  |
| `/api/eolr-settings` | GET | `get_eolr_settings():1853` |  |
| `/api/equipment_types` | GET | `equipment_types_api():790` |  |
| `/api/gongcai/analyze` | GET | `gongcai_analyze():1349` |  |
| `/api/health` | GET | `health():2778` |  |
| `/api/ie/<int:header_id>/assignments` | GET | `ie_get_assignments():2658` |  |
| `/api/ie/<int:header_id>/can_edit` | GET | `ie_can_edit():651` |  |
| `/api/ie/<int:header_id>/groups` | GET | `ie_get_groups():784` |  |
| `/api/ie/<int:header_id>/process` | GET | `ie_process_by_header():636` |  |
| `/api/ie/<int:header_id>/sheet` | GET | `ie_sheet_grid():459` |  |
| `/api/ie/<int:header_id>/sheets` | GET | `ie_sheet_names():454` |  |
| `/api/ie/<int:header_id>/sum` | GET | `ie_sum_api():878` |  |
| `/api/ie/cell/<int:header_id>` | GET | `ie_cell_data():642` |  |
| `/api/ie/cell/add_row` | POST | `ie_cell_add_row():700` |  |
| `/api/ie/cell/delete_group` | POST | `ie_cell_delete_group():776` |  |
| `/api/ie/cell/delete_row` | POST | `ie_cell_delete_row():725` |  |
| `/api/ie/cell/insert_row` | POST | `ie_cell_insert_row():735` |  |
| `/api/ie/cell/save` | POST | `ie_cell_save():672` |  |
| `/api/ie/cell/save_group` | POST | `ie_cell_save_group():757` |  |
| `/api/ie/cell/update_group` | POST | `ie_cell_update_group():768` |  |
| `/api/ie/cutting` | GET | `ie_cutting_api():626` |  |
| `/api/ie/cutting/arts` | GET | `ie_cutting_arts_api():632` |  |
| `/api/ie/detail/<int:header_id>` | GET | `ie_detail_api():449` |  |
| `/api/ie/export/<int:header_id>` | GET | `ie_export():501` |  |
| `/api/ie/import/apply` | POST | `ie_import_apply():913` |  |
| `/api/ie/import/search` | GET | `ie_import_search():894` |  |
| `/api/ie/import/zones` | GET | `ie_import_zones():904` |  |
| `/api/ie/list` | GET | `ie_list():408` |  |
| `/api/ie/matrix` | GET | `ie_matrix_api():888` |  |
| `/api/ie/review/submit` | POST | `ie_review_submit():2678` |  |
| `/api/ie/review/withdraw` | POST | `ie_review_withdraw():2689` |  |
| `/api/ie/stages/<int:header_id>` | GET/POST | `ie_stages():662` |  |
| `/api/ie_model_list` | GET | `api_ie_model_list():2560` | 畫面 A 的資料：一個 Model 一塊，每個 EOLR 一列，MP 全部算出來的。 |
| `/api/ie_zones` | GET | `api_ie_zones():2566` | 該段有哪些分區：裁斷用指定清單，其餘段從真庫讀（不硬編）。 |
| `/api/login` | POST | `api_login():2353` |  |
| `/api/logout` | POST | `api_logout():2371` |  |
| `/api/lookup/all` | GET | `get_lookup():1222` |  |
| `/api/machine_types` | GET | `machine_types_api():795` |  |
| `/api/me` | GET | `api_me():2376` |  |
| `/api/me/units` | GET | `api_me_units():2008` |  |
| `/api/model/<int:model_id>/arts` | GET | `api_model_arts():2606` |  |
| `/api/model/<int:model_id>/ie` | GET | `api_model_ie_sheet():2483` | 畫面 B 的一個段頁籤：分區 → 道，每道帶 IE 秒與**算出來的** MP。 |
| `/api/model/<int:model_id>/mp_derived` | GET | `api_model_mp_derived():2538` | 該 Model 該 EOLR 的四段 MP（**衍生**，唯讀；沒有對應的 PUT）。 |
| `/api/models` | GET | `api_models_list():2421` |  |
| `/api/month_params` | GET | `month_params_get():2059` | 當月工作天／日工時 + 缺項清單（fail-loud 來源）。登入由全域守門。 |
| `/api/shoe_names` | GET | `api_shoe_names():2586` |  |
| `/api/stats` | GET | `get_stats():1250` |  |
| `/api/system/selfcheck` | GET | `system_selfcheck():2860` |  |
| `/backup-admin` | GET | `backup_admin_page():1515` |  |
| `/bianche` | GET | `bianche_page():1632` |  |
| `/download/<path:filename>` | GET | `download_test_output():2033` |  |
| `/ds04` | GET | `ds04_page():1502` |  |
| `/eolr-settings` | GET | `eolr_settings_page():1506` |  |
| `/ie` | GET | `ie_interface():377` |  |
| `/ie/<int:header_id>` | GET | `ie_detail():381` |  |
| `/ie/<int:header_id>/detail` | GET | `ie_cell_detail():385` |  |
| `/ie/<int:header_id>/sum` | GET | `ie_sum_page():884` |  |
| `/ie/cutting` | GET | `ie_cutting_page():398` |  |
| `/ie/matrix` | GET | `ie_matrix_page():394` |  |
| `/ie/reviews` | GET | `ie_reviews_page():389` |  |
| `/login` | GET | `login_page():2349` |  |
| `/models` | GET | `models_page():2430` | 三層 CRUD（鞋名/Model/ART）維護畫面（SPEC_bianche_IE §1.4；中樞 2026-07-29 |
| `/selfcheck` | GET | `selfcheck_page():2874` |  |
| `/version_banner.js` | GET | `version_banner_js():323` |  |

★逐條確認是否**應該**對角色再設限；唯讀類端點通常不需要。真正免登入的只有 `_OPEN_PATHS`：/login、/api/login、/api/allocation/login、/api/health（D-05）、/version_banner.js。

## 三、API 路由

| 路徑 | methods | 權限守門 | 函式 |
|---|---|---|---|
| `/api/allocation/check` | POST | 僅全域登入守門 | `alloc_check():998` |
| `/api/allocation/csa_mp` | GET | 僅全域登入守門 | `alloc_csa_mp():1016` |
| `/api/allocation/demand` | GET | 僅全域登入守門 | `allocation_demand():2074` |
| `/api/allocation/export` | GET | 僅全域登入守門 | `alloc_export():1133` |
| `/api/allocation/export_ref` | GET | 僅全域登入守門 | `alloc_export_ref():1039` |
| `/api/allocation/fix_defaults` | POST | 僅全域登入守門 | `alloc_fix_defaults():2337` |
| `/api/allocation/items` | GET | 僅全域登入守門 | `alloc_items():985` |
| `/api/allocation/leans` | GET | 僅全域登入守門 | `alloc_leans():972` |
| `/api/allocation/lock` | GET | 僅全域登入守門 | `alloc_lock_get():2321` |
| `/api/allocation/lock` | POST | 僅全域登入守門 | `alloc_lock_post():2325` |
| `/api/allocation/login` | POST | 僅全域登入守門 | `alloc_login():949` |
| `/api/allocation/logout` | POST | 僅全域登入守門 | `alloc_logout():958` |
| `/api/allocation/me` | GET | 僅全域登入守門 | `alloc_me():963` |
| `/api/allocation/parts` | GET | 僅全域登入守門 | `alloc_parts():1024` |
| `/api/allocation/prefill` | POST | 僅全域登入守門 | `alloc_prefill():976` |
| `/api/allocation/units` | GET | 僅全域登入守門 | `alloc_units():968` |
| `/api/arts` | GET | 僅全域登入守門 | `api_arts_list():2425` |
| `/api/backup/list` | GET | admin only | `backup_list_api():1569` |
| `/api/backup/peek` | GET | admin only | `backup_peek_api():1607` |
| `/api/backup/restore` | POST | admin only | `backup_restore_api():1588` |
| `/api/backup/run` | POST | admin only | `backup_run_api():1577` |
| `/api/backup/settings` | GET | admin only | `backup_settings_get_api():1528` |
| `/api/backup/settings` | POST | admin only | `backup_settings_post_api():1536` |
| `/api/backup/status` | GET | admin only | `backup_status_api():1520` |
| `/api/bianche` | GET | 僅全域登入守門 | `get_bianche():1870` |
| `/api/bianche/csa` | GET | 僅全域登入守門 | `bianche_csa():2044` |
| `/api/bianche/dept/<dept>` | GET | 僅全域登入守門 | `bianche_dept():2154` |
| `/api/bianche/dept_hc` | POST | manager+（admin/manager） | `bianche_dept_hc():2158` |
| `/api/bianche/export` | GET | 僅全域登入守門 | `bianche_export_xlsx():2181` |
| `/api/bianche/import_manual` | POST | 僅全域登入守門 | `bianche_import_manual():2270` |
| `/api/bianche/lean_hc` | GET | 僅全域登入守門 | `bianche_lean_hc_get():2168` |
| `/api/bianche/lean_hc` | POST | manager+（admin/manager） | `bianche_lean_hc_post():2172` |
| `/api/bianche/manual` | POST | manager+（admin/manager） | `set_bianche_manual():1877` |
| `/api/bianche/model_manual` | POST | manager+（admin/manager） | `bianche_model_manual():2048` |
| `/api/bianzhi/can_edit` | GET | 僅全域登入守門 | `bianzhi_can_edit():656` |
| `/api/bianzhi/detail` | GET | 僅全域登入守門 | `bianzhi_detail():1648` |
| `/api/bianzhi/flow_state` | GET | 僅全域登入守門 | `bianzhi_flow_state():1638` |
| `/api/bianzhi/group_manual` | POST | manager+（admin/manager） | `bianzhi_group_manual():2137` |
| `/api/bianzhi/lean_bianzhi` | POST | manager+（admin/manager） | `bianzhi_lean_bianzhi():1653` |
| `/api/bianzhi/monthly_manual` | POST | manager+（admin/manager） | `bianzhi_monthly_manual_post():1671` |
| `/api/bianzhi/summary` | GET | 僅全域登入守門 | `bianzhi_summary():1643` |
| `/api/bianzhi/unit_manual` | POST | manager+（admin/manager） | `bianzhi_unit_manual():1662` |
| `/api/ds01/list` | GET | 僅全域登入守門 | `list_ds01():1310` |
| `/api/ds01/upload` | POST | 僅全域登入守門 | `upload_ds01():1279` |
| `/api/ds02/epph` | GET | 僅全域登入守門 | `get_epph():1237` |
| `/api/ds02/list` | GET | 僅全域登入守門 | `list_ds02():1304` |
| `/api/ds02/upload` | POST | 僅全域登入守門 | `upload_ds02():1254` |
| `/api/ds03/add_art` | POST | 編輯者+（admin/manager/data_entry） | `add_art():1209` |
| `/api/ds03/delete` | DELETE | 編輯者+（admin/manager/data_entry） | `delete_ob():1198` |
| `/api/ds03/list` | GET | 僅全域登入守門 | `list_ob():1194` |
| `/api/ds03/load` | GET | 僅全域登入守門 | `load_ob():1185` |
| `/api/ds03/save` | POST | 編輯者+（admin/manager/data_entry） | `save_ob():1176` |
| `/api/ds04/analyze` | GET | 僅全域登入守門 | `ds04_analyze():1318` |
| `/api/ds04/export` | GET | 僅全域登入守門 | `ds04_export():1903` |
| `/api/ds04/filters` | GET | 僅全域登入守門 | `ds04_filters():1899` |
| `/api/ds04/import` | POST | manager+（admin/manager） | `ds04_import_file():1728` |
| `/api/ds04/lock` | GET | 僅全域登入守門 | `get_ds04_lock():1835` |
| `/api/ds04/lock` | POST | manager+（admin/manager） | `lock_ds04():1840` |
| `/api/ds04/order` | POST | manager+（admin/manager） | `ds04_add_order():1808` |
| `/api/ds04/order/<int:order_id>` | PUT | manager+（admin/manager） | `ds04_update_order():1817` |
| `/api/ds04/order/<int:order_id>` | DELETE | manager+（admin/manager） | `ds04_delete_order():1826` |
| `/api/ds04/orders` | GET | 僅全域登入守門 | `ds04_orders():1888` |
| `/api/ds04/version/create` | POST | manager+（admin/manager） | `ds04_version_create():2090` |
| `/api/ds04/version/current` | GET | 僅全域登入守門 | `ds04_version_current():2085` |
| `/api/ds04/version/delete` | POST | manager+（admin/manager） | `ds04_version_delete():2128` |
| `/api/ds04/version/params` | POST | manager+（admin/manager） | `ds04_version_params():2107` |
| `/api/ds04/version/rename` | POST | manager+（admin/manager） | `ds04_version_rename():2118` |
| `/api/ds04/version/set_current` | POST | manager+（admin/manager） | `ds04_version_set_current():2099` |
| `/api/ds04/versions` | GET | 僅全域登入守門 | `ds04_versions():2080` |
| `/api/ds05/analyze` | GET | 僅全域登入守門 | `ds05_analyze():1336` |
| `/api/eolr-settings` | GET | 僅全域登入守門 | `get_eolr_settings():1853` |
| `/api/eolr-settings` | POST | manager+（admin/manager） | `set_eolr_setting():1858` |
| `/api/equipment_types` | GET | 僅全域登入守門 | `equipment_types_api():790` |
| `/api/equipment_types` | POST | manager+（admin/manager） | `equipment_types_add():814` |
| `/api/equipment_types/<int:tid>` | PUT | manager+（admin/manager） | `equipment_types_update():821` |
| `/api/equipment_types/<int:tid>` | DELETE | manager+（admin/manager） | `equipment_types_delete():831` |
| `/api/equipment_types/admin` | GET | manager+（admin/manager） | `equipment_types_admin_list():808` |
| `/api/gongcai/analyze` | GET | 僅全域登入守門 | `gongcai_analyze():1349` |
| `/api/health` | GET | 僅全域登入守門 | `health():2778` |
| `/api/ie/<int:header_id>/assign` | POST | manager+（admin/manager） | `ie_assign():2662` |
| `/api/ie/<int:header_id>/assignments` | GET | 僅全域登入守門 | `ie_get_assignments():2658` |
| `/api/ie/<int:header_id>/can_edit` | GET | 僅全域登入守門 | `ie_can_edit():651` |
| `/api/ie/<int:header_id>/delete` | POST | manager+（admin/manager） | `ie_delete_header():481` |
| `/api/ie/<int:header_id>/groups` | GET | 僅全域登入守門 | `ie_get_groups():784` |
| `/api/ie/<int:header_id>/process` | GET | 僅全域登入守門 | `ie_process_by_header():636` |
| `/api/ie/<int:header_id>/sheet` | GET | 僅全域登入守門 | `ie_sheet_grid():459` |
| `/api/ie/<int:header_id>/sheets` | GET | 僅全域登入守門 | `ie_sheet_names():454` |
| `/api/ie/<int:header_id>/sum` | GET | 僅全域登入守門 | `ie_sum_api():878` |
| `/api/ie/<int:header_id>/unassign` | POST | manager+（admin/manager） | `ie_unassign():2669` |
| `/api/ie/<int:header_id>/update_eolr` | POST | manager+（admin/manager） | `ie_update_eolr():2385` |
| `/api/ie/<int:header_id>/update_meta` | POST | manager+（admin/manager） | `ie_update_meta():2399` |
| `/api/ie/<int:header_id>/update_season` | POST | manager+（admin/manager） | `ie_update_season():2392` |
| `/api/ie/add_art` | POST | 編輯者+（admin/manager/data_entry） | `ie_add_art():2410` |
| `/api/ie/assignments_by_user` | GET | manager+（admin/manager） | `ie_assignments_by_user():425` |
| `/api/ie/cell/<int:header_id>` | GET | 僅全域登入守門 | `ie_cell_data():642` |
| `/api/ie/cell/add_row` | POST | 僅全域登入守門 | `ie_cell_add_row():700` |
| `/api/ie/cell/approve` | POST | manager+（admin/manager） | `ie_cell_approve():691` |
| `/api/ie/cell/delete_group` | POST | 僅全域登入守門 | `ie_cell_delete_group():776` |
| `/api/ie/cell/delete_row` | POST | 僅全域登入守門 | `ie_cell_delete_row():725` |
| `/api/ie/cell/insert_row` | POST | 僅全域登入守門 | `ie_cell_insert_row():735` |
| `/api/ie/cell/save` | POST | 僅全域登入守門 | `ie_cell_save():672` |
| `/api/ie/cell/save_group` | POST | 僅全域登入守門 | `ie_cell_save_group():757` |
| `/api/ie/cell/update_group` | POST | 僅全域登入守門 | `ie_cell_update_group():768` |
| `/api/ie/create_record` | POST | manager+（admin/manager） | `ie_create_record():487` |
| `/api/ie/cutting` | GET | 僅全域登入守門 | `ie_cutting_api():626` |
| `/api/ie/cutting/arts` | GET | 僅全域登入守門 | `ie_cutting_arts_api():632` |
| `/api/ie/detail/<int:header_id>` | GET | 僅全域登入守門 | `ie_detail_api():449` |
| `/api/ie/export/<int:header_id>` | GET | 僅全域登入守門 | `ie_export():501` |
| `/api/ie/export/capacity` | GET | manager+（admin/manager） | `ie_export_capacity():603` |
| `/api/ie/import/apply` | POST | 僅全域登入守門 | `ie_import_apply():913` |
| `/api/ie/import/search` | GET | 僅全域登入守門 | `ie_import_search():894` |
| `/api/ie/import/zones` | GET | 僅全域登入守門 | `ie_import_zones():904` |
| `/api/ie/list` | GET | 僅全域登入守門 | `ie_list():408` |
| `/api/ie/list_all` | GET | manager+（admin/manager） | `ie_list_all():418` |
| `/api/ie/matrix` | GET | 僅全域登入守門 | `ie_matrix_api():888` |
| `/api/ie/remove_art` | POST | manager+（admin/manager） | `ie_remove_art():466` |
| `/api/ie/review/<int:review_id>/approve` | POST | manager+（admin/manager） | `ie_review_approve():2730` |
| `/api/ie/review/<int:review_id>/reject` | POST | manager+（admin/manager） | `ie_review_reject():2737` |
| `/api/ie/review/history` | GET | manager+（admin/manager） | `ie_review_history():2723` |
| `/api/ie/review/list` | GET | manager+（admin/manager） | `ie_review_list():2698` |
| `/api/ie/review/queue` | GET | manager+（admin/manager） | `ie_review_queue():2716` |
| `/api/ie/review/submit` | POST | 僅全域登入守門 | `ie_review_submit():2678` |
| `/api/ie/review/withdraw` | POST | 僅全域登入守門 | `ie_review_withdraw():2689` |
| `/api/ie/stages/<int:header_id>` | GET/POST | 僅全域登入守門 | `ie_stages():662` |
| `/api/ie/stages/<int:header_id>/<int:stage_id>/approve` | POST | manager+（admin/manager） | `ie_stage_approve():2747` |
| `/api/ie/stages/<int:header_id>/<int:stage_id>/delete` | POST | manager+（admin/manager） | `ie_stage_delete():2769` |
| `/api/ie/stages/<int:header_id>/lock_history` | GET | manager+（admin/manager） | `ie_stage_lock_history():2763` |
| `/api/ie/stages/<int:header_id>/unlock` | POST | manager+（admin/manager） | `ie_stage_unlock():2756` |
| `/api/ie/transfer_art` | POST | manager+（admin/manager） | `api_transfer_art():2625` |
| `/api/ie/update_mp` | POST | manager+（admin/manager） | `ie_update_mp():933` |
| `/api/ie_model_list` | GET | 僅全域登入守門 | `api_ie_model_list():2560` |
| `/api/ie_zones` | GET | 僅全域登入守門 | `api_ie_zones():2566` |
| `/api/login` | POST | 僅全域登入守門 | `api_login():2353` |
| `/api/logout` | POST | 僅全域登入守門 | `api_logout():2371` |
| `/api/lookup/add` | POST | 編輯者+（admin/manager/data_entry） | `add_lookup():1226` |
| `/api/lookup/all` | GET | 僅全域登入守門 | `get_lookup():1222` |
| `/api/machine_types` | GET | 僅全域登入守門 | `machine_types_api():795` |
| `/api/me` | GET | 僅全域登入守門 | `api_me():2376` |
| `/api/me/units` | GET | 僅全域登入守門 | `api_me_units():2008` |
| `/api/model/<int:model_id>` | PUT | manager+（admin/manager） | `api_model_update():2638` |
| `/api/model/<int:model_id>` | DELETE | manager+（admin/manager） | `api_model_delete():2648` |
| `/api/model/<int:model_id>/arts` | GET | 僅全域登入守門 | `api_model_arts():2606` |
| `/api/model/<int:model_id>/ie` | GET | 僅全域登入守門 | `api_model_ie_sheet():2483` |
| `/api/model/<int:model_id>/ie_row` | PUT | 編輯者+（admin/manager/data_entry） | `api_model_ie_row():2491` |
| `/api/model/<int:model_id>/ie_row` | DELETE | 編輯者+（admin/manager/data_entry） | `api_model_ie_row_delete():2521` |
| `/api/model/<int:model_id>/mp` | PUT | manager+（admin/manager） | `api_model_set_mp():2446` |
| `/api/model/<int:model_id>/mp_derived` | GET | 僅全域登入守門 | `api_model_mp_derived():2538` |
| `/api/model/<int:model_id>/mp_eolr` | GET/PUT | manager+（admin/manager） | `api_model_mp_eolr():2461` |
| `/api/model/create` | POST | manager+（admin/manager） | `api_model_create():2435` |
| `/api/model/derive_from_fob` | POST | manager+（admin/manager） | `api_model_derive_from_fob():2610` |
| `/api/model/split_legacy_mp` | POST | manager+（admin/manager） | `api_split_legacy_mp():2573` |
| `/api/models` | GET | 僅全域登入守門 | `api_models_list():2421` |
| `/api/month_params` | GET | 僅全域登入守門 | `month_params_get():2059` |
| `/api/month_params` | POST | manager+（admin/manager） | `month_params_set():2064` |
| `/api/recalc/cutting/apply` | POST | admin only | `recalc_cutting_apply_api():853` |
| `/api/recalc/cutting/backups` | GET | admin only | `recalc_cutting_backups_api():862` |
| `/api/recalc/cutting/preview` | GET | admin only | `recalc_cutting_preview_api():847` |
| `/api/recalc/cutting/rollback` | POST | admin only | `recalc_cutting_rollback_api():868` |
| `/api/result/import_corrections` | POST | manager+（admin/manager） | `import_corrections():1369` |
| `/api/shoe_name` | DELETE | manager+（admin/manager） | `api_shoe_name_delete():2598` |
| `/api/shoe_name/rename` | POST | manager+（admin/manager） | `api_shoe_name_rename():2590` |
| `/api/shoe_names` | GET | 僅全域登入守門 | `api_shoe_names():2586` |
| `/api/stats` | GET | 僅全域登入守門 | `get_stats():1250` |
| `/api/system/selfcheck` | GET | 僅全域登入守門 | `system_selfcheck():2860` |
| `/api/system/update` | POST | manager+（admin/manager） | `system_update():2825` |
| `/api/system/version_status` | GET | manager+（admin/manager） | `system_version_status():2805` |
| `/api/users` | GET | manager+（admin/manager） | `api_users_list():1946` |
| `/api/users` | POST | manager+（admin/manager） | `api_users_create():1952` |
| `/api/users/<int:uid>` | PUT | manager+（admin/manager） | `api_users_update():1967` |
| `/api/users/<int:uid>` | DELETE | manager+（admin/manager） | `api_users_delete():2018` |
| `/api/users/<int:uid>/permissions` | PUT | manager+（admin/manager） | `api_users_permissions():1989` |

## 四、HTML 頁面檔

| 檔名 | 大小 |
|---|---|
| `admin_users.html` | 21965 bytes |
| `allocation.html` | 24924 bytes |
| `app_shell.html` | 8763 bytes |
| `backup_admin.html` | 10965 bytes |
| `bianche.html` | 51139 bytes |
| `ds03_ob_interface.html` | 55824 bytes |
| `ds04.html` | 30450 bytes |
| `eolr_settings.html` | 6961 bytes |
| `equipment_types_admin.html` | 8088 bytes |
| `ie_cell_detail.html` | 153375 bytes |
| `ie_cutting.html` | 11619 bytes |
| `ie_detail.html` | 32626 bytes |
| `ie_interface.html` | 70678 bytes |
| `ie_list.html` | 17478 bytes |
| `ie_matrix.html` | 11895 bytes |
| `ie_model_edit.html` | 23301 bytes |
| `ie_sum.html` | 10842 bytes |
| `import_admin.html` | 10674 bytes |
| `login.html` | 3516 bytes |
| `models.html` | 16859 bytes |
| `recalc_cutting_admin.html` | 8870 bytes |
| `review_queue.html` | 7411 bytes |
| `selfcheck.html` | 11398 bytes |

## 五、角色

| 角色 | 代碼 | 可做（依上表守門推得，非人記）|
|---|---|---|
| 唯讀 | `read_only` | 只看，**0 個可改入口**（F-015②）|
| 編輯者 | `data_entry` | `_require_editplus` 的全部端點：製程明細表（含新增/刪除道）、勾選表、新增 ART、送審（F-028）|
| manager | `manager` | 加上 `_require_manager`：建/刪鞋型、Model 管理、分派、鎖定/解鎖、審核（F-028）|
| admin | `admin` | 加上 `_require_admin` 的全部 |
