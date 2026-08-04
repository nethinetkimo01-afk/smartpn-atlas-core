# -*- coding: utf-8 -*-
r"""劇本三修的機械複驗（Jim 令 2026-08-04）。只讀檔，不跑劇本。"""
import ast
import io
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\smartpn-mp-model-wt\test_deploy_129_pack_drill.py'
B = r'D:\smartpn-mp-model-wt\test_129_scenario_bf.py'
d = io.open(D, encoding='utf-8').read()
b = io.open(B, encoding='utf-8').read()
R = []


def ck(n, ok, detail=''):
    R.append(ok)
    print('  %s %s%s' % ('[綠]' if ok else '[紅]', n, ('  <- %s' % detail) if detail else ''))


print('=' * 92)
print('劇本三修 機械複驗')
print('=' * 92)

ast.parse(d); ast.parse(b)
ck('S-0 兩支劇本語法都 OK', True)

print('\n-- ① 呼叫安裝鏈前釘死 ATLAS_PORT ＋ assert SIM_PORT != 5000 硬擋 --')
ck('S-1a assert SIM_PORT 禁用 5000（既有，複驗仍在）',
   'assert SIM_PORT not in (5000' in d)
ck('S-1b sim_env() 帶 ATLAS_PORT（既有，複驗仍在）',
   "e['ATLAS_PORT'] = str(SIM_PORT)" in d)
ck('S-1c ★新增：舊樹 start.bat 在檔首釘死隔離 port（卸離的子進程才帶得到）',
   'set "ATLAS_PORT=%d"' in d and 'lines.insert(ins,' in d)
ck('S-1d ★新增：start.bat 沒釘死就拒絕演練的斷言',
   '拒絕演練' in d and '沒有釘死隔離 port' in d)
ck('S-1e ★新增：舊樹 watchdog.py 的 fallback 從 5000 改成隔離 port',
   "os.environ.get('ATLAS_PORT', '%d')" in d)
ck('S-1f ★新增：watchdog 仍留 5000 fallback 就拒絕演練的斷言',
   '仍有 5000 fallback' in d)
ck('S-1g 形態未被破壞：仍斷言「裸 python 起 serve.py」',
   '已不是「裸 python 起 serve.py」的形態' in d)

print('\n-- ② 劇本結束自己收乾淨 --')
ck('S-2a 新增 stop_sim_watchdog()（先收看門狗）', 'def stop_sim_watchdog' in d)
ck('S-2b 劇本 finally 先收看門狗', 'drill.stop_sim_watchdog()' in b)
ck('S-2c 劇本 finally 再收本演練 python', 'drill.kill_sim_pythons()' in b)
ck('S-2d 劇本 finally 收排程', 'drill.cleanup_tasks()' in b)
ck('S-2e Z-2 收拾後隔離 port 沒人聽', 'Z-2' in b and 'port_alive' in b)
ck('S-2f ★Z-3 收拾後本尊 5000 監聽數 ＝ 0', 'Z-3' in b and 'n_listen_5000() == 0' in b)

print('\n-- ③ e-2b 斷言改成【前後都必須是 0】--')
ck('S-3a 有 n_listen_5000() 取樣器', 'def n_listen_5000' in b)
ck('S-3b ★斷言是「前後都必須是 0」，不是「前後相同」',
   'n5000_before == 0 and n5000_after == 0' in b)
# ★這一條原本用 b.index() 比位置 → **假紅**：註解裡就寫著 `if not back:` 這串字，
#   index() 抓到註解而不是真正的分支。假紅同樣有害（它會逼人去關掉斷言），
#   ∴ 改成**看實際程式碼行**（跳過註解），這才是機械判準。
_code = [(i, l) for i, l in enumerate(b.split('\n'), 1) if not l.lstrip().startswith('#')]
_base_ln = next((i for i, l in _code if 'n5000_before = n_listen_5000()' in l), None)
_fb_ln = next((i for i, l in _code if l.strip() == 'if not back:'), None)
ck('S-3c ★基線在 e 段開頭取，不在退路分支裡取（否則看門狗成功時整段不執行）',
   _base_ln is not None and _fb_ln is not None and _base_ln < _fb_ln,
   '基線在第 %s 行／退路分支在第 %s 行' % (_base_ln, _fb_ln))
ck('S-3d 舊的「前後相同」寫法已移除',
   "== n5000_before" not in b and '前後相同' not in b.split('不接受')[0][-400:])

print('\n-- ★附帶：e-2 口徑改成「走退路不算數」--')
ck('S-4a e-2 斷言含 not took_fallback', 'back and not took_fallback' in b)
ck('S-4b 退路另立 e-2r，只供診斷', 'e-2r' in b and '不構成 e-2 的證據' in b)

g = sum(1 for x in R if x)
print('\n' + '=' * 92)
print('劇本三修複驗： %d 綠 / %d 紅' % (g, len(R) - g))
print('=' * 92)
sys.exit(0 if g == len(R) else 1)
