# -*- coding: utf-8 -*-
"""sched_guard.py — 工作排程只能【逐名白名單】建/刪/停(規格書修正單_20261013_排程白名單與演練逐步快照_C1458;工單 20261013 第二項)。

為什麼有這一支(不是潔癖):129 上有 Jim 自己的排程(`SMARTPN_AUTO_RUN`、`SMARTPN_QUEUE_RESUME` …)。若本系統任何安裝/收尾/演練程式碼
用【前綴/通配/contains/正則/列出全部再用字串判斷過濾】去刪或停排程,上線那天就會靜默刪掉 Jim 的東西。Windows 排程名比對不分大小寫,
`SMARTPN` 前綴會同時命中 `SmartPN Flask Server` 與 `SMARTPN_AUTO_RUN`。

規則(C-1458 裁定二、三):
  一 本系統自己註冊的排程名,逐名寫成【一個】常數 `OWN_TASKS`(本檔就是那一份;安裝端、演練清理端、各支 .bat 都用它,不得各寫一份)。
  二 刪/停(`/delete`、`/Change /DISABLE`)之前:名稱必須【逐字等於】白名單某一項(比對不分大小寫,但絕不做前綴/包含/正則),
     並且【註冊紀錄(ledger)裡有這個名稱是本系統建的】;兩者缺一 ⇒ 不動它,回報 `refused`,並照 ⑨ 第 6 條報出來(不靜默)。
  三 建(`/create`)也只准白名單內的名;建成功就寫紀錄。
  四 每一次建/刪/停/拒絕都寫一行稽核(audit)——演練逐步快照靠它判斷「這一步本程式有沒有動過排程」。
紀錄檔:環境變數 `ATLAS_SCHED_LEDGER`(演練設)或預設 `flask_backend/data/sched_ledger.jsonl`;每行一筆 JSON:{t, action, name, who, ok, note}。
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# ★唯一一份:本系統自己註冊的排程名(逐名)。新增一個排程 = 在這裡加一行並說明誰建的;不准在別處再寫一份。
OWN_TASKS = (
    'SmartPN 每晚自動更新',          # flask_backend/nightly_update.py  NIGHTLY_TASK_NAME 預設(D-48 每晚更新,ie5 互動權杖)
    'Atlas 每日備份',                # deploy_129/_pack_main.py          BACKUP_TASK_NAME 預設
    'Atlas 開機自啟',                # deploy_129/_pack_main.py          AUTOSTART_TASK_NAME 預設(2026-10-15 第三項:SYSTEM/開機時 → boot.py run)
    'atlas_pack_drill_autostart',    # 演練用(非管理員 seam,一次性觸發)
    'atlas_pack_drill_second_install',   # 演練用(第二套安裝劇本:指向假第二套的開機排程)
    'SmartPN Flask Server',          # flask_backend/setup_task.bat      開機自啟(ONSTART)
    'Atlas_Morning_Sync',            # nightly/morning_sync.py           每天 08:00 同步
    'Atlas_Nightly_2000',            # nightly/setup_scheduler.bat
    'Atlas_Nightly_2300',            # nightly/setup_scheduler.bat
    'SmartPN IE Server',             # tools/install_pack/install_129.py 新機安裝
    'SmartPN IE Daily Backup',       # tools/install_pack/install_129.py
    'SmartPN IE Probe',              # tools/install_pack/field_report.py 一次性探針(用完刪)
    'SmartPN Checkup Test',          # tools/install_pack/field_checkup.py 拋棄式
    'SmartPN Checkup Probe',         # tools/install_pack/field_checkup.py 一次性 SYSTEM 探針
    'atlas_pack_drill_nightly',      # test_deploy_129_pack_drill.py 演練用
    'atlas_pack_drill_backup',       # test_deploy_129_pack_drill.py 演練用
    'atlas_pack_drill_itprobe',      # test_deploy_129_pack_drill.py 演練用(派工探針)
    'atlas_deploy_drill_nightly',    # test_deploy_129_drill.py 舊演練
    'atlas_deploy_drill_backup',     # test_deploy_129_drill.py 舊演練
    'atlas_deploy_drill_itprobe',    # test_deploy_129_drill.py 舊演練(派工探針)
    'atlas_update_single_channel_test',   # test_update_single_channel.py
    'atlas_qc3_probe',               # _qc3_schtasks_rc_probe.py 一次性探針
    'atlas_qc4_probe',               # _qc4_redproof_taskname.py 一次性探針
)

# 接管【舊版】用的白名單(takeover.py):舊版在 129 上已知的排程名,逐名。舊版其它排程(即使內容指向舊程式資料夾)一律【不動並報出來】。
OLD_SYSTEM_TASKS = (
    'SmartPN Flask Server',
)


class SchedRefused(Exception):
    pass


def _key(name):
    return (name or '').strip().lstrip('\\').casefold()


def in_whitelist(name, names=None):
    """逐字(不分大小寫)等於白名單某一項。★沒有前綴、沒有包含、沒有正則。"""
    k = _key(name)
    return bool(k) and k in {_key(x) for x in (names if names is not None else OWN_TASKS)}


def ledger_path():
    return os.environ.get('ATLAS_SCHED_LEDGER') or os.path.join(HERE, 'data', 'sched_ledger.jsonl')


def _write(rec):
    p = ledger_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    except Exception as e:                       # 寫不進紀錄 ⇒ 大聲說(不吞),但不讓呼叫端因此崩
        sys.stderr.write('[sched_guard] 寫不進紀錄檔 %s:%s\n' % (p, e))


def audit(action, name, who='', ok=True, note=''):
    _write({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'ts': time.time(), 'action': action, 'name': name, 'who': who, 'ok': bool(ok), 'note': note})


def read_ledger():
    out = []
    try:
        with open(ledger_path(), encoding='utf-8') as f:
            for ln in f:
                ln = ln.strip()
                if ln:
                    try:
                        out.append(json.loads(ln))
                    except ValueError:
                        pass
    except OSError:
        pass
    return out


def registered_by_us(name):
    """註冊紀錄裡有沒有這個名稱是本系統【建成功】的(且之後沒被刪掉)。"""
    k = _key(name)
    state = False
    for r in read_ledger():
        if _key(r.get('name')) != k:
            continue
        if r.get('action') == 'create' and r.get('ok'):
            state = True
        elif r.get('action') == 'delete' and r.get('ok'):
            state = False
    return state


def _arg(argv, flag):
    low = [str(a).lower() for a in argv]
    if flag.lower() in low:
        i = low.index(flag.lower())
        if i + 1 < len(argv):
            return str(argv[i + 1])
    return ''


def create_task(run, argv, who='', say=None):
    """建排程。`argv` 是完整的 schtasks 指令(list,含 'schtasks' 與 '/create' 與 '/tn <名>')。名稱不在白名單 ⇒ 不建、回 refused。
    回 (CompletedProcess 或 None, refused:bool, msg)。成功建好寫紀錄。"""
    name = _arg(argv, '/tn')
    if not in_whitelist(name):
        msg = '排程「%s」不在本系統白名單內,不建立(要新增排程請先把名稱逐名加進 sched_guard.OWN_TASKS)' % name
        audit('create', name, who, False, 'refused: ' + msg)
        (say or (lambda m: sys.stderr.write(m + '\n')))('[排程白名單] ' + msg)
        return None, True, msg
    r = run(argv)
    audit('create', name, who, getattr(r, 'returncode', 1) == 0, 'rc=%s' % getattr(r, 'returncode', '?'))
    return r, False, ''


def _guarded(action, run, name, argv, who, say, names=None, require_ledger=True):
    if not in_whitelist(name, names):
        msg = '排程「%s」不在白名單內,★不動它(%s 被拒絕)' % (name, action)
        audit(action, name, who, False, 'refused: not in whitelist')
        (say or (lambda m: sys.stderr.write(m + '\n')))('[排程白名單] ' + msg)
        return None, True, msg
    if require_ledger and not registered_by_us(name):
        msg = '排程「%s」在白名單內,但【註冊紀錄】沒有它是本系統建的(可能是別人建的同名排程,或紀錄遺失),★不動它(%s 被拒絕)' % (name, action)
        audit(action, name, who, False, 'refused: not in ledger')
        (say or (lambda m: sys.stderr.write(m + '\n')))('[排程白名單] ' + msg)
        return None, True, msg
    r = run(argv)
    ok = getattr(r, 'returncode', 1) == 0
    audit(action, name, who, ok, 'rc=%s' % getattr(r, 'returncode', '?'))
    return r, False, ''


def delete_task(run, name, who='', say=None, schtasks='schtasks', names=None, require_ledger=True):
    return _guarded('delete', run, name, [schtasks, '/delete', '/tn', name, '/f'], who, say, names, require_ledger)


def disable_task(run, name, who='', say=None, schtasks='schtasks', names=None, require_ledger=True):
    return _guarded('disable', run, name, [schtasks, '/Change', '/TN', name, '/DISABLE'], who, say, names, require_ledger)


def record_create(name, who='', ok=True, note=''):
    """給走 /XML 建立、不方便包 create_task 的呼叫端:建成功後自己補一筆註冊紀錄(名稱仍必須在白名單)。"""
    if not in_whitelist(name):
        audit('create', name, who, False, 'refused: not in whitelist (record_create)')
        raise SchedRefused('排程「%s」不在白名單內' % name)
    audit('create', name, who, ok, note)


def _cli(argv):
    """給 .bat 用:python sched_guard.py delete <名> | record-create <名>"""
    try:                                    # cp950 主控台印到無法編碼的字會炸(實得:schtasks 輸出被當 utf-8 解成 U+FFFD)
        sys.stdout.reconfigure(errors='replace')
    except Exception:
        pass
    if len(argv) >= 2 and argv[0] == 'delete':
        r, refused, msg = delete_task(lambda a: subprocess.run(a, capture_output=True, encoding='utf-8', errors='replace'), argv[1], who='cli')
        print(msg if refused else ((r.stdout or r.stderr or '').strip()))
        return 3 if refused else r.returncode
    if len(argv) >= 2 and argv[0] == 'record-create':
        record_create(argv[1], who='cli')
        return 0
    print('用法:sched_guard.py delete <排程名> | record-create <排程名>')
    return 2


if __name__ == '__main__':
    sys.exit(_cli(sys.argv[1:]))
