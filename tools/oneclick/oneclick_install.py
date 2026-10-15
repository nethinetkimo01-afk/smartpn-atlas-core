# -*- coding: utf-8 -*-
"""oneclick_install.py -- 129 一鍵安裝(中樞裁示 2026-10-14:現場動作數固定為 1 = 雙擊 一鍵安裝.bat)。

放在【129上線_複製這個_*】資料夾裡,與 安裝包_*(內含 _pack_main.py / _deploy_129.py)、庫快照、內容指標.json、db_fingerprint.py、雜湊清單.txt 同層。
不問任何問題、不需要任何輸入。依序六步,任何一步失敗就自動還原並停:

  0 核可狀態(工單 20261015 第十項;Jim 2026-10-15 15:06「正式系統跟我的測試系統,務必分開,你今天把未核准的版本更新到 129,
    就是錯誤的行為」):安裝包的 approval.json 狀態 ≠ 已核准 → 停手,什麼都不動,印「這一版尚未經 Jim 驗收,不得裝到正式機。請先完成驗收。」
    唯一例外:同資料夾有 Jim 明示的 首裝例外.txt(寫明這個包的 MANIFEST sha256、Jim 的一句話、日期)。
  1 核 雜湊清單.txt 的每一個雜湊(不符 → 停,印出哪一個;此時什麼都沒動)
  2 進場前現況記錄(電腦名稱、5000 是否在聽與 PID、DB 指紋、程式碼逐檔快照;不用 git)→ 存檔
  3 安裝:跑安裝包原本的主鏈 _pack_main.py(它自己做備份、停服務、換碼、migrate、冒煙、完整性、失敗自動還原)
  4 換庫:停服務 → 備份現有庫 → 換上庫快照 → 驗七項內容指標 → 再跑一次主鏈(起服務、migrate)→ 再驗七項
  5 排程:印出主鏈註冊的每日備份/每晚更新排程的真 /query 結果
  5b 清除舊安裝(工單 20261015 第九項;Jim 2026-10-15 13:21「新包安裝時,把所有舊的全部刪除,不要再留錯誤的東西」):
     只在第 3、4 步全綠(主鏈兩次 exit 0、七項逐項相同)且健康頁當場 200 才做;包內 _cleanup_old.py:
     整包壓縮存三地 + 四項驗證 → 印將要刪除的清單 → 刪 → 複查(刪的不在、白名單仍在且雜湊不變)→ 不符就從那一包還原並報「清除失敗:哪一項」
  6 印大字結果

★失敗還原:第 3 步失敗 = 主鏈自己還原;第 4 步失敗 = 本程式用主鏈同一個 restore(程式碼回錨點、DB 三指紋 == 進場前、服務存活狀態 == 進場前)
  還原回【按下去之前】;只有「還原斷言全綠」才印「已還原到按下去之前」,否則照實印「還原未確認」。
★安裝目標不寫死:第 2 步用包內 _site_detect 偵測現場正在服務的那一套(多套 / 不一致 → 停手,請中樞裁定)
  → 重開機後服務會不會自己起來,本機從未證明過(129部署基準 四-A 風險 A);成功畫面不得把它說成已驗。

演練 seam(僅 ATLAS_DRILL=1 才生效):ONECLICK_SIM_FAIL = chain(第 3 步主鏈失敗)| swap(第 4 步驗七項失敗);ONECLICK_NO_PAUSE=1 不等按鍵。
"""
import glob
import hashlib
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DRILL = os.environ.get('ATLAS_DRILL') == '1'
SIM_FAIL = os.environ.get('ONECLICK_SIM_FAIL') if DRILL else None
TS = time.strftime('%Y%m%d_%H%M%S')
LOGF = None
IND_NAME = '內容指標.json'
CHAIN_ARGS = []                     # 第 2 步偵測到的安裝目標(--root ...),傳給主鏈
HASHLIST = '雜湊清單.txt'
APPROVAL_NAME = 'approval.json'      # 第十項 10-1:安裝包裡的核可記錄
EXCEPTION_NAME = '首裝例外.txt'       # 第十項 10-2:唯一例外(Jim 明示)
NOT_APPROVED_MSG = '這一版尚未經 Jim 驗收,不得裝到正式機。請先完成驗收。'
SEVEN = ('ie_process', 'ob_header', 'model', 'model_post_op', 'model_ie_post_value', 'model_key_blank', 'mp_total')


def say(m=''):
    try:
        print(m)
    except Exception:
        print(str(m).encode('utf-8', 'replace').decode('utf-8', 'replace'))
    sys.stdout.flush()
    if LOGF:
        try:
            LOGF.write(str(m) + '\n')
            LOGF.flush()
        except Exception:
            pass


class Stop(Exception):
    def __init__(self, n, reason, restored=None, detail=''):
        Exception.__init__(self, reason)
        self.n, self.reason, self.restored, self.detail = n, reason, restored, detail


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def head(n, title):
    say('')
    say('=' * 70)
    say('[第 %s/6 步] %s' % (n, title))
    say('=' * 70)


# ── 0 核可狀態(第十項)────────────────────────────────────────────────────────
def check_exception(path, msha):
    """首裝例外.txt 要同時寫明:這個包的 MANIFEST sha256(完整 64 字)、Jim 的一句話(「Jim:」開頭那一行)、日期(YYYY-MM-DD)。
    回 (ok, 說明)。缺一不算例外。"""
    try:
        t = open(path, encoding='utf-8-sig').read()
    except UnicodeDecodeError:
        t = open(path, encoding='mbcs', errors='replace').read()
    shas = [x.lower() for x in re.findall(r'\b[0-9a-fA-F]{64}\b', t)]
    jim = re.search(r'^\s*Jim\s*[::]\s*(\S.*)$', t, re.M)
    dates = re.findall(r'\b(20\d\d)-(\d\d)-(\d\d)\b', t)
    okd = False
    for y, m, d in dates:
        try:
            time.strptime('%s-%s-%s' % (y, m, d), '%Y-%m-%d')
            okd = True
        except ValueError:
            pass
    miss = []
    if msha not in shas:
        miss.append('沒寫這個包的 MANIFEST sha256(%s…)' % msha[:16] if not shas else '寫的 sha256 不是這個包的(這個包是 %s…)' % msha[:16])
    if not jim:
        miss.append('沒有「Jim:」開頭的那一句話')
    if not okd:
        miss.append('沒有日期(YYYY-MM-DD)')
    if miss:
        return False, ';'.join(miss)
    return True, 'Jim:%s' % jim.group(1).strip()[:80]


def step0_approval(pack):
    """第十項 10-2:未核准 → 停手(Stop 0,什麼都不動);已核准或有效的首裝例外 → 往下。"""
    head(0, '核可狀態(未經 Jim 驗收的版本不得裝到正式機;只讀)')
    mf = os.path.join(pack, 'MANIFEST.json')
    ap = os.path.join(pack, APPROVAL_NAME)
    if not os.path.isfile(mf):
        raise Stop(0, NOT_APPROVED_MSG, restored=None, detail='安裝包裡沒有 MANIFEST.json(尚未動任何東西)')
    msha = sha256(mf)
    say('  安裝包      :%s' % os.path.basename(pack))
    say('  MANIFEST sha256:%s' % msha)
    rec, why = None, ''
    if not os.path.isfile(ap):
        why = '安裝包裡沒有 %s' % APPROVAL_NAME
    else:
        try:
            rec = json.load(open(ap, encoding='utf-8-sig'))
        except Exception as e:                                       # noqa: BLE001
            why = '%s 讀不出來:%r' % (APPROVAL_NAME, e)
    if rec is not None:
        for k in ('包名', 'MANIFEST sha256', '驗收者', '驗收日期', '驗收範圍', '狀態'):
            say('  核可記錄 %-14s:%s' % (k, rec.get(k, '(沒有這一欄)')))
        if rec.get('狀態') != '已核准':
            why = '核可記錄的狀態是「%s」' % rec.get('狀態')
        elif str(rec.get('MANIFEST sha256') or '').lower() != msha:
            why = '核可記錄核准的是另一個包(記 %s…,這個包是 %s…)' % (str(rec.get('MANIFEST sha256'))[:16], msha[:16])
        elif rec.get('包名') != os.path.basename(pack):
            why = '核可記錄的包名「%s」≠ 安裝包資料夾名「%s」' % (rec.get('包名'), os.path.basename(pack))
        elif not (rec.get('驗收者') and rec.get('驗收日期') and rec.get('驗收範圍')):
            why = '核可記錄標已核准,但驗收者 / 驗收日期 / 驗收範圍有空的'
    if not why:
        say('  [OK] 已核准(驗收者 %s,%s)→ 往下' % (rec.get('驗收者'), rec.get('驗收日期')))
        return 'approved'
    say('  [X] 未核准:%s' % why)
    exc = os.path.join(HERE, EXCEPTION_NAME)
    if os.path.isfile(exc):
        ok, d = check_exception(exc, msha)
        if ok:
            say('  [!] 有 Jim 明示的 %s(%s)→ 依例外往下;這不等於已核准' % (EXCEPTION_NAME, d))
            return 'exception'
        say('  [X] %s 不成立:%s' % (EXCEPTION_NAME, d))
        why += ';%s 不成立(%s)' % (EXCEPTION_NAME, d)
    raise Stop(0, NOT_APPROVED_MSG, restored=None, detail='%s(尚未動任何東西)' % why)


# ── 1 核雜湊 ─────────────────────────────────────────────────────────────────
def step1_hashes():
    head(1, '核對雜湊清單(不符就停,此時什麼都還沒動)')
    lp = os.path.join(HERE, HASHLIST)
    if not os.path.isfile(lp):
        raise Stop(1, '找不到 %s' % HASHLIST)
    ents = []
    for ln in open(lp, encoding='utf-8-sig').read().splitlines():
        m = re.match(r'^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$', ln)
        if m:
            ents.append((m.group(1).lower(), m.group(2)))
    if len(ents) < 4:
        raise Stop(1, '%s 裡只讀到 %d 個雜湊(應至少 4 個)' % (HASHLIST, len(ents)))
    bad = []
    for want, rel in ents:
        p = os.path.join(HERE, rel.replace('/', os.sep))
        if not os.path.isfile(p):
            say('  [X] 找不到  %s' % rel)
            bad.append('%s(找不到檔)' % rel)
            continue
        got = sha256(p)
        if got != want:
            say('  [X] 不符    %s' % rel)
            say('        清單寫的:%s' % want)
            say('        實際算出:%s' % got)
            bad.append('%s(雜湊不符)' % rel)
        else:
            say('  [OK] 相符   %s' % rel)
    if bad:
        raise Stop(1, '雜湊核對不過:%s' % ';'.join(bad), restored=None, detail='(尚未動任何東西)')
    say('  → %d 個雜湊全部相符' % len(ents))
    return ents


# ── 找包 / 載入主鏈 ───────────────────────────────────────────────────────────
def find_pack():
    c = [d for d in glob.glob(os.path.join(HERE, '安裝包_*')) if os.path.isfile(os.path.join(d, '_pack_main.py'))]
    if len(c) != 1:
        raise Stop(1, '資料夾裡應有剛好 1 個 安裝包_*(含 _pack_main.py),實得 %d 個' % len(c))
    return c[0]


def load_dep(pack):
    sys.path.insert(0, pack)
    import _deploy_129 as dep
    return dep


# ── 2 進場前現況 ──────────────────────────────────────────────────────────────
def sysrun(cmd, timeout=60):
    p = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout or b'').decode('mbcs', 'replace')


def listen_info(port):
    rc, out = sysrun(['netstat', '-ano', '-p', 'tcp'])
    rows = []
    for ln in out.splitlines():
        t = ln.split()
        if len(t) >= 5 and t[0].upper() == 'TCP' and t[1].endswith(':%d' % port) and t[3].upper() == 'LISTENING':
            rows.append((t[1], t[4]))
    res = []
    for addr, pid in rows:
        rc2, o2 = sysrun(['tasklist', '/fi', 'PID eq %s' % pid, '/fo', 'csv', '/nh'])
        res.append({'addr': addr, 'pid': pid, 'task': o2.strip().splitlines()[0] if o2.strip() else '(查不到)'})
    return res


def step2_prestate(dep, root, db, port):
    head(2, '進場前現況記錄(只讀)')
    st = {'time': time.strftime('%Y-%m-%d %H:%M:%S'), 'hostname': socket.gethostname(), 'root': root, 'db': db, 'port': port}
    st['listen'] = listen_info(port)
    st['port_alive'] = dep.port_alive(port)
    try:                                                  # ★回滾錨點 = 程式碼逐檔快照(129 沒有 git;2026-10-15 主鏈去 git 化)
        st['anchor_files'] = dep.code_snapshot(root, dep.tree_paths())
        st['anchor'] = dep.snapshot_id(st['anchor_files'])
    except Exception as e:
        st['anchor'], st['anchor_files'] = None, None
        st['anchor_error'] = repr(e)
    try:
        st['db_fingerprint'] = dep.fingerprint(db)
    except Exception as e:
        st['db_fingerprint'] = None
        st['db_error'] = repr(e)
    say('  電腦名稱      :%s' % st['hostname'])
    say('  port %-5d 在聽:%s' % (port, '是' if st['port_alive'] else '否'))
    for r in st['listen']:
        say('    %s  PID %s  %s' % (r['addr'], r['pid'], r['task']))
    say('  程式碼快照    :%s(包內程式樹 %s 個路徑)' % ((st['anchor'] or '(拍不到:%s)' % st.get('anchor_error'))[:40],
                                                  len(st['anchor_files']) if st.get('anchor_files') else '-'))
    say('  DB 指紋       :%s' % (dep.fp_str(st['db_fingerprint']) if st['db_fingerprint'] else '(讀不到:%s)' % st.get('db_error')))
    st['t0'] = time.time()
    out = os.path.join(HERE, '進場前現況_%s.txt' % TS)
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    say('  已存檔        :%s' % out)
    return st


# ── 3 安裝(主鏈)──────────────────────────────────────────────────────────────
def run_chain(pack, tag, extra=None):
    """跑主鏈,逐行轉印並留存;回 (rc, 全部輸出)。"""
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    cmd = [sys.executable, os.path.join(pack, '_pack_main.py'), '--log', os.path.join(HERE, '主鏈紀錄_%s_%s.log' % (tag, TS))] + CHAIN_ARGS + (extra or [])
    p = subprocess.Popen(cmd, cwd=pack, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, encoding='utf-8', errors='replace')
    buf = []
    for ln in p.stdout:
        ln = ln.rstrip('\r\n')
        buf.append(ln)
        say(ln)
    return p.wait(), '\n'.join(buf)


def chain_reason(out):
    m = re.findall(r'原因：(.*)', out)
    if m:
        return m[-1].strip()
    tail = [x.strip() for x in out.splitlines() if x.strip()]
    return tail[-1] if tail else '(主鏈沒有輸出)'


def step3_install(pack):
    head(3, '安裝(跑安裝包的主鏈;失敗它會自己還原)')
    extra = None
    if SIM_FAIL == 'chain':
        extra = ['--simulate-fail', 'first_update']
        say('  (演練 seam:第 3 步強制失敗 first_update)')
    rc, out = run_chain(pack, 'install', extra)
    if rc in (0, 3):
        return rc, out
    if '還原失敗' in out or '還原斷言有紅' in out:
        restored = False
    elif '已自動回復到進場前' in out or '還沒動到' in out:
        restored = True
    else:
        restored = None
    raise Stop(3, chain_reason(out), restored=restored, detail='主鏈 exit %s' % rc)


# ── 4 換庫 ───────────────────────────────────────────────────────────────────
def fp_cli(fpx, dbp, expect_json):
    p = subprocess.run([sys.executable, fpx, dbp, '--expect', expect_json], capture_output=True, encoding='utf-8', errors='replace', timeout=300)
    return p.returncode, (p.stdout or '') + (p.stderr or '')


def verify_seven(fpx, dbp, ind_path, label):
    exp = ind_path
    if SIM_FAIL == 'swap' and label == '換上去後':
        d = json.load(open(ind_path, encoding='utf-8'))
        d['fingerprint']['ie_process'] = d['fingerprint']['ie_process'] + 999     # 演練 seam:期望值故意錯
        exp = os.path.join(HERE, '_sim_bad_indicators.json')
        json.dump(d, open(exp, 'w', encoding='utf-8'), ensure_ascii=False)
        say('  (演練 seam:第 4 步驗七項的期望值故意改錯)')
    rc, out = fp_cli(fpx, dbp, exp)
    try:
        got = json.loads(out[out.index('{'):out.rindex('}') + 1])
        say('  七項實得(%s):%s' % (label, '  '.join('%s=%s' % (k, got.get(k)) for k in SEVEN)))
    except Exception:
        say('  (%s)驗七項輸出:%s' % (label, out.strip()[-400:]))
    return rc == 0, out


def step4_swap(dep, pack, root, db, port, pre):
    head(4, '換庫並驗七項內容指標')
    ind_path = os.path.join(HERE, IND_NAME)
    fpx = os.path.join(HERE, 'db_fingerprint.py')
    ind = json.load(open(ind_path, encoding='utf-8'))
    snap = os.path.join(HERE, ind['snapshot'])
    # 4-1 備份現有庫(sqlite 線上備份,整體性 ok)
    bk = os.path.join(HERE, '換庫前備份_%s.db' % TS)
    s = sqlite3.connect('file:' + db.replace(chr(92), '/') + '?mode=ro', uri=True)
    t = sqlite3.connect(bk)
    s.backup(t)
    t.commit()
    ic = t.execute('pragma integrity_check').fetchone()[0]
    t.close()
    s.close()
    if ic != 'ok':
        raise Stop(4, '換庫前備份的整體性檢查不是 ok(%s)' % ic, restored=None, detail='尚未換庫')
    say('  [OK] 4-1 現有庫已備份(整體性 ok):%s' % bk)
    # 4-2 停服務
    if not dep.stop_service(port, timeout=60):
        raise Stop(4, 'port %d 停不下來(仍有人在聽)' % port, restored=None, detail='尚未換庫')
    say('  [OK] 4-2 服務已停(port %d 連續確認無人在聽)' % port)
    # 4-3 換上去
    try:
        for sfx in ('', '-wal', '-shm'):
            if os.path.exists(db + sfx):
                os.remove(db + sfx)
        import shutil
        shutil.copyfile(snap, db)
    except Exception as e:
        raise Stop(4, '換庫失敗(%r)' % e)
    say('  [OK] 4-3 已把 %s 換上去' % ind['snapshot'])
    ok, out = verify_seven(fpx, db, ind_path, '換上去後')
    if not ok:
        raise Stop(4, '換庫後七項內容指標不相符:%s' % ' / '.join(x.strip() for x in out.splitlines() if x.strip())[-300:])
    say('  [OK] 4-4 換上去後(服務起來之前)七項逐項相同')
    # 4-5 起服務(再跑一次主鏈:冪等,起服務、跑 migrate、冒煙)
    rc, cout = run_chain(pack, 'swap', ['--resume'])     # 服務是本步自己停的;目標沿用第 2 步定案(v2r4 劇本 S2 實得)
    if rc not in (0, 3):
        raise Stop(4, '換庫後重跑主鏈失敗:%s' % chain_reason(cout))
    ok2, out2 = verify_seven(fpx, db, ind_path, '服務起來之後')
    if not ok2:
        raise Stop(4, '服務起來之後七項內容指標不相符:%s' % out2.strip()[-300:])
    say('  [OK] 4-5 服務已起來(跑過 migrate),七項仍逐項相同')
    return rc


def full_restore(dep, pack, pre, root, db, port, bk_note=''):
    """第 4 步失敗:回【按下去之前】—— DB 換回進場前備份、程式碼依主鏈第 3 步留下的換碼紀錄放回(不用 git)。回 True/False。"""
    say('')
    say('  --- 自動還原到按下去之前 ---')
    try:
        class A:
            pass
        a = A()
        a.root, a.port, a.db, a.simulate_fail, a.dry_run = root, port, db, None, False
        d = dep.Deploy(a)
        d.r['anchor'], d.r['anchor_files'] = pre['anchor'], pre['anchor_files']
        d.r['code_backup'] = dep.load_code_backup(root, since=pre.get('t0', 0.0))
        d.r['spec_backup'] = (d.r['code_backup'] or {}).get('spec')      # 規格檔與機器層變數的進場前狀態(主鏈第 3 步寫進換碼紀錄)
        d.r['pre'], d.r['pre_alive'] = pre['db_fingerprint'], pre['port_alive']
        bk = pre.get('_prebackup')
        if bk and os.path.isfile(bk):
            if not dep.stop_service(port, timeout=60):
                say('  [X] 還原前停服務沒有確認成功(port %d 仍有人聽)——仍繼續' % port)
            for sfx in ('', '-wal', '-shm'):
                if os.path.exists(db + sfx):
                    os.remove(db + sfx)
            import shutil
            shutil.copyfile(bk, db)
        d.restore('一鍵安裝第 4 步失敗')
        return True
    except Exception as e:
        say('  [X] 還原過程例外:%r' % e)
        return False


def confirm_back(dep, pre, root, db, port):
    """獨立確認「回到按下去之前」(不信主鏈/還原函式自己的說法),三項逐項驗:
    ① 程式碼逐檔 sha256 == 進場前快照 ② DB 三指紋 == 進場前 ③ 服務存活狀態 == 進場前。
    進場前服務是活的、現在是死的 → 先等看門狗拉起來(最多 40 秒),還是死 → 用現場自己的 start.bat 帶起來(最多 60 秒)。
    回 (全過?, 不符清單[「哪一項:實際值 vs 進場前值」])。★不得有「不明」:讀不到也算不符,並寫出讀不到什麼。"""
    say('')
    say('  --- 獨立確認是否回到按下去之前 ---')
    bad = []
    try:
        anchor = pre.get('anchor_files') or {}
        now = dep.code_snapshot(root, sorted(anchor))
        diff = dep.snapshot_diff(anchor, now)
        c1 = bool(anchor) and not diff
        say('  [%s] 程式碼逐檔雜湊 == 進場前(不符 %d 檔)' % ('OK' if c1 else 'X ', len(diff)))
        if not c1:
            bad.append('程式碼雜湊:不符 %d 檔(例 %s:實際 %s vs 進場前 %s)' % (
                len(diff), diff[0] if diff else '-', (now.get(diff[0]) or '無')[:12] if diff else '-',
                (anchor.get(diff[0]) or '無')[:12] if diff else '-') if anchor else '程式碼雜湊:進場前快照沒拍到,無從比對')
    except Exception as e:
        bad.append('程式碼雜湊:比對時例外 %r' % (e,))
    try:
        post = dep.fingerprint(db)
        c2 = dep.same_fp(post, pre['db_fingerprint'])
        say('  [%s] DB 三指紋 == 進場前(%s)' % ('OK' if c2 else 'X ', dep.fp_str(post)))
        if not c2:
            bad.append('DB 指紋:實際 %s vs 進場前 %s' % (dep.fp_str(post), dep.fp_str(pre['db_fingerprint'])))
    except Exception as e:
        bad.append('DB 指紋:讀取時例外 %r' % (e,))
    try:
        alive = dep.port_alive(port)
        if pre['port_alive'] and not alive:
            t0 = time.time()
            while time.time() - t0 < 40 and not dep.port_alive(port):
                time.sleep(2)
            alive = dep.port_alive(port)
        if pre['port_alive'] and not alive:
            sb = os.path.join(root, 'flask_backend', 'start.bat')
            if os.path.isfile(sb):
                say('  進場前服務是活著的,現在是死的 → 用 %s 帶起來' % sb)
                subprocess.Popen(['cmd', '/c', sb], cwd=os.path.join(root, 'flask_backend'), creationflags=0x00000008 | 0x00000200,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=dict(os.environ, ATLAS_PORT=str(port)))
                t0 = time.time()
                while time.time() - t0 < 60 and not dep.port_alive(port):
                    time.sleep(2)
                alive = dep.port_alive(port)
        c3 = (alive == pre['port_alive'])
        say('  [%s] 服務存活狀態 == 進場前(進場前=%s,現在=%s)' % ('OK' if c3 else 'X ', pre['port_alive'], alive))
        if not c3:
            bad.append('服務是否在聽:實際 %s vs 進場前 %s' % (alive, pre['port_alive']))
    except Exception as e:
        bad.append('服務是否在聽:查詢時例外 %r' % (e,))
    return (not bad), bad


def step5_schedules(dep):
    head(5, '排程註冊結果(真 /query)')
    names = [os.environ.get('ATLAS_BACKUP_TASK_NAME') or 'Atlas 每日備份',
             os.environ.get('ATLAS_NIGHTLY_TASK_NAME') or None]
    shown = 0
    for nm in [n for n in names if n]:
        rc, out = sysrun(['schtasks', '/query', '/tn', nm, '/fo', 'list', '/v'], timeout=120)
        say('  >>> schtasks /query /tn "%s"  → rc=%s' % (nm, rc))
        keep = [x for x in out.splitlines() if x.strip() and any(k in x for k in ('TaskName', '工作名稱', '工作名稱:', 'Next Run', '下次執行', 'Status', '狀態', 'Task To Run', '要執行的工作', 'Run As', '執行身分', 'Schedule Type', '排程類型'))]
        for x in keep[:10] or out.splitlines()[:6]:
            say('      ' + x.strip())
        shown += 1 if rc == 0 else 0
    rc, out = sysrun(['schtasks', '/query', '/fo', 'csv', '/nh', '/v'], timeout=180)
    n_other = 0
    for ln in out.splitlines():
        if re.search(r'smartpn|atlas', ln, re.I) and 'Microsoft' not in ln:
            n_other += 1
    say('  (本機名稱含 smartpn/atlas 的排程共 %d 條;指向舊安裝的排程由第 5b 步逐名清除。開機自啟「已註冊」不等於「開機會自己跑」,要在 129 重開機驗)' % n_other)
    return shown


# ── 5b 清除舊安裝(第九項)────────────────────────────────────────────────────
def step5b_cleanup(dep, pack, root, port, chain_rc):
    head('5b', '清除舊安裝(Jim 2026-10-15 裁定:新包安裝時把舊的全部刪除;安裝全綠才做,備份三地驗過才刪)')
    sys.path.insert(0, pack)
    import _cleanup_old as cl
    cfg = dep.site.load_config()
    r = cl.run({'chain_rc': chain_rc, 'seven_ok': True}, cfg, root, HERE, port, log=say, ts=TS)
    say('  第 5b 步結果:%s%s' % (r['status'], (' —— ' + r['reason']) if r['reason'] else ''))
    return r


# ── 6 大字結果 ────────────────────────────────────────────────────────────────
def banner(lines, ok):
    if not DRILL and os.name == 'nt':
        os.system('color 2F' if ok else 'color 4F')
    w = 62
    say('')
    say('█' * w)
    say('█' * w)
    for ln in [''] + lines + ['']:
        say('██  ' + ln)
    say('█' * w)
    say('█' * w)
    say('')


def pause():
    """不在這裡等按鍵:一鍵安裝.bat 結尾自己 pause(等 Jim 按鍵才關視窗)。"""
    return


def main():
    global LOGF
    try:
        LOGF = open(os.path.join(HERE, '一鍵安裝紀錄_%s.log' % TS), 'w', encoding='utf-8')
    except Exception:
        LOGF = None
    say('129 一鍵安裝 %s  (不問問題、不需要輸入;失敗會自動還原)' % time.strftime('%Y-%m-%d %H:%M:%S'))
    step = 1
    pre = None
    pack = dep = None
    try:
        step = 0
        pack = find_pack()
        step0_approval(pack)
        step = 1
        ents = step1_hashes()
        step = 2
        dep = load_dep(pack)
        port = int(os.environ.get('ATLAS_PORT') or dep.DEFAULT_PORT)
        head(2, '安裝目標偵測(現場正在服務的是哪一套;只讀)')
        det = dep.site.decide(port, explicit_root=os.environ.get('ATLAS_REPO') if DRILL else None,
                              confirm_paths=[os.path.join(HERE, dep.site.CONFIRM_NAME)])
        for ln in det['lines']:
            say(ln)
        if not det['ok']:
            raise Stop(2, '安裝目標偵測不一致或有多套安裝,請中樞裁定要裝哪一套(什麼都沒動)', restored=None,
                       detail=' / '.join(x.strip() for x in det['lines'][-2:]))
        root = det['root']
        CHAIN_ARGS[:] = ['--root', root] + (['--confirm', os.path.join(HERE, dep.site.CONFIRM_NAME)]
                                            if os.path.isfile(os.path.join(HERE, dep.site.CONFIRM_NAME)) else [])
        db = os.environ.get('ATLAS_DB') or os.path.join(root, 'flask_backend', 'data', 'atlas.db')
        pre = step2_prestate(dep, root, db, port)
        # 進場前再拍一份庫備份,第 4 步失敗要靠它還原到按下去之前
        try:
            pb = os.path.join(HERE, '進場前庫備份_%s.db' % TS)
            s = sqlite3.connect('file:' + db.replace(chr(92), '/') + '?mode=ro', uri=True)
            t = sqlite3.connect(pb)
            s.backup(t)
            t.commit()
            t.close()
            s.close()
            pre['_prebackup'] = pb
            say('  進場前庫備份  :%s' % pb)
        except Exception as e:
            say('  [!] 進場前庫備份失敗(%r):第 3 步主鏈本身仍有多地備份與還原' % e)
        step = 3
        rc3, out3 = step3_install(pack)
        step = 4
        rc4 = step4_swap(dep, pack, root, db, port, pre)
        step = 5
        step5_schedules(dep)
        step = 5
        try:
            cr = step5b_cleanup(dep, pack, root, port, rc3 if rc3 != 0 else rc4)
        except Exception as e:                                       # 清除這一步自己的例外:安裝本身已成功,不回頭還原安裝
            cr = {'status': 'error', 'reason': '清除舊安裝這一步例外 %r(刪除前就停:請看紀錄第 5b 步印到哪)' % (e,)}
            say('  [X] ' + cr['reason'])
        step = 6
        head(6, '結果')
        warn = ''
        if rc3 == 3:
            warn = '(主鏈收尾項有未全過:排程或更新鍵驗證,不影響使用;請連同畫面一併拍給中樞)'
        st = cr.get('status')
        if st in ('done', 'nothing'):
            clean_line = '舊安裝已清除(備份在三地)。' if st == 'done' else '沒有要清的舊安裝。'
            kept = [x for x in cr.get('report') or [] if not x.get('why', '').startswith('不存在')]
            if kept:
                clean_line += '另有 %d 項只報不刪(見紀錄第 5b 步),請拍給中樞。' % len(kept)
            banner(['安裝成功。', clean_line, '', '請重新開機,開機後用瀏覽器開', 'http://ME129:5000'], True)
        elif st == 'failed_restored':
            banner(['安裝成功,但清除舊安裝失敗,舊的已從備份還原。', cr['reason'][:110], '請把這個畫面拍給中樞(新系統可以用)。'], False)
        elif st == 'refused':
            banner(['安裝完成,但沒有全綠,所以舊安裝一個都沒刪。', cr['reason'][:110], '請把這個畫面拍給中樞。'], False)
        else:
            banner(['安裝成功,但清除舊安裝沒有完成:', (cr.get('reason') or st or '')[:110], '請不要再按,立刻拍給中樞。'], False)
        say('小字:重開機後服務會不會自己起來,本機從未證明過(風險 A,現場驗);打不開不算裝壞,請拍給中樞。' + warn)
        say('紀錄檔在:%s' % HERE)
        pause()
        return 0 if st in ('done', 'nothing') else {'failed_restored': 31, 'refused': 32}.get(st, 33)
    except Stop as s:
        n = s.n
        restored = s.restored
        fails = []
        if n >= 3 and pre and pre.get('db_fingerprint') is not None:
            if n == 4:
                full_restore(dep, pack, pre, root, db, port)
            restored, fails = confirm_back(dep, pre, root, db, port)
        elif n >= 3:
            restored, fails = False, ['進場前現況沒有拍到(無從比對),視同還原失敗']
        head(6, '結果')
        no_service = False
        if restored is True and n in (3, 4):
            # 還原完成後再查一次 5000 是否在聽;沒在聽就不能只印「已還原」
            lis = dep.port_alive(port) if dep else False
            if DRILL and os.environ.get('ONECLICK_SIM_PORT') in ('up', 'down'):      # 演練 seam:偽造還原後 5000 的狀態
                lis = os.environ.get('ONECLICK_SIM_PORT') == 'up'
            say('  還原後查 port %d 是否在聽:%s' % (port, '是' if lis else '否'))
            no_service = not lis
        if restored is True and no_service:
            lines = ['停在第 %d 步:%s' % (n, s.reason[:120]), '已還原,但服務沒有自己回來。', '請雙擊 啟動.bat,再把這兩個畫面拍給中樞。']
        else:
            if restored is True:
                tail = '已還原到按下去之前。'
            elif restored is False:
                tail = ('還原失敗:%s——請不要再按,立刻拍給中樞。' % '；'.join(fails or ['(主鏈回報還原有紅)']))[:200]
            else:
                tail = '尚未動任何東西,等同按下去之前。'          # 第 0、1、2 步只讀不寫
            lines = ['停在第 %d 步:%s' % (n, s.reason[:120]), tail, '請把這個畫面拍給中樞。']
            if n == 0:
                lines = ['停在第 0 步:', NOT_APPROVED_MSG, '什麼都沒動。請把這個畫面拍給中樞。']
        banner(lines, False)
        say('細節:%s' % (s.detail or s.reason))
        say('紀錄檔在:%s' % HERE)
        pause()
        return 10 + n
    except Exception as e:
        if step >= 3 and pre and dep:
            ok, fails = confirm_back(dep, pre, root, db, port)
            tail = '已還原到按下去之前。' if ok else ('還原失敗:%s——請不要再按,立刻拍給中樞。' % '；'.join(fails))[:200]
        else:
            tail = '尚未動任何東西,等同按下去之前。'
        banner(['停在第 %d 步:劇本外的例外 %r' % (step, e)[:130], tail, '請把這個畫面拍給中樞。'], False)
        pause()
        return 20 + step


if __name__ == '__main__':
    sys.exit(main())
