# -*- coding: utf-8 -*-
"""approve_pack.py -- 工單 20261015 第十項 10-1:Jim 驗收過之後,由【中樞】把一鍵安裝資料夾裡安裝包的 approval.json 改成「已核准」並重算雜湊清單。
★只有 Jim 驗過才可以跑;出包工具永遠只寫「未核准」(Jim 2026-10-15 15:06:「正式系統跟我的測試系統,務必分開,
  你今天把未核准的版本更新到 129,就是錯誤的行為」)。演練用它核准演練包(--drill,只准對暫存區的資料夾)。
  python tools/oneclick/approve_pack.py --folder <129上線_複製這個_*> --by Jim --date 2026-10-16 --scope "<Jim 驗了什麼>"
檢查:approval.json 的 MANIFEST sha256 == 安裝包 MANIFEST.json 實算(核准的必須就是這一包);寫入後重算 雜湊清單.txt 裡 approval.json 那一行
(清單裡沒有那一行就補上),其餘各行重新核對一次,不符就停(不替壞資料夾蓋章)。"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HASHLIST = '雜湊清單.txt'


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--folder', required=True)
    ap.add_argument('--by', required=True)
    ap.add_argument('--date', required=True)
    ap.add_argument('--scope', required=True)
    ap.add_argument('--drill', action='store_true', help='演練:只准核准暫存區底下的資料夾')
    a = ap.parse_args()
    time.strptime(a.date, '%Y-%m-%d')
    folder = os.path.abspath(a.folder)
    if a.drill and not folder.lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()):
        raise SystemExit('[X] --drill 只准用在暫存區底下的演練資料夾:%s' % folder)
    packs = [d for d in glob.glob(os.path.join(folder, '安裝包_*')) if os.path.isfile(os.path.join(d, '_pack_main.py'))]
    if len(packs) != 1:
        raise SystemExit('[X] 資料夾裡應有剛好 1 個 安裝包_*,實得 %d' % len(packs))
    pack = packs[0]
    pk = os.path.basename(pack)
    lp = os.path.join(folder, HASHLIST)
    lines = open(lp, encoding='utf-8-sig').read().splitlines()
    for ln in lines:                                                 # 其餘各行先核一次:壞資料夾不蓋章
        m = re.match(r'^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$', ln)
        if m and m.group(2) != '%s/approval.json' % pk:
            if sha(os.path.join(folder, m.group(2).replace('/', os.sep))) != m.group(1).lower():
                raise SystemExit('[X] 雜湊清單 %s 不符 → 不核准' % m.group(2))
    msha = sha(os.path.join(pack, 'MANIFEST.json'))
    apath = os.path.join(pack, 'approval.json')
    rec = json.load(open(apath, encoding='utf-8-sig'))
    if str(rec.get('MANIFEST sha256', '')).lower() != msha:
        raise SystemExit('[X] approval.json 記的 MANIFEST sha256 %s ≠ 這一包 %s → 不核准' % (rec.get('MANIFEST sha256'), msha))
    rec.update({'包名': pk, 'MANIFEST sha256': msha, '驗收者': a.by, '驗收日期': a.date, '驗收範圍': a.scope, '狀態': '已核准'})
    with open(apath, 'w', encoding='utf-8') as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    h = sha(apath)
    rel = '%s/approval.json' % pk
    out, done = [], False
    for ln in lines:
        m = re.match(r'^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$', ln)
        if m and m.group(2) == rel:
            out.append('%s  %s' % (h, rel))
            done = True
        else:
            out.append(ln)
    if not done:
        i = max(i for i, ln in enumerate(out) if re.match(r'^[0-9a-fA-F]{64}\s', ln))
        out.insert(i + 1, '%s  %s' % (h, rel))
    with open(lp, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write('\n'.join(out) + '\n')
    print('[OK] %s 已核准(驗收者 %s,%s,範圍:%s);MANIFEST sha256 %s;雜湊清單已重算 approval.json 那一行' % (pk, a.by, a.date, a.scope, msha))
    return 0


if __name__ == '__main__':
    sys.exit(main())
