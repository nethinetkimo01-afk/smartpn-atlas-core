# -*- coding: utf-8 -*-
"""往來 043 第一項(一次性):00_任務順序.md「現在的位置」表加第一欄「急」、加 044 / 043 的新線;
緊急性那一行標【已被取代】(原文不刪)。急數只照抄工單(043 第一項乾跑表、044 第四項乾跑表),
工單沒給急數的列留空白(那些列在乾跑表裡是 跳過 / 不算,或根本不在表上)。"""
import shutil
import sys
import time

P = r'D:\smartpn-datacenter\DC\00_任務順序.md'
URG = {   # 線名 → 急(出處:044 第四項乾跑表「新判準的結果」欄;044 取代 043 的 B=3)
    '**B 新版 IE**': '4',
    '**A 編制表**': '4',
}
NEW = [
    '| 1 | **Drive 空間(往來 044)** | 第一項 盤點做完(`5_產出\\044_空間\\盤點_20261024.md`);一個檔都沒移 | 2(第二項分類、第三項移走) | 第二、三項 | 中樞(044 第一項第 2 點:先交盤點,中樞看完才動第二項) |',
    '| 2 | **軟體(往來 043 線一)** | 步 1 備份五數(037 第一項,事實表第 15 件)、步 2 主流程根因 + 登入會看到什麼(041 第二項)、步 4 B-A 第四批對齊(commit `c595d69`)、步 5 A8(`5_產出\\A8_自測\\`)—— 都在 043 落檔前做完;步 3 sim129 走到等人按(034 第二、三項) | 1(步 3 的 Jim 一按;同「更新鍵 · sim129 真機一按」那一列) | Jim 照 034 結果檔第三節按一次 | Jim |',
    '| 3 | **指揮中心(往來 043 線二)** | 步 1 急欄 + 插隊 + 派工照急排(043 第一項)做完 | 3(步 2 進度四行、步 3 空轉警報、步 4 入口檔檢查與死檔標死) | 步 2 進度四行(035 第二項第 1 點) | 執行端 |',
    '| 5 | **追溯清單(往來 043 線三)** | 還沒開始(`tools\\inv_six_months.py` 還沒寫) | 3 | 步 1 六個月清單(038 第六項 + 039) | 執行端 |',
    '| 6 | **閘(往來 043 線四)** | 乾跑閘(034 第一項)、已讀閘(033 第四項)已做;preflight 第 1、13、15 項改 exit 1(040 第二項)沒做 | 3 | 步 1 剩 040 第二項 | 執行端 |',
    '| 7 | **交接(往來 043 線五)** | 033 第一、二項、030 第三項、032 第三項已於 10-24 做過(檢查點 160、164~166);030 第四項分層清冊沒開跑、034 第四項沒做 | 4 | 前四線都做完才動(043 線五) | 執行端 |',
]


def main():
    s = open(P, encoding='utf-8').read()
    if '| 急 | 線 |' in s:
        print('已經有急欄,不重做')
        return 2
    bak_dir = r'D:\smartpn-datacenter\DC\9_待刪'
    bak = bak_dir + '\\00_任務順序_改前_043第一項_' + time.strftime('%Y%m%d_%H%M%S') + '.md'
    shutil.copyfile(P, bak)
    lines = s.split('\n')
    i = lines.index('## 現在的位置')
    h = next(k for k in range(i, len(lines)) if lines[k].startswith('| 線 | 到哪 |'))
    assert lines[h + 1].startswith('|---')
    lines[h] = '| 急 ' + lines[h]
    lines[h + 1] = '|---' + lines[h + 1]
    k = h + 2
    n = 0
    while k < len(lines) and lines[k].startswith('|'):
        name = lines[k].split('|')[1].strip()
        lines[k] = '| %s ' % URG.get(name, '') + lines[k]
        n += 1
        k += 1
    for j, r in enumerate(NEW):
        lines.insert(h + 2 + j, r)
    out = '\n'.join(lines)
    old = '**緊急性:B-F > B-A 第四批 > A7 > B2/B3 > A8 > 制度工單 > C**'
    assert out.count(old) == 1
    out = out.replace(old, '【已被 往來 043 第一項 的「急」欄取代:派工先取可做的線,再照「急」由小到大、同急照表由上而下;只有中樞能改「急」,改動記 `3_過程\\急欄改動帳.md`。原文不刪】' + old, 1)
    open(P, 'w', encoding='utf-8', newline='\n').write(out)
    print('改前備份', bak, ';原有列', n, ';新增列', len(NEW))
    return 0


if __name__ == '__main__':
    sys.exit(main())
