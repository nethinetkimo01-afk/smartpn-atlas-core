# -*- coding: utf-8 -*-
"""規格解析共用:把 markdown 規格切成「條」(逐字、無損),抽驗收/紅向標記。文件產生工具,不是產品程式。"""
import re

FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
HEAD = re.compile(r'^(#{1,6})\s+(.*)$')
STRIP = re.compile(r'^[★\*\s§　]+')
ID_NUM = re.compile(r'^(\d+(?:-[0-9A-Za-z]+)*)(?=[\s·:：(（,，]|$)')
ID_PART = re.compile(r'^(第[0-9一二三四五六七八九十]+部)')
ID_PR = re.compile(r'^(PR-\d+)')
ID_FN = re.compile(r'^功能\s*(\d+)')
ID_P = re.compile(r'^(§?P-\d+(?:-\d+)*)')


def read_lines(path):
    with open(path, encoding='utf-8', newline='') as f:
        t = f.read()
    # 逐字:保留行內容;只在行尾去掉 \r(避免輸出混 CRLF)
    return [l.rstrip('\r') for l in t.split('\n')]


def fence_flags(lines):
    """每行是否在 fence 內(含 fence 行本身)。CommonMark:開 ≥3 個同字元,關要同字元且 ≥ 開的長度、後面無字。"""
    fl, op = [], None
    for l in lines:
        m = FENCE.match(l)
        if op is None:
            if m:
                op = (m.group(1)[0], len(m.group(1)))
                fl.append(True)
                continue
            fl.append(False)
        else:
            fl.append(True)
            if m and m.group(1)[0] == op[0] and len(m.group(1)) >= op[1] and l.strip() == m.group(1):
                op = None
    return fl


def headings(lines, fence=True):
    """[(idx0, level, title)] ;fence=True 時略過 fence 內的 #(10_SPEC 的 fence 有不成對處,切條時關掉,靠『標題必須帶條號』擋住程式碼註解)。"""
    fl = fence_flags(lines) if fence else [False] * len(lines)
    out = []
    for i, l in enumerate(lines):
        if fl[i]:
            continue
        m = HEAD.match(l)
        if m:
            out.append((i, len(m.group(1)), m.group(2)))
    return out


def clause_id(title):
    t = STRIP.sub('', title)
    for rx in (ID_PART, ID_PR, ID_P, ID_NUM):
        m = rx.match(t)
        if m:
            return m.group(1)
    m = ID_FN.match(t)
    if m:
        return '功能' + m.group(1)
    return None


def split_spec(lines, title_prefix='SPEC'):
    """10_SPEC 型:有「條號」的標題開新條,其餘標題併入前一條。回 units(list of dict),無損。"""
    hs = headings(lines, fence=False)
    starts = [0]
    for i, lv, ti in hs:
        if i == 0:
            continue
        if clause_id(ti):
            starts.append(i)
    starts = sorted(set(starts))
    units, seen = [], {}
    for k, s in enumerate(starts):
        e = starts[k + 1] if k + 1 < len(starts) else len(lines)
        title = ''
        cid = None
        if s == 0 and not (lines[0].startswith('#') and clause_id(HEAD.match(lines[0]).group(2))):
            cid = '前言'
            title = lines[0]
        else:
            m = HEAD.match(lines[s])
            title = m.group(2) if m else lines[s]
            cid = clause_id(title) or '前言'
        n = seen.get(cid, 0) + 1
        seen[cid] = n
        uid = cid if n == 1 else '%s(重複號#%d)' % (cid, n)
        units.append({'id': '%s §%s' % (title_prefix, uid), 'cid': cid, 'title': title.strip(), 'l0': s + 1, 'l1': e, 'lines': lines[s:e], 'nofence': True})
    return units


ROW = re.compile(r'^\|\s*(\d+[a-z]?)\s*\|')


def split_amend(lines, tag):
    """修正單型:# 標題殼、## / ### 節、節內數字列(| N |)各成一條;『驗收』節整節一條。無損。"""
    hs = headings(lines)
    FL = fence_flags(lines)
    starts = {0: ('title', None)}
    sec_of_line = {}
    cur_sec = None
    cur_is_acc = False
    infence = False
    secs = {}
    for i, lv, ti in hs:
        if i == 0:
            continue
        if lv <= 3:
            starts[i] = ('sec', ti)
    # 節範圍
    order = sorted(starts)
    bounds = []
    for k, s in enumerate(order):
        e = order[k + 1] if k + 1 < len(order) else len(lines)
        bounds.append((s, e))
    units = []
    for (s, e) in bounds:
        kind, ti = starts[s]
        is_acc = bool(ti and re.search(r'驗收', ti))
        title = lines[0] if s == 0 else ti
        sec_lines = lines[s:e]
        rows = []
        if not is_acc:
            for j in range(s, e):
                if not FL[j] and ROW.match(lines[j]):
                    rows.append(j)
        # 節本身(殼 + 列前文字)
        first_row = rows[0] if rows else e
        head_unit = {'sec': title, 'l0': s + 1, 'l1': first_row, 'lines': lines[s:first_row], 'kind': 'sec'}
        units.append(head_unit)
        for r_i, r in enumerate(rows):
            r_end = rows[r_i + 1] if r_i + 1 < len(rows) else e
            m = ROW.match(lines[r])
            units.append({'sec': title, 'l0': r + 1, 'l1': r_end, 'lines': lines[r:r_end], 'kind': 'row', 'rown': m.group(1)})
        if is_acc:
            head_unit['kind'] = 'acc'
    # 命名
    seen = {}
    out = []
    for u in units:
        sec = u['sec']
        seclab = None if sec == units[0]['sec'] else sec_label(sec)
        is_first = u is units[0]
        if u['kind'] == 'row':
            if seclab and seclab.startswith('條'):
                base = '%s %s 列%s' % (tag, seclab, u['rown'])
            elif seclab:
                base = '%s §%s 條%s' % (tag, seclab, u['rown'])
            else:
                base = '%s 條%s' % (tag, u['rown'])
            u['cid'] = u['rown']
        elif u['kind'] == 'acc':
            base = '%s §%s·驗收' % (tag, seclab or '')
            u['cid'] = '驗收'
        elif is_first:
            base = '%s 前言' % tag
            u['cid'] = '前言'
        else:
            base = ('%s %s' % (tag, seclab)) if (seclab or '').startswith('條') else ('%s §%s' % (tag, seclab))
            u['cid'] = seclab
        u['seclab'] = seclab
        n = seen.get(base, 0) + 1
        seen[base] = n
        u['id'] = base if n == 1 else '%s(重複號#%d,行%d)' % (base, n, u['l0'])
        u['title'] = sec.strip('# ').strip()
        out.append(u)
    return out


def sec_label(sec):
    t = re.sub(r'^[#\s★]+', '', sec)
    m = re.match(r'^(條\s*\d+[a-z]?)', t)
    if m:
        return m.group(1).replace(' ', '')
    m = re.match(r'^(頁簽\s*\d+)', t)
    if m:
        return m.group(1).replace(' ', '')
    m = re.match(r'^([一二三四五六七八九十]+)\s*[·、.]', t)
    if m:
        return m.group(1)
    m = re.match(r'^(第[一二三四五六七八九十]+節)', t)
    if m:
        return m.group(1)
    m = re.match(r'^(零)\s*[·、.]', t)
    if m:
        return m.group(1)
    return re.sub(r'[\s★]+', '', t)[:10]


def is_shell(u):
    """標題殼:只有標題 / 空行 / 表頭 / 分隔線 / 單純引言,沒有實質條文。"""
    body = [l for l in u['lines'] if l.strip()]
    sub = []
    for l in body:
        if HEAD.match(l):
            continue
        if re.match(r'^\|[\s\-:|]+\|?$', l):
            continue
        if re.match(r'^\|\s*(#|編號|項目|規則|欄位|角色|條)\s*\|', l):
            continue
        sub.append(l)
    return len(sub) == 0


LABEL_ACC = re.compile(r'^[^，。;；=⇒]{0,10}?(?:驗收方式|驗收|驗法|怎麼驗|驗證方式|機械判準)(?=[:：(（【】」』]|$|\s*[=＝]|\s+`)')
LABEL_RED = re.compile(r'^[^，。;；=⇒]{0,10}?紅向(?=[:：(（【】」』]|$|\s*[=＝])')
PREF = re.compile(r'^[\s>|\-\*+•·]*[★\*【\[\(（]*\s*(?:[①-⑳㈠-㈩]|[0-9一二三四五六七八九十]+[\.、)）·])?\s*[★\*【\[\(（]*\s*')


def head_is_label(ti, kw):
    """v2:子標題要【以】驗收/紅向開頭(去掉編號與星號後),或是「驗收步驟/驗收方式/驗收清單/驗收標準/怎麼驗」「紅向追加/紅向清單」,才算該段的標示。"""
    t = re.sub(r'^[#★\*\s§　`【\[「]+', '', ti).replace('**', '')
    t = re.sub(r'^(?:[0-9A-Za-z]+(?:-[0-9A-Za-z]+)*|[零一二三四五六七八九十]+(?:之[零一二三四五六七八九十]+)?|第[零一二三四五六七八九十]+節)\s*[·、.．:：]?\s*', '', t, count=1)
    t = re.sub(r'^[★\*\s【\[「]+', '', t)
    if kw.startswith('驗'):
        return bool(re.match(r'^(驗收|驗法|怎麼驗|機械判準)', t) or re.search(r'驗收(步驟|方式|清單|標準)|怎麼驗', t))
    return bool(re.match(r'^紅向', t) or re.search(r'紅向(追加|清單)', t))


def find_label_blocks(u, label_rx, maxlines=40):
    """回 [(abs_line_no, [lines], 被截斷?)]:行首(去掉項目符號/星號後)為 label 的段,連續到空行或標題;
    另:標題本身含 label 字樣的子節(整節到同級以上標題前)。"""
    L = u['lines']
    nf = u.get('nofence', False)
    FL = [False] * len(L) if nf else fence_flags(L)
    blocks, used = [], set()
    hs = headings(L, fence=not nf)
    kw = '驗收|驗法|怎麼驗|機械判準' if label_rx is LABEL_ACC else '紅向'
    for i, lv, ti in hs:
        if i == 0:
            continue
        if head_is_label(ti, kw):
            j = i + 1
            while j < len(L):
                m = HEAD.match(L[j])
                if m and len(m.group(1)) <= lv and not FL[j]:
                    break
                j += 1
            seg = L[i:j]
            blocks.append((u['l0'] + i, seg[:maxlines], len(seg) > maxlines))
            used.update(range(i, j))
    if u.get('rown') and L:
        cells = [c.strip() for c in L[0].strip().strip('|').split('|')]
        if len(cells) > 1 and re.match(r'^[★\*\s]*(?:驗收|驗法)' if kw.startswith('驗') else r'^[★\*\s]*紅向', cells[1]) and not blocks:
            blocks.append((u['l0'], L[:maxlines], len(L) > maxlines))
            used.update(range(len(L)))
    if L and HEAD.match(L[0]) and head_is_label(HEAD.match(L[0]).group(2), kw) and not blocks:
        blocks.append((u['l0'], L[:maxlines], len(L) > maxlines))
        used.update(range(len(L)))
    i = 0
    while i < len(L):
        l = L[i]
        if i in used or FL[i] or HEAD.match(l) or l.lstrip().startswith('|'):
            i += 1
            continue
        s = PREF.sub('', l)
        s2 = s.replace('★', '').replace('*', '')
        if label_rx.match(s2.lstrip()):
            j = i + 1
            while j < len(L) and L[j].strip() != '' and not (HEAD.match(L[j]) and not FL[j]):
                j += 1
            seg = L[i:j]
            blocks.append((u['l0'] + i, seg[:maxlines], len(seg) > maxlines))
            used.update(range(i, j))
            i = j
            continue
        i += 1
    blocks.sort(key=lambda b: b[0])
    return blocks
