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

# ★弄壞法:把「分區級 std_source 也算衍生」那一段拿掉 ⇒ 回到只看該列的 normal_time_calc
BREAK_A = (
    "                   || ['formula_cut','formula_machine'].includes(stdSrc);",
    "                   || false;   /* ★紅向:弄壞 C-615 */")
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


def run_act2(tag):
    env = dict(os.environ, SIM7_DATE='20260818_RED_%s' % tag)
    r = subprocess.run([sys.executable, 's14_run.py', '--act', '2', '--headless'],
                       cwd=ROOT, capture_output=True, encoding='utf-8',
                       errors='replace', env=env, timeout=1800)
    out = (r.stdout or '') + (r.stderr or '')
    v = {}
    for m in re.finditer(r'\[(過|不過|未取得證據)\]\s+(2-\d)\s', out):
        v[m.group(2)] = m.group(1)
    return v, out


def one(name, mark, want_red_step):
    src = io.open(HTML, encoding='utf-8').read()
    old, new = mark
    if old not in src:
        print('★★%s:★找不到要弄壞的那一段 —— ★紅向不成立(★工具先驗不過)' % name)
        return False
    before = sha(HTML)
    shutil.copy2(HTML, HTML + '.redbak')
    io.open(HTML, 'w', encoding='utf-8', newline='').write(src.replace(old, new, 1))
    try:
        v, out = run_act2(name)
    finally:
        shutil.copy2(HTML + '.redbak', HTML)
        os.remove(HTML + '.redbak')
    after = sha(HTML)
    got = v.get(want_red_step, '(沒跑到)')
    red = (got == '不過')
    print('── %s ──' % name)
    print('   ★弄壞之後 %s = %s(★應為【不過】)' % (want_red_step, got))
    print('   ★同一輪其餘步驟:%s'
          % {k: x for k, x in sorted(v.items()) if k != want_red_step})
    print('   ★還原後 sha256 逐位元相同 = %s' % (before == after))
    if not red:
        print(out[-1200:])
    return red and (before == after)


def main():
    print('★ie_model_edit.html sha256(修法在的時候) = %s' % sha(HTML))
    a = one('C615', BREAK_A, '2-2')
    b = one('C616', BREAK_B, '2-6')
    print()
    print('=' * 78)
    print('★C-615 紅向成立 = %s' % a)
    print('★C-616 紅向成立 = %s' % b)
    print('★★兩條都成立 = %s' % (a and b))
    return 0 if (a and b) else 1


if __name__ == '__main__':
    sys.exit(main())
