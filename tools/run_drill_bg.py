# -*- coding: utf-8 -*-
r"""run_drill_bg.py —— 把安裝演練以【背景行程】啟動(2026-10-14 中樞裁示,取代 C-1465 第三節的 3.5 GB 事前門檻)。
  · 演練本體(test_deploy_129_pack_drill.py)由一個脫離外層 shell 的 wrapper 行程跑:新處理程序群組、脫離 job、不繼承外層主控台;
    外層 shell/工具被殺,演練本體照跑。
  · 輸出寫檔:<out>\drill_<tag>.out(演練 stdout+stderr)、drill_<tag>.exit(結束時才出現,內容 = 演練離開碼 drill_exit)、
    drill_<tag>.pid(wrapper 與演練本體 pid)、drill_<tag>.meta.json(啟動參數)。外層只用輪詢讀檔判進度(tools/poll_drill.py)。
  · 不量記憶體、不設任何事前門檻;只有演練本體自己報資源失敗(rc 3221225794 等)才由人標作廢。
用法:python tools/run_drill_bg.py --tag r1 [--out DIR] [--pack-src PACKDIR] [--ref REF] [--swap-dir DIR] [--round NAME]
      (演練需 ATLAS_DRILL=1,本腳本代設。)"""
import argparse, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
CREATE_NO_WINDOW = 0x08000000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--out', default=os.path.join(os.environ.get('SMARTPN_TEST_OUT') or r'D:\smartpn-datacenter\DC\5_產出\測試產物'))
    ap.add_argument('--pack-src'); ap.add_argument('--ref'); ap.add_argument('--swap-dir'); ap.add_argument('--round')
    ap.add_argument('--wrapper', action='store_true', help='(內部)實際跑演練的 wrapper')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(a.out, 'drill_%s' % a.tag)
    env = dict(os.environ, ATLAS_DRILL='1', PYTHONIOENCODING='utf-8')
    if a.pack_src: env['ATLAS_DRILL_PACK_SRC'] = a.pack_src
    if a.ref: env['ATLAS_DRILL_REF'] = a.ref
    if a.swap_dir: env['ATLAS_DRILL_SWAP_DIR'] = a.swap_dir
    env['ATLAS_DRILL_ROUND'] = a.round or a.tag
    if a.wrapper:
        # 這裡已經是脫離外層的 wrapper:跑演練、把離開碼寫檔
        with open(base + '.out', 'ab') as fo:
            p = subprocess.Popen([sys.executable, '-u', os.environ.get('ATLAS_DRILL_SCRIPT') or os.path.join(ROOT, 'test_deploy_129_pack_drill.py')], cwd=ROOT, env=env,
                                 stdout=fo, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
            with open(base + '.pid', 'w') as f:
                json.dump({'wrapper': os.getpid(), 'drill': p.pid, 'started': time.strftime('%Y-%m-%d %H:%M:%S')}, f)
            rc = p.wait()
        with open(base + '.exit', 'w') as f:
            f.write(str(rc))
        return 0
    for ext in ('.out', '.exit', '.pid'):
        if os.path.exists(base + ext):
            os.replace(base + ext, base + ext + '.' + time.strftime('%H%M%S') + '.old')
    json.dump({'tag': a.tag, 'pack_src': a.pack_src, 'ref': a.ref, 'swap_dir': a.swap_dir, 'round': env['ATLAS_DRILL_ROUND'],
               'launched': time.strftime('%Y-%m-%d %H:%M:%S')}, open(base + '.meta.json', 'w', encoding='utf-8'), ensure_ascii=False)
    cmd = [sys.executable, os.path.abspath(__file__), '--wrapper', '--tag', a.tag, '--out', a.out]
    for k, v in (('--pack-src', a.pack_src), ('--ref', a.ref), ('--swap-dir', a.swap_dir), ('--round', a.round)):
        if v: cmd += [k, v]
    w = subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_BREAKAWAY_FROM_JOB | CREATE_NO_WINDOW, close_fds=True)
    print('演練已在背景啟動:wrapper pid=%d;輸出 %s.out;結束後 %s.exit 出現(內容=drill_exit)' % (w.pid, base, base))
    print('輪詢:python tools/poll_drill.py --tag %s [--out %s]' % (a.tag, a.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
