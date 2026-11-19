# -*- coding: utf-8 -*-
"""build_update_pack.py —— 打【更新包】(給更新鍵用):與安裝包基準(第 11 批)的 MANIFEST 比,只放【改過或新增】的程式檔。
輸出:<out>\\第N批_日期_說明\\program\\<相對路徑>   +   驗收範圍.md
  ★program\\ 底下的相對路徑 = 安裝目錄(129 的 C:\\SmartPN\\app\\)底下的相對路徑;換程式時 first_boot.py 逐檔覆蓋。
  ★不放:資料庫、各站自己的設定檔(update_source.json / backup_target.json)、測試資料夾、備份、.pyc / .log / .db。
  ★程式檔的選法與 build_install_pack.py 完全相同(同一個 tracked_and_new + 同樣的略過清單),所以兩邊「同一個檔」比得起來。
用法: python tools\\build_update_pack.py --batch 12 --name 版面對齊與更新鍵 [--out DIR] [--dry]"""
import argparse, hashlib, json, os, shutil, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_install_pack as B   # noqa: E402

BASE_MANIFEST = r'D:\smartpn-datacenter\DC\5_產出\更新包\SmartPN_Install_129\payload\MANIFEST.json'
SITE_CONFIG = {'flask_backend/update_source.json', 'flask_backend/backup_target.json', 'flask_backend/update_settings.json'}   # 各站自己的設定,更新不得覆蓋
# 工作樹暫存／探針不得進更新包（CHG-20261119-10：更新鍵出包衛生）
import re as _re_pack
_SCRATCH_NAME_RE = _re_pack.compile(r'^(_tmp_|tmp_|scratch_)', _re_pack.I)
SCOPE_DEFAULT = '版面三件(表格對齊、工具列按鈕不折行與更新鈕三態、頁簽搬到變動欄正上方)、健康頁多印批次與啟動時間、關掉假的「有新版本」訊號、更新取包先落地再換版'


def diff_files(base):
    chg, new, same = [], [], 0
    for rel in B.tracked_and_new():
        parts = rel.replace('\\', '/').split('/')
        keep = (parts[0] == 'flask_backend') or (len(parts) == 1 and parts[0].endswith(('.html', '.js')))
        if not keep:
            continue
        if any(p in B.APP_SKIP_DIRS for p in parts[:-1]) or os.path.splitext(parts[-1])[1].lower() in B.APP_SKIP_EXT:
            continue
        if _SCRATCH_NAME_RE.match(parts[-1]) or parts[-1].endswith(('.tmp.py', '.tmp.html')):
            continue
        key = '/'.join(parts)
        if key in SITE_CONFIG:
            continue
        src = os.path.join(B.REPO, *parts)
        if not os.path.isfile(src):
            continue
        h = B.sha(src)
        k = 'app/' + key
        if k not in base:
            new.append(key)
        elif base[k] != h:
            chg.append(key)
        else:
            same += 1
    return sorted(chg), sorted(new), same


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batch', type=int, required=True)
    ap.add_argument('--name', default='更新')
    ap.add_argument('--out', default=r'D:\smartpn-datacenter\DC\5_產出\更新包')
    ap.add_argument('--scope', default=SCOPE_DEFAULT)
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    base = json.load(open(BASE_MANIFEST, encoding='utf-8'))
    chg, new, same = diff_files(base['files'])
    tot = sum(os.path.getsize(os.path.join(B.REPO, *k.split('/'))) for k in chg + new)
    print('基準:安裝包第 %s 批(%s,%d 個檔);相同 %d、改過 %d、新增 %d;共 %.2f MB' % (base.get('batch'), base.get('built_at'), base.get('count'), same, len(chg), len(new), tot / 1e6))
    if a.dry:
        print('改過:', chg); print('新增:', new); return
    stamp = time.strftime('%Y%m%d')
    name = '第%d批_%s_%s' % (a.batch, stamp, a.name)
    dest = os.path.join(a.out, name)
    if os.path.exists(dest):
        print('已存在,不覆蓋:', dest); sys.exit(2)
    for k in chg + new:
        d = os.path.join(dest, 'program', *k.split('/'))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(os.path.join(B.REPO, *k.split('/')), d)
    sys.path.insert(0, os.path.join(B.REPO, 'flask_backend'))
    import version_info as _vi
    tree = {k[len('app/'):]: v for k, v in base['files'].items() if k.startswith('app/')}
    for k in chg + new:
        tree[k] = B.sha(os.path.join(dest, 'program', *k.split('/')))
    fp = _vi.fingerprint_of(tree)
    with open(os.path.join(dest, 'program', 'flask_backend', 'BUILD.json'), 'w', encoding='utf-8') as f:
        json.dump({'batch': a.batch, 'fingerprint': fp, 'built_at': time.strftime('%Y-%m-%d %H:%M:%S')}, f, ensure_ascii=False)
    print('BUILD.json:第 %d 批,換版之後的程式指紋 %s' % (a.batch, fp))
    with open(os.path.join(dest, '驗收範圍.md'), 'w', encoding='utf-8') as f:
        f.write('# 第 %d 批 · 驗收範圍\n\n## 範圍(只驗這些)\n\n%s\n\n## Jim 怎麼驗(5 分鐘內)\n\n'
                '1. 用 manager 登入 IE 總表:工具列按鈕每顆字都在一行(視窗拉窄會變兩列,仍不折字);工具列最右邊只有一顆「更新」鈕,旁邊沒有字;滑過它顯示目前版本。\n'
                '2. 總表的頁簽(人數 / PPH / 標時 / 效率對比 / 鞋型資訊)在變動欄的正上方、左緣對齊第一個變動欄;往下捲到很下面頁簽還在,往右捲頁簽不動。\n'
                '3. 各表格:文字欄靠左、數字欄靠右、表頭與該欄同向;「—」跟著欄走。\n'
                '4. 開 `/api/health`(不用登入)看得到 批次、版本、資料庫檔名、啟動時間。\n\n## 出處\n\n'
                '規格書修正單_20261009_表格對齊基準、20261009_工具列按鈕與更新鈕、20261009_頁簽位置、20261009_129台帳與可見性 第三節、20261009_更新取包的共享認證。\n'
                % (a.batch, a.scope))
    json.dump({'batch': a.batch, 'built_at': time.strftime('%Y-%m-%d %H:%M:%S'), 'base_batch': base.get('batch'), 'changed': chg, 'added': new,
               'build_fingerprint': fp,
               'files': {k: B.sha(os.path.join(dest, 'program', *k.split('/'))) for k in chg + new + ['flask_backend/BUILD.json']}},
              open(os.path.join(dest, '包內容.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('已打包:', dest, '(%d 個檔)' % (len(chg) + len(new)))


if __name__ == '__main__':
    main()
