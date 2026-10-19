# -*- coding: utf-8 -*-
"""make_folder.py -- 組出【129上線_複製這個_*】資料夾(一鍵安裝 + 現場卡 + 附件 + 雜湊清單)。
  python tools/oneclick/make_folder.py --pack <安裝包_*資料夾> --out <目的資料夾> [--keep-pack]
--keep-pack:目的地已有同名安裝包資料夾時不重複複製(只補其他檔);雜湊清單照現況重算。
--confirm-root <根目錄>:放 安裝目標確認.json({"root": ...},一鍵安裝第 2 步讀它)並列入雜湊清單
  (2026-10-15 中樞裁:129 裝 C:\\smartpn-atlas-core,確認檔隨包進共享資料夾)。
來源:待搬庫(庫快照、內容指標.json、db_fingerprint.py)、操作卡、舊現場清單(改名成附件)都從 DC 的 SmartPN_Install_129 取。"""
import argparse
import hashlib
import os
import time
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
DC = os.environ.get('ONECLICK_DC') or r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129'
SWAP = os.path.join(DC, '待搬庫_20261012_Model空')
NOTE = ('<div style="border:1mm solid #a00;padding:2mm;margin:0 0 2mm;font-size:9pt"><b>★附件(供查閱):Jim 不必照這一頁做。</b>'
        '實際動作由 <code>一鍵安裝.bat</code> 完成。更正:下表「丙」區寫的 <code>INSTALL_129.bat</code> 與「九步」不是本包的安裝器——'
        '本包的安裝主鏈是 <code>_pack_main.py</code>(由一鍵安裝呼叫);「丁」區的換庫與驗七項也已併入一鍵安裝。</div>')


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pack', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--keep-pack', action='store_true')
    ap.add_argument('--confirm-root')
    a = ap.parse_args()
    pk = os.path.basename(a.pack.rstrip('\\/'))
    os.makedirs(a.out, exist_ok=True)
    dst_pk = os.path.join(a.out, pk)
    if not (a.keep_pack and os.path.isdir(dst_pk)):
        if os.path.isdir(dst_pk):
            raise SystemExit('目的地已有 %s;要沿用請加 --keep-pack' % dst_pk)
        shutil.copytree(a.pack, dst_pk)
    ind = os.path.join(SWAP, '內容指標.json')
    import json
    snap_name = json.load(open(ind, encoding='utf-8'))['snapshot']
    for src, name in ((os.path.join(SWAP, snap_name), snap_name), (ind, '內容指標.json'), (os.path.join(SWAP, 'db_fingerprint.py'), 'db_fingerprint.py'),
                      (os.path.join(SWAP, '129上線操作卡.md'), '129上線操作卡.md'),
                      (os.path.join(HERE, '129現場卡_Jim.html'), '129現場卡_Jim.html'),
                      (os.path.join(HERE, '一鍵安裝.bat'), '一鍵安裝.bat'), (os.path.join(HERE, 'oneclick_install.py'), 'oneclick_install.py'),
                      (os.path.join(HERE, '啟動.bat'), '啟動.bat'), (os.path.join(HERE, 'start_service.py'), 'start_service.py')):
        shutil.copyfile(src, os.path.join(a.out, name))
    old = os.path.join(DC, '129現場清單_Jim_20261014.html')
    if os.path.isfile(old):
        t = open(old, encoding='utf-8').read().replace('<body>', '<body>' + NOTE, 1)
        open(os.path.join(a.out, '附件_詳細清單_供查閱.html'), 'w', encoding='utf-8').write(t)
    if not os.path.isfile(os.path.join(dst_pk, 'approval.json')):    # 第十項 10-1:包必須帶核可記錄(出包預設未核准)
        raise SystemExit('安裝包 %s 沒有 approval.json(第十項:出包必須寫核可記錄)' % pk)
    # 往來 004(2026-10-19):首次安裝的通道。核可檢查擋未核准的包,而首裝時不可能先有驗收記錄 → 出包同時產生
    # 首裝例外.txt.範本(三行:本包 MANIFEST sha256 / Jim:同意首裝 / 出包日期,都由本程式填)。Jim 的動作只有把 .範本 去掉。
    # 一鍵安裝第 0 步只認 首裝例外.txt(核可程式一字不改);範本內的 sha256 第 0 步會對本包 MANIFEST 實算 → 改一個字就擋。
    # 不列入雜湊清單:列了,Jim 改名後第 1 步會因「找不到 首裝例外.txt.範本」停手(進 MANIFEST 則是循環:範本內容就是 MANIFEST 的 sha256)。
    import hashlib
    msha = hashlib.sha256(open(os.path.join(dst_pk, 'MANIFEST.json'), 'rb').read()).hexdigest()
    tpl = os.path.join(a.out, '首裝例外.txt.範本')
    with open(tpl, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('%s\nJim:同意首裝\n%s\n' % (msha, time.strftime('%Y-%m-%d')))   # 半形冒號:核可程式只認「Jim:」(regex [::],一字不改)
    ents = [('%s/MANIFEST.json' % pk), ('%s/approval.json' % pk), snap_name, '129現場卡_Jim.html', '129上線操作卡.md', 'db_fingerprint.py', '內容指標.json', '啟動.bat', 'start_service.py']
    if a.confirm_root:
        with open(os.path.join(a.out, '安裝目標確認.json'), 'w', encoding='utf-8') as f:
            json.dump({'root': a.confirm_root}, f, ensure_ascii=False)
        ents.append('安裝目標確認.json')
    lines = ['129上線_複製這個 — 雜湊清單(sha256)。一鍵安裝.bat 第 1 步會逐行核對,不符就停。', '']
    for rel in ents:
        lines.append('%s  %s' % (sha(os.path.join(a.out, rel.replace('/', os.sep))), rel))
    lines += ['', 'Jim 複製到 129 後,先核這份雜湊清單,不符就停手。', '(安裝包以 MANIFEST.json 的值為準;包內每個檔的逐檔雜湊都在該 MANIFEST.json 裡,安裝主鏈自己也會逐檔驗。)']
    with open(os.path.join(a.out, '雜湊清單.txt'), 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
