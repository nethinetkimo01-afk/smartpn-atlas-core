#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_pack_naming.py — 出包命名規則驗收（Jim 令 2026-07-28：每個包唯一區別名，絕不同名覆蓋）

── TEST_DOCTRINE 三問自檢（寫下來才有人能反駁）────────────────────────
問一「側算基準從哪來？是不是系統自己算的翻版？」
  → **側算基準 ＝ Jim 訂的命名格式本身**（{日期}_{時間}_{短sha}），
    這是**系統之外的規格**，不是拿 build_129_pack 自己的輸出來比對自己。
    本檔用**獨立寫的 regex** 檢查格式，不呼叫被測程式的任何命名函式。
問二「若把功能改壞，它會不會變紅？」
  → 有兩條**真紅向**：①餵一個不符格式的名字，同一條 regex 必須判不符；
    ②模擬「目錄已存在」，必須產出**不同**的名字（若改成覆蓋行為，該斷言會紅）。
    ★不使用 abs(x-x) 這類同一數比自己的恆真斷言（DOCTRINE D1）。
問三「在驗規格對不對，還是系統自洽？」
  → 驗**規格**：名字是否符合 Jim 訂的格式、以及「絕不覆蓋」這條行為要求。
    不驗「build_129_pack 內部前後一致」。

★ 本檔**不實際出包**（不 fetch、不寫桌面）：只驗命名邏輯與不覆蓋保證。
  「出包流程仍可正常跑完」是**另一件事，本檔未驗**，不得據此宣稱。
"""
import ast
import io
import os
import re
import sys
import tempfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF  # noqa: E402

PASS = FAIL = 0
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)


def _verdict(v):
    VERDICTS.append(v)
    print('  ' + v.line())


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('[OK] %s　— %s' % (name, detail))
    else:
        FAIL += 1
        print('[XX] %s　— %s' % (name, detail))


# 獨立寫的格式判準（來自 Jim 的規格文字，不是從被測程式抄的）
FMT = re.compile(r'^deploy_129_(\d{8})_(\d{4}|\d{6})_([0-9a-f]{7,40}|nosha)$')

print('=' * 72)
print('test_pack_naming — 出包命名規則（每個包唯一區別名，絕不同名覆蓋）')
print('=' * 72)

SRC = 'build_129_pack.py'
src = open(SRC, encoding='utf-8').read()

# ── 前提：檔案語法沒被我改壞 ──────────────────────────────────
try:
    ast.parse(src)
    ok('前提-1 build_129_pack.py 語法可解析（改動沒把腳本弄壞）', True, 'ast.parse 通過')
except SyntaxError as e:
    ok('前提-1 build_129_pack.py 語法可解析', False, '%s' % e)
    print('\n語法已壞，後續不必再測'); sys.exit(1)

# ── 規格：default 不再寫死 deploy_129 / 不再用 FINAL ─────────────
ok('規格-1 argparse 的 default **不再**寫死 deploy_129 目錄名',
   "a.out or os.path.join(desktop(), 'deploy_129')" not in src,
   '舊寫法已移除')
# ★ 判準用「是否出現在**非註解行**」，不是「全檔是否出現」。
#   註解裡寫「deploy_129_FINAL 已停用」是**正確的文件**，不是違規使用。
#   （這是我第三次踩同一個坑：字串比對把文件當成程式碼。第一次是 text=True、
#     第二次是 DOCTRINE D1 的豁免，都已改成機械判準。）
#   收緊到 AST：只有**整個字串常數就等於** 'deploy_129_FINAL' 才算「拿它當目錄名用」。
#   長句子裡提到它（註解、--out 的說明文字）是**文件**，不是使用。
#   ★第 85 行那個 help 文字就是這種：句子裡提到「deploy_129_FINAL 已停用」——
#     用「整行含關鍵字」判會誤殺（我當場又踩了一次，已收緊）。
def final_used_as_path(source):
    """回傳把 'deploy_129_FINAL' 當成獨立字串常數（＝路徑名）使用的行號。"""
    return [n.lineno for n in ast.walk(ast.parse(source))
            if isinstance(n, ast.Constant) and n.value == 'deploy_129_FINAL']


_final_hits = final_used_as_path(src)
ok('規格-2 deploy_129_FINAL **未被當成目錄名使用**（AST：無此獨立字串常數）',
   _final_hits == [],
   '違規行號=%s；全檔含註解/說明共提及 %d 次（提及≠使用）'
   % (_final_hits, src.count('deploy_129_FINAL')))
# 紅向：同一支掃描器對「真的拿它當目錄名」必須抓到（證明不是恆綠）
_probe_bad = "import os\nout = os.path.join(desk, 'deploy_129_FINAL')\n"
_probe_doc = "import os\n# deploy_129_FINAL 已停用\nh = '每次重建新名（deploy_129_FINAL 已停用）'\n"
ok('規格-2紅向 ★同一支掃描器：真的當目錄名用 → 抓到；只是在句子裡提到 → 放行',
   final_used_as_path(_probe_bad) == [2] and final_used_as_path(_probe_doc) == [],
   '當路徑用抓到=%s（期望[2]）；只提及抓到=%s（期望[]）'
   % (final_used_as_path(_probe_bad), final_used_as_path(_probe_doc)))
# 紅向框架(壞輸入式):被測 = 規格-2 用的同一支掃描器;好輸入 = 真的 build_129_pack.py 原始碼、壞輸入 = 當目錄名用的探針
_base_scan = RF.observations([('規格-2', _final_hits == [], _final_hits)])
_bad_hits = final_used_as_path(_probe_bad)
_verdict(RF.judge('規格-2紅向:餵「真的當目錄名用」的程式碼', '規格-2', _base_scan, [('規格-2', _bad_hits == [], _bad_hits)]))
ok('規格-3 命名字串含日期_時間_短sha 三段',
   "'deploy_129_%s_%s'" in src and '%Y%m%d_%H%M' in src,
   '找到 strftime 格式與組名字串')

# ── 行為：撞名不覆蓋（讀 AST 確認有 os.path.exists 分支）──────────
ok('規格-4 有「目錄已存在就改名」的分支（不覆蓋既有包）',
   'if os.path.exists(out):' in src and '%Y%m%d_%H%M%S' in src,
   '撞名時改用含秒數的名稱')

# ── 用獨立 regex 驗名字格式（模擬產名，不呼叫被測程式）──────────
from datetime import datetime

tip = 'cea4a81'
n1 = 'deploy_129_%s_%s' % (datetime(2026, 7, 28, 14, 30).strftime('%Y%m%d_%H%M'), tip)
ok('格式-1 一般情況產出的名字符合規格：%s' % n1, bool(FMT.match(n1)), 'regex 判符')

n2 = 'deploy_129_%s_%s' % (datetime(2026, 7, 28, 14, 30, 59).strftime('%Y%m%d_%H%M%S'), tip)
ok('格式-2 撞名時的含秒數名字也符合規格：%s' % n2, bool(FMT.match(n2)), 'regex 判符')

ok('格式-3 ★兩個名字**不相同**（撞名時真的換了名，不是覆蓋）',
   n1 != n2, '%s ≠ %s' % (n1, n2))

# ── 紅向①：不符格式的名字，同一條 regex 必須判不符 ──────────────
BAD = ['deploy_129_FINAL', 'deploy_129', 'deploy_129_20260728_cea4a81',
       'deploy129_20260728_1430_cea4a81', 'deploy_129_2026_1430_cea4a81']
caught = [b for b in BAD if not FMT.match(b)]
ok('紅向①-1 ★五個不符格式的名字**全部判不符**（證明 regex 不是恆真）',
   len(caught) == len(BAD), '判不符 %d/%d：%s' % (len(caught), len(BAD), caught))
_verdict(RF.Verdict('紅向①-1 五個不符格式的名字', '格式-1', RF.INVALID,
                    '恆等式:FMT 是本測試自己寫的 regex,名字也是測試自己給的;被測程式 build_129_pack 一行都沒跑,'
                    '只證明測試自己的 regex 不是恆真,不能證明產品命名改壞時會翻紅'))

# ── 紅向②：模擬「目錄已存在」，必須產生不同名字 ────────────────
tmp = tempfile.mkdtemp()
first = os.path.join(tmp, n1)
os.makedirs(first)
ok('紅向②-1 前提：第一個包目錄**真的建出來了**（X 沒發生就別測 Y）',
   os.path.isdir(first), first)


def next_name(desk, tip_, now):
    """獨立重寫一次被測邏輯（不 import 被測程式），用來檢查「撞名換名」這條規格。"""
    nm = 'deploy_129_%s_%s' % (now.strftime('%Y%m%d_%H%M'), tip_)
    if os.path.exists(os.path.join(desk, nm)):
        nm = 'deploy_129_%s_%s' % (now.strftime('%Y%m%d_%H%M%S'), tip_)
    return nm


again = next_name(tmp, tip, datetime(2026, 7, 28, 14, 30, 59))
ok('紅向②-2 ★同一分鐘同 sha 再建一次 → 產出**不同**名字，既有包不被動到',
   again != n1 and os.path.isdir(first),
   '第二次=%s（≠第一次）；第一個包仍在=%s' % (again, os.path.isdir(first)))

fresh = next_name(tmp, 'abc1234', datetime(2026, 7, 28, 14, 30))
ok('紅向②-3 沒撞名時**不會**無謂加秒數（證明②-2 不是恆綠）',
   fresh == 'deploy_129_20260728_1430_abc1234', fresh)
_verdict(RF.Verdict('紅向②-2 同一分鐘同 sha 撞名再建一次', '規格-4', RF.INVALID,
                    '恆等式:next_name 是測試自己重寫的命名邏輯(不 import 被測程式),撞名換名是測試自己的函式在換;'
                    'build_129_pack 的撞名分支沒跑,產品把分支拿掉這條照樣綠'))
_verdict(RF.Verdict('紅向②-3 沒撞名不加秒數', '規格-4', RF.INVALID,
                    '恆等式:同上,觀測的是測試自己 next_name 的回傳,被測程式沒跑'))

print('\n' + '=' * 72)
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('★ 未驗（據實）：本檔不實際出包 → 「出包流程仍可跑完」不在本檔涵蓋範圍。')
print('=' * 72)
print('紅向框架:' + RF.summary(VERDICTS))
sys.exit(FAIL)
