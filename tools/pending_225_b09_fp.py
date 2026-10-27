"""查 · 狀態待查 第 9 批:各段落檔的 5140 指紋開場 / 收尾逐段比(只讀)。"""
import glob, io, json, os, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
B = r'D:\smartpn-station\沙盒\p225\b09'
allfp = []
for p in sorted(glob.glob(os.path.join(B, 'b09_*.json'))):
    d = json.load(io.open(p, encoding='utf-8'))
    ks = [k for k in d if k.startswith('5140')]
    vals = {k: d[k] for k in ks}
    for k, v in vals.items():
        if isinstance(v, dict):
            allfp.append(json.dumps({x: v.get(x) for x in ('station.db', '5140 pid', '5140 行程起始')}, ensure_ascii=False))
        else:
            allfp.append(str(v))
    print(os.path.basename(p), {k: (v.get('station.db') if isinstance(v, dict) else v) for k, v in vals.items()},
          {k: (v.get('5140 行程起始') if isinstance(v, dict) else None) for k, v in vals.items()})
print('station.db 指紋種類數(dict 型):', len({x for x in allfp if x.startswith('{')}))
print('字串型(sha 前 16)種類數:', len({x for x in allfp if not x.startswith('{')}), {x for x in allfp if not x.startswith('{')})
