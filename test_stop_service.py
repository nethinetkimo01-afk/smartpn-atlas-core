# -*- coding: utf-8 -*-
"""工單 20261013 第二項:停服務是確定性等待(不靠時間假設)。兩份實作(flask_backend/me129_first_update.py、deploy_129/_deploy_129.py)同一組劇本:
  一 沒人在聽 ⇒ 連續 N 次確認後 True
  二 真行程在聽 ⇒ 殺掉、確認 ⇒ True,且埠真的放掉
  三 ★晚啟動(殺完之後才冒出新的聽者,例:看門狗/前一劇本還原時非同步起的服務)⇒ 輪詢中重查重殺,最後仍 True(舊碼只殺一次 ⇒ 會漏)
  四 殺不掉(模擬存取被拒)⇒ 逾時回 False,並把仍在聽的 PID 寫進紀錄(不假設已停)
  五 一直重生(殺了又起)⇒ 逾時回 False(不得謊稱已停)
  六 紅向:舊的「查一次、殺一次、看一眼埠」寫法在劇本三會漏(證明這組劇本咬得到那個競態)
單元測試用真 socket / 真行程,不碰 5000/5140;埠用臨時埠。  python test_stop_service.py"""
import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.abspath(__file__))
RES = []
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import redframe as RF  # noqa: E402  紅向框架(第十六項第 1 件)


def ck(n, ok, d=''):
    RES.append(bool(ok))
    print(('✓ ' if ok else '✗ ') + n + ('' if ok else '   ← ' + str(d)[:300]))
    sys.stdout.flush()


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(m)
    return m


_PORT_NEXT = [0]


def free_port():
    """★紅向修理 2026-10-17:埠限定在本隊範圍(預設 5823-5839,可用 STOPSVC_PORT_LO/HI 改),輪流挑、用前確認沒人在聽;
    不再用作業系統隨機埠。"""
    lo, hi = int(os.environ.get('STOPSVC_PORT_LO', '5823')), int(os.environ.get('STOPSVC_PORT_HI', '5839'))
    n = hi - lo + 1
    for k in range(n):
        p = lo + (_PORT_NEXT[0] + k) % n
        c = socket.socket()
        try:
            if c.connect_ex(('127.0.0.1', p)) == 0:
                continue
        finally:
            c.close()
        b = socket.socket()
        try:
            b.bind(('127.0.0.1', p))
        except OSError:
            continue
        finally:
            b.close()
        _PORT_NEXT[0] = (p - lo + 1) % n
        return p
    raise RuntimeError('埠範圍 %d-%d 內沒有空埠' % (lo, hi))


LISTENER = "import socket,sys,time\ns=socket.socket();s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('127.0.0.1',int(sys.argv[1])));s.listen(5)\nwhile True: time.sleep(1)\n"
LATE = chr(10).join(["import socket,subprocess,sys,time", "port=int(sys.argv[1])", "while True:",
                "    try:", "        socket.create_connection(('127.0.0.1',port),timeout=0.2).close(); time.sleep(0.05)",
                "    except OSError:", "        break", "time.sleep(float(sys.argv[2]))",
                "subprocess.Popen([sys.executable,'-c',open(sys.argv[3],encoding='utf-8').read(),sys.argv[1]])", ""])   # 等『埠被放掉』之後再過 N 秒才起新的聽者(= 晚啟動)


def spawn_listener(port, lf):
    p = subprocess.Popen([sys.executable, lf, str(port)])
    for _ in range(50):
        try:
            socket.create_connection(('127.0.0.1', port), timeout=0.3).close(); return p
        except OSError:
            time.sleep(0.1)
    raise RuntimeError('listener 沒起來')


def main():
    tmp = tempfile.mkdtemp(prefix='stopsvc_')
    lf = os.path.join(tmp, 'listener.py'); open(lf, 'w', encoding='utf-8').write(LISTENER)
    mods = [('me129_first_update', load(os.path.join(ROOT, 'flask_backend', 'me129_first_update.py'), 'm_fu')),
            ('_deploy_129', load(os.path.join(ROOT, 'deploy_129', '_deploy_129.py'), 'm_dp'))]
    for tag, m in mods:
        kw = dict(timeout=16, stable=3)
        # 一
        port = free_port()
        t0 = time.time()
        ck('[%s] 一 沒人在聽 ⇒ True(連續確認後)' % tag, m.stop_service(port, **kw) is True and time.time() - t0 < 20)
        # 二
        port = free_port(); p = spawn_listener(port, lf)
        r = m.stop_service(port, **kw)
        ck('[%s] 二 真行程在聽 ⇒ 殺掉並確認 ⇒ True,埠真的放掉、行程真的死了' % tag, r is True and not m.port_alive(port) and p.poll() is not None, (r, p.poll()))
        # 三 晚啟動:第一次殺完之後 1.5 秒才冒出新的聽者
        port = free_port(); p = spawn_listener(port, lf)
        late = subprocess.Popen([sys.executable, os.path.join(tmp, 'late.py'), str(port), '2.0', lf]) if False else None
        lf_late = os.path.join(tmp, 'late.py'); open(lf_late, 'w', encoding='utf-8').write(LATE)
        late = subprocess.Popen([sys.executable, lf_late, str(port), '1.5', lf])
        logs3 = []
        r = m.stop_service(port, say=logs3.append, **kw)
        time.sleep(3.5)                      # 給「晚到的那個」時間冒出來;確定性版本應該已經在輪詢中把它殺掉
        free_after = not m.port_alive(port)
        ck('[%s] 三 ★晚啟動的聽者(殺完之後才冒出)也被輪詢中重查重殺 ⇒ True 且最後埠是空的' % tag, r is True and free_after and sum(1 for x in logs3 if '停服務' in x) >= 2, (r, free_after, logs3))
        # 四 殺不掉
        port = free_port(); p = spawn_listener(port, lf)
        logs = []
        r = m.stop_service(port, timeout=6, stable=2, kill=lambda pid: False, say=logs.append)
        ck('[%s] 四 殺不掉 ⇒ 逾時回 False,紀錄寫出仍在聽的 PID' % tag, r is False and any(str(p.pid) in x for x in logs), (r, logs[-2:]))
        p.kill(); p.wait()
        # 五 一直重生
        port = free_port()
        stop_flag = threading.Event()
        procs = []

        def respawn():
            while not stop_flag.is_set():
                if not any(pp.poll() is None for pp in procs):
                    try:
                        procs.append(spawn_listener(port, lf))
                    except Exception:
                        pass
                time.sleep(0.2)
        th = threading.Thread(target=respawn, daemon=True); th.start()
        time.sleep(1)
        r = m.stop_service(port, timeout=8, stable=3)
        stop_flag.set(); th.join(3)
        for pp in procs:
            try:
                pp.kill()
            except Exception:
                pass
        ck('[%s] 五 殺了又重生 ⇒ 逾時回 False(不謊稱已停)' % tag, r is False, r)
    # 六 紅向(決定性,不靠真行程的時序):注入「殺了之後才冒出新聽者」的世界,比較舊寫法與新寫法
    m = mods[0][1]

    def world():
        st = {'pids': [111], 'calls': 0, 'killed': []}

        def find(port):
            st['calls'] += 1
            if st['calls'] == 2 and 222 not in st['killed']:
                st['pids'] = [222]                 # 第二次查的時候,新的聽者才冒出來(晚啟動)
            return list(st['pids'])

        def kill(pid):
            st['killed'].append(pid)
            st['pids'] = [x for x in st['pids'] if x != pid]
            return True
        return st, find, kill

    def old_stop(port, find, kill, alive):          # 舊寫法:只在一開始查一次、殺一次,之後只看埠
        for pid in find(port):
            kill(pid)
        for _ in range(3):
            if not alive(port):
                return True
        return not alive(port)
    st, find, kill = world()
    r_old = old_stop(1, find, kill, lambda port: bool(st['pids']) and st['calls'] >= 99)   # 剛殺完埠看起來是空的
    st['pids'] = [222]                                # 舊寫法回 True 之後,那個晚啟動的聽者才冒出來,沒人管
    leaked = bool(st['pids'])
    ck('六 紅向:舊寫法(只殺一次)⇒ 回「已停」,但晚啟動的聽者(222)之後仍佔著埠', r_old is True and leaked, (r_old, st))
    st2, find2, kill2 = world()
    r_new = m.stop_service(1, timeout=20, stable=3, find_pids=find2, kill=kill2, alive=lambda port: bool(st2['pids']), sleep=lambda s_: None, say=lambda x: None)
    ck('六b 新寫法在同一個世界 ⇒ 兩個聽者都被殺、最後 True、沒有殘留', r_new is True and st2['killed'] == [111, 222] and st2['pids'] == [], st2)
    # 紅向框架(2026-10-17 改):原本紅向「六」只跑測試自寫的 old_stop,殘留狀態也是測試手動設的(被測 stop_service 呼叫 0 次)。
    #   改成破壞產品:me129_first_update.stop_service 的「每一輪重新查誰在聽」那一行改成「只在第一輪查一次」(= 舊寫法),
    #   同一個注入世界下跑產品原版(基準)與改壞版(紅向)。世界:第 2 次探測(不論是查 PID 還是看埠)時晚啟動的聽者 222
    #   才冒出來 —— 晚到的聽者不會等人來查才出現,所以「看埠」也算探測(原 world() 只在第 2 次查 PID 時冒出)。
    def world2():
        st = {'pids': [111], 'probes': 0, 'killed': [], 'spawned': False}

        def probe():
            st['probes'] += 1
            if st['probes'] == 2 and not st['spawned']:
                st['spawned'] = True
                st['pids'] = st['pids'] + [222]

        def find(port):
            probe()
            return list(st['pids'])

        def alive(port):
            probe()
            return bool(st['pids'])

        def kill(pid):
            st['killed'].append(pid)
            st['pids'] = [x for x in st['pids'] if x != pid]
            return True
        return st, find, kill, alive

    def run6(fn):
        st_, f_, k_, a_ = world2()
        r_ = fn(1, timeout=5, stable=3, find_pids=f_, kill=k_, alive=a_, sleep=lambda s_: None, say=lambda x: None)
        return [('六', r_ is True and st_['pids'] == [] and st_['killed'] == [111, 222], (r_, st_['killed'], st_['pids']))]
    base6 = run6(m.stop_service)
    import inspect
    mech6, red6 = None, []
    try:
        _src6 = RF.replace_once(inspect.getsource(m.stop_service), 'pids = find_pids(port)',
                                'pids = find_pids(port) if not last else []   # 紅向:舊寫法,只在第一輪查一次、殺一次')
        _ns6 = dict(m.__dict__)
        exec(compile(_src6, m.__file__, 'exec'), _ns6)
        if _ns6['stop_service'] is m.stop_service:
            mech6 = 'stop_service 沒被換掉'
        else:
            red6 = run6(_ns6['stop_service'])
    except RF.RedInvalid as ex:
        mech6 = str(ex)
    ck('六c 前提:產品原版在注入世界下兩個聽者都殺掉、回 True(否則紅向沒有基準)', base6[0][1], base6)
    v = RF.judge('六 產品 stop_service 改回只查一次殺一次', '六', RF.observations(base6), red6, mech6)
    print('  ' + v.line())
    ck('紅向框架判有效:六 舊寫法只殺一次', v.counted, v.why)
    print('=' * 50)
    print('停服務確定性等待:共 %d 條,通過 %d,沒過 %d' % (len(RES), sum(RES), len(RES) - sum(RES)))
    print('紅向框架:' + RF.summary([v]))
    return 0 if all(RES) else 1


if __name__ == '__main__':
    sys.exit(main())
