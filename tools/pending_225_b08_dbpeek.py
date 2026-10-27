"""查 · 狀態待查 第 8 批:5140 真庫唯讀(mode=ro)看樣本 —— 帳號、Model、鎖定版、審核表。只讀。"""
import sqlite3, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True)
c.row_factory = sqlite3.Row
def q(s, *a):
    return [dict(r) for r in c.execute(s, a)]
U = q('SELECT * FROM sys_users ORDER BY id'); print('users', [{k: v for k, v in u.items() if 'pass' not in k and 'hash' not in k} for u in U])
tabs = [r['name'] for r in q("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
print('tables', len(tabs))
print([t for t in tabs if any(k in t for k in ('stage', 'review', 'audit', 'agent', 'lock', 'approv', 'log', 'model'))])
print('models', q('SELECT id, model_name FROM models ORDER BY id LIMIT 12') if 'models' in tabs else 'no models')
for t in ('model_ie_stage',):
    if t in tabs:
        print(t, [r['name'] for r in q('PRAGMA table_info(%s)' % t)])
        print(q('SELECT * FROM %s ORDER BY id DESC LIMIT 5' % t))
for t in sys.argv[1:]:
    print(t, [r['name'] for r in q('PRAGMA table_info(%s)' % t)])
    print(q('SELECT * FROM %s ORDER BY rowid DESC LIMIT 5' % t))
