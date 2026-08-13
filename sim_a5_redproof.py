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

MUTANTS = [
    # 待審版凍結整條拿掉 → 畫面與 API 兩層都必須紅
    ('N1 凍結無效力', DBP,
     "        return _model_locked_error(model_id, conn) or _model_pending_error(model_id, conn)",
     "        return _model_locked_error(model_id, conn)  # REDPROOF N1",
     {'A5-5 待審凍結API', 'A5-6 值沒被改'}),
    # 前端凍結旗標拿掉 → 畫面那一層必須紅（後端仍擋，∴ 這條專測「畫面說可以」）
    ('N2 畫面不凍結', HTM,
     "  PENDING = (REVIEW.status==='pending');",
     "  PENDING = false;  // REDPROOF N2",
     {'A5-4 待審凍結畫面'}),
    # 兩鈕不互換（送審鈕在 pending 時照樣出現）
    ('N3 兩鈕不互換', HTM,
     "  if(sb) sb.style.display = (canReview && !PENDING && !LOCKED)? '' : 'none';",
     "  if(sb) sb.style.display = canReview? '' : 'none';  // REDPROOF N3",
     {'A5-3 待審兩鈕'}),
    # 送審閘放寬成 editplus（含 manager）→ 04 部閘 3 那條必須紅
    ('N4 送審放行manager', APP,
     "def api_model_review_submit(model_id):\n    \"\"\"把 **Model** 送審（F-029）。同上：原本綁 hids[0]，新 Model 一律送不出去。\"\"\"\n"
     "    err = _require_editor()",
     "def api_model_review_submit(model_id):\n    \"\"\"REDPROOF N4\"\"\"\n"
     "    err = _require_editplus()",
     {'A5-11 閘3 送審'}),
    # 撤回閘放寬 → 撤回那條必須紅（證明兩支閘各自都有人守）
    ('N5 撤回放行manager', APP,
     "    err = _require_editor()\n    if err: return err\n    u = _auth_user() or {}\n"
     "    return jsonify(db.withdraw_model_review(model_id, u.get('username', '')))",
     "    err = _require_editplus()\n    if err: return err\n    u = _auth_user() or {}\n"
     "    return jsonify(db.withdraw_model_review(model_id, u.get('username', '')))",
     {'A5-12 閘3 撤回'}),
    # 唯讀還原那一行拿掉 → 撤回後存不了（本輪抓到的真缺陷，要有斷言守著）
    ('N6 撤回後存不了', HTM,
     "  if(!READONLY && !LOCKED && !PENDING){ if(b) b.style.display=''; return; }",
     "  if(!READONLY && !LOCKED && !PENDING){ return; }  // REDPROOF N6",
     {'A5-10 撤回後可改'}),
    # 送審前不先存 → 主管審的與員工看的不是同一張表（A5-10 的前置值會對不上）
    ('N7 必填不指名', DBP,
     "                    'error': '這些格子還沒填，先填完再送審：%s%s。' % (head, more),",
     "                    'error': '有欄位未填。',  # REDPROOF N7",
     {'A5-13 必填指名'}),
]


def parse(path):
    got = {}
    for ln in io.open(path, encoding='utf-8').read().splitlines():
        if ln.startswith('| ') and ln.count('|') >= 6 and '**' in ln:
            c = [x.strip() for x in ln.strip('|').split('|')]
            got[c[0]] = c[1].strip('*')
    return got


def run_sim(tag):
    env = dict(os.environ, SIM_A5_OUT=OUT, SIM_A5_PORT='5105', PYTHONIOENCODING='utf-8')
    # ★★先刪報表再跑：不刪的話,劇情中途炸掉時檔案會**停在上一輪的內容**,
    #   而紅向是拿報表比對的 ⇒ 它會安靜地比到別人的結果（本輪踩過,N2/N6 各誤判一次）。
    try:
        os.remove(OUT)
    except OSError:
        pass
    subprocess.run([sys.executable, SIM, '--headless'], cwd=ROOT, env=env,
                   capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    if not os.path.exists(OUT):
        return {}          # 連報表都沒寫出來 ＝ 全部沒跑到（一律當翻紅）
    return parse(OUT)


def main():
    print('=' * 96)
    print('紅向實證 · A5 送審／撤回 · %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=' * 96)
    base = run_sim('BASE')
    green = {k for k, v in base.items() if v == '過'}
    bad = [k for k, v in base.items() if v != '過']
    print('基準：過 %d 項' % len(green))
    if bad:
        print('★基準不是全綠（%r）—— 先修正向。' % bad)
        return 2
    fails = 0
    for tag, path, old, new, want in MUTANTS:
        src = io.open(path, encoding='utf-8').read()
        if src.count(old) != 1:
            print('  [壞] %-18s 突變錨點不唯一（命中 %d 次）' % (tag, src.count(old)))
            fails += 1
            continue
        io.open(path, 'w', encoding='utf-8').write(src.replace(old, new))
        try:
            got = run_sim(tag)
            flipped = {k for k in green if got.get(k) != '過'}
            ok = want <= flipped and flipped != green
            print('  [%s] %-18s 翻紅=%s　要求⊆=%s'
                  % ('紅' if ok else '假綠', tag, sorted(flipped), sorted(want)))
            if not ok:
                fails += 1
        finally:
            io.open(path, 'w', encoding='utf-8').write(src)
    print('\n突變 %d 個，未達標 %d 個' % (len(MUTANTS), fails))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
