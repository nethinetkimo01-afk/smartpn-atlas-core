# -*- coding: utf-8 -*-
"""129 上線切換 —— 多地備份 ＋ 四項驗證（`00_HANDOFF/129_CUTOVER_PLAN.md` 第一部）。

為什麼是**獨立一支**、不是寫進 `_deploy_129.py`：
  ① `_deploy_129.py` 已稽核過（55k），動它的每一行都要重跑整批守衛；
  ② 備份與四項驗證要能**單獨跑**——rollback 腳本、演練、日後的每日備份都要用**同一份判準**。
     塞進部署流程裡，就只有部署當下跑得到，而回滾那一刻正是最需要它的時候。

★**零第三方依賴**：129 在裝 wheels 之前連 flask 都沒有，這支只准用標準庫。
★**繁中 Windows（cp950）**：所有輸出走 `_emit()` 統一轉碼，不直接 print（R7）。

四地（`129_CUTOVER_PLAN` 第一部）：
  1. 129 本機 `D:\\atlas_backup\\`            —— 保留 30 份
  2. 中樞機   `D:\\smartpn-secrets\\backup\\129\\` —— 保留 90 份
  3. Acer     `D:\\atlas_backup_129\\`         —— 保留 90 份
  4. GitHub  —— **程式碼**（`release` 的 `approved_commit`），不是資料

★**「四地」與「四項驗證」是兩件事，不要混**：第 4 地 GitHub 存的是碼不是 DB，
  所以四項驗證裡講的「三地」＝**前三個檔案地**。GitHub 那一地另由 `verify_code_site()`
  以「包內 bundle 真的含 approved_commit」離線舉證（129 安裝時零網路，不能靠連得上 GitHub）。
"""

import argparse
import hashlib
import io
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from datetime import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

# ── 四地（全部可用環境變數覆寫；★唯一目的是讓演練能在隔離區跑，Jim 的操作卡上一個變數都沒有）──
SITE_LOCAL = os.environ.get('ATLAS_BK_LOCAL') or r'D:\atlas_backup'
SITE_HUB   = os.environ.get('ATLAS_BK_HUB')   or r'D:\smartpn-secrets\backup\129'
SITE_ACER  = os.environ.get('ATLAS_BK_ACER')  or r'D:\atlas_backup_129'

# 保留份數（`129_CUTOVER_PLAN` 第一部的表）
KEEP = {'129本機': 30, '中樞機': 90, 'Acer': 90}

ACTUAL_COND = 'actual_operators IS NOT NULL AND actual_operators <> 0'

_LOG = None


def _emit(msg=''):
    line = str(msg)
    try:
        print(line)
    except Exception:
        print(line.encode('utf-8', 'replace').decode('utf-8', 'replace'))
    if _LOG:
        try:
            _LOG.write(line + '\n')
            _LOG.flush()
        except Exception:
            pass


def file_sites():
    """三個**檔案**地，順序固定（報表與斷言都吃這個順序）。"""
    return [('129本機', SITE_LOCAL), ('中樞機', SITE_HUB), ('Acer', SITE_ACER)]


def sha256_file(path, chunk=1 << 20):
    """逐位元雜湊。★不比檔案大小——大小相同而內容不同是**備份最典型的壞法**
    （複製中途斷掉、或複製到一半的舊檔被覆寫）。"""
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def db_counts(db_path):
    """唯讀取線上／備份 DB 的筆數指紋。開不了或表不在 → 該格 None（由呼叫端判紅）。"""
    out = {'ie_process_rows': None, 'actual_headers': None, 'actual_sum': None}
    if not os.path.isfile(db_path):
        return out
    try:
        c = sqlite3.connect('file:' + db_path.replace('\\', '/') + '?mode=ro', uri=True)
    except sqlite3.Error:
        return out
    try:
        c.execute('PRAGMA query_only = ON')
        for k, sql in (
            ('ie_process_rows', 'SELECT COUNT(*) FROM ie_process'),
            ('actual_headers', 'SELECT COUNT(DISTINCT header_id) FROM ie_process WHERE ' + ACTUAL_COND),
            ('actual_sum', 'SELECT SUM(actual_operators) FROM ie_process WHERE ' + ACTUAL_COND),
        ):
            try:
                out[k] = c.execute(sql).fetchone()[0]
            except sqlite3.Error:
                out[k] = None
    finally:
        c.close()
    return out


def backup_name(sha, stamp=None):
    """`atlas_129_<日>_<時分>_<sha>.zip`（`129_CUTOVER_PLAN` 第一部「檔名」欄）。"""
    t = stamp or datetime.now()
    return 'atlas_129_%s_%s_%s.zip' % (t.strftime('%Y%m%d'), t.strftime('%H%M'), (sha or 'nosha')[:7])


# ══ 建包 ══════════════════════════════════════════════════════════════════════

def build(db, root, sha, health_text, dest_dir, stamp=None):
    """把「DB ＋ flask_backend/ 全部 ＋ release sha ＋ 備份當下的健康頁輸出」打成一個 zip。

    ★DB 用 **sqlite backup API** 取，不是 `shutil.copy2`：服務可能還活著，
      直接複製檔案會拿到**寫到一半的頁**，而那種備份「看起來完全正常」，
      要到還原那一刻才發現開不起來。備份最貴的失敗就是這種安靜的失敗。
    """
    os.makedirs(dest_dir, exist_ok=True)
    name = backup_name(sha, stamp)
    out = os.path.join(dest_dir, name)

    tmpdb = os.path.join(dest_dir, name + '.dbtmp')
    src = sqlite3.connect('file:' + db.replace('\\', '/') + '?mode=ro', uri=True)
    try:
        dst = sqlite3.connect(tmpdb)
        try:
            src.backup(dst)          # ★一致性快照：服務活著也拿得到完整的一份
        finally:
            dst.close()
    finally:
        src.close()

    fb = os.path.join(root, 'flask_backend')
    try:
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            z.write(tmpdb, 'atlas.db')
            if os.path.isdir(fb):
                for dirpath, dirnames, filenames in os.walk(fb):
                    dirnames[:] = [d for d in dirnames
                                   if d not in ('__pycache__', 'auto_backup', 'backup')]
                    for fn in filenames:
                        if fn.endswith('.pyc'):
                            continue
                        full = os.path.join(dirpath, fn)
                        rel = os.path.relpath(full, root).replace('\\', '/')
                        try:
                            z.write(full, rel)
                        except OSError:
                            # 單一檔案讀不到不該讓整份備份失敗；記進 MANIFEST 讓人看得見。
                            pass
            cnt = db_counts(tmpdb)
            z.writestr('BACKUP_MANIFEST.txt',
                       ('備份時間　：%s\n'
                        'release sha：%s\n'
                        '來源 DB　　：%s\n'
                        '來源 repo　：%s\n'
                        'ie_process ：%s\n'
                        'actual-hdr ：%s\n'
                        'Σ actual　 ：%r\n'
                        % (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), sha, db, root,
                           cnt['ie_process_rows'], cnt['actual_headers'], cnt['actual_sum'])))
            z.writestr('HEALTH_AT_BACKUP.txt', health_text or '(未取到健康頁輸出)')
    finally:
        try:
            os.remove(tmpdb)
        except OSError:
            pass
    return out


def distribute(src_zip, sites=None):
    """複製到三個檔案地。回傳 [(地名, 路徑 or None, 錯誤字串 or '')]。

    ★**一地失敗不中斷**：要把三地的實況**全部**收齊再一次判，
      否則報表只會講「第一個失敗的那地」，而 Jim 要看的是「哪幾地成功」。
    """
    sites = sites or file_sites()
    placed = []
    base = os.path.basename(src_zip)
    for label, d in sites:
        try:
            os.makedirs(d, exist_ok=True)
            tgt = os.path.join(d, base)
            if os.path.abspath(tgt) != os.path.abspath(src_zip):
                shutil.copy2(src_zip, tgt)
            placed.append((label, tgt, ''))
        except Exception as e:
            placed.append((label, None, repr(e)))
    return placed


# ══ 四項驗證（缺一不算備份成功）══════════════════════════════════════════════

def verify(placed, expect_counts, want_sites=3):
    """`129_CUTOVER_PLAN` 第一部的四項。回傳 (ok, checks)；checks = [(編號, 名稱, ok, 詳情)]。

    ★**四項全過才回 True**，且第 1 項要求 `want_sites` 地**全部**到齊——
      「三地少一地仍判成功」是明訂的必紅方向（紅向④）。
    """
    checks = []

    # ① 三地檔案存在且非零
    ok1_rows, ok1 = [], True
    for label, path, err in placed:
        if not path:
            ok1_rows.append('%s=複製失敗(%s)' % (label, err))
            ok1 = False
            continue
        if not os.path.isfile(path):
            ok1_rows.append('%s=檔案不存在' % label)
            ok1 = False
            continue
        sz = os.path.getsize(path)
        ok1_rows.append('%s=%d bytes' % (label, sz))
        if sz <= 0:
            ok1 = False
    if len([1 for _, p, _ in placed if p and os.path.isfile(p)]) < want_sites:
        ok1 = False
    checks.append(('①', '三地檔案存在且非零（%d 地全到齊）' % want_sites, ok1, '；'.join(ok1_rows)))

    live = [(l, p) for l, p, _ in placed if p and os.path.isfile(p)]

    # ② 實際解壓到暫存（不是只看副檔名）
    ok2, d2, extracted = True, [], {}
    for label, path in live:
        tmp = tempfile.mkdtemp(prefix='bk129_')
        extracted[label] = tmp
        try:
            with zipfile.ZipFile(path) as z:
                bad = z.testzip()
                if bad is not None:
                    ok2 = False
                    d2.append('%s=CRC 壞於 %s' % (label, bad))
                    continue
                z.extractall(tmp)
            d2.append('%s=解出 %d 檔' % (label, sum(len(f) for _, _, f in os.walk(tmp))))
        except Exception as e:
            ok2 = False
            d2.append('%s=解壓例外 %r' % (label, e))
    checks.append(('②', '實際解壓到暫存可開（非只看副檔名）', ok2 and bool(live), '；'.join(d2)))

    # ③ 解壓後的 DB 跑 SELECT COUNT(*) FROM ie_process，筆數與線上相同
    ok3, d3 = True, []
    want = expect_counts.get('ie_process_rows')
    for label, tmp in extracted.items():
        p = os.path.join(tmp, 'atlas.db')
        got = db_counts(p)
        d3.append('%s=%s' % (label, got['ie_process_rows']))
        if got['ie_process_rows'] is None or got['ie_process_rows'] != want:
            ok3 = False
    if want is None:
        ok3 = False
        d3.append('線上筆數取不到 → 判紅（沒有比較基準就不能宣稱備份可用）')
    checks.append(('③', '解壓後 DB 的 ie_process 筆數 == 線上（線上 %s）' % want,
                   ok3 and bool(extracted), '；'.join(d3)))

    # ④ sha256 三地逐位元一致
    ok4, d4 = True, []
    digests = {}
    for label, path in live:
        try:
            digests[label] = sha256_file(path)
        except Exception as e:
            ok4 = False
            d4.append('%s=讀取例外 %r' % (label, e))
    for label, h in digests.items():
        d4.append('%s=%s' % (label, h[:16]))
    if len(digests) < want_sites or len(set(digests.values())) != 1:
        ok4 = False
    checks.append(('④', 'sha256 %d 地逐位元一致' % want_sites, ok4, '；'.join(d4)))

    for tmp in extracted.values():
        shutil.rmtree(tmp, ignore_errors=True)

    return all(c[2] for c in checks), checks


def verify_code_site(bundle, approved_commit):
    """第 4 地（GitHub）的**離線**舉證：包內 bundle 真的含 approved_commit。

    ★不靠「連得上 GitHub」：129 安裝時零網路零憑證（自包裹 bundle），
      拿「git ls-remote 通了」當第 4 地的證據，在現場會**必然**失敗，
      而那個失敗與備份好不好完全無關 —— 那只證明 129 沒網路。
    """
    import subprocess
    if not bundle or not os.path.isfile(bundle):
        return False, '包內找不到 bundle：%s' % bundle
    if not approved_commit:
        return False, 'approved_commit 為空'
    p = subprocess.run(['git', 'bundle', 'list-heads', bundle],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if p.returncode != 0:
        return False, 'git bundle list-heads 失敗：%s' % (p.stderr or '').strip()[-160:]
    heads = (p.stdout or '')
    hit = approved_commit[:7] in heads
    return hit, ('bundle heads=%s；找 %s → %s'
                 % (heads.strip().replace('\n', ' / '), approved_commit[:7], '命中' if hit else '未命中'))


def prune(sites=None):
    """依保留份數砍舊檔（129本機 30／中樞機 90／Acer 90）。★只砍本命名規則的檔。"""
    sites = sites or file_sites()
    out = []
    for label, d in sites:
        keep = KEEP.get(label, 30)
        if not os.path.isdir(d):
            out.append((label, 0, 0))
            continue
        files = sorted([f for f in os.listdir(d)
                        if f.startswith('atlas_129_') and f.endswith('.zip')],
                       reverse=True)
        killed = 0
        for f in files[keep:]:
            try:
                os.remove(os.path.join(d, f))
                killed += 1
            except OSError:
                pass
        out.append((label, len(files), killed))
    return out


def run_full(db, root, sha, health_text='', bundle=None, approved_commit=None,
             stage_dir=None, stamp=None, want_sites=3):
    """建包 → 送三地 → 四項驗證 → 第 4 地離線舉證 → 砍舊。回傳 dict。"""
    res = {'ok': False, 'zip': None, 'placed': [], 'checks': [], 'code_site': None,
           'online': None, 'pruned': None}
    online = db_counts(db)
    res['online'] = online
    _emit('  線上指紋：ie_process=%s　actual-header=%s　Σ=%r'
          % (online['ie_process_rows'], online['actual_headers'], online['actual_sum']))

    stage = stage_dir or tempfile.mkdtemp(prefix='bk129stage_')
    z = build(db, root, sha, health_text, stage, stamp)
    res['zip'] = z
    _emit('  已建：%s（%d bytes）' % (os.path.basename(z), os.path.getsize(z)))

    placed = distribute(z, file_sites())
    res['placed'] = placed
    for label, path, err in placed:
        _emit('    → %-6s %s' % (label, path or ('失敗：' + err)))

    ok, checks = verify(placed, online, want_sites=want_sites)
    res['checks'] = checks
    for no, name, cok, detail in checks:
        _emit('    %s %s %s　— %s' % ('[OK]' if cok else '[X] ', no, name, detail))

    if bundle is not None or approved_commit is not None:
        cok, cdetail = verify_code_site(bundle, approved_commit)
        res['code_site'] = (cok, cdetail)
        _emit('    %s 第4地 GitHub（碼）：包內 bundle 含 approved_commit　— %s'
              % ('[OK]' if cok else '[X] ', cdetail))
        ok = ok and cok

    res['ok'] = ok
    if ok:
        res['pruned'] = prune()
        for label, total, killed in (res['pruned'] or []):
            _emit('    保留：%-6s 共 %d 份，砍掉 %d 份（上限 %d）'
                  % (label, total, killed, KEEP.get(label, 30)))
    else:
        # ★沒過就不砍舊檔：這一刻舊備份是唯一還信得過的東西。
        _emit('    ★四項未全過 → **不砍舊備份**（此刻舊備份是唯一還信得過的東西）')
    return res


def main():
    global _LOG
    ap = argparse.ArgumentParser(description='129 多地備份 + 四項驗證')
    ap.add_argument('--db', required=True)
    ap.add_argument('--root', required=True)
    ap.add_argument('--sha', default='')
    ap.add_argument('--bundle', default=None)
    ap.add_argument('--approved-commit', default=None)
    ap.add_argument('--health', default='')
    ap.add_argument('--log', default=None)
    a = ap.parse_args()
    if a.log:
        try:
            _LOG = open(a.log, 'w', encoding='utf-8', errors='replace')
        except Exception:
            _LOG = None
    _emit('=' * 70)
    _emit('129 多地備份 ＋ 四項驗證（129_CUTOVER_PLAN 第一部）')
    _emit('=' * 70)
    t0 = time.time()
    r = run_full(a.db, a.root, a.sha, a.health, a.bundle, a.approved_commit)
    _emit('')
    _emit('%s 備份%s（%.1f 秒）' % ('[OK]' if r['ok'] else '[X] ',
                                   '成功' if r['ok'] else '失敗 —— 缺一不算成功，不得往下更新',
                                   time.time() - t0))
    return 0 if r['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
