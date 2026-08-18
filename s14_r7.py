# -*- coding: utf-8 -*-
r"""★S14 · ★裁定 7「★『我的』★標示清楚就好」(Jim 2026-08-18)。

★★開工實查(★工單二節①:這個東西現在存不存在、在哪個檔第幾行):
  `ie_list.html` L160  `const showMine = !CAN_MANAGE();`
  `ie_list.html` L163  表頭 `<th data-col="mine">` = `T('list.col.mine')`
  `ie_list.html` L199~201  每一列 `<td class="mineflag">`:
        ★我的   → `<span class="tag-mine">`  = `T('list.tag.mine')`
        ★非我   → `<span class="tag-not">`   = `T('list.tag.not')`
  `ie_list.html` L224  ★未分派那一段 → `<span class="tag-not">` = `T('list.tag.unassigned')`
  `ie_list.html` L242  `#hint-mine` = `list.mine.some` / `list.mine.none`
  `atlas_i18n.js` L545/550/551 三語字典
  ⇒ ★★東西是在的 ⇒ ★★本段是【★只量不改】(★實作碼 0 行)。

★★「清楚」怎麼變成機械判準(★這一段最該被下一棒檢查):
  ★裁定 7 逐字只有幾個字:「★『我的』標示清楚就好」——★它★沒有★規定用什麼字、什麼顏色。
  ★★∴ 我★不得自己定「應該長什麼樣」(那是【加 Jim 沒說的東西】)。
  ★★我能機械化的只有【★「清楚」的必要條件】,★而且要能被推翻:
     ①【★有這一欄】      editor 端表頭 `th[data-col="mine"]` ★存在且有字(★不是空白欄)
     ②【★標示非空】      我的那一列與非我那一列 ★兩邊的標示字★都不是空字串
     ③【★★分得出來】    ★兩邊的字★★不相同 —— ★★這一條才是「清楚」的核心:
                        ★兩種狀態印出同一個字(或都空白)⇒ ★使用者根本分不出來 ⇒ 不清楚
     ④【★不是恆綠】(D4) ★兩種列★都必須 > 0 —— ★只有一種列時 ③ 恆真,★什麼都沒驗到
     ⑤【★三語都在】      zh / en / vi ★各切一次,★三種語言的標示字★各自成立 ②③
        (★★系統是三語的;★只驗中文的話,★越南員工看到的可能是空白 ⇒「清楚」不成立)
★★【★量、★但★不列入判準】:manager 端這一欄★不出現(`showMine = !CAN_MANAGE()`)——
  ★裁定 7 ★沒說 manager 該不該看到 ⇒ ★據實記,★不判它對錯。
"""
import s14_run as R          # noqa: F401
import sim7_env as E
from s14_roles import _shot_el

LANGS = ('zh', 'en', 'vi')

READ_MINE = r"""() => {
  const th = document.querySelector('th[data-col="mine"]');
  const cells = Array.from(document.querySelectorAll('tr.mrow')).map(tr => {
    const td = tr.querySelector('td.mineflag');
    const sp = td ? td.querySelector('span') : null;
    return {key: tr.getAttribute('data-key') || '',
            mine: tr.getAttribute('data-mine'),
            cls: sp ? sp.className : null,
            txt: sp ? (sp.innerText || '').trim() : null};
  }).filter(x => x.key);
  const hint = document.querySelector('#hint-mine');
  return {th_exists: !!th,
          th_visible: !!(th && th.offsetParent !== null),
          th_txt: th ? (th.innerText || '').trim() : null,
          rows: cells,
          hint: hint ? (hint.innerText || '').trim() : null};
}"""

# ★等【字真的換了】的可觀察訊號(★D5:★不用固定 sleep —— 固定 sleep 在快的機器上會提早拍)
WAIT_LANG = ("l => (window.AtlasI18n && AtlasI18n.lang() === l)"
             " || document.documentElement.getAttribute('lang') === l")


def _read(pg, lang):
    pg.locator('#lang-%s' % lang).click()
    pg.wait_for_function(WAIT_LANG, arg=lang, timeout=8000)
    pg.wait_for_selector('tr.mrow td.mineflag span', timeout=8000)
    return pg.evaluate(READ_MINE)


def act32(br, rec):
    r"""★裁定 7:「我的」標示清楚就好。★只量不改。"""
    import sim7_act1 as A1
    A1.REC = rec
    A1.run_act1(br)          # ★真畫面:manager 建 GD-M1(分派給 editor)+ GD-M3(★未分派)

    ce = br.new_context(viewport={'width': 1900, 'height': 1000})
    pe = ce.new_page()
    E.login(pe, 'editor')
    pe.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pe.wait_for_selector('tr.mrow td.mineflag span', timeout=15000)

    got = {}
    for lg in LANGS:
        got[lg] = _read(pe, lg)
        _shot_el(pe, '#grid', 'S14_R7_%s_我的欄' % lg)

    # ★★D4 基準:★兩種列都要 > 0(★只有一種列的話「分得出來」是恆綠)
    base = got['zh']
    mine_rows = [r for r in base['rows'] if r['mine'] == '1']
    not_rows = [r for r in base['rows'] if r['mine'] != '1']
    n_mine, n_not = len(mine_rows), len(not_rows)

    per_lang = {}
    for lg in LANGS:
        g = got[lg]
        m = sorted({r['txt'] for r in g['rows'] if r['mine'] == '1'})
        n = sorted({r['txt'] for r in g['rows'] if r['mine'] != '1'})
        per_lang[lg] = {
            'th': g['th_txt'], 'th_vis': g['th_visible'],
            'mine_txt': m, 'not_txt': n, 'hint': g['hint'],
            'ok': bool(g['th_exists'] and g['th_visible'] and (g['th_txt'] or '').strip()
                       and m and n
                       and all((x or '').strip() for x in m)      # ★② 標示非空
                       and all((x or '').strip() for x in n)
                       and not (set(m) & set(n))),                # ★③ ★兩邊的字不相同
        }

    # ★★量、★但不列入判準:manager 端這一欄不出現
    cm = br.new_context(viewport={'width': 1900, 'height': 1000})
    pm = cm.new_page()
    E.login(pm, 'manager')
    pm.goto(E.BASE + '/ie-list', wait_until='networkidle')
    pm.wait_for_selector('tr.mrow', timeout=15000)
    mgr = pm.evaluate("""() => {
        const th = document.querySelector('th[data-col="mine"]');
        return {th_exists: !!th,
                th_visible: !!(th && th.offsetParent !== null),
                n_flag: document.querySelectorAll('td.mineflag').length};}""")
    _shot_el(pm, '#grid', 'S14_R7_manager_同一張表沒有我的欄')
    cm.close()

    ok = bool(n_mine > 0 and n_not > 0 and all(per_lang[l]['ok'] for l in LANGS))

    rec.add('裁定7', 'R7-1 「我的」標示清楚就好', '過' if ok else '不過',
            '★★「清楚」的機械化只取【必要條件】(★裁定 7 逐字沒規定用什麼字/顏色'
            '⇒ ★不自己定「應該長什麼樣」);★①有這一欄 ②標示非空 ③★★兩種狀態的字不相同'
            '(★印同一個字或都空白 ⇒ 使用者分不出來 ⇒ 不清楚)④D4 兩種列都 > 0 ⑤三語都成立。'
            '★★D4 基準:★我的那種列 **%d** 列(> 0)、★非我/未分派那種列 **%d** 列(> 0)'
            ' ⇒ ★不是恆綠(★只有一種列時 ③ 恆真);逐列實得 %s;'
            '★★三語逐一切換(★真點 `#lang-*`,★等【字真的換了】的訊號,不用固定 sleep):'
            'zh 表頭「%s」/ 我的「%s」/ 非我「%s」/ 提示「%s」;'
            'en 表頭「%s」/ 我的「%s」/ 非我「%s」/ 提示「%s」;'
            'vi 表頭「%s」/ 我的「%s」/ 非我「%s」/ 提示「%s」'
            ' ⇒ ★三語★各自【兩邊的字不相同】= %s;'
            '★★量了【★不列入判準】(★裁定 7 沒說 manager 該不該看到 ⇒ 不判對錯):'
            'manager 端同一張表 `th[data-col="mine"]` 存在=%s / 看得見=%s、'
            '`td.mineflag` **%d** 個 —— ★實查 `ie_list.html` L160 `showMine = !CAN_MANAGE()`'
            % (n_mine, n_not,
               [(r['key'], r['mine'], r['cls'], r['txt']) for r in base['rows']],
               per_lang['zh']['th'], per_lang['zh']['mine_txt'], per_lang['zh']['not_txt'],
               per_lang['zh']['hint'],
               per_lang['en']['th'], per_lang['en']['mine_txt'], per_lang['en']['not_txt'],
               per_lang['en']['hint'],
               per_lang['vi']['th'], per_lang['vi']['mine_txt'], per_lang['vi']['not_txt'],
               per_lang['vi']['hint'],
               {l: per_lang[l]['ok'] for l in LANGS},
               mgr['th_exists'], mgr['th_visible'], mgr['n_flag']),
            '' if ok else '系統錯',
            'S14_R7_*.png')
    for lg in LANGS:
        print('★%s 表頭「%s」 我的%s 非我%s 提示「%s」 ⇒ %s'
              % (lg, per_lang[lg]['th'], per_lang[lg]['mine_txt'],
                 per_lang[lg]['not_txt'], per_lang[lg]['hint'], per_lang[lg]['ok']))
    print('★D4 基準:我的 %d 列 / 非我 %d 列' % (n_mine, n_not))
    print('★據實記(不列入判準)manager 端:%s' % mgr)
    ce.close()
    return 0 if ok else 1
