# -*- coding: utf-8 -*-
"""★C-638 紅向(D3):把 `.zt thead th` 的 sticky 拿掉 → ★1-6 必翻紅 → 還原 → sha256 逐位元相同。

★★為什麼要跑這一條:★1-6 這一輪是【第一次量到】,★而一個從來不會紅的判準,
  ★綠了也不代表它在量東西(SKILL 八節 D3)。
"""
import hashlib, io, json, os, subprocess, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── 紅向框架(工單 20261017 第十六項第 1 件)共用:跑 s14_run 一幕、取被測步驟的觀測值 ──
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402
ORD = r'D:\smartpn-datacenter\DC\3_過程\劇本證據'
# ★量測站埠與證據日期改由環境帶(預設 5153 / rfE_<tag>):不撞別人的 5141、不覆蓋 20260815 那份舊證據,
#   而且每輪先刪自己的輸出檔 ⇒ 沒跑出來就是「取不到」,不會讀到上一輪留下的舊檔。
RF_PORT = os.environ.get('SIM7_PORT', '5153')


def s14_rows(act, steps, tag):
    """跑 `s14_run.py --act <act>`,回 (rc, [(step, ok, actual)]);actual = 該步驟的畫面/庫實得(產品行為)。
    ★E2 修理(2026-10-17):改走 tools/_sim7_sandbox.py —— 原本直接跑 s14_run.py,證據 JSON / 劇本結果 / 截圖
      全寫進資料中心(sim7_env.E.DC 寫死),隔離庫落在共用 %TEMP%。沙箱把三者都導到本次暫存目錄,跑完刪掉。"""
    import _sim7_sandbox as SB
    sb_tag = 'rf_%s' % tag
    rc, data, _db, tail = SB.run_s14(act, sb_tag, RF_PORT)
    rows = []
    if data is None:
        print('   (s14_run 沒寫出證據檔 rc=%s;輸出末段)%s' % (rc, tail[-600:]))
    else:
        for row in data:
            if row['step'] in steps and row.get('act') != '一':
                a = str(row['actual'])
                # ★觀測值 = 判準真正吃的量(真表逐列位移);道數 / 點擊次數這類每輪會飄的前置量不進觀測值,
                #   否則「插入 24 次 vs 25 次」的雜訊會被框架當成「破壞改變了行為」(第二輪實得:三跑兩跑因此假有效)。
                k = a.find('★表頭逐列位移')
                rows.append((row['step'], row['verdict'] == '過', a[k:] if k >= 0 else a))
    SB.cleanup(sb_tag)
    return rc, rows


def verdict_of(rows, step):
    for s, ok, a in rows:
        if s == step:
            return ('過' if ok else '不過'), a[:300]
    return '(沒有輸出檔或沒跑到)', ''


P = 'ie_model_edit.html'
GOOD = '.zt thead th{position:sticky;top:0;z-index:5}'
# ★★缺陷要挑對:★只把 position 改 static ★不夠 —— ★第一個 `th` 同時吃到
#   `.zt th.frz{position:sticky}`(凍結欄那一條)⇒ ★它還是黏著,★判準不會紅
#   (★實得:第一版紅向【沒紅】,★那是【缺陷沒放進去】,不是判準壞)。
#   ⇒ ★連 `top` 一起拿掉:★`top:auto` = ★不做垂直吸附。
# ★★2026-10-17 紅向修理第二輪:上面那個 BAD(static + top:auto)★已經不夠 ——
#   ★實得:放回缺陷那一輪 1-6 仍「過」,表頭逐列 0 px 不動。根因:量的是 hdr2 第一顆 th = `th.frz`,
#   ★它同時吃 `.zt th.frz{position:sticky}`(ie_model_edit.html:98)與更具體的
#   `.zt thead tr.hdr2 th{top:0}` / `tr.hdr1 + tr.hdr2 th{top:26px}`(:149、:153)⇒ top:auto 被蓋掉、照樣垂直黏住。
#   ⇒ ★用 !important 把整個 thead 的 sticky 拿掉(含 frz 那幾顆),★這才是「C-638 表頭凍結不見了」。
BAD = '.zt thead th{position:static!important;top:auto!important;z-index:5}'
STEP = '1-6'


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


# ★★一律用【二進位】讀寫:★文字模式在 Windows 會把換行從 LF 換成 CRLF ⇒
#   ★還原後 sha256 一定對不上(★實得:第一版還原後整份 2627 行都變了)。
s0b = io.open(P, 'rb').read()
s0 = s0b.decode('utf-8')
h0 = sha(P)
print('★還原前 sha256 %s' % h0)
rc1, rows1 = s14_rows('16', [STEP], 'c638_good')
v1, a1 = verdict_of(rows1, STEP)
print('★修好的狀態:1-6 = %s(應「過」);RC=%d' % (v1, rc1))
print('   實得:%s' % a1)

mech, rows2, rc2 = None, [], -1
try:
    bad_src = RF.replace_once(s0, GOOD, BAD)      # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech, bad_src = str(ex), None
if bad_src is not None:
    io.open(P, 'wb').write(bad_src.encode('utf-8'))
    try:
        rc2, rows2 = s14_rows('16', [STEP], 'c638_bad')
    finally:
        io.open(P, 'wb').write(s0b)
v2, a2 = verdict_of(rows2, STEP)
print('★放回缺陷(sticky → static):1-6 = %s(★應非「過」);RC=%d' % (v2, rc2))
print('   實得:%s' % a2)

h1 = sha(P)
print('★還原後 sha256 %s;★逐位元相同 = %s' % (h1, h1 == h0))
V = RF.judge('C-638 表頭 sticky → static', STEP, RF.observations(rows1), rows2, mech)
print(V.line())
print('紅向框架:' + RF.summary([V]))
ok = (v1 == '過' and V.counted and h1 == h0)
print('\n★★紅向 %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
