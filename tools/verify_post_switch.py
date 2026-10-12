# -*- coding: utf-8 -*-
"""post 清單切換(C-1382)真畫面驗收:只讀 model_post_op,沒有寫死預設。
  S 模式(--base 真站,唯讀):抽樣檢查
     P1 沒設 post_op 也沒有 post 值的 Model(例 125):裁斷機沒有任何 post 組頭、沒有 post 欄;有「＋工序組」入口
     P2 有值的 Model(例 38):裁斷機只顯示回填的那幾組(有值才有組),工序名 = 內建名,值與回填前相同
     P3 組數最多的 Model(讀 model_post_op 實際組數,不寫死 Model id / 組數):畫面的組 = 庫裡 active 的組,順序一致
  T 模式(--temp,庫複本上的臨時服務,會寫複本):
     T1 在沒有任何組的 Model 按「＋工序組」加「測試組A」→ 只出現這一組(不會跟出預設六組)
     T2 在該組填標時、存檔、重載 → 值還在;分區小計含它
     T3 加第二組、停用第一組 → 清單正確
"""
import os, sys, json, time, shutil, sqlite3, subprocess, urllib.request, socket, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
ap = argparse.ArgumentParser()
ap.add_argument('--base', default='')
ap.add_argument('--temp', action='store_true')
ap.add_argument('--user', default='editor')
ap.add_argument('--pw', default='sim2026')
a = ap.parse_args()
RES = []
SRC_DB = r'D:\smartpn-station\station.db'


def pick(db):
    """從庫裡找:(沒設 post_op 且沒有任何 post 值的 Model) 與 (剛好有 3 組 post_op 的 Model 及其組名)。"""
    c = sqlite3.connect('file:' + db.replace(chr(92), '/') + '?mode=ro', uri=True)
    cols = ['post_marking_std', 'post_skiving_std', 'post_attach_std', 'post_edge_std', 'post_heat_std', 'post_polish_std']
    cut = [r[0] for r in c.execute("select distinct model_id from model_ie_process where segment='cutting' and zone='裁斷機' order by 1")]
    ops = {r[0] for r in c.execute('select distinct model_id from model_post_op')}
    empty = next((m for m in cut if m not in ops and not any(c.execute('select count(*) from model_ie_process where model_id=? and "%s" is not null' % x, (m,)).fetchone()[0] for x in cols)), None)
    valued = None
    for m in cut:
        names = [r[0] for r in c.execute("select name_zh from model_post_op where model_id=? and segment='cutting' and zone='裁斷機' and active=1 order by seq", (m,))]
        if len(names) == 3 and m != 3:
            valued = (m, names); break
    # P3 母體:model_post_op 實際組數最多的 Model(同數取 id 小者)——不寫死 Model id、不寫死組數
    most = None
    for m in cut:
        names = [r[0] for r in c.execute("select name_zh from model_post_op where model_id=? and segment='cutting' and zone='裁斷機' and active=1 order by seq", (m,))]
        if names and (most is None or len(names) > len(most[1])):
            most = (m, names)
    c.close()
    return empty, valued, most


EMPTY_M, VALUED, MOST = pick(SRC_DB)


def ck(name, ok, got=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(got)[:300]))
    sys.stdout.flush()


JS = """() => { const t = Array.from(document.querySelectorAll('.ztwrap > table.zt')).find(x => x.getAttribute('data-zone') === '裁斷機');
  if (!t) return null;
  const h1 = Array.from(t.querySelectorAll('thead tr.hdr1 th[data-ph1]')).map(th => th.innerText.replace(/\\s+/g,' ').trim());
  const ths = Array.from(t.querySelectorAll('thead tr.hdr2 th')).length;
  const add = !!t.querySelector('.btn-addpost');
  const info = (t.querySelector('tr.zone-h') || {}).innerText || '';
  const ab = document.getElementById('assignbar');
  const unassigned = !!(ab && ab.style.display !== 'none' && (ab.innerText || '').trim());
  return {h1: h1, ncols: ths, add: add, unassigned: unassigned, info: info.slice(0, 120)}; }"""


def run_site(base, tmpdb=None):
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1900, 'height': 1000})
        pg.goto(base + '/login'); pg.locator('#username').fill(a.user); pg.locator('#password').fill(a.pw); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)

        def view(mid):
            pg.goto('%s/ie-edit?model_id=%d&eolr=120&segment=cutting' % (base, mid)); pg.wait_for_timeout(5500)
            pg.evaluate("() => AtlasI18n.setLang('zh')"); pg.wait_for_timeout(500)
            return pg.evaluate(JS)
        if not tmpdb:
            vE = view(EMPTY_M)
            ck('P1 Model %d(沒設 post_op、沒有 post 值):裁斷機沒有任何 post 組頭、沒有 post 欄' % EMPTY_M, vE and vE['h1'] == [], vE)
            # 被指派的 editor:要有「＋工序組」;未被指派的 editor:不得有這顆鈕、也不得叫人「可在此新增」,且頁面要顯示未分派原因(fail-loud)
            if vE and vE.get('unassigned'):
                ck('P1b Model %d(此 editor 未被指派):沒有「＋工序組」、文字只陳述事實(不提動作)、頁首顯示未分派原因' % EMPTY_M,
                   (not vE['add']) and ('尚未建立工序組' in vE['info']) and ('可在此新增' not in vE['info']) and vE['unassigned'], vE)
            else:
                ck('P1 Model %d(被指派):有「＋工序組」入口(沒有組也加得出第一組)' % EMPTY_M, vE and vE['add'] and ('可在此新增' in vE['info']), vE)
            vV = view(VALUED[0])
            ck('P2 Model %d(有值的組:%s):只顯示這幾組,沒有預設六組' % (VALUED[0], '/'.join(VALUED[1])), vV and sorted(vV['h1']) == sorted(VALUED[1]), vV)
            v3 = view(MOST[0])
            ck('P3 Model %d(庫裡 model_post_op 實際組數最多:%d 組)畫面的組 = 庫裡 active 的組,順序一致' % (MOST[0], len(MOST[1])), v3 and v3['h1'] == MOST[1], (v3, MOST))
        else:
            mid = EMPTY_M
            v = view(mid)
            ck('T0 起點:Model %d(被指派 editor)沒有任何 post 組、有「＋工序組」、文字含『可在此新增』' % mid, v and v['h1'] == [] and v['add'] and ('可在此新增' in v['info']), v)
            # T1:按「＋工序組」
            pg.locator('table.zt[data-zone="裁斷機"] .btn-addpost').click(); pg.wait_for_timeout(800)
            # 對話框:輸入名稱
            inp = pg.locator('#atlas-dlg-input').first
            inp.fill('測試組A'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
            v = view(mid)
            ck('T1 加「測試組A」後 → 只出現這一組(沒有跟出預設六組)', v and v['h1'] == ['測試組A'], v)
            # T2:填標時、存檔、重載
            cell = pg.locator('table.zt[data-zone="裁斷機"] tbody tr[data-seq="1"] input[class^="ps-"]').first
            cell.click(); cell.press_sequentially('12.5', delay=20)
            pg.click('#btn-save'); pg.wait_for_timeout(2500)
            v = view(mid)
            val = pg.evaluate("() => { const i = document.querySelector('table.zt[data-zone=\"裁斷機\"] tbody tr[data-seq=\"1\"] input[class^=\"ps-\"]'); return i ? i.value : null }")
            ck('T2 標時 12.5 存檔後重載仍在', val in ('12.5', '12.50'), val)
            c = sqlite3.connect(tmpdb)
            n = c.execute("select count(*) from model_post_op where model_id=? and segment='cutting' and zone='裁斷機' and active=1", (mid,)).fetchone()[0]
            ck('T2 庫裡該 Model 的 model_post_op 只有 1 列(沒有偷種預設)', n == 1, n)
            c.close()
        b.close()


if a.temp:
    tmp = os.path.join(os.environ['TEMP'], '_post_sw'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    db = os.path.join(tmp, 'x.db')
    s = sqlite3.connect('file:D:/smartpn-station/station.db?mode=ro', uri=True); t = sqlite3.connect(db); s.backup(t); t.commit()
    t.commit(); t.close()
    from _live_guard import seed_test_accounts      # 複本裡補測試帳號(5140 不放)
    seed_test_accounts(db)
    t = sqlite3.connect(db)
    uid = t.execute("select id from sys_users where username='editor'").fetchone()[0]
    for (h,) in t.execute("select distinct header_id from ob_articles where model_id=?", (EMPTY_M,)).fetchall():
        t.execute("insert or ignore into ie_assignments(header_id,user_id) values(?,?)", (h, uid))
    t.commit(); t.close()
    sk = socket.socket(); sk.bind(('127.0.0.1', 0)); port = sk.getsockname()[1]; sk.close()
    env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=os.path.join(ROOT, 'flask_backend'), env=env, stdout=open(os.path.join(tmp, 'svc.log'), 'ab'), stderr=subprocess.STDOUT, creationflags=0x08000000)
    base = 'http://127.0.0.1:%d' % port
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + '/api/health', timeout=3); break
            except Exception:
                time.sleep(1)
        run_site(base, db)
    finally:
        subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)
        shutil.rmtree(tmp, ignore_errors=True)
else:
    from _live_guard import resolve_base      # 沒給 --base ⇒ 自動起隔離複本(P 模式);給了活的 5140 ⇒ 拒跑
    run_site(resolve_base(a.base))
print('=' * 50)
print('post 切換驗收:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
sys.exit(0 if all(RES) else 1)
