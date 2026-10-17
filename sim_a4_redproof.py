# -*- coding: utf-8 -*-
r"""紅向實證 · A4 增刪道 —— **證明 `sim_a4_rowops.py` 的斷言真的在測東西**。

CLAUDE.md 坑②逐字：「綠燈不等於證據……斷言若從未紅過，它可能根本沒在測東西。」
∴ 每一條斷言各配一個**成對突變**：把它要守的那件事故意弄壞，
該條**必須**由「過」翻成「不過」，而**其餘條目不得跟著翻**（紅點互斥）——
一改就整排紅，代表斷言之間互相牽連，紅了也指不出是哪裡壞。

跑法：`python sim_a4_redproof.py`（自動 headless）。
每一輪：改檔 → 跑模擬 → 比對翻紅集合 → **無論成敗都還原**（finally）。
"""
import io
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
DBP = os.path.join(ROOT, 'flask_backend', 'database.py')
HTM = os.path.join(ROOT, 'ie_model_edit.html')
SIM = os.path.join(ROOT, 'sim_a4_rowops.py')
OUT = os.path.join(os.environ.get('TEMP', '.'), '_sim_a4_redproof_out.md')

# (標籤, 檔, 原字串, 突變字串, 必須翻紅的項)
MUTANTS = [
    # ★E1 修(2026-10-17):產品碼呼叫改成兩行(加 stage_id=sid,G2-3),原單行錨點命中 0 次;
    #   錨點改指向現行那一行,破壞 = 短路掉位移(`0 and …` 不呼叫,續行語法不變)。
    ('M1 刪後不重排', DBP,
     "        moved = _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, seq, -1,\n",
     "        moved = 0 and _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, seq, -1,  # REDPROOF M1\n",
     {'A4-7 刪+重排'}),
    # ★M2(只位移本版)作廢待裁:它要拿掉的「兩版各一列、位移時兩版一起動」那道保護,
    #   已由 C-511(commit 4ae4068,EOLR 兩版同源:一道工序一列、eolr=CANON_EOLR)
    #   結構性取代 —— `_eolr_both()` 現在只回 [CANON_EOLR],沒有「孿生版」可漏。
    #   見 flask_backend/database.py `CANON_EOLR` 上方 C-511 註解、
    #   DC 1_規格/M1_IE/10_SPEC_合併版_草稿_v2.md:30611。不計入,見 VOIDED。
    ('M3 插到上方', DBP,
     "        moved = _shift_model_ie_seq(conn, model_id, eolrs, seg, zone, after, +1,\n"
     "                                    stage_id=sid)\n"
     "        new_seq = after + 1\n",
     "        moved = _shift_model_ie_seq(conn, model_id, eolrs, seg, zone, after - 1, +1,\n"
     "                                    stage_id=sid)\n"
     "        new_seq = after  # REDPROOF M3\n",
     {'A4-4 插在下方'}),
    ('M4 不先存就動結構', HTM,
     "  if(!(await _flushBeforeStructural())) return;\n  try{\n    const r=await api('/api/model/'+MODEL_ID+'/ie_row',{method:'POST',",
     "  try{\n    const r=await api('/api/model/'+MODEL_ID+'/ie_row',{method:'POST',",
     {'A4-10 不吞未存值'}),
    ('M5 唯讀留入口', HTM,
     "  document.querySelectorAll('#grid .rowact').forEach(e=>{ e.style.display='none'; });",
     "  // REDPROOF M5",
     {'A4-12 唯讀無入口'}),
    ('M6 空白列給鈕', HTM,
     "  const act = isNew ? '' :",
     "  const act = false ? '' :   // REDPROOF M6",
     {'A4-11 空白列無鈕'}),
]



# ── 紅向框架(工單 20261017 第十六項第 1 件)──────────────────────────────────
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402
LAST = [{}]
VOIDED = [('M2 只位移本版', '保護已不在:C-511(commit 4ae4068)工序本體一列、_eolr_both 只回 [CANON_EOLR];'
           '規格 DC 1_規格/M1_IE/10_SPEC_合併版_草稿_v2.md:30611「工序本體一份不變(C-511、CANON_EOLR = 0)」')]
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
    """讀回報表的判定：{項: 判定}。"""
    got = {}
    for ln in io.open(path, encoding='utf-8').read().splitlines():
        if ln.startswith('| ') and ln.count('|') >= 6 and '**' in ln:
            c = [x.strip() for x in ln.strip('|').split('|')]
            got[c[0]] = c[1].strip('*')
    return got


def run_sim(tag):
    env = dict(os.environ, SIM_A4_OUT=OUT, SIM_A4_REDPROOF=tag,
               SIM_A4_PORT=os.environ.get('SIM_A4_PORT', '5880'), PYTHONIOENCODING='utf-8')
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
    print('紅向實證 · A4 增刪道 · %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=' * 96)
    base = run_sim('BASE')
    BASE_ROWS = LAST[0]
    green = {k for k, v in base.items() if v == '過'}
    print('基準：過 %d 項 → %s' % (len(green), sorted(green)))
    bad = [k for k, v in base.items() if v not in ('過', '作廢')]   # 作廢 = 合約改了(見模擬內註),不算正向紅
    if bad:
        print('★基準就不是全綠（%r）—— 紅向沒有意義，先修正向。' % bad)
        print('  (紅向框架:照跑,由觀測值逐條判;正向就紅的被測斷言判無效)')

    fails = 0
    for tag, path, old, new, want in MUTANTS:
        src = io.open(path, encoding='utf-8').read()
        if src.count(old) != 1:
            print('  [壞] %-16s 突變錨點不唯一（命中 %d 次）—— 錨點必須唯一'
                  % (tag, src.count(old)))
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
            # ★判準兩條，缺一不可：
            #   ① 被點名的那條**必須**翻紅（否則它根本沒在測這件事）
            #   ② **不得整排翻紅**（一改就全紅 ＝ 斷言互相牽連，紅了也指不出哪裡壞）
            #   ★連帶翻紅是**合法**的：本模擬是一條連續劇情，前一步的結構壞掉，
            #     後面吃同一份結構的斷言本來就跟著紅。要求「恰好只有一條」等於
            #     逼人把後面的斷言寫鬆 —— 那是拿掉守衛，不是提高精度。
            ok = want <= flipped and flipped != green
            print('  [%s] %-16s 翻紅=%s　要求⊆=%s'
                  % ('紅' if ok else '假綠', tag, sorted(flipped), sorted(want)))
            if not ok:
                fails += 1
        finally:
            io.open(path, 'w', encoding='utf-8').write(src)   # ★無論如何還原
    print('\n突變 %d 個，未達標 %d 個' % (len(MUTANTS), fails))
    for v in VERDICTS:
        print(v.line())
    for tag, why in VOIDED:
        print('[作廢待裁] %s:%s' % (tag, why))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 1 if (fails or bad or not all(v.counted for v in VERDICTS)) else 0


if __name__ == '__main__':
    sys.exit(main())
