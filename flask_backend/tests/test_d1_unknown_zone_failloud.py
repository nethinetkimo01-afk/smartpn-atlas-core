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

`--redproof`：先跑正向取觀測值，再把 `known_zone()` 改成永遠回 True（＝退回舊行為），
用紅向框架 RF.judge 判 T-1/T-2 的實際回傳是否改變且翻紅（程式判，不靠人判讀）；
還原後 sha256 逐位元複驗。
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

# 中樞規格表列了、但系統沒有的分區（本輪實得）
# ★★F-131（Jim 2026-08-06）：`('cutting','同材共裁')` **加回本清單** ——
#   D-3 曾把它建成 type G／14 欄，那是中樞誤判（它是**外移單位**、歸編制表勾選表，
#   不是 IE 表 cutting 的分區），**D-3 已整項回退**，`test_d3_gongcai_zone.py` 隨之移除。
#   ★這是「依裁定更新期望值」不是放寬判準（D-32／R17）：
#     判準仍是「系統沒有的分區必須回 None」，一字未改；變的是**哪些分區屬於「系統沒有」**。
#   ★**這一條就是 D-3 的回退守衛**：哪天有人把同材共裁再加回 `CUTTING_ZONES_SPEC`，
#     `known_zone()` 會變 True、`get_zone_cols()` 不再回 None → **本條當場轉紅**。
#   ★真庫實據：`zone='同材共裁'` ＝ **0 列**（全表 20434 列）→ 移除不丟資料。
# ★注意「折邊」是**繁體**，與真庫針車段實得的簡體「折边」（121 列）**是不同字串**。
#   本清單要的就是繁體那個（系統沒有的那個寫法）；簡體折边真庫有資料，不在 GHOST。
GHOST = [('stf', '贴大底'), ('stitching', '折邊'), ('cutting', '同材共裁')]
# 過去被當成「通用探針」的捏造名 —— 它們也必須是 None
FAKE = [('stitching', '針車A'), ('assembly', 'X'), ('stf', '成型A')]
# 真實存在的分區，欄數必須照舊
# ★★F-125 之一（中樞 2026-08-05，**更正 F-120**）：成型頁籤定版 ＝ `成型主區` / `成型UV`。
#   F-120 原裁「以 `成型` 為準、`成型主區` 作廢」，但真庫**兩個名稱都有資料**且
#   **多數派是 `成型主區`**（425 列/10 header vs 120 列/3 header）→ 中樞翻案。
#   ∴ 本清單改用定版名 `成型主區`。★**這不是把斷言改成遷就實作**：
#   本檔的探針跑在**沒有真庫**的子進程裡，走的是 ZONES_FALLBACK 那條路，
#   而退路清單依 F-125 之一 已定版為 `成型主區` —— 期望值跟著裁定走，欄數 8 一格未放寬。
#   `成型` 那 120 列改由 `known_zone()` 經真庫認得（見下方 T-4 的真庫斷言）。
# ★★F-125 之二：`('cutting','水蜘蛛',2)` **刻意留著** —— 水蜘蛛雖已移出 ZONES_FALLBACK
#   （它是列不是分區），但 `known_zone()` 對它仍短路回 True、仍須拿得到那兩欄。
#   這一條現在同時是 F-125 之二「移出清單 ≠ 拿不到欄位」的守衛。
REAL = [('cutting', '裁斷機', 10), ('cutting', '水蜘蛛', 2), ('cutting', '裁斷手工', 5),
        ('cutting', '移印', 5), ('stitching', '主流', 8), ('assembly', '成型主區', 8),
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


def evaluate(got, err, ckf):
    """跑 T-1~T-4b;回 [(fid, ok, got)],got = get_zone_cols() 的實際回傳 / stderr 實得(紅向框架觀測值)。"""
    rows = []

    def k(fid, n, ok, d, obs):
        ckf(n, ok, d)
        rows.append((fid, bool(ok), obs))

    k('P-0', 'P-0 探針跑得起來', got is not None, (err or '')[:160], got is not None)
    if got is None:
        return rows
    bad_ghost = [(s, z) for s, z, c in got['ghost'] if c is not None]
    k('T-1', 'T-1 ★★中樞規格表有、系統沒有的三個分區 → 一律回 None（不得回預設欄組）',
      not bad_ghost, '實得回了欄組的：%s' % bad_ghost, got['ghost'])
    bad_fake = [(s, z) for s, z, c in got['fake'] if c is not None]
    k('T-2', 'T-2 ★捏造的分區名（曾被當通用探針用）也一律回 None',
      not bad_fake, '實得回了欄組的：%s' % bad_fake, got['fake'])
    # ★★R25（2026-08-10 Q1）：判準由 `n != want` 改成 `n < want`(下限;恰好幾欄歸 test_q1_abatch_cols 管)。
    bad_real = [(s, z, want, n) for s, z, want, n in got['real'] if n < want]
    k('T-3', 'T-3 ★★真實分區照常回欄，一欄都不能少（下限判準；恰好幾欄歸 Q1 守衛管）',
      not bad_real, '欄數少於下限：%s' % bad_real, got['real'])
    # ★★R25：探針從 GHOST 清單機械取得(不寫死)。原因見舊版註解(cp950 讀不出分區名 → database.py 改用 ascii() 逸出)。
    probe_zone = GHOST[0][1]
    esc = ascii(probe_zone)[1:-1]
    k('T-4a', 'T-4a ★未知分區有**指名**的 stderr 告警（逸出碼可逆回原名，fail-loud 不是靜默）',
      'UNKNOWN ZONE' in (err or '') and esc in (err or ''), 'stderr 片段：%r' % (err or '')[:120], err)
    try:
        (err or '').encode('ascii')
        ascii_ok, why = True, ''
    except UnicodeEncodeError as e:
        ascii_ok, why = False, '非 ASCII 位元組在 offset %d' % e.start
    k('T-4b', 'T-4b ★★告警整串必須是純 ASCII（R7：cp950 下非 ASCII 會讓輸出擷取不到）', ascii_ok, why, err)
    return rows


def _ck_evidence(n, ok, d=''):
    print('  %s %s%s' % ('[綠]' if ok else '[紅](證據,不計總表)', n, ('  <- %s' % d) if d else ''))


def main():
    """紅向框架(工單 20261017 第十六項第 1 件):
    `--redproof` 不再「非 0 退出、靠人判讀」—— 先跑一輪沒破壞的正向取觀測值,
    破壞走 RF.replace_once(錨點恰好一處),再跑一輪,RF.judge 比對 T-1/T-2 的實際回傳;
    redproof 模式 exit 0 = 正向全綠 + 紅向有效 + 還原逐位元相同。"""
    redproof = '--redproof' in sys.argv[1:]
    print('=' * 92)
    print('D-1 未知分區 fail-loud%s' % ('（★紅向模式）' if redproof else ''))
    print('=' * 92)

    with open(DB_PY, 'rb') as f:
        orig = f.read()
    sha_before = sha256(DB_PY)
    verdict, RF = None, None
    try:
        got, err = probe()
        if redproof:
            print('── 正向（沒破壞）──')
        base_rows = evaluate(got, err, ck)
        if got is None:
            return 2
        if redproof:
            sys.path.insert(0, os.path.join(os.path.dirname(FB), 'tools'))
            import redframe as RF
            # ★實體抽掉修復：讓 known_zone 永遠回 True ＝ 退回「未知分區也回欄」的舊行為
            # ★工作區的檔可能是 CRLF —— marker 換行對齊目標檔（本檔第一版就因此注入點找不到）。
            t = orig.decode('utf-8')
            nl = '\r\n' if '\r\n' in t else '\n'
            marker = nl.join(["    z = (zone or '').strip()", '    if not z:',
                              '        return False'])
            red_rows, mech = [], None
            try:
                t2 = RF.replace_once(t, marker, '    return True    # REDPROOF' + nl + marker)
            except RF.RedInvalid as ex:
                mech = str(ex)
            if mech is None:
                with open(DB_PY, 'wb') as f:
                    f.write(t2.encode('utf-8'))
                print('── 紅向（known_zone 永遠回 True）──')
                got2, err2 = probe()
                red_rows = evaluate(got2, err2, _ck_evidence)
            verdict = RF.judge('known_zone 永遠回 True', ['T-1', 'T-2'], RF.observations(base_rows), red_rows, mech)
            print('  ' + verdict.line())
    finally:
        with open(DB_PY, 'wb') as f:
            f.write(orig)

    ck('T-5 還原後 database.py sha256 與動手前逐位元相同',
       sha256(DB_PY) == sha_before, '前 %s／後 %s' % (sha_before[:12], sha256(DB_PY)[:12]))
    if verdict is not None:
        ck('紅向框架判定:%s' % verdict.state, verdict.counted, verdict.why)

    g = sum(1 for _, o in R if o); b = len(R) - g
    print('\n' + '=' * 92)
    print('D-1 未知分區 fail-loud： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    if verdict is not None:
        print('紅向框架:' + RF.summary([verdict]))
        if os.environ.get('RF_REPORT'):
            import json
            json.dump({'reds': [{'name': verdict.name, 'target': verdict.target, 'state': verdict.state, 'why': verdict.why}]},
                      open(os.environ['RF_REPORT'], 'w', encoding='utf-8'), ensure_ascii=False)
    return 0 if b == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
