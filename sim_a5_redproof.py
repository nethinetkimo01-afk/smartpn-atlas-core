# -*- coding: utf-8 -*-
r"""紅向實證 · A5 送審／撤回 —— 證明 `sim_a5_review.py` 的斷言真的在測東西。

判準與 A4 那支相同（見 `sim_a4_redproof.py` 的註解）：
  ① 被點名的那條**必須**翻紅　② **不得整排翻紅**（否則斷言互相牽連，紅了也指不出哪裡壞）
連帶翻紅是合法的 —— 本模擬是一條連續劇情。
"""
import io
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
DBP = os.path.join(ROOT, 'flask_backend', 'database.py')
APP = os.path.join(ROOT, 'flask_backend', 'app.py')
HTM = os.path.join(ROOT, 'ie_model_edit.html')
SIM = os.path.join(ROOT, 'sim_a5_review.py')
OUT = os.path.join(os.environ.get('TEMP', '.'), '_sim_a5_redproof_out.md')

# ★E1 修(2026-10-17):上一輪 N1/N3/N4/N5/N6/N7 錨點命中 0 次 —— 產品碼形狀變了,保護本身都還在,
#   錨點逐一改指向它現在的樣子(唯一錨點,框架 replace_once 驗):
#   N1 `_model_frozen_error` 合成一支(鎖定 or 待審,多了 stage/eolr 參數);
#   N3 送審鈕多一個 `!SCRATCH_ID` 條件;N4/N5 閘從 `_require_editor` 換成 `_require_submitter`(C-1034);
#   N6 儲存鈕還原改成 if(b){…} 區塊(C-057 加 UNASSIGNED、暫存版分支);
#   N7 必填由「擋」改「提示不阻止」(10_SPEC 8-4-2),指名到格的文字在 notice。
MUTANTS = [
    # 待審版凍結整條拿掉 → 畫面與 API 兩層都必須紅
    ('N1 凍結無效力', DBP,
     "eolr=eolr)\n                or _model_pending_error(model_id, conn))",
     "eolr=eolr))  # REDPROOF N1",
     {'A5-5 待審凍結API', 'A5-6 值沒被改'}),
    # 前端凍結旗標拿掉 → 畫面那一層必須紅（後端仍擋，∴ 這條專測「畫面說可以」）
    ('N2 畫面不凍結', HTM,
     "  PENDING = (REVIEW.status==='pending');",
     "  PENDING = false;  // REDPROOF N2",
     {'A5-4 待審凍結畫面'}),
    # 兩鈕不互換（送審鈕在 pending 時照樣出現）
    ('N3 兩鈕不互換', HTM,
     "  if(sb) sb.style.display = (canReview && !PENDING && !LOCKED && !SCRATCH_ID)? '' : 'none';",
     "  if(sb) sb.style.display = canReview? '' : 'none';  // REDPROOF N3",
     {'A5-3 待審兩鈕'}),
    # 送審閘放寬成 editplus（含 manager）→ 閘 3 那條必須紅
    ('N4 送審放行manager', APP,
     "    err = _require_submitter()\n    if err: return err\n    err = _require_model_assigned(model_id, '送審')",
     "    err = _require_editplus()  # REDPROOF N4\n    if err: return err\n    err = _require_model_assigned(model_id, '送審')",
     {'A5-11 閘3 送審'}),
    # 撤回閘放寬 → 撤回那條必須紅（證明兩支閘各自都有人守）
    ('N5 撤回放行manager', APP,
     "    err = _require_submitter()\n    if err: return err\n    err = _require_model_assigned(model_id, '撤回送審')",
     "    err = _require_editplus()  # REDPROOF N5\n    if err: return err\n    err = _require_model_assigned(model_id, '撤回送審')",
     {'A5-12 閘3 撤回'}),
    # 唯讀還原那一行拿掉 → 撤回後存不了（本輪抓到的真缺陷，要有斷言守著）
    ('N6 撤回後存不了', HTM,
     "      else{ b.style.display=''; b.removeAttribute('data-locked'); b.disabled=false; b.title=''; }",
     "      else{ }  // REDPROOF N6",
     {'A5-10 撤回後可改'}),
    # 必填提示不指名到格
    ('N7 必填不指名', DBP,
     "'notice': '這些格子還沒填（★仍然送得出審，請自行判斷）：%s%s。'\n                                 % (head, more),",
     "'notice': '有欄位未填。',  # REDPROOF N7",
     {'A5-13 必填指名'}),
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


def run_sim(tag):
    env = dict(os.environ, SIM_A5_OUT=OUT, SIM_A5_PORT=os.environ.get('SIM_A5_PORT', '5881'), PYTHONIOENCODING='utf-8')
    # ★★先刪報表再跑：不刪的話,劇情中途炸掉時檔案會**停在上一輪的內容**,
    #   而紅向是拿報表比對的 ⇒ 它會安靜地比到別人的結果（本輪踩過,N2/N6 各誤判一次）。
    try:
        os.remove(OUT)
    except OSError:
        pass
    subprocess.run([sys.executable, SIM, '--headless'], cwd=ROOT, env=env,
                   capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    if not os.path.exists(OUT):
        LAST[0] = {}
        return {}          # 連報表都沒寫出來 ＝ 全部沒跑到（一律當翻紅）
    LAST[0] = parse_rows(OUT)
    return parse(OUT)


def main():
    print('=' * 96)
    print('紅向實證 · A5 送審／撤回 · %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=' * 96)
    base = run_sim('BASE')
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
            print('  [壞] %-18s 突變錨點不唯一（命中 %d 次）' % (tag, src.count(old)))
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
            got = run_sim(tag)
            VERDICTS.append(RF.judge(tag, sorted(want), RF.observations(rf_rows(BASE_ROWS, want)),
                                     rf_rows(LAST[0], want)))
            flipped = {k for k in green if got.get(k) != '過'}
            ok = want <= flipped and flipped != green
            print('  [%s] %-18s 翻紅=%s　要求⊆=%s'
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
