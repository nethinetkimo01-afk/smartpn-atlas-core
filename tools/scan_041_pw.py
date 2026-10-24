# -*- coding: utf-8 -*-
"""往來 041 第一項第 2 點:全庫掃密碼字串(類 1 重活,經 heavy.py 起)。

★要找的字串不寫進本檔:由環境變數 ATLAS_SCAN_TOKEN 當場給;結果只記檔名與行號,不抄字串。
分段(025 第二項 / A-4 第 5 條):一段一個根目錄,每段結果 append 進 jsonl;
已跑完的段(同一份結果檔裡有該段 done 紀錄、且字串指紋相同)不重跑。

用法:python tools/scan_041_pw.py <結果 jsonl>
"""
import hashlib
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
DC = r'D:\smartpn-datacenter\DC'
WT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', '.venv', 'venv'}


def _split(label, root):
    """大的根目錄拆成「根目錄本層檔」+ 每個第一層子資料夾一段(第 1 輪 4_參考 一段跑超過 20 分鐘被砍)。"""
    segs = [(label + ' 本層檔', root, False)]
    for d in sorted(os.listdir(root)):
        if os.path.isdir(os.path.join(root, d)) and d not in SKIP_DIRS:
            segs.append((label + '\\' + d, os.path.join(root, d), True))
    return segs


SEGS = [
    ('DC 根目錄檔', DC, False),
    ('1_規格', os.path.join(DC, '1_規格'), True),
    ('2_指令', os.path.join(DC, '2_指令'), True),
    ('3_過程', os.path.join(DC, '3_過程'), True),
] + _split('4_參考', os.path.join(DC, '4_參考')) + _split('5_產出', os.path.join(DC, '5_產出')) + [
    ('9_歸檔', os.path.join(DC, '9_歸檔'), True),
] + _split('程式樹', WT)
TEXT_EXT = {'.md', '.txt', '.py', '.js', '.html', '.htm', '.css', '.json', '.jsonl', '.csv', '.bat', '.cmd', '.ps1',
            '.sql', '.yml', '.yaml', '.ini', '.cfg', '.toml', '.log', '.xml', '.tsv', '.sh', '.vbs'}


def main():
    out = sys.argv[1]
    tok = os.environ.get('ATLAS_SCAN_TOKEN', '')
    if not tok:
        print('沒給 ATLAS_SCAN_TOKEN,不掃(fail-closed)')
        sys.exit(2)
    fp = hashlib.sha256(tok.encode('utf-8')).hexdigest()[:12]
    btok = tok.encode('utf-8')
    done = set()
    if os.path.exists(out):
        for ln in open(out, encoding='utf-8'):
            d = json.loads(ln)
            if d.get('kind') == 'done' and d.get('fp') == fp:
                done.add(d['seg'])
    n = len(SEGS)
    for i, (name, root, rec) in enumerate(SEGS, 1):
        print('第 %d 段 / 共 %d 段:%s' % (i, n, name), flush=True)
        if name in done:
            print('  已跑完,不重跑')
            continue
        hits, files, binhits, unread = [], 0, [], []
        if rec:
            walk = os.walk(root)
        else:
            walk = [(root, [], [f for f in os.listdir(root) if os.path.isfile(os.path.join(root, f))])]
        for r, dirs, fs in walk:
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            if name == '程式樹' and os.path.normcase(r).startswith(os.path.normcase(DC)):
                continue
            for f in fs:
                p = os.path.join(r, f)
                files += 1
                try:
                    b = open(p, 'rb').read()
                except OSError as e:
                    unread.append([p, str(e)[:80]])
                    continue
                if btok not in b:
                    continue
                ext = os.path.splitext(f)[1].lower()
                if ext in TEXT_EXT:
                    try:
                        t = b.decode('utf-8')
                    except UnicodeDecodeError:
                        t = b.decode('utf-8', errors='replace')
                    lines = [k for k, ln in enumerate(t.split('\n'), 1) if tok in ln]
                    hits.append([p, lines])
                else:
                    binhits.append(p)
        rec_ = {'kind': 'seg', 'seg': name, 'root': root, 'files': files, 'hit_files': len(hits),
                'hit_lines': sum(len(x[1]) for x in hits), 'hits': hits, 'binary_hits': binhits, 'unreadable': unread, 'fp': fp}
        with open(out, 'a', encoding='utf-8') as fo:
            fo.write(json.dumps(rec_, ensure_ascii=False) + '\n')
            fo.write(json.dumps({'kind': 'done', 'seg': name, 'fp': fp}, ensure_ascii=False) + '\n')
        print('  檔 %d、命中文字檔 %d(%d 行)、命中二進位檔 %d、讀不動 %d' % (files, len(hits), rec_['hit_lines'], len(binhits), len(unread)), flush=True)


if __name__ == '__main__':
    main()
