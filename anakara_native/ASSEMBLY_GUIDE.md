# ANAKARA v6.0 Native Binary Assembly Guide

## Files in anakara_native/
- anakara_core.asm (Part 1/3)
- anakara_core_p2.asm (Part 2/3)
- anakara_core_p3.asm (Part 3/3)
- build_anakara.bat
- install_anakara.ps1

## Prerequisites
1. NASM from https://www.nasm.us/pub/nasm/releasebuilds/
2. MSVC Build Tools OR GoLink (free)

## Build Commands
copy /b anakara_core.asm+anakara_core_p2.asm+anakara_core_p3.asm anakara_full.asm
nasm -f win64 anakara_full.asm -o anakara_core.obj
link /ENTRY:anakara_main /SUBSYSTEM:CONSOLE /OUT:anakara_core.exe anakara_core.obj

## Install Service
powershell -ExecutionPolicy Bypass -File install_anakara.ps1
