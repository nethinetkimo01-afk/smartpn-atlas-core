# -*- coding: utf-8 -*-
"""129 多地備份 ＋ 四項驗證 ＋ 八步 ＋ rollback 的守衛。

環境（R21：沒標環境的「已測試」視同未測）：
  機器 B `NB-JIM`／`D:\\smartpn-mp-model-wt`／python 3.14.6。
  基材 ＝ `%ATLAS_RECON_DIR%\\atlas.db` 的**隔離複本**（`mode=ro` 讀來源，寫只寫暫存）。
  ★未碰 5000 本尊、未碰正式庫、未碰真 129。

★**Jim 明訂的四條紅向，每條都必須真的紅**：
  紅① 備份驗證任一失敗仍繼續
  紅② migration 失敗未自動還原
  紅③ 冒煙未過仍完成安裝
  紅④ 三地少一地仍判成功

★紅向的做法是「**把產品碼的那條保護真的拿掉／把前提真的弄壞，看它會不會紅**」，
  不是「寫一個一定會紅的斷言」。前者證明斷言在守東西，後者只證明 assert 能用。
"""

import os
import shutil
import sqlite3
import sys
import tempfile
import types
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PACK = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACK)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import _backup_129 as bk            # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF               # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []


def vrows(ok, checks):
    """verify() 的回傳 → 結果列(被測觀測值 = 每項的判定與實得字)。"""
    return [(c[0], c[2], (c[2], c[3])) for c in checks] + [('verify', ok, ok)]


def judge(name, target, base_obs, red_rows, mech=None):
    v = RF.judge(name, target, base_obs, red_rows, mech)
    VERDICTS.append(v)
    print('  ' + v.line())
    ck('紅向框架判有效:' + name, v.counted, v.why)
    return v


def safe_run(d, tag):
    """紅向框架:run_all 中斷 = 該輪沒有觀測值(紅向判無效),並記一條紅;不再讓整支測試崩掉而後面的紅向全消失。"""
    try:
        return d.run_all()
    except Exception as ex:
        ck('%s run_all 跑完沒中斷' % tag, False, repr(ex)[:200])
        return {'ok': 'INTERRUPTED', 'stage': '中斷:%r' % ex, '_int': True}


def mocked(obj, nm):
    """機制層:實例上的步驟真的被換成假的(不是類別上的原方法)。"""
    f = obj.__dict__.get(nm)
    if f is None or getattr(obj, nm) is not f or f is getattr(type(obj), nm, None):
        raise RF.RedInvalid('步驟 %s 沒被換掉' % nm)

OK = [0]
NG = [0]


def ck(name, cond, detail=''):
    if cond:
        OK[0] += 1
        print('  [OK] %s%s' % (name, ('　— %s' % detail) if detail else ''))
    else:
        NG[0] += 1
        print('  [X]  %s%s' % (name, ('　— %s' % detail) if detail else ''))
    return bool(cond)


def make_base_db(dst):
    """從 recon 基材做一份**隔離複本**（來源零寫入：mode=ro + backup API）。"""
    src_dir = os.environ.get('ATLAS_RECON_DIR') or r'D:\smartpn-secrets\real_db_for_recon'
    src = os.path.join(src_dir, 'atlas.db')
    if not os.path.isfile(src):
        return None, '基材不存在：%s' % src
    s = sqlite3.connect('file:' + src.replace('\\', '/') + '?mode=ro', uri=True)
    try:
        d = sqlite3.connect(dst)
        try:
            s.backup(d)
        finally:
            d.close()
    finally:
        s.close()
    return dst, ''


def with_sites(tmp):
    """把三個備份地指到暫存（★唯一目的是讓演練能在隔離區跑）。回傳還原用的舊值。"""
    old = (bk.SITE_LOCAL, bk.SITE_HUB, bk.SITE_ACER)
    bk.SITE_LOCAL = os.path.join(tmp, 'site_local')
    bk.SITE_HUB = os.path.join(tmp, 'site_hub')
    bk.SITE_ACER = os.path.join(tmp, 'site_acer')
    return old


def main():
    tmp = tempfile.mkdtemp(prefix='t129bk_')
    old_sites = with_sites(tmp)
    try:
        print('\n══ A. 前提自證：基材與隔離複本 ' + '═' * 34)
        db = os.path.join(tmp, 'atlas.db')
        db, why = make_base_db(db)
        if not ck('A-1 隔離複本建得起來', bool(db), why or db):
            return 2
        online = bk.db_counts(db)
        ck('A-2 ★前提自證：複本讀得到 ie_process（否則下面全是空測）',
           online['ie_process_rows'] not in (None, 0), 'ie_process=%s' % online['ie_process_rows'])

        fake_root = os.path.join(tmp, 'repo')
        os.makedirs(os.path.join(fake_root, 'flask_backend'), exist_ok=True)
        with open(os.path.join(fake_root, 'flask_backend', 'app.py'), 'w', encoding='utf-8') as f:
            f.write('# fixture\n')

        print('\n══ B. 四項驗證：全過的那條路 ' + '═' * 36)
        stage = os.path.join(tmp, 'stage')
        z = bk.build(db, fake_root, 'abc1234', 'HTTP 200（夾具）', stage)
        ck('B-1 備份檔建得出來且非零', os.path.isfile(z) and os.path.getsize(z) > 0,
           '%s（%d bytes）' % (os.path.basename(z), os.path.getsize(z)))
        placed = bk.distribute(z)
        ck('B-2 三地都複製到了', len([p for _, p, _ in placed if p]) == 3,
           '；'.join('%s=%s' % (l, bool(p)) for l, p, _ in placed))
        ok, checks = bk.verify(placed, online)
        for no, name, cok, detail in checks:
            ck('B-3%s %s' % (no, name), cok, detail[:110])
        ck('B-4 ★四項全過 → verify 回 True', ok, '四項：%s' % [c[2] for c in checks])
        base_verify = RF.observations(vrows(ok, checks))

        print('\n══ C. 紅向④：三地少一地仍判成功 → 必紅 ' + '═' * 26)
        gone = [p for l, p, _ in placed if l == 'Acer'][0]
        keep = gone + '.bak'
        shutil.move(gone, keep)
        mech4 = None if not os.path.isfile(gone) else '破壞沒下成功:Acer 那份還在'
        placed_missing = [(l, (p if os.path.isfile(p or '') else None), '')
                          for l, p, _ in placed]
        ok4, checks4 = bk.verify(placed_missing, online)
        c1 = [c for c in checks4 if c[0] == '①'][0]
        c4 = [c for c in checks4 if c[0] == '④'][0]
        ck('C-1 ★少一地 → 第①項（三地存在）判紅', not c1[2], c1[3][:110])
        ck('C-2 ★少一地 → 第④項（sha256 三地一致）判紅', not c4[2], c4[3][:110])
        ck('C-3 ★★整體 verify 回 False（＝「少一地仍判成功」這件事做不到）', not ok4)
        judge('紅④ 三地少一地(Acer 那份移走)', ('①', '④', 'verify'), base_verify, vrows(ok4, checks4), mech4)
        shutil.move(keep, gone)
        ok4b, _ = bk.verify(placed, online)
        ck('C-4 ★還原那一地後又回綠（證明剛剛的紅是「少一地」造成，不是別的）', ok4b)

        print('\n══ D. 紅向①：備份驗證任一失敗仍繼續 → 必紅 ' + '═' * 22)
        # 把「中樞機」那份的內容改掉一個位元組 → ②可解壓／④sha256 應該紅。
        hub = [p for l, p, _ in placed if l == '中樞機'][0]
        sha_hub0 = bk.sha256_file(hub)
        with open(hub, 'r+b') as f:
            f.seek(os.path.getsize(hub) // 2)
            b = f.read(1)
            f.seek(os.path.getsize(hub) // 2)
            f.write(bytes([b[0] ^ 0xFF]))
        okD, checksD = bk.verify(placed, online)
        judge('紅① 前半 中樞機那份改一個位元組', ('④', 'verify'), base_verify, vrows(okD, checksD),
              None if bk.sha256_file(hub) != sha_hub0 else '破壞沒下成功:sha256 沒變')
        c2 = [c for c in checksD if c[0] == '②'][0]
        c4d = [c for c in checksD if c[0] == '④'][0]
        ck('D-1 ★內容被動一個位元組 → 第④項 sha256 判紅', not c4d[2], c4d[3][:110])
        ck('D-2 ★整體 verify 回 False', not okD,
           '四項：%s' % [c[2] for c in checksD])
        ck('D-3 ②可解壓的實得（zip CRC 可能自己就抓到）', True,
           '②=%s　%s' % (c2[2], c2[3][:80]))

        # ★真正的紅向①：verify 紅了，run_all **必須停在 ② 且不進 ③**。
        import _deploy_129 as dp
        a = types.SimpleNamespace(root=fake_root, db=db, remote='x', branch='release',
                                  port=5799, dry_run=False, simulate_fail='backup',
                                  log=os.path.join(tmp, 'd.log'))
        d = dp.Deploy(a)
        d.r['pre'] = online
        d.r['anchor'] = 'a' * 40
        called = []
        for nm in ('detect', 'deps', 'verify_import', 'set_remote', 'stop_before_swap',
                   'bridge', 'install_spec', 'first_update', 'smoke', 'integrity', 'clean_junk',
                   'install_rollback'):
            setattr(d, nm, (lambda n: (lambda *_a, **_k: (called.append(n), True)[1]))(nm))
        d.preflight = lambda: True
        d.restore = lambda reason: called.append('restore') or True
        r = safe_run(d, 'D')
        RED_RUN = [('紅① 後半 備份驗證未過(simulate_fail=backup)仍繼續', None if a.simulate_fail == 'backup' else '破壞沒下成功:simulate_fail 不是 backup', r, called)]
        ck('D-4 ★★備份未過 → run_all 回 ok=False（不繼續）', not r['ok'], 'stage=%s' % r['stage'])
        ck('D-5 ★★備份未過 → ③停服務**根本沒被叫到**（「仍繼續」做不到）',
           'stop_before_swap' not in called, '被叫到的步驟：%s' % called)
        ck('D-6 ★備份未過**不還原**（還沒動任何東西，還原本身才是多餘的動作）',
           'restore' not in called, '被叫到的步驟：%s' % called)

        print('\n══ E. 紅向②：migration 失敗未自動還原 → 必紅 ' + '═' * 20)
        d2 = dp.Deploy(types.SimpleNamespace(**dict(vars(a), simulate_fail=None)))
        d2.r['pre'] = online
        d2.r['anchor'] = 'a' * 40
        called2 = []
        for nm in ('detect', 'deps', 'verify_import', 'set_remote', 'stop_before_swap',
                   'bridge', 'install_spec', 'smoke', 'integrity', 'clean_junk', 'install_rollback',
                   'multisite_backup'):
            setattr(d2, nm, (lambda n: (lambda *_a, **_k: (called2.append(n), True)[1]))(nm))
        d2.preflight = lambda: True
        d2.first_update = lambda: (called2.append('first_update'),
                                   d2.fail('first_update', '6. 首次更新鏈', '（演練）migrate 失敗'))[1]
        d2.restore = lambda reason: (called2.append('restore'), True)[1]
        try:
            mocked(d2, 'first_update')
            mech2 = None
        except RF.RedInvalid as ex:
            mech2 = str(ex)
        r2 = safe_run(d2, 'E')
        RED_RUN.append(('紅② migration(first_update)失敗', mech2, r2, called2))
        ck('E-1 ★★migration 失敗 → restore **真的被叫到**', 'restore' in called2,
           '被叫到的步驟：%s' % called2)
        ck('E-2 ★migration 失敗 → run_all 回 ok=False', not r2['ok'], 'stage=%s' % r2['stage'])
        ck('E-3 ★migration 失敗 → ⑦冒煙／⑧完整性**不得被叫到**（不試著往下修）',
           'smoke' not in called2 and 'integrity' not in called2, '被叫到的步驟：%s' % called2)

        print('\n══ F. 紅向③：冒煙未過仍完成安裝 → 必紅 ' + '═' * 25)
        d3 = dp.Deploy(types.SimpleNamespace(**dict(vars(a), simulate_fail=None)))
        d3.r['pre'] = online
        d3.r['anchor'] = 'a' * 40
        called3 = []
        for nm in ('detect', 'deps', 'verify_import', 'set_remote', 'stop_before_swap',
                   'bridge', 'install_spec', 'first_update', 'integrity', 'clean_junk', 'install_rollback',
                   'multisite_backup'):
            setattr(d3, nm, (lambda n: (lambda *_a, **_k: (called3.append(n), True)[1]))(nm))
        d3.preflight = lambda: True
        d3.smoke = lambda: (called3.append('smoke'),
                            d3.fail('smoke', '⑦ 冒煙五條', '（演練）冒煙未過'))[1]
        d3.restore = lambda reason: (called3.append('restore'), True)[1]
        try:
            mocked(d3, 'smoke')
            mech3 = None
        except RF.RedInvalid as ex:
            mech3 = str(ex)
        r3 = safe_run(d3, 'F')
        RED_RUN.append(('紅③ 冒煙(smoke)未過', mech3, r3, called3))
        ck('F-1 ★★冒煙未過 → run_all 回 ok=False（「仍完成安裝」做不到）', not r3['ok'],
           'stage=%s' % r3['stage'])
        ck('F-2 ★★冒煙未過 → restore 真的被叫到', 'restore' in called3,
           '被叫到的步驟：%s' % called3)
        ck('F-3 ★冒煙未過 → ⑧完整性不得被叫到', 'integrity' not in called3,
           '被叫到的步驟：%s' % called3)

        print('\n══ G. 前提自證：全綠那條路真的走得完（否則 D~F 是空測）' + '═' * 8)
        d4 = dp.Deploy(types.SimpleNamespace(**dict(vars(a), simulate_fail=None)))
        d4.r['pre'] = online
        d4.r['anchor'] = 'a' * 40
        called4 = []
        for nm in ('detect', 'deps', 'verify_import', 'set_remote', 'stop_before_swap',
                   'bridge', 'install_spec', 'first_update', 'smoke', 'integrity', 'clean_junk',
                   'install_rollback', 'multisite_backup'):
            setattr(d4, nm, (lambda n: (lambda *_a, **_k: (called4.append(n), True)[1]))(nm))
        d4.preflight = lambda: True
        d4.restore = lambda reason: (called4.append('restore'), True)[1]
        d4.verify_update_button = lambda: True
        r4 = safe_run(d4, 'G')
        ck('G-1 ★全綠時 run_all 回 ok=True', r4['ok'] is True, 'stage=%s' % r4['stage'])
        ck('G-2 ★全綠時 restore **不**被叫到', 'restore' not in called4)
        want = ['multisite_backup', 'detect', 'deps', 'verify_import',
                'stop_before_swap', 'bridge', 'install_spec', 'first_update', 'smoke', 'integrity']
        ck('G-3 ★★八步順序正確（②備份→③停服務→④換碼→⑤⑥→⑦冒煙→⑧完整性）',
           [c for c in called4 if c in want] == want, '實得：%s' % called4)

        # 紅向框架:run_all 的觀測值 = (ok, stage, 被叫到的步驟);基準 = G 全綠那條路
        def run_rows(rr, cl):
            return [] if rr.get('_int') else [('run_all', rr['ok'], (rr['ok'], rr['stage'], cl))]
        base_run = RF.observations(run_rows(r4, called4))
        for nm_, mech_, rr_, cl_ in RED_RUN:
            judge(nm_, 'run_all', base_run, run_rows(rr_, cl_), mech_)

        print('\n══ H. rollback：找不到／三地不一致時的行為 ' + '═' * 22)
        # ★D 段是故意把「中樞機」那份改壞的，它到這裡還壞著。
        #   H-2 要驗的是「三地一致時找得到」→ **前提必須先成立**，否則 H-2 會被 D 段的
        #   殘留弄紅，而那個紅講的是我沒收拾，不是產品壞（＝紅得沒有資訊）。
        shutil.copy2(z, hub)
        ck('H-0 ★前提回復：三地重新一致（D 段的破壞已收拾）',
           len(set(bk.sha256_file(p) for _, p, _ in placed if p)) == 1,
           '三地 sha256 = %s' % bk.sha256_file(hub)[:16])
        import _rollback_129 as rb
        p, why = rb.find_backup('atlas_129_不存在的檔.zip')
        ck('H-1 ★找不到備份 → 回 None 並講清楚三地在哪', p is None and 'atlas_129_' in why,
           why[:110])
        p2, why2 = rb.find_backup(os.path.basename(z))
        ck('H-2 三地一致時找得到', bool(p2), why2[:110])
        sha_h0 = bk.sha256_file(hub)
        # 弄成不一致 → 必須停下來問人，不自己挑一個
        with open(hub, 'ab') as f:
            f.write(b'\x00')
        p3, why3 = rb.find_backup(os.path.basename(z))
        judge('紅 H 三地 sha256 不一致仍自己挑一份', 'find', RF.observations([('find', bool(p2), (p2, why2))]),
              [('find', p3 is not None, (p3, why3))],
              None if bk.sha256_file(hub) != sha_h0 else '破壞沒下成功:中樞機那份 sha256 沒變')
        ck('H-3 ★★三地 sha256 不一致 → **停下來問人，不自己挑一個**',
           p3 is None and '不一致' in why3, why3[:130])

        print('\n' + '=' * 70)
        print('%s  %d 綠 / %d 紅' % ('[OK]' if NG[0] == 0 else '[X] ', OK[0], NG[0]))
        print('紅向框架:' + RF.summary(VERDICTS))
        print('環境：機器 B NB-JIM／python %s／基材 recon 隔離複本（未碰 5000 本尊、正式庫、真 129）'
              % '.'.join(str(x) for x in sys.version_info[:3]))
        return 0 if NG[0] == 0 else 1
    finally:
        bk.SITE_LOCAL, bk.SITE_HUB, bk.SITE_ACER = old_sites
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
