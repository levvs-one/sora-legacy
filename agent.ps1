# Runs what vm.py queues and sends the output back. PowerShell 2.
$server = 'http://10.0.2.2:8000'
$client = New-Object Net.WebClient
$client.Encoding = [Text.Encoding]::UTF8
while ($true) {
    try {
        $command = $client.DownloadString("$server/next")
        if ($command) {
            [IO.File]::WriteAllText('C:\agent\command.ps1', $command, (New-Object Text.UTF8Encoding $true))
            $output = & powershell -NoProfile -ExecutionPolicy Bypass -File C:\agent\command.ps1 2>&1 | Out-String
            [void]$client.UploadString("$server/done", "$output")
        }
    } catch { }
    Start-Sleep -Seconds 1
}
