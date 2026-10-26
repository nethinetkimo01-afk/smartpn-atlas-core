# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 4 批(第 31~40 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
量測借「查 · 已實作退回」第 5、6、7、9 批那幾支(acc_032_recheck_b05 / b06 / b07 / b09 的 segNN)。
要開瀏覽器的落檔(b05_dbl / b05_assign / b06_enter / b07_modal / b07_list)一律在 HEAD 樹複本(基線)與破壞過的樹複本上**重新量**
(tools\\redrun_probe.py 另起一個行程跑原 probe,樹與落檔夾換成 `9_待刪\\redrun\\b04\\<tag>\\`),不沿用舊落檔。
不開瀏覽器的(b06 seg14 庫掃描、b09 seg10~13 A/B 樹 + 子行程)在行程內跑,病下在 9_待刪 的庫複本 / 樹複本 / 文件複本 / 記憶體內的輸入上。
要開瀏覽器的段(31、32、33、35、36)經 heavy.py run 4 起。
用法:python tools\\redrun_b04.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import acc_032_recheck_b05 as B5        # noqa: E402
import acc_032_recheck_b06 as B6        # noqa: E402
import acc_032_recheck_b07 as B7        # noqa: E402
import acc_032_recheck_b09 as B9        # noqa: E402
import acc_032_recheck_b04 as B4        # noqa: E402

P, F, X = R.P, R.F, R.X
PY = sys.executable
CACHE = {}


def box(tag):
    return os.path.join(R.BOX, 'b04', tag)


def cleanup(*ps):
    for p in ps:
        if p and os.path.isdir(p):
            R.rmtree(p)
        elif p and os.path.isfile(p):
            os.remove(p)


def probe(mod, fn, tag, mutate=None, args=(), patch=None):
    """在 HEAD 樹複本(mutate 過)上另起一個行程跑原 probe / http 工具;同一趟同一 tag 只跑一次。回 (落檔夾, 造上去的實得)。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b04_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    if patch:
        env['REDRUN_PATCH'] = json.dumps(patch, ensure_ascii=False)
    a = [x.replace('<D>', d) for x in args]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_probe.py'), mod, fn, t, d] + a, env=env,
                       capture_output=True, encoding='utf-8', errors='replace', timeout=3000)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod, fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    cleanup(t)
    for x in os.listdir(d):                           # 工具 red_tree 拷出來的樹與沙盒庫,判定段用不到
        p = os.path.join(d, x)
        if os.path.isdir(p) and (x.startswith('b0') and ('_red_' in x or '_tree_' in x)):
            R.rmtree(p)
    CACHE[tag] = (d, made)
    return CACHE[tag]


def merge(tag, parts):
    """判定段要的幾份落檔放同一夾:parts = [(來源夾, 檔名)]。"""
    d = box('j_' + tag)
    os.makedirs(d, exist_ok=True)
    for src, name in parts:
        p = os.path.join(src, name)
        if os.path.exists(p):
            shutil.copyfile(p, os.path.join(d, name))
    return d


def judged(mod, fn, d, **kw):
    with R.swap(mod, BOX=d, **kw):
        return R.run(fn)


def edit_f(rel, old, new, count=1):
    return lambda t: R.edit(os.path.join(t, rel), old, new, count)


def stuck(name, how, why):
    """紅向欄寫的是【判準 / 量表本身】那一面(換判準、只量一半、母體寫死…):不是對受測物下病 ⇒ 不造,照實記 跑不了。"""
    return R.cant(name, how, why)


def hard_p(name, base, idx, why):
    """量表那一子項寫死 過(不看任何實得)⇒ 任何破壞都翻不了它 ⇒ 不翻紅(恆綠),照實記。"""
    got = base[0][idx][2][:300] if base[0] and idx < len(base[0]) else base[1]
    return {'道': name, '造法': '—(那一子項在量表原始碼裡寫死 P)', '造上去': '', '指定子項': [idx + 1], '判': R.NOFLIP,
            '理由': why, '各子項 基線→破壞後': None, '破壞後 指定子項實得': [got]}


# ───────────── 31 · SPEC §8-4-9(b05 seg07;瀏覽器 dbl)─────────────
DBL_ED = ("        mk.addEventListener('dblclick',ev=>{\n          ev.stopPropagation();\n          // ★帶",
          "        mk.addEventListener('dblclick_redrun',ev=>{\n          ev.stopPropagation();\n          // ★帶")
MROW = ("      h+='<tr class=\"mrow'+(mine?' mine':'')", "      h+='<tr class=\"mrowx'+(mine?' mine':'')")
EDITBTN = ('  <div id="msg" class="msg"></div>', '  <button id="redrun-edit" class="btn">編輯</button><div id="msg" class="msg"></div>')
H849 = r'^#+ ★*8-4-9 '
SEQROW = ("  let h='<tr data-zone=\"'+esc(z)+'\" data-seq=\"'+s+'\"'", "  let h='<tr data-zone=\"'+esc(z)+'\" data-sq=\"'+s+'\"'")


def seg01():
    d0, _ = probe('acc_032_recheck_b05_probe', 'dbl', 'dbl_base')
    base = judged(B5, B5.seg07, d0)
    out = []
    for tag, name, mut, idx in (
            ('dbl_noenter', '① editor 雙擊 model 那一格不進 /ie-edit(dblclick 監聽改名)', edit_f('ie_list.html', *DBL_ED), [0]),
            ('dbl_nomrow', '⑤ 對照組:總表清空(tr.mrow = 0)', edit_f('ie_list.html', *MROW), [4]),
            ('dbl_noseq', '⑥ 進去之後那一頁工序列 tr[data-zone][data-seq] = 0', edit_f('ie_model_edit.html', *SEQROW), [5])):
        d, made = probe('acc_032_recheck_b05_probe', 'dbl', tag, mutate=mut)
        out.append(R.dao(name, 'HEAD 樹複本:%s;四角色走殼雙擊(probe dbl 原樣)' % name, base, judged(B5, B5.seg07, d), idx, made))
    sp = R.spec_copy_sec('b04s31', H849, '已被 2026-09-28 取代', '(redrun 拿掉取代標)')
    with R.swap(B4, SPEC=sp):
        out.append(R.dao('②③④ 原判準已不再有效 ⇒ 照原文去判 ⇒ 必判口徑錯(10_SPEC 複本拿掉 8-4-9 的取代標)',
                         '10_SPEC.md 複本 8-4-9 節「已被 2026-09-28 取代」改掉 ⇒ 本節回到原文【manager / viewer / admin 不在 /ie-edit】;同一份落檔重判',
                         base, judged(B5, B5.seg07, d0), [1, 2, 3], '取代標拿掉'))
    cleanup(sp)
    out.append(stuck('⑦ 被擋那三個角色說得出為什麼(隨②③④一起看 8-4-23)', '—', '紅向欄逐字「這一條隨②③④一起看 8-4-23」⇒ 沒有自己的病,併在上一道'))
    out.append(stuck('⑧ 同輪 sha256 相同 = 0 已被 44-4-b 取代 ⇒ 照原文判 ⇒ 必判口徑錯', '—',
                     '要造【同輪兩張截圖相同】得改 probe 截圖那一步(量表),不是對受測物下病;取代標那一面 44-4-b 不在本條量測裡 ⇒ 本道沒造'))
    d, made = probe('acc_032_recheck_b05_probe', 'dbl', 'dbl_editbtn',
                    mutate=edit_f('ie_list.html', EDITBTN[0], EDITBTN[1]))
    out.append(B_anyflip('另:總表加一顆編輯鈕(本節【不設編輯按鈕】仍有效)', 'HEAD 樹複本 ie_list.html 在 #msg 前加一顆【編輯】鈕', base, judged(B5, B5.seg07, d)))
    return out, '基線用同一支 probe dbl 在 HEAD 樹複本上重量'


def B_anyflip(name, how, base, broken):
    if base[0] is None or broken[0] is None:
        return R.cant(name, how, '量測程式例外:%s' % (base[1] or broken[1]))
    fl = [i + 1 for i, s in enumerate(base[0]) if s[1] == P and i < len(broken[0]) and broken[0][i][1] == F]
    return {'道': name + '(本條驗收欄沒有直接對應的子項,照跑全部子項)', '造法': how, '造上去': how, '指定子項': ['任一'],
            '判': R.OK if fl else R.NOFLIP, '理由': '翻成不合的子項 %s' % (fl or '無 ⇒ 本條驗收看不到這種病'),
            '各子項 基線→破壞後': R.flips(base, broken), '破壞後 指定子項實得': []}


# ───────────── 32 · SPEC §8-4-10-a(b05 seg08;瀏覽器 assign)─────────────
UNA = "    UNASSIGNED = (sheet.assigned_to_me === false);"
BAR = "      ab.style.display = UNASSIGNED ? '' : 'none';"


def seg02():
    d0, _ = probe('acc_032_recheck_b05_probe', 'assign', 'as_base')
    base = judged(B5, B5.seg08, d0)
    out = []
    for tag, name, mut, idx in (
            ('as_nohide', '① UNASSIGNED 不藏 E(甲顆 E 鈕 > 0 或可打字資料格 > 0)', edit_f('ie_model_edit.html', UNA, "    UNASSIGNED = false;"), [1]),
            ('as_allhide', '② 乙顆 E 鈕 = 0 或可打字資料格 = 0', edit_f('ie_model_edit.html', UNA, "    UNASSIGNED = true;"), [2]),
            ('as_nobar', '③ 甲顆未分派橫幅 = 0', edit_f('ie_model_edit.html', BAR, "      ab.style.display = 'none';"), [1])):
        d, made = probe('acc_032_recheck_b05_probe', 'assign', tag, mutate=mut)
        out.append(R.dao(name, 'HEAD 樹複本 ie_model_edit.html:%s;editor 開甲 / 乙兩顆(probe assign 原樣)' % name, base, judged(B5, B5.seg08, d), idx, made))
    why = '母體由 probe assign 用產品 API 與產品走法(user_is_assigned_model 那條 SQL)現撈;要造這一道得改量表的造母體步驟,不是對受測物下病 ⇒ 本道沒造'
    out.append(stuck('④ 母體照抄條文舊號碼(14、3 / 5 / 7 / 8)不現撈 ⇒ 必判不算數', '—', why))
    out.append(stuck('⑤ 甲乙任一顆是正在送審的、或撈不到有分派的那一顆 ⇒ 必判母體不成立', '—', why))
    out.append(stuck('⑥ 母體挑法另寫一套 SQL ⇒ 必判不合', '—', why))
    out.append(stuck('⑦ 判準 04 / 02 / 03 被改寫成【E 可以是假】讓甲顆過 ⇒ 必判不合', '—',
                     '判準 04 / 02 / 03 是另一份驗收(editor 在 /ie-edit 上 E = 真)的判準,不在本條量測(b05 seg08)裡;要造得改那份判準本身(量表),不是對受測物下病 ⇒ 本道沒造'))
    return out, '基線用同一支 probe assign 在 HEAD 樹複本上重量'


# ───────────── 33 · SPEC §8-4-23(b06 seg06;瀏覽器 enter + enter:RO)─────────────
RO_LINE = "    READONLY = !me.user || !['data_entry'].includes(me.user.role);"
ENTER = ("const CAN_ENTER_EDIT = ()=> ['admin','manager','data_entry','read_only','agent'].includes(ME.role);",
         "const CAN_ENTER_EDIT = ()=> ['admin','manager','data_entry','agent'].includes(ME.role);")
SAVE_NOWRITE = ("    fault_at = d.get('fault_at') if os.environ.get('ATLAS_ALLOW_FAULT_INJECT') == '1' else None\n    return _ie_write_result(",
                "    fault_at = d.get('fault_at') if os.environ.get('ATLAS_ALLOW_FAULT_INJECT') == '1' else None\n    return jsonify({'ok': True}) if True else _ie_write_result(")
PUT_GATE = ("    err = _require_ie_editor()\n    if err: return err\n    # ★F-032：角色對了還不夠，還要**這個 Model 有派給你**（見 `_require_model_assigned`）。\n"
            "    err = _require_model_assigned(model_id)\n    if err: return err\n    d = request.get_json(force=True) or {}\n    u = _auth_user() or {}\n"
            "    return _ie_write_result(db.upsert_model_ie_row(",
            "    d = request.get_json(force=True) or {}\n    u = _auth_user() or {}\n    return _ie_write_result(db.upsert_model_ie_row(")
HIDE3 = ("    if(sv3_) sv3_.remove();", "    if(sv3_) sv3_.style.display='none';")


def enter6(tag, mut=None, ro=False):
    """b06 seg06 要 b06_enter.json + b06_enter_RO.json 同一夾。ro=False ⇒ RO 那份沿用基線那一趟(本道不重量 RO,只重量 enter)。"""
    d1, made = probe('acc_032_recheck_b06_probe', 'enter', 'en_' + tag, mutate=mut)
    if ro:
        d2, _ = probe('acc_032_recheck_b06_probe', 'enter:RO', 'enro_' + tag, mutate=mut)
    else:
        d2, _ = probe('acc_032_recheck_b06_probe', 'enter:RO', 'enro_base')
    return merge('en_' + tag, [(d1, 'b06_enter.json'), (d2, 'b06_enter_RO.json')]), made


def seg03():
    d0, _ = enter6('base', ro=True)
    base = judged(B6, B6.seg06, d0)
    out = []
    for tag, name, mut, idx in (
            ('noview', '① viewer 在總表雙擊後進不到 /ie-edit(CAN_ENTER_EDIT 拿掉 read_only)', edit_f('ie_list.html', *ENTER), [0]),
            ('noseq', '② 活性:/ie-edit 工序列 tr[data-zone][data-seq] = 0', edit_f('ie_model_edit.html', *SEQROW), [1]),
            ('nomrow', '③ 對照組:總表 tr.mrow = 0', edit_f('ie_list.html', *MROW), [2]),
            ('nowrite', '④ editor 存檔端點回 200 但不寫 DB', edit_f('flask_backend/app.py', *SAVE_NOWRITE), [3]),
            ('rodrop', '⑤ 三角色身上把 READONLY 那一行拿掉(C-1240 逐字的紅向)', edit_f('ie_model_edit.html', RO_LINE, '    READONLY = false;'), [4, 5]),
            ('hide3', '⑤㈡ 三顆鈕改成 display:none(節點數 1)', edit_f('ie_model_edit.html', *HIDE3), [5]),
            ('putopen', '⑤㈢ 直打 IE 寫入端點對三角色回 200', edit_f('flask_backend/app.py', *PUT_GATE), [6])):
        d, made = enter6(tag, mut)
        out.append(R.dao(name, 'HEAD 樹複本:%s;四角色走殼雙擊 + editor 存檔 + 三角色直打(probe enter 原樣;RO 那一份沿用基線)' % name,
                         base, judged(B6, B6.seg06, d), idx, made))
    out.append(stuck('⑥ 把 ⑤ 套到 editor 身上而判不合 ⇒ 必判母體切錯(C-1240)', '—', '要造得改量表 ⑤ 的母體(角色清單),不是對受測物下病 ⇒ 本道沒造'))
    out.append(stuck('⑤㈠ / ⑤㈡ 母體寫死是哪一顆、或某角色現撈 0 顆卻判過 ⇒ 必判不算數(C-1241)', '—', '同上:母體由 probe enter 現撈,要造得改量表 ⇒ 本道沒造'))
    out.append(stuck('⑦ ⑤㈢ 母體扣掉 grid 空的那幾顆 ⇒ 必判不合', '—', '同上 ⇒ 本道沒造'))
    out.append(stuck('⑧ C-1242:凍結對照那一顆挑到第 1 關或第 6 關的母體 ⇒ 必記母體相撞', '—', '凍結對照那一顆不在本條量測(b06 seg06 / probe enter)裡;要造得另寫量表 ⇒ 本道沒造'))
    out.append(stuck('⑨ 改了 ⑤ 三層的任一個門檻來讓它過 ⇒ 必判改判準讓它過', '—', '病在量表的判準(門檻),不是受測物 ⇒ 本道沒造'))
    sp = R.spec_copy_sec('b04s33', H849, '已被 2026-09-28 取代', '(redrun 拿掉取代標)')
    with R.swap(B4, SPEC=sp):
        out.append(B_anyflip('⑨ 8-4-9 原處的取代標被拿掉 ⇒ 必紅', '10_SPEC.md 複本 8-4-9 取代標拿掉;同一份落檔重判', base, judged(B6, B6.seg06, d0)))
    cleanup(sp)
    out.append(stuck('⑩ 同輪四張截圖任兩張 sha256 相同 ⇒ ⑥ 必紅', '—', '要造兩張相同截圖得改 probe 截圖那一步(量表),不是對受測物下病 ⇒ 本道沒造'))
    return out, '基線 = 同一支 probe enter / enter:RO 在 HEAD 樹複本上重量;破壞各道只重量 enter,C-1240 紅向子項那一份(b06_enter_RO.json)沿用基線那一趟'


# ───────────── 34 · SPEC §13-4-2(b06 seg14;庫複本掃描,不開瀏覽器)─────────────
def live_mut(tag, sqls):
    """5140 station.db 唯讀線上複本拷進 9_待刪\\redrun\\b04\\,在複本上下病;回複本路徑(量表的 LIVE 換成它)。"""
    d = box('db')
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'live_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    c = sqlite3.connect(p)
    s.backup(c)
    s.close()
    for q in sqls:
        c.execute(q)
    c.commit()
    c.close()
    return p


def seg04():
    wd = box('s34')
    os.makedirs(wd, exist_ok=True)
    with R.swap(B6, BOX=wd):
        base = R.run(B6.seg14)
        out = []
        for tag, name, sqls, idx in (
                ('month', '① 任一張 IE 表加一個 month 欄', ['ALTER TABLE model_ie_stage ADD COLUMN month TEXT'], [0]),
                ('stagemon', '② 改版紀錄記一筆【因為換月而改版】', ["UPDATE model_ie_stage SET stage_name='2026-11 月版' WHERE id=(SELECT MIN(id) FROM model_ie_stage)"], [1]),
                ('vermon', '② ie_version 加月份欄', ['ALTER TABLE ie_version ADD COLUMN yyyymm TEXT'], [1]),
                ('flag', '③ 任一張 IE 表加一個記【勾選移出】的布林旗標', ['ALTER TABLE model_ie_stage ADD COLUMN moved_out INTEGER'], [2])):
            p = live_mut(tag, sqls)
            with R.swap(B6, LIVE=p):
                out.append(R.dao(name, '5140 庫唯讀複本 → 9_待刪 複本上 %s;同一支量表重跑' % '; '.join(sqls), base, R.run(B6.seg14), idx, sqls[0][:60]))
            cleanup(p)
        with R.swap(B6, r1=lambda c, tabs: []):
            out.append(R.dao('④ 三案任一案沒翻紅 ⇒ 必判尺死了(① 那把尺弄死:month / yyyymm 一律查不到)', '量表的 r1(記憶體內)換成恆回空清單;庫原樣',
                             base, R.run(B6.seg14), [3], 'r1 → 恆空'))
    return out, '④ 陰性對照(一字不改 ⇒ 翻 0)就是基線那一趟的 ④'


# ───────────── 35 · SPEC §14-2-b(b07 seg05;瀏覽器 modal)─────────────
NEG_A = "  return document.querySelectorAll('tr[data-zone=\"'+cssq(z)+'\"][data-seq]:not([data-newrow])').length;"
NEG_B = "  return document.querySelectorAll('tr[data-zone=\"'+cssq(z)+'\"][data-seq]').length;"
NEG_P1 = "  return document.querySelectorAll('tr[data-zone=\"'+cssq(z)+'\"][data-seq]:not([data-newrow])').length+1;"
MSG = ("n:r.inserted, a:r.before,", "n:r.inserted, a:r.before+1,")


def modal7(tag, mut=None):
    d1, made = probe('acc_032_recheck_b07_probe', 'modal', 'mo_' + tag, mutate=mut)
    d2, _ = probe('acc_032_recheck_b07_probe', 'modal:NEG', 'mo_neg_base')
    return merge('mo_' + tag, [(d1, 'b07_modal_main.json'), (d2, 'b07_modal_NEG.json')]), made


def seg05():
    d0, _ = modal7('base')
    base = judged(B7, B7.seg05, d0)
    out = []
    d, made = modal7('neg', edit_f('ie_model_edit.html', NEG_A, NEG_B))
    out.append(R.dao('④ 陰性對照:算 N 的那一支改回【連常駐空白新增列一起數】⇒ ①②③ 必翻紅', 'HEAD 樹複本 ie_model_edit.html 算 N 那一行拿掉 :not([data-newrow]);editor 真畫面開 modal + 執行匯入',
                     base, judged(B7, B7.seg05, d), [0, 1, 2], made))
    d, made = modal7('p1', edit_f('ie_model_edit.html', NEG_A, NEG_P1))
    b2 = judged(B7, B7.seg05, d)
    out.append(R.dao('① X ≥ 1 的分區 N 多算 1 道', 'HEAD 樹複本 ie_model_edit.html 算 N 那一行 +1', base, b2, [0], made))
    out.append(R.dao('② X = 0 的分區 N 顯示 1', '同上一道那一趟(算 N +1 ⇒ X = 0 的分區 N = 1)', base, b2, [1], made))
    d, made = modal7('msg', edit_f('ie_model_edit.html', *MSG))
    out.append(R.dao('③ 【執行匯入】後訊息的 X → X+Y 與 ① 的 N 對不上', 'HEAD 樹複本 ie_model_edit.html 匯入訊息的 a 改 r.before+1', base, judged(B7, B7.seg05, d), [2], made))
    out.append(stuck('① 改用別的口徑數 ⇒ 必判不算數', '—', '病在量表的口徑(畫面列數怎麼數),不是受測物 ⇒ 本道沒造'))
    return out, '基線 = 同一支 probe modal 在 HEAD 樹複本上重量;④ 子項讀的 b07_modal_NEG.json 各道沿用基線那一趟(NEG 樹複本)'


# ───────────── 36 · SPEC §14-4(b07 seg06;HTTP 層 + 瀏覽器 list)─────────────
HC2 = ("            if gid_map:\n                qm = ','.join('?' * len(gid_map))", "            if False and gid_map:\n                qm = ','.join('?' * len(gid_map))")


def h7(tag, mut=None, case=None):
    name = 'b07_http_%s.json' % (case or 'main')
    return probe('acc_032_recheck_b07_http', 'main', 'h7_' + tag, mutate=mut, args=['--out', '<D>\\' + name] + (['--patch', case] if case else []))


def seg06():
    dm, _ = h7('main')
    di, _ = h7('idmap', case='IDMAP')
    dl, _ = probe('acc_032_recheck_b07_probe', 'listp', 'li_base')
    d0 = merge('s36_base', [(dm, 'b07_http_main.json'), (di, 'b07_http_IDMAP.json'), (dl, 'b07_list.json')])
    base = judged(B7, B7.seg06, d0)
    out = []
    for tag, name, rel, a, b in (
            ('idmapmain', '③ 對照組:把 id_map 那一段停掉一次再另存 ⇒ ②㈡㈠ 必翻不合', 'flask_backend/database.py',
             "(gid_map[h['group_id']], h['eolr'], h['headcount'],", "(h['group_id'], h['eolr'], h['headcount'],"),
            ('hc2', '②㈠ 另存只複製兩張表(headcount 不複製)⇒ +0', 'flask_backend/database.py', HC2[0], HC2[1])):
        d, made = h7(tag, mut=edit_f(rel, a, b))
        dj = merge('s36_' + tag, [(d, 'b07_http_main.json'), (di, 'b07_http_IDMAP.json'), (dl, 'b07_list.json')])
        out.append(R.dao(name, 'HEAD 樹複本 %s:%s;http 工具 main 原樣重跑(IDMAP / list 那兩份沿用基線)' % (rel, name), base, judged(B7, B7.seg06, dj), [1], made))
    out.append(stuck('②㈡ 新版任一列 group_id 仍指舊 id', '—', '產品碼裡讓 group_id 指舊 id 的唯一寫法就是停掉 gid_map 對應 = 上面 ③ 對照組那一道(同一顆病),不另造'))
    out.append(stuck('②㈢ 庫裡群組空了而畫面上群組還在 / 只量庫不看畫面', '—', '要造【畫面有、庫空】得讓畫面讀快取而不讀庫,產品碼沒有這條路可下單一破壞;只量庫是量表那一面 ⇒ 本道沒造'))
    out.append(hard_p('① 五步那一段另立一個數字當判準 ⇒ 必判立了第二把尺', base, 0, '量表 ① 子項寫死 P(不讀任何實得,只寫「引 14-2 / 14-3」)⇒ 任何破壞都翻不了 ⇒ 恆綠'))
    out.append(hard_p('④ 驗收報告任一件只寫【存檔成功】沒有 N → 2N ⇒ 必判不算過', base, 3, '量表 ④ 子項寫死 P(不讀報告內容)⇒ 任何破壞都翻不了 ⇒ 恆綠'))
    return out, '基線 = http 工具 main / IDMAP + probe list 在 HEAD 樹複本上重量'


# ───────────── 37~40 · SPEC §22-4-a / 22-5 / 23-1 / 23-2(b09 seg10~13;A/B 樹 + 子行程,不開瀏覽器)─────────────
def mtree(sha, tag, rel, old, new, count=1):
    """b09 的 git archive 樹(T0 / T1 / HEAD)拷一份進 9_待刪\\redrun\\b04\\,在複本上下病;回 (樹路徑, 造上去)。"""
    src = B9.tree(sha)
    t = box('t_' + tag)
    if os.path.isdir(t):
        R.rmtree(t)
    shutil.copytree(src, t)
    made = R.edit(os.path.join(t, rel), old, new, count)
    return t, made


def b9(fn, **kw):
    with R.swap(B9, **kw):
        return R.run(fn)


KZ_DATA = ("    if (segment, z) in ZONE_ALIAS:\n        return True\n    return False",
           "    if (segment, z) in ZONE_ALIAS:\n        return True\n    try:\n        return z in (ie_zones_for(segment) or [])\n    except Exception:\n        return False")
KZ_OLD4 = ("    if z in (ZONES_FALLBACK.get(segment) or []):\n        return True\n    # ★★D-2",
           "    if z in (ZONES_FALLBACK.get(segment) or []):\n        return True\n    if z in ('主流', '支流', '成型主區', '成型'):\n        return True\n    # ★★D-2")
GZ_MAIN = ("        return out\n\n    base = _zone_cols_base(segment, zone)",
           "        return out[:-1] if (zone or '').strip() == '針車主流' else out\n\n    base = _zone_cols_base(segment, zone)")
DB = 'flask_backend/database.py'


def seg07():
    base = R.run(B9.seg10)
    out = []
    tb, made = mtree(B9.T1, 's37_b', DB, *KZ_DATA)
    out.append(R.dao('① B_有列 假分區仍 True / 仍 8 欄', 'B(fc74882)樹複本 known_zone 接回【讀舊表】那條路;同一支量表 ab4 重跑', base, b9(B9.seg10, T1=tb), [0], made))
    cleanup(tb)
    ta, made = mtree(B9.T0, 's37_a', DB, *KZ_OLD4)
    out.append(R.dao('② A_空表 那一直行舊名是 True', 'A(5d6fadb)樹複本 known_zone 加一句四個舊名一律 True', base, b9(B9.seg10, T0=ta), [1], made))
    cleanup(ta)
    tb, made = mtree(B9.T1, 's37_c', DB, *GZ_MAIN)
    out.append(R.dao('③ 針車主流 ≠ 8 欄(常路被改壞)', 'B 樹複本 get_zone_cols 對針車主流少回一欄', base, b9(B9.seg10, T1=tb), [2], made))
    cleanup(tb)
    out.append(stuck('② 只橫著讀 ①、沒有直著讀 ② ⇒ 必判判不出本節做到沒有', '—', '病在量表讀法,不是受測物 ⇒ 本道沒造'))
    out.append(stuck('三個方向分三趟各量一個 ⇒ 必判不合(要同一趟落檔)', '—', '病在量表落檔方式,不是受測物 ⇒ 本道沒造'))
    return out, 'A / B = 5d6fadb / fc74882 的 git archive 樹(b09 快取)拷進 9_待刪 下病;庫 = 5140 線上複本'


IZ = ("    return jsonify({'ok': True, 'segment': seg, 'zones': db.ie_zones_for(seg)})",
      "    return jsonify({'ok': True, 'segment': seg, 'zones': db.ie_zones_for(seg) + ['redrun']})")
SRC = ("    if zs:\n        return zs, 'db'\n    return list(ZONES_FALLBACK.get(seg, [])), 'fallback'",
       "    if zs:\n        return zs, 'dbx'\n    return list(ZONES_FALLBACK.get(seg, [])), 'fallback'")
SHEETZ = ("            'divisor': div, 'zones': out,", "            'divisor': div, 'zones': out[:-1],")
S11B = ("    for nm, sha in (('A', T0), ('B', T1)):\n        for st, sd in", "    for nm, sha in (('A', T0), ('B', REDRUN_TB)):\n        for st, sd in")


def seg08():
    base = R.run(B9.seg11)
    g11 = R.patched(B9.seg11, [S11B])
    out = []
    for tag, name, rel, a, b, idx in (
            ('iz', '① B 的 /api/ie_zones 回的分區多一個(A/B 四格不同)', 'flask_backend/app.py', IZ[0], IZ[1], [0]),
            ('src', '② B 的 ie_zones_with_source() source 那一格不同', DB, SRC[0], SRC[1], [1]),
            ('sheet', '③ B 的 get_model_ie_sheet() 回的分區少一個(頁面口徑 / 函式口徑 A/B 不同)', DB, SHEETZ[0], SHEETZ[1], [2])):
        tb, made = mtree(B9.T1, 's38_' + tag, rel, a, b)
        B9.REDRUN_TB = tb
        out.append(R.dao(name, 'B(fc74882)樹複本 %s;量表 B 那一趟改跑這顆樹(A 照舊)' % rel, base, R.run(g11), idx, made))
        cleanup(tb)
    gp = os.path.join(box('s38'), '07_GAP.md')
    os.makedirs(os.path.dirname(gp), exist_ok=True)
    g = B9.gap()
    i80 = g.find('| **G-80** |')
    blk = g[i80:i80 + 30000]
    n6 = blk.count('R-6')
    io.open(gp, 'w', encoding='utf-8', newline='').write(g[:i80] + blk.replace('R-6', 'R-x') + g[i80 + 30000:])
    out.append(R.dao('④ 07_GAP 複本拿掉 R-6', '3_過程\\07_GAP.md 複本 G-80 那一段 R-6 → R-x(%d 處)' % n6, base, b9(B9.seg11, GAP=gp), [3], 'R-6 → R-x × %d' % n6))
    cleanup(gp)
    for nm in ('② 兩件只驗一件 ⇒ 必判不合', '③ 只量一個口徑 ⇒ 必判量不到這一句', '③ 寫成【頁面看到的東西變了】⇒ 必判不合'):
        out.append(stuck(nm, '—', '病在量表 / 報告寫法,不是受測物 ⇒ 本道沒造'))
    return out, 'B 樹複本由 b09 快取的 fc74882 git archive 樹拷出;numstat 照舊讀 git(那一格的病見第 39 條 ①)'


def gz_move(src):
    """get_zone_cols:那兩行(if not ie_excel_ok(): return None)搬到 z0 = … 之後。"""
    a, b, body, _ = B9.func_span(src, 'get_zone_cols')
    g = "    if not ie_excel_ok():\n        return None\n"
    z = "    z0 = (zone or '').strip()\n"
    assert body.count(g) == 1 and body.count(z) == 1, '破壞造不上去:get_zone_cols 錨點 %d / %d' % (body.count(g), body.count(z))
    nb = body.replace(g, '', 1).replace(z, z + g, 1)
    return src.replace(body, nb, 1)


def in_func(src, fn, old, new):
    a, b, body, _ = B9.func_span(src, fn)
    assert body.count(old) == 1, '破壞造不上去:%s 裡「%s」%d 處' % (fn, old[:40], body.count(old))
    return src.replace(body, body.replace(old, new, 1), 1)


def seg09():
    base = R.run(B9.seg12)
    out = []
    og, op = B9.git, B9.prod
    ns_cmd = ('show', '--numstat', '--format=', B9.T2)

    def g40(*a, raw=False):
        return (0, '40\t1\tflask_backend/database.py\n') if a == ns_cmd else og(*a, raw=raw)
    out.append(R.dao('① numstat 刪那一格 > 0(【只加不改】不成立)', 'C-830(eba42de)的 numstat 輸入(記憶體內)40 / 0 → 40 / 1;git 庫不動', base, b9(B9.seg12, git=g40), [0], '40/0 → 40/1'))
    src = op(DB)
    for name, how, fn, idx in (
            ('② get_zone_cols() 那兩行移到 z0 = … 之後', '量表讀的 HEAD database.py(記憶體內)那兩行搬到 z0 之後', gz_move, [1]),
            ('③ screen_cols() 自己加一道守衛(可執行行數 ≠ 0)', '量表讀的 HEAD database.py(記憶體內)screen_cols 開頭加 if not ie_excel_ok(): return None',
             lambda s: s.replace('def screen_cols(segment, zone):\n', 'def screen_cols(segment, zone):\n    if not ie_excel_ok():\n        return None\n', 1), [2]),
            ('④ _stage_cells() 丟別的型別(RuntimeError → ValueError)', '量表讀的 HEAD database.py(記憶體內)_stage_cells 那一句改 ValueError',
             lambda s: in_func(s, '_stage_cells', '        raise RuntimeError(', '        raise ValueError('), [3])):
        ms = fn(src)
        assert ms != src, '破壞造不上去:%s' % name
        out.append(R.dao(name, how, base, b9(B9.seg12, prod=lambda rel, ms=ms: ms if rel == DB else op(rel)), idx, '記憶體內改'))
    ms = '# redrun 行號漂一行\n' + src
    drift = b9(B9.seg12, prod=lambda rel: ms if rel == DB else op(rel))
    stay = drift[0] is not None and all(s[1] == P for s in drift[0])
    out.append({'道': '⑤ 前面插一行讓三處行號漂、內容位置不變 ⇒ 不得判不合(反向:應該不翻)', '造法': '量表讀的 HEAD database.py(記憶體內)檔頭插一行註解',
                '造上去': '+1 行', '指定子項': [1, 2, 3, 4, 5], '判': R.OK if stay else R.NOFLIP,
                '理由': '行號漂之後五個子項 %s ⇒ %s' % ([s[1] for s in drift[0]] if drift[0] else drift[1], '判準沒有被行號騙到(這一道要的就是不翻)' if stay else '只因行號漂就翻 = 判準錯'),
                '各子項 基線→破壞後': R.flips(base, drift), '破壞後 指定子項實得': []})
    for nm in ('① 只比加 40 ⇒ 必判量不到', '② 只驗那兩行在 ⇒ 必判不合', '⑤ 只因行號對不上就判不合 ⇒ 必判判準錯'):
        out.append(stuck(nm, '—', '病在量表讀法,不是受測物 ⇒ 本道沒造(⑤ 的反向那一道上面有跑)'))
    return out, '①:git 庫一個字都不動(不碰 .git),病下在量表讀到的 numstat 字串上;②~⑤:病下在量表讀到的 database.py 文字上(記憶體內),產品樹不動'


ZB = ("def _zone_cols_base(segment, zone):\n", "def _zone_cols_base(segment, zone):\n    if (zone or '').strip() == '水蜘蛛':\n        return None\n")
S13H = ("    R, _, _, _ = run(head(), 's13', {'gzc': five}, excel=True)", "    R, _, _, _ = run(REDRUN_TB, 's13', {'gzc': five}, excel=True)")
S13E = ("    env = rd(os.path.join(DC, '1_規格', '08_環境與已知限制.md'))", "    env = rd(REDRUN_ENV)")


def seg10():
    base = R.run(B9.seg13)
    out = []
    op = B9.prod
    src = op(DB)
    ms = in_func(src, 'get_zone_cols', '    if not ie_excel_ok():', '    if zone not in _XLS.EXCEL_ZONE_COLS:')
    out.append(R.dao('① get_zone_cols() 守衛條件改成【這個分區不在 Excel 上】', '量表讀的 HEAD database.py(記憶體內)get_zone_cols 守衛換條件', base,
                     b9(B9.seg13, prod=lambda rel: ms if rel == DB else op(rel)), [0], '記憶體內改'))
    tb, made = mtree(B9.head(), 's40_ws', DB, *ZB)
    B9.REDRUN_TB = tb
    out.append(R.dao('② Excel 在、水蜘蛛 _zone_cols_base() 回 None(範圍溢出)', 'HEAD 樹複本 _zone_cols_base 對水蜘蛛回 None;量表 ② 那一趟改跑這顆樹', base, R.run(R.patched(B9.seg13, [S13H])), [1], made))
    cleanup(tb)
    ep = os.path.join(box('s40'), '08_環境與已知限制.md')
    os.makedirs(os.path.dirname(ep), exist_ok=True)
    env = B9.rd(os.path.join(B9.DC, '1_規格', '08_環境與已知限制.md'))
    n = env.count('10,295')
    io.open(ep, 'w', encoding='utf-8', newline='').write(env.replace('10,295', '10,2x5'))
    B9.REDRUN_ENV = ep
    out.append(R.dao('③ 08_環境與已知限制.md 複本拿掉那一句(10,295 改字)', '1_規格\\08_環境與已知限制.md 複本「10,295」→「10,2x5」(%d 處)' % n, base, R.run(R.patched(B9.seg13, [S13E])), [2], '%d 處' % n))
    cleanup(ep)
    sp = R.spec_copy_sec('b04s40', r'^#+ 22-2 ', 'L180', 'L181', count=R.rd(R.SPEC)[slice(*R.sec_span(R.rd(R.SPEC), r'^#+ 22-2 '))].count('L180'))
    with R.swap(B4, SPEC=sp):
        out.append(R.dao('④ 22-2 引的出處與本節不同(L180 → L181)', '10_SPEC.md 複本 22-2 節 L180 全改 L181', base, R.run(B9.seg13), [3], 'L180 → L181'))
    cleanup(sp)
    out.append(stuck('② 只驗擋到的那一件、沒驗這五名 ⇒ 必判量不到本節的選別度', '—', '病在量表讀法 ⇒ 本道沒造'))
    out.append(stuck('③ 只因行號不是 180 就判不合 ⇒ 必判判準錯', '—', '病在量表讀法 ⇒ 本道沒造'))
    return out, ''


SEGS = {1: (seg01, True), 2: (seg02, True), 3: (seg03, True), 4: (seg04, False), 5: (seg05, True),
        6: (seg06, True), 7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(4, SEGS, sys.argv[1:]))
