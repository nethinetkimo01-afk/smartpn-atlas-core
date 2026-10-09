# -*- coding: utf-8 -*-
import base64, os
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'poll_129.ps1'), 'rb').read()
if src.startswith(b'\xef\xbb\xbf'): src = src[3:]
b64 = base64.b64encode(src).decode('ascii'); lines = [b64[i:i + 76] for i in range(0, len(b64), 76)]
PS = ("powershell -NoProfile -ExecutionPolicy Bypass -Command \"$b=(Get-Content -LiteralPath '%~f0' | Where-Object { $_.StartsWith('::#') } | ForEach-Object { $_.Substring(3) }) -join ''; "
      "Invoke-Expression ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)))\"")
bat = ['@echo off', 'setlocal', 'title 129 status poll (read-only)', PS, 'if not defined SMARTPN_NOPAUSE pause', 'exit /b 0'] + ['::#' + l for l in lines] + ['']
out = os.path.join(HERE, '129' + '\u72c0\u614b' + '.bat')
open(out, 'wb').write('\r\n'.join(bat).encode('ascii')); print(out, os.path.getsize(out))
