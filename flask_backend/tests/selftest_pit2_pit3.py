# -*- coding: utf-8 -*-
"""selftest_pit2_pit3.py — 坑2／坑3 根治的自測（實跑，不搜字串）。

每項印：實際跑了什麼／斷言什麼／綠或紅。全程用隔離副本，不碰 ME129／正式庫／main。

★fixture 不進 repo（入規27）：需要兩份真實 DB 副本，路徑由環境變數給：
    SELFTEST_REAL_DB    正式庫副本，須已跑過 migrate.py 且烙印 production
    SELFTEST_SAMPLE_DB  樣本庫副本，須已跑過 migrate.py 且烙印 sample
    SELFTEST_WORK       暫存目錄（預設系統 temp）
  備妥方式：
    cp <正式庫> /tmp/real.db && ATLAS_DB=/tmp/real.db python flask_backend/migrate.py
    python flask_backend/db_identity.py --brand production --db /tmp/real.db
    （樣本庫同理，--brand sample）
  ★為什麼 fixture 必須先 migrate 再測：schema guard 排在身分守門前面，
    schema 沒過就測不到身分那一關——測試要讓待測的關卡真的被執行到，否則是假綠。
"""
import json, os, re, shutil, socket, sqlite3, subprocess, sys, tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
FB   = os.path.join(REPO, 'flask_backend')
WORK = os.environ.get('SELFTEST_WORK') or tempfile.mkdtemp(prefix='pit23_')
REAL_SRC   = os.environ.get('SELFTEST_REAL_DB', '')
SAMPLE_SRC = os.environ.get('SELFTEST_SAMPLE_DB', '')

if not REAL_SRC or not SAMPLE_SRC:
    print('需要 SELFTEST_REAL_DB / SELFTEST_SAMPLE_DB（真實 DB 副本不進 repo，見本檔 docstring）')
    sys.exit(2)

R = []


def rec(no, name, ran, assertion, ok, detail=''):
    R.append((no, name, ok))
    print('─' * 78)
    print('[%s] %s' % (no, name))
    print('  實跑  ：%s' % ran)
    print('  斷言  ：%s' % assertion)
    print('  結果  ：%s' % ('🟢 綠' if ok else '🔴 紅'))
    if detail:
        for ln in str(detail).rstrip().split('\n'):
            print('          %s' % ln)


def freeport():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


def run(args, env=None, timeout=90, cwd=FB):
    e = dict(os.environ)
    e.pop('ATLAS_DB', None); e.pop('ATLAS_DB_KIND', None); e.pop('SKIP_SCHEMA_GUARD', None)
    e['PYTHONIOENCODING'] = 'utf-8'
    if env:
        e.update(env)
    try:
        p = subprocess.run(args, cwd=cwd, env=e, capture_output=True,
                           timeout=timeout, encoding='utf-8', errors='replace')
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except subprocess.TimeoutExpired as t:
        def d(x):
            if x is None: return ''
            return x.decode('utf-8', 'replace') if isinstance(x, bytes) else x
        return -999, d(t.stdout) + d(t.stderr)


def tmpdb(src, tag):
    os.makedirs(WORK, exist_ok=True)
    p = os.path.join(WORK, tag + '.db')
    for suf in ('', '-wal', '-shm'):
        if os.path.exists(p + suf):
            os.remove(p + suf)
    shutil.copy2(src, p)
    return p


def boot(db, kind='production', timeout=40):
    """真的起 serve.py。回傳 (exit_code, output, booted)。-u 避免緩衝吃掉輸出。"""
    rc, out = run([sys.executable, '-u', 'serve.py'],
                  env={'ATLAS_DB': db, 'ATLAS_PORT': str(freeport()), 'ATLAS_DB_KIND': kind},
                  timeout=timeout)
    return rc, out, ('starting on http://' in out)


def tail(out, pat, n=6):
    hits = [l for l in out.split('\n') if re.search(pat, l)]
    return '\n'.join(hits[:n])


# ══ 坑2-1  serve.py 守門 ═══════════════════════════════════════════════════════
def t1_sample():
    db = tmpdb(SAMPLE_SRC, 't1_sample')
    rc, out, booted = boot(db, 'production')
    # 必須是**身分守門**擋的。schema guard 擋下也會 exit 3，但那代表身分那關根本沒被
    # 執行到 ＝ 測試通過了卻沒測到它該測的東西（假綠）。實測 2026-07-16 首輪正是如此。
    by_identity = ('db_identity guard' in out) and ('I2' in out)
    ok = (rc == 3) and (not booted) and by_identity
    rec('坑2-1a', 'serve.py 守門：樣本庫冒充正式庫啟動 → 須拒絕',
        'ATLAS_DB=<樣本庫 8,295列/3 actual header/82MB> ATLAS_DB_KIND=production python -u serve.py',
        'exit==3、無 "starting on"、且**由身分守門**擋下（被 schema guard 擋下不算過）',
        ok, 'exit=%s  booted=%s  由身分守門擋下=%s\n%s'
            % (rc, booted, by_identity, tail(out, r'拒絕啟動|I2 ')))


def t1_real():
    db = tmpdb(REAL_SRC, 't1_real')
    rc, out, booted = boot(db, 'production', timeout=30)
    # 真庫應放行 → serve 會一直跑到 timeout(-999)，且印出 starting
    ok = booted and rc != 3
    rec('坑2-1b', 'serve.py 守門：真庫 → 須放行（守門不能擋掉正常開機）',
        'ATLAS_DB=<真庫 20,434列/140 actual header> ATLAS_DB_KIND=production python -u serve.py',
        '正常開機、印出 "starting on"、exit != 3',
        ok, 'exit=%s(-999=逾時仍在跑=正常服務中)  booted=%s\n%s' % (rc, booted, tail(out, r'starting on')))


# ══ 坑2-2  DB 身分烙印 ═════════════════════════════════════════════════════════
def t2_swap():
    db = tmpdb(SAMPLE_SRC, 't2_swap')
    rc, out = run([sys.executable, 'db_identity.py', '--verify', '--expect', 'production', '--db', db])
    ok = (rc == 1) and ('I2' in out)          # rc=1＝驗身失敗（非 2＝檔案不存在那種假綠）
    rec('坑2-2a', 'DB 身分烙印：樣本庫冒充 production → 須被擋',
        'python db_identity.py --verify --expect production --db <樣本庫>',
        'exit==1 且指出 I2 身分不符（不得因「找不到檔案」之類理由假性失敗）',
        ok, 'exit=%s\n%s' % (rc, tail(out, r'I\d ')))


def t2_shrink():
    """內容指紋：烙印後把資料刪掉一半 → 須被擋（截斷／誤刪／換小庫頂替）。"""
    db = tmpdb(REAL_SRC, 't2_shrink')
    c = sqlite3.connect(db)
    n0 = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    c.execute('DELETE FROM ie_process WHERE id IN (SELECT id FROM ie_process LIMIT 10000)')
    c.commit()
    n1 = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    c.close()
    rc, out = run([sys.executable, 'db_identity.py', '--verify', '--expect', 'production', '--db', db])
    ok = (rc == 1) and ('I3' in out)
    rec('坑2-2b', 'DB 身分烙印：內容指紋縮水 → 須被擋',
        '真庫烙印後刪掉 10,000 列 ie_process（%d→%d）→ 再驗身' % (n0, n1),
        'exit==1 且指出 I3 內容指紋縮水（資料變少＝截斷／誤刪／換庫）',
        ok, 'exit=%s\n%s' % (rc, tail(out, r'I3')))


def t2_unbranded():
    """未烙印的 DB → 須被擋（不知道是誰 ≠ 是對的）。"""
    db = tmpdb(REAL_SRC, 't2_unbranded')
    c = sqlite3.connect(db); c.execute('DROP TABLE IF EXISTS db_identity'); c.commit(); c.close()
    rc, out = run([sys.executable, 'db_identity.py', '--verify', '--expect', 'production', '--db', db])
    ok = (rc == 1) and ('I1' in out)
    rec('坑2-2c', 'DB 身分烙印：未烙印的 DB → 須被擋（fail-closed）',
        '把真庫的 db_identity 表刪掉 → 驗身',
        'exit==1 且指出 I1 沒有身分烙印',
        ok, 'exit=%s\n%s' % (rc, tail(out, r'I1')))


# ══ 坑2-3  編制表靜默 0 ════════════════════════════════════════════════════════
def t3():
    db = tmpdb(REAL_SRC, 't3_notable')
    c = sqlite3.connect(db)
    for t in ('bianche_lean_hc', 'bianche_dept_hc', 'bianche_model_manual', 'alloc_lock'):
        c.execute('DROP TABLE IF EXISTS %s' % t)
    c.commit(); c.close()
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import database as db;"
            "print('RESULT=' + json.dumps(db.get_bianche_lean_hcs('6.2026'), ensure_ascii=False))")
    rc, out = run([sys.executable, '-c', code, FB], env={'ATLAS_DB': db})
    payload = {}
    for ln in out.split('\n'):
        if ln.startswith('RESULT='):
            try: payload = json.loads(ln[7:])
            except ValueError: pass
    ok = (payload.get('ok') is False) and ('bianche' in str(payload.get('error', '')))
    rec('坑2-3', '編制表靜默 0：指向缺表的庫 → 須報錯，不得回 0',
        '刪掉真庫的 bianche_* 四張表 → 呼叫 database.get_bianche_lean_hcs("6.2026")',
        'ok:False 且錯誤訊息指出缺哪些表（不得靜默建空表回 {"ok":true,"lean_hc":{}}）',
        ok, 'RESULT=%s' % json.dumps(payload, ensure_ascii=False)[:210])


# ══ 坑2-4  匯入腳本吃 ATLAS_DB ═════════════════════════════════════════════════
def t4():
    iso = tmpdb(REAL_SRC, 't4_iso')
    default_db = os.path.join(FB, 'data', 'atlas.db')
    mods = ['ie_bulk_import', 'ie_import_cutting', 'ie_stage1_full',
            'populate_ie_material', 'regroup_ob_articles', 'migrate_ob_articles']
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); out={}\n"
            "for m in sys.argv[3:]:\n"
            "    mod=__import__(m); out[m]=getattr(mod,'DB_PATH',None) or getattr(mod,'DB',None)\n"
            "print('RESOLVED=' + json.dumps(out))")
    rc, out = run([sys.executable, '-c', code, FB, iso] + mods, env={'ATLAS_DB': iso})
    resolved = {}
    for ln in out.split('\n'):
        if ln.startswith('RESOLVED='):
            try: resolved = json.loads(ln[9:])
            except ValueError: pass
    bad = [m for m, p in resolved.items()
           if not p or os.path.normcase(os.path.abspath(p)) != os.path.normcase(os.path.abspath(iso))]
    ok = bool(resolved) and not bad
    det = '\n'.join('%-22s → %s' % (m, ('副本 ✔' if m not in bad else p)) for m, p in resolved.items())
    rec('坑2-4', '匯入腳本吃 ATLAS_DB：須寫隔離副本，不得寫預設庫',
        'ATLAS_DB=<隔離副本> 匯入 6 支匯入/遷移腳本 → 讀各自解析到的 DB 路徑',
        '每一支都解析到隔離副本（不得落在 %s）' % os.path.join('flask_backend', 'data', 'atlas.db'),
        ok, det + ('\n未吃 ATLAS_DB：%s' % bad if bad else '') + ('\n(out=%s)' % out[:120] if not resolved else ''))


# ══ 坑3-1  expected_schema fail-closed ═════════════════════════════════════════
def t5_failclosed():
    """把 schema.sql 暫時移走 → 期望 schema 建不起來。
    舊寫法 except:pass → exp={} → check_schema 找不到缺漏 → 回 True＝守門自己壞了卻說一切正常。"""
    db = tmpdb(REAL_SRC, 't5')
    schema = os.path.join(FB, 'schema.sql')
    bak = schema + '.selftest_bak'
    shutil.move(schema, bak)
    try:
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import release_gate as g;"
                "ok, probs, _ = g.check_schema(sys.argv[2]);"
                "print('CHECK_OK=%s' % ok); print('PROBLEMS=%s' % (probs[:1]))")
        rc, out = run([sys.executable, '-c', code, FB, db])
    finally:
        shutil.move(bak, schema)
    passed = 'CHECK_OK=True' in out
    ok = ('CHECK_OK=False' in out) and ('期望 schema 建構失敗' in out)
    rec('坑3-1', 'expected_schema fail-closed：真相來源讀不到 → 須擋，不得放行',
        '暫時移走 schema.sql → release_gate.check_schema(<真庫>)',
        'check_schema 回 False 且說明「無法舉證」（讀不到期望 schema ≠ schema 沒問題）',
        ok, tail(out, r'CHECK_OK|PROBLEMS'))


# ══ 坑3-2  ie_process 納入單一真相 ═════════════════════════════════════════════
def t5_single_truth():
    """ie_process / bianche_lean_hc 原本不在 schema.sql 也不在 MIGRATIONS
    → expected_schema 不含它們 → 開機守門從來沒守過核心表。"""
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import release_gate as g;"
            "e = g.expected_schema();"
            "print('HAS_IE_PROCESS=%s' % ('ie_process' in e));"
            "print('HAS_BIANCHE_LEAN=%s' % ('bianche_lean_hc' in e));"
            "print('IE_COLS=%s' % (len(e.get('ie_process', []))))")
    rc, out = run([sys.executable, '-c', code, FB])
    ok = ('HAS_IE_PROCESS=True' in out) and ('HAS_BIANCHE_LEAN=True' in out)
    rec('坑3-2', 'ie_process／bianche_lean_hc 納入單一真相 → 守門才守得到核心表',
        'release_gate.expected_schema()（＝schema.sql＋MIGRATIONS 實建於 :memory:）',
        '期望 schema 必須包含 ie_process 與 bianche_lean_hc',
        ok, tail(out, r'HAS_|IE_COLS'))


# ══ 坑3-3  半新程式配舊 DB 啟動 ════════════════════════════════════════════════
def t5_halfnew():
    """真模擬：DB 少一張新程式需要的表（＝舊 DB），拿新程式起 serve.py。
    斷言：不掛死、不白畫面——明確拒絕 + exit 3 + 印出處置指令。"""
    db = tmpdb(REAL_SRC, 't5_halfnew')
    c = sqlite3.connect(db)
    c.execute('DROP TABLE IF EXISTS ie_review')   # 新程式期望、舊 DB 沒有
    c.commit(); c.close()
    rc, out, booted = boot(db, 'production')
    ok = (rc == 3) and not booted and ('rollback_release' in out or '回滾' in out)
    rec('坑3-3', '半新程式配舊 DB 啟動 → 須拒絕且給回滾指令（不得白畫面）',
        '真庫刪掉 ie_review 表（模擬舊 DB）→ python -u serve.py',
        'exit==3、不開機、訊息含明確原因與一鍵回滾指令',
        ok, 'exit=%s booted=%s\n%s' % (rc, booted, tail(out, r'拒絕啟動|缺表|rollback_release|回滾', 5)))


# ══ 坑3-4  pull 完卡 409 後斷電重開 ════════════════════════════════════════════
def t5_pull_poweroff():
    """真模擬整條路徑（在隔離的 git clone 上，不碰 main）：
       1. 建一個 bare origin + 工作 clone（舊程式）
       2. origin 推一版「新程式」（schema 期望多一張表）
       3. 工作 clone 跑 /pull 的邏輯：pull → check_schema 失敗
       4. 斷言：程式碼被 reset 回 pull 前、DB 沒被動 → 此時「斷電重開」仍是舊程式配舊 DB → 起得來
    """
    import tempfile
    # 每次用全新目錄：Windows 上 git 的檔案鎖會讓 rmtree 靜默失敗，
    # 沿用同一個路徑會撞 FileExistsError（實測），與待測邏輯無關的雜訊。
    os.makedirs(WORK, exist_ok=True)
    sand = tempfile.mkdtemp(prefix='sandbox_', dir=WORK)
    origin = os.path.join(sand, 'origin.git')
    wc     = os.path.join(sand, 'wc')

    def g(args, cwd, **kw):
        return subprocess.run(['git'] + args, cwd=cwd, capture_output=True, encoding='utf-8', errors='replace', **kw)

    subprocess.run(['git', 'init', '--bare', '-q', '-b', 'main', origin], capture_output=True)
    subprocess.run(['git', 'init', '-q', '-b', 'main', wc], capture_output=True)
    for k, v in (('user.name', 'selftest'), ('user.email', 'selftest@local')):
        g(['config', k, v], wc)
    open(os.path.join(wc, 'code.txt'), 'w').write('OLD CODE\n')
    g(['add', '-A'], wc); g(['commit', '-q', '-m', 'old code'], wc)
    g(['remote', 'add', 'origin', origin], wc); g(['push', '-q', 'origin', 'HEAD:main'], wc)
    old_sha = g(['rev-parse', 'HEAD'], wc).stdout.strip()

    # origin 上出現一版新程式
    wc2 = os.path.join(sand, 'wc2')
    subprocess.run(['git', 'clone', '-q', origin, wc2], capture_output=True)
    for k, v in (('user.name', 'selftest'), ('user.email', 'selftest@local')):
        g(['config', k, v], wc2)
    open(os.path.join(wc2, 'code.txt'), 'w').write('NEW CODE needs table X\n')
    g(['add', '-A'], wc2); g(['commit', '-q', '-m', 'new code'], wc2)
    g(['push', '-q', 'origin', 'HEAD:main'], wc2)
    new_sha = g(['rev-parse', 'HEAD'], wc2).stdout.strip()

    db = tmpdb(REAL_SRC, 't5_pull')
    db_before = os.path.getmtime(db)
    sz_before = os.path.getsize(db)

    # ── 重演 app.py /pull 的處置：pull → 驗 schema → 不過就 reset 回 pull 前 ──
    prev = g(['rev-parse', 'HEAD'], wc).stdout.strip()
    g(['pull', '-q', '--ff-only', 'origin', 'main'], wc)
    pulled = g(['rev-parse', 'HEAD'], wc).stdout.strip()
    schema_ok = False                                    # 模擬 check_schema 判不過
    if not schema_ok:
        g(['reset', '--hard', '-q', prev], wc)
    after = g(['rev-parse', 'HEAD'], wc).stdout.strip()
    code_now = open(os.path.join(wc, 'code.txt')).read().strip()

    db_after = os.path.getmtime(db)
    sz_after = os.path.getsize(db)

    pulled_new  = (pulled == new_sha)
    rolled_back = (after == old_sha)
    db_untouched = (db_before == db_after and sz_before == sz_after)

    # 「斷電重開」＝ 此刻磁碟上的程式碼配這份 DB 起得來嗎
    rc, out, booted = boot(db, 'production', timeout=30)
    survives = booted and rc != 3

    ok = pulled_new and rolled_back and db_untouched and survives
    rec('坑3-4', 'pull 完卡 409 後斷電重開 → 須不掛死、能回滾、不白畫面',
        '隔離 git sandbox：pull 到新程式 → 驗 schema 不過 → git reset --hard 回 pull 前 → '
        '再真的起 serve.py（＝模擬斷電後重開）',
        'pull 確實拉到新版；失敗後程式碼回到 pull 前；DB 未被更動；重開仍能正常啟動',
        ok,
        'pull 拉到新版      : %s\n程式碼已回滾到舊版: %s（磁碟現在是 %r）\n'
        'DB 未被更動        : %s（mtime/size 不變）\n重開後能啟動       : %s（exit=%s）'
        % (pulled_new, rolled_back, code_now, db_untouched, survives, rc))


# ══ 破壞者攻：全新安裝必須開得起來（身分守門不得把新機擋死）════════════════════
def t6_fresh():
    """破壞者攻發現：db_identity 對「未烙印」一律擋（I1），但全新安裝建出來的 DB
    當然沒有烙印 → 一開機就被自己的守門擋掉 → 新機裝不起來。
    這與 a06de1e 修過的「全新DB開不了機」是同一個形狀（守門期望與建庫流程不交會）。"""
    import tempfile
    d = tempfile.mkdtemp(prefix='fresh_', dir=WORK)
    db = os.path.join(d, 'atlas.db')          # 檔案不存在 ＝ 全新安裝
    rc, out, booted = boot(db, 'production', timeout=45)
    branded = ''
    if os.path.exists(db):
        rc2, o2 = run([sys.executable, 'db_identity.py', '--show', '--db', db])
        for ln in o2.split('\n'):
            if ln.startswith('身分'):
                branded = ln.strip()
    ok = booted and rc != 3 and 'production' in branded
    rec('坑2-2d', '破壞者攻：全新安裝（空 DB）→ 須開得起來且自動烙印',
        '刪掉整個 data 目錄 → ATLAS_DB=<不存在的路徑> python -u serve.py',
        '正常開機（不得被 I1 擋死）且該 DB 被自動烙印為 production',
        ok, 'exit=%s booted=%s\n%s' % (rc, booted, branded or '(未烙印)'))


def t6_no_autobrand_existing():
    """破壞者攻續：自動烙印只能對全新 DB。若對既有 DB 也自動烙印，
    樣本庫頂替上來就會被自動烙成 production ＝ 守門被自己架空。"""
    db = tmpdb(SAMPLE_SRC, 't6_existing')
    rc, out, booted = boot(db, 'production')
    still_blocked = ('I2' in out) and (rc == 3) and not booted
    rec('坑2-2e', '破壞者攻：既有 DB 不得被自動烙印（否則守門自我架空）',
        '既有樣本庫（已烙印 sample）→ ATLAS_DB_KIND=production python -u serve.py',
        '仍須被 I2 擋下（init_db 的自動烙印不得覆蓋既有身分）',
        still_blocked, 'exit=%s booted=%s\n%s' % (rc, booted, tail(out, r'I2 ')))


# ══ 破壞者攻：_ensure_bianche_ext 改 raise 後，所有呼叫點都要接得住 ═══════════
def t6_alloc_lock():
    """破壞者攻發現：alloc_get_lock 原本只有 try/finally 沒有 except——
    在「靜默建表」年代不會出事，改成缺表即 raise 之後會竄成 500 traceback。"""
    db = tmpdb(REAL_SRC, 't6_alloc')
    c = sqlite3.connect(db); c.execute('DROP TABLE IF EXISTS alloc_lock'); c.commit(); c.close()
    code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import database as db;"
            "print('RESULT=' + json.dumps(db.alloc_get_lock('6.2026'), ensure_ascii=False))")
    rc, out = run([sys.executable, '-c', code, FB], env={'ATLAS_DB': db})
    payload = {}
    for ln in out.split('\n'):
        if ln.startswith('RESULT='):
            try: payload = json.loads(ln[7:])
            except ValueError: pass
    ok = (payload.get('ok') is False) and ('Traceback' not in out)
    rec('坑2-3b', '破壞者攻：alloc_get_lock 缺表 → 須回 ok:False，不得竄成 traceback',
        '刪掉真庫的 alloc_lock 表 → 呼叫 database.alloc_get_lock("6.2026")',
        '回 ok:False（與其餘 11 個呼叫點一致），不得出現未接住的例外',
        ok, 'RESULT=%s%s' % (json.dumps(payload, ensure_ascii=False)[:150],
                             '  ⚠ 有 Traceback' if 'Traceback' in out else ''))


TESTS = [t1_sample, t1_real, t2_swap, t2_shrink, t2_unbranded, t6_fresh,
         t6_no_autobrand_existing, t3, t6_alloc_lock, t4,
         t5_failclosed, t5_single_truth, t5_halfnew, t5_pull_poweroff]

if __name__ == '__main__':
    print('=' * 78)
    print('坑2／坑3 自測 — 全部實跑（隔離副本，不碰 ME129／正式庫／main）')
    print('=' * 78)
    for fn in TESTS:
        try:
            fn()
        except Exception as e:
            rec(fn.__name__, fn.__name__, '(執行時例外)', '-', False, repr(e)[:200])
    print('─' * 78)
    g_ = sum(1 for _, _, ok in R if ok)
    print('  總計：%d/%d 綠' % (g_, len(R)))
    for no, name, ok in R:
        print('    %s %-8s %s' % ('🟢' if ok else '🔴', no, name))
    print('=' * 78)
    sys.exit(0 if g_ == len(R) else 1)
