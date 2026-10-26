# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 16 批 第 157 條 §8-1 建立順序(九步,不可跳):真畫面探針(經 heavy.py run 4 起)。

驗收欄(照抄原文 10_SPEC 8-1【驗收】):九步逐步走得出來(真畫面,不是 API 通);且【跳步後果】兩條各配一次:
  ③ 沒做就分派 ⇒ editor 進去是空表 · ⑨ 沒做 ⇒ 編制表取不到數;199 個 header 那一句(129 現況)量的時候現數。
九步(本節原文那一張表):
  ① 鞋型 manager 建(/models 新增鞋型)            ② Model manager 建(那一組的【＋ 新增 Model】→ 填唯一鍵 → 建立)
  ③ 第一個 ART manager 掛(【掛 ART】→ 選 → 掛上)   ④ 其餘 ART manager 掛(同上,第二個)
  ⑤ 分派 manager 指派 Model 給 editor(/ie-list 右鍵 → 分派 → 輸入 editor 帳號)
  ⑥ 製程明細 editor 逐道輸入(/ie-edit 改一格 → 儲存)   ⑦ 送審 editor(列表頁右鍵 → 送審)
  ⑧ 審核 manager 通過(/ie/reviews → 通過)          ⑨ 鎖定 manager → 成為編制表的取數來源(通過帳那一列 = 鎖定版)
每一步:畫面上那一顆找得到、按得下去,而且庫裡真的變了 ⇒ 那一步 ok;畫面走不出來 ⇒ 記【畫面走不出來】,
  為了量後面幾步,改打同一支 API 補上那一步(記【API 補】),那一步仍算 ★不合。
跳步後果:
  ③ 沒做就分派:另建一個沒掛 ART 的 Model,manager 打分派 ⇒ 看分派成不成、editor 開 /ie-edit 是不是空表;
  ⑨ 沒做:/api/bianzhi/detail(編制表那一支取數 API;month 預設)裡挑一個有 IE、沒鎖定版的 Model ⇒ 它的三段數字;
    再走送審 → 通過(= 鎖定)⇒ 同一個 Model 三段數字。
沙盒:HEAD 樹複本(或變體)+ station.db 線上複本 + 沙盒帳號(acc_032_recheck_b04_probe 那一套 start / login / api)。
用法:python tools\\redrun_b16_nine.py <落檔夾> [變體]
變體 noasg:/models 的【掛 ART】列表不出【掛上】鈕(畫面走不出 ③④;API /api/ie/transfer_art 照常)。
"""
import io
import json
import os
import re
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acc_032_recheck_b04_probe as B4P   # noqa: E402

EOLR = 120
SHOE = 'B16九步鞋型'
KEY = 'B16-NINE-1'
KEY0 = 'B16-NOART-1'
VARIANTS = {
    'base': [],
    'noasg': [('models.html', "        '<button class=\"btn g\" onclick=\"assign('+mid+')\">掛上</button>';",
               "        '';")],
}


def make_tree(base, out_dir, var):
    pairs = VARIANTS[var]
    if not pairs:
        return base, '原樣(HEAD 樹)'
    t = os.path.join(out_dir, 'tree_%s' % var)
    if os.path.isdir(t):
        shutil.rmtree(t)
    shutil.copytree(base, t)
    made = []
    for rel, a, b in pairs:
        p = os.path.join(t, rel)
        src = io.open(p, encoding='utf-8', newline='').read()
        if '\r\n' in src:
            a, b = a.replace('\n', '\r\n'), b.replace('\n', '\r\n')
        n = src.count(a)
        if n != 1:
            raise AssertionError('破壞造不上去:%s 原句命中 %d 處' % (rel, n))
        io.open(p, 'w', encoding='utf-8', newline='').write(src.replace(a, b))
        made.append('%s:「%s」→「%s」' % (rel, a.strip()[:60], b.strip()[:60]))
    return t, ';'.join(made)


def main():
    out_dir, var = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else 'base')
    os.makedirs(out_dir, exist_ok=True)
    B4P.BOX = os.path.join(os.path.dirname(out_dir), 'basetree')
    os.makedirs(B4P.BOX, exist_ok=True)
    base = B4P.tree()
    t, made = make_tree(base, out_dir, var)
    B4P.BOX = out_dir
    B4P.tree = lambda: t
    LA, srv, root = B4P.start(5961)
    db = srv.db
    q, x, vis, dlg_ok = B4P.q, B4P.x, B4P.vis, B4P.dlg_ok
    shots = os.path.join(out_dir, 'shots')
    os.makedirs(shots, exist_ok=True)
    out = {'head': B4P.head(), 'tree': root, '變體': var, '造上去': made, 'steps': [], '跳步': {}}
    steps = out['steps']

    def step(no, name, ok, got, via='畫面', page=None):
        sp = None
        if page is not None:
            sp = os.path.join(shots, '%02d_%s.png' % (no, name))
            try:
                page.screenshot(path=sp)
            except Exception:
                sp = None
        steps.append({'步': no, '名': name, 'ok': bool(ok) and via == '畫面', '走法': via, '實得': got, '截圖': sp})
        print('步 %s %s %s(%s)%s' % (no, name, '合' if ok and via == '畫面' else '★不合', via, str(got)[:200]), flush=True)

    try:
        from playwright.sync_api import sync_playwright
        cm, ce = B4P.api(LA, srv, 'manager'), B4P.api(LA, srv, 'editor')
        uid_ed = q(db, 'SELECT id FROM sys_users WHERE username=?', LA.USERS['editor'][0])[0]['id']
        # 沙盒資料前置:拿兩個有 IE 的 ART 出來當【沒掛的 ART】(複本裡 ob_articles.model_id 設 NULL;只在沙盒庫)
        # (5140 複本 ie_process 0 列、IE 全在 model_ie_process;沒掛的 ART 0 個 ⇒ 從一個掛了 2 個以上 ART 的 Model 抽兩個出來)
        src_m = q(db, "SELECT a.model_id mid, COUNT(*) n FROM ob_articles a WHERE a.model_id IS NOT NULL AND a.header_id IS NOT NULL"
                      " GROUP BY a.model_id HAVING n>=2 ORDER BY a.model_id DESC LIMIT 1")
        assert src_m, '母體不成立:找不到掛了 2 個以上 ART 的 Model'
        arts = q(db, 'SELECT art, header_id FROM ob_articles WHERE model_id=? AND header_id IS NOT NULL ORDER BY header_id LIMIT 2', src_m[0]['mid'])
        for a in arts:
            x(db, 'UPDATE ob_articles SET model_id=NULL WHERE art=? AND header_id=?', a['art'], a['header_id'])
        out['資料前置'] = {'從哪個 Model 抽出來': src_m[0]['mid'], '兩個 ART': arts}
        with sync_playwright() as p:
            br = p.chromium.launch()
            mctx, mpg, _ = B4P.login(br, srv, LA, 'manager')
            # ① 鞋型
            mpg.goto(srv.base + '/models')
            mpg.wait_for_timeout(3500)
            ok = False
            if vis(mpg, '#nShoe').get('visible') and vis(mpg, '#btn-add-shoe').get('visible'):
                mpg.fill('#nShoe', SHOE)
                mpg.click('#btn-add-shoe')
                mpg.wait_for_timeout(1500)
                ok = SHOE in mpg.evaluate('()=>document.body.innerText')
            step(1, '鞋型', ok, '新增鞋型輸入格 + 鈕 ⇒ 畫面上出現「%s」%s(鞋型建了第一個 Model 才進庫)' % (SHOE, ok), page=mpg)
            # ② Model
            mid = None
            btn = mpg.locator('button[onclick^="showAddModel(\'%s\'"]' % SHOE)
            if btn.count():
                btn.first.click()
                mpg.wait_for_timeout(600)
                inp = mpg.locator('input[id^="nmk-"]')
                if inp.count():
                    inp.first.fill(KEY)
                    mpg.locator('button[onclick^="createModelUnder(\'%s\'"]' % SHOE).first.click()
                    mpg.wait_for_timeout(3000)
            r = q(db, 'SELECT id FROM model WHERE model_key=?', KEY)
            mid = r[0]['id'] if r else None
            step(2, 'Model', bool(mid), '那一組【＋ 新增 Model】鈕 %d 顆 ⇒ 填 %s 建立 ⇒ 庫裡 model id %s' % (btn.count(), KEY, mid), page=mpg)
            if not mid:
                st, j = cm.call('POST', '/api/model/create', {'model_key': KEY, 'display_name': SHOE})
                mid = q(db, 'SELECT id FROM model WHERE model_key=?', KEY)[0]['id']
                steps[-1]['走法'] = 'API 補'
            # ③ ④ 掛 ART
            for no, a in ((3, arts[0]), (4, arts[1])):
                n_ie0 = q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', mid)[0]['n']
                mpg.goto(srv.base + '/models')
                mpg.wait_for_timeout(3500)
                via = '畫面'
                b = mpg.locator('button[onclick="showAssign(%d)"]' % mid)
                got = '【掛 ART】鈕 %d 顆' % b.count()
                if b.count():
                    b.first.click()
                    mpg.wait_for_timeout(800)
                    sel = mpg.locator('#pick%d' % mid)
                    hang = mpg.locator('#asg%d button' % mid, has_text='掛上')
                    got += ';下拉 %d、掛上鈕 %d' % (sel.count(), hang.count())
                    if sel.count() and hang.count():
                        sel.select_option('%s|%s' % (a['art'], a['header_id']))
                        hang.first.click()
                        mpg.wait_for_timeout(3000)
                now = q(db, 'SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', a['art'], a['header_id'])[0]['model_id']
                if now != mid:
                    via = 'API 補'
                    cm.call('POST', '/api/ie/transfer_art', {'items': [{'art': a['art'], 'header_id': a['header_id']}], 'to_model_id': mid})
                    now = q(db, 'SELECT model_id FROM ob_articles WHERE art=? AND header_id=?', a['art'], a['header_id'])[0]['model_id']
                n_ie1 = q(db, 'SELECT COUNT(*) n FROM model_ie_process WHERE model_id=?', mid)[0]['n']
                step(no, '第一個 ART' if no == 3 else '其餘 ART', now == mid, '%s ⇒ ART %s 掛到 Model %s:%s;Model 工序列 %d → %d' % (got, a['art'], mid, now == mid, n_ie0, n_ie1),
                     via=via, page=mpg)
            # ⑤ 分派(/ie-list 右鍵 → 分派)
            via, ok = '畫面', False
            mpg.goto(srv.base + '/ie-list')
            mpg.wait_for_timeout(4500)
            n = mpg.locator('#gtabs button.gtab').count()
            for i in range(max(1, n)):
                if n:
                    mpg.locator('#gtabs button.gtab').nth(i).click()
                    mpg.wait_for_timeout(500)
                if mpg.locator('tr.mrow[data-model="%d"]' % mid).count():
                    break
            row = mpg.locator('tr.mrow[data-model="%d"] td.mk' % mid)
            got = '總表上 Model %d 那一列 %d 列' % (mid, row.count())
            if row.count():
                row.first.click(button='right')
                mpg.wait_for_timeout(800)
                ca = mpg.locator('#ctx-assign')
                got += ';右鍵選單【分派】%d(disabled %s)' % (ca.count(), ca.first.get_attribute('disabled') if ca.count() else None)
                if ca.count():
                    ca.first.click()
                    dlg_ok(mpg, LA.USERS['editor'][0])
                    mpg.wait_for_timeout(2500)
            ok = bool(q(db, 'SELECT 1 FROM ie_assignments WHERE user_id=? AND header_id IN (SELECT header_id FROM ob_articles WHERE model_id=?)', uid_ed, mid))
            if not ok:
                via = 'API 補'
                cm.call('POST', '/api/model/%d/assign' % mid, {'user_id': uid_ed})
            step(5, '分派', ok, got + ' ⇒ 庫裡分派到 editor %s' % ok, via=via, page=mpg)
            # ⑥ 製程明細(editor /ie-edit 改一格 → 儲存)
            ectx, epg, _ = B4P.login(br, srv, LA, 'editor')
            via = '畫面'
            u0 = q(db, "SELECT COUNT(*) n FROM model_ie_process WHERE model_id=? AND updated_by=?", mid, LA.USERS['editor'][0])[0]['n']
            epg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR))
            try:
                epg.wait_for_selector('#grid tr[data-zone]', timeout=30000)
            except Exception:
                pass
            epg.wait_for_timeout(1500)
            # 先找已有的道;一道都沒有(空表)就打在常駐空白新增列(逐道輸入的第一道就是從那一列打進去)
            c = epg.evaluate("""()=>{const ok=i=>!i.disabled&&!i.readOnly&&i.offsetParent&&i.type!=='checkbox'&&i.type!=='hidden';
                 let i=[...document.querySelectorAll('#grid tr[data-zone]:not([data-newrow]) input')].find(ok);
                 let where='既有的道'; if(!i){ i=[...document.querySelectorAll('#grid tr[data-newrow] input')].find(ok); where='常駐空白新增列'; }
                 if(!i) return null; i.setAttribute('data-b16','1'); return where+':'+(i.name||i.getAttribute('data-f')||'')+'='+i.value;}""")
            if c is not None:
                epg.locator('input[data-b16="1"]').fill('7')
                epg.locator('input[data-b16="1"]').press('Tab')
                epg.locator('#btn-save').click()
                epg.wait_for_timeout(3500)
            u1 = q(db, "SELECT COUNT(*) n FROM model_ie_process WHERE model_id=? AND updated_by=?", mid, LA.USERS['editor'][0])[0]['n']
            step(6, '製程明細', u1 > u0, '可填格找得到 %s(原值 %r)→ 改 7 → 儲存 ⇒ editor 改過的列 %d → %d' % (c is not None, c, u0, u1), page=epg)
            # ⑦ 送審(editor 列表頁右鍵)
            sid = (q(db, 'SELECT MIN(id) s FROM model_ie_stage WHERE model_id=?', mid) or [{}])[0].get('s')
            via = '畫面'
            epg.goto(srv.base + '/ie-list')
            epg.wait_for_timeout(4500)
            n = epg.locator('#gtabs button.gtab').count()
            for i in range(max(1, n)):
                if n:
                    epg.locator('#gtabs button.gtab').nth(i).click()
                    epg.wait_for_timeout(500)
                if epg.locator('tr.mrow[data-model="%d"]' % mid).count():
                    break
            row = epg.locator('tr.mrow[data-model="%d"] td.mk' % mid)
            got = '總表上那一列 %d' % row.count()
            if row.count():
                row.first.click(button='right')
                epg.wait_for_timeout(800)
                cr = epg.locator('#ctx-review')
                got += ';右鍵【送審】%d' % cr.count()
                if cr.count():
                    cr.first.click()
                    dlg_ok(epg)
                    epg.wait_for_timeout(1500)
                    dlg_ok(epg)
                    epg.wait_for_timeout(2500)
            pend = q(db, "SELECT id FROM ie_review WHERE model_stage_id IN (SELECT id FROM model_ie_stage WHERE model_id=?) AND status='pending' ORDER BY id DESC", mid)
            if not pend:
                via = 'API 補'
                ce.call('POST', '/api/model/%d/review/submit' % mid, {'stage_id': sid, 'eolr': EOLR})
                pend = q(db, "SELECT id FROM ie_review WHERE model_stage_id IN (SELECT id FROM model_ie_stage WHERE model_id=?) AND status='pending' ORDER BY id DESC", mid)
            step(7, '送審', via == '畫面' and bool(pend), got + ' ⇒ pending %s' % [r_['id'] for r_ in pend], via=via, page=epg)
            # ⑧ 審核(manager /ie/reviews 通過)
            rid = pend[0]['id'] if pend else None
            via = '畫面'
            mpg.goto(srv.base + '/ie/reviews')
            mpg.wait_for_timeout(3000)
            b = mpg.locator('button.b-ok[onclick="approve(%d)"]' % rid) if rid else None
            got = '待審佇列 review %s 的【通過】鈕 %d' % (rid, b.count() if b else 0)
            if b is not None and b.count():
                b.first.click()
                dlg_ok(mpg)
                dlg_ok(mpg)
                mpg.wait_for_timeout(2500)
            st8 = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid) or [{}])[0].get('status') if rid else None
            if st8 != 'approved' and rid:
                via = 'API 補'
                st, j = cm.call('POST', '/api/ie/review/%d/approve' % rid, {})
                if j.get('need_lock_confirm') or j.get('need_confirm'):
                    cm.call('POST', '/api/ie/review/%d/approve' % rid, {'confirm': True, 'confirm_other': True})
                st8 = (q(db, 'SELECT status FROM ie_review WHERE id=?', rid) or [{}])[0].get('status')
            step(8, '審核', st8 == 'approved', got + ' ⇒ 庫裡 status %r' % st8, via=via, page=mpg)
            # ⑨ 鎖定(通過帳那一列 = 鎖定版;/models 或總表看得到【已通過】)
            appr = q(db, 'SELECT model_id, eolr, stage_id, approved_at FROM model_ie_stage_approved WHERE model_id=?', mid)
            epg.goto(srv.base + '/ie-edit?model_id=%d&eolr=%d&segment=cutting' % (mid, EOLR))
            epg.wait_for_timeout(5000)
            lb = vis(epg, '#lockbar')
            step(9, '鎖定', bool(appr) and bool(lb.get('visible')), '通過帳 %s;editor 開編輯頁 #lockbar 可見 %s 字 %r' % (appr, lb.get('visible'), (lb.get('text') or '')[:60]), page=epg)
            # ── 跳步 ③:沒掛 ART 就分派 ──
            st, j = cm.call('POST', '/api/model/create', {'model_key': KEY0, 'display_name': SHOE})
            mid0 = (q(db, 'SELECT id FROM model WHERE model_key=?', KEY0) or [{}])[0].get('id')
            sa, ja = cm.call('POST', '/api/model/%d/assign' % mid0, {'user_id': uid_ed}) if mid0 else (None, {})
            epg.goto(srv.base + '/ie-edit?model_id=%s&eolr=%d&segment=cutting' % (mid0, EOLR))
            epg.wait_for_timeout(5000)
            g = epg.evaluate("()=>({rows:document.querySelectorAll('#grid tr[data-zone]:not([data-newrow])').length, body:document.body.innerText.slice(0,200)})")
            out['跳步']['③ 沒做就分派'] = {'model': mid0, '分派 HTTP': sa, '分派回': ja, '分派成了': bool(q(db, 'SELECT 1 FROM ie_assignments a JOIN ob_articles o ON o.header_id=a.header_id WHERE o.model_id=?', mid0)) if mid0 else None,
                                       'editor 開 /ie-edit 有資料的列': g['rows'], '頁面字': g['body']}
            # ── 跳步 ⑨:沒鎖定 ⇒ 編制表取不到數 ──
            st, j = cm.call('GET', '/api/bianzhi/detail')
            cand = None
            for ln in (j.get('leans') or j.get('lean_list') or j.get('rows') or []) if isinstance(j, dict) else []:
                for m in ln.get('models', []):
                    if m.get('has_ie') and not m.get('has_locked') and m.get('model_id') and q(db, 'SELECT 1 FROM model_ie_stage WHERE model_id=?', m['model_id']):
                        cand = m
                        break
                if cand:
                    break
            allm = [m for ln in (j.get('leans') or []) for m in ln.get('models', [])] if isinstance(j, dict) else []
            nine = {'取數 API': '/api/bianzhi/detail(month 預設)', 'HTTP': st, '頂層鍵': list(j)[:12] if isinstance(j, dict) else None,
                    '母體 (has_ie, has_locked) 各幾列': {str(k): sum(1 for m in allm if (bool(m.get('has_ie')), bool(m.get('has_locked'))) == k) for k in ((True, True), (True, False), (False, True), (False, False))}}
            if cand:
                pick = lambda m: {k: m.get(k) for k in ('model_id', 'model_key', 'has_ie', 'has_locked', 'cutting', 'stitching', 'assembly', 'mp_source', 'mp_missing')}
                nine['鎖定前'] = pick(cand)
                sid9 = q(db, 'SELECT MIN(id) s FROM model_ie_stage WHERE model_id=?', cand['model_id'])[0]['s']
                x(db, "UPDATE model SET model_key=? WHERE id=? AND TRIM(COALESCE(model_key,''))=''", 'B16_M%d' % cand['model_id'], cand['model_id'])
                B4P.approve(cm, ce, cand['model_id'], sid9, db, uid_ed)
                st2, j2 = cm.call('GET', '/api/bianzhi/detail')
                aft = None
                for ln in (j2.get('leans') or j2.get('lean_list') or j2.get('rows') or []):
                    for m in ln.get('models', []):
                        if m.get('model_id') == cand['model_id']:
                            aft = pick(m)
                nine['鎖定後'] = aft
                nine['通過帳'] = q(db, 'SELECT eolr, stage_id FROM model_ie_stage_approved WHERE model_id=?', cand['model_id'])
            out['跳步']['⑨ 沒做'] = nine
            br.close()
    except Exception as e:
        import traceback
        out['錯'] = '%s: %s' % (type(e).__name__, str(e)[:500])
        out['錯_trace'] = traceback.format_exc()[-1500:]
    finally:
        srv.stop()
    io.open(os.path.join(out_dir, 'nine.json'), 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % os.path.join(out_dir, 'nine.json'), flush=True)
    if t != base:
        shutil.rmtree(t, ignore_errors=True)
    return 0 if '錯' not in out else 2


if __name__ == '__main__':
    sys.exit(main())
