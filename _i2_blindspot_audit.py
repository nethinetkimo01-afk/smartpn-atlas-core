# -*- coding: utf-8 -*-
r"""測試架構盲區稽核（Jim 2026-08-05 令）——**把缺陷注回去，看測試會不會紅**。

## 為什麼要做這件事

Jim 用過才發現的四類缺陷，現有測試**全部照不到**。
在補任何新測試之前，要先知道**現在的架構驗不到什麼**——
不知道自己驗不到什麼，補再多測試都是補在照得到的地方。

## 方法（機械，不靠判斷）

1. **先量基準**：不注入，跑一次完整清單，記下每支的綠/紅（**有些本來就紅**）。
2. **逐類注入**：把缺陷實體寫進產品碼 → 跑同一份清單 → 比對。
3. **判定**：
   · 某支測試 **基準綠 → 注入後紅** ＝ **有防護**（並記下是哪一支擋住的）
   · **全部都沒變** ＝ **這一類是盲區**
4. **還原**：二進位還原 ＋ **sha256 逐位元複驗**，並重跑確認回到基準。

★注入的是**產品碼**，不是測試碼、不是閘門（R17／D-32：不動稽核器一字）。
★每一類的注入都選「**Jim 描述的那個形狀**」，不是隨便改一行讓它壞掉。
"""
import hashlib
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
TDIR = os.path.join(ROOT, 'flask_backend', 'tests')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
import re                                 # noqa: E402
OUTS = {}                                 # (tag, 測試名) → 該支測試的完整輸出
# 紅向框架:每個注入綁定新守衛 test_i2_blindspot_guards 裡「專門照它」的那條斷言(原本是「任何一支紅就算有防護」)
GUARD = 'i2_blindspot_guards'
TARGET = {'D-1': None, 'D-2': 'G-WIRE', 'D-3': 'G-ONE2ONE', 'D-4a': 'G-CELL', 'D-4b': 'G-TYPE-1', 'D-4c': 'G-OCC'}
# ★E2 修理(2026-10-17):D-1 原本「無綁定」→ 恆判無效。死按鈕「＋ 新增鞋型」由既有測試 c2c_new_model 的 A-1(真點 #btn-new-shoe
#   後列表看得到鞋型)守著 ⇒ 綁 (測試, 斷言前綴) = ('c2c_new_model', 'A-1')。其餘照舊綁新守衛。
TARGET_TEST = {'D-1': ('c2c_new_model', 'A-1')}


def guard_rows(out, prefix):
    """守衛輸出中 id 以 prefix 開頭、且不是「前提」那幾條的斷言行 → [(prefix, ok, 整行)]。"""
    res = []
    for ln in (out or '').splitlines():
        m = re.match(r'\s*\[(綠|紅)\]\s*(\S+)\s+(.*)$', ln)
        if m and m.group(2).startswith(prefix) and '前提' not in m.group(3)[:6]:
            res.append((prefix, m.group(1) == '綠', ln.strip()))
    return res

# ── 跑哪些測試（★明列，不做無聲截斷）─────────────────────────────────────────
SUITE = [
    ('s2_inpage_dialog',      os.path.join(TDIR, 'test_s2_inpage_dialog.py')),
    ('s2_all_pages_dialog',   os.path.join(TDIR, 'test_s2_all_pages_dialog.py')),
    ('c2c_new_model',         os.path.join(TDIR, 'test_c2c_new_model_first_art.py')),
    ('c007c_role_journeys',   os.path.join(TDIR, 'test_c007c_role_journeys.py')),
    ('f047_editor_manual',    os.path.join(TDIR, 'test_f047_editor_manual_input.py')),
    ('f047_correctness',      os.path.join(TDIR, 'test_f047_correctness_gate.py')),
    ('ie_actual_chain',       os.path.join(TDIR, 'test_ie_actual_operators_chain.py')),
    ('no_update_button',      os.path.join(TDIR, 'test_no_update_button.py')),
    ('machine_type_dropdown', os.path.join(ROOT, 'test_machine_type_dropdown.py')),
    # ★第二輪才加進來的**新守衛**（本次稽核的產出）：
    #   第一輪跑的是上面 9 支「既有」測試，用來量盲區；
    #   第二輪把它加進來，證明它抓得到那 9 支抓不到的東西。
    ('i2_blindspot_guards',   os.path.join(TDIR, 'test_i2_blindspot_guards.py')),
]

# `--fast`：只留「新守衛 ＋ 一支代表性的既有測試」做第二輪對照（省時，對照仍成立）
FAST = {'i2_blindspot_guards', 'c2c_new_model'}

# ── 六個注入（Jim 點名的四類；D-4 拆三個子形狀）─────────────────────────────
#   (代號, 說明, 檔案, 找, 換)
INJECTIONS = [
    # ★E2 修理:錨點跟著產品碼走 —— 鈕上的字改由 i18n 填(set('btn-new-shoe', …)),HTML 裡按鈕是空的,舊錨點 0 次。
    ('D-1', '死按鈕：「＋ 新增鞋型」的 onclick 換成靜默 return',
     'ie_list.html',
     '<button class="btn g" id="btn-new-shoe" onclick="newShoe()"></button>',
     '<button class="btn g" id="btn-new-shoe" onclick="return;"></button>'),

    ('D-2', '接錯線：ie_detail 的 Excel 匯出改接編制表的資料',
     'ie_detail.html',
     "function exportExcel(){ if(headerId) window.location.href='/api/ie/export/'+headerId; }",
     "function exportExcel(){ if(headerId) window.location.href='/api/bianche/export?month=2026-08'; }"),

    # ★E2 修理:錨點跟著產品碼走 —— 列表改成依群組(gp)畫,鞋名格現在是 '<td class="shoe"'+rs+'>'+esc(r.shoe),舊錨點 0 次。
    ('D-3', '顯示內容錯：鞋名欄改成顯示「鞋名+EOLR」串接字串',
     'ie_list.html',
     "'<td class=\"shoe\"'+rs+'>'+esc(r.shoe)+'</td>'+",
     "'<td class=\"shoe\"'+rs+'>'+esc(r.shoe+'-'+(r.eolr||''))+'</td>'+"),

    # ★E2 修理(2026-10-17):D-4a/b/c 原本注入在舊頁 ie_cell_detail.html(header 路)。守衛夾具下那一頁的機種格
    #   與針車列根本渲染不出來(守衛自己的註解:「舊頁的針車列在本夾具下渲染不出來」)⇒ 注入下去、量到的格子一模一樣
    #   (框架判「觀測值不變」)。同一個缺陷形狀(機種下拉脫離儲存格／標準時間格彈下拉／下拉撐寬蓋住別欄)
    #   現在住在現行編輯頁 ie_model_edit.html(C-741 機種二階 mtPairHtml、衍生欄 der 分支)⇒ 注入改打在那裡。
    ('D-4a', '版面：機種下拉脫離儲存格，改 fixed 定位在畫面右上角',
     'ie_model_edit.html',
     "' onchange=\"mtSegChange(this)\" style=\"display:block;width:94%;margin-bottom:2px;padding:3px 4px;'+",
     "' onchange=\"mtSegChange(this)\" style=\"position:fixed;top:4px;right:4px;z-index:99999;width:260px;display:block;margin-bottom:2px;padding:3px 4px;'+"),

    ('D-4b', '命中區：標準時間格點下去彈出設備清單',
     'ie_model_edit.html',
     "    if(m.k==='der'){\n"
     "      // ★衍生欄一律取",
     "    if(m.k==='der' && c==='standard_time'){\n"
     "      h+='<td class=\"mp-cell\"><select class=\"cell-inp mt-mac\">'+mtOptionsFor('',r[c])+'</select></td>';\n"
     "    }else if(m.k==='der'){\n"
     "      // ★衍生欄一律取"),

    #   ★D-4c 用 position:absolute:現行機種格的 td 帶 overflow:hidden(2026-10-12 欄寬鎖定 colFixStyle),relative 的超寬下拉
    #     會被 td 裁掉、蓋不到隔壁(實跑:G-OCC 觀測值不變);absolute 的包含塊在 td 外裁不到 —— 才是「蓋住右邊其它欄位」的形狀。
    ('D-4c', '遮擋：機種下拉撐成超寬並拉高 z-index，蓋住右邊其它欄位',
     'ie_model_edit.html',
     "' onchange=\"mtSegChange(this)\" style=\"display:block;width:94%;margin-bottom:2px;padding:3px 4px;'+",
     "' onchange=\"mtSegChange(this)\" style=\"position:absolute;z-index:9999;width:640px;display:block;margin-bottom:2px;padding:3px 4px;'+"),
]


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def run_one(path):
    """跑一支測試，回 (exit_code, 秒數, 輸出)。"""
    t0 = time.time()
    out = ''
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    try:
        p = subprocess.run([sys.executable, path], cwd=ROOT, env=env,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           encoding='utf-8', errors='replace', timeout=1200)
        code = p.returncode
        out = p.stdout or ''
    except subprocess.TimeoutExpired:
        code = 124                                  # 逾時也算紅（而且要看得出是逾時）
    return code, round(time.time() - t0, 1), out


def run_suite(tag, suite=None):
    out = {}
    for name, path in (suite if suite is not None else SUITE):
        if not os.path.exists(path):
            out[name] = None
            print('    %-24s (檔案不存在，略過並記名)' % name)
            continue
        code, secs, text = run_one(path)
        OUTS[(tag, name)] = text
        out[name] = code
        print('    %-24s exit=%-4s %5.1fs   %s'
              % (name, code, secs, '綠' if code == 0 else '紅'))
    return out


def apply_injection(fname, find, repl):
    p = os.path.join(ROOT, fname)
    with open(p, 'rb') as f:
        orig = f.read()
    text = orig.decode('utf-8')
    if '\r\n' in text:                      # E2:多行錨點以 \n 寫,對齊檔案實際行尾
        find, repl = find.replace('\n', '\r\n'), repl.replace('\n', '\r\n')
    n = text.count(find)
    try:
        broken = RF.replace_once(text, find, repl)   # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        MECH[fname + find[:40]] = str(ex)
        return None, orig, n            # 找不到或多處 → 不注入（避免半改狀態）
    with open(p, 'wb') as f:
        f.write(broken.encode('utf-8'))
    return p, orig, 1


MECH = {}


def check_points():
    """--check：只驗每個注入點在檔案裡**恰好命中一次**（不跑任何測試）。

    ★先做這一步的理由：注入點命中 0 次 → 那一類等於沒做卻看起來做了；
      命中 >1 次 → 會一次改掉多處，判定就對不上「注入了什麼」。
    """
    bad = 0
    print('%-6s %-26s %-6s %s' % ('類別', '檔案', '命中', '說明'))
    for code, desc, fname, find, _repl in INJECTIONS:
        p = os.path.join(ROOT, fname)
        with open(p, 'r', encoding='utf-8') as f:
            n = f.read().count(find)
        if n != 1:
            bad += 1
        print('%-6s %-26s %-6d %s' % (code, fname, n, desc[:44]))
    print('\n注入點全部唯一 = %s' % (bad == 0))
    return 0 if bad == 0 else 1


def main():
    if '--check' in sys.argv[1:]:
        return check_points()
    only = [a for a in sys.argv[1:] if not a.startswith('-')]
    fast = '--fast' in sys.argv[1:]
    suite = [(n, p) for n, p in SUITE if n in FAST] if fast else SUITE
    print('=' * 100)
    print('測試架構盲區稽核：把缺陷注回去，看測試會不會紅%s'
          % ('（--fast：新守衛 vs 一支代表性的既有測試）' if fast else ''))
    print('=' * 100)
    print('\n★本次跑的測試清單（明列，不做無聲截斷）：')
    for name, path in suite:
        print('   · %-24s %s' % (name, os.path.relpath(path, ROOT)))

    print('\n' + '-' * 100)
    print('【第 0 步】量基準（不注入）—— 有些測試本來就是紅的，不先量會把既有紅當成「有防護」')
    print('-' * 100)
    base = run_suite('BASE', suite)

    results = []
    VERDICTS = []
    for code, desc, fname, find, repl in INJECTIONS:
        if only and code not in only:
            continue
        print('\n' + '-' * 100)
        print('【%s】%s' % (code, desc))
        print('   注入檔：%s' % fname)
        print('-' * 100)
        p, orig, n = apply_injection(fname, find, repl)
        if p is None:
            print('   [X] 找不到唯一的注入點（命中 %d 次）→ **本類未執行**，據實記錄' % n)
            results.append({'code': code, 'desc': desc, 'status': 'NOT_RUN',
                            'reason': '注入點命中 %d 次（需唯一）' % n})
            VERDICTS.append(RF.judge(code + ' ' + desc[:20], TARGET.get(code) or '(無綁定)', {}, [],
                                     MECH.get(fname + find[:40], '注入點命中 %d 次' % n)))
            continue
        sha_before = sha256(p)
        try:
            after = run_suite(code, suite)
        finally:
            with open(p, 'wb') as f:
                f.write(orig)
        ok_restore = (sha256(p) == hashlib.sha256(orig).hexdigest())
        print('   還原：sha256 與注入前原檔逐位元相同 = %s（注入前 %s）'
              % (ok_restore, sha_before[:12]))

        tgt = TARGET.get(code)
        if code in TARGET_TEST:
            _tn, _tp = TARGET_TEST[code]
            if _tn not in after:
                VERDICTS.append(RF.judge(code + ' ' + desc[:20], _tp, {}, [], '本輪清單沒有跑 %s' % _tn))
            else:
                VERDICTS.append(RF.judge(code + ' ' + desc[:20], _tp,
                                         RF.observations(guard_rows(OUTS.get(('BASE', _tn)), _tp)),
                                         guard_rows(OUTS.get((code, _tn)), _tp)))
        elif tgt is None:
            VERDICTS.append(RF.Verdict(code + ' ' + desc[:20], '(無綁定)', RF.INVALID,
                                       '新守衛沒有專門照這一類的斷言,原本只能用「任何一支紅」判 —— 綁不到被測斷言'))
        elif GUARD not in after:
            VERDICTS.append(RF.judge(code + ' ' + desc[:20], tgt, {}, [], '本輪清單沒有跑 %s' % GUARD))
        else:
            VERDICTS.append(RF.judge(code + ' ' + desc[:20], tgt,
                                     RF.observations(guard_rows(OUTS.get(('BASE', GUARD)), tgt)),
                                     guard_rows(OUTS.get((code, GUARD)), tgt)))
        caught = [k for k in after
                  if base.get(k) == 0 and after.get(k) not in (0, None)]
        missed = [k for k in after
                  if base.get(k) == 0 and after.get(k) == 0]
        verdict = '有防護' if caught else '★盲區'
        print('   ── 判定：%s' % verdict)
        if caught:
            print('      擋住它的測試：%s' % '、'.join(caught))
        else:
            print('      基準綠的 %d 支測試**全部照樣綠**：%s' % (len(missed), '、'.join(missed)))
        results.append({'code': code, 'desc': desc, 'status': verdict,
                        'caught_by': caught, 'still_green': missed,
                        'restored_ok': ok_restore})

    print('\n' + '=' * 100)
    print('盲區稽核結論')
    print('=' * 100)
    print('%-6s %-52s %s' % ('類別', '注入的缺陷', '判定'))
    for r in results:
        print('%-6s %-52s %s%s'
              % (r['code'], r['desc'][:50], r['status'],
                 ('（%s）' % '、'.join(r.get('caught_by', []))) if r.get('caught_by') else ''))
    blind = [r['code'] for r in results if r['status'] == '★盲區']
    print('\n★盲區清單：%s' % ('、'.join(blind) if blind else '（無）'))
    with open(os.path.join(ROOT, '_i2_blindspot_result.json'), 'w', encoding='utf-8') as f:
        json.dump({'base': base, 'results': results}, f, ensure_ascii=False, indent=2)
    print('（機器可讀結果：_i2_blindspot_result.json）')
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if all(v.counted for v in VERDICTS) else 1


if __name__ == '__main__':
    sys.exit(main())
