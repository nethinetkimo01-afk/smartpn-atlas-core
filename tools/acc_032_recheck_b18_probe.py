# -*- coding: utf-8 -*-
"""佇列「查 · 已實作退回」第 18 批(第 256~270 條)量測工具。沿用第 13 批的沙盒站 / 重灌樣本(model 98 / stage 88)。

本批:10_SPEC 51-7 / 51-8 / 51-9 / 第52部 / 52-3 / 52-5 / 第53部 / 53-1 / 53-1a / 53-2a / 53-3 / 53-4 / 53-4a / 53-5 / 53-9。
分段(每段一份落檔 `b18_<段>.json`,在 BOX):
  base 不開站:5140 程式檔與庫 bytes / sha256[:16] 與行程起始時間(開場);10_SPEC / 02_OUT / 交接說明 / 回覆歷史 現撈;
       產品 git 與 DC git 版本線;5_產出\\更新包\\ 逐包逐支 sha;更新碼 SQL 字面
  dev  開發站(53-1a:_devstation,埠 5150,它自己的庫)照 `_start_dev_5150.cmd` 同一組環境起(不開黑窗),量完停掉
  mig  53-4a:開發站那一份舊庫的複本(在 BOX)× HEAD 程式:沒跑 migrate 直接起 ⇒ rc;跑 migrate 之後起 ⇒ /login;表欄只准多、列數不准少
  ui   (類 4)沙盒站:51-7 三角色橫幅;第 52 部 ㈠㈡㈢ / 52-3 / 52-5 列表頁四角色
  upd  (類 4)HEAD 程式的沙盒樹 + 沙盒庫 + 本機迴路 UNC 包夾:53-3 四角色更新鍵;53-4 正案 / 反案(真瀏覽器按【更新】);
       53-5 ①②③ 正案前後逐表比;53-9 `5_產出\\更新包\\first_boot.py`(那支 .bat 叫的那一支)帶沙盒參數演練一次
  end  5140 程式檔與庫、行程起始時間(收尾)
不截圖;落檔只記數字、布林、我自己建的名字與值。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/acc_032_recheck_b18_probe.py <base|dev|mig|ui|upd|end>
"""
import ctypes
import difflib
import glob
import hashlib
import io
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import acc_032_recheck_b13_probe as P13    # noqa: E402

BOX, DC = P13.BOX, P13.DC
q, one, save, Client, Srv = P13.q, P13.one, P13.save, P13.Client, P13.Srv
P13.USERS['viewer'] = ('viewer', 'B18唯讀', 'read_only')
EOLR = 60
LIVE = P13.LIVE
SPEC = os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')
PACKS = os.path.join(DC, '5_產出', '更新包')
DEV = os.path.join(ROOT, '_devstation')
UNC_BASE = r'\\127.0.0.1\D$\smartpn-datacenter\DC\9_待刪\032_recheck'


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace', newline='').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()[:16]


def git(*a, cwd=ROOT):
    r = subprocess.run(['git'] + list(a), cwd=cwd, capture_output=True)
    return r.returncode, r.stdout.decode('utf-8', 'replace')


def dcgit(*a):
    return git(*a, cwd=r'D:\smartpn-datacenter')


def listen_pid(port):
    r = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, encoding='utf-8', errors='replace')
    for l in r.stdout.splitlines():
        m = re.search(r':%d\s+\S+\s+LISTENING\s+(\d+)' % port, l)
        if m:
            return int(m.group(1))
    return None


def proc_start(pid):
    if not pid:
        return None
    r = subprocess.run(['powershell', '-NoProfile', '-Command',
                        '(Get-CimInstance Win32_Process -Filter "ProcessId=%d").CreationDate.ToString("s")' % pid],
                       capture_output=True, encoding='utf-8', errors='replace')
    return r.stdout.strip() or None


def fp5140():
    """53-1 ① / 53-1a ③ / 53-9 ④:5140 那幾支程式(站根 = first_boot 預設 --tree)與 station.db 的 bytes / sha256[:16] + 行程起始時間。"""
    out = {}
    for rel in ('flask_backend/serve.py', 'flask_backend/app.py', 'flask_backend/database.py'):
        p = os.path.join(ROOT, rel)
        out[rel] = [os.path.getsize(p), fsha(p)]
    out['station.db'] = [os.path.getsize(LIVE), fsha(LIVE)]
    pid = listen_pid(5140)
    out['5140 pid'] = pid
    out['5140 行程起始'] = proc_start(pid)
    return out


def get(url, timeout=10):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return None, repr(e)[:200].encode()


def listening(port):
    s = socket.socket()
    s.settimeout(0.8)
    r = s.connect_ex(('127.0.0.1', int(port)))
    s.close()
    return r == 0


def free_port():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    p = s.getsockname()[1]
    s.close()
    return p


def kill_tree(pid):
    if pid:
        subprocess.run(['taskkill', '/PID', str(pid), '/F', '/T'], capture_output=True)


def schema(db):
    c = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
    try:
        ts = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        cols = {t: [r[1] for r in c.execute('PRAGMA table_info("%s")' % t)] for t in ts}
        cnt = {t: c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0] for t in ts}
    finally:
        c.close()
    return {'tables': ts, 'cols': cols, 'count': cnt}


def schema_cmp(a, b):
    lost_t = sorted(set(a['tables']) - set(b['tables']))
    lost_c = {t: sorted(set(a['cols'][t]) - set(b['cols'].get(t, []))) for t in a['tables'] if t in b['cols']}
    lost_c = {t: v for t, v in lost_c.items() if v}
    fewer = {t: [a['count'][t], b['count'][t]] for t in a['tables'] if t in b['count'] and b['count'][t] < a['count'][t]}
    return {'表 前→後': [len(a['tables']), len(b['tables'])], '少掉的表': lost_t, '少掉的欄': lost_c, '列數變少的表': fewer,
            '多出的表': sorted(set(b['tables']) - set(a['tables'])),
            '多出欄的表數': sum(1 for t in a['tables'] if t in b['cols'] and set(b['cols'][t]) - set(a['cols'][t]))}


def dump_sha(db):
    c = sqlite3.connect('file:%s?mode=ro' % db.replace('\\', '/'), uri=True)
    h = hashlib.sha256()
    try:
        for l in c.iterdump():
            h.update(l.encode('utf-8'))
    finally:
        c.close()
    return h.hexdigest()[:16]


# ══ base ═════════════════════════════════════════════════════════════════════
def section(txt, head):
    i = txt.index(head)
    lvl = len(head) - len(head.lstrip('#'))
    m = re.compile(r'^#{1,%d} ' % lvl, re.M)
    j = m.search(txt, i + len(head))
    return txt[i:j.start() if j else len(txt)]


def fence_lines(lines):
    """回 set(在 fence 內的行號,0 起)。fence = ``` 或 ~~~ 開頭的行成對。"""
    inside, mark, res = False, None, set()
    for k, ln in enumerate(lines):
        s = ln.lstrip()
        if not inside and (s.startswith('```') or s.startswith('~~~')):
            inside, mark = True, s[:3]
            continue
        if inside and s.startswith(mark):
            inside = False
            continue
        if inside:
            res.add(k)
    return res


def seg_base():
    P13.seg_banner(1, 1, 'base')
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip()}
    sp = rd(SPEC)
    L = sp.split('\n')
    # 258 §51-9
    hits = [k for k, ln in enumerate(L) if '送審審核與鎖定版' in ln]
    h83 = '## 8-3 鎖定的真義'
    a = sp.index(h83)
    s83 = section(sp, h83)
    l0 = sp[:a].count('\n')
    l1 = l0 + s83.count('\n')
    fz = fence_lines(L)
    out['51-9 ①'] = {'命中行(1 起)': [k + 1 for k in hits], '命中行數': len(hits),
                     '落在 8-3 範圍內': [k + 1 for k in hits if l0 <= k < l1],
                     '落在 8-3 fence 內': [k + 1 for k in hits if l0 <= k < l1 and k in fz],
                     '8-3 範圍(1 起)': [l0 + 1, l1], '命中行前 60 字': {k + 1: L[k].strip()[:60] for k in hits}}
    prod = {}
    for f in ('flask_backend/app.py', 'ie_cell_detail.html'):
        t = rd(os.path.join(ROOT, f))
        prod[f] = {'送審審核與鎖定版是兩件獨立的事': t.count('送審審核與鎖定版是兩件獨立的事'),
                   '送審審核與鎖定版(is_approved)無關': t.count('送審審核與鎖定版(is_approved)無關') + t.count('送審審核與鎖定版（is_approved）無關')}
    out['51-9 ② 產品碼 HEAD'] = prod
    rc, cut = dcgit('show', '2c37ff46:DC/1_規格/M1_IE/10_SPEC.md')
    rc2, par = dcgit('show', '2c37ff46^:DC/1_規格/M1_IE/10_SPEC.md')
    o = {}
    if rc == 0 and rc2 == 0:
        sc, spar = section(cut, h83), section(par, h83)
        o['51-9 那一刀(2c37ff46)前後 8-3 逐行相同'] = sc == spar
        o['8-3 行數 刀前 / 刀後 / 今天'] = [spar.count('\n'), sc.count('\n'), s83.count('\n')]
        today = set(x.rstrip('\r') for x in s83.split('\n'))
        o['刀前 8-3 的行今天找不到'] = sum(1 for x in spar.split('\n') if x.rstrip('\r') not in today)
        o['今天與刀前逐行相同'] = [x.rstrip('\r') for x in s83.split('\n')] == [x.rstrip('\r') for x in spar.split('\n')]
        o['今天多出的行數'] = sum(1 for x in s83.split('\n') if x.rstrip('\r') not in set(y.rstrip('\r') for y in spar.split('\n')))
    else:
        o['git'] = [rc, rc2]
    out['51-9 ③'] = o
    # 257 §51-8
    hist = rd(os.path.join(DC, '3_過程', '回覆歷史.md'))
    h = '## 2026-10-05 11:1x · 要你決定的 · C-1291'
    body = hist[hist.index(h):hist.index('\n## ', hist.index(h) + len(h))] if h in hist else ''
    out['51-8'] = {'那一則在回覆歷史': bool(body), 'bytes': len(body.encode('utf-8')),
                   '標頭': h if body else None,
                   '含【要中樞裁】': body.count('要中樞裁'), '含「要你決定」': body.count('要你決定'),
                   '含「現況」': body.count('現況'), '含「要改哪些表」': body.count('要改哪些表'),
                   '含「得動三張表」': body.count('得動三張表'), '含「第八條」/「條 8」': body.count('第八條') + body.count('條 8'),
                   '02_OUT 今天含 C-1291': rd(os.path.join(DC, '2_指令', '02_OUT.md')).count('C-1291')}
    rc, cut51 = dcgit('show', '2c37ff46:DC/1_規格/M1_IE/10_SPEC.md')
    out['51-8 ③ 2c37ff46 那一刀 51-1~51-10 節頭在'] = {n: ('### %s ' % n) in cut51 for n in ('51-1', '51-2', '51-3', '51-4', '51-5', '51-6', '51-7', '51-8', '51-9', '51-10')}
    rc, lg = dcgit('log', '--format=%h %ad %s', '--date=iso', '-n', '400')
    out['51-8 ③ 版本線順序'] = [ln[:110] for ln in lg.split('\n') if re.search(r'C-129[1-3] ', ln)][::-1]
    # 260 §52-3 ② / ④ 與 259 ㈢(產品 git)
    rc, lg = git('log', '--format=%h', '-S', 'id="tab-bz"', '--', 'ie_list.html')
    shas = lg.split()
    out['52-3 tab-bz 出現 / 拿掉的 commit(新到舊)'] = shas
    if shas:
        rm = shas[0]
        before = git('show', '%s^:ie_list.html' % rm)[1]
        after = git('show', '%s:ie_list.html' % rm)[1]
        sh0 = git('show', '%s^:app_shell.html' % rm)[1].encode('utf-8')
        out['52-3 ④'] = {'拿掉那一刀': rm, '刀前 ie_list.html id="tab-ie" 節點數(字面)': before.count('id="tab-ie"'),
                         '刀後': after.count('id="tab-ie"'), 'HEAD': rd(os.path.join(ROOT, 'ie_list.html')).count('id="tab-ie"'),
                         '刀前 class="tabs"': before.count('class="tabs"'), 'HEAD class="tabs"': rd(os.path.join(ROOT, 'ie_list.html')).count('class="tabs"')}
        rc, d = git('diff', '--stat', '%s^' % rm, 'HEAD', '--', 'app_shell.html')
        out['52-3 ② app_shell.html'] = {'錨 = 拿掉那一刀的前一版 sha256[:16]': hashlib.sha256(sh0).hexdigest()[:16],
                                        'HEAD 工作樹 sha256[:16]': fsha(os.path.join(ROOT, 'app_shell.html')),
                                        '錨→HEAD diff --stat': d.strip()[-200:],
                                        '工作樹與 HEAD 差': git('diff', '--stat', 'HEAD', '--', 'app_shell.html')[1].strip()}
        rc, lgs = git('log', '--format=%h %ad %s', '--date=short', '%s^..HEAD' % rm, '--', 'app_shell.html')
        out['52-3 ② 錨之後動過 app_shell.html 的 commit'] = [x[:120] for x in lgs.split('\n') if x.strip()]
    # 262 第53部
    rc, cutg = dcgit('show', 'e480e8d3^:DC/1_規格/M1_IE/10_SPEC.md')
    h48 = [ln for ln in cutg.split('\n') if ln.startswith('#') and '第 48 部' in ln][0]
    i48 = cutg.index(h48)
    j48 = re.compile(r'^#{1,2} .*第 49 部', re.M).search(cutg, i48 + 1)
    p48 = cutg[i48:j48.start() if j48 else len(cutg)]
    out['第53部 ② 第48部 刀前範圍'] = [h48[:60], (j48.group(0)[:60] if j48 else '到檔尾')]
    t48 = set(x.rstrip('\r') for x in sp.split('\n'))
    gap = rd(os.path.join(DC, '3_過程', '07_GAP.md'))
    rc, gap0 = dcgit('show', 'e480e8d3^:DC/3_過程/07_GAP.md')
    gl = set(x.rstrip('\r') for x in gap.split('\n'))

    def gblock(t, gid):
        ls = t.split('\n')
        ks = [k for k, x in enumerate(ls) if re.search(r'(^|\|\s*|#+\s*)\*{0,2}%s\b' % gid, x)]
        return [ls[k] for k in ks]
    out['第53部 ②'] = {'第48部 刀前行數': p48.count('\n'), '第48部 刀前的行今天找不到': sum(1 for x in p48.split('\n') if x.rstrip('\r') not in t48),
                       'G-61 刀前行': len(gblock(gap0, 'G-61')), 'G-61 刀前行今天找不到': sum(1 for x in gblock(gap0, 'G-61') if x.rstrip('\r') not in gl),
                       'G-64 刀前行': len(gblock(gap0, 'G-64')), 'G-64 刀前行今天找不到': sum(1 for x in gblock(gap0, 'G-64') if x.rstrip('\r') not in gl)}
    scan = os.path.join(DC, '3_過程', '_c1304_scan1_out.txt')
    out['第53部 ③'] = {'在': os.path.isfile(scan), 'bytes': os.path.getsize(scan) if os.path.isfile(scan) else None}
    rc, st = dcgit('show', '--stat', '--format=%h %s', 'e480e8d3')
    out['第53部 ① e480e8d3 動到的檔'] = [x.strip()[:140] for x in st.split('\n')[1:] if '|' in x]
    rc, lgp = git('log', '--all', '--format=%h %ad %s', '--date=iso', '--since=2026-10-05 00:00', '--until=2026-10-05 23:59')
    out['第53部 ① 產品 git 10-05 當天的 commit'] = [x[:100] for x in lgp.split('\n') if x.strip()]
    # 263 / 264 埠號寫進兩份
    o2 = rd(os.path.join(DC, '2_指令', '02_OUT.md'))
    hand = os.path.join(DC, '1_規格', 'IE交接說明.md')
    hd = rd(hand) if os.path.exists(hand) else None
    out['53-1 ③'] = {'02_OUT 含 5150 行': [ln.strip()[:120] for ln in o2.split('\n') if '5150' in ln][:5],
                     'IE交接說明 在': hd is not None,
                     'IE交接說明 含 5150 行': [ln.strip()[:120] for ln in (hd or '').split('\n') if '5150' in ln][:5]}
    # 265 §53-2a
    tbl = rd(os.path.join(DC, '1_規格', 'IE分批驗收表.md'))
    rows = {}
    for ln in tbl.split('\n'):
        m = re.match(r'\|\s*驗收批\s*(\d+)\s*\|([^|]*)\|([^|]*)\|', ln)
        if m:
            rows[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip())
    pk = {}
    for d in sorted(os.listdir(PACKS)):
        m = re.match(r'^第(\d+)批(?:_(.*))?$', d)
        full = os.path.join(PACKS, d)
        if not (m and os.path.isdir(full)):
            continue
        n = int(m.group(1))
        prog = os.path.join(full, 'program')
        files = []
        for dp, dn, fn in os.walk(prog):
            for f in fn:
                files.append(os.path.relpath(os.path.join(dp, f), prog))
        miss = [r for r in files if not os.path.isfile(os.path.join(ROOT, r))]
        diff = [r for r in files if os.path.isfile(os.path.join(ROOT, r)) and fsha(os.path.join(prog, r)) != fsha(os.path.join(ROOT, r))]
        vr = [os.path.relpath(os.path.join(dp, f), full) for dp, dn, fn in os.walk(full) for f in fn if f == '驗收範圍.md']
        top = sorted(os.listdir(full))
        rec = {'批': n, '第一層': top, '驗收範圍.md 份數(整夾)': len(vr), 'program 檔數': len(files), 'program 檔': sorted(files)[:12],
               '站根找不到': miss, 'sha 與站根不同': diff}
        if os.path.isfile(os.path.join(full, '驗收範圍.md')) and n in rows:
            t = rd(os.path.join(full, '驗收範圍.md'))
            sc_ = re.search(r'##\s*範圍[^\n]*\n+(.*?)\n##', t, re.S)
            jm = re.search(r'##\s*Jim 怎麼驗[^\n]*\n+(.*?)\n##', t, re.S)
            got = [x.strip() for x in ((sc_.group(1) if sc_ else '') + '\n' + (jm.group(1) if jm else '')).split('\n') if x.strip()]
            want = [rows[n][0], rows[n][1]]
            dl = [x for x in difflib.ndiff(want, got) if x[:2] in ('- ', '+ ')]
            rec['④ 不同的行'] = len(dl)
            rec['④ 不同行前 60 字'] = [x[:62] for x in dl][:4]
        else:
            rec['④ 不同的行'] = None
            rec['④ 表上有這一批'] = n in rows
        pk[d] = rec
    out['53-2a'] = pk
    # 269 §53-5 ④:更新那幾支碼的 SQL 字面
    rx = re.compile(r"""(['"])(?:(?!\1).)*?\b(DROP\s+TABLE|DROP\s+COLUMN|DELETE\s+FROM)\b(?:(?!\1).)*\1""", re.I)
    upd = {}
    for f in ('flask_backend/update_key.py', 'flask_backend/first_boot.py', 'flask_backend/update_common.py', 'flask_backend/migrate.py',
              'flask_backend/update_release.py', 'flask_backend/pre_update_backup.py'):
        p = os.path.join(ROOT, f)
        if not os.path.exists(p):
            continue
        hitl = []
        for k, ln in enumerate(rd(p).split('\n'), 1):
            s = ln.strip()
            if s.startswith('#'):
                continue
            for mm in rx.finditer(ln):
                hitl.append([k, mm.group(2).upper(), s[:90]])
        upd[f] = {'命中': len(hitl), '前 8 處': hitl[:8]}
    t = rd(os.path.join(PACKS, 'first_boot.py'))
    upd['5_產出/更新包/first_boot.py'] = {'命中': sum(1 for ln in t.split('\n') if not ln.strip().startswith('#') for _ in rx.finditer(ln))}
    out['53-5 ④'] = upd
    # 270 §53-9 ① ③(程式字面)
    bat = os.path.join(PACKS, '第一次上線_雙擊這個.bat')
    out['53-9 ①'] = {'在': os.path.isfile(bat), 'bytes': os.path.getsize(bat) if os.path.isfile(bat) else None,
                     'bat 叫的': [x.strip() for x in open(bat, 'rb').read().decode('ascii', 'replace').split('\n') if 'python' in x.lower()],
                     'first_boot.py 與 HEAD flask_backend/first_boot.py 相同': fsha(os.path.join(PACKS, 'first_boot.py')) == fsha(os.path.join(ROOT, 'flask_backend', 'first_boot.py'))}
    save('b18_base.json', out)
    return 0


# ══ dev(53-1 ② / 53-1a ①②)═══════════════════════════════════════════════════
def seg_dev():
    P13.seg_banner(1, 1, 'dev')
    out = {'5140 開場': fp5140()}
    cmd = rd(os.path.join(DEV, '_start_dev_5150.cmd'))
    env_lines = {k: v.strip() for k, v in re.findall(r'^set (ATLAS_[A-Z_]+)=(.*)$', cmd, re.M)}
    out['_start_dev_5150.cmd 的 set'] = env_lines
    out['5150 開場就有人在聽'] = listening(5150)
    devdb = env_lines.get('ATLAS_DB')
    out['開發站庫 在'] = bool(devdb and os.path.isfile(devdb))
    tmp = tempfile.mkdtemp(prefix='b18_dev_', dir=BOX)
    env = dict(os.environ, PYTHONIOENCODING='utf-8', ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'),
               TEMP=tmp, TMP=tmp)
    env.update(env_lines)
    env.pop('SKIP_SCHEMA_GUARD', None)
    os.makedirs(env['ATLAS_BACKUP_DIR'])
    os.makedirs(env['ATLAS_BACKUP_SHARE'])
    sha0 = fsha(devdb) if out['開發站庫 在'] else None
    log = open(os.path.join(tmp, 'dev.log'), 'w', encoding='utf-8', errors='replace')
    p = None
    if not out['5150 開場就有人在聽']:
        p = subprocess.Popen([sys.executable, 'serve.py'], cwd=os.path.join(DEV, 'flask_backend'), env=env, stdout=log, stderr=subprocess.STDOUT,
                             creationflags=0x08000000)
    try:
        seq = []
        t0 = time.time()
        while time.time() - t0 < 90:
            if p is not None and p.poll() is not None:
                break
            st, b = get('http://127.0.0.1:5150/login', 5)
            seq.append(st)
            if seq[-3:] == [200, 200, 200]:
                break
            time.sleep(1)
        out['rc(None = 還在跑)'] = p.poll() if p else '沒起(已有人聽)'
        out['GET /login 序列'] = seq[-12:]
        out['連續 3 次 200'] = seq[-3:] == [200, 200, 200]
        s1, b1 = get('http://127.0.0.1:5150/login')
        s2, b2 = get('http://127.0.0.1:5150/ie_list.html')
        out['/login'] = [s1, hashlib.sha256(b1).hexdigest()[:16], len(b1)]
        out['/ie_list.html'] = [s2, hashlib.sha256(b2).hexdigest()[:16], len(b2)]
        out['兩者 sha 不同'] = out['/login'][1] != out['/ie_list.html'][1]
    finally:
        if p is not None:
            kill_tree(p.pid)
            time.sleep(2)
        log.close()
    out['log 末段'] = rd(os.path.join(tmp, 'dev.log'))[-600:]
    out['開發站庫 sha 前 → 後'] = [sha0, fsha(devdb) if out['開發站庫 在'] else None]
    out['5150 收尾還有人聽'] = listening(5150)
    out['5140 收尾'] = fp5140()
    save('b18_dev.json', out)
    return 0


# ══ mig(53-4a)═══════════════════════════════════════════════════════════════
def seg_mig():
    P13.seg_banner(1, 1, 'mig')
    out = {'5140 開場': fp5140()}
    src = os.path.join(DEV, 'flask_backend', 'data', 'station_dev.db')
    tmp = tempfile.mkdtemp(prefix='b18_mig_', dir=BOX)
    db = os.path.join(tmp, 'old.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % src.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(db)
    s0.backup(d0)
    d0.close()
    s0.close()
    out['來源'] = '開發站庫 station_dev.db 的一致快照(sqlite backup API),庫 sha256[:16] %s' % fsha(src)
    before = schema(db)
    be = os.path.join(ROOT, 'flask_backend')
    port = free_port()
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), PYTHONIOENCODING='utf-8', TEMP=tmp, TMP=tmp,
               ATLAS_BACKUP_DIR=os.path.join(tmp, 'bk'), ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'))
    env.pop('SKIP_SCHEMA_GUARD', None)
    os.makedirs(env['ATLAS_BACKUP_DIR'])
    os.makedirs(env['ATLAS_BACKUP_SHARE'])

    def boot(tag):
        lg = open(os.path.join(tmp, tag + '.log'), 'w', encoding='utf-8', errors='replace')
        p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=lg, stderr=subprocess.STDOUT, creationflags=0x08000000)
        seq = []
        t0 = time.time()
        while time.time() - t0 < 60:
            if p.poll() is not None:
                break
            st, _ = get('http://127.0.0.1:%d/login' % port, 5)
            seq.append(st)
            if seq[-3:] == [200, 200, 200]:
                break
            time.sleep(1)
        rc = p.poll()
        kill_tree(p.pid)
        time.sleep(1.5)
        lg.close()
        t = rd(os.path.join(tmp, tag + '.log'))
        return {'rc(None = 還在跑)': rc, 'GET /login 序列末 6': seq[-6:], '連續 3 次 200': seq[-3:] == [200, 200, 200],
                'log 含「拒絕啟動」': '拒絕啟動' in t, 'log 末段': t[-500:]}
    out['刀前(沒跑 ②a)直接起 HEAD serve.py'] = boot('before')
    mid = schema(db)
    out['起站失敗那一趟有沒有動到庫(表欄)'] = schema_cmp(before, mid)
    mg = subprocess.run([sys.executable, 'migrate.py'], cwd=be, env=env, capture_output=True, encoding='utf-8', errors='replace', timeout=900)
    out['②a migrate.py rc'] = mg.returncode
    out['②a 輸出末段'] = (mg.stdout + mg.stderr)[-700:]
    after = schema(db)
    out['②a 前後'] = schema_cmp(before, after)
    out['跑完 ②a 之後起 HEAD serve.py'] = boot('after')
    out['5140 收尾'] = fp5140()
    save('b18_mig.json', out)
    return 0


# ══ ui(51-7 / 第52部 / 52-3 / 52-5)═══════════════════════════════════════════
JS_BANNER = r"""()=>{const t=document.body.innerText||''; const bs=[...document.querySelectorAll('div,span,p')].filter(e=>{const r=e.getBoundingClientRect(); return r.width>0&&r.height>0&&!e.children.length&&(e.textContent||'').indexOf('本版已核准鎖定')>=0;});
  return {含本版已核准鎖定:t.split('本版已核准鎖定').length-1, 含要修改請找主管反審核:t.split('要修改請找主管反審核').length-1, 含請找主管:t.split('請找主管').length-1,
          看得到的橫幅字:bs.map(e=>(e.textContent||'').trim().slice(0,60)).slice(0,3)};}"""

JS_COLS = r"""(a)=>{
  const g=document.getElementById('grid'); if(!g) return {err:'無 #grid'};
  let sc=g.parentElement; while(sc && sc!==document.body){const cs=getComputedStyle(sc); if(/(auto|scroll)/.test(cs.overflowX) && sc.scrollWidth>sc.clientWidth) break; sc=sc.parentElement;}
  if(!sc || sc===document.body) sc=document.scrollingElement;
  const isDoc = sc===document.scrollingElement;
  const cols=['mine','shoe','model','art','eolr'];
  const th=c=>g.querySelector('thead th[data-col="'+c+'"]');
  const rect=()=>{const o={}; cols.forEach(c=>{const e=th(c); o[c]=e?Math.round(e.getBoundingClientRect().left*10)/10:null;}); return o;};
  const cellsBad=()=>{ // 每一列那幾格:left >= 容器左緣-1 且 right <= 視窗寬
    const cr=isDoc?{left:0}:sc.getBoundingClientRect(); let bad=0, n=0;
    const idx={}; [...g.querySelectorAll('thead tr.hdr th')].forEach((e,i)=>{const c=e.getAttribute('data-col'); if(c) idx[c]=i;});
    g.querySelectorAll('tbody tr.mrow').forEach(tr=>{['mine','shoe','model','art'].forEach(c=>{ if(idx[c]===undefined) return; });});
    ['mine','shoe','model','art'].forEach(c=>{const e=th(c); if(!e) return; n++; const r=e.getBoundingClientRect(); if(r.left < cr.left-1 || r.right > innerWidth) bad++;});
    return {n:n, bad:bad};};
  const r0=rect(); const w0={sw:sc.scrollWidth, cw:sc.clientWidth};
  sc.scrollLeft=sc.scrollWidth; sc.dispatchEvent(new Event('scroll'));
  return new Promise(res=>setTimeout(()=>{const r1=rect(); const b=cellsBad(); const sl=sc.scrollLeft;
    const fz=['mine','shoe','model','art'].map(c=>th(c)).filter(Boolean).map(e=>e.getBoundingClientRect());
    let ov=0; for(let i=0;i+1<fz.length;i++){ if(fz[i+1].left < fz[i].right-1) ov++; }
    sc.scrollLeft=0; res({容器:isDoc?'document':(sc.id||sc.className||sc.tagName), scrollWidth:w0.sw, clientWidth:w0.cw, 會橫捲:w0.sw>w0.cw, scrollLeft後:sl,
       捲前left:r0, 捲後left:r1, 欄頭格不合:b, 相鄰重疊對數:ov});},400));}"""

JS_VSCROLL = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const sc=document.scrollingElement; const top0=sc.scrollTop; const sh=sc.scrollHeight, ch=sc.clientHeight;
  sc.scrollTop=sc.scrollHeight; window.dispatchEvent(new Event('scroll')); await sleep(400);
  const top1=sc.scrollTop;
  let thBad=0, thN=0; document.querySelectorAll('#grid thead tr.hdr th').forEach(th=>{const r=th.getBoundingClientRect(); if(r.width<=0) return; thN++; if(r.top < -1 || r.bottom > innerHeight) thBad++;});
  const hit=id=>{const e=document.getElementById(id); if(!e) return '無節點'; const r=e.getBoundingClientRect(); if(!(r.width>0&&r.height>0)) return '看不到';
     if(r.top<0||r.bottom>innerHeight) return '不在視窗內'; const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); return (x&&(x===e||e.contains(x)))?'命中自己':('命中 '+(x?x.tagName+'.'+(x.className||''):'null'));};
  const res={scrollHeight:sh, clientHeight:ch, 會縱捲:sh>ch, scrollTop前:top0, scrollTop後:top1, 欄頭顆數:thN, 欄頭不合:thBad,
    '#q':hit('q'), '#btn-reload':hit('btn-reload'), '#btn-export':hit('btn-export'), '#btn-review-hist':hit('btn-review-hist'), '.top':(()=>{const e=document.querySelector('.top'); if(!e) return '無節點'; const r=e.getBoundingClientRect(); const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); return (r.top>=0&&r.bottom<=innerHeight&&x&&(x===e||e.contains(x)))?'命中自己':'不合('+Math.round(r.top)+')';})()};
  if(a.reload){ const g=document.getElementById('grid'); const h0=g.innerHTML.length; g.innerHTML=''; const b=document.getElementById('btn-reload');
    if(b){ const r=b.getBoundingClientRect(); const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); if(x) x.click(); }
    await sleep(3500); res.按重新載入={清空後再長回:document.querySelectorAll('#grid tr.mrow').length, 原長:h0, 新長:document.getElementById('grid').innerHTML.length}; }
  sc.scrollTop=0; return res;}"""


JS_VSCROLL2 = r"""async (a)=>{
  const sleep=ms=>new Promise(r=>setTimeout(r,ms));
  const g=document.getElementById('grid'); let sc=g.parentElement;
  while(sc && sc!==document.body){const cs=getComputedStyle(sc); if(/(auto|scroll)/.test(cs.overflowY) && sc.scrollHeight>sc.clientHeight) break; sc=sc.parentElement;}
  if(!sc || sc===document.body) sc=document.scrollingElement;
  const isDoc=sc===document.scrollingElement;
  const top0=sc.scrollTop, sh=sc.scrollHeight, ch=sc.clientHeight;
  sc.scrollTop=sc.scrollHeight; sc.dispatchEvent(new Event('scroll')); await sleep(400);
  const top1=sc.scrollTop; const cr=isDoc?{top:0}:sc.getBoundingClientRect();
  let thBad=0, thN=0; g.querySelectorAll('thead tr.hdr th').forEach(th=>{const r=th.getBoundingClientRect(); if(r.width<=0) return; thN++; if(r.top < cr.top-1 || r.bottom > innerHeight) thBad++;});
  const hit=e=>{ if(!e) return '無節點'; const r=e.getBoundingClientRect(); if(!(r.width>0&&r.height>0)) return '看不到';
     if(r.top<0||r.bottom>innerHeight) return '不在視窗內'; const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); return (x&&(x===e||e.contains(x)))?'命中自己':('命中 '+(x?x.tagName+'.'+(x.className||''):'null'));};
  const res={容器:isDoc?'document':(sc.id||sc.className||sc.tagName), scrollHeight:sh, clientHeight:ch, 會縱捲:sh>ch, scrollTop前:top0, scrollTop後:top1, 欄頭顆數:thN, 欄頭不合:thBad,
    '.top':hit(document.querySelector('.top')), '#q':hit(document.getElementById('q')), '#btn-reload':hit(document.getElementById('btn-reload')),
    '#btn-export':hit(document.getElementById('btn-export')), '#btn-review-hist':hit(document.getElementById('btn-review-hist'))};
  if(a.reload){ const h0=g.innerHTML.length; g.innerHTML=''; const b=document.getElementById('btn-reload'); const r=b.getBoundingClientRect();
    const x=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2); if(x) x.click(); await sleep(4000);
    res.按重新載入={清空後再長回列數:g.querySelectorAll('tr.mrow').length, 原長:h0, 新長:g.innerHTML.length}; }
  return res;}"""


def seg_ui2():
    """第 52 部 ㈡ 補量:縱向捲動的容器是 #grid 的捲動祖先(ui 段量的是整頁,整頁不捲 ⇒ 那一段作廢不用)。"""
    P13.seg_banner(1, 1, 'ui2')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6012, 'b18ui2', src=stt['seed_db'])
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            for role in ('editor', 'viewer', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.set_viewport_size({'width': 1600, 'height': 700})
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                pg.wait_for_timeout(1500)
                r = {'捲到底': pg.evaluate(JS_VSCROLL2, {'reload': True})}
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                pg.wait_for_timeout(1500)
                pg.add_style_tag(content='#grid thead th{position:static !important}')
                pg.wait_for_timeout(300)
                r['陰性對照 thead th 壓回 static'] = pg.evaluate(JS_VSCROLL2, {'reload': False})
                out[role] = r
                ctx.close()
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b18_ui2.json', out)
    return 0


def seg_ui():
    P13.seg_banner(1, 1, 'ui')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    srv = Srv(stt['root'], 6011, 'b18ui', src=stt['seed_db'])
    try:
        db = srv.db
        mid, sid = stt['nm']
        mgr = Client(srv, 'manager')
        ed = one(db, "SELECT id FROM sys_users WHERE username='editor'")
        out['分派 editor model %d' % mid] = mgr.call('POST', '/api/model/%d/assign' % mid, {'user_id': ed})[0]
        # 52-5:另一顆有 IE 資料、沒派給 editor 的 model
        other = q(db, """SELECT s.model_id FROM model_ie_stage s JOIN model_ie_process p ON p.stage_id=s.id
                         WHERE s.model_id<>? GROUP BY s.model_id ORDER BY s.model_id LIMIT 1""", mid)
        m_not = list(other[0].values())[0] if other else None
        out['非我維護那一顆'] = m_not
        cols = [r['name'] for r in q(db, 'PRAGMA table_info(model_master)')] if one(db, "SELECT COUNT(*) FROM sqlite_master WHERE name='model_master'") else []
        out['model_master 有 assigned 類欄'] = [c for c in cols if 'assign' in c or 'owner' in c or 'maint' in c]
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ── 52 部 / 52-3 / 52-5(列表頁)──
            lst = {}
            for role in ('editor', 'viewer', 'manager', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                r = {}
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                pg.wait_for_timeout(1500)
                r['列數 tr.mrow'] = pg.evaluate("()=>document.querySelectorAll('#grid tr.mrow').length")
                r['我的 欄頭節點'] = pg.evaluate("()=>document.querySelectorAll('#grid thead th[data-col=\"mine\"]').length")
                r['標 分派給我'] = pg.evaluate("()=>document.querySelectorAll('#grid .tag-mine').length")
                r['標 非我維護'] = pg.evaluate("()=>document.querySelectorAll('#grid .tag-not').length")
                r['#tab-bz 節點'] = pg.evaluate("()=>document.querySelectorAll('#tab-bz').length")
                r['.tabs 節點'] = pg.evaluate("()=>document.querySelectorAll('.tabs').length")
                r['#tab-ie 節點(列表頁)'] = pg.evaluate("()=>document.querySelectorAll('#tab-ie').length")
                r['整頁含【唯讀帳號沒有可改的動作】'] = pg.evaluate("()=>document.body.innerText.split('唯讀帳號沒有可改的動作').length-1")
                r['整頁含【此型體未分派給你】'] = pg.evaluate("()=>document.body.innerText.split('此型體未分派給你').length-1")
                r['㈠ 1600 寬'] = pg.evaluate(JS_COLS, {})
                pg.set_viewport_size({'width': 700, 'height': 1000})
                pg.wait_for_timeout(900)
                r['㈠ 縮到 700 寬(不重載)'] = pg.evaluate(JS_COLS, {})
                pg.add_style_tag(content='#grid th[data-col],#grid td{position:static !important}')
                pg.wait_for_timeout(400)
                r['㈠ 陰性對照 凍結欄 position 壓回 static'] = pg.evaluate(JS_COLS, {})
                pg.set_viewport_size({'width': 1600, 'height': 500})
                pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                pg.wait_for_timeout(1500)
                r['㈡ 500 高捲到底'] = pg.evaluate(JS_VSCROLL, {'reload': True})
                pg.add_style_tag(content='#grid thead th{position:static !important}')
                pg.wait_for_timeout(300)
                r['㈡ 陰性對照 thead th 壓回 static'] = pg.evaluate(JS_VSCROLL, {'reload': False})
                pg.set_viewport_size({'width': 1600, 'height': 1000})
                # 右鍵(52-5 ②③)
                if role in ('editor', 'viewer'):
                    rk = {}
                    for tag, m in (('非我維護', m_not), ('分派給我', mid)):
                        pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                        pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                        pg.wait_for_timeout(1200)
                        cell = pg.locator('tr.mrow[data-model="%d"] td.mk' % m)
                        if not cell.count():
                            rk[tag] = '找不到 model %s 那一列' % m
                            continue
                        cell.first.click(button='right')
                        pg.wait_for_timeout(800)
                        rk[tag] = pg.evaluate("""()=>{const v=[...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect(); return r.width>0&&r.height>0&&!e.children.length&&/此型體未分派給你|唯讀帳號沒有可改的動作/.test(e.textContent||'');});
                           return {命中節點:v.length, 字:v.map(e=>(e.textContent||'').trim().slice(0,40)), 寬高:v.map(e=>{const r=e.getBoundingClientRect(); return [Math.round(r.width),Math.round(r.height)];})};}""")
                        pg.keyboard.press('Escape')
                    r['右鍵'] = rk
                if role == 'editor':
                    dbl = {}
                    for tag, m in (('分派給我', mid), ('非我維護', m_not)):
                        pg.goto(srv.base + '/ie-list', wait_until='domcontentloaded')
                        pg.wait_for_selector('#grid tr.mrow', timeout=30000)
                        pg.wait_for_timeout(1200)
                        cell = pg.locator('tr.mrow[data-model="%d"] td.mk' % m)
                        if not cell.count():
                            dbl[tag] = '找不到那一列'
                            continue
                        cell.first.dblclick()
                        try:
                            pg.wait_for_selector('#grid table.zt tbody tr', timeout=25000, state='attached')
                        except Exception:
                            pass
                        pg.wait_for_timeout(2500)
                        dbl[tag] = pg.evaluate("""()=>({path:location.pathname, 可編格:[...document.querySelectorAll('#grid input, #grid select, #grid textarea')].filter(e=>!e.disabled&&!e.readOnly).length,
                                   全部格:document.querySelectorAll('#grid input, #grid select, #grid textarea').length})""")
                    r['雙擊進編輯頁'] = dbl
                lst[role] = r
                ctx.close()
            out['列表頁 四角色'] = lst
            # 52-5 ④ 後端那一層:editor 直接打存檔 API(非我維護那一顆)
            if m_not:
                ce = Client(srv, 'editor')
                st_ = q(db, 'SELECT id FROM model_ie_stage WHERE model_id=? ORDER BY id DESC LIMIT 1', m_not)
                fp0 = P13.P11.mip_fp(db, m_not)
                s0 = fsha(db)
                rows = q(db, "SELECT seq, zone FROM model_ie_process WHERE model_id=? ORDER BY id LIMIT 1", m_not)
                body = {'eolr': EOLR, 'segment': 'cutting', 'stage_id': (st_[0]['id'] if st_ else None),
                        'rows': [{'seq': (rows[0]['seq'] if rows else 1), 'zone': (rows[0]['zone'] if rows else '裁斷機'), 'process_name': 'B18改不動'}]}
                st, j = ce.call('POST', '/api/model/%d/ie_rows' % m_not, body)
                out['52-5 ④ 存檔 API'] = {'status': st, 'error': (j or {}).get('error') if isinstance(j, dict) else None,
                                          'model_ie_process 指紋 前': fp0, '後': P13.P11.mip_fp(db, m_not)}
            # ── 52 部 ㈢ / 52-3 ③(殼)──
            ctx, pg = P13.login_pg(br, srv, 'editor')
            pg.goto(srv.base + '/app', wait_until='domcontentloaded')
            pg.wait_for_timeout(4000)
            sh = {'.main-tabs 按鈕': pg.evaluate("()=>[...document.querySelectorAll('.main-tabs button')].map(b=>(b.textContent||'').trim())")}
            pg.click('#tab-bianche')
            pg.wait_for_timeout(5000)
            fb = pg.frame(name='frame-bianche')
            sh['切到編制表 frame 在'] = fb is not None
            sh['編制表 必定在的元素(body 下可見 button 數)'] = fb.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.getBoundingClientRect().width>0).length") if fb else None
            sh['編制表 path'] = fb.evaluate('()=>location.pathname') if fb else None
            pg.click('#tab-ie')
            pg.wait_for_timeout(5000)
            fi = pg.frame(name='frame-ie')
            sh['切回 IE 表 tr.mrow'] = fi.evaluate("()=>document.querySelectorAll('#grid tr.mrow').length") if fi else None
            sh['IE 表 path'] = fi.evaluate('()=>location.pathname') if fi else None
            sh['IE 表 iframe 裡 .tabs / #tab-bz'] = fi.evaluate("()=>[document.querySelectorAll('.tabs').length, document.querySelectorAll('#tab-bz').length]") if fi else None
            out['殼 切換'] = sh
            ctx.close()
            # ── 51-7 鎖定版橫幅(三角色)──
            ce = Client(srv, 'editor')
            sres = ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
            ids = [rv.get('id') for rv in (mgr.call('GET', '/api/ie/review/queue')[1].get('reviews') or []) if str(rv.get('model_stage_id')) == str(sid)]
            ap = [mgr.call('POST', '/api/ie/review/%s/approve' % i, {'confirm': True, 'confirm_other': True})[0] for i in ids]
            out['51-7 造鎖定版'] = {'送審': sres[0], '通過': ap, 'model_ie_stage_approved 列數': one(db, 'SELECT COUNT(*) FROM model_ie_stage_approved WHERE model_id=?', mid)}
            bn = {}
            for role in ('editor', 'manager', 'viewer', 'admin'):
                ctx, pg = P13.login_pg(br, srv, role)
                pg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR), wait_until='domcontentloaded')
                try:
                    pg.wait_for_selector('#grid table.zt thead th', timeout=25000, state='attached')
                except Exception:
                    pass
                pg.wait_for_timeout(2500)
                bn[role] = pg.evaluate(JS_BANNER)
                ctx.close()
            out['51-7 橫幅'] = bn
            br.close()
    finally:
        srv.stop()
    out['5140 收尾'] = fp5140()
    save('b18_ui.json', out)
    return 0


# ══ upd(53-3 / 53-4 / 53-5 ①②③ / 53-9 ②③)══════════════════════════════════
USERS_UPD = [('b18_mgr', 'B18經理', 'manager'), ('b18_ed', 'B18編輯', 'data_entry'), ('b18_vw', 'B18唯讀', 'read_only'), ('b18_adm', 'B18管理', 'admin')]

WIN = r"""
import ctypes, ctypes.wintypes as W
u = ctypes.windll.user32
def visible_consoles():
    res = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, W.HWND, W.LPARAM)
    def cb(h, l):
        if u.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(256); u.GetClassNameW(h, b, 256)
            if b.value in ('ConsoleWindowClass', 'CASCADIA_HOSTING_WINDOW_CLASS', 'PseudoConsoleWindow'):
                pid = W.DWORD(); u.GetWindowThreadProcessId(h, ctypes.byref(pid))
                t = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, t, 256)
                res.append((int(h), int(pid.value), b.value, t.value[:80]))
        return True
    u.EnumWindows(cb, 0)
    return res
"""
_ns = {}
exec(WIN, _ns)
visible_consoles = _ns['visible_consoles']


def seg_upd():
    P13.seg_banner(1, 1, 'upd')
    stt = P13.state()
    out = {'5140 開場': fp5140()}
    tmp = tempfile.mkdtemp(prefix='b18_upd_', dir=BOX)
    tree = os.path.join(tmp, 'tree')
    be = os.path.join(tree, 'flask_backend')
    data = os.path.join(be, 'data')
    os.makedirs(data)
    src_be = os.path.join(ROOT, 'flask_backend')
    for f in os.listdir(src_be):
        p_ = os.path.join(src_be, f)
        if os.path.isfile(p_) and os.path.splitext(f)[1] in ('.py', '.json', '.sql', '.txt'):
            shutil.copy2(p_, be)
    for f in os.listdir(ROOT):
        p_ = os.path.join(ROOT, f)
        if os.path.isfile(p_) and os.path.splitext(f)[1] in ('.html', '.js', '.css', '.py') and not f.startswith(('_', 'test_', 'sim', 's14', 'uat')):
            shutil.copy2(p_, tree)
    dbp = os.path.join(data, 'sbx.db')
    s0 = sqlite3.connect('file:%s?mode=ro' % stt['seed_db'].replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(dbp)
    s0.backup(d0)
    d0.close()
    s0.close()
    port = free_port()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_UPDATE_MODE='serve',
               ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), B13_PW=P13.PW, TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    env.pop('ATLAS_BACKUP_DIR', None)
    os.makedirs(env['ATLAS_BACKUP_SHARE'])
    mk = subprocess.run([sys.executable, '-c', P13.MK % {'fb': be, 'db': dbp, 'users': USERS_UPD}], capture_output=True, encoding='utf-8',
                        errors='replace', env=env)
    assert 'USERS_OK' in mk.stdout, (mk.stdout[-300:], mk.stderr[-800:])
    U = {'manager': USERS_UPD[0][0], 'editor': USERS_UPD[1][0], 'viewer': USERS_UPD[2][0], 'admin': USERS_UPD[3][0]}
    upd_local = os.path.join(BOX, 'b18_upd_src_%d' % os.getpid())
    os.makedirs(upd_local)
    upd_unc = os.path.join(UNC_BASE, os.path.basename(upd_local))
    out['更新來源 UNC 讀得到'] = os.path.isdir(upd_unc)
    json.dump({'unc': upd_unc}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
    sj = os.path.join(be, 'update_settings.json')
    c0 = json.load(open(sj, encoding='utf-8'))
    c0['countdown_s'] = 2
    c0['est_minutes'] = 1
    json.dump(c0, open(sj, 'w', encoding='utf-8'))
    sys.path.insert(0, src_be)
    import version_info as vi
    logf = open(os.path.join(tmp, 'svc.log'), 'ab')
    started = []

    def start():
        p_ = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=be, env=env, stdout=logf, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, creationflags=0x08000000)
        started.append(p_.pid)
        t0 = time.time()
        while time.time() - t0 < 90:
            if get(base + '/api/health', 3)[0] == 200:
                return True
            time.sleep(0.5)
        return False

    def make_pack(n, name, extra=None):
        for old in glob.glob(os.path.join(upd_local, '第*批_*')):
            shutil.rmtree(old, ignore_errors=True)
        d = os.path.join(upd_local, '第%d批_%s' % (n, name))
        pg_ = os.path.join(d, 'program', 'flask_backend')
        os.makedirs(pg_)
        open(os.path.join(pg_, '_b18_batch_%d.txt' % n), 'w').write('b18 %d %s' % (n, name))
        for k, v in (extra or {}).items():
            open(os.path.join(pg_, k), 'w', encoding='utf-8').write(v)
        pairs = {rel: vi.sha256_file(p_) if hasattr(vi, 'sha256_file') else hashlib.sha256(open(p_, 'rb').read()).hexdigest() for rel, p_ in vi._files(tree)}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p_ = os.path.join(dp, f)
                pairs[os.path.relpath(p_, os.path.join(d, 'program')).replace('\\', '/')] = hashlib.sha256(open(p_, 'rb').read()).hexdigest()
        json.dump({'batch': n, 'fingerprint': vi.fingerprint_of(pairs)}, open(os.path.join(pg_, 'BUILD.json'), 'w'))
        decl = {}
        for dp, dn, fn in os.walk(os.path.join(d, 'program')):
            for f in fn:
                p_ = os.path.join(dp, f)
                decl[os.path.relpath(p_, os.path.join(d, 'program')).replace('\\', '/')] = hashlib.sha256(open(p_, 'rb').read()).hexdigest()
        json.dump({'batch': n, 'files': decl}, open(os.path.join(d, '包內容.json'), 'w'))
        open(os.path.join(d, '驗收範圍.md'), 'w', encoding='utf-8').write('# 沙盒\n\n## 範圍\n\nB18沙盒第%d批範圍句\n\n## Jim 怎麼驗\n\n沙盒\n' % n)
        return d

    def prog_sha(pack):
        res = {}
        base_ = os.path.join(pack, 'program')
        for dp, dn, fn in os.walk(base_):
            for f in fn:
                rel = os.path.relpath(os.path.join(dp, f), base_)
                tp = os.path.join(tree, rel)
                res[rel.replace('\\', '/')] = [fsha(os.path.join(dp, f)), fsha(tp) if os.path.exists(tp) else None]
        return res

    def tree_sha():
        return {rel: fsha(p_) for rel, p_ in vi._files(tree)}

    def nbk():
        d = os.path.join(data, 'auto_backup')
        return len([f for f in os.listdir(d) if f.endswith('.db')]) if os.path.isdir(d) else 0

    def page_upd(br, role):
        ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(base + '/login')
        st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                         [U[role], P13.PW])
        assert st == 200, (role, st)
        pg.goto(base + '/ie-list', wait_until='domcontentloaded')
        pg.wait_for_timeout(4500)
        return ctx, pg

    JS_KEY = r"""()=>{const b=document.getElementById('btn-update'); const r=b?b.getBoundingClientRect():null;
       return {節點:document.querySelectorAll('#btn-update').length, disabled:b?b.disabled:null, 在視窗內:r?(r.width>0&&r.height>0&&r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth):null,
               對照組_btn_reload:document.querySelectorAll('#btn-reload').length, 對照組_q:document.querySelectorAll('#q').length,
               字:b?(b.textContent||'').trim():null};}"""

    def hover_tip(pg):
        w = pg.locator('#updwrap')
        if not w.count():
            return None
        w.hover()
        pg.wait_for_timeout(500)
        t = pg.evaluate("()=>{const t=document.getElementById('updtip'); return t?{display:getComputedStyle(t).display, text:t.innerText}:null;}")
        pg.mouse.move(5, 500)
        return t

    def page_text(pg):
        return pg.evaluate("()=>document.body.innerText")

    try:
        out['起站'] = start()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            # ── 53-3 ④ 沒有新包 ──
            k3 = {}
            for role in ('manager', 'viewer', 'editor', 'admin'):
                ctx, pg = page_upd(br, role)
                r = pg.evaluate(JS_KEY)
                if role == 'manager':
                    r['滑過提示'] = hover_tip(pg)
                    tx = page_text(pg) + '\n' + ((r['滑過提示'] or {}).get('text') or '')
                    r['畫面字 已是最新'] = tx.count('已是最新')
                    r['畫面字 目前版本:第'] = len(re.findall(r'目前版本[::]\s*第\s*\S+\s*批', tx))
                    r['畫面字 目前版本:(任何)'] = len(re.findall(r'目前版本[::]', tx))
                st = pg.evaluate("async ()=>{const r=await fetch('/api/update/apply',{method:'POST'}); return r.status;}")
                r['POST /api/update/apply'] = st
                r['GET /api/update/status'] = pg.evaluate("async ()=>{const r=await fetch('/api/update/status'); return r.status;}")
                k3[role] = r
                ctx.close()
            out['53-3 沒有新包'] = k3
            # ── 53-3 ①③ 有新包 ──
            cur = json.loads(get(base + '/api/health')[1] or b'{}').get('batch') if True else None
            out['起站時 health batch'] = cur
            n1 = (cur or 0) + 1
            make_pack(n1, '好包')
            ctx, pg = page_upd(br, 'manager')
            r = pg.evaluate(JS_KEY)
            r['滑過提示'] = hover_tip(pg)
            tx = page_text(pg) + '\n' + ((r['滑過提示'] or {}).get('text') or '')
            r['畫面字 可更新:第 N 批'] = len(re.findall(r'可更新[::]\s*第\s*%d\s*批' % n1, tx))
            r['畫面字 有新版:第 N 批'] = len(re.findall(r'有新版[::]\s*第\s*%d\s*批' % n1, tx))
            r['畫面字 目前版本:第 X 批'] = len(re.findall(r'目前版本[::]\s*第\s*\S+\s*批', tx))
            r['畫面字 驗收範圍那一句'] = tx.count('B18沙盒第%d批範圍句' % n1)
            out['53-3 有新包 manager'] = r
            # ── 53-4 正案 ──
            def tsha(dbx):
                c = sqlite3.connect('file:%s?mode=ro' % dbx.replace('\\', '/'), uri=True)
                try:
                    ts_ = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
                    return {t: hashlib.sha256(repr(c.execute('SELECT * FROM "%s" ORDER BY rowid' % t).fetchall()).encode('utf-8')).hexdigest()[:16] for t in ts_}
                finally:
                    c.close()

            def cmdline(pid):
                r_ = subprocess.run(['powershell', '-NoProfile', '-Command',
                                     '$p=Get-CimInstance Win32_Process -Filter "ProcessId=%d"; if($p){$p.Name+" | "+$p.CommandLine+" | parent "+$p.ParentProcessId}' % pid],
                                    capture_output=True, encoding='utf-8', errors='replace')
                return r_.stdout.strip()[:220]

            def press_and_watch(pg, after=45):
                con0 = {w[0] for w in visible_consoles()}
                loads = [0]
                pg.on('load', lambda *_: loads.__setitem__(0, loads[0] + 1))
                t0 = time.time()
                pg.click('#btn-update')
                pg.wait_for_timeout(800)
                dlg = pg.evaluate("()=>[...document.querySelectorAll('button')].filter(b=>b.getBoundingClientRect().width>0).map(b=>(b.textContent||'').trim()).filter(t=>t==='更新'||t==='取消')")
                okb = pg.locator('.atlas-dlg button, [role=dialog] button').filter(has_text='更新')
                if okb.count():
                    okb.last.click()
                else:
                    pg.get_by_role('button', name='更新').last.click()
                hist, newc, res, done = [], {}, None, None
                while time.time() - t0 < 600:
                    time.sleep(1)
                    for w in visible_consoles():
                        if w[0] not in con0 and w[0] not in newc:
                            newc[w[0]] = list(w) + [cmdline(w[1])]
                    try:
                        m = pg.evaluate("()=>{const e=document.getElementById('msg'); return [e?(e.innerText||''):null, document.title.slice(0,60), location.pathname]}")
                        if not hist or hist[-1][1:] != m:
                            hist.append([round(time.time() - t0, 1)] + m)
                    except Exception as e:
                        if not hist or hist[-1][1] != '例外':
                            hist.append([round(time.time() - t0, 1), '例外', type(e).__name__, ''])
                    if done is None:
                        try:
                            r_ = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
                            if not r_.get('running') and float(r_.get('ts', 0)) > t0 - 1:
                                res, done = r_, time.time()
                        except Exception:
                            pass
                    elif time.time() - done > after:
                        break
                tip = None
                try:
                    tip = hover_tip(pg)
                except Exception:
                    pass
                return {'確認框鈕': dlg, '秒': round(time.time() - t0, 1), '結果檔': {k: (res or {}).get(k) for k in ('ok', 'batch', 'from', 'code', 'reason', 'scope', 'last_line')},
                        '#msg 歷程': hist[-25:], '頁面 load 次數': loads[0], '新開看得到的 console 視窗': list(newc.values()), '收尾滑過提示': tip}

            sch0 = schema(dbp)
            bk0 = nbk()
            pk1 = os.path.join(upd_local, '第%d批_好包' % n1)
            w1 = press_and_watch(pg)
            msgs = '\n'.join((h[1] or '') for h in w1['#msg 歷程'] if h[1] != '例外')
            seq = []
            for _ in range(10):
                seq.append(get(base + '/login', 5)[0])
                if seq[-3:] == [200, 200, 200]:
                    break
                time.sleep(1)
            w1.update({'畫面字 已更新到第 N 批(#msg 歷程)': msgs.count('已更新到第 %d 批' % n1),
                       '畫面字 驗收範圍那一句(#msg 歷程)': msgs.count('B18沙盒第%d批範圍句' % n1),
                       'auto_backup 份數 前 → 後': [bk0, nbk()], '包內 vs 站上 sha': prog_sha(pk1),
                       '/login 序列': seq, '連續 3 次 200': seq[-3:] == [200, 200, 200],
                       '人工輸入': '除了按【更新】與確認框【更新】之外 0 次(本工具沒有任何鍵盤輸入)'})
            out['53-4 正案'] = w1
            out['53-5 ①②③ 正案前後'] = schema_cmp(sch0, schema(dbp))
            ctx.close()
            # 正案之後:另開一頁看 manager 畫面(53-3 ③ 目前版本:第 X 批)
            ctx, pg = page_upd(br, 'manager')
            out['53-3 正案之後 manager 滑過提示'] = hover_tip(pg)
            out['53-3 正案之後 頁面整頁含「已更新到第」'] = page_text(pg).count('已更新到第')
            ctx.close()
            # ── 53-4 反案(壞包:app.py 一開頭就 raise)──
            n2 = n1 + 1
            bad_app = 'raise SystemExit("B18 故意弄壞的包")\n'
            make_pack(n2, '壞包', extra={'app.py': bad_app})
            ctx, pg = page_upd(br, 'manager')
            out['53-4 反案 按之前 鈕'] = pg.evaluate(JS_KEY)
            ts1 = tree_sha()
            tb1 = tsha(dbp)
            dsha1, fsha1, bk1 = dump_sha(dbp), fsha(dbp), nbk()
            w2 = press_and_watch(pg)
            for _ in range(60):
                if get(base + '/login', 5)[0] == 200:
                    break
                time.sleep(1)
            msgs = '\n'.join((h[1] or '') for h in w2['#msg 歷程'] if h[1] != '例外')
            ts2 = tree_sha()
            tb2 = tsha(dbp)
            w2.update({'畫面字 更新失敗,已退回第 X 批,資料未動(#msg 歷程)': len(re.findall(r'更新失敗[,,]\s*已退回第\s*\S+\s*批[,,]\s*資料未動', msgs)),
                       '畫面字 含「資料未動」': msgs.count('資料未動'), '畫面字 含「已退回」': msgs.count('已退回'), '畫面字 含「更新失敗」': msgs.count('更新失敗'),
                       '程式 sha 與按之前不同的檔': sorted(k for k in set(ts1) | set(ts2) if ts1.get(k) != ts2.get(k)),
                       '庫 iterdump sha 按之前 → 後': [dsha1, dump_sha(dbp)], '庫檔 sha 按之前 → 後': [fsha1, fsha(dbp)],
                       '庫 內容不同的表': sorted(t for t in set(tb1) | set(tb2) if tb1.get(t) != tb2.get(t)),
                       'auto_backup 份數 前 → 後': [bk1, nbk()],
                       '站上 app.py 是壞包那一支': (open(os.path.join(be, 'app.py'), encoding='utf-8', errors='replace').read() == bad_app)})
            out['53-4 反案'] = w2
            ctx.close()
            br.close()
        # ── 53-9 ②③:那支 .bat 叫的 first_boot.py(5_產出\\更新包\\)帶沙盒參數 ──
        for old in glob.glob(os.path.join(upd_local, '第*批_*')):
            shutil.rmtree(old, ignore_errors=True)
        n3 = n2 + 1
        pk3 = make_pack(n3, '演練')
        bk3 = nbk()
        r9 = subprocess.run([sys.executable, os.path.join(PACKS, 'first_boot.py'), '--mode', 'serve', '--port', str(port), '--tree', tree,
                             '--db', dbp, '--pack', pk3, '--packdir', upd_local],
                            capture_output=True, env=env, timeout=900, creationflags=0x08000000)
        so = r9.stdout.decode('utf-8', 'replace')
        lines = [x.strip() for x in so.replace('\r', '').split('\n') if x.strip()]
        seq = []
        for _ in range(30):
            seq.append(get(base + '/login', 5)[0])
            if seq[-3:] == [200, 200, 200]:
                break
            time.sleep(1)
        out['53-9 演練'] = {'rc': r9.returncode, 'stdout 各行': lines[-12:], '最後一個非空行': lines[-1] if lines else None,
                           'auto_backup 份數 前 → 後': [bk3, nbk()], '/login 序列': seq, '包內 vs 站上 sha': prog_sha(pk3),
                           'stdout 編碼': 'utf-8(PYTHONIOENCODING)', 'stderr 末段': r9.stderr.decode('utf-8', 'replace')[-300:]}
    finally:
        pid = listen_pid(port)
        if pid:
            kill_tree(pid)
        for p_ in started:
            kill_tree(p_)
        logf.close()
        shutil.rmtree(upd_local, ignore_errors=True)
    out['5140 收尾'] = fp5140()
    save('b18_upd.json', out)
    return 0


def seg_end():
    P13.seg_banner(1, 1, 'end')
    save('b18_end.json', {'5140 收尾': fp5140(), 'at': time.strftime('%Y-%m-%dT%H:%M:%S')})
    return 0


if __name__ == '__main__':
    seg = sys.argv[1] if len(sys.argv) > 1 else ''
    sys.exit({'base': seg_base, 'dev': seg_dev, 'mig': seg_mig, 'ui': seg_ui, 'ui2': seg_ui2, 'upd': seg_upd, 'end': seg_end}[seg]())
