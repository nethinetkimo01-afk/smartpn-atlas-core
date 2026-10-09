# -*- coding: utf-8 -*-
"""夜間工單 第 2 項(b 版本標示)+ 第 3 項(三語備援頁)真畫面驗收(鐵律三:改了畫面要在真畫面點過)。
  臨時服務在演練埠(預設 5147,臨時空庫,不碰 5140/129),用 Chromium 真登入 manager:
    V1 滑過工具列「更新」鈕 → 提示框裡的版本碼 = 健康頁 /api/health 的 build = 用同一套規則在磁碟上算出的指紋(三者相同)
    V2 沒有 BUILD.json → 提示寫「(批次未驗證)」,不冒充第幾批
    V3 補一個 BUILD.json(指紋對)重啟 → 提示寫「第 N 批(版本碼 …)」,健康頁 batch_verified=true
    V4 BUILD.json 的指紋被改壞 → 回「批次未驗證」(不信手寫的數字)
    V5 備援頁(standby.py --mode down)三語:中/EN/VI 九句逐字比對,且沒有「Jim」「路徑」「Traceback」
    V6 備援頁(standby.py --mode updating)三語有「約 N 分鐘」
  截圖存 --out。跑完把臨時服務關掉(不加 /T,不留常駐)。"""
import os, sys, json, time, shutil, sqlite3, subprocess, argparse, urllib.request, socket
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser()
ap.add_argument('--out', required=True)
ap.add_argument('--port', type=int, default=5147)
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
BE = os.path.join(ROOT, 'flask_backend')
sys.path.insert(0, BE)
import version_info as vi   # noqa: E402
tmp = os.path.join(os.environ['TEMP'], '_screen_ver'); shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
db = os.path.join(tmp, 'x.db')
env = dict(os.environ, ATLAS_DB=db, ATLAS_PORT=str(a.port), SKIP_SCHEMA_GUARD='1', PYTHONIOENCODING='utf-8')
seed = ("import sys,sqlite3\nsys.path.insert(0,%r)\nimport database as d, migrate\nd.init_db()\n"
        "c=sqlite3.connect(%r); migrate.apply_all(c, verbose=False); c.commit()\n"
        "d.create_user('mgr','經理','manager','Mgr-Screen-2026x')\n"
        "c.execute(\"update sys_users set must_change_password=0 where username='mgr'\"); c.commit(); c.close()\nprint('SEED_OK')\n") % (BE, db)
r = subprocess.run([sys.executable, '-c', seed], cwd=BE, env=env, capture_output=True, timeout=300)
assert b'SEED_OK' in r.stdout, (r.stdout + r.stderr)[-500:]
RES = []
base = 'http://127.0.0.1:%d' % a.port
BUILD = os.path.join(BE, 'BUILD.json')
had_build = os.path.exists(BUILD)
svc = {'p': None}


def ck(fid, name, ok, got=''):
    RES.append((fid, bool(ok)))
    print(('✓ ' if ok else '✗ ') + fid + ' ' + name + ('' if ok else '   ← ' + str(got)[:400]))
    sys.stdout.flush()


def start():
    stop()
    svc['p'] = subprocess.Popen([sys.executable, '-u', 'serve.py'], cwd=BE, env=env, stdout=open(os.path.join(tmp, 'svc.log'), 'ab'),
                                stderr=subprocess.STDOUT, creationflags=0x08000000)
    for _ in range(60):
        try:
            return json.loads(urllib.request.urlopen(base + '/api/health', timeout=3).read().decode())
        except Exception:
            time.sleep(1)


def stop():
    p = svc['p']
    if p and p.poll() is None:
        subprocess.run(['taskkill', '/PID', str(p.pid), '/F'], capture_output=True, creationflags=0x08000000)    # 不加 /T
        time.sleep(1.5)
    svc['p'] = None


def tip_after_hover(pg):
    pg.goto(base + '/ie-list'); pg.wait_for_timeout(3500)
    pg.mouse.move(5, 5); pg.wait_for_timeout(200)           # 滑鼠先離開(上一輪停在鈕上,不離開就不會再觸發 mouseenter)
    pg.locator('#updwrap').hover(); pg.wait_for_timeout(600)
    return pg.evaluate("() => { const t=document.getElementById('updtip'); return t && t.style.display!=='none' ? t.textContent : null }")


def standby(mode, port):
    pf = os.path.join(tmp, 'sb_%s.pid' % mode)
    p = subprocess.Popen([sys.executable, os.path.join(BE, 'standby.py'), '--port', str(port), '--mode', mode, '--minutes', '2', '--pidfile', pf],
                         creationflags=0x08000000)
    for _ in range(30):
        try:
            return p, urllib.request.urlopen('http://127.0.0.1:%d/' % port, timeout=2)
        except urllib.error.HTTPError as e:
            return p, e
        except Exception:
            time.sleep(0.5)
    return p, None


try:
    if had_build:
        shutil.move(BUILD, BUILD + '.keep')
    h = start()
    ck('V0', '臨時服務起來', h is not None, h)
    want_fp = vi.compute(ROOT)['fingerprint']
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 1700, 'height': 900})
        pg.goto(base + '/login'); pg.locator('#username').fill('mgr'); pg.locator('#password').fill('Mgr-Screen-2026x'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        tip = tip_after_hover(pg)
        pg.screenshot(path=os.path.join(a.out, 'V1_更新鈕提示_未驗證.png'))
        ck('V1', '滑過「更新」鈕:提示含版本碼 %s(= 健康頁 build = 磁碟上算的指紋)' % h['build'], tip and h['build'] in tip and h['build'] == want_fp, (tip, h, want_fp))
        ck('V2', '沒有 BUILD.json:提示寫「批次未驗證」、不冒充第幾批', tip and '批次未驗證' in tip and '第 ' not in tip.split('有新版')[0], tip)
        # V3:補 BUILD.json(指紋對)
        json.dump({'batch': 77, 'fingerprint': want_fp}, open(BUILD, 'w'))
        h3 = start()
        pg.context.clear_cookies()
        pg.goto(base + '/login'); pg.locator('#username').fill('mgr'); pg.locator('#password').fill('Mgr-Screen-2026x'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        tip3 = tip_after_hover(pg)
        pg.screenshot(path=os.path.join(a.out, 'V3_更新鈕提示_已驗證.png'))
        ck('V3', 'BUILD.json 指紋對:提示「第 77 批(版本碼 …)」、健康頁 batch=77 且 batch_verified', tip3 and '第 77 批' in tip3 and h3['build'] in tip3 and h3.get('batch') == 77 and h3.get('batch_verified') is True, (tip3, h3))
        # V4:指紋被改壞
        json.dump({'batch': 78, 'fingerprint': '000000000000'}, open(BUILD, 'w'))
        h4 = start()
        pg.context.clear_cookies()
        pg.goto(base + '/login'); pg.locator('#username').fill('mgr'); pg.locator('#password').fill('Mgr-Screen-2026x'); pg.keyboard.press('Enter'); pg.wait_for_timeout(2500)
        tip4 = tip_after_hover(pg)
        ck('V4', 'BUILD.json 指紋對不上(被改過):不信它寫的第 78 批,回「批次未驗證」', tip4 and '批次未驗證' in tip4 and '78' not in tip4 and h4.get('batch') is None and h4.get('batch_verified') is False, (tip4, h4))
        b.close()
    stop()
    # V5 / V6 備援頁真畫面
    s = socket.socket(); s.bind(('127.0.0.1', 0)); sp = s.getsockname()[1]; s.close()
    p5, resp = standby('down', sp)
    txt = ''
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 800, 'height': 700})
        try:
            pg.goto('http://127.0.0.1:%d/' % sp); pg.wait_for_timeout(1500)
            txt = pg.inner_text('body')
            pg.screenshot(path=os.path.join(a.out, 'V5_備援頁_服務起不來_三語.png'))
        finally:
            b.close()
    subprocess.run(['taskkill', '/PID', str(p5.pid), '/F'], capture_output=True, creationflags=0x08000000)
    need = ['系統暫時無法使用', '您不需要做任何處理', '請聯繫相關人員', 'Hệ thống tạm thời không sử dụng được.', 'Bạn không cần làm gì cả.', 'Vui lòng liên hệ người phụ trách.',
            'The system is temporarily unavailable.', 'No action is needed from you.', 'Please contact the responsible person.']
    miss = [x for x in need if x not in txt]
    bad = [x for x in ('Jim', 'Traceback', ':\\', 'pid') if x in txt]
    ck('V5', '備援頁(服務起不來)畫面上九句三語逐字都在,沒有 Jim/路徑/堆疊', not miss and not bad and getattr(resp, 'status', getattr(resp, 'code', 0)) == 503, (miss, bad, txt[:200]))
    p6, resp6 = standby('updating', sp)
    with sync_playwright() as pw:
        b = pw.chromium.launch(); pg = b.new_page(viewport={'width': 800, 'height': 700})
        try:
            pg.goto('http://127.0.0.1:%d/' % sp); pg.wait_for_timeout(1500)
            t6 = pg.inner_text('body')
            pg.screenshot(path=os.path.join(a.out, 'V6_備援頁_更新中_三語.png'))
        finally:
            b.close()
    subprocess.run(['taskkill', '/PID', str(p6.pid), '/F'], capture_output=True, creationflags=0x08000000)
    ck('V6', '備援頁(更新中)三語都有「約 2 分鐘」', '系統更新中,約 2 分鐘' in t6 and 'khoảng 2 phút' in t6 and 'about 2 minutes' in t6, t6[:200])
finally:
    stop()
    try:
        os.remove(BUILD)
    except OSError:
        pass
    if had_build and os.path.exists(BUILD + '.keep'):
        shutil.move(BUILD + '.keep', BUILD)
    shutil.rmtree(tmp, ignore_errors=True)
bad = [r for r in RES if not r[1]]
print('真畫面驗收:共 %d 條,通過 %d,沒過 %d' % (len(RES), len(RES) - len(bad), len(bad)))
sys.exit(1 if bad else 0)
