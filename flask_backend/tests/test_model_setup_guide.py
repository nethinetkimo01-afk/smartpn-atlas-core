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


def _g1(guide, html, s):
    """G-1 的判準(正向與紅向共用同一支):手冊有且畫面有。"""
    a, b = s in guide, s in html
    return ('G-1[%s]' % s, a and b, [a, b])


def _g5(guide, t_text):
    """G-5 的判準(正向與紅向共用同一支):讀實測原始檔側算總秒數,要 ≈2578.99 且手冊寫 2,579 秒。"""
    tt = json.loads(t_text)
    sec = (Fraction(str(tt['build_one_model_sec'])) * N_SHOES
           + Fraction(str(tt['move_one_art_sec'])) * N_ARTS)
    return ('G-5', abs(float(sec) - 2578.99) < 0.01 and '2,579 秒' in guide, round(float(sec), 6))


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
    # 紅向框架(D 隊修):破壞打在被測來源 —— 把 ie_list.html 原文裡「在此鞋型新增 Model」那句改掉
    #   (RF.replace_once 錨點恰好 1 處;只改記憶體副本,不動檔),同一條 G-1 判準對壞畫面再跑一次。
    q1 = UI_QUOTES[0]
    t1 = 'G-1[%s]' % q1
    pos1 = [_g1(guide, html, q1)]
    mech, red1 = None, []
    try:
        red1 = [_g1(guide, RF.replace_once(html, q1, '在此鞋型加入 Model'), q1)]
    except RF.RedInvalid as ex:
        mech = str(ex)
    v = RF.judge('G-RED-1 畫面那句被改掉(手冊沒跟著改)', t1, RF.observations(pos1), red1, mech)
    VERDICTS.append(v)
    print('  ' + v.line() + '　(正向 %s／壞畫面 %s)' % (pos1, red1))
    ck('G-RED-1 紅向：畫面文字改掉後 G-1 必須翻紅，框架判有效', v.counted, v.state)

    print('\n-- 算術逐項側算（Fraction，不從手冊抄答案）--')
    ops = N_SHOES * CLICKS_MODEL + N_ARTS * CLICKS_ART
    ck('G-2 總操作次數 ＝ 199×5 + 588×3', ops == 2759 and '2,759' in guide,
       '側算 %d；手冊寫 2,759 ＝ %s' % (ops, '2,759' in guide))

    if not ck('G-3 前提：實測時間原始檔在（沒有的話下面是空測）', os.path.exists(TIMING),
              TIMING):
        return 1
    t_text = open(TIMING, encoding='utf-8').read()
    t = json.loads(t_text)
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
    # 紅向框架(D 隊修):破壞打在被測來源 —— 實測原始檔 _qc5_timing.json 的「建一個 Model 秒數」4.45 改成 2.00
    #   (RF.replace_once 錨點恰好 1 處;只改記憶體副本),同一條 G-5 判準對壞原始檔再跑一次。
    pos5 = [_g5(guide, t_text)]
    mech, red5 = None, []
    try:
        red5 = [_g5(guide, RF.replace_once(t_text, '"build_one_model_sec": 4.45', '"build_one_model_sec": 2.00'))]
    except RF.RedInvalid as ex:
        mech = str(ex)
    v = RF.judge('G-RED-2 實測原始檔單位秒數被改', 'G-5', RF.observations(pos5), red5, mech)
    VERDICTS.append(v)
    print('  ' + v.line() + '　(正向 %s／壞原始檔 %s)' % (pos5, red5))
    ck('G-RED-2 紅向：實測秒數被改後 G-5 必須翻紅，框架判有效', v.counted, v.state)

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
