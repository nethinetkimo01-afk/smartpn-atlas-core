# -*- coding: utf-8 -*-
r"""往來 045 第二項(+ 044 第三項做法):DC 空間移走 —— 只【移動】,不刪、不複製。

目的地 D:\smartpn-datacenter\_待Jim刪除_20261024\(與 DC 同層),保留 DC 底下的原路徑結構;
每移一檔 append 一行進 _待Jim刪除_20261024\_清單.md(原路徑 / 大小 / 判準 / 移動時間)。

045 第二項第 2 節「移」(本工具做的):
  C1  __pycache__ 資料夾、*.pyc
  C2  *.tmp / *.bak / *.orig / *_before(含 *.py._c*_before)
  C3  9_待刪\ 底下不是今天建的(第一層每一項;今天建的或裡面有今天改過的檔 ⇒ 留)
  C4  <日期>_C<號>__ 快照(9_待刪 以外若也有)
  C6  空資料夾(其它類移完之後;第一層資料夾不動)
不碰(045 第二項第 3 節留 + 第 4 節列給 Jim 判 + 執行端照實擋下的):
  .git(本來就不在 DC 裡)、0_原始檔_Jim、1_規格、2_指令、.tmp.driveupload、.tmp.drivedownload、
  4_參考\_ARCHIVE\ 整棵(mirror 列給 Jim 判;其餘 044 二-3 列「要中樞再判」,045 沒改判)、3_過程\劇本證據、3_過程\截圖、_ARCHIVE\*.bundle、9_待刪\*.bundle、
  9_待刪\acc024_seg(往來 024 分段重活的跨段狀態,A-4 第 5 條)、
  5_產出\更新包\(★045 裁移,但實得它不只是副本:build_update_pack 的基準 MANIFEST、14 個「_自驗」證據夾 ⇒ 擋下交中樞裁)
3_過程\工具\ 只移 .pyc / _before,不移 .py(落在 C1 / C2 本來就只抓這兩種)。

分段(A-4 第 5 條;狀態存 DC\9_待刪\045_space_seg\,今天建的不會被自己移走):
  第 1 段 計畫+改前逐檔量 → 第 2~6 段 C1 / C2 / C3 / C4 / C6 → 第 7 段 改後逐檔量與對帳
  對帳:改前每一檔 = 改後同大小留在 DC,或 已移(目的地同大小);例外只准「本輪開始後才改過的檔」(心跳之類),逐檔列出。對不上 ⇒ exit 1。
用法:python tools\move_045_space.py run      (經 heavy.py 類 1)
     python tools\move_045_space.py plan     (只出計畫與數字,不移)
"""
import io
import json
import os
import re
import shutil
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\smartpn-datacenter'
DC = os.path.join(ROOT, 'DC')
DEST = os.path.join(ROOT, '_待Jim刪除_20261024')
LIST = os.path.join(DEST, '_清單.md')
SEG = os.path.join(DC, '9_待刪', '045_space_seg')
TODAY = time.strftime('%Y-%m-%d')

SKIP_TREES = [os.path.normcase(os.path.join(DC, p)) for p in (
    '0_原始檔_Jim', '1_規格', '2_指令', '.tmp.driveupload', '.tmp.drivedownload', '.git',
    r'4_參考\_ARCHIVE', r'3_過程\劇本證據', r'3_過程\截圖',
    r'9_待刪\acc024_seg', r'9_待刪\045_space_seg', r'5_產出\更新包')]
SNAP = re.compile(r'^\d{8}_C\d+__')
TMP_EXT = ('.tmp', '.bak', '.orig')


def skipped(p):
    q = os.path.normcase(p)
    if any(q == s or q.startswith(s + os.sep) for s in SKIP_TREES):
        return True
    rel = os.path.relpath(p, DC)
    if rel.lower().endswith('.bundle') and (rel.startswith('_ARCHIVE' + os.sep) or rel.startswith('9_待刪' + os.sep)):
        return True
    return False


def walk_sizes(base):
    out = {}
    for dp, dns, fns in os.walk(base):
        for f in fns:
            p = os.path.join(dp, f)
            try:
                st = os.stat(p)
                out[os.path.relpath(p, base)] = (st.st_size, st.st_mtime)
            except OSError:
                pass
    return out


def day(ts):
    return time.strftime('%Y-%m-%d', time.localtime(ts))


def plan():
    items = {'C1': [], 'C2': [], 'C3': [], 'C4': []}
    # C3:9_待刪 第一層
    td = os.path.join(DC, '9_待刪')
    for n in sorted(os.listdir(td)):
        p = os.path.join(td, n)
        if skipped(p):
            continue
        st = os.stat(p)
        keep = day(st.st_ctime) == TODAY or day(st.st_mtime) == TODAY
        if not keep and os.path.isdir(p):
            for dp, dns, fns in os.walk(p):
                if any(day(os.stat(os.path.join(dp, f)).st_mtime) == TODAY for f in fns):
                    keep = True
                    break
        if not keep:
            items['C3'].append(os.path.relpath(p, DC))
    c3 = set(items['C3'])
    for dp, dns, fns in os.walk(DC):
        if skipped(dp):
            dns[:] = []
            continue
        rel_dp = os.path.relpath(dp, DC)
        if rel_dp.split(os.sep)[0] == '9_待刪' and len(rel_dp.split(os.sep)) >= 2 and os.sep.join(rel_dp.split(os.sep)[:2]) in c3:
            dns[:] = []
            continue
        for d in list(dns):
            if d == '__pycache__' and not skipped(os.path.join(dp, d)):
                items['C1'].append(os.path.relpath(os.path.join(dp, d), DC))
                dns.remove(d)
        for f in fns:
            p = os.path.join(dp, f)
            if skipped(p):
                continue
            rel = os.path.relpath(p, DC)
            if rel in c3:
                continue
            fl = f.lower()
            if fl.endswith('.pyc'):
                items['C1'].append(rel)
            elif fl.endswith(TMP_EXT) or fl.endswith('_before'):
                items['C2'].append(rel)
            elif SNAP.match(f):
                items['C4'].append(rel)
    return items


def files_under(rel):
    p = os.path.join(DC, rel)
    if os.path.isfile(p):
        return [(rel, os.path.getsize(p))]
    out = []
    for dp, dns, fns in os.walk(p):
        for f in fns:
            q = os.path.join(dp, f)
            out.append((os.path.relpath(q, DC), os.path.getsize(q)))
    return out


RULE = {'C1': '045 二-2 / 044 二-2:__pycache__、*.pyc(機器產生)',
        'C2': '045 二-2 / 044 二-2:*.tmp *.bak *.orig *_before(暫存與改前備份)',
        'C3': '045 二-2 / 044 二-2:9_待刪 底下不是今天建的',
        'C4': '045 二-2 / 044 二-2:<日期>_C<號>__ 快照',
        'C6': '045 二-2 / 044 二-2:空資料夾'}


def list_append(lines):
    new = not os.path.exists(LIST)
    with io.open(LIST, 'a', encoding='utf-8') as f:
        if new:
            f.write('# 待 Jim 刪除 · 清單(往來 045 第二項;044 第三項做法)\n\n'
                    '> 每移一檔一行。原路徑 = 在 `D:\\smartpn-datacenter\\DC\\` 底下的路徑;要撤回照原路徑搬回去。只加不改。\n\n'
                    '| 原路徑 | 大小(bytes) | 判準 | 移動時間 |\n|---|---:|---|---|\n')
        f.writelines(lines)


def move_items(cat, rels, moved):
    lines, n, b = [], 0, 0
    for rel in rels:
        src, dst = os.path.join(DC, rel), os.path.join(DEST, rel)
        if not os.path.exists(src):
            continue              # 前一輪已移(分段續跑)
        fl = files_under(rel)
        if os.path.exists(dst):
            print('[X] 目的地已有同名,不覆蓋:', dst)
            return None
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        now = time.strftime('%Y-%m-%d %H:%M:%S')
        for r, s in fl:
            lines.append('| `%s` | %d | %s | %s |\n' % (r, s, RULE[cat], now))
            moved[r] = s
            n += 1
            b += s
        if not fl:                # 空的 __pycache__ 之類
            lines.append('| `%s\\` | 0 | %s(空) | %s |\n' % (rel, RULE[cat], now))
        if len(lines) > 500:
            list_append(lines)
            lines = []
    list_append(lines)
    return n, b


def empty_dirs():
    out = []
    for dp, dns, fns in os.walk(DC, topdown=False):
        if skipped(dp) or os.path.normcase(dp) == os.path.normcase(DC):
            continue
        rel = os.path.relpath(dp, DC)
        if len(rel.split(os.sep)) < 2:
            continue              # 第一層資料夾不動
        try:
            if not os.listdir(dp):
                out.append(rel)
        except OSError:
            pass
    return out


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    os.makedirs(SEG, exist_ok=True)
    stp = os.path.join(SEG, 'state.json')
    st = json.load(open(stp, encoding='utf-8')) if os.path.exists(stp) else {}
    total = 7
    if 'plan' not in st:
        print('第 1 段 / 共 %d 段:計畫 + 改前逐檔量' % total, flush=True)
        t0 = time.time()
        before = walk_sizes(DC)
        dest_before = walk_sizes(DEST) if os.path.exists(DEST) else {}
        items = plan()
        st = {'start': t0, 'plan': items}
        json.dump({k: v[0] for k, v in before.items()}, open(os.path.join(SEG, 'before.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump({k: v[0] for k, v in dest_before.items()}, open(os.path.join(SEG, 'dest_before.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        st['before_bytes'] = sum(v[0] for v in before.values())
        st['before_files'] = len(before)
        st['dest_before_bytes'] = sum(v[0] for v in dest_before.values())
        json.dump(st, open(stp, 'w', encoding='utf-8'), ensure_ascii=False)
    items = st['plan']
    for c in ('C1', 'C2', 'C3', 'C4'):
        fl = [x for r in items[c] if os.path.exists(os.path.join(DC, r)) for x in files_under(r)]
        print('計畫 %s:%d 項 / %d 檔 / %.1f MB' % (c, len(items[c]), len(fl), sum(s for _, s in fl) / 1048576.0), flush=True)
    print('改前 DC:%d 檔 / %.1f MB' % (st['before_files'], st['before_bytes'] / 1048576.0), flush=True)
    if mode == 'plan':
        return 0
    mvp = os.path.join(SEG, 'moved.json')
    moved = json.load(open(mvp, encoding='utf-8')) if os.path.exists(mvp) else {}
    for k, c in enumerate(('C1', 'C2', 'C3', 'C4'), start=2):
        if st.get('done_' + c):
            print('第 %d 段 / 共 %d 段:%s 已做過,跳過' % (k, total, c), flush=True)
            continue
        print('第 %d 段 / 共 %d 段:移 %s' % (k, total, c), flush=True)
        r = move_items(c, items[c], moved)
        if r is None:
            json.dump(moved, open(mvp, 'w', encoding='utf-8'), ensure_ascii=False)
            return 1
        json.dump(moved, open(mvp, 'w', encoding='utf-8'), ensure_ascii=False)
        st['done_' + c] = r
        json.dump(st, open(stp, 'w', encoding='utf-8'), ensure_ascii=False)
        print('   %s 移了 %d 檔 / %.1f MB' % (c, r[0], r[1] / 1048576.0), flush=True)
    if not st.get('done_C6'):
        print('第 6 段 / 共 %d 段:空資料夾' % total, flush=True)
        eds = empty_dirs()
        lines, now = [], time.strftime('%Y-%m-%d %H:%M:%S')
        failed = []
        for rel in eds:
            try:
                os.rmdir(os.path.join(DC, rel))
            except OSError as e:
                failed.append([rel, repr(e)[:120]])      # 唯讀屬性 / 被同步程式抓住 ⇒ 不硬來,照實記「未移」
                continue
            os.makedirs(os.path.join(DEST, rel), exist_ok=True)
            lines.append('| `%s\\` | 0 | %s | %s |\n' % (rel, RULE['C6'], now))
        list_append(lines)
        st['done_C6'] = len(eds) - len(failed)
        st['C6_failed'] = failed
        print('   空資料夾移不動 %d 個:%s' % (len(failed), failed[:10]), flush=True)
        json.dump(st, open(stp, 'w', encoding='utf-8'), ensure_ascii=False)
        print('   空資料夾 %d 個' % len(eds), flush=True)
    print('第 7 段 / 共 %d 段:改後逐檔量與對帳' % total, flush=True)
    before = json.load(open(os.path.join(SEG, 'before.json'), encoding='utf-8'))
    after = walk_sizes(DC)
    dest_after = walk_sizes(DEST)
    dest_before = json.load(open(os.path.join(SEG, 'dest_before.json'), encoding='utf-8'))
    t0 = st['start']
    bad, changed_live, new_live = [], [], []
    for rel, s in before.items():
        if rel in moved:
            d = dest_after.get(rel)
            if d is None or d[0] != s:
                bad.append(('移了但目的地大小不同或不在', rel, s, d and d[0]))
        elif rel in after:
            if after[rel][0] != s:
                (changed_live if after[rel][1] >= t0 else bad).append(('大小變了', rel, s, after[rel][0]))
        else:
            bad.append(('不見了(沒移、也不在 DC)', rel, s, None))
    for rel, v in after.items():
        if rel not in before:
            (new_live if v[1] >= t0 else bad).append(('新出現', rel, None, v[0]))
    for rel in moved:
        if rel not in before:
            bad.append(('移了但改前沒量到', rel, None, moved[rel]))
    ab = sum(v[0] for v in after.values())
    db = sum(v[0] for v in dest_after.values())
    mb = sum(moved.values())
    res = {'改前DC_bytes': st['before_bytes'], '改前DC_檔數': st['before_files'], '改後DC_bytes': ab, '改後DC_檔數': len(after),
           'DC少了_bytes': st['before_bytes'] - ab, '移了_bytes': mb, '移了_檔數': len(moved),
           '待Jim刪除夾_bytes': db, '待Jim刪除夾_檔數': len(dest_after), '待Jim刪除夾改前_bytes': st['dest_before_bytes'],
           '空資料夾': st.get('done_C6'), '本輪開始後才變的檔': [x[1] for x in changed_live], '本輪開始後新出現的檔': [x[1] for x in new_live],
           '對不上': bad[:50], '對不上筆數': len(bad)}
    json.dump(res, open(os.path.join(SEG, 'result.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k not in ('對不上',)}, ensure_ascii=False, indent=1))
    if bad:
        print('[X] 對帳對不上 %d 筆(前 50 筆見 result.json)⇒ 停' % len(bad))
        return 1
    print('對帳過:改前每一檔都在(同大小)或已移到目的地(同大小)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
