
Write-Host '=== NETWORK HARDENING EXECUTION ==='
Write-Host ''
Write-Host '[ACTION 1] Binding Ollama to localhost...'
[System.Environment]::SetEnvironmentVariable('OLLAMA_HOST', '127.0.0.1', 'User')
Write-Host 'Environment variable OLLAMA_HOST set to 127.0.0.1'
Write-Host 'Restarting Ollama service...'
Stop-Process -Name ollama -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
$ollamaPath = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
Start-Process -FilePath $ollamaPath -ArgumentList 'serve' -WindowStyle Hidden
Write-Host 'Ollama restarted with localhost binding'
Write-Host ''
Write-Host '[ACTION 2] Disabling SMB (port 445)...'
netsh advfirewall firewall add rule name='Block_SMB_445' dir=in action=block protocol=TCP localport=445
Write-Host 'SMB blocked via firewall rule'
Write-Host ''
Write-Host '[VERIFY]'
Write-Host ('Ollama env: ' + [System.Environment]::GetEnvironmentVariable('OLLAMA_HOST', 'User'))
netsh advfirewall firewall show rule name='Block_SMB_445'
Write-Host ''
Write-Host '[INTERNET CHECK]'
$ping = Test-Connection -ComputerName 8.8.8.8 -Count 1 -Quiet
Write-Host ('Internet accessible: ' + $ping)
Write-Host 'DONE'
