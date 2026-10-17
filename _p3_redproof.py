# -*- coding: utf-8 -*-
r"""P-3 紅向實證 —— **實體抽掉修復，看它真的轉紅**（HUB_PROTOCOL R6／稽核 A3）。

中樞的紅向指定逐字：**「讓該列以表頭形式重現 → 必紅」**。
本檔把三項修法各自實體還原成修之前的樣子，各跑一次 `test_p3_band_header.py`：

| 變異 | 抽掉的修復 | 必須轉紅 |
|---|---|---|
| `M1` | ①把「凍結區／主計算區」**放回表頭**（中樞指定的紅向）| `B-1`（表頭零命中）|
| `M2` | ②把凍結區表頭底色改回與主計算區相同 | `B-5`（底色分隔）|
| `M3` | ③把說明列的兩段說明拿掉 | `B-6`（說明列恰好一次）|

★**判準是「該條轉紅」，不是「整支非 0 就算」** —— 整支變紅可能是被別的東西弄壞的，
那樣的紅向證明不了斷言在守它該守的東西（R6：斷言若從未紅過，它可能根本沒在測東西）。
★**還原後 sha256 逐位元複驗**；讀寫一律 `newline=''`，
  否則會把 CRLF 悄悄換成 LF，而 `git diff` 因 index 存 LF **完全看不出來**（本 repo 踩過）。
"""
import hashlib
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF            # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
NL_T = '\n'
TARGET = os.path.join(ROOT, 'ie_model_edit.html')
TEST = os.path.join(ROOT, 'flask_backend', 'tests', 'test_p3_band_header.py')
R = []


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()


def read():
    with open(TARGET, 'r', encoding='utf-8', newline='') as f:
        return f.read()


def write(s):
    with open(TARGET, 'w', encoding='utf-8', newline='') as f:
        f.write(s)


# ══ 三個變異：(名稱, 原字串, 換成什麼, 必須轉紅的斷言前綴) ═══════════════════
MUT = [
    ('M1 ★中樞指定紅向：讓「凍結區／主計算區」以表頭形式重現',
     [("(nameCol? '<th class=\"frz frz-2\"></th>' : '')",
       "(nameCol? '<th class=\"frz frz-2\">'+esc(AtlasI18n.t('hdr.frozen'))+'</th>' : '')"),
      ("(mainN>0? '<th colspan=\"'+mainN+'\"></th>':'')",
       "(mainN>0? '<th colspan=\"'+mainN+'\">'+esc(AtlasI18n.t('hdr.main'))+'</th>':'')")],
     'B-1'),
    # E2 修理(2026-10-17):錨點跟著產品碼走。原錨點(名稱欄重排)在 C-1371(2026-10-10)改寫後 0 次;
    #   改寫後實跑「抽掉重排(cols=cols0)」→ B-5b 觀測值與正向完全相同(框架判無效):現行 cols0 本來就是
    #   材料|部件 相鄰,重排已是 no-op。守住「凍結區連續」的那道保護現在是 frzCls() 的 frz-m ——
    #   ie_model_edit.html 逐字「材料一起凍結(frz-m),不是只搬位置——只搬不凍會讓材料在橫捲時鑽到部件底下
    #   (P-3 原本要防的那個缺陷)」。∴ 破壞改下在 frz-m:材料不凍 → 凍結欄變成第 0、2 欄(不連續)。
    ('M4 ②的前提：把「材料一起凍結」(frz-m,C-1371 接手名稱欄重排)抽掉（凍結區又變成不連續的第 0、2 欄）',
     [("    if(n>=0 && i>=0 && i<n) return ' frz frz-m';",
       "    if(false) return ' frz frz-m';")],
     'B-5b'),
]
# E2 修理:以下兩個紅向【作廢待裁】,不計入、不再下破壞 —— 它們要拿掉的那道保護已被規格明文取代、產品碼已拿掉:
VOID = [
    ('M2 ②把凍結區表頭底色改回與主計算區相同（＝沒有底色分隔）', 'B-5',
     '底色分隔已不在:662bce9(C-1110)把 .zt thead tr.hdr2 th.frz 改成 #1C1C1E(與其餘表頭同色);'
     '規格 DC\\1_規格\\M1_IE\\10_SPEC.md:19294(47-2 條 1「表頭:黑底白字」)、:19368(47-6 C-1110 做了條 1 前半)'),
    ('M3 ③把說明列的兩段說明拿掉（＝說明文字整個消失）', 'B-6',
     '說明列已不在:c0e8608(C-947)bandsHtml()/renderLegend() 改回空;'
     '規格 DC\\1_規格\\M1_IE\\10_SPEC.md:1304(5-9-4 說明文字判準改白名單)、:19422(47-2 條 8「不得有說明文字」C-947 已做掉)'),
]


def run_test():
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace', timeout=900)
    return p.returncode, p.stdout or ''


def reds(out, prefix):
    """回傳輸出裡以 prefix 開頭且判紅的斷言名（逐行解析，不用整支 exit code 代替）。"""
    got = []
    for ln in out.splitlines():
        s = ln.strip()
        if s.startswith('[紅]'):
            name = s[3:].strip()
            if name.startswith(prefix):
                got.append(name.split('  <-')[0].strip())
    return got


def rows_of(out, fid):
    """紅向框架行為層:取被測斷言(id 以 fid 開頭,但不吃另一個更長的被測前綴,例 B-5 不吃 B-5b)
    的 [(fid, ok, (斷言 id, 該斷言印出的實得))]。"""
    longer = [m[2] for m in MUT if m[2] != fid and m[2].startswith(fid)]
    res = []
    for ln in out.splitlines():
        t = ln.strip()
        if t.startswith('[綠]') or t.startswith('[紅]'):
            body = t[3:].strip()
            sid = body.split(' ', 1)[0]
            if sid.startswith(fid) and not any(sid.startswith(o) for o in longer)                     and not sid.endswith(('-pre', '-diff', '-exit')):
                res.append((fid, t.startswith('[綠]'),
                            (sid, body.split('<-', 1)[1].strip() if '<-' in body else body)))
    return res


def main():
    print('=' * 96)
    print('P-3 紅向實證：實體抽掉三項修復，各驗它真的轉紅')
    print('=' * 96)
    base_sha = sha(TARGET)
    orig = read()
    global NL_T
    NL_T = '\r\n' if '\r\n' in orig else '\n'
    print('  基準 sha256 = %s（%d 位元組）' % (base_sha, len(orig.encode('utf-8'))))

    # 前提自證：沒動之前必須是全綠，否則後面的「轉紅」證明不了是變異造成的
    print('\n-- 前提自證：未變異時整支全綠 --')
    rc0, out0 = run_test()
    g0 = out0.count('[綠]')
    ck('R-0 前提自證：未變異時 exit 0（實得 %d 個綠）' % g0, rc0 == 0,
       '若這裡就不是 0，後面的紅證明不了任何事')
    if g0 < 10:   # E2:正向那一輪中斷(實得過一次只有 1 個綠)→ 把被測腳本的輸出印出來查原因,不重跑湊綠
        print('  [診斷] 正向那一輪被測腳本輸出(末 40 行):')
        for ln in out0.splitlines()[-40:]:
            print('    | ' + ln)

    for name, pairs, prefix in MUT:
        print('\n-- %s --' % name)
        s = orig
        hit = 0
        mech = None
        for old, new in pairs:
            old, new = old.replace('\n', NL_T), new.replace('\n', NL_T)   # E2:對齊檔案實際行尾
            try:
                s = RF.replace_once(s, old, new); hit += 1     # 機制層:錨點恰好一處、換了要變
            except RF.RedInvalid as ex:
                mech = mech or str(ex)
        ck('%s-pre 前提自證：%d/%d 處變異點在檔案裡真的找到並換掉'
           % (prefix, hit, len(pairs)), hit == len(pairs),
           '找不到就代表產品碼跟本紅向腳本已經脫節（比紅向失敗更嚴重）')
        if hit != len(pairs):
            VERDICTS.append(RF.judge(name, prefix, RF.observations(rows_of(out0, prefix)), [], mech))
            continue
        write(s)
        try:
            ck('%s-diff 前提自證：變異後檔案 sha256 真的不同' % prefix,
               sha(TARGET) != base_sha, '同 sha ＝ 根本沒改到')
            rc, out = run_test()
            got = reds(out, prefix)
            VERDICTS.append(RF.judge(name, prefix, RF.observations(rows_of(out0, prefix)), rows_of(out, prefix)))
            ck('%s ★★抽掉修復 → `%s*` 斷言**真的轉紅**（%d 條）' % (prefix, prefix, len(got)),
               len(got) > 0, ('轉紅：' + '／'.join(got[:6])) if got
                             else '★一條都沒紅 ＝ 該斷言沒在測它該測的東西')
            ck('%s-exit 整支 exit != 0' % prefix, rc != 0, '實得 exit %d' % rc)
        finally:
            write(orig)
    print('\n-- 還原複驗 --')
    ck('R-9 ★還原後 sha256 與基準**逐位元相同**', sha(TARGET) == base_sha,
       '基準 %s／現在 %s' % (base_sha[:16], sha(TARGET)[:16]))
    rc9, out9 = run_test()
    ck('R-9b 還原後整支回到 exit 0（%d 個綠）' % out9.count('[綠]'), rc9 == 0,
       '實得 exit %d' % rc9)

    g = sum(1 for _, ok in R if ok); b = len(R) - g
    print('\n' + '=' * 96)
    print('P-3 紅向結果：%d 綠 / %d 紅' % (g, b))
    for n, ok in R:
        if not ok:
            print('   [紅] %s' % n)
    print('=' * 96)
    for v in VERDICTS:
        print(v.line())
    for n, tgt, why in VOID:
        print('[作廢待裁] %s(被測 %s):%s(不計入)' % (n, tgt, why))
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
