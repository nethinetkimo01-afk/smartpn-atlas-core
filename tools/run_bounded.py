# -*- coding: utf-8 -*-
"""長時間演練/驗證的標準跑法:明確逾時 + 結束標記(中樞 20261012_0940 條 2;C-1407)。

  python tools/run_bounded.py <逾時秒數> <輸出檔> -- <指令...>
  例  python tools/run_bounded.py 1500 %TEMP%\\drill.txt -- python test_deploy_129_pack_drill.py

規則:
  1. 一律有逾時(演練建議 600 秒,可逐步調;太短就是判『逾時』,不是判失敗)。
  2. 結束時一定寫結束標記到輸出檔最後一行:`drill_exit=<code>`;逾時寫 `drill_exit=TIMEOUT`(含逾時、含本包裝自己的例外 `drill_exit=WRAPPER_ERROR`)。
  3. 逾時 = 判定逾時:不是通過、也不是失敗;據實記錄。本包裝 exit code:正常=子行程 exit code;逾時=124。
  4. 不輪詢:用 Popen.wait(timeout=…)(單一阻塞等待 + 到期處置),不寫 sleep 迴圈檢查檔案。
  5. 逾時處置:只終止【本包裝自己啟動的那一個子行程 pid】(Popen.kill(),**不用 taskkill /T、不 pattern kill**),
     然後唯讀列出仍在的 python 行程(pid/父/啟動時間/命令列)寫進輸出檔,供人逐 pid 判斷;本包裝不替人清別的行程。
"""
import datetime
import subprocess
import sys


def _list_python():
    try:
        out = subprocess.run(['powershell', '-NoProfile', '-Command',
                              "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { '{0}|{1}|{2}|{3}' -f $_.ProcessId,$_.ParentProcessId,$_.CreationDate.ToString('MM-dd HH:mm:ss'),(($_.CommandLine -replace '\\s+',' ')) }"],
                             capture_output=True, encoding='utf-8', errors='replace', timeout=60).stdout
        return [x for x in (out or '').splitlines() if x.strip()]
    except Exception as e:                                         # noqa: BLE001
        return ['(列行程失敗:%s)' % e]


def run_bounded(timeout, outfile, cmd):
    """回 (exit_code_or_marker, 本包裝 exit code)。輸出檔最後一行必為 drill_exit=…。"""
    marker = 'WRAPPER_ERROR'
    rc = 1
    f = open(outfile, 'w', encoding='utf-8', errors='replace')
    try:
        f.write('# run_bounded 開始 %s　逾時 %ss　指令:%s\n' % (datetime.datetime.now().isoformat(timespec='seconds'), timeout, ' '.join(cmd)))
        f.flush()
        p = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
        f.write('# 子行程 pid=%d\n' % p.pid)
        f.flush()
        try:
            code = p.wait(timeout=timeout)
            marker, rc = str(code), code
        except subprocess.TimeoutExpired:
            p.kill()                                    # 只殺自己啟動的這一個 pid,不用 /T
            try:
                p.wait(timeout=30)
            except Exception:                           # noqa: BLE001
                pass
            f.write('\n# 逾時 %ss:已只終止子行程 pid=%d(不用 /T、不 pattern kill);以下為唯讀列出仍在的 python 行程,請人逐 pid 判斷:\n' % (timeout, p.pid))
            for ln in _list_python():
                f.write('#   %s\n' % ln)
            marker, rc = 'TIMEOUT', 124
    except Exception as e:                              # noqa: BLE001
        f.write('\n# 包裝例外:%r\n' % (e,))
        marker, rc = 'WRAPPER_ERROR', 1
    finally:
        f.write('\ndrill_exit=%s\n' % marker)
        f.flush()
        f.close()
    return marker, rc


def main(argv):
    if '--' not in argv or len(argv) < 5:
        print(__doc__)
        return 2
    i = argv.index('--')
    timeout = float(argv[1])
    outfile = argv[2]
    cmd = argv[i + 1:]
    marker, rc = run_bounded(timeout, outfile, cmd)
    print('drill_exit=%s (輸出 %s)' % (marker, outfile))
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv))
