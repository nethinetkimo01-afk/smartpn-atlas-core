# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 11 批(第 101~110 條)。
判法:`5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md`。共用:tools\\redrun_common.py。
第 101、102 條(「查 · 已實作退回」判已實作的最後兩條)量測借第 22 批(第 322 / 325 條;probe ui / api / base),
  判定逐字照抄 acc_032_recheck_b22.py `# ── 322 ──` / `# ── 325 ──` 成 j322() / j325()(那支 import 就會重寫結果檔,不 import)。
  第 101 條 ① 的破壞與第 10 批第 99 條 ③ 的 dlg_ing 同造法 ⇒ 重用第 10 批那一趟落檔(同產品碼版本、同 tag)。
第 103~110 條(SPEC §1-1 ~ §2-2)在「查 · 已實作退回」沒有現成量表 ⇒ 照各條驗收方式欄逐字寫量表 tools\\redrun_b11_probe.py
  (db / docs / api / ui;第 109 條 ③ 借第 19 批 probe seg_calc(fed=True) 原樣)。驗收欄的每一個子項怎麼量,寫在各判定函式的 docstring。
probe 一律在 HEAD 樹複本(基線)與破壞過的樹複本 / 庫複本 / 規格檔複本上重新量,經 tools\\redrun_pfunc2.py 另起行程。
破壞之後先斷言【紅向欄要的那個狀態真的出現了】,沒出現 ⇒ 那一道 跑不了(判法第 3 步)。
用法:python tools\\redrun_b11.py [--seg N ...] [--nobrowser | --browser] [--redo]
"""
import io
import json
import os
import re
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import redrun_common as R              # noqa: E402
import redrun_b09 as B09                # noqa: E402
import redrun_b10 as B10                # noqa: E402

PY = sys.executable
CACHE = {}
DB = 'flask_backend/database.py'
APP = 'flask_backend/app.py'
ED = 'ie_model_edit.html'
DS04 = 'ds04.html'
P11M, P22M = 'redrun_b11_probe', 'acc_032_recheck_b22_probe'
edit_f, dao_need, frun = B09.edit_f, B09.dao_need, B09.frun
SPEC = R.SPEC
QUEUE = os.path.join(R.DC, '00_任務順序.md')


def box(tag):
    return os.path.join(R.BOX, 'b11', tag)


def run_probe(mod, fn, tag, mutate=None, extra=()):
    """同 redrun_b10.run_probe,落檔夾換成 b11。"""
    if tag in CACHE:
        return CACHE[tag]
    d = box(tag)
    mk = os.path.join(d, '_redrun_done.json')
    h = R.head()
    if os.path.exists(mk):
        m = json.load(io.open(mk, encoding='utf-8'))
        if m.get('head') == h and m.get('rc') == 0:
            made = m['made'] if isinstance(m['made'], str) else tuple(m['made'])
            print('   probe %s %s %s → 重用(%s 那一趟,rc=0)' % (mod[-9:], fn, tag, m.get('at')), flush=True)
            CACHE[tag] = (d, made, 0)
            return CACHE[tag]
    if os.path.isdir(d):
        R.rmtree(d)
    os.makedirs(d)
    t = R.tree('b11_' + tag)
    made = mutate(t) if mutate else '原樣'
    env = dict(os.environ)
    env.pop('DOORBELL_CHILD', None)
    ex = [x(d, t) if callable(x) else x for x in extra]
    r = subprocess.run([PY, os.path.join(HERE, 'redrun_pfunc2.py'), mod, fn, t, d] + ex, env=env, capture_output=True,
                       encoding='utf-8', errors='replace', timeout=3600)
    io.open(os.path.join(d, '_probe.log'), 'w', encoding='utf-8').write('rc=%s\n%s\n--- stderr\n%s' % (r.returncode, r.stdout[-6000:], r.stderr[-6000:]))
    print('   probe %s %s %s → rc=%s(%s)' % (mod[-9:], fn, tag, r.returncode, made if isinstance(made, str) else made[1][:60]), flush=True)
    R.rmtree(t)
    if r.returncode == 0:
        import datetime
        io.open(mk, 'w', encoding='utf-8').write(json.dumps({'head': h, 'rc': 0, 'made': made, 'mod': mod, 'fn': fn,
                                                             'at': datetime.datetime.now().isoformat(timespec='seconds')}, ensure_ascii=False))
    CACHE[tag] = (d, made, r.returncode)
    return CACHE[tag]


def probe2(mod, fn, out, tag, mutate=None, more=()):
    ex = [lambda d, t: B09.state_for(d, t), lambda d, t: 'TOOLS=' + os.path.join(d, 'tools'),
          lambda d, t: 'TOOLS_OUT=' + os.path.join(d, 'tools_out')] + list(more)
    d, made, rc = run_probe(mod, fn, tag, mutate=mutate, extra=ex)
    return d, made, B09.jl(d, out)


def root_t(d, t):
    return 'ROOT=' + t


def mutsql(sqls):
    def f(d, t):
        p = os.path.join(d, '_mutsql.json')
        io.open(p, 'w', encoding='utf-8').write(json.dumps(sqls, ensure_ascii=False))
        return 'MUTSQL=' + p
    return f


def doc_copy(key, src, old=None, new=None, after=None, add=None):
    """規格 / 佇列文件複本(放在這一趟的落檔夾);old→new 恰好一處,或在 after 那一行之後插 add。"""
    def f(d, t):
        p = os.path.join(d, '_%s_copy.md' % key)
        s = R.rd(src)
        if old is not None:
            assert s.count(old) == 1, '破壞造不上去:%s 裡「%s」出現 %d 次' % (os.path.basename(src), old[:40], s.count(old))
            s = s.replace(old, new)
        if after is not None:
            assert s.count(after) == 1, '破壞造不上去:%s 裡「%s」出現 %d 次' % (os.path.basename(src), after[:40], s.count(after))
            s = s.replace(after, after + add)
        R.wr(p, s)
        return '%s=%s' % (key, p)
    return f


def db11(tag, sqls=None):
    return probe2(P11M, 'seg_db', 'b11_db.json', 'db_' + tag, None, [mutsql(sqls)] if sqls else [])


def docs11(tag, more=()):
    return probe2(P11M, 'seg_docs', 'b11_docs.json', 'docs_' + tag, None, list(more))


def api11(tag, m=None):
    return probe2(P11M, 'seg_api', 'b11_api.json', 'api_' + tag, m)


def ui11(tag, m=None):
    return probe2(P11M, 'seg_ui', 'b11_ui.json', 'ui_' + tag, m)


def calc11(tag, m=None):
    return probe2(P11M, 'seg_calc', 'b19_calc_fed.json', 'calc_' + tag, m)


def base22(tag, m=None, sqls=None):
    return probe2(P11M, 'seg_base22', 'b22_base.json', 'base22_' + tag, m, [root_t] + ([mutsql(sqls)] if sqls else []))


def ui22(tag, m=None):
    return probe2(P22M, 'seg_ui', 'b22_ui.json', 'ui22_' + tag, m)


def api22(tag, m=None):
    return probe2(P22M, 'seg_api', 'b22_api.json', 'api22_' + tag, m)


pf, items = B10.pf, B10.items


def nodlg(d):
    return (not d['頁內對話框'].get('there') or not d['頁內對話框'].get('vis')) and not d['原生對話框']


def cant(name, how, why):
    return R.cant(name, how, why)


# ───────────── 101 · 刪道不跳框 §條3(第 22 批第 322 條)─────────────
def j322(ui, base):
    """逐字照抄 acc_032_recheck_b22.py `# ── 322 ──` 那一段的六個子項判法(d1 = ui['320 / 322 / 324 刪道']['合併'],C = base['323'])。"""
    d1 = ui['320 / 322 / 324 刪道']['合併']
    C = base['323']
    return items({
        '① 刪合併群組內的一道不跳框': [pf(nodlg(d1)), '#atlas-dlg 不在、原生對話框 0'],
        '② 同一交易內該群兩表列被刪、該群消失': [pf(d1['群兩表該群列數(刪後)'] == [0, 0] and C['② commit 次數'] == 1 and C['② 含 _dissolve_group(同交易解除合併)']),
                                    '群 %s(headcount %s)刪後 model_ie_process_group / model_ie_group_headcount 該群各 0 列;`delete_model_ie_row` 解除合併、刪道在同一個交易(commit 1 次)'
                                    % (d1['群(刪前)'], d1['headcount(刪前)'])],
        '③ 剩餘各道實際人數逐格 = 合併前原值': [pf(d1['剩餘各道實際人數逐格相同']), '剩餘 %d 道逐格前後相同(先填過 1.5 / 3.5 / 4.5 的那幾道仍是原值)' % len(d1['剩餘各道實際人數 前 = 後'])],
        '④ 被按的那一道被刪': [pf(d1['被按那一道(row id)已刪']), '那一道的 row id 不在庫裡了'],
        '⑤ 訊息列「已解除合併群 Gn,各道恢復原本的實際人數」,不是對話框': [pf(bool(re.search(r'已解除合併群 G\d+[,，]各道恢復原本的實際人數', d1['訊息列'])) and nodlg(d1)), '訊息列「%s」' % d1['訊息列']],
        '⑥ 沒有自動重算人數、沒有殘缺的群、沒有靜默解除': [pf(d1['其他群 seqs / headcount 有變的數'] == [0, 0] and d1['剩下只有部分成員的群(zb)'] == 0 and d1['剩餘各道實際人數逐格相同'] and '已解除合併群' in d1['訊息列']),
                                       '其他群 seqs / headcount 變動 0;該分區剩下的群 0;剩餘各道實際人數不動;訊息列有說']})


def d1of(U):
    return ((U.get('320 / 322 / 324 刪道') or {}).get('合併') or {})


def d1sum(U):
    d = d1of(U)
    return {k: d.get(k) for k in ('群兩表該群列數(刪後)', '庫列數 前 → 後', '被按那一道(row id)已刪', '剩餘各道實際人數逐格相同', '訊息列', '原生對話框',
                                  '其他群 seqs / headcount 有變的數', '剩下只有部分成員的群(zb)')}


DISS = ("    conn.execute('DELETE FROM model_ie_group_headcount WHERE group_id=?', (group_id,))\n"
        "    conn.execute('DELETE FROM model_ie_process_group WHERE id=?', (group_id,))\n")
DEL_PROC = "        cur = conn.execute(\n            'DELETE FROM model_ie_process '\n            ' WHERE model_id=? AND segment=? AND zone=? AND seq=? AND stage_id=? '"
SHIFT_DEL = "        moved = _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, seq, -1,\n                                    stage_id=sid)\n        conn.commit()\n        return {'ok': True, 'deleted': cur.rowcount,"
CALL_DISS = "                dissolved.append({'id': gid, 'label': _lab.get(gid, '#%s' % gid), 'eolr': _ge})\n                _dissolve_group(conn, gid)\n"
MSG_UNG = "    if(_dg.length) msg(AtlasI18n.t('st.rowdel_ungrouped',"
M101 = (
    ('only_pg', [1], '② 只刪 model_ie_process_group(人數那一表不刪)',
     edit_f((DB, DISS, "    conn.execute('DELETE FROM model_ie_process_group WHERE id=?', (group_id,))   # redrun:只刪群、人數表不刪\n")),
     lambda U: (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[0] == 0 and (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[1] >= 1),
    ('only_hc', [1], '② 只刪 model_ie_group_headcount(群那一表不刪)',
     edit_f((DB, DISS, "    conn.execute('DELETE FROM model_ie_group_headcount WHERE group_id=?', (group_id,))   # redrun:只刪人數表、群不刪\n")),
     lambda U: (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[0] >= 1 and (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[1] == 0),
    ('twotx', [1], '② 兩表分在不同交易、第二步失敗(先刪人數表並 commit,再刪群時拋錯)',
     edit_f((DB, DISS, "    conn.execute('DELETE FROM model_ie_group_headcount WHERE group_id=?', (group_id,))\n    conn.commit()   # redrun:第一步自己 commit\n"
                       "    raise RuntimeError('redrun:第二步失敗')\n")),
     lambda U: (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[0] >= 1 and (d1of(U).get('群兩表該群列數(刪後)') or [0, 0])[1] == 0),
    ('actchg', [2], '③ 刪道後讓剩餘第 1 道的 actual_operators 改一格(+1)',
     edit_f((DB, DEL_PROC, "        conn.execute('UPDATE model_ie_row_actual SET actual_operators=COALESCE(actual_operators,0)+1 WHERE row_id IN "
                           "(SELECT id FROM model_ie_process WHERE model_id=? AND segment=? AND zone=? AND seq=1 AND stage_id=?)', (model_id, segment, zone, sid))   # redrun\n"
             + DEL_PROC)),
     lambda U: d1of(U).get('剩餘各道實際人數逐格相同') is False),
    ('nodel', [3], '④ 讓被按的那一道沒刪(DELETE 改 SELECT、不位移)',
     edit_f((DB, DEL_PROC, DEL_PROC.replace("'DELETE FROM model_ie_process '", "'SELECT id FROM model_ie_process '   # redrun:不刪\n            ''")),
            (DB, SHIFT_DEL, SHIFT_DEL.replace("        moved = _shift_model_ie_seq(conn, model_id, eolrs, segment, zone, seq, -1,\n                                    stage_id=sid)\n",
                                              "        moved = 0   # redrun:不位移\n"))),
     lambda U: d1of(U).get('被按那一道(row id)已刪') is False),
    ('nomsg5', [4], '⑤ 訊息列拿掉「已解除合併群 Gn,各道恢復原本的實際人數」(改出一般刪道訊息)',
     edit_f((ED, MSG_UNG, "    if(false) msg(AtlasI18n.t('st.rowdel_ungrouped',")),
     lambda U: '已解除合併群' not in (d1of(U).get('訊息列') or '') and bool(d1of(U).get('訊息列'))),
    ('alert5', [4], '⑤ 改用對話框(原生 alert)說「已解除合併群…」',
     edit_f((ED, MSG_UNG, "    if(_dg.length) alert(AtlasI18n.t('st.rowdel_ungrouped',")),
     lambda U: bool(d1of(U).get('原生對話框'))),
    ('hcrecalc', [5], '⑥ 刪後自動重算一個人數(別的群的合計人數 +1)',
     edit_f((DB, DEL_PROC, "        conn.execute('UPDATE model_ie_group_headcount SET headcount=COALESCE(headcount,0)+1 WHERE id=(SELECT MIN(id) FROM model_ie_group_headcount)')   # redrun\n"
             + DEL_PROC)),
     lambda U: (d1of(U).get('其他群 seqs / headcount 有變的數') or [0, 0])[1] >= 1),
    ('partial', [5], '⑥ 留下只剩部分成員的群(不解除,只從 seqs 拿掉被刪那一道)',
     edit_f((DB, CALL_DISS, "                dissolved.append({'id': gid, 'label': _lab.get(gid, '#%s' % gid), 'eolr': _ge})\n"
                            "                conn.execute('UPDATE model_ie_process_group SET seqs=? WHERE id=?', (__import__('json').dumps([x for x in _parse_group_seqs("
                            "conn.execute('SELECT seqs FROM model_ie_process_group WHERE id=?', (gid,)).fetchone()[0]) if x != seq]), gid))   # redrun:不解除\n")),
     lambda U: (d1of(U).get('剩下只有部分成員的群(zb)') or 0) >= 1),
    ('silent', [5], '⑥ 解除時不出任何訊息',
     edit_f((ED, MSG_UNG, "    if(_dg.length) void(AtlasI18n.t('st.rowdel_ungrouped',")),
     lambda U: '已解除合併群' not in (d1of(U).get('訊息列') or '')),
)


def seg101():
    U0 = B10.ui22('base')[2]
    C0 = base22('base')[2]
    base = frun(j322, U0, C0)
    out = []
    _, made, U = B10.ui22('dlg_ing')
    out.append(dao_need('① 讓刪合併群內的道跳框 ⇒ 必紅',
                        'HEAD 樹複本 ie_model_edit.html deleteRowAt() 在那一道屬本頁合併群時先跳 confirm(第 10 批第 99 條 ③ dlg_ing 同造法,重用那一趟落檔);'
                        '沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣;database.py 沒動 ⇒ ② 的程式面(commit 次數)用基線 base22 那一份',
                        base, frun(j322, U, C0), [0], made, (B10.fired(d1of(U)), str(d1sum(U))[:300])))
    for tag, idx, nm, mt, need in M101:
        _, made, U = ui22(tag, mt)
        if tag in ('nomsg5', 'alert5', 'silent'):
            C, how2 = C0, '(database.py 沒動 ⇒ ② 的程式面用基線 base22 那一份)'
        else:
            C, how2 = base22(tag, mt)[2], '(同一份破壞的樹另跑 probe base(第 22 批)量程式面)'
        out.append(dao_need('%s ⇒ 必紅' % nm, 'HEAD 樹複本 %s;沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣%s' % (nm, how2),
                            base, frun(j322, U, C), idx, made, (need(U), str(d1sum(U))[:300])))
    return out, ('基線 = probe ui(第 22 批;5140 線上複本 + HEAD 樹複本,editor 真瀏覽器在合併群 zb [2,3] 內按第 2 道「×」)+ probe base(第 22 批;'
                 'ROOT 換成同一棵樹,量 delete_model_ie_row 的 commit 次數與 _dissolve_group)')


# ───────────── 102 · 合併群組 per EOLR §條2(第 22 批第 325 條)─────────────
def j325(api, ui, base):
    """逐字照抄 acc_032_recheck_b22.py `# ── 325 ──` 那一段的五個子項判法。"""
    G = api['325']
    O = ui['325 ② zc 顯示順序']
    B3 = base['325 ③']
    return items({
        '① 群組成員 per EOLR:60、120 各有自己的群組': [pf(G['① 庫裡這一區的群(eolr, seqs)'] == [[60, '[1, 2]']] and G['① API 120 本區群相關鍵']['groups'] == [] and len(G['① API 60 本區群相關鍵']['groups']) == 1),
                                            '只在 60 建 [1,2]:庫裡那一區只有 60 那一群;API 60 有一群、120 0 群'],
        '② 不相鄰合併 [1,3] 顯示 1、3、2、4、5…,切 EOLR 跟著該版群組變': [pf(O['120(有 [1,3] 群)'][:5] == [1, 3, 2, 4, 5] and O['60(沒有群)'][:5] == [1, 2, 3, 4, 5]),
                                                           '沙盒站真瀏覽器:120(有 [1,3] 群)顯示 %s…;切 60(沒有群)顯示 %s…' % (O['120(有 [1,3] 群)'][:6], O['60(沒有群)'][:6])],
        '③ model_ie_process.seq 仍只存一份,沒有 per-EOLR seq 欄或第二份工序列': [pf(B3['model_ie_process 欄名含 seq 的'] == ['seq'] and B3['同一 (model, stage, 段, 區, seq) 有兩列以上的數'] == 0 and B3['model_ie_process eolr 分布'] == [[0, 8530]]),
                                                                 '5140 線上複本:欄名含 seq 的只有 seq;8,530 列 eolr 全是 0;同一 (Model, 版, 段, 區, seq) 兩列以上 0'],
        '④ 切換前後總流程數量相同': [pf(G['④ 兩版相同']), '60 / 120 各段道數 %s' % G['④ 各段道數(60 / 120)']['120']],
        '⑤ 條 1 的位移同步在 60、120 兩版各驗一次': [pf(G['⑤ 兩版成員(row id)前後相同'] and G['⑤ 刪掉插的那一道後群回原 seqs'][2]),
                                         '60 [3,4]、120 [4,5] 兩群,在第 1 道後插一道:%s;兩版成員(row id)前後相同;刪掉插的那一道後兩群回原 seqs' % G['⑤ 群 seqs 前 → 後']]})


GRP_E = "    if eolr is not None:\n        q += ' AND g.eolr = ?'; args.append(int(eolr))"
SHG = "                          'WHERE model_id=? AND stage_id=? AND segment=? AND zone=?',\n                          (model_id, stage_id, segment, zone)).fetchall():\n        old = _parse_group_seqs(g['seqs'])"
OUTZ = "        out.append({'zone': z, 'rows': rs,\n"
ORDER = "  const rows = orderRowsByGroup(z.rows, gmap);"


def dupsql():
    """③ 第二份工序列:把 5140 線上複本 model_ie_process 第一列(最小 id)照抄一列,eolr 改 120(欄名從唯讀開的真庫 PRAGMA 讀)。"""
    c = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
    c.close()
    cs = [x for x in cols if x != 'id']
    sel = ', '.join('120' if x == 'eolr' else x for x in cs)
    return ['INSERT INTO model_ie_process (%s) SELECT %s FROM model_ie_process WHERE id=(SELECT MIN(id) FROM model_ie_process)' % (', '.join(cs), sel)]


def seg102():
    A0, U0, B0 = B10.api22('base')[2], B10.ui22('base')[2], base22('base')[2]
    base = frun(j325, A0, U0, B0)
    out = []
    _, made, A = api22('grpshare', edit_f((DB, GRP_E, "    if False:   # redrun:群組不分 EOLR(60、120 共用同一份)\n        q += ' AND g.eolr = ?'; args.append(int(eolr))")))
    G = A.get('325') or {}
    out.append(dao_need('① 讓 60、120 共用同一份群組(60 合併時 120 也跟著合併)⇒ 必紅',
                        'HEAD 樹複本 database.py model_ie_groups() 不看 eolr(讀群時兩版共用);沙盒站跑 probe api(第 22 批)原樣(只在 60 建 [1,2])',
                        base, frun(j325, A, U0, B0), [0], made, (bool((G.get('① API 120 本區群相關鍵') or {}).get('groups')), str({k: G.get(k) for k in ('① API 60 本區群相關鍵', '① API 120 本區群相關鍵')})[:300])))
    _, made, U = ui22('ordseq', edit_f((ED, ORDER, "  const rows = (z.rows||[]).slice().sort((a,b)=>a.seq-b.seq);   // redrun:顯示順序照序號排")))
    O = U.get('325 ② zc 顯示順序') or {}
    out.append(dao_need('② 不相鄰合併 [1,3] 時讓顯示順序照序號排(1、2、3…)⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表畫列前不照群排(照 seq 排);沙盒站 + 真瀏覽器跑 probe ui(第 22 批)原樣',
                        base, frun(j325, A0, U, B0), [1], made, ((O.get('120(有 [1,3] 群)') or [])[:5] == [1, 2, 3, 4, 5], str(O)[:300])))
    _, made, U = ui22('grp120', edit_f((DB, GRP_E, "    if eolr is not None:\n        q += ' AND g.eolr = ?'; args.append(120)   # redrun:不論本頁 EOLR 都讀 120 那一版的群")))
    O = U.get('325 ② zc 顯示順序') or {}
    out.append(dao_need('② 切換 EOLR 時顯示順序不跟著該版群組變 ⇒ 必紅', 'HEAD 樹複本 database.py model_ie_groups() 一律讀 120 那一版的群(切到 60 仍照 120 的群排);沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j325, A0, U, B0), [1], made, ((O.get('60(沒有群)') or [])[:5] == (O.get('120(有 [1,3] 群)') or [])[:5] != [1, 2, 3, 4, 5], str(O)[:300])))
    _, made, B = base22('seqcol', None, ['ALTER TABLE model_ie_process ADD COLUMN seq_e120 INTEGER'])
    B3 = B.get('325 ③') or {}
    out.append(dao_need('③ 庫複本加一個 per-EOLR 的 seq 欄 ⇒ 必紅', '5140 線上複本(probe base 第 22 批自己拷的那一份)ALTER TABLE model_ie_process ADD COLUMN seq_e120;probe base 原樣',
                        base, frun(j325, A0, U0, B), [2], 'ALTER TABLE model_ie_process ADD COLUMN seq_e120 INTEGER',
                        ('seq_e120' in (B3.get('model_ie_process 欄名含 seq 的') or []), str(B3.get('model_ie_process 欄名含 seq 的')))))
    sq = dupsql()
    _, made, B = base22('duprow', None, sq)
    B3 = B.get('325 ③') or {}
    out.append(dao_need('③ 庫複本加第二份工序列(同一道照抄一列、eolr 120)⇒ 必紅', '5140 線上複本 model_ie_process 最小 id 那一列照抄一列(eolr 改 120);probe base 原樣',
                        base, frun(j325, A0, U0, B), [2], sq[0][:160],
                        ((B3.get('同一 (model, stage, 段, 區, seq) 有兩列以上的數') or 0) >= 1, str({k: B3.get(k) for k in ('同一 (model, stage, 段, 區, seq) 有兩列以上的數', 'model_ie_process eolr 分布')}))))
    _, made, A = api22('droprow60', edit_f((DB, OUTZ, "        if int(e) == 60 and not out and rs:\n            rs = rs[:-1]   # redrun:切到 60 時每段第一個分區少一道\n" + OUTZ)))
    G = A.get('325') or {}
    out.append(dao_need('④ 讓切換後少一道 ⇒ 必紅', 'HEAD 樹複本 database.py get_model_ie_sheet() 在 EOLR 60 時每段第一個分區少回一道;沙盒站跑 probe api 原樣',
                        base, frun(j325, A, U0, B0), [3], made, (G.get('④ 兩版相同') is False, str(G.get('④ 各段道數(60 / 120)'))[:300])))
    for tag, e, nm in (('shift60', 60, '只在 60 版做位移同步、120 版不做'), ('shift120', 120, '只在 120 版做位移同步、60 版不做')):
        _, made, A = api22(tag, edit_f((DB, SHG, SHG.replace("zone=?',\n", "zone=? AND eolr=%d',   # redrun:%s\n" % (e, nm)))))
        G = A.get('325') or {}
        out.append(dao_need('⑤ %s ⇒ 必紅' % nm, 'HEAD 樹複本 database.py _shift_group_seqs() 只撈 eolr=%d 的群;沙盒站跑 probe api 原樣(60 [3,4]、120 [4,5],第 1 道後插一道)' % e,
                            base, frun(j325, A, U0, B0), [4], made, (G.get('⑤ 兩版成員(row id)前後相同') is False, str(G.get('⑤ 群 seqs 前 → 後'))[:300])))
    return out, ('基線 = probe api / ui(第 22 批;5140 線上複本 + HEAD 樹複本)+ probe base(第 22 批;5140 線上複本表結構)。'
                 'api / ui / base 三份裡,破壞沒動到的那一份用基線那一趟(判定要三份才算得出,指定子項只看破壞動到的那一份)')


# ───────────── 103 · SPEC §1-1 ─────────────
def j103(D):
    """驗收方式欄(照抄原文)三條機械掃,口徑 = 5140 station.db(線上複本,唯讀拷)。① ob_articles 每一列 model_id 都指得到 model.id(model_id 空也算指不到);
    ② model 全表重複的 model_key = 0 組(字面:全表,空字串也算一組);③ model 有四個 *_mp 欄、ob_articles 上 *_mp 欄 = 0(PRAGMA table_info)。"""
    return items({
        '① 孤兒 ART = 0': [pf(D['103 ① 孤兒 ART(model_id 空或指不到 model.id)'] == 0 and D['103 ① ob_articles 列數'] > 0),
                         'ob_articles %d 列,孤兒 %d' % (D['103 ① ob_articles 列數'], D['103 ① 孤兒 ART(model_id 空或指不到 model.id)'])],
        '② 全表重複的 model_key = 0 組': [pf(D['103 ② 重複的 model_key(值, 列數)'] == []),
                                   'model %d 列;重複組 %s' % (D['103 ② model 列數'], [[('(空字串)' if k == '' else k), n] for k, n in D['103 ② 重複的 model_key(值, 列數)']][:5])],
        '③ model 四個 *_mp 欄在、ob_articles *_mp 欄 = 0': [pf(all(D['103 ③ model 四欄在不在'].values()) and D['103 ③ ob_articles 上 *_mp 欄'] == []),
                                                   'model %s;ob_articles *_mp 欄 %s' % (D['103 ③ model 四欄在不在'], D['103 ③ ob_articles 上 *_mp 欄'])]})


def art_dup_sql():
    c = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    cols = [r[1] for r in c.execute('PRAGMA table_info(ob_articles)')]
    mcols = [r[1] for r in c.execute('PRAGMA table_info(model)')]
    c.close()
    cs = [x for x in cols if x != 'id']
    # 第一趟照抄的列 art / header_id 跟原列相同 ⇒ 撞 UNIQUE(art, header_id) 插不進去(工具自己的錯,結果檔第三節照實記)⇒ art 改成自己的名字
    sel = ', '.join('(SELECT MAX(id)+1000 FROM model)' if x == 'model_id' else ("'REDRUN_ORPHAN'" if x == 'art' else x) for x in cs)
    ms = [x for x in mcols if x != 'id']
    msel = lambda k: ', '.join("'%s'" % k if x == 'model_key' else x for x in ms)   # noqa: E731
    return (['INSERT INTO ob_articles (%s) SELECT %s FROM ob_articles WHERE id=(SELECT MIN(id) FROM ob_articles)' % (', '.join(cs), sel)],
            ['INSERT INTO model (%s) SELECT %s FROM model WHERE id=(SELECT MIN(id) FROM model)' % (', '.join(ms), msel('REDRUN_DUP')),
             'DROP INDEX IF EXISTS uq_model_key_nonblank',
             'INSERT INTO model (%s) SELECT %s FROM model WHERE id=(SELECT MIN(id) FROM model)' % (', '.join(ms), msel('REDRUN_DUP'))])


def seg103():
    D0 = db11('base')[2]
    base = frun(j103, D0)
    out = []
    s1, s2 = art_dup_sql()
    s3 = ['ALTER TABLE ob_articles ADD COLUMN cutting_mp REAL']
    for tag, sq, idx, nm, need in (
            ('orphan2', s1, [0], '① 複本 ob_articles 插一列 model_id 指到不存在的 model.id', lambda D: D.get('103 ① 孤兒 ART(model_id 空或指不到 model.id)', 0) >= 1),
            ('dupkey', s2, [1], '② 複本 model 插兩列同一個 model_key(REDRUN_DUP)', lambda D: ['REDRUN_DUP', 2] in [list(x) for x in D.get('103 ② 重複的 model_key(值, 列數)') or []]),
            ('artmp', s3, [2], '③ 複本 ob_articles 加一欄 cutting_mp', lambda D: 'cutting_mp' in (D.get('103 ③ ob_articles 上 *_mp 欄') or []))):
        _, made, D = db11(tag, sq)
        errs = [x for x in D.get('破壞 SQL') or [] if x[1] != 'ok']
        out.append(dao_need('%s ⇒ 必紅' % nm, '5140 station.db 線上複本(sqlite backup,唯讀開)上下 SQL:%s;量表 probe db 原樣' % ' ⏎ '.join(x[:120] for x in sq),
                            base, frun(j103, D), idx, ' ⏎ '.join(x[:100] for x in sq), (need(D) and not errs, '破壞 SQL 結果 %s;%s' % (D.get('破壞 SQL'), {k: D.get(k) for k in D if k.startswith('103')}))))
    return out, ('基線 = probe db(5140 station.db 線上複本;口徑 = 驗收欄寫死的那一顆庫)。② 的唯一索引 uq_model_key_nonblank 只擋非空 key;'
                 '紅向那一道插同一個非空 key 兩列,要先在複本上拿掉那個索引才插得進第二列(照實記在造法)')


# ───────────── 104 · SPEC §1-2-a ─────────────
def j104(D):
    """驗收方式欄(執行端自立):全篇(含隊列文件)每一處寫「N 個分區 / N 區」的句子同一句都標了口徑;逐格驗收母體 = 22。
    量法:10_SPEC.md 全篇 + 00_任務順序.md(隊列文件),句 = 以 。!? 或換行切開;「N 個分區 / N 區」= 阿拉伯數字 + 分區 / 區(排除 第N區、區塊 / 區域 / 區間 / 區段);
    口徑字樣 = (分頁, 分區) / 相異分區名稱 / 分區名稱 / 地基分區 / F-134 / 口徑 任一。② 讀 1-2-a「逐格驗收一律用 (分頁, 分區) 對 = N」那一句的 N。"""
    return items({
        '① 寫「N 個分區 / N 區」的句子都標了口徑': [pf(D['104 ① 沒標口徑的處數'] == 0 and D['104 ① 寫「N 個分區 / N 區」的處數'] > 0),
                                      '%d 處,沒標口徑 %d 處;前幾處 %s' % (D['104 ① 寫「N 個分區 / N 區」的處數'], D['104 ① 沒標口徑的處數'], D['104 ① 沒標口徑(檔, 行, 字, 句)前 30'][:4])],
        '② 逐格驗收母體 = 22': [pf(D['104 ② 逐格驗收母體(1-2-a 那一句)'] == 22), '1-2-a 那一句寫 %s' % D['104 ② 逐格驗收母體(1-2-a 那一句)']]})


A12 = '★**本規格書全篇的「18 區」= 地基分區定版口徑(F-134)**。逐格驗收一律用 `(分頁, 分區)` 對 = **22**。\n'


def seg104():
    D0 = docs11('base')[2]
    base = frun(j104, D0)
    out = []
    _, made, D = docs11('plant', [doc_copy('SPECP', SPEC, after=A12, add='本期共 22 個分區要逐格驗。\n')])
    hit = [x for x in D.get('104 ① 沒標口徑(檔, 行, 字, 句)前 30') or [] if '本期共 22 個分區要逐格驗' in x[3]]
    _, made2, D2 = docs11('plantok', [doc_copy('SPECP', SPEC, after=A12, add='本期共 22 個分區(相異 (分頁, 分區) 對)要逐格驗。\n')])
    hit2 = [x for x in D2.get('104 ① 沒標口徑(檔, 行, 字, 句)前 30') or [] if '本期共 22 個分區' in x[3]]
    out.append(dao_need('① 文件複本造一句只寫「22 個分區」、沒標口徑 ⇒ 必抓到、判不過(同一句補上口徑 ⇒ 不抓)',
                        '10_SPEC.md 複本 1-2-a 那一句後面插一行「本期共 22 個分區要逐格驗。」;對照趟插「本期共 22 個分區(相異 (分頁, 分區) 對)要逐格驗。」;量表 probe docs 原樣',
                        base, frun(j104, D), [0], '插一行「本期共 22 個分區要逐格驗。」',
                        (bool(hit) and not hit2, '沒口徑那一趟抓到 %s;補口徑那一趟抓到 %s' % (hit[:1], hit2[:1]))))
    _, made, D = docs11('m19', [doc_copy('SPECP', SPEC, old=A12, new=A12.replace('= **22**', '= **19**'))])
    out.append(dao_need('② 逐格驗收母體改用 19 ⇒ 判不過', '10_SPEC.md 複本 1-2-a「逐格驗收一律用 (分頁, 分區) 對 = **22**」改成 **19**;量表 probe docs 原樣',
                        base, frun(j104, D), [1], '= **22** → = **19**', (D.get('104 ② 逐格驗收母體(1-2-a 那一句)') == 19, str(D.get('104 ② 逐格驗收母體(1-2-a 那一句)')))))
    return out, '基線 = probe docs(10_SPEC.md 全篇 + 00_任務順序.md;只讀)'


# ───────────── 105 · SPEC §1-2-b ─────────────
def j105(D):
    """驗收方式欄(執行端自立):列出真庫 0 列的分區;逐一核對 ① T-1 驗收母體不含它 ② 規格該處標【存疑·凍結】 ③ 它不擋出包。
    真庫 0 列 = 5140 station.db 線上複本 model_ie_process 該 (段, 分區) 0 列,分區清單 = 系統讀的那一份 Excel(ie_excel_source)。
    ① T-1 驗收母體:1_規格 底下找不到列出 T-1 母體的檔(檔名含 T-1 / T1 的 0 份)⇒ 跑不了;② 規格該處 = 10_SPEC 同一行同時有那個分區名與【存疑·凍結】;
    ③ 出包擋不擋:驗收欄沒指出包擋條件寫在哪(哪一支閘、哪一份清單)⇒ 跑不了。"""
    zero = D['105 真庫 0 列的分區']
    mk = D['105 ② 0 列分區在規格上標【存疑·凍結】的(分區, 行號)']
    return [('① T-1 驗收母體不含 0 列分區', R.X if not D['105 ① T-1 驗收母體清單檔(1_規格 底下檔名含 T-1 / T1)'] else R.P,
             '1_規格 底下列 T-1 母體的檔 %s ⇒ 量不到' % D['105 ① T-1 驗收母體清單檔(1_規格 底下檔名含 T-1 / T1)']),
            ('② 0 列分區在規格上都標【存疑·凍結】', pf(bool(zero) and all(mk.get(z) for _s, z in zero)),
             '真庫 0 列 %s;各自標記行 %s;規格全篇【存疑·凍結】只在第 %s 行' % (zero, mk, D['105 ② 規格全篇【存疑·凍結】出現行號'])),
            ('③ 0 列分區不擋出包', R.X, '驗收欄沒寫出包擋條件在哪一支閘 / 哪一份清單 ⇒ 量不到')]


def seg105():
    D0 = docs11('base')[2]
    base = frun(j105, D0)
    return [cant('① 驗收清單複本把一個真庫 0 列的分區放進 T-1 驗收母體 ⇒ 必判不過', '要在【T-1 驗收母體】那份清單的複本上造',
                 '量不到:%s(基線該子項 = %s)' % ('1_規格 底下沒有列出 T-1 驗收母體的檔(檔名含 T-1 / T1 的 0 份),驗收欄也沒指是哪一份', base[0][0][1] if base[0] else base[1])),
            R.dao('② 拿掉其中一個 0 列分區在規格上的【存疑·凍結】標記 ⇒ 必判不過', '要在 10_SPEC 複本上拿掉某個 0 列分區那一處的【存疑·凍結】', base, base, [1], '沒造(基線先判)')
            if base[0] and base[0][1][1] == R.P else
            cant('② 拿掉其中一個 0 列分區在規格上的【存疑·凍結】標記 ⇒ 必判不過', '要在 10_SPEC 複本上拿掉某個 0 列分區那一處的【存疑·凍結】',
                 '基線本身不過,翻紅無從區分(基線第 2 子項 = %s:%s);且規格上沒有任何一個 0 列分區的【存疑·凍結】標記可拿(破壞造不上去)'
                 % (base[0][1][1] if base[0] else base[1], base[0][1][2][:300] if base[0] else '')),
            cant('③ 讓 0 列分區擋出包 ⇒ 必判不過', '要讓出包那一道閘把 0 列分區當擋點', '量不到:驗收欄沒寫出包擋條件在哪一支閘 / 哪一份清單')], \
        '基線 = probe docs(5140 station.db 線上複本各分區列數 + 系統讀的 Excel 分區清單 + 10_SPEC.md)'


# ───────────── 106 · SPEC §1-2-c ─────────────
def j106(D):
    """驗收(照抄原文)①:全庫每一處寫出【零資料分區】或【凍結】的段落,同一段裡找得到【庫名 + 日期】⇒ 命中率 100%。
    量法:段落 = 以空行分開的一塊;庫名 = `*.db` / 真形狀庫 / 現場庫 / 線上複本 / 庫複本 / 反引號裡含「庫」/ ie_process;日期 = YYYY-MM-DD / YYYY/M/D / YYYYMMDD。
    範圍 = 10_SPEC.md + 00_任務順序.md + 00_現在狀態.md(「全庫」是整個 DC,一次讀超過 1 萬個檔 = A-4 重活類 3;
    100% 命中只要找到一處缺就不成立,這三份裡已找到缺處 ⇒ 全庫只會更多,判不合不受範圍影響)。"""
    return items({
        '① 寫零資料分區 / 凍結的段落同段有庫名 + 日期(100%)': [pf(D['106 ① 同段找不到庫名 + 日期的段落數'] == 0 and D['106 ① 寫出零資料分區或凍結的段落數'] > 0),
                                                '%d 段,缺 %d 段;其中寫「零資料分區」的缺 %s;前幾處 %s' % (D['106 ① 寫出零資料分區或凍結的段落數'], D['106 ① 同段找不到庫名 + 日期的段落數'],
                                                                                       D['106 ① 其中寫「零資料分區」的'][:3], D['106 ① 缺(檔, 起行, 字, 首行)前 30'][:3])]})


def seg106():
    D0 = docs11('base')[2]
    base = frun(j106, D0)
    _, made, D = docs11('zero6', [doc_copy('SPECP', SPEC, after=A12, add='\n本期零資料分區共四個,其餘照常驗。\n\n')])
    hit = [x for x in D.get('106 ① 缺(檔, 起行, 字, 首行)前 30') or [] if '本期零資料分區共四個' in x[3]]
    return [dao_need('③ 活性:複本造一句只寫【零資料分區】而不帶庫與日期 ⇒ ① 必紅',
                     '10_SPEC.md 複本 1-2-a 那一句後面插一個獨立段落「本期零資料分區共四個,其餘照常驗。」(不帶庫名、不帶日期);量表 probe docs 原樣',
                     base, frun(j106, D), [0], '插一段「本期零資料分區共四個,其餘照常驗。」', (bool(hit), str(hit[:1])))], \
        '基線 = probe docs(10_SPEC.md + 00_任務順序.md + 00_現在狀態.md;只讀)'


# ───────────── 107 · SPEC §1-3 ─────────────
VALID_E = {60, 120, 190}


def j107(D, A):
    """驗收(照抄原文)。① 3600÷120 / 3600÷60 / 3600÷190(四捨五入小數三位)= 30 / 60 / 18.947;
    ②-庫:5140 station.db 線上複本 model_ie_process 的 eolr 與 row_eolr(空值不算一個值)只落在 {60,120,190};
    ②-寫入口:沙盒站 editor PUT /api/model/<id>/ie_row 送 eolr=100 ⇒ 400、庫裡 eolr=100 的列 0(對照 120 ⇒ 200);
    ③ 逐頁籤印出理論人數用的 EOLR(3600 × 理論 ÷ 標時):STF 頁籤打粗 / 水洗 / 照射 / 貼底 不得是 120 或 60(本頁 EOLR 120、60 各量);
    ④ 只存一版的 Model 重整(四段 GET 各兩次)後仍一版;對照組:存兩版的 Model 兩版都在;沙盒庫兩種都 > 0(5140 庫全部只有一版 ⇒ 對照組在沙盒另存一版造)。"""
    W = A['107 ② 寫入口']
    ev = sorted({int(v) for v, n in D['107 ② eolr 取值(值, 列數)'] if v is not None} | {int(v) for v, n in D['107 ② row_eolr 取值(值, 列數)'] if v is not None})
    T = A['107 ③ 各頁籤各分區理論人數用的 EOLR(3600×理論÷標時)']
    stf = {e: {z: T['%d/stf' % e].get(z) for z in ('打粗', '水洗', '照射', '貼底')} for e in (120, 60)}
    stf_ok = all(v and not (set(v) & {60.0, 120.0}) for e in stf for v in stf[e].values())
    V = A['107 ④ 版本']
    dist = dict((n, c) for n, c in V['庫裡每顆 Model 版本數分布(收尾)'])
    return items({
        '① 除數三個值': [pf((round(3600 / 120, 3), round(3600 / 60, 3), round(3600 / 190, 3)) == (30, 60, 18.947)), '%s / %s / %s' % (3600 / 120, 3600 / 60, round(3600 / 190, 3))],
        '②-庫 eolr / row_eolr 只落在 {60,120,190}': [pf(set(ev) <= VALID_E), 'eolr %s;row_eolr %s;出現的值 %s' % (D['107 ② eolr 取值(值, 列數)'], D['107 ② row_eolr 取值(值, 列數)'], ev)],
        '②-寫入口 PUT eolr=100 回 400、寫不進去': [pf(W['送 eolr=100'][0] == 400 and W['eolr=100 的列(工序, 實際人數)前 → 後'][0] == W['eolr=100 的列(工序, 實際人數)前 → 後'][1] and W['對照:送 eolr=120'][0] == 200),
                                          '送 100:%s;eolr=100 的列 %s;對照 120:%s' % (W['送 eolr=100'], W['eolr=100 的列(工序, 實際人數)前 → 後'], W['對照:送 eolr=120'])],
        '③ STF 頁籤不套 120 / 60(逐頁籤印出用的 EOLR)': [pf(stf_ok), '本頁 120 / 60:STF 四區用的 EOLR %s;其他頁籤 120 %s' % (stf, {s: T['120/%s' % s] for s in ('cutting', 'stitching', 'assembly')})],
        '④ 只存一版的 Model 重整後仍一版;存兩版的兩版都在;兩種都 > 0': [pf(V['只存一版的(std)版本數 重整前 → 後'] == [1, 1] and V['存兩版的(nm)版本數 重整前 → 後'] == [2, 2]
                                                           and dist.get(1, 0) > 0 and dist.get(2, 0) > 0),
                                                        '一版那顆 %s;兩版那顆 %s;沙盒庫分布(版數, 顆數)開場 %s → 收尾 %s;對照組造法 %s'
                                                        % (V['只存一版的(std)版本數 重整前 → 後'], V['存兩版的(nm)版本數 重整前 → 後'], V['庫裡每顆 Model 版本數分布(開場)'],
                                                           V['庫裡每顆 Model 版本數分布(收尾)'], V['對照組:nm 另存一版'])]})


COERCE = "    e = _coerce_eolr(v)                     # ★先過共用那一關(整數 . 正數),★訊息不重寫\n    if e not in MODEL_EOLR:\n"
DIVF = "    z = (zone or '').strip()\n    if not (ie_excel_ok() and (segment, z) in _XLS.EXCEL_ZONE_COLS):\n        return None\n    if 'row_eolr' not in _XLS.excel_cols(segment, z):\n"
SHEET_CALL = "    out = db.get_model_ie_sheet(model_id, eolr, seg, stage_id=_sid)\n"
MPDIV = "    if (segment or '').strip() == 'stf':\n        return 3600.0 / STF_EOLR\n"


def cpsql(eolr):
    c = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    cols = [r[1] for r in c.execute('PRAGMA table_info(model_ie_process)')]
    c.close()
    cs = [x for x in cols if x != 'id']
    sel = ', '.join(str(eolr) if x == 'eolr' else ('seq+100000' if x == 'seq' else x) for x in cs)
    return ['INSERT INTO model_ie_process (%s) SELECT %s FROM model_ie_process WHERE id=(SELECT MIN(id) FROM model_ie_process)' % (', '.join(cs), sel)]


def seg107():
    D0, A0 = db11('base')[2], api11('base')[2]
    base = frun(j107, D0, A0)
    out = []
    sq = cpsql(100)
    _, made, D = db11('e100', sq)
    out.append(dao_need('② 複本 model_ie_process 直接寫一列 eolr = 100(繞過寫入口)⇒ 掃描必抓到第四個值',
                        '5140 station.db 線上複本最小 id 那一列照抄一列(eolr 100、seq +100000);量表 probe db 原樣', base, frun(j107, D, A0), [1], sq[0][:160],
                        ([100, 1] in [list(x) for x in D.get('107 ② eolr 取值(值, 列數)') or []], str(D.get('107 ② eolr 取值(值, 列數)')))))
    _, made, A = api11('noguard', edit_f((DB, COERCE, COERCE.replace('    if e not in MODEL_EOLR:\n', '    if False:   # redrun:拿掉版本鍵只准 60 / 120 那一道擋\n'))))
    W = A.get('107 ② 寫入口') or {}
    out.append(dao_need('② 拿掉 PUT ie_row 對第四個值回 400 的那道擋 ⇒ 送 100 寫得進去 ⇒ 必紅',
                        'HEAD 樹複本 database.py coerce_model_eolr()「不在 MODEL_EOLR 就拒收」那一道改成永不成立;沙盒站跑 probe api 原樣', base, frun(j107, D0, A), [2], made,
                        ((W.get('送 eolr=100') or [None])[0] == 200, str(W)[:300])))
    # 第一趟(tag stf120)只改 _row_eolr_divisor ⇒ 退回 mp_divisor() 而它對 stf 段寫死 190 ⇒ 狀態沒出現(工具自己的錯,結果檔第三節照實記)⇒ 兩處一起改
    _, made, A = api11('stf120b', edit_f((DB, DIVF, "    if segment == 'stf':\n        return None   # redrun:STF 頁籤改套段層(本頁)EOLR\n" + DIVF),
                                          (DB, MPDIV, "    if False:   # redrun:stf 段不再寫死 190\n        return 3600.0 / STF_EOLR\n")))
    T = A.get('107 ③ 各頁籤各分區理論人數用的 EOLR(3600×理論÷標時)') or {}
    out.append(dao_need('③ 讓 STF 頁籤改套 120 ⇒ 逐頁籤印出的 EOLR 不是 190 ⇒ 必紅',
                        'HEAD 樹複本 database.py _row_eolr_divisor() 在 stf 段一律回 None、mp_divisor() 拿掉 stf 段寫死 190 那一支(STF 改用本頁 EOLR);沙盒站跑 probe api 原樣', base, frun(j107, D0, A), [3], made,
                        (120.0 in ((T.get('120/stf') or {}).get('貼底') or []), str(T.get('120/stf'))[:300])))
    _, made, A = api11('autover', edit_f((APP, SHEET_CALL,
                                          "    _rv = [s for s in db.get_model_ie_stages(model_id) if not str(s.get('stage_name') or '').startswith('~scratch~')]\n"
                                          "    if len(_rv) == 1:\n        db.create_model_ie_stage(model_id, 'redrun自動補版', source_stage_id=_rv[0]['id'], user='redrun')   # redrun:重整時自動補出另一版\n"
                                          + SHEET_CALL)))
    V = A.get('107 ④ 版本') or {}
    out.append(dao_need('④ 讓系統在重整時自動補出另一版 ⇒ 只存一版的 Model 重整後變兩版 ⇒ 必紅',
                        'HEAD 樹複本 app.py api_model_ie_sheet() 取表前:這顆 Model 只有一版就自動另存一版;沙盒站跑 probe api 原樣', base, frun(j107, D0, A), [4], made,
                        ((V.get('只存一版的(std)版本數 重整前 → 後') or [0, 0])[1] >= 2, str(V)[:300])))
    return out, ('基線 = probe db(5140 station.db 線上複本)+ probe api(seed 基線那一顆庫 + HEAD 樹複本沙盒站;std = C879 標準樣本、nm = C1013 無合併群樣本)。'
                 '驗收 ② 拆兩個子項(庫裡取值 / 寫入口回 400),紅向欄 ② 也是兩種破壞各對一個')


# ───────────── 108 · SPEC §2-0-b ─────────────
def j108(U):
    """驗收(照抄原文)。① 統計表(SUM / 彙總 / 滿載率 / 完成時數)真畫面:表頭含這四個字的那幾欄,tbody 裡可輸入的格(input / select / textarea / contenteditable,
    非 disabled 非 readonly、看得見)= 0,量的頁 = /ds04、/bianche、/ie/<h>/sum、/allocation、/ie-list(manager);量到的格數 > 0 才算量到;
    ② 對照組:各製程明細表(/ie-edit 四段,editor)與部件勾選表(/allocation,manager)表內可輸入的格 > 0;
    ③ 衍生欄(標時 st-out、理論 th-out、公式正常時間 d-*、post 理論 po-*)格子 td 帶灰底類名 mp-cell、input 是 disabled / readonly。"""
    S = U['統計頁']
    # SUM 頁(/ie/<h>/sum)整頁是統計表 ⇒ 它的表全部算;其他頁只算表頭含四個字的那幾欄
    # (第一趟只算表頭含字的欄 ⇒ SUM 頁表頭是 Segment / System Ops… 沒有「SUM」字樣,整頁漏量;結果檔第三節照實記)
    sp = [p for p in S if p.startswith('/ie/') and p.endswith('/sum')]
    sm = (S[sp[0]].get('表內輸入') or {}) if sp else {}
    cells = (sm.get('td') or 0) + sum(c['cells'] for p in S.values() for t in (p.get('統計欄') or []) for c in t['cols'])
    inps = (sm.get('en_inputs') or 0) + sum(c['inputs'] for p in S.values() for t in (p.get('統計欄') or []) for c in t['cols'])
    per = {p: [(c['hdr'], c['cells'], c['inputs']) for t in (S[p].get('統計欄') or []) for c in t['cols']] for p in S}
    E = U['編輯頁各段']
    ed_in = sum(z['en_inputs'] for s in E for z in E[s])
    al = (S.get('/allocation') or {}).get('表內輸入') or {}
    der = sum(z['der'] for s in E for z in E[s])
    bad = sum(z['der_td_no_mpcell'] + z['der_editable'] for s in E for z in E[s])
    return items({
        '① 統計表可輸入的格 = 0': [R.X if cells == 0 else pf(inps == 0),
                              '統計格數 %d(SUM 頁表內 td %s + 其他頁四字欄)、可輸入 %d;SUM 頁 %s;各頁四字欄(欄, 格, 可輸入)%s' % (cells, sm.get('td'), inps, sm, str(per)[:300])],
        '② 對照組:明細表與勾選表可輸入的格 > 0': [R.X if not al.get('tables') else pf(ed_in > 0 and (al.get('en_inputs') or 0) > 0),
                                      '編輯頁四段表內可輸入 %d;勾選表(/allocation)表內 %s%s' % (ed_in, al, '(勾選表頁沒畫出任何表 ⇒ 量不到)' if not al.get('tables') else '')],
        '③ 衍生欄灰底(mp-cell)鎖死': [pf(der > 0 and bad == 0), '衍生欄 input %d 個;td 沒 mp-cell 或可編輯的 %d' % (der, bad)]})


DER_TD = "      h+='<td class=\"mp-cell '+colCls(c)+frzCls(c,cols)+'\">'"
BODY_END = '</body>'


def seg108():
    U0 = ui11('base')[2]
    base = frun(j108, U0)
    out = []
    # 第一趟(tag statin)造在 /ds04 完成時數那一格 ⇒ 沙盒 /ds04 沒畫出任何表、狀態沒出現(工具自己挑錯頁,結果檔第三節照實記)⇒ 改造在 SUM 頁
    _, made, U = ui11('sumin', edit_f(('ie_sum.html', "        <td>${sysOps != null ? fmt(sysOps,4) : '—'}</td>",
                                       "        <td><input class=\"redrun-in\" value=\"${sysOps != null ? fmt(sysOps,4) : '—'}\"></td>")))
    S = U.get('統計頁') or {}
    sp = [p for p in S if p.startswith('/ie/') and p.endswith('/sum')]
    n = ((S[sp[0]].get('表內輸入') or {}).get('en_inputs') or 0) if sp else 0
    out.append(dao_need('① 把統計表任一格改成可輸入 ⇒ 第 ① 點數到 ≥ 1 格 ⇒ 必紅', 'HEAD 樹複本 ie_sum.html(SUM 頁)System Ops 那一欄每一格包成一個沒 disabled / readonly 的 input;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j108, U), [0], made, (n >= 1, 'SUM 頁表內可輸入 %d' % n)))
    _, made, U = ui11('pagedis', edit_f((ED, BODY_END, "<script>/* redrun:各製程明細表整頁設 disabled */setInterval(()=>document.querySelectorAll('table.zt input,table.zt select,table.zt textarea').forEach(e=>{e.disabled=true;}),100);</script>\n" + BODY_END)))
    E = U.get('編輯頁各段') or {}
    n = sum(z['en_inputs'] for s in E for z in E[s])
    out.append(dao_need('② 把各製程明細表整頁設 disabled ⇒ 對照組數到 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 文末加一段:每 100 ms 把 table.zt 裡所有 input / select / textarea 設 disabled;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j108, U), [1], made, (n == 0 and sum(z['rows'] for s in E for z in E[s]) > 0, '編輯頁表內可輸入 %d' % n)))
    _, made, U = ui11('nompcell', edit_f((ED, DER_TD, "      h+='<td class=\"'+colCls(c)+frzCls(c,cols)+'\">'   // redrun:衍生欄拿掉灰底類名")))
    E = U.get('編輯頁各段') or {}
    n = sum(z['der_td_no_mpcell'] for s in E for z in E[s])
    out.append(dao_need('③ 拿掉一個衍生欄的灰底樣式類名 ⇒ 第 ③ 點必紅', 'HEAD 樹複本 ie_model_edit.html rowHtml() 衍生欄(der)那一格的 td 拿掉 mp-cell;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j108, U), [2], made, (n >= 1, '衍生欄 td 沒 mp-cell %d' % n)))
    return out, '基線 = probe ui(seed 基線那一顆庫 + HEAD 樹複本沙盒站;editor 開 /ie-edit 四段(C879 標準樣本),manager 開 /ds04、/bianche、/ie/<h>/sum、/allocation、/ie-list)'


# ───────────── 109 · SPEC §2-1 ─────────────
SA_SEGS = ('stitching', 'assembly', 'stf')


def tgt(E, segs):
    return {s: [(z['zone'], [h for h in z['ths'] if re.search('生產目標|生产目标', h)]) for z in E[s] if any(re.search('生產目標|生产目标', h) for h in z['ths'])] for s in segs}


def j109(U, A, CF):
    """驗收(照抄原文)。① 真畫面結構 A(針車 / 成型 / STF 三個頁籤的分區表)表頭找不到【生產目標】(命中 0;量到的表 > 0);
    ② 成型UV / STF 四區:API 欄清單每一區有 row_eolr、真畫面表頭有 EOLR;新插一列不給 EOLR ⇒ 理論人數用 190;改第 1 道 EOLR 190 → 150 ⇒ 理論 = 標時 ÷ (3600 ÷ 150)、且跟改前不同;
    ③ 兩種理論人數公式各量一區(標時 ÷ TT:針車主流;標時 ÷ (3600 ÷ 該列 EOLR):STF 貼底),EOLR 60 / 120 兩份,與 Excel 重算值逐格相同(差 > 1e-9 算不同;第 19 批 calc_fed 量表原樣,先比輸入)。"""
    E = U['編輯頁各段']
    hit = tgt(E, SA_SEGS)
    nz = sum(len(E[s]) for s in SA_SEGS)
    P = A['109 ② 逐列 EOLR']
    hdr = {z['zone']: any('EOLR' in h for h in z['ths']) for s in ('assembly', 'stf') for z in E[s] if z['zone'] in PE5}
    nw, ch = P['新插一列(沒給 EOLR)'], P['改第 1 道 EOLR 190 → 150']
    th0, th1 = ch['理論 前 → 後']
    exp = ch['期望(標時 ÷ (3600 ÷ 150))']
    ok2 = (all(P[z]['cols 有 row_eolr'] for z in PE5) and all(hdr.get(z) for z in PE5) and nw.get('用的 EOLR') == 190.0
           and th1 is not None and exp is not None and abs(th1 - exp) <= 1e-9 * max(1, abs(exp)) and th0 is not None and abs(th1 - th0) > 1e-9)
    C = CF.get('比對') or {}
    res3 = {}
    for e in ('EOLR 60', 'EOLR 120'):
        for k in ('stitching/針車主流', 'stf/貼底'):
            r = (C.get(e) or {}).get(k) or {}
            bad = [x for x in r.get('輸出不同') or [] if x.get('欄') == '理論人數']
            res3['%s %s' % (e, k)] = [r.get('系統有這個分區'), r.get('Excel 列數'), len(r.get('輸入不同') or []), r.get('輸出相同格數'), len(bad), bad[:1]]
    ok3 = bool(res3) and all(v[0] and (v[1] or 0) > 0 and v[2] == 0 and (v[3] or 0) > 0 and v[4] == 0 for v in res3.values())
    return items({
        '① 結構 A 各區表頭找不到【生產目標】': [pf(nz > 0 and not any(hit.values())), '針車 / 成型 / STF %d 張分區表;命中 %s' % (nz, hit)],
        '② 成型UV / STF 四區每列有 EOLR、預設 190、改一列 EOLR 理論跟著變': [pf(ok2), 'API row_eolr 欄 %s;畫面表頭有 EOLR %s;新插一列 %s;改第 1 道 %s'
                                                              % ({z: P[z]['cols 有 row_eolr'] for z in PE5}, hdr, nw, ch)],
        '③ 兩種理論人數公式各量一區與 Excel 逐格相同': [pf(ok3), '(系統有這區, Excel 列數, 輸入不同, 輸出相同格數, 理論人數不同格數, 例) %s' % str(res3)[:400]]})


PE5 = ('成型UV', '打粗', '水洗', '照射', '貼底')
THEAD_END = "  h+='</tr></thead><tbody>';"
DIV_USE = "        div = _row_eolr_divisor(row, segment, zone)\n        out['theory_operators'] = st / (div if div is not None\n"
TT_USE = "                                        else mp_divisor(eolr, segment))"


def seg109():
    U0, A0, C0 = ui11('base')[2], api11('base')[2], calc11('base')[2]
    base = frun(j109, U0, A0, C0)
    out = []
    _, made, U = ui11('tgtA', edit_f((ED, THEAD_END, "  if(z.zone==='針車主流') h+='<th>生產目標(雙/H)</th>';   // redrun:結構 A 一區加回生產目標\n" + THEAD_END)))
    hit = tgt(U.get('編輯頁各段') or {s: [] for s in SA_SEGS}, SA_SEGS) if U.get('編輯頁各段') else {}
    out.append(dao_need('① 在結構 A 任一區(針車主流)加回【生產目標】欄 ⇒ 命中 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表表頭在針車主流多畫一格「生產目標(雙/H)」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j109, U, A0, C0), [0], made, (any(hit.values()), str(hit)[:300])))
    _, made, A = api11('divtt', edit_f((DB, DIV_USE, DIV_USE.replace('        div = _row_eolr_divisor(row, segment, zone)\n', '        div = None   # redrun:理論人數改回 標準時間 ÷ TT\n'))))
    ch = ((A.get('109 ② 逐列 EOLR') or {}).get('改第 1 道 EOLR 190 → 150') or {})
    t = ch.get('理論 前 → 後') or [None, None]
    out.append(dao_need('② 把成型UV / STF 四區的理論人數改回 標準時間 ÷ TT ⇒ 改一列 EOLR 理論人數不變 ⇒ 必紅',
                        'HEAD 樹複本 database.py ie_row_derive() 不讀該列 EOLR(div = None ⇒ 走頁籤層 TT);沙盒站跑 probe api 原樣(畫面那一份用基線,本道只動 database.py 的理論人數那一行)',
                        base, frun(j109, U0, A, C0), [1], made, (t[0] is not None and t[1] is not None and abs(t[0] - t[1]) <= 1e-12, str(ch)[:300])))
    _, made, CF = calc11('tt11', edit_f((DB, TT_USE, "                                        else mp_divisor(eolr, segment) * 1.1)   # redrun:標時 ÷ TT 那一式改錯")))
    r = ((CF.get('比對') or {}).get('EOLR 120') or {}).get('stitching/針車主流') or {}
    bad = [x for x in r.get('輸出不同') or [] if x.get('欄') == '理論人數']
    out.append(dao_need('③ 把兩種理論人數公式任一種改錯 ⇒ 與 Excel 逐格比對差 > 1e-9 ⇒ 必紅',
                        'HEAD 樹複本 database.py ie_row_derive() 標時 ÷ TT 那一式的除數 ×1.1(紅向欄的例「EOLR 固定用 190」在這份資料上造不出不同的值:Excel 成型 / STF 逐列 EOLR 全是 190「默認190」、樣本 row_eolr 全 190 ⇒ 改用同一句「任一種改錯」的另一種);'
                        '沙盒站跑 probe calc(第 19 批 calc_fed)原樣', base, frun(j109, U0, A0, CF), [2], made, (bool(bad), str(bad[:1])[:300])))
    return out, ('基線 = probe ui / api(seed 基線那一顆庫 + HEAD 樹複本沙盒站,C879 標準樣本)+ probe calc(第 19 批 calc_fed 原樣:C1013 樣本餵 Excel 輸入後與 Excel 重算值逐格比;'
                 'Excel 重算檔 b19_xlcalc_60 / 120.json 從 9_待刪\\032_recheck 拷進落檔夾)')


# ───────────── 110 · SPEC §2-2 ─────────────
def j110(U, A):
    """驗收(照抄原文)C-1288 四點 + 紅向欄點名的 C-711 那段驗收 ①③。
    ① 裁斷機真畫面有【正常時間】欄、灰底鎖死(td.mp-cell、input disabled / readonly)、值 = 3600 ÷ 刀 ÷ 層 ÷ 連刀 × 片(API 逐列比,差 ≤ 1e-9);
    ② 改第 1 道寬放率 ⇒ 標時跟著變、= 正常時間 × (1 + 寬放 / 100);③ 裁斷頁籤表頭【生產目標】命中 0;④ 裁斷頁籤後製標時(ps-*)可填的格 > 0;
    ⑤ C-711:送去畫面的裁斷機 cols 裡 post_* / post:: = 0、真畫面裁斷機 zone-h / hdr1 / tbody colspan = 30。"""
    E = U['編輯頁各段']
    cz = {z['zone']: z for z in E['cutting']}
    k = cz.get('裁斷機') or {}
    C = A['110 ①② 裁斷機']
    rows = C['各列']
    w = C['改第 1 道寬放率']
    s0, s1 = w['標時 前 → 後']
    exp = w['期望(正常時間 × (1 + 寬放/100))']
    hit = [h for z in E['cutting'] for h in z['ths'] if re.search('生產目標|生产目标', h)]
    pst = sum(z['post_std_en'] for z in E['cutting'])
    return items({
        '① 裁斷機有正常時間欄、灰底鎖死、值 = 3600÷刀÷層÷連刀×片': [pf(any('正常時間' in h for h in k.get('ths') or []) and k.get('nt_der', 0) > 0 and k.get('nt_der') == k.get('nt_der_locked_gray')
                                                       and bool(rows) and all(r['相同'] for r in rows)),
                                                    '表頭有正常時間 %s;公式正常時間格 %s、灰底鎖死 %s;API 逐列 %s' % (any('正常時間' in h for h in k.get('ths') or []), k.get('nt_der'), k.get('nt_der_locked_gray'),
                                                                                        [(r['seq'], r['刀 層 連刀 片'], r['正常時間(系統)'], r['正常時間(3600÷刀÷層÷連刀×片)']) for r in rows])],
        '② 改寬放率 ⇒ 標時跟著變(= 正常時間 × (1+寬放))': [pf(s0 is not None and s1 is not None and abs(s1 - s0) > 1e-9 and exp is not None and abs(s1 - exp) <= 1e-9 * max(1, abs(exp))), str(w)],
        '③ 【生產目標】命中 0': [pf(len(E['cutting']) > 0 and not hit), '裁斷頁籤 %d 張分區表;命中 %s' % (len(E['cutting']), hit)],
        '④ 後製標時仍填得進去(對照組)': [pf(pst > 0), '裁斷頁籤後製標時可填 %d 格(全部 %d)' % (pst, sum(z['post_std_all'] for z in E['cutting']))],
        '⑤ C-711:cols 不含 post_*、裁斷機 colspan = 30': [pf(C['cols 裡 post_* / post:: 個數'] == 0 and k.get('colspan_zoneh') == 30 and k.get('colspan_hdr1') == 30 and k.get('colspan_tbody') == 30),
                                                   'cols 裡 post 欄 %d;zone-h / hdr1 / tbody colspan %s' % (C['cols 裡 post_* / post:: 個數'], [k.get('colspan_zoneh'), k.get('colspan_hdr1'), k.get('colspan_tbody')])]})


NT_CUT = "        return 3600.0 / cph / lay / (il or 1.0) * qty\n"
STD_AP = "        ap = f('allowance_pct')\n        return nt * (1.0 + (DEFAULT_ALLOWANCE_PCT if ap is None else ap) / 100.0)\n"
PS_IN = "         +srcInput('ps-'+p.key, z, s, sv, postLabel(p))+'</span></td>'+"
SCOLS = "    return [k for k in cols\n            if not (str(k).startswith('post_') or str(k).startswith('post::'))]"


def seg110():
    U0, A0 = ui11('base')[2], api11('base')[2]
    base = frun(j110, U0, A0)
    out = []
    _, made, A = api11('noil', edit_f((DB, NT_CUT, "        return 3600.0 / cph / lay * qty   # redrun:少除連刀\n")))
    rows = ((A.get('110 ①② 裁斷機') or {}).get('各列') or [])
    out.append(dao_need('① 裁斷機【正常時間】公式少除連刀 ⇒ 值 ≠ 3600÷刀÷層÷連刀×片 ⇒ 必紅', 'HEAD 樹複本 database.py row_normal_time() 裁斷機那一式拿掉 ÷ 連刀;沙盒站跑 probe api 原樣(畫面那一份用基線,本道只動 database.py 那一行)',
                        base, frun(j110, U0, A), [0], made, (any(r['相同'] is False for r in rows), str([(r['seq'], r['刀 層 連刀 片'], r['正常時間(系統)'], r['正常時間(3600÷刀÷層÷連刀×片)']) for r in rows])[:300])))
    _, made, A = api11('noap', edit_f((DB, STD_AP, "        if segment == 'cutting' and z0 == '裁斷機':\n            return nt   # redrun:裁斷機標時改回舊式(不套寬放)\n" + STD_AP)))
    w = ((A.get('110 ①② 裁斷機') or {}).get('改第 1 道寬放率') or {})
    s = w.get('標時 前 → 後') or [None, None]
    out.append(dao_need('② 標時改回舊式(不套寬放)⇒ 改寬放率標時不變 ⇒ 必紅', 'HEAD 樹複本 database.py row_std() 裁斷機標時 = 正常時間(不乘 1+寬放);沙盒站跑 probe api 原樣',
                        base, frun(j110, U0, A), [1], made, (s[0] is not None and s[0] == s[1], str(w)[:300])))
    _, made, U = ui11('tgtB', edit_f((ED, THEAD_END, "  if(z.zone==='裁斷機') h+='<th>生產目標(雙/H)</th>';   // redrun:裁斷機加回生產目標\n" + THEAD_END)))
    E = U.get('編輯頁各段') or {}
    hit = [h for z in E.get('cutting') or [] for h in z['ths'] if re.search('生產目標|生产目标', h)]
    out.append(dao_need('③ 加回【生產目標】欄 ⇒ 命中 ≠ 0 ⇒ 必紅', 'HEAD 樹複本 ie_model_edit.html 分區表表頭在裁斷機多畫一格「生產目標(雙/H)」;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j110, U, A0), [2], made, (bool(hit), str(hit))))
    _, made, U = ui11('pslock', edit_f((ED, PS_IN, "         +srcInput('ps-'+p.key, z, s, sv, postLabel(p)).replace('<input','<input disabled')+'</span></td>'+   // redrun:後製標時鎖死")))
    E = U.get('編輯頁各段') or {}
    pst = [(z['post_std_en'], z['post_std_all']) for z in E.get('cutting') or []]
    out.append(dao_need('④ 對照組:把後製六組的標時鎖死 ⇒ 第 ④ 點必紅', 'HEAD 樹複本 ie_model_edit.html rowHtml() 後製標時那一格 input 加 disabled;沙盒站 + 真瀏覽器跑 probe ui 原樣',
                        base, frun(j110, U, A0), [3], made, (sum(x[0] for x in pst) == 0 and sum(x[1] for x in pst) > 0, str(pst))))
    mt = edit_f((DB, SCOLS, "    return list(cols)   # redrun:拿掉 C-711 濾 post_* / post:: 那一刀"))
    _, made, A = api11('c711', mt)
    _, made2, U = ui11('c711', mt)
    k = {z['zone']: z for z in (U.get('編輯頁各段') or {}).get('cutting') or []}.get('裁斷機') or {}
    npost = (A.get('110 ①② 裁斷機') or {}).get('cols 裡 post_* / post:: 個數')
    out.append(dao_need('⑤ C-711 驗收 ④:拿掉濾 post_* / post:: 那一刀 ⇒ colspan 退回 48、小計偏 ⇒ 必紅',
                        'HEAD 樹複本 database.py screen_cols() 不濾 post 欄群(原樣回 get_zone_cols);沙盒站跑 probe api + 真瀏覽器 probe ui(同一份破壞各一趟)',
                        base, frun(j110, U, A), [4], made, ((npost or 0) > 0 and k.get('colspan_zoneh') not in (None, 30),
                                                           'cols 裡 post 欄 %s;zone-h / hdr1 / tbody colspan %s' % (npost, [k.get('colspan_zoneh'), k.get('colspan_hdr1'), k.get('colspan_tbody')]))))
    return out, '基線 = probe ui / api(seed 基線那一顆庫 + HEAD 樹複本沙盒站,C879 標準樣本;裁斷機 3 道,其中 2 道連刀 ≠ 1)'


SEGS = {1: (seg101, True), 2: (seg102, True), 3: (seg103, False), 4: (seg104, False), 5: (seg105, False),
        6: (seg106, False), 7: (seg107, False), 8: (seg108, True), 9: (seg109, True), 10: (seg110, True)}

if __name__ == '__main__':
    sys.exit(R.main(11, SEGS, sys.argv[1:]))
