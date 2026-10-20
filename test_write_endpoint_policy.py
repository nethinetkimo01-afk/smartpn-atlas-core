# -*- coding: utf-8 -*-
"""中樞裁示 20261014(三輪)一:全寫入端點權限掃描的【政策表 + 實測對照】。
tools/scan_write_endpoints.py 對隔離臨時庫、五個角色真登入,把每支 POST/PUT/PATCH/DELETE 端點各打一次(空 body),
記「哪些角色沒被角色閘(401/403)擋下」。本檔把它對上【依權限總表寫死的政策】:
  1 每一支寫入端點都必須在政策表裡有歸類(新增端點沒歸類 ⇒ 紅,逼人去判)
  2 實測能過閘的角色集合 == 政策角色集合(第 N 列 / 第 6 列 / 第 20 列 推)
  3 admin 絕不能在『沒有明文給 admin 的列』裡過閘(第 6 列)
  4 畫面入口:對應頁面檔裡 admin 看得到的寫入入口 = 0(靜態檢查 HTML 的角色判斷)
政策字母:a=admin m=manager e=editor(data_entry) v=viewer g=agent。空字串=五個角色都被擋。
紅向:test_write_endpoint_policy_redproof.py。
  python test_write_endpoint_policy.py"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
RES = []


def ck(n, ok, d=''):
    RES.append((n, bool(ok)))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:400]))
    sys.stdout.flush()
    if os.environ.get('RF_OBS'):   # 紅向框架:印出被測行為的觀測值(d;沒給 d 時記檢查結果本身)
        import json as _j
        print('RFOBS	' + _j.dumps([n, bool(ok), d if not (isinstance(d, str) and d == '') else bool(ok)], ensure_ascii=False, default=str))
        sys.stdout.flush()


# ── 政策表(函式名 → 允許過角色閘的角色)──────────────────────────────────────
M = 'm'          # 第 24/25/22/23 列、手填/匯入類(第 36a 列)、第 6 列「admin 不能改」→ 只有 manager
POLICY = {}
def put(role, names):
    for n in names.split():
        assert n not in POLICY, n
        POLICY[n] = role
# 只有 manager:建/改/刪 Model、移轉、指派、header/ART 管理、MP 覆寫、審核、鎖定、手填與檔案匯入、版本/訂單/參數維護
put(M, '''ie_remove_art ie_delete_header ie_create_record ie_cell_approve ie_update_mp upload_ds02 upload_ds01 import_corrections
 bianzhi_lean_bianzhi bianzhi_unit_manual bianzhi_monthly_manual_post ds04_import_file ds04_add_order ds04_update_order ds04_delete_order
 lock_ds04 set_eolr_setting set_bianche_manual bianche_model_manual month_params_set ds04_version_create ds04_version_set_current
 ds04_version_params ds04_version_status bianzhi_row_eolr ds04_version_rename ds04_version_delete bianzhi_group_manual bianche_dept_hc bianche_lean_hc_post bianche_import_manual
 ie_update_eolr ie_update_season ie_update_meta api_model_create api_model_assign api_model_lock api_model_set_mp api_model_mp_eolr
 api_split_legacy_mp api_shoe_name_rename api_shoe_name_delete api_model_derive_from_fob api_transfer_art api_model_update api_model_delete
 ie_assign ie_unassign ie_review_approve ie_review_unapprove ie_review_reject ie_stage_approve ie_stage_unlock''')
# 新增 ART:manager + editor(F-028)
put('me', 'add_art add_lookup ie_add_art api_model_add_art')
# 編輯 IE / 存檔 / 另存 / 送審 / 刪版:只有 editor(第 20/21/26 列;manager 不改 IE 數字 J-11;admin 第 20 列不可)
put('e', '''ie_stages save_ob delete_ob api_model_review_submit api_model_review_withdraw api_model_ie_stages api_model_ie_stage_rename
 api_model_ie_stage_delete api_model_ie_row api_model_ie_rows_batch api_model_ie_row_insert api_model_ie_rows_reorder api_model_ie_row_delete
 api_model_ie_import_zone api_model_ie_group_create api_model_ie_group_update api_model_ie_group_delete api_model_post_ops ie_stage_delete''')
# 明文給 admin 的列:機器名稱(34)、備份設定(32 系統維運)、帳號(27/28)、總結導入(38)
put('am', '''machine_types_add_api machine_types_update_api machine_types_delete_api equipment_types_add equipment_types_update equipment_types_delete
 backup_settings_post_api api_users_update api_users_permissions api_summary_import_preview api_summary_import_commit
 api_lc_import_preview api_lc_import_commit''')   # LC 成本表匯入與導入表同權限(往來 009:條 15 與權限總表第 38 列不改,兩張表同權限)
put('m', '_probe_update_status')   # 更新鍵閘(第 31 列)的探針:只有 manager
# 只有 admin:表上有明文(第 30 列 agent 查詢)或【規格缺】(見 SPEC_GAP)
put('a', 'api_agent_query')
# ★2026-10-14 中樞裁示:規格缺 6 支「上線期間封閉」——無條文授權任何角色,五個角色全 403(解封需 Jim 指名角色)
put('', 'recalc_cutting_apply_api recalc_cutting_rollback_api alloc_prefill alloc_lock_post alloc_fix_defaults alloc_check')
SPEC_GAP = {'recalc_cutting_apply_api', 'recalc_cutting_rollback_api', 'alloc_prefill', 'alloc_lock_post', 'alloc_fix_defaults', 'alloc_check'}
# 角色閘在【驗參數之後】才判、或空 body 打不到真目標 ⇒ 空 body 探測不可靠;由 test_admin_edit_gate / test_d_walk_fixes 以真目標逐一驗
INBODY = {'ie_cell_save': 'e', 'ie_cell_add_row': 'e', 'ie_import_apply': 'e', 'ie_cell_delete_row': 'e', 'ie_cell_insert_row': 'e',
          'ie_cell_save_group': 'e', 'ie_cell_update_group': 'e', 'ie_cell_delete_group': 'e', 'api_users_create': 'am',
          'api_users_reset_password': 'am', 'api_users_delete': '', 'ie_review_submit': 'e', 'ie_review_withdraw': 'e',
          'api_change_own_password': 'amevg'}
# 系統維運/會話/更新:靜態判
STATIC = {'backup_run_api': 'am(第 32 列)', 'backup_restore_api': 'a(第 33 列)', 'api_login': '免登入', 'api_logout': '登入者',
          'api_update_apply': 'manager(第 31 列;現場鎖開時改 admin)', 'system_update': '同 api_update_apply'}

env = dict(os.environ, PYTHONIOENCODING='utf-8')
r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'scan_write_endpoints.py')], capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=ROOT)
ck('掃描腳本跑完(exit 0)', r.returncode == 0, r.stderr[-300:])
rows = json.load(open(os.path.join(ROOT, 'tools', '_write_endpoints.json'), encoding='utf-8'))
rows = [x for x in rows]
ck('掃到的寫入端點 ≥ 100 支', len(rows) >= 100, len(rows))
known = set(POLICY) | set(INBODY) | set(STATIC)
unk = sorted({x['func'] for x in rows} - known)
ck('1 每一支寫入端點都有政策歸類(未歸類 = 0)', not unk, unk)
stale = sorted(known - {x['func'] for x in rows})
ck('1 政策表沒有已不存在的端點', not stale, stale)
bad = []
adm_extra = []
for x in rows:
    f, d = x['func'], x['dynamic']
    if f not in POLICY or not isinstance(d, dict):
        continue
    LET = {'adm': 'a', 'mgr': 'm', 'ed': 'e', 'vw': 'v', 'ag': 'g'}   # agent 的字母是 g(不可與 admin 的 a 混)
    got = ''.join(LET[k] for k, v in d.items() if any(s not in (401, 403) for s in v))
    if got != POLICY[f]:
        bad.append((x['path'], x['methods'], '政策=%s 實測=%s' % (POLICY[f], got)))
    if 'a' in got and 'a' not in POLICY[f]:
        adm_extra.append(f)
ck('2 實測能過閘的角色 == 政策(逐支;紅 = 列出哪支)', not bad, bad)
ck('3 admin 沒有在『表上沒給 admin』的端點過閘', not adm_extra, adm_extra)
chg = [(x['func'], u) for x in rows for u, v in (x.get('db_changed_when_blocked') or {}).items() if v]
nb = sum(len(x.get('db_changed_when_blocked') or {}) for x in rows)
ck('三層②:被角色閘擋下的探測共 %d 次,每一次整庫逐表雜湊都不變' % nb, nb > 200 and not chg, (nb, chg[:5]))
ck('2 規格缺的 6 支:政策 = 封閉(五個角色全 403),實測也是', all(POLICY[f] == '' for f in SPEC_GAP) and all(isinstance(x['dynamic'], dict) and not any(any(c not in (401, 403) for c in v) for v in x['dynamic'].values()) for x in rows if x['func'] in SPEC_GAP), [x['func'] for x in rows if x['func'] in SPEC_GAP])

# ── 4 畫面入口(靜態:頁面檔裡的角色判斷)────────────────────────────────────
def src(p):
    return open(os.path.join(ROOT, p), encoding='utf-8').read()

ui = {
    'atlas_roleui.js 有 canWrite/canIeEdit/canArtAdd 三個門檻且 apply 認 write/ieedit/artadd': all(k in src('atlas_roleui.js') for k in ("function canWrite() { return role() === 'manager'; }", "function canIeEdit() { return role() === 'data_entry'; }", "spec.write", "spec.ieedit", "spec.artadd")),
    'ds04.html 寫入鈕走 write 群組(admin 不長出)': "write:{drop:['#btn-ver-create'" in src('ds04.html'),
    'bianche.html 匯入走 write 群組': "write:{drop:['#lbl-import']}" in src('bianche.html'),
    'ds03_ob_interface.html 存檔/新增記錄走 ieedit、新增 ART 走 artadd': "artadd:{drop:['#btn-art-add','#art-add-inp']}, ieedit:{drop:['#btn-new-rec','#btn-save-rec']" in src('ds03_ob_interface.html'),
    'ie_detail.html 新增 ART 走 canArtAdd、移除 ART 走 canWrite': 'AtlasRoleUI.canArtAdd()' in src('ie_detail.html') and 'AtlasRoleUI.canWrite()?`<button class="art-remove"' in src('ie_detail.html'),
    'models.html 建/MP 編輯走 canWrite': src('models.html').count('AtlasRoleUI.canWrite()') >= 3,
    'ie_interface.html 移轉 ART 只給 manager': "CURRENT_USER.role === 'manager';   // 2026-10-14" in src('ie_interface.html'),
    'eolr_settings.html 只有 manager 可改': "CAN_EDIT = (role === 'manager');" in src('eolr_settings.html'),
    'ie_cell_detail.html 審核/鎖定只給 manager': "CELL_USER.role === 'manager';   // 2026-10-14" in src('ie_cell_detail.html'),
}
for k, v in ui.items():
    ck('4 畫面:' + k, v)
bad = [n for n, ok in RES if not ok]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
sys.exit(1 if bad else 0)
