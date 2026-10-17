# -*- coding: utf-8 -*-
r"""★C-643 紅向(D3):★送審記下【畫面上那一版】—— ★兩條路各弄壞一次,★M-4 都要翻紅。

★R1 前端不送 `stage_id`  ⇒ 後端退回「有效版本」⇒ ★記到最新那一版(草稿版)
★R2 後端收了但不用       ⇒ 同上 ——★這一條證的是【後端那一段真的在起作用】,
                            ★不是「前端送了就自然會對」
★★每一條:弄壞 → 跑 act 19 → M-4 必須【不過】→ ★還原(放 `finally`)→ sha256 逐位元相同。
★★D6 工具先驗:每個「好的樣板」命中必須 = 1,★不是 1 就先修工具,不動被測物。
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


STEP = 'M-4'
# E2 修理(2026-10-17):錨點跟著產品碼走 —— M049 之後送審多帶 eolr(前端 body 加 eolr:EOLR、後端多一個 eolr= 參數),
#   兩個舊錨點都 0 次。破壞照原意:R1 前端不送 stage_id(eolr 照送,只拿掉被測的那一個鍵)、R2 後端收了 stage_id 不用。
CASES = [
    ('R1 前端不送 stage_id', 'ie_model_edit.html',
     ("    const r=await api('/api/model/'+MODEL_ID+'/review/submit',{method:'POST',\n"
      "      body:JSON.stringify({stage_id:STAGE_ID, eolr:EOLR})});",
      "    const r=await api('/api/model/'+MODEL_ID+'/review/submit',{method:'POST',\n"
      "      body:JSON.stringify({eolr:EOLR})});")),
    ('R2 後端收了不用', 'flask_backend/app.py',
     ("    return _ie_write_result(db.submit_model_review(model_id, u.get('username', ''),\n"
      "                                                   stage_id=_stage_arg(d),\n"
      "                                                   eolr=d.get('eolr')))",
      "    return _ie_write_result(db.submit_model_review(model_id, u.get('username', ''),\n"
      "                                                   stage_id=None,\n"
      "                                                   eolr=d.get('eolr')))")),
]


def sha(p):
    return hashlib.sha256(io.open(p, 'rb').read()).hexdigest()


rc0, rows0 = s14_rows('19', [STEP], 'c643_good')
print('★★正向:RC=%d、M-4=%s' % (rc0, verdict_of(rows0, STEP)[0]))
BASE = RF.observations(rows0)
VERDICTS = []
allsame = True
for i, (name, path, (good, bad)) in enumerate(CASES):
    raw0 = io.open(path, 'rb').read()
    h0 = hashlib.sha256(raw0).hexdigest()
    s0 = raw0.decode('utf-8')
    NL = '\r\n' if raw0.count(b'\r\n') else '\n'
    g, b = good.replace('\n', NL), bad.replace('\n', NL)
    print('\n★★%s(%s;sha256=%s;換行=%s)' % (name, path, h0[:16], 'CRLF' if NL == '\r\n' else 'LF'))
    mech, rows = None, []
    try:
        broken = RF.replace_once(s0, g, b)          # 機制層:錨點恰好一處、換了要變
    except RF.RedInvalid as ex:
        mech, broken = str(ex), None
    try:
        if broken is not None:
            io.open(path, 'wb').write(broken.encode('utf-8'))
            rc, rows = s14_rows('19', [STEP], 'c643_r%d' % (i + 1))
            v, actual = verdict_of(rows, STEP)
            print('   ★弄壞之後:RC=%d、M-4=%s' % (rc, v))
            print('   ★實得原文:%s' % actual)
    finally:
        io.open(path, 'wb').write(raw0)
        same = sha(path) == h0
        print('   ★還原後 sha256 逐位元相同 = %s' % same)
    allsame &= same
    VERDICTS.append(RF.judge(name, STEP, BASE, rows, mech))

rc2, rows2 = s14_rows('19', [STEP], 'c643_back')
v2, actual2 = verdict_of(rows2, STEP)
print('\n★★還原之後重跑:RC=%d、M-4=%s' % (rc2, v2))
print('   ★實得原文:%s' % actual2)
for v in VERDICTS:
    print(v.line())
print('紅向框架:' + RF.summary(VERDICTS))
ok = allsame and v2 == '過' and all(v.counted for v in VERDICTS)
print('★★紅向 = %s' % ('PASS' if ok else 'FAIL'))
sys.exit(0 if ok else 1)
