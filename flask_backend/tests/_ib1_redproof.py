# -*- coding: utf-8 -*-
r"""I-B1 紅向實證 —— Jim 2026-08-06 指定的三條，**實體抽掉修復再跑**。

| # | 抽掉什麼 | 預期轉紅 |
|---|---|---|
| ① | **整個語言表**（`atlas_i18n.js` 移走 → app.py fail-safe 空殼接手）| `V-0a`／`V-0c`／`V-1z` |
| ②a | `t()` 的語言分派（永遠取 zh）＝ **靜態字切 vi 仍顯示中文** | `V-1v`／`V-1x`／`V-2` |
| ②b | `dyn()` 的語言分派（永遠降級）＝ **資料來的名稱切 vi 仍顯示中文** | `V-3a`／`V-6a`／`V-7a` |
| ③ | `setLang()` 的 `localStorage.setItem` ＝ **重整後語言不持久** | `V-8a`／`V-8b` |

★**② 為什麼是兩條而不是一條（本檔第一版踩到，據實記入方法學／R8）**：
  第一版把 `V-3a`（分區名）列進「抽掉 `t()`」的預期紅，結果它**沒有轉紅** ——
  因為分區名走的是 `zone()`→`dyn()`，**與 `t()` 是兩條路**。
  這不是實作錯，是**預期寫錯**：「切 vi 仍顯示中文」這個缺陷有**兩個發生地點**，
  只抽一條就宣稱證完，等於 R25「按點名掃」那個形狀 —— **修一處 ≠ 修好那一類**。
  ∴ 拆成 ②a／②b，兩條路各抽一次。

★**還原方式**：把**動手前讀進記憶體的原始位元**寫回去，並 `sha256` 逐位元複驗。
  **不用 `git checkout --`** —— 它會把檔案倒回 HEAD 的版本，而本輪的修改**還沒 commit**
  （交接單 ⑦ 記過這一次踩坑）。

★**判準是「指名的那幾條真的轉紅」**，不是「exit code 非 0」——
  後者只要任何一條紅就成立，證明不了「是這個修復在撐著」。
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
I18N = os.path.join(ROOT, 'atlas_i18n.js')
TEST = os.path.join(HERE, 'test_ib1_multilang.py')
MOVED = I18N + '.redproof_moved'
R = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF                     # noqa: E402  紅向框架(工單 20261017 第十六項第 1 件)
VERDICTS = []
BASE_OUT = ['']


def rows_of(out, ids):
    """紅向框架行為層:驗收檔被測斷言(id 恰好相符)的 [(id, ok, 該斷言印出的實得)]。"""
    res = []
    for line in (out or '').splitlines():
        m = re.match(r'\s*\[(綠|紅)\]\s*(P-?\d\w*|V-\w+)\s*(.*)$', line)
        if m and m.group(2) in ids:
            res.append((m.group(2), m.group(1) == '綠', m.group(3).split('<-', 1)[-1].strip()))
    return res


def ck(n, ok, d=''):
    R.append((n, bool(ok)))
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % d) if d else ''))
    return bool(ok)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def run_test():
    """跑 I-B1 驗收，回 (exit_code, 紅掉的斷言代號集合)。"""
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    # ★紅向修理隊 E1:截圖預設落暫存區(驗收檔沒設 SMARTPN_TEST_OUT 時會寫資料中心)
    env.setdefault('SMARTPN_TEST_OUT', os.path.join(os.environ.get('TEMP', '.'), 'ib1_redproof_out'))
    p = subprocess.run([sys.executable, TEST], cwd=ROOT, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       encoding='utf-8', errors='replace', timeout=900)
    reds = set()
    for line in p.stdout.splitlines():
        m = re.match(r'\s*\[紅\]\s*(P-?\d\w*|V-\w+)', line)
        if m:
            reds.add(m.group(1))
    return p.returncode, reds, p.stdout


def phase(title, mutate, restore, expect):
    print('\n' + '-' * 92)
    print(title)
    print('-' * 92)
    base = RF.observations(rows_of(BASE_OUT[0], expect['reds']))
    try:
        mutate()                                  # 機制層:錨點恰好一處、換了要變(否則丟 RedInvalid)
    except RF.RedInvalid as ex:
        VERDICTS.append(RF.judge(title, expect['reds'], base, [], str(ex)))
        ck('%s ★★指名的斷言**真的轉紅**' % expect['tag'], False, '機制層:%s' % ex)
        return set()
    try:
        rc, reds, out = run_test()
    finally:
        restore()
    VERDICTS.append(RF.judge(title, expect['reds'], base, rows_of(out, expect['reds'])))
    ck('%s 抽掉後 exit code 非 0（實得 %d）' % (expect['tag'], rc), rc != 0, 'exit=%d' % rc)
    miss = [k for k in expect['reds'] if k not in reds]
    ck('%s ★★指名的斷言**真的轉紅**：%s' % (expect['tag'], '／'.join(expect['reds'])),
       not miss, '實得紅 %s；漏 %s' % (sorted(reds), miss or '無'))
    return reds


def main():
    orig = open(I18N, 'rb').read()
    h0 = sha(orig)
    print('=' * 92)
    print('I-B1 紅向實證（三條，實體抽掉再跑）')
    print('=' * 92)
    print('原始 atlas_i18n.js  %d bytes  sha256=%s' % (len(orig), h0))

    # ── 先證「不動任何東西時是綠的」（否則下面三條可能本來就紅）────────────
    print('\n' + '-' * 92)
    print('B-0 前提自證：什麼都不動時 I-B1 驗收是綠的')
    print('-' * 92)
    rc0, reds0, BASE_OUT[0] = run_test()
    ck('B-0 未動任何東西 → exit 0 且零紅', rc0 == 0 and not reds0,
       'exit=%d 紅=%s' % (rc0, sorted(reds0)))

    # ── ① 移除語言表 ─────────────────────────────────────────────────────
    def m1():
        os.replace(I18N, MOVED)
        if os.path.exists(I18N) or not os.path.exists(MOVED):
            raise RF.RedInvalid('atlas_i18n.js 沒真的移走')
        print('   [動手] atlas_i18n.js → 移走（app.py 的 fail-safe 空殼接手）')

    def r1():
        os.replace(MOVED, I18N)

    phase('紅向① 移除語言表 —— 整個 `atlas_i18n.js` 移走', m1, r1,
          {'tag': '紅向①', 'reds': ['V-0a', 'V-0c', 'V-1z']})
    ck('紅向① 還原後 sha256 逐位元相同', sha(open(I18N, 'rb').read()) == h0, h0[:16] + '…')

    # ── ② 切 vi 仍顯示中文 ───────────────────────────────────────────────
    OLD2 = "    var v = e[lang()];"
    NEW2 = "    var v = e['zh'];   /* REDPROOF-2 */"

    def m2():
        b = open(I18N, 'rb').read().decode('utf-8')
        open(I18N, 'wb').write(RF.replace_once(b, OLD2, NEW2).encode('utf-8'))
        print('   [動手] t() 的語言分派拿掉 → 永遠回中文')

    def r2():
        open(I18N, 'wb').write(orig)

    phase('紅向②a 靜態字切 vi 仍顯示中文 —— `t()` 永遠取 zh', m2, r2,
          {'tag': '紅向②a', 'reds': ['V-1v', 'V-1x', 'V-2']})
    ck('紅向②a 還原後 sha256 逐位元相同', sha(open(I18N, 'rb').read()) == h0, h0[:16] + '…')

    # ── ②b 資料來的名稱（分區名／工序名／機種名）切 vi 仍顯示中文 ─────────
    OLD2B = "    if (v !== '') return { text: v, fb: false, lang: l };"
    NEW2B = "    if (false) return { text: v, fb: false, lang: l };   /* REDPROOF-2B */"

    def m2b():
        b = open(I18N, 'rb').read().decode('utf-8')
        open(I18N, 'wb').write(RF.replace_once(b, OLD2B, NEW2B).encode('utf-8'))
        print('   [動手] dyn() 的語言分派拿掉 → 分區名／工序名／機種名一律退回中文')

    phase('紅向②b 資料來的名稱切 vi 仍顯示中文 —— `dyn()` 永遠降級', m2b, r2,
          {'tag': '紅向②b', 'reds': ['V-3a', 'V-6a', 'V-7a']})
    ck('紅向②b 還原後 sha256 逐位元相同', sha(open(I18N, 'rb').read()) == h0, h0[:16] + '…')

    # ── ③ 重整後語言不持久 ───────────────────────────────────────────────
    OLD3 = "    try { window.localStorage.setItem(STORE_KEY, n); API.persisted = true; }"
    NEW3 = "    try { API.persisted = true; }   /* REDPROOF-3 */"

    def m3():
        b = open(I18N, 'rb').read().decode('utf-8')
        open(I18N, 'wb').write(RF.replace_once(b, OLD3, NEW3).encode('utf-8'))
        print('   [動手] setLang() 的 localStorage 寫入拿掉 → 重整就跳回中文')

    phase('紅向③ 重整後語言未持久 —— 拿掉 `localStorage.setItem`', m3, r2,
          {'tag': '紅向③', 'reds': ['V-8a', 'V-8b']})
    ck('紅向③ 還原後 sha256 逐位元相同', sha(open(I18N, 'rb').read()) == h0, h0[:16] + '…')

    # ── ④（隊列 5b）後端錯誤句代碼化被抽掉 → 錯誤訊息退回中文 ─────────────
    DB = os.path.join(FB, 'database.py')
    db_orig = open(DB, 'rb').read()
    hdb = sha(db_orig)
    OLD4 = "    k = getattr(ex, 'key', None)"
    NEW4 = "    k = None   # REDPROOF-4"

    def m4():
        b = open(DB, 'rb').read().decode('utf-8')
        open(DB, 'wb').write(RF.replace_once(b, OLD4, NEW4).encode('utf-8'))
        print('   [動手] err_payload() 不再帶出 error_key → 錯誤句退回後端中文原文')

    def r4():
        open(DB, 'wb').write(db_orig)

    phase('紅向④（5b）後端錯誤句沒有代碼 —— 越文版看到中文錯誤句', m4, r4,
          {'tag': '紅向④', 'reds': ['V-10c', 'V-10d']})
    ck('紅向④ 還原後 database.py sha256 逐位元相同',
       sha(open(DB, 'rb').read()) == hdb, hdb[:16] + '…')

    g = sum(1 for _, o in R if o)
    b = len(R) - g
    print('\n' + '=' * 92)
    print('I-B1 紅向實證： %d 綠 / %d 紅' % (g, b))
    for n, o in R:
        if not o:
            print('   [紅] %s' % n)
    print('=' * 92)
    for v in VERDICTS:
        print(v.line())
    print('紅向框架:' + RF.summary(VERDICTS))
    return 0 if (b == 0 and all(v.counted for v in VERDICTS)) else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    finally:
        # ★保險：任何路徑離場都要確保原檔在位（移走沒放回去 ＝ 把產品碼弄壞了）
        if os.path.exists(MOVED) and not os.path.exists(I18N):
            os.replace(MOVED, I18N)
