#Requires -RunAsAdministrator
# ============================================================
# ANAKARA v6.0 Native Binary Service Installer
# Run as Administrator from: C:\UMBRA_CORE\ANAKARA\
# ============================================================

$ErrorActionPreference = "Stop"
$ANAKARA_DIR = "C:\UMBRA_CORE\ANAKARA"
$BINARY = Join-Path $ANAKARA_DIR "anakara_core.exe"
$SERVICE_NAME = "ANAKARA"
$DISPLAY_NAME = "ANAKARA Sovereign Daemon v6.0"
$DESCRIPTION = "ANAKARA Native Binary Core - Polymorphic Execution Engine"

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " ANAKARA v6.0 Service Installation" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Verify binary exists
if (-not (Test-Path $BINARY)) {
    Write-Host "[X] Binary not found: $BINARY" -ForegroundColor Red
    Write-Host "    Run build_anakara.bat first!" -ForegroundColor Yellow
    exit 1
}

$size = (Get-Item $BINARY).Length
Write-Host "[+] Binary found: $BINARY ($size bytes)" -ForegroundColor Green

# Stop existing service if running
$svc = Get-Service -Name $SERVICE_NAME -ErrorAction SilentlyContinue
if ($svc) {
    Write-Host "[~] Stopping existing service..." -ForegroundColor Yellow
    Stop-Service -Name $SERVICE_NAME -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 2
    
    Write-Host "[~] Removing existing service..." -ForegroundColor Yellow
    sc.exe delete $SERVICE_NAME 2>$null
    Start-Sleep -Seconds 1
}

# Create new service
Write-Host "[+] Creating Windows service..." -ForegroundColor Green
sc.exe create $SERVICE_NAME binPath= "`"$BINARY`"" start= auto DisplayName= "$DISPLAY_NAME" | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[X] Service creation failed!" -ForegroundColor Red
    exit 1
}

# Set description
sc.exe description $SERVICE_NAME "$DESCRIPTION" | Out-Null

# Configure recovery: restart on failure
sc.exe failure $SERVICE_NAME reset= 86400 actions= restart/5000/restart/10000/restart/30000 | Out-Null

# Set working directory via registry
$regPath = "HKLM:\SYSTEM\CurrentControlSet\Services\$SERVICE_NAME"
Set-ItemProperty -Path $regPath -Name "ImagePath" -Value "`"$BINARY`" --service"

Write-Host "[+] Service configured:" -ForegroundColor Green
Write-Host "    Name:        $SERVICE_NAME" 
Write-Host "    Display:     $DISPLAY_NAME"
Write-Host "    Start Type:  Automatic"
Write-Host "    Recovery:    Restart on failure (5s/10s/30s)"
Write-Host "    Working Dir: $ANAKARA_DIR"

# Initialize storage files if missing
$files = @("patterns.json", "anti_patterns.json", "logs.bin")
foreach ($f in $files) {
    $fp = Join-Path $ANAKARA_DIR $f
    if (-not (Test-Path $fp)) {
        if ($f -like "*.json") {
            '{}' | Set-Content $fp -Encoding UTF8
        } else {
            New-Item -Path $fp -ItemType File -Force | Out-Null
        }
        Write-Host "[+] Initialized: $f" -ForegroundColor Green
    }
}

# Start service
Write-Host ""
Write-Host "[+] Starting ANAKARA service..." -ForegroundColor Green
Start-Service -Name $SERVICE_NAME
Start-Sleep -Seconds 3

$svc = Get-Service -Name $SERVICE_NAME
if ($svc.Status -eq "Running") {
    Write-Host "[+] ANAKARA IS RUNNING!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Verify heartbeat at:" -ForegroundColor Cyan
    Write-Host "  https://github.com/botnoir4-AGI/nshe-heartbeat/blob/main/umbra_heartbeat.json" -ForegroundColor White
    Write-Host ""
    Write-Host "Service management:" -ForegroundColor Cyan
    Write-Host "  Status:  sc query ANAKARA" -ForegroundColor White
    Write-Host "  Stop:    sc stop ANAKARA" -ForegroundColor White
    Write-Host "  Start:   sc start ANAKARA" -ForegroundColor White
    Write-Host "  Logs:    type C:\UMBRA_CORE\ANAKARA\logs.bin" -ForegroundColor White
} else {
    Write-Host "[!] Service may have failed to start." -ForegroundColor Yellow
    Write-Host "    Check Event Viewer or run manually: .\anakara_core.exe --test" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " ANAKARA v6.0 INSTALLATION COMPLETE" -ForegroundColor Cyan  
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
