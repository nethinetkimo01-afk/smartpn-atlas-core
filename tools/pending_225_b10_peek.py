"""查 · 狀態待查 第 10 批:只讀檢視 upd 段落檔(不寫任何檔)。用法:python tools\\pending_225_b10_peek.py [趟名片段]"""
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
d = json.load(open('D:\\smartpn-station\\沙盒\\p225\\b10\\' + (sys.argv[2] if len(sys.argv) > 2 else 'b10_upd.json'), encoding='utf-8'))
want = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != '-' else ''
for k, v in d.items():
    if want and want not in k:
        continue
    print('##', k)
    if isinstance(v, dict):
        for kk, vv in v.items():
            print('  -', kk, ':', json.dumps(vv, ensure_ascii=False)[:1500])
    else:
        print('  ', json.dumps(v, ensure_ascii=False)[:800])
