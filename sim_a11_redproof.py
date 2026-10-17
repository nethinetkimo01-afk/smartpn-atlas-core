# -*- coding: utf-8 -*-
r"""紅向實證 · A11 語言切換 —— 證明 `sim_a11_lang.py` 的斷言真的在測東西。

★A11-3 這一條**第一版是假紅**（掃到頁內 `<script>` 的原始碼），修完之後
  依 CLAUDE.md 坑③「修完假紅要再做紅向實證，證明不是調成永遠綠燈」——
  ∴ Q1 專門把一個語言鍵拿掉，A11-3 必須當場翻紅。

判準：①被點名的必須翻紅　②不得整排翻紅。跑前先刪報表。
"""
import io
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
I18N = os.path.join(ROOT, 'atlas_i18n.js')
HTM = os.path.join(ROOT, 'ie_model_edit.html')
SIM = os.path.join(ROOT, 'sim_a11_lang.py')
OUT = os.path.join(os.environ.get('TEMP', '.'), '_sim_a11_redproof_out.md')

MUTANTS = [
    # 拿掉一個語言鍵 → 表頭變 `⟪col.normal_time⟫`（fail-loud）→ A11-3 必須紅
    # ★E1 修(2026-10-17):zh 欄名依 BT-18 / C-310 改成 Excel 的「正常時間 (秒/雙)」,原錨點命中 0 次;
    #   錨點改指向現行那一行(同一個鍵、同一道 fail-loud 保護)。
    ('Q1 缺一個語言鍵', I18N,
     "    'col.normal_time':       { zh: '正常時間 (秒/雙)', en: 'Normal Time',     vi: 'Thời gian thường' },",
     "    // REDPROOF Q1",
     {'A11-3 無缺鍵', 'A11-2 三語相異'}),
    # 不建切換器 → 鈕不見（C-017 缺鈕＝漏做）
    ('Q2 不建切換器', HTM,
     "  if(lb && !document.getElementById('langsw')) lb.innerHTML=AtlasI18n.switcherHtml();",
     "  // REDPROOF Q2",
     {'A11-1 鈕存在'}),
    # 切語言不回填未存輸入 → 靜默資料遺失
    ('Q3 切語言吞輸入', HTM,
     "  if(SHEET){ renderGrid(SHEET); restoreInputs(snap); recalc(); }",
     "  if(SHEET){ renderGrid(SHEET); recalc(); }  // REDPROOF Q3",
     {'A11-5 不吞未存值'}),
    # 越文時仍編中文欄 → 越南籍員工存一次檔就蓋掉中文工序名
    ('Q4 越文蓋中文欄', HTM,
     "          cls=SRC_CLASS.process_name_vi;                  // 'pnvi'",
     "          cls=SRC_CLASS.process_name;  // REDPROOF Q4",
     {'A11-6 越文各存各欄'}),
]



# ── 紅向框架(工單 20261017 第十六項第 1 件)──────────────────────────────────
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402
LAST = [{}]
VERDICTS = []


def parse_rows(path):
    """{項: (判定, 報表整列)} —— 報表整列含模擬量到的畫面/DB 實得(觀測值)。"""
    got = {}
    for ln in io.open(path, encoding='utf-8').read().splitlines():
        if ln.startswith('| ') and ln.count('|') >= 6 and '**' in ln:
            c = [x.strip() for x in ln.strip('|').split('|')]
            got[c[0]] = (c[1].strip('*'), ' | '.join(c[2:]))
    return got


def rf_rows(rows, want):
    return [(k, rows[k][0] == '過', rows[k][1]) for k in sorted(want) if k in rows]

def parse(path):
    got = {}
    for ln in io.open(path, encoding='utf-8').read().splitlines():
        if ln.startswith('| ') and ln.count('|') >= 6 and '**' in ln:
            c = [x.strip() for x in ln.strip('|').split('|')]
            got[c[0]] = c[1].strip('*')
    return got


def run_sim():
    env = dict(os.environ, SIM_A11_OUT=OUT, SIM_A11_PORT=os.environ.get('SIM_A11_PORT', '5884'), PYTHONIOENCODING='utf-8')
    try:
        os.remove(OUT)
    except OSError:
        pass
    subprocess.run([sys.executable, SIM, '--headless'], cwd=ROOT, env=env,
                   capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    LAST[0] = parse_rows(OUT) if os.path.exists(OUT) else {}
    return parse(OUT) if os.path.exists(OUT) else {}


def main():
    print('=' * 96)
    print('紅向實證 · A11 語言切換 · %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=' * 96)
    base = run_sim()
    BASE_ROWS = LAST[0]
    green = {k for k, v in base.items() if v == '過'}
    bad = [k for k, v in base.items() if v != '過']
    print('基準：過 %d 項' % len(green))
    if bad:
        print('★基準不是全綠（%r）—— 先修正向。' % bad)
        print('  (紅向框架:照跑,由觀測值逐條判;正向就紅的被測斷言判無效)')
    fails = 0
    for tag, path, old, new, want in MUTANTS:
        src = io.open(path, encoding='utf-8').read()
        if src.count(old) != 1:
            print('  [壞] %-16s 突變錨點不唯一（命中 %d 次）' % (tag, src.count(old)))
            fails += 1
            try:
                RF.replace_once(src, old, new)
                _mech = '錨點檢查不一致'
            except RF.RedInvalid as ex:
                _mech = str(ex)
            VERDICTS.append(RF.judge(tag, sorted(want), RF.observations(rf_rows(BASE_ROWS, want)), [], _mech))
            continue
        io.open(path, 'w', encoding='utf-8').write(RF.replace_once(src, old, new))   # 機制層
        try:
            got = run_sim()
            VERDICTS.append(RF.judge(tag, sorted(want), RF.observations(rf_rows(BASE_ROWS, want)),
                                     rf_rows(LAST[0], want)))
            flipped = {k for k in green if got.get(k) != '過'}
            ok = want <= flipped and flipped != green
            print('  [%s] %-16s 翻紅=%s　要求⊆=%s'
                  % ('紅' if ok else '假綠', tag, sorted(flipped), sorted(want)))
            if not ok:
                fails += 1
        finally:
            io.open(path, 'w', encoding='utf-8').write(src)
    print('\n突變 %d 個，未達標 %d 個' % (len(MUTANTS), fails))
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 1 if (fails or bad or not all(v.counted for v in VERDICTS)) else 0


if __name__ == '__main__':
    sys.exit(main())
