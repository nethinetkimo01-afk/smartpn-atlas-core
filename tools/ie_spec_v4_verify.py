# -*- coding: utf-8 -*-
"""IE 規格書 v4 的逐欄驗證器 —— 規格 CSV vs 系統實際欄組。

★本支的用途：規格書裡**每一個數字都由這支算出來**，不寫死（F-158：
  紅向不准寫死欄數；寫進說明文字同理，而且說明文字過期時沒有任何測試會發現）。

★為什麼要比「get_zone_cols ＋ post 種子」而不是比 `IE_系統欄位清單.csv`：
  後者是**真庫枚舉**產的 —— 真庫 0 列的分區根本不會被枚舉出來，
  於是「系統有這一欄、只是還沒有資料」會被讀成「系統沒有這一欄」。
  2026-08-10 的 `IE_缺口清單_動工前必補.md` 就是踩到這一點才得出「缺 54 欄」。
  這與 F-116（未知分區不得靜默回預設欄組）是同一個病的兩面：
  F-116 擋的是「缺口看起來像已存在」，本支擋的是「已存在看起來像缺口」。

用法：
    python tools/ie_spec_v4_verify.py                # 逐分區表 ＋ 缺口清單
    python tools/ie_spec_v4_verify.py --json         # 給測試吃的結構化輸出
"""
import csv
import io
import json
import os
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'flask_backend'))
import database as db                                    # noqa: E402

SPEC_CSV = os.path.join(ROOT, '00_HANDOFF', 'IE_規格書_v3_標準格式為準.csv')

# ★規格與系統的**欄名對照**（同一欄、兩套命名，不是兩個欄）。
#   規格沿用中樞語彙 `_theory`／`_actual`；系統實作用 `_ops`／`_act`。
#   出處：F-021（每組帶 `_std` + `_ops`）／F-127 裁定 2（`ie_process` 只有 `_std` 沒有 `_act`，
#   `_act` 在 model 層，見 F-117「post 實際人數只存在 model 層」）。
POST_ALIAS = {'_theory': '_ops', '_actual': '_act'}

# ★`seq` 不落地：即時算的列序，不在任何一層的欄組裡。
#   出處：`IE_缺口清單_動工前必補.md`「不是缺口的」表 ——「即時算、不落地，
#   本來就不該在真庫」；PR-116「`seq` ＝ 列序，不是共裁組編號」。
NOT_PERSISTED = {'seq'}


def spec_rows():
    with io.open(SPEC_CSV, encoding='utf-8-sig') as fh:
        return list(csv.DictReader(fh))


def system_cols(seg, zone):
    """系統該分區實際提供的欄：基本欄組 ＋ 該 zone type 的 post 種子。

    ★post 那一段是**種子不是上限**（F-127 裁定 3：`post_fields_of` 的 A/B/D 分支
      角色改為「預設種子」）。真正的清單走 `model_post_op` 長表，逐 Model 可以更多組
      （PR-125 實得 7 組）。∴ 這裡算的是「不做任何 migrate 時的下限」。
    """
    base = list(db.get_zone_cols(seg, zone) or [])
    posts = []
    if seg == 'cutting':
        ztype = db.zone_type_of(seg, zone)
        for key in (db.post_fields_of(ztype) or []):
            posts += [key + '_std', key + '_ops', key + '_act']
    return base, posts


def normalise(name):
    """把規格欄名換成系統欄名（只換 post 那兩個字尾，其餘原樣）。"""
    for spec_suffix, sys_suffix in POST_ALIAS.items():
        if name.endswith(spec_suffix):
            return name[:-len(spec_suffix)] + sys_suffix
    return name


def analyse():
    spec = OrderedDict()
    for row in spec_rows():
        spec.setdefault((row['分頁'], row['分區']), []).append(row['欄位名(系統)'])

    out = []
    for (seg, zone), cols in spec.items():
        base, posts = system_cols(seg, zone)
        have = set(base) | set(posts)
        want_raw = set(cols)
        want = {normalise(c) for c in want_raw} - NOT_PERSISTED
        out.append({
            'segment': seg,
            'zone': zone,
            'spec_cols': len(cols),
            'base_cols': len(base),
            'post_cols': len(posts),
            'not_persisted': sorted(want_raw & NOT_PERSISTED),
            'missing': sorted(want - have),
            'extra': sorted(have - want),
        })
    return out


def main():
    res = analyse()
    if '--json' in sys.argv:
        json.dump(res, sys.stdout, ensure_ascii=False, indent=2)
        return 0

    sys.stdout.reconfigure(encoding='utf-8')
    print('規格來源 : %s  %d bytes' % (os.path.basename(SPEC_CSV), os.path.getsize(SPEC_CSV)))
    print('規格欄數 : %d 欄 ／ %d 個 (分頁,分區) 對' % (sum(r['spec_cols'] for r in res), len(res)))
    print()
    print('%-10s %-9s %6s %6s %6s %6s  %s'
          % ('分頁', '分區', '規格', '基本', 'post', '不落地', '判定'))
    print('-' * 88)
    for r in res:
        verdict = '✅ 齊' if not r['missing'] else '❌ 缺 %d' % len(r['missing'])
        print('%-10s %-9s %6d %6d %6d %6d  %s'
              % (r['segment'], r['zone'], r['spec_cols'], r['base_cols'],
                 r['post_cols'], len(r['not_persisted']), verdict))
    print('-' * 88)

    missing = [(r['segment'], r['zone'], r['missing']) for r in res if r['missing']]
    total_missing = sum(len(m) for _, _, m in missing)
    print('\n★真缺口（規格有、系統沒有，已扣掉命名對照與不落地欄）：%d 欄' % total_missing)
    for seg, zone, cols in missing:
        print('   %s/%s 缺 %d：%s' % (seg, zone, len(cols), ', '.join(cols)))

    nps = sorted({c for r in res for c in r['not_persisted']})
    n_zone = len([r for r in res if r['not_persisted']])
    print('\n不落地欄（規格有列、系統本來就不該有）：%s ×  %d 個分區' % (', '.join(nps), n_zone))

    print('\n分區數三口徑（F-181，機械算）：')
    print('   相異 (分頁,分區) 對 = %d' % len(res))
    print('   相異分區名稱        = %d' % len({r['zone'] for r in res}))
    print('   扣掉水蜘蛛          = %d' % len({r['zone'] for r in res if r['zone'] != db.WATER_SPIDER}))
    return 0 if total_missing == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
