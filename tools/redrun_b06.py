# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 6 批(第 51~60 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 12 批(acc_032_recheck_b12 seg04 / 05 / 06 / 10 / 12 / 15,probe edit / ver / rev / bak)
與第 13 批(acc_032_recheck_b13 i182 / i183 / i187 / i190,probe seed / ui33 / ui36 / pure)。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹複本上**重新量**(tools\\redrun_pfunc.py 另起一個行程跑原 probe,
樹與落檔夾換成 `9_待刪\\redrun\\b06\\<tag>\\`),不沿用舊落檔;第 13 批那幾支要的 state(seed 庫、母體 id)由本批 seed 基線那一趟重建。
病下在:樹複本(產品碼)/ 量表讀到的產品碼字串(記憶體內)/ 規格字串(記憶體內)/ 5140 庫複本(拿掉表級閂)/ 受測比對器 `_c901_screen.py` 複本(36-4 / 36-11-1 ② 測的就是它)。
第 5 批起的規矩:破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b06.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b12 as B12       # noqa: E402
import acc_032_recheck_b13 as B13       # noqa: E402

P, F, X = R.P, R.F, R.X
PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
ED = 'ie_model_edit.html'
SRC_TOOLS = os.path.join(R.DC, '3_過程', '工具')
B13_TOOLS = ('cell_compare.py', 'c1016_yangben.py', '_c894_repro.py', '_c901_screen.py', '_c1014_qunceng_heji.py')


def box(tag):
    return os.path.join(R.BOX, 'b06', tag)


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def stuck(name, how, why):
    return R.cant(name, how, why)


def edit_f(*edits):
    """edits = (rel, old, new) 一處或多處(同一顆病要改兩處時)。"""
    def m(t):
        made = [R.edit(os.path.join(t, rel), old, new) for rel, old, new in edits]
        return made[0] if len(made) == 1 else (' ⏎ '.join(x[0] for x in made)[:160], ' ⏎ '.join(x[1] for x in made)[:160])
    return m


def run_probe(mod, fn, tag, mutate=None, extra=(), keep=False):
    """HEAD 樹複本(mutate 過)上另起一個行程跑 probe;同一趟同一 tag 只跑一次。回 (落檔夾, 造上去, rc)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b06_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    if not keep:
        cleanup(t)
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def dao_need(name, how, base, broken, idx, made, need=None):
    """need = (狀態出現了沒, 實得);沒出現 ⇒ 跑不了(判法第 3 步)。"""
    if need is not None and not need[0]:
        d = R.cant(name, how, '破壞造不上去:原句改上去了,但紅向欄要的那個狀態沒出現 —— %s' % need[1])
        d['造上去'] = made
        return d
    return R.dao(name, how, base, broken, idx, made)


def jl(d, name):
    p = os.path.join(d, name)
    return json.load(io.open(p, encoding='utf-8')) if os.path.exists(p) else {}


# ───────────── 51~56 · 第 12 批 probe(edit / ver / rev / bak)─────────────
def b12(seg, d):
    with R.swap(B12, BOX=d):
        return R.run(seg)


def b12seg(seg, probe, cases, extra_daos=(), note=''):
    """cases = [(tag, 道名, mutate, idx, need_fn(J 落檔) 或 None)]。"""
    d0, _, _ = run_probe('acc_032_recheck_b12_probe', probe, probe + '_base')
    base = b12(seg, d0)
    out = []
    for tag, name, mut, idx, need in cases:
        d, made, rc = run_probe('acc_032_recheck_b12_probe', probe, tag, mutate=mut)
        J = jl(d, 'b12_%s.json' % probe)
        nd = need(J) if need else None
        out.append(dao_need(name, 'HEAD 樹複本:%s;沙盒站 + 真瀏覽器跑 probe %s 原樣' % (name.split(' ', 1)[-1][:40], probe), base, b12(seg, d), idx, made, nd))
    out += list(extra_daos)
    return out, '基線 = 同一支 probe %s 在 HEAD 樹複本上重量(沙盒站、沙盒帳號每趟隨機密碼不落檔)%s' % (probe, note)


# 51 · 功能16(併發)
F16_VER = ("        if cur != base_row_version:\n            _who = display_name_of(", "        if False:\n            _who = display_name_of(")
F16_MSG = ("  msg(AtlasI18n.t('st.savefail',{e:errText(e)}), false);", "  msg(AtlasI18n.t('st.savefail',{e:''}), false);")
F16_WRITE = ("            if bad:\n                conn.rollback()\n                bad['row_index'] = i\n",
             "            if bad:\n                if bad.get('conflict'):\n"
             "                    _ie_row_write(conn, model_id, e, seg, z, r.get('seq', 1), r.get('part_name'), r.get('mat_cat'), vals, user,\n"
             "                                  base_row_version=None, post_values=pvals, stage_id=sid)\n"
             "                    conn.commit()\n"
             "                else:\n                    conn.rollback()\n                bad['row_index'] = i\n")


def seg01():
    f16 = lambda J: J.get('功能16') or {}   # noqa: E731
    return b12seg(B12.seg04, 'edit', (
        ('f16_ver', '② 拿掉 base_row_version 比對(B 拿舊版本存成功,不是 409)', edit_f((DB,) + F16_VER), [1], None),
        ('f16_msg', '③ B 畫面只出現紅字、沒有提示句', edit_f((ED,) + F16_MSG), [2], None),
        ('f16_write', '④ B 回 409 卻已寫進一格(後寫蓋前寫)', edit_f((DB,) + F16_WRITE), [3],
         lambda J: ((f16(J).get('B 存檔寫入') or [[0, 0, 0]])[0][2] == 409, 'B 存檔寫入 %s' % f16(J).get('B 存檔寫入')))),
        (stuck('① 兩邊改用同一個 context(或按登出再登入)', '—', '病在量表開 context 的方法,不是受測物 ⇒ 本道沒造'),
         stuck('③ 只判【有紅字】⇒ 必判不合', '—', '病在量表判準 ⇒ 本道沒造'),
         stuck('④ 只驗 409、不回頭查該列 ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造')))


# 52 · 功能18(Tab 與灰底)
DER_ATTR = "'readonly disabled tabindex=\"-1\" title=\"'+esc(tip||AtlasI18n.t('tip.derived'))+'\" '+"
TAB_SWAP = ("  cols.forEach(c=>{\n    let m=COL_META[c]; if(!m) return;\n    // ★三套算法",
            "  ((a)=>{const s=a.filter(c=>COL_META[c]&&COL_META[c].k==='src'); if(s.length>2){const i=a.indexOf(s[1]),j=a.indexOf(s[2]); a[i]=s[2]; a[j]=s[1];} return a;})(cols.slice()).forEach(c=>{\n    let m=COL_META[c]; if(!m) return;\n    // ★三套算法")


def seg02():
    f18 = lambda J: J.get('功能18') or {}   # noqa: E731

    def grey_stop(J):
        g = [x for x in (f18(J).get('Tab 逐次焦點') or []) if x and x.get('grey')]
        return bool(g), '停在灰底格 %d 次' % len(g)

    def grey_list(J):
        g = f18(J).get('② 灰底格逐格(readOnly / disabled / tabIndex / 真打後值不變)') or []
        return bool(g), '灰底格(disabled 或 readOnly)%d 格:%s' % (len(g), [(x.get('readOnly'), x.get('disabled'), x.get('tabIndex'), x.get('值不變')) for x in g][:4])

    def typed(J):
        g = f18(J).get('② 灰底格逐格(readOnly / disabled / tabIndex / 真打後值不變)') or []
        return any(x.get('值不變') is False for x in g), '灰底格真打後值有變的 %d 格(probe 只把 disabled / readOnly 的格當灰底)' % sum(1 for x in g if x.get('值不變') is False)
    return b12seg(B12.seg05, 'edit', (
        ('f18_tab', '① 手填欄 Tab 順序調換兩欄(第 2、3 個手填欄)', edit_f((ED,) + TAB_SWAP), [0], None),
        ('f18_stop', '① 讓灰底欄可停焦點(拿掉 disabled tabindex="-1",留 readonly)', edit_f((ED, DER_ATTR, DER_ATTR.replace('readonly disabled tabindex="-1" ', 'readonly '))), [0], grey_stop),
        ('f18_ro', '② 拿掉灰底欄的 readOnly(留 disabled / tabindex)', edit_f((ED, DER_ATTR, DER_ATTR.replace('readonly disabled', 'disabled'))), [1], grey_list),
        ('f18_dis', '② 拿掉灰底欄的 disabled(留 readonly / tabindex)', edit_f((ED, DER_ATTR, DER_ATTR.replace('readonly disabled', 'readonly'))), [1], grey_list),
        ('f18_ti', '② 拿掉灰底欄的 tabIndex -1(留 readonly / disabled)', edit_f((ED, DER_ATTR, DER_ATTR.replace(' tabindex="-1"', ''))), [1], grey_list),
        ('f18_type', '② 灰底欄真打得進去(readonly 與 disabled 都拿掉)', edit_f((ED, DER_ATTR, DER_ATTR.replace('readonly disabled ', ''))), [1], typed)),
        (stuck('② 只看屬性不真打 ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造'),))


# 53 · 功能26(切版)
F26_SID = ("    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=_sid)", "    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=None)")
F26_WRITE = ("    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=_sid)",
             "    if _sid:\n        _c = db.get_conn(); _c.execute(\"UPDATE model_ie_process SET updated_at=datetime('now','+1 second') WHERE stage_id=?\", (int(_sid),)); _c.commit(); _c.close()\n"
             "    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=_sid)")
F26_MGR = ("    sel.style.display = (STAGES.length) ? '' : 'none';", "    sel.style.display = (STAGES.length && !CAN_LOCK) ? '' : 'none';")


def seg03():
    return b12seg(B12.seg06, 'ver', (
        ('f26_sid', '① 切版後工序列仍是原版的值(後端讀表不吃 stage_id)', edit_f((APP,) + F26_SID), [0], None),
        ('f26_write', '③ 切版順手寫一筆(讀那一版時更新 updated_at)', edit_f((APP,) + F26_WRITE), [2], None),
        ('f26_mgr', '④(照取代後)manager 的版本下拉 display none', edit_f((ED,) + F26_MGR), [3], None)),
        (stuck('② 切回原版後任一格不是原值', '—', '產品碼裡讓【切回】那一次讀錯、而【切到】那一次讀對的單一破壞造不出(兩次走同一條 GET);① 那一道已讓讀版失效'),
         stuck('④ 只查 DOM 有沒有那顆 select ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造'),
         stuck('④ 讓 viewer 看得見 ⇒ 必紅', '—', '本條量測(probe ver)只開 editor 與 manager,沒有 viewer 那一格;要造得改量表 ⇒ 本道沒造')))


# 54 / 55 · 功能33 / 36(審核紀錄、反審核;同一支 probe rev)
F33_FILTER = ("    ROWS_H = (d.reviews||[]);", "    ROWS_H = (d.reviews||[]).filter(r=>r.status==='approved');")
F33_TZ = ("      <td>${esc((window.atlasLocalTime?atlasLocalTime(r.submitted_at):r.submitted_at)||'—')}</td>", "      <td>${esc(r.submitted_at||'—')}</td>")
UNAP_ORIG = ("        conn.execute('UPDATE ie_review SET art=(SELECT art FROM ie_review WHERE id=?),'\n                     ' eolr=(SELECT eolr FROM ie_review WHERE id=?) WHERE id=?',\n                     (review_id, review_id, new_id))\n        conn.commit()",
             "        conn.execute('UPDATE ie_review SET art=(SELECT art FROM ie_review WHERE id=?),'\n                     ' eolr=(SELECT eolr FROM ie_review WHERE id=?) WHERE id=?',\n                     (review_id, review_id, new_id))\n"
             "        conn.execute(\"UPDATE ie_review SET status='withdrawn' WHERE id=?\", (review_id,))\n        conn.commit()")
UNAP_KEY = ("            'unapproved_review_id': new_id, 'unlocked': res.get('count', 0)}", "            'unapproved_review_id': new_id}")
UNAP_NOUNLOCK = ("    res = unlock_model(model_id, user=reviewer)\n    if not res.get('ok'):\n        return res\n    conn = get_conn()",
                 "    res = {'ok': True, 'count': 1}\n    if not res.get('ok'):\n        return res\n    conn = get_conn()")
AS_DROP1 = ("    const eds=(us.users||[]).filter(u=>u.role==='data_entry'&&u.active!==0);",
            "    const eds=(us.users||[]).filter(u=>u.role==='data_entry'&&u.active!==0).slice(1);")
DEL_EVER = ("        if model_stage_ever_approved(model_id, stage_id, conn=conn):\n            return {'ok': False, 'code': 409,",
            "        if False:\n            return {'ok': False, 'code': 409,")


def seg04():
    return b12seg(B12.seg10, 'rev', (
        ('rev_filter', '① 歷史只列 approved(漏掉 rejected / withdrawn)', edit_f(('review_queue.html',) + F33_FILTER), [0], None),
        ('rev_tz', '② 畫面時間少換算 7 小時(直接印 UTC)', edit_f(('review_queue.html',) + F33_TZ), [1], None),
        ('rev_orig', '③ 反審核改掉原來那一列(approved → withdrawn)而不是多留一列', edit_f((DB,) + UNAP_ORIG), [2], None)),
        (stuck('① 讓任一列動作對不上', '—', '畫面動作欄由 status 直接翻譯(stName);單一破壞造不出【某一列動作錯而其他列對】;① 漏列那一道已跑'),
         stuck('② 比對時不換算時區 ⇒ 必判差 7 小時對不上', '—', '病在量表讀法 ⇒ 本道沒造(畫面少換算那一道已跑)')))


def seg05():
    return b12seg(B12.seg12, 'rev', (
        ('rev_key', '① 反審核回 200 卻不回 unlocked', edit_f((DB,) + UNAP_KEY), [0], None),
        ('rev_nounlock', '① 反審核後 ie_stage.is_approved 仍是 1(不呼叫 unlock_model)', edit_f((DB,) + UNAP_NOUNLOCK), [0], None),
        ('rev_orig', '② 反審核改掉原來那一列(approved → withdrawn)', edit_f((DB,) + UNAP_ORIG), [1], None),
        ('rev_list', '③ 反審核後可指派清單少一個 editor', edit_f(('ie_list.html',) + AS_DROP1), [2], None),
        ('rev_del', '④ 反審核後 is_approved 回 0 就放行刪除', edit_f((DB,) + DEL_EVER), [3], None)),
        (stuck('③ 只數人數不逐字比 ⇒ 必判不合', '—', '病在量表比法 ⇒ 本道沒造'),
         stuck('④ 拿【收回通過】的綠去頂【不可刪】⇒ 必判不合', '—', '病在報告寫法 ⇒ 本道沒造')))


# 56 · 功能41(備份頁的還原入口)
BK_CAN = ("  const 可還原 = AtlasRoleUI.canAdmin();", "  const 可還原 = true;")
BK_GATE = ("def backup_restore_api():\n    err = _require_admin()\n    if err:\n        return err\n", "def backup_restore_api():\n    err = _require_manager()\n    if err:\n        return err\n")
BK_LEAK = ("def backup_restore_api():\n    err = _require_admin()\n    if err:\n        return err\n",
           "def backup_restore_api():\n    err = _require_admin()\n    if err:\n        _d = request.get_json(silent=True) or {}\n"
           "        _a = {b['name']: b['path'] for b in _bk.list_backups()}\n        if _d.get('name') in _a:\n            _bk.restore(_a[_d['name']])\n        return err\n")
BK_ADMIN = ("def backup_restore_api():\n    err = _require_admin()\n    if err:\n        return err\n",
            "def backup_restore_api():\n    err = _require_admin() or (jsonify({'ok': False, 'error': 'redrun 擋死'}), 403)\n    if err:\n        return err\n")
BK_LOCAL = ('    <label for="offsite">異地備份資料夾路徑</label>',
            '    <label for="localdir">本機備份資料夾路徑</label>\n    <input id="localdir">\n    <label for="offsite">異地備份資料夾路徑</label>')
BK_OFF = ("    offsite_dir: $('offsite').value.trim(),", "    offsite_dir: '',")


def seg06():
    return b12seg(B12.seg15, 'bak', (
        ('bak_can', '① manager / editor / viewer 的畫面留一個還原入口', edit_f(('backup_admin.html',) + BK_CAN), [0], None),
        ('bak_gate', '② 三個角色任一直呼還原 API 回 200(閘改成 manager 也過)', edit_f((APP,) + BK_GATE), [1], None),
        ('bak_leak', '③ 那支 API 回 403 卻已把庫蓋掉', edit_f((APP,) + BK_LEAK), [2], None),
        ('bak_admin', '④ admin 也擋死', edit_f((APP,) + BK_ADMIN), [3], None),
        ('bak_local', '⑤ /backup-admin 加一格【指定本機落點】輸入', edit_f(('backup_admin.html',) + BK_LOCAL), [4, 5], None),
        ('bak_off', '⑤ 異地落點那一格存了、重整後值不在', edit_f(('backup_admin.html',) + BK_OFF), [4], None)),
        (stuck('① 把【點了被擋】當成過 ⇒ 必判不合(§15-6)', '—', '病在量表判準 ⇒ 本道沒造'),
         stuck('③ 只看回應碼 ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造'),
         stuck('④ 只驗【擋住了】就判綠 ⇒ 必判不合', '—', '病在量表判準 ⇒ 本道沒造')))


# ───────────── 57~60 · 第 13 批(probe seed / ui33 / ui36 / pure;i182 / i183 / i187 / i190)─────────────
def b13j(fn, d=None, **sw):
    """第 13 批判定函式(回 [{項, 結果, got}])包成 R.run 吃的形狀;d = 那一趟 probe 落檔夾(b13_*.json 換成它的)。"""
    if d is not None:
        for k, nm in (('SEED', 'b13_seed.json'), ('UI33', 'b13_ui33.json'), ('UI36', 'b13_ui36.json'), ('PURE', 'b13_pure.json')):
            p = os.path.join(d, nm)
            if os.path.exists(p) and k not in sw:
                sw[k] = json.load(io.open(p, encoding='utf-8'))
    with R.swap(B13, **sw):
        return R.run(lambda: ([(x['項'], x['結果'], x['got']) for x in fn()], ''))


def seed_base():
    """seed 基線:HEAD 樹複本上重灌 C879-STD(沙盒),寫 state(seed 庫、母體 id)到 b06\\seed_base\\b13_state.json;樹留著給後面那幾趟當 root 用不到(各趟自己的樹)。"""
    return run_probe('acc_032_recheck_b13_probe', 'seg_seed', 'seed_base',
                     extra=(lambda d, t: 'STATE=' + os.path.join(d, 'b13_state.json'), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
                            lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')))


def state_for(d, t):
    """那一趟用的 state:seed 基線那一份,root 換成這一趟的樹。"""
    sb, _, _ = seed_base()
    s = json.load(io.open(os.path.join(sb, 'b13_state.json'), encoding='utf-8'))
    s['root'] = t
    p = os.path.join(d, 'b13_state.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(s, ensure_ascii=False))
    return 'STATE=' + p


def tools_copy(tag, edits=()):
    """第 13 批 probe 要的五支量表原檔拷一份(9_待刪\\redrun\\b06\\src_<tag>\\),在受測的那一支上改;回 (夾, 造上去)。"""
    d = box('src_' + tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    for f in B13_TOOLS:
        shutil.copyfile(os.path.join(SRC_TOOLS, f), os.path.join(d, f))
    made = [R.edit(os.path.join(d, f), a, b) for f, a, b in edits]
    return d, (made[0] if made else '原樣')


def b13probe(fn, tag, mutate=None, src_tools=None):
    ex = [lambda d, t: state_for(d, t), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'), lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')]
    if src_tools:
        ex.append('SRC_TOOLS=' + src_tools)
    return run_probe('acc_032_recheck_b13_probe', fn, tag, mutate=mutate, extra=ex)


# 57 · 33-3(劇本:打錯 → 紅框 → 同一格改對 → 存 → 庫裡是新值)
NOTNUM = ("        raise IeInputError('%s 必須是數字（實得 %r）' % (seg, v),\n                           'err.mp.notnumber', {'f': seg, 'v': v, 'fk': field_key})",
          "        return None")
NEG = ("    if f < 0:\n        raise IeInputError('%s 不可為負（實得 %s）' % (seg, f),", "    if f < 0 or f > 1:\n        raise IeInputError('%s 不可為負（實得 %s）' % (seg, f),")
BADCLS = ("      if(el){ el.classList.add('bad'); el.focus(); return; }", "      if(el){ el.focus(); return; }")
NOLAY = ("    if(bv) row.base_row_version=bv;\n    rows.push(row);", "    if(bv) row.base_row_version=bv;\n    delete row.layers_per_cut;\n    rows.push(row);")
NOSTORE = ("        for k, v in vals.items():\n            sets.append('%s=?' % k); args.append(v)\n        args += [user or '', row['id']]",
           "        for k, v in vals.items():\n            if k == 'layers_per_cut':\n                continue\n            sets.append('%s=?' % k); args.append(v)\n        args += [user or '', row['id']]")


def seg07():
    d0, _, _ = b13probe('seg_ui33', 'ui33_base')
    base = b13j(B13.i182, d0)
    out = []
    for tag, name, edits, idx in (
            ('u33_num', '① 打錯那一次 API 回 200(後端不擋非數字)', (DB,) + NOTNUM, [0]),
            ('u33_bad', '② 拿掉紅框(打錯之後那一格 className 不含 bad)', (ED,) + BADCLS, [1]),
            ('u33_ok', '③ 改對那一次 API 非 200(後端連正常值也擋)', (DB,) + NEG, [2]),
            ('u33_lay', '④ 改對那一次 payload 那一列不帶 layers_per_cut', (ED,) + NOLAY, [3]),
            ('u33_store', '⑤ 庫裡的值不是改對的那個值(後端不寫 layers_per_cut)', (DB,) + NOSTORE, [4])):
        d, made, rc = b13probe('seg_ui33', tag, mutate=edit_f(edits))
        out.append(R.dao(name, 'HEAD 樹複本 %s;沙盒站(seed 基線那一顆庫)+ `_c894_repro.py` 原樣跑' % edits[0], base, b13j(B13.i182, d), idx, made))
    for nm, why in (('② 紅框沒出現過卻照樣往下判過 ⇒ 必判沒測到', '病在量表判準'), ('③ 中途重整或換頁再改 ⇒ 必判不合', '病在量表走法'),
                    ('④ 只驗 ⑤ 就判過 ⇒ 必判不合', '病在量表判準'), ('⑤ 改看畫面不讀 sqlite ⇒ 必判不合', '病在量表讀法'), ('五條少一條合就判過 ⇒ 必判不合', '病在量表判準')):
        out.append(stuck(nm, '—', why + ' ⇒ 本道沒造'))
    return out, '基線 = seed 基線那一顆沙盒庫 + HEAD 樹複本跑 probe ui33(`_c894_repro.py` 原樣)'


# 58 · 34-2(只刪不修會長回來 / 表級閂 / 讀取端 / M046 在版本線上)
POST_NULL = ("        (int(row_id), int(post_op_id or 0), legacy_key or '', int(eolr), act, user or ''))",
             "        (int(row_id), (int(post_op_id) if post_op_id else None), legacy_key or '', int(eolr), act, user or ''))")


def nocheck_db():
    """5140 庫唯讀線上複本 → 9_待刪\\redrun\\b06\\db\\live_nocheck.db,model_ie_post_actual 重建成沒有 CHECK (post_op_id IS NOT NULL) 的那一版。"""
    d = box('db')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'live_nocheck.db')
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    c = sqlite3.connect(p)
    s.backup(c)
    s.close()
    sql = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='model_ie_post_actual'").fetchone()[0]
    new, n = re.subn(r',\s*CHECK \(post_op_id IS NOT NULL\)', '', sql)
    assert n == 1, '破壞造不上去:建表句裡 CHECK 那一段 %d 處' % n
    c.execute('PRAGMA foreign_keys=OFF')
    c.execute('ALTER TABLE model_ie_post_actual RENAME TO _redrun_old_pa')
    c.execute(new)
    c.execute('INSERT INTO model_ie_post_actual SELECT * FROM _redrun_old_pa')
    c.execute('DROP TABLE _redrun_old_pa')
    c.commit()
    left = c.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='model_ie_post_actual'").fetchone()[0]
    c.close()
    assert 'CHECK' not in left
    return p, ('CHECK (post_op_id IS NOT NULL)', '(拿掉;表重建,列原樣搬過去)')


def seg08():
    sb, _, _ = seed_base()
    base = b13j(B13.i183, sb)
    out = []
    p, made = nocheck_db()
    for tag, name, mut, idx in (
            ('seed_nocheck', '② 拿掉表級的閂(CHECK)後故意寫一列空的 ⇒ 必須被擋下那一格', None, [1]),
            ('seed_grow', '① 清完重複列後再存一次 ⇒ 重複列長回來(閂拿掉 + 寫入端改回寫 NULL)', edit_f((DB,) + POST_NULL), [0])):
        d, m2, rc = run_probe('acc_032_recheck_b13_probe', 'seg_seed', tag, mutate=mut,
                              extra=(lambda d, t: 'STATE=' + os.path.join(d, 'b13_state.json'), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
                                     lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out'), 'SRV_SRC=' + p))
        mm = made if mut is None else (made[0] + ' ⏎ ' + m2[0], made[1] + ' ⏎ ' + m2[1])
        out.append(R.dao(name, '5140 庫複本(9_待刪)重建 model_ie_post_actual 拿掉 CHECK 當 seed 的庫來源%s;probe seed 原樣重跑' % ('' if mut is None else ' + HEAD 樹複本 post_actual_set 改回寫 NULL'),
                         base, b13j(B13.i183, d), idx, mm))
    nrd = B13.DB.count("k = r[1] if r[1] else (r[2] or '')")
    rd = B13.DB.replace("k = r[1] if r[1] else (r[2] or '')", "k = r[2] or ''")
    assert rd != B13.DB
    out.append(R.dao('③ 動讀取端一行', '量表讀到的 HEAD database.py(記憶體內)讀取端那一句改成只看 legacy_key(那一句全檔 %d 處都換)' % nrd, base, b13j(B13.i183, sb, DB=rd), [2], '記憶體內改'))
    mp = os.path.join(box('db'), 'migrate_noM046.py')
    src = R.rd(B13.MIG)
    n = src.count("'id': 'M046'")
    io.open(mp, 'w', encoding='utf-8', newline='').write(src.replace("'id': 'M046'", "'id': 'M04x'"))
    out.append(R.dao('④ M046 不在版本線上', 'migrate.py 複本(9_待刪)M046 那一號改名 M04x(%d 處);同一支量表重判' % n, base, b13j(B13.i183, sb, MIG=mp), [3], 'M046 → M04x'))
    cleanup(mp)
    for nm, why in (('① 清完就量、沒有再存一次再數 ⇒ 必判不合', '病在量表時序'), ('③ 只驗讀取端那一格、不現查最小值 ⇒ 必判證不到不撞號', '病在量表讀法'),
                    ('④ 只看跑完 migration 不報錯就判過 ⇒ 必判不合', '病在量表判準')):
        out.append(stuck(nm, '—', why + ' ⇒ 本道沒造'))
    return out, '基線 = probe seed 在 HEAD 樹複本 + 5140 庫複本上重灌(本批 seed 基線那一趟);①② 的庫來源是拿掉閂的那一份複本'


# 59 · 36-4(比對器的對照規則;受測物 = `_c901_screen.py`)
ZERO_NULL = ('_c901_screen.py', "    if s in ('—', '-', ''):\n        return None\n    try:\n        return float(s)",
             "    if s in ('—', '-', '', '0'):\n        return None\n    try:\n        return float(s)")
TOL_EQ = ('_c901_screen.py', '        return abs(a - b) <= TOL * max(1.0, abs(a), abs(b))', '        return a == b')
TOL_WIDE = ('_c901_screen.py', 'TOL = 1e-9 ', 'TOL = 1e-2 ')
DISP_D = ('_c901_screen.py', "                        if (el['value'] or '').strip() != want:\n                            disp.append(",
          "                        if (el['value'] or '').strip() != want:\n                            D += 1\n                            disp.append(")


def seg09():
    d0, _, _ = b13probe('seg_pure', 'pure_base', src_tools=tools_copy('base')[0])
    base = b13j(B13.i187, d0)
    out = []
    for tag, name, ed, idx in (
            ('zero', '① 比對器把 0 也判成等於破折號 / 空格(null)', ZERO_NULL, [0]),
            ('toleq', '② 拿掉相對誤差 <= 1e-9(改成完全相等)', TOL_EQ, [1]),
            ('tolwide', '② 容差放大到差在第三位也判相同(1e-9 → 1e-2)', TOL_WIDE, [1]),
            ('dispd', '③ 把【顯示不一致】那個數字併進 D', DISP_D, [2])):
        st, made = tools_copy(tag, (ed,))
        d, _, _ = b13probe('seg_pure', 'pure_' + tag, src_tools=st)
        out.append(R.dao(name, '`3_過程\\工具\\_c901_screen.py` 複本(9_待刪)改一處;probe pure 原樣用它跑', base, b13j(B13.i187, d), idx, made))
        cleanup(st)
    out.append(stuck('① 只驗對 null 判相同那一格 ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造'))
    out.append(stuck('③ 顯示字面沒有另記一格 ⇒ 必判不合', '—', '病在量表落檔 ⇒ 本道沒造'))
    return out, '受測物 = 比對器 `_c901_screen.py`(36-4 規的是它的對照規則);病下在它的複本上,原檔不動'


# 60 · 36-11-1(站沒錯 / 尺沒錯 / 母體定義)
GPOS = 'if(gi.pos>0) return;'
UNSEEN_S = ('_c901_screen.py', "                if hit is None:\n                    _bump(cd['nature'], '量不到')",
            "                if hit is None:\n                    S += 1\n                    continue\n                    _bump(cd['nature'], '量不到')")


def seg10():
    sb, _, _ = seed_base()
    d0, _, _ = b13probe('seg_ui36', 'ui36_base')
    dp0, _, _ = b13probe('seg_pure', 'pure_base', src_tools=tools_copy('base')[0])
    base = b13j(B13.i190, d0, PURE=json.load(io.open(os.path.join(dp0, 'b13_pure.json'), encoding='utf-8')))
    out = []
    n = B13.ED.count(GPOS)
    out.append(R.dao('① 拿掉產品碼那一句 if(gi.pos>0) return ⇒ 現撈那一格', '量表讀到的 HEAD ie_model_edit.html(記憶體內)那一句拿掉(%d 處)' % n, base,
                     b13j(B13.i190, d0, ED=B13.ED.replace(GPOS, '', 1), PURE=base_pure(dp0)), [0], '記憶體內改'))
    d, made, rc = b13probe('seg_ui36', 'ui36_gpos', mutate=edit_f((ED, GPOS, '/*redrun*/')))
    out.append(R.dao('① 真畫面那兩格出現那個記號(樹複本拿掉那一句,量表現撈讀的仍是 HEAD 原碼)', 'HEAD 樹複本 ie_model_edit.html 那一句拿掉;沙盒站跑 probe ui36 原樣', base,
                     b13j(B13.i190, d, PURE=base_pure(dp0)), [0], made))
    st, made = tools_copy('unseen', (UNSEEN_S,))
    dp, _, _ = b13probe('seg_pure', 'pure_unseen', src_tools=st)
    out.append(R.dao('② 讓尺把命中 0 的那一格報成【相同】', '`_c901_screen.py` 複本(9_待刪)命中 0 那一路改記 S;probe pure 原樣用它跑', base,
                     b13j(B13.i190, d0, PURE=base_pure(dp)), [1], made))
    cleanup(st)
    sp = B13.SP
    k = sp.index('### 36-11-2 ')
    seg = sp[k:k + 3000]
    tgt = '合併群內各道的那一格 ★★**仍在母體裡**'
    out.append(R.dao('③ 母體定義沒寫【被合併掉的那幾格】算不算', '量表讀到的 10_SPEC(記憶體內)36-11-2 那一句拿掉(%d 處)' % seg.count(tgt), base,
                     b13j(B13.i190, d0, SP=sp[:k] + seg.replace(tgt, '(redrun 拿掉)', 1) + sp[k + 3000:], PURE=base_pure(dp0)), [2], '記憶體內改'))
    out.append(stuck('① 只讀碼推、沒有真畫面現查 ⇒ 必判不合', '—', '病在量表讀法 ⇒ 本道沒造(真畫面那一道上面有跑)'))
    out.append(stuck('② 站沒錯與尺沒錯只證一件就兩件都記過 ⇒ 必判不合', '—', '病在報告寫法 ⇒ 本道沒造'))
    return out, '基線 = probe ui36(seed 基線那一顆庫 + HEAD 樹複本)+ probe pure(比對器原樣複本)'


def base_pure(d):
    return json.load(io.open(os.path.join(d, 'b13_pure.json'), encoding='utf-8'))


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, True), 4: (seg04, True), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, True), 8: (seg08, True), 9: (seg09, True), 10: (seg10, True)}

if __name__ == '__main__':
    sys.exit(R.main(6, SEGS, sys.argv[1:]))
