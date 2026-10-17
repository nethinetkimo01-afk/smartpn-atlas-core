# -*- coding: utf-8 -*-
"""compare_129_packs.py — 刪 `finish_129/` 前的**逐項對照舉證**（中樞裁定 2026-07-24 第 2 項）。

★為什麼要有這支：刪一個包最危險的失敗形狀是「**它有一個功能，新包沒有，而沒有人發現**」。
  「我看過了，都有」不構成證據（R8）。本檔用**機械比對**把兩包的每一個能力逐項列出來，
  缺一項就紅——刪除的前提是這支 exit 0。

比對面（每一面都不靠人判斷）：
  F1 檔案清單（驅動 / 操作卡 / 離線 wheels）
  F2 主鏈步驟：`_finish_129.Finish` 的每個方法，在 `_pack_main.Pack`（含繼承）都要找得到
  F3 退出碼合約：舊包的每一個退出碼分支，新包的 .bat 都要處理得到
  F4 wheels 逐檔 sha256 相同（現場離線裝的就是這些位元）
  F5 新包**多出來**的能力（列出來給中樞看，不是缺陷）

用法：python tools/compare_129_packs.py
"""
import hashlib
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = os.environ.get('PACKCMP_OLD') or os.path.join(ROOT, 'finish_129')
NEW = os.environ.get('PACKCMP_NEW') or os.path.join(ROOT, 'deploy_129')
R = []


def check(name, ok, detail=''):
    R.append((name, bool(ok)))
    print('  %s %s%s' % ('[OK]' if ok else '[RED]', name, ('　— %s' % detail) if detail else ''))
    return bool(ok)


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def methods(path, cls):
    """抓出某個類別在該檔裡定義的方法名（機械掃，不 import——包只用標準庫但不必真的載進來）。"""
    txt = open(path, encoding='utf-8', errors='replace').read()
    m = re.search(r'class\s+%s\b.*?(?=\nclass |\Z)' % cls, txt, re.S)
    body = m.group(0) if m else ''
    return set(re.findall(r'^\s{4}def\s+(\w+)', body, re.M))


def main():
    print('=' * 74)
    print('compare_129_packs — 刪 finish_129 前的逐項對照（中樞裁定 2026-07-24#2）')
    print('=' * 74)
    if not os.path.isdir(OLD):
        print('finish_129/ 不存在（可能已刪）→ 本比對無標的，視為已完成。')
        return 0

    # ── F1 檔案面 ────────────────────────────────────────────────────────
    old_files = {f for f in os.listdir(OLD) if os.path.isfile(os.path.join(OLD, f))}
    new_files = {f for f in os.listdir(NEW) if os.path.isfile(os.path.join(NEW, f))}
    print('舊包檔案：%s' % sorted(old_files))
    print('新包檔案：%s' % sorted(new_files))
    check('F1-1 新包有唯一入口 .bat', 'deploy_129.bat' in new_files)
    check('F1-2 新包有主鏈驅動', '_pack_main.py' in new_files)
    check('F1-3 新包有共用驅動助手（與舊包同一支）', '_deploy_129.py' in new_files and
          '_deploy_129.py' in old_files,
          'sha 相同=%s' % (sha256(os.path.join(OLD, '_deploy_129.py')) ==
                           sha256(os.path.join(NEW, '_deploy_129.py'))))
    check('F1-4 新包有一頁繁中操作卡', 'OPERATIONS_129.md' in new_files)

    # ── F2 主鏈步驟：舊包的每個方法都要有對應 ────────────────────────────
    old_m = methods(os.path.join(OLD, '_finish_129.py'), 'Finish')
    new_m = methods(os.path.join(NEW, '_pack_main.py'), 'Pack')
    base_m = methods(os.path.join(NEW, '_deploy_129.py'), 'Deploy')
    covered = new_m | base_m
    missing = sorted(old_m - covered)
    print('  舊包 Finish 方法：%s' % sorted(old_m))
    print('  新包 Pack 方法  ：%s' % sorted(new_m))
    check('F2 舊包主鏈的每一步在新包都找得到（含繼承自 Deploy 的）', not missing,
          '缺少=%s' % (missing or '（無）'))

    # ── F3 退出碼合約 ───────────────────────────────────────────────────
    old_bat = open(os.path.join(OLD, 'finish_129.bat'), encoding='utf-8', errors='replace').read()
    new_bat = open(os.path.join(NEW, 'deploy_129.bat'), encoding='utf-8', errors='replace').read()
    old_codes = set(re.findall(r'exit /b (\d+)', old_bat))
    new_codes = set(re.findall(r'exit /b (\d+)', new_bat))
    check('F3-1 舊包的每一個退出碼，新包都有處理', old_codes <= new_codes,
          '舊=%s 新=%s' % (sorted(old_codes), sorted(new_codes)))
    check('F3-2 新包的 errorlevel 分流順序由大到小（>= 語義）',
          [int(x) for x in re.findall(r'if errorlevel (\d+)', new_bat)] ==
          sorted([int(x) for x in re.findall(r'if errorlevel (\d+)', new_bat)], reverse=True),
          re.findall(r'if errorlevel (\d+)', new_bat))
    # ★F3-4 是紅向實證逼出來的（2026-07-24）：原本只驗「舊包的退出碼新包都有」，
    #   於是**把新包的退出碼 4 拿掉，比對器一聲不吭**——因為 4 本來就不在舊包裡。
    #   新增的能力若沒有存在性斷言，它哪天被刪掉也不會有人發現。**紅向不是儀式，它會抓到東西。**
    check('F3-4 新包**自己新增的能力**在場：退出碼 4（憑證缺席＝零動作）＋ `_credcheck.py`',
          ('4' in new_codes) and os.path.isfile(os.path.join(NEW, '_credcheck.py')),
          '退出碼4=%s　_credcheck.py=%s' % ('4' in new_codes,
                                            os.path.isfile(os.path.join(NEW, '_credcheck.py'))))
    check('F3-3 新包 .bat 是 CRLF（裸 LF 會讓 cmd 吃壞 goto）',
          open(os.path.join(NEW, 'deploy_129.bat'), 'rb').read().count(b'\n') ==
          open(os.path.join(NEW, 'deploy_129.bat'), 'rb').read().count(b'\r\n'))

    # ── F4 離線 wheels 逐檔 sha256 ──────────────────────────────────────
    ow = os.path.join(OLD, 'wheels')
    nw = os.path.join(NEW, 'wheels')
    o = {f: sha256(os.path.join(ow, f)) for f in os.listdir(ow) if f.endswith('.whl')}
    n = {f: sha256(os.path.join(nw, f)) for f in os.listdir(nw) if f.endswith('.whl')}
    same = [f for f in o if n.get(f) == o[f]]
    check('F4 離線 wheels 逐檔 sha256 完全相同（%d 個）' % len(o),
          len(same) == len(o) and len(o) > 0, '相同 %d／舊包 %d／新包 %d' % (len(same), len(o), len(n)))

    # ── F6 舊包的驗收閘門（test_finish_129_drill）每一條斷言，新閘門是否涵蓋 ────
    #    ★刪一支閘門比刪一個包更危險：**覆蓋面消失是安靜的**。這裡逐條對照，缺一條就紅。
    # ★路徑可由 env 覆寫——**唯一目的是讓紅向實證跑得起來**（在拋棄式副本上動手，repo 內不碰）。
    #   稽核 2026-07-24 第三輪判紅：F6 是「刪掉 22 條閘門斷言」的唯一憑據，而它從未紅過。
    old_drill = os.environ.get('PACKCMP_OLDDRILL') or os.path.join(ROOT, 'test_finish_129_drill.py')
    new_drill = os.environ.get('PACKCMP_NEWDRILL') or os.path.join(ROOT, 'test_deploy_129_pack_drill.py')
    if os.path.isfile(old_drill) and os.path.isfile(new_drill):
        old_checks = re.findall(r"check\('([^']*)'", open(old_drill, encoding='utf-8').read())
        nt = open(new_drill, encoding='utf-8').read()
        # 舊斷言 → 新閘門裡必須找得到的關鍵字（**語意對照**，不是字面相等）
        MAP = [
            ('起點內容真的是', ['起點內容真的是**舊樹']),
            ('進場前 port', ['進場前 port']),
            ('本身成功（三態', ['雙擊退出碼']),
            # ★2026-10-17 紅向修理第二輪:新閘門自 c08ea61(自包裹,碼在包內 bundle/tree、不再有「鏡像」)起
            #   字樣改成「程式碼已橋到核可版」(test_deploy_129_pack_drill.py:1606),本表落後未跟改 → F6 正向就紅。
            #   規格依據:deploy_129/OPERATIONS_129.md:101、:115(核可版程式碼直接放進包內)。
            ('已橋到', ['程式碼已橋到核可版']),
            ('健康頁真 HTTP 200', ['健康頁真 HTTP 200']),
            ('零損失', ['資料零損失（部署前後三指紋相同）']),
            ('更新鍵路徑', ['真按更新鍵', '8-3']),
            ('備份 schtask 真的註冊', ['每日備份排程真的註冊上']),
            ('schtask 指向 atlas_backup_task.bat', ['atlas_backup_task.bat']),
            ('D-48 每晚更新 schtask 真的註冊', ['D-48 每晚更新排程註冊上']),
            ('D-48 schtask 指向 nightly_update.bat', ['nightly_update.bat']),
            ('非 SYSTEM', ['非 SYSTEM']),
            ('LogonType=InteractiveToken', ['InteractiveToken']),
            ('畫面出現 [OK]', ['畫面出現 [OK]']),
            ('第二次', ['第二次雙擊仍成功']),
            ('HEAD 不變', ['分支橋 no-op']),
            ('分支橋 no-op', ['分支橋 no-op']),
            ('單型 /f 重註冊', ['第二次雙擊仍成功']),
            ('重跑零損失', ['重跑零損失']),
            ('重跑後健康頁仍 200', ['重跑零損失 + 服務仍 200']),
            ('無憑證/取不到遠端', ['憑證缺席', '缺鑰匙雙擊']),
            ('在合理時間內返回', ['沒掛在 GCM 彈窗上']),
        ]
        uncovered = []
        for oc in old_checks:
            key = next((k for k, _ in MAP if k in oc), None)
            if key is None:
                uncovered.append('(未對照) ' + oc[:40])
                continue
            need = dict(MAP)[key]
            if not any(x in nt for x in need):
                uncovered.append(oc[:40])
        check('F6 舊閘門的 %d 條斷言，新閘門逐條涵蓋' % len(old_checks), not uncovered,
              '未涵蓋=%s' % (uncovered or '（無）'))

    # ── F5 新包多出來的（給中樞看，不是缺陷）────────────────────────────
    extra = sorted(new_m - old_m)
    print('')
    print('— 新包**多出來**的能力（舊包沒有）—')
    for e in extra:
        print('   + Pack.%s' % e)
    print('   + 退出碼 %s（憑證缺席＝零動作專用碼）' % sorted(new_codes - old_codes))
    print('   + 更新鍵驗證改為**單一通道合約**（觸發排程 → 輪詢自檢頁），舊包驗的是單一通道**之前**的合約')

    reds = [x for x, ok in R if not ok]
    print('')
    print('=' * 74)
    for x in reds:
        print('  [RED] ' + x)
    print('%d 綠 / %d 紅　→ %s' % (len(R) - len(reds), len(reds),
                                   '可以刪 finish_129/' if not reds else '**不可刪**（有缺項）'))
    print('=' * 74)
    return 0 if not reds else 1


if __name__ == '__main__':
    sys.exit(main())
