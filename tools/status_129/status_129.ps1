# 129 台帳(唯讀)—— 八類:A 機器 B 安裝 C 啟動鏈 D 看門狗 E 網路 F 資料 G 備份 H 舊版
# 規格:規格書修正單_20261009_129台帳與可見性 第一、二節。
# ★全部唯讀:只讀檔、查行程/連線/排程/服務/登錄檔、列資料夾、以唯讀模式開資料庫數筆數;對執行中的服務最多送一個 GET /api/health。
# ★台帳裡不出現密碼、金鑰、雜湊:輸出前逐行過濾,疑似的整行遮蔽。只新增桌面上那一份台帳檔,不改任何別的東西。
$ErrorActionPreference = 'Continue'
$ROOT = if ($env:SMARTPN_ROOT) { $env:SMARTPN_ROOT } else { 'C:\SmartPN' }
$PORT = if ($env:SMARTPN_PORT) { [int]$env:SMARTPN_PORT } else { 5000 }
$OLDBK = if ($env:SMARTPN_OLD_BACKUP_DIR) { $env:SMARTPN_OLD_BACKUP_DIR } else { 'C:\SmartPN_old_backup' }
$OLDROOTS = if ($env:SMARTPN_OLD_ROOTS) { @($env:SMARTPN_OLD_ROOTS -split ';') } else { @('C:\smartpn-atlas-core', 'C:\smartpn-atlas-core_OLD_DISABLED') }
$SHARE = if ($env:SMARTPN_SHARE) { $env:SMARTPN_SHARE } else { '\\172.16.1.222\ME_Storage' }
$APP = Join-Path $ROOT 'app'
$BE = Join-Path $APP 'flask_backend'
$OUT = New-Object System.Collections.Generic.List[string]
$CNT = [ordered]@{ A = 0; B = 0; C = 0; D = 0; E = 0; F = 0; G = 0; H = 0 }
$CUR = ''
$SECRET = '(?i)(password|passwd|pwd|secret|token|api[_-]?key|private[_-]?key|credential|hash)\s*["'']?\s*[:=]'
function Say([string]$s) {
    if ($s -match $SECRET) { $s = '  (這一行疑似密碼/金鑰/雜湊欄,台帳規定不收,已整行遮蔽)' }
    $OUT.Add($s); Write-Host $s
    if ($CUR -and $s.Trim()) { $CNT[$CUR]++ }
}
function Hd([string]$k, [string]$s) { $script:CUR = ''; Say ''; Say ('=' * 72); Say $s; Say ('=' * 72); $script:CUR = $k }
function Human([double]$n) { if ($n -ge 1GB) { '{0:N2} GB' -f ($n / 1GB) } elseif ($n -ge 1MB) { '{0:N1} MB' -f ($n / 1MB) } elseif ($n -ge 1KB) { '{0:N0} KB' -f ($n / 1KB) } else { ('{0:N0} B' -f $n) } }
function Star([string]$t) { if ($t -match 'python|smartpn') { '★' } else { '  ' } }
function ShowFile([string]$path, [int]$max = 80) {
    if (-not (Test-Path -LiteralPath $path)) { Say ('  不存在:' + $path); return }
    $f = Get-Item -LiteralPath $path
    Say ('  路徑:' + $f.FullName + '   大小:' + (Human $f.Length) + '   最後修改:' + $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    try {
        $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
        $ls = @($t -split "`r?`n"); $i = 0
        foreach ($l in $ls) { $i++; if ($i -gt $max) { Say ('    | …(還有 ' + ($ls.Count - $max) + ' 行沒印)'); break }; Say ('    | ' + $l) }
    } catch { Say ('  讀不到:' + $_.Exception.Message) }
}
function ExePathOf([string]$cmd) {
    $c = [Environment]::ExpandEnvironmentVariables($cmd.Trim())
    if ($c -match '^"([^"]+)"') { return $Matches[1] }
    if ($c -match '^([A-Za-z]:\\.+?\.(exe|bat|cmd|ps1|py|vbs|lnk))(\s|$)') { return $Matches[1] }
    return ''
}
function Exists([string]$cmd) {
    $p = ExePathOf $cmd
    if (-not $p) { return '(只有程式名,未驗路徑)' }
    if (Test-Path -LiteralPath $p) { return '路徑存在' } else { return '★路徑不存在' }
}

Say ('129 台帳(唯讀)  ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss') + '   電腦:' + $env:COMPUTERNAME + '   執行者:' + $env:USERDOMAIN + '\' + $env:USERNAME)
$isAdmin = $false
try { $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) } catch {}
Say ('目前是否系統管理員:' + $isAdmin + '(不是的話少數欄位會顯示「查不到」,不影響其他內容)')
Say ('查的位置:安裝資料夾=' + $ROOT + '   埠=' + $PORT + '   舊版備份=' + $OLDBK + '   舊程式=' + ($OLDROOTS -join ' ; '))

# ───────────────────────── A 機器 ─────────────────────────
Hd 'A' 'A. 機器'
try {
    $cs = Get-CimInstance Win32_ComputerSystem -ErrorAction Stop
    Say ('  電腦名稱:' + $cs.Name + '   製造商/型號:' + $cs.Manufacturer + ' / ' + $cs.Model)
    Say ('  在網域底下:' + $cs.PartOfDomain + '   網域或工作群組:' + $cs.Domain)
    Say ('  目前登入者(主控台):' + $(if ($cs.UserName) { $cs.UserName } else { '(沒有人登入主控台)' }))
} catch { Say ('  查不到電腦資訊:' + $_.Exception.Message) }
try {
    $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    Say ('  作業系統:' + $os.Caption + '  版本 ' + $os.Version + '  組建 ' + $os.BuildNumber + '  ' + $os.OSArchitecture + '   上次開機:' + $os.LastBootUpTime.ToString('yyyy-MM-dd HH:mm:ss'))
} catch { Say ('  查不到作業系統:' + $_.Exception.Message) }
try {
    foreach ($ic in @(Get-NetIPConfiguration -ErrorAction Stop | Where-Object { $_.IPv4Address })) {
        $dh = ''; try { $dh = (Get-NetIPInterface -InterfaceIndex $ic.InterfaceIndex -AddressFamily IPv4 -ErrorAction Stop).Dhcp } catch {}
        Say ('  網卡 ' + $ic.InterfaceAlias + ':IP ' + (($ic.IPv4Address | ForEach-Object { $_.IPAddress + '/' + $_.PrefixLength }) -join ',') + '   取得方式:' + $(if ($dh -eq 'Enabled') { 'DHCP' } elseif ($dh -eq 'Disabled') { '固定(手動設定)' } else { '(查不到)' }) + '   閘道:' + (($ic.IPv4DefaultGateway | ForEach-Object { $_.NextHop }) -join ',') + '   DNS:' + (($ic.DNSServer.ServerAddresses) -join ','))
    }
} catch { Say ('  查不到 IP:' + $_.Exception.Message) }
try {
    $lease = & ipconfig /all 2>$null | Select-String -Pattern 'DHCP 伺服器|DHCP Server|租用取得|Lease Obtained|租用到期|Lease Expires' | ForEach-Object { $_.Line.Trim() }
    foreach ($l in $lease) { Say ('  ' + $l) }
} catch {}
try {
    foreach ($d in @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' -ErrorAction Stop)) { Say ('  磁碟 ' + $d.DeviceID + '  總量 ' + (Human $d.Size) + '  可用 ' + (Human $d.FreeSpace) + '  (' + [int](100 * $d.FreeSpace / $d.Size) + '% 可用)') }
} catch { Say ('  查不到磁碟:' + $_.Exception.Message) }
try { $q = & query user 2>$null; if ($q) { Say '  目前登入的使用者(query user):'; $q | ForEach-Object { Say ('    ' + $_.TrimEnd()) } } } catch {}
try {
    $gp = & gpresult /scope computer /r 2>&1 | Select-String -Pattern '已套用的群組原則物件|Applied Group Policy Objects' -Context 0, 6
    if ($gp) { Say '  GPO(電腦範圍,gpresult):'; $gp | ForEach-Object { ($_.Line, $_.Context.PostContext) | ForEach-Object { $_ } } | ForEach-Object { Say ('    ' + ([string]$_).TrimEnd()) } }
    else { Say '  GPO:查不到(沒有系統管理員權限時 gpresult 常讀不到;或這台沒有套用群組原則)。' }
} catch { Say '  GPO:查不到。' }

# ───────────────────────── B 安裝 ─────────────────────────
Hd 'B' 'B. 安裝(INSTALLED.json、程式目錄、版本與批次、內建 Python、埠)'
Say '  --- INSTALLED.json 全文'
ShowFile (Join-Path $ROOT 'INSTALLED.json')
Say ('  程式目錄:' + $APP + '  → ' + $(if (Test-Path -LiteralPath $APP) { '在' } else { '不在' }))
Say '  --- VERSION.json 全文(安裝包打包時記的批次與來源 commit)'
ShowFile (Join-Path $APP 'VERSION.json')
Say '  --- update_state.json(更新鍵記的目前批次)'
ShowFile (Join-Path $BE 'data\update_state.json')
Say '  --- update_source.json / backup_target.json(取包與備份的共享位址設定)'
ShowFile (Join-Path $BE 'update_source.json')
ShowFile (Join-Path $BE 'backup_target.json')
$PY = if ($env:SMARTPN_PYTHON) { $env:SMARTPN_PYTHON } else { Join-Path $ROOT 'python\python.exe' }
if (Test-Path -LiteralPath $PY) {
    try { $pv = & $PY --version 2>&1 | Out-String; Say ('  內建 Python:' + $PY + '   ' + $pv.Trim()) } catch { Say ('  內建 Python 在,但跑不起來:' + $_.Exception.Message) }
} else { Say ('  內建 Python:不存在(' + $PY + ')') }
Say ('  使用的埠:安裝記錄寫 ' + $(try { (Get-Content -LiteralPath (Join-Path $ROOT 'INSTALLED.json') -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json).port } catch { '(讀不到)' }) + ';此次查的是 ' + $PORT)

# ───────────────────────── C 啟動鏈 ─────────────────────────
Hd 'C' 'C. 啟動鏈(四種全列,不過濾名稱):a 排程  b 自動啟動的服務  c 啟動資料夾  d 登錄檔 Run / RunOnce'
Say '【C-a 排程】「不是 Microsoft 內建」的全部列出(不過濾名稱);Microsoft 內建的只報數量'
try {
    $tasks = @(Get-ScheduledTask -ErrorAction Stop)
    $ms = @($tasks | Where-Object { $_.TaskPath -like '\Microsoft\*' })
    $other = @($tasks | Where-Object { $_.TaskPath -notlike '\Microsoft\*' })
    Say ('  排程共 ' + $tasks.Count + ' 個;其中 Microsoft 內建 ' + $ms.Count + ' 個(不逐項列),其餘 ' + $other.Count + ' 個全部列出:')
    foreach ($t in $other) {
        $info = $null; try { $info = Get-ScheduledTaskInfo -TaskName $t.TaskName -TaskPath $t.TaskPath -ErrorAction Stop } catch {}
        Say ('  ' + $t.TaskPath + $t.TaskName + '   狀態:' + $t.State + '   ' + $(if ($t.Settings.Enabled) { '【啟用】' } else { '【停用】' }))
        foreach ($a in $t.Actions) {
            $cmdline = (([string]$a.Execute) + ' ' + ([string]$a.Arguments)).Trim()
            Say ('      動作:' + $cmdline + '    ← ' + (Exists ([string]$a.Execute)) + $(if ($a.WorkingDirectory) { '   起始於:' + $a.WorkingDirectory + ' ← ' + $(if (Test-Path -LiteralPath $a.WorkingDirectory) { '存在' } else { '★不存在' }) } else { '' }))
        }
        Say ('      觸發:' + (($t.Triggers | ForEach-Object { $_.CimClass.CimClassName -replace 'MSFT_Task|Trigger', '' }) -join ', ') + '   身分:' + $t.Principal.UserId + ' (' + $t.Principal.LogonType + ')' + $(if ($info) { '   上次:' + $info.LastRunTime + ' 結果碼 ' + $info.LastTaskResult } else { '' }))
    }
} catch { Say ('  Get-ScheduledTask 不能用:' + $_.Exception.Message) }
Say ''
Say '【C-b Windows 服務】啟動類型「自動」的全部列出(★ = 路徑含 python 或 smartpn)'
try {
    $svc = @(Get-CimInstance Win32_Service -Filter "StartMode='Auto'" -ErrorAction Stop | Sort-Object Name)
    Say ('  共 ' + $svc.Count + ' 個;標 ★ 的 ' + @($svc | Where-Object { $_.PathName -match 'python|smartpn' }).Count + ' 個')
    foreach ($v in $svc) { Say ('  ' + (Star $v.PathName) + ' ' + $v.Name + ' [' + $v.State + '] 帳號:' + $v.StartName + '   ' + $v.PathName + '   ← ' + (Exists $v.PathName)) }
} catch { Say ('  查不到服務:' + $_.Exception.Message) }
Say ''
Say '【C-c 啟動資料夾】全使用者 與 目前使用者'
$wsh = $null; try { $wsh = New-Object -ComObject WScript.Shell } catch {}
foreach ($sd in @(@('全使用者', (Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Startup')), @(('目前使用者(' + $env:USERNAME + ')'), (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\Startup')))) {
    Say ('  ' + $sd[0] + ':' + $sd[1])
    if (-not (Test-Path -LiteralPath $sd[1])) { Say '    (資料夾不存在)'; continue }
    $items = @(Get-ChildItem -LiteralPath $sd[1] -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' })
    if ($items.Count -eq 0) { Say '    (空的)'; continue }
    foreach ($it in $items) {
        $tgt = '(不是捷徑,檔案本身就是啟動項)'
        if ($it.Extension -ieq '.lnk' -and $wsh) { try { $l = $wsh.CreateShortcut($it.FullName); $tgt = '指向:' + $l.TargetPath + ' ' + $l.Arguments + '  ← ' + $(if (Test-Path -LiteralPath $l.TargetPath) { '路徑存在' } else { '★路徑不存在' }) } catch { $tgt = '(捷徑讀不出來)' } }
        Say ('    ' + (Star ($it.FullName + ' ' + $tgt)) + ' ' + $it.Name + '   ' + $tgt + '   修改:' + $it.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    }
}
Say ''
Say '【C-d 登錄檔 Run / RunOnce】HKLM 與 HKCU'
foreach ($rk in @('HKLM:\Software\Microsoft\Windows\CurrentVersion\Run', 'HKLM:\Software\Microsoft\Windows\CurrentVersion\RunOnce', 'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run', 'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\RunOnce', 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run', 'HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce')) {
    Say ('  ' + $rk)
    try {
        if (-not (Test-Path -LiteralPath $rk)) { Say '    (這個登錄鍵不存在)'; continue }
        $k = Get-Item -LiteralPath $rk -ErrorAction Stop
        $names = @($k.GetValueNames() | Where-Object { $_ -ne '' })
        if ($names.Count -eq 0) { Say '    (空的)'; continue }
        foreach ($n in $names) { $v = [string]$k.GetValue($n, '', 'DoNotExpandEnvironmentNames'); Say ('    ' + (Star $v) + ' ' + $n + '  =  ' + $v + '   ← ' + (Exists $v)) }
    } catch { Say ('    讀不到:' + $_.Exception.Message) }
}

# ───────────────────────── D 看門狗 ─────────────────────────
Hd 'D' 'D. 看門狗(watchdog.py 設定、watchdog_status.json、log 尾段、重啟次數)'
$wd = Join-Path $BE 'watchdog.py'
if (Test-Path -LiteralPath $wd) {
    Say ('  watchdog.py:' + $wd + '   大小 ' + (Human (Get-Item -LiteralPath $wd).Length) + '   修改 ' + (Get-Item -LiteralPath $wd).LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    Say '  設定值(程式裡的常數宣告,逐行):'
    Get-Content -LiteralPath $wd -Encoding UTF8 | Select-String -Pattern '^(PORT|INTERVAL|MAX_FAILS|LOG_MAX_BYTES|LOG_KEEP|SERVE_PY|BOOT_LOG|LOCK_FILE|STATUS_FILE|LOG_FILE|PYTHON)\s*=' | ForEach-Object { Say ('    ' + $_.Line.Trim()) }
} else { Say ('  watchdog.py 不存在:' + $wd) }
Say '  --- watchdog_status.json 全文'
ShowFile (Join-Path $BE 'watchdog_status.json')
Say '  --- watchdog.lock(裡面的行程編號還活著嗎)'
$lock = Join-Path $BE 'watchdog.lock'
if (Test-Path -LiteralPath $lock) {
    $lp = (Get-Content -LiteralPath $lock -Encoding UTF8 -TotalCount 1)
    Say ('  內容:' + $lp + '   → ' + $(if ($lp -match '^\d+$' -and (Get-Process -Id ([int]$lp) -ErrorAction SilentlyContinue)) { '該行程還活著(' + (Get-Process -Id ([int]$lp)).ProcessName + ')' } else { '該行程不在(鎖是舊的)' }))
} else { Say '  watchdog.lock 不存在' }
$wl = Join-Path $BE 'watchdog.log'
if (Test-Path -LiteralPath $wl) {
    Say ('  --- watchdog.log 最後 40 行(檔 ' + (Human (Get-Item -LiteralPath $wl).Length) + ')')
    Get-Content -LiteralPath $wl -Tail 40 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Say ('    ' + $_) }
    $restarts = 0
    foreach ($lf in @($wl, ($wl + '.1'), ($wl + '.2'), ($wl + '.3'))) { if (Test-Path -LiteralPath $lf) { $restarts += @(Select-String -LiteralPath $lf -Pattern 'restarting Flask|重啟' -ErrorAction SilentlyContinue).Count } }
    Say ('  重啟次數(watchdog.log 與轉存檔裡「restarting」出現的次數):' + $restarts)
} else { Say '  watchdog.log 不存在' }
$bl = Join-Path $BE 'flask_boot.log'
if (Test-Path -LiteralPath $bl) { Say ('  --- flask_boot.log 最後 15 行'); Get-Content -LiteralPath $bl -Tail 15 -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Say ('    ' + $_) } }

# ───────────────────────── E 網路 ─────────────────────────
Hd 'E' ('E. 網路(' + $PORT + ' 埠誰在聽、防火牆相關規則、共享連得到嗎)')
try { $ls = @(Get-NetTCPConnection -LocalPort $PORT -State Listen -ErrorAction Stop) } catch { $ls = @() }
if ($ls.Count -eq 0) { Say ('  沒有任何程式在聽 ' + $PORT + '(這個埠現在是空的)') }
else {
    foreach ($pid_ in ($ls | Select-Object -ExpandProperty OwningProcess -Unique)) {
        Say ('  PID ' + $pid_)
        try {
            $w = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $pid_) -ErrorAction Stop
            Say ('    程式:' + $w.Name + '   路徑:' + $(if ($w.ExecutablePath) { $w.ExecutablePath } else { '(查不到)' }))
            Say ('    命令列:' + $(if ($w.CommandLine) { $w.CommandLine } else { '(查不到)' }))
            Say ('    啟動時間:' + $(if ($w.CreationDate) { $w.CreationDate.ToString('yyyy-MM-dd HH:mm:ss') } else { '(查不到)' }))
            try { $o = Invoke-CimMethod -InputObject $w -MethodName GetOwner -ErrorAction Stop; Say ('    以誰的身分:' + $o.Domain + '\' + $o.User) } catch { Say '    以誰的身分:(查不到)' }
            $pp = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $w.ParentProcessId) -ErrorAction SilentlyContinue
            Say ('    父行程:' + $w.ParentProcessId + ' ' + $(if ($pp) { $pp.Name + '  ' + $pp.CommandLine } else { '(已不在)' }))
        } catch { Say ('    查行程失敗:' + $_.Exception.Message) }
    }
    Say '  --- 同一台上 serve.py / watchdog.py / boot.py 行程(全部)'
    try { foreach ($r in @(Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object { $_.CommandLine -match 'serve\.py|watchdog\.py|boot\.py' -and $_.Name -match 'python|cmd' })) { Say ('    PID ' + $r.ProcessId + ' ' + $r.Name + ' 起:' + $(if ($r.CreationDate) { $r.CreationDate.ToString('yyyy-MM-dd HH:mm:ss') } else { '?' }) + '  ' + $r.CommandLine) } } catch {}
    Say '  --- 對本機這個埠送一個唯讀的 GET /api/health'
    try { $r = Invoke-WebRequest -Uri ('http://127.0.0.1:' + $PORT + '/api/health') -UseBasicParsing -TimeoutSec 8; Say ('    HTTP ' + $r.StatusCode + '  ' + ($r.Content -replace "[\r\n]+", ' ')) } catch { Say ('    沒回應或錯誤:' + $_.Exception.Message) }
}
Say '  --- 防火牆:名稱含 SmartPN 的規則,或埠含本埠的規則(只讀)'
try {
    $fr = @(Get-NetFirewallRule -ErrorAction Stop | Where-Object { $_.DisplayName -match 'SmartPN|Atlas' } )
    $byPort = @(Get-NetFirewallPortFilter -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -eq [string]$PORT } | ForEach-Object { Get-NetFirewallRule -AssociatedNetFirewallPortFilter $_ -ErrorAction SilentlyContinue })
    $all = @($fr + $byPort | Sort-Object DisplayName -Unique)
    if ($all.Count -eq 0) { Say '    (沒有符合的規則)' }
    foreach ($r in $all) { $pf = $r | Get-NetFirewallPortFilter; $af = $r | Get-NetFirewallAddressFilter; Say ('    ' + $r.DisplayName + '  [' + $(if ($r.Enabled -eq 'True') { '啟用' } else { '停用' }) + ' ' + $r.Direction + ' ' + $r.Action + ']  協定 ' + $pf.Protocol + ' 埠 ' + $pf.LocalPort + '  來源 ' + (($af.RemoteAddress) -join ',')) }
    foreach ($p in @(Get-NetFirewallProfile -ErrorAction SilentlyContinue)) { Say ('    設定檔 ' + $p.Name + ':防火牆 ' + $(if ($p.Enabled -eq 'True') { '開' } else { '★關' })) }
} catch { Say ('    查不到防火牆規則:' + $_.Exception.Message) }
Say ('  --- 共享 ' + $SHARE + '(只讀測試;★寫入測試不在這支唯讀腳本裡,要測請跑現場體檢)')
try {
    $okr = $false; $err = ''
    try { $okr = Test-Path -LiteralPath $SHARE -ErrorAction Stop } catch { $err = $_.Exception.Message }
    Say ('    讀得到(路徑存在):' + $okr + $(if ($err) { '   錯誤:' + $err } else { '' }))
    if ($okr) { try { $n = @(Get-ChildItem -LiteralPath $SHARE -ErrorAction Stop).Count; Say ('    列得出內容:是(第一層 ' + $n + ' 項)') } catch { Say ('    列得出內容:否 — ' + $_.Exception.Message) } }
    Say ('    讀取用的身分:這支腳本是 ' + $env:USERDOMAIN + '\' + $env:USERNAME + ' 在跑;服務與排程跑的是 SYSTEM(對共享的存取等於電腦帳號,見 C-a 各排程的「身分」欄)')
} catch { Say ('    共享檢查失敗:' + $_.Exception.Message) }

# ───────────────────────── F 資料 ─────────────────────────
Hd 'F' 'F. 資料(資料庫路徑與大小、每張表筆數、鞋型/Model/ART、EOLR 60 與 120、缺 MP)'
$DB = Join-Path $BE 'data\atlas.db'
if ($env:SMARTPN_DB) { $DB = $env:SMARTPN_DB }
if (Test-Path -LiteralPath $DB) {
    $dbi = Get-Item -LiteralPath $DB
    Say ('  資料庫:' + $DB + '   大小 ' + (Human $dbi.Length) + '   最後修改 ' + $dbi.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    foreach ($sfx in '-wal', '-shm') { if (Test-Path -LiteralPath ($DB + $sfx)) { Say ('  ' + (Split-Path ($DB + $sfx) -Leaf) + '   ' + (Human (Get-Item -LiteralPath ($DB + $sfx)).Length)) } }
    $pyx = $null
    if (Test-Path -LiteralPath $PY) { $pyx = $PY } elseif (Get-Command python -ErrorAction SilentlyContinue) { $pyx = (Get-Command python).Source }
    if ($pyx) {
        $code = @'
import sqlite3, sys, json
p = sys.argv[1]
import os
# 唯讀、而且不留任何痕跡:有服務在用(-wal 非空或 -shm 存在)就照一般唯讀開(那兩個檔本來就在,不會新增);
# 沒有服務在用就用 immutable=1(完全不碰 -wal / -shm,不會新建檔案)。
live = (os.path.exists(p + '-wal') and os.path.getsize(p + '-wal') > 0) or os.path.exists(p + '-shm')
q = '?mode=ro' if live else '?mode=ro&immutable=1'
c = sqlite3.connect('file:' + p.replace('\\', '/') + q, uri=True)
tabs = [r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
out = {'tables': {t: c.execute('select count(*) from "%s"' % t).fetchone()[0] for t in tabs}}
def has(t): return t in tabs
if has('model'):
    out['models'] = c.execute('select count(*) from model').fetchone()[0]
    segs = ('cutting', 'stitching', 'assembly', 'stf')
    present = {}
    if has('model_ie_process'):
        for mid, seg in c.execute('select distinct model_id, segment from model_ie_process'):
            present.setdefault(mid, set()).add(seg)
        out['eolr_models'] = dict(c.execute('select a.eolr, count(distinct p.model_id) from model_ie_row_actual a join model_ie_process p on p.id = a.row_id group by a.eolr').fetchall()) if has('model_ie_row_actual') else {}
    miss = []
    for mid, key in c.execute('select id, model_key from model order by id'):
        have = present.get(mid, set())
        lack = [s for s in segs if s not in have]
        if lack:
            miss.append({'model_key': key, 'lacking': lack})
    out['missing'] = miss
if has('ob_articles'):
    out['arts'] = c.execute('select count(distinct art) from ob_articles').fetchone()[0]
if has('ob_header'):
    out['headers'] = c.execute('select count(*) from ob_header').fetchone()[0]
    out['header_eolr'] = dict(c.execute('select eolr, count(*) from ob_header group by eolr').fetchall())
    out['header_names'] = c.execute('select count(distinct model_name) from ob_header').fetchone()[0]
print(json.dumps(out, ensure_ascii=True))
'@
        try {
            $raw = $code | & $pyx - $DB 2>&1 | Out-String
            $j = $raw | ConvertFrom-Json
            Say ('  每一張表的筆數(' + $j.tables.PSObject.Properties.Name.Count + ' 張):')
            foreach ($pr in $j.tables.PSObject.Properties) { Say ('    ' + $pr.Name.PadRight(34) + $pr.Value) }
            if ($null -ne $j.models) { Say ('  Model 共 ' + $j.models + ' 個') }
            if ($null -ne $j.headers) { Say ('  鞋型(ob_header)共 ' + $j.headers + ' 筆,不同鞋型名稱 ' + $j.header_names + ' 個;依 EOLR:' + (($j.header_eolr.PSObject.Properties | ForEach-Object { $_.Name + '=' + $_.Value }) -join '  ')) }
            if ($null -ne $j.arts) { Say ('  ART(不同)共 ' + $j.arts + ' 個') }
            if ($null -ne $j.eolr_models) { Say ('  有工序明細的 Model 數,依 EOLR:' + (($j.eolr_models.PSObject.Properties | ForEach-Object { 'EOLR ' + $_.Name + ' = ' + $_.Value + ' 個' }) -join '  ')) }
            if ($null -ne $j.missing) {
                Say ('  缺 MP(某一段完全沒有工序明細)的 Model:' + @($j.missing).Count + ' 個')
                foreach ($m in $j.missing) { Say ('    ' + $m.model_key + '   缺:' + ($m.lacking -join '/')) }
            }
        } catch { Say ('  讀資料庫失敗:' + $_.Exception.Message + ' | ' + ($raw -replace "[\r\n]+", ' ')) }
    } else { Say '  找不到 Python,沒辦法數每張表的筆數(內建 Python 不在、PATH 上也沒有)。' }
} else { Say ('  資料庫不存在:' + $DB) }

# ───────────────────────── G 備份 ─────────────────────────
Hd 'G' 'G. 備份(目的地設定、現有備份、備份排程、舊版備份資料夾)'
Say '  --- 備份目的地設定(backup_target.json)'
ShowFile (Join-Path $BE 'backup_target.json')
foreach ($bd in @((Join-Path $BE 'data\auto_backup'), (Join-Path $BE 'data\backup'), (Join-Path $ROOT 'backup'))) {
    Say ('  備份資料夾 ' + $bd + ' → ' + $(if (Test-Path -LiteralPath $bd) { '在' } else { '不在' }))
    if (Test-Path -LiteralPath $bd) {
        $fs = @(Get-ChildItem -LiteralPath $bd -File -Recurse -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
        Say ('    共 ' + $fs.Count + ' 個檔,合計 ' + (Human (($fs | Measure-Object Length -Sum).Sum)))
        foreach ($f in ($fs | Select-Object -First 25)) { Say ('    - ' + $f.Name + '   ' + (Human $f.Length) + '   ' + $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')) }
        if ($fs.Count -gt 25) { Say ('    …還有 ' + ($fs.Count - 25) + ' 個沒列') }
    }
}
Say '  --- 備份排程(名稱含 Backup 或動作含 backup 的,非 Microsoft 內建)'
try { $bt = @(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskPath -notlike '\Microsoft\*' -and ($_.TaskName -match 'backup|備份' -or (($_.Actions | ForEach-Object { [string]$_.Execute + ' ' + [string]$_.Arguments }) -join ' ') -match 'backup') })
    if ($bt.Count -eq 0) { Say '    (沒有)' }
    foreach ($t in $bt) { $i2 = $null; try { $i2 = Get-ScheduledTaskInfo -TaskName $t.TaskName -TaskPath $t.TaskPath -ErrorAction Stop } catch {}; Say ('    ' + $t.TaskName + '  [' + $t.State + ']  觸發:' + (($t.Triggers | ForEach-Object { $_.CimClass.CimClassName -replace 'MSFT_Task|Trigger', '' }) -join ',') + $(if ($i2) { '  上次:' + $i2.LastRunTime + ' 結果 ' + $i2.LastTaskResult + ' 下次:' + $i2.NextRunTime } else { '' })) }
} catch { Say '    查不到排程' }
foreach ($d in @($OLDBK, (Join-Path $ROOT 'backup_old'))) {
    Say ('  ' + $d + ' → ' + $(if (Test-Path -LiteralPath $d) { '在' } else { '不在' }))
    if (Test-Path -LiteralPath $d) {
        $it = Get-Item -LiteralPath $d
        Say ('    建立:' + $it.CreationTime.ToString('yyyy-MM-dd HH:mm:ss') + '   最後修改:' + $it.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
        $all = @(Get-ChildItem -LiteralPath $d -Recurse -File -Force -ErrorAction SilentlyContinue)
        Say ('    共 ' + $all.Count + ' 個檔,合計 ' + (Human (($all | Measure-Object Length -Sum).Sum)))
        Get-ChildItem -LiteralPath $d -Force -ErrorAction SilentlyContinue | ForEach-Object {
            if ($_.PSIsContainer) { $sub = @(Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue); Say ('      [資料夾] ' + $_.Name + '   ' + $sub.Count + ' 個檔,' + (Human (($sub | Measure-Object Length -Sum).Sum)) + '   修改:' + $_.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')); Get-ChildItem -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue | Select-Object -First 12 | ForEach-Object { Say ('          - ' + $_.Name + '   ' + $(if ($_.PSIsContainer) { '[資料夾]' } else { Human $_.Length }) + '   ' + $_.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')) } }
            else { Say ('      [檔案] ' + $_.Name + '   ' + (Human $_.Length) + '   ' + $_.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')) }
        }
    }
}

# ───────────────────────── H 舊版 ─────────────────────────
Hd 'H' 'H. 舊版(舊程式目錄、舊資料庫、舊版 commit、舊版自啟點)'
foreach ($or in $OLDROOTS) {
    Say ('  舊程式目錄 ' + $or + ' → ' + $(if (Test-Path -LiteralPath $or) { '在' } else { '不在' }))
    if (-not (Test-Path -LiteralPath $or)) { continue }
    $ob = Join-Path $or 'flask_backend'
    Say ('    flask_backend:' + $(if (Test-Path -LiteralPath $ob) { '在' } else { '不在' }) + '   serve.py:' + (Test-Path -LiteralPath (Join-Path $ob 'serve.py')) + '  watchdog.py:' + (Test-Path -LiteralPath (Join-Path $ob 'watchdog.py')) + '  start.bat:' + (Test-Path -LiteralPath (Join-Path $ob 'start.bat')))
    foreach ($db in @(Get-ChildItem -LiteralPath (Join-Path $ob 'data') -Filter '*.db' -File -ErrorAction SilentlyContinue)) { Say ('    舊資料庫:' + $db.FullName + '   ' + (Human $db.Length) + '   修改 ' + $db.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')) }
    $gh = Join-Path $or '.git\HEAD'
    if (Test-Path -LiteralPath $gh) {
        $head = (Get-Content -LiteralPath $gh -TotalCount 1 -Encoding UTF8).Trim()
        $sha = $head
        if ($head -match '^ref:\s*(.+)$') {
            $refname = $Matches[1]
            $rf = Join-Path $or ('.git\' + ($refname -replace '/', '\'))
            if (Test-Path -LiteralPath $rf) { $sha = $head + '  →  ' + (Get-Content -LiteralPath $rf -TotalCount 1 -Encoding UTF8).Trim() }
            else { $pk = Join-Path $or '.git\packed-refs'; if (Test-Path -LiteralPath $pk) { $ln = Select-String -LiteralPath $pk -Pattern ([regex]::Escape($refname)) -ErrorAction SilentlyContinue | Select-Object -First 1; if ($ln) { $sha = $head + '  →  ' + ($ln.Line.Split(' ')[0]) } } }
        }
        Say ('    舊版 commit(.git\HEAD):' + $sha)
    } else { Say '    沒有 .git\HEAD(查不到舊版 commit)' }
    $rg = Join-Path $or 'RELEASE_GATE.json'
    if (Test-Path -LiteralPath $rg) { Say '    RELEASE_GATE.json 全文:'; ShowFile $rg 30 }
}
Say '  --- 舊版自啟點(命令含舊程式目錄,或含 serve.py / watchdog.py / start.bat 且不在新安裝目錄底下的排程)'
$oldHits = 0
try {
    foreach ($t in @(Get-ScheduledTask -ErrorAction Stop | Where-Object { $_.TaskPath -notlike '\Microsoft\*' })) {
        $blob = ($t.Actions | ForEach-Object { [string]$_.Execute + ' ' + [string]$_.Arguments + ' ' + [string]$_.WorkingDirectory }) -join ' '
        $hit = $false
        foreach ($or in $OLDROOTS) { if ($blob -match [regex]::Escape($or)) { $hit = $true } }
        if (-not $hit -and $blob -match 'serve\.py|watchdog\.py|start\.bat' -and $blob -notmatch [regex]::Escape($ROOT)) { $hit = $true }
        if ($hit) { $oldHits++; Say ('    排程 ' + $t.TaskName + '  [' + $t.State + ']  ' + $blob.Trim()) }
    }
} catch {}
if ($oldHits -eq 0) { Say '    (排程裡沒有指向舊程式的;服務、啟動資料夾、Run 鍵請看 C 類各項)' }

# ───────────────────────── 收尾 ─────────────────────────
$script:CUR = ''
Say ''
Say ('八類是否都有內容(每類印出的行數):' + (($CNT.GetEnumerator() | ForEach-Object { $_.Key + '=' + $_.Value }) -join '  '))
$empty = @($CNT.GetEnumerator() | Where-Object { $_.Value -lt 3 } | ForEach-Object { $_.Key })
if ($empty.Count -gt 0) { Say ('★這幾類幾乎是空的:' + ($empty -join ',') + '(請看該類最前面的說明)') }
Say '(以上全部是唯讀查詢,沒有改任何東西。台帳裡沒有密碼、金鑰、雜湊:疑似的行已整行遮蔽。)'
$stamp = (Get-Date).ToString('yyyyMMdd_HHmm')
$desk = [Environment]::GetFolderPath('Desktop')
if (-not $desk -or -not (Test-Path -LiteralPath $desk)) { $desk = $env:USERPROFILE }
$dest = Join-Path $desk ('129台帳_' + $stamp + '.txt')
try {
    [System.IO.File]::WriteAllText($dest, ($OUT -join "`r`n") + "`r`n", (New-Object System.Text.UTF8Encoding $true))
    Write-Host ''
    Write-Host ('已存一份到:' + $dest + '  (把這個檔的內容整份複製貼回對話即可)')
} catch { Write-Host ('桌面存檔失敗(畫面上的內容照樣可以複製):' + $_.Exception.Message) }
