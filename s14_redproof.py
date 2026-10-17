# -*- coding: utf-8 -*-
r"""★S14 幕 2 兩個修法的紅向(D3:弄壞 → ★必翻紅 → 還原,★還原後 sha256 逐位元相同)。

★被測的兩件事
  ★C-615 新列的【正常時間】要渲染成衍生欄(灰底鎖死)⇒ ★打完源頭欄就看得到 6.0000
  ★C-616 工序旁「×」★直接刪,★不跳對話框(Jim 逐字)

★做法:★把修法【就地弄壞】→ ★用同一支 `s14_run.py --act 2` 真畫面重跑 →
   ★那一步★必須翻紅 → ★還原 → ★檔案 sha256 ★逐位元相同。
★★一個從來不會紅的判準,★綠了也不代表它在量東西(SKILL 第八節 D3)。
"""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
HTML = os.path.join(ROOT, 'ie_model_edit.html')
DBPY = os.path.join(ROOT, 'flask_backend', 'database.py')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
import json                               # noqa: E402
# ★紅向修理(E1):證據檔不再寫資料中心 —— 改寫暫存區,由下方 _WRAP 把 sim7_env 的 DC/ORD/SHOT 換成暫存路徑
#   (sim7_env.ORD 寫死在資料中心;紅向只需要讀回本輪證據 json,不需要同步回 DC)。
import tempfile                           # noqa: E402
_TMPDC = os.path.join(tempfile.gettempdir(), 's14_redproof_rfE_DC')
ORD = os.path.join(_TMPDC, '3_過程', '劇本證據')
_WRAP = ("import os, sys, runpy; sys.path.insert(0, %r); import sim7_env as E; "
         "E.DC = %r; E.ORD = os.path.join(E.DC, '3_過程', '劇本證據'); "
         "E.SHOT = os.path.join(E.ORD, 'shots_%%s' %% E.RUN_DATE); "
         "os.makedirs(E.ORD, exist_ok=True); sys.argv = ['s14_run.py'] + sys.argv[1:]; "
         "runpy.run_path(os.path.join(%r, 's14_run.py'), run_name='__main__')") % (ROOT, _TMPDC, ROOT)
VERDICTS = []
_BASE = {}

# ★弄壞法:把「分區級 std_source 也算衍生」那一段拿掉 ⇒ 回到只看該列的 normal_time_calc
#   ★紅向修理(E1):產品碼後來在這一句後面又接了 `|| NT_FORMULA.has(z);`(公式型分區名單),
#   ⇒ 舊錨點(以 `;` 結尾)0 命中;錨點改成 C-615 那一句本身(含換行,唯一),只拿掉它。
BREAK_A = (
    "                   || ['formula_cut','formula_machine'].includes(stdSrc)" + chr(10),
    "                   || false   /* ★紅向:弄壞 C-615 */" + chr(10))
# ★弄壞法:把 Jim 明文不要的確認對話框加回去 ⇒ 「×」又會跳框
BREAK_B = (
    "  if(!(await _flushBeforeStructural())) return;\n  try{\n    const r=await api('/api/model/'+MODEL_ID+'/ie_row',{method:'DELETE',",
    "  if(!(await AtlasDialog.confirm({title:AtlasI18n.t('tip.del'),"
    "message:AtlasI18n.t('ask.delrow',{n:seq}),okText:AtlasI18n.t('btn.del'),danger:true})))"
    " return;   /* ★紅向:弄壞 C-616 */\n"
    "  if(!(await _flushBeforeStructural())) return;\n  try{\n"
    "    const r=await api('/api/model/'+MODEL_ID+'/ie_row',{method:'DELETE',")


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


# ★★幕 3 的紅向 —— ★工單 S0 逐字:「★紅向:讓源頭欄各存一份 → ★改一版另一版不變 → ★必紅」
#   ★弄壞法:★把【寫】那一頭的本尊列查找/插入從 `CANON_EOLR` 換成【這一版的 eolr】
#   ⇒ ★60 與 120 各寫各的列 ＝ ★源頭欄各存一份(★正是 C-511 之前的形狀)。
NL = chr(10)
BREAK_C = [
    # ① 讀本尊列那一頭:CANON_EOLR → 這一版的 e
    ("                       (model_id, CANON_EOLR, seg, z, seq, stage_id)).fetchone()"
     + NL + "    # ★實際人數★不進源頭列",
     "                       (model_id, e, seg, z, seq, stage_id)).fetchone()"
     + NL + "    # ★實際人數★不進源頭列"),
    # ② 插入那一頭一起換,否則會插回本尊列 ⇒ 弄壞得不徹底
    ("        args = ([model_id, CANON_EOLR, seg, z, seq, stage_id, part_name, mat_cat]",
     "        args = ([model_id, e, seg, z, seq, stage_id, part_name, mat_cat]"),
]


# ★★幕 5-1 的紅向 —— ★工單 S7 逐字:「★紅向:★拿掉旗標 → ★改過的被蓋回 → ★必紅」
#   ★弄壞法:★把 `recalc()` 裡「只碰 `data-auto=1` 的格子」那個條件拿掉
#   ⇒ ★連【已覆寫】的格子也被理論人數蓋回去。
BREAK_D = (
    "    if(_acEl && _acEl.getAttribute('data-auto')==='1'){",
    "    if(_acEl){   /* ★紅向:拿掉旗標 */")


# ★★C-622 的紅向 —— ★工單 S7 逐字 5-3:「跳出【該分區所有工序】清單」
#   ★弄壞法:★把清單的來源從【這一個分區那張表】換成【整頁所有分區的表】
#   ⇒ ★別的分區那幾道會一起跑進清單裡(★正是「不得跨分區」要擋的形狀)。
#   ★這個弄壞法同時證明兩件事:★① 5-3 那條判準真的在量東西;
#     ★② 對照組(針車支流那 2 道)★不是擺著好看 —— ★它們一混進來就被抓到。
BREAK_E = (
    "  const tb = document.querySelector('table.zt[data-zone=\"'+cssq(z)+'\"]');"
    + NL + "  if(!tb) return [];"
    + NL + "  return [...tb.querySelectorAll('tbody tr[data-seq]:not([data-newrow])')].map(tr=>{",
    "  const tb = document;   /* ★紅向:弄壞 C-622 的分區範圍 */"
    + NL + "  return [...tb.querySelectorAll("
    + "'table.zt[data-zone] tbody tr[data-seq]:not([data-newrow])')].map(tr=>{")

# ★★C-623 的紅向 —— ★工單 S7 逐字 5-6:「分區小計 = 未入群各道 + 5(★群只算一次)」
#   ★弄壞法:★把「合併群的合計人數加進分區小計」那一行停掉
#   ⇒ ★回到修法之前的形狀:★那 5 個人整個不見,小計只剩未入群那一道。
BREAK_F = (
    "      if(!isNaN(v)&&v>=0){ zAc[z]=(zAc[z]||0)+v; segAc+=v; hasAc=true; }"
    + NL + "    });"
    + NL + "  });"
    + NL + "  document.querySelectorAll('td[data-zone-th]')",
    "      if(false){ zAc[z]=(zAc[z]||0)+v; segAc+=v; hasAc=true; }"
    + "   /* ★紅向:弄壞 C-623 */"
    + NL + "    });"
    + NL + "  });"
    + NL + "  document.querySelectorAll('td[data-zone-th]')")


def run_act(tag, act):
    # ★紅向框架:埠預設 5153(不撞別人的 5141)、證據日期帶 rfE_ 前綴並先刪舊檔 ⇒ 沒跑出來就是取不到
    date = 'rfE_RED_%s' % tag
    jf = os.path.join(ORD, 'S14_act%s_%s.json' % (act, date))
    if os.path.exists(jf):
        os.remove(jf)
    env = dict(os.environ, SIM7_DATE=date, SIM7_PORT=os.environ.get('SIM7_PORT', '5153'))
    r = subprocess.run([sys.executable, '-c', _WRAP, '--act', act, '--headless'],
                       cwd=ROOT, capture_output=True, encoding='utf-8',
                       errors='replace', env=env, timeout=1800)
    out = (r.stdout or '') + (r.stderr or '')
    v = {}
    for m in re.finditer(r'\[(過|不過|未取得證據)\]\s+(\d-\d)\s', out):
        v[m.group(2)] = m.group(1)
    rows = []                              # 觀測值:證據檔裡該步驟的畫面/庫實得(產品行為)
    if os.path.exists(jf):
        for row in json.load(io.open(jf, encoding='utf-8')):
            if row.get('act') != '一':
                rows.append((row['step'], row['verdict'] == '過', str(row['actual'])))
    return v, out, rows


def base_rows(act):
    """紅向框架:同一幕沒破壞的正向一輪(每幕只跑一次)。"""
    if act not in _BASE:
        _v, _o, rows = run_act('BASE_act%s' % act, act)
        _BASE[act] = rows
        print('── 正向 act %s:%s' % (act, {k: x for k, x in sorted(_v.items())}))
    return _BASE[act]


def one(name, mark, want_red_step, target=None, act='2'):
    target = target or HTML
    src = io.open(target, encoding='utf-8').read()
    marks = mark if isinstance(mark, list) else [mark]
    base = RF.observations(base_rows(act))
    broken = src
    try:
        for old, new in marks:
            broken = RF.replace_once(broken, old, new)   # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        print('★★%s:★找不到要弄壞的那一段 —— ★紅向不成立(★工具先驗不過)' % name)
        print('     %s' % ex)
        VERDICTS.append(RF.judge(name, want_red_step, base, [], str(ex)))
        return False
    before = sha(target)
    shutil.copy2(target, target + '.redbak')
    io.open(target, 'w', encoding='utf-8', newline='').write(broken)
    try:
        v, out, rows = run_act(name, act)
    finally:
        shutil.copy2(target + '.redbak', target)
        os.remove(target + '.redbak')
    after = sha(target)
    got = v.get(want_red_step, '(沒跑到)')
    vd = RF.judge(name, want_red_step, base, rows)
    VERDICTS.append(vd)
    print('── %s ──' % name)
    print('   ★弄壞之後 %s = %s(★應為【不過】)' % (want_red_step, got))
    print('   ★同一輪其餘步驟:%s'
          % {k: x for k, x in sorted(v.items()) if k != want_red_step})
    print('   ★還原後 sha256 逐位元相同 = %s' % (before == after))
    if not vd.counted:
        print(out[-1200:])
    return vd.counted and (before == after)


def _rf_tail():
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))


def main():
    print('★ie_model_edit.html sha256(修法在的時候) = %s' % sha(HTML))
    only = sys.argv[1] if len(sys.argv) > 1 else ''
    if only == 'E':
        e = one('C622', BREAK_E, '5-3', act='5')
        f = one('C623', BREAK_F, '5-6', act='5')
        print()
        print('=' * 78)
        print('★C-622「該分區所有工序 / 不得跨分區」紅向成立 = %s' % e)
        print('★C-623「群的合計人數要進分區小計」紅向成立   = %s' % f)
        print('★★兩條都成立 = %s' % (e and f))
        _rf_tail()
        return 0 if (e and f) else 1
    if only == 'D':
        d = one('S7_FLAG', BREAK_D, '5-2', act='5')
        print()
        print('=' * 78)
        print('★S7「拿掉旗標 → 改過的被蓋回 → 必紅」紅向成立 = %s' % d)
        _rf_tail()
        return 0 if d else 1
    a = one('C615', BREAK_A, '2-2')
    b = one('C616', BREAK_B, '2-6')
    c = one('S0_EOLR', BREAK_C, '3-2', target=DBPY, act='3')
    print()
    print('=' * 78)
    print('★C-615 紅向成立      = %s' % a)
    print('★C-616 紅向成立      = %s' % b)
    print('★S0 兩版同源 紅向成立 = %s(★工單 S0 逐字要求的那一條)' % c)
    print('★★三條都成立 = %s' % (a and b and c))
    _rf_tail()
    return 0 if (a and b and c) else 1


if __name__ == '__main__':
    sys.exit(main())
