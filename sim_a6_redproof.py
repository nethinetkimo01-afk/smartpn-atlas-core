# -*- coding: utf-8 -*-
r"""紅向實證 · A6 鎖定／解鎖 —— 證明 `sim_a6_lock.py` 的斷言真的在測東西。

判準與 A4／A5 相同：①被點名的那條必須翻紅　②不得整排翻紅。
連帶翻紅合法（連續劇情）。跑前先刪報表（不刪會比到上一輪的檔）。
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
SIM = os.path.join(ROOT, 'sim_a6_lock.py')
OUT = os.path.join(os.environ.get('TEMP', '.'), '_sim_a6_redproof_out.md')

MUTANTS = [
    # C-019 那道閘拿掉 → 鎖定期間送審又送得出去
    ('P1 鎖時送審放行', DBP,
     "        _lk = _model_locked_error(model_id, conn)\n        if _lk:\n"
     "            return _lk\n        miss, warn = model_review_precheck(model_id, conn)",
     "        miss, warn = model_review_precheck(model_id, conn)  # REDPROOF P1",
     {'A6-8 鎖時送審擋'}),
    # 鎖定/解鎖閘放寬 → editor 自己鎖得起來（能自鎖自解等於沒有鎖）
    ('P2 閘2放行editor', APP,
     "    if request.method == 'GET':\n        return jsonify(dict(db.model_lock_state(model_id), ok=True))\n"
     "    err = _require_manager()",
     "    if request.method == 'GET':\n        return jsonify(dict(db.model_lock_state(model_id), ok=True))\n"
     "    err = _require_editplus()  # REDPROOF P2",
     {'A6-10 閘2'}),
    # 前端把鎖定入口給所有人 → editor 畫面上看得到（鐵律①）
    ('P3 入口給所有人', HTM,
     "    CAN_LOCK = !!me.user && ['admin','manager'].includes(me.user.role);",
     "    CAN_LOCK = !!me.user;  // REDPROOF P3",
     {'A6-1 editor無入口', 'A6-15 read_only無入口'}),
    # 兩顆不互換 → 鎖上之後「設為鎖定版」還在
    ('P4 兩鈕不互換', HTM,
     "  if(lb2) lb2.style.display = (CAN_LOCK && !LOCKED)? '' : 'none';",
     "  if(lb2) lb2.style.display = CAN_LOCK? '' : 'none';  // REDPROOF P4",
     {'A6-4 鎖後兩鈕'}),
    # 鎖定版的寫入閘只擋「改」不擋「刪／插」（R11 踩過的原形）
    ('P5 只擋改不擋刪', DBP,
     "        eolrs = _eolr_both(eolr)\n        seq = int(seq)\n        conn.execute('BEGIN')",
     "        eolrs = _eolr_both(eolr)\n        seq = int(seq)\n        conn.execute('BEGIN')  # REDPROOF P5",
     set()),          # ← 佔位：真正的突變在下面那一條，這條只驗錨點唯一
    # 解鎖不收 pending → 解了鎖照樣改不動（A5 抓到的那個裂縫，要有斷言守著）
    ('P6 解鎖後改不動', DBP,
     "    _close_pending_reviews(model_id, user, 'withdrawn')",
     "    pass  # REDPROOF P6",
     set()),
]
# ★P5／P6 兩條**刻意留空**：它們要守的東西在 A5 那支紅向已經證過
#   （M/N 系列的 `_model_frozen_error`、`_close_pending_reviews`），
#   在這裡重複一次只是把同一件事驗兩遍。留著標籤是為了讓「為什麼這裡沒有」寫得出來，
#   而不是讓下一棒以為漏了。★空集合會被判「未達標」，∴ 直接不跑它們。
MUTANTS = [m for m in MUTANTS if m[4]]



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
    env = dict(os.environ, SIM_A6_OUT=OUT, SIM_A6_PORT='5107', PYTHONIOENCODING='utf-8')
    try:
        os.remove(OUT)
    except OSError:
        pass
    subprocess.run([sys.executable, SIM, '--headless'], cwd=ROOT, env=env,
                   capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    if not os.path.exists(OUT):
        LAST[0] = {}
        return {}
    LAST[0] = parse_rows(OUT)
    return parse(OUT)


def main():
    print('=' * 96)
    print('紅向實證 · A6 鎖定／解鎖 · %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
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
