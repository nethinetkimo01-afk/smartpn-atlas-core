# 129狀態 —— 只讀。對 129 的健康頁送一個 GET,量通不通與回應時間,寫「最新.json」(覆蓋),狀態有變才在「歷史.csv」加一行。
# 不設排程、不常駐;只在「你開工先跑一次」或「Jim 手動雙擊」時跑。狀態檔不含任何帳密、資料內容、帳號名(只收下面白名單的欄位)。
$ErrorActionPreference = 'Continue'
$URL = if ($env:SMARTPN_STATUS_URL) { $env:SMARTPN_STATUS_URL } else { 'http://me129:5000/api/health' }
$OUTDIR = if ($env:SMARTPN_STATUS_DIR) { $env:SMARTPN_STATUS_DIR } else { 'D:\smartpn-datacenter\DC\5_產出\129台帳' }
$MAXB = if ($env:SMARTPN_STATUS_MAXBYTES) { [int64]$env:SMARTPN_STATUS_MAXBYTES } else { 1048576 }
$KEYS = @('ok', 'version', 'release_version', 'approved_branch', 'env', 'batch', 'db_file', 'started_at')   # 白名單:只收這幾個欄位
New-Item -ItemType Directory -Force -Path $OUTDIR | Out-Null
$latest = Join-Path $OUTDIR '129狀態_最新.json'
$hist = Join-Path $OUTDIR '129狀態_歷史.csv'
$now = Get-Date
$sw = [Diagnostics.Stopwatch]::StartNew()
$reach = $false; $code = $null; $err = $null; $h = [ordered]@{}
try {
    $r = Invoke-WebRequest -Uri $URL -UseBasicParsing -TimeoutSec 8
    $code = [int]$r.StatusCode
    $reach = ($code -eq 200)
    try {
        $j = $r.Content | ConvertFrom-Json
        foreach ($k in $KEYS) { if ($j.PSObject.Properties.Name -contains $k) { $h[$k] = $j.$k } }
    } catch { $err = '回應不是 JSON' }
} catch {
    $msg = $_.Exception.Message
    $err = if ($msg -match 'timed out|逾時|timeout') { '逾時' } elseif ($msg -match 'refused|拒絕') { '連線被拒' } elseif ($msg -match 'resolve|名稱|找不到|No such host') { '找不到主機' } else { '連不上' }
    if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
}
$sw.Stop()
$cur = [ordered]@{
    checked_at = $now.ToString('yyyy-MM-dd HH:mm:ss')
    url = $URL
    reachable = $reach
    http_status = $code
    response_ms = [int]$sw.ElapsedMilliseconds
    error = $err
    health = $h
}
$json = ($cur | ConvertTo-Json -Depth 5)
[IO.File]::WriteAllText($latest, $json, (New-Object Text.UTF8Encoding $true))     # 覆蓋

# ── 有變才寫歷史:批次 / 版本 / 通不通 任一改變 ──
function KeyOf($reach, $h) { '{0}|{1}|{2}|{3}' -f $reach, $h['batch'], $h['version'], $h['release_version'] }
$newKey = KeyOf $reach $h
$prevKey = $null
if (Test-Path -LiteralPath $hist) {
    $last = Get-Content -LiteralPath $hist -Encoding UTF8 | Select-Object -Last 1
    if ($last -and $last -notmatch '^checked_at') {
        $c = $last.Split(',')
        if ($c.Count -ge 6) { $prevKey = '{0}|{1}|{2}|{3}' -f $c[1], $c[3], $c[4], $c[5] }
    }
}
$wrote = $false
if ($prevKey -ne $newKey) {
    if ((Test-Path -LiteralPath $hist) -and ((Get-Item -LiteralPath $hist).Length -gt $MAXB)) {
        # 超過 1 MB:歸檔成 129狀態_歷史_2026.csv(已有同名就加序號),開新檔
        $yr = $now.Year; $arch = Join-Path $OUTDIR ('129狀態_歷史_' + $yr + '.csv'); $i = 2
        while (Test-Path -LiteralPath $arch) { $arch = Join-Path $OUTDIR ('129狀態_歷史_' + $yr + '_' + $i + '.csv'); $i++ }
        Move-Item -LiteralPath $hist -Destination $arch
        Write-Host ('歷史檔超過 1 MB,已歸檔為:' + $arch)
    }
    if (-not (Test-Path -LiteralPath $hist)) {
        [IO.File]::WriteAllText($hist, "checked_at,reachable,http_status,batch,version,release_version,env,response_ms`r`n", (New-Object Text.UTF8Encoding $true))
    }
    $line = '{0},{1},{2},{3},{4},{5},{6},{7}' -f $cur.checked_at, $reach, $code, $h['batch'], $h['version'], $h['release_version'], $h['env'], $cur.response_ms
    [IO.File]::AppendAllText($hist, $line + "`r`n", (New-Object Text.UTF8Encoding $false))
    $wrote = $true
}
Write-Host ('129 狀態  ' + $cur.checked_at + '   網址 ' + $URL)
Write-Host ('  通不通:' + $(if ($reach) { '通' } else { '不通' }) + '   HTTP ' + $code + '   回應 ' + $cur.response_ms + ' ms' + $(if ($err) { '   (' + $err + ')' } else { '' }))
if ($h.Count -gt 0) { Write-Host ('  健康頁:' + (($h.GetEnumerator() | ForEach-Object { $_.Key + '=' + $_.Value }) -join '  ')) }
Write-Host ('  最新.json 已覆蓋;歷史.csv ' + $(if ($wrote) { '★有變,已加一行' } else { '沒變,沒寫' }))
