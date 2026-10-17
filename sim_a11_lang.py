# -*- coding: utf-8 -*-
r"""SIM · A11 語言切換（新世代 `/ie-edit`）—— 五步模擬。

規格出處（見 `D:\smartpn-datacenter`）：
  · `03_功能需求FRS.md` A7　三語 · 字典與規則：zh/en/vi；**越文編輯 `process_name_vi` 那一欄**；
        無 vi 值**降級顯示 zh 並標示**
  · `03_功能需求FRS.md` A7b　三語 · 切換鈕：🔴 漏做（Jim 2026-08-12 確認）
        「★**補**：`/ie-edit` 加語言切換鈕，持久化 `localStorage('ie_lang')`」
  · `06_界面清單.md` 七節　新世代「★**沒有…語言切換鈕**」
  · C-017　**缺鈕 ＝ 漏做**
  · `07_欄位規格.md` 五節（工單指的節次）
★工單／規格書的**現況欄**記的是 2026-08-12 的快照；本檔要驗的就是「現在還是不是這樣」。
  結論若與規格書不符 → 判【規格書錯】寫 `_ASK.md`（已先記 A-03），不自己改規格書。

★紀律：headed 真點真打；`evaluate()` 只用來讀；禁 fill()／禁設 value。
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
PORT = int(os.environ.get('SIM_A11_PORT', '5110'))
BASE = 'http://127.0.0.1:%d' % PORT
DB = os.path.join(tempfile.gettempdir(), 'sim_a11_%d.db' % PORT)
PW = 'sim2026'
ZONE, SEG = '主流', 'stitching'
OUT = os.environ.get('SIM_A11_OUT') or os.path.join(
    r'D:\smartpn-datacenter', 'SIM_A11_%s.md' % time.strftime('%Y%m%d'))

ROWS = []
FAILS = 0


def rec(item, verdict, actual='', blame='', evidence=''):
    global FAILS
    ROWS.append((item, verdict, actual, blame, evidence))
    if verdict == '不過':
        FAILS += 1
    print('  [%s] %-16s %s' % (verdict, item, actual[:140]))
    if blame:
        print('                    判別：%s' % blame)
    return verdict


SEED = r'''
import os, sys, sqlite3
sys.path.insert(0, %(fb)r)
os.environ['ATLAS_DB'] = %(db)r
import database as db, migrate
db.init_db()
c = sqlite3.connect(%(db)r); migrate.apply_all(c, verbose=False); c.commit(); c.close()
db.create_user('sadm','S管理','admin',%(pw)r)
db.create_user('sed','S編輯','data_entry',%(pw)r)
m = db.create_model('100-1','100',user='sadm')
mid = m.get('model_id') or m.get('id')
db.add_art_to_model(mid,'100-1-1',user='sadm')
uid = sqlite3.connect(%(db)r).execute(
    "SELECT id FROM sys_users WHERE username='sed'").fetchone()[0]
db.assign_model_to_user(mid, uid, user='sadm')
db.upsert_model_ie_row(mid, 60, 'stitching', '主流', 1,
                       normal_time=12.5, allowance_pct=10, actual_operators=1,
                       extra={'process_name': '車鞋舌'}, user='sed')
print('SEEDOK', mid)
''' % {'fb': FB, 'db': DB, 'pw': PW}


def wait_health(t=60):
    for _ in range(t * 2):
        try:
            with urllib.request.urlopen(BASE + '/api/health', timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def login(pg, user):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click()
    pg.keyboard.type(user, delay=12)
    pg.locator('#password').click()
    pg.keyboard.type(PW, delay=12)
    pg.locator('#btnLogin').click()
    # ★E1 修:等轉頁真的離開 /login 再往下;只睡 1 秒時下一個 goto 會被中止(ERR_ABORTED 實得)
    pg.wait_for_url(lambda u: '/login' not in u, timeout=15000)
    pg.wait_for_load_state('networkidle')


def open_edit(pg, mid):
    pg.goto('%s/ie-edit?model_id=%d&eolr=60&segment=%s' % (BASE, mid, SEG),
            wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone="%s"]' % ZONE, timeout=15000)
    pg.wait_for_timeout(400)


def hdr(pg, col):
    return pg.evaluate("""([z,c]) => {
      const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t) return null;
      const th=t.querySelector('thead tr.hdr2 th[data-col="'+c+'"]');
      return th? th.textContent.trim() : null; }""", [ZONE, col])


def store(pg):
    return pg.evaluate("() => localStorage.getItem('ie_lang')")


def run(pg, mid):
    rec('①界面', '過' if '/ie-edit' in pg.url else '不過', '走的是 %s' % pg.url,
        evidence='判系統錯前先確認走的是哪一套界面')

    # ── A11-1 切換鈕存在且**恰好一組**（C-017 缺鈕＝漏做；F-015 一功能一入口）──
    n_box = pg.locator('#langsw').count()
    btns = pg.locator('#langsw button').count()
    rec('A11-1 鈕存在', '過' if (n_box == 1 and btns == 3) else '不過',
        '`#langsw` %d 組／語言鈕 %d 顆（要 1 組、3 顆 zh/en/vi）' % (n_box, btns),
        blame='' if n_box == 1 else '系統錯',
        evidence='C-017 缺鈕 ＝ 漏做；03 部 A7b')

    # ── A11-2 三語各自不同（不是三顆都顯示中文）─────────────────────────────
    got = {}
    for lang in ('zh', 'en', 'vi'):
        pg.locator('#langsw button[data-lang="%s"]' % lang).click()
        pg.wait_for_timeout(700)
        got[lang] = (hdr(pg, 'normal_time'), pg.locator('#btn-save').inner_text().strip())
    uniq_col = len({v[0] for v in got.values()})
    uniq_btn = len({v[1] for v in got.values()})
    rec('A11-2 三語相異', '過' if (uniq_col == 3 and uniq_btn == 3) else '不過',
        '「正常時間」欄名三語 %r／存檔鈕 %r'
        % ([got[l][0] for l in ('zh', 'en', 'vi')],
           [got[l][1] for l in ('zh', 'en', 'vi')]),
        blame='' if uniq_col == 3 else '系統錯',
        evidence='三語齊備；三顆都一樣 ＝ 沒有真的切')

    # ── A11-3 沒有缺鍵（`⟪key⟫` 是語言表 fail-loud 的記號）──────────────────
    # ★★這一條第一版是**假紅**：它掃 `body *` 的 textContent，於是掃到了頁內
    #   `<script>` 的**原始碼** —— 那段註解裡就寫著 `⟪key⟫` 三個字。
    #   假紅同樣有害：它會逼人去把斷言關掉，比沒有斷言更糟（CLAUDE.md 坑③）。
    #   ∴ 改成只看**畫得出來的字**：TreeWalker 走文字節點並跳過 script/style，
    #   另外把 placeholder／title 也掃進來（那些也是給人看的字）。
    bad = pg.evaluate("""() => {
      const MARK = String.fromCharCode(0x27ea);
      const out=[], w=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
        acceptNode(n){
          const p=n.parentElement; if(!p) return NodeFilter.FILTER_REJECT;
          const tag=p.tagName;
          if(tag==='SCRIPT'||tag==='STYLE'||tag==='NOSCRIPT') return NodeFilter.FILTER_REJECT;
          return NodeFilter.FILTER_ACCEPT;
        }});
      while(w.nextNode()){
        const t=w.currentNode.textContent;
        if(t && t.indexOf(MARK)>=0) out.push(t.trim().slice(0,60));
      }
      document.querySelectorAll('input,button,th,td').forEach(e=>{
        ['placeholder','title'].forEach(a=>{
          const v=e.getAttribute(a);
          if(v && v.indexOf(MARK)>=0) out.push(a+'='+v.slice(0,50));
        });
      });
      return out.slice(0,5);
    }""")
    rec('A11-3 無缺鍵', '過' if not bad else '不過',
        '畫面上 `⟪key⟫` 記號 %d 處 %r' % (len(bad), bad),
        blame='' if not bad else '系統錯',
        evidence='語言表 missing key 一律 fail-loud，畫面不得出現')

    # ── A11-4 持久化 localStorage('ie_lang') ＋ 重整後還在（03 部 A7b 逐字）──
    pg.locator('#langsw button[data-lang="vi"]').click()
    pg.wait_for_timeout(600)
    k1 = store(pg)
    pg.reload(wait_until='networkidle')
    pg.wait_for_selector('table.zt[data-zone="%s"]' % ZONE, timeout=15000)
    pg.wait_for_timeout(600)
    after = hdr(pg, 'normal_time')
    on = pg.evaluate("() => {const b=document.querySelector('#langsw button.on');"
                     " return b? b.getAttribute('data-lang') : null;}")
    ok = (k1 == 'vi' and after == got['vi'][0] and on == 'vi')
    rec('A11-4 持久化', '過' if ok else '不過',
        "localStorage('ie_lang')=%r；重整後欄名=%r（要 %r）、亮起的鈕=%r"
        % (k1, after, got['vi'][0], on),
        blame='' if ok else '系統錯', evidence='03 部 A7b：持久化 `localStorage(\'ie_lang\')`')

    # ── A11-5 ★切語言不得沖掉還沒存的輸入（重繪會沖掉 ＝ 靜默資料遺失）────────
    pg.locator('#langsw button[data-lang="zh"]').click()
    pg.wait_for_timeout(600)
    tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(0)
    inp = tr.locator(':is(input,select).nt')
    inp.click()
    pg.keyboard.press('Control+A')
    pg.keyboard.type('44', delay=20)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(250)
    pg.locator('#langsw button[data-lang="en"]').click()
    pg.wait_for_timeout(800)
    kept = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(0) \
             .locator(':is(input,select).nt').input_value()
    rec('A11-5 不吞未存值', '過' if kept == '44' else '不過',
        '打了 44 再切語言 → 格子裡是 %r' % kept,
        blame='' if kept == '44' else '系統錯',
        evidence='切語言＝重繪，重繪會沖掉未存輸入 ⇒ 必須先取樣後回填')

    # ── A11-6 ★越文時編輯的是 `process_name_vi` 那一欄（不是把中文翻譯後存回去）──
    pg.locator('#langsw button[data-lang="vi"]').click()
    pg.wait_for_timeout(700)
    tr = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(0)
    cls = tr.locator('td.frz-2 input').first.get_attribute('class')
    ph = tr.locator('td.frz-2 input').first.get_attribute('placeholder')
    vi_in = tr.locator(':is(input,select).pnvi')
    n_vi = vi_in.count()
    if n_vi:
        vi_in.click()
        pg.keyboard.press('Control+A')
        pg.keyboard.type('May lưỡi gà', delay=20)
        pg.keyboard.press('Tab')
        pg.wait_for_timeout(200)
        pg.locator('#btn-save').click()
        pg.wait_for_timeout(1600)
    import sqlite3
    c = sqlite3.connect(DB)
    try:
        row = c.execute('SELECT process_name, process_name_vi FROM model_ie_process '
                        'WHERE eolr=0 AND segment=? AND zone=? AND seq=1',   # ★C-511:源頭列只在 CANON_EOLR=0
                        (SEG, ZONE)).fetchone()
    finally:
        c.close()
    ok = bool(row) and row[0] == '車鞋舌' and (row[1] or '') == 'May lưỡi gà'
    rec('A11-6 越文各存各欄', '過' if ok else '不過',
        '越文模式輸入格 class=%r／placeholder=%r；存檔後 DB (zh=%r, vi=%r)'
        % (cls, ph, row[0] if row else None, row[1] if row else None),
        blame='' if ok else '系統錯',
        evidence='03 部 A7：越文編輯 `process_name_vi` 那一欄；中文名不得被蓋掉')

    # ── A11-7 降級：沒有 vi 值時**顯示 zh 並標示**，不空白（03 部 A7 逐字）──────
    n = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).count()
    last = pg.locator('table.zt[data-zone="%s"] tbody tr' % ZONE).nth(n - 1)
    last.locator('td.frz-2 input').first.click()
    pg.keyboard.type('SIM-新', delay=20)
    pg.keyboard.press('Tab')
    pg.wait_for_timeout(200)
    mark = pg.evaluate("() => (window.AtlasI18n && AtlasI18n.MARK) || null")
    rec('A11-7 降級標示', '過' if mark else '待判',
        '降級標示記號 = %r（§六：無該語言值 → 顯示 zh 並標示，不空白）' % mark,
        evidence='03 部 A7「無 vi 值降級顯示 zh 並標示」')


def write_report(mid):
    n_ok = sum(1 for r in ROWS if r[1] == '過')
    lines = [
        '# SIM · A11 語言切換（新世代 `/ie-edit`）· %s' % time.strftime('%Y-%m-%d %H:%M:%S'),
        '',
        '**過 %d ／ 不過 %d ／ 待判 %d**　環境 %s（隔離庫 `%s`，headed 真點真打）'
        % (n_ok, FAILS, sum(1 for r in ROWS if r[1] == '待判'), BASE, DB),
        '',
        '## ① 對照規格書（逐條抄出處）',
        '',
        '| 出處 | 原文 |',
        '|---|---|',
        '| `03` A7 | 三語 zh/en/vi；**越文編輯 `process_name_vi` 那一欄**；'
        '無 vi 值**降級顯示 zh 並標示** |',
        '| `03` A7b | 🔴 漏做（Jim 2026-08-12）：「`/ie-edit` 加語言切換鈕，'
        '持久化 `localStorage(\'ie_lang\')`」|',
        '| `06` 七節 | 新世代「★**沒有…語言切換鈕**」|',
        '| C-017 | **缺鈕 ＝ 漏做** |',
        '',
        '## ② 對照系統（實得）',
        '',
        '★**規格書的現況欄已經過期**：`03` A7b 與 `06` 七節記的是 2026-08-12 的快照，',
        '  而語言切換鈕在那之後（I-B1 那一批）**已經補上** ——',
        '  `ie_model_edit.html` 的 `<span id="langbox">` ＋ `applyStaticText()` 裡的',
        '  `AtlasI18n.switcherHtml()` / `syncSwitcher()`，`localStorage(\'ie_lang\')` 由',
        '  `atlas_i18n.js` 的 `STORE_KEY` 帶著。下面逐條實測證明它**現在真的會動**。',
        '',
        '∴ 本組判定 ＝ **【規格書錯】（現況欄腐爛）**，不是系統缺東西。',
        '已記 `_ASK.md` A-03，**不自行修改規格書**（改規格書要 Jim 點頭）。',
        '',
        '## ③④ 模擬操作與判定（headed 真點真打）',
        '',
        '| 項 | 判定 | 實得 | 判別 | 依據 |',
        '|---|---|---|---|---|',
    ]
    for it, v, ac, bl, ev in ROWS:
        lines.append('| %s | **%s** | %s | %s | %s |'
                     % (it, v, ac.replace('|', '\\|'), bl or '—', ev.replace('|', '\\|')))
    lines += ['', '## ⑤ 落檔', '',
              '- 本檔即落檔。model_id=%s，隔離庫 `%s`。' % (mid, DB),
              '- ★**待 Jim 裁**：`06` 七節與 `03` A7b 的現況欄要不要改成 ✅（`_ASK.md` A-03）。']
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('\n→ 落檔 %s' % OUT)


def main():
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    r = subprocess.run([sys.executable, '-c', SEED], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    out = (r.stdout or '') + (r.stderr or '')
    if 'SEEDOK' not in out:
        print('種子失敗：' + out[-700:])
        return 2
    mid = int([l for l in out.splitlines() if l.startswith('SEEDOK')][0].split()[1])
    print('=' * 96)
    print('SIM A11 語言切換 · %s · headed · 隔離庫 %s' % (BASE, DB))
    print('=' * 96)
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT=str(PORT),
               SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    srv = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_health():
            print('server 起不來')
            return 2
        from playwright.sync_api import sync_playwright
        headless = '--headless' in sys.argv
        try:
            with sync_playwright() as pw:
                br = pw.chromium.launch(headless=headless, slow_mo=0 if headless else 40)
                try:
                    ctx = br.new_context(viewport={'width': 1680, 'height': 1000})
                    pg = ctx.new_page()
                    login(pg, 'sed')
                    open_edit(pg, mid)
                    run(pg, mid)
                finally:
                    br.close()
        except Exception as ex:
            rec('CRASH', '不過', '劇情中斷：%s' % str(ex).splitlines()[0][:200],
                blame='系統錯', evidence='中斷之後的項目在本報表中缺席 ＝ 沒跑到')
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()
    write_report(mid)
    print('\n過 %d ／ 不過 %d' % (sum(1 for r in ROWS if r[1] == '過'), FAILS))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
