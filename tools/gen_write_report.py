# -*- coding: utf-8 -*-
"""由 tools/_write_endpoints.json(現在)與 --before(改前同法掃出的 json)產生【全寫入端點清單】markdown。"""
import json, sys, re, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser(); ap.add_argument('--before', required=True); ap.add_argument('--after', required=True); ap.add_argument('--out', required=True); a = ap.parse_args()
LET = {'adm': 'admin', 'mgr': 'manager', 'ed': 'editor', 'vw': 'viewer', 'ag': 'agent'}
def who(d):
    if not isinstance(d, dict):
        return d if isinstance(d, str) else '?'
    ks = [LET[k] for k, v in d.items() if any(s not in (401, 403) for s in v)]
    return '、'.join(ks) if ks else '(無人;空 body 探測全 403)'
def basis(f):
    G = [
     ('ie_remove_art ie_delete_header ie_create_record api_model_create api_model_update api_model_delete api_shoe_name_rename api_shoe_name_delete api_transfer_art ie_update_eolr ie_update_season ie_update_meta', '第 24 列(建/移轉/刪)+ 第 6 列'),
     ('api_model_assign ie_assign ie_unassign', '第 25 列(指派)+ 第 6 列'),
     ('ie_review_approve ie_review_unapprove ie_review_reject ie_cell_approve', '第 22 列(審核/駁回/通過/反審核,只有 manager)'),
     ('ie_stage_approve ie_stage_unlock api_model_lock', '第 23 列(鎖定/解鎖只透過審核,manager)'),
     ('ie_update_mp api_model_set_mp api_model_mp_eolr api_split_legacy_mp api_model_derive_from_fob', '表上無列 → 第 6 列推(MP 覆寫 = 改資料,admin 不可;manager 維持)'),
     ('upload_ds01 upload_ds02 ds04_import_file import_corrections bianche_import_manual', '第 36a 列(檔案匯入:manager 可、admin 不可)'),
     ('ds04_add_order ds04_update_order ds04_delete_order lock_ds04 set_eolr_setting set_bianche_manual bianche_model_manual month_params_set ds04_version_create ds04_version_set_current ds04_version_params ds04_version_rename ds04_version_delete bianzhi_group_manual bianche_dept_hc bianche_lean_hc_post bianzhi_lean_bianzhi bianzhi_unit_manual bianzhi_monthly_manual_post', '表上無列 → 第 6 列推(編制表/進度表手填與版本維護 = 改資料,admin 不可)'),
     ('add_art ie_add_art api_model_add_art', '第 24 列(新增 ART:manager + editor,F-028);第 6 列(admin 不可)'),
     ('add_lookup', '表上無列 → 第 6 列推(越中對照新增,admin 不可);與新增 ART 同組(manager + editor)'),
     ('ie_stages api_model_ie_stages api_model_ie_stage_rename save_ob delete_ob api_model_ie_row api_model_ie_rows_batch api_model_ie_row_insert api_model_ie_rows_reorder api_model_ie_row_delete api_model_ie_import_zone api_model_ie_group_create api_model_ie_group_update api_model_ie_group_delete api_model_post_ops', '第 20 列(編輯 IE:admin 不可、manager 不可 J-11,只有 editor);第 36b 列(分區匯入)'),
     ('api_model_review_submit api_model_review_withdraw ie_review_submit ie_review_withdraw', '第 21 列(存檔/另存/送審:只有 editor)'),
     ('api_model_ie_stage_delete ie_stage_delete', '第 26 列(刪除未通過的版本,依 8-4-17)'),
     ('ie_cell_save ie_cell_add_row ie_cell_delete_row ie_cell_insert_row ie_cell_save_group ie_cell_update_group ie_cell_delete_group ie_import_apply', '第 20 列(編輯 IE)+ 第 36a/b 列'),
     ('machine_types_add_api machine_types_update_api machine_types_delete_api', '第 34 列(機器名稱維護:admin、manager 可)'),
     ('equipment_types_add equipment_types_update equipment_types_delete', '表上無列 → 與第 34 列同族類推(設備類型字典,admin、manager 可);★類推,非明文'),
     ('backup_settings_post_api backup_run_api', '第 32 列(備份:admin、manager 可)'),
     ('backup_restore_api', '第 33 列(還原:只有 admin)'),
     ('api_users_create api_users_update api_users_reset_password api_users_permissions api_users_delete', '第 27/28 列(帳號;admin 管 manager/agent、manager 管 editor/viewer;只停用不刪除)'),
     ('api_summary_import_preview api_summary_import_commit', '第 38 列(總結欄位導入:admin、manager 可)'),
     ('api_lc_import_preview api_lc_import_commit', '第 38 列(LC 成本表匯入,往來 009:與導入表同權限,admin、manager 可)'),
     ('api_agent_query', '第 30 列(agent 查詢功能:只有 admin)'),
     ('api_update_apply system_update', '第 31 列(更新鍵:只有 manager;規格條 16 現場鎖開時改只有 admin)'),
     ('api_change_own_password api_login api_logout', '第 29 列(改自己的密碼:全角色)/ 登入登出'),
     ('recalc_cutting_apply_api recalc_cutting_rollback_api alloc_prefill alloc_lock_post alloc_fix_defaults alloc_check', '★規格缺:表上無列;第 6 列推會讓 admin 擋掉、manager 本就不在 ⇒ 無人可用(維運/舊勾選表 unit_user);現況 admin 專屬,未改,列入規格缺'),
    ]
    for names, b in G:
        if f in names.split():
            return b
    return '?未歸類'
# 空 body 探測不可靠的端點(閘在驗參數之後/需真目標)或危險不實打的端點:原/現以讀碼 + 真目標測試(test_admin_edit_gate、test_d_walk_fixes)判
OV = {
 'ie_cell_save': ('editor(admin 早被 C-983 的 _require_ie_editor 擋)', 'editor'),
 'ie_cell_add_row': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_cell_delete_row': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_cell_insert_row': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_cell_save_group': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_cell_update_group': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_cell_delete_group': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_import_apply': ('admin、editor(被分派者)', 'editor(被分派者)'),
 'ie_review_submit': ('editor(被分派者)', 'editor(被分派者)'),
 'ie_review_withdraw': ('editor(被分派者)', 'editor(被分派者)'),
 'api_users_create': ('admin、manager(各管各的角色範圍)', 'admin、manager(各管各的角色範圍)'),
 'api_users_reset_password': ('admin、manager(各管各的角色範圍)', 'admin、manager(各管各的角色範圍)'),
 'api_users_delete': ('無人(程式一律回 403「帳號不得刪除,只能停用」)', '無人(同左;符合第 28 列)'),
 'api_change_own_password': ('全部已登入角色', '全部已登入角色'),
 'api_login': ('免登入', '免登入'), 'api_logout': ('全部已登入角色', '全部已登入角色'),
 'backup_run_api': ('admin、manager(讀碼)', 'admin、manager(讀碼)'),
 'backup_restore_api': ('admin(讀碼)', 'admin(讀碼)'),
 'api_update_apply': ('admin、manager(讀碼)', 'manager;現場鎖開時只有 admin(讀碼 + test_d_walk_fixes 的 D-4)'),
 'system_update': ('admin、manager(讀碼)', 'manager;現場鎖開時只有 admin(讀碼)'),
 'alloc_check': ('admin(其餘 5 角色在此路徑是 401:走舊 unit_user 會話)', 'admin(同左)'),
}
bef = {(x['path'], tuple(x['methods']), x['func']): x for x in json.load(open(a.before, encoding='utf-8'))}
aft = [x for x in json.load(open(a.after, encoding='utf-8')) if not x['func'].startswith('_probe')]
rows = []
for x in aft:
    k = (x['path'], tuple(x['methods']), x['func'])
    b = bef.get(k)
    o, n = (OV[x['func']] if x['func'] in OV else (who(b['dynamic']) if b else '(改前無此端點)', who(x['dynamic'])))
    rows.append((x['path'], '/'.join(x['methods']), x['func'], o, n, basis(x['func'])))
changed = [r for r in rows if r[3] != r[4] and not r[3].startswith('(改前')]
with open(a.out, 'w', encoding='utf-8') as f:
    f.write('# 全寫入端點權限掃描 · 2026-10-14\n\n')
    f.write('方法:`tools/scan_write_endpoints.py`——靜態列出 `app.py` 全部 POST/PUT/PATCH/DELETE 端點(%d 支,全樹只有 app.py 定義路由),再對隔離臨時庫用五個角色真登入、每支端點每個角色各一組全新目標、空 body 各打一次,記「沒被角色閘擋(非 401/403)」的角色。「原本」= 改前(包 2d56b0d)同法掃出;「現在」= 改後。每次被角色閘擋下的探測前後整庫逐表雜湊都比對。\n\n' % len(rows))
    f.write('★限制(照實):空 body 探測對 20 支不可靠或不實打(閘排在驗參數之後、需真目標、或是危險/會話端點),這 20 支的「原本/現在」以讀碼 + 真目標測試判(`test_admin_edit_gate.py` 20 項、`test_d_walk_fixes.py` 52 項),不是探測值。其餘 92 支是探測實測值。\n\n')
    f.write('字母定義:能過 = 通過角色閘(之後還有分派閘/業務規則,不在此列)。\n\n')
    f.write('| # | 端點 | 方法 | 原本誰能過 | 現在誰能過 | 依據 |\n|---|---|---|---|---|---|\n')
    for i, r in enumerate(rows, 1):
        mark = ' ★改' if r in changed else ''
        f.write('| %d | `%s` | %s | %s | %s%s | %s |\n' % ((i,) + r[:2] + (r[3], r[4], mark, r[5])))
    f.write('\n共 %d 支;其中 %d 支「原本 ≠ 現在」(★改)。\n' % (len(rows), len(changed)))
print(len(rows), len(changed))
