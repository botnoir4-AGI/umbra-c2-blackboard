@echo off
REM ============================================================
REM ANAKARA v6.0 Native Binary Build Script
REM Target: Windows x86-64 PE (No CRT, No Dependencies)
REM Run from: C:\UMBRA_CORE\ANAKARA\
REM ============================================================

setlocal enabledelayedexpansion

echo [ANAKARA BUILD] Starting native compilation...
echo.

REM Check NASM
where nasm >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] NASM not found in PATH.
    echo [!] Download portable NASM from: https://www.nasm.us/pub/nasm/releasebuilds/
    echo [!] Extract to C:\UMBRA_CORE\TOOLS\nasm\ and add to PATH
    echo [!] Or place nasm.exe in current directory.
    echo.
    
    REM Try local nasm
    if exist "nasm.exe" (
        set NASM=nasm.exe
        echo [+] Found local nasm.exe
    ) else if exist "C:\UMBRA_CORE\TOOLS\nasm\nasm.exe" (
        set NASM=C:\UMBRA_CORE\TOOLS\nasm\nasm.exe
        echo [+] Found nasm at C:\UMBRA_CORE\TOOLS\nasm\
    ) else (
        echo [X] NASM not found. Aborting.
        pause
        exit /b 1
    )
) else (
    set NASM=nasm
    echo [+] NASM found in PATH
)

REM Check LINK (MSVC linker or ld)
where link >nul 2>&1
if %errorlevel% equ 0 (
    set LINKER=link
    set LINK_FLAGS=/NOLOGO /ENTRY:anakara_main /SUBSYSTEM:CONSOLE /OUT:anakara_core.exe /LARGEADDRESSAWARE:NO
    echo [+] MSVC Linker found
) else (
    echo [!] MSVC link.exe not found.
    echo [!] Install Visual Studio Build Tools or use MinGW-w64 ld.
    echo [!] Trying GoLink as fallback...
    
    where golink >nul 2>&1
    if %errorlevel% equ 0 (
        set LINKER=golink
        set LINK_FLAGS=/entry anakara_main /console /o anakara_core.exe
        echo [+] GoLink found
    ) else (
        echo [X] No linker found. Aborting.
        echo [!] Recommended: Install "Visual Studio Build Tools 2022"
        echo [!] Component: "Desktop development with C++"
        pause
        exit /b 1
    )
)

echo.
echo [STEP 1/3] Assembling anakara_core.asm...
%NASM% -f win64 -g -F cv8 anakara_core.asm -o anakara_core.obj -l anakara_core.lst
if %errorlevel% neq 0 (
    echo [X] Assembly FAILED. Check anakara_core.lst for errors.
    pause
    exit /b 1
)
echo [+] Assembly successful: anakara_core.obj

echo.
echo [STEP 2/3] Linking anakara_core.exe...
if "%LINKER%"=="link" (
    %LINKER% %LINK_FLAGS% anakara_core.obj
) else (
    %LINKER% %LINK_FLAGS% anakara_core.obj
)
if %errorlevel% neq 0 (
    echo [X] Linking FAILED.
    pause
    exit /b 1
)
echo [+] Linking successful: anakara_core.exe

echo.
echo [STEP 3/3] Verifying binary...
if exist anakara_core.exe (
    for %%F in (anakara_core.exe) do echo [+] Binary size: %%~zF bytes
    echo [+] SHA256:
    certutil -hashfile anakara_core.exe SHA256 | findstr /v ":" | findstr /v "certutil"
) else (
    echo [X] Binary not found after linking!
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  ANAKARA v6.0 NATIVE BUILD COMPLETE
echo ============================================================
echo.
echo Next steps:
echo   1. Test: .\anakara_core.exe --test
echo   2. Install service: powershell -ExecutionPolicy Bypass -File install_anakara.ps1
echo   3. Start: sc start ANAKARA
echo.
pause
