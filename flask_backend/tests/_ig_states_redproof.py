# -*- coding: utf-8 -*-
r"""I-G 隊列 6（十一種狀態 ＋ 三語截圖）的**六條紅向**——實體抽掉產品碼再跑。

| # | 抽掉什麼（產品碼，不是測試碼）| 預期轉紅 |
|---|---|---|
| ① | `showSkeleton()` 的骨架列 → **載入中變空白** | `S-01a` |
| ② | `applyReadonly()` 的鎖定 → **唯讀帳號能填、鎖定版能填** | `S-09`／`S-10b` |
| ③ | `setOffline()` 的橫幅切換 → **離線靜靜地不講** | `S-12` |
| ④ | `markBadFromError()` 的呼叫 → **錯了不指名是哪一格** | `S-05-2a` |
| ⑤ | `saveAll()` 的「存檔鈕轉 disabled ＋ 儲存中」 → **存檔中沒有回饋** | `S-06` |
| ⑥ | `atlas_i18n.js` 的 `t()` 永遠取 zh → **三語全退回中文** | `L-DIFF`／`E-DIFF`／`E-DIFF2` |

★**判準是「指名的那幾條真的轉紅」**，不是 exit code 非 0 ——
  後者只要任何一條紅就成立，證明不了「是這個東西在撐著」。
★**還原用動手前讀進記憶體的原始位元**並 `sha256` 逐位元複驗，
  **不用 `git checkout --`**（它會倒回 HEAD，而本輪的修改還沒 commit）。
★⑥ 只抽 `t()`（靜態字）不抽 `dyn()`（資料庫來的名稱）—— 兩條路不同，
  隊列 5 踩過一次：把走 `dyn()` 的斷言列進 `t()` 的預期紅，實跑沒紅。
"""
import hashlib
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.dirname(HERE)
ROOT = os.path.dirname(FB)
TEST = os.path.join(HERE, 'test_ig_states.py')
EDIT = os.path.join(ROOT, 'ie_model_edit.html')
I18N = os.path.join(ROOT, 'atlas_i18n.js')
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
BASE_OUT = ['']
LAST_OUT = ['']


def rows_of(out, ids):
    """紅向框架行為層:驗收檔被測斷言(id 恰好相符)的 [(id, ok, 該斷言印出的實得)]。"""
    res = []
    for line in (out or '').splitlines():
        m = re.match(r'\s*\[(綠|紅)\]\s*([SPLEZ]-[\w★-]+)\s*(.*)$', line)
        if m and m.group(2) in ids:
            res.append((m.group(2), m.group(1) == '綠', m.group(3).split('<-', 1)[-1].strip()))
    return res


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def run_test():
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    # ★紅向修理隊 E1:截圖預設落暫存區(驗收檔沒設 SMARTPN_TEST_OUT 時會寫資料中心)
    env.setdefault('SMARTPN_TEST_OUT', os.path.join(os.environ.get('TEMP', '.'), 'ig_states_redproof_out'))
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace', timeout=2400)
    reds = set()
    for line in p.stdout.splitlines():
        m = re.match(r'\s*\[紅\]\s*([SPLEZ]-[\w★-]+)', line)
        if m:
            reds.add(m.group(1))
    LAST_OUT[0] = p.stdout or ''
    return p.returncode, reds


def phase(tag, path, old, new, expect, why):
    print('\n' + '-' * 92)
    print('%s %s' % (tag, why))
    print('-' * 92)
    orig = open(path, 'rb').read()
    h0 = hashlib.sha256(orig).hexdigest()
    body = orig.decode('utf-8')
    if '\r\n' in body and '\r\n' not in old:   # ★E1:worktree 可能是 CRLF,多行錨點的行尾跟著檔案走
        old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    base = RF.observations(rows_of(BASE_OUT[0], expect))
    if body.count(old) != 1:
        ck('%s 找得到要抽掉的那一段（命中 %d 次，必須恰好 1）' % (tag, body.count(old)),
           False, old[:60])
        try:
            RF.replace_once(body, old, new)
            _mech = '錨點檢查不一致'
        except RF.RedInvalid as ex:
            _mech = str(ex)
        VERDICTS.append(RF.judge(tag, expect, base, [], _mech))
        return
    open(path, 'wb').write(RF.replace_once(body, old, new).encode('utf-8'))   # 機制層
    print('   [動手] %s ← 抽掉' % os.path.basename(path))
    try:
        rc, reds = run_test()
    finally:
        open(path, 'wb').write(orig)          # ★還原用記憶體裡的原始位元
    VERDICTS.append(RF.judge(tag, expect, base, rows_of(LAST_OUT[0], expect)))
    ck('%s 抽掉後 exit code 非 0（實得 %d）' % (tag, rc), rc != 0, 'exit=%d' % rc)
    miss = [k for k in expect if k not in reds]
    ck('%s ★★指名的斷言**真的轉紅**：%s' % (tag, '／'.join(expect)), not miss,
       '實得紅 %s；漏 %s' % (sorted(reds), miss or '無'))
    ck('%s 還原後 sha256 逐位元相同' % tag, sha(path) == h0, h0[:16] + '…')


def main():
    print('=' * 92)
    print('I-G 隊列 6 · 六條紅向（實體抽掉產品碼再跑）')
    print('=' * 92)
    print('\n-- B-0 前提自證：什麼都不動時十一種狀態是綠的 --')
    rc0, reds0 = run_test()
    BASE_OUT[0] = LAST_OUT[0]
    ck('B-0 未動任何東西 → exit 0 且零紅', rc0 == 0 and not reds0,
       'exit=%d 紅=%s' % (rc0, sorted(reds0)))

    phase('紅向①', EDIT,
          "Array(6).fill('<div class=\"skel\"></div>').join('')",
          "''  /* REDPROOF-S1 骨架列抽掉 */",
          ['S-01a'], '載入中變空白 —— 抽掉 `showSkeleton()` 的骨架列')

    phase('紅向②', EDIT,
          # ★E1 修:applyReadonly() 的早退已擴成四種唯讀(A5 加 PENDING、C-057 加 UNASSIGNED),
          #   拿掉的是同一道保護:唯讀/鎖定也走「可編輯」那條早退,格子不再 disabled。
          "  if(!READONLY && !LOCKED && !PENDING && !UNASSIGNED){",
          "  if(true){   /* REDPROOF-S2 唯讀渲染抽掉 */",
          ['S-09', 'S-10b'], '唯讀帳號能填、鎖定版也能填 —— 抽掉 `applyReadonly()` 的鎖定')

    phase('紅向③', EDIT,
          "  const b=$('offbar'); if(b) b.classList.toggle('on',!!on);",
          "  const b=$('offbar'); if(b) b.classList.toggle('on',false);"
          "   /* REDPROOF-S3 */",
          ['S-12'], '離線了卻靜靜地不講 —— 抽掉 `setOffline()` 的橫幅')

    phase('紅向④', EDIT,
          "    markBadFromError(e, shown);",
          "    /* REDPROOF-S4 指名到格抽掉 */;",
          ['S-05-2a'], '錯了不指名是哪一格 —— 抽掉 `markBadFromError()`')

    phase('紅向⑤', EDIT,
          "  if(sb){ sb.disabled=true; sb.textContent=AtlasI18n.t('btn.saving'); }",
          "  if(sb){ /* REDPROOF-S5 存檔中回饋抽掉 */ }",
          ['S-06'], '存檔中沒有任何回饋（使用者會連按）—— 抽掉存檔鈕的 disabled')

    phase('紅向⑥', I18N,
          "    var v = e[lang()];",
          "    var v = e['zh'];   /* REDPROOF-S6 三語全退回中文 */",
          ['L-DIFF', 'E-DIFF', 'E-DIFF2'],
          '三語全退回中文 —— 讓 `t()` 不看目前語言')

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('I-G 隊列 6 六條紅向： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    sys.exit(main())
