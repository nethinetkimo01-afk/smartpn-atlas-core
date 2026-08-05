# -*- coding: utf-8 -*-
r"""D-1 守衛：`get_zone_cols()` 對**未知分區** fail-loud（中樞 2026-08-05 差異表裁定）。

## 修之前的形狀（實證，非推論）

    get_zone_cols('cutting','同材共裁') → ['mat_cat','part_name','interlock_cut',…] 十欄
    get_zone_cols('stf','贴大底')       → 泛用八欄
    get_zone_cols('stitching','折邊')   → 泛用八欄

這三個分區**在系統裡根本不存在**（真庫 0 列、`CUTTING_ZONE_TYPE`／`ZONES_FALLBACK` 都沒有），
卻都回得出一整組欄。

★**為什麼這比缺口本身更危險**：任何盤點只要照呼叫結果填表，
「系統缺這個分區」就會長得像「系統有這個分區」——**差異表會漏掉真缺口**。
本輪產 `IE_SYS_ASIS.csv` 時就是先擋掉這個假象，才數得出 MISSING 3 個。

## 判準

  · 未知分區 → **回 None**（`None` 是本函式既有的「這裡沒有欄」訊號，`_summary` 一直如此）
  · 真實分區 → 照常回欄，**一欄都不能少**（不是把全部改成 None 就叫修好）
  · 未知分區 → stderr 要有**指名**的告警（fail-loud，不是靜默）

## 紅向

`--redproof`：把 `known_zone()` 改成永遠回 True（＝退回舊行為）→ T-1 必紅；
還原後 sha256 逐位元複驗，並重跑確認回綠。
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
FB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PY = os.path.join(FB, 'database.py')
R = []

# 中樞規格表列了、但系統沒有的三個（本輪實得）
GHOST = [('cutting', '同材共裁'), ('stf', '贴大底'), ('stitching', '折邊')]
# 過去被當成「通用探針」的捏造名 —— 它們也必須是 None
FAKE = [('stitching', '針車A'), ('assembly', 'X'), ('stf', '成型A')]
# 真實存在的分區，欄數必須照舊
# ★F-120（Jim 2026-08-05）：成型頁籤只有 `成型` / `成型UV`，
#   「成型主區」與 `成型` 是同一分區、名稱未標準化，前者**作廢**。
#   ∴ 本清單改用定版名稱 `成型`（本檔的探針跑在**沒有真庫**的子進程裡，
#   走的是 ZONES_FALLBACK 那條路，用作廢名會判 None）。
REAL = [('cutting', '裁斷機', 10), ('cutting', '水蜘蛛', 2), ('cutting', '裁斷手工', 5),
        ('cutting', '移印', 5), ('stitching', '主流', 8), ('assembly', '成型', 8),
        ('stf', '貼底', 8)]


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def probe():
    """在**子進程**裡跑，才拿得到乾淨的 import（本檔會改被測物再還原）。"""
    code = (
        'import sys, os, json\n'
        'sys.path.insert(0, %r)\n'
        'os.environ.setdefault("SKIP_SCHEMA_GUARD", "1")\n'
        'import database as db\n'
        'out = {"ghost": [], "fake": [], "real": []}\n'
        'for s, z in %r:\n'
        '    out["ghost"].append([s, z, db.get_zone_cols(s, z)])\n'
        'for s, z in %r:\n'
        '    out["fake"].append([s, z, db.get_zone_cols(s, z)])\n'
        'for s, z, n in %r:\n'
        '    c = db.get_zone_cols(s, z)\n'
        '    out["real"].append([s, z, n, (len(c) if c else None)])\n'
        'sys.stdout.write("@@" + json.dumps(out) + "@@")\n'
    ) % (FB, GHOST, FAKE, REAL)
    p = subprocess.run([sys.executable, '-c', code], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, encoding='utf-8', errors='replace')
    import json
    body = p.stdout.split('@@')
    return (json.loads(body[1]) if len(body) > 2 else None), p.stderr


def main():
    redproof = '--redproof' in sys.argv[1:]
    print('=' * 92)
    print('D-1 未知分區 fail-loud%s' % ('（★紅向模式）' if redproof else ''))
    print('=' * 92)

    with open(DB_PY, 'rb') as f:
        orig = f.read()
    sha_before = sha256(DB_PY)
    try:
        if redproof:
            # ★實體抽掉修復：讓 known_zone 永遠回 True ＝ 退回「未知分區也回欄」的舊行為
            t = orig.decode('utf-8')
            # ★工作區的檔是 CRLF（core.autocrlf=true）—— marker 用 \n 會對不上。
            #   本輪第一版就是這樣失敗的：注入點找不到 → **紅向根本沒跑**，
            #   而它看起來只是「assert 失敗」。若當時沒追下去，就會留下一支
            #   從未真正紅過的紅向（R6：斷言若從未紅過，它可能根本沒在測東西）。
            nl = '\r\n' if '\r\n' in t else '\n'
            marker = nl.join(["    z = (zone or '').strip()", '    if not z:',
                              '        return False'])
            assert marker in t, '找不到 known_zone 的注入點'
            t = t.replace(marker, '    return True    # REDPROOF' + nl + marker, 1)
            with open(DB_PY, 'wb') as f:
                f.write(t.encode('utf-8'))

        got, err = probe()
        ck('P-0 探針跑得起來', got is not None, (err or '')[:160])
        if got is None:
            return 2

        bad_ghost = [(s, z) for s, z, c in got['ghost'] if c is not None]
        ck('T-1 ★★中樞規格表有、系統沒有的三個分區 → 一律回 None（不得回預設欄組）',
           not bad_ghost, '實得回了欄組的：%s' % bad_ghost)

        bad_fake = [(s, z) for s, z, c in got['fake'] if c is not None]
        ck('T-2 ★捏造的分區名（曾被當通用探針用）也一律回 None',
           not bad_fake, '實得回了欄組的：%s' % bad_fake)

        bad_real = [(s, z, want, n) for s, z, want, n in got['real'] if n != want]
        ck('T-3 ★★真實分區照常回欄，一欄都不能少（不是全改 None 就叫修好）',
           not bad_real, '欄數不符：%s' % bad_real)

        ck('T-4 ★未知分區有**指名**的 stderr 告警（fail-loud，不是靜默）',
           'UNKNOWN ZONE' in (err or '') and '同材共裁' in (err or ''),
           'stderr 片段：%r' % (err or '')[:120])
    finally:
        with open(DB_PY, 'wb') as f:
            f.write(orig)

    ck('T-5 還原後 database.py sha256 與動手前逐位元相同',
       sha256(DB_PY) == sha_before, '前 %s／後 %s' % (sha_before[:12], sha256(DB_PY)[:12]))

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 92)
    print('D-1 未知分區 fail-loud： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    if redproof:
        print('★紅向模式：T-1／T-2 **應該要紅**（已退回舊行為）。全綠反而是這支測試沒在測東西。')
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
