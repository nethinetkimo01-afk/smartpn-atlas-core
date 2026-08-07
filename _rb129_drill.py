# -*- coding: utf-8 -*-
"""rollback **實際演練**（`129_CUTOVER_PLAN.md` 第三部：「必須事先演練過，不是寫好放著」）。

演練環境（R21：換環境視同未測 —— 這份綠只對這個環境有效）：
  機器 B `NB-JIM`／python 3.14.6。
  **129 鏡像** ＝ `D:\\smartpn-secrets\\sandbox\\me129_sandbox.db`（82 MB，中樞機上的 129 快照），
  以 `mode=ro` ＋ backup API 取隔離複本，**來源零寫入**。
  三個備份地全部注入 `D:\\smartpn-secrets\\rb_drill\\`（repo 外，D-01）。
  **未碰 5000 本尊、未碰正式庫、未碰真 129、未起任何服務**（`--no-start`）。

演練要證明的是**一件事**：**真的還原一次，而且筆數對得上。**
∴ 中段會**真的把鏡像庫弄壞**（刪掉一批 `ie_process` 列）——
  不弄壞就還原，還原前後筆數本來就一樣，那種「綠」什麼都沒證明。
"""

import os
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.join(ROOT, 'deploy_129')
sys.path.insert(0, PACK)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import _backup_129 as bk        # noqa: E402

DRILL = os.environ.get('ATLAS_RB_DRILL_DIR') or r'D:\smartpn-secrets\rb_drill'
MIRROR = os.environ.get('ATLAS_ME129_MIRROR') or r'D:\smartpn-secrets\sandbox\me129_sandbox.db'

OK = [0]
NG = [0]
LOG = []


def emit(s=''):
    LOG.append(s)
    try:
        print(s)
    except Exception:
        print(str(s).encode('utf-8', 'replace').decode('utf-8', 'replace'))


def ck(name, cond, detail=''):
    (OK if cond else NG)[0] += 1
    emit('  %s %s%s' % ('[OK]' if cond else '[X] ', name, ('　— %s' % detail) if detail else ''))
    return bool(cond)


def main():
    emit('=' * 74)
    emit('rollback 實際演練 —— 129_CUTOVER_PLAN 第三部')
    emit('時間：%s（機器 B NB-JIM，本機時鐘）' % datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    emit('=' * 74)

    if not os.path.isfile(MIRROR):
        ck('0 129 鏡像存在', False, MIRROR)
        return 2

    shutil.rmtree(DRILL, ignore_errors=True)
    repo = os.path.join(DRILL, 'repo')
    fb = os.path.join(repo, 'flask_backend')
    os.makedirs(os.path.join(fb, 'data'), exist_ok=True)
    db = os.path.join(fb, 'data', 'atlas.db')

    # ── 0. 從 129 鏡像取隔離複本（來源零寫入）──
    src_mt, src_sz = os.path.getmtime(MIRROR), os.path.getsize(MIRROR)
    s = sqlite3.connect('file:' + MIRROR.replace('\\', '/') + '?mode=ro', uri=True)
    try:
        d = sqlite3.connect(db)
        try:
            s.backup(d)
        finally:
            d.close()
    finally:
        s.close()
    with open(os.path.join(fb, 'app.py'), 'w', encoding='utf-8') as f:
        f.write('# drill fixture — 只為了讓 flask_backend/ 有東西可備份與還原\n')
    ck('0-1 從 129 鏡像取到隔離複本', os.path.isfile(db), '%.1f MB' % (os.path.getsize(db) / 1e6))
    ck('0-2 ★來源零寫入（mtime／size 前後未變）',
       os.path.getmtime(MIRROR) == src_mt and os.path.getsize(MIRROR) == src_sz,
       'mtime=%s size=%s' % (src_mt, src_sz))

    before = bk.db_counts(db)
    ck('0-3 ★前提自證：鏡像複本讀得到 ie_process', before['ie_process_rows'] not in (None, 0),
       'ie_process=%s　actual-header=%s　Σ=%r'
       % (before['ie_process_rows'], before['actual_headers'], before['actual_sum']))

    # ── 1. 三地備份 ＋ 四項驗證 ──
    bk.SITE_LOCAL = os.path.join(DRILL, 'site_129local')
    bk.SITE_HUB = os.path.join(DRILL, 'site_hub')
    bk.SITE_ACER = os.path.join(DRILL, 'site_acer')
    emit('')
    emit('── 1. 多地備份 ＋ 四項驗證 ' + '─' * 45)
    # ★把 `_backup_129` 的輸出接進本檔的 LOG —— 否則演練紀錄裡只剩「①②③④=True」四個字，
    #   而**中樞要審的正是那四項各自的實得**（三地路徑、各地 sha256、各地解出的筆數）。
    #   「四項全過」沒有數字支撐時，它只是一個宣稱。
    bk_emit_orig = bk._emit
    bk._emit = emit
    try:
        res = bk.run_full(db, repo, 'drill000', 'HTTP 200（演練）',
                          stage_dir=os.path.join(DRILL, 'stage'))
    finally:
        bk._emit = bk_emit_orig
    ck('1-1 ★四項驗證全過', res['ok'], '；'.join('%s=%s' % (c[0], c[2]) for c in res['checks']))
    name = os.path.basename(res['zip'])
    # 備份驗證輸出**單獨**也存一份（Jim 明訂包內要附「備份驗證輸出」與「rollback 演練紀錄」兩項）。
    bv = os.path.join(PACK, 'BACKUP_VERIFY.md')
    with open(bv, 'w', encoding='utf-8', errors='replace') as f:
        f.write('備份驗證輸出（129_CUTOVER_PLAN 第一部「四項驗證」）\n')
        f.write('時間：%s　環境：機器 B NB-JIM／129 鏡像 me129_sandbox.db 隔離複本\n'
                % datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        f.write('★這份是**演練環境**的實得（三地注入 %s）。R21：換環境視同未測——\n'
                '  真 129 上的四項驗證由安裝腳本第②步當場再跑一次，不沿用本檔。\n\n' % DRILL)
        f.write('\n'.join(LOG[-40:]) + '\n\n')
        f.write('四項判準與實得：\n')
        for no, nm, cok, detail in res['checks']:
            f.write('  %s %s %s\n      %s\n' % ('[OK]' if cok else '[X] ', no, nm, detail))
        if res.get('code_site'):
            f.write('  %s 第4地 GitHub（碼）\n      %s\n'
                    % ('[OK]' if res['code_site'][0] else '[X] ', res['code_site'][1]))

    # ── 2. ★真的把它弄壞（不弄壞的還原是空測）──
    emit('')
    emit('── 2. 弄壞現場（模擬一次失敗的更新）' + '─' * 36)
    c = sqlite3.connect(db)
    try:
        victim = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
        c.execute('DELETE FROM ie_process WHERE rowid IN '
                  '(SELECT rowid FROM ie_process ORDER BY rowid LIMIT 500)')
        c.commit()
        broken = c.execute('SELECT COUNT(*) FROM ie_process').fetchone()[0]
    finally:
        c.close()
    ck('2-1 ★現場真的被弄壞了（刪掉 500 列）', broken == victim - 500,
       '%s → %s 筆' % (victim, broken))
    now = bk.db_counts(db)
    ck('2-2 ★前提自證：壞掉後的筆數 ≠ 備份內筆數（否則下一步的「相同」毫無意義）',
       now['ie_process_rows'] != before['ie_process_rows'],
       '壞掉 %s ／ 備份內 %s' % (now['ie_process_rows'], before['ie_process_rows']))

    # ── 3. 真的跑一次 rollback ──
    emit('')
    emit('── 3. 實跑 _rollback_129.py（--no-start：演練不起服務）' + '─' * 18)
    env = dict(os.environ)
    env['ATLAS_BK_LOCAL'] = bk.SITE_LOCAL
    env['ATLAS_BK_HUB'] = bk.SITE_HUB
    env['ATLAS_BK_ACER'] = bk.SITE_ACER
    env['ATLAS_DB'] = db
    env['PYTHONIOENCODING'] = 'utf-8'
    t0 = time.time()
    p = subprocess.run([sys.executable, os.path.join(PACK, '_rollback_129.py'), name,
                        '--root', repo, '--db', db, '--port', '5799', '--no-start'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       timeout=900, env=env)
    for ln in (p.stdout or '').splitlines():
        emit('  │ ' + ln)
    if (p.stderr or '').strip():
        for ln in (p.stderr or '').splitlines()[-10:]:
            emit('  │ ' + ln)
    ck('3-1 ★rollback exit 0', p.returncode == 0, 'exit=%s，%.1f 秒' % (p.returncode, time.time() - t0))

    # ── 4. ★驗筆數（演練的全部重點）──
    emit('')
    emit('── 4. 驗筆數 ' + '─' * 60)
    after = bk.db_counts(db)
    ck('4-1 ★★還原後 ie_process 筆數 == 壞掉之前',
       after['ie_process_rows'] == before['ie_process_rows'],
       '壞掉前 %s ／ 壞掉後 %s ／ 還原後 %s'
       % (before['ie_process_rows'], now['ie_process_rows'], after['ie_process_rows']))
    ck('4-2 ★還原後 actual-header 與 Σ 也回到原值（不是只有筆數對）',
       after['actual_headers'] == before['actual_headers']
       and after['actual_sum'] == before['actual_sum'],
       '前 %s/%r ／ 後 %s/%r' % (before['actual_headers'], before['actual_sum'],
                                 after['actual_headers'], after['actual_sum']))
    guard = [f for f in os.listdir(os.path.join(fb, 'data')) if f.startswith('pre_rollback_')]
    ck('4-3 ★還原前的現況有被另存（還原自己也有退路）', bool(guard), '；'.join(guard) or '無')
    ck('4-4 ★來源鏡像全程零寫入',
       os.path.getmtime(MIRROR) == src_mt and os.path.getsize(MIRROR) == src_sz,
       'mtime／size 與開場一致')

    emit('')
    emit('=' * 74)
    emit('%s rollback 演練 %d 綠 / %d 紅' % ('[OK]' if NG[0] == 0 else '[X] ', OK[0], NG[0]))
    emit('環境：機器 B NB-JIM／python %s／129 鏡像 me129_sandbox.db（隔離複本）'
         % '.'.join(str(x) for x in sys.version_info[:3]))
    emit('★未碰 5000 本尊、未碰正式庫、未碰真 129、未起任何服務。')
    emit('=' * 74)

    out = os.path.join(PACK, 'ROLLBACK_DRILL.md')
    with open(out, 'w', encoding='utf-8', errors='replace') as f:
        f.write('\n'.join(LOG) + '\n')
    print('\n演練紀錄已寫入（將隨包出貨）：%s' % out)
    return 0 if NG[0] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
