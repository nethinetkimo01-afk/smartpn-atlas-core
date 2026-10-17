# -*- coding: utf-8 -*-
"""工單 20261013 第三項(C-1458 裁定四):演練逐步排程快照的行為證明(真排程器上,用假排程 SMARTPN_AUTO_RUN_FAKE_C1458)。
  一 白名單外的假排程在兩次快照之間被停用 ⇒ step_snapshot 必丟 ScheduleDrift,訊息指名「哪一步/哪個排程/從什麼變成什麼」
  二 白名單外的假排程在兩次快照之間被刪 ⇒ 同上(消失)
  三 白名單內的排程(演練自己建的)出現/消失 ⇒ 不算差異
  四 快照讀取失敗(PowerShell 指令壞掉)⇒ 必丟 ScheduleDrift 並標明「讀取失敗」,不得當成沒有差異
  五 每一步落檔,檔名帶輪次與步序
  紅向:把 _sched_diff 換成「永遠回空」⇒ 一/二必翻紅(證明斷言真的在測)
  python test_drill_snapshot.py"""
import os
import subprocess
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = tempfile.mkdtemp(prefix='drill_snap_test_')
os.environ['SMARTPN_TEST_OUT'] = OUT
os.environ['ATLAS_DRILL_ROUND'] = 'T'
sys.path.insert(0, ROOT)
import test_deploy_129_pack_drill as D   # noqa: E402

RES = []
FAKE = 'SMARTPN_AUTO_RUN_FAKE_C1458'
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []
MECH = {}


def judge(name, target, base_rows, red_rows, mech=None):
    v = RF.judge(name, target, RF.observations(base_rows), red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)


def snap_rows(r):
    """被測行為:step_snapshot 丟出的 ScheduleDrift 訊息(None = 沒丟);ok = 有當場停。"""
    return [('一', r.get('dis') is not None, r.get('dis')), ('二', r.get('del') is not None, r.get('del'))]


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:400]))
    sys.stdout.flush()


def sc(*a):
    return subprocess.run(['schtasks'] + list(a), capture_output=True, encoding='utf-8', errors='replace')


def _old_parse(x):
    """C-1474 前的標記判斷(只認『下午』與子字串 pm),用來證明新測試對舊行為是紅的。"""
    import re
    tm = re.search(r'(\d{1,2}):(\d\d):(\d\d)', x)
    y, mo, d = (int(v) for v in re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', x).groups())
    h, mi, se = (int(v) for v in tm.groups())
    low = x.casefold()
    if '下午' in x or 'pm' in low:
        h = h % 12 + 12
    elif '上午' in x or 'am' in low:
        h = h % 12
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(time.mktime((y, mo, d, h, mi, se, 0, 0, -1))))


def reset():
    D._SNAP.update({'prev': None, 'prev_ts': None, 'stopped': None, 'final': False})


def drift(label):
    try:
        D.step_snapshot(label)
        return None
    except D.ScheduleDrift as e:
        return str(e)


def make_fake():
    sc('/delete', '/tn', FAKE, '/f')
    r = sc('/create', '/tn', FAKE, '/tr', 'cmd /c exit 0', '/sc', 'monthly', '/d', '28', '/st', '03:00', '/f')
    assert r.returncode == 0, r.stdout + r.stderr


def run(red=False):
    orig = D._sched_diff
    MECH.pop('diff', None)
    if red:
        D._sched_diff = lambda a, b, now=None: []
        if D._sched_diff is orig:
            MECH['diff'] = '_sched_diff 沒被換掉'
    try:
        res = {}
        make_fake()
        reset()
        res['base'] = drift('基線')
        # 一 停用
        sc('/change', '/tn', FAKE, '/disable')
        res['dis'] = drift('步一:停用假排程')
        # 還原後重新基線
        sc('/change', '/tn', FAKE, '/enable')
        reset()
        drift('基線2')
        # 二 刪除
        sc('/delete', '/tn', FAKE, '/f')
        res['del'] = drift('步二:刪假排程')
        # 三 白名單內(演練自己的名字)出現/消失 ⇒ 不算
        own = 'atlas_pack_drill_nightly'
        reset()
        drift('基線3')
        r = sc('/create', '/tn', own, '/tr', 'cmd /c exit 0', '/sc', 'monthly', '/d', '28', '/st', '03:00', '/f')
        res['own_create_rc'] = r.returncode
        res['own'] = drift('步三:白名單內出現') if r.returncode == 0 else 'SKIP'
        sc('/delete', '/tn', own, '/f')
        res['own2'] = drift('步三b:白名單內消失')
        return res
    finally:
        D._sched_diff = orig
        sc('/delete', '/tn', FAKE, '/f')
        for n in D.sg.OWN_TASKS:
            if n.lower() == 'atlas_pack_drill_nightly'.lower():
                pass


def pure_part():
    """不碰排程器的純函式段(六/十三):_sched_diff 壞輸入、_canon_ts 時間解析。--pure 只跑這段。"""
    # 六 到期自己跑(下次執行時間在過去 ⇒ 自然後移)不算;下次執行在未來卻被動(≥10 分鐘)才算
    pa = {'x': {'name': 'FOO', 'state': 'a', 'last': 'L', 'next': '2026/10/13 下午 02:15:16'}}
    pb = {'x': {'name': 'FOO', 'state': 'a', 'last': 'L', 'next': '2026/10/14 下午 02:15:16'}}
    now_after = D._parse_ts('2026/10/13 下午 02:16:00')
    now_before = D._parse_ts('2026/10/13 下午 02:00:00')
    ck('六 到期後自然後移不算差異', D._sched_diff(pa, pb, now_after) == [], D._sched_diff(pa, pb, now_after))
    ck('六b(C-1474 改)白名單外:下次執行時間未到期被改到隔天 ⇒ 不算差異', D._sched_diff(pa, pb, now_before) == [], D._sched_diff(pa, pb, now_before))
    pc = {'x': dict(pb['x'], last='L2')}
    ck('六c(C-1474)白名單外:上次執行時間變 ⇒ 不算差異', D._sched_diff(pa, pc, now_before) == [], D._sched_diff(pa, pc, now_before))
    pd = {'x': dict(pb['x'], state='Disabled/Disabled')}
    pa2 = {'x': dict(pa['x'], state='Ready/Enabled')}
    ck('六d(C-1474 紅向)時間也變但同時被停用 ⇒ 仍抓(停用)', len(D._sched_diff(pa2, pd, now_before)) == 1, D._sched_diff(pa2, pd, now_before))
    ck('六e(C-1474 紅向)偽造白名單外被刪 ⇒ 抓', len(D._sched_diff(pa, {}, now_before)) == 1)
    # 紅向框架(壞輸入式):檢查器 _sched_diff 對「好輸入」(只有時間後移,六b)vs「壞輸入」的輸出;ok = 沒抓到差異
    _b6 = D._sched_diff(pa, pb, now_before)
    for nm, red_out in (('六d 時間也變但同時被停用(壞輸入)', D._sched_diff(pa2, pd, now_before)),
                        ('六e 偽造白名單外被刪(壞輸入)', D._sched_diff(pa, {}, now_before))):
        judge(nm, 'diff', [('diff', _b6 == [], _b6)], [('diff', red_out == [], red_out)])
    ck('六f(C-1474)白名單外新出現 ⇒ 抓', len(D._sched_diff({}, pa, now_before)) == 1)
    # C-1474 12/24 小時制:下午形式必解成 16:34:40
    aft = ['2026/10/14 下午 04:34:40', '10/14/2026 4:34:40 PM', '2026/10/14 04:34:40 PM', '2026/10/14 PM 04:34:40', '2026/10/14 4:34:40 p. m.',
           '2026/10/14 04:34:40 P.M.', '2026/10/14 午後 04:34:40', '2026/10/14 16:34:40', '10/14/2026 16:34:40']
    got = {D._canon_ts(f) for f in aft}
    ck('十三(C-1474)各種下午形式 04:34:40 ⇒ 16:34:40', got == {'2026-10-14 16:34:40'}, got)
    ck('十三b 上午 04:34:40 仍是 04:34:40', D._canon_ts('2026/10/14 上午 04:34:40') == '2026-10-14 04:34:40' and D._canon_ts('10/14/2026 4:34:40 AM') == '2026-10-14 04:34:40')
    ck('十三c 認不得的非 ASCII 標記 + 12 小時內 ⇒ 不猜(保留原字串,不當成 24 小時制)', D._canon_ts('2026/10/14 ¤U¤È 04:34:40') != '2026-10-14 04:34:40', D._canon_ts('2026/10/14 ¤U¤È 04:34:40'))
    ck('十三d 紅向:舊解析(只認下午/pm)吃 p. m. 會判成 04:34:40(證明新測試真的在測)', _old_parse('2026/10/14 4:34:40 p. m.') == '2026-10-14 04:34:40')
    # 紅向框架(2026-10-17 改):原本十三d 只跑測試自寫的 _old_parse,被測的 D._canon_ts 一行都沒跑(恆等式)。
    #   改成破壞產品:把 D._parse_ts 的「'p. m.' / 'P.M.' / 'PM' 一律正規化成 'pm'」那一行換回舊寫法(只做 casefold),
    #   重新編譯進 D 模組(錨點恰好一次),同一支 D._canon_ts 吃 p. m. → 應翻紅;跑完放回原函式。
    import inspect
    _bt = D._canon_ts('2026/10/14 4:34:40 p. m.')
    _orig_pt, _m13, _rt = D._parse_ts, None, None
    try:
        _src13 = RF.replace_once(inspect.getsource(_orig_pt), r"low = re.sub(r'[\s.]+', '', x.casefold())",
                                 "low = x.casefold()   # 紅向:舊解析,不把 p. m. 正規化成 pm")
        exec(compile(_src13, D.__file__, 'exec'), D.__dict__)
        if D._parse_ts is _orig_pt:
            _m13 = '_parse_ts 沒被換掉'
        _rt = D._canon_ts('2026/10/14 4:34:40 p. m.')
    except RF.RedInvalid as ex:
        _m13 = str(ex)
    finally:
        D._parse_ts = _orig_pt
    judge('十三d 產品 _parse_ts 退回舊解析(不正規化 p. m.)', 'canon', [('canon', _bt == '2026-10-14 16:34:40', _bt)],
          [('canon', _rt == '2026-10-14 16:34:40', _rt)] if not _m13 else [], _m13)


def main():
    before_own = D.sg.OWN_TASKS and 'atlas_pack_drill_nightly'
    own_pre = sc('/query', '/tn', before_own).returncode == 0
    if own_pre:
        print('[中止] 白名單名字「%s」現在本機就存在,測試不動它(怕動到真排程)' % before_own)
        return 2
    r = run()
    print('快照步驟結果:', {k: (v[:90] if isinstance(v, str) else v) for k, v in r.items()})
    ck('基線不丟', r['base'] is None, r['base'])
    ck('一 停用白名單外假排程 ⇒ 當場停,指名 步一/假排程/狀態變化', r['dis'] and '步一' in r['dis'] and FAKE.lower() in r['dis'].lower() and '狀態' in r['dis'] and '→' in r['dis'], r['dis'])
    ck('二 刪掉白名單外假排程 ⇒ 當場停,指名 步二/假排程/消失', r['del'] and '步二' in r['del'] and FAKE.lower() in r['del'].lower() and '消失' in r['del'], r['del'])
    ck('三 白名單內出現不算差異', r['own'] is None, r['own'])
    ck('三b 白名單內消失不算差異', r['own2'] is None, r['own2'])
    # 四 快照讀取失敗
    reset()
    good = D.sched_snapshot
    D.sched_snapshot = lambda *a, **k: (False, '模擬讀取失敗')
    try:
        d = drift('步四:快照壞掉')
    finally:
        D.sched_snapshot = good
    ck('四 快照讀取失敗 ⇒ 丟錯並標明讀取失敗(不當成沒差異)', d and '讀取失敗' in d, d)
    ck('四b 失敗後 stopped 有記', D._SNAP['stopped'] is not None and '讀取失敗' in str(D._SNAP['stopped']), D._SNAP['stopped'])
    # 五 落檔
    files = sorted(os.listdir(os.path.join(OUT, '排程快照_20261013_T')))
    ck('五 每一步都有落檔,檔名帶輪次與步序', len(files) >= 6 and all(f.startswith('第T輪_步') for f in files), files[:5])
    pure_part()
    ok_s, cur_s = D.sched_snapshot()
    ck('十四(C-1474)快照每條都存原始字串 last_raw/next_raw', ok_s and all('last_raw' in v and 'next_raw' in v for v in cur_s.values()), list(cur_s.values())[:1])
    # 七 介面語言中英切換(第 1 輪實例:就緒/已啟用 → Ready/Enabled 被誤判 27 條)不算差異
    zh = {'x': {'name': 'FOO', 'state': D._canon_state('就緒') + '/' + D._canon_state('已啟用'), 'last': D._canon_ts('2026/10/13 下午 02:15:16'), 'next': D._canon_ts('不適用')}}
    en = {'x': {'name': 'FOO', 'state': D._canon_state('Ready') + '/' + D._canon_state('Enabled'), 'last': D._canon_ts('10/13/2026 2:15:16 PM'), 'next': D._canon_ts('N/A')}}
    ck('七 中英文介面讀出同一排程 ⇒ 正規化後相同、無差異', zh == en and D._sched_diff(zh, en, time.time()) == [], (zh, en))
    zh2 = {'x': dict(zh['x'], state=D._canon_state('已停用') + '/' + D._canon_state('已停用'))}
    ck('七b 但真的停用(中文)對英文啟用 ⇒ 仍抓到', len(D._sched_diff(en, zh2, time.time())) == 1, D._sched_diff(en, zh2, time.time()))
    # 八~十 C-1461 第二節:讀取可信度門檻(離開碼/筆數下限/重讀三次才算失敗/讀不到不得回 ABSENT)
    import types
    real_run, real_sleep = D.subprocess.run, D.time.sleep
    slept = []
    D.time.sleep = lambda x: slept.append(x)
    calls = {'n': 0}
    good_ok, good_cur = D.sched_snapshot()
    base = len(good_cur)
    D._SNAP['prev'] = good_cur      # 缺少名稱是跟『上一步快照』比出來的

    def fake(rc_seq, drop=False):
        def _r(cmd, *a, **k):
            if cmd and cmd[0] == 'schtasks':
                i = calls['n']; calls['n'] += 1
                rc = rc_seq[min(i, len(rc_seq) - 1)]
                if rc != 0:
                    return types.SimpleNamespace(returncode=rc, stdout=b'', stderr=b'ERROR boom')
                p = real_run(cmd, *a, **k)
                if drop is not False:
                    lines = p.stdout.decode('mbcs', 'replace').splitlines()
                    seen, keep = [], []
                    for l in lines:
                        nm = l.split('","')[1] if '","' in l else ''
                        if nm not in seen:
                            seen.append(nm)
                        keep.append((nm, l))
                    names = [x for x in seen if not x.casefold().startswith(chr(92) + 'microsoft')]
                    if drop is None:      # 讀得不穩:每次少的不一樣
                        k = calls['n'] % len(names)
                        gone = {names[k]}
                    else:
                        gone = set(names[-drop:])
                    return types.SimpleNamespace(returncode=0, stdout=chr(10).join(l for nm, l in keep if nm not in gone).encode('mbcs', 'replace'), stderr=b'')
                return p
            return real_run(cmd, *a, **k)
        return _r
    try:
        calls['n'] = 0; D.subprocess.run = fake([3221225794])
        ok8, info8 = D.sched_snapshot(base)
        ck('八 離開碼非 0 ⇒ 重試 5 次(間隔 5、10、20、30、30 秒;共讀 6 次)才算讀取失敗,訊息有 rc', (not ok8) and calls['n'] == 6 and slept == [5, 10, 20, 30, 30] and '3221225794' in info8, (ok8, calls, slept, info8[:200]))
        calls['n'] = 0; slept.clear(); D.subprocess.run = fake([3221225794, 0])
        ok8b, _ = D.sched_snapshot(base)
        ck('八b 第 1 次失敗第 2 次讀到 ⇒ 算有效(重讀救得回來)', ok8b and calls['n'] == 2, (ok8b, calls))
        calls['n'] = 0; slept.clear(); D.subprocess.run = fake([0], drop=None)
        ok9, info9 = D.sched_snapshot(base)
        ck('九 筆數低於基準且每次少的不一樣(讀得不穩)⇒ 讀取失敗(不是排程被刪、不是沒差異)', (not ok9) and calls['n'] == 6 and '基準=%d' % base in info9 and '不得據此說排程被刪' in info9, (ok9, calls, info9[:300]))
        calls['n'] = 0; slept.clear(); D.subprocess.run = fake([0], drop=1)
        ok9b, _ = D.sched_snapshot(base)
        ck('九b 少 1 個且六次完全一樣 ⇒ 讀得穩的真實變動,放行(不然白名單外被刪永遠判不出甲)', ok9b and calls['n'] == 6, (ok9b, calls))
        calls['n'] = 0; slept.clear(); D.subprocess.run = fake([0], drop=12)
        ok9c, _ = D.sched_snapshot(base)
        ck('九c 少一大半(超過基準四分之一)六次一樣也 ⇒ 讀取失敗', not ok9c, ok9c)
        calls['n'] = 0; slept.clear(); D.subprocess.run = fake([3221225794])
        st = D.task_state('SMARTPN_AUTO_RUN')
        ck('十 讀不到 ⇒ task_state 回 READ_FAIL,絕不回 ABSENT(A-4b 兩紅的根因:舊版查詢失敗也回 ABSENT)', st.startswith('READ_FAIL') and st != 'ABSENT', st)
    finally:
        D.subprocess.run, D.time.sleep = real_run, real_sleep
    # 十一 Ready→Running(排程自己到期執行)不算;Enabled→Disabled 才算
    ra = {'x': {'name': 'FOO', 'state': 'Ready/Enabled', 'last': 'L', 'next': ''}}
    rb = {'x': {'name': 'FOO', 'state': 'Running/Enabled', 'last': 'L', 'next': ''}}
    rc_ = {'x': {'name': 'FOO', 'state': 'Disabled/Disabled', 'last': 'L', 'next': ''}}
    ck('十一 Ready→Running 不算差異', D._sched_diff(ra, rb, time.time()) == [], D._sched_diff(ra, rb, time.time()))
    ck('十一b Ready→Disabled 仍抓', len(D._sched_diff(ra, rc_, time.time())) == 1)
    # 十二 各種格式同一時刻 ⇒ 正規化後相同(第 3 次誤停:14:46 讀成 02:46)
    forms = ['2026/10/14 下午 02:46:00', '10/14/2026 2:46:00 PM', '2026/10/14 02:46:00 PM', '2026/10/14 PM 02:46:00', '2026/10/14 14:46:00', '10/14/2026 14:46:00']
    cs = {D._canon_ts(f) for f in forms}
    ck('十二 六種中英文/年前後/標記前後格式 ⇒ 同一時刻', cs == {'2026-10-14 14:46:00'}, cs)
    ck('十二b 上午 12:05 = 00:05、下午 12:05 = 12:05', D._canon_ts('2026/10/14 上午 12:05:00').endswith('00:05:00') and D._canon_ts('12:05:00 PM 10/14/2026').endswith('12:05:00'), (D._canon_ts('2026/10/14 上午 12:05:00'), D._canon_ts('12:05:00 PM 10/14/2026')))
    ck('十二c 不適用/N/A 狀態與時間一致', D._canon_state('不適用') == D._canon_state('N/A') and D._canon_ts('不適用') == D._canon_ts('N/A') == '')
    # 紅向
    rr = run(red=True)
    ck('紅向:_sched_diff 換成永遠回空 ⇒ 一翻紅(沒丟)', rr['dis'] is None, rr['dis'])
    ck('紅向:_sched_diff 換成永遠回空 ⇒ 二翻紅(沒丟)', rr['del'] is None, rr['del'])
    judge('_sched_diff 換成永遠回空 → 一 停用', '一', snap_rows(r), snap_rows(rr), MECH.get('diff'))
    judge('_sched_diff 換成永遠回空 → 二 刪除', '二', snap_rows(r), snap_rows(rr), MECH.get('diff'))
    ck('收尾:假排程已清', sc('/query', '/tn', FAKE).returncode != 0)
    ok = all(RES)
    print('結果:%d/%d 綠' % (sum(RES), len(RES)))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if ok else 1


if __name__ == '__main__':
    if '--pure' in sys.argv:
        # ★紅向修理 2026-10-17:不碰真排程器的模式 —— 只跑純函式段(六d/六e 壞輸入、十三d 改產品 _parse_ts)。
        #   一/二(真建/停用/刪除假排程)需要真 Windows 排程器、沒有沙箱 → 這個模式不跑,維持「未跑」。
        print('[--pure] 只跑不碰排程器的純函式段;一/二 需要真排程器,本模式不跑(未跑)')
        pure_part()
        print('結果:%d/%d 綠' % (sum(RES), len(RES)))
        print('紅向框架:' + RF.summary(VERDICTS))
        sys.exit(0 if all(RES) else 1)
    sys.exit(main())
