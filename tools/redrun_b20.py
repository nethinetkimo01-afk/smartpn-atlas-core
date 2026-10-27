# -*- coding: utf-8 -*-
"""佇列「跑 · M1 紅向」第 20 批(第 191~200 條;SPEC §13-1-a ~ §15-1)。判法:5_產出\\031_往來\\跑M1紅向\\判法_先寫死_20261026.md。

  191 §13-1-a :驗收方式欄逐字自寫量表 j191(10_SPEC / 02_確認結果 記憶體複本;子節走結構祖先 = R.sec_span)。
  192 §13-2   :驗收方式欄逐字自寫 j192(五個子項的母體驗收欄都沒指名 ⇒ 照實記量不到)。
  193 §13-4   :借 acc_032_recheck_b06 seg13(庫 = 5140 station.db 線上複本;破壞 = 庫複本上 ALTER / UPDATE,B6.LIVE 換成破壞後的複本)。
  194 §13-4-1 :驗收方式欄逐字自寫 j194(① ④ 10_SPEC 記憶體複本;② ③ 庫複本 PRAGMA;③ 當場加 month 欄、DROP COLUMN 還原、assert 三個路徑)。
  195 §14-1   :借 acc_032_recheck_b07 seg02(庫複本破壞同 193)。
  196 §14-2   :借 b07 seg03;HTTP 量測 = acc_032_recheck_b07_http.py 本輪重跑 main + tools\\redrun_b20_http.py 各破壞案(b07_list.json 是瀏覽器量的,本輪沒跑 ⇒ 兩列照記不合,不是本批指定的列)。
  197 §14-3   :借 b07 seg04(同上 HTTP 破壞案)。
  198 §14-2-a :驗收方式欄逐字自寫 j198(10_SPEC / 07_GAP 記憶體複本)。
  199 §第十五部:借 b07 seg07(③ 產品樹 = HEAD 的 database.py / migrate.py / schema.sql 三支複本,其中 database.py 加一行)。
  200 §15-1   :借 b07 seg08(② 10_SPEC 複本;④ HTTP 破壞案 MGR_WRITE)。
用法:python tools\\redrun_b20.py [--seg N ...] [--redo]
"""
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import redrun_common as R                   # noqa: E402
import acc_032_recheck_b06 as B6            # noqa: E402
import acc_032_recheck_b07 as B7            # noqa: E402

P, F, X = R.P, R.F, R.X
DC = R.DC
BOX = os.path.join(R.BOX, 'b20')
HBOX = os.path.join(r'D:\smartpn-station\沙盒', '032_recheck')
GAP = os.path.join(DC, '3_過程', '07_GAP.md')
C02 = os.path.join(DC, '1_規格', '02_確認結果.md')


def J(*a):
    return json.dumps(a if len(a) > 1 else a[0], ensure_ascii=False, default=str)[:600]


def pf(ok):
    return P if ok else F


def rdn(p):
    return R.rd(p).replace('\r\n', '\n')


def git_show(f):
    return subprocess.run(['git', 'show', 'HEAD:' + f], cwd=R.ROOT, capture_output=True).stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


DOCS0 = {'spec': rdn(R.SPEC), 'gap': rdn(GAP), 'c02': rdn(C02)}


def sec(doc, head_re):
    sp = R.sec_span(doc, head_re)
    return doc[sp[0]:sp[1]] if sp else ''


def go(gauge, rows):
    """rows = [(道名, mk 或 原因字串, 指定子項(1 起) 或 子項名前綴)];mk() -> (破壞後的量測函式, 造上去的描述),造不上去 raise AssertionError。"""
    base = run_s(gauge)
    out = []
    for name, mk, idx in rows:
        if isinstance(idx, str):
            hit = [i for i, s in enumerate(base[0] or []) if s[0].startswith(idx)]
            i0 = hit[:1]
            if not i0:
                out.append(R.cant(name, '', '量表沒有「%s」那一列' % idx))
                continue
        else:
            i0 = [i - 1 for i in idx]
        if isinstance(mk, str):
            out.append(R.cant(name, '', mk))
            continue
        if base[0] is not None and any(i >= len(base[0]) or base[0][i][1] != P for i in i0):
            bad = [(i + 1, base[0][i][1] if i < len(base[0]) else '沒有') for i in i0]
            out.append(R.cant(name, '', '基線本身不過,翻紅無從區分(基線子項 %s;實得 %s)' % (bad, [str(base[0][i][2])[:300] for i in i0 if i < len(base[0])])))
            continue
        try:
            g, made = mk()
        except AssertionError as e:
            out.append(R.cant(name, '', str(e)))
            continue
        br = run_s(g)
        out.append(R.dao(name, 'x', base, br, i0, made))
    return out, base


def run_s(g):
    """R.run,但實得一律轉成字串(借來的量表有幾項實得是 dict,R.dao 要切片)。"""
    def g2():
        subs, note = g()
        return [(s[0], s[1], s[2] if isinstance(s[2], str) else J(s[2])) for s in subs], note
    return R.run(g2)


# ───────────── 共用:庫複本破壞 / HTTP 破壞案落檔 ─────────────
def mkdb(tag, sqls):
    """5140 station.db 線上複本(唯讀開)→ 跑 sqls → 回複本路徑;斷言破壞真的造上去(sqlite total_changes 或 schema 變了)。"""
    os.makedirs(BOX, exist_ok=True)
    p = os.path.join(BOX, 'db_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    d = sqlite3.connect(p)
    s.backup(d)
    s.close()
    sch0 = d.execute('SELECT group_concat(sql) FROM sqlite_master').fetchone()[0]
    ch0 = d.total_changes
    for q in sqls:
        if callable(q):
            q(d)
        else:
            d.execute(q)
    d.commit()
    sch1 = d.execute('SELECT group_concat(sql) FROM sqlite_master').fetchone()[0]
    if sch0 == sch1 and d.total_changes == ch0:
        d.close()
        raise AssertionError('破壞造不上去:%s 跑完 schema 沒變、異動 0 列' % sqls)
    d.close()
    return p, '庫複本 %s:%s' % (os.path.basename(p), ';'.join(q if isinstance(q, str) else '函式 %s' % q.__name__ for q in sqls))


def with_db(fn, sqls, tag):
    def mk():
        p, made = mkdb(tag, sqls)

        def g():
            with R.swap(B6, LIVE=p):
                return fn()
        return g, made
    return mk


def hj(case):
    p = os.path.join(HBOX, 'b07_http_%s.json' % case)
    if not os.path.exists(p) and os.path.exists(p + '.crash.json'):
        cr = json.load(io.open(p + '.crash.json', encoding='utf-8'))
        raise AssertionError('破壞後量測程式崩(不是判不合,是 b07 HTTP 量表整趟沒跑完,只落半份 %s):%s;半份裡有的段 %s'
                             % (os.path.basename(p) + '.crash.json', (cr.get('程式錯(這一趟沒跑完)') or '')[-260:].replace('\n', ' / '), [k for k in cr if not k.startswith('程式錯')][:12]))
    if not os.path.exists(p):
        raise AssertionError('破壞造不上去:HTTP 破壞案 %s 沒有落檔(%s)' % (case, p))
    d = json.load(io.open(p, encoding='utf-8'))
    if d.get('head') != B7.head():
        raise AssertionError('HTTP 破壞案 %s 的 HEAD %s ≠ 現在 %s' % (case, d.get('head'), B7.head()))
    if not d.get('真庫 sha256 不變'):
        raise AssertionError('HTTP 破壞案 %s 收尾真庫 sha256 變了(%s)' % (case, d.get('真庫 sha256 不變')))
    return d


def with_http(fn, case, need=None):
    def mk():
        d = hj(case)
        red = d.get('紅向') or d.get('patch') or {}
        if need:
            ok, got = need(d)
            if not ok:
                raise AssertionError('破壞後紅向欄要的狀態沒出現(判法第 3 步):%s' % got)

        def g():
            with R.swap(B7, need=lambda name: d if name == 'b07_http_main.json' else B7.need(name)):
                return fn()
        return g, 'HTTP 破壞案 %s(樹複本只改一處,b07 HTTP 量表整趟重跑):%s' % (case, J(red)[:300])
    return mk


def main_http(fn):
    def g():
        with R.swap(B7, need=lambda name: hj('main') if name == 'b07_http_main.json' else B7.need(name)):
            return fn()
    return g


# ───────────── 191 · §13-1-a ─────────────
H131A = r'^### ★13-1-a'
WEAK = re.compile(r'建議|儘量|最好')
HARD = {'④': ('自動失效',), '⑤': ('缺陷', '不得發佈'), '⑥': ('未完成',)}
FS = {'④': 'F-168', '⑤': 'F-134', '⑥': 'F-106'}


def kids(S):
    """結構祖先:13-1-a 那一節子樹裡的下一層標題(####),扣掉 ``` 區塊。"""
    out, fence, cur = [], False, None
    for ln in S.split('\n'):
        if ln.startswith('```'):
            fence = not fence
        if not fence and re.match(r'^#### ', ln):
            cur = [ln, []]
            out.append(cur)
        elif cur:
            cur[1].append(ln)
    return [(h, '\n'.join(b).split('★★【驗收】')[0]) for h, b in out]


def j191(c):
    doc, o = c['doc'], c['opt']
    s = []
    S = sec(doc['spec'], H131A)
    ks = kids(S)
    if o.get('scan'):
        p0 = doc['spec'].find(S)
        nxt = re.findall(r'(?m)^#+ .*', doc['spec'][p0 + 1:])[:3]
        s.append(('(一)① 子節恰 3 節(④ F-168 / ⑤ F-134 / ⑥ F-106),走結構祖先', F, '改成掃描順序上的下三個標題去數 %s ⇒ 不走結構祖先、不算數' % [x[:30] for x in nxt]))
    else:
        tags = [(h[5:7].strip(), [f for f in FS.values() if f in h]) for h, _ in ks]
        okk = len(ks) == 3 and [t[0][0] for t in tags] == ['④', '⑤', '⑥'] and all(FS[t[0][0]] in t[1] for t in tags)
        s.append(('(一)① 子節恰 3 節(④ F-168 / ⑤ F-134 / ⑥ F-106),走結構祖先', pf(okk), J(len(ks), [h[:40] for h, _ in ks])))
    hard = {}
    weak = 0
    for h, b in ks:
        k = h[5:6]
        t = h + '\n' + b
        hard[k] = any(w in t for w in HARD.get(k, ('(沒有這一條)',)))
        weak += 1 if WEAK.search(t) else 0
    s.append(('(一)② 三條處置句都是硬判(④ 自動失效 · ⑤ 缺陷 / 不得發佈 · ⑥ 未完成),寫成建議 / 儘量 / 最好的條數 = 0',
              pf(len(hard) == 3 and all(hard.values()) and weak == 0), J(hard, '弱字的條數', weak)))
    intro = S.split('\n#### ')[0].split('★★【驗收】')[0]      # 扣掉本節自己的【驗收】段(那一段引了【寫規格的人】,不是條文本身)
    who = '寫規格的人' in intro and '以下三條' in intro
    s.append(('(一)③ 三條的套用對象 = 寫規格的人(子節的結構祖先那一句撈得到)⇒ 3 之 3', pf(who and len(ks) == 3),
              J('引介句含【寫規格的人】且是【以下三條】', who, '子節數', len(ks))))
    s.append(('(一)④ 本節自己沒有數字可量,不得因子節量過就標過', X, '本節逐字【它是一句引介】⇒ 本節自己沒有可量的實得;照實記量不到,不給過'))
    s.append(('(二)① 全庫【因為 X,所以本項跳過 / 豁免 / 不驗】那一型條目,X 沒寫出來的條數 = 0', X,
              '驗收欄沒給那一型條目的撈法:字面撈「因為…所以…跳過」撈到的每一條 X 都已寫出來(撈得到就代表寫了),沒寫 X 的那一型字面上只剩「本項跳過」,母體界線指不出 ⇒ 量不到'))
    s.append(('(二)② X 已被推翻的那幾條在隊列上撈得到,且【等某人放行】註記命中 0', X, '母體 = (二)① 那一型條目,(二)① 量不到 ⇒ 這一項跟著量不到'))
    s.append(('(三)① 每一條規格的證據來源 / 證據涵蓋 / 套用對象三者對不上的條數 = 0', X,
              '10_SPEC 條目沒有逐條標【證據來源 / 證據涵蓋 / 套用】三欄的機械格式,驗收欄也沒給撈法 ⇒ 每一條的三件事量不到'))
    sp = doc['spec']
    S5 = next((b for h, b in ks if h.startswith('#### ⑤')), '')
    z = {k: any(k in ln and '零證據' in ln for ln in S5.split('\n')) for k in ('YINGHUI', '移印', '轉印')}
    s.append(('(三)② YINGHUI / 移印 / 轉印 三個逐個在條文裡標著零證據 ⇒ 3 之 3', pf(all(z.values())), J(z, '(撈的是 13-1-a ⑤ 子節本文,扣驗收段)')))
    f3 = {k: bool(re.search(r'(?m)^## %s(?!\d)' % k, doc['c02'])) for k in ('F-131', 'F-132', 'F-133')}
    s.append(('(三)④ F-131 / F-132 / F-133 在 02_確認結果.md 上逐條撈得到 ⇒ 3 之 3', pf(all(f3.values())), J(f3)))
    s.append(('(四)① 凡【某欄在某情況下如何】那一型條目附得出四段數字,附不出的條數 = 0', X,
              '驗收欄沒給【某欄在某情況下如何】那一型條目的撈法 ⇒ 母體量不到'))
    s.append(('(四)② 水蜘蛛那一條現查四段數字齊 ⇒ 4 之 4', X,
              '本節只記【水蜘蛛只記了 Cutting 一處】(F-106 逐字),沒指名是 10_SPEC 哪一條;10_SPEC 含【水蜘蛛】的行 %d 行,哪一行是【那一條】指不出 ⇒ 量不到' % sum(1 for ln in sp.split('\n') if '水蜘蛛' in ln)))
    s.append(('(四)③ 那一趟 GROUP BY segment 真的跑過的落檔撈得到', X, '驗收欄沒指名那一趟的落檔在哪一份檔 ⇒ 量不到'))
    return s


def doc_mk(key, old, new, cnt=1, gauge=None, head_re=None):
    def mk():
        c = {'doc': dict(DOCS0), 'opt': {}}
        s = c['doc'][key]
        if head_re:
            a, b = R.sec_span(s, head_re)
            body = s[a:b]
            if body.count(old) != cnt:
                raise AssertionError('破壞造不上去:%s 節「%s」裡「%s」命中 %d 處(要 %d)' % (key, head_re, old[:50], body.count(old), cnt))
            c['doc'][key] = s[:a] + body.replace(old, new) + s[b:]
        else:
            if s.count(old) != cnt:
                raise AssertionError('破壞造不上去:%s 裡「%s」命中 %d 處(要 %d)' % (key, old[:50], s.count(old), cnt))
            c['doc'][key] = s.replace(old, new)
        assert c['doc'][key] != s
        return (lambda: (gauge(c), '')), '%s 記憶體複本%s:「%s」→「%s」' % (key, ('(節 %s 內)' % head_re) if head_re else '', old[:80].replace('\n', '⏎'), new[:100].replace('\n', '⏎'))
    return mk


def opt_mk(opt, gauge):
    def mk():
        c = {'doc': dict(DOCS0), 'opt': dict(opt)}
        return (lambda: (gauge(c), '')), '量表參數 %s' % J(opt)
    return mk


def g0(gauge):
    return lambda: (gauge({'doc': dict(DOCS0), 'opt': {}}), '')


def seg01():
    G = j191
    rows = [
        ('(一)① 沙盒把 ⑤ 子節拿掉 ⇒ 子節數不是 3 ⇒ ① 必紅', doc_mk('spec', '#### ⑤ ★證據涵蓋範圍', '★(⑤ 子節標題拿掉)證據涵蓋範圍', gauge=G, head_re=H131A), [1]),
        ('(一)① 多加第 4 個子節 ⇒ ① 必紅', doc_mk('spec', '#### ⑥ ★橫向掃描律', '#### ⑦ ★B20 多加的子節\n\n#### ⑥ ★橫向掃描律', gauge=G, head_re=H131A), [1]),
        ('(一)① 改成掃描順序上的下三個標題去數(不走結構祖先)⇒ 必判不算數', opt_mk({'scan': True}, G), [1]),
        ('(一)② 把 ④ 的處置句改成【建議】⇒ 命中 1 必紅', doc_mk('spec', '#### ④ ★前提垮了,跳過的裁定★自動失效(F-168)', '#### ④ ★前提垮了,跳過的裁定★建議重新檢視(F-168)', gauge=G, head_re=H131A), [2]),
        ('(一)③ 讓三條撈不到套用對象【寫規格的人】⇒ 不再是 3 之 3 ⇒ 必紅', doc_mk('spec', '★都是【寫規格的人】要遵守的鐵律', '★都是要遵守的鐵律', gauge=G, head_re=H131A), [3]),
        ('(一)④ 因為子節量過就把本節標成【過】⇒ 必判不合', '基線本身量不到(子項 (一)④ = 跑不了:本節自己沒有可量的實得),翻紅無從區分', [4]),
        ('(二) 沙盒把某一條豁免的 X 拿掉 ⇒ ① 必翻紅', '基線本身量不到(子項 (二)① 跑不了:那一型條目的撈法驗收欄沒給)', [5]),
        ('(二) 把某一條已推翻的 X 改回成立 ⇒ ② 必翻紅', '基線本身量不到(子項 (二)② 跑不了)', [6]),
        ('(二) 沙盒加一處【等某人放行】註記 ⇒ ② 命中 1 必紅', '同上', [6]),
        ('(二) 母體沒扣掉本節自己 ⇒ 必判咬到下令的一方、不算數', '基線本身量不到(子項 (二)① 跑不了)', [5]),
        ('(三) 拿 A 分區的證據去定 B 分區 ⇒ ① 必翻紅', '基線本身量不到(子項 (三)① 跑不了:三欄沒有機械格式)', [7]),
        ('(三) 陰性對照一字不改 ⇒ 翻 0 條,翻了 ⇒ 必判恆紅', '同上', [7]),
        ('(三) 把 YINGHUI 的【零證據】標拿掉 ⇒ ② 不再是 3 之 3 ⇒ 必紅', doc_mk('spec', 'YINGHUI/移印/轉印 證據為零 → 標零證據', '移印/轉印 證據為零 → 標零證據', gauge=G, head_re=H131A), [8]),
        ('(三) 把 F-132 從 02_確認結果.md 刪掉 ⇒ ④ 必紅', doc_mk('c02', '\n## F-132', '\n## (B20 刪)F一三二', gauge=G), [9]),
        ('(三) 拿 ④ 撈得到去證【現在還在違反】⇒ 必判兩件互相頂替、不合', '量表 ④ 只量三條撈不撈得到,沒有【拿它去證現在還在違反】那一條路可破 ⇒ 造不上去', [9]),
        ('(三) 為了數字好看收窄 ① 的母體 ⇒ 必判不合', '基線本身量不到(子項 (三)① 跑不了)', [7]),
        ('(四) 把任一條的某一段數字拿掉 ⇒ ① 必翻紅', '基線本身量不到(子項 (四)① 跑不了:那一型條目撈法驗收欄沒給)', [10]),
        ('(四) 陰性對照一字不改 ⇒ 翻 0 條', '同上', [10]),
        ('(四) 把判準放寬成三段讓它過 ⇒ 必判不合', '同上', [10]),
        ('(四) 水蜘蛛那一條只留 Cutting 一段 ⇒ ② 不再是 4 之 4 ⇒ 必紅', '基線本身量不到(子項 (四)② 跑不了:那一條指不出是哪一條)', [11]),
        ('(四) ③ 只有【我跑了 GROUP BY segment】的字句、撈不到那一趟的落檔 ⇒ 必判不算數', '基線本身量不到(子項 (四)③ 跑不了:落檔在哪驗收欄沒指名)', [12]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j191(10_SPEC / 02_確認結果 記憶體複本;子節走 R.sec_span 結構子樹、扣 ``` 區塊、扣【驗收】段)'


# ───────────── 192 · §13-2 ─────────────
def j192(c):
    return [
        ('① 步 ①:四個來源(資料中心 / 六份真檔 / git log --all / 既有實作)逐個查過的紀錄撈得到 ⇒ 4 之 4', X,
         '驗收欄沒指名【那一次】是哪一次撞到規格書沒寫的事件,也沒指名查過紀錄落在哪一份檔 ⇒ 母體指不到、量不到'),
        ('② 步 ②:查得到的每一件,規格書那一節與 C-編號成對撈得到;只有 C-編號而規格沒動的件數 = 0', X,
         '驗收欄沒指名【查得到的每一件】是哪幾件(哪一次查證的產物)⇒ 母體量不到'),
        ('③ 步 ③:兩份文件打架的每一筆,少數方當場更正並註記日期;沒日期的筆數 = 0', X,
         '驗收欄沒指名【打架的每一筆】記在哪一份清單 ⇒ 母體量不到'),
        ('④ 步 ④:JIM_QUESTIONS.md 標 BLOCKED 後,同一圈那之後的產出 > 0', X,
         '【同一圈】的起訖驗收欄沒定(哪一圈、從哪一筆 BLOCKED 起算)⇒ 落檔數 / bytes 的前後兩點指不出、量不到'),
        ('⑤ 對照組:下一件只記 C-編號而不動規格 ⇒ ② 必翻紅', X, '② 本身量不到 ⇒ 對照組無從比'),
    ]


def seg02():
    G = j192
    rows = [
        ('⑤ 沙盒下一件只記 C-編號而不動規格 ⇒ ② 必翻紅', '基線本身量不到(子項 ② 跑不了:母體驗收欄沒指名)', [2]),
        ('① 讓四個來源任一個的查過紀錄撈不到 ⇒ 不再是 4 之 4 ⇒ 必紅、那一次必判不算查過', '基線本身量不到(子項 ① 跑不了)', [1]),
        ('③ 少數方更正後拿掉日期註記 ⇒ 沒日期的筆數 1 必紅', '基線本身量不到(子項 ③ 跑不了)', [3]),
        ('③ 讓少數那一邊不更正 ⇒ 必紅', '同上', [3]),
        ('④ JIM_QUESTIONS.md 標 BLOCKED 後同一圈之後的產出 = 0 ⇒ ④ 必紅', '基線本身量不到(子項 ④ 跑不了:【同一圈】沒定)', [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j192(驗收欄五個子項的母體都沒指名;照實記量不到,沒有替它補母體)'


# ───────────── 193 · §13-4 ─────────────
def seg03():
    fn = B6.seg13
    rows = [
        ('① 沙盒在 IE 表加一個 13-4-1 月度欄名(當月數量)⇒ ① 命中 1 必紅', with_db(fn, ['ALTER TABLE model_ie_process ADD COLUMN "當月數量" REAL'], 's193a'), [1]),
        ('② 讓 13-4-2 三條推論任一條撈不到(勾選移出在 IE 表留痕跡:model_ie_process 加 moved_out 旗標欄)⇒ 必紅', with_db(fn, ['ALTER TABLE model_ie_process ADD COLUMN moved_out INTEGER'], 's193b'), [2]),
        ('③ 沙盒在 ie_version 加一個 month 欄 ⇒ ③ 必紅', with_db(fn, ['ALTER TABLE ie_version ADD COLUMN month TEXT'], 's193c'), [3]),
        ('③ 在改版紀錄記一筆【因為換月而改版】(model_ie_stage 一筆版本名改成 2026-10 換月版)⇒ ③ 必紅',
         with_db(fn, ["UPDATE model_ie_stage SET stage_name='2026-10 換月版' WHERE id=(SELECT MIN(id) FROM model_ie_stage)"], 's193d'), [3]),
        ('③ 只寫【不衝突】而兩件沒量 ⇒ 必判不算數', '量表兩件(ie_version 欄 / 版本名帶年月)都實量,沒有【只寫不衝突】那一條路可破 ⇒ 造不上去', [3]),
        ('④ 沙盒寫一筆 EOLR = 90(60 / 120 以外)⇒ 相異值變 3 個 ⇒ ④ 必紅',
         with_db(fn, ['UPDATE model_ie_row_actual SET eolr=90 WHERE rowid=(SELECT MIN(rowid) FROM model_ie_row_actual)'], 's193e'), [4]),
        ('④ 把第三個值靜默併進那兩組 ⇒ 必判不合', '量表照實列相異值(sorted DISTINCT),沒有【併組】那一條路可破 ⇒ 造不上去', [4]),
        ('⑤ 任一條不合時仍然出包 1 次、或處置寫成【記一筆缺口】⇒ ⑤ 必紅', '基線本身不過,翻紅無從區分(基線子項 ⑤ = 不合:release_gate.check_schema 不因月度欄停,實得見各子項)', [5]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b06 seg13 判法(庫 = 5140 station.db 線上複本;破壞 = 複本上 ALTER / UPDATE,B6.LIVE 換成破壞後的複本)'


# ───────────── 194 · §13-4-1 ─────────────
H1341 = r'^### 13-4-1 '
IE_PAT = "SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'ie\\_%' ESCAPE '\\' OR name LIKE 'model\\_ie\\_%' ESCAPE '\\') ORDER BY name"


def tbl1341(S):
    rows = []
    for ln in S.split('★★【驗收】')[0].split('\n'):
        m = re.match(r'^\|\s*(\d+)\s*\|(.*)\|(.*)\|\s*$', ln)
        if m:
            nm = re.sub(r'\*\*|\(.*?\)|（.*?）', '', m.group(2)).strip()
            rows.append((m.group(1), nm, m.group(3).strip()))
    return rows


def pragma_all(c):
    return {t: [tuple(r) for r in c.execute('PRAGMA table_info("%s")' % t)] for (t,) in c.execute(IE_PAT)}


def hits6(c, names):
    return ['%s.%s' % (t, x[1]) for t, cs in pragma_all(c).items() for x in cs if x[1] in names]


def j194(c):
    doc, o = c['doc'], c['opt']
    s = []
    S = sec(doc['spec'], H1341)
    rows = tbl1341(S)
    names = [r[1] for r in rows]
    s.append(('① 那張表恰 6 列(移出部件 / 各部門生產目標 / 當月數量 / 機台數 / 工作天 / 日工時)', pf(len(rows) == 6), J(len(rows), names)))
    dbp = o.get('db') or os.path.join(BOX, 'db_s194_base.db')
    if not o.get('db'):
        dbp, _ = mkdb_plain('s194_base')
    cn = sqlite3.connect(dbp)
    h = hits6(cn, names)
    ntab = len(pragma_all(cn))
    cn.close()
    s.append(('② 六個欄名逐名對 IE 表所有表 PRAGMA table_info ⇒ 命中 0(6 之 6)', pf(not h and len(names) == 6), J('IE 表', ntab, '命中', h)))
    # ③ 反向案:加 month ⇒ ② 必翻紅;加完當場還原 + assert PRAGMA 逐格相同 + .db / -wal / -shm 三個路徑回到原狀
    rp, _ = mkdb_plain('s194_rev')
    paths0 = {ext: os.path.exists(rp + ext) for ext in ('', '-wal', '-shm')}
    cn = sqlite3.connect(rp)
    pr0 = pragma_all(cn)
    cn.execute('ALTER TABLE model_ie_process ADD COLUMN month TEXT')
    cn.commit()
    added = any(x[1] == 'month' for x in pragma_all(cn)['model_ie_process'])
    h2 = hits6(cn, names)
    cn.execute('ALTER TABLE model_ie_process DROP COLUMN month')
    cn.commit()
    pr1 = pragma_all(cn)
    cn.close()
    paths1 = {ext: os.path.exists(rp + ext) for ext in ('', '-wal', '-shm')}
    chk = {'.db': paths0[''] == paths1[''], '-wal': paths0['-wal'] == paths1['-wal'], '-shm': paths0['-shm'] == paths1['-shm']}
    if o.get('restore_partial'):
        chk = {'.db': chk['.db']}
    flipped = bool(h2)
    rest = pr0 == pr1 and len(chk) == 3 and all(chk.values())
    s.append(('③ 反向案:IE 表真的加一個 month 欄 ⇒ ② 必翻紅;還原後 PRAGMA 逐格相同且 .db / -wal / -shm 三個路徑都回到原狀', pf(added and flipped and rest),
              J('month 真的加上', added, '② 加了之後命中', h2, '② 翻紅', flipped, 'PRAGMA 還原逐格相同', pr0 == pr1, '三個路徑', chk,
                '★month 不在六個欄名之內,② 照字面只撞六名')))
    empty = [r[0] for r in rows if not r[2]]
    s.append(('④ 那張表第二欄【它屬於哪裡】6 列逐列不空(空著的列數 = 0)', pf(len(rows) == 6 and not empty), J('空著的列', empty, [r[2] for r in rows])))
    return s


def mkdb_plain(tag):
    os.makedirs(BOX, exist_ok=True)
    p = os.path.join(BOX, 'db_%s.db' % tag)
    for ext in ('', '-wal', '-shm'):
        if os.path.exists(p + ext):
            os.remove(p + ext)
    s = sqlite3.connect('file:%s?mode=ro' % R.LIVE.replace('\\', '/'), uri=True)
    d = sqlite3.connect(p)
    s.backup(d)
    s.close()
    d.close()
    return p, ''


def db_opt_mk(gauge, sqls, tag):
    def mk():
        p, made = mkdb(tag, sqls)
        c = {'doc': dict(DOCS0), 'opt': {'db': p}}
        return (lambda: (gauge(c), '')), made
    return mk


def seg04():
    G = j194
    rows = [
        ('③ 沙盒在任一張 IE 表真的加一個 month 欄 ⇒ ② 必翻紅', db_opt_mk(G, ['ALTER TABLE model_ie_process ADD COLUMN month TEXT'], 's194a'), [2]),
        ('③ 還原少 assert 一個路徑(只驗 .db)⇒ 必判還原沒證、不算數', opt_mk({'restore_partial': True}, G), [3]),
        ('① 沙盒把那張欄名表刪一列(第 6 列 日工時)⇒ 不再是 6 列 ⇒ ① 必紅', doc_mk('spec', '| 6 | **日工時** | 當月手填參數 |\n', '', gauge=G, head_re=H1341), [1]),
        ('① 執行端自行增減那張表(加第 7 列)⇒ 必判動了分母、不合', doc_mk('spec', '| 6 | **日工時** | 當月手填參數 |\n', '| 6 | **日工時** | 當月手填參數 |\n| 7 | **B20 加的欄** | 當月手填參數 |\n', gauge=G, head_re=H1341), [1]),
        ('② 沙盒在任一張 IE 表加六個欄名中任一個(當月數量)⇒ 命中 1 必紅', db_opt_mk(G, ['ALTER TABLE model_ie_process ADD COLUMN "當月數量" REAL'], 's194b'), [2]),
        ('④ 把那張表任一列第二欄清空(第 4 列 機台數)⇒ 空著的列數 1 必紅', doc_mk('spec', '| 4 | **機台數** | 當月手填參數(F-011) |', '| 4 | **機台數** |  |', gauge=G, head_re=H1341), [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j194(① ④ 10_SPEC 記憶體複本;② ③ 5140 庫線上複本 PRAGMA;③ 當場 ALTER ADD / DROP COLUMN month,assert PRAGMA 與三個路徑)'


# ───────────── 195 · §14-1 ─────────────
def mt_plus1(d):
    cs = [r[1] for r in d.execute('PRAGMA table_info(machine_type)') if not r[5]]       # 扣主鍵欄
    sel = ["name_zh || ' B20'" if c_ == 'name_zh' else c_ for c_ in cs]
    d.execute('INSERT INTO machine_type (%s) SELECT %s FROM machine_type WHERE rowid=(SELECT MAX(rowid) FROM machine_type)' % (','.join(cs), ','.join(sel)))


def seg05():
    fn = B7.seg02
    merged = R.patched(B7.seg02, [("miss = [t for t, _, _ in ROWS_141 if res.get(t) == '表不存在']", "miss = []")])

    def mk_merge():
        p, made = mkdb('s195m', ['DROP TABLE lock_history'])

        def g():
            with R.swap(B6, LIVE=p):
                return merged()
        return g, made + ';量表 ④ 那一欄改成不單列(miss = [],= 併進命中 0)'
    rows = [
        ('① 庫複本把任一列的主鍵 / 唯一鍵改掉、刪表、或 stage_id 對不上 ⇒ 不再是 12 之 12 ⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:model_ie_process 那一列對不上、表上實數 11 列)', [1]),
        ('① 只寫總數不列哪一列哪一格 ⇒ 必判不合', '同上(基線子項 ① 不合)', [1]),
        ('② 沙盒給 model_ie_process 補上 stage_id ⇒ ② 必翻成【那一句已過期】', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:5140 現庫 model_ie_process 已有 stage_id、07_GAP 沒開那一條)', [2]),
        ('② 逕自改判、或把原文刪掉 ⇒ 必判不合', '同上', [2]),
        ('③ 讓 machine_type 少 1 列 ⇒ 現查不是 63 ⇒ ③ 必紅', with_db(fn, ['DELETE FROM machine_type WHERE rowid=(SELECT MAX(rowid) FROM machine_type)'], 's195a'), [3]),
        ('③ 讓 machine_type 多 1 列(複製最後一列、name_zh 加「B20」)⇒ ③ 必紅', with_db(fn, [mt_plus1], 's195b'), [3]),
        ('③ 為了量 10,295 去連 129 ⇒ 必判違反【不碰 129】', '要連 129 才造得出 ⇒ 判法第 5 點量不到(不碰 129)', [3]),
        ('③ 沿用既有落檔而報告沒標【沿用 · 非本圈實量】⇒ 必判不合', '量表的 10,295 那一格是寫死的【沿用 · 非本圈實量】字樣,沒有【不標】那一條路可破 ⇒ 造不上去', [3]),
        ('④ 對照組:沙盒刪掉本節列了的任一張表(lock_history),量表把它併進【命中 0】⇒ 必判不合', mk_merge, [4]),
    ]
    daos, base = go(fn, rows)
    return daos, '借 acc_032_recheck_b07 seg02 判法(庫 = 5140 station.db 線上複本;破壞 = 複本上 DELETE / INSERT / DROP,B6.LIVE 換成破壞後的複本)'


# ───────────── 196 · §14-2 ─────────────
S03 = R.patched(B7.seg03, [("lp = need('b07_list.json')", "lp = {}")])


def orphans(path):
    c = sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)
    n = [c.execute('SELECT COUNT(*) FROM %s WHERE row_id NOT IN (SELECT id FROM model_ie_process)' % t).fetchone()[0] for t in ('model_ie_row_actual', 'model_ie_post_actual')]
    c.close()
    return n


def need_orphan(d):
    b = orphans(os.path.join(HBOX, 'b07_http_main.db'))
    r = orphans(os.path.join(HBOX, 'b07_http_ORPHAN.db'))
    return (sum(r) > sum(b)), '孤兒列(model_ie_row_actual / model_ie_post_actual 掛在不存在的工序列上)主趟 %s → 破壞案 %s' % (b, r)


def need_ghost(d):
    t = d['14-2']['刪除道']
    return bool(t['那一道的 id 還在']), '刪除道:那一道的 id 還在 %s、N %s、http %s' % (t['那一道的 id 還在'], t['N 前 / 後'], t['http'])


def seg06():
    G = main_http(S03)
    rows = [
        ('① 沙盒讓插道後 seq 留一個洞(SEQHOLE)⇒ 那一列必紅', with_http(S03, 'SEQHOLE'), '①⑤ 新增道'),
        ('① 沙盒讓刀後留殘影(GHOST:刪道那一句刪不掉)⇒ 那一列必紅', with_http(S03, 'GHOST', need_ghost), '①⑤ 刪除道'),
        ('① 沙盒讓刪道留一筆孤兒列而列數不變(ORPHAN:不清 model_ie_row_actual / model_ie_post_actual)⇒ 那一列必紅', with_http(S03, 'ORPHAN', need_orphan), '①⑤ 刪除道'),
        ('① 只比列數不逐格比 ⇒ 必判不算數', '量表那幾列寫死逐格比(其餘各道逐格 / 指紋),沒有【只比列數】那一條路可破 ⇒ 造不上去', '①⑤ 刪除道'),
        ('① 只記【存檔成功】沒有前 → 後兩個數字 ⇒ 必判不算數', '量表每一列都落前 → 後兩個數字,沒有【只記存檔成功】那一條路可破 ⇒ 造不上去', '①⑤ 另存新檔'),
        ('② 沙盒加一支名稱含 reorder 的函式 ⇒ ② 不再是 0 支 ⇒ 必翻成【那一句已過期】', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:HEAD 已有 api_model_ie_rows_reorder 1 支)', '② 排序道那一列'),
        ('③ 讓 post 清單增刪的 POST 或 DELETE 回 200 ⇒ ③㈠ 必紅', '基線本身不過,翻紅無從區分(基線子項 ③ = 不合:editor POST 200 / DELETE 200 已經是 200)', '③ post 清單增刪'),
        ('③ 把上一列原文刪掉 ⇒ ③㈡ 撈不到 ⇒ 必紅', '同上(基線子項 ③ 不合)', '③ post 清單增刪'),
        ('④ 對照組:沙盒讓【解除合併】動到某一道 actual_operators 一格(UNGROUP)⇒ 那一列必須翻不合', with_http(S03, 'UNGROUP'), '①⑤ 解除合併'),
        ('⑤ 只量挑出來的幾列、或母體不是 23 列 ⇒ 必判不合', '基線本身不過,翻紅無從區分(基線子項 ⑤ = 不合:表上實數 25 列 ≠ 驗收欄寫的 23)', '⑤ 母體'),
        ('⑤ 量不到的列沒逐列寫原因 ⇒ 必判不合', '同上(基線子項 ⑤ 不合)', '⑤ 母體'),
    ]
    daos, base = go(G, rows)
    return daos, ('借 acc_032_recheck_b07 seg03 判法;HTTP 量測 = acc_032_recheck_b07_http.py 本輪重跑(main + 破壞案 %s,各一趟,樹複本只改一處);'
                  'b07_list.json(瀏覽器量的新增 Model MP 字面 / 產能導出 viewer 鈕)本輪沒跑 ⇒ 那兩列兩邊都記不合,不是本條指定的列'
                  % ', '.join(sorted(k for k in ('SEQHOLE', 'GHOST', 'ORPHAN', 'UNGROUP'))))


# ───────────── 197 · §14-3 ─────────────
def seg07():
    fn = B7.seg04
    G = main_http(fn)
    rows = [
        ('③ 對照組:不注失敗點 ⇒ 三張表各 +N / +M / +K;正常路走不通(SAVEAS_DEAD:另存最後一步恆丟例外)⇒ 必判恆回滾、功能壞了', with_http(fn, 'SAVEAS_DEAD'), [3]),
        ('① 讓那 6 列任一列注失敗點後留下 1 列(拿掉 transaction 包覆)⇒ ① 必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:通過鎖定結掉 pending 那一步、新版通過記通過版那一步 兩列已是半套)', [1]),
        ('② 【另存新檔】只注第一張的失敗點 ⇒ 必判量不到第三張那種半套、不算數', '量表寫死逐張輪 3 案,沒有【只注第一張】那一條路可破 ⇒ 造不上去', [2]),
        ('② 讓第三張失敗而前兩張留下(SAVEAS_HALF:寫完工序 / 群組先 commit)⇒ ② 必紅', with_http(fn, 'SAVEAS_HALF'), [2]),
        ('④ 讓【解除合併】動到某一道 actual_operators 一格而列數不變(UNGROUP)⇒ ④ 必紅', with_http(fn, 'UNGROUP'), [4]),
        ('④ 只比列數或用差集認新列 ⇒ 必判不算數', '量表 ④ 寫死逐格指紋比,沒有【只比列數】那一條路可破 ⇒ 造不上去', [4]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg04 判法;HTTP 量測同 196(本輪重跑 main + SAVEAS_DEAD / SAVEAS_HALF / UNGROUP)'


# ───────────── 198 · §14-2-a ─────────────
H142A = r'^## 14-2-a '
THRESH = re.compile(r'效能要達到|效能.{0,12}(?:≤|<|秒內|ms|毫秒|以內)')


def j198(c):
    doc, o = c['doc'], c['opt']
    S = sec(doc['spec'], H142A)
    body = S.split('★★【驗收】')[0]
    tb = [ln for ln in body.split('\n') if re.match(r'^\| \*\*(版本層|欄位層)\*\*', ln)]
    names = [re.findall(r'`(\w+)`', ln) for ln in tb]
    s = [('① 現查真庫:版本層與欄位層那兩張表仍不存在(表名以本節那張表兩列為準)⇒ 2 之 2', X,
          '本節那張表兩列逐字 %s,新表那一格只寫【1 張】、沒有表名(撈到的表名 %s)⇒ 表名指不到,存不存在量不到' % ([ln[:60] for ln in tb], names))]
    g = doc['gap']
    keys = ('14-2-a', '稽核軌跡', '欄位層')
    hit = {k: g.count(k) for k in keys}
    s.append(('② 07_GAP.md 上那一條撈得到 ⇒ 1 之 1', pf(any(hit.values())), J('07_GAP 逐詞命中', hit)))
    if o.get('merge'):
        s.append(('③ 表建起來之後的四件:本圈標【量不到 · 表不存在】,不得併進【命中 0】', F, '四件併進命中 0(量表參數 merge)⇒ 不合'))
    else:
        s.append(('③ 表建起來之後的四件:本圈標【量不到 · 表不存在】,不得併進【命中 0】', X, '① 量不到(表名指不到)⇒ 這四件連【表不存在】都判不出,照實記量不到'))
    th = THRESH.findall(body)                                # 扣【驗收】段(驗收段自己引了「效能要達到 X」當反例)
    s.append(('④ 效能那一句是已知成本、沒有被寫成【效能要達到 X】的門檻', pf(not th), J('本節(扣驗收段)門檻型字句命中', len(th), th)))
    return s


def seg08():
    G = j198
    rows = [
        ('① 沙盒複本庫建出版本層或欄位層那兩張表任一張 ⇒ ① 必翻成【那一句已過期】', '基線本身量不到(子項 ① 跑不了:本節那張表沒有表名)', [1]),
        ('① 此時逕自改判 ⇒ 必判不合,並把 ②③④ 從【量不到】移回可量', '同上', [1]),
        ('② 把 07_GAP.md 上那一條刪掉 ⇒ ② 撈不到必紅', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:07_GAP 上撈不到 14-2-a / 稽核軌跡 / 欄位層 任一詞)', [2]),
        ('② 撈不到而讀成【收掉了】⇒ 必判不合', '同上', [2]),
        ('③ 表還沒建時把 ③ 四件併進【命中 0】⇒ 必判不合', '基線本身量不到(子項 ③ 跑不了:① 量不到)', [3]),
        ('③㈠ 版本層少【誰按的】一格 ⇒ 必紅', '基線本身量不到(子項 ③ 跑不了:表不存在 / 表名指不到)', [3]),
        ('③㈡ 欄位層少【從什麼改成什麼】一格 ⇒ 必紅', '同上', [3]),
        ('③㈢ 讓寫入與稽核拆成兩個 transaction ⇒ 必紅', '同上', [3]),
        ('③㈣ 讓 viewer 看得到(回 200)⇒ 不再是 3 個 200 + 1 個 403 ⇒ 必紅', '同上', [3]),
        ('④ 把【效能】那一句寫成【效能要達到 X】的門檻 ⇒ 必判新增了本節沒寫的要求、不合',
         doc_mk('spec', '裁斷機 **34 欄 × 幾十道**,量不小 —— ★這是已知成本,不是未預期的問題。',
                '裁斷機 **34 欄 × 幾十道**,量不小 —— ★效能要達到 2 秒內存完。', gauge=G, head_re=H142A), [4]),
    ]
    daos, base = go(g0(G), rows)
    return daos, '自寫量表 j198(10_SPEC / 07_GAP 記憶體複本)'


# ───────────── 199 · §第十五部 ─────────────
def mini_root(tag, edit=None):
    t = os.path.join(BOX, 'root_%s' % tag)
    if os.path.isdir(t):
        R.rmtree(t)
    for rel in ('flask_backend/database.py', 'flask_backend/migrate.py', 'flask_backend/schema.sql'):
        R.wr(os.path.join(t, rel), git_show(rel))
    made = 'HEAD 三支(database.py / migrate.py / schema.sql)複本'
    if edit:
        made += ';' + edit(t)
    return t, made


def seg09():
    fn = B7.seg07

    def mk3():
        def ed(t):
            p = os.path.join(t, 'flask_backend', 'database.py')
            s = R.rd(p)
            q = re.findall(r'(?m)^def ((?:get|list|search)_\w+)\(.*\):\n', s)
            if len(q) < 2:
                raise AssertionError('破壞造不上去:單行 def 的查詢函式不到 2 支')
            nm = q[1]
            m = re.search(r'(?m)^def %s\(.*\):\n' % re.escape(nm), s)
            s2 = s[:m.end()] + "    get_conn().execute('CREATE TABLE IF NOT EXISTS b20_probe (id INTEGER)')\n" + s[m.end():]
            R.wr(p, s2)
            return 'database.py 的 %s 開頭加一行 CREATE TABLE IF NOT EXISTS b20_probe' % nm
        t, made = mini_root('s199c', ed)

        def g():
            with R.swap(B7, ROOT=t):
                return fn()
        return g, made
    G = main_http(fn)
    rows = [
        ('① 沙盒在 migrate.py 以外任一檔加一行 DROP TABLE ⇒ 命中 1 必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:migrate.py 以外已命中 2 支)', [1]),
        ('① 對照:migrate.py 自己命中 0 ⇒ 必判尺死了', '同上', [1]),
        ('② 第二個檔再寫一份同名 CREATE TABLE 且少一欄 ⇒ 表名數 2 必紅、新庫缺欄逐格比必紅', '基線本身不過,翻紅無從區分(基線子項 ② = 不合:CREATE TABLE 出現 > 1 次的表已 13 張)', [2]),
        ('② 只比本尊不建新庫 ⇒ 必判不算數', '同上', [2]),
        ('③ 在查詢那幾支故意加一行 CREATE TABLE IF NOT EXISTS ⇒ 尺必須翻紅', mk3, [3]),
        ('④ 讓某個衍生欄回傳的鍵不以 _calc 結尾 ⇒ 前一半必紅', '基線本身不過,翻紅無從區分(基線子項 ④ = 不合:theory_operators 已不以 _calc 結尾)', [4]),
        ('④ 讓 <欄名>_calc 與同名 DB 存值兩個都回 ⇒ 後一半必紅', '同上', [4]),
        ('④ 只量前一半 ⇒ 必判擋不住兩個都回那一種', '同上', [4]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg07 判法(③ 產品樹換成 HEAD 三支複本、database.py 第 2 支單行 def 查詢函式開頭加一行;④ 讀本輪重跑的 b07_http_main.json)'


# ───────────── 200 · §15-1 ─────────────
def need_mgr(d):
    w = d['15-1']['④ manager 兩條寫入路徑']
    return bool(w.get('回頭查 DB 兩張工序表異動')), '④ manager 寫入路徑 %s' % J(w)


def seg10():
    fn = B7.seg08
    G = main_http(fn)

    def mk2():
        p = R.spec_copy_sec('b20_s200', r'^## 15-1 七種閘', '| `_require_editor` | admin / data_entry |', '| `_require_editor`(B20 刪掉被更正那一列原文)|')

        def g():
            with R.swap(B7, SPEC=p):
                return G()
        return g, '10_SPEC 複本(15-1 節內):「| `_require_editor` | admin / data_entry |」那一列原文改掉'
    rows = [
        ('⑤ 對照組:某閘對該過的角色也回 403 ⇒ 必判恆擋', '基線本身不過,翻紅無從區分(基線子項 ⑤ = 不合:_can_edit_ie 對 admin 已回 403、_require_editplus 活碼 0 個端點)', [5]),
        ('① 沙盒把 7 閘任一閘對某角色的回應改掉 ⇒ 28 之 28 少一格必紅', '基線本身不過,翻紅無從區分(基線子項 ① = 不合:_require_editplus / _can_edit_ie 對不上)', [1]),
        ('① 拿 _require_editor 上表原文那一格(未更正口徑)去量 ⇒ 必判量到已被取代的那一句、不算數', '同上', [1]),
        ('② 沙盒刪掉上表被更正的任一列原文 ⇒ 撈不到必紅', mk2, [2]),
        ('② 把【那一列還在】讀成【舊行為還在】⇒ 必判不合', '量表 ② 只量原文撈不撈得到,沒有【讀成舊行為還在】那一條路可破 ⇒ 造不上去', [2]),
        ('③ 沙盒把 _require_editor 那 4 行註解拿掉一行 ⇒ 動態量呼叫點不是 0 ⇒ 必紅', '基線本身不過,翻紅無從區分(基線子項 ③ = 不合:_require_manager 現查 55 ≠ 83)', [3]),
        ('③ 只掃有沒有提到 ⇒ 必判不算數', '同上', [3]),
        ('④ 沙盒讓 manager 在 Model 路回 403 但 DB 仍被寫進 1 格(MGR_WRITE)⇒ 回頭查 DB 必紅', with_http(fn, 'MGR_WRITE', need_mgr), [4]),
        ('④ 只量回應碼 ⇒ 必判量不到擋了還寫進去那一種', '量表 ④ 寫死回頭查 DB,沒有【只量回應碼】那一條路可破 ⇒ 造不上去', [4]),
    ]
    daos, base = go(G, rows)
    return daos, '借 acc_032_recheck_b07 seg08 判法(② 10_SPEC 複本;④ HTTP 破壞案 MGR_WRITE;其餘讀本輪重跑的 b07_http_main.json)'


SEGS = {1: (seg01, False), 2: (seg02, False), 3: (seg03, False), 4: (seg04, False), 5: (seg05, False), 6: (seg06, False),
        7: (seg07, False), 8: (seg08, False), 9: (seg09, False), 10: (seg10, False)}

if __name__ == '__main__':
    sys.exit(R.main(20, SEGS, sys.argv[1:]))
