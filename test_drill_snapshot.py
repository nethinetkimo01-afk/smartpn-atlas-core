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


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:400]))
    sys.stdout.flush()


def sc(*a):
    return subprocess.run(['schtasks'] + list(a), capture_output=True, encoding='utf-8', errors='replace')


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
    if red:
        D._sched_diff = lambda a, b, now=None: []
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
    D.sched_snapshot = lambda: (False, '模擬讀取失敗')
    try:
        d = drift('步四:快照壞掉')
    finally:
        D.sched_snapshot = good
    ck('四 快照讀取失敗 ⇒ 丟錯並標明讀取失敗(不當成沒差異)', d and '讀取失敗' in d, d)
    ck('四b 失敗後 stopped 有記', D._SNAP['stopped'] is not None and '讀取失敗' in str(D._SNAP['stopped']), D._SNAP['stopped'])
    # 五 落檔
    files = sorted(os.listdir(os.path.join(OUT, '排程快照_20261013_T')))
    ck('五 每一步都有落檔,檔名帶輪次與步序', len(files) >= 6 and all(f.startswith('第T輪_步') for f in files), files[:5])
    # 六 到期自己跑(下次執行時間在過去 ⇒ 自然後移)不算;下次執行在未來卻被動(≥10 分鐘)才算
    pa = {'x': {'name': 'FOO', 'state': 'a', 'last': 'L', 'next': '2026/10/13 下午 02:15:16'}}
    pb = {'x': {'name': 'FOO', 'state': 'a', 'last': 'L', 'next': '2026/10/14 下午 02:15:16'}}
    now_after = D._parse_ts('2026/10/13 下午 02:16:00')
    now_before = D._parse_ts('2026/10/13 下午 02:00:00')
    ck('六 到期後自然後移不算差異', D._sched_diff(pa, pb, now_after) == [], D._sched_diff(pa, pb, now_after))
    ck('六b 未到期卻被改到隔天 ⇒ 算差異', len(D._sched_diff(pa, pb, now_before)) == 1, D._sched_diff(pa, pb, now_before))
    # 七 介面語言中英切換(第 1 輪實例:就緒/已啟用 → Ready/Enabled 被誤判 27 條)不算差異
    zh = {'x': {'name': 'FOO', 'state': D._canon_state('就緒') + '/' + D._canon_state('已啟用'), 'last': D._canon_ts('2026/10/13 下午 02:15:16'), 'next': D._canon_ts('不適用')}}
    en = {'x': {'name': 'FOO', 'state': D._canon_state('Ready') + '/' + D._canon_state('Enabled'), 'last': D._canon_ts('10/13/2026 2:15:16 PM'), 'next': D._canon_ts('N/A')}}
    ck('七 中英文介面讀出同一排程 ⇒ 正規化後相同、無差異', zh == en and D._sched_diff(zh, en, time.time()) == [], (zh, en))
    zh2 = {'x': dict(zh['x'], state=D._canon_state('已停用') + '/' + D._canon_state('已停用'))}
    ck('七b 但真的停用(中文)對英文啟用 ⇒ 仍抓到', len(D._sched_diff(en, zh2, time.time())) == 1, D._sched_diff(en, zh2, time.time()))
    # 紅向
    rr = run(red=True)
    ck('紅向:_sched_diff 換成永遠回空 ⇒ 一翻紅(沒丟)', rr['dis'] is None, rr['dis'])
    ck('紅向:_sched_diff 換成永遠回空 ⇒ 二翻紅(沒丟)', rr['del'] is None, rr['del'])
    ck('收尾:假排程已清', sc('/query', '/tn', FAKE).returncode != 0)
    ok = all(RES)
    print('結果:%d/%d 綠' % (sum(RES), len(RES)))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
