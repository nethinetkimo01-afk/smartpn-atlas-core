# -*- coding: utf-8 -*-
"""summary_tab_check.py -- IE 總表頁簽制與總結欄位 自檢(規格書修正單_20261008_總表頁簽與總結欄位 第七節 (a)~(n),十四步)。

在【演練複本】上跑(tools/rehearsal.py:複製庫 → 起臨時站 → 跑完關站刪複本),不動 5140 的資料、不留測試型體。
全庫逐顆 Model、逐版、逐 EOLR 跑:每一列的數字都拿【編輯頁】(/api/model/<id>/ie)那一邊獨立算的各段合計來對。

★★防呆(寫死在這裡,不得改;依 規格書修正單_20261008c_60與120對照表更正.md,它取代 10-08b 第一節與原單 (g)):
   60 與 120 只有「裁斷+針車 PPH」與「四段標時 / 四部門總標時」相同 —— 自檢只對這兩類要求相同(而且只在實際人數沒被人工改過的資料上);
   成型 PPH、STF PPH、CSA PPH、C2B PPH 在 60 與 120 不同,人數裁斷/針車 2 倍、STF 相同、成型與 CSA/C2B 不成比例 —— 全部是正確行為
   (成型UV 與 STF 每列 EOLR 固定 190)。兩個方向都不准為了讓數字看起來一致或不一致去改公式;其餘欄位本檔只驗公式本身。
用法:python tools\\summary_tab_check.py        輸出截圖:D:\\smartpn-datacenter\\DC\\5_產出\\更新包\\總表頁簽_自驗\\
"""
import io
import json
import math
import os
import re
import sqlite3
import sys
import tempfile
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', 'flask_backend')))
_TMP = tempfile.mkdtemp(prefix='sumchk_')
os.environ['ATLAS_BACKUP_DIR'] = os.path.join(_TMP, 'bk')                 # 匯入前自動備份只落在暫存夾
os.environ['ATLAS_BACKUP_SHARE'] = r'\\127.0.0.1\no_such_share_xyz\x'     # 共享連不上(本機照備),不碰真共享
from playwright.sync_api import sync_playwright   # noqa: E402
from rehearsal import Rehearsal                    # noqa: E402

OUT = r'D:\smartpn-datacenter\DC\5_產出\更新包\總表頁簽_自驗'
os.makedirs(OUT, exist_ok=True)
RES = []
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TABS = [('hc', '人數'), ('pph', 'PPH'), ('std', '標時'), ('eff', '效率對比'), ('info', '鞋型資訊')]
TAB_COLS = {'hc': ['裁斷', '針車', '成型', 'STF', 'CSA', 'C2B'], 'pph': ['裁斷+針車', '成型', 'STF', 'CSA', 'C2B'],
            'std': ['裁斷', '針車', '成型', 'STF', '四部門總標時'],
            'eff': ['編制人數 CS', '編制人數 Assembly', '編制人數 Stockfitting', 'E-PPH CSA', 'E-PPH C2B', 'Diff CSA', 'Diff C2B'],
            'info': ['材料類', 'Category', '顏色', '中碼數', '大底碼']}
FIXED9 = ['我的', '季度', '鞋名', 'Model', 'ART', 'Labor count', 'EOLR', 'Eff CSA', 'Eff C2B']        # editor:9 欄
FIXED = FIXED9[1:]                                                                            # 其他角色(本檔用 manager 登入):8 欄,沒有「我的」
SK = {'unlocked_all_dash': 0}


def ck(fid, name, ok, got=''):
    RES.append((fid, name, bool(ok), str(got)[:400]))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))
    sys.stdout.flush()


def near(a, b, tol=1e-9):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol * max(1.0, abs(float(a)), abs(float(b)))


def main():
    import database as dbm
    cfg = dbm.summary_config()
    # ───────── 純函式:手算期望值(不靠任何庫)─────────
    v = dbm.summary_row_values(60, True, {'cutting': 20.5, 'stitching': 15.0, 'assembly': 10.0, 'stf': 13.0}, {'cutting': 100.0, 'stitching': 90.0, 'assembly': 80.0, 'stf': 70.0},
                               {'hc_cs': 30.0, 'hc_assembly': 15.0, 'hc_stf': 14.0}, cfg)
    ck('P1', '(f) 進位:CSA = 20.5+15+10 = 45.5 → 46;C2B = 45.5+13 = 58.5 → 59;其餘欄位保留小數(裁斷 20.5 不進位)',
       v['hc']['csa'] == 46 and v['hc']['c2b'] == 59 and v['hc']['cutting'] == 20.5, v['hc'])
    ck('P2', '(f) 浮點雜訊不得被進位:45.0000000001 → 45(不是 46);45.000001 → 46',
       dbm._ceil_int(45.0000000001) == 45 and dbm._ceil_int(45.000001) == 46 and dbm._ceil_int(45.0) == 45 and dbm._ceil_int(None) is None, '')
    ck('P3', 'PPH 公式 = EOLR ÷ 該段人數(用未進位的人數;分段是 裁斷+針車 / 成型 / STF / CSA / C2B):60÷35.5、60÷10、60÷13、60÷45.5、60÷58.5',
       near(v['pph']['cs'], 60 / 35.5) and near(v['pph']['assembly'], 6.0) and near(v['pph']['stf'], 60 / 13.0) and near(v['pph']['csa'], 60 / 45.5) and near(v['pph']['c2b'], 60 / 58.5), v['pph'])
    ck('P4', '標時:四段標時相加 = 100+90+80+70 = 340', v['std']['total'] == 340.0, v['std'])
    ck('P5', '效率對比公式:編制人數 CSA = 30+15 = 45、C2B = 45+14 = 59;E-PPH = (0.8÷編制人數)×233;Diff = PPH − E-PPH;Eff = PPH × 編制人數 ÷ 233(常數取自設定檔 233 / 0.8)',
       cfg == {'eff_divisor': 233.0, 'target_ratio': 0.8} and near(v['eff']['e_pph_csa'], 0.8 / 45 * 233) and near(v['eff']['e_pph_c2b'], 0.8 / 59 * 233)
       and near(v['eff']['diff_csa'], 60 / 45.5 - 0.8 / 45 * 233) and near(v['eff']['diff_c2b'], 60 / 58.5 - 0.8 / 59 * 233)
       and near(v['eff_csa'], (60 / 45.5) * 45 / 233) and near(v['eff_c2b'], (60 / 58.5) * 59 / 233), (cfg, v['eff'], v['eff_csa']))
    v2 = dbm.summary_row_values(60, True, {'cutting': 20.5, 'stitching': 15.0, 'assembly': 10.0, 'stf': 13.0}, {'cutting': 100.0, 'stitching': 90.0, 'assembly': 80.0, 'stf': 70.0}, {}, cfg)
    ck('P6', '(i) 還沒導入:編制人數 / E-PPH / Diff / Eff 全是 None(畫面「—」),而人數 / PPH / 標時照算,不受影響',
       all(x is None for x in v2['eff'].values()) and v2['eff_csa'] is None and v2['eff_c2b'] is None and v2['hc']['csa'] == 46 and v2['pph']['csa'] is not None and v2['std']['total'] == 340.0, v2['eff'])
    v3 = dbm.summary_row_values(60, False, {'cutting': 20.5, 'stitching': 15.0, 'assembly': 10.0, 'stf': 13.0}, {'cutting': 100.0}, {'hc_cs': 1.0, 'hc_assembly': 1.0, 'hc_stf': 1.0}, cfg)
    ck('P7', '(h) 沒有鎖定版:就算有「草稿」數字與導入值,人數/PPH/標時/效率對比/Eff 全部 None(不取草稿值)',
       all(x is None for g in ('hc', 'pph', 'std', 'eff') for x in v3[g].values()) and v3['eff_csa'] is None, v3)
    v4 = dbm.summary_row_values(120, True, {'cutting': 41.0, 'stitching': 30.0, 'assembly': 20.0, 'stf': 26.0}, {'cutting': 100.0, 'stitching': 90.0, 'assembly': 80.0, 'stf': 70.0}, {}, cfg)
    ck('P8', '(g) 人數同比例放大(120 = 60 的 2 倍)→ PPH 完全相同、標時完全相同、人數成比例 —— 全部是正確結果,不是錯誤',
       all(near(v['pph'][k], v4['pph'][k]) for k in ('cs', 'assembly', 'stf', 'csa', 'c2b')) and v['std'] == v4['std'] | {} and near(v4['hc']['cutting'], 2 * v['hc']['cutting']), (v['pph'], v4['pph']))
    v5 = dbm.summary_row_values(60, True, {'cutting': 5.0, 'stitching': None, 'assembly': 4.0, 'stf': 3.0}, {'cutting': 1.0, 'stitching': None, 'assembly': 1.0, 'stf': 1.0}, {}, cfg)
    ck('P9', '缺一段(針車沒有值):CSA / C2B / 裁斷+針車 PPH / 四部門總標時 都是 None(不拿缺的當 0 去算出一個看起來正常的錯數字);沒缺的照算',
       v5['hc']['csa'] is None and v5['hc']['c2b'] is None and v5['pph']['cs'] is None and v5['std']['total'] is None and v5['hc']['cutting'] == 5.0 and near(v5['pph']['assembly'], 15.0), v5)
    v6 = dbm.summary_row_values(60, True, {'cutting': 1.0, 'stitching': 1.0, 'assembly': 1.0, 'stf': 1.0}, {}, {'hc_cs': 0.0, 'hc_assembly': 0.0, 'hc_stf': 0.0}, cfg)
    ck('P10', '編制人數是 0 → E-PPH / Diff / Eff 都是 None(不除以零、不顯示 0 或錯誤)', v6['eff']['e_pph_csa'] is None and v6['eff_csa'] is not None and v6['eff']['diff_csa'] is None, v6['eff'])

    if os.environ.get('SUMMARY_CHECK_PURE_ONLY'):          # 紅向實證用:只跑上面那組純函式斷言(_mut_summary.py 會先把公式弄壞再叫它)
        bad = [r for r in RES if not r[2]]
        print('純函式斷言:共 %d 條,沒過 %d' % (len(RES), len(bad)))
        sys.exit(1 if bad else 0)
    # ───────── 演練站 ─────────
    with Rehearsal() as rh, sync_playwright() as p:
        base, dbp = rh.base, rh.db
        # ★夜間工單 20261012 第三項:演練用的 Model / ART 從來源庫讀(rh.*),不寫死 GD-M3 / A-301 / model_id=3
        GD, A1, A2, MID = rh.key, rh.art, rh.art + '-2', rh.model      # GD = 該 Model 的編號(複本裡若是空的,Rehearsal 先補一個)
        br = p.chromium.launch()

        def login(user, pw='sim2026'):
            pg = br.new_page(viewport={'width': 1500, 'height': 900})
            pg.on('dialog', lambda d: d.accept())
            pg.goto(base + '/login')
            pg.locator('#username').fill(user)
            pg.locator('#password').fill(pw)
            pg.keyboard.press('Enter')
            pg.wait_for_url(re.compile(r'/(app|change-password)'), timeout=20000)
            pg.wait_for_load_state('networkidle')
            return pg

        def api(pg, m, path, body=None):
            return pg.evaluate("""async([m,p,b])=>{const r=await fetch(p,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
                let j=null;try{j=await r.json()}catch(e){} return {s:r.status,j:j}}""", [m, path, body])

        def q(sql, *a):
            c = sqlite3.connect(dbp, timeout=30)
            c.row_factory = sqlite3.Row
            try:
                return [dict(r) for r in c.execute(sql, a)]
            finally:
                c.close()

        def exe(sql, *a):
            c = sqlite3.connect(dbp, timeout=30)
            try:
                c.execute(sql, a)
                c.commit()
            finally:
                c.close()
        # 本檢查的起點是『導入表是空的』(導入前):來源庫現在帶著舊系統匯入時補的季度/材料類 522 列,只在演練複本裡先清掉,才量得到『導入前』與『導入後』的差別
        exe('DELETE FROM model_art_info')

        pm = login('manager')
        # 夾具:GD-M3 再掛第二個 ART(同一個 Model 兩個 ART);一個沒有任何版本的新 Model;再補 120 個空 Model(要捲到第 100 列)
        r = api(pm, 'POST', '/api/model/%d/add_art' % MID, {'art': A2})
        ck('S0a', '夾具:演練 Model(從來源庫讀)掛第二個 ART', r['s'] == 200, r)
        r = api(pm, 'POST', '/api/model/create', {'model_key': 'CK-NOLOCK', 'display_name': 'CK-SHOE'})
        mid_nolock = (r['j'] or {}).get('model_id') or (r['j'] or {}).get('id')
        r2 = api(pm, 'POST', '/api/model/%s/add_art' % mid_nolock, {'art': 'N-001'}) if mid_nolock else {'s': 0}
        ck('S0b', '夾具:沒有任何版本的新 Model(CK-NOLOCK,ART N-001)', mid_nolock and r2['s'] == 200, (r, r2))
        for i in range(120):
            api(pm, 'POST', '/api/model/create', {'model_key': 'ZZ-%03d' % i, 'display_name': 'ZZ-SHOE'})
        nmodels = q('SELECT COUNT(*) AS n FROM model')[0]['n']
        ck('S0c', '夾具:庫裡共 %d 個 Model(≥ 120,可以捲到第 100 列)' % nmodels, nmodels >= 120, nmodels)
        pm.goto(base + '/ie-list')
        pm.wait_for_selector('#grid tr.mrow', timeout=20000)
        pm.wait_for_timeout(1200)

        # ═══ (a) 五個頁簽;點任一個,右側整組欄位換掉,不需要左右拉 ═══
        names = pm.evaluate("[...document.querySelectorAll('#gtabs button.gtab')].map(b=>b.textContent.trim())")
        okA = names == [n for _k, n in TABS]
        detA = {}
        for k, nm in TABS:
            pm.click('button.gtab[data-gtab=%s]' % k)
            pm.wait_for_timeout(150)
            vis = pm.evaluate("[...document.querySelectorAll('#grid thead tr.hdr th')].filter(t=>t.offsetParent!==null).map(t=>t.textContent.trim())")
            detA[k] = vis
            okA = okA and vis == FIXED + TAB_COLS[k]
        ck('a', '(a) 總表上方五個頁簽「人數 / PPH / 標時 / 效率對比 / 鞋型資訊」;點哪個,右側整組欄位換成那一組(固定欄 + 該組欄位,別組欄位看不見)', okA, (names, detA))

        # ═══ (b)(c) 捲到第 100 列切頁簽:位置不變、列不變、列高不變;固定 9 欄凍結在左、切頁簽時完全不動 ═══
        pm.click('button.gtab[data-gtab=hc]')
        pm.wait_for_timeout(200)
        snap = lambda: pm.evaluate("""()=>{
            const w=document.querySelector('.wrap');
            const rows=[...document.querySelectorAll('#grid tbody tr.mrow')];
            const mid=rows[Math.min(100,rows.length-1)];
            const fx=[...document.querySelectorAll('#grid thead th')].filter(t=>t.dataset.col).map(t=>Math.round(t.getBoundingClientRect().left*10)/10);
            const fxc=[...mid.cells].filter(c=>/mineflag|season-cell|shoe|mk|arts-cell|labor-cell|eolr-cell|effcsa-cell|effc2b-cell/.test(c.className)).map(c=>Math.round(c.getBoundingClientRect().left*10)/10);
            return {top:w.scrollTop, n:rows.length, keys:rows.map(r=>r.dataset.key+'|'+r.dataset.art+'|'+r.dataset.eolr).join(';'),
                    heights:rows.map(r=>Math.round(r.getBoundingClientRect().height*10)/10).join(','), fx:fx, fxc:fxc,
                    midkey:mid.dataset.key, midtop:Math.round((mid.getBoundingClientRect().top - w.getBoundingClientRect().top)*10)/10, scrollW:w.scrollWidth, clientW:w.clientWidth}}""")
        pm.evaluate("""()=>{const w=document.querySelector('.wrap'); const rows=[...document.querySelectorAll('#grid tbody tr.mrow')];
            const t=rows[Math.min(100,rows.length-1)]; w.scrollTop = t.offsetTop - 60;}""")
        pm.wait_for_timeout(300)
        s0 = snap()
        seq = [s0]
        for k, _n in TABS[1:] + TABS[:1]:
            pm.click('button.gtab[data-gtab=%s]' % k)
            pm.wait_for_timeout(250)
            seq.append(snap())
        pm.screenshot(path=os.path.join(OUT, 'b_捲到第100列切頁簽後位置不變.png'))
        same = lambda f: all(x[f] == s0[f] for x in seq)
        ck('b', '(b) 捲到第 %d 列(庫裡 %d 列)來回切五個頁簽:捲動位置 %s 不變、列的順序不變、每列高度不變、那一列離視窗頂的距離 %s 不變'
           % (101 if s0['n'] > 100 else s0['n'], s0['n'], s0['top'], s0['midtop']), s0['n'] > 100 and s0['top'] > 500 and same('top') and same('keys') and same('heights') and same('midtop') and same('n'),
           {k: [x[k] for x in seq] for k in ('top', 'midtop')})
        # 固定 9 欄:th 與資料格的 left 一律不變(含橫向捲動之後)
        pm.set_viewport_size({'width': 1000, 'height': 900})        # 窄一點,右側欄位才會超出畫面、才有得橫向捲
        pm.wait_for_timeout(300)
        s0 = snap()
        pm.click('button.gtab[data-gtab=eff]')
        pm.wait_for_timeout(200)
        pm.evaluate("()=>{document.querySelector('.wrap').scrollLeft = 400}")
        pm.wait_for_timeout(200)
        sx = snap()
        pm.click('button.gtab[data-gtab=info]')
        pm.wait_for_timeout(200)
        sy = snap()
        frozen = pm.evaluate("[...document.querySelectorAll('#grid thead th[data-col]')].map(t=>getComputedStyle(t).position)")
        ck('c', '(c) 固定區凍結在左(sticky;manager 8 欄):切頁簽前後、橫向捲動 400px 之後,欄的位置逐欄不變;欄序 = 季度/鞋名/Model/ART/Labor count/EOLR/Eff CSA/Eff C2B',
           len(frozen) == 8 and all(x == 'sticky' for x in frozen) and all(abs(a - b) <= 1.0 for a, b in zip(sx['fx'] + sx['fxc'], s0['fx'] + s0['fxc'])) and sx['fx'] == sy['fx'] and sx['fxc'] == sy['fxc']
           and pm.evaluate("[...document.querySelectorAll('#grid thead th[data-col]')].map(t=>t.textContent.trim())") == FIXED, (s0['fx'], sx['fx'], sy['fx']))
        pm.evaluate("()=>{const w=document.querySelector('.wrap'); w.scrollLeft=0; w.scrollTop=0}")
        pm.set_viewport_size({'width': 1500, 'height': 900})

        # ═══ 鎖定資料表:API 與編輯頁各段合計逐列對 ═══
        summ = api(pm, 'GET', '/api/ie_summary')['j']
        rows = summ['rows']
        appr = {(r['model_id'], r['eolr']): r['stage_id'] for r in q('SELECT model_id, eolr, stage_id FROM model_ie_stage_approved')}
        bad_e, n_checked = [], 0
        for r in rows:
            key = (r['model_id'], r['eolr'])
            if key not in appr:
                continue
            for seg in SEGS:
                sh = api(pm, 'GET', '/api/model/%d/ie?eolr=%d&segment=%s&stage_id=%d' % (r['model_id'], r['eolr'], seg, appr[key]))['j']
                eact, estd = sh.get('seg_actual'), sh.get('seg_ie_sec')
                n_checked += 1
                if not (near(eact, r['hc'][seg]) or (eact is None and r['hc'][seg] is None)) or not (near(estd, r['std'][seg]) or (estd is None and r['std'][seg] is None)):
                    bad_e.append((r['model_key'], r['art'], r['eolr'], seg, eact, r['hc'][seg], estd, r['std'][seg]))
        ck('e', '(e) 有鎖定版的列:人數、標時與該鎖定版【編輯頁】各段合計逐段一致(全庫 %d 列 × 四段,比對 %d 次,不符 %d)' % (len(rows), n_checked, len(bad_e)), n_checked > 0 and not bad_e, bad_e[:3])
        locked_rows = [r for r in rows if r['locked']]
        # 公式逐列再算一次(獨立於 summary_row_values 的呼叫路徑)
        bad_f = []
        for r in locked_rows:
            h = r['hc']
            if None in (h['cutting'], h['stitching'], h['assembly']):
                continue
            csa_raw = h['cutting'] + h['stitching'] + h['assembly']
            c2b_raw = csa_raw + h['stf'] if h['stf'] is not None else None
            ok = (h['csa'] == math.ceil(round(csa_raw, 6)) and near(r['pph']['csa'], r['eolr'] / csa_raw) and near(r['pph']['cs'], r['eolr'] / (h['cutting'] + h['stitching']))
                  and near(r['pph']['assembly'], r['eolr'] / h['assembly']) and (c2b_raw is None or (h['c2b'] == math.ceil(round(c2b_raw, 6)) and near(r['pph']['c2b'], r['eolr'] / c2b_raw)))
                  and (h['stf'] is None or near(r['pph']['stf'], r['eolr'] / h['stf'])))
            if not ok:
                bad_f.append((r['model_key'], r['art'], r['eolr']))
        ck('f', '(f) 全庫逐列:CSA/C2B 進位正確(無條件進位到整數)、PPH = EOLR ÷ 該段人數(裁斷+針車 / 成型 / STF / CSA / C2B),其餘欄位不進位(%d 列,不符 %d)' % (len(locked_rows), len(bad_f)), locked_rows and not bad_f, bad_f[:3])
        # UI 上的文字也要對(人數頁簽 CSA 是整數、其他是 1 位小數)
        pm.click('button.gtab[data-gtab=hc]')
        pm.wait_for_timeout(200)
        cells = pm.evaluate("[...document.querySelectorAll('#grid tbody tr.mrow[data-model=\"%d\"]')].map(r=>({art:r.dataset.art,eolr:r.dataset.eolr,vals:[...r.querySelectorAll('td.g-hc')].map(c=>c.textContent.trim())}))" % MID)
        gd = [r for r in rows if r['model_key'] == GD and r['locked']]
        okui = True
        for c in cells:
            rr = [x for x in gd if x['art'] in c['art'].split(',') and str(x['eolr']) == c['eolr']]      # 一列 = 鞋名(Model)+ EOLR,ART 逗號分隔(Model 欄匯空值 條 4)
            if not rr:
                okui = False
                continue
            h = rr[0]['hc']
            exp = ['%.1f' % h['cutting'], '%.1f' % h['stitching'], '%.1f' % h['assembly'], '%.1f' % h['stf'], str(h['csa']), str(h['c2b'])]
            okui = okui and c['vals'] == exp
        ck('f2', '(f) 畫面上人數頁簽的字:裁斷/針車/成型/STF 一位小數、CSA/C2B 整數,與 API 值一致', cells and okui, (cells[:2], gd[:1] and gd[0]['hc']))

        # ═══ (d) 同一 Model + ART 的 60 與 120 上下兩列、前六欄上下合併 ═══
        info = pm.evaluate("""(mid)=>{const out=[]; document.querySelectorAll('#grid tbody tr.mrow[data-model="'+mid+'"]').forEach(r=>{
            const m={}; for(const c of ['mineflag','season-cell','shoe','mk','arts-cell','labor-cell']){const e=r.querySelector('td.'+c); m[c]=e?e.rowSpan:0}
            out.push({art:r.dataset.art, eolr:r.dataset.eolr, rs:m, own:[...r.cells].filter(c=>/eolr-cell|effcsa-cell|effc2b-cell/.test(c.className)).length, artsText:(r.querySelector('td.arts-cell')||{}).innerText||''})}); return out}""", str(MID))
        a301 = info      # 一列 = 鞋名(Model)+ EOLR(Model欄匯空值 條 4):這個 Model 的 60 與 120 兩列
        okd = len(a301) == 2 and [x['eolr'] for x in a301] == ['60', '120'] and all(v == 2 for k, v in a301[0]['rs'].items() if k != 'mineflag') and a301[0]['rs']['mineflag'] == 0 and all(v == 0 for v in a301[1]['rs'].values()) and all(x['own'] == 3 for x in a301)
        arts_seen = sorted(x.strip() for x in a301[0]['artsText'].split(',')) if a301 else []
        ck('d', '(d) 一列 = 鞋名(Model)+ EOLR:60 與 120 是上下兩列;前面的欄(季度/鞋名/Model/ART/Labor count;editor 還有「我的」)上下合併成一格(rowspan=2),EOLR 與 Eff 兩欄各列各自一格;兩個 ART 逗號分隔放在同一格:%s' % arts_seen,
           okd and arts_seen == [A1, A2], info)
        pm.screenshot(path=os.path.join(OUT, 'd_60與120上下兩列_前六欄合併.png'))

        # ═══ (g) 60 與 120:實際人數沒被人工改過的資料 → PPH 完全相同、標時相同、人數成比例(★正確結果,不得判錯)═══
        # 目前的演練資料有人工覆寫過的實際人數(不成比例)——這是資料,本檔只驗公式。要驗 (g) 先把覆寫清掉(只在演練複本上)。
        stg = appr[(MID, 60)]
        rowids = [r['id'] for r in q('SELECT id FROM model_ie_process WHERE model_id=? AND stage_id=?', MID, stg)]
        ph = ','.join('?' * len(rowids))
        exe('DELETE FROM model_ie_row_actual WHERE row_id IN (%s)' % ph, *rowids)
        exe('DELETE FROM model_ie_post_actual WHERE row_id IN (%s)' % ph, *rowids)
        # ★2026-10-12(中樞 1045 條 1:實際人數不再預設等於理論人數,MP = Σ 實際人數、禁止頂替):『沒被人工改過 ⇒ 60 與 120 人數成比例』的前提不再自動成立。
        #   本檢查驗的是公式『PPH = EOLR ÷ 人數』:所以在演練複本上【造出前提】——每一道(四段全部)60 版填 3 人、120 版填 6 人(成比例;四段都有人數,(h)(i) 要求『人數頁籤照常有數字』才量得到),
        #   則裁斷+針車 PPH、四段標時、總標時 60 與 120 必須相同(判準一個字沒放寬;其餘欄位仍只驗公式)。
        exe('DELETE FROM model_ie_group_headcount WHERE group_id IN (SELECT id FROM model_ie_process_group WHERE model_id=?)', MID)      # 匯入帶來的合併群人數(各 EOLR 各一份、不成比例)也清掉,人數只來自下面造的那兩份
        exe("INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators,updated_by,updated_at) SELECT id,60,3,'rehearsal',datetime('now') FROM model_ie_process WHERE model_id=? AND stage_id=?", MID, stg)
        exe("INSERT INTO model_ie_row_actual(row_id,eolr,actual_operators,updated_by,updated_at) SELECT id,120,6,'rehearsal',datetime('now') FROM model_ie_process WHERE model_id=? AND stage_id=?", MID, stg)
        rows_g = api(pm, 'GET', '/api/ie_summary')['j']['rows']
        r60 = [r for r in rows_g if r['model_key'] == GD and r['art'] == A1 and r['eolr'] == 60][0]
        r120 = [r for r in rows_g if r['model_key'] == GD and r['art'] == A1 and r['eolr'] == 120][0]
        # ★依 規格書修正單_20261008c 的對照表(取代 10-08b 第一節那張):
        #   裁斷+針車 PPH、四段標時、四部門總標時 → 60 與 120【相同】(自檢只對這兩類要求相同);
        #   成型 PPH、STF PPH、CSA PPH、C2B PPH → 不同(成型UV 與 STF 每列 EOLR 固定 190,不隨 60/120);人數:裁斷/針車 2 倍、STF 相同、成型與 CSA/C2B 不成比例。
        #   ★兩個方向都不准為了讓數字看起來一致或不一致去改公式;其餘欄位本檔只驗「公式本身」(見 f / e),不驗 60 與 120 的關係。
        okg = near(r60['pph']['cs'], r120['pph']['cs']) and all(near(r60['std'][k], r120['std'][k]) for k in r60['std'])
        ck('g', '(g / 10-08c)實際人數沒被人工改過的資料:裁斷+針車 PPH 60 與 120 完全相同(%.6f = %.6f)、四段標時與四部門總標時完全相同(%.1f)—— 只對這兩類要求相同;其餘(成型/STF/CSA/C2B PPH、各段人數)只驗公式,不驗 60 與 120 的關係'
           % (r60['pph']['cs'], r120['pph']['cs'], r60['std']['total']), okg, (r60['pph'], r120['pph']))

        # ═══ (h) 沒有鎖定版的列:Eff 兩欄與五個頁簽全部「—」 ═══
        pm.reload()
        pm.wait_for_selector('#grid tr.mrow', timeout=20000)
        pm.wait_for_timeout(800)
        allv = {}
        for k, _n in TABS:
            pm.click('button.gtab[data-gtab=%s]' % k)
            pm.wait_for_timeout(150)
            allv[k] = pm.evaluate("""()=>[...document.querySelectorAll('#grid tbody tr.mrow[data-locked="0"]')].filter(r=>r.dataset.model).map(r=>[...r.cells].filter(c=>c.offsetParent!==null && /effcsa|effc2b|\\bg-/.test(c.className)).map(c=>c.textContent.trim()))""")
        unl = [x for k in allv for x in allv[k]]
        nl_rows = pm.evaluate("document.querySelectorAll('#grid tbody tr.mrow[data-locked=\"0\"][data-model]').length")
        ck('h', '(h) 沒有鎖定版的列(%d 列:無任何版本的 Model 與新建的 CK-NOLOCK):Eff 兩欄與五個頁簽的每一格都是「—」,沒有 0、沒有空白、沒有草稿值' % nl_rows,
           nl_rows >= 121 and unl and all(c == '—' for row in unl for c in row), [x for x in unl if any(c != '—' for c in x)][:2])
        # 半鎖定:只拿掉 120 的核准 → 60 仍有數字、120 全「—」(版本還在,只是沒有鎖定版)
        saved = q('SELECT * FROM model_ie_stage_approved WHERE model_id=%d AND eolr=120' % MID)[0]
        exe('DELETE FROM model_ie_stage_approved WHERE model_id=%d AND eolr=120' % MID)
        rows_h = api(pm, 'GET', '/api/ie_summary')['j']['rows']
        h60 = [r for r in rows_h if r['model_key'] == GD and r['eolr'] == 60][0]
        h120 = [r for r in rows_h if r['model_key'] == GD and r['eolr'] == 120][0]
        ck('h2', '(h) 只有 60 有鎖定版時:60 有數字、120 全部 None(不借 60 的數字、不取草稿)', h60['hc']['csa'] is not None and h120['locked'] is False
           and all(x is None for g in ('hc', 'pph', 'std', 'eff') for x in h120[g].values()) and h120['eff_csa'] is None, (h120['locked'], h120['hc']))
        cols = ','.join(saved.keys())
        exe('INSERT INTO model_ie_stage_approved (%s) VALUES (%s)' % (cols, ','.join('?' * len(saved))), *saved.values())

        # ═══ (i) 還沒導入:編制人數 / E-PPH / Diff / Eff / 鞋型資訊 / 季度 / Labor count 全「—」,三個數字頁簽不受影響 ═══
        pm.reload()
        pm.wait_for_selector('#grid tr.mrow', timeout=20000)
        pm.wait_for_timeout(800)
        tabtxt = {}
        for k, _n in TABS:
            pm.click('button.gtab[data-gtab=%s]' % k)
            pm.wait_for_timeout(150)
            tabtxt[k] = pm.evaluate("""(mid)=>[...document.querySelectorAll('#grid tbody tr.mrow[data-model="'+mid+'"]')].map(r=>({eolr:r.dataset.eolr, fixedImp:['season-cell','labor-cell','effcsa-cell','effc2b-cell'].map(c=>{const e=r.querySelector('td.'+c); return e?e.textContent.trim():null}),
                grp:[...r.querySelectorAll('td.g-'+document.getElementById('grid').dataset.tab)].map(c=>c.textContent.trim())}))""", str(MID))
            pm.screenshot(path=os.path.join(OUT, 'i_導入前_%s頁簽.png' % dict(TABS)[k].replace('/', '_')))
        n_import = q('SELECT COUNT(*) AS n FROM model_art_info')[0]['n']
        okI = n_import == 0 and all(all(v == '—' for v in x['fixedImp'] if v is not None) for x in tabtxt['hc'] if x['fixedImp'][0] is not None or True)
        okI = okI and all(c == '—' for x in tabtxt['eff'] for c in x['grp']) and all(c == '—' for x in tabtxt['info'] for c in x['grp'])
        okI = okI and all(c != '—' for x in tabtxt['hc'] for c in x['grp']) and all(c != '—' for x in tabtxt['pph'] for c in x['grp']) and all(c != '—' for x in tabtxt['std'] for c in x['grp'])
        ck('i', '(i) 導入前(導入表 %d 列):季度 / Labor count / Eff 兩欄 / 效率對比整頁(編制人數、E-PPH、Diff)/ 鞋型資訊整頁 全是「—」;人數、PPH、標時三個頁簽照常有數字' % n_import, okI, tabtxt)

        # ═══ (j)(k) 匯入:預覽(不寫)→ 確認 → 欄位出現值;含不存在的 Model+ART → 列在未對上清單、不建新 Model ═══
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Model', 'ART', '季度', '材料類', 'Category', '顏色', '中碼數', '大底碼', '編制人數_CS', '編制人數_Assembly', '編制人數_Stockfitting', 'Labor count', '多出來的欄'])
        ws.append([GD, A1, '2026Q4', 'Leather', 'Casual', 'Black', '9', 'L', 30, 15, 14, 59, 'x'])
        ws.append([GD, A2, '2026Q4', 'Mesh', 'Sport', 'White', '9.5', 'M', 10, 5, 4, 20, 'x'])
        ws.append(['CK-NOLOCK', 'N-001', '2026Q4', 'Mesh', 'Sport', 'Red', '8', 'S', 9, 9, 9, 7, None])
        ws.append(['NO-SUCH-MODEL', 'A-999', '2026Q4', 'Leather', None, None, None, None, 1, 1, 1, 1, None])
        ws.append([GD, 'NO-ART', '2026Q4', None, None, None, None, None, 1, 1, 1, 1, None])
        f1 = os.path.join(_TMP, '導入表_第一次.xlsx')
        wb.save(f1)
        models_before = q('SELECT COUNT(*) AS n FROM model')[0]['n']
        appr_before = q('SELECT * FROM model_ie_stage_approved ORDER BY model_id, eolr')
        stage_before = q('SELECT id, model_id, is_approved, stage_name FROM model_ie_stage ORDER BY id')
        rev_before = q('SELECT COUNT(*) AS n FROM ie_review')[0]['n']
        pm.click('#btn-summary-import')
        pm.wait_for_selector('#imp-file', timeout=5000)
        pm.set_input_files('#imp-file', f1)
        pm.click('#imp-go')
        pm.wait_for_selector('.imp-sum', timeout=15000)
        pm.wait_for_timeout(400)
        prev_text = pm.inner_text('#imp-out')
        pm.screenshot(path=os.path.join(OUT, 'j_匯入預覽_對上幾列未對上哪幾列哪些格會變.png'))
        n_after_prev = q('SELECT COUNT(*) AS n FROM model_art_info')[0]['n']
        ck('j1', '(j) 上傳後只出預覽、不寫入:預覽寫著共 5 列、對上 3 列、未對上 2 列、會改動 30 格(都是新填);庫裡導入表仍是 0 列', '共 5 列' in prev_text and '對上 3 列' in prev_text and '未對上 2 列' in prev_text
           and '會改動 30 格' in prev_text and n_after_prev == 0, (n_after_prev, prev_text[:300]))
        ck('k', '(k) 含不存在的 Model+ART:未對上清單列出 NO-SUCH-MODEL/A-999(系統裡沒有這個 Model)與 演練 Model/NO-ART(這個 Model 底下沒有掛這個 ART)', 'NO-SUCH-MODEL' in prev_text and '系統裡沒有這個 Model' in prev_text
           and 'NO-ART' in prev_text and '底下沒有掛這個 ART' in prev_text and '多出來的欄' in prev_text, prev_text[300:700])
        pm.click('#imp-ow')
        pm.wait_for_selector('.imp-ok', timeout=30000)
        done_text = pm.inner_text('#imp-out')
        pm.wait_for_timeout(1500)
        n_after = q('SELECT COUNT(*) AS n FROM model_art_info')[0]['n']
        models_after = q('SELECT COUNT(*) AS n FROM model')[0]['n']
        ck('k2', '(k) 確認匯入後:導入表 3 列(只有對得上的那三列)、Model 數不變(%d → %d,沒有為未對上的建新 Model)、匯入前備份檔存在' % (models_before, models_after),
           n_after == 3 and models_after == models_before and '改了 30 格' in done_text and any(f.endswith('.db') for f in os.listdir(os.environ['ATLAS_BACKUP_DIR'])), (n_after, done_text[:200], os.listdir(os.environ['ATLAS_BACKUP_DIR'])))
        # 欄位出現值
        rows_j = api(pm, 'GET', '/api/ie_summary')['j']['rows']
        a60 = [r for r in rows_j if r['model_key'] == GD and r['art'] == A1 and r['eolr'] == 60][0]
        a120 = [r for r in rows_j if r['model_key'] == GD and r['art'] == A1 and r['eolr'] == 120][0]
        b60 = [r for r in rows_j if r['model_key'] == GD and r['art'] == A2 and r['eolr'] == 60][0]
        exp_csa_eff = a60['pph']['csa'] * 45 / 233.0
        exp_c2b_eff = a60['pph']['c2b'] * 59 / 233.0
        ok_j = (a60['season'] == '2026Q4' and a60['labor_count'] == '59' and a60['material'] == 'Leather' and a60['mid_size'] == '9' and a60['outsole_size'] == 'L'
                and near(a60['eff']['hc_csa'], 45) and near(a60['eff']['hc_c2b'], 59) and near(a60['eff']['e_pph_csa'], 0.8 / 45 * 233) and near(a60['eff']['e_pph_c2b'], 0.8 / 59 * 233)
                and near(a60['eff']['diff_csa'], a60['pph']['csa'] - 0.8 / 45 * 233) and near(a60['eff_csa'], exp_csa_eff) and near(a60['eff_c2b'], exp_c2b_eff)
                and a120['season'] == '2026Q4' and near(a120['eff']['hc_csa'], 45) and b60['material'] == 'Mesh' and near(b60['eff']['hc_c2b'], 19))
        pm.reload()
        pm.wait_for_selector('#grid tr.mrow', timeout=20000)
        pm.wait_for_timeout(800)
        for k, nm in TABS:
            pm.click('button.gtab[data-gtab=%s]' % k)
            pm.wait_for_timeout(200)
            pm.screenshot(path=os.path.join(OUT, '導入後_%s頁簽.png' % nm.replace('/', '_')))
        rr_nl = [r for r in rows_j if r['model_key'] == 'CK-NOLOCK'][0]
        ck('h3', '(h) 沒有鎖定版的列即使導入了資料:鞋型資訊頁簽(材料類…大底碼)與 Eff / 效率對比 / 人數 / PPH / 標時 全部仍是「—」;季度 2026Q4、Labor count 7 照導入表顯示(它們在固定區)',
           rr_nl['season'] == '2026Q4' and rr_nl['labor_count'] == '7' and rr_nl['locked'] is False and all(rr_nl[k] is None for k in ('material', 'category', 'color', 'mid_size', 'outsole_size'))
           and rr_nl['eff_csa'] is None and all(x is None for g in ('hc', 'pph', 'std', 'eff') for x in rr_nl[g].values()), rr_nl)
        ck('j2', '(j) 確認後相關欄位出現值且公式對:季度 2026Q4、Labor count 59、編制人數 CSA=30+15=45、C2B=59、E-PPH = 0.8÷45×233、Diff、Eff CSA/C2B = PPH × 編制人數 ÷ 233;60 與 120 兩列顯示同一份導入資料;第二個 ART 用自己那一列',
           ok_j, (a60['eff'], a60['eff_csa'], a60['season']))

        # ═══ (l) 匯入記錄:誰、何時、檔名、對上幾列、改了哪幾格(舊值 → 新值)═══
        wb2 = openpyxl.Workbook()
        w2 = wb2.active
        w2.append(['Model', 'ART', '季度', '編制人數_CS'])
        w2.append([GD, A1, '2027Q1', 33])
        f2 = os.path.join(_TMP, '導入表_第二次.xlsx')
        wb2.save(f2)

        def upload(pg, path):
            return pg.evaluate("""async(b64)=>{const bin=atob(b64); const u=new Uint8Array(bin.length); for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
                const fd=new FormData(); fd.append('file', new Blob([u]), 'second.xlsx'); const r=await fetch('/api/summary/import/preview',{method:'POST',body:fd}); return {s:r.status,j:await r.json()}}""",
                               __import__('base64').b64encode(open(path, 'rb').read()).decode())
        pr = upload(pm, f2)
        ck('l0', '第二次預覽:2 格會改(季度 2026Q4 → 2027Q1;編制人數_CS 30 → 33),都是覆蓋舊值', pr['s'] == 200 and pr['j']['summary']['overwrite_cells'] == 2 and pr['j']['summary']['changed_cells'] == 2
           and {(c['label'], c['old'], c['new']) for c in pr['j']['changes']} == {('季度', '2026Q4', '2027Q1'), ('編制人數_CS', 30.0, 33.0)}, pr['j'].get('changes'))
        # 整批跳過:已有值的格不動
        cm = api(pm, 'POST', '/api/summary/import/commit', {'token': pr['j']['token'], 'mode': 'skip'})
        row_after_skip = q("SELECT season, hc_cs FROM model_art_info WHERE art=?", A1)[0]
        ck('l1', '(l) 「整批跳過」:已有值的格一格都不動(季度仍 2026Q4、CS 仍 30),跳過 2 格,實際改 0 格', cm['s'] == 200 and cm['j']['changed_cells'] == 0 and cm['j']['skipped_cells'] == 2
           and row_after_skip == {'season': '2026Q4', 'hc_cs': 30.0}, (cm, row_after_skip))
        pr = upload(pm, f2)
        cm = api(pm, 'POST', '/api/summary/import/commit', {'token': pr['j']['token'], 'mode': 'overwrite'})
        row_after_ow = q("SELECT season, hc_cs FROM model_art_info WHERE art=?", A1)[0]
        lg = api(pm, 'GET', '/api/summary/import/log')['j']['log']
        last = lg[0] if lg else {}
        okl = (len(lg) == 3 and last.get('actor') == 'manager' and last.get('filename') == 'second.xlsx' and last.get('matched_rows') == 1 and last.get('changed_cells') == 2
               and {(c['label'], c['old'], c['new']) for c in last.get('changes', [])} == {('季度', '2026Q4', '2027Q1'), ('編制人數_CS', 30.0, 33.0)} and last.get('at'))
        pm.click('#btn-summary-log')
        pm.wait_for_selector('.imp-lg', timeout=8000)
        pm.locator('.imp-lg summary').first.click()
        pm.wait_for_timeout(300)
        pm.screenshot(path=os.path.join(OUT, 'l_匯入記錄_誰何時檔名改了哪幾格.png'))
        log_ui = pm.inner_text('#imp-bd')
        ck('l', '(l) 匯入記錄查得到(3 筆):誰(manager)、何時、檔名(second.xlsx)、對上幾列、改了哪幾格與「舊值 → 新值」;畫面上的記錄頁也看得到(admin 也能看)', okl and row_after_ow == {'season': '2027Q1', 'hc_cs': 33.0}
           and 'manager' in log_ui and 'second.xlsx' in log_ui and '2026Q4' in log_ui and '2027Q1' in log_ui, (last, log_ui[:200]))
        pm.keyboard.press('Escape')
        pm.click('#imp-x')
        pa = login('admin')
        lg_a = api(pa, 'GET', '/api/summary/import/log')
        ck('l2', '(l) admin 也看得到匯入記錄(API 200、3 筆)', lg_a['s'] == 200 and len(lg_a['j']['log']) == 3, lg_a['s'])
        pa.close()

        # ═══ 失敗整筆不寫入(規格 6-17):預覽暫存被弄壞 → 確認時整筆回滾,導入表一格不動 ═══
        wb3 = openpyxl.Workbook()
        w3 = wb3.active
        w3.append(['Model', 'ART', '季度', '編制人數_CS'])
        w3.append([GD, A1, '2028Q1', 40])
        f3 = os.path.join(_TMP, '導入表_第三次.xlsx')
        wb3.save(f3)
        pr = upload(pm, f3)
        ck('m1', '(6-17 前置)第三次預覽有 2 格會改(否則下一條的失敗注入測不到東西)', pr['s'] == 200 and pr['j']['summary']['changed_cells'] == 2, pr['j'].get('summary'))
        exe('UPDATE summary_import_pending SET payload = replace(payload, ?, ?) WHERE token=?', '"field": "hc_cs"', '"field": "evil_col"', pr['j']['token'])
        before_rows = q('SELECT * FROM model_art_info ORDER BY id')
        before_log = q('SELECT COUNT(*) AS n FROM summary_import_log')[0]['n']
        cm = api(pm, 'POST', '/api/summary/import/commit', {'token': pr['j']['token'], 'mode': 'overwrite'})
        ck('m2', '(6-17) 匯入途中失敗:整筆不寫入(導入表逐欄不變、沒有多一筆匯入記錄)、回說「整筆都沒有寫入」', cm['s'] == 500 and '整筆都沒有寫入' in cm['j'].get('error', '')
           and q('SELECT * FROM model_art_info ORDER BY id') == before_rows and q('SELECT COUNT(*) AS n FROM summary_import_log')[0]['n'] == before_log, cm)

        # ═══ 欄數:editor 9 欄(有「我的」)/ admin、manager、viewer 8 欄(沒有)═══
        cnt = {}
        for who in ('editor', 'manager', 'viewer', 'admin'):
            pg = login(who)
            pg.goto(base + '/ie-list')
            pg.wait_for_selector('#grid tr.mrow', timeout=20000)
            pg.wait_for_timeout(500)
            cnt[who] = pg.evaluate("[...document.querySelectorAll('#grid thead th[data-col]')].map(t=>t.textContent.trim())")
            if who == 'editor':
                pg.screenshot(path=os.path.join(OUT, 'editor_9欄.png'))
            if who == 'viewer':
                pg.screenshot(path=os.path.join(OUT, 'viewer_8欄.png'))
            pg.close()
        ck('o', '(o / 10-08b 二)左側固定區:editor 9 欄(含「我的」)、admin / manager / viewer 8 欄(沒有「我的」,節點數 0)',
           cnt['editor'] == FIXED9 and all(cnt[w] == FIXED for w in ('manager', 'viewer', 'admin')), cnt)

        # ═══ (q) 匯入畫面「下載空白範本」:只有第一列欄名,與規格一致;editor / viewer 下載 → 403 ═══
        pt = login('manager')
        pt.goto(base + '/ie-list')
        pt.wait_for_selector('#grid tr.mrow', timeout=20000)
        pt.click('#btn-summary-import')
        pt.wait_for_selector('#imp-tpl', timeout=5000)
        with pt.expect_download() as dl:
            pt.click('#imp-tpl')
        tpl_path = os.path.join(_TMP, 'tpl.xlsx')
        dl.value.save_as(tpl_path)
        wbt = openpyxl.load_workbook(tpl_path)
        wst = wbt.worksheets[0]
        head = [c.value for c in wst[1]]
        spec_head = ['Model', 'ART', '季度', '材料類', 'Category', '顏色', '中碼數', '大底碼', '編制人數_CS', '編制人數_Assembly', '編制人數_Stockfitting', 'Labor count']
        ck('q', '(q / 10-08b 18)匯入畫面「下載空白範本」:下載到一個 .xlsx,只有第一列欄名(共 %d 欄,與規格第六節那一行一字不差)、沒有資料列;下載檔檔名 = %s' % (len(spec_head), dl.value.suggested_filename),
           head == spec_head and wst.max_row == 1 and dl.value.suggested_filename.endswith('.xlsx'), (head, wst.max_row))
        tpl_codes = {}
        for who in ('editor', 'viewer'):
            pg = login(who)
            tpl_codes[who] = api(pg, 'GET', '/api/summary/import/template')['s']
            pg.close()
        ck('q2', '(q)editor、viewer 直打下載範本 API → 403;沒有匯入鈕(節點數 0)', tpl_codes == {'editor': 403, 'viewer': 403}, tpl_codes)
        pt.close()

        # ═══ (r) 匯入畫面三語:繁中 / English / Tiếng Việt 切換皆正常、沒有 ⟪key⟫ 缺字佔位 ═══
        pr_ = login('manager')
        pr_.goto(base + '/ie-list')
        pr_.wait_for_selector('#grid tr.mrow', timeout=20000)
        want = {'zh': ('上傳並預覽', '下載空白範本', '匯入導入表'), 'en': ('Upload and preview', 'Download blank template', 'Import data sheet'),
                'vi': ('Tải lên và xem trước', 'Tải mẫu trống', 'Nhập bảng dữ liệu')}
        det_r = {}
        okr = True
        for lang in ('en', 'vi', 'zh'):
            pr_.evaluate("(l)=>AtlasI18n.setLang(l)", lang)
            pr_.wait_for_timeout(400)
            pr_.click('#btn-summary-import')
            pr_.wait_for_selector('#imp-go', timeout=5000)
            body = pr_.inner_text('#imp-modal')
            btn = pr_.inner_text('#btn-summary-import')
            pr_.set_input_files('#imp-file', f2)
            pr_.click('#imp-go')
            pr_.wait_for_selector('.imp-sum', timeout=15000)
            prev = pr_.inner_text('#imp-modal')
            pr_.screenshot(path=os.path.join(OUT, 'r_匯入畫面_%s.png' % lang))
            miss = [t for t in ('⟪',) if t in body or t in prev]
            det_r[lang] = (want[lang][0] in body, want[lang][1] in body, want[lang][2] == btn.strip(), not miss, len(prev))
            okr = okr and all(det_r[lang][:4])
            pr_.click('#imp-x')
        pr_.evaluate("AtlasI18n.setLang('zh')")
        ck('r', '(r / 10-08b 19)匯入畫面切 English、Tiếng Việt、繁中皆正常:按鈕與說明用該語言的字、預覽畫面也有、沒有任何 ⟪key⟫ 缺字佔位', okr, det_r)
        pr_.close()

        # ═══ (m) editor / viewer:看不到匯入入口、直打 API 403;四個角色都看得到總表頁簽 ═══
        det_m = {}
        for who in ('editor', 'viewer'):
            pg = login(who)
            pg.goto(base + '/ie-list')
            pg.wait_for_selector('#grid tr.mrow', timeout=20000)
            pg.wait_for_timeout(600)
            nodes = pg.evaluate("document.querySelectorAll('#btn-summary-import, #btn-summary-log').length")
            tabs_n = pg.evaluate("document.querySelectorAll('#gtabs button.gtab').length")
            codes = [api(pg, 'POST', '/api/summary/import/commit', {'token': 'x', 'mode': 'overwrite'})['s'], api(pg, 'GET', '/api/summary/import/log')['s'],
                     pg.evaluate("async()=>{const fd=new FormData(); fd.append('file', new Blob(['x']), 'a.xlsx'); const r=await fetch('/api/summary/import/preview',{method:'POST',body:fd}); return r.status}"),
                     api(pg, 'GET', '/api/ie_summary')['s']]
            det_m[who] = (nodes, tabs_n, codes)
            pg.close()
        ck('m', '(m) editor、viewer:匯入入口節點數 0(從 DOM 拿掉)、預覽/確認/記錄三支 API 一律 403,但總表頁簽(5 個)與 /api/ie_summary 照常看得到(200)',
           all(v[0] == 0 and v[1] == 5 and v[2] == [403, 403, 403, 200] for v in det_m.values()), det_m)

        # ═══ (n) 改導入表不影響鎖定版:鎖定版/核准表/送審佇列一格不動、不觸發重新送審 ═══
        ck('n', '(n) 匯入(含覆蓋舊值)前後:已核准鎖定版表逐欄相同、版本表逐欄相同、送審記錄筆數相同(%d)—— 不觸發重新送審、不讓鎖定版失效' % rev_before,
           q('SELECT * FROM model_ie_stage_approved ORDER BY model_id, eolr') == appr_before and q('SELECT id, model_id, is_approved, stage_name FROM model_ie_stage ORDER BY id') == stage_before
           and q('SELECT COUNT(*) AS n FROM ie_review')[0]['n'] == rev_before, '')
        # 對照組:導入表不進版本(model_art_info 沒有任何 stage_id 欄)
        cols_info = [r['name'] for r in q("PRAGMA table_info(model_art_info)")]
        ck('n2', '(6-16) 導入資料不進版本:導入表沒有版本欄(stage_id / eolr),鍵是 Model + ART;60 與 120 兩列取同一份', 'stage_id' not in cols_info and 'eolr' not in cols_info and {'model_id', 'art'} <= set(cols_info), cols_info)
        br.close()
    # 設定檔常數
    src = open(os.path.join(HERE, '..', 'flask_backend', 'database.py'), encoding='utf-8').read()
    seg = src[src.index('def summary_row_values'):src.index('def _summary_info_map')]
    ck('cfg', '(4) 233、0.8 不寫死在程式:summary_row_values 的原始碼裡沒有 233 與 0.8 這兩個字面值,常數只從設定檔 summary_config.json 讀', '233' not in seg and '0.8' not in seg, '')
    bad = [r for r in RES if not r[2]]
    print('=' * 60)
    print('總表頁簽與總結欄位自驗:共 %d 條,通過 %d,沒過 %d;截圖在 %s' % (len(RES), len(RES) - len(bad), len(bad), OUT))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
