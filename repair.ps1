# Breaks the network of this machine in every way the repair knows, one at a
# time: the problem must be named, repaired, and possible to put back.
$ErrorActionPreference = 'Stop'
$core = "$PWD\core.exe"; $data = "$PWD\data"
$failed = 0
function Core { param([string[]]$Rest) & $core -data-dir $data -network @Rest 2>&1 | ForEach-Object { "$_" } }
function Found { (Core check | Where-Object { $_ -like '{*' } | ConvertFrom-Json).Problems | Where-Object { $_ } }
function Wait-Net { foreach ($i in 1..30) { if (Test-NetConnection 1.1.1.1 -Port 443 -InformationLevel Quiet -WarningAction SilentlyContinue) { return }; Start-Sleep 1 } }
function Try-Fault([string]$Id, [scriptblock]$Break, [scriptblock]$State, [scriptblock]$Clean) {
  $clock = [Diagnostics.Stopwatch]::StartNew()
  try {
    $good = "$(& $State)"
    & $Break | Out-Null
    $broken = "$(& $State)"
    $seen = Found
    if ($seen.ID -notcontains $Id) { throw "not found, saw: $($seen | ConvertTo-Json -Compress)" }
    $fix = Core fix, $Id
    $fixed = "$(& $State)"
    if (($fix | Select-Object -Last 1) -notlike '*"fixed":true*') { throw "not repaired: $fix" }
    $left = Found
    if ($left.ID -contains $Id) { throw 'still there after the repair' }
    $undo = Core undo
    $undone = "$(& $State)"
    "ok   $Id  $([int]$clock.Elapsed.TotalSeconds) s  subject: $(($seen | Where-Object ID -eq $Id).Subject)"
    "     was [$good] broken [$broken] repaired [$fixed] put back [$undone] $undo"
  } catch { $script:failed++; "FAIL ${Id}: $_"; Core check }
  finally { try { & $Clean | Out-Null } catch { "clean: $_" }; Wait-Net; Remove-Item -Recurse -Force $data -ErrorAction SilentlyContinue }
}

$route = Get-NetRoute -DestinationPrefix 0.0.0.0/0 | Sort-Object RouteMetric | Select-Object -First 1
$card = $route.InterfaceIndex; $name = (Get-NetAdapter -InterfaceIndex $card).Name
$own = (Get-NetIPAddress -InterfaceIndex $card -AddressFamily IPv4 | Select-Object -First 1)
"card $name, address $($own.IPAddress)/$($own.PrefixLength), gateway $($route.NextHop)"
"untouched: $((Core check) -join ' ')"

Try-Fault 'system-proxy-dead' { netsh winhttp set proxy 127.0.0.1:9 '<local>' } { (netsh winhttp show proxy) -join ' ' } { netsh winhttp reset proxy }
Try-Fault 'dns-static-dead' { Set-DnsClientServerAddress -InterfaceIndex $card -ServerAddresses 192.0.2.53, 192.0.2.54 } `
  { (Get-DnsClientServerAddress -InterfaceIndex $card -AddressFamily IPv4).ServerAddresses -join ',' } { Set-DnsClientServerAddress -InterfaceIndex $card -ResetServerAddresses }
Try-Fault 'dns-rule-leftover' { Add-DnsClientNrptRule -Namespace '.' -NameServers 192.0.2.55 } `
  { (Get-DnsClientNrptRule | ForEach-Object { "$($_.Namespace) $($_.NameServers) $($_.Comment)" }) -join ',' } { Get-DnsClientNrptRule | Remove-DnsClientNrptRule -Force }
$hosts = "$env:SystemRoot\System32\drivers\etc\hosts"; $was = [IO.File]::ReadAllBytes($hosts)
Try-Fault 'hosts-dead' { Add-Content $hosts "`r`n0.0.0.0 ads.invalid`r`n192.0.2.80 example.com www.example.com" } { (Get-Content $hosts | Where-Object { $_ -match '192.0.2|ads' }) -join ' / ' } { [IO.File]::WriteAllBytes($hosts, $was) }
Try-Fault 'clock-wrong' { Set-Date (Get-Date).AddMinutes(-47) } { (Get-Date).ToString('HH:mm') } { w32tm /resync /force }
Try-Fault 'service-disabled' { Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\BFE Start 4 } { (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\BFE).Start } { Set-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\BFE Start 2 }
# The switch of a cloud answers for every address, so the silent gateway is behind an adapter of the machine itself.
$inner = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceIndex -ne $card -and $_.IPAddress -notmatch '^(127|169\.254)\.' } | Select-Object -First 1
"inner adapter: $($inner.InterfaceAlias) $($inner.IPAddress)/$($inner.PrefixLength)"
$parts = $inner.IPAddress.Split('.'); $silent = "$($parts[0]).$($parts[1]).$($parts[2]).$(([int]$parts[3] + 9) % 250 + 1)"
# What a VPN client leaves behind: two halves of the internet, both narrower than the default route.
Try-Fault 'route-leftover' { route -p add 0.0.0.0 mask 128.0.0.0 $silent; route -p add 128.0.0.0 mask 128.0.0.0 $silent } `
  { (Get-Item HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\PersistentRoutes).Property -join ' ' } `
  { route delete 0.0.0.0 mask 128.0.0.0 $silent; route delete 128.0.0.0 mask 128.0.0.0 $silent }
Try-Fault 'no-address' { ipconfig /release } { (Get-NetIPAddress -InterfaceIndex $card -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress } { ipconfig /renew }
Try-Fault 'adapter-disabled' { Get-NetAdapter -Physical | Disable-NetAdapter -Confirm:$false } { (Get-NetAdapter -Physical | ForEach-Object { "$($_.Name) $($_.Status)" }) -join ',' } { Get-NetAdapter -Physical | Enable-NetAdapter }
"untouched: $((Core check) -join ' ')"
"failed: $failed"
exit $failed
