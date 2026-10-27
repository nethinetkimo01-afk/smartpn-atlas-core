# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 12 批(第 166~180 條 / 共 225)量表。

15 條 = 修正單 20261009_驗收要在上線版上做 §三 / 20261010_repo歷史封存與leak_gate分層 §條1~4 §條6 §條7 /
        20261010_v3附表_段合計鍵與C500副名 §第一~三節 / 20261010_欄名中越對照與語言切換範圍_v3 §條1 §條5 §條7 §條8 /
        20261012_ART重複刪除範圍與無ART則整個Model不匯 §條1。
沙盒樹沿用第 9 批那一棵(tree_4e71533;產品碼 4e71533 → HEAD 0 檔變,pure 段現量)。庫 = 5140 真庫的線上複本(唯讀開)。
借既有量表原樣跑:
  166 = 第 11 批第 164 條那一筆(同一份驗收節 (a)~(d)、同一棵沙盒樹,產品碼沒變才引)
  tools\\verify_vi_headers.py(本身就是 20261010 欄名中越對照的真機驗收腳本;175 ② 要「跑一次過」)⇒ ui 段原樣跑,
    只給 --base(沙盒站)/ --user manager / --pw(每趟隨機)/ --out(沙盒夾),判準行一個字不動。
分段(每段一份落檔 `b12_<段>.json`,在 D:\\smartpn-station\\沙盒\\p225\\b12\\):
  pure   不開站:5140 指紋;產品碼;166;167~172 本 repo 的遠端 / 歷史 / 封存標記 / bundle / 具名切結 / .gitignore / gate 判準;
         173 語言檔;180 真的撈回檔 × 5140 線上複本
  repo   (類 1,經 heavy.py)沙盒小 repo(gate、hooks、封存標記、具名切結原樣複製):歷史層 / 本次層 / 推送層 / 遮罩
  ui     (類 4,經 heavy.py)沙盒站:verify_vi_headers.py 原樣跑 + 真瀏覽器量 174 C-500 副名、176 / 179 (zh) 標示、
         177 連刀選項與機器名、合計列與參數列六個字串
不截圖(verify_vi_headers.py 自己截的 3 張圖跑完就刪,落檔記張數);落檔只記數字、布林、欄名。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/pending_225_b12_probe.py <pure|repo|ui>
"""
import collections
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

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b12')
STATE = os.path.join(MYBOX, 'state.json')
B09_STATE = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b09', 'state.json')
os.makedirs(MYBOX, exist_ok=True)
if not os.path.exists(STATE):
    io.open(STATE, 'w', encoding='utf-8').write(io.open(B09_STATE, encoding='utf-8').read())
import acc_032_recheck_b13_probe as P13     # noqa: E402
P13.BOX = MYBOX
P13.STATE = STATE
import acc_032_recheck_b18_probe as P18     # noqa: E402

DC = r'D:\smartpn-datacenter\DC'
OUT5 = os.path.join(DC, '5_產出')
B11_JSONL = os.path.join(OUT5, '031_往來', '查狀態待查', '第11批_結果.jsonl')
BUNDLE = os.path.join(DC, '_ARCHIVE', 'repo歷史封存_20261010_HEAD394c803.bundle')
SHOTS_OUT = os.path.join(OUT5, '從repo移出_screenshots_20261010')
OLD = os.path.join(OUT5, '舊系統資料_20261009')
RAW = os.path.join(OLD, 'raw')
LIVE = r'D:\smartpn-station\station.db'
VOCAB = r'D:\smartpn-secrets\leak_vocab.txt'
RECON = r'D:\smartpn-secrets\real_db_for_recon'
q, one, Client, Srv = P13.q, P13.one, P13.Client, P13.Srv
fp5140 = P18.fp5140
P13.USERS.update({'manager': ('manager', 'B12經理', 'manager')})
CJK = re.compile(r'[\u3400-\u9fff\uf900-\ufaff]')


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def git(*a, cwd=ROOT, env=None):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace', env=env)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


# ══ pure ══════════════════════════════════════════════════════════════════
def seg_pure():
    P13.seg_banner(1, 3, 'pure')
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    rc, d = git('diff', '--name-only', '4e71533', 'HEAD', '--', '.', ':!tools')
    out['產品碼 4e71533(第 9~11 批沙盒樹)→ HEAD 有變的檔'] = [x for x in d.splitlines() if x]
    rc, st0 = git('status', '--porcelain', '--', '.', ':!tools')
    out['本工作樹產品碼未提交改動'] = [x for x in st0.splitlines() if not x.startswith('??')]
    # ── 166:驗收節與第 11 批 164 / 165 同一份 (a)~(d) ⇒ 引第 11 批 164 那一筆 ──
    b11 = [json.loads(l) for l in io.open(B11_JSONL, encoding='utf-8') if l.strip()]
    out['166 引第 11 批 164'] = next((r for r in b11 if r.get('n') == 164), None)

    # ── 167 / 168 / 171:遠端、歷史、bundle、封存標記 ──
    G = {}
    G['git remote -v'] = git('remote', '-v')[1].strip()
    G['refs/remotes 數'] = len([x for x in git('for-each-ref', 'refs/remotes')[1].splitlines() if x.strip()])
    G['設定裡含 remote. 的鍵'] = [x for x in git('config', '--list', '--show-origin')[1].splitlines() if re.search(r'\sremote\.', x)][:10]
    G['bundle 在'] = os.path.exists(BUNDLE)
    G['bundle 大小'] = os.path.getsize(BUNDLE) if G['bundle 在'] else None
    rc, bv = git('bundle', 'verify', BUNDLE)
    G['git bundle verify rc'] = rc
    G['git bundle verify 輸出尾'] = bv.strip().splitlines()[-2:] if bv.strip() else []
    rc, lh = git('bundle', 'list-heads', BUNDLE)
    heads = [l.split() for l in lh.splitlines() if l.strip()]
    G['bundle heads 數'] = len(heads)
    anc = []
    for h in heads:
        sha_ = h[0]
        anc.append({'ref': h[1] if len(h) > 1 else '', 'sha': sha_[:9],
                    '本機有這顆': git('cat-file', '-e', sha_ + '^{commit}')[0] == 0,
                    '是 HEAD 的祖先': git('merge-base', '--is-ancestor', sha_, 'HEAD')[0] == 0,
                    '是本機任一分支的祖先': bool(git('branch', '--contains', sha_)[1].strip())})
    G['bundle 每個 head'] = anc
    G['處理前 HEAD 394c803 是現在 HEAD 的祖先'] = git('merge-base', '--is-ancestor', '394c803', 'HEAD')[0] == 0
    G['394c803 commit 數'] = int(git('rev-list', '--count', '394c803')[1].strip() or -1)
    G['現在 HEAD commit 數'] = int(git('rev-list', '--count', 'HEAD')[1].strip() or -1)
    G['全部分支 commit 數'] = int(git('rev-list', '--count', '--all')[1].strip() or -1)
    cdir = git('rev-parse', '--git-common-dir')[1].strip()
    cdir = cdir if os.path.isabs(cdir) else os.path.join(ROOT, cdir)
    G['.git 裡有 filter-repo 痕跡'] = os.path.exists(os.path.join(cdir, 'filter-repo'))
    G['.git 裡有 refs/original(filter-branch 痕跡)'] = os.path.exists(os.path.join(cdir, 'refs', 'original'))
    pr = os.path.join(cdir, 'packed-refs')
    G['packed-refs 裡有 refs/remotes'] = os.path.exists(pr) and 'refs/remotes/' in rd(pr)
    out['167 / 168 / 171 git'] = G
    N = os.path.join(ROOT, 'LEAK_HISTORY_NOTICE.md')
    nt = rd(N) if os.path.exists(N) else ''
    out['168 LEAK_HISTORY_NOTICE.md'] = {
        '在 repo 根目錄': os.path.exists(N), '被追蹤': bool(git('ls-files', 'LEAK_HISTORY_NOTICE.md')[1].strip()),
        '1 含「2026-07-21」「08-11」「52 顆 commit」「真實生產資料樣式」': all(k in nt for k in ('2026-07-21', '08-11', '52 顆 commit', '真實生產資料樣式')),
        '2 含「永久不得推送任何遠端」「不得公開」「不得 fork」「不得作為交付物」': all(k in nt for k in ('永久不得推送任何遠端', '不得公開', '不得 fork', '不得作為交付物')),
        '3 含「只能從 HEAD」「另開新 repo」「git archive HEAD」「git init」「不得帶歷史」': all(k in nt for k in ('只能從 HEAD', '另開新 repo', 'git archive HEAD', 'git init', '不得帶歷史')),
        '4 含「不刪」與 bundle 檔名': ('不刪' in nt) and (os.path.basename(BUNDLE) in nt)}

    # ── 169 / 171-3 / 172-1:gate 判準與處理前(C-1383 那顆的前一顆)比 ──
    gate_now = rd(os.path.join(ROOT, 'data_leak_gate.py'))
    rc, gate_old = git('show', '85a72b4^:data_leak_gate.py')
    rx = lambda t: sorted(set(l.strip() for l in t.splitlines() if 're.compile(' in l and not l.strip().startswith('#')))
    out['169 / 171-3 / 172-1 gate'] = {
        '處理前那一版讀得到': rc == 0, '判準行(re.compile)處理前': rx(gate_old), '判準行(re.compile)現在': rx(gate_now),
        '判準行相同': rx(gate_old) == rx(gate_now),
        'ART_RE 現在那一行': [l.strip() for l in gate_now.splitlines() if l.startswith('ART_RE')],
        '程式裡含「例外清單 / whitelist / allowlist / ALLOW」字樣的非註解行': [l.strip()[:160] for l in gate_now.splitlines()
                                                                 if re.search(r'例外清單|whitelist|allowlist|\bALLOW', l, re.I) and not l.strip().startswith('#')],
        '有遮罩函式 _mask(前 2 後 2)': 'v[:2]' in gate_now and 'v[-2:]' in gate_now,
        'gate 改過的 commit(85a72b4 之後)': [x for x in git('log', '--format=%h %ad %s', '--date=short', '85a72b4..HEAD', '--', 'data_leak_gate.py')[1].splitlines()][:10]}
    hooks_path = git('config', 'core.hooksPath')[1].strip()
    pp = os.path.join(ROOT, 'githooks', 'pre-push')
    ppt = rd(pp) if os.path.exists(pp) else ''
    out['169 ③ hooks'] = {'core.hooksPath': hooks_path, 'pre-commit 在': os.path.exists(os.path.join(ROOT, 'githooks', 'pre-commit')),
                          'pre-push 在': os.path.exists(pp),
                          'pre-push 叫 gate 時帶 --push': '--push' in ppt,
                          'pre-push 有逃生門 LEAK_GATE_BYPASS': 'LEAK_GATE_BYPASS' in ppt,
                          'pre-push 結尾 gate 綠就 exit 0': bool(re.search(r'GATE_RC.*\n(?:.*\n){0,4}fi\s*\n\s*exit 0', ppt))}

    # ── 170 / 171-4:具名切結、wheels、screenshots ──
    AT = os.path.join(ROOT, '00_HANDOFF', 'BINARY_ATTESTATION.md')
    at = rd(AT)
    lines = at.splitlines()
    named = [l.split('`')[1].strip() for l in lines if l.startswith('`') and l.count('`') >= 2]
    whl_named = [x for x in named if x.startswith('deploy_129/wheels/') and x.endswith('.whl')]
    W = []
    for i, l in enumerate(lines):
        if l.startswith('`deploy_129/wheels/'):
            pth = l.split('`')[1]
            nxt = lines[i + 1] if i + 1 < len(lines) else ''
            m = re.search(r'套件:(\S+)\s+版本:(\S+)\s+sha256:([0-9a-f]{64})', nxt)
            real = os.path.join(ROOT, *pth.split('/'))
            W.append({'檔': os.path.basename(pth), '有套件名': bool(m and m.group(1)), '有版本': bool(m and m.group(2)),
                      '有 sha256': bool(m), '檔在': os.path.exists(real),
                      'sha256 = 實算': bool(m) and os.path.exists(real) and fsha(real) == m.group(3)})
    whl_files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, 'deploy_129', 'wheels', '*.whl')))
    gi = rd(os.path.join(ROOT, '.gitignore')).splitlines()
    out['170 / 171-4'] = {
        '具名切結檔位置': os.path.relpath(AT, ROOT), 'repo 根目錄有 BINARY_ATTESTATION.md': os.path.exists(os.path.join(ROOT, 'BINARY_ATTESTATION.md')),
        '① deploy_129/wheels/*.whl 實際檔數': len(whl_files), '① 被追蹤的 wheel 數': len([x for x in git('ls-files', 'deploy_129/wheels')[1].splitlines() if x.endswith('.whl')]),
        '① 具名的 wheel 數': len(whl_named), '① 具名集合 = 實際檔集合': sorted(os.path.basename(x) for x in whl_named) == whl_files,
        '① 每個 wheel 套件名 + 版本 + sha256 齊且 = 實算': sum(1 for w in W if w['有套件名'] and w['有版本'] and w['sha256 = 實算']),
        '① 不合的 wheel': [w for w in W if not (w['有套件名'] and w['有版本'] and w['sha256 = 實算'])],
        '② 00_HANDOFF/screenshots/*.png 在 git ls-files 的筆數': len([x for x in git('ls-files', '00_HANDOFF/screenshots')[1].splitlines() if x.lower().endswith('.png')]),
        '② .gitignore 有 00_HANDOFF/screenshots/ 那一行': any(l.strip() in ('00_HANDOFF/screenshots/', '00_HANDOFF/screenshots/*', '00_HANDOFF/screenshots/*.png') for l in gi),
        '② 工作樹 00_HANDOFF/screenshots 裡的 png 數': len(glob.glob(os.path.join(ROOT, '00_HANDOFF', 'screenshots', '**', '*.png'), recursive=True)),
        '② DC\\5_產出\\從repo移出_screenshots_20261010 在 / png 數': [os.path.isdir(SHOTS_OUT), len(glob.glob(os.path.join(SHOTS_OUT, '**', '*.png'), recursive=True))],
        '③ 行首反引號具名的路徑數': len(named), '③ 其中 .png(或其他非 wheel 二進位)': [x for x in named if not x.endswith('.whl')][:20],
        '③ 含「合成」且具名一個 png 的行': [l.strip()[:160] for l in lines if '合成' in l and l.startswith('`') and '.png' in l]}

    # ── 172:遮罩 / READY_A*.csv / 新增 .gitignore 規則的紀錄 ──
    log = git('log', '--since=2026-10-10', '--format=\x1e%h|%ad|%s%n%b', '--date=short', '-p', '--', '.gitignore')[1]
    C = []
    for blk in log.split('\x1e')[1:]:
        head, _, rest = blk.partition('\n')
        h_, dt, subj = (head.split('|', 2) + ['', ''])[:3]
        body = rest.split('\ndiff --git', 1)[0]
        added = [l[1:].strip() for l in rest.splitlines() if l.startswith('+') and not l.startswith('+++') and l[1:].strip() and not l[1:].strip().startswith('#')]
        if not added:
            continue
        msg = subj + '\n' + body
        C.append({'commit': h_, '日期': dt, '新增規則數': len(added), '訊息含 check-ignore': 'check-ignore' in msg, '訊息含 ls-files': 'ls-files' in msg})
    out['172'] = {'③ .gitignore 含 READY_A*.csv 的行': [l for l in gi if 'READY_A*.csv' in l],
                  '④ 2026-10-10 起有新增 .gitignore 規則的 commit': C,
                  '④ 訊息兩樣都有的': sum(1 for c in C if c['訊息含 check-ignore'] and c['訊息含 ls-files']),
                  '④ 缺任一樣的': sum(1 for c in C if not (c['訊息含 check-ignore'] and c['訊息含 ls-files']))}

    # ── 173:語言檔的 sum.* 越文(靜態;畫面上的字在 ui 段量)──
    js = rd(os.path.join(ROOT, 'atlas_i18n.js'))
    S = {}
    for k in ('sum.iesec', 'sum.mp', 'sum.actual'):
        m = re.search(r"'%s'\s*:\s*\{(.*?)\}" % re.escape(k), js, re.S)
        mv = re.search(r"vi:\s*'([^']*)'", m.group(1)) if m else None
        S[k] = mv.group(1) if mv else None
    out['173 atlas_i18n.js sum.* 越文'] = S
    # ── 175 ① / 177 ④:語言檔欄名對照(22 欄名 + post 後綴 + 合計列與參數列)vs 修正單條 5 的表(解析修正單,不抄)──
    V3 = os.path.join(DC, '1_規格', 'M1_IE', '歷史修正單', '規格書修正單_20261010_欄名中越對照與語言切換範圍_v3.md')
    sec = rd(V3).split('## 條 5')[1]
    t22 = {m.group(2).strip(): m.group(3).replace('**', '').strip()
           for m in re.finditer(r'^\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|', sec.split('### post 群組欄名')[0], re.M)}
    tpost = {m.group(1): m.group(2) for m in re.finditer(r'`(_[^`\s]+)`\s*→\s*`(_[^`]+)`', sec.split('### post 群組欄名')[1].split('### 合計列')[0])}
    ttot = {m.group(1).strip(): m.group(2).strip() for m in re.finditer(r'^\|\s*([^|\-][^|]*?)\s*\|\s*([^|]+?)\s*\|\s*$', sec.split('### 合計列與參數列')[1].split('水蜘蛛 =')[0], re.M)
            if m.group(1).strip() not in ('中文',)}
    def jsval(k):
        m = re.search(r"'%s'\s*:\s*'([^']*)'" % re.escape(k), js)
        return m.group(1) if m else None
    out['175 ① / 177 ④ 語言檔對照'] = {
        '表:22 欄名數 / post 後綴數 / 合計參數列數': [len(t22), len(tpost), len(ttot)],
        '22 欄名:語言檔越文 = 表': sum(1 for k, v in t22.items() if jsval(k) == v), '22 欄名不合': [[k, v, jsval(k)] for k, v in t22.items() if jsval(k) != v],
        'post 後綴:= 表': sum(1 for k, v in tpost.items() if jsval(k) == v), 'post 後綴不合': [[k, v, jsval(k)] for k, v in tpost.items() if jsval(k) != v],
        '合計參數列:= 表': sum(1 for k, v in ttot.items() if jsval(k) == v), '合計參數列不合': [[k, v, jsval(k)] for k, v in ttot.items() if jsval(k) != v]}

    # ── 180:真的撈回檔(Jim 例子的真實個案:一個 ART 掛到 2 個以上 Model)× 5140 線上複本 ──
    out['180'] = probe_180()
    out['5140 收尾'] = fp5140()
    save('b12_pure.json', out)
    return 0


def probe_180():
    TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
    L = lambda *p: json.load(io.open(os.path.join(RAW, *p), encoding='utf-8'))
    cfg = json.load(io.open(os.path.join(OLD, '_遷移設定.json'), encoding='utf-8'))
    recs = L('ie_list.json')['records']
    H = {}
    for r in recs:
        det = L('header_%d' % r['id'], 'detail.json')['header']
        H[r['id']] = dict(name=TAIL.sub('', det.get('model_name') or r['model_name']).strip(), eolr=int(r['eolr']), arts=list(r['arts']))
    ex = {h for h, v in H.items() if v['name'].upper().startswith(cfg['exclude_name_prefix'].upper())}
    kept = {h: v for h, v in H.items() if h not in ex}
    am = collections.defaultdict(set)
    for h, v in kept.items():
        for x in v['arts']:
            am[x].add(v['name'])
    otm = {x for x, s in am.items() if len(s) > 1}

    def src_rows(h):
        dd = os.path.join(RAW, 'header_%d' % h)
        return sum(len(z.get('rows') or []) for f in os.listdir(dd) if f.startswith('cell_') and f.endswith('_e%d.json' % H[h]['eolr'])
                   for z in (json.load(io.open(os.path.join(dd, f), encoding='utf-8')).get('zones') or []) if z.get('zone') != '_summary')
    cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    R = {'來源 header 數': len(H), '排除(1609 那一款)': len(ex), '一對多 ART 數(掛到 2 個以上 Model)': len(otm),
         '一對多 ART = 裁定名單(_遷移設定)': otm == set(cfg['expect_one_to_many'])}
    mods = collections.defaultdict(list)
    for h, v in kept.items():
        mods[v['name']].append(h)
    rows = []
    for nm, hs in sorted(mods.items()):
        arts = sorted({x for h in hs for x in H[h]['arts']})
        if not any(x in otm for x in arts):
            continue
        r_ = cx.execute('SELECT id FROM model WHERE display_name=?', (nm,)).fetchall()
        mid = r_[0][0] if len(r_) == 1 else None
        db_arts = {a[0] for a in cx.execute('SELECT art FROM ob_articles WHERE model_id=?', (mid,))} if mid else set()
        nd = [x for x in arts if x not in otm]
        hrow = []
        for h in sorted(hs):
            hn = 100000 + h
            hin = cx.execute('SELECT COUNT(*) FROM ob_header WHERE id=?', (hn,)).fetchone()[0]
            hrow.append({'header': h, 'eolr': H[h]['eolr'], '來源 ART 數': len(H[h]['arts']), '其中一對多': sum(1 for x in H[h]['arts'] if x in otm),
                         '來源工序列': src_rows(h), 'header 在庫': hin,
                         '庫 ie_process 列(該 header)': cx.execute('SELECT COUNT(*) FROM ie_process WHERE header_id=?', (hn,)).fetchone()[0]})
        rows.append({'Model 在庫(同名一列)': mid is not None, 'Model 同名列數': len(r_), '來源 ART 數(全部 header)': len(arts),
                     '一對多 ART 數': len(arts) - len(nd), '非一對多 ART 數': len(nd),
                     '① 一對多 ART 還掛在這個 Model': sum(1 for x in arts if x in otm and x in db_arts),
                     '① 非一對多 ART 有掛上': sum(1 for x in nd if x in db_arts),
                     '庫 Model 工序列': cx.execute('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?', (mid,)).fetchone()[0] if mid else None,
                     'headers': hrow})
        # 本尊 header(匯入程式的規則:匯得進來的 header 裡先取 EOLR 120、同 EOLR 取 id 小的;規格 20261009_60_120 二、20261012_唯一值重複 v2 條 2)
        imp_h = [hr for hr in hrow if hr['來源 ART 數'] > hr['其中一對多']]
        ch = sorted(imp_h, key=lambda hr: (0 if hr['eolr'] == 120 else 1, hr['header']))[0] if imp_h else None
        rows[-1]['本尊 header'] = ch['header'] if ch else None
        rows[-1]['② Model 工序列 = 本尊 header 來源工序列'] = (ch is not None and rows[-1]['庫 Model 工序列'] == ch['來源工序列'])
    R['含一對多 ART 的鞋型(Model)'] = rows
    R['① 一對多 ART 在庫 ob_articles 任一列'] = sum(1 for x in otm if cx.execute('SELECT 1 FROM ob_articles WHERE art=?', (x,)).fetchone())
    R['庫 ie_process(舊結構表)總列數'] = cx.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    # 混合 header = 同時有一對多 ART 與別的 ART(Jim 例子的 Model A / B 形狀)
    mix = [(m, hr) for m in rows for hr in m['headers'] if 0 < hr['其中一對多'] < hr['來源 ART 數']]
    R['② 混合 header'] = [{'header': hr['header'], 'eolr': hr['eolr'], 'header 在庫': hr['header 在庫'], '是本尊': m['本尊 header'] == hr['header'],
                         '來源工序列': hr['來源工序列'], '庫 Model 工序列': m['庫 Model 工序列'], 'Model 工序列 = 本尊來源列': m['② Model 工序列 = 本尊 header 來源工序列']}
                        for m, hr in mix]
    R['② 有混合 header 的 Model:Model 工序列 = 本尊來源列'] = [sum(1 for m in rows if any(0 < hr['其中一對多'] < hr['來源 ART 數'] for hr in m['headers']) and m['② Model 工序列 = 本尊 header 來源工序列']),
                                                         sum(1 for m in rows if any(0 < hr['其中一對多'] < hr['來源 ART 數'] for hr in m['headers']))]
    R['④ 混合 header 沒匯入'] = [hr['header'] for m, hr in mix if hr['header 在庫'] != 1]
    R['ART 全是一對多的 header(條 2 無 ART 則整個不匯)'] = [[hr['header'], hr['header 在庫'], hr['來源工序列']] for m in rows for hr in m['headers'] if hr['來源 ART 數'] == hr['其中一對多']]
    cx.close()
    # ③ 原始資料:raw 最新修改時間 vs 兩次正式匯入的結果檔時間;匯入程式開 raw 的方式
    mt = max(os.path.getmtime(p) for p in glob.glob(os.path.join(RAW, '**', '*'), recursive=True) if os.path.isfile(p))
    imp_t = {f: os.path.getmtime(os.path.join(OLD, f)) for f in ('匯入結果_清空重匯_正式_1012.json', '匯入結果_清空重匯_Model空_1012.json') if os.path.exists(os.path.join(OLD, f))}
    src = rd(os.path.join(ROOT, 'tools', 'pull_old', 'import_old_ie.py'))
    R['③'] = {'raw 檔數': len([p for p in glob.glob(os.path.join(RAW, '**', '*'), recursive=True) if os.path.isfile(p)]),
              'raw 最新修改時間': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(mt)),
              '正式匯入結果檔時間': {k: time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(v)) for k, v in imp_t.items()},
              'raw 最新修改早於每一次正式匯入': bool(imp_t) and all(mt < v for v in imp_t.values()),
              '匯入程式對 RAW 有寫入式開檔': bool(re.search(r"open\([^)]*RAW[^)]*['\"][wa]", src)),
              '撈取記錄.json 有指紋': 'sha' in rd(os.path.join(OLD, '撈取記錄.json')).lower()}
    return R


# ══ repo(類 1):沙盒小 repo 跑 gate 三層 ════════════════════════════════════
def seg_repo():
    P13.seg_banner(2, 3, 'repo')
    out = {'5140 開場': fp5140()}
    R = os.path.join(MYBOX, 'repo_sbx')
    BARE = os.path.join(MYBOX, 'remote_sbx.git')
    for p in (R, BARE):
        if os.path.exists(p):
            shutil.rmtree(p, onerror=lambda f, x, e: (os.chmod(x, 0o666), f(x)))
    os.makedirs(os.path.join(R, '00_HANDOFF'))
    shutil.copy2(os.path.join(ROOT, 'data_leak_gate.py'), R)
    shutil.copy2(os.path.join(ROOT, 'LEAK_HISTORY_NOTICE.md'), R)
    shutil.copy2(os.path.join(ROOT, '00_HANDOFF', 'BINARY_ATTESTATION.md'), os.path.join(R, '00_HANDOFF'))
    shutil.copytree(os.path.join(ROOT, 'githooks'), os.path.join(R, 'githooks'))
    env = dict(os.environ, ATLAS_LEAK_VOCAB=VOCAB, ATLAS_RECON_DIR=RECON, PYTHONIOENCODING='utf-8',
               GIT_AUTHOR_NAME='b12', GIT_AUTHOR_EMAIL='b12@sbx', GIT_COMMITTER_NAME='b12', GIT_COMMITTER_EMAIL='b12@sbx')
    env.pop('LEAK_GATE_BYPASS', None)
    g = lambda *a: git(*a, cwd=R, env=env)
    w = lambda rel, t: (os.makedirs(os.path.dirname(os.path.join(R, rel)), exist_ok=True), io.open(os.path.join(R, rel), 'w', encoding='utf-8').write(t))
    head = lambda: g('rev-parse', 'HEAD')[1].strip()
    gate = lambda *a: subprocess.run([sys.executable, 'data_leak_gate.py'] + list(a), cwd=R, env=env, capture_output=True, encoding='utf-8', errors='replace')
    g('init', '-q', '-b', 'main')
    w('a.txt', 'clean\n')
    g('add', '-A')
    g('commit', '-q', '-m', 'c1 乾淨')
    # 造歷史層命中(只用條文裡的假料號字面):commit 進去再刪掉 ⇒ HEAD 乾淨、歷史裡有。此時還沒掛 hooks(造夾具,不是本次層的量測)。
    w('old/h.txt', 'history ' + 'AB' + '1234' + '\n')
    g('add', '-A')
    g('commit', '-q', '-m', 'c2 歷史假料號')
    g('rm', '-q', 'old/h.txt')
    g('commit', '-q', '-m', 'c3 刪掉')
    out['夾具:commit 數'] = int(g('rev-list', '--count', 'HEAD')[1].strip())
    g('config', 'core.hooksPath', 'githooks')
    # ① 歷史層:gate 全量(不帶參數)
    r1 = gate()
    o1 = r1.stdout + r1.stderr
    out['① 歷史層'] = {'gate rc': r1.returncode, '輸出有 [歷史層] 段': '[歷史層]' in o1,
                     '輸出提到 LEAK_HISTORY_NOTICE.md': 'LEAK_HISTORY_NOTICE.md' in o1,
                     '歷史層報紅(❌ 歷史層有紅 / ART料號)': ('歷史層有紅' in o1) or ('ART料號' in o1.split('[歷史層]', 1)[-1]),
                     '歷史層掃描例外': '掃描例外' in o1, '輸出含完整假料號': ('AB' + '1234') in o1, '輸出含遮罩 AB**34 或 AB****': ('AB**34' in o1) or ('AB****' in o1),
                     '輸出尾': o1.strip().splitlines()[-12:]}
    # ② 本次層:命中 ⇒ commit 被擋;換資料夾一樣被擋;命中 0 ⇒ 准 commit
    T = {}
    for tag, rel, fake in (('本次層 ' + 'AA' + '0001' + '(sub/)', 'sub/x.txt', 'AA' + '0001'), ('換資料夾 ' + 'ZZ' + '9999' + '(new/deep/)', 'new/deep/y.txt', 'ZZ' + '9999')):
        h0 = head()
        w(rel, 'this %s\n' % fake)
        g('add', '--', rel)
        rg = gate('--this-only')
        og = rg.stdout + rg.stderr
        rc, oc = g('commit', '-m', 't ' + tag)
        T[tag] = {'gate --this-only rc': rg.returncode, 'git commit rc': rc, 'HEAD 沒動(commit 被擋)': head() == h0,
                  'commit 輸出有「拒絕 commit」': '拒絕 commit' in oc, 'gate 輸出含完整假料號': fake in og, 'commit 輸出含完整假料號': fake in oc,
                  'gate 輸出含遮罩值': (fake[:2] + '**' + fake[-2:]) in og}
        g('reset', '-q', '--', rel)
        os.remove(os.path.join(R, rel))
    h0 = head()
    w('b.txt', 'clean too\n')
    g('add', '--', 'b.txt')
    rc, oc = g('commit', '-m', 't 乾淨')
    T['命中 0 ⇒ 准 commit'] = {'git commit rc': rc, 'HEAD 動了': head() != h0}
    out['② 本次層'] = T
    # ③ 推送層:對沙盒本地空遠端 push(本次層綠的狀態)
    subprocess.run(['git', 'init', '-q', '--bare', BARE], capture_output=True)
    g('remote', 'add', 'sbx', BARE)
    rc, op = g('push', 'sbx', 'main')
    bare_refs = git('for-each-ref', cwd=BARE)[1].strip()
    out['③ 推送層'] = {'git push rc': rc, '遠端收到 ref': bool(bare_refs), '遠端 ref 數': len(bare_refs.splitlines()) if bare_refs else 0,
                     'push 輸出有「擋 push / 推送層」': ('擋 push' in op) or ('推送層' in op), 'push 輸出尾': op.strip().splitlines()[-6:]}
    rp = gate('--push')
    out['③ 推送層']['gate --push rc'] = rp.returncode
    g('remote', 'remove', 'sbx')
    out['5140 收尾'] = fp5140()
    save('b12_repo.json', out)
    return 0


# ══ ui(類 4)════════════════════════════════════════════════════════════════
VVH_WRAP = r'''
import os, runpy, sys
sys.path.insert(0, os.path.dirname(%(vvh)r))      # runpy 不會把腳本所在夾放進 sys.path(第一趟 _live_guard 找不到);腳本本身不動
sys.argv = [%(vvh)r, '--base', %(base)r, '--user', 'manager', '--pw', os.environ['B12_PW'], '--out', %(out)r]
runpy.run_path(%(vvh)r, run_name='__main__')
'''

JS_EXTRA = r"""()=>{
  const vis=e=>{const r=e.getBoundingClientRect(); return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden';};
  const zt=[...document.querySelectorAll('.ztwrap > table.zt')];
  const inZ=e=>zt.some(t=>t.contains(e));
  const ms=[...document.querySelectorAll('select.s-machine_type')].filter(inZ).filter(s=>s.value);
  const alt=s=>s.closest('td')&&s.closest('td').querySelector('.i18n-alt[data-mt-alt]');
  const zh=[...document.querySelectorAll('.ztwrap *')].filter(e=>e.children.length===0&&(e.textContent||'').trim()==='(zh)'&&vis(e));
  const sels=[...document.querySelectorAll('.ztwrap select')];
  const cls=[...new Set(sels.map(s=>s.className))];
  const il=sels.filter(s=>s.classList.contains('il')||/interlock/.test(s.className));
  const body=document.body.innerText;
  return {機器格有值:ms.length, 機器格有副名:ms.filter(alt).length,
          副名可編輯:ms.filter(s=>{const a=alt(s); return a&&(a.isContentEditable||a.querySelector('input,select,textarea'));}).length,
          副名同時有拉丁字與中文:ms.filter(s=>{const a=alt(s); return a&&/[A-Za-zÀ-ỹ]/.test(a.innerText)&&/[\u4e00-\u9fff]/.test(a.innerText);}).length,
          機器格值:ms.map(s=>s.value),
          機器格選中字同時有拉丁字與中文:ms.filter(s=>{const o=s.options[s.selectedIndex]; return o&&/[A-Za-zÀ-ỹ]/.test(o.text)&&/[一-鿿]/.test(o.text);}).length,
          機器格選中字含標示:ms.filter(s=>{const o=s.options[s.selectedIndex]; return o&&/\(zh\)|\*/.test(o.text);}).length,
          '(zh) 可見個數':zh.length, '(zh) 所在格 class':[...new Set(zh.map(e=>(e.closest('td')||{}).className||''))].slice(0,6),
          select_class:cls.slice(0,20), 連刀下拉數:il.length,
          連刀選項字:il.length?[...il[0].options].map(o=>o.text):[],
          body:body}; }"""

TOT_ZH = ['分區合計', '本頁合計', '標時合計(跳過水蜘蛛列)', '理論人數合計(含入水蜘蛛列)', '實際人數合計(含入水蜘蛛列)', '默認190']
TOT_VI = ['Tổng phân khu', 'Tổng trang', 'Tổng thời gian chuẩn (bỏ dòng tiếp liệu)', 'Tổng số người lý thuyết (gồm dòng tiếp liệu)',
          'Tổng số người thực tế (gồm dòng tiếp liệu)', 'Mặc định 190']


def seg_ui():
    P13.seg_banner(3, 3, 'ui')
    stt = json.load(io.open(STATE, encoding='utf-8'))
    out = {'5140 開場': fp5140(), '沙盒樹': stt['root']}
    srv = Srv(stt['root'], 6121, 'b12ui')
    vout = os.path.join(MYBOX, 'vvh_out')
    if os.path.exists(vout):
        shutil.rmtree(vout)
    os.makedirs(vout)
    try:
        db = srv.db
        env = dict(os.environ, B12_PW=P13.PW, PYTHONIOENCODING='utf-8', TEMP=srv.tmp, TMP=srv.tmp)
        # ── verify_vi_headers.py 原樣跑(175 ② 要「跑一次過」)──
        vvh = os.path.join(ROOT, 'tools', 'verify_vi_headers.py')
        wrap = os.path.join(srv.tmp, 'vvh_wrap.py')
        io.open(wrap, 'w', encoding='utf-8').write(VVH_WRAP % {'vvh': vvh, 'base': srv.base, 'out': vout})
        r0 = subprocess.run([sys.executable, wrap], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=600)
        out['verify_vi_headers 原樣'] = {'rc': r0.returncode, 'stderr 尾': r0.stderr[-700:].replace(P13.PW, '<pw>'), 'stdout 尾': r0.stdout[-500:].replace(P13.PW, '<pw>')}
        # ── 複本:只把兩個修正單路徑常數改成現在的位置(歷史修正單\),判準行一個字不動 ──
        src = rd(vvh)
        OLDP = [r"r'D:\smartpn-datacenter\DC\1_規格\M1_IE\規格書修正單_20261010_欄名中越對照與語言切換範圍_v3.md'",
                r"r'D:\smartpn-datacenter\DC\1_規格\M1_IE\規格書修正單_20261010_v3附表_段合計鍵與C500副名.md'"]
        cp = src
        for o in OLDP:
            assert src.count(o) == 1, o
            cp = cp.replace(o, o.replace('M1_IE\\', 'M1_IE\\歷史修正單\\'))
        out['verify_vi_headers 複本只改的行數'] = sum(1 for a, b in zip(src.splitlines(), cp.splitlines()) if a != b)
        vvh2 = os.path.join(HERE, '_b12_vvh_copy.py')          # 放在 tools 夾才 import 得到 _live_guard;跑完刪
        io.open(vvh2, 'w', encoding='utf-8').write(cp)
        io.open(wrap, 'w', encoding='utf-8').write(VVH_WRAP % {'vvh': vvh2, 'base': srv.base, 'out': vout})
        t0 = time.time()
        try:
            r = subprocess.run([sys.executable, wrap], capture_output=True, encoding='utf-8', errors='replace', env=env, timeout=2400)
        finally:
            os.remove(vvh2)
            os.remove(wrap)
        pngs = glob.glob(os.path.join(vout, '*.png'))
        for p in pngs:
            os.remove(p)
        vj = os.path.join(vout, 'verify_vi_headers.json')
        V = json.load(io.open(vj, encoding='utf-8')) if os.path.exists(vj) else {}
        checks = V.get('checks') or []
        out['verify_vi_headers'] = {'rc': r.returncode, '秒': round(time.time() - t0, 1), '截圖張數(已刪)': len(pngs),
                                    'stdout 尾': r.stdout[-2500:].replace(P13.PW, '<pw>'), 'stderr 尾': r.stderr[-1500:].replace(P13.PW, '<pw>'),
                                    '檢查數': len(checks), '沒過數': sum(1 for c in checks if not c[2]),
                                    '沒過(名稱 / 實得)': [[c[0], c[3][:300]] for c in checks if not c[2]][:60],
                                    '過的檢查名稱': [c[0] for c in checks if c[2]],
                                    'health': V.get('health'), 'seen_names 數': len(V.get('seen_names') or {})}
        # ── 補量:174 / 176 / 177 / 179 ──
        mt_mid = one(db, "SELECT model_id FROM model_ie_process WHERE segment='stitching' AND TRIM(COALESCE(machine_type,''))<>'' "
                         "GROUP BY model_id ORDER BY COUNT(*) DESC LIMIT 1")
        cut_mid = one(db, "SELECT model_id FROM model_ie_process WHERE segment='cutting' GROUP BY model_id ORDER BY COUNT(DISTINCT zone) DESC, COUNT(*) DESC LIMIT 1")
        out['補量 Model'] = {'機器名稱最多的(針車)': mt_mid, '裁斷分區最多的': cut_mid}
        from playwright.sync_api import sync_playwright
        X = {}
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            ctx, pg = P13.login_pg(br, srv, 'manager')
            pg.set_viewport_size({'width': 1900, 'height': 1000})
            for mid, seg in ((mt_mid, 'stitching'), (cut_mid, 'cutting'), (mt_mid, 'assembly')):
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=120&segment=%s' % (mid, seg), wait_until='domcontentloaded')
                try:
                    pg.wait_for_load_state('networkidle', timeout=20000)
                except Exception:
                    pass
                pg.wait_for_timeout(5000)
                M = {}
                for L_ in ('zh', 'vi', 'zh2'):
                    pg.click('#lang-%s' % L_[:2])
                    pg.wait_for_timeout(1800)
                    e = pg.evaluate(JS_EXTRA)
                    body = e.pop('body')
                    e['合計列 / 參數列 中文出現'] = {k: (k in body) for k in TOT_ZH}
                    e['合計列 / 參數列 越文出現'] = {k: (k in body) for k in TOT_VI}
                    M[L_] = e
                dbv = sorted(x['v'] for x in q(db, "SELECT machine_type AS v FROM model_ie_process WHERE model_id=? AND segment=? AND TRIM(COALESCE(machine_type,''))<>''", mid, seg))
                for L_ in M:
                    M[L_]['機器格值 = 庫值(多重集合)'] = sorted(M[L_]['機器格值']) == dbv
                    M[L_]['機器格值數'] = len(M[L_].pop('機器格值'))
                M['庫有值的機器格數'] = len(dbv)
                X['%s / Model %s' % (seg, mid)] = M
            ctx.close()
            br.close()
        out['補量'] = X
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b12_ui.json', out)
    return 0


if __name__ == '__main__':
    seg = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'pure': seg_pure, 'repo': seg_repo, 'ui': seg_ui}[seg]())
