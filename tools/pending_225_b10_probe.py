# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 10 批(第 136~150 條 / 共 225)量表。

15 條 = 修正單 20261009_交付三關 §二 §四 / 取包與安裝一律先複製到本機 §一 §二 §三 / 導入版與匯入判準 §一 §二 §四 /
        更新取包的共享認證 §一 §二 / 更新對使用者友善 §一 §三 §四 / 更新流程驗收與逾時 §二 §三。
沙盒樹 = 第 9 批用 git archive 建的那一棵(tree_4e71533);本輪 pure 段量 `git diff 4e71533 HEAD`(產品碼,tools 除外)= 0 檔才用。
借既有量表原樣重跑(只改落檔夾,判準行不動):
  「查 · 已實作退回」第 20 批 `acc_032_recheck_b20_probe.py` src289 段 → 141~143 (a)(b)(第 20 批 293 同一份驗收節)
upd 段照第 18 批 `acc_032_recheck_b18_probe.py` upd 段的作法(HEAD 程式複製成沙盒樹、ATLAS_UPDATE_MODE=serve、本機迴路 UNC 包夾、
真瀏覽器 manager 按【更新】→ 確認框【更新】),本批多記:本機暫存(update_stage)每秒的狀態與雜湊、別的使用者那一頁看到什麼、
更新行程日誌(update_run.log)寫了什麼。四趟:好包 / 壞包(app.py 一開頭就 raise)/ 改壞來源一個檔(包內容.json 記的雜湊對不上)/
空間不足(update_settings.json 的 tmp_reserve_mb 設成比磁碟可用空間還大 —— 程式算「需要 = 包大小 + 保留」對「可用」,與真的塞滿走同一條判斷)。
分段(每段一份落檔 `b10_<段>.json`,在 D:\\smartpn-station\\沙盒\\p225\\b10\\):
  pure  不開站:5140 指紋;產品碼 4e71533 → HEAD;136 / 137 (a)(b)(c);138~140 (e 程式)(g);141~143 (c)(d)(g);
        146~148 (g);149 / 150 (a)(g)
  src   第 20 批 src289 原樣重跑(141~143 (a)(b))
  upd   (類 4,經 heavy.py)沙盒站真瀏覽器按更新鈕四趟:138~140 (a)~(f);144 / 145 (e);146~148 (a)(e)(f);149 / 150 (b)(f)
不截圖;落檔只記數字、布林、我自己建的名字與值。沙盒帳號密碼每趟隨機、不落檔。
用法:python tools/pending_225_b10_probe.py <pure|src|upd>
"""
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
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b10')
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
PACKS = os.path.join(OUT5, '更新包')
OLD = os.path.join(OUT5, '舊系統資料_20261009')
ORD = os.path.join(DC, '2_指令', '00_中樞與執行端往來')
SHARE = r'\\172.16.1.222\ME_Storage\ME Library\IE系統更新'
UNC_BASE = r'\\127.0.0.1\D$\smartpn-station\沙盒\p225\b10'
fp5140 = P18.fp5140
USERS_UPD = [('b10_mgr', 'B10經理', 'manager'), ('b10_vw', 'B10唯讀', 'read_only')]


def save(name, obj):
    p = os.path.join(MYBOX, name)
    io.open(p, 'w', encoding='utf-8').write(json.dumps(obj, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p, flush=True)


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def fsha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def git(*a, cwd=ROOT):
    r = subprocess.run(['git', '-c', 'core.quotepath=off'] + list(a), cwd=cwd, capture_output=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout


IMG = re.compile(r'\.(png|jpe?g|gif|webp)\b|截圖', re.I)


# ══ pure ══════════════════════════════════════════════════════════════════
def seg_pure():
    P13.seg_banner(1, 3, 'pure')
    stt = json.load(io.open(STATE, encoding='utf-8'))
    out = {'5140 開場': fp5140(), 'HEAD': git('rev-parse', '--short', 'HEAD')[1].strip(), '沙盒樹': stt['root']}
    out['產品碼 4e71533(沙盒樹那一版)→ HEAD 有變的檔'] = [x for x in git('diff', '--name-only', '4e71533', 'HEAD', '--', '.', ':!tools')[1].splitlines() if x]
    out['本工作樹產品碼未提交改動'] = [x for x in git('status', '--porcelain', '--', '.', ':!tools')[1].splitlines() if not x.startswith('??')]
    # ── 136 / 137 (a) 每一批的驗收表:第一關有沒有截圖證據 ──
    tabs = []
    for dp, dn, fn in os.walk(PACKS):
        if os.path.relpath(dp, PACKS).count(os.sep) >= 2:          # 只看到第 3 層(包內的 program 不看)
            dn[:] = []
        dn[:] = [d for d in dn if d not in ('program', '_歷史')]
        for n in fn:
            if '驗收' in n and n.endswith(('.md', '.html')):
                p = os.path.join(dp, n)
                t = rd(p)
                tabs.append({'檔': os.path.relpath(p, OUT5), '含「第一關」': t.count('第一關'), '含截圖 / 圖檔字樣': len(IMG.findall(t)),
                             '含「第一關」且同一行有截圖 / 圖檔': sum(1 for l in t.splitlines() if '第一關' in l and IMG.search(l))})
    out['136 (a) 5_產出\\更新包 驗收表(到第 3 層,檔名含「驗收」)'] = tabs
    # ── 136 / 137 (b) 執行端回報有沒有寫「第一關過了 / 沒過」──
    reps = []
    for dp, dn, fn in os.walk(ORD):
        for n in fn:
            if re.match(r'\d{3}_執行端_回報_', n):
                t = rd(os.path.join(dp, n))
                reps.append([n, t.count('第一關')])
    out['136 (b) 執行端回報(往來資料夾含 _已結案)'] = {'份數': len(reps), '含「第一關」的份數': sum(1 for r in reps if r[1]),
                                                '含「第一關」的': [r[0] for r in reps if r[1]],
                                                '出包那一則(001)含「第一關」': [r for r in reps if r[0].startswith('001_')]}
    # ── 136 / 137 (c) 交給 Jim 的東西(共享資料夾現行包 A2 的驗收清單)──
    ja = os.path.join(PACKS, '129上線_複製這個_20261019_包A2', 'Jim驗收清單_包A.md')
    jt = rd(ja)
    out['136 (c) 包 A2 Jim驗收清單_包A.md'] = {'在': os.path.isfile(ja), '含「第一關」': jt.count('第一關'), '含「真畫面」/「真的畫面」': jt.count('真畫面') + jt.count('真的畫面'),
                                            '含截圖 / 圖檔字樣': len(IMG.findall(jt)), '含「演練」': jt.count('演練'), '含「沙盒」': jt.count('沙盒')}
    # ── 138~140 (g) 操作卡最前面有「先複製到本機再雙擊」三語 ──
    def head_check(p, nlines=15):
        try:
            t = rd(p)
        except OSError as e:
            return {'讀得到': False, '錯': type(e).__name__}
        hd = '\n'.join(t.splitlines()[:nlines])
        return {'讀得到': True, '全檔含「複製」': t.count('複製'), '全檔含「本機」': t.count('本機'),
                '前 %d 行含「複製」' % nlines: hd.count('複製'), '前 %d 行含「先」…「複製」…「本機」同一行' % nlines: sum(1 for l in hd.splitlines() if re.search(r'先.*複製.*本機|複製到.*本機', l)),
                '前 %d 行含英文 copy' % nlines: len(re.findall(r'\bcopy\b', hd, re.I)), '前 %d 行含越文 sao chép' % nlines: len(re.findall(r'sao ch[ée]p', hd, re.I)),
                '全檔含英文 copy': len(re.findall(r'\bcopy\b', t, re.I)), '全檔含越文 sao chép': len(re.findall(r'sao ch[ée]p', t, re.I))}
    out['138 (g) 操作卡'] = {
        '共享 上線第一天操作順序.md': head_check(os.path.join(SHARE, '上線第一天操作順序.md')),
        '共享 129現場驗收單.md': head_check(os.path.join(SHARE, '129現場驗收單.md')),
        '共享 現行包 129上線操作卡.md': head_check(os.path.join(SHARE, '129上線_複製這個_20261019_包A2', '129上線操作卡.md')),
        '5_產出 包 A2 129上線操作卡.md': head_check(os.path.join(PACKS, '129上線_複製這個_20261019_包A2', '129上線操作卡.md'))}
    # ── 141~143 (c)(d):5140 複本(照第 20 批 base 段同一組查法)──
    cp = os.path.join(MYBOX, 'b10_pure_live.db')
    if os.path.exists(cp):
        os.remove(cp)
    s0 = sqlite3.connect('file:%s?mode=ro' % P13.LIVE.replace('\\', '/'), uri=True)
    d0 = sqlite3.connect(cp)
    s0.backup(d0)
    d0.close()
    s0.close()
    c = sqlite3.connect('file:%s?mode=ro' % cp.replace('\\', '/'), uri=True)
    Q = lambda s, *a: c.execute(s, a).fetchall()
    out['141 (c)(d) 5140 複本'] = {
        '(d) 計算欄非空格數': {k: Q("SELECT SUM(%s IS NOT NULL) FROM model_ie_process" % k)[0][0] for k in (
            'standard_time', 'machine_time', 'manual_time', 'cut_machine_operators',
            'post_marking_theory', 'post_skiving_theory', 'post_attach_theory', 'post_edge_theory', 'post_heat_theory', 'post_polish_theory',
            'post_marking_actual', 'post_skiving_actual', 'post_attach_actual', 'post_edge_actual', 'post_heat_actual', 'post_polish_actual')},
        '(d) 裁斷機 / 裁斷手工 / YINGHUI 正常時間非空': Q("SELECT zone, SUM(normal_time IS NOT NULL) FROM model_ie_process WHERE zone IN ('裁斷機','裁斷手工','YINGHUI') GROUP BY zone"),
        '(d) model_mp 列數(舊系統段層 MP)': Q("SELECT COUNT(*) FROM model_mp")[0][0],
        '(c) model 表 *_mp 非空的 Model 數': Q('SELECT COUNT(*) FROM model WHERE cutting_mp IS NOT NULL OR stitching_mp IS NOT NULL OR assembly_mp IS NOT NULL OR stock_mp IS NOT NULL')[0][0],
        'model_ie_process 列數': Q('SELECT COUNT(*) FROM model_ie_process')[0][0]}
    c.close()
    os.remove(cp)
    r12 = rd(os.path.join(OLD, '匯入報告_清空重匯_20261012.md'))
    out['141 (g) 匯入報告'] = {'匯入報告檔': sorted(f for f in os.listdir(OLD) if f.startswith('匯入報告')),
                               '清空重匯報告 含「工序本體列數」': '工序本體列數' in r12, '含「缺漏 0」': '缺漏 0' in r12,
                               '含「不匯」': '不匯' in r12, '含漏的原因(唯一值重複)': '唯一值重複' in r12}
    # ── 138~140 (e)/(f) 程式裡有沒有那一步(只記位置,判定看 upd 段真的跑出來的)──
    fb = rd(os.path.join(ROOT, 'flask_backend', 'first_boot.py'))
    out['138 (e)(f) first_boot.py'] = {'含「空間不足,需要」': fb.count('空間不足,需要'), '含 E-UPD-04': fb.count('E-UPD-04'), '含 E-UPD-05': fb.count('E-UPD-05'),
                                       '含「暫存保留在」': fb.count('暫存保留在')}
    # ── 146~148 (g) / 149 / 150 (a) 真機 5140 更新證據;149 / 150 (g) 更新事故記錄 ──
    o5 = os.listdir(OUT5)
    out['149 (a) 5_產出 第一層名稱含 5140 且含 更新'] = [x for x in o5 if '5140' in x and '更新' in x]
    inc = os.path.join(OUT5, '更新事故')
    out['149 (g) 5_產出\\更新事故 第一層'] = sorted(os.listdir(inc)) if os.path.isdir(inc) else None
    for f in out['149 (a) 5_產出 第一層名稱含 5140 且含 更新']:
        t = rd(os.path.join(OUT5, f))
        out['149 (a) %s' % f] = {'含 service': len(re.findall(r'service', t, re.I)), '含「成功」': t.count('成功'), '含截圖 / 圖檔字樣': len(IMG.findall(t)),
                                 '前 3 行': t.splitlines()[:3]}
    tq = rd(os.path.join(DC, '00_任務順序.md'))
    out['149 (a) 00_任務順序 sim129 / 更新鍵那一列在等誰'] = [l.split('|')[-2].strip() for l in tq.splitlines() if l.startswith('|') and '更新鍵 · sim129 真機一按' in l]
    out['149 (a) 共享資料夾第一層'] = sorted(os.listdir(SHARE))
    out['5140 收尾'] = fp5140()
    save('b10_pure.json', out)
    return 0


# ══ src(第 20 批 src289 原樣重跑)══════════════════════════════════════════
def seg_src():
    P13.seg_banner(2, 3, 'src')
    import acc_032_recheck_b20_probe as B20
    B20.BOX = MYBOX
    B20.save = lambda name, obj: save(name.replace('b20_', 'b10_from_b20_'), obj)
    return B20.seg_src289()


# ══ upd(類 4)════════════════════════════════════════════════════════════════
BIG = False


def seg_upd2():
    """upd 段補量(第一趟落檔 b10_upd.json 不動):好包裡多放一個 400 MB 的檔,讓「下載更新檔」那一步長到每秒取樣看得到;
    別人那一頁改記整頁「請先存檔」/「系統更新中」字數,不帶登入那一次去掉 <style> / <script> 再取字。只跑趟 1。"""
    global BIG
    BIG = True
    return seg_upd()


def seg_upd():
    P13.seg_banner(3, 3, 'upd2' if BIG else 'upd')
    stt = json.load(io.open(STATE, encoding='utf-8'))
    out = {'5140 開場': fp5140()}
    tmp = tempfile.mkdtemp(prefix='b10_upd_', dir=MYBOX)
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
    port = P18.free_port()
    base = 'http://127.0.0.1:%d' % port
    env = dict(os.environ, ATLAS_DB=dbp, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8', ATLAS_UPDATE_MODE='serve',
               ATLAS_BACKUP_SHARE=os.path.join(tmp, 'share'), B13_PW=P13.PW, TEMP=tmp, TMP=tmp)
    env.pop('ATLAS_ALLOW_FAULT_INJECT', None)
    env.pop('ATLAS_BACKUP_DIR', None)
    os.makedirs(env['ATLAS_BACKUP_SHARE'])
    mk = subprocess.run([sys.executable, '-c', P13.MK % {'fb': be, 'db': dbp, 'users': USERS_UPD}], capture_output=True, encoding='utf-8',
                        errors='replace', env=env)
    assert 'USERS_OK' in mk.stdout, (mk.stdout[-300:], mk.stderr[-800:])
    U = {'manager': USERS_UPD[0][0], 'viewer': USERS_UPD[1][0]}
    upd_local = os.path.join(MYBOX, 'b10_upd_src_%d' % os.getpid())
    os.makedirs(upd_local)
    upd_unc = os.path.join(UNC_BASE, os.path.basename(upd_local))
    out['更新來源 UNC 讀得到'] = os.path.isdir(upd_unc)
    json.dump({'unc': upd_unc}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
    sj = os.path.join(be, 'update_settings.json')
    c0 = json.load(open(sj, encoding='utf-8'))
    c0['countdown_s'] = 8                       # 第 18 批用 2 秒;本批要在倒數那幾秒看本機暫存與別人的畫面,拉到 8 秒
    c0['est_minutes'] = 1
    json.dump(c0, open(sj, 'w', encoding='utf-8'))
    stage = os.path.join(data, 'update_stage')   # update_common.stage_dir:樹最後一層不是 app、沒設 tmp_dir ⇒ 樹內 data\update_stage
    runlog = os.path.join(data, 'update_run.log')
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
            if P18.get(base + '/api/health', 3)[0] == 200:
                return True
            time.sleep(0.5)
        return False

    def make_pack(n, name, extra=None, corrupt_after=None, big_mb=0):
        for old in glob.glob(os.path.join(upd_local, '第*批_*')):
            shutil.rmtree(old, ignore_errors=True)
        d = os.path.join(upd_local, '第%d批_%s' % (n, name))
        pg_ = os.path.join(d, 'program', 'flask_backend')
        os.makedirs(pg_)
        open(os.path.join(pg_, '_b10_batch_%d.txt' % n), 'w').write('b10 %d %s' % (n, name))
        if big_mb:                               # upd2:不可壓縮的大檔,讓取包那一步夠長(要在 BUILD.json / 包內容.json 算之前放)
            with open(os.path.join(pg_, '_b10_big.bin'), 'wb') as f_:
                for _ in range(big_mb):
                    f_.write(os.urandom(1 << 20))
        for k, v in (extra or {}).items():
            open(os.path.join(pg_, k), 'w', encoding='utf-8').write(v)
        pairs = {rel: hashlib.sha256(open(p_, 'rb').read()).hexdigest() for rel, p_ in vi._files(tree)}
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
        open(os.path.join(d, '驗收範圍.md'), 'w', encoding='utf-8').write('# 沙盒\n\n## 範圍\n\nB10沙盒第%d批範圍句\n\n## Jim 怎麼驗\n\n沙盒\n' % n)
        if corrupt_after:                        # 138 (f):包內容.json 寫好之後,改壞來源的一個檔
            open(os.path.join(pg_, corrupt_after), 'a', encoding='utf-8').write('\n# b10 改壞\n')
        return d

    def pack_files(pack):
        r = {}
        for dp, dn, fn in os.walk(pack):
            for f in fn:
                p_ = os.path.join(dp, f)
                r[os.path.relpath(p_, pack).replace('\\', '/')] = fsha(p_)
        return r

    def stage_now():
        if not os.path.isdir(stage):
            return None
        return pack_files(stage)

    def tree_sha():
        return {rel: fsha(p_) for rel, p_ in vi._files(tree)}

    def tsha(dbx):
        c = sqlite3.connect('file:%s?mode=ro' % dbx.replace('\\', '/'), uri=True)
        try:
            ts_ = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            return {t: [c.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0],
                        hashlib.sha256(repr(c.execute('SELECT * FROM "%s" ORDER BY rowid' % t).fetchall()).encode('utf-8')).hexdigest()[:16]] for t in ts_}
        finally:
            c.close()

    def runlog_lines():
        try:
            return rd(runlog).splitlines()
        except OSError:
            return []

    def page(br, role):
        ctx = br.new_context(viewport={'width': 1600, 'height': 1000})
        pg = ctx.new_page()
        pg.goto(base + '/login')
        st = pg.evaluate("""async (a)=>{ const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:a[0],password:a[1]})}); return r.status; }""",
                         [U[role], P13.PW])
        assert st == 200, (role, st)
        pg.goto(base + '/ie-list', wait_until='domcontentloaded')
        pg.wait_for_timeout(4500)
        return ctx, pg

    def health():
        st, b = P18.get(base + '/api/health', 5)
        try:
            j = json.loads(b or b'{}')
        except Exception:
            j = {}
        return st, j.get('batch'), j.get('started_at')

    def press(pg, pv, src_pack, after=30):
        """manager 按【更新】→ 確認框【更新】;之後每秒記:#msg、manager 整頁有沒有「請先存檔」、viewer 那一頁頂端字、
        不帶登入另連一次 /ie-list 看到什麼、本機暫存在不在 / 檔數 / 與來源同不同。結果檔寫完再看 after 秒。"""
        loads = [0]
        pg.on('load', lambda *_: loads.__setitem__(0, loads[0] + 1))
        L0 = len(runlog_lines())
        t0 = time.time()
        pg.click('#btn-update')
        pg.wait_for_timeout(800)
        okb = pg.locator('.atlas-dlg button, [role=dialog] button').filter(has_text='更新')
        if okb.count():
            okb.last.click()
        else:
            pg.get_by_role('button', name='更新').last.click()
        src = pack_files(src_pack)
        hist, vhist, anon, stg, res, done = [], [], [], [], None, None
        save_seen = 0
        while time.time() - t0 < 600:
            time.sleep(1)
            el = round(time.time() - t0, 1)
            try:
                m = pg.evaluate("()=>{const e=document.getElementById('msg'); return [e?(e.innerText||''):null, location.pathname, (document.body.innerText.match(/請先存檔/g)||[]).length]}")
                save_seen = max(save_seen, m[2])
                if not hist or hist[-1][1:3] != m[:2]:
                    hist.append([el] + m)
            except Exception as e:
                if not hist or hist[-1][1] != '例外':
                    hist.append([el, '例外', type(e).__name__, 0])
            try:
                v = pv.evaluate("()=>{const t=document.body.innerText||''; return [location.pathname, t.replace(/\\s+/g,' ').slice(0,160), (t.match(/請先存檔/g)||[]).length, (t.match(/系統更新中/g)||[]).length]}") if BIG else \
                    pv.evaluate("()=>[location.pathname, (document.body.innerText||'').replace(/\\s+/g,' ').slice(0,160)]")
                if not vhist or vhist[-1][1:] != v:
                    vhist.append([el] + v)
            except Exception as e:
                if not vhist or vhist[-1][1] != '例外':
                    vhist.append([el, '例外', type(e).__name__])
            if int(el) % 3 == 0:
                st_, b_ = P18.get(base + '/ie-list', 3)
                raw_ = (b_ or b'').decode('utf-8', 'replace')
                if BIG:
                    raw_ = re.sub(r'(?is)<(style|script)\b.*?</\1>', ' ', raw_)
                txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', raw_))[:(300 if BIG else 120)] if st_ else raw_[:60]
                if not anon or anon[-1][1:] != [st_, txt]:
                    anon.append([el, st_, txt])
            s_ = stage_now()
            if s_ is None:
                rec = [el, '不在']
            else:
                same = {k: s_.get(k) == h for k, h in src.items()}
                rec = [el, '在', len(s_), '來源檔數 %d' % len(src), '與來源雜湊相同的檔 %d' % sum(same.values())]
            if not stg or stg[-1][1:] != rec[1:]:
                stg.append(rec)
            if done is None:
                try:
                    r_ = json.load(open(os.path.join(data, 'update_result.json'), encoding='utf-8'))
                    if not r_.get('running') and float(r_.get('ts', 0)) > t0 - 1:
                        res, done = r_, time.time()
                except Exception:
                    pass
            elif time.time() - done > after:
                break
        try:
            fin = pg.evaluate("()=>[location.pathname, (document.body.innerText||'')]")
        except Exception as e:
            fin = ['例外', type(e).__name__]
        try:
            st_after = pg.evaluate("async ()=>{const r=await fetch('/api/update/status'); return r.status;}")
        except Exception as e:
            st_after = type(e).__name__
        txt = fin[1] if len(fin) > 1 else ''
        msgs = '\n'.join(str(h[1] or '') for h in hist if h[1] != '例外')
        return {'秒': round(time.time() - t0, 1), '結果檔': {k: (res or {}).get(k) for k in ('ok', 'batch', 'from', 'code', 'reason', 'scope')},
                '#msg 歷程': hist[-30:], 'manager 整頁曾出現「請先存檔」(最多幾處)': save_seen,
                'viewer 那一頁歷程': vhist[-30:], '不帶登入連 /ie-list 歷程': anon[-30:], '本機暫存歷程': stg[-30:],
                '頁面 load 次數': loads[0], '收尾 manager 頁 路徑': fin[0], '收尾 manager 呼叫 /api/update/status': st_after,
                '收尾 manager 整頁含': {k: txt.count(k) for k in ('更新失敗,已恢復原版本', '已恢復原版本', '更新失敗', '已回滾', '已退回', '系統維持原版本',
                                                          '更新中', '回滾', '已更新到第', '空間不足', '雜湊不符', 'E-UPD-')},
                '#msg 歷程含': {k: msgs.count(k) for k in ('下載更新檔', '權限預檢', '倒數', '備份資料庫', '停止服務', '換程式', '啟動服務', '檢查服務',
                                                       '核對資料筆數', '回滾', '更新失敗,已恢復原版本', '已恢復原版本', '更新失敗', '空間不足', '雜湊不符', 'E-UPD-')},
                '本輪 update_run.log 新增行': runlog_lines()[L0:][-40:]}

    try:
        out['起站'] = start()
        h0 = health()
        out['起站時 health'] = h0
        n1 = (h0[1] or 0) + 1
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            br = p.chromium.launch(headless=True)
            if not BIG:
                # ── 趟 0:144 (e) 取包前那一半 —— 來源路徑不存在時,滑過更新鈕看到什麼(第 20 批 ui 段同一個量法)──
                json.dump({'unc': os.path.join(UNC_BASE, 'b10_沒有這個夾')}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
                ctx, pg = page(br, 'manager')
                pg.wait_for_timeout(2500)
                t0_ = {'鈕': pg.evaluate("()=>{const b=document.getElementById('btn-update'); return b?{disabled:b.disabled, 字:(b.textContent||'').trim()}:null;}")}
                if pg.locator('#updwrap').count():
                    pg.hover('#updwrap')
                    pg.wait_for_timeout(600)
                    t0_['滑過提示'] = pg.evaluate("()=>{const e=document.getElementById('updtip'); return e?(e.innerText||e.textContent):null;}")
                out['趟 0 來源路徑不存在'] = t0_
                ctx.close()
                json.dump({'unc': upd_unc}, open(os.path.join(be, 'update_source.json'), 'w', encoding='utf-8'))
            # ── 趟 1:好包 ──
            pk = make_pack(n1, '好包', big_mb=400 if BIG else 0)
            ctx, pg = page(br, 'manager')
            vctx, pv = page(br, 'viewer')
            tb0, ts0 = tsha(dbp), tree_sha()
            w = press(pg, pv, pk)
            w['health 前 → 後'] = [h0, health()]
            tb1, ts1 = tsha(dbp), tree_sha()
            w['庫 列數不同的表'] = sorted(t for t in tb0 if tb0[t][0] != tb1.get(t, [None])[0])
            w['程式樹 新出現的檔'] = sorted(set(ts1) - set(ts0))[:20]
            w['收尾 本機暫存在不在'] = os.path.isdir(stage)
            out['趟 1 好包'] = w
            ctx.close()
            vctx.close()
            if not BIG:
                # ── 趟 2:壞包(app.py 一開頭就 raise)──
                n2 = n1 + 1
                bad_app = 'raise SystemExit("B10 故意弄壞的包")\n'
                pk = make_pack(n2, '壞包', extra={'app.py': bad_app})
                ctx, pg = page(br, 'manager')
                vctx, pv = page(br, 'viewer')
                hb, tb1, ts1 = health(), tsha(dbp), tree_sha()
                w = press(pg, pv, pk, after=45)
                for _ in range(60):
                    if P18.get(base + '/login', 5)[0] == 200:
                        break
                    time.sleep(1)
                tb2, ts2 = tsha(dbp), tree_sha()
                w['health 前 → 後'] = [hb, health()]
                w['庫 列數不同的表(略過 activity_log / system_log / sessions / login_attempts)'] = sorted(
                    t for t in tb1 if t not in ('activity_log', 'system_log', 'sessions', 'login_attempts') and tb1[t][0] != tb2.get(t, [None])[0])
                w['程式 sha 與按之前不同的檔'] = sorted(k for k in set(ts1) | set(ts2) if ts1.get(k) != ts2.get(k))[:20]
                w['收尾 本機暫存在不在'] = os.path.isdir(stage)
                w['收尾 本機暫存檔數'] = len(stage_now() or {})
                w['update_run.log 寫了暫存保留位置'] = [l for l in w['本輪 update_run.log 新增行'] if '暫存保留在' in l]
                out['趟 2 壞包'] = w
                ctx.close()
                vctx.close()
                # ── 趟 3:改壞來源的一個檔(包內容.json 記的雜湊對不上)──
                n3 = n2 + 1
                pk = make_pack(n3, '改壞', corrupt_after='_b10_batch_%d.txt' % n3)
                ctx, pg = page(br, 'manager')
                vctx, pv = page(br, 'viewer')
                hb, ts1 = health(), tree_sha()
                w = press(pg, pv, pk, after=15)
                ts2 = tree_sha()
                w['health 前 → 後'] = [hb, health()]
                w['程式 sha 與按之前不同的檔'] = sorted(k for k in set(ts1) | set(ts2) if ts1.get(k) != ts2.get(k))[:20]
                w['站上有這一包的標記檔'] = os.path.exists(os.path.join(be, '_b10_batch_%d.txt' % n3))
                out['趟 3 改壞來源一個檔'] = w
                ctx.close()
                vctx.close()
                # ── 趟 4:空間不足(保留空間設成比磁碟可用還大)──
                n4 = n3 + 1
                pk = make_pack(n4, '空間')
                free = shutil.disk_usage(os.path.splitdrive(stage)[0] + os.sep).free // (1 << 20)
                c1 = json.load(open(sj, encoding='utf-8'))
                c1['tmp_reserve_mb'] = int(free) + 5000
                json.dump(c1, open(sj, 'w', encoding='utf-8'))
                ctx, pg = page(br, 'manager')
                vctx, pv = page(br, 'viewer')
                hb, ts1 = health(), tree_sha()
                w = press(pg, pv, pk, after=15)
                ts2 = tree_sha()
                w['設定 tmp_reserve_mb'] = c1['tmp_reserve_mb']
                w['按之前 磁碟可用 MB'] = int(free)
                w['health 前 → 後'] = [hb, health()]
                w['程式 sha 與按之前不同的檔'] = sorted(k for k in set(ts1) | set(ts2) if ts1.get(k) != ts2.get(k))[:20]
                w['收尾 本機暫存在不在'] = os.path.isdir(stage)
                out['趟 4 空間不足'] = w
                ctx.close()
                vctx.close()
                c1.pop('tmp_reserve_mb', None)
                json.dump(c1, open(sj, 'w', encoding='utf-8'))
                # ── 趟 5:149 (c) 會卡住的包(app.py 一 import 就睡著,服務永遠起不來)⇒ 逾時中止、回滾、服務回到可用、畫面有錯誤編號 ──
                #    起站 / 檢查兩步的上限照條 7「寫在設定檔」改小成 20 秒(預設 120),其餘不動
                n5 = n4 + 1
                pk = make_pack(n5, '卡住', extra={'app.py': 'import time\ntime.sleep(10 ** 6)\n'})
                c2 = json.load(open(sj, encoding='utf-8'))
                c2['steps_s'] = dict(c2['steps_s'], start=20, health=20)
                json.dump(c2, open(sj, 'w', encoding='utf-8'))
                ctx, pg = page(br, 'manager')
                vctx, pv = page(br, 'viewer')
                hb, tb1, ts1 = health(), tsha(dbp), tree_sha()
                w = press(pg, pv, pk, after=45)
                for _ in range(60):
                    if P18.get(base + '/login', 5)[0] == 200:
                        break
                    time.sleep(1)
                tb2, ts2 = tsha(dbp), tree_sha()
                w['設定 steps_s start / health'] = [c2['steps_s']['start'], c2['steps_s']['health']]
                w['health 前 → 後'] = [hb, health()]
                w['庫 列數不同的表(略過 activity_log / system_log / sessions / login_attempts)'] = sorted(
                    t for t in tb1 if t not in ('activity_log', 'system_log', 'sessions', 'login_attempts') and tb1[t][0] != tb2.get(t, [None])[0])
                w['程式 sha 與按之前不同的檔'] = sorted(k for k in set(ts1) | set(ts2) if ts1.get(k) != ts2.get(k))[:20]
                out['趟 5 會卡住的包'] = w
                ctx.close()
                vctx.close()
            br.close()
    finally:
        pid = P18.listen_pid(port)
        if pid:
            P18.kill_tree(pid)
        for p_ in started:
            P18.kill_tree(p_)
        logf.close()
        shutil.rmtree(upd_local, ignore_errors=True)
        out['5140 收尾'] = fp5140()
        out['整段跑完'] = '5140 收尾' in out and ('趟 1 好包' in out if BIG else '趟 5 會卡住的包' in out)
        save('b10_upd2.json' if BIG else 'b10_upd.json', out)          # 中途例外也落檔(落了哪幾趟就是哪幾趟),判定工具只認「整段跑完」= True
    return 0


if __name__ == '__main__':
    sys.exit({'pure': seg_pure, 'src': seg_src, 'upd': seg_upd, 'upd2': seg_upd2}[sys.argv[1]]())
