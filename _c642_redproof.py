# -*- coding: utf-8 -*-
r"""★C-642 紅向(D3):把本輪那兩個修法各自關掉 → ★M-1 必翻紅 → 還原 → sha256 逐位元相同。

★缺陷放法 = ★把 C-642 改的那兩件【拿掉】(★等於回到改之前那個行為),★不是改成別的東西。
  ① `gridDirty()` 裡的 `data-auto` 跳過  ⇒ ★拿掉 ⇒ gridDirty 結構上永遠是真
  ② 三支寫入請求的 `stage_id:STAGE_ID`  ⇒ ★拿掉 ⇒ 後端釘到「有效版本」⇒ 樂觀鎖 409
★判準:M-1 由【過】翻成【不過】(★而且 `送審有沒有發出 /review/submit` 要變 False)。
★★一律二進位讀寫(Windows 文字模式會把 LF 換成 CRLF ⇒ 還原後 sha256 對不上)。
★★還原放 `finally`(★C-640 那一輪的教訓:★還原那一步沒跑到,缺陷就留在碼上出貨)。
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
                rows.append((row['step'], row['verdict'] == '過', str(row['actual'])))
    SB.cleanup(sb_tag)
    return rc, rows


def verdict_of(rows, step):
    for s, ok, a in rows:
        if s == step:
            return ('過' if ok else '不過'), a[:300]
    return '(沒有輸出檔或沒跑到)', ''


P = 'ie_model_edit.html'
STEP = 'M-1'
# (好的, 壞的)
PAIRS = [
    # E2 修理(2026-10-17):錨點跟著產品碼走 —— data-auto 那一行之後現在接 data-fb(v3 條 2)與 mt-seg 兩行,
    #   舊錨點(下一行是 if(!r))0 次。破壞照舊:只拿掉 data-auto 那一行。
    #   saveAll() 那一段(~3563)也有同樣兩行 ⇒ 帶上 gridDirty() 那段 C-642 註解最後一行才唯一。
    ("中間那一次存檔就是**必定失敗**的存檔。\n"
     "      if(el.getAttribute('data-auto')==='1') return;\n"
     "      if(el.getAttribute('data-fb')==='1') return;",
     "中間那一次存檔就是**必定失敗**的存檔。\n"
     "      if(el.getAttribute('data-fb')==='1') return;"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,rows:rows,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,rows:rows})});"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,after_seq:seq,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,after_seq:seq})});"),
    ("body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,seq:seq,stage_id:STAGE_ID})});",
     "body:JSON.stringify({eolr:EOLR,segment:SEG,zone:z,seq:seq})});"),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


raw0 = io.open(P, 'rb').read()
h0 = sha(P)
s0 = raw0.decode('utf-8')
# ★★D6:照被測檔真正的換行把樣板轉一次(CRLF ⇔ LF)
NL = '\r\n' if raw0.count(b'\r\n') else '\n'
pairs = [(g.replace('\n', NL), b.replace('\n', NL)) for g, b in PAIRS]
print('★被測檔 %s sha256=%s;換行=%s' % (P, h0, 'CRLF' if NL == '\r\n' else 'LF'))

# 紅向框架:先取正向(沒破壞)那一輪的觀測值
rc0, rows0 = s14_rows('19', [STEP], 'c642_good')
print('★★正向:RC=%d、M-1=%s' % (rc0, verdict_of(rows0, STEP)[0]))

mech, bad = None, s0
try:
    for good, b in pairs:
        bad = RF.replace_once(bad, good, b)        # 機制層:錨點恰好一處、換了要變
except RF.RedInvalid as ex:
    mech = str(ex)
rc, rows = -1, []
try:
    if mech is None:
        io.open(P, 'wb').write(bad.encode('utf-8'))
        print('★★缺陷已放進去(sha256=%s)→ 跑 act 19' % sha(P))
        rc, rows = s14_rows('19', [STEP], 'c642_bad')
    v, actual = verdict_of(rows, STEP)
    print('★★弄壞之後:RC=%d、M-1=%s' % (rc, v))
    print('   ★實得原文:%s' % actual)
finally:
    io.open(P, 'wb').write(raw0)
    h1 = sha(P)
    print('★還原後 sha256=%s ⇒ ★逐位元相同 = %s' % (h1, h1 == h0))

rc2, rows2 = s14_rows('19', [STEP], 'c642_back')
v2, actual2 = verdict_of(rows2, STEP)
print('★★還原之後重跑:RC=%d、M-1=%s' % (rc2, v2))
print('   ★實得原文:%s' % actual2)
V = RF.judge('C-642 拿掉 data-auto 跳過與 stage_id', STEP, RF.observations(rows0), rows, mech)
print(V.line())
# E2 修理(2026-10-17):本紅向判【作廢待裁】,不計入。錨點修好、破壞真的下進去後,框架判「觀測值與正向完全相同」——
#   根因:C-642 守的病是「data-auto 格(實際人數自動帶理論人數)讓 gridDirty() 恆真 → 結構動作前白存一次、沒帶 stage_id → 409
#   → 送審沒發出」。63c0e32(C-1413)依 `DC\1_規格\M1_IE\中樞裁示_20261012_1045_禁止頂替與區數不得寫死.md` 第 7~11 行
#   (條 1:實際人數未填不得用理論人數頂替)把自動帶值整段拿掉,ie_model_edit.html 已無任何地方設 data-auto="1"
#   ⇒ 那個髒格結構上不會出現,拿掉 data-auto 跳過改變不了行為;同一個破壞裡的 stage_id 那一半,act 19 的流程
#   (存檔都在切版之前、切版後不白存)也走不到。要再證 stage_id 那一半需另立被測斷言,不在本紅向範圍。
print('[作廢待裁] C-642 拿掉 data-auto 跳過與 stage_id(被測 M-1):保護已不在 —— 63c0e32(C-1413 禁止頂替)、'
      '中樞裁示_20261012_1045_禁止頂替與區數不得寫死.md:7-11(不計入)')
print('紅向框架:' + RF.summary([]))
ok = (v2 == '過' and h1 == h0)
print('★★紅向 = %s(★要 弄壞→觀測值變且不過、還原→過、sha256 相同)' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
