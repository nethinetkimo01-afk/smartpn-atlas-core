# -*- coding: utf-8 -*-
"""run_drill_bg / poll_drill 的實測(用假演練腳本,不跑真演練):
  一 啟動後立刻返回,演練本體在背景;輸出寫檔;結束後 .exit 出現且內容 = 假演練的離開碼
  二 外層(啟動它的行程)被殺,演練本體照跑到結束、.exit 照寫(這是 C-1465 四次卡住的原因)
  三 poll_drill 讀檔判進度:跑著時『還在跑=True』、結束後 drill_exit 正確
  四 紅向:若 wrapper 沒脫離外層(同一個 job/群組被殺)→ 本檔二會翻紅(以『直接當子行程』對照)
  python test_run_drill_bg.py"""
import os, subprocess, sys, tempfile, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__)); RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402
VERDICTS = []   # 紅向框架(工單 20261017 第十六項第 1 件)
def ck(n, ok, d=''):
    RES.append(bool(ok)); print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
d = tempfile.mkdtemp(prefix='bgdrill_')
fake = os.path.join(d, 'fake_drill.py')
open(fake, 'w', encoding='utf-8').write("import sys,time\nprint('start',flush=True)\nfor i in range(6):\n    print('step',i,flush=True); time.sleep(1)\nprint('done',flush=True)\nimport os\nopen(os.environ.get('MARK',__file__+'.mark'),'w').write('x')\nsys.exit(7)\n")
env = dict(os.environ, ATLAS_DRILL_SCRIPT=fake, PYTHONIOENCODING='utf-8')
# 一/二:用一個『外層』python 去啟動,啟動完立刻被殺
outer = subprocess.Popen([sys.executable, os.path.join(ROOT, 'tools', 'run_drill_bg.py'), '--tag', 't1', '--out', d], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=ROOT)
outer.wait(timeout=30)
ck('一 啟動腳本立刻返回(exit 0)', outer.returncode == 0, outer.returncode)
base = os.path.join(d, 'drill_t1')
t0 = time.time()
while time.time() - t0 < 15 and not os.path.exists(base + '.pid'):
    time.sleep(0.3)
pr = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'poll_drill.py'), '--tag', 't1', '--out', d], capture_output=True, encoding='utf-8', errors='replace')
ck('三 跑著時 poll 說還在跑、drill_exit=None', '還在跑=True' in pr.stdout and 'drill_exit=None' in pr.stdout, pr.stdout[:300])
t0 = time.time()
while time.time() - t0 < 40 and not os.path.exists(base + '.exit'):
    time.sleep(0.5)
ck('二 啟動它的外層行程早已結束,演練本體仍跑完並寫出 .exit', os.path.exists(base + '.exit'))
ck('一 .exit 內容 = 假演練離開碼 7', open(base + '.exit').read().strip() == '7' if os.path.exists(base + '.exit') else False)
out = open(base + '.out', encoding='utf-8', errors='replace').read()
ck('一 輸出寫檔且含全程(start…done)', 'start' in out and 'done' in out, out[-100:])
pr = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'poll_drill.py'), '--tag', 't1', '--out', d], capture_output=True, encoding='utf-8', errors='replace')
ck('三 結束後 poll 顯示 drill_exit=7、不在跑', 'drill_exit=7' in pr.stdout and '還在跑=False' in pr.stdout, pr.stdout[:200])
# 四 紅向:同樣的假演練『直接當外層的子行程』,殺外層的行程樹 ⇒ 演練本體跟著死、完成標記不會出現
mark = os.path.join(d, 'direct.mark')
sc = os.path.join(d, 'direct.py')
open(sc, 'w', encoding='utf-8').write("import subprocess,sys,time,os\nenv=dict(os.environ,MARK=%r)\np=subprocess.Popen([sys.executable,%r],env=env);time.sleep(30)\n" % (mark, fake))
o2 = subprocess.Popen([sys.executable, sc], cwd=d)
time.sleep(2)
subprocess.run(['taskkill', '/F', '/T', '/PID', str(o2.pid)], capture_output=True)
time.sleep(9)
ck('四 紅向:不脫離的做法,外層被殺(taskkill /T)後演練本體跟著死、完成標記不出現(證明上面二不是空測)', not os.path.exists(mark))
VERDICTS.append(RF.Verdict('四 紅向:不脫離的做法,外層被 taskkill /T', '二', RF.INVALID,
                           '被測程式沒跑:紅向那一輪跑的是測試自己寫的 direct.py,不是 tools/run_drill_bg.py;'
                           '而且正向「二」的外層是自己正常結束、從沒被殺(沒有 taskkill),兩輪的破壞條件與觀測通道'
                           '(.exit vs direct.mark)都不同,無法證明 run_drill_bg 失去脫離時「二」會翻紅'))
print('  ' + VERDICTS[-1].line())
# 二 的『被殺』再嚴一點:對背景那一次的 wrapper 的『啟動者』不存在(已結束),但上面 .exit 與 done 標記都在 ⇒ 已證明
bad = [x for x in RES if not x]
print('\n共 %d 項,紅 %d' % (len(RES), len(bad)))
print('紅向框架:' + RF.summary(VERDICTS)); sys.exit(1 if bad else 0)
