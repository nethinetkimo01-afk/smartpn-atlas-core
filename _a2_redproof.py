# -*- coding: utf-8 -*-
"""_a2_redproof.py — A2 斷言的**紅向實證**：把 FOB 加回合併鍵，證明測試會紅。

**為什麼非做不可**（CLAUDE.md 坑#2）：`test_a2_merge_key_no_fob.py` 37 條全綠，
但「全綠」本身不構成證據——一條從未紅過的斷言，可能根本沒在測東西。
本檔做的是：**把改動反轉回去**（FOB 重新進鍵），如果測試還是綠，
那 35 條綠就什麼都沒證到。

## 兩種破壞 ＋ 一個對照組（A8-2 學到的方法：一種破壞證不出因果）

| 破壞 | 期望 |
|---|---|
| 無（對照組，正本）| **全綠** |
| 突變①：`gkey` 改回 `('M', model_id, FOB的(C,S,A))` / `('M?', …)` | **必須紅**，且紅在「產品 == 新鍵」「①②③」那幾條 |
| 突變②：把 `is_out` 從 `gkey` 拿掉（只留 Model）| **必須紅**，且紅在破壞B（外包）那條 |
| 突變③：`fob_csa` 拿群內其中一顆的值冒充整列 | **必須紅在 §2⑥**（混值列該給 None），且 **§2⑦ 仍綠** |
| 突變④：`fob_csa` 恆為 None | **必須紅在 §2⑦**（同值列該給值），且 **§2⑥ 仍綠** |
| 突變⑤：舊群鍵回退**整段抽掉** | **必須紅在 §4「舊值被沿用」**（＝改鍵後人填的值安靜消失）|
| 突變⑥：回退**不設防**（抓到就沿用）| **必須紅在 §4 紅向「對到多列時不猜」**（＝拿一個值去猜整列）|

★③④**必須成對**：只有 ⑥ 時「恆為 None」的爛實作也會綠；只有 ⑦ 時「永遠拿第一顆」
的爛實作也會綠。**一條斷言的正反兩面各要有一個突變打得中它**，否則那條是半條恆真
（＝ A8-2 那批的同一形狀）。

突變只寫**拋棄式副本**（temp 目錄裡的 `flask_backend` .py 複本），
正本 `flask_backend/database.py` 的 sha256 前後印出來對，**證明沒被動過**。

用法：python _a2_redproof.py <基材db>
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF            # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
SRC_FB = os.path.join(ROOT, 'flask_backend')
REAL_DB_PY = os.path.join(SRC_FB, 'database.py')
BASE = sys.argv[1]

# 正本的合併鍵那一段（一字對一字；對不上就是產品碼變了 → 本檔必須先更新，不能默默跳過）
ANCHOR = """        if mi is None:
            gkey, note = ('U', art), '未分類：此 ART 尚未指派 Model'
            gstr = 'U:%s' % art
        else:
            gkey, note = ('M', mi['model_id'], is_out), ''
            gstr = 'M:%s|out:%d' % (mi['model_key'], is_out)"""

MUT1 = """        sig = csa_idx.get(art)
        if mi is None:
            gkey, note = ('U', art), '未分類：此 ART 尚未指派 Model'
            gstr = 'U:%s' % art
        elif sig is None:
            gkey, note = ('M?', mi['model_id'], art), 'FOB 查不到'
            gstr = 'M?:%s|art:%s' % (mi['model_key'], art)
        else:
            gkey, note = ('M', mi['model_id'], sig), ''
            gstr = 'M:%s|csa:%s' % (mi['model_key'], '/'.join(str(v) for v in sig))"""

MUT2 = """        if mi is None:
            gkey, note = ('U', art), '未分類：此 ART 尚未指派 Model'
            gstr = 'U:%s' % art
        else:
            gkey, note = ('M', mi['model_id']), ''
            gstr = 'M:%s' % mi['model_key']"""

# ── `fob_csa` 這一維的錨點（端點顯示欄；A2 改成「全群一致才給值」）────────────
CSA_ANCHOR = """    for g in groups.values():
        s = g.pop('_csa_set')
        g['csa'] = s.pop() if len(s) == 1 else None"""

# 突變③：改回「拿群內其中一顆的值冒充整列」＝ A2 之前那個危險形狀的等價實作
CSA_MUT_FIRST = """    for g in groups.values():
        s = g.pop('_csa_set')
        g['csa'] = sorted(s, key=lambda x: (x is None, x))[0] if s else None"""

# 突變④：改成恆為 None ＝「永遠不給值」的爛實作
CSA_MUT_NONE = """    for g in groups.values():
        g.pop('_csa_set')
        g['csa'] = None"""

# ── §4「手填值零損失」那一維的錨點（A2 新增的舊群鍵回退；稽核輪 6 A3 判紅補上）──
#   群鍵格式從 `M:…|csa:…` 改成 `M:…|out:…` 後，舊格式落格的手填編制人數**用新鍵查不到**。
#   不管它 ＝ 安靜地把人填過的值弄丟（畫面看起來只是「還沒填」）。
LEG_ANCHOR = """            gk_legacy = gmanual_legacy.get((lean, g['model_key'])) if g['model_key'] else None
            legacy_group_stale = False
            if gm is None and gk_legacy:
                if len(gk_legacy) == 1 and model_rows.get((lean, g['model_key'])) == 1:
                    gm = gk_legacy[0]"""

# 突變⑤：**整個回退抽掉** ＝ 改鍵之後人填過的值就安靜消失（A2 若沒做這段就是這個樣子）
LEG_MUT_OFF = """            gk_legacy = None
            legacy_group_stale = False
            if False:
                if False:
                    gm = None"""

# 突變⑥：**回退不設防** ＝ 不檢查「舊值唯一 ∧ 新鍵下也只剩一列」，抓到就沿用（＝用猜的）
LEG_MUT_GREEDY = """            gk_legacy = gmanual_legacy.get((lean, g['model_key'])) if g['model_key'] else None
            legacy_group_stale = False
            if gm is None and gk_legacy:
                if True:
                    gm = gk_legacy[0]"""


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        h.update(f.read())
    return h.hexdigest()


def run(fb_dir, label):
    env = dict(os.environ)
    env['ATLAS_A2_BASE'] = BASE
    env['PYTHONIOENCODING'] = 'utf-8'
    if fb_dir:
        env['ATLAS_A2_FB'] = fb_dir
    else:
        env.pop('ATLAS_A2_FB', None)
    p = subprocess.run([sys.executable, os.path.join(ROOT, 'test_a2_merge_key_no_fob.py')],
                       cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace')   # ★不可用 text=True（cp950 會擷取不到）
    out = p.stdout or ''
    reds = [l.strip()[6:] for l in out.splitlines() if l.strip().startswith('[RED]')
            and '/' not in l.split(']')[0]]
    tail = [l for l in out.splitlines() if ' 綠 / ' in l]
    print('  %-28s rc=%d  %s' % (label, p.returncode, tail[-1].strip() if tail else '(無計分行)'))
    return p.returncode, sorted(set(reds)), out


def mutant(name, old, new):
    d = os.path.join(tempfile.gettempdir(), 'a2_mut_%s_%d' % (name, os.getpid()))
    fb = os.path.join(d, 'flask_backend')
    os.makedirs(fb, exist_ok=True)
    for f in os.listdir(SRC_FB):
        if f.endswith('.py'):
            shutil.copyfile(os.path.join(SRC_FB, f), os.path.join(fb, f))
    tgt = os.path.join(fb, 'database.py')
    with io.open(tgt, encoding='utf-8') as f:
        src = f.read()
    try:
        out = RF.replace_once(src, old, new)      # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        return None, d, str(ex)
    with io.open(tgt, 'w', encoding='utf-8') as f:
        f.write(out)
    return fb, d, None


def rows_by_keys(out, keys):
    """紅向框架行為層:把子測試輸出依被測斷言關鍵字切成 [(key, ok, 該斷言的輸出行)]。
    got = 被測斷言印出的實際行(含產品回傳的實得值),不是本檔算的常數。"""
    lines = [l.strip() for l in (out or '').splitlines()
             if l.strip().startswith('[OK]') or l.strip().startswith('[RED]')]
    lines = [l for l in lines if '/' not in l.split(']')[0]]
    res = []
    for k in keys:
        hit = [l for l in lines if k in l]
        if hit:
            res.append((k, all(l.startswith('[OK]') for l in hit), hit))
    return res


def main():
    before = sha(REAL_DB_PY)
    print('=' * 78)
    print('A2 紅向實證 — 四種突變打四個維度，證明 37 條綠不是恆真')
    print('=' * 78)
    print('正本 flask_backend/database.py sha256（突變前）= %s' % before)
    print('')

    rc0, reds0, out0 = run(None, '對照組（正本，未突變）')
    MUTS = [('fob', ANCHOR, MUT1, '突變①：FOB 重新進鍵', ['產品分列 == ', '!= 舊鍵', '§2①', '§2②', '§2③', '破壞C']),
            ('noout', ANCHOR, MUT2, '突變②：外包從鍵拿掉', ['破壞B']),
            ('csafirst', CSA_ANCHOR, CSA_MUT_FIRST, '突變③：fob_csa 拿第一顆冒充', ['§2⑥']),
            ('csanone', CSA_ANCHOR, CSA_MUT_NONE, '突變④：fob_csa 恆為 None', ['§2⑦']),
            ('legoff', LEG_ANCHOR, LEG_MUT_OFF, '突變⑤：舊群鍵回退整段抽掉', ['沿用']),
            ('leggreedy', LEG_ANCHOR, LEG_MUT_GREEDY, '突變⑥：回退不設防（抓到就沿用）', ['不猜'])]
    ALLKEYS = sorted({k for m in MUTS for k in m[4]})
    base_obs = RF.observations(rows_by_keys(out0, ALLKEYS))
    VERDICTS, RR, DIRS = [], [], []
    for key, old, new, label, targets in MUTS:
        fb, d, mech = mutant(key, old, new)
        DIRS.append(d)
        if mech:
            rc, reds, outm = -1, [], ''
            print('  %-28s ★機制層無效:%s' % (label, mech))
        else:
            rc, reds, outm = run(fb, label)
        RR.append((rc, reds))
        VERDICTS.append(RF.judge(label, targets, base_obs, rows_by_keys(outm, targets), mech))
    (rc1, reds1), (rc2, reds2), (rc3, reds3), (rc4, reds4), (rc5, reds5), (rc6, reds6) = RR
    d1, d2, d3, d4, d5, d6 = DIRS

    after = sha(REAL_DB_PY)
    print('')
    print('正本 sha256（突變後）= %s' % after)
    print('')

    checks = [
        ('對照組（正本）全綠——不成立的話下面兩個突變證不出因果', rc0 == 0 and not reds0),
        ('突變①（FOB 重新進鍵）**紅了**', rc1 != 0 and bool(reds1)),
        ('突變①紅在「產品 == 新鍵」這條（＝該條真的在守合併鍵）',
         any('產品分列 == ' in r for r in reds1)),
        ('突變①紅在「產品 != 舊鍵」這條（＝有人把 FOB 加回去會被抓到）',
         any('!= 舊鍵' in r for r in reds1)),
        ('突變①紅在「FOB 值不同仍同列」①／「FOB 查不到仍同列」②',
         any('§2①' in r for r in reds1) and any('§2②' in r for r in reds1)),
        ('突變①紅在「無 M? 殘留」③', any('§2③' in r for r in reds1)),
        ('突變①紅在破壞C／C2（改/刪 FOB 後仍同列）',
         any('破壞C' in r for r in reds1)),
        ('突變②（外包從鍵拿掉）**紅了**', rc2 != 0 and bool(reds2)),
        ('突變②紅在破壞B（翻外包旗標該分開）——證明「是否外包」那條不是恆真',
         any('破壞B' in r for r in reds2)),
        ('突變②**沒有**紅在 ①②③（那幾條只守 FOB，不該被外包突變牽連）',
         not any(('§2①' in r or '§2②' in r or '§2③' in r) for r in reds2)),
        # ── ③④ 成對打 `fob_csa` 的正反兩面 ──────────────────────────────────
        ('突變③（拿第一顆冒充整列）**紅了**', rc3 != 0 and bool(reds3)),
        ('突變③紅在 §2⑥（混值列該給 None）——證明 ⑥ 不是「恆為 None 也會綠」的半條',
         any('§2⑥' in r for r in reds3)),
        ('突變③**沒有**紅在 §2⑦（同值群拿第一顆＝拿到正確值，本來就該綠）',
         not any('§2⑦' in r for r in reds3)),
        ('突變④（恆為 None）**紅了**', rc4 != 0 and bool(reds4)),
        ('突變④紅在 §2⑦（同值列該回 [5.0,6.0,7.0]）——證明 ⑦ 真的在守「給得出值」',
         any('§2⑦' in r for r in reds4)),
        ('突變④**沒有**紅在 §2⑥（恆為 None 時混值列剛好也是 None，該綠）',
         not any('§2⑥' in r for r in reds4)),
        ('★③④ 紅的位置**互斥**（一個打 ⑥、一個打 ⑦）＝ 兩條各自獨立成立',
         any('§2⑥' in r for r in reds3) and any('§2⑦' in r for r in reds4)
         and not any('§2⑦' in r for r in reds3) and not any('§2⑥' in r for r in reds4)),
        # ── ⑤⑥ 成對打 §4「手填值零損失」的正反兩面（稽核輪 6 A3 判紅補上）──────
        ('突變⑤（回退整段抽掉）**紅了**', rc5 != 0 and bool(reds5)),
        ('突變⑤紅在 §4「舊群鍵格式的手填值被沿用」——證明那條真的在守「值沒被弄丟」',
         any('§4' in r and '沿用' in r for r in reds5)),
        ('突變⑥（回退不設防）**紅了**', rc6 != 0 and bool(reds6)),
        ('突變⑥紅在 §4 紅向「對到多列時不猜、不沿用」——證明那條不是「反正永遠拿不到」的恆真',
         any('§4' in r and '不猜' in r for r in reds6)),
        ('★⑤⑥ 紅的位置**互斥**：⑤ 打「該沿用時沿用得到」、⑥ 打「不該沿用時不亂沿用」',
         any('§4' in r and '沿用' in r and '不猜' not in r for r in reds5)
         and any('§4' in r and '不猜' in r for r in reds6)
         and not any('§4' in r and '不猜' in r for r in reds5)),
        ('★正本 database.py sha256 前後相同（突變只寫拋棄式副本）', before == after),
    ]
    print('判讀：')
    for name, ok in checks:
        print('  %s %s' % ('[OK]' if ok else '[RED]', name))
    print('')
    print('突變① 紅了 %d 條：' % len(reds1))
    for r in reds1:
        print('    - %s' % r[:110])
    print('突變② 紅了 %d 條：' % len(reds2))
    for r in reds2:
        print('    - %s' % r[:110])
    print('突變③ 紅了 %d 條：' % len(reds3))
    for r in reds3:
        print('    - %s' % r[:110])
    print('突變④ 紅了 %d 條：' % len(reds4))
    for r in reds4:
        print('    - %s' % r[:110])
    print('突變⑤ 紅了 %d 條：' % len(reds5))
    for r in reds5:
        print('    - %s' % r[:110])
    print('突變⑥ 紅了 %d 條：' % len(reds6))
    for r in reds6:
        print('    - %s' % r[:110])

    for d in (d1, d2, d3, d4, d5, d6):
        shutil.rmtree(d, ignore_errors=True)
    bad = [n for n, ok in checks if not ok]
    print('')
    print('=' * 78)
    print('%d 綠 / %d 紅' % (len(checks) - len(bad), len(bad)))
    print('=' * 78)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (not bad and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
