"""查 · 狀態待查 第 7 批:印沙盒落檔(只讀)。用法:python tools/pending_225_b07_show.py <api|ui|pure> [鍵...]"""
import io, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = r'D:\smartpn-station\沙盒\p225\b07\b07_%s.json' % sys.argv[1]
d = json.load(io.open(p, encoding='utf-8'))
keys = sys.argv[2:] or list(d.keys())
for k in keys:
    print('=' * 20, k)
    print(json.dumps(d.get(k), ensure_ascii=False, indent=1)[:6000])
