# -*- coding: utf-8 -*-
"""往來 041 第一項第 2 點:掃描命中的每一處,把密碼字串換成固定字面(位元組層替換,其餘一個位元組不動)。

★字串本身不寫進本檔:由環境變數 ATLAS_SCAN_TOKEN 給。結果只記檔名、行號、處數。
用法:python tools/fix_041_replace.py <掃描 jsonl> <處理結果 jsonl> <段名> [<段名> ...]
"""
import datetime
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
REPL = '〔密碼不記錄 · 往來041〕'


def main():
    # --skip-ext .py   :跳過該副檔名(程式檔另交中樞裁,第 4 輪);--skip-binary:跳過二進位命中(換成不同長度會弄壞 .db)
    args, skip_ext, skip_bin = sys.argv[1:], set(), False
    while '--skip-ext' in args:
        i = args.index('--skip-ext')
        skip_ext.add(args[i + 1].lower())
        del args[i:i + 2]
    if '--skip-binary' in args:
        args.remove('--skip-binary')
        skip_bin = True
    scan, out, segs = args[0], args[1], set(args[2:])
    tok = os.environ.get('ATLAS_SCAN_TOKEN', '')
    if not tok:
        print('沒給 ATLAS_SCAN_TOKEN,不動(fail-closed)')
        sys.exit(2)
    bt, br = tok.encode('utf-8'), REPL.encode('utf-8')
    done = set()
    if os.path.exists(out):
        for ln in open(out, encoding='utf-8'):
            d = json.loads(ln)
            done.add(d['file'])
    tot_f = tot_n = left = 0
    for ln in open(scan, encoding='utf-8'):
        d = json.loads(ln)
        if d['kind'] != 'seg' or d['seg'] not in segs:
            continue
        files = [(p, ls) for p, ls in d['hits']] + ([] if skip_bin else [(p, None) for p in d['binary_hits']])
        for p, ls in files:
            if p in done or os.path.splitext(p)[1].lower() in skip_ext:
                continue
            b = open(p, 'rb').read()
            n = b.count(bt)
            nb = b.replace(bt, br)
            if n:
                open(p, 'wb').write(nb)
            after = open(p, 'rb').read().count(bt)
            left += after
            rec = {'seg': d['seg'], 'file': p, 'lines': ls, 'count': n, 'after': after,
                   'bytes_before': len(b), 'bytes_after': len(nb), 'at': datetime.datetime.now().astimezone().isoformat(timespec='seconds')}
            with open(out, 'a', encoding='utf-8') as fo:
                fo.write(json.dumps(rec, ensure_ascii=False) + '\n')
            tot_f += 1
            tot_n += n
    print('本次處理 %d 檔、換掉 %d 處;處理後仍含該字串 %d 處' % (tot_f, tot_n, left))
    sys.exit(1 if left else 0)


if __name__ == '__main__':
    main()
