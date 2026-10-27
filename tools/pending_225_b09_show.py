"""查 · 狀態待查 第 9 批:印沙盒落檔(只讀)。用法:python tools/pending_225_b09_show.py <段檔名中段> [鍵...] [--n 字數]"""
import io, json, sys, glob
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
args = sys.argv[1:]
lim = 2500
if '--n' in args:
    i = args.index('--n')
    lim = int(args[i + 1])
    del args[i:i + 2]
p = glob.glob(r'D:\smartpn-station\沙盒\p225\b09\b09_%s.json' % args[0])[0]
d = json.load(io.open(p, encoding='utf-8'))
keys = args[1:] or [k for k in d.keys() if not k.startswith('5140')]
for k in keys:
    print('=' * 20, k)
    print(json.dumps(d.get(k), ensure_ascii=False, indent=None)[:lim])
