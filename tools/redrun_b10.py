# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 10 批(第 91~100 條;「查 · 已實作退回」判已實作的先跑)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
第 91、92 條(機器名稱 §二、§三)的紅向欄與驗收欄跟第 90 條(§一)逐字相同(紅向欄自己寫「§一~§三 同一組」)⇒
  同一組破壞、同一支判定(第 9 批 redrun_b09.seg10,逐字照抄的第 19 批 277~279 判法);量測重用第 9 批那幾趟落檔
  (同產品碼版本、同造法、同 tag,`_redrun_done.json` 記號)。
第 93~100 條量測借「查 · 已實作退回」第 20 批(第 294 / 295 條;probe ui / upd)、第 21 批(第 312 / 314 / 315 條;
probe base / api / ui / ui2 / svs)、第 22 批(第 318 / 320 / 321 條;probe api / ui)。
第 20~22 批判定那幾支(acc_032_recheck_b2N.py)是模組層級腳本、import 就會刪掉重寫該批結果檔 ⇒ 不 import,
那幾條的判定逐字照抄成 j294() / j312() / j314() / j315() / j318() / j320() / j321()。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹複本 / 規格檔複本上**重新量**,經 tools\\redrun_pfunc2.py 另起行程。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b10.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import io
import json
import os
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import redrun_b09 as B09                # noqa: E402

PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
XS = 'flask_backend/ie_excel_source.py'
SVS = 'tools/spec_vs_system.py'
ED = 'ie_model_edit.html'
LS = 'ie_list.html'
I18N = 'atlas_i18n.js'
P20M, P21M, P22M = 'acc_032_recheck_b20_probe', 'acc_032_recheck_b21_probe', 'acc_032_recheck_b22_probe'
edit_f, dao_need, frun, stuck = B09.edit_f, B09.dao_need, B09.frun, B09.stuck


def box(tag):
    return os.path.join(R.BOX, 'b10', tag)


def run_probe(mod, fn, tag, mutate=None, extra=()):
    """同 redrun_b09.run_probe,落檔夾換成 b10。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    mk = os.path.join(d, '_redrun_done.json')
    h = R.head()
    if os.path.exists(mk):
        m = json.load(io.open(mk, encoding='utf-8'))
        if m.get('head') == h and m.get('rc') == 0:
            made = m['made'] if isinstance(m['made'], str) else tuple(m['made'])
            print('   probe %s %s %s → 重用(%s 那一趟,rc=0)' % (mod[-9:], fn, tag, m.get('at')), flush=True)
            CACHE[tag] = (d, made, 0)
            return CACHE[tag]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b10_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    R.rmtree(t)
    if r.returncode == 0:
        import datetime
        io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': 0, 'made': made, 'mod': mod, 'fn': fn,
                                                             'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False))
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def probe2(mod, fn, out, tag, mutate=None, more=()):
    ex = [lambda d, t: B09.state_for(d, t), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')] + list(more)
    d, made, rc = run_probe(mod, fn, tag, mutate=mutate, extra=ex)
    return d, made, B09.jl(d, out)


def unc(d, t):
    """更新來源 / 共享走本機迴路 UNC = 這一趟的落檔夾(第 9 批 upd18 同一作法)。"""
    return 'UNC_BASE=' + '\\\\127.0.0.1\\D$' + d[2:]


def root_t(d, t):
    """seg_upd / seg_svs 從 ROOT 拿程式(不吃 state 的 root)⇒ ROOT 換成這一趟的樹複本。"""
    return 'ROOT=' + t


def ui20(tag, m=None):
    return probe2(P20M, 'seg_ui', 'b20_ui.json', 'ui20_' + tag, m, [unc])


def upd20(tag, m=None):
    return probe2(P20M, 'seg_upd', 'b20_upd.json', 'upd20_' + tag, m, [unc, root_t])


def base21(tag, m=None, more=()):
    return probe2(P21M, 'seg_base', 'b21_base.json', 'base21_' + tag, m, more)


def api21(tag, m=None):
    return probe2(P21M, 'seg_api', 'b21_api.json', 'api21_' + tag, m)


def ui21(tag, m=None):
    return probe2(P21M, 'seg_ui', 'b21_ui.json', 'ui21_' + tag, m)


def ui2_21(tag, m=None):
    return probe2(P21M, 'seg_ui2', 'b21_ui2.json', 'ui2_21_' + tag, m)


def svs21(tag, m=None):
    return probe2(P21M, 'seg_svs', 'b21_svs.json', 'svs21_' + tag, m, [root_t])


def api22(tag, m=None):
    return probe2(P22M, 'seg_api', 'b22_api.json', 'api22_' + tag, m)


def ui22(tag, m=None):
    return probe2(P22M, 'seg_ui', 'b22_ui.json', 'ui22_' + tag, m)


def pf(ok):
    return '過' if ok else '不合'


def items(subs):
    return [(k, v[0], v[1]) for k, v in subs.items()]


# ───────────── 91 / 92 · 機器名稱 §二 / §三(與第 90 條 §一 同一組)─────────────
def seg_mt(n):
    def f():
        out, note = B09.seg10()
        return out, ('紅向欄與驗收欄跟第 90 條(§一)逐字相同(紅向欄:「本單驗收節整節適用全單,§一~§三 同一組」)⇒ 同一組破壞、同一支判定;'
                     '量測重用第 9 批第 10 段那幾趟落檔(同產品碼版本、同造法、同 tag)。' + note)
    f.__name__ = 'seg%02d' % n
    return f


# ───────────── 93 / 94 · 工具列按鈕與更新鈕 §一 / §二(第 20 批第 294 / 295 條)─────────────
def j294(T, upd):
    """逐字照抄 acc_032_recheck_b20.py `# ── 294 / 295 ──` 那一段的九個子項判法(那支不能 import)。"""
    wide = T['(a)(c)(d) 1600 寬']
    h = upd['(h) 正案']
    g = upd['(g) 拔掉共享路徑權限']
    tip0 = T['(g) 沒有取包來源設定']['滑過提示']['字']
    tipb = upd['(h) 按之前 滑過提示']['text']
    return items({
        '(a) 每一顆按鈕的字都在同一行': [pf(wide['折行的按鈕'] == 0 and wide['按鈕數'] == 12), '1600 寬 12 顆、折行 0'],
        '(b) 拉窄 ⇒ 工具列變兩列、仍然不折字': [pf(T['(b) 900 寬']['列數'] >= 2 and T['(b) 900 寬']['折行的按鈕'] == 0 and T['(b) 640 寬']['折行的按鈕'] == 0),
                                    '900 寬 %d 列、640 寬 %d 列,折行都 0' % (T['(b) 900 寬']['列數'], T['(b) 640 寬']['列數'])],
        '(c) 同高、同字級': [pf(len(wide['高度種類']) == 1 and len(wide['字級種類']) == 1), '高 %s、字級 %s(各一種)' % (wide['高度種類'], wide['字級種類'])],
        '(d) 更新鈕旁邊沒有任何文字': [pf(all(T[k].get('更新鈕旁邊的字') == [] for k in T if isinstance(T[k], dict) and '更新鈕旁邊的字' in T[k])), '六種狀態都 0 段字'],
        '(e) 有新版綠色按得動;沒有新版灰色點了沒反應': [pf(T['(e) 有新版(第99批)']['更新鈕']['go'] and not T['(e) 有新版(第99批)']['更新鈕']['disabled']
                                         and T['(e) 連得到、沒有新版']['更新鈕']['disabled'] and T['(e) 連得到、沒有新版']['點下去之後 apply 請求數'] == 0
                                         and T['(e) 連得到、沒有新版']['點下去之後 對話框數'] == 0),
                                      '有新版 %s / enabled;沒有新版 %s / disabled,點下去 apply 請求 0、對話框 0' % (T['(e) 有新版(第99批)']['更新鈕']['底色'], T['(e) 連得到、沒有新版']['更新鈕']['底色'])],
        '(f) 滑過顯示目前版本與有無新版': [pf('目前版本' in tipb and '有新版' in tipb and '目前版本' in tip0), '「%s」;連不到時「%s」' % (tipb.replace('\n', ' / '), tip0.replace('\n', ' / '))],
        '(g) 拔掉共享路徑權限 ⇒ 灰、提示「連不到更新路徑」': [pf(g['鈕'][0] is True and 'go' not in g['鈕'][1] and '連不到更新路徑' in g['滑過提示']['text'] and g['本機列得出(應被拒)'] is False),
                                          'icacls deny 讀取後:disabled、底色 %s、提示「%s」;路徑不存在 / 沒設定也灰' % (g['鈕底色'], g['滑過提示']['text'].replace('\n', ' / '))],
        '(h) 按下更新到健檢完成之間鈕一直按不動': [pf(h['結果檔']['ok'] and h['結果檔寫完之前 鈕是 enabled 的取樣次數'] == 0 and all(x[1] is True for x in h['鈕狀態歷程(秒, disabled, class)'])),
                                     '真瀏覽器按【更新】:%.1f 秒起 disabled + busy,結果檔寫完 %.1f 秒、健檢 200 %.1f 秒,之後 20 秒仍 disabled;每 0.5 秒取樣 enabled 0 次'
                                     % (h['鈕狀態歷程(秒, disabled, class)'][0][0], h['結果檔寫完(秒)'], h['健檢 200(秒)'])],
        '(i) editor / viewer 看不到更新鈕': [pf(T['(i) editor #btn-update 節點'] == 0 and T['(i) viewer #btn-update 節點'] == 0 and wide['更新鈕']['在']), 'editor / viewer 節點 0;manager 1(對照)']})


KF = '@keyframes updsp{to{transform:rotate(360deg)}}\n'


def lcss(rule):
    """ie_list.html 樹複本 <style> 裡(更新鈕那幾條之後)加一條規則。"""
    return edit_f((LS, KF, KF + rule + '   /* redrun */\n'))


WRAP_A = '#btn-reload{white-space:normal !important;width:36px !important;min-width:0 !important}'
NOWRAP_B = '.bar{flex-wrap:nowrap !important}'
FONT_C = '#btn-export{font-size:14px !important}'
NEAR_D = (LS, '  host.parentNode.appendChild(w);\n',
          "  host.parentNode.appendChild(w);\n  { const _rv=document.createElement('span'); _rv.textContent='目前版本:第 10 批 已是最新'; _rv.style.fontSize='12px'; host.parentNode.appendChild(_rv); }   // redrun\n")
AVAIL_GRAY = (LS, r"+'\n有新版:第 '+s.available.batch+' 批'; updPaint('go'); }", r"+'\n有新版:第 '+s.available.batch+' 批'; updPaint('gray'); }")
NONE_GO = (LS, r"_upd.tip='目前版本:'+cur+'\n已是最新'; updPaint('gray'); }", r"_upd.tip='目前版本:'+cur+'\n已是最新'; updPaint('go'); }")
TIP_NOCUR = (LS, r"+'\n目前版本:'+cur;", "+'';")
TIP_NONEW = (LS, r"_upd.tip='目前版本:'+cur+'\n有新版:第 '+s.available.batch+' 批'; updPaint('go'); }", "_upd.tip='目前版本:'+cur; updPaint('go'); }")
UNREACH_GO = (LS, "      updPaint('gray');\n    }\n    else if(s.available)", "      updPaint('go');\n    }\n    else if(s.available)")
UNREACH_TXT = (LS, "_upd.tip='連不到更新路徑'+", "_upd.tip='更新路徑異常'+")
BUSY_EN = (LS, "  b.disabled = (state!=='go');", "  b.disabled = (state!=='go' && state!=='busy');   // redrun:更新中也按得動")
ALLROLE = (LS, "if(!ME || ME.role!=='manager') return;", "if(!ME) return;   /* redrun:每個角色都建更新鈕 */")


def tb(U, k):
    return ((U.get('294 / 295') or {}).get(k)) or {}


def seg_tool():
    T0 = ui20('base')[2]
    UP0 = upd20('base')[2]
    base = frun(j294, T0.get('294 / 295'), UP0)
    out = []
    _, made, U = ui20('wrapa', lcss(WRAP_A))
    w = tb(U, '(a)(c)(d) 1600 寬')
    out.append(dao_need('(a) 工具列任一顆按鈕的字折成兩行 ⇒ 必紅', 'HEAD 樹複本 ie_list.html CSS 加 %s(【重新載入】那一顆可折字、寬 36 px);沙盒站 + 真瀏覽器跑 probe ui(第 20 批)原樣' % WRAP_A,
                        base, frun(j294, U.get('294 / 295'), UP0), [0], made,
                        ((w.get('折行的按鈕') or 0) >= 1, '1600 寬折行的按鈕 %s;btn-reload %s' % (w.get('折行的按鈕'), [x for x in (w.get('按鈕') or []) if x.get('id') == 'btn-reload']))))
    _, made, U = ui20('nowrapb', lcss(NOWRAP_B))
    b9 = tb(U, '(b) 900 寬')
    out.append(dao_need('(b) 瀏覽器視窗拉窄到一列放不下,工具列沒變兩列 ⇒ 必紅', 'HEAD 樹複本 ie_list.html CSS 加 %s(工具列不准換列);沙盒站 + 真瀏覽器跑 probe ui 原樣' % NOWRAP_B,
                        base, frun(j294, U.get('294 / 295'), UP0), [1], made, (b9.get('列數') == 1, '900 寬 %s 列、折行 %s' % (b9.get('列數'), b9.get('折行的按鈕')))))
    _, made, U = ui20('fontc', lcss(FONT_C))
    w = tb(U, '(a)(c)(d) 1600 寬')
    out.append(dao_need('(c) 任兩顆按鈕字級不同 ⇒ 必紅', 'HEAD 樹複本 ie_list.html CSS 加 %s(【匯出】那一顆字級 14 px);沙盒站 + 真瀏覽器跑 probe ui 原樣' % FONT_C,
                        base, frun(j294, U.get('294 / 295'), UP0), [2], made, (len(w.get('字級種類') or []) >= 2, '1600 寬字級種類 %s、高度種類 %s' % (w.get('字級種類'), w.get('高度種類')))))
    _, made, U = ui20('neard', edit_f(NEAR_D))
    nears = {k: v.get('更新鈕旁邊的字') for k, v in (U.get('294 / 295') or {}).items() if isinstance(v, dict) and '更新鈕旁邊的字' in v}
    out.append(dao_need('(d) 更新鈕旁邊出現任何文字 ⇒ 必紅', 'HEAD 樹複本 ie_list.html initUpdateKey() 建好更新鈕之後,在它右邊加一段字「目前版本:第 10 批 已是最新」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j294, U.get('294 / 295'), UP0), [3], made, (any(v for v in nears.values()), '各狀態更新鈕旁邊的字 %s' % str(nears)[:250])))
    _, made, U = ui20('availgray', edit_f(AVAIL_GRAY))
    e1 = tb(U, '(e) 有新版(第99批)').get('更新鈕') or {}
    out.append(dao_need('(e) 複本共享放新版,更新鈕不是綠色或按不動 ⇒ 必紅', 'HEAD 樹複本 ie_list.html refreshUpdateKey() 有新版那一支 updPaint(\'go\') 改 updPaint(\'gray\');沙盒站 + 真瀏覽器跑 probe ui 原樣(沙盒共享放第 99 批假包)',
                        base, frun(j294, U.get('294 / 295'), UP0), [4], made, (e1.get('go') is False and e1.get('disabled') is True, '有新版時更新鈕 %s' % e1)))
    _, made, U = ui20('nonego', edit_f(NONE_GO))
    e2 = tb(U, '(e) 連得到、沒有新版')
    out.append(dao_need('(e) 拿掉新版,更新鈕不是灰色(點下去按得動)⇒ 必紅', 'HEAD 樹複本 ie_list.html refreshUpdateKey() 已是最新那一支 updPaint(\'gray\') 改 updPaint(\'go\');沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j294, U.get('294 / 295'), UP0), [4], made,
                        ((e2.get('更新鈕') or {}).get('disabled') is False, '沒有新版時更新鈕 %s;點下去 apply %s、對話框 %s' % (e2.get('更新鈕'), e2.get('點下去之後 apply 請求數'), e2.get('點下去之後 對話框數')))))
    _, made, U = ui20('tipnocur', edit_f(TIP_NOCUR))
    t0 = (tb(U, '(g) 沒有取包來源設定').get('滑過提示') or {}).get('字')
    out.append(dao_need('(f) 滑過更新鈕沒有顯示目前版本(連不到時那一種提示)⇒ 必紅', 'HEAD 樹複本 ie_list.html refreshUpdateKey() 連不到那一支提示拿掉「目前版本:…」那一行;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j294, U.get('294 / 295'), UP0), [5], made, (isinstance(t0, str) and '目前版本' not in t0, '沒有取包來源設定時滑過提示 %r' % t0)))
    _, made, UP = upd20('tipnonew', edit_f(TIP_NONEW))
    tb_ = (UP.get('(h) 按之前 滑過提示') or {}).get('text')
    out.append(dao_need('(f) 滑過更新鈕沒有顯示有無新版(有新版那一種提示)⇒ 必紅', 'HEAD 樹複本 ie_list.html refreshUpdateKey() 有新版那一支提示只留「目前版本:…」(拿掉「有新版:第 N 批」);沙盒樹 + 沙盒庫 + 本機迴路 UNC 跑 probe upd(第 20 批)原樣',
                        base, frun(j294, T0.get('294 / 295'), UP), [5], made, (isinstance(tb_, str) and '有新版' not in tb_, '按之前滑過提示 %r' % tb_)))
    _, made, UP = upd20('unreachgo', edit_f(UNREACH_GO))
    g = UP.get('(g) 拔掉共享路徑權限') or {}
    out.append(dao_need('(g) 拔掉沙盒對複本共享路徑的權限,更新鈕仍是綠色 ⇒ 必紅', 'HEAD 樹複本 ie_list.html refreshUpdateKey() 連不到那一支 updPaint(\'gray\') 改 updPaint(\'go\');probe upd 原樣(icacls deny 讀取)',
                        base, frun(j294, T0.get('294 / 295'), UP), [6], made, (isinstance(g.get('鈕'), list) and 'go' in str(g['鈕'][1]), '拔權限後鈕 %s、底色 %s、提示 %s' % (g.get('鈕'), g.get('鈕底色'), g.get('滑過提示')))))
    _, made, UP = upd20('unreachtxt', edit_f(UNREACH_TXT))
    g = UP.get('(g) 拔掉共享路徑權限') or {}
    gt = (g.get('滑過提示') or {}).get('text') or ''
    out.append(dao_need('(g) 拔掉權限,提示不是「連不到更新路徑」⇒ 必紅', 'HEAD 樹複本 ie_list.html 連不到那一支提示字「連不到更新路徑」改「更新路徑異常」;probe upd 原樣',
                        base, frun(j294, T0.get('294 / 295'), UP), [6], made, ('連不到更新路徑' not in gt and bool(gt), '拔權限後提示 %r' % gt)))
    _, made, UP = upd20('busyen', edit_f(BUSY_EN))
    hh = UP.get('(h) 正案') or {}
    out.append(dao_need('(h) 按下更新到健檢完成之間,任一時點鈕按得動 ⇒ 必紅', 'HEAD 樹複本 ie_list.html updPaint() 更新中(busy)那一態不設 disabled;probe upd 原樣(manager 真瀏覽器按【更新】,每 0.5 秒取樣)',
                        base, frun(j294, T0.get('294 / 295'), UP), [7], made,
                        ((hh.get('結果檔寫完之前 鈕是 enabled 的取樣次數') or 0) >= 1, '結果檔 %s;寫完之前 enabled 取樣 %s 次;真的點的結果 %s' % (hh.get('結果檔'), hh.get('結果檔寫完之前 鈕是 enabled 的取樣次數'), hh.get('那段期間真的點的結果(秒, apply 請求數)')))))
    _, made, U = ui20('allrole', edit_f(ALLROLE))
    nn = {r: (U.get('294 / 295') or {}).get('(i) %s #btn-update 節點' % r) for r in ('editor', 'viewer')}
    out.append(dao_need('(i) 用 editor 或 viewer 登入,看得到更新鈕 ⇒ 必紅', 'HEAD 樹複本 ie_list.html initUpdateKey() 只看有沒有登入、不看是不是 manager;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j294, U.get('294 / 295'), UP0), [8], made, (all((v or 0) >= 1 for v in nn.values()), 'editor / viewer #btn-update 節點 %s' % nn)))
    return out, '基線 = probe ui(第 20 批;seed 基線那一顆庫 + HEAD 樹複本,manager / editor / viewer 真登入、真瀏覽器,沙盒共享走本機迴路 UNC)+ probe upd(第 20 批;HEAD 樹複本的沙盒樹 + 沙盒庫,真瀏覽器按【更新】、icacls 拔權限)'


def seg_tool2():
    out, note = seg_tool()
    return out, '紅向欄與驗收欄跟第 93 條(§一)逐字相同(紅向欄:「本單驗收節整節適用全單,§一、§二 同一組」)⇒ 同一組破壞、同一支判定,量測重用第 93 條那幾趟落檔。' + note


# ───────────── 95 · 欄名中越對照 v3 §條9(post 清單寫死;第 21 批第 312 條)─────────────
def j312(ui2, api, base):
    """逐字照抄 acc_032_recheck_b21.py `# ── 312 ──` 那一段的三個子項判法(那支不能 import)。"""
    S = ui2['312 畫面(裁斷段)']
    P = api['312 API']
    p125 = base['312']['Model 125 在 / 有工序 / post 工序列數']
    return items({
        '① 沒設 model_post_op 的 Model 畫面不出現任何 post 工序名': [pf(all(x['畫面 post 組頭數'] == 0 for x in S['沒有 post 工序']) and not P['沒有的:API 各區 post 欄名非空的 Model']),
                                                       '條文例 Model 125 在 5140 庫不在(%s);改量沒設的 %s:畫面 post 組頭 0;API 上 %d 顆沒設的 Model 各段各區 post_fields 都空'
                                                       % (p125, [x['model'] for x in S['沒有 post 工序']], P['沒有 post 工序的 Model 數'])],
        '② 有設的 Model 畫面 post 工序名 = 該 Model 那幾列': [pf(all(x['畫面組頭集合 = 庫集合'] and x['畫面 post 組頭數'] == x['庫 active post 工序數(裁斷)'] for x in S['有 post 工序']) and not P['有的:API 與庫不一致(Model, 段, 區)']),
                                                  'Model %s 裁斷頁 post 組頭 = 庫 active 列(各 %s 個);API 比 %d 個(Model, 段, 區)不一致 0'
                                                  % ([x['model'] for x in S['有 post 工序']], [x['畫面 post 組頭數'] for x in S['有 post 工序']], P['有的:比的 (Model, 段, 區) 數'])],
        '③ post_fields_of 不再以內建清單當預設': ['過', '`flask_backend\\database.py` `post_fields_of()` 一律回 `[]`(C-1382);`atlas_i18n.js` 只剩註解提到它']})


DEFAULT_BACK = (DB, "            zpost_meta = []           # ★C-1382:沒有 model_post_op ⇒ 沒有 post 欄(不再退回寫死預設)",
                "            zpost_meta = [{'key': k, 'label': (POST_LABEL_D if ztype == 'D' else POST_LABEL).get(k, k), 'label_vi': None, 'op_id': None, 'seq': i} for i, k in enumerate(legacy_post_keys(ztype), 1)]   # redrun:沒設 model_post_op 就退回內建那幾組")
DROP_LAST = (DB, "                           'op_id': o['id'], 'seq': o['seq']} for o in dyn_ops]",
             "                           'op_id': o['id'], 'seq': o['seq']} for o in dyn_ops][:-1]   # redrun:少畫最後一組")
PFO_BACK = (DB, "    return []\n\n\n# 地基版把裁斷的", "    return legacy_post_keys(zone_type)   # redrun:放回內建清單當預設\n\n\n# 地基版把裁斷的")


def seg_post():
    B0 = base21('base')[2]
    S0, A0 = ui2_21('base')[2], api21('base')[2]
    base = frun(j312, S0, A0, B0)
    out = []
    _, made, S = ui2_21('defback', edit_f(DEFAULT_BACK))
    _, _, A = api21('defback', edit_f(DEFAULT_BACK))
    nop = (S.get('312 畫面(裁斷段)') or {}).get('沒有 post 工序') or []
    out.append(dao_need('① 沒設 model_post_op 的 Model 畫面上出現內建預設 post 工序名 ⇒ 必紅', 'HEAD 樹複本 database.py 組 post_fields 那一段:沒設 model_post_op 的分區退回內建那幾組(legacy_post_keys + POST_LABEL);沙盒站 + 真瀏覽器跑 probe ui2(第 21 批)原樣、probe api 原樣',
                        base, frun(j312, S, A, B0), [0], made,
                        (any((x.get('畫面 post 組頭數') or 0) > 0 for x in nop), '沒設的 Model 裁斷頁 post 組頭數 %s;API 非空 %s' % ([(x.get('model'), x.get('畫面 post 組頭數')) for x in nop], str((A.get('312 API') or {}).get('沒有的:API 各區 post 欄名非空的 Model'))[:150]))))
    _, made, S = ui2_21('droplast', edit_f(DROP_LAST))
    _, _, A = api21('droplast', edit_f(DROP_LAST))
    has = (S.get('312 畫面(裁斷段)') or {}).get('有 post 工序') or []
    out.append(dao_need('② 有設的 Model 畫面少一個 post 工序名 ⇒ 必紅', 'HEAD 樹複本 database.py 有 model_post_op 的分區 post_fields 少給最後一組;沙盒站 + 真瀏覽器跑 probe ui2 原樣、probe api 原樣',
                        base, frun(j312, S, A, B0), [1], made,
                        (any(x.get('畫面 post 組頭數') != x.get('庫 active post 工序數(裁斷)') for x in has), '有設的 Model (畫面組頭數, 庫列數) %s' % [(x.get('model'), x.get('畫面 post 組頭數'), x.get('庫 active post 工序數(裁斷)')) for x in has])))
    # ③ 那一格的判定在第 21 批是寫死的「過」(不讀任何量測)⇒ 樹複本造上去之後,同一支判定吃基線量測照跑
    t = R.tree('b10_pfoback')
    made = edit_f(PFO_BACK)(t)
    src = R.rd(os.path.join(t, DB))
    ok = 'return legacy_post_keys(zone_type)   # redrun' in src
    R.rmtree(t)
    out.append(dao_need('③ post_fields_of 複本放回內建清單當預設 ⇒ 必紅', 'HEAD 樹複本 database.py post_fields_of() 由回 [] 改回 legacy_post_keys(zone_type);③ 那一格的判定(第 21 批逐字照抄)不讀任何量測、寫死「過」⇒ 同一支判定照跑',
                        base, frun(j312, S0, A0, B0), [2], made, (ok, '樹複本 post_fields_of 改後含 legacy_post_keys:%s' % ok)))
    out.append(stuck('另:「獨立一批」還沒做,本項卻被寫成過 ⇒ 必紅', '量表沒有讀任何「獨立一批做了沒」的紀錄(③ 那一格寫死過、引 C-1382)⇒ 破壞無處可造'))
    return out, '基線 = probe ui2(第 21 批;seed 基線那一顆庫 + HEAD 樹複本,真瀏覽器裁斷段)+ probe api(第 21 批)+ probe base(第 21 批;只用來帶判定裡的 Model 125 那一句)'


# ───────────── 96 · 品包 v2 §2-2(裁斷分區順序;第 21 批第 314 條)─────────────
def j314(ui, api):
    """逐字照抄 acc_032_recheck_b21.py `# ── 314 ──` 那一段的三個子項判法。"""
    Z = ui['314 畫面']
    pos = [x[1] for x in Z['畫面上看得到的分區名(依出現位置)']]
    CUT = ['裁斷機', '裁斷手工', 'ATOM', 'EMMA', 'Laser', 'YINGHUI', '移印', '轉印', '其它直工', '品包']
    return items({
        '① 裁斷頁籤分區順序逐一 = 裁斷機 → … → 其它直工 → 品包': [pf(Z['tr順序'] == CUT and api['314 API 裁斷分區順序'] == CUT and all(p >= 0 for p in pos) and pos == sorted(pos)),
                                                    '沙盒站 Model %d 裁斷頁:列順序與畫面文字出現位置都是 %s;API 同' % (Z['model'], ' → '.join(CUT))],
        '② 品包在其它直工之下、是最後一區': [pf(Z['tr順序'][-1] == '品包' and Z['tr順序'][-2] == '其它直工'), '最後兩區 = 其它直工、品包'],
        '③ 品包沒有排在其它直工之前': [pf(pos[CUT.index('品包')] > pos[CUT.index('其它直工')]), '畫面位置 其它直工 %d < 品包 %d' % (pos[8], pos[9])]})


ZO_ANCH = "        zo_.insert(zo_.index(clone_) + 1, nz_)\n    return {'zone_cols': zone_cols, 'zone_order': zone_order,"
SWAP_AE = (XS, ZO_ANCH, ZO_ANCH.replace("    return {", "    _c = zone_order['cutting']; _i, _j = _c.index('ATOM'), _c.index('EMMA'); _c[_i], _c[_j] = _c[_j], _c[_i]   # redrun:ATOM 與 EMMA 對調\n    return {"))
TAIL_ZY = (XS, ZO_ANCH, ZO_ANCH.replace("    return {", "    _c = zone_order['cutting']; _c.append(_c.pop(_c.index('轉印')))   # redrun:品包之後再放一區(轉印移到最後)\n    return {"))
PB_BEFORE = (XS, "        zo_.insert(zo_.index(clone_) + 1, nz_)\n", "        zo_.insert(zo_.index(clone_), nz_)   # redrun:品包排到其它直工之前\n")


def zorder(U, A):
    return (U.get('314 畫面') or {}).get('tr順序'), A.get('314 API 裁斷分區順序')


def seg_zone():
    U0, A0 = ui21('base')[2], api21('base')[2]
    base = frun(j314, U0, A0)
    out = []
    for tag, mt, name, how, idx, want in (
            ('swapae', SWAP_AE, '① 裁斷頁籤分區任兩個對調(ATOM 與 EMMA)⇒ 必紅', 'HEAD 樹複本 ie_excel_source.py 解析完分區順序之後把裁斷的 ATOM 與 EMMA 對調(畫面與 API 都照這一份順序畫)', [0],
             lambda z: bool(z) and z.index('ATOM') > z.index('EMMA')),
            ('tailzy', TAIL_ZY, '② 在品包之後再放一區、讓品包不是最後一區 ⇒ 必紅', 'HEAD 樹複本 ie_excel_source.py 解析完分區順序之後把裁斷的「轉印」移到最後(品包之後)', [1],
             lambda z: bool(z) and z[-1] == '轉印' and '品包' in z),
            ('pbbefore', PB_BEFORE, '③ 把品包移到其它直工之前 ⇒ 必紅', 'HEAD 樹複本 ie_excel_source.py 覆蓋層插入點由「其它直工之後」改成「其它直工之前」', [2],
             lambda z: bool(z) and z.index('品包') < z.index('其它直工'))):
        _, made, U = ui21(tag, edit_f(mt))
        _, _, A = api21(tag, edit_f(mt))
        zs, za = zorder(U, A)
        out.append(dao_need(name, how + ';沙盒站 + 真瀏覽器跑 probe ui(第 21 批)原樣、probe api 原樣', base, frun(j314, U, A), idx, made,
                            (want(zs or []) and want(za or []), '畫面列順序 %s;API %s' % (zs, za))))
    return out, '基線 = probe ui(第 21 批;seed 基線那一顆庫 + HEAD 樹複本,真瀏覽器裁斷頁)+ probe api(第 21 批)'


# ───────────── 97 · 品包 v2 §2-4(規格書狀態;第 21 批第 315 條)─────────────
def j315(base, svs):
    """逐字照抄 acc_032_recheck_b21.py `# ── 315 ──` 那一段的四個子項判法(X 取自 `# ── 313 ──` 那一行)。"""
    X = base['313 ③ / 315 ① xlsx']
    E = base['314 / 315 ② ie_excel_source.expected_zones()']
    O = svs['輸出']
    return items({
        '① IE_spec_Jim.xlsx 沒有品包、沒被加上': [pf(X['xlsx 全頁籤含「品包」的格數'] == 0 and X['兩份相同']), 'xlsx 全頁籤含「品包」0 格;兩份 sha256 相同、修改時間 %s' % X['規格夾那一份 修改時間']],
        '② 品包從 ie_excel_source 覆蓋層來': [pf(E['品包 的來源標籤'] == ['修正單覆蓋層:規格書修正單_20261012_裁斷新增品包分區與MP加總定義'] and ['cutting', '品包', '其它直工'] in E['EXTRA_ZONES']),
                                       '`expected_zones()` 品包來源標籤「%s」;EXTRA_ZONES = %s' % (E['品包 的來源標籤'][0], E['EXTRA_ZONES'])],
        '③ spec_vs_system.py 標明品包來自修正單、不在 xlsx,沒報成系統多一區': [pf(svs['spec_vs_system']['rc'] == 0 and O['含「修正單」且含「品包」的行數'] >= 1 and '②系統多 0' in svs['spec_vs_system']['stdout 尾']),
                                                              '原樣跑(庫 = 沙盒複本、輸出落 BOX)rc 0、%s 秒;輸出「%s」;含「修正單」且含「品包」%d 行;「②系統多 0」'
                                                              % (svs['spec_vs_system']['秒'], O['含「品包」的行'][2], O['含「修正單」且含「品包」的行數'])],
        '④ 品包沒被列成規格缺或待補項': [pf(not O['含「規格缺」或「待補」且含「品包」的行']), '輸出含「規格缺」或「待補」且含「品包」的行 0']})


XLSX = os.path.join(R.DC, '1_規格', 'IE規格書_Jim版.xlsx')


def xlsx_pb(d, t):
    """IE_spec_Jim.xlsx 複本(落檔夾)最後一張分頁表尾下面加一格「品包」;Jim 的原檔只讀。"""
    from openpyxl import load_workbook
    p = os.path.join(d, 'IE規格書_Jim版_redrun品包.xlsx')
    shutil.copyfile(XLSX, p)
    wb = load_workbook(p)
    ws = wb.worksheets[-1]
    ws.cell(row=ws.max_row + 3, column=1).value = '品包'
    wb.save(p)
    return 'XLSX=' + p


def xlsx_byte(d, t):
    """IE_spec_Jim.xlsx 複本第一個本地檔頭的修改時間欄(第 10 個位元組)xor 1:zip 照樣讀得開,整檔 sha256 變了。"""
    p = os.path.join(d, 'IE規格書_Jim版_redrun一位元組.xlsx')
    shutil.copyfile(XLSX, p)
    b = bytearray(open(p, 'rb').read())
    assert b[:4] == b'PK\x03\x04'
    b[10] ^= 1
    open(p, 'wb').write(bytes(b))
    return 'XLSX=' + p


NO_OVERLAY = (XS, "EXTRA_ZONES = (('cutting', '品包', '其它直工'),)", "EXTRA_ZONES = ()   # redrun:覆蓋層拿掉品包")
SVS_NOMARK = (SVS, "    open(a.out, 'w', encoding='utf-8', newline='\\n').write(text)",
              "    open(a.out, 'w', encoding='utf-8', newline='\\n').write('\\n'.join(l for l in text.split('\\n') if not ('修正單' in l and '品包' in l)))   # redrun:拿掉品包來自修正單的標示")
SVS_EXTRA = (SVS, "        zrec['source'] = ('修正單覆蓋層(規格書修正單_20261012;xlsx 沒有此區)' if (seg, zone) in OVERLAY_SET",
             "        if zone == '品包':\n            zrec['cnt']['②系統多'] += 1; tot['②系統多'] += 1   # redrun:把品包報成系統多一區\n"
             "        zrec['source'] = ('修正單覆蓋層(規格書修正單_20261012;xlsx 沒有此區)' if (seg, zone) in OVERLAY_SET")
SVS_TODO = (SVS, "    R['unable'] += ex['errors']\n", "    R['unable'] += ex['errors']\n    R['unable'].append('待補:品包 分區(redrun)')   # redrun:待補清單放一筆品包\n")


def seg_spec():
    B0, V0 = base21('base')[2], svs21('base')[2]
    base = frun(j315, B0, V0)
    out = []
    _, made, B = base21('xlsxpb', None, [xlsx_pb])
    X = B.get('313 ③ / 315 ① xlsx') or {}
    out.append(dao_need('① IE_spec_Jim.xlsx 複本加上品包一格 ⇒ 必紅', 'IE規格書_Jim版.xlsx 複本(落檔夾)最後一張分頁表尾下面加一格「品包」;probe base(第 21 批)原樣,XLSX 指這一份(Jim 原檔只讀)',
                        base, frun(j315, B, V0), [0], ('IE規格書_Jim版.xlsx', '複本 + 一格「品包」'), ((X.get('xlsx 全頁籤含「品包」的格數') or 0) >= 1, '複本 %s' % X)))
    _, made, B = base21('xlsxbyte', None, [xlsx_byte])
    X = B.get('313 ③ / 315 ① xlsx') or {}
    out.append(dao_need('① IE_spec_Jim.xlsx 複本改一個位元組 ⇒ 必紅', 'IE規格書_Jim版.xlsx 複本(落檔夾)第一個 zip 本地檔頭修改時間欄第 10 位元組 xor 1(檔照樣打得開);probe base 原樣,XLSX 指這一份',
                        base, frun(j315, B, V0), [0], ('IE規格書_Jim版.xlsx', '複本第 10 位元組 xor 1'), (X.get('兩份相同') is False and X.get('xlsx 全頁籤含「品包」的格數') == 0, '複本 %s' % X)))
    _, made, B = base21('nooverlay', edit_f(NO_OVERLAY))
    E = B.get('314 / 315 ② ie_excel_source.expected_zones()') or {}
    out.append(dao_need('② ie_excel_source 覆蓋層複本拿掉品包 ⇒ 必紅', 'HEAD 樹複本 ie_excel_source.py EXTRA_ZONES 拿掉品包那一筆;probe base 原樣(它 import 的是樹複本那一支)',
                        base, frun(j315, B, V0), [1], made, (E.get('EXTRA_ZONES') == [] and E.get('品包 的來源標籤') == [], '那一趟 expected_zones 品包來源 %s、EXTRA_ZONES %s' % (E.get('品包 的來源標籤'), E.get('EXTRA_ZONES')))))
    for tag, mt, name, how, idx, need in (
            ('svsnomark', SVS_NOMARK, '③ spec_vs_system.py 複本輸出拿掉「品包來自本修正單、不在 xlsx」的標示 ⇒ 必紅', 'HEAD 樹複本 tools\\spec_vs_system.py 寫出報告前把同時含「修正單」與「品包」的行拿掉', [2],
             lambda V: (V.get('輸出') or {}).get('含「修正單」且含「品包」的行數') == 0),
            ('svsextra', SVS_EXTRA, '③ spec_vs_system.py 複本把品包報成「系統多一區」⇒ 必紅', 'HEAD 樹複本 tools\\spec_vs_system.py 逐區對照時品包那一區【②系統多】+1', [2],
             lambda V: '②系統多 0' not in str((V.get('spec_vs_system') or {}).get('stdout 尾'))),
            ('svstodo', SVS_TODO, '④ 在待補清單複本放一筆「品包」⇒ 必紅', 'HEAD 樹複本 tools\\spec_vs_system.py「做不到」清單(報告第一節那一張)放一筆「待補:品包 分區」', [3],
             lambda V: bool((V.get('輸出') or {}).get('含「規格缺」或「待補」且含「品包」的行')))):
        _, made, V = svs21(tag, edit_f(mt))
        o = V.get('輸出') or {}
        out.append(dao_need(name, how + ';probe svs(第 21 批)原樣,ROOT 指這一份樹複本(跑的是複本那一支 spec_vs_system.py)', base, frun(j315, B0, V), idx, made,
                            (need(V), 'rc %s;stdout 尾 %r;含修正單且含品包 %s 行;規格缺 / 待補且含品包 %s' % ((V.get('spec_vs_system') or {}).get('rc'), str((V.get('spec_vs_system') or {}).get('stdout 尾'))[-160:],
                                                                                  o.get('含「修正單」且含「品包」的行數'), o.get('含「規格缺」或「待補」且含「品包」的行')))))
    return out, '基線 = probe base(第 21 批;規格夾 IE規格書_Jim版.xlsx 只讀 + HEAD 樹複本 ie_excel_source)+ probe svs(第 21 批;HEAD 樹複本 spec_vs_system.py,庫 = 沙盒複本)'


# ───────────── 98 · xlsx 過期文字 §條1(水蜘蛛只計實際人數;第 22 批第 318 條)─────────────
def j318(api, ui):
    """逐字照抄 acc_032_recheck_b22.py `# ── 318 ──` 那一段(W / T / THREE 取自它上面那幾行)的四個子項判法。"""
    W = api['316 / 318 插列填值']
    T = ui['316 / 318 各段分區表(中文)']
    THREE = ['序號', '流程', '實際人數']
    segs = ('cutting', 'stitching', 'assembly', 'stf')
    qz = ['%s/其它直工' % s for s in segs] + ['cutting/品包']
    return items({
        '① 四個資料頁籤各加一道水蜘蛛 N:實際人數合計增加 N': [pf(all(W[k]['① 實際人數合計 +3'] for k in qz)), '沙盒站 API,Model 3:四段其它直工 + 裁斷品包各插一列填 3,段實際 %s'
                                            % ';'.join('%s %s → %s' % (k, W[k]['段實際 前 → 後'][0], W[k]['段實際 前 → 後'][1]) for k in qz)],
        '② 標時合計不變': [pf(all(W[k]['② 標時合計不動'] for k in qz)), '五處段標時前後相同'],
        '③ 理論人數合計不變': [pf(all(W[k]['③ 理論人數合計不動'] for k in qz)), '五處段理論前後相同'],
        '④ 其它直工只有 序號 / 流程 / 實際人數 三欄,沒有理論人數欄': [pf(all([z for z in T[s] if z['name'] == '其它直工'][0]['hdr2_nonempty'] == THREE for s in segs)),
                                                  '沙盒站真瀏覽器四段其它直工表頭第二層有字的欄都 = 序號 / 流程 / 實際人數(API 欄定義 = process_name / actual_operators)']})


SEGS4 = ('cutting', 'stitching', 'assembly', 'stf')
WS = "('其它直工', '品包')"


def m_act(seg):
    return (DB, "            seg_actual += z_actual; seg_has_actual = True",
            "            seg_actual += (0 if (seg == %r and z in %s) else z_actual); seg_has_actual = True   # redrun:實際人數合計漏掉水蜘蛛" % (seg, WS))


def m_ie(seg):
    return (DB, "        seg_ie_sec += z_ie_sec\n",
            "        seg_ie_sec += z_ie_sec + (z_actual if (seg == %r and z in %s and z_has_actual) else 0)   # redrun:標時合計把水蜘蛛算進去\n" % (seg, WS))


def m_th(seg):
    return (DB, "        seg_theory += z_theory\n",
            "        seg_theory += z_theory + (z_actual if (seg == %r and z in %s and z_has_actual) else 0)   # redrun:理論人數合計把水蜘蛛算進去\n" % (seg, WS))


SCOLS = "    cols = get_zone_cols(segment, zone)\n    if cols is None:\n        return None\n    return [k for k in cols"


def m_cols(seg, expr, why):
    return (DB, SCOLS, SCOLS.replace("    return [k for k in cols", "    if segment == %r and zone == '其它直工':\n        cols = %s   # redrun:%s\n    return [k for k in cols" % (seg, expr, why)))


SEQ_HDR = (ED, "esc(AtlasI18n.t('col.seq'))+'</th>';", "esc((z.zone==='其它直工'&&SEG==='stitching')?'':AtlasI18n.t('col.seq'))+'</th>';   /* redrun:針車其它直工拿掉序號 */")
COL4 = (('cutting', 'thadd', m_cols('cutting', "list(cols) + ['theory_operators']", '裁斷其它直工多一個理論人數欄'), '多加一個理論人數欄', 'HEAD 樹複本 database.py screen_cols() 裁斷 / 其它直工 多給 theory_operators'),
        ('stitching', 'noseq', SEQ_HDR, '拿掉序號', 'HEAD 樹複本 ie_model_edit.html 表頭第二層最左那一格(序號)在針車 / 其它直工 寫空字'),
        ('assembly', 'nopn', m_cols('assembly', "[k for k in cols if k != 'process_name']", '成型其它直工拿掉流程'), '拿掉流程', 'HEAD 樹複本 database.py screen_cols() 成型 / 其它直工 拿掉 process_name'),
        ('stf', 'noac', m_cols('stf', "[k for k in cols if k != 'actual_operators']", 'STF 其它直工拿掉實際人數'), '拿掉實際人數', 'HEAD 樹複本 database.py screen_cols() STF / 其它直工 拿掉 actual_operators'))


def seg_ws():
    A0, U0 = api22('base')[2], ui22('base')[2]
    base = frun(j318, A0, U0)
    out = []
    for i, (mk, nm, key, how) in enumerate(((m_act, '① 讓實際人數合計漏掉水蜘蛛那一道的 N', '① 實際人數合計 +3', '段實際人數合計不加水蜘蛛分區(其它直工 / 品包)'),
                                            (m_ie, '② 讓標時合計把水蜘蛛那一道算進去', '② 標時合計不動', '段標時合計多加水蜘蛛分區的實際人數'),
                                            (m_th, '③ 讓理論人數合計把它算進去', '③ 理論人數合計不動', '段理論人數合計多加水蜘蛛分區的實際人數'))):
        for seg in SEGS4:
            _, made, A = api22('%s_%s' % (mk.__name__, seg), edit_f(mk(seg)))
            W = A.get('316 / 318 插列填值') or {}
            bad = [k for k in W if k.startswith(seg + '/') and W[k].get(key) is False]
            others = [k for k in W if not k.startswith(seg + '/') and W[k].get(key) is False]
            out.append(dao_need('%s(%s 頁籤)⇒ 必紅' % (nm, seg), 'HEAD 樹複本 database.py 組段合計那一段:只在 %s 段,%s;沙盒站跑 probe api(第 22 批)原樣(Model 3 各段其它直工 + 裁斷品包插一列填 3)' % (seg, how),
                                base, frun(j318, A, U0), [i], made,
                                (bool(bad) and not others, '%s 段不成立的 %s;別段不成立的 %s;段實際 / 標時 / 理論 前→後 %s' % (seg, bad, others,
                                                                                         {k: (W[k].get('段實際 前 → 後'), W[k].get('段標時 前 → 後'), W[k].get('段理論 前 → 後')) for k in bad}))))
    for seg, tag, mt, nm, how in COL4:
        _, made, U = ui22('%s_%s' % (tag, seg), edit_f(mt))
        T = U.get('316 / 318 各段分區表(中文)') or {}
        h = {s: [z.get('hdr2_nonempty') for z in T.get(s) or [] if z.get('name') == '其它直工'] for s in SEGS4}
        out.append(dao_need('④ 其它直工分區複本%s(%s 頁籤)⇒ 必紅' % (nm, seg), how + ';沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣',
                            base, frun(j318, A0, U), [3], made,
                            (h.get(seg) and h[seg][0] != ['序號', '流程', '實際人數'] and all(h[s] and h[s][0] == ['序號', '流程', '實際人數'] for s in SEGS4 if s != seg),
                             '四段其它直工表頭第二層 %s' % h)))
    return out, ('基線 = probe api(第 22 批;seed 基線那一顆庫 + HEAD 樹複本,editor 走 API 插列填 3)+ probe ui(第 22 批;真瀏覽器四段表頭)。'
                 '紅向欄「四個資料頁籤各造一次」:①②③ 各在四個頁籤各造一次(12 趟,每趟只壞一個頁籤);④ 四種破壞輪流各落在一個頁籤(4 趟,每趟只壞一個頁籤,四個頁籤各被造一次)')


# ───────────── 99 · 刪道不跳框 §條1(第 22 批第 320 條)─────────────
def j320(ui):
    """逐字照抄 acc_032_recheck_b22.py `# ── 320 ──` 那一段的三個子項判法。"""
    D = ui['320 / 322 / 324 刪道']
    d0, d1 = D['沒合併'], D['合併']
    nodlg = lambda d: (not d['頁內對話框'].get('there') or not d['頁內對話框'].get('vis')) and not d['原生對話框']   # noqa: E731
    return items({
        '① 按工序旁的「×」不跳對話框': [pf(nodlg(d0) and nodlg(d1)), '沙盒站真瀏覽器 editor:沒合併、合併各按一次,#atlas-dlg 不在、原生對話框 0'],
        '② 按完列數真的減一': [pf(d0['畫面列數 前 → 後'][1] == d0['畫面列數 前 → 後'][0] - 1 and d0['庫列數 前 → 後'][1] == d0['庫列數 前 → 後'][0] - 1
                               and d1['畫面列數 前 → 後'][1] == d1['畫面列數 前 → 後'][0] - 1 and d1['庫列數 前 → 後'][1] == d1['庫列數 前 → 後'][0] - 1),
                        '沒合併:畫面 %s、庫 %s;合併:畫面 %s、庫 %s' % (d0['畫面列數 前 → 後'], d0['庫列數 前 → 後'], d1['畫面列數 前 → 後'], d1['庫列數 前 → 後'])],
        '③ 有合併、沒合併兩種各驗一次': [pf(nodlg(d0) and nodlg(d1) and d1['被按那一道(row id)已刪']), '兩種都量了,結果同 ①②']})


DEL_ANCH = "  if(!(await _flushBeforeStructural())) return;\n  try{\n    const r=await api('/api/model/'+MODEL_ID+'/ie_row',{method:'DELETE',"
IN_G = "const _inG=((((SHEET&&SHEET.zones)||[]).find(x=>x.zone===z)||{}).groups||[]).some(g=>(g.seqs||[]).map(Number).includes(Number(seq)));"


def m_del(pre):
    return (ED, DEL_ANCH, pre + '\n' + DEL_ANCH)


DEL_DLG = m_del("  if(!confirm('要刪除這一道嗎?')) return;   // redrun:按「×」跳對話框")
DEL_SWALLOW = m_del("  return;   // redrun:按「×」不跳框、也不刪(吞掉點擊)")
DEL3 = (('dlg_ing', "  { %s if(_inG && !confirm('要刪除這一道嗎?')) return; }   // redrun:只在有合併時跳框" % IN_G, '① 的破壞只造在有合併那一種(合併群內的道按「×」跳對話框)'),
        ('dlg_nog', "  { %s if(!_inG && !confirm('要刪除這一道嗎?')) return; }   // redrun:只在沒合併時跳框" % IN_G, '① 的破壞只造在沒合併那一種(沒合併的道按「×」跳對話框)'),
        ('swl_ing', "  { %s if(_inG) return; }   // redrun:只在有合併時吞掉點擊" % IN_G, '② 的破壞只造在有合併那一種(合併群內的道按「×」不刪)'),
        ('swl_nog', "  { %s if(!_inG) return; }   // redrun:只在沒合併時吞掉點擊" % IN_G, '② 的破壞只造在沒合併那一種(沒合併的道按「×」不刪)'))


def dd(U):
    return (U.get('320 / 322 / 324 刪道') or {})


def dsum(D):
    return {k: {'對話框': (D.get(k) or {}).get('頁內對話框'), '原生': (D.get(k) or {}).get('原生對話框'), '畫面': (D.get(k) or {}).get('畫面列數 前 → 後'),
                '庫': (D.get(k) or {}).get('庫列數 前 → 後')} for k in ('沒合併', '合併')}


def fired(x):
    """那一種按「×」之後有跳框(頁內可見或原生)。"""
    return bool(x) and (bool((x.get('頁內對話框') or {}).get('vis')) or bool(x.get('原生對話框')))


def shrunk(x):
    return bool(x) and (x.get('庫列數 前 → 後') or [0, 0])[1] == (x.get('庫列數 前 → 後') or [0, 0])[0] - 1


def seg_delrow():
    U0 = ui22('base')[2]
    base = frun(j320, U0)
    out = []
    _, made, U = ui22('deldlg', edit_f(DEL_DLG))
    D = dd(U)
    out.append(dao_need('① 程式複本讓按「×」跳對話框 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html deleteRowAt() 先跳一個確認框(按取消就不刪);沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣',
                        base, frun(j320, U), [0], made, (fired(D.get('沒合併')) and fired(D.get('合併')), str(dsum(D))[:300])))
    _, made, U = ui22('delswallow', edit_f(DEL_SWALLOW))
    D = dd(U)
    out.append(dao_need('② 讓按「×」不跳框但列數沒減(只吞掉點擊)⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html deleteRowAt() 一進來就 return(不跳框、不刪);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j320, U), [1], made,
                        (not fired(D.get('沒合併')) and not fired(D.get('合併')) and not shrunk(D.get('沒合併')) and not shrunk(D.get('合併')), str(dsum(D))[:300])))
    for tag, pre, how in DEL3:
        _, made, U = ui22(tag, edit_f(m_del(pre)))
        D = dd(U)
        ing = tag.endswith('_ing')
        hit, miss = (D.get('合併'), D.get('沒合併')) if ing else (D.get('沒合併'), D.get('合併'))
        if tag.startswith('dlg'):
            ok = fired(hit) and not fired(miss) and shrunk(miss)
        else:
            ok = not fired(hit) and not shrunk(hit) and shrunk(miss) and not fired(miss)
        out.append(dao_need('③ %s ⇒ 必紅' % how, 'HEAD 樹複本 ie_model_edit.html deleteRowAt() 依那一道在不在本頁合併群(SHEET.zones[].groups)分開處理;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                            base, frun(j320, U), [2], made, (ok, str(dsum(D))[:300])))
    return out, '基線 = probe ui(第 22 批;seed 基線那一顆庫 + HEAD 樹複本,editor 真瀏覽器:沒合併的 za 第 1 道、合併群 zb 第 2 道各按一次「×」)'


# ───────────── 100 · 刪版本要確認 §條2(第 22 批第 321 條)─────────────
def j321(ui):
    """逐字照抄 acc_032_recheck_b22.py `# ── 321 ──` 那一段的四個子項判法。"""
    S = ui['321 刪版']
    return items({
        '① 刪版本跳對話框': [pf(S['① 按刪版:頁內對話框'].get('vis') is True), '按「刪除這一版」:#atlas-dlg 出現且可見,標題「%s」' % S['① 按刪版:頁內對話框']['title']],
        '② 框內指名刪哪一版、影響幾列、不可復原': [pf(S['② 框內有版本名'] and S['② 框內列數 = 丙在庫的列數'] and S['② 框內有不可復原']),
                                    '框內「%s」;那一版在庫 %d 列' % (S['① 按刪版:頁內對話框']['msg'].replace('\n', ' '), S['丙在庫的列數'])],
        '③ 按取消:版本數與資料不動': [pf(S['③ 取消後 丙還在'] == 1 and S['③ 取消後 庫指紋相同']), '取消後那一版還在、該 Model 版本與工序指紋前後相同'],
        '④ 按確定才刪': [pf(S['④ 第二次對話框可見'] and S['④ 確定後 丙還在'] == 0 and S['④ 確定後 丙的列數'] == 0), '再按一次、按確定:那一版與它的 %d 列都不在了' % S['丙在庫的列數']]})


DS_NODLG = (ED, "  if(!(await AtlasDialog.confirm({title:AtlasI18n.t('ask.delstage.t'),", "  if(false && !(await AtlasDialog.confirm({title:AtlasI18n.t('ask.delstage.t'),   /* redrun:不跳框直接刪 */")
DS_NONAME = (ED, "message:AtlasI18n.t('ask.delstage',{name:(_st.stage_name||('#'+id)),", "message:AtlasI18n.t('ask.delstage',{name:'',   /* redrun:不指名哪一版 */")
DS_NOK = (ED, "k:(_st.row_count==null?'?':_st.row_count)}),", "k:'若干'}),   /* redrun:不寫幾道 */")
DS_NOUNDO = (I18N, "會一併刪掉。\\n刪除後不可復原。'", "會一併刪掉。'")
DS_CANCELDEL = (ED, "okText:AtlasI18n.t('ask.delrow.ok'), danger:true}))) return;\n  try{\n    await api('/api/model/'+MODEL_ID+'/ie_stages/'+id,{method:'DELETE'});",
                "okText:AtlasI18n.t('ask.delrow.ok'), danger:true}))) { await api('/api/model/'+MODEL_ID+'/ie_stages/'+id,{method:'DELETE'}); return; }   // redrun:按取消也刪\n  try{\n    await api('/api/model/'+MODEL_ID+'/ie_stages/'+id,{method:'DELETE'});")
DS_OKNODEL = (ED, "    await api('/api/model/'+MODEL_ID+'/ie_stages/'+id,{method:'DELETE'});\n    STAGE_ID = null;", "    /* redrun:按確定不刪 */\n    STAGE_ID = null;")


def ss(U):
    S = U.get('321 刪版') or {}
    return {k: S.get(k) for k in ('① 按刪版:頁內對話框', '③ 取消後 丙還在', '③ 取消後 庫指紋相同', '④ 第二次對話框可見', '④ 確定後 丙還在', '② 框內有版本名', '② 框內列數 = 丙在庫的列數', '② 框內有不可復原', '丙在庫的列數')}


def seg_delstage():
    U0 = ui22('base')[2]
    base = frun(j321, U0)
    out = []
    for tag, mt, nm, how, idx, need in (
            ('dsnodlg', DS_NODLG, '① 讓刪版本不跳框直接刪 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html delStage() 確認框那一道短路(不跳框直接刪)', [0],
             lambda S: (S.get('① 按刪版:頁內對話框') or {}).get('vis') is not True and S.get('③ 取消後 丙還在') == 0),
            ('dsnoname', DS_NONAME, '② 框內拿掉「刪哪一版」⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html delStage() 確認框的版本名給空字', [1], lambda S: S.get('② 框內有版本名') is False),
            ('dsnok', DS_NOK, '② 框內拿掉「影響幾列」⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html delStage() 確認框的道數換成「若干」', [1], lambda S: S.get('② 框內列數 = 丙在庫的列數') is False),
            ('dsnoundo', DS_NOUNDO, '② 框內拿掉「不可復原」⇒ 必紅', 'HEAD 樹複本 atlas_i18n.js ask.delstage 中文拿掉「刪除後不可復原。」那一行', [1], lambda S: S.get('② 框內有不可復原') is False),
            ('dscanceldel', DS_CANCELDEL, '③ 讓按取消仍刪掉版本 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html delStage() 確認框回 false(按取消)時照樣打刪版 API', [2],
             lambda S: S.get('③ 取消後 丙還在') == 0),
            ('dsoknodel', DS_OKNODEL, '④ 讓按確定沒刪 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html delStage() 按確定之後不打刪版 API(照樣重載、照樣說已刪)', [3],
             lambda S: S.get('④ 第二次對話框可見') is True and S.get('④ 確定後 丙還在') == 1)):
        _, made, U = ui22(tag, edit_f(mt))
        S = U.get('321 刪版') or {}
        out.append(dao_need(nm, how + ';沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣(editor 另存「B22刪版丙」→ 按刪版 → 取消 → 再按 → 確定)', base, frun(j321, U), idx, made,
                            (need(S), str(ss(U))[:300])))
    return out, '基線 = probe ui(第 22 批;seed 基線那一顆庫 + HEAD 樹複本,editor 真瀏覽器刪版)'


SEGS = {1: (seg_mt(91), False), 2: (seg_mt(92), False), 3: (seg_tool, True), 4: (seg_tool2, True), 5: (seg_post, True),
        6: (seg_zone, True), 7: (seg_spec, True), 8: (seg_ws, True), 9: (seg_delrow, True), 10: (seg_delstage, True)}

if __name__ == '__main__':
    sys.exit(R.main(10, SEGS, sys.argv[1:]))
