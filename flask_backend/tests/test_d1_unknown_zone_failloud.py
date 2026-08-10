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

        # ★★R25（2026-08-10 Q1）：判準由 `n != want` 改成 `n < want`。
        #   本條要守的是「**一欄都不能少**」——D-1 那次改動不可以把真實分區順手變成
        #   None 或弄掉欄。`!=` 除了守住這件事，還額外釘死了「欄數**恰好**是幾」，
        #   而那是一份**手寫快照**：Q1 依標準格式（F-147）合法補欄之後，它在
        #   「補得完全正確」的情況下轉紅（裁斷機 10→12、主流 8→10 …）＝ 假紅。
        #   這正是本檔 :159 自己記過的腐爛形狀，只是上次腐的是 T-4、這次輪到 T-3。
        #   ★不是把斷言調鬆去遷就實作（D-32／R17）：`want` 仍是**下限**，少一欄照樣紅；
        #     「欄數恰好是多少」本來就不歸本檔管 —— 那是
        #     `test_q1_abatch_cols.py` 的①-a（逐欄逐序比對）與①-b（剩餘缺口釘死）在管，
        #     且那兩條是**從標準格式機械算出**的，不是手寫數字，不會再腐爛。
        bad_real = [(s, z, want, n) for s, z, want, n in got['real'] if n < want]
        ck('T-3 ★★真實分區照常回欄，一欄都不能少（下限判準；恰好幾欄歸 Q1 守衛管）',
           not bad_real, '欄數少於下限：%s' % bad_real)

        # ★★本輪（2026-08-05）把原本的 T-4 一條**拆成兩條更嚴的**。
        #   原判準是「`'同材共裁' in err`」——它在本機**一直是紅的**，而根因不是告警沒發出，
        #   是 `database.py` 用 `%r` 寫中文到 stderr：子進程以 cp950 編出、父進程照 R7 用
        #   utf-8 讀 → 糊成 `zone='�P���@��'`，**分區名整個讀不出來**。
        #   ∴ 告警「有發」但「指不出名」＝ fail-loud 的指名性質實際上是壞的（R7 的經典形狀：
        #   後果不是字醜，是擷取不到輸出），且在 129 繁中現場同樣成立 → **真缺陷，非測試環境問題**。
        #   修法：`database.py` 改用 `ascii()` 逸出（見該處註解），**任何語系逐位元不變**。
        #   ★這不是把斷言改成遷就實作（D-32／R17）——判準從「指名」變成
        #   「**指名 ＋ 整串純 ASCII**」，**多一條約束、少零條**，且新增的 T-4b
        #   正是原本沒守住的那個性質。舊寫法連「名字讀不出來」都判不出來。
        # ★★R25：先前這裡寫死 `ascii('同材共裁')` —— **手寫快照，而它當場就腐爛了**：
        #   D-3 把同材共裁建出來之後它不再是 GHOST，不會再出現在告警裡，
        #   於是這條斷言在「修復完全正常」的情況下轉紅（假紅）。
        #   改成**從 GHOST 清單機械取得**：清單怎麼變，探針就怎麼變，不會再腐爛。
        probe_zone = GHOST[0][1]
        esc = ascii(probe_zone)[1:-1]
        ck('T-4a ★未知分區有**指名**的 stderr 告警（逸出碼可逆回原名，fail-loud 不是靜默）',
           'UNKNOWN ZONE' in (err or '') and esc in (err or ''),
           'stderr 片段：%r' % (err or '')[:120])
        try:
            (err or '').encode('ascii')
            ascii_ok, why = True, ''
        except UnicodeEncodeError as e:
            ascii_ok, why = False, '非 ASCII 位元組在 offset %d' % e.start
        ck('T-4b ★★告警整串必須是純 ASCII（R7：cp950 下非 ASCII 會讓輸出擷取不到）',
           ascii_ok, why)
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
