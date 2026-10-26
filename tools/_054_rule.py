# -*- coding: utf-8 -*-
"""往來 054 第一項:00_中樞必讀.md 二那一條改成 054 逐字;原文移 3_過程\\規定修改帳.md(append)。
用法:python tools\\_054_rule.py [--apply]   不帶 --apply 只算 byte 數。改前副本放 D:\\smartpn-station\\沙盒\\054_改前_<時間>\\。"""
import io, os, sys, shutil, time, hashlib

DC = r'D:\smartpn-datacenter\DC'
F = os.path.join(DC, '00_中樞必讀.md')
LOG = os.path.join(DC, '3_過程', '規定修改帳.md')
OLD = '- 資料中心以外不得留暫存:紅向/沙箱/比對用副本一律建在 `DC\\9_待刪\\`,不得建在 `D:\\` 根目錄'
NEW_RULE = '- 資料中心以外不得留暫存:紅向/沙箱/比對用副本一律建在 `D:\\smartpn-station\\沙盒\\`,不得建在 `D:\\` 根目錄、不得建在 `DC\\` 底下。'
BRACKET = '〔2026-10-26 中樞依 Jim 當日授權改;原文「一律建在 `DC\\9_待刪\\`」移 `3_過程\\規定修改帳.md`。改的理由:`D:\\smartpn-datacenter` 整個是 Google Drive 同步根,沙盒庫複本每份 5.69 MB,建在 `DC\\` 底下等於自動上傳,把帳號空間吃光。〕'
# 054 改後全文 = NEW_RULE + BRACKET;主檔放進去會到 3042 b(> 3000)⇒ 照檔頭「超過先搬不先刪」,BRACKET 逐字搬進規定修改帳,主檔留指向
POINTER = '  〔2026-10-26 往來 054 改;原文與理由 → `3_過程\\規定修改帳.md`〕'
NEW = NEW_RULE + '\n' + POINTER
ENTRY = '''

## 2026-10-26 · 往來 054 第一項(沙盒落地位置改到同步根以外)

- `00_中樞必讀.md` 二 第 24 行改前原文(逐字):
  `%s`
- 改後(054 逐字,兩行):
  `%s`
  `%s`
- ★054 改後全文放進主檔會到 3042 b(上限 3000)⇒ 照檔頭「超過先【搬】不先【刪】」:上面第二行〔〕整段逐字搬到這裡,主檔第 25 行只留指向 `%s`。
- 依據:Jim 2026-10-26 16:04 逐字「我不清楚,我看結果,你可以自己決定」(對「沙盒可不可以改放 `D:\\smartpn-station\\沙盒\\`」這一問的授權);Jim 2026-10-26 逐字「我已清了一些空間,是給你周轉用,而不是給你持續無限做錯的事用」(皆轉引自 054)。
- 改前副本 `D:\\smartpn-station\\沙盒\\%s\\`;結果檔 `5_產出\\054_沙盒搬家\\054_兩項_結果_20261026.md`。
'''

def main():
    raw = io.open(F, encoding='utf-8', newline='').read()
    n = raw.count(OLD)
    assert n == 1, '原句出現 %d 處(要恰好 1)' % n
    eol = '\r\n' if '\r\n' in raw else '\n'
    new_raw = raw.replace(OLD, NEW.replace('\n', eol))
    b0, b1 = len(raw.encode('utf-8')), len(new_raw.encode('utf-8'))
    print('00_中樞必讀.md %d → %d b(上限 3000)' % (b0, b1))
    if '--apply' not in sys.argv:
        return
    tag = '054_改前_' + time.strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(r'D:\smartpn-station\沙盒', tag)
    os.makedirs(bak)
    shutil.copy2(F, bak)
    shutil.copy2(LOG, bak)
    io.open(F, 'w', encoding='utf-8', newline='').write(new_raw)
    io.open(LOG, 'a', encoding='utf-8', newline='').write(ENTRY % (OLD[2:], NEW_RULE, BRACKET, POINTER.strip(), tag))
    chk = io.open(F, encoding='utf-8').read()
    assert OLD not in chk and 'D:\\smartpn-station\\沙盒\\' in chk
    assert OLD[2:] in io.open(LOG, encoding='utf-8').read()
    print('寫入完成;改前副本 %s' % bak)
    print('sha256 改後主檔', hashlib.sha256(new_raw.encode('utf-8')).hexdigest())

if __name__ == '__main__':
    main()
