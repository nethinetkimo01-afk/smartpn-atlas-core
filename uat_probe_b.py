# -*- coding: utf-8 -*-
r"""件 1（補測試前提）＋ 件 2（照 UAT 跨段順序重現 U10）。

件 2 是**重現**不是修：重現不出來就結案「非缺陷」，一行都不動。
順序照 UAT 原樣：cutting 填一道 → **切段頁籤**到 stitching（不是重開頁面）→ 填一道 → 存檔 → F5 → 讀值。
逐一觀察三個懷疑點（不預設答案）：
  · saveAll 收集範圍：切段後 DOM 裡還有沒有 cutting 那幾格？收進 payload 了嗎？
  · ROW_VER 版本戳：切段後 base_row_version 還是不是舊的？
  · payload 的 segment 欄：送 cutting 還是 stitching？
"""
import json, os, sqlite3, subprocess, sys, tempfile, time, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
FB = os.path.join(ROOT, 'flask_backend')
DB = os.path.join(tempfile.gettempdir(), 'uatb.db')
PW = 'uat2026'
BASE = 'http://127.0.0.1:5100'


def seed():
    for s in ('', '-shm', '-wal'):
        try: os.remove(DB + s)
        except OSError: pass
    code = ('import os,sys,sqlite3,json\n'
            'sys.path.insert(0,%r)\nos.environ["ATLAS_DB"]=%r\n'
            'import database as db, migrate\ndb.init_db()\n'
            'c=sqlite3.connect(%r); migrate.apply_all(c,verbose=False); c.commit(); c.close()\n'
            'db.create_user("uadm","U管理","admin",%r)\n'
            'db.create_user("umgr","U經理","manager",%r)\n'
            'db.create_user("ued","U編輯","data_entry",%r)\n'
            'db.create_user("uview","U唯讀","read_only",%r)\n'
            'mid=(db.create_model("100-1","100",user="uadm") or {}).get("model_id")\n'
            'db.add_art_to_model(mid,"100-1-1",eolr=60,user="uadm")\n'
            'c=sqlite3.connect(%r); c.row_factory=sqlite3.Row\n'
            'hid=c.execute("SELECT header_id FROM ob_articles WHERE model_id=?",(mid,)).fetchone()[0]\n'
            # ★件 1-2：種一列**真的** ie_process，供 U23 對照組用
            'have={r[1] for r in c.execute("PRAGMA table_info(ie_process)")}\n'
            'row={"header_id":hid,"art":"100-1-1","segment":"cutting","zone":"裁斷機","seq":1,'
            '"process_name":"REAL-P1","part_name":"REAL-D1","standard_time":120.0,"actual_operators":1.0}\n'
            'cols=[k for k in row if k in have]\n'
            'c.execute("INSERT INTO ie_process (%%s) VALUES (%%s)"%%(",".join(cols),",".join("?"*len(cols))),'
            '[row[k] for k in cols])\nc.commit()\n'
            'pid=c.execute("SELECT id FROM ie_process WHERE header_id=? ORDER BY id DESC LIMIT 1",(hid,)).fetchone()[0]\n'
            'c.close()\n'
            'print("J="+json.dumps({"mid":mid,"hid":hid,"real_pid":pid}))\n'
            % (FB, DB, DB, PW, PW, PW, PW, DB))
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    for l in (r.stdout or '').split('\n'):
        if l.startswith('J='):
            return json.loads(l[2:]), r.stdout + r.stderr
    return None, (r.stdout or '') + (r.stderr or '')


def start():
    env = dict(os.environ, ATLAS_DB=DB, ATLAS_PORT='5100', SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
    p = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=FB, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            if urllib.request.urlopen(BASE + '/api/health', timeout=2).status == 200:
                return p
        except Exception:
            time.sleep(0.5)
    return p


def login(pg, u):
    pg.goto(BASE + '/login', wait_until='domcontentloaded')
    pg.locator('#username').click(); pg.keyboard.type(u, delay=15)
    pg.locator('#password').click(); pg.keyboard.type(PW, delay=15)
    pg.locator('#btnLogin').click(); pg.wait_for_timeout(1200)


def dlg(pg, text):
    pg.wait_for_selector('#atlas-dlg', state='visible', timeout=8000)
    pg.locator('#atlas-dlg-input').click(); pg.keyboard.type(text, delay=20)
    pg.locator('#atlas-dlg-ok').click(); pg.wait_for_timeout(1000)


def cell(pg, zone, col):
    i = pg.evaluate("""([z,c])=>{const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone===z);
      if(!t)return -1;const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
      return ths.findIndex(th=>th.dataset.col===c);}""", [zone, col])
    if i < 0: return None
    return pg.locator('table.zt[data-zone="%s"] tbody tr' % zone).nth(0).locator('td').nth(i).locator('input')


def typ(pg, loc, v):
    loc.click(); pg.keyboard.press('Control+A'); pg.keyboard.type(str(v), delay=20)
    pg.keyboard.press('Tab'); pg.wait_for_timeout(250)


def main():
    info, log = seed()
    print('=' * 96); print('件 1 補前提 ＋ 件 2 跨段重現 U10'); print('=' * 96)
    if not info:
        print('種子失敗：' + log[:400]); return 2
    print('種子：%s' % json.dumps(info, ensure_ascii=False))
    MID, RPID = info['mid'], info['real_pid']
    srv = start()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            # ── 件 1-1：manager 用 UI 分派給 ued ────────────────────────────
            mg = br.new_context(viewport={'width': 1500, 'height': 950}).new_page()
            login(mg, 'umgr')
            mg.goto(BASE + '/ie-list', wait_until='networkidle'); mg.wait_for_timeout(900)
            row = mg.locator('tr.mrow').first
            row.click(button='right'); mg.wait_for_timeout(500)
            it = mg.locator('#ctx-assign')
            if it.count():
                it.click(); dlg(mg, 'ued')
                mgmsg = mg.evaluate("()=>{const m=document.getElementById('msg');return m?m.textContent.trim():null;}")
            else:
                mgmsg = '(右鍵無 #ctx-assign)'
            print('\n【U4】分派結果訊息：%s' % mgmsg)

            # ── 件 1-1：editor 端確認 U5 ───────────────────────────────────
            ed = br.new_context(viewport={'width': 1500, 'height': 950}).new_page()
            login(ed, 'ued')
            ed.goto(BASE + '/ie-list', wait_until='networkidle'); ed.wait_for_timeout(900)
            u5 = ed.evaluate("""()=>({total:document.querySelectorAll('tr.mrow').length,
              mine:document.querySelectorAll('tr.mrow[data-mine="1"]').length,
              ro:document.querySelectorAll('tr.mrow[data-readonly="1"]').length})""")
            print('【U5】editor 列表：%s' % json.dumps(u5, ensure_ascii=False))

            # ── 件 1-2：U23 對照組用真 pid ─────────────────────────────────
            vw = br.new_context(viewport={'width': 1400, 'height': 900}).new_page()
            login(vw, 'uview')
            v23 = vw.evaluate("""async(pid)=>{
              const p=async(id)=>{const r=await fetch('/api/ie/cell/save',{method:'POST',
                headers:{'Content-Type':'application/json'},body:JSON.stringify({cell_id:id})});return r.status;};
              return {real:await p(pid), missing:await p(999999)};}""", RPID)
            print('【U23 對照組】viewer 打 **真存在** pid=%d → %s ；打不存在 999999 → %s'
                  % (RPID, v23['real'], v23['missing']))

            # ── 件 2：照 UAT 跨段順序重現 U10 ──────────────────────────────
            sent, resp = [], []
            ed.on('request', lambda r: sent.append(r.post_data) if ('/ie_rows' in r.url and r.method == 'POST') else None)
            ed.on('response', lambda r: resp.append((r.status, r.text()[:300])) if '/ie_rows' in r.url else None)
            ed.goto(BASE + '/ie-edit?model_id=%d&eolr=60&segment=cutting' % MID, wait_until='networkidle')
            ed.wait_for_timeout(1500)
            print('\n=== 件 2：跨段順序重現 ===')
            for c, v in (('layers_per_cut', 1), ('qty_per_pair', 1), ('interlock_cut', 1),
                         ('mat_cat', 'MAT-A'), ('part_name', 'PART-1'), ('cut_per_hour', 15)):
                lo = cell(ed, '裁斷機', c)
                if lo and lo.count() and not lo.is_disabled(): typ(ed, lo, v)
            print('① cutting 段填完，裁斷機標時 =',
                  ed.evaluate("""()=>{const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone==='裁斷機');
                    const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
                    const i=ths.findIndex(th=>th.dataset.col==='standard_time');
                    const td=t.querySelectorAll('tbody tr')[0].querySelectorAll('td')[i];
                    const p=td.querySelector('input,select');return p?p.value:td.textContent.trim();}"""))
            # ② 切段頁籤（不是重開頁面）
            tab = ed.locator('#tab-stitching')
            print('② 切段頁籤 #tab-stitching 存在=%s' % (tab.count() > 0))
            if tab.count(): tab.click()
            ed.wait_for_timeout(1500)
            obs = ed.evaluate("""()=>({url:location.href,
              zones:[...document.querySelectorAll('table.zt')].map(t=>t.dataset.zone),
              cutting_rows_left:[...document.querySelectorAll('tr[data-zone]')]
                 .filter(tr=>['裁斷機','ATOM','EMMA','Laser','YINGHUI','移印','轉印','裁斷手工'].includes(tr.dataset.zone)).length,
              seg_var:(typeof SEG!=='undefined')?SEG:null})""")
            print('   切段後觀察：%s' % json.dumps(obs, ensure_ascii=False))
            for c, v in (('process_name', 'PROC-1'), ('normal_time', 200), ('allowance_pct', 20)):
                lo = cell(ed, '主流', c)
                if lo and lo.count() and not lo.is_disabled(): typ(ed, lo, v)
            print('③ stitching 段填完，主流標時 =',
                  ed.evaluate("""()=>{const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone==='主流');
                    const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
                    const i=ths.findIndex(th=>th.dataset.col==='standard_time');
                    const td=t.querySelectorAll('tbody tr')[0].querySelectorAll('td')[i];
                    const p=td.querySelector('input,select');return p?p.value:td.textContent.trim();}"""))
            ed.locator('#btn-save').click(); ed.wait_for_timeout(2500)
            print('④ payload =', (sent[-1][:600] if sent else '（無 /ie_rows 請求）'))
            print('   回應   =', resp[-1] if resp else '（無）')
            print('   畫面訊息 =', ed.evaluate("()=>{const m=document.getElementById('msg');return m?m.textContent.trim():null;}"))
            ed.reload(wait_until='networkidle'); ed.wait_for_timeout(1800)
            back = ed.evaluate("""()=>{const t=[...document.querySelectorAll('table.zt')].find(x=>x.dataset.zone==='主流');
              if(!t)return {err:'重載後無主流表',url:location.href,
                            zones:[...document.querySelectorAll('table.zt')].map(x=>x.dataset.zone)};
              const ths=[...t.querySelectorAll('thead tr.hdr2 th')];
              const i=ths.findIndex(th=>th.dataset.col==='normal_time');
              const td=t.querySelectorAll('tbody tr')[0].querySelectorAll('td')[i];
              const p=td.querySelector('input,select');
              return {url:location.href, normal_time:(p?p.value:td.textContent.trim())};}""")
            print('⑤⑥ F5 後讀回 =', json.dumps(back, ensure_ascii=False))
            br.close()
    finally:
        srv.terminate()
        try: srv.wait(timeout=10)
        except Exception: srv.kill()
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    rs = c.execute("SELECT eolr,segment,zone,seq,normal_time,allowance_pct,standard_time,process_name"
                   " FROM model_ie_process WHERE model_id=? ORDER BY segment,eolr", (MID,)).fetchall()
    print('\n⑦ DB model_ie_process %d 列：' % len(rs))
    for r_ in rs:
        print('   ', json.dumps({k: r_[k] for k in r_.keys() if r_[k] not in (None, '')}, ensure_ascii=False))
    c.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
