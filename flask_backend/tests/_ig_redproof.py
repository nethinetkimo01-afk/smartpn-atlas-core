# -*- coding: utf-8 -*-
r"""I-G 三角色實測的**五條紅向**（Jim 2026-08-06 插隊令）——實體抽掉修復再跑。

| # | 抽掉什麼（產品碼，不是測試碼）| 預期轉紅 |
|---|---|---|
| ① | 唯讀渲染 `applyReadonly()` 的鎖定 → **唯讀能填** | `R-1b` |
| ② | `_require_model_assigned` 的守衛 → **editor 能改未分派的 Model** | `E-2a`／`E-2b` |
| ③ | `_require_editplus` 的守衛 → **繞過前端直打 API 能改** | `R-3a`／`R-3b` |
| ④ | `_model_locked_error` 的鎖 → **鎖定版可改** | `M-9a`／`M-9b` |
| ⑤ | `post_fields` 的動態清單 → **第 7 組 post 填不進去** | `E-5a`／`E-5b` |

★**判準是「指名的那幾條真的轉紅」**，不是 exit code 非 0 ——
  後者只要任何一條紅就成立，證明不了「是這個修復在撐著」。
★**還原用動手前讀進記憶體的原始位元**並 `sha256` 逐位元複驗，
  **不用 `git checkout --`**（它會倒回 HEAD，而本輪的修改可能還沒 commit）。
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
TEST = os.path.join(HERE, 'test_ig_three_roles.py')
APP = os.path.join(FB, 'app.py')
DB = os.path.join(FB, 'database.py')
EDIT = os.path.join(ROOT, 'ie_model_edit.html')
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
        m = re.match(r'\s*\[(綠|紅)\]\s*([MER]-[\w★-]+|P\d|Z-\d)\s*(.*)$', line)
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
    env.setdefault('SMARTPN_TEST_OUT', os.path.join(os.environ.get('TEMP', '.'), 'ig_redproof_out'))
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace', timeout=1800)
    reds = set()
    for line in p.stdout.splitlines():
        m = re.match(r'\s*\[紅\]\s*([MER]-[\w★-]+|P\d|Z-\d)', line)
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
        ck('%s 找得到要抽掉的那一段（命中 %d 次）' % (tag, body.count(old)), False, old[:60])
        try:
            RF.replace_once(body, old, new)
            _mech = '錨點檢查不一致'
        except RF.RedInvalid as ex:
            _mech = str(ex)
        VERDICTS.append(RF.judge(tag, expect, base, [], _mech))
        return
    open(path, 'wb').write(RF.replace_once(body, old, new).encode('utf-8'))   # 機制層
    print('   [動手] %s ← 抽掉守衛' % os.path.basename(path))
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
    print('I-G 三角色實測 · 五條紅向（實體抽掉產品碼再跑）')
    print('=' * 92)
    print('\n-- B-0 前提自證：什麼都不動時三角色實測是綠的 --')
    rc0, reds0 = run_test()
    BASE_OUT[0] = LAST_OUT[0]
    ck('B-0 未動任何東西 → exit 0 且零紅', rc0 == 0 and not reds0,
       'exit=%d 紅=%s' % (rc0, sorted(reds0)))

    phase('紅向①', EDIT,
          # ★E1 修:applyReadonly() 的早退已擴成四種唯讀(A5 加 PENDING、C-057 加 UNASSIGNED),
          #   拿掉的是同一道保護:唯讀帳號也走「可編輯」那條早退,格子不再 disabled。
          "  if(!READONLY && !LOCKED && !PENDING && !UNASSIGNED){",
          "  if(true){   /* REDPROOF-1 */",
          ['R-1b'], '唯讀能填 —— 抽掉 `applyReadonly()` 的鎖定')

    # ★抽在**函式本體**（單一入口），不抽在呼叫端：呼叫端有兩處，
    #   只抽一處就會變成「另一條路還擋著」——那是紅向沒抽乾淨，不是修復在撐（R25）。
    phase('紅向②', APP,
          # ★E1 修:簽章已加 what 參數(A-1:送審/撤回也走這道閘),錨點跟著改。
          "def _require_model_assigned(model_id, what='編輯'):",
          "def _require_model_assigned(model_id, what='編輯'):\n    return None   # REDPROOF-2 分派守衛抽掉\n\n\ndef _require_model_assigned_orig(model_id, what='編輯'):",
          ['E-2a', 'E-2b'], 'editor 能改未分派的 Model —— 抽掉 `_require_model_assigned`')

    phase('紅向③', APP,
          # ★E1 修:J-11(Jim 2026-08-12)後三個 Model 寫入口(ie_row PUT/POST、ie_rows POST)
          #   改掛 `_require_ie_editor`,`_require_editplus` 已不在這條路上 ⇒ 抽它才是抽到被測守衛。
          "def _require_ie_editor():",
          "def _require_ie_editor():\n    return None   # REDPROOF-3 唯讀守衛抽掉\n\n\ndef _require_ie_editor_orig():",
          ['R-3a', 'R-3b'], '繞過前端直打 API 能改 —— 抽掉 `_require_ie_editor`')

    phase('紅向④', DB,
          # ★E1 修:寫入口一律走 _staged=True 那一支(修正單 ⑥:鎖看【這一版】),
          #   非 staged 那段寫入口已不經過 ⇒ 鎖要抽在 staged 那一道。
          "            if not _sid or not _stage_lock_row(_c, model_id, _sid, eolr):",
          "            if True:   # REDPROOF-4 鎖抽掉",
          ['M-9a', 'M-9b'], '鎖定版可改 —— 抽掉 `_model_locked_error` 的鎖')

    phase('紅向⑤', DB,
          "        dyn_ops = zone_ops.get(z) or []",
          "        dyn_ops = []   # REDPROOF-5 動態 post 清單抽掉（退回固定六欄）",
          ['E-5a', 'E-5b'], '第 7 組 post 填不進去 —— 抽掉動態 `post_fields`')

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('I-G 五條紅向： %d 綠 / %d 紅' % (g, b))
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
