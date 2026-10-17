# -*- coding: utf-8 -*-
"""test_b1_ops_baseline.py — B1 運維基線批自測 ①～⑧（真跑真斷言）。

主檔 B1 的八條自測，逐條真做：
  ① 排程觸發 → 備份 + 驗份綠
  ② 寫入中備份 integrity ok（線上 DB 邊寫邊備）
  ③ 輪替舊份真刪（日14/週8）
  ④ 一鍵還原 sentinel before == after + 服務真起
  ⑤ 毀一份備份 → 驗份紅 + 告警
  ⑥ 強殺進程 → 看門狗拉起 + 真 HTTP
  ⑦ 模擬重開機 → 自啟成功
  ⑧ 磁碟門檻 → 告警且備份未中斷

★不搜字串：每條都真的建庫、真的殺進程、真的毀檔、真的打 HTTP。
★紅向實證：⑤ 是刻意毀檔要它變紅；抽掉修復必須變紅的原則在 ③⑧ 也用同樣手法。
★全程隔離副本，不碰真庫、不碰 129。

用法：python test_b1_ops_baseline.py
"""
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.abspath(__file__))
BE = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, BE)

PORT = 5844                      # 紅向修理隊 C 埠段 5840-5859(原 5098 不在本隊範圍)
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF   # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def red(name, target, base_row, red_row, mech=None):
    """壞輸入式紅向:觀測值 = 檢查器對好輸入 vs 壞輸入的實際輸出。row = (id, 檢查器 ok, 實際輸出)。"""
    v = RF.judge(name, target, RF.observations([base_row]), [red_row] if red_row else [], mech)
    VERDICTS.append(v)
    print('  ' + v.line(), flush=True)
    return v


def rec(name, ok, detail=''):
    R.append((name, ok))
    print(f'  {"✅ PASS" if ok else "❌ FAIL"} — {name}' + (f'（{detail}）' if detail else ''), flush=True)


def head(t):
    print(f'\n### {t}', flush=True)


def make_db(path, rows=200):
    """建一個可用的隔離庫（schema.sql + MIGRATIONS + 資料），當作「現場的 DB」。"""
    import migrate as m
    conn = sqlite3.connect(path)
    with open(os.path.join(BE, 'schema.sql'), encoding='utf-8') as f:
        conn.executescript(f.read())
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS ie_process (
        id INTEGER PRIMARY KEY AUTOINCREMENT, header_id INTEGER NOT NULL, art TEXT NOT NULL,
        segment TEXT NOT NULL CHECK(segment IN ('cutting','stitching','assembly','stf')),
        zone TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 1, seq INTEGER,
        process_name TEXT, part_name TEXT, tct REAL,
        value_type TEXT CHECK(value_type IN ('formula','manual')),
        formula TEXT, source_sheet TEXT, source_row INTEGER, flag TEXT)""")
    m.apply_all(conn, verbose=False)
    now = datetime.now().isoformat()
    for hid in range(1, 4):
        conn.execute('INSERT INTO ob_header (id, model_name, eolr, run, created_at, updated_at)'
                     ' VALUES (?,?,?,?,?,?)', (hid, f'B1 MODEL {hid}', 120, 1, now, now))
    cols = [r[1] for r in conn.execute('PRAGMA table_info(ie_process)')]
    ao = 'actual_operators' in cols
    for i in range(rows):
        conn.execute(
            'INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, tct'
            + (', actual_operators' if ao else '') + ') VALUES (?,?,?,?,?,?,?' + (',?' if ao else '') + ')',
            (1 + i % 3, 'ART%03d' % (i % 3), 'cutting', 'Z1', i, 'p%d' % i, 1.5)
            + ((round(1.0 + i * 0.01, 2),) if ao else ()))
    conn.commit()
    conn.close()


def http_ok(url, timeout=25):
    deadline = time.time() + timeout
    last = ''
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=4) as r:
                return r.status == 200, f'HTTP {r.status} {r.read().decode("utf-8","replace")[:50]}'
        except Exception as e:
            last = str(e)
        time.sleep(1)
    return False, f'逾時：{last}'


def pids_on_port(port):
    out = subprocess.run(['netstat', '-ano'], capture_output=True,
                         encoding='utf-8', errors='replace').stdout or ''
    pids = set()
    for line in out.splitlines():
        p = line.split()
        if len(p) >= 5 and 'LISTENING' in line and p[1].endswith(':%d' % port):
            try:
                pids.add(int(p[-1]))
            except ValueError:
                pass
    return sorted(pids)


def kill_port(port):
    for pid in pids_on_port(port):
        subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'],
                       capture_output=True, encoding='utf-8', errors='replace')


def main():
    tmp = tempfile.mkdtemp(prefix='b1_')
    db = os.path.join(tmp, 'atlas.db')
    bdir = os.path.join(tmp, 'auto_backup')
    offsite = os.path.join(tmp, 'offsite')
    os.makedirs(bdir, exist_ok=True)
    make_db(db)
    import db_backup as B

    print('=' * 70)
    print('B1 運維基線批自測 ①～⑧（真跑真斷言）')
    print('=' * 70)
    print(f'隔離工作區：{tmp}')

    # ── ① 排程觸發 → 備份 + 驗份綠 ─────────────────────────────────────────
    head('① 排程觸發 → 備份 + 驗份綠')
    # 真的用工作排程器那條路徑：跑 atlas_backup_task.bat 實際會呼叫的 `db_backup.py backup`
    env = dict(os.environ, ATLAS_DB=db, ATLAS_BACKUP_DIR=bdir, ATLAS_BACKUP_OFFSITE=offsite)
    p = subprocess.run([sys.executable, os.path.join(BE, 'db_backup.py'), 'backup'],
                       capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=BE)
    made = [f for f in os.listdir(bdir) if f.endswith('.db')]
    rec('① 排程入口跑完 exit 0', p.returncode == 0, f'rc={p.returncode} {(p.stderr or "")[:60]}')
    rec('① 真的產出一份備份', len(made) == 1, f'{made}')
    if made:
        ok, detail = B.verify(db, os.path.join(bdir, made[0]))
        rec('① 驗份綠（列數==來源 + integrity=ok）', ok, detail[:70])
    # 異地：驗「那份 .db 在、且驗得過」。不可斷言目錄「只有 1 個檔」——WAL 模式下
    # 光是開檔驗證就會生 -wal/-shm 旁檔，數檔案數會假紅。
    off_dbs = [f for f in os.listdir(offsite) if f.endswith('.db')] if os.path.isdir(offsite) else []
    off_ok = len(off_dbs) == 1 and B.verify(db, os.path.join(offsite, off_dbs[0]))[0]
    rec('① 異地副本也產出且驗得過', off_ok, f'{off_dbs}')

    # ── ② 寫入中備份 integrity ok ─────────────────────────────────────────
    head('② 寫入中備份 → integrity ok（線上 DB 邊寫邊備）')
    # ★真的邊寫邊備：另開連線持續 INSERT，同時跑 backup API。
    #   這正是 copy2 會複製到「撕裂檔」的情境，backup API 應該取到一致快照。
    stop_at = time.time() + 3
    res2 = {}

    import threading
    def writer():
        # ★連線一定要在**這個執行緒裡**開：sqlite3 預設 check_same_thread=True，
        #   跨執行緒用會丟 ProgrammingError。第一版把連線開在主執行緒又把例外 except 掉 →
        #   寫入 0 列，於是「寫入中備份」這條在什麼都沒發生的情況下綠燈通過（假綠）。
        #   例外一律記下來，不吞：測試自己壞掉時必須看得見。
        w = sqlite3.connect(db)
        w.execute('PRAGMA journal_mode=WAL')
        i = 0
        try:
            while time.time() < stop_at:
                w.execute('INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, tct)'
                          ' VALUES (1,"ARTW","cutting","Z9",?,?,1.0)', (9000 + i, 'w%d' % i))
                w.commit()
                i += 1
        except Exception as e:
            res2['error'] = repr(e)
        finally:
            w.close()
            res2['written'] = i
    th = threading.Thread(target=writer)
    th.start()
    time.sleep(0.5)
    r2 = B.backup(src=db, dst_dir=bdir, offsite='', keep_days=30)
    th.join()
    written = res2.get('written', 0)
    # 前提斷言：真的有在寫。沒寫到東西的話，這條測的是「靜止的 DB」，不算數。
    rec('② 前提：備份期間 DB 真的正在被寫入', written > 0 and 'error' not in res2,
        f'寫入 {written} 列 {res2.get("error", "")}')
    _, integ = B._counts(r2['path'])
    rec('② 寫入中做的備份 integrity=ok', integ == 'ok', f'integrity={integ}，期間寫入 {written} 列')
    rec('② 該備份打得開且驗得過', B.verify(r2['path'], r2['path'])[0], '自我一致')

    # ── ②b 夾擠語義本身的紅向實證 ────────────────────────────────────────
    head('②b 夾擠斷言 min(pre,post) <= 快照 <= max(pre,post)：正向 + 紅向')
    # ★為什麼非測不可（2026-07-16 稽核 A3 紅指出）：
    #   本批把「快照列數 == 來源當下列數」放寬成區間。放寬之後，「什麼才算壞」那條線
    #   （列數落在區間外）如果從未被測試觸及，這條斷言就可能根本沒在測東西——
    #   ⑤ 的紅是 integrity_check 給的，跟夾擠邏輯無關，區辨不出它有效還是被調成永遠綠燈。
    snap_dir = os.path.join(tmp, 'bracket')
    os.makedirs(snap_dir, exist_ok=True)
    pre_counts, _ = B._counts(db)                      # 快照前的來源列數
    snap = os.path.join(snap_dir, 'atlas_snap.db')
    s = sqlite3.connect('file:' + db.replace(os.sep, '/') + '?mode=ro', uri=True)
    d = sqlite3.connect(snap)
    with d:
        s.backup(d)                                    # 一致性快照（此刻 = pre）
    s.close()
    d.close()
    w2 = sqlite3.connect(db)                           # 快照「之後」再寫入 → post > pre
    w2.executemany('INSERT INTO ie_process (header_id, art, segment, zone, seq, process_name, tct)'
                   ' VALUES (1,"ARTB","cutting","Z8",?,?,1.0)',
                   [(20000 + i, 'b%d' % i) for i in range(37)])
    w2.commit()
    w2.close()
    post_counts, _ = B._counts(db)
    # 前提斷言：pre 與 post 必須真的不同，否則區間退化成相等，測不到夾擠
    rec('②b 前提：pre != post（區間真的有寬度，非退化）',
        pre_counts['ie_process'] != post_counts['ie_process'],
        'pre=%s post=%s' % (pre_counts['ie_process'], post_counts['ie_process']))
    ok_in, det_in = B.verify_snapshot(snap, pre_counts, post_counts)
    rec('②b 正向：快照落在區間內 → 綠', ok_in,
        '快照=%s 區間=[%s, %s]' % (B._counts(snap)[0]['ie_process'],
                                   pre_counts['ie_process'], post_counts['ie_process']))
    # 紅向：把快照的列數弄到區間外（模擬「複製到別份庫/資料被截掉」）——
    # 這種壞法 integrity_check 抓不到（檔案結構完好），只有夾擠抓得到。
    bad_snap = os.path.join(snap_dir, 'atlas_out_of_range.db')
    shutil.copy2(snap, bad_snap)
    bs = sqlite3.connect(bad_snap)
    _cur = bs.execute('DELETE FROM ie_process WHERE id IN (SELECT id FROM ie_process LIMIT 60)')
    _deleted = _cur.rowcount
    bs.commit()
    integ_bad = bs.execute('PRAGMA integrity_check(1)').fetchone()[0]
    bs.close()
    out_n = B._counts(bad_snap)[0]['ie_process']
    ok_out, det_out = B.verify_snapshot(bad_snap, pre_counts, post_counts)
    rec('②b 對照：該壞備份的 integrity 仍是 ok（integrity_check 抓不到這種壞）',
        integ_bad == 'ok', 'integrity=%s' % integ_bad)
    rec('②b 紅向：快照落在區間外 → 必須紅（證明夾擠不是裝飾）', not ok_out,
        '快照=%s 區間=[%s, %s] → %s' % (out_n, pre_counts['ie_process'],
                                        post_counts['ie_process'], det_out[:44]))
    red('②b 快照刪 60 列落到區間外', '②b-verify_snapshot',
        ('②b-verify_snapshot', ok_in, (ok_in, B._counts(snap)[0]['ie_process'], det_in)),
        ('②b-verify_snapshot', ok_out, (ok_out, out_n, det_out)),
        None if _deleted == 60 else '破壞沒下成功:DELETE 只刪了 %s 列(要 60)' % _deleted)

    # ── ③ 輪替舊份真刪（日14/週8）──────────────────────────────────────────
    head('③ 輪替舊份真刪（日14/週8）')
    rdir = os.path.join(tmp, 'rot')
    os.makedirs(rdir, exist_ok=True)
    now = datetime.now()
    # 造 120 天、每天一份的假備份，靠 mtime 決定年紀
    for d in range(120):
        f = os.path.join(rdir, 'atlas_%s.db' % (now - timedelta(days=d)).strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(r2['path'], f)
        ts = (now - timedelta(days=d)).timestamp()
        os.utime(f, (ts, ts))
    before = len(os.listdir(rdir))
    removed = B.prune_gfs(rdir, keep_daily=14, keep_weekly=8)
    left = sorted(os.listdir(rdir))
    ages = sorted((now - datetime.fromtimestamp(os.path.getmtime(os.path.join(rdir, f)))).days
                  for f in left)
    daily_kept = [a for a in ages if a < 14]
    weekly_kept = [a for a in ages if a >= 14]
    rec('③ 舊份真的被刪掉（不是只在報告裡說刪）', len(removed) > 0 and len(left) < before,
        f'{before} 份 → {len(left)} 份，刪 {len(removed)}')
    rec('③ 近 14 天全留（每天一份）', len(daily_kept) == 14, f'{len(daily_kept)} 份')
    rec('③ 再往前只留 8 週各一份', len(weekly_kept) == 8, f'{len(weekly_kept)} 份，年紀={weekly_kept}')
    rec('③ 最舊保留份 ≈ 10 週前（回溯深度真的變深）', max(ages) >= 60, f'最舊 {max(ages)} 天')

    # ── ⑤ 毀一份備份 → 驗份紅 + 告警（紅向實證，先做以便 ④ 用乾淨環境）────
    head('⑤ 毀一份備份 → 驗份紅 + 告警（紅向實證）')
    victim = os.path.join(bdir, made[0])
    # ★驗一份「存放中的備份」只能驗它自己（能開、integrity ok、列數自洽）——
    #   不能拿它去比對當下的線上 DB：DB 早就往前跑了（② 期間就寫進 828 列），
    #   比出來的差異是「時間過去了」，不是「備份壞了」。這正是 verify_snapshot 那個 bug 的同一面。
    good_ok, good_detail = B.verify(victim, victim)
    rec('⑤ 毀損前驗份是綠的（對照組）', good_ok, f'自我一致 {good_detail[:40]}')
    st0 = B.status(dst_dir=bdir, offsite='')      # 紅向框架:毀損前的 status 告警(正向觀測值)
    # ★用「截斷」當毀損法，因為那才是現場真的會發生的壞法：磁碟寫滿/拔電導致寫到一半。
    #   第一版寫 garbage 到 offset 1024 → 驗份沒變紅，查了才知道那裡是 page1 的**未使用空隙**，
    #   SQLite 根本不讀它，integrity_check 當然不會抱怨。實測各種壞法的結果：
    #     garbage@1024(頁1空隙)=MISSED／garbage@資料頁=CAUGHT／截斷=CAUGHT／檔頭歸零=CAUGHT
    #   ＝驗份對真實壞法有效，是我第一版挑錯了毀損方式。（純空隙位元腐蝕測不到，
    #     那要靠 checksum，非本批範圍——已在 STATUS 記為已知極限。）
    size = os.path.getsize(victim)
    os.truncate(victim, size // 2)
    bad_ok, bad_detail = B.verify(victim, victim)
    rec('⑤ 毀損後（截斷一半）驗份變紅', not bad_ok, bad_detail[:60])
    red('⑤ 備份截斷一半', '⑤-verify', ('⑤-verify', good_ok, (good_ok, good_detail)), ('⑤-verify', bad_ok, (bad_ok, bad_detail)),
        None if os.path.getsize(victim) == size // 2 and size // 2 < size else '破壞沒下成功:截斷後大小沒變')
    # 再驗一種：資料頁被寫髒
    victim2 = victim + '.g'
    # 紅向修理(第一段 預防一):原本取 listdir 第一個 .db,而那一個正好是上面剛截斷的 victim
    #   → 寫髒前的「正向」就已經打不開(⑤-verify-dirty 正向就紅,測試自己的取檔錯誤,不是產品問題)。
    #   改成排除 victim,取一份完好的備份當寫髒對象;並斷言前提:寫髒前驗份是綠的。
    _good_src = [f for f in sorted(os.listdir(bdir)) if f.endswith('.db') and os.path.join(bdir, f) != victim]
    rec('⑤ 前提：寫髒對象取自一份未被截斷的備份', bool(_good_src), f'{_good_src}')
    shutil.copy2(os.path.join(bdir, _good_src[0]), victim2)
    good2_ok, good2_detail = B.verify(victim2, victim2)      # 紅向框架:寫髒前先取正向觀測值
    _b0 = open(victim2, 'rb').read()
    with open(victim2, 'r+b') as f:
        f.seek(8192)
        f.write(b'\xde\xad\xbe\xef' * 256)
    _b1 = open(victim2, 'rb').read()
    bad2_ok, bad2_detail = B.verify(victim2, victim2)
    rec('⑤ 寫髒前驗份是綠的（對照組）', good2_ok, good2_detail[:50])
    rec('⑤ 毀損後（資料頁寫髒）驗份也變紅', not bad2_ok, bad2_detail[:50])
    red('⑤ 資料頁寫髒', '⑤-verify-dirty', ('⑤-verify-dirty', good2_ok, (good2_ok, good2_detail)),
        ('⑤-verify-dirty', bad2_ok, (bad2_ok, bad2_detail)),
        None if (len(_b0) >= 8192 + 1024 and len(_b1) == len(_b0) and _b1 != _b0) else '破壞沒下成功:資料頁沒被寫髒(檔太小或內容沒變)')
    os.remove(victim2)
    st = B.status(dst_dir=bdir, offsite='')
    # 紅向修理(第一段 預防一):offsite='' 時 status 本來就固定吐「異地備份未設定」(db_backup.py status() 第 367-368 行),
    #   那條與「備份壞了」無關;原本拿 len(alerts)==0 當被測斷言 → 正向就紅,而 rec 只看 len>0 → 不毀也會綠(不敏感)。
    #   被測行為是「最近一份備份壞了 → 冒告警」,觀測值改成扣掉那條固定的異地設定告警後的清單(判準更嚴,不是放寬)。
    _OFFSITE_UNSET = '異地備份未設定，資料有全損風險'
    _a0 = [a for a in st0['alerts'] if a != _OFFSITE_UNSET]
    _a1 = [a for a in st['alerts'] if a != _OFFSITE_UNSET]
    rec('⑤ 毀損前 status 沒有備份相關告警（對照組）', not _a0, f'{_a0[:2]}')
    rec('⑤ status 冒出告警（manager 頁看得到紅字）', len(_a1) > 0, f'{_a1[:2]}')
    red('⑤ 備份截斷 → status 告警', '⑤-status', ('⑤-status', len(_a0) == 0, _a0),
        ('⑤-status', len(_a1) == 0, _a1))
    os.remove(victim)

    # ── ⑧ 磁碟門檻 → 告警且備份未中斷 ────────────────────────────────────
    head('⑧ 磁碟門檻 → 告警且備份未中斷')
    # 把門檻設成「比現有可用空間還大」→ 必然觸發低空間路徑（不需真的塞爆磁碟）
    free_gb = shutil.disk_usage(bdir).free / (1024 ** 3)
    huge = free_gb + 1000
    d8 = B.disk_check(bdir, min_free_gb=huge, src=db)
    rec('⑧ 磁碟門檻偵測到不足', d8['low'], d8['msg'])
    d8_0 = B.disk_check(bdir, min_free_gb=0.0, src=db)     # 紅向框架:門檻 0(好輸入)的正向觀測值
    red('⑧ 門檻設成比可用空間大', '⑧-disk_check', ('⑧-disk_check', not d8_0['low'], (d8_0['low'], d8_0['msg'])),
        ('⑧-disk_check', not d8['low'], (d8['low'], d8['msg'])))
    n_before = len([f for f in os.listdir(bdir) if f.endswith('.db')])
    r8 = B.backup(src=db, dst_dir=bdir, offsite='', keep_days=30, )
    n_after = len([f for f in os.listdir(bdir) if f.endswith('.db')])
    rec('⑧ 空間不足時備份仍照跑（沒有因為告警而停備）', r8['ok'] and n_after >= n_before,
        f'{n_before} → {n_after} 份，備份 ok={r8["ok"]}')
    st8 = B.status(dst_dir=bdir, offsite='')
    # status 用設定值門檻（預設 2GB），此處直接驗 disk_check 有進到 status 結果
    rec('⑧ status 帶出磁碟資訊供管理頁顯示', 'disk' in st8 and 'free_gb' in (st8.get('disk') or {}),
        f'{st8.get("disk", {}).get("msg", "")[:50]}')

    # ── ④ 一鍵還原 sentinel before == after + 服務真起 ───────────────────
    head('④ 一鍵還原 sentinel before == after + 服務真起')
    # sentinel：還原前寫一筆可辨識資料 → 備份 → 破壞 → 還原 → 該筆必須回來
    c = sqlite3.connect(db)
    c.execute('INSERT INTO ob_header (id, model_name, eolr, run, created_at, updated_at)'
              ' VALUES (?,?,?,?,?,?)', (999, 'SENTINEL_B1', 60, 1, 'x', 'x'))
    c.commit()
    before_sent = c.execute('SELECT model_name, eolr FROM ob_header WHERE id=999').fetchone()
    c.close()
    r4 = B.backup(src=db, dst_dir=bdir, offsite='', keep_days=30)
    c = sqlite3.connect(db)
    c.execute('DELETE FROM ob_header WHERE id=999')     # 模擬誤刪
    c.commit()
    gone = c.execute('SELECT COUNT(*) FROM ob_header WHERE id=999').fetchone()[0]
    c.close()
    rec('④ 模擬誤刪：sentinel 真的不見了（對照組）', gone == 0, 'DELETE 生效')
    n_pre = len([f for f in os.listdir(bdir) if f.endswith('.db')])
    rr = B.restore(r4['path'], target=db, backup_dir=bdir)
    c = sqlite3.connect(db)
    after_sent = c.execute('SELECT model_name, eolr FROM ob_header WHERE id=999').fetchone()
    c.close()
    rec('④ 還原後 sentinel before == after', before_sent == after_sent,
        f'before={before_sent} after={after_sent}')
    # 還原前先備當下：restore 回傳 pre_restore_backup，且該檔真的在、真的打得開。
    # ★驗檔案真的存在且可讀，不只驗它回報了一個路徑——回報路徑不等於檔案真的在。
    pre_path = rr.get('pre_restore_backup')
    pre_exists = bool(pre_path) and os.path.isfile(pre_path)
    pre_readable = pre_exists and B.verify(pre_path, pre_path)[0]
    rec('④ 還原前有先備當下（留退路）且該備份可讀',
        pre_readable and len([f for f in os.listdir(bdir) if f.endswith('.db')]) > n_pre,
        f'{os.path.basename(pre_path) if pre_path else "無"}')
    # ★釘住 2026-07-16 抓到的真 bug：備份檔名是秒解析度，還原若發生在備份的同一秒內，
    #   保命備份會用同一個檔名覆蓋掉「正要還原的那份」→ restore 把誤刪後的狀態複製回去，
    #   卻回報成功（verify 比對的兩個檔案已是同一份）。安靜地毀資料 + 毀退路。
    #   本測試的 backup→restore 本來就在同一秒內發生，正是那個情境；沒有這條斷言，
    #   下次時序一變（多一支 migration 就夠）它會再溜回來。
    rec('④ 保命備份沒有蓋掉來源備份（同秒撞名 → 檔名須唯一）',
        pre_path and os.path.abspath(pre_path) != os.path.abspath(r4['path']),
        '來源=%s / 保命=%s' % (os.path.basename(r4['path']),
                              os.path.basename(pre_path) if pre_path else '無'))
    kill_port(PORT)
    env4 = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(PORT), SKIP_SCHEMA_GUARD='1')
    proc = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')], cwd=BE, env=env4,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok4, d4 = http_ok(f'http://127.0.0.1:{PORT}/api/health')
    rec('④ 還原後服務真的起得來（真 HTTP）', ok4, d4)

    # ── ⑥ 強殺進程 → 看門狗拉起 + 真 HTTP ────────────────────────────────
    head('⑥ 強殺進程 → 看門狗拉起 + 真 HTTP')
    victim_pids = pids_on_port(PORT)
    kill_port(PORT)
    time.sleep(2)
    dead_ok, _ = http_ok(f'http://127.0.0.1:{PORT}/api/health', timeout=3)
    rec('⑥ 強殺後服務真的死了（對照組）', not dead_ok, f'殺掉 pid={victim_pids}')
    envw = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(PORT), SKIP_SCHEMA_GUARD='1',
                ATLAS_WATCHDOG_INTERVAL='2')
    wd = subprocess.Popen([sys.executable, os.path.join(BE, 'watchdog.py')], cwd=BE, env=envw,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    up_ok, up_d = http_ok(f'http://127.0.0.1:{PORT}/api/health', timeout=40)
    rec('⑥ 看門狗把服務拉回來 + 真 HTTP 200', up_ok, up_d)
    sfile = os.path.join(BE, 'watchdog_status.json')
    stt = json.load(open(sfile, encoding='utf-8')) if os.path.isfile(sfile) else {}
    rec('⑥ 看門狗寫狀態檔（看得到它還活著）', stt.get('state') in ('watching', 'restarting'),
        f'state={stt.get("state")}')
    try:
        wd.terminate()
    except Exception:
        pass
    kill_port(PORT)

    # ── ⑥b 重啟失敗不無限重試 ────────────────────────────────────────────
    head('⑥b 重啟失敗 → 不無限重試 + 寫狀態檔')
    import watchdog as W
    W.PORT = 5845                       # 沒有人會起來的 port(本隊埠段)
    W.INTERVAL = 0
    W.MAX_FAILS = 3
    W.SERVE_PY = os.path.join(tmp, 'never_starts.py')
    with open(W.SERVE_PY, 'w') as f:
        f.write('import sys; sys.exit(3)\n')   # 模擬守門擋下的 exit 3
    W.STATUS_FILE = os.path.join(tmp, 'wd_status.json')
    W.BOOT_LOG = os.path.join(tmp, 'boot.log')
    W._fails = 0
    W.main_loop(max_iterations=6)
    stt2 = json.load(open(W.STATUS_FILE, encoding='utf-8'))
    rec('⑥b 連續失敗達上限後停止重試', stt2['state'] == 'giving_up', f'state={stt2["state"]} fails={stt2["fails"]}')
    rec('⑥b 沒有無限重試（重試次數收斂在上限）', stt2['fails'] <= W.MAX_FAILS + 1,
        f'fails={stt2["fails"]}（上限 {W.MAX_FAILS}）')
    rec('⑥b 狀態檔講清楚原因給人看', 'giving_up' == stt2['state'] and len(stt2['detail']) > 10,
        stt2['detail'][:60])

    # ── ⑦ 模擬重開機 → 自啟成功 ──────────────────────────────────────────
    head('⑦ 模擬重開機 → 自啟成功')
    # 真跑 start.bat 走的那條路（serve.py + watchdog），驗「開機後服務自己起來」。
    # 註冊排程本身需管理員權限，故此處驗的是「排程要跑的那條命令真的能把系統帶起來」，
    # 排程註冊指令另以 schtasks /query 形式在 STATUS 註明由 Jim 在 129 執行一次。
    kill_port(PORT)
    time.sleep(1)
    boot = subprocess.Popen([sys.executable, os.path.join(BE, 'serve.py')], cwd=BE, env=env4,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ok7, d7 = http_ok(f'http://127.0.0.1:{PORT}/api/health', timeout=30)
    rec('⑦ 開機自啟命令能把服務帶起來（真 HTTP）', ok7, d7)
    setup = os.path.join(BE, 'setup_task.bat')
    has_onstart = os.path.isfile(setup) and 'ONSTART' in open(setup, encoding='utf-8', errors='replace').read()
    rec('⑦ 開機自啟排程註冊檔存在且用 ONSTART', has_onstart, 'setup_task.bat /SC ONSTART')
    try:
        boot.terminate()
        proc.terminate()
    except Exception:
        pass
    kill_port(PORT)

    # ── log rotation ─────────────────────────────────────────────────────
    head('★ log rotation（B1-C：log 不會無限長大）')
    lg = os.path.join(tmp, 'x.log')
    with open(lg, 'w') as f:
        f.write('A' * 2000)
    rotated = W.rotate_log(lg, max_bytes=1000, keep=2)
    rec('log 超過門檻會輪替', rotated and os.path.isfile(lg + '.1'), f'產生 {os.path.basename(lg)}.1')
    with open(lg, 'w') as f:
        f.write('B' * 10)
    rec('log 未超過門檻不動它', not W.rotate_log(lg, max_bytes=1000, keep=2), '小檔不輪替')

    shutil.rmtree(tmp, ignore_errors=True)
    npass = sum(1 for _, ok in R if ok)
    print('\n' + '=' * 70)
    print(f'  B1 自測：{npass} PASS / {len(R) - npass} FAIL / {len(R)} 項')
    print('紅向框架:' + RF.summary(VERDICTS))
    print('=' * 70)
    return 0 if (npass == len(R) and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
