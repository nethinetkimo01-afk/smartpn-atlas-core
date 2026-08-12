# -*- coding: utf-8 -*-
r"""R2（ORDERS_20260812_2230）：UAT 缺陷收尾 —— 補 U5 的 100-2 對照組。

R2-1 建 100-2 ＋ 掛三個 ART（100-2-1/2/3）＋**不分派**給該 editor
     判準：editor 列表 total=4、mine=2、ro=2，且 100-2 的列 data-readonly="1"
R2-2 重跑 U4／U5，兩步都要過

★為什麼非有對照組不可（U5 判準的後半）：
  上一輪只建了 `100-1` 並分派出去，實得 `{"total":2,"mine":2,"ro":0}`。
  那組數字**證不了 U5** —— 「看得到改不了」需要一個**看得到但不是我的** Model。
  `ro=0` 當時既可能是「唯讀邏輯正確且沒有非我的 Model」，
  也可能是「唯讀邏輯根本沒接上」，兩者長得一模一樣。
  ∴ 補 `100-2`（不分派）才把這兩種可能分開。

★一列 = 一個 (Model × EOLR)（ie_list.html L188 `b.rows.forEach`），不是一個 Model。
  ∴ 兩個 Model × 各 2 個 EOLR = 4 列；分派掉的那個貢獻 mine=2，另一個 ro=2。
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from uat_probe_b import BASE, DB, FB, PW, dlg, login, start  # noqa: E402

R = []


def ck(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', name,
                         ('\n        └─ %s' % detail) if detail else ''))
    return bool(ok)


def seed():
    """隔離庫 ＋ 四角色 ＋ **兩個** Model：100-1（1 ART）／100-2（3 ART）。

    ★兩個都只是「建起來」——**分派與否**留給 UI 那一步做（U4 要驗的就是 UI 分派）。
    """
    for s in ('', '-shm', '-wal'):
        try:
            os.remove(DB + s)
        except OSError:
            pass
    code = (
        'import os,sys,sqlite3,json\n'
        'sys.path.insert(0,%r)\nos.environ["ATLAS_DB"]=%r\n'
        'import database as db, migrate\ndb.init_db()\n'
        'c=sqlite3.connect(%r); migrate.apply_all(c,verbose=False); c.commit(); c.close()\n'
        'db.create_user("uadm","U管理","admin",%r)\n'
        'db.create_user("umgr","U經理","manager",%r)\n'
        'db.create_user("ued","U編輯","data_entry",%r)\n'
        'db.create_user("uview","U唯讀","read_only",%r)\n'
        'm1=(db.create_model("100-1","100",user="uadm") or {}).get("model_id")\n'
        'db.add_art_to_model(m1,"100-1-1",eolr=60,user="uadm")\n'
        'm2=(db.create_model("100-2","100",user="uadm") or {}).get("model_id")\n'
        'for a in ("100-2-1","100-2-2","100-2-3"):\n'
        '    db.add_art_to_model(m2,a,eolr=60,user="uadm")\n'
        'print("J="+json.dumps({"m1":m1,"m2":m2}))\n'
        % (FB, DB, DB, PW, PW, PW, PW))
    r = subprocess.run([sys.executable, '-c', code], cwd=FB, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=300)
    for ln in (r.stdout or '').split('\n'):
        if ln.startswith('J='):
            return json.loads(ln[2:]), (r.stdout or '') + (r.stderr or '')
    return None, (r.stdout or '') + (r.stderr or '')


PROBE_JS = """()=>({
  total: document.querySelectorAll('tr.mrow').length,
  mine:  document.querySelectorAll('tr.mrow[data-mine="1"]').length,
  ro:    document.querySelectorAll('tr.mrow[data-readonly="1"]').length,
  ro_keys:   [...new Set([...document.querySelectorAll('tr.mrow[data-readonly="1"]')]
                .map(t=>t.dataset.key))],
  mine_keys: [...new Set([...document.querySelectorAll('tr.mrow[data-mine="1"]')]
                .map(t=>t.dataset.key))],
  m2_rows:   document.querySelectorAll('tr.mrow[data-key="100-2"]').length,
  m2_ro:     document.querySelectorAll('tr.mrow[data-key="100-2"][data-readonly="1"]').length
})"""


def assign_via_ui(mg, key, who):
    """manager 用右鍵選單把 `key` 那個 Model 分派給 `who`。回畫面訊息。

    ★一定要指名 `data-key`，不可以用 `.first`：列表現在有兩個 Model，
      `.first` 是哪一個取決於排序 —— 分派錯的那個會讓 mine/ro 剛好對調，
      而數字看起來還是 2 和 2，**紅不出來**。
    """
    row = mg.locator('tr.mrow[data-key="%s"]' % key).first
    if not row.count():
        return '(找不到 data-key=%s 的列)' % key
    row.click(button='right')
    mg.wait_for_timeout(500)
    it = mg.locator('#ctx-assign')
    if not it.count():
        return '(右鍵無 #ctx-assign)'
    it.click()
    dlg(mg, who)
    return mg.evaluate(
        "()=>{const m=document.getElementById('msg');return m?m.textContent.trim():null;}")


def main():
    info, log = seed()
    print('=' * 96)
    print('R2 · UAT 缺陷收尾：補 100-2 對照組 ＋ 重跑 U4／U5')
    print('=' * 96)
    if not info:
        print('種子失敗：' + log[:500])
        return 2
    print('種子：%s' % json.dumps(info, ensure_ascii=False))

    srv = start()
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            try:
                mg = br.new_context(viewport={'width': 1500, 'height': 950}).new_page()
                login(mg, 'umgr')
                mg.goto(BASE + '/ie-list', wait_until='networkidle')
                mg.wait_for_timeout(900)

                seen = mg.evaluate(
                    "()=>[...new Set([...document.querySelectorAll('tr.mrow')]"
                    ".map(t=>t.dataset.key))]")
                ck('P-0 前提：manager 端看得到 100-1 與 100-2 兩個 Model',
                   '100-1' in seen and '100-2' in seen, '實得 %s' % seen)

                # ── U4：只分派 100-1，**不分派** 100-2 ────────────────────
                msg = assign_via_ui(mg, '100-1', 'ued')
                print('\n【U4】分派 100-1 → ued，訊息：%s' % msg)
                ck('U4  manager 用 UI 把 100-1 分派給 ued',
                   bool(msg) and '已分派' in str(msg), '訊息=%s' % msg)

                # ── U5：editor 端量測 ────────────────────────────────────
                ed = br.new_context(viewport={'width': 1500, 'height': 950}).new_page()
                login(ed, 'ued')
                ed.goto(BASE + '/ie-list', wait_until='networkidle')
                ed.wait_for_timeout(900)
                u5 = ed.evaluate(PROBE_JS)
                print('\n【U5】editor 列表：%s'
                      % json.dumps({k: u5[k] for k in ('total', 'mine', 'ro')},
                                   ensure_ascii=False))
                print('      mine=%s  ro=%s' % (u5['mine_keys'], u5['ro_keys']))

                ck('R2-1 D  探針輸出 {"total":4,"mine":2,"ro":2}',
                   u5['total'] == 4 and u5['mine'] == 2 and u5['ro'] == 2,
                   json.dumps({k: u5[k] for k in ('total', 'mine', 'ro')},
                              ensure_ascii=False))
                ck('R2-1 D  100-2 的列 data-readonly="1"（每一列都是）',
                   u5['m2_rows'] > 0 and u5['m2_ro'] == u5['m2_rows'],
                   '100-2 共 %d 列，其中 readonly %d 列' % (u5['m2_rows'], u5['m2_ro']))
                ck('R2-1  mine 是 100-1、ro 是 100-2（不是剛好數字對但認錯人）',
                   u5['mine_keys'] == ['100-1'] and u5['ro_keys'] == ['100-2'],
                   'mine=%s ro=%s' % (u5['mine_keys'], u5['ro_keys']))
                ck('U5  「看得到」：未分派的 100-2 仍在列表上（不是被藏起來）',
                   u5['m2_rows'] == 2, '100-2 列數=%d' % u5['m2_rows'])

                # ── 紅向：把 100-2 也分派掉 → ro 必須歸零 ────────────────
                #   證 ro=2 是「沒分派」造成的，不是「畫面永遠標唯讀」。
                print('\n── 紅向：把 100-2 也分派給 ued，ro 必須轉 0 ──')
                msg2 = assign_via_ui(mg, '100-2', 'ued')
                print('   分派 100-2 訊息：%s' % msg2)
                ed.reload(wait_until='networkidle')
                ed.wait_for_timeout(1200)
                u5b = ed.evaluate(PROBE_JS)
                print('   紅向後 editor 列表：%s'
                      % json.dumps({k: u5b[k] for k in ('total', 'mine', 'ro')},
                                   ensure_ascii=False))
                ck('紅向  兩個都分派後 ro 轉 0（證 ro 反映的是分派，不是恆為唯讀）',
                   u5b['ro'] == 0 and u5b['mine'] == 4 and u5b['total'] == 4,
                   json.dumps({k: u5b[k] for k in ('total', 'mine', 'ro')},
                              ensure_ascii=False))
                ck('紅向  100-2 的列不再帶 data-readonly',
                   u5b['m2_ro'] == 0, '100-2 readonly 列數=%d' % u5b['m2_ro'])
            finally:
                br.close()
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except Exception:
            srv.kill()

    g = sum(1 for _, ok in R if ok)
    r = len(R) - g
    print('\n' + '=' * 96)
    print('%d 綠 / %d 紅   （共 %d 條）' % (g, r, len(R)))
    for n, ok in R:
        if not ok:
            print('  紅 - %s' % n)
    print('=' * 96)
    return 0 if r == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
