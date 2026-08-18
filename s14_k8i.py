# -*- coding: utf-8 -*-
r"""★S14 · K12(★共通那一條)—— ★「每個角色三件:①看得到什麼 ②按得動什麼 ③★該擋的有沒有擋
(★節點數 0 + API 403/405/409 + ★回頭查 DB 沒改)」。

★★K12 與 K8/K9/K10/K11 ★量的不是同一件事(★寫下來,★免得被讀成「重跑」):
  ★K8~K11 是【★一個角色走完他自己那條動線】—— ★每個角色各自一輪、★各自的時點。
  ★★K12 是【★同一組探針、★同一輪、★四個角色一起量】⇒ ★它產出的是【★對照表】。
  ★★為什麼非得同一輪不可:★四個角色分別在四輪量的話,★每一輪的資料狀態都不同
    (★有沒有送審中、★有沒有鎖定、★表上有幾列)—— ★那時候欄與欄之間【★不可比】,
    ★而「A 看得到 5 顆鈕、B 看得到 2 顆」這種話★只有在可比的時候才有意義。
  ⇒ ★★對照表裡的【空格與不對稱】才是要補量的東西;★這是 K12 唯一的產出。

★★本段的兩層:
  ★①【★畫面層】★四個角色跑同一組探針(★三頁、★十幾個選擇器)—— ★純讀,★不改任何東西。
  ★②③【★閘 + 資料層】★四個角色打★同一支寫入端點 `PUT /api/model/<mid>/ie_row`,
     ★★每個角色帶【★自己的記號字串】⇒ ★回頭查 DB【★哪幾個記號真的落地了】。
     ★★這一支之所以是【最能代表】的探針:★它是「改 IE 工序數字」——
       ★J-11 裁的那件事(manager 不能改)、★F-032 裁的那件事(editor 只能改分派給自己的)
       ★兩條規則★都落在這一支上,★而四個角色在這一支上的答案★各不相同。
     ★★不用 lock／approve／delete-stage 當探針的理由:★那幾支會【★改變世界的狀態】
       (鎖了、通過了、刪掉了)⇒ ★下一個角色量到的就不是同一個世界 ⇒ ★欄與欄又不可比了。
       ★那幾支的實得★各角色已經量過(C-648 E-0a／C-653／C-654 E-18／C-655)——
       ★★本段★不重跑,★只在表上標【出自哪一個 C 編號】。
"""
import s14_run as R
import s3_verify as S3
import sim7_env as E
from s14_roles import _shot_el

ROLES = ('editor', 'manager', 'viewer', 'admin')
MARK = {'editor': 'K12記號_editor', 'manager': 'K12記號_manager',
        'viewer': 'K12記號_viewer', 'admin': 'K12記號_admin'}


def act29(br, rec):
    r"""★K12:★同一組探針、★同一輪、★四個角色一起量 ⇒ ★對照表。"""
    import sim7_act1 as A1
    A1.REC = rec
    mid, _m2, mid3 = A1.run_act1(br)
    MID = int(mid)
    SEG, ZONE = 'cutting', '裁斷機'
    M1KEY = 'GD-M1'

    def vis(p, sel):
        return p.evaluate(
            "s => {const e = document.querySelector(s);"
            " return !!(e && e.offsetParent !== null);}", sel)

    # ══ 前置 ★editor 真打一道(★D4:★三頁都空的話,★四個角色看到的都是空的
    #    ⇒ ★「看得到什麼」★四欄會一樣,★而那不是權限相同,是【沒東西可看】)══════
    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    pe.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
            wait_until='networkidle')
    pe.wait_for_selector('table.zt[data-zone]', timeout=15000)
    z = S3.read_zone(pe, ZONE)
    nr = [r for r in (z['rows'] if z else []) if r['isnew']]
    sq = nr[-1]['seq'] if nr else None
    for cls, val in (('lay', 4), ('qty', 2), ('cph', 300), ('il', 1), ('ap', 10)):
        S3.type_cell(pe, ZONE, sq, cls, val)
    S3.type_cell(pe, ZONE, sq, 'part', 'K12基準甲')     # ★裁斷機是【部件】不是工序名(C-648)
    R._save(pe)
    pe.wait_for_timeout(1200)
    ce.close()
    N_BASE = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                   (MID,))[0][0]

    # ══ ★★① 畫面層:★同一組探針 × 四個角色(★純讀,★不改任何東西)══════════════
    SEL = ('#btn-new-shoe', '#btn-export',
           '#btn-save', '#btn-save-as', '#stage-sel', '#btn-del-stage',
           '#btn-submit-review', '#btn-approve-stage')
    tbl = {}
    for role in ROLES:
        c = br.new_context(viewport={'width': 1900, 'height': 1000})
        p = c.new_page()
        E.login(p, role)
        row = {}
        p.goto(E.BASE + '/ie-list', wait_until='networkidle')
        p.wait_for_timeout(1500)
        row['n_model'] = p.evaluate("() => document.querySelectorAll('tr.mrow').length")
        row['#btn-new-shoe'] = vis(p, '#btn-new-shoe')
        row['#btn-export'] = vis(p, '#btn-export')
        try:
            p.locator('tr.mrow[data-key="%s"]' % M1KEY).first.click(button='right')
            p.wait_for_selector('#ctx', state='visible', timeout=5000)
            row['ctx'] = p.evaluate(
                """() => Array.from(document.querySelectorAll('#ctx > div'))
                     .filter(e => e.offsetParent !== null)
                     .map(d => d.id).filter(x => x && x !== 'sep')""")
            p.keyboard.press('Escape')
        except Exception:
            row['ctx'] = []
        p.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
               wait_until='networkidle')
        p.wait_for_timeout(2200)
        row['可改節點'] = A1.visible_writable(p)
        for s in SEL[2:]:
            row[s] = vis(p, s)
        row['匯入鈕'] = p.evaluate(
            """() => Array.from(document.querySelectorAll('button'))
                 .filter(b => b.offsetParent !== null
                           && (b.innerText || '').indexOf('匯入') >= 0).length""")
        _shot_el(p, 'div.top', 'S14_K12_%s_編輯頁表頭' % role)
        p.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
        p.wait_for_timeout(1200)
        row['審核頁#main'] = vis(p, '#main')
        row['確認通過鈕'] = p.evaluate(
            """() => Array.from(document.querySelectorAll('button'))
                 .filter(b => b.offsetParent !== null
                           && (b.innerText || '').indexOf('確認通過') >= 0).length""")
        tbl[role] = row
        c.close()

    # ══ ★★②③ 閘 + 資料層:★同一支寫入端點 × 四個角色 × ★各自的記號 ══════════
    # ★★每個角色寫到【自己的 seq】—— ★★第一次跑實得的坑:★`PUT ie_row` 是
    #   【★就地更新那一列】,★不是新增 ⇒ ★四個角色都打 seq=1 的話,
    #   ★後一個把前一個的記號★蓋掉,★最後庫裡只剩最後那個人的記號
    #   ⇒ ★★「哪幾個記號真的落地」這條判準在收尾時★量到的是錯的
    #     (★第一次跑:editor 與 admin 都 200、而 `model_ie_process` 1 → **1**)。
    SEQ = {'editor': 11, 'manager': 12, 'viewer': 13, 'admin': 14}
    gate = {}
    for role in ROLES:
        st, _b = E.api_as(role, 'PUT', '/api/model/%d/ie_row' % MID,
                          {'eolr': 120, 'segment': SEG, 'zone': ZONE,
                           'seq': SEQ[role],
                           'part_name': MARK[role], 'normal_time': 9})
        landed = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE part_name=?',
                       (MARK[role],))[0][0]
        gate[role] = {'http': st, 'landed': landed}
    N_AFTER = E.qdb('SELECT COUNT(*) FROM model_ie_process WHERE model_id=?',
                    (MID,))[0][0]
    marks_left = sorted(r[0] for r in E.qdb(
        'SELECT part_name FROM model_ie_process WHERE model_id=? '
        "AND part_name LIKE 'K12記號%'", (MID,)))

    # ★★判準(★逐格寫死,★不是「看起來合理」):
    #   editor:分派給他的 Model ⇒ 200 + 落地(★這是【對照組】:沒有它的話「全部都被擋」也會過)
    #   manager:J-11「manager 不能改 IE 工序數字」⇒ 403 + ★不落地
    #   viewer :F-015②唯讀 ⇒ 403 + ★不落地
    #   admin  :`_require_ie_editor` L158 含 admin ⇒ 200 + 落地(★據實記,★不判對錯)
    want = {'editor': (200, 1), 'manager': (403, 0), 'viewer': (403, 0), 'admin': (200, 1)}
    gate_ok = all(gate[r]['http'] == want[r][0] and gate[r]['landed'] == want[r][1]
                  for r in ROLES)
    # ★★資料層的另一半:★被擋的那兩個角色★一格都沒改到 ——
    #   ★指紋比不了(★通過的那兩個角色本來就會改到)⇒ ★用【記號沒有落地】+ 列數對得上。
    n_blocked_rows = E.qdb(
        "SELECT COUNT(*) FROM model_ie_process WHERE part_name IN (?,?)",
        (MARK['manager'], MARK['viewer']))[0][0]

    # ══ ★★①之二:★「確認通過」那顆鈕 —— ★★要有【待審的東西】才量得到 ═══════
    #   ★★第一次跑實得:四個角色都是 **0** 顆 —— ★不是「manager 也沒有審核鈕」,
    #     ★是【★那時候一筆待審都沒有】⇒ ★★那一格什麼都沒量到(★恆綠的第三種形狀:
    #     ★探針放在一個【不可能有東西】的世界裡)。
    #   ⇒ ★editor 真按送審做出一筆 pending,★再讓四個角色★同一時點各看一次。
    ce2 = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe2 = ce2.new_page()
    E.login(pe2, 'editor')
    pe2.goto('%s/ie-edit?model_id=%s&eolr=120&segment=%s' % (E.BASE, MID, SEG),
             wait_until='networkidle')
    pe2.wait_for_selector('table.zt[data-zone]', timeout=15000)
    st_sub = None
    try:
        with pe2.expect_response(lambda r: '/review/submit' in r.url, timeout=20000) as ri:
            pe2.locator('#btn-submit-review').first.click()
            try:
                pe2.wait_for_selector('#atlas-dlg-ok', timeout=4000)
                pe2.locator('#atlas-dlg-ok').first.click()
            except Exception:
                pass
        st_sub = ri.value.status
    except Exception as ex:
        st_sub = 'ERR:' + str(ex)[:120]
    pe2.wait_for_timeout(1500)
    ce2.close()
    n_pending = E.qdb("SELECT COUNT(*) FROM ie_review WHERE status='pending'")[0][0]
    for role in ROLES:
        c = br.new_context(viewport={'width': 1900, 'height': 1000})
        p = c.new_page()
        E.login(p, role)
        p.goto('%s/ie/reviews' % E.BASE, wait_until='networkidle')
        p.wait_for_timeout(1500)
        tbl[role]['待審卡'] = p.evaluate(
            "() => document.querySelectorAll('#panel-queue .qcard').length")
        tbl[role]['確認通過鈕(有待審)'] = p.evaluate(
            """() => Array.from(document.querySelectorAll('button'))
                 .filter(b => b.offsetParent !== null
                           && (b.innerText || '').indexOf('確認通過') >= 0).length""")
        c.close()

    # ══ ★★對照表★當場比出來的第一個【真缺陷】⇒ ★★立刻把它量完(★不留半條) ═════
    #   ★實得:`#btn-submit-review` ★viewer = **True** —— ★唯讀帳號【看得到送審鈕】。
    #   ★K10 逐字「viewer ★只能看」;★F-013②/C-323「★❌ 的定義是【看不到】,
    #     ★不是『點了被擋』」⇒ ★★這一顆看得到就已經不對了,★與後端擋不擋無關。
    #   ★★而【後端擋不擋】仍然要量:★兩種壞法要分得出來 ——
    #     ①只是畫面畫出來、後端擋得住(★難看但資料安全)
    #     ②★後端也放行(★唯讀帳號真的送得出審)⇒ ★那是另一個等級的問題。
    nrev0 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]
    st_v_sub, _bv = E.api_as('viewer', 'POST',
                             '/api/model/%d/review/submit' % MID, {})
    nrev1 = E.qdb('SELECT COUNT(*) FROM ie_review')[0][0]

    # ★★對照表上的【不對稱】—— ★這才是 K12 的產出
    asym = []
    for k in ('#btn-new-shoe', '#btn-export', '#btn-save', '#btn-save-as',
              '#stage-sel', '#btn-del-stage', '#btn-submit-review',
              '#btn-approve-stage', '審核頁#main', '確認通過鈕(有待審)'):
        vals = {r: tbl[r][k] for r in ROLES}
        if len(set(map(str, vals.values()))) > 1:
            asym.append((k, vals))

    appr_ok = (n_pending >= 1
               and tbl['manager']['確認通過鈕(有待審)'] >= 1
               and tbl['admin']['確認通過鈕(有待審)'] >= 1
               and tbl['editor']['確認通過鈕(有待審)'] == 0
               and tbl['viewer']['確認通過鈕(有待審)'] == 0)
    ok = bool(gate_ok and appr_ok and n_blocked_rows == 0 and N_BASE > 0
              and N_AFTER == N_BASE + 2
              and marks_left == sorted([MARK['admin'], MARK['editor']])
              and len(asym) >= 1)

    def cell(r, k):
        return tbl[r][k]

    rec.add('共通', 'K12', '過' if ok else '不過',
            '★工單逐字「★每個角色三件:①看得到什麼 ②按得動什麼 ③★該擋的有沒有擋'
            '(節點數 0 + API 403/405/409 + ★回頭查 DB 沒改)」;'
            '★★K12 與 K8~K11 ★量的不是同一件事:K8~K11 是【一個角色走完自己那條動線】、'
            '★★K12 是【★同一組探針、★同一輪、★四個角色一起量】⇒ 產出【對照表】——'
            '★四個角色分別在四輪量的話,每一輪的資料狀態都不同(有沒有送審中／鎖定／幾列)'
            '⇒ ★★欄與欄【不可比】,而「A 看得到 5 顆鈕、B 看得到 2 顆」★只有可比時才有意義;'
            '★★D4 前置:先讓表上真的有 %d 列(★三頁都空的話四欄會一樣,★而那不是權限相同,'
            '是【沒東西可看】);'
            '★★①畫面層(★純讀不改):editor %s / manager %s / viewer %s / admin %s;'
            '★★②③閘 + 資料層(★同一支寫入端點 `PUT ie_row`,★每個角色帶自己的記號 ⇒ '
            '★回頭查【哪幾個記號真的落地】):%s;'
            '★判準逐格寫死:editor 200+落地(★這是對照組)／manager 403+不落地(J-11)／'
            'viewer 403+不落地(F-015②)／admin 200+落地(`_require_ie_editor` L158 含 admin);'
            '★★資料層:被擋的兩個角色的記號★一列都沒有(%d 列)、'
            '`model_ie_process` %d → %d(★剛好 +2 = 只有該過的那兩個過了);'
            '★★「確認通過鈕」★第一次跑四個角色都是 0 顆 —— ★不是「manager 也沒有審核鈕」,'
            '★是【那時候一筆待審都沒有】⇒ ★那一格什麼都沒量到(★恆綠的第三種形狀);'
            '★修法:editor 真按送審(%s)做出 %d 筆 pending → 四個角色同一時點各看一次 ⇒ '
            'editor %d／manager %d／viewer %d／admin %d 顆;'
            '★★★對照表當場比出來的【第一個真缺陷】:`#btn-submit-review` 這一列'
            '(★★本輪實得,★★不是寫死的字串 —— ★C-657 抓到這三個字原本是寫死的:'
            '★C-656 那輪它剛好與實得相同 ⇒ 看不出來,★而修好之後它還在印 True '
            '⇒ ★報表會說「缺陷還在」而缺陷已經沒了):%s ⇒ '
            '%s(K10 逐字「viewer 只能看」;'
            'F-013②/C-323「❌ = 看不到,不是點了被擋」⇒ 看得到就已經不對);'
            '★後端那一半也量完:viewer 直呼 `POST /review/submit` ⇒ HTTP %s、'
            '`ie_review` %d → %d ⇒ %s;'
            '★★表上的【不對稱】共 %d 處(★這才是 K12 的產出):%s'
            % (N_BASE,
               {k: cell('editor', k) for k in ('可改節點', '#btn-save', '#stage-sel')},
               {k: cell('manager', k) for k in ('可改節點', '#btn-save', '#stage-sel')},
               {k: cell('viewer', k) for k in ('可改節點', '#btn-save', '#stage-sel')},
               {k: cell('admin', k) for k in ('可改節點', '#btn-save', '#stage-sel')},
               {r: gate[r] for r in ROLES},
               n_blocked_rows, N_BASE, N_AFTER,
               st_sub, n_pending,
               tbl['editor']['確認通過鈕(有待審)'], tbl['manager']['確認通過鈕(有待審)'],
               tbl['viewer']['確認通過鈕(有待審)'], tbl['admin']['確認通過鈕(有待審)'],
               '／'.join('%s %s' % (r, tbl[r]['#btn-submit-review']) for r in ROLES),
               ('★★【唯讀帳號看得到「送審」鈕】—— ★缺陷仍在'
                if tbl['viewer']['#btn-submit-review'] else
                '★★viewer = False ⇒ ★C-657 已修好(★C-656 那輪是 True);'
                '★對照組 editor／admin 仍為 %s／%s ⇒ 功能沒被弄壞'
                % (tbl['editor']['#btn-submit-review'],
                   tbl['admin']['#btn-submit-review'])),
               st_v_sub, nrev0, nrev1,
               ('資料層沒被寫進去' if nrev1 == nrev0 else '★★資料層真的寫進去了'),
               len(asym), [a[0] for a in asym]))

    out = ['```']
    out.append('★★K12 = ★共通那一條:★同一組探針、★同一輪、★四個角色一起量 ⇒ ★對照表')
    out.append('')
    out.append('★★K12 與 K8~K11 量的不是同一件事(★不是重跑):')
    out.append('   K8~K11 = 【一個角色走完他自己那條動線】,★每個角色各自一輪、各自的時點')
    out.append('   ★K12  = 【★同一組探針、★同一輪、★四個角色一起量】')
    out.append('   ★★為什麼非得同一輪:★分四輪量的話每一輪資料狀態都不同'
               '(有沒有送審中／鎖定／表上幾列)⇒ ★欄與欄【不可比】,')
    out.append('     ★而「A 看得到 5 顆、B 看得到 2 顆」★只有可比的時候才有意義')
    out.append('   ⇒ ★★表裡的【不對稱】才是 K12 的產出')
    out.append('')
    out.append('★★D4 前置:先讓表上真的有 %d 列 —— ★三頁都空的話四欄會一樣,'
               '★而那不是「權限相同」,是【沒東西可看】' % N_BASE)
    out.append('')
    out.append('★★① 看得到什麼(★純讀,★不改任何東西)')
    hdr = '   %-16s %-10s %-10s %-10s %-10s' % ('探針', 'editor', 'manager',
                                                'viewer', 'admin')
    out.append(hdr)
    out.append('   ' + '-' * 60)
    for k in ('n_model', '#btn-new-shoe', '#btn-export', '可改節點', '#btn-save',
              '#btn-save-as', '#stage-sel', '#btn-del-stage', '#btn-submit-review',
              '#btn-approve-stage', '匯入鈕', '審核頁#main', '確認通過鈕',
              '待審卡', '確認通過鈕(有待審)'):
        out.append('   %-16s %-10s %-10s %-10s %-10s'
                   % (k, tbl['editor'][k], tbl['manager'][k],
                      tbl['viewer'][k], tbl['admin'][k]))
    out.append('   右鍵選單項:')
    for r in ROLES:
        out.append('      %-8s %s' % (r, tbl[r]['ctx']))
    out.append('')
    out.append('   ★★「確認通過鈕」那一列有兩格 —— ★★第一次跑實得四個角色都是 0 顆,')
    out.append('     ★而那★不是「manager 也沒有審核鈕」,★是【★那時候一筆待審都沒有】')
    out.append('     ⇒ ★★那一格什麼都沒量到(★恆綠的第三種形狀:'
               '★把探針放在一個【不可能有東西】的世界裡)')
    out.append('     ⇒ ★editor 真按送審(HTTP %s)做出 %d 筆 pending 之後,'
               '★四個角色★同一時點各看一次 = 下面那兩列' % (st_sub, n_pending))
    out.append('')
    out.append('★★②③ 按得動什麼 / 該擋的有沒有擋(★同一支寫入端點 × 四個角色)')
    out.append('   ★探針 = `PUT /api/model/<mid>/ie_row`(★改 IE 工序數字)——')
    out.append('     ★★J-11(manager 不能改)與 F-032(editor 只能改分派給自己的)'
               '★兩條規則都落在這一支上,★而四個角色在這一支上的答案★各不相同')
    out.append('   ★★每個角色帶【自己的記號】⇒ ★回頭查 DB【哪幾個記號真的落地】'
               '(★只驗回應碼不算:回 403 但寫進去了是最危險的形狀)')
    out.append('   %-10s %-8s %-8s %s' % ('角色', 'HTTP', '落地列數', '判準'))
    out.append('   ' + '-' * 60)
    for r in ROLES:
        out.append('   %-10s %-8s %-8s 要 %s / %s'
                   % (r, gate[r]['http'], gate[r]['landed'],
                      want[r][0], want[r][1]))
    out.append('   ★editor 那一格是【★對照組】:★沒有它的話「全部都被擋」也會過,'
               '★而那代表功能壞了、不是權限對了')
    out.append('   ★★資料層:被擋的兩個角色(manager／viewer)的記號 ★一列都沒有(%d 列);'
               % n_blocked_rows)
    out.append('     `model_ie_process` %d → %d ⇒ ★剛好 +2;★★收尾時庫裡的記號 %s'
               ' = ★只有該過的那兩個(★每個角色寫【自己的 seq】%s —— '
               '★第一次跑四個都打 seq=1,★而 `PUT ie_row` 是【就地更新那一列】'
               '⇒ 後一個把前一個蓋掉、列數 1 → 1,★那時候這條判準量到的是錯的)'
               % (N_BASE, N_AFTER, marks_left, SEQ))
    out.append('')
    out.append('★★表上的【不對稱】共 %d 處(★這就是 K12 的產出)' % len(asym))
    for k, vals in asym:
        out.append('   %-20s %s' % (k, vals))
    out.append('')
    out.append('★★★對照表當場比出來的【第一個真缺陷】(★K12 的產出就是這種東西)')
    # ★★D6(★C-657 這一輪抓到的,★量測工具自己的錯):★這三行原本是【寫死的字串】
    #   「editor True／manager False／★viewer True／admin True」—— ★不管量到什麼都照印。
    #   ★C-656 那一輪它剛好與實得相同 ⇒ ★沒人看得出來它是寫死的;
    #   ★★C-657 修好之後 viewer 已經是 False,★而它★還在印 True
    #     ⇒ ★★報表會說「缺陷還在」,而缺陷已經沒了 —— ★報表看起來是被測物有問題,
    #       ★實際上是量測方法有問題(★09 鐵則第 7 的同一族)。
    #   ⇒ ★改成【印 `tbl` 裡真的量到的值】。
    _sr = {r: tbl[r]['#btn-submit-review'] for r in ROLES}
    out.append('   ★`#btn-submit-review` 這一列(★本輪實得):'
               + '／'.join('%s %s' % (r, _sr[r]) for r in ROLES))
    _sr_bad = bool(_sr['viewer'])
    out.append('   ⇒ %s'
               % ('★★【唯讀帳號 viewer ★看得到「送審」鈕】—— ★缺陷仍在。'
                  if _sr_bad else
                  '★★viewer = **False** ⇒ ★★C-657 已修好(★C-656 那一輪是 True);'
                  '★對照組 editor／admin 仍為 %s／%s ⇒ ★功能沒被弄壞。'
                  % (_sr['editor'], _sr['admin']))
               + '★K10 逐字「viewer ★只能看」;')
    out.append('     ★F-013②／C-323:「★❌ 的定義是【看不到】,★不是『點了被擋』」'
               '⇒ ★★看得到就已經不對,★與後端擋不擋無關')
    out.append('   ★★後端那一半也量完(★兩種壞法要分得出來):'
               'viewer 直呼 `POST /review/submit` ⇒ HTTP **%s**、'
               '`ie_review` %d → %d ⇒ ★資料層 %s'
               % (st_v_sub, nrev0, nrev1,
                  '沒被寫進去' if nrev1 == nrev0 else '★★真的寫進去了'))
    out.append('   ⇒ ★形狀 = 【%s】'
               % ('畫面畫出來了、★後端擋得住 —— 難看但資料安全'
                  if (str(st_v_sub) in ('401', '403', '405') and nrev1 == nrev0)
                  else '★★後端也放行 —— 唯讀帳號真的送得出審'))
    out.append('   ★★本段★不修(★K12 這一段的交付是【對照表】)⇒ '
               '★下一段就修這一項(K10 補修:把那一顆對 read_only 藏起來)')
    out.append('')
    out.append('★★不在本段重跑、★只標出處的那幾支(★它們會【改變世界的狀態】⇒ '
               '★放進同一輪的話欄與欄就不可比了):')
    out.append('   `DELETE /lock`(鎖定／解鎖)      ⇒ C-648 E-0a(editor 403／manager 200)'
               '、C-655(admin 200)')
    out.append('   `approve`／`reject`／`unapprove` ⇒ C-654 E-18(editor 全 403、manager 全 200)'
               '、C-655(admin 200)')
    out.append('   `DELETE /ie_stages/<sid>`(刪版)  ⇒ C-653(editor:未通過 200／已通過 409／'
               '通過後反審核 409;manager 403)、C-655(admin 已通過那一版 409)')
    out.append('```')
    R.write_result('★共通 · K12(四個角色三件 —— 同一輪同一組探針的對照表)', out)
    return 0 if ok else 1
