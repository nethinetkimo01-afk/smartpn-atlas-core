# -*- coding: utf-8 -*-
"""archive_db.py — 舊系統(129:5000)封存用的資料庫小幫手。只用標準庫(舊系統自己的 Python 一定跑得起來)。

子命令:
  backup  --src 原庫 --dst 副本檔            原子方式取得副本(SQLite backup API,不在寫入中途複製;不改原庫)
  verify  --src 原庫 --copy 副本 --out 文字檔 --json JSON檔
          integrity_check / 逐表比筆數(不同就重比,最多 3 次)/ 抽 20 筆逐格比 / 業務檢查(款數、1609、缺 MP)
          ★原庫只用唯讀連線讀;不改、不鎖
  inspect --copy 副本 --out 文字檔            在【副本】上做唯讀查:帳號清單(不讀密碼雜湊)、近 30 天活動、缺 MP 明細
  hash    --out 檔 路徑...                    算 sha256
結束碼: 0 = 全過;1 = 有一項沒過(細節在 --out);2 = 用法或開不了庫
"""
import argparse
import hashlib
import io
import json
import os
import random
import re
import sqlite3
import sys
import time

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass


def uri(path, ro=True):
    p = os.path.abspath(path).replace('\\', '/')
    if p.startswith('//'):
        p = 'file:' + p
    else:
        p = 'file:///' + p if not p.startswith('/') else 'file://' + p
    return p + ('?mode=ro' if ro else '')


def open_ro(path):
    """唯讀開;WAL 庫在沒有 -shm 時唯讀會開不起來,退而用一般連線(我們只讀,不寫)。"""
    try:
        c = sqlite3.connect(uri(path, True), uri=True, timeout=60)
        c.execute('select count(*) from sqlite_master').fetchone()
        return c
    except sqlite3.Error:
        c = sqlite3.connect(path, timeout=60)
        c.execute('PRAGMA query_only=ON')
        return c


def tables(c):
    return [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]


def cmd_backup(a):
    src = open_ro(a.src)
    tmp = a.dst + '.part'
    if os.path.exists(tmp):
        os.remove(tmp)
    os.makedirs(os.path.dirname(os.path.abspath(a.dst)), exist_ok=True)
    dst = sqlite3.connect(tmp)
    src.backup(dst)            # 一致性快照:不會拿到寫到一半的頁
    dst.execute('PRAGMA journal_mode=DELETE')
    dst.commit()
    dst.close()
    src.close()
    if os.path.exists(a.dst):
        os.remove(a.dst)
    os.replace(tmp, a.dst)
    print('OK 副本 %s (%d bytes)' % (a.dst, os.path.getsize(a.dst)))
    return 0


def counts(c, ts):
    return {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for t in ts}


def cmd_verify(a):
    out = io.StringIO()
    res = {'checks': [], 'warn': []}
    ok_all = True

    def ck(name, ok, detail=''):
        nonlocal ok_all
        res['checks'].append({'name': name, 'ok': bool(ok), 'detail': str(detail)[:600]})
        out.write(('✓ ' if ok else '✗ ') + name + ('' if ok else '   ← ' + str(detail)[:600]) + '\n')
        if not ok:
            ok_all = False

    def warn(msg):
        res['warn'].append(msg)
        out.write('⚠ ' + msg + '\n')

    cp = sqlite3.connect(a.copy)
    ic = cp.execute('PRAGMA integrity_check').fetchone()[0]
    ck('副本 integrity_check = ok', ic == 'ok', ic)
    src = open_ro(a.src)
    tcp, tsr = tables(cp), tables(src)
    ck('兩邊資料表清單相同(%d 張)' % len(tsr), tcp == tsr, 'only原庫=%s only副本=%s' % (sorted(set(tsr) - set(tcp)), sorted(set(tcp) - set(tsr))))
    # 逐表比筆數:線上系統可能剛好在寫,不同就重比(最多 3 次);3 次都不同才算沒過
    diff = {}
    for attempt in range(3):
        cs, cc = counts(src, tsr), counts(cp, tcp)
        diff = {t: (cs[t], cc.get(t)) for t in tsr if cs[t] != cc.get(t)}
        if not diff:
            break
        time.sleep(2)
        # 重做一份副本比較新的(線上有寫入的情況)——只在第 1、2 次不同時重取
        if attempt < 2 and a.recopy:
            src2 = open_ro(a.src)
            cp.close()
            tmp = a.copy + '.re'
            d2 = sqlite3.connect(tmp)
            src2.backup(d2)
            d2.execute('PRAGMA journal_mode=DELETE')
            d2.commit(); d2.close(); src2.close()
            os.replace(tmp, a.copy)
            cp = sqlite3.connect(a.copy)
    ck('逐表比筆數:%d 張表,每張原庫與副本筆數相同(總列數 %d)' % (len(tsr), sum(counts(src, tsr).values())), not diff,
       '不同的表(原庫,副本)=%s' % diff)
    out.write('   逐表筆數: ' + ', '.join('%s=%d' % (t, n) for t, n in counts(cp, tcp).items() if n) + '\n')
    # 抽 20 筆逐格比
    random.seed(time.time())
    pool = []
    for t in tsr:
        n = counts(src, [t])[t]
        if n:
            pool.append((t, n))
    picks = []
    for _ in range(20):
        if not pool:
            break
        t, n = random.choice(pool)
        picks.append((t, random.randrange(n)))
    bad = []
    for t, off in picks:
        r1 = src.execute('select rowid,* from "%s" order by rowid limit 1 offset %d' % (t, off)).fetchone()
        r2 = cp.execute('select rowid,* from "%s" where rowid=?' % t, (r1[0],)).fetchone() if r1 else None
        if r1 != r2:
            bad.append('%s rowid=%s' % (t, r1[0] if r1 else '?'))
    ck('隨機抽 %d 筆逐格比對(原庫 vs 副本),值全相同' % len(picks), len(picks) == 20 and not bad,
       '抽到 %d 筆(不足 20 表示庫裡的列太少);不同=%s' % (len(picks), bad))
    out.write('   抽到的表: ' + ', '.join('%s#%d' % p for p in picks) + '\n')
    # 業務檢查(在副本上算)
    biz = {}
    if 'ob_header' in tcp:
        biz['headers'] = cp.execute('select count(*) from ob_header').fetchone()[0]
        biz['models'] = cp.execute("select count(distinct model_name) from ob_header").fetchone()[0]
        biz['arts'] = cp.execute('select count(distinct art) from ob_articles').fetchone()[0] if 'ob_articles' in tcp else None
        biz['eolr'] = dict(cp.execute('select eolr,count(*) from ob_header group by eolr').fetchall())
        want = a.expect_models
        out.write('   鞋型(distinct model_name)=%s 個;header 共 %s 筆;ART(distinct)=%s 個;EOLR 分布=%s\n' % (biz['models'], biz['headers'], biz['arts'], biz['eolr']))
        if biz['models'] == want:
            ck('看得到 %d 款鞋型' % want, True)
        else:
            warn('Jim 說 %d 款,實際查到 %s 款鞋型(distinct model_name);header 共 %s 筆。數字不同請 Jim 對一下是怎麼數的,不影響封存是否完整。' % (want, biz['models'], biz['headers']))
        rows = cp.execute("select id,model_name,eolr from ob_header where upper(model_name) like '%1609%' or upper(model_name) like '%ER RS%'").fetchall()
        rows2 = cp.execute("select header_id,art from ob_articles where upper(art) like '%1609%'").fetchall() if 'ob_articles' in tcp else []
        out.write('   1609 相關: header=%s ART=%s\n' % (rows[:6], rows2[:6]))
        ck('被 Jim 裁定跳過的那一筆在副本裡', bool(rows or rows2), '在 ob_header.model_name 與 ob_articles.art 都找不到含「1609」的')
    else:
        ck('副本有 ob_header 表', False, '沒有 ob_header(這可能不是 IE 的庫)')
    # 缺 MP 狀態
    if 'ie_process' in tcp and 'ob_header' in tcp:
        miss = missing_mp(cp)
        res['missing_mp'] = {k: (len(v) if isinstance(v, list) else v) for k, v in miss.items()}
        out.write('   缺 MP 的款(依序:全部版本 / 僅鎖定版):\n')
        for k in ('all', 'locked'):
            m = miss[k]
            out.write('     [%s] 完全沒有工序明細=%d 款;有明細但缺某一段(沒有該段任何一列)=%d 款;有該段但人數合計為 0 或空=%d 款;合計缺 MP=%d 款\n'
                      % ('全部版本' if k == 'all' else '僅鎖定版', len(m['nodetail']), len(m['noseg']), len(m['zero']), len(m['any'])))
        out.write('   (Jim 說 26 款:請對上面「合計缺 MP」哪一個數字等於 26,那就是 Jim 的算法)\n')
        res['missing_names'] = {k: miss[k]['any'] for k in ('all', 'locked')}
    open(a.out, 'w', encoding='utf-8-sig').write(out.getvalue())
    json.dump(res, open(a.json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(out.getvalue())
    return 0 if ok_all else 1


SEGS = ('cutting', 'stitching', 'assembly', 'stf')


def missing_mp(c):
    """每個鞋型(model_name,可能有多個 header)各段有沒有工序明細、人數合計是不是 0。"""
    res = {}
    for key, locked in (('all', False), ('locked', True)):
        ie_cols = [r[1] for r in c.execute('pragma table_info(ie_process)')]
        opcol = 'actual_operators' if 'actual_operators' in ie_cols else None
        q = ('select h.model_name, p.segment, count(*), coalesce(sum(%s),0) from ob_header h '
             'left join ie_process p on p.header_id=h.id %s group by h.model_name, p.segment')
        join_lock = ''
        if locked and 'ie_stage' in [r[0] for r in c.execute("select name from sqlite_master where type='table'")]:
            join_lock = 'and p.stage_id in (select id from ie_stage where coalesce(is_approved,0)=1)'
        rows = c.execute(q % (opcol or '0', join_lock)).fetchall()
        per = {}
        for name, seg, n, s in rows:
            d = per.setdefault(name, {})
            if seg:
                d[seg] = (n, s)
        nodetail, noseg, zero = [], [], []
        for name, d in per.items():
            real = {k: v for k, v in d.items() if v[0]}
            if not real:
                nodetail.append(name)
                continue
            lack = [s for s in SEGS if s not in real]
            if lack:
                noseg.append('%s(缺:%s)' % (name, '/'.join(lack)))
                continue
            zs = [s for s in SEGS if not (real[s][1] or 0) > 0]
            if zs:
                zero.append('%s(人數0:%s)' % (name, '/'.join(zs)))
        res[key] = {'nodetail': sorted(nodetail), 'noseg': sorted(noseg), 'zero': sorted(zero),
                    'any': sorted(set(nodetail) | set(x.split('(')[0] for x in noseg) | set(x.split('(')[0] for x in zero))}
    return res


def cmd_inspect(a):
    c = sqlite3.connect(a.copy)
    out = io.StringIO()
    ts = tables(c)
    out.write('== 帳號清單(sys_users;不讀密碼雜湊)\n')
    if 'sys_users' in ts:
        cols = [r[1] for r in c.execute('pragma table_info(sys_users)') if not re.search(r'pass|hash|secret|token', r[1], re.I)]
        out.write(' | '.join(cols) + '\n')
        for r in c.execute('select %s from sys_users order by id' % ','.join('"%s"' % x for x in cols)):
            out.write(' | '.join('' if v is None else str(v) for v in r) + '\n')
    else:
        out.write('(沒有 sys_users 表)\n')
    out.write('\n== 最近 30 天登入記錄\n')
    login_tbl = [t for t in ts if re.search(r'login|session|audit|access', t, re.I)]
    if login_tbl:
        out.write('找到可能的登入記錄表: %s\n' % login_tbl)
    else:
        out.write('舊版程式(9c1e8e6)沒有「登入記錄」資料表,庫裡查不到誰在何時登入。\n'
                  '改用「誰動過資料」當替代(只代表有改資料的人,只看過沒改的人不會出現):\n')
    for tbl, who, when, label in (('ie_edit_log', 'user', 'created_at', 'IE 欄位修改'), ('ie_review', 'submitted_by', 'submitted_at', '送審'),
                                   ('ie_review', 'reviewed_by', 'reviewed_at', '審核')):
        if tbl in ts and who in [r[1] for r in c.execute('pragma table_info("%s")' % tbl)]:
            rows = c.execute('select %s, count(*), min(%s), max(%s) from "%s" where %s >= date("now","-30 day") group by %s order by 2 desc' % (who, when, when, tbl, when, who)).fetchall()
            out.write('-- %s(%s.%s,近 30 天): %s\n' % (label, tbl, who, '無' if not rows else ''))
            for r in rows:
                out.write('   %s | %d 筆 | 最早 %s | 最後 %s\n' % r)
    if 'change_log' in ts:
        r = c.execute('select count(*), max(changed_at) from change_log where changed_at >= date("now","-30 day")').fetchone()
        out.write('-- change_log(沒有使用者欄)近 30 天 %d 筆,最後一筆 %s\n' % r)
    if 'missing' in a.__dict__ and a.missing:
        pass
    # 缺 MP 名單
    if 'ie_process' in ts and 'ob_header' in ts:
        m = missing_mp(c)
        out.write('\n== 缺 MP 的款名單(只列款名)\n')
        for k, title in (('all', '全部版本'), ('locked', '僅鎖定版')):
            out.write('[%s] 完全沒有工序明細(%d): %s\n' % (title, len(m[k]['nodetail']), '、'.join(m[k]['nodetail'][:60])))
            out.write('[%s] 有明細但整段沒有(%d): %s\n' % (title, len(m[k]['noseg']), '、'.join(m[k]['noseg'][:60])))
            out.write('[%s] 有該段但人數 0 或空(%d): %s\n' % (title, len(m[k]['zero']), '、'.join(m[k]['zero'][:60])))
    open(a.out, 'w', encoding='utf-8-sig').write(out.getvalue())
    print(out.getvalue())
    return 0


def cmd_hash(a):
    lines = []
    for p in a.paths:
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for blk in iter(lambda: f.read(1 << 20), b''):
                h.update(blk)
        lines.append('%s  %s' % (h.hexdigest(), os.path.basename(p)))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest='cmd')
    b = sp.add_parser('backup'); b.add_argument('--src', required=True); b.add_argument('--dst', required=True)
    v = sp.add_parser('verify'); v.add_argument('--src', required=True); v.add_argument('--copy', required=True)
    v.add_argument('--out', required=True); v.add_argument('--json', required=True)
    v.add_argument('--expect-models', type=int, default=100); v.add_argument('--recopy', action='store_true')
    i = sp.add_parser('inspect'); i.add_argument('--copy', required=True); i.add_argument('--out', required=True)
    h = sp.add_parser('hash'); h.add_argument('--out', required=True); h.add_argument('paths', nargs='+')
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help(); return 2
    try:
        return {'backup': cmd_backup, 'verify': cmd_verify, 'inspect': cmd_inspect, 'hash': cmd_hash}[a.cmd](a)
    except sqlite3.Error as e:
        print('資料庫錯誤: %s' % e)
        return 2


if __name__ == '__main__':
    sys.exit(main())
