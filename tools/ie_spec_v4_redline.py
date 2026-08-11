# -*- coding: utf-8 -*-
"""`ie_spec_v4_verify` 的紅向 —— 證明「全綠」不是因為它抓不到。

★全綠沒有意義，除非先證明它會紅（F-093 四步鐵律的「看到」那一步）。
  本支不改任何原始碼，用 monkeypatch 在記憶體裡抽掉欄位，跑完自動還原。

三道紅向：
  ① 抽掉一個基本欄（stitching/折边 的 machine_type）→ 必紅
  ② 抽掉一整組 post 種子（裁斷機 A → B，磨皮那組消失）→ 必紅
  ③ 抽掉一整個分區（cutting/移印 回 None）→ 必紅
還原後必須回到 0 缺口。
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import database as db                                    # noqa: E402
import ie_spec_v4_verify as V                            # noqa: E402

sys.stdout.reconfigure(encoding='utf-8')
RESULTS = []


def gaps():
    return sum(len(r['missing']) for r in V.analyse())


def ck(name, ok, detail=''):
    RESULTS.append(ok)
    print('  [%s] %s  <- %s' % ('綠' if ok else '紅', name, detail))


base_gap = gaps()
ck('B-0 未動任何東西時真缺口 ＝ 0', base_gap == 0, '實得 %d 欄' % base_gap)

# ── 紅向①：抽掉一個基本欄 ──────────────────────────────────────────
orig_get = db.get_zone_cols


def _drop_one(seg, zone):
    cols = orig_get(seg, zone)
    if (seg, zone) == ('stitching', '折边') and cols:
        return [c for c in cols if c != 'machine_type']
    return cols


db.get_zone_cols = _drop_one
n = gaps()
ck('R-1 抽掉 stitching/折边 的 machine_type → 必紅', n == 1, '實得缺 %d 欄' % n)
db.get_zone_cols = orig_get
ck('R-1b 還原後回到 0', gaps() == 0, '實得缺 %d 欄' % gaps())

# ── 紅向②：抽掉一整組 post 種子（裁斷機 A → B，磨皮消失）──────────────
orig_type = db.zone_type_of


def _demote(seg, zone):
    if (seg, zone) == ('cutting', '裁斷機'):
        return 'B'                       # B ＝ POST_ALL[:5]，磨皮那組不見
    return orig_type(seg, zone)


db.zone_type_of = _demote
n = gaps()
ck('R-2 裁斷機 A→B（磨皮整組消失）→ 必紅', n == 3, '實得缺 %d 欄（應為 post_polish 的 std/ops/act 三欄）' % n)
db.zone_type_of = orig_type
ck('R-2b 還原後回到 0', gaps() == 0, '實得缺 %d 欄' % gaps())

# ── 紅向③：抽掉一整個分區 ─────────────────────────────────────────
def _kill_zone(seg, zone):
    if (seg, zone) == ('cutting', '移印'):
        return None
    return orig_get(seg, zone)


db.get_zone_cols = _kill_zone
n = gaps()
ck('R-3 cutting/移印 整區消失 → 必紅', n == 6, '實得缺 %d 欄（該區規格 6 欄）' % n)
db.get_zone_cols = orig_get
ck('R-3b 還原後回到 0', gaps() == 0, '實得缺 %d 欄' % gaps())

green = sum(1 for r in RESULTS if r)
red = len(RESULTS) - green
print('\n%s\nie_spec_v4_verify 紅向： %d 綠 / %d 紅\n%s' % ('=' * 72, green, red, '=' * 72))
sys.exit(0 if red == 0 else 1)
