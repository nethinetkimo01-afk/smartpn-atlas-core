# -*- coding: utf-8 -*-
"""夜間工單第 9 項:開發機硬碟備份保留上限。
  規則(工單 9;★規格 `20261009開發站備份與C流水號` 條 12 寫的是「最近 10 份」,工單寫「最近 30 份」——兩者不同,
        工單較新且較保守,預設 30;--keep 可改。這個出入已列規格缺,等中樞定):
    · 自動備份(atlas_YYYYMMDD_HHMMSS.db)只留【最近 N 份】;
    · ★每個驗收批動工前那一份【永久】:檔名帶「動工前 / 匯入前 / 第N批」(first_boot_第N批_*.db)的一律不動;
    · 超過的 → 壓成 zip 放進 DC\\9_歸檔\\開發機備份\\,★zip 讀回驗證(逐檔 sha256 與原檔相同)過了才刪原檔;驗證不過:原檔留著、zip 刪掉重來,回報。
    · 同名的 -shm / -wal 小檔跟著它的 .db 一起處理。
  預設只報告(dry-run);--apply 才動。--selftest 在暫存夾造資料驗證:超量會壓、驗證壞了不刪、永久那份不動。
用法:python tools\\prune_dev_backups.py [--dir 備份夾 ...] [--keep 30] [--archive 歸檔夾] [--apply] | --selftest"""
import argparse, hashlib, os, re, shutil, sys, tempfile, time, zipfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DEFAULT_DIRS = [r'D:\smartpn-mp-model-wt\flask_backend\data\auto_backup', r'D:\smartpn-station\backup\每日備份']
DEFAULT_ARCHIVE = r'D:\smartpn-datacenter\DC\9_歸檔\開發機備份'
AUTO = re.compile(r'^(atlas_\d{8}_\d{6})\.db$')
PERMA = re.compile(r'(動工前|匯入前|第\d+批|before|pre_)')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def plan(d, keep):
    """回 (留下的, 超過要歸檔的 [(db, [附屬檔])], 永久的)。"""
    names = sorted(os.listdir(d))
    autos = [n for n in names if AUTO.match(n) and not PERMA.search(n)]
    perma = [n for n in names if n.endswith('.db') and PERMA.search(n)]
    autos.sort(key=lambda n: AUTO.match(n).group(1))            # 檔名帶時間戳,字串序 = 時間序
    over = autos[:-keep] if keep > 0 and len(autos) > keep else []
    keepers = autos[len(over):]
    out = []
    for n in over:
        stem = n[:-3]
        side = [x for x in names if x in (stem + '.db-shm', stem + '.db-wal')]
        out.append((n, side))
    return keepers, out, perma


def archive(d, items, dest, apply):
    stamp = time.strftime('%Y%m%d_%H%M%S')
    label = re.sub(r'[^0-9A-Za-z_一-鿿]+', '_', d.strip('\\/'))[-50:].strip('_')       # 由備份夾路徑造名,看得出是哪一夾
    zp = os.path.join(dest, '%s_%s.zip' % (label, stamp))
    files = [f for db, side in items for f in [db] + side]
    if not apply:
        return zp, files, None                      # dry-run:不建任何夾、不寫任何檔
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(os.path.join(d, f), f)
    # 驗證:zip 自己沒壞 + 每個檔解出來的 sha256 與原檔相同
    ok = True
    with zipfile.ZipFile(zp) as z:
        if z.testzip() is not None:
            ok = False
        for f in files:
            try:
                with z.open(f) as fh:
                    h = hashlib.sha256()
                    for b in iter(lambda: fh.read(1 << 20), b''):
                        h.update(b)
                if h.hexdigest() != sha(os.path.join(d, f)):
                    ok = False
            except KeyError:
                ok = False
    if not ok:
        os.remove(zp)
        return zp, files, False
    for f in files:
        os.remove(os.path.join(d, f))
    return zp, files, True


def run(dirs, keep, dest, apply):
    res = []
    for d in dirs:
        if not os.path.isdir(d):
            print('(不存在,略過)', d)
            continue
        keepers, over, perma = plan(d, keep)
        print('夾 %s:自動備份 %d 份(留 %d、超過 %d)、永久(動工前/匯入前/第N批)%d 份' % (d, len(keepers) + len(over), len(keepers), len(over), len(perma)))
        if over:
            zp, files, ok = archive(d, over, dest, apply)
            print('   %s %d 個檔 → %s %s' % ('歸檔' if apply else '將歸檔(dry-run)', len(files), zp, '' if ok is None else ('驗證過,已刪原檔' if ok else '★驗證不過,原檔保留、zip 已刪')))
        res.append((d, len(keepers), len(over), len(perma)))
    return res


def selftest():
    tmp = tempfile.mkdtemp(prefix='prune_')
    ok_all = True

    def ck(n, c, g=''):
        nonlocal ok_all
        ok_all &= bool(c)
        print(('✓ ' if c else '✗ ') + n + ('' if c else '   ← ' + str(g)))
    d = os.path.join(tmp, 'auto_backup'); os.makedirs(d)
    for i in range(35):
        stem = 'atlas_202610%02d_%06d' % (1 + i % 28, 100000 + i)
        open(os.path.join(d, stem + '.db'), 'wb').write(os.urandom(1000 + i))
        open(os.path.join(d, stem + '.db-wal'), 'wb').write(b'')
    for n in ('first_boot_第12批_20261009_120000.db', '20261009_1655_匯入前_批_stf.db'):
        open(os.path.join(d, n), 'wb').write(b'perma')
    keepers, over, perma = plan(d, 30)
    ck('S1 35 份自動備份、保留 30 ⇒ 超過 5 份,永久的 2 份不算進去', len(keepers) == 30 and len(over) == 5 and len(perma) == 2, (len(keepers), len(over), len(perma)))
    ck('S2 超過的是最舊的 5 份', [o[0] for o in over] == sorted(o[0] for o in over) and all(o[0] < keepers[0] for o in over), over)
    dest = os.path.join(tmp, 'arch')
    run([d], 30, dest, False)
    ck('S3 dry-run 不動任何檔', len(os.listdir(d)) == 35 * 2 + 2 and not os.path.exists(dest))
    run([d], 30, dest, True)
    left = os.listdir(d)
    zs = [f for f in os.listdir(dest)] if os.path.exists(dest) else []
    ck('S4 --apply:原檔剩 30 份(+30 個 wal)+ 永久 2 份,zip 1 個', len([x for x in left if x.endswith('.db') and AUTO.match(x)]) == 30 and len(left) == 62 and len(zs) == 1, (len(left), zs))
    ck('S5 永久那兩份還在', 'first_boot_第12批_20261009_120000.db' in left and '20261009_1655_匯入前_批_stf.db' in left)
    with zipfile.ZipFile(os.path.join(dest, zs[0])) as z:
        ck('S6 zip 裡有 5 個 .db + 5 個 -wal 且 testzip 乾淨', len(z.namelist()) == 10 and z.testzip() is None, z.namelist())
    # 紅向:驗證壞了不得刪原檔(讓 sha() 在驗證時看到不同內容:壓完後在 archive 內動手腳——用 monkeypatch 讓 zip 寫入壞資料)
    d2 = os.path.join(tmp, 'auto2'); os.makedirs(d2)
    for i in range(33):
        open(os.path.join(d2, 'atlas_20261001_%06d.db' % (100000 + i)), 'wb').write(os.urandom(500))
    real_write = zipfile.ZipFile.write

    def bad_write(self, filename, arcname=None, *a, **k):
        data = open(filename, 'rb').read()
        self.writestr(arcname or os.path.basename(filename), data[:-1] + bytes([(data[-1] + 1) % 256]))      # 寫進 zip 的內容與原檔差一個位元組
    zipfile.ZipFile.write = bad_write
    try:
        before = sorted(os.listdir(d2))
        zp, files, okk = archive(d2, plan(d2, 30)[1], os.path.join(tmp, 'arch2'), True)
    finally:
        zipfile.ZipFile.write = real_write
    ck('S7 紅向:zip 內容與原檔不同 ⇒ 驗證不過、★原檔一個都不刪、壞 zip 已刪', okk is False and sorted(os.listdir(d2)) == before and not os.path.exists(zp), (okk, len(os.listdir(d2))))
    shutil.rmtree(tmp, ignore_errors=True)
    print('自驗:%s' % ('全過' if ok_all else '有紅'))
    return 0 if ok_all else 1


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', action='append')
    ap.add_argument('--keep', type=int, default=30)
    ap.add_argument('--archive', default=DEFAULT_ARCHIVE)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    run(a.dir or DEFAULT_DIRS, a.keep, a.archive, a.apply)
