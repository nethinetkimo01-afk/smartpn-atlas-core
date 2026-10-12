# -*- coding: utf-8 -*-
"""production_target / 生產目標 殘留掃描(中樞 20261012_1045 條 2;C-1414)。
範圍:DB 欄(實庫 + schema)、API 回傳(執行期)、匯出、JS 變數、測試夾具/腳本。
輸出:清單(每檔【程式碼命中】vs【僅註解命中】),不覆寫(時間戳)。  python tools/scan_production_target.py
合法保留:`production_target_for_model()`(排程表『小時排量』、編製表側,不同層,C-505 / F-051 / F-073 明文保留)——單獨列出,不當殘留。
"""
import os
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _outname import stamped  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = r'D:\smartpn-datacenter\DC\5_產出\測試產物\production_target殘留_20261012'
PAT = re.compile(r'production_target|生產目標|生産目標|tg-out|target_output')
SKIP_DIRS = {'_devstation', '.git', '__pycache__', 'node_modules'}
SKIP_PART = ('first_boot_rollback', 'update_stage', os.sep + 'data' + os.sep)
KEEP_OK = ('production_target_for_model',)          # 排程表小時排量(編製表側),不同層,保留
TARGET_OUTPUT_OK = ('SUM_C2B', 'Target Output', 'eolr * 8', 'eolr*8')   # target_output = EOLR×8 每班產出(另一件事,同名不同義)


def is_comment(line, ext):
    t = line.strip()
    if ext in ('.py',):
        return t.startswith('#') or t.startswith('"""') and t.endswith('"""') and len(t) > 6 or (not t.startswith(('def ', 'return', 'if', 'for', 'ck(', 'assert')) and ('★' in t and '#' not in t[:1] and False))
    if ext in ('.js', '.html'):
        return t.startswith('//') or t.startswith('/*') or t.startswith('*') or t.startswith('<!--')
    return False


rows = []
for dp, dn, fn in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in SKIP_DIRS]
    if any(x in dp + os.sep for x in SKIP_PART):
        continue
    for f in fn:
        ext = os.path.splitext(f)[1].lower()
        if ext not in ('.py', '.html', '.js', '.sql', '.json'):
            continue
        p = os.path.join(dp, f)
        try:
            lines = open(p, encoding='utf-8', errors='replace').read().splitlines()
        except OSError:
            continue
        code, com, ok_other = [], [], []
        indoc = False
        for i, ln in enumerate(lines, 1):
            if ext == '.py' and ln.count('"""') % 2 == 1:
                indoc = not indoc
            if not PAT.search(ln):
                continue
            if any(k in ln for k in KEEP_OK):
                ok_other.append((i, ln.strip()[:100])); continue
            if 'target_output' in ln and not re.search(r'production_target|生產目標|生産目標|tg-out', ln):
                ok_other.append((i, ln.strip()[:100])); continue       # target_output = EOLR×8,另一件事
            (com if (indoc or is_comment(ln, ext) or '#' in ln.split('production_target')[0][-60:] or '//' in ln[:ln.find('production') if 'production' in ln else 0]) else code).append((i, ln.strip()[:110]))
        if code or com or ok_other:
            rows.append((os.path.relpath(p, ROOT), code, com, ok_other))

# DB 欄
dbcols = []
for dbp in (r'D:\smartpn-station\station.db',):
    try:
        c = sqlite3.connect('file:%s?mode=ro' % dbp.replace('\\', '/'), uri=True)
        for t in [r[0] for r in c.execute("select name from sqlite_master where type='table'")]:
            for r in c.execute('pragma table_info("%s")' % t):
                if re.search(r'production_target|生產目標', r[1]):
                    dbcols.append((dbp, t, r[1]))
    except Exception as e:                               # noqa: BLE001
        dbcols.append((dbp, '(讀不到)', repr(e)))
sch = open(os.path.join(ROOT, 'flask_backend', 'schema.sql'), encoding='utf-8', errors='replace').read()
sch_hit = len(re.findall(r'production_target|生產目標', sch))

lines_out = ['# production_target / 生產目標 殘留清單 · 2026-10-12(中樞 1045 條 2)\n',
             '> 掃描:`tools/scan_production_target.py`(可重跑)。「程式碼命中」= 非註解行仍出現;「僅註解」= 只剩歷史說明(F-073/F-104/C-505 沿革,原文不刪)。',
             '> 合法保留:`production_target_for_model()`(排程表小時排量,編製表側,不同層)、`target_output`(= EOLR×8 每班產出,同名不同義)。\n',
             '## 1 DB 欄', '- 實庫 station.db 含 production_target/生產目標 的欄:**%d**(%s)' % (len([d for d in dbcols if d[1] != '(讀不到)']), dbcols or '無'),
             '- schema.sql 命中:**%d**\n' % sch_hit]
sec = {'後端(flask_backend/*.py,非 tests)': [], '頁面/JS(html、js)': [], '測試(flask_backend/tests)': [], '腳本/工具/舊 sim(其餘 .py)': []}
for rel, code, com, okk in rows:
    if rel.startswith('flask_backend' + os.sep + 'tests'):
        k = '測試(flask_backend/tests)'
    elif rel.startswith('flask_backend'):
        k = '後端(flask_backend/*.py,非 tests)'
    elif rel.endswith(('.html', '.js')):
        k = '頁面/JS(html、js)'
    else:
        k = '腳本/工具/舊 sim(其餘 .py)'
    sec[k].append((rel, code, com, okk))
n_code = 0
for k, v in sec.items():
    lines_out.append('## %s' % k)
    lines_out.append('| 檔 | 程式碼命中 | 僅註解 | 保留(不同層) | 程式碼命中行(前 3) |\n|---|---:|---:|---:|---|')
    for rel, code, com, okk in sorted(v, key=lambda x: -len(x[1])):
        n_code += len(code)
        lines_out.append('| `%s` | %d | %d | %d | %s |' % (rel, len(code), len(com), len(okk), '<br>'.join('L%d %s' % (i, t.replace('|', '/')) for i, t in code[:3])))
    lines_out.append('')
lines_out.append('**程式碼命中總數(待清/待標作廢):%d**' % n_code)
os.makedirs(OUT, exist_ok=True)
p = stamped(os.path.join(OUT, 'production_target殘留清單.md'))
open(p, 'w', encoding='utf-8').write('\n'.join(lines_out) + '\n')
print('輸出:', p)
for k, v in sec.items():
    print('%-34s 檔 %3d  程式碼命中 %4d' % (k, len(v), sum(len(x[1]) for x in v)))
print('DB 欄命中 %d;schema 命中 %d' % (len([d for d in dbcols if d[1] != '(讀不到)']), sch_hit))
