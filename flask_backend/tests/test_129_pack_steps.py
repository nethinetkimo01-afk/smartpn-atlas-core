# -*- coding: utf-8 -*-
"""守衛：**雙擊包真正走過的步驟**（129_CUTOVER_PLAN 第二部八步）。

★這支為什麼存在（2026-08-07 實得的真事故）：
  八步原本只接在 `_deploy_129.Deploy.run_all`，而現場雙擊走的是
  `_pack_main.Pack.run_all` —— 它**覆寫**了 `run_all` 並自己抄了一份步驟表。
  結果 ②多地備份／③停服務／⑦冒煙／⑧完整性在**真正的安裝路徑上是死碼**，
  而 `test_deploy_129_pack_drill.py` 照樣跑出 **87/87 全綠**。

  ★這件事的形狀值得記住：**演練沒有錯，它只是沒在數這個。**
    87 條斷言驗的是「裝完之後系統對不對」，沒有一條在問「安裝走過哪幾步」。
    ∴ 一個步驟被整個拿掉，87 條沒有一條會變色。
  → 本支補的就是那條缺口：**數 Pack 真的呼叫了哪些步驟，以及順序。**

環境（R21）：機器 B `NB-JIM`／python 3.14.6／純結構層，不起服務、不碰 DB、不碰任何埠。
"""

import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PACK = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACK)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import _deploy_129 as dep          # noqa: E402
import _pack_main as pm            # noqa: E402
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF              # noqa: E402  紅向框架(第十六項第 1 件)
VERDICTS = []

OK = [0]
NG = [0]

# 八步裡**跑在回滾範圍內**的那幾步（＝ core_sequence 應該有的東西）。
# ★2026-10-17 紅向修理:合約改了 —— set_remote 隨「安裝主鏈去 git 化」拿掉(C-1487 a36595a;規格
#   DC\2_指令\工單_20261015_安裝目標路徑與開機自啟_129實戰缺陷.md:179「不得呼叫 git、不得讀 GitHub 網址」),
#   install_spec 隨「安裝鏈必須處理規格來源」加入(C-1489 28140bd;同檔 :145-147 三之一)。
WANT_CORE = ['detect', 'deps', 'verify_import',
             'stop_before_swap', 'bridge', 'install_spec', 'first_update', 'smoke', 'integrity']
# 現場雙擊那條路必須完整走到的（②在 core 之前、還原入口在之後）。
WANT_PACK = ['multisite_backup'] + WANT_CORE + ['install_rollback']


def ck(name, cond, detail=''):
    (OK if cond else NG)[0] += 1
    print('  %s %s%s' % ('[OK]' if cond else '[X] ', name, ('　— %s' % detail) if detail else ''))
    return bool(cond)


def build(cls, tmproot, fail_on=None):
    """造一個把所有步驟換成記帳樁的實例，跑 run_all，回傳 (呼叫序列, 結果)。"""
    a = types.SimpleNamespace(root=tmproot, db=os.path.join(tmproot, 'x.db'), remote='x',
                              branch='release', port=5799, dry_run=False,
                              simulate_fail=None, log=os.path.join(tmproot, 'x.log'))
    d = cls(a)
    d.r['pre'] = {'ie_process_rows': 1, 'actual_headers': 1, 'actual_sum': 1.0, 'table_count': 1}
    d.r['anchor'] = 'a' * 40
    called = []
    # ★收尾的 scan_autostart / register_autostart 會碰真 Windows 排程器、install_spec 會 setx /M —— 一律換成記帳樁
    names = set(WANT_PACK) | {'clean_junk', 'cred_selfcheck', 'register_backup_schtask',
                              'register_nightly_schtask', 'verify_update_button',
                              'scan_autostart', 'register_autostart', 'install_spec'}
    for nm in names:
        if not hasattr(d, nm):
            continue
        if nm == fail_on:
            setattr(d, nm, (lambda n: (lambda *_a, **_k: (called.append(n),
                                                          d.fail(n, n, '（測試）強制失敗'))[1]))(nm))
        else:
            setattr(d, nm, (lambda n: (lambda *_a, **_k: (called.append(n), True)[1]))(nm))
    d.preflight = lambda: True
    d.restore = lambda reason: (called.append('restore'), True)[1]
    for nm in ('scan_autostart', 'register_autostart', 'register_backup_schtask', 'install_spec'):
        if hasattr(type(d), nm) and getattr(d, nm) is getattr(type(d), nm, None):
            raise RF.RedInvalid('會碰真系統的步驟 %s 沒被換成記帳樁' % nm)
    return called, d.run_all()


def main():
    import tempfile
    tmp = tempfile.mkdtemp(prefix='t129steps_')

    print('\n══ A. 單一表述：兩支 run_all 吃同一份步驟表 ' + '═' * 22)
    ck('A-1 `Deploy.core_sequence` 存在（八步的唯一權威表述）',
       hasattr(dep.Deploy, 'core_sequence'))
    ck('A-2 ★`Pack` **沒有**自己再定義一份 core_sequence（有＝又分叉了）',
       'core_sequence' not in vars(pm.Pack),
       'Pack 自己定義的成員：%s' % sorted(k for k in vars(pm.Pack) if not k.startswith('__')))
    inst = dep.Deploy(types.SimpleNamespace(
        root=tmp, db=os.path.join(tmp, 'x.db'), remote='x', branch='release', port=5799,
        dry_run=False, simulate_fail=None, log=os.path.join(tmp, 'x.log')))
    got = [f.__name__ for f in inst.core_sequence()]
    ck('A-3 ★core_sequence 的內容與順序 == 八步規格', got == WANT_CORE, '實得：%s' % got)

    print('\n══ B. ★★現場雙擊那條路（Pack.run_all）真的走過八步 ' + '═' * 14)
    try:
        called, r = build(pm.Pack, tmp)
    except Exception as ex:          # 紅向框架:中斷 = 沒有基準(記紅,不讓整支崩掉)
        ck('B-0 Pack.run_all 跑完沒中斷', False, repr(ex)[:200])
        called, r = [], {'ok': None, 'stage': '中斷', '_int': True}
    ck('B-1 全綠時 Pack.run_all 回 ok=True', r['ok'] is True, 'stage=%s' % r['stage'])
    seq = [c for c in called if c in WANT_PACK]
    base_obs = RF.observations([] if r.get('_int') else [('B-5', seq == WANT_PACK, (seq, r['ok']))])
    ck('B-2 ★★②多地備份**真的被叫到**（原事故：它在這條路上是死碼）',
       'multisite_backup' in called, '呼叫序列：%s' % called)
    for nm, label in (('stop_before_swap', '③停服務'), ('bridge', '④換碼'),
                      ('first_update', '⑤migration＋⑥起服務'), ('smoke', '⑦冒煙五條'),
                      ('integrity', '⑧資料完整性')):
        ck('B-3 %s（%s）被叫到' % (label, nm), nm in called)
    ck('B-4 ★還原入口安裝（install_rollback）被叫到', 'install_rollback' in called)
    ck('B-5 ★★順序正確：②在③之前、⑦⑧在⑤⑥之後', seq == WANT_PACK, '實得：%s' % seq)

    print('\n══ C. ★紅向：把 Pack 改回「自己抄一份舊步驟表」→ 必紅 ' + '═' * 10)
    # ★真的把產品碼那條保護拿掉（＝退回事故當天的寫法），看斷言會不會紅。
    #   不是寫一個一定會紅的 assert —— 那只證明 assert 能用。
    orig = pm.Pack.run_all
    # ★2026-10-17 紅向修理:原本整個換成測試自寫的 legacy_run_all(被測 Pack.run_all 一行都沒跑 = 恆等式)。
    #   改成破壞產品碼 Pack.run_all 本體(錨點恰好一次):②多地備份那一行拿掉、步驟表從 core_sequence()
    #   改回「子類自己抄一份、沒有③⑦⑧」(= 事故當天寫法),其餘照真的跑。
    import inspect
    import textwrap
    mech = None
    try:
        _src = textwrap.dedent(inspect.getsource(orig))
        _src = RF.replace_once(_src, '    if not self.multisite_backup():',
                               '    if not True:   # 紅向:②多地備份拿掉')
        _src = RF.replace_once(_src, '    for fn in self.core_sequence():',
                               '    for fn in (self.detect, self.deps, self.verify_import, self.bridge, self.first_update):   # 紅向:自己抄一份舊步驟表')
        _ns = dict(pm.__dict__)
        exec(compile(_src, pm.__file__, 'exec'), _ns)
        pm.Pack.run_all = _ns['run_all']
        if pm.Pack.run_all is orig:
            mech = 'Pack.run_all 沒被換掉'
    except RF.RedInvalid as ex:
        mech = str(ex)
    try:
        try:
            called_bad, r_bad = build(pm.Pack, tmp)
        except Exception as ex:      # 紅向框架:中斷 = 該輪沒有觀測值(記紅,不讓整支崩掉)
            ck('C-0 紅向那一輪跑完沒中斷', False, repr(ex)[:200])
            called_bad, r_bad = [], {'ok': 'INTERRUPTED', 'stage': '中斷', '_int': True}
        seq_bad0 = [c for c in called_bad if c in WANT_PACK]
        red_rows = [] if (r_bad.get('_int') or mech) else [('B-5', seq_bad0 == WANT_PACK, (seq_bad0, r_bad['ok']))]
        v = RF.judge('C 把 Pack.run_all 改回自己抄一份舊步驟表(改產品碼本體)', 'B-5', base_obs, red_rows, mech)
        VERDICTS.append(v)
        print('  ' + v.line())
        ck('紅向框架判有效:C 把 Pack 改回自己抄一份舊步驟表', v.counted, v.why)
        ck('C-1 ★退回舊寫法後：②多地備份**真的不見了**（前提自證：紅得有原因）',
           'multisite_backup' not in called_bad, '呼叫序列：%s' % called_bad)
        seq_bad = [c for c in called_bad if c in WANT_PACK]
        ck('C-2 ★★B-5 的那條斷言在舊寫法下**會紅**（＝它真的在守東西）',
           seq_bad != WANT_PACK, '實得：%s' % seq_bad)
        ck('C-3 ★舊寫法下 ⑦冒煙／⑧完整性也不見了',
           'smoke' not in called_bad and 'integrity' not in called_bad)
        ck('C-4 ★舊寫法**照樣回 ok=True**（這就是它當初沒被抓到的原因）', r_bad['ok'],
           'stage=%s —— 綠燈與事實脫鉤，正是本支要補的缺口' % r_bad['stage'])
    finally:
        pm.Pack.run_all = orig
    called_back, r_back = build(pm.Pack, tmp)
    ck('C-5 ★還原產品碼後又回綠（證明 C 段的紅是「拿掉保護」造成，不是別的）',
       [c for c in called_back if c in WANT_PACK] == WANT_PACK)

    print('\n══ D. 失敗即還原：②不還原、②之後才還原 ' + '═' * 22)
    c1, r1 = build(pm.Pack, tmp, fail_on='multisite_backup')
    ck('D-1 ★②失敗 → 不還原（還沒動任何東西）', 'restore' not in c1, '序列：%s' % c1)
    ck('D-2 ★②失敗 → 不進③停服務', 'stop_before_swap' not in c1)
    ck('D-3 ②失敗 → ok=False', not r1['ok'], 'stage=%s' % r1['stage'])
    for nm, label in (('stop_before_swap', '③停服務'), ('first_update', '⑤migration'),
                      ('smoke', '⑦冒煙')):
        c2, r2 = build(pm.Pack, tmp, fail_on=nm)
        ck('D-4 %s 失敗 → **自動還原**且 ok=False' % label,
           'restore' in c2 and not r2['ok'], '序列：%s' % c2)

    print('\n' + '=' * 70)
    print('%s  %d 綠 / %d 紅' % ('[OK]' if NG[0] == 0 else '[X] ', OK[0], NG[0]))
    print('環境：機器 B NB-JIM／python %s／純結構層（不起服務、不碰 DB、不碰埠）'
          % '.'.join(str(x) for x in sys.version_info[:3]))
    return 0 if NG[0] == 0 else 1


if __name__ == '__main__':
    try:
        rc = main()
    finally:
        print('紅向框架:' + RF.summary(VERDICTS))   # 中途崩掉也印(紅向判定已在崩之前做完)
    sys.exit(rc)
