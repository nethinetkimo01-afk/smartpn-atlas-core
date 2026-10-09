# -*- coding: utf-8 -*-
"""把 status_129.ps1 包成一支【純 ASCII】的 129現況.bat(單檔、雙擊就跑)。
PowerShell 原始碼以 base64 存在 .bat 尾端的 ::註解行 裡;.bat 本身不含任何中文,所以 cp950 主控台不會誤讀。"""
import base64, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'status_129.ps1'), 'rb').read()
if src.startswith(b'\xef\xbb\xbf'):
    src = src[3:]
b64 = base64.b64encode(src).decode('ascii')
lines = [b64[i:i + 76] for i in range(0, len(b64), 76)]
PSLINE = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"$b=(Get-Content -LiteralPath '%~f0' | Where-Object { $_.StartsWith('::#') } | ForEach-Object { $_.Substring(3) }) -join ''; "
          "Invoke-Expression ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)))\"")
bat = ['@echo off', 'setlocal', 'title 129 status (read-only)',
       'echo.', 'echo   129 status check - READ ONLY. It only prints, it changes nothing.', 'echo.',
       PSLINE, 'echo.', 'if not defined SMARTPN_NOPAUSE pause', 'exit /b 0'] + ['::#' + l for l in lines] + ['']
out = os.path.join(HERE, '129' + '現況' + '.bat')
open(out, 'wb').write('\r\n'.join(bat).encode('ascii'))
print(out, os.path.getsize(out), 'bytes; non-ascii bytes =', sum(1 for c in open(out, 'rb').read() if c > 127))
