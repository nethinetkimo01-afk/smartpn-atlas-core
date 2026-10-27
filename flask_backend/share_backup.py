# -*- coding: utf-8 -*-
"""share_backup.py —— 備份的【第二份】:共享資料夾(Jim 2026-10-07 裁:備份要放 \\\\172.16.1.222\\ME_Storage\\ME Library\\ 底下)。

  · 每天自動備份(`db_backup.backup()`)= 本機一份 + 共享資料夾一份;共享連不上 ⇒ 本機照備、寫一筆系統記錄、不中斷。
  · 更新鍵更新前那份備份(`first_boot.backup()`)= 本機 + 共享一份。
  · 共享資料夾保留 30 天、每天一份(過去的每一天只留最新的一份,今天的全留);超過的自動刪。
  · 路徑在設定檔 `backup_target.json`(不寫死在程式;程式一律用 UNC,不倚賴 Y: 磁碟代號)。

共享目錄結構(在 `IE系統更新` 旁邊,不混在一起):
    IE系統備份\\每日備份\\atlas_YYYYMMDD_HHMMSS.db           ← 每天一份,留 30 天
    IE系統備份\\更新前備份\\更新前_<標記>_YYYYMMDD_HHMMSS.db   ← 更新鍵更新前那份,留 30 天
    IE系統備份\\歷史備份_一次性複製\\…                         ← 2026-10-07 把 D:\\smartpn-station\\backup 複製過去,不自動刪
"""
import glob
import io
import json
import os
import re
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
CONF = os.path.join(HERE, 'backup_target.json')
TIMEOUT = 25            # 秒:共享連不上時不拖住備份
_DATE_RE = re.compile(r'(\d{8})_(\d{6})')


def conf():
    try:
        with io.open(CONF, encoding='utf-8-sig') as f:
            c = json.load(f)
    except Exception:
        c = {}
    unc = (os.environ.get('ATLAS_BACKUP_SHARE') or c.get('unc') or '').strip()      # 環境變數只給演練用
    return {'unc': unc, 'keep_days': int(c.get('keep_days') or 30),
            'daily': c.get('daily_dir') or '每日備份', 'update': c.get('update_dir') or '更新前備份',
            'history': c.get('history_dir') or '歷史備份_一次性複製'}


def _log(level, msg):
    try:
        import database as db
        db.log_system(level, 'share_backup', msg)
    except Exception:
        pass


def _timed(fn, secs=TIMEOUT):
    """在執行緒裡跑 fn,逾時就放棄(共享掛掉時 os 呼叫可能卡很久)。回 (ok, 值或錯誤字串)。"""
    box = {}

    def work():
        try:
            box['v'] = fn()
        except Exception as e:
            box['e'] = '%s: %s' % (type(e).__name__, e)
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(secs)
    if 'v' in box:
        return True, box['v']
    return False, box.get('e') or ('逾時 %d 秒' % secs)


def _stamp(path):
    """檔名裡的日期時間;沒有就用修改時間。"""
    m = _DATE_RE.search(os.path.basename(path))
    if m:
        try:
            return datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
        except ValueError:
            pass
    return datetime.fromtimestamp(os.path.getmtime(path))


def prune(dir_, keep_days=30, now=None, pattern='*.db'):
    """保留規則:① 超過 keep_days 天的刪;② 過去的每一天只留最新一份(今天的全留);③ 最新一份永不刪。回 [被刪的檔名]。"""
    now = now or datetime.now()
    files = sorted(glob.glob(os.path.join(dir_, pattern)), key=_stamp)
    if len(files) <= 1:
        return []
    cutoff = now - timedelta(days=keep_days)
    newest_per_day = {}
    for f in files:
        newest_per_day[_stamp(f).date()] = f          # 排序後,後面(較新)的蓋掉前面
    # ★「今天」的全留:正要還原的那份、剛拍的那份,都可能是今天的,同日去重不能把它們刪掉(實得:演練時差點刪掉要還原的檔)
    keep = set(newest_per_day.values()) | {files[-1]} | {f for f in files if _stamp(f).date() == now.date()}
    removed = []
    for f in files:
        if _stamp(f) < cutoff or f not in keep:
            os.remove(f)
            removed.append(os.path.basename(f))
    return removed


def file_sha(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _verify(src, dst):
    """共享那份驗證:大小相同 + 逐位元(sha256)與本機那份相同。本機那份在拍快照時已驗過 integrity=ok,
    逐位元相同就等於共享那份也 ok(UNC 路徑不能直接當 sqlite URI 開,所以不在共享上開庫)。"""
    if os.path.getsize(src) != os.path.getsize(dst):
        return False, '大小不同(來源 %d / 共享 %d)' % (os.path.getsize(src), os.path.getsize(dst))
    a, b = file_sha(src), file_sha(dst)
    return (a == b), ('sha256 %s' % ('相同' if a == b else '不同'))


def _put(src, subdir, newname=None):
    c = conf()
    if not c['unc'] or not c['unc'].startswith('\\\\'):
        return 'skip', '共享備份路徑未設定或不是 UNC(backup_target.json)'

    def work():
        d = os.path.join(c['unc'], c[subdir])
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, newname or os.path.basename(src))
        shutil.copy2(src, dst)
        ok, detail = _verify(src, dst)
        if not ok:
            os.remove(dst)
            raise RuntimeError('共享那份驗證失敗:' + detail)
        removed = prune(d, c['keep_days'])
        return dst, removed
    ok, v = _timed(work)
    if ok:
        return 'ok', v
    return 'fail', v


def copy_daily(path):
    """每天備份的共享那一份。回 (狀態字串, 細節);永不拋例外(本機備份不能因為共享而中斷)。"""
    st, v = _put(path, 'daily')
    if st == 'ok':
        return '共享備份成功:%s(順手清掉過期 %d 份)' % (v[0], len(v[1]))
    env_dst = (os.environ.get('ATLAS_BACKUP_SHARE') or '').strip()
    if st == 'skip' and env_dst and not env_dst.startswith('\\\\'):
        # 往來 057 第 46 筆②:測試站(5140 起站帶 ATLAS_BACKUP_SHARE = 本機路徑,station.py)不寫共享備份是設計如此 ⇒ 記 info。
        # 129 走 backup_target.json(不帶這個環境變數),沒設 / 不是 UNC 照舊記 error。
        msg = '測試站不寫共享備份(設計如此)'
        _log('info', msg)
        return msg
    msg = '共享備份失敗,本機那份照常保留:%s' % v
    _log('error', msg)
    return msg


def catch_up(local_dir, log=True):
    """★規格書修正單_20261007_正式站與上線順序 條 6:共享連不上時本機照備、寫記錄;【恢復連線後補傳】。
    做法:每次備份後,把本機(30 天內)有、共享的『每日備份』夾沒有的檔,補傳過去(逐位元驗證)。
    不需要另外記「哪幾天沒傳」——兩邊的檔名一比就知道,連續斷線好幾天也一次補齊。回 (補傳份數, 說明)。"""
    c = conf()
    if not c['unc'] or not c['unc'].startswith('\\\\'):
        return 0, '共享備份路徑未設定'

    def work():
        d = os.path.join(c['unc'], c['daily'])
        os.makedirs(d, exist_ok=True)
        have = set(os.listdir(d))
        cutoff = datetime.now() - timedelta(days=c['keep_days'])
        sent = []
        for f in sorted(glob.glob(os.path.join(local_dir, 'atlas_*.db')), key=_stamp):
            nm = os.path.basename(f)
            if nm in have or _stamp(f) < cutoff:
                continue
            dst = os.path.join(d, nm)
            shutil.copy2(f, dst)
            ok, detail = _verify(f, dst)
            if not ok:
                os.remove(dst)
                raise RuntimeError('補傳 %s 驗證失敗:%s' % (nm, detail))
            sent.append(nm)
        prune(d, c['keep_days'])
        return sent
    ok, v = _timed(work)
    if ok:
        return len(v), ('補傳 %d 份(之前共享連不上時漏掉的):%s' % (len(v), '、'.join(v)) if v else '沒有需要補傳的')
    msg = '補傳失敗(下次備份再試):%s' % v
    if log:
        _log('error', msg)          # 同一次備份裡 copy_daily 已經記過「連不上」,不重複記
    return 0, msg


def copy_update(path, tag):
    """更新鍵更新前那份備份的共享那一份。"""
    nm = '更新前_%s_%s.db' % (tag, datetime.now().strftime('%Y%m%d_%H%M%S'))
    st, v = _put(path, 'update', nm)
    if st == 'ok':
        return '更新前備份已存共享:%s' % v[0]
    msg = '更新前備份存共享失敗,本機那份照常保留:%s' % v
    _log('error', msg)
    return msg


def status():
    """給備份管理頁/監控用:共享最近一份是什麼時候。連不上 ⇒ reachable False。"""
    c = conf()
    if not c['unc']:
        return {'configured': False}

    def work():
        d = os.path.join(c['unc'], c['daily'])
        fs = sorted(glob.glob(os.path.join(d, 'atlas_*.db')), key=_stamp)
        return {'count': len(fs), 'last': (os.path.basename(fs[-1]) if fs else None)}
    ok, v = _timed(work, 10)
    return dict({'configured': True, 'reachable': ok}, **(v if ok else {'error': v}))
