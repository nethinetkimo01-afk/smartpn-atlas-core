# -*- coding: utf-8 -*-
r"""MODEL_SETUP_GUIDE.md 守衛：手冊裡引用的**畫面文字**與**算術**必須對得上真實來源。

**側算基準（oracle）從哪來**：
  · 畫面文字的 oracle ＝ `ie_list.html` 的**原始碼本身**（手冊引哪一句，就去那裡找那一句）。
  · 算術的 oracle ＝ 用 `fractions.Fraction` **獨立算一次**，不從手冊抄答案。
  · 單位時間的 oracle ＝ `_qc5_timing.json`（真畫面 Playwright 實測留下的原始檔）。

**紅向怎麼做**：本檔內建 —— 拿一句**故意寫錯**的畫面文字去查，必須查不到；
  拿一組**故意算錯**的數字去比，必須不相等。兩者只要有一個「照樣通過」，
  就代表這支守衛沒在守（見 `G-RED-1`／`G-RED-2`）。

★為什麼要有這支：**手冊會腐爛，而讀的人不知道它爛了。**
  介面上那句話改掉之後，手冊還是照舊寫著舊的字 —— manager 照著找卻找不到，
  然後他會覺得是系統壞了。本檔讓「手冊與畫面不一致」變成**一條紅**。
"""
import json
import os
import sys
from fractions import Fraction

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(FB)
GUIDE = os.path.join(ROOT, '00_HANDOFF', 'MODEL_SETUP_GUIDE.md')
LIST_HTML = os.path.join(ROOT, 'ie_list.html')
TIMING = os.path.join(ROOT, '_qc5_timing.json')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
R = []

# 手冊裡引用的畫面文字 → 必須在 ie_list.html 找得到
UI_QUOTES = [
    '在此鞋型新增 Model',
    '新增 ART',
    '分派給編輯者',
    '鎖定（設為 trusted source）',
    '解鎖',
    '沒有指定 Model，無法新增 ART',
    '這個鞋型還沒有 Model',
    '建 Model 失敗',
    '底下若還有 ART 會被擋',
    '建了第一個 Model 才會真正存在',
]

N_SHOES, N_ARTS = 199, 588
CLICKS_MODEL, CLICKS_ART = 5, 3


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def main():
    print('=' * 96)
    print('MODEL_SETUP_GUIDE 守衛（手冊 vs 真實來源）')
    print('=' * 96)
    if not ck('G-0 前提：手冊與 ie_list.html 都在',
              os.path.exists(GUIDE) and os.path.exists(LIST_HTML)):
        return 1
    guide = open(GUIDE, encoding='utf-8').read()
    html = open(LIST_HTML, encoding='utf-8').read()

    print('\n-- 畫面文字逐句對照 --')
    for s in UI_QUOTES:
        in_guide, in_html = s in guide, s in html
        ck('G-1[%s]' % s, in_guide and in_html,
           '手冊有＝%s／ie_list.html 有＝%s' % (in_guide, in_html))
    # 紅向框架:G-RED-1 只換了測試自己的查詢字串,手冊與 ie_list.html 都沒動、G-1 的比對(手冊且畫面)沒在紅向輪跑
    #   → 恆等式,照實判無效(第一輪只判不修)
    v = RF.Verdict('G-RED-1 故意查不存在的畫面文字', 'G-1', RF.INVALID,
                   '恆等式:只換測試自己的查詢字串,手冊與 ie_list.html 都沒動,G-1「手冊有且畫面有」的比對沒在紅向那一輪跑;只證明 Python 的 in 會回 False')
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('G-RED-1 紅向：故意查一句不存在的畫面文字，必須查不到，框架判有效',
       '在此鞋型新增 Modelll' not in html and v.counted, '（查得到就代表這條比對根本沒在比）%s' % v.state)

    print('\n-- 算術逐項側算（Fraction，不從手冊抄答案）--')
    ops = N_SHOES * CLICKS_MODEL + N_ARTS * CLICKS_ART
    ck('G-2 總操作次數 ＝ 199×5 + 588×3', ops == 2759 and '2,759' in guide,
       '側算 %d；手冊寫 2,759 ＝ %s' % (ops, '2,759' in guide))

    if not ck('G-3 前提：實測時間原始檔在（沒有的話下面是空測）', os.path.exists(TIMING),
              TIMING):
        return 1
    t = json.load(open(TIMING, encoding='utf-8'))
    ck('G-4 手冊的單位操作數 ＝ 實測原始檔',
       t['build_one_model_clicks'] == CLICKS_MODEL
       and t['move_one_art_clicks'] == CLICKS_ART,
       '建 Model %d 次／搬 ART %d 次'
       % (t['build_one_model_clicks'], t['move_one_art_clicks']))
    sec = (Fraction(str(t['build_one_model_sec'])) * N_SHOES
           + Fraction(str(t['move_one_art_sec'])) * N_ARTS)
    hours = sec / 3600
    ck('G-5 機器速度總秒數 ＝ 199×4.45 + 588×2.88（側算 %s 秒）' % float(sec),
       abs(float(sec) - 2578.99) < 0.01 and '2,579 秒' in guide,
       '側算 %.2f 秒 ＝ %.4f 小時；手冊寫 0.72 小時 ＝ %s'
       % (float(sec), float(hours), '0.72' in guide))
    ck('G-6 人工加成 ×3 後 ≈ 2.1 小時（手冊已標明「3 是保守假設，不是實測值」）',
       abs(float(hours * 3) - 2.1) < 0.06
       and '保守假設，不是實測值' in guide,
       '側算 %.2f 小時；手冊有標明假設 ＝ %s'
       % (float(hours * 3), '保守假設，不是實測值' in guide))
    # 紅向框架:G-RED-2 用寫死的錯常數自己算一次、跟寫死的 2578.99 比,_qc5_timing.json 與手冊都沒讀 → 恆等式,判無效
    v = RF.Verdict('G-RED-2 故意用錯的單位秒數側算', 'G-5', RF.INVALID,
                   '恆等式:兩邊都是測試自己寫死的常數(4.45/2.00 與 2578.99),被測的實測原始檔與手冊都沒參與,G-5 沒在紅向那一輪跑')
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('G-RED-2 紅向：故意用錯的單位秒數側算，必須算不出 2,579，框架判有效',
       abs(float(Fraction('4.45') * N_SHOES + Fraction('2.00') * N_ARTS)
           - 2578.99) > 1 and v.counted, '（算得出來就代表這條比對沒有鑑別力）%s' % v.state)

    print('\n-- Jim 裁定必須寫在手冊裡 --')
    ck('G-7 ★「Model 編號不做自動建議、manager 全部自己命名」明文在手冊內',
       '不做自動建議' in guide and '全部你自己命名' in guide)
    ck('G-8 手冊沒有承諾系統會產生預設編號（避免 manager 空等）',
       '自動產生編號' not in guide and '系統會建議' not in guide)

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 96)
    print('MODEL_SETUP_GUIDE 守衛： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 96)
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
