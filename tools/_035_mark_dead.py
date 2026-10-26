# -*- coding: utf-8 -*-
"""往來 035 第一項(一次性):死掉的入口檔開頭插一段標死(原文一個字不刪);同名看板舊的那一份改名加後綴。
插之前先把原檔整份複製到 DC\\9_待刪\\035_標死前_<時間>\\(對照用);插完逐檔驗「原文 = 新檔扣掉開頭那一段」。"""
import datetime
import hashlib
import os
import shutil
import sys
import time

DC = r'D:\smartpn-datacenter\DC'
TPL = ('【已停止更新 · 2026-10-24 標】\n'
       '寫這一份的是 runner。runner 已不在,換成門鈴(`SMARTPN_DOORBELL`,30 分一輪)之後\n'
       '沒有人把這一份接過來。本檔最後更新:%s。\n'
       '★★本檔顯示的任何「心跳」「正在做」「第幾圈」都是 %s 的舊值,不是現況。\n'
       '★現況看 `DC\\00_心跳.md` 與 `DC\\00_任務順序.md`。\n\n')
MARK = '【已停止更新 · 2026-10-24 標】'


def mt(path):
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d %H:%M:%S')


def main():
    box = os.path.join(r'D:\smartpn-station\沙盒', '035_標死前_' + time.strftime('%Y%m%d_%H%M%S'))
    os.makedirs(box)
    todo = [
        (r'3_過程\14_進度看板.md', None),
        (r'3_過程\出手訊息.md', None),
        (r'3_過程\出手訊息_已撤.md', None),
        # 00_待辦.md 現在的 mtime 是 10-24 13:45(往來 041 第一項換密碼字串那一次,不是 runner 寫的);
        # runner 最後一次寫它是 035 第零節實得的 2026-10-06 04:47(DC 版本線最後一個動到它的 commit 2026-10-06 11:51 +07:00)
        (r'9_歸檔\00_待辦.md', ('2026-10-06 04:47(035 第零節實得;檔案現在的修改時間 %s 是往來 041 第一項換密碼字串那一次,不是 runner 寫的)',
                                '2026-10-06')),
    ]
    for rel, special in todo:
        f = os.path.join(DC, rel)
        raw = open(f, 'rb').read()
        text = raw.decode('utf-8')
        if text.lstrip('\ufeff').startswith(MARK):
            print('已標過,跳過', rel)
            continue
        shutil.copyfile(f, os.path.join(box, rel.replace('\\', '__')))
        if special:
            when = special[0] % mt(f)
            day = special[1]
        else:
            when = mt(f)
            day = when[:10]
        bom = text.startswith('\ufeff')
        body = text[1:] if bom else text
        new = ('\ufeff' if bom else '') + TPL % (when, day) + body
        open(f, 'wb').write(new.encode('utf-8'))
        back = open(f, 'rb').read().decode('utf-8')
        back = back[1:] if bom else back
        ok = back[len(TPL % (when, day)):] == body
        print('標死', rel, '原 mtime', when, '原文完整保留' if ok else '★原文對不上', hashlib.sha256(raw).hexdigest()[:12])
        if not ok:
            return 1
    # 同名兩份看板:舊的那一份(autorun_已停用\00_看板.md,原 2026-10-08)改名加後綴,仍在 9_歸檔 底下
    old = os.path.join(DC, r'9_歸檔\autorun_已停用\00_看板.md')
    dst = os.path.join(DC, r'9_歸檔\autorun_已停用\00_看板_同名重複_20261024.md')
    if os.path.exists(old) and not os.path.exists(dst):
        h0 = hashlib.sha256(open(old, 'rb').read()).hexdigest()
        os.rename(old, dst)
        h1 = hashlib.sha256(open(dst, 'rb').read()).hexdigest()
        print('改名', old, '→', dst, '內容相同' if h0 == h1 else '★內容變了')
    print('改前複本', box)
    return 0


if __name__ == '__main__':
    sys.exit(main())
