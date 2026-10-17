# -*- coding: utf-8 -*-
r"""★C-609 紅向:★弄壞 → ★必翻紅 → ★還原(sha256 逐位元相同)。

★被測的那一件事(★逐字):★舊六欄那條路送出的 `<key>_act`,★存得進【每版表】並讀得回來。
★做法:★不起 server、★不開瀏覽器 —— ★直接打資料層那兩支
   (`save_model_ie_rows` → `get_model_ie_sheet`),★因為缺陷就住在這一層。
   ★真畫面那一面由 `s3_verify.py` 負責(★兩者分工,不互相取代)。
★紅向的動作:★把入口歸一那一段拿掉 → ★同一個判準必須翻紅 → ★放回去 → ★sha256 相同。
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
DBF = os.path.join(tempfile.gettempdir(), 'k14_red.db')
TARGET = os.path.join(FB, 'database.py')
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)

# ★要被拿掉的那一段(★就是 C-609 的入口歸一)
MARK = "    for _k in list(extra):\n        if not (_k.startswith('post_') and _k.endswith('_act')):"

PROBE = r'''
import os, sqlite3, sys
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('k14', 'K14', 'data_entry', 'x')
_m = db.create_model('K14M', 'K14M', 'k14')
mid = _m['model_id'] if isinstance(_m, dict) else _m
print('MODEL', mid, _m if isinstance(_m, dict) else '')
# ★C-1390/C-1382 之後:單格寫入只收「這個 Model 在這個分區有的 post 組」的值,且不再預種六組。
#   ⇒ 佈景先建一組帶 legacy_key='post_marking' 的「印线/画线」(與導入路徑 _import_post_groups 同一句 INSERT 形狀),
#   被測的仍是 C-609 入口歸一(`_act` → `_actual`),不是建組。
_c = sqlite3.connect(%(db)r)
_c.execute("INSERT INTO model_post_op(model_id,segment,zone,seq,name_zh,name_vi,legacy_key,active,created_by) "
           "VALUES(?,?,?,?,?,NULL,?,1,'import')", (mid, 'cutting', '裁斷機', 1, '印线/画线', 'post_marking'))
_c.commit(); _c.close()
r = db.save_model_ie_rows(mid, 120, 'cutting',
      [{'zone': '裁斷機', 'seq': 1, 'part_name': 'P', 'mat_cat': 'PU',
        'layers_per_cut': 4, 'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 2,
        'allowance_pct': 12, 'post_marking_std': 12, 'post_marking_act': 7}], user='k14')
print('SAVE', r.get('ok'), r.get('error'))
sh = db.get_model_ie_sheet(mid, 120, 'cutting')
got = None
# ★區名在【zone 物件】上，不在 row 上 —— ★第一版探針就錯在這裡，
#   ★三個狀態全部報 RED（含【真畫面已經綠】那一個）⇒ D6：★先修工具。
for z in (sh.get('zones') or []):
    if z.get('zone') != '裁斷機':
        continue
    for row in (z.get('rows') or []):
        if row.get('seq') == 1:
            got = row.get('post_marking_act')
print('READBACK post_marking_act =', repr(got))
print('VERDICT', 'GREEN' if (got is not None and float(got) == 7.0) else 'RED')
''' % {'fb': FB, 'db': DBF}


def run(tag):
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DBF + s)
        except OSError:
            pass
    r = subprocess.run([sys.executable, '-c', PROBE], cwd=FB, capture_output=True,  # 子行程輸出一律 utf-8(cp950 坑)
                       env=dict(os.environ, PYTHONIOENCODING='utf-8'),
                       encoding='utf-8', errors='replace', timeout=900)
    out = (r.stdout or '') + (r.stderr or '')
    v = 'RED'
    rb = None
    for line in out.splitlines():
        if line.startswith('VERDICT'):
            v = line.split()[1]
        if line.startswith('READBACK'):
            rb = line                      # 觀測值:資料層 get_model_ie_sheet 讀回的 post_marking_act
    print('── %s ──' % tag)
    for line in out.splitlines():
        if line.startswith(('SAVE', 'READBACK', 'VERDICT')):
            print('   ' + line)
    if v == 'RED' and 'READBACK' not in out:
        print(out[-1500:])
    rows = [('READBACK', v == 'GREEN', rb)] if rb is not None else []
    return v, rows


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


def main():
    before = sha(TARGET)
    print('★database.py sha256(改前) = %s' % before)
    g1, rows1 = run('① 有修法 → 應為 GREEN')

    src = io.open(TARGET, encoding='utf-8').read()
    try:
        # ★弄壞:把入口歸一的迴圈條件反過來 ⇒ ★一次也不會命中(機制層:錨點恰好一處、換了要變)
        broken = RF.replace_once(src, MARK, RF.replace_once(MARK, "_k.endswith('_act')", "False"))
    except RF.RedInvalid as ex:
        print('★★找不到要弄壞的那一段 —— ★紅向不成立(★工具先驗不過)')
        v = RF.judge('C-609 入口歸一失效', 'READBACK', RF.observations(rows1), [], str(ex))
        print(v.line())
        print('紅向框架:' + RF.summary([v]))
        return 2
    shutil.copy2(TARGET, TARGET + '.k14bak')
    io.open(TARGET, 'w', encoding='utf-8', newline='').write(broken)
    try:
        g2, rows2 = run('② ★弄壞(入口歸一失效) → ★應為 RED')
    finally:
        shutil.copy2(TARGET + '.k14bak', TARGET)
        os.remove(TARGET + '.k14bak')
    after = sha(TARGET)
    g3, _ = run('③ 還原後 → 應為 GREEN')
    print()
    print('=' * 78)
    print('★① 有修法        = %s(應 GREEN)' % g1)
    print('★② 弄壞          = %s(★應 RED —— ★不翻紅代表這條判準什麼都沒量)' % g2)
    print('★③ 還原          = %s(應 GREEN)' % g3)
    print('★④ 還原後 sha256 逐位元相同 = %s' % (before == after))
    print('   改前 %s' % before)
    print('   還原 %s' % after)
    v = RF.judge('C-609 入口歸一失效', 'READBACK', RF.observations(rows1), rows2)
    print(v.line())
    print('紅向框架:' + RF.summary([v]))
    ok = (g1 == 'GREEN' and v.counted and g3 == 'GREEN' and before == after)
    print('★★紅向成立 = %s' % ok)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
