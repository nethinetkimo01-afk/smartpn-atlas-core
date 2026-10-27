"""查 · 狀態待查 第 9 批:舊沙盒樹(第 13 批 b09_tree_9ede172,第 8 批 api / ui 段用的那一棵)vs 本輪 HEAD 產品碼,逐檔比(去行尾差;只讀)。"""
import io, json, os, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = r'D:\smartpn-station\沙盒\032_recheck\b09_tree_9ede172'
fs = [x for x in subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True).stdout.decode('utf-8').split('\0') if x]
prod = [f for f in fs if not f.startswith('tools/')]
diff, miss = [], []
for f in prod:
    p = os.path.join(OLD, f)
    if not os.path.isfile(p):
        miss.append(f)
        continue
    want = subprocess.run(['git', 'cat-file', 'blob', 'HEAD:%s' % f], cwd=ROOT, capture_output=True).stdout
    got = open(p, 'rb').read()
    if want.replace(b'\r\n', b'\n') != got.replace(b'\r\n', b'\n'):
        diff.append(f)
out = {'產品碼檔數(不含 tools/)': len(prod), '舊樹與 HEAD 去行尾差仍不同': diff, '舊樹缺': miss[:30], '舊樹缺檔數': len(miss)}
io.open(r'D:\smartpn-station\沙盒\p225\b09\b09_oldtree.json', 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
print(json.dumps(out, ensure_ascii=False, indent=1))
