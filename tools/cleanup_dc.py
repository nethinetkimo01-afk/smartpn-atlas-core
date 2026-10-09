# -*- coding: utf-8 -*-
"""資料中心待刪清理(中樞裁 2026-10-09,不再問 Jim):清單 DC\\9_歸檔\\待刪清單_20261008.csv。
  步驟:① 逐檔分類 ② 壓成 zip(DC\\9_歸檔\\待刪_20261009.zip) ③ 驗證 zip 開得起來、檔數對得上、每檔大小與 CRC 對得上 ④ ★驗證過才刪原檔 ⑤ 回報
  ★六種一律不刪(即使在清單上):
     a 規格書與修正單(1_規格 底下任何東西)   b Jim 給的原始檔(xlsx/docx/pdf 等)  c 真實工廠資料(內容含真鞋型/真 ART 料號形狀)
     d 驗收記錄、對帳結果、自檢報告、截圖證據   e 任何日誌   f 資料庫備份(及 git 備份、備份檔)
  ★有任何一檔分不出屬不屬於這六種 → 歸「不刪」,不賭。
  只刪【有明確理由】的:重複副本(內容與另一個留著的檔位元組相同)、可重新產生的快取、確定的暫存檔。
  用法: python tools\\cleanup_dc.py [--apply]     (不加 --apply = 只分類、出報告,不動任何檔)"""
import csv, os, re, sys, hashlib, zipfile, collections, time, argparse, io
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ap = argparse.ArgumentParser(); ap.add_argument('--apply', action='store_true'); a = ap.parse_args()
DC = r'D:\smartpn-datacenter\DC'
LIST = os.path.join(DC, '9_歸檔', '待刪清單_20261008.csv')
OUTCSV = os.path.join(DC, '9_歸檔', '待刪分類_20261009.csv')
ZIP = os.path.join(DC, '9_歸檔', '待刪_20261009.zip')
VOC = [l.strip() for l in open(r'D:\smartpn-secrets\leak_vocab.txt', encoding='utf-8-sig') if l.strip() and not l.startswith('#') and len(l.strip()) >= 4]
VOCL = [v.lower() for v in VOC]
ART = re.compile(r'(?<![A-Za-z0-9])[A-Z]{2}\d{4}(?![A-Za-z0-9])')
TEXT_EXT = {'.md', '.txt', '.json', '.csv', '.html', '.py', '.js', '.bat', '.ps1', '.out', '.log', '.xml', '.cmd', '.tsv', '.sql', '.sample', '.cfg', '.ini', '.svg'}
KEEP_D = re.compile(r'實得|驗收|對帳|自檢|selfcheck|check|報告|report|紅向|量表|證據|截圖|shots|screenshot|實測|baseline|基準|比對|compare|diff|result|結果|verify|驗證|probe|探針|sim|test|gate|紅|證明', re.I)
KEEP_BK = re.compile(r'備份|backup|\.bak|改前|刀前|跑前|破壞前|砍之前|_orig|orig_|before|_red_|\.bundle|\.git__|\.git_', re.I)
KEEP_LOG = re.compile(r'log|watchdog|activity|edit_log|\.out$', re.I)
KEEP_B_EXT = {'.xlsx', '.xls', '.xlsm', '.docx', '.doc', '.pdf', '.pptx', '.ppt', '.jpg', '.jpeg', '.heic'}
KEEP_F_EXT = {'.db', '.db-wal', '.db-shm', '.bak', '.bak-wal', '.bak-shm', '.sqlite', '.sqlite3', '.bundle'}
TEMP = re.compile(r'(^|[_\-\.])(tmp|temp)([_\-\.\d]|$)|\.tmp$|~$', re.I)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


rows = list(csv.DictReader(open(LIST, encoding='utf-8-sig')))
files = [r for r in rows if os.path.isfile(r['路徑'])]
print('清單 %d 列;實際還在的檔 %d' % (len(rows), len(files)))
inlist = {os.path.normcase(r['路徑']) for r in files}
# 「留著的檔」母體:整個 DC 與工作樹裡的檔,只用來判重複(算雜湊要掃一次,太大的略過)
print('建立「留著的檔」雜湊表(只掃 DC 底下 ≤ 20 MB 的檔,略過清單內的檔)…')
t0 = time.time()
size_idx = collections.defaultdict(list)
for dp, dn, fn in os.walk(DC):
    dn[:] = [d for d in dn if d not in ('4_參考',) or True]
    for f in fn:
        p = os.path.join(dp, f)
        if os.path.normcase(p) in inlist or p == ZIP:
            continue
        try:
            sz = os.path.getsize(p)
        except OSError:
            continue
        if 0 < sz <= 20 * 1024 * 1024:
            size_idx[sz].append(p)
print('  留著的檔依大小分組 %d 組(%.0f 秒)' % (len(size_idx), time.time() - t0))
kept_hash = {}


def kept_has(p, sz):
    """同大小的留著的檔裡有沒有位元組相同的(回路徑或 None)。只對同大小的算雜湊。"""
    cands = size_idx.get(sz) or []
    if not cands:
        return None
    h = sha(p)
    for c in cands:
        if c not in kept_hash:
            try: kept_hash[c] = sha(c)
            except OSError: kept_hash[c] = None
        if kept_hash[c] == h:
            return c
    return None


def text_of(p, sz):
    if os.path.splitext(p)[1].lower() not in TEXT_EXT or sz > 8 * 1024 * 1024:
        return None
    try:
        return open(p, 'rb').read().decode('utf-8', 'ignore')
    except OSError:
        return None


out = []   # (path, size, 'keep'|'delete', category, reason)
seen_hash = {}
for r in sorted(files, key=lambda x: x['路徑']):
    p = r['路徑']; sz = os.path.getsize(p); low = p.lower(); name = os.path.basename(p); ext = os.path.splitext(name)[1].lower()
    cat = reason = None
    if '\\1_規格\\' in p:
        cat, reason = 'keep', 'a 規格書與修正單'
    elif ext in KEEP_B_EXT:
        cat, reason = 'keep', 'b 原始檔類(xlsx/docx/pdf/圖檔等)'
    elif ext in KEEP_F_EXT or KEEP_BK.search(name) or '\\.git' in low or name.startswith('.git'):
        cat, reason = 'keep', 'f 資料庫/程式備份'
    elif KEEP_LOG.search(name) and ext in ('.log', '.out', '.txt', '.json', '.md', ''):
        cat, reason = 'keep', 'e 日誌'
    elif KEEP_D.search(name) or ext == '.png':
        cat, reason = 'keep', 'd 驗收/對帳/自檢/證據'
    else:
        t = text_of(p, sz)
        if t is not None:
            tl = t.lower()
            if ART.search(t) or any(v in tl for v in VOCL):
                cat, reason = 'keep', 'c 內容含真鞋型或真 ART 料號形狀'
    if cat is None:
        # 有明確刪除理由才刪
        if sz == 0:
            cat, reason = 'delete', '空檔(0 位元組),沒有內容可留'
        elif TEMP.search(name):
            cat, reason = 'delete', '確定的暫存檔(檔名是 tmp/temp)'
        else:
            dup = kept_has(p, sz) if sz <= 20 * 1024 * 1024 else None
            if dup:
                cat, reason = 'delete', '重複副本:與留著的 %s 位元組相同' % os.path.relpath(dup, DC)
            else:
                h = sha(p) if sz <= 20 * 1024 * 1024 else None
                if h and h in seen_hash:
                    cat, reason = 'delete', '重複副本:與清單內 %s 位元組相同(那一份留著)' % os.path.basename(seen_hash[h])
                else:
                    if h: seen_hash[h] = p
                    cat, reason = 'keep', '分不出屬不屬於六種之外的可刪類 → 不賭,不刪'
    out.append((p, sz, cat, reason))
dele = [o for o in out if o[2] == 'delete']
keep = [o for o in out if o[2] == 'keep']
with open(OUTCSV, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['路徑', '大小', '處置', '理由']); w.writerows(out)
print('分類完成:刪 %d 檔(%.1f MB);不刪 %d 檔(%.1f MB)' % (len(dele), sum(o[1] for o in dele) / 1e6, len(keep), sum(o[1] for o in keep) / 1e6))
for k, v in collections.Counter(o[3].split(':')[0] for o in keep).most_common(): print('  不刪理由:%-40s %d' % (k, v))
for k, v in collections.Counter(o[3].split(':')[0] for o in dele).most_common(): print('  刪的理由:%-40s %d' % (k, v))
if not a.apply:
    print('(沒加 --apply:只分類,沒動任何檔)'); sys.exit(0)
# ── 壓縮 ──
if os.path.exists(ZIP): print('zip 已存在,停:', ZIP); sys.exit(2)
with zipfile.ZipFile(ZIP, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as z:
    for p, sz, c, rs in dele:
        z.write(p, arcname=os.path.relpath(p, DC))
    z.writestr('_清單與理由.csv', '\r\n'.join(['路徑,大小,理由'] + ['"%s",%d,"%s"' % (os.path.relpath(p, DC), sz, rs.replace('"', "'")) for p, sz, c, rs in dele]).encode('utf-8-sig').decode('utf-8-sig'))
# ── 驗證 ──
bad = []
with zipfile.ZipFile(ZIP) as z:
    t = z.testzip()
    names = {i.filename: i for i in z.infolist()}
    ok_count = (len(names) == len(dele) + 1)
    for p, sz, c, rs in dele:
        i = names.get(os.path.relpath(p, DC).replace('\\', '/')) or names.get(os.path.relpath(p, DC))
        if i is None or i.file_size != sz:
            bad.append(p)
print('zip 驗證:testzip=%s;檔數 %d(應為 %d+1 份清單);大小逐檔相符:%s(不符 %d)' % (t, len(names), len(dele), not bad, len(bad)))
if t is not None or not ok_count or bad:
    print('★驗證沒過,不刪任何原檔。'); sys.exit(3)
# ── 刪原檔(驗證過才刪)──
n = 0; freed = 0
for p, sz, c, rs in dele:
    os.remove(p); n += 1; freed += sz
print('已刪原檔 %d 個,釋出 %.1f MB;zip 保留到 2026-11-08:%s(%.1f MB)' % (n, freed / 1e6, ZIP, os.path.getsize(ZIP) / 1e6))
