# -*- coding: utf-8 -*-
"""
db_backup.py — atlas.db 自動備份 / 驗證 / 還原（Task BACKUP，防資料全損）。

★為什麼用 SQLite online backup API 而不是 shutil.copy2：
  ME129 上 atlas.db 是「線上資料庫」——Flask server 隨時可能正在寫入，且 journal_mode=wal。
  對線上 DB 直接 shutil.copy2 會複製到「撕裂(torn)」的檔案：主檔複製到一半時另一端已寫入新頁，
  且 -wal 裡未 checkpoint 的交易不會被一起複製 → 備份看似成功、實際打不開或缺最新資料。
  sqlite3 的 backup API 走 SQLite 自己的讀鎖，保證取到一致性快照（含 WAL 內容），
  這正是 hub_ci.clone_prod_db() 已在用的方式（實測：來源/copy2/backup API 三方資料完全一致）。
  → 備份一律用 backup API；copy2 只在「已確認無人寫入」的離線情境才安全。

用法：
  python db_backup.py backup              建立一份備份（含驗證＋輪替）
  python db_backup.py list                列出現有備份
  python db_backup.py verify <path>       驗證某份備份
  python db_backup.py restore <path>      還原（還原前自動先備份當前）
"""
import os
import sys
import io
import glob
import shutil
import sqlite3
import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get('ATLAS_DB', os.path.join(HERE, 'data', 'atlas.db'))
BACKUP_DIR = os.environ.get('ATLAS_BACKUP_DIR', os.path.join(HERE, 'data', 'auto_backup'))
# 異地備份點：優先讀「管理頁設定」(app_settings)，其次環境變數。未設＝只做本機備份。
OFFSITE_DIR = os.environ.get('ATLAS_BACKUP_OFFSITE', '')
KEEP_DAYS = int(os.environ.get('ATLAS_BACKUP_KEEP_DAYS', '30'))
# 輪替（B1）：近 14 天每天一份 + 再往前 8 週各一份。理由見 prune_gfs。
KEEP_DAILY = int(os.environ.get('ATLAS_BACKUP_KEEP_DAILY', '14'))
KEEP_WEEKLY = int(os.environ.get('ATLAS_BACKUP_KEEP_WEEKLY', '8'))
# 備份前磁碟門檻（GB）。低於此值 → 告警 + 先清舊，但備份照跑（見 disk_check）。
MIN_FREE_GB = float(os.environ.get('ATLAS_BACKUP_MIN_FREE_GB', '2'))

# 設定鍵（管理頁「備份設定」寫入 app_settings；全程畫面操作，不碰命令列）
K_OFFSITE = 'backup.offsite_dir'
K_FREQ = 'backup.frequency'      # 'daily' | 'every12h'
K_KEEP = 'backup.keep_days'
K_KEEP_DAILY = 'backup.keep_daily'
K_KEEP_WEEKLY = 'backup.keep_weekly'
K_MIN_FREE = 'backup.min_free_gb'
FREQ_HOURS = {'daily': 24, 'every12h': 12}


def settings():
    """讀管理頁設定，讀不到就退回環境變數/預設值。
    DB 讀不到不能讓備份整條掛掉 → 一律有可用預設。"""
    off, freq, keep = OFFSITE_DIR, 'daily', KEEP_DAYS
    kd, kw, mf = KEEP_DAILY, KEEP_WEEKLY, MIN_FREE_GB
    try:
        import database as _db
        off = _db.get_setting(K_OFFSITE, OFFSITE_DIR) or ''
        freq = _db.get_setting(K_FREQ, 'daily') or 'daily'
        keep = int(_db.get_setting(K_KEEP, KEEP_DAYS) or KEEP_DAYS)
        kd = int(_db.get_setting(K_KEEP_DAILY, KEEP_DAILY) or KEEP_DAILY)
        kw = int(_db.get_setting(K_KEEP_WEEKLY, KEEP_WEEKLY) or KEEP_WEEKLY)
        mf = float(_db.get_setting(K_MIN_FREE, MIN_FREE_GB) or MIN_FREE_GB)
    except Exception:
        pass
    if freq not in FREQ_HOURS:
        freq = 'daily'
    return {'offsite_dir': off, 'frequency': freq, 'keep_days': keep,
            'keep_daily': kd, 'keep_weekly': kw, 'min_free_gb': mf,
            'stale_hours': FREQ_HOURS[freq] + 2}   # 寬限 2h 才告警，避免排程剛好慢幾分鐘就紅

# 驗證用：這些表的列數必須與來源完全相同，任一不符即判定壞備份
VERIFY_TABLES = ['ie_process', 'ob_header', 'ie_sheet_data', 'ie_stage',
                 'allocation_item', 'ds04_orders', 'ob_articles',
                 # 2026-10-07:新資料模型的表也要驗(沒有這些表的舊庫 → None,不影響)
                 'model', 'model_ie_stage', 'model_ie_process', 'model_ie_row_actual', 'model_post_op']


def _counts(path):
    """開啟 DB（唯讀）回傳各表列數；順帶跑 integrity_check。"""
    # 2026-10-07:備份也放共享資料夾 ⇒ 還原/驗證會開 UNC 路徑上的檔。sqlite 的 URI 對 UNC 要寫成 file:////主機/分享/…,
    #   寫成 file://主機/… 會被當成『網址的主機』而報 invalid uri authority(實得)。
    q = path.replace('\\', '/').replace('?', '%3f').replace('#', '%23')
    uri = ('file://' + q if q.startswith('//') else 'file:' + q) + '?mode=ro'
    conn = sqlite3.connect(uri, uri=True)
    try:
        out = {}
        have = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        for t in VERIFY_TABLES:
            out[t] = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] if t in have else None
        integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
        return out, integrity
    finally:
        conn.close()


def _act(action, target, ok, detail=''):
    try:
        import database as _d
        _d.log_activity('backup', '系統', 'system', action, target, ok, detail)
    except Exception:
        pass


def backup(src=DB, dst_dir=BACKUP_DIR, offsite=None, keep_days=None, to_share=True):
    """備份(本機一份 + 共享一份)。★日誌規格:備份成敗一律記一筆(`日誌.md`)。"""
    try:
        r = _backup_impl(src, dst_dir, offsite, keep_days, to_share)
    except Exception as e:
        _act('備份失敗', os.path.basename(str(src)), False, '%s: %s' % (type(e).__name__, e))
        raise
    _act('備份成功', os.path.basename(r['path']), True, '')
    if '失敗' in str(r.get('share', '')) and to_share:
        _act('共享備份失敗', os.path.basename(r['path']), False, '本機那份照常保留;恢復連線後自動補傳')
    return r


def _backup_impl(src=DB, dst_dir=BACKUP_DIR, offsite=None, keep_days=None, to_share=True):
    """建立一致性快照 → 驗證 → 異地複製 → 輪替。回傳 dict 供管理頁顯示。
    offsite/keep_days 預設讀管理頁設定（None＝去讀設定，不是「不做異地」）。"""
    cfg = settings()
    if offsite is None:
        offsite = cfg['offsite_dir']
    if keep_days is None:
        keep_days = cfg['keep_days']
    if not os.path.isfile(src):
        raise FileNotFoundError(f'找不到來源資料庫：{src}')
    os.makedirs(dst_dir, exist_ok=True)

    # ── 備份前磁碟容量檢查（B1-B）──────────────────────────────────────────────
    # 低於門檻 → 告警 + **先清舊騰空間**，然後備份照跑。
    # ★順序是刻意的：磁碟快滿時停止備份，等於用「今天沒備份」去解決「空間不夠」，
    #   而這兩件事的代價差了一個數量級。清舊之後再量一次，讓 log 留下清完剩多少。
    disk = disk_check(dst_dir, cfg['min_free_gb'], src)
    disk_pruned = []
    if disk['low']:
        print(f'[backup] ⚠ 磁碟空間低：{disk["msg"]} → 先清舊備份再備（備份不中斷）')
        disk_pruned = prune_gfs(dst_dir, cfg['keep_daily'], cfg['keep_weekly'])
        disk = disk_check(dst_dir, cfg['min_free_gb'], src)
        print(f'[backup]   清掉 {len(disk_pruned)} 份 → {disk["msg"]}')

    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    dst = os.path.join(dst_dir, f'atlas_{ts}.db')
    # ★檔名必須唯一，秒解析度不夠（2026-07-16 實測踩到，後果極嚴重）：
    #   restore() 會先「備份當下」再覆蓋。若還原發生在原備份的**同一秒**內，
    #   這份保命備份會用同一個檔名 → **直接覆蓋掉你正要還原的那份備份**，
    #   然後 restore 把剛被覆蓋的檔案（＝誤刪後的狀態）複製回 DB。
    #   結果是「還原成功」但什麼都沒還原，備份也沒了，而且 verify 會過
    #   （它比對的兩個檔案已經是同一份）。安靜地毀掉資料 + 毀掉退路。
    #   先前自測會過純屬時序運氣（剛好跨秒）。
    n = 0
    while os.path.exists(dst):
        n += 1
        dst = os.path.join(dst_dir, f'atlas_{ts}_{n}.db')

    # 一致性快照（backup API；來源全程唯讀，不寫正式庫）
    # ★快照前後各量一次來源列數，把快照「夾」在中間（見 verify_snapshot）。
    pre_counts, _ = _counts(src)
    uri = 'file:' + src.replace('\\', '/').replace('?', '%3f').replace('#', '%23') + '?mode=ro'
    s = sqlite3.connect(uri, uri=True)
    d = sqlite3.connect(dst)
    try:
        with d:
            s.backup(d)
        d.execute('PRAGMA wal_checkpoint(TRUNCATE)')
        d.execute('PRAGMA journal_mode=DELETE')       # 備份檔是單一檔案,不留 -wal / -shm(搬到共享、複製、刪除都不會漏檔)
    finally:
        s.close()
        d.close()
    post_counts, _ = _counts(src)

    ok, detail = verify_snapshot(dst, pre_counts, post_counts)
    if not ok:
        bad = dst + '.BAD'
        os.replace(dst, bad)
        raise RuntimeError(f'❌ 備份驗證失敗，已標記為 {os.path.basename(bad)}：{detail}')

    off_status = _copy_offsite(dst, offsite)
    # ★2026-10-07(Jim 裁):每天備份 = 本機一份 + 共享資料夾一份;共享連不上 ⇒ 本機照備、寫系統記錄、不中斷
    try:
        if not to_share:       # 還原前的『保命備份』只留本機:共享的每日備份夾是給【每天自動備份】用的,不混進還原動作產生的檔
            raise RuntimeError('這一份不送共享(還原前保命備份)')
        import share_backup as _sb
        share_status = _sb.copy_daily(dst)
    except Exception as e:          # 連 import 都壞了也不能讓本機備份失敗
        share_status = '共享備份沒做(%s: %s)' % (type(e).__name__, e)
    print('[backup] ' + share_status)
    try:                           # 恢復連線後補傳(規格 20261007_正式站 條 6)
        if to_share:
            import share_backup as _sb2
            n_up, up_msg = _sb2.catch_up(dst_dir, log=('失敗' not in share_status))
            print('[backup] ' + up_msg)
            if n_up:
                share_status += ';' + up_msg
    except Exception as e:
        print('[backup] 補傳沒做(%s: %s)' % (type(e).__name__, e))
    # 輪替改走日14/週8（見 prune_gfs）；異地那份同步輪替，否則異地會無限長大。
    # ★規格書修正單_20261007_正式站與上線順序 條 7:兩端都「保留 30 天、每天一份、超過自動刪」。
    #   原本本機是日 14 + 週 8(`prune_gfs`),改成跟共享同一套規則(`share_backup.prune`,同一份表述)。
    try:
        import share_backup as _sb3
        pruned = _sb3.prune(dst_dir, int(cfg['keep_days'] or 30), pattern='atlas_*.db')
    except Exception:
        pruned = prune_gfs(dst_dir, cfg['keep_daily'], cfg['keep_weekly'])
    if offsite and os.path.isdir(offsite):
        try:
            prune_gfs(offsite, cfg['keep_daily'], cfg['keep_weekly'])
        except OSError as e:
            print(f'[backup] ⚠ 異地輪替失敗（不影響本次備份）：{e}')
    return {'ok': True, 'path': dst, 'size': os.path.getsize(dst),
            'at': ts, 'detail': detail, 'offsite': off_status, 'share': share_status,
            'pruned': disk_pruned + pruned, 'disk': disk}


def verify_snapshot(dst, pre_counts, post_counts):
    """驗「線上 DB 的快照」：integrity=ok，且各表列數落在快照前後量到的區間內。

    ★為什麼不能沿用 verify(src, dst)（＝副本列數必須等於來源當下列數）：
      129 是線上服務，備份時很可能正好有人在存檔。快照拍的是時間 T 的一致狀態，
      而 verify 比的是 T+1 的來源——兩者本來就不會相等。實測（自測②，2026-07-16）：
      邊寫邊備 → 來源 377 列 vs 快照 354 列 → **一份完全正常的備份被判失敗、
      改名 .BAD 並發告警**。後果不只誤報：.BAD 越積越多、告警天天紅，
      最後沒人理告警——那比沒有告警更危險。

    ★夾擠是嚴謹的、不是放寬：快照必然是「開始備份」到「備份結束」之間某一刻的真實狀態，
      所以 min(pre,post) <= 快照 <= max(pre,post) 必成立。落在區間外＝真的有問題
      （截斷、寫壞、複製到別份庫）。DB 靜止時 pre==post，這條就退化成今天的嚴格相等。
      區間用 min/max 而非直接 pre<=x<=post：期間也可能有刪除，方向不能寫死。
    """
    if not os.path.isfile(dst):
        return False, '副本不存在'
    try:
        dc, integrity = _counts(dst)
    except sqlite3.DatabaseError as e:
        return False, f'副本無法開啟（可能是撕裂的複製）：{e}'
    if integrity != 'ok':
        return False, f'副本 integrity_check={integrity}'
    diffs = []
    for t, pre in pre_counts.items():
        post, got = post_counts.get(t), dc.get(t)
        if pre is None or post is None or got is None:
            continue
        lo, hi = min(pre, post), max(pre, post)
        if not (lo <= got <= hi):
            diffs.append(f'{t}: 快照{got} 不在備份前後區間 [{lo}, {hi}] 內')
    if diffs:
        return False, '列數異常 → ' + '; '.join(diffs)
    moved = [t for t in pre_counts
             if pre_counts[t] is not None and post_counts.get(t) is not None
             and pre_counts[t] != post_counts[t]]
    note = f'（備份期間 {", ".join(moved)} 有寫入，屬正常）' if moved else ''
    return True, ' '.join(f'{t}={dc[t]}' for t in dc if dc[t] is not None) + note


def verify(src, dst):
    """斷言副本各表列數 == 來源，且副本 integrity_check=ok。不符即壞備份。

    ★只適用「來源是靜止檔」的比對（異地副本 vs 本地備份、還原後 vs 備份檔）。
      來源是**線上 DB** 時請用 verify_snapshot——理由見該函式。
    """
    if not os.path.isfile(dst):
        return False, '副本不存在'
    try:
        sc, _ = _counts(src)
        dc, integrity = _counts(dst)
    except sqlite3.DatabaseError as e:
        return False, f'副本無法開啟（可能是撕裂的複製）：{e}'
    if integrity != 'ok':
        return False, f'副本 integrity_check={integrity}'
    diffs = [f'{t}: 來源{sc[t]} != 副本{dc[t]}' for t in sc if sc[t] != dc[t]]
    if diffs:
        return False, '列數不符 → ' + '; '.join(diffs)
    return True, ' '.join(f'{t}={sc[t]}' for t in sc if sc[t] is not None)


def _copy_offsite(path, offsite):
    """異地副本：單機壞了還有一份。未設 OFFSITE_DIR 就明講沒做，不假裝有。"""
    if not offsite:
        return '未設定（ATLAS_BACKUP_OFFSITE 未給 → 目前只有本機備份，單機壞掉仍會全損）'
    try:
        os.makedirs(offsite, exist_ok=True)
        far = os.path.join(offsite, os.path.basename(path))
        shutil.copy2(path, far)   # 此時來源是已驗證的靜態備份檔，非線上DB → copy2 安全
        ok, detail = verify(path, far)
        return f'成功：{far}' if ok else f'❌ 異地副本驗證失敗：{detail}'
    except OSError as e:
        return f'❌ 異地複製失敗：{e}'


def prune(dst_dir=BACKUP_DIR, keep_days=KEEP_DAYS):
    """（相容舊呼叫）保留最近 keep_days 天，刪更舊的。至少永遠留最新一份。"""
    files = sorted(glob.glob(os.path.join(dst_dir, 'atlas_*.db')), key=os.path.getmtime)
    cutoff = datetime.datetime.now().timestamp() - keep_days * 86400
    removed = []
    for f in files[:-1]:            # 最新一份永不刪
        if os.path.getmtime(f) < cutoff:
            os.remove(f)
            removed.append(os.path.basename(f))
    return removed


def prune_gfs(dst_dir=BACKUP_DIR, keep_daily=KEEP_DAILY, keep_weekly=KEEP_WEEKLY):
    """輪替：保留「最近 keep_daily 天的日備份」+「再往前 keep_weekly 週各留一份」，其餘刪除。

    ★為什麼不是單純「留 N 天」（舊 prune 的做法）：
      留 30 天 ＝ 30 天前的錯誤永遠救不回來；而要留久一點又會塞爆磁碟（每份都是整個庫）。
      日14/週8 ＝ 近兩週任一天都回得去（誤刪通常當天就發現），再往前兩個月每週有一個點
      （慢性損壞、匯入錯了兩個月才發現這種）。用約 22 份的空間買到 ~10 週的回溯深度。

    ★同一週留「最新的那份」而不是最舊：那一份離該週結束最近，含的資料最完整。
    ★最新一份永不刪——刪到一份不剩的輪替等於沒有備份。
    """
    files = sorted(glob.glob(os.path.join(dst_dir, 'atlas_*.db')), key=os.path.getmtime)
    if len(files) <= 1:
        return []
    now = datetime.datetime.now()
    daily_cutoff = now.timestamp() - keep_daily * 86400
    keep = set()
    weekly = {}
    for f in files:
        mt = os.path.getmtime(f)
        if mt >= daily_cutoff:
            keep.add(f)                      # 近 keep_daily 天：全留
            continue
        d = datetime.datetime.fromtimestamp(mt)
        wk = d.isocalendar()[:2]             # (ISO 年, ISO 週)
        # 同週留最新一份（files 已按時間排序，後面的會蓋掉前面的）
        weekly[wk] = f
    for wk in sorted(weekly)[-keep_weekly:]:  # 只留最近 keep_weekly 週
        keep.add(weekly[wk])
    keep.add(files[-1])                       # 最新一份永不刪
    removed = []
    for f in files:
        if f not in keep:
            os.remove(f)
            removed.append(os.path.basename(f))
    return removed


def disk_check(dst_dir=BACKUP_DIR, min_free_gb=None, src=DB):
    """備份前的磁碟容量檢查。回傳 dict：free_gb / need_gb / low（是否低於門檻）/ msg。

    ★這支只「看」，不決定備份跑不跑——決策在 backup() 裡，而且答案是**照跑**：
      磁碟快滿時最不該做的事就是停止備份。沒空間是運維問題，沒備份是資料全損問題。
      正確順序是「先告警 → 清舊的騰空間 → 備份照跑」，而不是「空間不夠 → 今天不備了」。
    """
    os.makedirs(dst_dir, exist_ok=True)
    if min_free_gb is None:
        min_free_gb = settings()['min_free_gb']
    usage = shutil.disk_usage(dst_dir)
    free_gb = usage.free / (1024 ** 3)
    # 需要的空間 ≈ 一份 DB 大小（再抓 1.2 倍餘裕，WAL/暫存）
    need_gb = (os.path.getsize(src) / (1024 ** 3) * 1.2) if os.path.isfile(src) else 0.0
    low = free_gb < min_free_gb or free_gb < need_gb
    msg = '可用 %.2f GB / 門檻 %.2f GB / 本次約需 %.2f GB' % (free_gb, min_free_gb, need_gb)
    return {'free_gb': round(free_gb, 2), 'need_gb': round(need_gb, 3),
            'min_free_gb': min_free_gb, 'low': low, 'msg': msg}


def status(dst_dir=BACKUP_DIR, offsite=None):
    """管理頁監控用：最近備份時間/大小/成功否/異地副本狀態/共幾份 + 告警。"""
    cfg = settings()
    if offsite is None:
        offsite = cfg['offsite_dir']
    stale_h = cfg['stale_hours']
    alerts = []
    # 異地未設定＝單機壞掉就全損 → 管理頁必須紅字，不能靜靜地過。
    if not offsite:
        alerts.append('異地備份未設定，資料有全損風險')

    # 磁碟門檻（B1-B）：低於門檻要在管理頁紅字，不能等到某天備份真的失敗才知道。
    try:
        disk = disk_check(dst_dir, cfg['min_free_gb'])
        if disk['low']:
            alerts.append(f'磁碟空間低：{disk["msg"]}（備份仍會照跑，但請儘快清理）')
    except OSError as e:
        disk = {'msg': f'量不到：{e}', 'low': False}

    files = sorted(glob.glob(os.path.join(dst_dir, 'atlas_*.db')), key=os.path.getmtime)
    bad = glob.glob(os.path.join(dst_dir, 'atlas_*.db.BAD'))
    if bad:
        alerts.append(f'有 {len(bad)} 份備份驗證失敗（.BAD）')
    if not files:
        alerts.append('從未備份過')
        return {'ok': False, 'last_at': None, 'count': 0, 'alerts': alerts,
                'settings': cfg, 'offsite_configured': bool(offsite),
                'msg': '❌ 從未備份過'}
    last = files[-1]
    mt = datetime.datetime.fromtimestamp(os.path.getmtime(last))
    age_h = (datetime.datetime.now() - mt).total_seconds() / 3600
    fresh = age_h < stale_h
    if not fresh:
        alerts.append(f'最近備份已是 {round(age_h)} 小時前（設定每 {FREQ_HOURS[cfg["frequency"]]}h 應備份一次）')
    try:
        counts, integrity = _counts(last)
        rows, last_ok = counts.get('ie_process'), (integrity == 'ok')
    except sqlite3.DatabaseError as e:
        rows, last_ok = None, False
        alerts.append(f'最近一份備份打不開：{e}')
    if not last_ok:
        alerts.append('最近一份備份 integrity_check 未過')
    far = os.path.join(offsite, os.path.basename(last)) if offsite else ''
    offsite_ok = bool(offsite) and os.path.isfile(far)
    if offsite and not offsite_ok:
        alerts.append('最近一份備份沒有異地副本')
    return {'ok': fresh and last_ok and not alerts,
            'last_at': mt.strftime('%Y-%m-%d %H:%M:%S'),
            'age_hours': round(age_h, 1), 'count': len(files),
            'last_path': last, 'last_size': os.path.getsize(last),
            'last_ok': last_ok, 'ie_process_rows': rows,
            'offsite_configured': bool(offsite), 'offsite_dir': offsite,
            'offsite_ok': offsite_ok, 'bad_count': len(bad),
            'settings': cfg, 'alerts': alerts, 'disk': disk,
            'msg': '正常' if not alerts else '；'.join(alerts)}


def list_backups(dst_dir=BACKUP_DIR, offsite=None):
    """還原頁用：列出所有備份（帶日期/大小/異地副本有無）。"""
    cfg = settings()
    if offsite is None:
        offsite = cfg['offsite_dir']
    out = []
    for f in sorted(glob.glob(os.path.join(dst_dir, 'atlas_*.db')),
                    key=os.path.getmtime, reverse=True):
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(f))
        out.append({'name': os.path.basename(f), 'path': f,
                    'at': mt.strftime('%Y-%m-%d %H:%M:%S'),
                    'size': os.path.getsize(f),
                    'offsite': bool(offsite) and os.path.isfile(
                        os.path.join(offsite, os.path.basename(f)))})
    return out


def restore(backup_path, target=DB, backup_dir=None):
    """還原：先備份當前(防還原本身變成災難) → 驗證來源備份 → 覆蓋。

    backup_dir＝「還原前那份保命備份」要放哪（預設 BACKUP_DIR）。
    ★之所以能指定：原本寫死 BACKUP_DIR，於是不管呼叫端在操作哪一份 DB，保命備份一律
      落到正式的 auto_backup 目錄——自測跑一跑就把檔案丟進真實備份區，
      而真實備份區的內容正是 status()/輪替在算的東西（自己污染自己要看的數字）。
    """
    backup_dir = backup_dir or BACKUP_DIR
    if not os.path.isfile(backup_path):
        raise FileNotFoundError(f'找不到備份：{backup_path}')
    ok, detail = verify(backup_path, backup_path)   # 自檢：能開、integrity ok
    if not ok:
        raise RuntimeError(f'❌ 這份備份本身是壞的，拒絕還原：{detail}')
    # ★先把「要還原成什麼」記下來，之後拿它驗收（防線，不只靠檔名唯一）：
    #   下面會先做保命備份，那一步曾經（檔名撞秒時）把 backup_path 覆蓋掉，
    #   而事後的 verify(backup_path, target) 比的是「被改過的來源 vs 目標」→ 兩邊一樣就過關，
    #   於是「還原成功但什麼都沒還原」看起來完全正常。先取指紋就抓得到來源被動過。
    want_counts, _ = _counts(backup_path)
    pre = None
    if os.path.isfile(target):
        pre = backup(target, backup_dir, to_share=False)['path']    # 還原前先保住現況
        if os.path.abspath(pre) == os.path.abspath(backup_path):
            raise RuntimeError(
                '❌ 還原中止：保命備份與來源備份撞名（%s）——再做下去會覆蓋掉你要還原的那份。'
                % os.path.basename(pre))
    shutil.copy2(backup_path, target)
    # 舊 WAL 會在下次開啟時重播、蓋掉還原結果，必須清掉。
    # Windows 上只要還有任何連線（含 Flask server）開著這個 DB，就刪不掉 → 明確擋下，
    # 不能讓「還原看似成功、其實被舊 WAL 蓋回去」。還原前務必先停 server。
    for side in ('-wal', '-shm'):
        p = target + side
        if not os.path.isfile(p):
            continue
        try:
            os.remove(p)
        except PermissionError as e:
            raise RuntimeError(
                f'❌ 還原中止：{os.path.basename(p)} 仍被其他程序佔用（server 還開著？）。'
                f'請先停止 ME129 上的 Flask server 再還原，否則舊 WAL 會蓋掉還原結果。'
                f'目前現況已備份於 {pre}。原始錯誤：{e}') from e
    ok2, detail2 = verify(backup_path, target)
    if not ok2:
        raise RuntimeError(f'❌ 還原後驗證失敗：{detail2}')
    # 用「動手之前」取的指紋驗收：目標必須變成當初那份備份的樣子。
    # 這條在來源備份中途被改掉時會叫——上面的 verify 不會（它比的是改過的來源）。
    got_counts, _ = _counts(target)
    drift = [f'{t}: 還原前備份有 {want_counts[t]}、還原後目標是 {got_counts.get(t)}'
             for t in want_counts
             if want_counts[t] is not None and got_counts.get(t) != want_counts[t]]
    if drift:
        raise RuntimeError('❌ 還原後與「動手前的那份備份」對不上（來源可能中途被改）：'
                           + '; '.join(drift))
    return {'ok': True, 'restored_from': backup_path, 'pre_restore_backup': pre, 'detail': detail2}


def _main():
    # 只在 CLI 進入點接管 stdout；模組被 import 時不可動 sys.stdout（會弄壞匯入方的輸出）
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'backup'
    if cmd == 'backup':
        r = backup()
        print(f"✅ 備份完成：{r['path']}")
        print(f"   大小：{r['size']:,} bytes")
        print(f"   驗證：{r['detail']}")
        print(f"   異地：{r['offsite']}")
        if r['pruned']:
            print(f"   輪替刪除：{len(r['pruned'])} 份")
    elif cmd == 'list':
        s = status()
        print(f"最近備份：{s['last_at']}（{s.get('age_hours')} 小時前）  共 {s['count']} 份  狀態：{s['msg']}")
        for f in sorted(glob.glob(os.path.join(BACKUP_DIR, 'atlas_*.db'))):
            print(f'   {os.path.getsize(f):>12,}  {os.path.basename(f)}')
    elif cmd == 'verify':
        ok, detail = verify(DB, sys.argv[2])
        print(('✅ ' if ok else '❌ ') + detail)
        sys.exit(0 if ok else 1)
    elif cmd == 'restore':
        r = restore(sys.argv[2])
        print(f"✅ 還原完成，來源：{r['restored_from']}")
        print(f"   還原前現況已備份至：{r['pre_restore_backup']}")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == '__main__':
    _main()
