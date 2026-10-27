# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 8 批(第 106~120 條 / 共 225)量表 —— 紅向線(到第 250 條)沒量過這 15 條 ⇒ 照驗收方式欄逐字自寫。

15 條是 10_SPEC 50-2 / 50-3 / 第51部 / 51-3 / 51-4 / 51-5 / 52-2 / 52-4 / 53-2 / 53-6 / 53-7 / 53-8
+ 規格書修正單_20261006_agent角色 §一 / §二 + 規格書修正單_20261007_帳號管理 §一。
沙盒站借「查 · 已實作退回」第 13 批那一支(`acc_032_recheck_b13_probe.py`)的 Srv / Client,庫 = 5140 唯讀線上複本;
帳號沙盒自建、密碼每趟隨機不落檔。落檔全部在 `D:\\smartpn-station\\沙盒\\p225\\b08\\`。
51-3 / 51-4 / 51-5 用往來 024 的驗收工具 `tools\\acc_024_lock.py`(本輪經 heavy 類 4 另跑,結果 `沙盒\\p225\\b08\\acc024.jsonl`),本支不重寫。

分段(A-4 第 5 條;每段一份落檔 `b08_<段>.json`):
  pure  規格 / DC git / 產品 git / 落檔 / 更新包夾(50-2 ①②③、第51部、52-4、53-2、53-6、53-7、53-8、agent §二與帳號 (i) 的程式碼那一層)
  api   沙盒站:agent §一(頁面、寫入 API、查詢記錄、對外連線)、帳號管理 (a)~(g)(i)
  ui    類 4 瀏覽器(經 heavy.py):C-1262 驗收工具原樣重跑(50-2 ④、50-3)、C-1299 真畫面量表原樣重跑(52-2)、
        agent 畫面鈕數與審核記錄「來源」欄、問答框節點數、帳號管理入口
用法:python tools/pending_225_b08_probe.py <pure|api|ui>
"""
import difflib
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.request
import urllib.error
import http.cookiejar

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import acc_032_recheck_b13_probe as P13     # noqa: E402

DCROOT = r'D:\smartpn-datacenter'
DC = os.path.join(DCROOT, 'DC')
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b08')
os.makedirs(MYBOX, exist_ok=True)
P13.BOX = MYBOX
LIVE = r'D:\smartpn-station\station.db'
DCT = os.path.join(DC, '3_過程', '工具')
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
SPEC_REL = 'DC/1_規格/M1_IE/10_SPEC.md'
OUT_REL = 'DC/2_指令/02_OUT.md'
PY = sys.executable
q, one = P13.q, P13.one
# 沙盒自建帳號(C-1262 / C-1299 兩支工具用字面帳號名 editor / manager / viewer / admin 登入)
P13.USERS = {'admin': ('admin', 'B08管理', 'admin'), 'manager': ('manager', 'B08經理', 'manager'),
             'editor': ('editor', 'B08編輯', 'data_entry'), 'viewer': ('viewer', 'B08唯讀', 'read_only'),
             'agent': ('b08_agent', 'B08代理', 'agent')}
B05_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b05', 'state.json')
PAGES = ['/app', '/ie', '/ie-list', '/ie-edit?model_id=4&eolr=60&segment=cutting', '/ie/reviews', '/ie/matrix',
         '/ie/cutting', '/models', '/bianche', '/allocation', '/ds03', '/ds04', '/lc', '/eolr-settings',
         '/activity-log', '/selfcheck', '/admin', '/admin/users', '/admin/machine-types', '/admin/equipment-types',
         '/admin/recalc-cutting', '/backup-admin', '/agent-log']


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    return sha_b(io.open(p, 'rb').read())


def git(*a, cwd=DCROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


def git_text(spec, cwd=DCROOT):
    r = subprocess.run(['git', 'show', spec], cwd=cwd, capture_output=True)
    return r.stdout.decode('utf-8', 'replace') if r.returncode == 0 else None


def section(text, head_re, stop_re=r'^#{1,3} '):
    """從標題那一行(regex)切到下一個同級以上標題之前(``` 區塊裡的 # 不算)。"""
    ls = text.split('\n')
    st = next((i for i, l in enumerate(ls) if re.search(head_re, l)), None)
    if st is None:
        return None
    en, inside = len(ls), False
    for j in range(st + 1, len(ls)):
        if ls[j].strip().startswith('```'):
            inside = not inside
            continue
        if not inside and re.match(stop_re, ls[j]):
            en = j
            break
    return '\n'.join(ls[st:en])


def fences(sec):
    out, cur, inside = [], [], False
    for l in sec.split('\n'):
        if l.strip().startswith('```'):
            if inside:
                out.append('\n'.join(cur))
                cur = []
            inside = not inside
            continue
        if inside:
            cur.append(l)
    return out


def css_rules(html, sel_re):
    """<style> 裡選擇器以 sel_re 開頭的每一條規則(整條 `sel{...}`),照出現順序。"""
    out = []
    for st in re.findall(r'<style[^>]*>(.*?)</style>', html, re.S):
        for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', st):
            sel = m.group(1).strip()
            sel = re.sub(r'/\*.*?\*/', '', sel, flags=re.S).strip()
            if re.match(sel_re, sel):
                out.append(sel + '{' + m.group(2) + '}')
    return out


def counts(db):
    c = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
    try:
        ts = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        return {t: c.execute('SELECT count(*) FROM "%s"' % t).fetchone()[0] for t in ts}
    finally:
        c.close()


# ══ pure 段 ══════════════════════════════════════════════════════════════════
def seg_pure():
    print('第 1 段 / 共 3 段:pure', flush=True)
    out = {}
    spec_now = rd(SPEC)

    # ── 106 · 50-2 ①②③ ─────────────────────────────────────────────────────
    r = {}
    rc, log = git('log', '--all', '--format=%H %ci %s', cwd=ROOT)
    knife = [x for x in log.split('\n') if ' C-1262 ' in x]
    r['產品 git 帶 C-1262 的 commit'] = knife
    kc = knife[0].split(' ')[0] if knife else None
    seg = {}
    for tag, spec_ in (('刀前', kc + '^'), ('刀後', kc)):
        h = git_text('%s:ie_model_edit.html' % spec_, cwd=ROOT) or ''
        a, b = css_rules(h, r'\.ztwrap\b'), css_rules(h, r'\.zt thead th\b')
        seg[tag] = {'.ztwrap 規則數': len(a), '.zt thead th 規則數': len(b),
                    '.ztwrap sha': sha_b('\n'.join(a).encode('utf-8'))[:16],
                    '.zt thead th sha': sha_b('\n'.join(b).encode('utf-8'))[:16]}
    hnow = rd(os.path.join(ROOT, 'ie_model_edit.html'))
    a, b = css_rules(hnow, r'\.ztwrap\b'), css_rules(hnow, r'\.zt thead th\b')
    seg['今天 HEAD(另記)'] = {'.ztwrap 規則數': len(a), '.zt thead th 規則數': len(b),
                             '.ztwrap sha': sha_b('\n'.join(a).encode('utf-8'))[:16],
                             '.zt thead th sha': sha_b('\n'.join(b).encode('utf-8'))[:16]}
    r['① 兩段 sha'] = seg
    r['① 判'] = (seg['刀前']['.ztwrap 規則數'] > 0 and seg['刀前']['.zt thead th 規則數'] > 0 and
                seg['刀前']['.ztwrap sha'] == seg['刀後']['.ztwrap sha'] and
                seg['刀前']['.zt thead th sha'] == seg['刀後']['.zt thead th sha'])
    # ② 02_OUT 那一則:DC git 那一刀(C-1262)的 02_OUT + 今天歸檔的全文 + 回覆歷史
    rc, dlog = git('log', '--format=%H %ci %s', '--', SPEC_REL)
    dk = [x for x in dlog.split('\n') if 'C-1262' in x]
    r['DC git 帶 C-1262 的 10_SPEC commit'] = dk
    dkc = dk[-1].split(' ')[0] if dk else None          # 最早那一顆(log 由新到舊)
    hits = {}
    srcs = {'DC git %s:02_OUT.md' % (dkc or '')[:8]: git_text('%s:%s' % (dkc, OUT_REL)) if dkc else None,
            '今天 2_指令\\02_OUT.md': rd(os.path.join(DC, '2_指令', '02_OUT.md')),
            '今天 9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md':
                rd(os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md')),
            '今天 3_過程\\回覆歷史.md': rd(os.path.join(DC, '3_過程', '回覆歷史.md'))}
    for k, t in srcs.items():
        if t is None:
            hits[k] = None
            continue
        ls = [l for l in t.split('\n') if '黏在頁籤列下方' in l and '49-11' in l]
        tl = t.split('\n')
        ent = []
        for i, l in enumerate(tl):
            if '黏在頁籤列下方' in l:
                hd = next((tl[j] for j in range(i, -1, -1) if tl[j].startswith('## ')), None)
                ent.append({'行': i + 1, '所在那一則的標題': hd, '那一行有 49-11': '49-11' in l,
                            '那一行提到四條路': '四條路' in l})
        hits[k] = {'同一行有【黏在頁籤列下方】與【49-11】的行數': len(ls), '首行': ls[0][:240] if ls else None,
                   '含【要中樞裁】的': sum(1 for l in ls if '要中樞裁' in l),
                   '有【黏在頁籤列下方】的行(含所在那一則標題)': ent[:5], '全檔【要中樞裁】字樣數': t.count('要中樞裁')}
    r['② 02_OUT 那一則'] = hits
    # ③ 49-11 原文一個字不刪:那一刀前一版的 49-11 每一行,今天的 49-11 都還在(多重集合)
    old = git_text('%s^:%s' % (dkc, SPEC_REL)) if dkc else None
    s_old = section(old or '', r'^### 49-11 ')
    s_new = section(spec_now, r'^### 49-11 ')
    if s_old and s_new:
        from collections import Counter
        co, cn = Counter(s_old.split('\n')), Counter(s_new.split('\n'))
        miss = [l for l, n in co.items() if cn[l] < n]
        r['③ 49-11'] = {'刀前行數': len(s_old.split('\n')), '今天行數': len(s_new.split('\n')),
                        '刀前有、今天少了的行數': len(miss), '少了的(前 3)': [x[:160] for x in miss[:3]],
                        '刀前 sha': sha_b(s_old.encode('utf-8'))[:16], '今天 sha': sha_b(s_new.encode('utf-8'))[:16]}
    else:
        r['③ 49-11'] = {'切不到': [bool(s_old), bool(s_new)]}
    out['106 · 50-2'] = r

    # ── 108 · 第51部 ───────────────────────────────────────────────────────
    r = {}
    rc, dlog = git('log', '--format=%H %ci %s', '-S', '第 51 部 · 鎖定版 = 審核', '--', SPEC_REL)
    rows = [x for x in dlog.split('\n') if x.strip()]
    r['DC git 第 51 部第一次出現'] = rows[-1][:160] if rows else None
    c51 = rows[-1].split(' ')[0] if rows else None
    rc, names = git('show', '--name-only', '--format=', c51)
    fl = [x.strip().strip('"') for x in names.split('\n') if x.strip()]
    code = [x for x in fl if re.search(r'\.(py|js|html)"?$', x)]
    r['① 那一筆變動檔'] = {'檔數': len(fl), '.py/.js/.html 檔數': len(code), '那幾支(前 12)': code[:12]}
    rc, ci = git('show', '-s', '--format=%ci', c51)
    rc, plog = git('log', '--all', '--format=%h %ci %s', '--since=2026-10-05 00:00', '--until=2026-10-06 00:00', cwd=ROOT)
    r['① 另記:產品 git 2026-10-05 當天的 commit'] = [x[:120] for x in plog.split('\n') if x.strip()]
    r['① 判(照驗收欄括號字面:變動檔裡沒有 .py .js .html)'] = len(code) == 0
    # ② 別節的字一個沒刪;8-3 那一節 fence 內逐字不變、只在 fence 外多一段
    rc, diff = git('diff', '-U0', c51 + '^', c51, '--', SPEC_REL)
    dels = [l for l in diff.split('\n') if l.startswith('-') and not l.startswith('---')]
    adds = [l for l in diff.split('\n') if l.startswith('+') and not l.startswith('+++')]
    before, after = git_text('%s^:%s' % (c51, SPEC_REL)), git_text('%s:%s' % (c51, SPEC_REL))
    s83b, s83a = section(before, r'^## 8-3 ', r'^#{1,2} '), section(after, r'^## 8-3 ', r'^#{1,2} ')
    fb, fa = fences(s83b or ''), fences(s83a or '')
    outb = [l for l in (s83b or '').split('\n')]
    outa = [l for l in (s83a or '').split('\n')]
    r['② 10_SPEC 那一刀 diff'] = {'刪掉的行數': len(dels), '加的行數': len(adds), '刪掉的(前 3)': [x[:120] for x in dels[:3]]}
    r['② 8-3'] = {'切得到(前/後)': [bool(s83b), bool(s83a)], 'fence 數(前/後)': [len(fb), len(fa)],
                 'fence 內逐字相同': fb == fa and len(fb) > 0,
                 '行數(前/後)': [len(outb), len(outa)],
                 'fence 外多出的行數': len(outa) - len(outb)}
    out['108 · 第51部'] = r

    # ── 113 · 52-4 ─────────────────────────────────────────────────────────
    r = {}
    AR = os.path.join(DC, '3_過程', '封存', '落檔_202610')
    bj = json.load(io.open(os.path.join(AR, 'C1303_backup_judge.json'), encoding='utf-8'))
    ap = json.load(io.open(os.path.join(AR, 'C1303_clear_apply.json'), encoding='utf-8'))
    snap = bj['一致快照']['path']
    r1 = {'快照': snap, '存在': os.path.exists(snap)}
    if r1['存在']:
        r1['今天 sha256'] = sha_file(snap)
        r1['落檔 sha256'] = bj['一致快照']['sha256']
        r1['sha 相同'] = r1['今天 sha256'] == r1['落檔 sha256']
        rest = os.path.join(MYBOX, 'c1303_restore')
        shutil.rmtree(rest, ignore_errors=True)
        os.makedirs(rest)
        s0 = sqlite3.connect('file:%s?mode=ro' % snap.replace('\\', '/'), uri=True)
        d0 = sqlite3.connect(os.path.join(rest, 'station.db'))
        s0.backup(d0)
        ic = d0.execute('PRAGMA integrity_check').fetchone()[0]
        d0.close()
        s0.close()
        cnt = counts(os.path.join(rest, 'station.db'))
        pre = bj['刪前逐表列數']
        r1['還原 integrity_check'] = ic
        r1['還原後表數 / 落檔刪前表數'] = [len(cnt), len(pre)]
        r1['還原 vs 刪前 不同的表'] = {t: [pre.get(t), cnt.get(t)] for t in set(pre) | set(cnt) if pre.get(t) != cnt.get(t)}
        # ③ 母體:快照裡 8/7 之前就存在的、或 Jim 建的 Model
        c = sqlite3.connect('file:%s?mode=ro' % os.path.join(rest, 'station.db').replace('\\', '/'), uri=True)
        cols = [x[1] for x in c.execute('PRAGMA table_info(model)')]
        mrows = [dict(zip(cols, x)) for x in c.execute('SELECT * FROM model')]
        c.close()
        old = [m for m in mrows if str(m.get('created_at') or '') < '2026-08-07' or str(m.get('created_by') or '').lower() == 'jim']
        r['③ 母體(快照裡 created_at < 2026-08-07 或 created_by = jim 的 Model)'] = {
            'Model 總數': len(mrows), '母體數': len(old),
            '母體逐顆': [(m.get('model_key'), m.get('created_at'), m.get('created_by')) for m in old],
            'created_at 最早': min(str(m.get('created_at')) for m in mrows) if mrows else None,
            'created_by 有哪些': sorted(set(str(m.get('created_by')) for m in mrows))}
    r['① C-1303 備份'] = r1
    r['③ C-1303 落檔:留下那幾顆有變的'] = ap.get('留下那幾顆有變的')
    r['③ C-1303 落檔:留的 model'] = ap.get('留的 model')
    o13 = git_text('a28f36b4:%s' % OUT_REL) or ''
    blk = o13[o13.find('測試留下的假型體清掉了'):][:4000]
    chg = ap.get('有變的表') or []
    r['② C-1303 02_OUT'] = {'那一則在': '測試留下的假型體清掉了' in o13,
                           '刪掉的 12 顆名字逐顆在那一則裡': sum(1 for k in ap['刪的 model'] if k in blk),
                           '有變的表逐張「| 表 | 前 | 後 |」在那一則裡': sum(1 for x in chg if re.search(r'\|\s*%s\s*\|\s*%d\s*\|\s*%d\s*\|' % (re.escape(x['表']), x['前'], x['後']), blk)),
                           '有變的表數': len(chg)}
    r['④ C-1303 分不出來的'] = {'留下不刪的個數(落檔)': len(ap.get('留的 model') or []),
                              '那一則寫出個數': bool(re.search(r'留下不刪的 9 顆|留的那 9 顆', blk)),
                              '逐顆名字在那一則裡': sum(1 for k in (ap.get('留的 model') or []) if k in blk)}
    # C-1320(中樞第十五則 一4:同一條規則再清一次)
    o20 = git_text('ea5c50c6:%s' % OUT_REL) or ''
    k20 = o20.find('## 2026-10-06 02:3x · 要你知道的 · 不必回\n測試用的假型體清掉了')
    b20 = o20[k20:][:3000] if k20 >= 0 else ''
    b20 = b20.split('\n## ')[0]                        # 只取那一則(到下一則標題為止)
    bf20 = glob.glob(os.path.join(DC, '3_過程', '**', '_c1320_beifen.json'), recursive=True)
    six = ['C879-STD', 'C914-FILL', 'C950M001741', 'C991D-MGR', 'C997-MGR', 'C1013-NOMERGE-0908022633']
    r['C-1320 那一刀'] = {'02_OUT 那一則在': bool(b20), '那一則字數': len(b20),
                         '那一則原文(前 300 字)': b20[:300] if b20 else None,
                         '那一則裡有逐表列數表格(| 表 | 字樣)': '| 表 |' in b20,
                         '那一則裡有「刪前」「刪後」字樣': ['刪前' in b20, '刪後' in b20],
                         '被刪 6 顆的 Model 代號在那一則裡的顆數': sum(1 for k in six if k in b20),
                         '_c1320_beifen.json 找得到': bf20[:1],
                         'bk_c1320 夾': os.path.isdir(r'D:\smartpn-station\bk_c1320_20261006_021437')}
    if bf20:
        bfj = json.load(io.open(bf20[0], encoding='utf-8'))
        r['C-1320 那一刀']['_c1320_beifen.json 鍵'] = list(bfj.keys())[:20]
    out['113 · 52-4'] = r

    # ── 114 · 53-2 ─────────────────────────────────────────────────────────
    r = {}
    tbl = rd(os.path.join(DC, '1_規格', 'IE分批驗收表.md'))
    rows = {}
    for line in tbl.split('\n'):
        m = re.match(r'^\|\s*驗收批\s*(\d+)\s*\|', line)
        if m:
            cells = [x.strip() for x in line.strip().strip('|').split('|')]
            rows[int(m.group(1))] = (cells[1], cells[2])
    PK = os.path.join(DC, '5_產出', '更新包')
    for d in sorted(glob.glob(os.path.join(PK, '第*批_*'))):
        nm = os.path.basename(d)
        n = int(re.match(r'第(\d+)批', nm).group(1))
        prog = [p for p in glob.glob(os.path.join(d, 'program', '**', '*'), recursive=True) if os.path.isfile(p)]
        scopes = [p for p in glob.glob(os.path.join(d, '**', '驗收範圍.md'), recursive=True)]
        x = {'程式檔數': len(prog), '驗收範圍.md 份數': len(scopes)}
        if scopes:
            t = rd(scopes[0])
            hd = t.split('\n')[0][:120]
            x['驗收範圍.md 第一行'] = hd

            def part(head):
                m = re.search(r'^## ' + head + r'.*?\n(.*?)(?=^## |\Z)', t, re.S | re.M)
                return m.group(1).strip() if m else None
            a, b = part('範圍'), part('Jim 怎麼驗')
            x['撈到 範圍 / Jim 怎麼驗'] = [a is not None, b is not None]
            if n in rows:
                ra, rb = rows[n]
                ra2, rb2 = ra.replace('<br>', '\n'), rb.replace('<br>', '\n')
                dd = [l for l in difflib.ndiff(((a or '') + '\n' + (b or '')).split('\n'), (ra2 + '\n' + rb2).split('\n'))
                      if l[:1] in '+-']
                x['表上那一列'] = '驗收批 %d' % n
                x['difflib 逐行不同的行數'] = len(dd)
                x['不同的(前 4)'] = [l[:160] for l in dd[:4]]
            else:
                x['表上那一列'] = None
        r[nm] = x
    r['表上撈到的驗收批'] = sorted(rows)
    out['114 · 53-2'] = r

    # ── 115 · 53-6(另記:程式碼那一層)──────────────────────────────────────
    uk = rd(os.path.join(ROOT, 'flask_backend', 'update_key.py'))
    out['115 · 53-6 另記'] = {'update_key.py「一次只更新到下一包」那一行': [l.strip() for l in uk.split('\n') if '一次只更新到下一包' in l],
                             '更新包夾裡 第N批_ 夾數': len(glob.glob(os.path.join(PK, '第*批_*')))}

    # ── 116 · 53-7 ─────────────────────────────────────────────────────────
    r = {}
    rc, dl = git('log', '--format=%H %ci %s', '-S', '### 53-7 ', '--', SPEC_REL)
    rows7 = [x for x in dl.split('\n') if x.strip()]
    r['DC git 53-7 第一次出現'] = rows7[-1][:140] if rows7 else None
    t7 = rows7[-1].split(' ')[1] + ' ' + rows7[-1].split(' ')[2] if rows7 else None
    rc, pre = git('log', '--all', '-1', '--format=%H %ci', '--until=' + t7, cwd=ROOT)
    rc, post = git('log', '--all', '-1', '--format=%H %ci', '--until=2026-10-06 23:59:59', cwd=ROOT)
    tr = {}
    for k, v in (('刀前(那一刀時點以前最後一顆)', pre.strip()), ('刀後(10-06 收工前最後一顆)', post.strip())):
        h = v.split(' ')[0]
        rc, tid = git('rev-parse', '%s:deploy_129' % h, cwd=ROOT)
        tr[k] = {'commit': v, 'deploy_129 tree': tid.strip()}
    r['① deploy_129'] = tr
    r['① 判'] = tr['刀前(那一刀時點以前最後一顆)']['deploy_129 tree'] == tr['刀後(10-06 收工前最後一顆)']['deploy_129 tree'] != ''
    hit = []
    for p in glob.glob(os.path.join(DC, '2_指令', '00_中樞與執行端往來', '*_中樞_*.md')):
        t = rd(p)
        if '53-7' in t:
            hit.append(os.path.basename(p))
    qb = glob.glob(os.path.join(DC, '1_規格', '**', '規格書修正單_20261007_129取包.md'), recursive=True)
    st = rd(os.path.join(DC, '1_規格', 'IE分批驗收表.md'))
    r['② 往來中樞工單點名 53-7 的'] = hit
    r['② 另記:129取包修正單'] = {'檔': [os.path.relpath(x, DC) for x in qb],
                              '點名 53-7': any('53-7' in rd(x) for x in qb), '寫「1~9」': any('1~9' in rd(x) for x in qb)}
    r['② 另記:分批驗收表 1~9 批狀態欄含「Jim 驗過」的批'] = [n for n in range(1, 10)
                                                     if re.search(r'^\| 驗收批 %d \|.*Jim 驗過' % n, st, re.M)]
    out['116 · 53-7'] = r

    # ── 117 · 53-8 ─────────────────────────────────────────────────────────
    r = {}
    pat = re.compile(r'第[^,，。\s|]{0,8}批可驗,按更新鍵,驗這幾步:')
    files = {'2_指令\\02_OUT.md': os.path.join(DC, '2_指令', '02_OUT.md'),
             '9_歸檔\\autorun_已停用\\02_OUT_20261008整理前_全文.md': os.path.join(DC, '9_歸檔', 'autorun_已停用', '02_OUT_20261008整理前_全文.md'),
             '9_歸檔\\00_看板.md': os.path.join(DC, '9_歸檔', '00_看板.md'),
             '9_歸檔\\autorun_已停用\\00_看板_同名重複_20261024.md': os.path.join(DC, '9_歸檔', 'autorun_已停用', '00_看板_同名重複_20261024.md'),
             '3_過程\\回覆歷史.md': os.path.join(DC, '3_過程', '回覆歷史.md')}
    for k, p in files.items():
        t = rd(p) if os.path.exists(p) else None
        r[k] = None if t is None else {'形狀命中': len(pat.findall(t)), '含「批可驗」': t.count('批可驗')}
    rc, gl = git('log', '--all', '--format=%h %ci', '-S', '批可驗,按更新鍵,驗這幾步', '--', OUT_REL, 'DC/00_看板.md')
    r['DC git 歷史(02_OUT / 00_看板 任一版本加過或刪過那一句的 commit)'] = [x for x in gl.split('\n') if x.strip()]
    r['00_看板.md 現在在 DC 根'] = os.path.exists(os.path.join(DC, '00_看板.md'))
    out['117 · 53-8'] = r

    # ── 119 · agent §二(程式碼那一層)/ 120 (i)(程式碼那一層)─────────────
    r = {}
    ext = []
    for p in glob.glob(os.path.join(ROOT, 'flask_backend', '*.py')):
        for i, l in enumerate(rd(p).split('\n'), 1):
            s = l.split('#')[0]
            if re.search(r'anthropic|openai|api\.claude|claude\.ai|https?://(?!127\.0\.0\.1|localhost)', s, re.I):
                ext.append('%s:%d %s' % (os.path.basename(p), i, s.strip()[:120]))
    r['flask_backend 非註解行有外部網址 / AI SDK 字樣的'] = ext
    rc, routes = git('grep', '-n', "@app.route('/api/", '--', 'flask_backend/app.py', cwd=ROOT)
    rr = [x.split(':', 2)[2].strip() for x in routes.split('\n') if x.strip()]
    r['/api 路由總數'] = len(rr)
    r['路由名含 qa / ask / chat / question / llm / ai 的'] = [x for x in rr if re.search(r"/api/[^']*(qa|ask|chat|question|llm|/ai\b)", x, re.I)]
    r['路由名含 agent 的(另記)'] = [x for x in rr if 'agent' in x]
    qa = {}
    for f in ('ie_list.html', 'ie_model_edit.html', 'bianche.html', 'app_shell.html'):
        t = rd(os.path.join(ROOT, f))
        qa[f] = {'問答': t.count('問答'), '提問': t.count('提問'), '<textarea': t.lower().count('<textarea'),
                 '/api/agent': t.count('/api/agent')}
    r['IE / 編制表頁檔案字面'] = qa
    out['119 · agent §二'] = r
    r = {}
    for nm in ('tongcai', 'dianno', 'dacu'):
        hits = []
        for p in glob.glob(os.path.join(ROOT, 'flask_backend', '*.py')) + glob.glob(os.path.join(ROOT, '*.html')) + glob.glob(os.path.join(ROOT, '*.js')):
            for i, l in enumerate(rd(p).split('\n'), 1):
                if nm in l.lower():
                    hits.append('%s:%d %s' % (os.path.basename(p), i, l.strip()[:100]))
        r[nm] = {'產品碼出現處數': len(hits), '前 3': hits[:3]}
    src = rd(os.path.join(ROOT, 'flask_backend', 'database.py'))
    m = re.search(r'def verify_login\(.*?\n(?=def )', src, re.S)
    r['verify_login 原文'] = m.group(0)[:1500] if m else None
    out['120 · (i) 程式碼'] = r
    save('b08_pure.json', out)
    return 0


# ══ api 段 ═══════════════════════════════════════════════════════════════════
class Raw:
    """跟 P13.Client 一樣登入,另外記最後網址(看有沒有被轉去登入頁)。"""

    def __init__(self, srv, username, pw):
        self.srv = srv
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.login = self.call('POST', '/api/login', {'username': username, 'password': pw})

    def call(self, method, path, body=None, raw=False):
        data = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(self.srv.base + path, data=data, method=method,
                                     headers={'Content-Type': 'application/json'} if data else {})
        try:
            r = self.op.open(req, timeout=120)
            b, st, url = r.read(), r.status, r.geturl()
        except urllib.error.HTTPError as e:
            b, st, url = e.read(), e.code, e.geturl()
        if raw:
            return st, url, b
        try:
            return st, json.loads(b.decode('utf-8'))
        except Exception:
            return st, {'_raw_len': len(b)}


def netstat_remote(pid):
    r = subprocess.run(['netstat', '-ano'], capture_output=True, encoding='utf-8', errors='replace')
    rows = []
    for l in r.stdout.split('\n'):
        p = l.split()
        if len(p) >= 5 and p[0] == 'TCP' and p[-1] == str(pid):
            fa = p[2]
            host = fa.rsplit(':', 1)[0].strip('[]')
            rows.append({'local': p[1], 'foreign': fa, 'state': p[3], '對外': host not in ('127.0.0.1', '0.0.0.0', '::', '::1', '*')})
    return rows


def seg_api():
    print('第 2 段 / 共 3 段:api', flush=True)
    stt = json.load(io.open(B05_STATE, encoding='utf-8'))
    out = {'5140 sha 開場': P13.live_sha(), 'tree': stt['root']}
    # (e) 用 5140 複本裡送審筆數最多的那一個 editor(只在沙盒改它的密碼;落檔只記 id)
    lc = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    lc.row_factory = sqlite3.Row
    eds = [dict(x) for x in lc.execute("SELECT id, username FROM sys_users WHERE role='data_entry' AND active=1")]
    rv_cols = [x[1] for x in lc.execute('PRAGMA table_info(ie_review)')]
    who_col = next((c for c in ('submitted_by', 'submitter', 'created_by', 'editor') if c in rv_cols), None)
    best = None
    if who_col:
        sc = [(lc.execute('SELECT count(*) FROM ie_review WHERE %s=?' % who_col, (e['username'],)).fetchone()[0], e) for e in eds]
        sc.sort(key=lambda x: -x[0])
        best = sc[0] if sc and sc[0][0] > 0 else None
    lc.close()
    if best:
        P13.USERS['realed'] = (best[1]['username'], best[1]['username'], 'data_entry')
    srv = P13.Srv(stt['root'], 5981, 'b08api', src=LIVE)
    PW = P13.PW
    try:
        db = srv.db
        C = {k: Raw(srv, P13.USERS[k][0], PW) for k in ('admin', 'manager', 'editor', 'viewer', 'agent')}
        out['登入'] = {k: c.login[0] for k, c in C.items()}
        # ══ 118 · agent §一 ══
        r = {}
        pages = {}
        for pth in PAGES:
            row = {}
            for k in ('agent', 'viewer'):
                st, url, b = C[k].call('GET', pth, raw=True)
                row[k] = {'HTTP': st, '轉去登入頁': '/login' in url, 'bytes': len(b)}
            pages[pth] = row
        r['① 頁面'] = pages
        mid = 4
        hid = one(db, 'SELECT min(header_id) FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', mid)
        sid = one(db, 'SELECT min(id) FROM model_ie_stage WHERE model_id=?', mid)
        mt = one(db, 'SELECT min(id) FROM machine_type')
        prow = q(db, 'SELECT segment, zone, seq, stage_id FROM model_ie_process WHERE model_id=? ORDER BY id LIMIT 1', mid)
        body = dict(prow[0]) if prow else {'segment': 'cutting', 'zone': '裁斷機', 'seq': 1}
        hid2 = one(db, 'SELECT min(header_id) FROM ob_articles WHERE header_id IS NOT NULL AND header_id<>?', hid)
        # 核准 / 反審核要有一筆真的送審:沙盒複本裡 editor 沒有分派、ie_review 0 列 ⇒ 只在沙盒庫補一筆分派,editor 走 API 送一筆;
        # 再另送一筆由 manager 核准(反審核要打在已核准那一筆)。5140 真庫不動。
        prep = {'ie_review 列數(開場)': one(db, 'SELECT count(*) FROM ie_review')}
        eid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        c_ = sqlite3.connect(db)
        c_.execute('INSERT OR IGNORE INTO ie_assignments(header_id, user_id) VALUES (?, ?)', (hid, eid))
        c_.commit()
        c_.close()
        prep['沙盒庫補一筆分派'] = {'header_id': hid, 'model_id': mid}
        s1, j1 = C['editor'].call('PUT', '/api/model/%d/ie_row' % mid, dict(body, eolr=60, actual_operators=5.0))
        s2, j2 = C['editor'].call('POST', '/api/model/%d/review/submit' % mid, {'eolr': 60})
        prep['editor 填一格 / 送審'] = [s1, s2, str(j2.get('error'))[:60] if isinstance(j2, dict) else None]
        rid = one(db, "SELECT max(id) FROM ie_review WHERE status='pending'")
        rid_ok = None
        if rid:
            s3, j3 = C['manager'].call('POST', '/api/ie/review/%d/approve' % rid, {})
            prep['manager 核准(做出一筆已核准給反審核)'] = s3
            rid_ok = rid
            C['editor'].call('PUT', '/api/model/%d/ie_row' % mid, dict(body, eolr=120, actual_operators=6.0))
            s4, j4 = C['editor'].call('POST', '/api/model/%d/review/submit' % mid, {'eolr': 120})
            prep['editor 再送一筆(120)'] = s4
            rid = one(db, "SELECT max(id) FROM ie_review WHERE status='pending'")
        prep['待核准那一筆 / 已核准那一筆'] = [rid, rid_ok]
        r['② 前置(只在沙盒庫)'] = prep
        W = [('新增', 'POST', '/api/machine_types', {'segment': 'Stitching', 'seq': 99, 'name_zh': 'B08-AGENT-X', 'name_vi': 'B08-AGENT-X'}),
             ('修改', 'PUT', '/api/model/%d/ie_row' % mid, dict(body, eolr=60, actual_operators=9.0)),
             ('刪除', 'DELETE', '/api/machine_types/%s' % mt, None),
             ('送審', 'POST', '/api/model/%d/review/submit' % mid, {'eolr': 60}),
             ('核准', 'POST', '/api/ie/review/%s/approve' % rid, {}),
             ('鎖定', 'POST', '/api/model/%d/lock' % mid, {'eolr': 60}),
             ('反審核', 'POST', '/api/ie/review/%s/unapprove' % rid_ok, {}),
             ('匯入 IE', 'POST', '/api/ie/import/apply', {'target_header_id': hid, 'source_header_id': hid2,
                                                         'segment': body.get('segment'), 'zone': body.get('zone'), 'overwrite': True}),
             ('匯入 總結欄位', 'POST', '/api/summary/import/commit', {}),
             ('匯入 LC', 'POST', '/api/lc/import/commit', {})]
        c0 = counts(db)
        wr = {}
        for nm, m, pth, b in W:
            st, j = C['agent'].call(m, pth, b)
            wr[nm] = {'path': '%s %s' % (m, pth), 'HTTP': st, 'error': str(j.get('error'))[:80] if isinstance(j, dict) else None}
        c1 = counts(db)
        r['② 寫入 API(agent)'] = wr
        r['② 打完前後逐表列數不同的表'] = {t: [c0.get(t), c1.get(t)] for t in set(c0) | set(c1)
                                    if c0.get(t) != c1.get(t) and t not in ('activity_log', 'system_log', 'error_log')}
        # 對照組:同一支「修改」由 manager 打(也該擋)、「新增」由 admin 打(該過)
        st, j = C['admin'].call('POST', '/api/machine_types', {'segment': 'Stitching', 'seq': 98, 'name_zh': 'B08-ADMIN-CTRL', 'name_vi': 'B08-ADMIN-CTRL'})
        r['② 對照組 admin 新增機器名稱'] = {'HTTP': st, 'ok': j.get('ok') if isinstance(j, dict) else None,
                                      'error': str(j.get('error'))[:60] if isinstance(j, dict) else None}
        if rid:
            st, j = C['manager'].call('POST', '/api/ie/review/%d/approve' % rid, {})
            r['② 對照組 manager 核准同一筆'] = {'HTTP': st, 'ok': j.get('ok') if isinstance(j, dict) else None}
        # 查詢記錄(第 5 條):manager、admin 看得到
        ql = {}
        for k in ('manager', 'admin', 'editor', 'viewer', 'agent'):
            st, j = C[k].call('GET', '/api/agent/query_log')
            st2, url, b = C[k].call('GET', '/agent-log', raw=True)
            ql[k] = {'/api/agent/query_log': st, '筆數': len(j.get('log') or []) if isinstance(j, dict) else None,
                     '/agent-log': st2, '轉去登入頁': '/login' in url}
        st, j = C['admin'].call('POST', '/api/agent/query', {'q': '裁斷有幾個分區'})
        st2, j2 = C['admin'].call('GET', '/api/agent/query_log')
        ql['admin 問一次之後'] = {'query HTTP': st, 'query_log 筆數': len(j2.get('log') or []),
                               '最新一筆鍵': sorted((j2.get('log') or [{}])[0].keys()) if j2.get('log') else None}
        r['③ 查詢記錄'] = ql
        # 第 4 條:審核記錄的「來源」—— API 那一層
        hv = {}
        for k in ('manager', 'agent'):
            st, j = C[k].call('GET', '/api/ie/review/history')
            L = j if isinstance(j, list) else (j.get('rows') or j.get('history') or j.get('reviews') or []) if isinstance(j, dict) else []
            hv[k] = {'HTTP': st, '列數': len(L),
                     '逐列 (source, reviewer / submitted_by)': [(x.get('source'), x.get('reviewed_by') or x.get('reviewer'), x.get('submitted_by'))
                                                                for x in L[:6] if isinstance(x, dict)],
                     '列的鍵': sorted(L[0].keys()) if L and isinstance(L[0], dict) else (sorted(j.keys()) if isinstance(j, dict) else None)}
        r['④ /api/ie/review/history(來源)'] = hv
        cols = [x['name'] for x in q(db, 'PRAGMA table_info(ie_review)')]
        r['④ ie_review 欄'] = {'有 source 欄': 'source' in cols,
                              '沙盒那兩筆的 source': [dict(x) for x in q(db, 'SELECT id, status, source FROM ie_review')] if 'source' in cols else None}
        # 第 6 條:agent 帳號存在時,系統對外連線數 = 0(站的 pid 的 TCP 連線,遠端不是本機的)
        ns = netstat_remote(srv.p.pid)
        r['⑤ 對外連線(站 pid %d)' % srv.p.pid] = {'TCP 列數': len(ns), '遠端不是本機的': [x for x in ns if x['對外']]}
        out['118 · agent §一'] = r

        # ══ 120 · 帳號管理 (a)~(g)(i) ══
        r = {}
        st, j = C['admin'].call('GET', '/api/users')
        r['(a) admin can_create'] = j.get('me', {}).get('can_create')
        st, j = C['admin'].call('POST', '/api/users', {'username': 'b08_mgr2', 'display_name': 'B08M2', 'role': 'manager', 'password': PW + 'm'})
        r['(a) admin 建 manager'] = {'HTTP': st, 'ok': j.get('ok')}
        for rl in ('data_entry', 'read_only'):
            st, j = C['admin'].call('POST', '/api/users', {'username': 'b08_a_%s' % rl[:2], 'display_name': 'x', 'role': rl, 'password': PW + 'x'})
            r['(a) admin 直打建 %s' % rl] = {'HTTP': st, 'ok': j.get('ok')}
        st, j = C['manager'].call('GET', '/api/users')
        r['(b) manager can_create'] = j.get('me', {}).get('can_create')
        for rl, un in (('data_entry', 'b08_ed2'), ('read_only', 'b08_vw2')):
            st, j = C['manager'].call('POST', '/api/users', {'username': un, 'display_name': un, 'role': rl, 'password': PW + 'e'})
            r['(b) manager 建 %s' % rl] = {'HTTP': st, 'ok': j.get('ok')}
        st, j = C['manager'].call('POST', '/api/users', {'username': 'b08_mgr3', 'display_name': 'x', 'role': 'manager', 'password': PW + 'x'})
        r['(b) manager 直打建 manager'] = {'HTTP': st, 'ok': j.get('ok')}
        for k in ('editor', 'viewer'):
            s1, _ = C[k].call('GET', '/api/users')
            s2, _ = C[k].call('POST', '/api/users', {'username': 'b08_x_' + k, 'display_name': 'x', 'role': 'read_only', 'password': PW + 'x'})
            s3, _ = C[k].call('GET', '/api/account_log')
            s4, url, _ = C[k].call('GET', '/admin/users', raw=True)
            r['(c) %s 直打' % k] = {'GET /api/users': s1, 'POST /api/users': s2, 'GET /api/account_log': s3, '/admin/users 頁': s4,
                                   '/admin/users 轉去登入頁': '/login' in url}
        st, j = C['admin'].call('POST', '/api/users', {'username': 'b08_agent2', 'display_name': 'x', 'role': 'agent', 'password': PW + 'g'})
        r['(d) admin 建 agent'] = {'HTTP': st, 'ok': j.get('ok')}
        st, j = C['manager'].call('POST', '/api/users', {'username': 'b08_agent3', 'display_name': 'x', 'role': 'agent', 'password': PW + 'g'})
        r['(d) manager 直打建 agent'] = {'HTTP': st, 'ok': j.get('ok')}
        dq = {}
        for k in ('admin', 'manager', 'editor', 'viewer', 'agent'):
            st, j = C[k].call('POST', '/api/agent/query', {'q': '總表有幾列'})
            dq[k] = st
        r['(d) /api/agent/query 逐角色'] = dq
        # (e) 停用一個 editor
        e = {}
        if best:
            uid = best[1]['id']
            cnt_tbl = {}
            for t in ('ie_review', 'ie_edit_log', 'activity_log', 'model_ie_stage', 'change_log'):
                cols = [x['name'] for x in q(db, 'PRAGMA table_info(%s)' % t)]
                for cc in cols:
                    if cc in ('submitted_by', 'username', 'created_by', 'editor', 'changed_by', 'who', 'user'):
                        cnt_tbl['%s.%s' % (t, cc)] = one(db, 'SELECT count(*) FROM %s WHERE %s=?' % (t, cc), best[1]['username'])
            ce = Raw(srv, best[1]['username'], PW)
            e['停用前登入'] = ce.login[0]
            st, j = C['manager'].call('PUT', '/api/users/%d' % uid, {'active': 0})
            e['manager 停用'] = {'HTTP': st, 'ok': j.get('ok')}
            ce2 = Raw(srv, best[1]['username'], PW)
            e['停用後登入'] = ce2.login[0]
            st, j = ce.call('GET', '/api/ie_model_list')
            e['停用前登入的那個 session 再打 API'] = st
            cnt2 = {}
            for k in cnt_tbl:
                t, cc = k.split('.')
                cnt2[k] = one(db, 'SELECT count(*) FROM %s WHERE %s=?' % (t, cc), best[1]['username'])
            e['記錄筆數 停用前 / 停用後'] = {k: [cnt_tbl[k], cnt2[k]] for k in cnt_tbl}
            e['樣本'] = '5140 複本裡送審筆數最多的那一個 editor(user id %d,送審 %d 筆;帳號名不落檔)' % (uid, best[0])
        else:
            # 5140 複本 ie_review 0 列 ⇒ 用沙盒自建的 editor(上面 118 前置已真的填格、送審兩筆)
            uid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
            cnt_tbl = {'ie_review.submitted_by': one(db, "SELECT count(*) FROM ie_review WHERE submitted_by='editor'")}
            for t in ('ie_edit_log', 'model_ie_row_actual', 'activity_log'):
                cols = [x['name'] for x in q(db, 'PRAGMA table_info(%s)' % t)]
                for cc in cols:
                    if cc in ('username', 'updated_by', 'created_by', 'editor', 'changed_by', 'who', 'user'):
                        cnt_tbl['%s.%s' % (t, cc)] = one(db, 'SELECT count(*) FROM %s WHERE %s=?' % (t, cc), 'editor')
            ce = Raw(srv, 'editor', PW)
            e['停用前登入'] = ce.login[0]
            st, j = C['manager'].call('PUT', '/api/users/%d' % uid, {'active': 0})
            e['manager 停用'] = {'HTTP': st, 'ok': j.get('ok')}
            ce2 = Raw(srv, 'editor', PW)
            e['停用後登入'] = ce2.login[0]
            st, j = ce.call('GET', '/api/ie_model_list')
            e['停用前登入的那個 session 再打 API'] = st
            e['記錄筆數 停用前 / 停用後'] = {k: [v, one(db, 'SELECT count(*) FROM %s WHERE %s=?' % tuple(k.split('.')), 'editor')]
                                     for k, v in cnt_tbl.items()}
            st, j = C['manager'].call('GET', '/api/ie/review/history')
            L = j if isinstance(j, list) else (j.get('rows') or j.get('history') or j.get('reviews') or []) if isinstance(j, dict) else []
            e['停用後 manager 看審核記錄裡 editor 送的列數'] = sum(1 for x in L if isinstance(x, dict) and x.get('submitted_by') == 'editor')
            e['樣本'] = '5140 複本 ie_review 0 列 ⇒ 用沙盒自建 editor(本段 118 前置真的送審 2 筆)'
        r['(e)'] = e
        # (f) 新帳號首次登入被強制改密碼;admin / manager 畫面上看不到別人的密碼
        nv = Raw(srv, 'b08_vw2', PW + 'e')
        st, j = nv.call('GET', '/api/ie_model_list')
        r['(f) 新帳號首次登入'] = {'login HTTP': nv.login[0], 'must_change_password': nv.login[1].get('must_change_password'),
                               '接著打 /api/ie_model_list': st, 'error': str(j.get('error'))[:60] if isinstance(j, dict) else None}
        leak = {}
        for k in ('admin', 'manager'):
            st, url, b = C[k].call('GET', '/api/users', raw=True)
            t = b.decode('utf-8', 'replace')
            ks = set()
            try:
                for u in json.loads(t).get('users', []):
                    ks |= set(u.keys())
            except Exception:
                pass
            leak[k] = {'使用者物件的鍵': sorted(ks), '含 password / hash 字樣的鍵': [x for x in ks if re.search('pass|hash|pw', x, re.I)],
                       '回應裡出現本趟密碼字串': (PW in t) or ((PW + 'e') in t)}
        r['(f) /api/users 回應'] = leak
        # (g) 帳號操作記錄:建 / 停用 / 重設
        st, j = C['manager'].call('GET', '/api/users')
        nvid = next((u['id'] for u in j.get('users', []) if u.get('username') == 'b08_vw2'), None)
        st, j = C['manager'].call('POST', '/api/users/%s/reset_password' % nvid, {'new_password': PW + 'r'})
        r['(g) manager 重設 b08_vw2'] = {'HTTP': st, 'ok': j.get('ok')}
        lg = {}
        for k in ('admin', 'manager'):
            st, j = C[k].call('GET', '/api/account_log')
            L = j.get('log') or []
            lg[k] = {'HTTP': st, '筆數': len(L), '鍵': sorted(L[0].keys()) if L else None,
                     '本趟的(前 8)': [{kk: v for kk, v in x.items() if kk not in ('id',)} for x in L
                                     if 'b08_' in json.dumps(x, ensure_ascii=False) or x.get('target') == 'editor'
                                     or (best and str(best[1]['id']) in json.dumps(x))][:8],
                     '動作種類': sorted(set(x.get('action') for x in L))}
        # 停用那一筆的對象是真帳號名 ⇒ 落檔前換成 id
        if best:
            s = json.dumps(lg, ensure_ascii=False).replace(best[1]['username'], '<user %d>' % best[1]['id'])
            lg = json.loads(s)
        r['(g) /api/account_log'] = lg
        # (i) 三個免密碼帳號
        ii = {}
        for nm in ('tongcai', 'dianno', 'dacu'):
            n = one(db, 'SELECT count(*) FROM sys_users WHERE lower(username)=?', nm)
            t1 = Raw(srv, nm, '')
            t2 = Raw(srv, nm, None)
            ii[nm] = {'沙盒庫裡筆數': n, '帳號名 + 空密碼 登入': t1.login[0], '只給帳號名 登入': t2.login[0],
                      '登入回 ok': [t1.login[1].get('ok'), t2.login[1].get('ok')]}
        n5140 = None
        lc = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
        n5140 = {nm: lc.execute('SELECT count(*) FROM sys_users WHERE lower(username)=?', (nm,)).fetchone()[0] for nm in ('tongcai', 'dianno', 'dacu')}
        nacc = lc.execute('SELECT role, count(*) FROM sys_users GROUP BY role').fetchall()
        lc.close()
        r['(i)'] = ii
        r['(i) 5140 唯讀現撈三個帳號筆數'] = n5140
        r['(h) 另記:5140 唯讀現撈帳號數(依角色)'] = dict(nacc)
        out['120 · 帳號管理'] = r
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    s = json.dumps(out, ensure_ascii=False)
    if best:
        assert best[1]['username'] not in s.replace('<user', ''), '真帳號名混進落檔'
    save('b08_api.json', out)
    return 0


# ══ ui 段 ════════════════════════════════════════════════════════════════════
JS_BTNS = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return r.width>0&&r.height>0&&cs.visibility!=='hidden'&&cs.display!=='none';};
  const bs=[...document.querySelectorAll('button, a.btn, input[type=button], input[type=submit], [role=button]')].filter(vis);
  const W=/送審|核准|通過|儲存|另存|駁回|鎖定|解鎖|反審核|匯入|新增|刪除|插入|撤回/;
  return {看得到的鈕:bs.length, 寫入類鈕:bs.map(b=>(b.textContent||b.value||'').trim()).filter(t=>W.test(t)).slice(0,30),
          可鍵入格:document.querySelectorAll('#grid input:not([disabled]):not([readonly]), #grid select:not([disabled])').length,
          id鈕:['#btn-save','#btn-submit-review','#btn-save-as'].map(s=>{const e=document.querySelector(s);return [s, !!e, !!(e&&vis(e))];})};
}"""
JS_QA = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;};
  const c=[...document.querySelectorAll('textarea, input[type=text], input:not([type]), [contenteditable=true], [id*=chat i], [id*=qa i], [id*=ask i], [class*=chat i], [class*=qa-] , [placeholder*=問]')];
  const qa=c.filter(e=>{const t=((e.getAttribute('placeholder')||'')+' '+(e.id||'')+' '+(e.className||'')+' '+(e.getAttribute('aria-label')||''));
     return /問答|提問|問題|ask|chat|qa\b|question|AI/i.test(t);});
  return {候選節點:c.length, 問答框節點:qa.length, 看得到的問答框:qa.filter(vis).length,
          body含問答二字:(document.body.innerText||'').includes('問答')};
}"""
JS_HIST = r"""()=>{
  const ths=[...document.querySelectorAll('table thead th')].map(t=>(t.textContent||'').trim());
  const tbs=[...document.querySelectorAll('table')];
  const out=[];
  tbs.forEach(t=>{const h=[...t.querySelectorAll('thead th')].map(x=>(x.textContent||'').trim());
     const i=h.indexOf('來源'); if(i<0) return;
     const rows=[...t.querySelectorAll('tbody tr')].map(r=>[...r.children].map(td=>(td.textContent||'').trim()));
     out.push({欄:h, 來源欄位置:i, 列數:rows.length, 來源欄值:[...new Set(rows.map(r=>r[i]))].slice(0,12),
               誰欄值:h.indexOf('誰')>=0?[...new Set(rows.map(r=>r[h.indexOf('誰')]))].slice(0,12):null,
               來源與誰不同的列:h.indexOf('誰')>=0?rows.filter(r=>r[i]!==r[h.indexOf('誰')]).length:null});});
  return {全頁表頭:ths, 有來源欄的表:out};
}"""


def patch_run(src_name, pt, args, env_extra, tag, timeout=1500):
    src = rd(os.path.join(DCT, src_name))
    hit = {}
    for a, b in pt:
        hit[a[:40]] = src.count(a)
        src = src.replace(a, b)
    tdir = os.path.join(MYBOX, 'tools')
    os.makedirs(tdir, exist_ok=True)
    tp = os.path.join(tdir, src_name)
    io.open(tp, 'w', encoding='utf-8', newline='').write(src)
    tmp = os.path.join(MYBOX, 'tmp_' + tag)
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', TEMP=tmp, TMP=tmp, **env_extra)
    t0 = time.time()
    r = subprocess.run([PY, tp] + args, capture_output=True, encoding='utf-8', errors='replace', env=env, cwd=MYBOX, timeout=timeout)
    return {'改了哪幾個常數(各命中次數)': hit, 'rc': r.returncode, 'sec': round(time.time() - t0, 1),
            'tail': (r.stdout + r.stderr)[-2500:]}


def seg_ui():
    print('第 3 段 / 共 3 段:ui', flush=True)
    stt = json.load(io.open(B05_STATE, encoding='utf-8'))
    out = {'5140 sha 開場': P13.live_sha()}
    srv = P13.Srv(stt['root'], 5982, 'b08ui', src=LIVE)
    shots = os.path.join(MYBOX, 'shots')
    os.makedirs(shots, exist_ok=True)
    try:
        # ── C-1262 驗收工具原樣重跑(50-2 ④、50-3 ①~⑤):只換 BASE / PW / OUT,樣本 model 5 eolr 120 → model 4 eolr 60 ──
        print('  C-1262 _c1262_yanshou 沙盒重跑', flush=True)
        out['C-1262 _c1262_yanshou 沙盒重跑'] = patch_run('_c1262_yanshou.py', [
            ("BASE = 'http://127.0.0.1:5140'", "BASE = os.environ['B08_BASE']"),
            ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B08_PW']"),
            ("OUT = os.path.join(TOOLS, '_c1262_yanshou_out.json')", "OUT = os.path.join(os.environ['B08_OUT'], '_c1262_yanshou_out.json')"),
            ("EOLR = 120", "EOLR = 60"),
            ("MODEL_OF = {'editor': 5, 'manager': 5, 'admin': 5, 'viewer': 1}", "MODEL_OF = {'editor': 4, 'manager': 4, 'admin': 4, 'viewer': 4}"),
            ("goto_edit(pg3, 5, 'cutting')", "goto_edit(pg3, 4, 'cutting')"),
        ], [], {'B08_BASE': srv.base, 'B08_PW': P13.PW, 'B08_OUT': MYBOX}, 'c1262')
        # ── C-1299 真畫面量表原樣重跑(52-2):只換 SB / BASE / PW / SHOT / OUT ──
        print('  C-1299 _c1299_zhen52 沙盒重跑', flush=True)
        out['C-1299 _c1299_zhen52 沙盒重跑'] = patch_run('_c1299_zhen52.py', [
            ("SB = json.loads(io.open(ROOT + r'\\DC\\3_過程\\_c1299_sbstation.json',\n                        encoding='utf-8').read())",
             "SB = {'port': int(os.environ['B08_PORT'])}"),
            ("PW = '〔密碼不記錄 · 往來041〕'", "PW = os.environ['B08_PW']"),
            ("SHOT = ROOT + r'\\DC\\5_產出\\10-05_第3批'", "SHOT = os.path.join(os.environ['B08_OUT'], 'c1299_shots')"),
            ("OUT = ROOT + r'\\DC\\3_過程\\C1299_52_真畫面.json'", "OUT = os.path.join(os.environ['B08_OUT'], 'C1299_52_真畫面.json')"),
        ], [], {'B08_PORT': str(srv.port), 'B08_PW': P13.PW, 'B08_OUT': MYBOX}, 'c1299')
        # ── 自寫:agent 畫面 / 審核記錄來源欄 / 問答框 / 帳號管理入口 ──
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            res = {}
            for role in ('agent', 'viewer', 'editor', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.set_default_timeout(30000)
                rr = {}
                for pth in ('/ie-list', '/ie-edit?model_id=4&eolr=60&segment=cutting', '/ie/reviews', '/bianche', '/models', '/admin/users', '/agent-log'):
                    resp = pg.goto(srv.base + pth, wait_until='domcontentloaded')
                    try:
                        pg.wait_for_load_state('networkidle', timeout=15000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(1200)
                    x = {'HTTP': resp.status if resp else None, '網址': pg.url.replace(srv.base, '')}
                    x.update(pg.evaluate(JS_BTNS))
                    if pth in ('/ie-list', '/ie-edit?model_id=4&eolr=60&segment=cutting', '/bianche'):
                        x['問答框'] = pg.evaluate(JS_QA)
                    if pth == '/ie/reviews':
                        try:
                            pg.click('#tab-hist, [data-tab=hist], text=審核記錄', timeout=3000)
                            pg.wait_for_timeout(1500)
                        except Exception as e:
                            x['點歷史頁籤'] = str(e)[:80]
                        x['審核記錄'] = pg.evaluate(JS_HIST)
                    if pth == '/admin/users':
                        x['新增鈕字'] = pg.evaluate("()=>[...document.querySelectorAll('#add-btns button')].map(b=>(b.textContent||'').trim())")
                        x['body 含本趟密碼'] = pg.evaluate("(p)=>document.body.innerText.includes(p)", P13.PW)
                        x['密碼型輸入框之外有密碼欄'] = pg.evaluate("()=>[...document.querySelectorAll('#tbl thead th')].map(t=>(t.textContent||'').trim())")
                    if pth == '/agent-log':
                        x['表'] = pg.evaluate("()=>{const t=document.querySelector('table');return t?{表頭:[...t.querySelectorAll('thead th')].map(x=>(x.textContent||'').trim()),列數:t.querySelectorAll('tbody tr').length}:null}")
                    nav = pg.evaluate("()=>[...document.querySelectorAll('a[href*=\"admin/users\"], [onclick*=\"admin/users\"]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0;}).length")
                    x['看得到的帳號管理入口'] = nav
                    rr[pth] = x
                    pg.screenshot(path=os.path.join(shots, '%s_%s.png' % (role, re.sub(r'[^a-z]+', '_', pth.split('?')[0]))), full_page=False)
                res[role] = rr
                ctx.close()
            br.close()
        out['自寫 ui'] = res
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b08_ui.json', out)
    return 0


JS_THS = r"""()=>{
  const wrap=document.querySelector('.wrap'); const wr=wrap.getBoundingClientRect();
  const ths=[...document.querySelectorAll('#grid thead th')];
  const o=ths.map(t=>{const r=t.getBoundingClientRect();const cs=getComputedStyle(t);
     return {字:(t.textContent||'').trim().slice(0,10), w:Math.round(r.width), h:Math.round(r.height), top:Math.round(r.top*10)/10,
             bottom:Math.round(r.bottom*10)/10, display:cs.display, 看得到:r.width>0&&r.height>0,
             不合:(r.top<wr.top-1||r.bottom>window.innerHeight+1)};});
  return {wrapTop:Math.round(wr.top*10)/10, scrollTop:Math.round(wrap.scrollTop), vh:window.innerHeight, 顆數:o.length,
          看得到的:o.filter(x=>x.看得到).length, 看得到又不合:o.filter(x=>x.看得到&&x.不合).length,
          隱藏的:o.filter(x=>!x.看得到).length, 隱藏又被算不合:o.filter(x=>!x.看得到&&x.不合).length,
          看得到又不合的前5:o.filter(x=>x.看得到&&x.不合).slice(0,5), 隱藏的前5:o.filter(x=>!x.看得到).slice(0,5)};
}"""
JS_EDITSCROLL = r"""()=>{
  const de=document.documentElement, w=document.querySelector('.wrap');
  const t=document.querySelector('table.zt'); const th=t?t.querySelector('thead th'):null;
  const tr=t?t.getBoundingClientRect():null;
  return {doc:{scrollHeight:de.scrollHeight, clientHeight:de.clientHeight, scrollY:Math.round(window.scrollY)},
          wrap:w?{scrollHeight:w.scrollHeight, clientHeight:w.clientHeight, scrollTop:Math.round(w.scrollTop)}:null,
          第一張表:t?{zone:(t.querySelector('tr.zone-h')||{textContent:''}).textContent.trim().slice(0,12), top:Math.round(tr.top*10)/10, bottom:Math.round(tr.bottom*10)/10}:null,
          headTop:th?Math.round(th.getBoundingClientRect().top*10)/10:null,
          th_position:th?getComputedStyle(th).position:null,
          pbadge節點:document.querySelectorAll('.pbadge').length, hdr1組頭:document.querySelectorAll('thead tr.hdr1 th[data-ph1]').length,
          組頭字:[...document.querySelectorAll('thead tr.hdr1 th[data-ph1]')].map(x=>(x.textContent||'').trim().slice(0,10)).slice(0,12),
          凍結欄:[...new Set([...document.querySelectorAll('thead th.frz')].map(x=>(x.textContent||'').trim().slice(0,6)))],
          逐張表:[...document.querySelectorAll('table.zt')].map(x=>{const z=x.querySelector('tr.zone-h');const h=x.querySelector('thead tr.hdr2 th')||x.querySelector('thead th');
                 const r=x.getBoundingClientRect();
                 return {zone:z?(z.textContent||'').trim().slice(0,8):'', data_zone:(x.querySelector('[data-zone]')||{getAttribute:()=>null}).getAttribute('data-zone'),
                         表top:Math.round(r.top), 表bottom:Math.round(r.bottom), 欄頭top:h?Math.round(h.getBoundingClientRect().top*10)/10:null};})};
}"""


def seg_ui2():
    """補量(前提斷言):52-2 ② 的 th 分看得到 / 隱藏;50-2 ④ 那一頁真的捲過、50-3 的徽章在不在。"""
    print('第 4 段 / 共 4 段:ui2(補量前提)', flush=True)
    stt = json.load(io.open(B05_STATE, encoding='utf-8'))
    out = {'5140 sha 開場': P13.live_sha()}
    srv = P13.Srv(stt['root'], 5983, 'b08ui2', src=LIVE)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            r = {}
            for role in ('editor', 'viewer', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.set_viewport_size({'width': 1280, 'height': 480})
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', state='attached', timeout=30000)
                pg.wait_for_timeout(1200)
                a = pg.evaluate(JS_THS)
                pg.evaluate("() => {const w=document.querySelector('.wrap'); w.scrollTop = w.scrollHeight;}")
                pg.wait_for_timeout(400)
                b = pg.evaluate(JS_THS)
                r[role] = {'捲前': {k: a[k] for k in ('scrollTop', '顆數', '看得到的', '看得到又不合', '隱藏的', '隱藏又被算不合')}, '捲到底': b}
                ctx.close()
            out['52-2 ie-list th 分看得到 / 隱藏'] = r
            ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
            pg = ctx.new_page()
            pg.goto(srv.base + '/login', wait_until='domcontentloaded')
            pg.fill('#username', 'editor')
            pg.fill('#password', P13.PW)
            pg.click('button[type=submit]')
            pg.wait_for_url(lambda u: '/login' not in u, timeout=20000)
            pg.goto(srv.base + '/ie-edit?model_id=4&eolr=60&segment=cutting', wait_until='networkidle')
            pg.wait_for_timeout(1100)
            e0 = pg.evaluate(JS_EDITSCROLL)
            pg.evaluate("()=>{const w=document.querySelector('.wrap');const de=document.documentElement;"
                        "if(w&&w.scrollHeight-w.clientHeight>2){w.scrollTo(0,w.scrollHeight-w.clientHeight);return;}"
                        "window.scrollTo(0,de.scrollHeight-de.clientHeight);}")
            pg.wait_for_timeout(350)
            e1 = pg.evaluate(JS_EDITSCROLL)
            out['50-2 ④ / 50-3 ie-edit model 4 cutting 1600×1000'] = {'捲前': e0, '捲到底(C-1262 to_bottom 同一段)': e1}
            ctx.close()
            # agent §一 第 4 條:審核記錄「來源」欄 —— 沙盒庫 ie_review 0 列 ⇒ 只在沙盒庫補分派,editor 走 API 送審、manager 核准一筆、駁回一筆
            db = srv.db
            mid = 4
            hid = one(db, 'SELECT min(header_id) FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL', mid)
            eid = one(db, "SELECT id FROM sys_users WHERE username='editor'")
            c_ = sqlite3.connect(db)
            c_.execute('INSERT OR IGNORE INTO ie_assignments(header_id, user_id) VALUES (?, ?)', (hid, eid))
            c_.commit()
            c_.close()
            ed, mg = P13.Client(srv, 'editor'), P13.Client(srv, 'manager')
            prow = q(db, 'SELECT segment, zone, seq, stage_id FROM model_ie_process WHERE model_id=? ORDER BY id LIMIT 1', mid)
            body = dict(prow[0])
            prep = []
            ed.call('PUT', '/api/model/%d/ie_row' % mid, dict(body, eolr=60, actual_operators=5.0))
            prep.append(ed.call('POST', '/api/model/%d/review/submit' % mid, {'eolr': 60})[0])
            rid = one(db, "SELECT max(id) FROM ie_review WHERE status='pending'")
            prep.append(mg.call('POST', '/api/ie/review/%d/approve' % rid, {})[0])
            ed.call('PUT', '/api/model/%d/ie_row' % mid, dict(body, eolr=120, actual_operators=6.0))
            prep.append(ed.call('POST', '/api/model/%d/review/submit' % mid, {'eolr': 120})[0])
            rid2 = one(db, "SELECT max(id) FROM ie_review WHERE status='pending'")
            prep.append(mg.call('POST', '/api/ie/review/%d/reject' % rid2, {'reason': 'B08 駁回'})[0])
            hv = {'前置 HTTP(送審 / 核准 / 送審 / 駁回)': prep, 'ie_review': [dict(x) for x in q(db, 'SELECT id, status, submitted_by, reviewed_by, source FROM ie_review')]}
            for role in ('agent', 'manager'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie/reviews', wait_until='domcontentloaded')
                pg.wait_for_timeout(1500)
                pg.click('#tab-hist', timeout=10000)
                pg.wait_for_timeout(1800)
                hv[role] = pg.evaluate(JS_HIST)
                pg.screenshot(path=os.path.join(MYBOX, 'shots', '%s_審核記錄頁籤.png' % role), full_page=False)
                ctx.close()
            out['agent §一 第 4 條 審核記錄來源欄(畫面)'] = hv
            br.close()
    finally:
        srv.stop()
    out['5140 sha 收尾'] = P13.live_sha()
    save('b08_ui2.json', out)
    return 0


if __name__ == '__main__':
    seg = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'pure': seg_pure, 'api': seg_api, 'ui': seg_ui, 'ui2': seg_ui2}[seg]())
