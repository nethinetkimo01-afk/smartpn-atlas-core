# -*- coding: utf-8 -*-
"""佇列「查 · 狀態待查」第 13 批(第 181~195 條 / 共 225)量表 —— pure 段(不開站)。

15 條 = 修正單 20261012_ART重複刪除範圍與無ART則整個Model不匯 §條2~4 §條6 / 20261012_Model欄匯空值_規格缺1結案 §條1 §條3~5 /
        20261012_唯一值重複的匯入處置與防呆_規格缺7結案_v2 §條1 §條2 §條5~7 / 20261012_指派前置條件_無Model或ART不可指派 §條1 §條2。
pure 段量:真的撈回檔(raw)重算 9538 / 242 / 100 / 359 / 307;5140 線上複本(mode=ro)的 Model 欄、ART、Model 工序本體;
         對平表 / 匯入報告 / 匯入結果 json 的排除列、依據、時間;匯入程式原始碼有沒有挑選規則。
畫面與 API(192 / 194 / 195 / 187 / 188 ② ⑤ / 186 ⑤)= 既有驗收腳本原樣跑(經 heavy.py 類 4),落檔在沙盒夾的 log,本檔只讀 log。
落檔 `b13_pure.json` 在 D:\\smartpn-station\\沙盒\\p225\\b13\\;只記數字、布林、檔名、鞋型名(鞋型名早已在規格條文裡逐字出現)。
用法:python tools/pending_225_b13_probe.py
"""
import collections
import glob
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MYBOX = os.path.join(r'D:\smartpn-station\沙盒', 'p225', 'b13')
os.makedirs(MYBOX, exist_ok=True)
DC = r'D:\smartpn-datacenter\DC'
OLD = os.path.join(DC, '5_產出', '舊系統資料_20261009')
RAW = os.path.join(OLD, 'raw')
LIVE = r'D:\smartpn-station\station.db'
SEGS = ('cutting', 'stitching', 'assembly', 'stf')
TAIL = re.compile(r'\s*Target\s*Output.*$', re.I | re.S)
RECON = os.path.join(OLD, '對平_Model欄匯空值_20261012.md')
REPORT = os.path.join(OLD, '匯入報告_Model欄匯空值_20261012.md')
RESULT = os.path.join(OLD, '匯入結果_清空重匯_Model空_1012.json')
IMPORTER = os.path.join(ROOT, 'tools', 'pull_old', 'import_old_ie.py')
V2_TIME = '2026-10-12 14:01'          # Jim 選甲(v2 依據③)
ART_SHEET = os.path.join(DC, '1_規格', 'M1_IE', '歷史修正單', '規格書修正單_20261012_ART重複刪除範圍與無ART則整個Model不匯.md')


def art_130():
    """條 4 列的「沒進本體的那套共 130 列(鞋型 列數 / …)」—— 執行時從修正單原文讀(鞋型名不寫進程式;leak gate 本次層)。
    鍵去空白比(原文有一個鞋型名與庫 display_name 差一個空白)。"""
    m = re.search(r'沒進本體的那套共 130 列[((]([^))]*)[))]', rd(ART_SHEET))   # 原文是半形括號
    out = {}
    for part in m.group(1).split(' / '):
        nm, n = part.strip().rsplit(' ', 1)
        out[re.sub(r'\s+', '', nm).upper()] = int(n)
    return out


def rd(p):
    return io.open(p, encoding='utf-8', errors='replace').read()


def fp5140():
    st = os.stat(LIVE)
    return {'sha16': hashlib.sha256(open(LIVE, 'rb').read()).hexdigest()[:16], 'size': st.st_size}


def mt(p):
    return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p)))


def L(*p):
    return json.load(io.open(os.path.join(RAW, *p), encoding='utf-8'))


def src_rows_list(h, e):
    out = []
    for sg in SEGS:
        p = os.path.join(RAW, 'header_%d' % h, 'cell_%s_e%d.json' % (sg, e))
        if not os.path.exists(p):
            continue
        for z in (json.load(io.open(p, encoding='utf-8')).get('zones') or []):
            if z.get('zone') == '_summary':
                continue
            for x in (z.get('rows') or []):
                out.append((sg, (x.get('process_name') or '').strip(), None if x.get('normal_time') in (None, '') else round(float(x['normal_time']), 6)))
    return out


def recon_table(txt):
    """對平表第一張表:回 [(項, 列數, 依據)]。"""
    rows, on = [], False
    for ln in txt.splitlines():
        if ln.startswith('| 項 |'):
            on = True
            continue
        if on:
            if not ln.startswith('|'):
                break
            c = [x.strip() for x in ln.strip('|').split('|')]
            if set(c[0]) <= set('-: '):
                continue
            m = re.search(r'\d+', c[1].replace(',', ''))
            rows.append((c[0], int(m.group()) if m else None, c[2] if len(c) > 2 else ''))
    return rows


def main():
    out = {'5140 開場': fp5140(), 'HEAD': os.popen('git -C "%s" rev-parse --short HEAD' % ROOT).read().strip()}
    cfg = json.load(io.open(os.path.join(OLD, '_遷移設定.json'), encoding='utf-8'))
    recs = L('ie_list.json')['records']
    H = {}
    for r in recs:
        det = L('header_%d' % r['id'], 'detail.json')['header']
        H[r['id']] = dict(name=TAIL.sub('', det.get('model_name') or r['model_name']).strip(), eolr=int(r['eolr']), arts=list(r['arts']))
    for h in H:
        H[h]['rows'] = src_rows_list(h, H[h]['eolr'])
    N = lambda hs: sum(len(H[h]['rows']) for h in hs)
    ex1609 = sorted(h for h, v in H.items() if v['name'].upper().startswith(cfg['exclude_name_prefix'].upper()))
    kept = {h: v for h, v in H.items() if h not in ex1609}
    am = collections.defaultdict(set)
    for h, v in kept.items():
        for x in v['arts']:
            am[x].add(v['name'])
    otm = {x for x, s in am.items() if len(s) > 1}
    allotm = sorted(h for h, v in kept.items() if not [x for x in v['arts'] if x not in otm])
    imp = {h: v for h, v in kept.items() if h not in allotm}
    byname = collections.defaultdict(list)
    for h in sorted(imp):
        byname[imp[h]['name']].append(h)
    chosen, ex6012, uq = {}, [], []
    for nm, hs in byname.items():
        cand = sorted(hs, key=lambda h: (0 if imp[h]['eolr'] == 120 else 1, h))
        chosen[nm] = cand[0]
        for o in cand[1:]:
            (uq if imp[o]['eolr'] == imp[cand[0]]['eolr'] else ex6012).append(o)
    R = {'來源 header': len(H), '總列數': N(H), '1609 排除 header': len(ex1609), '1609 排除列': N(ex1609),
         '一對多 ART 數': len(otm), '一對多 = 裁定名單': otm == set(cfg['expect_one_to_many']),
         'ART 全在一對多名單的 header': allotm, '其列數': N(allotm),
         '60/120 取版排除 header 數': len(ex6012), '60/120 取版排除列': N(ex6012),
         '同 EOLR 重複(唯一值後到)header 數': len(uq), '同 EOLR 重複後到列': N(uq),
         '本尊列數合計': sum(len(H[c]['rows']) for c in chosen.values()), '鞋型數(本尊數)': len(chosen)}
    R['9538 − 242 − 100 − 359 − 307'] = R['總列數'] - R['1609 排除列'] - R['其列數'] - R['60/120 取版排除列'] - R['同 EOLR 重複後到列']
    out['raw 重算'] = R

    cx = sqlite3.connect('file:%s?mode=ro' % LIVE.replace('\\', '/'), uri=True)
    q = lambda s, *a: cx.execute(s, a).fetchall()
    D = {'model 列數': q('SELECT COUNT(*) FROM model')[0][0],
         'model created_by=migration': q("SELECT COUNT(*) FROM model WHERE created_by='migration'")[0][0],
         'migration Model 欄空': q("SELECT COUNT(*) FROM model WHERE created_by='migration' AND TRIM(COALESCE(model_key,''))=''")[0][0],
         'Model 欄非空(全庫)': q("SELECT COUNT(*) FROM model WHERE TRIM(COALESCE(model_key,''))<>''")[0][0],
         'Model 欄 = 任一鞋名': q("SELECT COUNT(*) FROM model a WHERE TRIM(COALESCE(a.model_key,''))<>'' AND EXISTS (SELECT 1 FROM model b WHERE UPPER(TRIM(b.display_name))=UPPER(TRIM(a.model_key)))")[0][0],
         'model_ie_process 總列數': q('SELECT COUNT(*) FROM model_ie_process')[0][0],
         'ob_header 列數': q('SELECT COUNT(*) FROM ob_header')[0][0],
         '一對多 ART 在 ob_articles': sum(1 for x in otm if q('SELECT 1 FROM ob_articles WHERE art=?', x)),
         '有工序卻 0 個 ART 的 Model': [r[0] for r in q("SELECT m.display_name FROM model m WHERE EXISTS (SELECT 1 FROM model_ie_process p WHERE p.model_id=m.id) "
                                                  "AND NOT EXISTS (SELECT 1 FROM ob_articles a WHERE a.model_id=m.id AND TRIM(COALESCE(a.art,''))<>'')")],
         '唯一值 (Model, ART, EOLR) 重複組': q("SELECT COUNT(*) FROM (SELECT a.model_id, UPPER(TRIM(a.art)), h.eolr, COUNT(*) n FROM ob_articles a JOIN ob_header h ON h.id=a.header_id "
                                              "WHERE a.model_id IS NOT NULL GROUP BY 1,2,3 HAVING n>1)")[0][0],
         'M059 唯一值觸發器': [r[0] for r in q("SELECT name FROM sqlite_master WHERE type='trigger' AND sql LIKE '%UNIQUE_DUP%'")]}
    names_src = sorted(byname)
    D['來源鞋名在 display_name'] = [sum(1 for nm in names_src if q('SELECT 1 FROM model WHERE display_name=?', nm)), len(names_src)]
    # 181:ART 全在一對多名單的 header
    D['181'] = [{'header': h, '名': H[h]['name'], '來源列': len(H[h]['rows']), 'header 在庫': q('SELECT COUNT(*) FROM ob_header WHERE id=?', 100000 + h)[0][0],
                 '同名 Model 在庫': len(q('SELECT 1 FROM model WHERE display_name=?', H[h]['name'])),
                 '同名有別的可匯 header': H[h]['name'] in byname} for h in allotm]
    # 184 ①:混合 header(同時有一對多 ART 與別的 ART)照樣匯入
    D['184 混合 header'] = [{'header': h, '來源列': len(v['rows']), 'header 在庫': q('SELECT COUNT(*) FROM ob_header WHERE id=?', 100000 + h)[0][0]}
                          for h, v in sorted(kept.items()) if 0 < sum(1 for x in v['arts'] if x in otm) < len(v['arts'])]
    # 183 / 184 ⑤ / 189 / 190:6 個同 EOLR 重複鞋型
    A130 = art_130()
    D['條 4 原文列的鞋型數 / 列數合計'] = [len(A130), sum(A130.values())]
    G = []
    for nm, hs in sorted(byname.items()):
        same = [h for h in hs if imp[h]['eolr'] == imp[chosen[nm]]['eolr']]
        if len(same) < 2:
            continue
        mid = q('SELECT id FROM model WHERE display_name=?', nm)
        mid = mid[0][0] if len(mid) == 1 else None
        # 比對鍵 = (段, 工序名, 正常時間);分區名不比(匯入時分區名照 分區對應表 改名,例 主流 → 成型主流)
        dbrows = sorted((r[0], (r[1] or '').strip(), None if r[2] is None else round(float(r[2]), 6))
                        for r in q("SELECT segment, COALESCE(NULLIF(TRIM(process_name),''), part_name), normal_time FROM model_ie_process WHERE model_id=?", mid)) if mid else []
        hinfo = []
        for h in same:
            hinfo.append({'header': h, '列數': len(H[h]['rows']), '本尊(id 升冪)': h == chosen[nm],
                          '工序逐格(段/名/正常時間)= 庫 Model 本體': sorted(H[h]['rows']) == dbrows})
        listed = A130.get(re.sub(r'\s+', '', nm).upper())
        h130 = [x['header'] for x in hinfo if x['列數'] == listed and not (listed == 0 and x['本尊(id 升冪)'])]
        G.append({'鞋型': nm, 'headers': hinfo, '庫 Model 本體列': len(dbrows), '條 4 列的「沒進本體那套」列數': listed,
                  '對得上那個列數的 header': h130,
                  # 那一套 = 本尊(庫 Model 本體列數 = 該 header 來源列數)才算在庫;逐格另列(有兩個鞋型各 3 格正常時間庫空、來源有值)
                  '那一套在庫 Model 本體(列)': sum(x['列數'] for x in hinfo if x['header'] in h130 and x['本尊(id 升冪)'] and len(dbrows) == x['列數']),
                  '逐格不同的格(段/名/正常時間)': [len(set(H[x['header']]['rows']) ^ set(dbrows)) for x in hinfo if x['本尊(id 升冪)']]})
    D['同 EOLR 重複 6 組'] = G
    D['條 4 那 130 列在庫'] = sum(g['那一套在庫 Model 本體(列)'] for g in G)
    # 189:真個案 —— 一個 ART 在同鞋型同 EOLR 被兩個 header 掛(Model+ART+EOLR 重複)
    case = []
    for nm, hs in byname.items():
        seen = {}
        for h in sorted(hs):
            for x in imp[h]['arts']:
                k = (x.strip().upper(), imp[h]['eolr'])
                if k in seen:
                    case.append({'鞋型': nm, 'ART': x, 'EOLR': imp[h]['eolr'], '先到 header': seen[k], '後到 header': h,
                                 '庫裡掛這個 ART 的 header': [r[0] - 100000 for r in q('SELECT header_id FROM ob_articles WHERE UPPER(TRIM(art))=?', x.strip().upper())]})
                else:
                    seen[k] = h
    D['189 唯一值重複個案'] = case
    # 186 ①:新 key (空, ART, EOLR)
    combos = collections.defaultdict(set)
    for h, v in imp.items():
        for x in v['arts']:
            if x not in otm:
                combos[(x.strip().upper(), v['eolr'])].add(v['name'])
    D['186 新 key'] = {'不同 (ART, EOLR) 組合': len(combos), '被不同鞋名共用的組合': sum(1 for s in combos.values() if len(s) > 1)}
    cx.close()
    out['5140 複本'] = D

    # 文件:對平表 / 匯入報告 / 匯入結果
    rt, rp, rj = rd(RECON), rd(REPORT), rd(RESULT)
    out['對平表'] = {'檔': os.path.basename(RECON), '時間': mt(RECON), '表': recon_table(rt),
                   '差額列': re.findall(r'\*\*差額\*\*[^\n]*', rt), '新 key 段有': '新 key' in rt,
                   '重算後應搬': re.findall(r'重算後應搬總列數 \| \*\*(\d+)\*\*', rt)}
    reason_ok = re.compile(r'刪完無\s*ART[,，]\s*唯一值不成立')
    out['排除理由'] = {os.path.basename(p): {'刪完無 ART,唯一值不成立': len(reason_ok.findall(t)), 'ART 一對多(當排除理由)': len(re.findall(r'ART\s*一對多', t))}
                     for p, t in ((RECON, rt), (REPORT, rp), (RESULT, rj))}
    out['匯入結果 json 排除鍵'] = [k for k in json.loads(rj) if 'skip' in k or 'excl' in k]
    files = sorted(glob.glob(os.path.join(OLD, '對平_*.md')) + glob.glob(os.path.join(OLD, '匯入報告_*.md')))
    out['8707 出現'] = [{'檔': os.path.basename(p), '時間': mt(p), '8707 次數': rd(p).count('8707'), 'v1 次數': len(re.findall(r'\bv1\b', rd(p)))} for p in files]
    imps = sorted(glob.glob(os.path.join(OLD, '匯入結果_*.json')))
    out['匯入結果檔'] = [{'檔': os.path.basename(p), '時間': mt(p), 'apply': json.load(io.open(p, encoding='utf-8')).get('apply')} for p in imps]
    out['對平檔'] = [{'檔': os.path.basename(p), '時間': mt(p), '差額 0': bool(re.search(r'\*\*差額\*\*[^\n]*\*\*0\*\*', rd(p))),
                     '剩餘差額': re.findall(r'剩餘差額\*\*[^\n]*?\*\*(\d+)\*\*', rd(p))} for p in sorted(glob.glob(os.path.join(OLD, '對平_*.md')))]
    # 190 ③:同一份來源連跑兩次(演練 Model空 _1 / _2)
    a1 = json.load(io.open(os.path.join(OLD, '匯入結果_演練_Model空_1.json'), encoding='utf-8'))
    a2 = json.load(io.open(os.path.join(OLD, '匯入結果_演練_Model空_2.json'), encoding='utf-8'))
    ig = {'db', 'elapsed_s'}
    out['190 ③ 兩次演練'] = {'鍵數': len(a1), '不同的鍵(扣 db / elapsed_s)': sorted(k for k in set(a1) | set(a2) if k not in ig and a1.get(k) != a2.get(k)),
                          '正式 Model空 與演練_2 不同的鍵(扣 db / elapsed_s / apply)': sorted(k for k in set(a2) | set(json.loads(rj)) if k not in ig | {'apply'} and a2.get(k) != json.loads(rj).get(k))}
    # 190 ②:匯入報告第二節逐組表
    sec = rp.split('## 二', 1)[1].split('##', 1)[0] if '## 二' in rp else ''
    hdr = [l for l in sec.splitlines() if l.startswith('| 鞋型')]
    t1 = []
    for l in sec.splitlines()[sec.splitlines().index(hdr[0]) + 2:] if hdr else []:
        if not l.startswith('|'):
            break
        t1.append([c.strip() for c in l.strip('|').split('|')])
    out['190 ② 報告逐組表'] = {'表頭': hdr[0] if hdr else None, '組': t1,
                            '每組五欄都有值': bool(t1) and all(len(r) == 5 and all(r) for r in t1)}
    # 程式:挑選規則
    code = [l for l in rd(IMPORTER).splitlines() if not l.strip().startswith('#')]
    code_nc = '\n'.join(l.split('#', 1)[0] for l in code)
    out['匯入程式挑選規則'] = {'max(': len(re.findall(r'\bmax\(', code_nc)), 'key 用 len(': len(re.findall(r'key\s*=\s*lambda[^\n]*len\(', code_nc)),
                          '本尊排序鍵': re.findall(r'cand = sorted\([^\n]*', code_nc), '唯一值先到鍵': re.findall(r'for h in sorted\(imp\):', code_nc)}
    # ③ / ⑥:原始資料逐位元
    allraw = [p for p in glob.glob(os.path.join(RAW, '**', '*'), recursive=True) if os.path.isfile(p)]
    out['原始資料'] = {'raw 檔數': len(allraw), 'raw 最新修改': mt(max(allraw, key=os.path.getmtime)),
                     '撈取記錄有指紋': 'sha' in rd(os.path.join(OLD, '撈取記錄.json')).lower() if os.path.exists(os.path.join(OLD, '撈取記錄.json')) else None,
                     '匯入程式對 RAW 寫入式開檔': bool(re.search(r"open\([^)]*RAW[^)]*['\"][wa]", rd(IMPORTER)))}
    out['10_SPEC 提到這四張修正單'] = {k: rd(os.path.join(DC, '1_規格', 'M1_IE', '10_SPEC.md')).count(k) for k in
                                 ('ART重複刪除範圍', 'Model欄匯空值', '唯一值重複的匯入處置', '指派前置條件', '規格缺 #7', '規格缺7')}
    out['5140 收尾'] = fp5140()
    p = os.path.join(MYBOX, 'b13_pure.json')
    io.open(p, 'w', encoding='utf-8').write(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    print('落檔 %s' % p)
    return 0


if __name__ == '__main__':
    sys.exit(main())
