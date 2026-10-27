# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 4 批第 60 條 SPEC §27-6:紅向線沒量過 ⇒ 照驗收方式欄逐字自寫量表。
驗收欄五個子項(C-1220 補):
  ① 27-6 引的 26-6 那一句【`loadAll()` 自己失敗時,剛喊的那一句會被【載入失敗:…】整句沖掉】去 26-6 現查逐字在 1 之 1
     (去掉空白後比;只比 26-6【驗收】之前的本文 —— 驗收段若引了同一句,連它一起算會恆綠)
  ② 兩個口徑各一格:node 那一趟的落檔(C833,替身 api)+ 真瀏覽器那一趟的落檔(C834)⇒ 2 之 2
  ③ 對照組那一組 6 格(三語 × 兩角色,C834 cells FAIL_*)逐格:after 的 #msg 與 said 不同、是該語的【載入失敗】那一句;
     zh 那一格逐字 = 27-6 寫的 '載入失敗：C834 對照組:擋掉',且 27-6 本文逐字有那一句;母體只數 FAIL_*(不得與 27-3 的 12 格相加)
  ④ 兩條路各一格:成功那一條(C834 ok 格 after = said 且看得見,27-3 在)+ 失敗那一條(③ 那一組)⇒ 2 之 2
  ⑤ 該輪 numstat 對產品那幾份 0 命中(C834 anchors open / close 的 prod_numstat 都是空、prod_sha 前後相同)
自檢紅向(記憶體複本,不動任何檔):R1(① 基線本身不合 ⇒ 反向對照)26-6 複本放進那一句 ⇒ ① 翻成過;R2 FAIL_s7mgr_vi after 改回 said ⇒ ③④ 翻;R3 close.prod_numstat 寫一行 ⇒ ⑤ 翻。
落檔:D:\\smartpn-station\\沙盒\\p225\\b04\\p225_b04_probe.json(判 → '60')。
用法:python tools/pending_225_b04_probe.py
"""
import copy
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acc_032_recheck_b10 as B10       # noqa: E402

HIST = os.path.join(r'D:\smartpn-datacenter\DC', '9_歸檔', '歷史實得_C編號')
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b04')
OUT = os.path.join(MYBOX, 'p225_b04_probe.json')
P, F, X = '過', '不合', '跑不了'
Q266 = '`loadAll()` 自己失敗時,剛喊的那一句會被【載入失敗:…】整句沖掉'
ZH = '載入失敗：C834 對照組:擋掉'
PREFIX = {'zh': '載入失敗', 'en': 'Load failed', 'vi': 'Tải thất bại'}


def nw(s):
    return re.sub(r'\s+', '', s or '')


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:700]


def ctx():
    return {'s276': B10.flat(B10.sec('27-6')), 's266': B10.flat(B10.sec('26-6')), 's273': B10.flat(B10.sec('27-3')),
            'c833': json.load(io.open(os.path.join(HIST, 'C833_實得_20260823.json'), encoding='utf-8')),
            'c834': json.load(io.open(os.path.join(HIST, 'C834_實得_20260823.json'), encoding='utf-8'))}


def judge(c):
    s = []
    body276 = c['s276'].split('【驗收】')[0]
    has_q = nw(Q266) in nw(body276)
    b266 = c['s266'].split('【驗收】')[0]
    n = nw(b266).count(nw(Q266))
    near = [ln.strip() for ln in b266.split('\n') if '沖掉' in ln or '自己失敗' in ln]
    s.append(('① 27-6 引的 26-6 那一句,去 26-6 現查逐字在 1 之 1', P if (has_q and n == 1) else F,
              J('27-6 本文有那一句', has_q, '26-6 本文(驗收之前)去空白後逐字出現', n, '26-6 那附近的原句', near)))
    e833, e834 = c['c833'], c['c834']
    node_cells = sorted(k for k in ((e833.get('dom') or {}).get('cells') or {}) if k.startswith('loadfail_'))
    fails = {k: v for k, v in (e834.get('cells') or {}).items() if k.startswith('FAIL_')}
    how834 = e834.get('how') or ''
    two = bool(node_cells) and bool(fails) and '真瀏覽器' in how834
    s.append(('② 兩個口徑各一格:node 那一趟落檔(C833)+ 本輪真瀏覽器那一趟落檔(C834)⇒ 2 之 2', P if two else F,
              J('C833 node 失敗路徑格', node_cells, 'C834 how', how834, 'C834 對照組格數', len(fails))))
    bad, zh_cells = [], []
    for k, v in sorted(fails.items()):
        lang = v.get('lang')
        aft = (v.get('after') or {}).get('msg_text')
        ok = bool(aft) and aft != v.get('said') and aft.startswith(PREFIX.get(lang, '\0'))
        if lang == 'zh':
            zh_cells.append(aft)
            ok = ok and aft == ZH
        if not ok:
            bad.append((k, lang, aft, (v.get('said') or '')[:30]))
    zh_in_276 = ("'%s'" % ZH) in body276
    six = len(fails) == 6 and not bad and len(zh_cells) == 2 and zh_in_276
    s.append(('③ 對照組 6 格逐格被沖掉(母體 = FAIL_* 那一組,不與 27-3 的 12 格相加)+ zh 那一句逐字', P if six else F,
              J('對照組格數', len(fails), '沒被沖掉 / 對不上的格', bad, 'zh 兩格', zh_cells, '27-6 本文逐字有那一句', zh_in_276,
                'C834 control_wiped', e834.get('control_wiped'), 'C834 cells_ok(27-3 那一組,另算)', e834.get('cells_ok'))))
    oks = {k: v for k, v in (e834.get('cells') or {}).items() if k.endswith('_ok') and not k.startswith('FAIL_')}
    kept = [k for k, v in oks.items() if (v.get('after') or {}).get('msg_text') == v.get('said') and (v.get('after') or {}).get('msg_visible')]
    path_ok = bool(kept) and '留著' in nw(body276) and bool(c['s273'].strip())
    path_fail = six
    s.append(('④ 兩條路各一格:loadAll() 成功 ⇒ 留著(27-3)+ loadAll() 失敗 ⇒ 被沖掉(26-6)⇒ 2 之 2', P if (path_ok and path_fail) else F,
              J('成功路徑留著的格', '%d / %d' % (len(kept), len(oks)), '27-3 那一節字元', len(c['s273']), '失敗路徑(③)', path_fail)))
    an = e834.get('anchors') or {}
    o, cl = an.get('open') or {}, an.get('close') or {}
    zero = ('prod_numstat' in o and 'prod_numstat' in cl and o.get('prod_numstat') == '' and cl.get('prod_numstat') == ''
            and o.get('prod_sha') == cl.get('prod_sha') and bool(o.get('prod_sha')))
    s.append(('⑤ 該輪 numstat 對產品那幾份 0 命中(覆核不是修)', P if zero else F,
              J('open numstat', o.get('prod_numstat'), 'close numstat', cl.get('prod_numstat'), '產品 sha 前後相同', o.get('prod_sha') == cl.get('prod_sha'),
                '份數', len(o.get('prod_sha') or {}), 'prod_head', o.get('prod_head'))))
    return s


def flip(base, red, idx):
    return [i + 1 for i in idx if base[i][1] == P and red[i][1] != P]


def main():
    c0 = ctx()
    base = judge(c0)
    reds = []
    # R1:① 基線本身不合 ⇒ 改做反向對照(尺不是恆紅):26-6 複本本文末尾放進 27-6 引的那一句 ⇒ ① 必須翻成過
    c1 = dict(c0)
    a, b = c0['s266'].split('【驗收】', 1) if '【驗收】' in c0['s266'] else (c0['s266'], None)
    a2 = a + '\n' + Q266 + '\n'
    c1['s266'] = a2 + ('【驗收】' + b if b is not None else '')
    r1 = judge(c1)
    rev = base[0][1] == F and r1[0][1] == P
    for i in (1, 2, 3, 4):
        rev = rev and r1[i][1] == base[i][1]
    reds.append(('R1(反向對照)26-6 複本本文放進 27-6 引的那一句 ⇒ ① 不合翻過、其餘不動', None, r1, rev))
    c2 = dict(c0)
    c2['c834'] = copy.deepcopy(c0['c834'])
    v = c2['c834']['cells']['FAIL_s7mgr_vi']
    v['after']['msg_text'] = v['said']
    reds.append(('R2 FAIL_s7mgr_vi after 改回 said ⇒ ③④ 翻', [2, 3], judge(c2), True))
    c3 = dict(c0)
    c3['c834'] = copy.deepcopy(c0['c834'])
    c3['c834']['anchors']['close']['prod_numstat'] = '1\t0\tie_list.html'
    reds.append(('R3 close.prod_numstat 寫一行 ⇒ ⑤ 翻', [4], judge(c3), True))
    rr = []
    for name, idx, red, made in reds:
        if idx is None:
            rr.append({'案': name, '有效': made, '理由': '① 基線 %s → 複本 %s;②~⑤ 不動 %s' % (base[0][1], red[0][1], [red[i][1] == base[i][1] for i in (1, 2, 3, 4)])})
            continue
        fl = flip(base, red, idx)
        eff = made and len(fl) == len(idx)
        if not made:
            why = '破壞沒造上去'
        elif eff:
            why = '指定子項 %s 基線過 → 破壞後翻' % fl
        else:
            why = '指定子項 %s 基線 %s / 破壞後 %s(基線不過的子項翻紅無從區分)' % ([i + 1 for i in idx], [base[i][1] for i in idx], [red[i][1] for i in idx])
        rr.append({'案': name, '有效': eff, '理由': why})
    for k, v_, g in base:
        print('[%s] %s :: %s' % (v_, k, g[:300]))
    for r in rr:
        print(r)
    os.makedirs(MYBOX, exist_ok=True)
    out = {'判': {'60': {k: [v_, g] for k, v_, g in base}}, '自檢紅向': rr, '量表': os.path.basename(__file__)}
    io.open(OUT, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1))
    print('落檔', OUT)
    return 0


if __name__ == '__main__':
    sys.exit(main())
