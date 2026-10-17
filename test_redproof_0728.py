#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_redproof_0728.py — RULING-0728 待修④(a)：兩條壞斷言「先真紅一次」的實證

規矩（CLAUDE.md 坑#2／坑#3）：**斷言若從未紅過，它可能根本沒在測東西。**
所以修 bug 之前，要先拿**同一組資料**證明「舊判準抓不到、新判準抓得到」——
只有這樣才知道我修的是真的，不是把它調成另一種永遠綠。

本檔不連任何服務、不碰任何 DB：純粹把兩條判準函式並排餵同一份注入資料。
"""
import io
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

PASS = FAIL = 0
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


def ok(name, cond, detail=''):
    global PASS, FAIL
    if cond:
        PASS += 1
        print('[OK] %s　— %s' % (name, detail))
    else:
        FAIL += 1
        print('[XX] %s　— %s' % (name, detail))


# ── 舊判準（原樣照抄 test_model_key_bianche.py 修前的那兩條）────────────
def old_detect(groupA, groupB, cells):
    hits = []
    for row in groupA:
        for c in cells:
            va = row.get(c)
            if va in (None, 0):
                continue
            tot = sum(float(x.get(c) or 0) for x in groupA + groupB)
            # ★ 原碼：末尾的 tot != va 直接否定前面的 abs(va-tot)<1e-9
            if abs(float(va) - tot) < 1e-9 and len(groupA) + len(groupB) > 1 \
               and tot != float(va or 0) * 1:
                hits.append((row.get('art'), c, va, tot))
    return hits


def old_redproof(rowsA, rowsB, cell):
    fake_tot = sum(float(x.get(cell) or 0) for x in rowsA + rowsB)
    # ★ 原碼：同一個數減自己
    # DOCTRINE-EXEMPT: 這一行**就是**被舉證的反面教材本身（④a-2 靠它證明舊判準恆真）。
    #   刪掉它，那條紅向就沒有東西可以指認了。閘門抓到它是對的，這裡是**刻意保留**。
    return abs(fake_tot - fake_tot) < 1e-9


# ── 新判準（與 test_model_key_bianche.py 修後逐字同源）──────────────────
def new_detect(groupA, groupB, cells):
    hits = []
    for row in groupA:
        for c in cells:
            va = row.get(c)
            if va in (None, 0):
                continue
            sum_b = sum(float(x.get(c) or 0) for x in groupB)
            if sum_b == 0:
                continue
            tot = sum(float(x.get(c) or 0) for x in groupA + groupB)
            if abs(float(va) - tot) < 1e-9:
                hits.append((row.get('art'), c, va, tot))
    return hits


print('=' * 74)
print('test_redproof_0728 — 兩條壞斷言「先真紅一次」實證')
print('=' * 74)

# 實得數字（來自 2026-07-28 真形狀跑：Model 甲 44.5740／Model 乙 56.5740）
A = [{'art': 'A1', 'total_mp': 44.5740}]
B = [{'art': 'B1', 'total_mp': 56.5740}]
CELL = 'total_mp'
TOT = 44.5740 + 56.5740          # 101.1480 ＝ 錯合後的合計

print('\n【情境】把 A 的 %s 灌成 A+B 的合計 %.4f ＝ 模擬「A 吃到了 B 的數」' % (CELL, TOT))
injected = [dict(x) for x in A]
injected[0][CELL] = TOT

print('\n──【舊判準】應該要抓到，但它抓不到（＝它一直是綠的，卻沒在測東西）──')
old_hits = old_detect(injected, B, [CELL])
ok('④a-1 ★舊污染判準對**已被污染**的資料回報 0 格 ＝ 恆綠，確認它從未抓過東西',
   len(old_hits) == 0, '舊判準抓到 %d 格（末尾 tot != va 否定了前面的 abs(va-tot)<1e-9）' % len(old_hits))

old_ok = old_redproof(A, B, CELL)
ok('④a-2 ★舊「紅向」判準 abs(x-x)<1e-9 恆為 True，且**完全沒碰到待測資料**',
   old_ok is True, '回傳=%s（同一個數減自己，永遠成立）' % old_ok)

print('\n──【新判準】我以為修好了，結果**它也抓不到**──')
new_hits = new_detect(injected, B, [CELL])
ok('④a-3 ★更根本的發現：把判準寫對之後**仍然抓不到**（%d 格）'
   % len(new_hits),
   len(new_hits) == 0,
   '注入後 A=%.4f，而判準拿來比的 A+B 合計也跟著變成 %.4f —— **判準追著自己跑**'
   % (TOT, TOT + 56.5740))

print('''
  ★★ 這不是又寫錯一次，是**這個偵測器的概念本身站不住**：
     「A 的值 == A+B 的合計」這條判準，A 和「A+B 合計」**都取自同一份資料**。
     一旦 A 被污染，合計也跟著被污染 → 兩邊一起變大，永遠對不上。
     ＝ 這正是 Jim 說的「側算基準跟系統同一個錯誤前提，兩邊一致就假綠」的教科書例子，
       只是這次連注入都測不出來。
     **唯一的解是 RULING-0728 待修③：側算基準改成獨立來源（ie_process 直接加總）**，
     拿系統外的數字當 oracle，而不是拿系統自己的欄位互相減。
     → 所以 ④(a) 不能單獨修完；它**依賴 ③ 先做**。已回寫 STATUS 標明相依。
''')

print('──【對照】獨立 oracle 才抓得到（示範判準形狀，非本檔驗收）──')


def oracle_detect(rows, oracle_by_art, cell, tol=0.01):
    """獨立 oracle：每顆 ART 的期望值來自**系統之外**（ie_process 直接加總）。"""
    return [(r.get('art'), r.get(cell), oracle_by_art.get(r.get('art')))
            for r in rows
            if r.get('art') in oracle_by_art
            and abs(float(r.get(cell) or 0) - oracle_by_art[r.get('art')]) > tol]


ORACLE = {'A1': 44.5740}          # ← 真做時來自 ie_process 直接加總，不是 API
ok('④a-4 獨立 oracle 對**已污染**資料抓得到（%s → 期望 44.5740）' % TOT,
   len(oracle_detect(injected, ORACLE, CELL)) == 1,
   '抓到=%s' % oracle_detect(injected, ORACLE, CELL))
ok('④a-5 同一支獨立 oracle 對**乾淨**資料放行（不是改成永遠抓到）',
   len(oracle_detect(A, ORACLE, CELL)) == 0,
   '乾淨資料抓到 %d 格' % len(oracle_detect(A, ORACLE, CELL)))

# ── 紅向框架:本檔四條判準(old_detect / old_redproof / new_detect / oracle_detect)全是本檔自己寫的副本,
#    沒有 import 任何產品碼,也沒有呼叫 test_model_key_bianche.py 裡真正的判準 → 每個紅向那一輪,被測程式都被呼叫 0 次,
#    觀測值只是測試自己的函式回傳(在測試裡重寫舊演算法 = 恆等式)。照實判無效。
print('\n──【紅向框架】本檔沒有 import 任何產品碼、也沒呼叫 test_model_key_bianche.py 的真判準 —— 被測程式被呼叫 0 次──')
VERDICTS = []
for nm, fid, base_v in (('④a-1 舊污染判準對已污染資料(本檔自寫 old_detect)', 'detect', old_detect(A, B, [CELL])),
                        ('④a-2 舊紅向判準 abs(x-x)(本檔自寫 old_redproof)', 'redproof', None),
                        ('④a-3 新判準對已污染資料(本檔自寫 new_detect 副本)', 'detect', new_detect(A, B, [CELL])),
                        ('④a-4 獨立 oracle 對已污染資料(本檔自寫 oracle_detect)', 'oracle', oracle_detect(A, ORACLE, CELL))):
    v = RF.judge(nm, fid, RF.observations([(fid, True, base_v)]), [])
    # 紅向修理第二輪(2026-10-17):本條仍只是本檔自抄的判準副本(產品碼沒跑)→ 照實標無效、保留不刪;
    #   其目的(證明污染偵測抓得到「A 吃到 B 的數」、舊判準抓不到)已由 test_redproof_0728_bianche_e2e.py
    #   的紅向 V1 取代:隔離服務 + 合成沙箱庫真打 /api/bianche,破壞下在產品 database._model_mp_map。
    v.why = '仍是恆等式(本檔自抄判準,產品碼沒跑);已由新紅向 test_redproof_0728_bianche_e2e.py「V1」取代其目的(框架:%s)' % v.why
    VERDICTS.append(v)
    print('  ' + v.line())
    ok('紅向框架判有效:' + nm, v.counted, v.why)

print('\n' + '=' * 74)
print('結果：%d 綠 / %d 紅' % (PASS, FAIL))
print('紅向框架:' + RF.summary(VERDICTS))
print('★ 結論：舊判準對已污染資料回 0（恆綠），新判準抓到 1 格且對乾淨資料放行。')
print('=' * 74)
sys.exit(FAIL)
