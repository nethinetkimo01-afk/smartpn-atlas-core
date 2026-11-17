# -*- coding: utf-8 -*-
"""WD-IE-02 / 驗收 A2-4 · Model 空與指派前置（閉集對驗）。

閉集（備查_WD-IE-02_Model空與指派前置_20261117.md）:
  1. 匯入 Model 可空；不得塞鞋名；空顯示「—」。
  2. 指派：Model 或 ART 任一空 → 不可指派（畫面＋API 指名缺哪項）。
  3. 不用本條回頭擋「Model 匯空」的匯入。
  4. 列表要看得出哪些還不能指派（assign_block）。

規格: IE-P10 / IE-P11。
跑法: python verification/wd_ie_02_check.py
"""
from __future__ import annotations

import os
import re
import sqlite3
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FB = os.path.join(ROOT, 'flask_backend')
LIST_HTML = os.path.join(ROOT, 'ie_list.html')
I18N_JS = os.path.join(ROOT, 'atlas_i18n.js')
RES = []


def ck(name, ok, detail=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(detail)[:400]))
    sys.stdout.flush()


def main():
    # ── 靜態：畫面層閉集 1／2／4 ──
    html = open(LIST_HTML, encoding='utf-8').read()
    i18n = open(I18N_JS, encoding='utf-8').read()
    ck('靜態·Model 空顯示「—」(ie_list.html)',
       "((r.model_key||'').trim()?esc(r.model_key):'—')" in html
       or re.search(r"model_key.*\?.*esc\(r\.model_key\).*:'—'", html),
       '找不到 Model 空→「—」表達式')
    ck('靜態·列表帶 data-assign-block', 'data-assign-block' in html)
    ck('靜態·指派入口依 AB 顯示不可用並指名',
       "ctx.assign.no.'+AB" in html or "ctx.assign.no." in html)
    ck('靜態·i18n 指名缺 Model',
       'msg.assign.blocked.model' in i18n and 'Model 為空' in i18n)
    ck('靜態·i18n 指名缺 ART',
       'msg.assign.blocked.art' in i18n and ('沒有 ART' in i18n or 'ART 為空' in i18n))

    # ── 函式／列表 API 層 ──
    sys.path.insert(0, FB)
    P = os.path.join(tempfile.mkdtemp(prefix='wd_ie02_'), 'a.db')
    os.environ['ATLAS_DB'] = P
    os.environ['SKIP_SCHEMA_GUARD'] = '1'
    import database as db
    import migrate
    db.init_db()
    c = sqlite3.connect(P)
    migrate.apply_all(c, verbose=False)
    c.commit()
    c.close()

    db.create_user('mgr', '王經理', 'manager', 'asg2026x')
    db.create_user('ed', '陳員工', 'data_entry', 'asg2026x')
    c = sqlite3.connect(P)
    uid = c.execute("select id from sys_users where username='ed'").fetchone()[0]
    c.close()

    # 合格：有 Model + ART
    ok_mid = db.create_model('WD02-OK', '合格鞋', 'mgr')['model_id']
    r_ok = db.add_art_to_model(ok_mid, 'WD02-ART-OK', 60, 'mgr')
    ck('前提·合格 Model 建出並掛 ART', r_ok.get('ok') is True, r_ok)

    # 缺 ART
    no_art = db.create_model('WD02-NOART', '無ART鞋', 'mgr')['model_id']

    # 匯空 Model（閉集 1／3：匯入路徑允許空字串；不走 create_model 必填）
    c = sqlite3.connect(P)
    blank_mid = c.execute(
        "insert into model(model_key, display_name, created_by) values('', '空Model鞋', 'imp')"
    ).lastrowid
    hid_blank = c.execute(
        "insert into ob_header(model_name,eolr,run,created_at,updated_at) "
        "values('空Model鞋',60,1,'t','t')"
    ).lastrowid
    c.execute(
        "insert into ob_articles(header_id, art, model_id) values(?,?,?)",
        (hid_blank, 'WD02-ART-BLANK', blank_mid),
    )
    # 第二筆空 Model（證明可並存，不被指派前置回頭擋匯入）
    blank2 = c.execute(
        "insert into model(model_key, display_name, created_by) values('', '空Model鞋2', 'imp')"
    ).lastrowid
    hid2 = c.execute(
        "insert into ob_header(model_name,eolr,run,created_at,updated_at) "
        "values('空Model鞋2',60,1,'t','t')"
    ).lastrowid
    c.execute(
        "insert into ob_articles(header_id, art, model_id) values(?,?,?)",
        (hid2, 'WD02-ART-BLANK2', blank2),
    )
    c.commit()
    c.close()
    ck('閉集3·Model 匯空可建且多筆並存(不被指派前置擋)',
       blank_mid and blank2 and blank_mid != blank2, (blank_mid, blank2))

    # 不得把鞋名塞進 Model：空鍵仍是空，display_name 是鞋名
    c = sqlite3.connect(P)
    row = c.execute(
        'select model_key, display_name from model where id=?', (blank_mid,)
    ).fetchone()
    c.close()
    ck('閉集1·空 Model 的 model_key 仍空(沒被塞鞋名)',
       row[0] == '' and row[1] == '空Model鞋', row)

    # 指派擋（閉集 2）
    r = db.assign_model_to_user(ok_mid, uid)
    ck('閉集2·Model+ART 都有 → 可指派', r.get('ok') is True, r)

    r = db.assign_model_to_user(no_art, uid)
    ck('閉集2·缺 ART → ASSIGN_PRECONDITION missing=art',
       r.get('ok') is False and r.get('code') == 'ASSIGN_PRECONDITION'
       and r.get('missing') == 'art' and 'ART' in (r.get('error') or ''), r)

    r = db.assign_model_to_user(blank_mid, uid)
    ck('閉集2·Model 空 → ASSIGN_PRECONDITION missing=model',
       r.get('ok') is False and r.get('code') == 'ASSIGN_PRECONDITION'
       and r.get('missing') == 'model' and 'Model' in (r.get('error') or ''), r)

    r = db.assign_check_header(hid_blank)
    ck('閉集2·assign_check 指名缺 Model',
       r.get('can_assign') is False and r.get('missing') == 'model'
       and r.get('reason'), r)

    r = db.assign_check_header(r_ok['header_id'])
    ck('閉集2·合格 assign_check 可指派',
       r.get('can_assign') is True and not r.get('missing'), r)

    # 列表看得出哪些不能指派（閉集 4）
    L = db.list_ie_models()
    by_id = {m['model_id']: m for m in L.get('models', [])}
    ck('閉集4·list_ie_models 合格列 assign_block=None',
       by_id.get(ok_mid, {}).get('assign_block') is None, by_id.get(ok_mid))
    ck('閉集4·list_ie_models 缺 ART → assign_block=art',
       by_id.get(no_art, {}).get('assign_block') == 'art', by_id.get(no_art))
    ck('閉集4·list_ie_models 空 Model → assign_block=model',
       by_id.get(blank_mid, {}).get('assign_block') == 'model', by_id.get(blank_mid))

    # 顯示「—」：列表回傳的空 model_key；畫面層用「—」(已靜態驗)
    mk = (by_id.get(blank_mid, {}).get('model_key') or '')
    ck('閉集1·列表回傳空 model_key(畫面會畫「—」)', mk.strip() == '', repr(mk))
    shoe = by_id.get(blank_mid, {}).get('shoe') or ''
    ck('閉集1·鞋名仍在 shoe/display_name,不等於 Model',
       shoe == '空Model鞋' and mk.strip() == '', (shoe, mk))

    # 補 Model 後可指派（條 4 正常路徑；非自動補值）
    rk = db.update_model(blank_mid, model_key='WD02-FILLED', user='mgr')
    ck('補鍵·manager 補 model_key 成功', rk.get('ok') is True, rk)
    r = db.assign_model_to_user(blank_mid, uid)
    ck('補鍵·補上 Model 後可指派', r.get('ok') is True, r)
    c = sqlite3.connect(P)
    still_blank2 = c.execute(
        'select model_key from model where id=?', (blank2,)
    ).fetchone()[0]
    c.close()
    ck('閉集2附·未補的另一筆空 Model 仍空(沒自動補值)', still_blank2 == '')

    n_ok = sum(RES)
    n = len(RES)
    print('=' * 50)
    print('WD-IE-02 閉集對驗:共 %d 條,通過 %d,沒過 %d' % (n, n_ok, n - n_ok))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
