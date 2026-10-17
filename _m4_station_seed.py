# -*- coding: utf-8 -*-
r"""★常駐站(5140)佈置:★讓 M-4 的【合 / 解除】在站上★真的按得動。

★為什麼要這一步(★實得,不是猜):
  · model1 的唯一那一版 = ★已通過 ⇒ 畫面 `LOCKED=True` ⇒ ★合鈕 0(★這是對的行為)
  · model3 有草稿版,★但 `UNASSIGNED=True` 而且 裁斷機 ★0 列 ⇒ ★也按不動
  ⇒ ★Jim 照現況點進去看不到「合」。★∴ 走【正常動線】把它佈置好:
     manager 右鍵分派給 editor → editor 逐格填三道 → ★存檔。
★★只做佈置,★不動任何一行產品碼。
"""
import json
import os
import sqlite3
import sys

os.environ['SIM7_PORT'] = '5140'          # ★指向常駐站(★不啟新 server)
import sim7_env as E                       # noqa: E402
import s3_verify as S3                     # noqa: E402
import sim7_act1 as A1                     # noqa: E402

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

STATION_DB = r'D:\smartpn-station\station.db'
MID = 3
ZONE = '裁斷機'
# ★這一區★沒有【工序名】欄(★只有部件名)—— ★實得:三個環境掃出來的
#   input class 都只有 `part`。★挑選清單的名稱欄本來就會退到部件名。
ROWS = [
    {'mat_cat': 'PU', 'part_name': '鞋面A', 'layers_per_cut': 4,
     'qty_per_pair': 2, 'cut_per_hour': 300, 'interlock_cut': 2,
     'allowance_pct': 12, 'actual_operators': 3},
    {'mat_cat': 'PU', 'part_name': '鞋面B', 'layers_per_cut': 5,
     'qty_per_pair': 2, 'cut_per_hour': 240, 'interlock_cut': 2,
     'allowance_pct': 12, 'actual_operators': 4},
    {'mat_cat': 'PU', 'part_name': '鞋面C', 'layers_per_cut': 6,
     'qty_per_pair': 1, 'cut_per_hour': 360, 'interlock_cut': 2,
     'allowance_pct': 12, 'actual_operators': 5},
]

ENTRY = r"""() => {
  const vis = e => e.offsetParent !== null;
  return {合鈕: [...document.querySelectorAll('button.btn-merge-row')].filter(vis).length,
    解除鈕: [...document.querySelectorAll('button.btn-unmerge')].filter(vis).length,
    列數: document.querySelectorAll('table.zt tbody tr[data-seq]:not([data-newrow])').length,
    LOCKED: typeof LOCKED !== 'undefined' && LOCKED,
    PENDING: typeof PENDING !== 'undefined' && PENDING,
    UNASSIGNED: typeof UNASSIGNED !== 'undefined' && UNASSIGNED};
}"""


def sdb(sql, args=()):
    c = sqlite3.connect('file:%s?mode=ro' % STATION_DB.replace('\\', '/'), uri=True)
    try:
        return [list(r) for r in c.execute(sql, args)]
    finally:
        c.close()


def main():
    rep = {'網址': E.BASE, 'model': MID}
    out = os.path.join((os.environ.get('SMARTPN_TEST_OUT') or os.path.join(__import__('tempfile').gettempdir(), 'smartpn_test_out')),
                       '_m4_station_seed_out.json')
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch(headless='--headless' in sys.argv)
        try:
            rep['前_分派'] = sdb('SELECT id, header_id, user_id FROM ie_assignments')
            # ── ① manager 真右鍵分派 ────────────────────────────────────
            cm = br.new_context(viewport={'width': 1900, 'height': 1080})
            mg = cm.new_page()
            E.login(mg, 'manager')
            mg.goto(E.BASE + '/ie-list', wait_until='networkidle')
            mg.wait_for_timeout(1800)
            row = mg.locator('tr.mrow[data-model="%d"]' % MID).first
            rep['分派_找到那一列'] = row.count() > 0
            if row.count():
                A1.ctx_on(mg, row, 'ctx-assign')
                A1.dlg_prompt(mg, E.USERS['editor'])
                mg.wait_for_timeout(1500)
            rep['後_分派'] = sdb('SELECT id, header_id, user_id FROM ie_assignments')

            # ── ② editor 逐格填三道 → 存檔 ──────────────────────────────
            ce = br.new_context(viewport={'width': 1900, 'height': 1080})
            ed = ce.new_page()
            E.login(ed, 'editor')
            url = '%s/ie-edit?model_id=%d&eolr=60&segment=cutting' % (E.BASE, MID)
            bad = []
            for i, r in enumerate(ROWS):
                ed.goto(url, wait_until='networkidle')
                ed.wait_for_timeout(1800)
                z0 = S3.read_zone(ed, ZONE)
                if not z0:
                    bad.append((i, '畫面上沒有這個分區'))
                    break
                nr = [x for x in z0['rows'] if x['isnew']]
                if not nr:
                    bad.append((i, '沒有可填的新列'))
                    break
                seq = nr[-1]['seq']
                for k, v in r.items():
                    ok, why = S3.type_cell(ed, ZONE, seq, S3.SRC_CLASS.get(k, 's-' + k), v)
                    if not ok:
                        bad.append((i, k, why))
                ed.locator('#btn-save').click()
                ed.wait_for_timeout(2500)
            rep['填值_打不進去的格'] = bad

            # ── ③ 佈置完之後:★合鈕真的出現了嗎 ──────────────────────────
            ed.goto(url, wait_until='networkidle')
            ed.wait_for_timeout(2000)
            rep['佈置後_入口'] = ed.evaluate(ENTRY)
            E.shot(ed, 'M4站_佈置後_editor看得到合')
            rep['佈置後_DB列'] = sdb(
                'SELECT id, seq, zone, process_name FROM model_ie_process '
                'WHERE model_id=? ORDER BY seq', (MID,))
            rep['佈置後_DB實際人數'] = sdb(
                'SELECT p.seq, a.eolr, a.actual_operators FROM model_ie_row_actual a '
                'JOIN model_ie_process p ON p.id=a.row_id WHERE p.model_id=? '
                'ORDER BY p.seq, a.eolr', (MID,))
            # ★真的按一下「合」,★確認清單開得起來(★開完就關,★不留合併群給 Jim)
            mb = ed.locator('button.btn-merge-row').first
            if mb.count():
                S3.bring_into_view(ed, mb)
                mb.click()
                ed.wait_for_timeout(800)
                rep['佈置後_清單打得開'] = ed.evaluate(
                    "()=>{const m=document.getElementById('merge-pick-mask');"
                    "return m?{open:true,列數:m.querySelectorAll('tr[data-mpick-seq]').length,"
                    "有合計人數欄:!!document.getElementById('merge-pick-hc')}:{open:false}}")
                E.shot(ed, 'M4站_佈置後_合挑選清單')
                ed.keyboard.press('Escape')
                ed.wait_for_timeout(500)
            rep['佈置後_有沒有留下合併群'] = sdb(
                'SELECT id, seqs FROM model_ie_process_group WHERE model_id=?', (MID,))
        finally:
            br.close()
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print('落檔:%s' % out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
