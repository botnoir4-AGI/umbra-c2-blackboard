; ============================================================
; ANAKARA v6.0 Native Binary Core - x86-64 Windows PE
; Sovereign Execution Engine - Zero Dependencies
; ============================================================
; Build: nasm -f win64 anakara_core.asm -o anakara_core.obj
; Link:  link /ENTRY:anakara_main /SUBSYSTEM:CONSOLE /OUT:anakara_core.exe anakara_core.obj
; ============================================================

bits 64
default rel

; ── CONSTANTS ──────────────────────────────────────
ANKR_MAGIC      equ 0x414E4B52      ; "ANKR" little-endian
HEADER_SIZE     equ 12              ; I(4)+I(4)+B(1)+B(1)+H(2)
INTEGRITY_SIZE  equ 32              ; SHA256 digest
MAX_PAYLOAD     equ 65536           ; 64KB max task payload
HEARTBEAT_MS    equ 30000           ; 30 seconds
POLL_MS         equ 5000            ; 5 seconds poll interval
MORPH_REGION_SZ equ 262144          ; 256KB RWX region

; CMD Types
CMD_FILE_READ   equ 0x01
CMD_FILE_WRITE  equ 0x02
CMD_FILE_LIST   equ 0x03
CMD_NET_FETCH   equ 0x04
CMD_NET_PING    equ 0x05
CMD_HEARTBEAT   equ 0x0A
CMD_MORPH_STORE equ 0x10
CMD_MORPH_LOAD  equ 0x11
CMD_MORPH_LIST  equ 0x12
CMD_MORPH_DEL   equ 0x13
CMD_MORPH_EXEC  equ 0x14
CMD_EVO_RUN     equ 0x20
CMD_EVO_STATUS  equ 0x21

; NT Status
STATUS_SUCCESS  equ 0

; ── SECTIONS ───────────────────────────────────────
section .rdata readonly align=16
    ; Strings (null-terminated ASCII)
    str_ankara_dir:     db 'C:\UMBRA_CORE\ANAKARA', 0
    str_log_file:       db 'C:\UMBRA_CORE\ANAKARA\logs.bin', 0
    str_pat_file:       db 'C:\UMBRA_CORE\ANAKARA\patterns.json', 0
    str_anti_file:      db 'C:\UMBRA_CORE\ANAKARA\anti_patterns.json', 0
    str_ntdll:          db 'ntdll.dll', 0
    str_ws2_32:         db 'ws2_32.dll', 0
    
    ; NT API names for dynamic resolution
    str_NtCreateFile:               db 'NtCreateFile', 0
    str_NtReadFile:                 db 'NtReadFile', 0
    str_NtWriteFile:                db 'NtWriteFile', 0
    str_NtClose:                    db 'NtClose', 0
    str_NtAllocVM:                  db 'NtAllocateVirtualMemory', 0
    str_NtProtectVM:                db 'NtProtectVirtualMemory', 0
    str_NtQuerySysTime:             db 'NtQuerySystemTime', 0
    str_NtCreateEvent:              db 'NtCreateEvent', 0
    str_NtWaitSingleObj:            db 'NtWaitForSingleObject', 0
    str_LdrLoadDll:                 db 'LdrLoadDll', 0
    str_LdrGetProcAddr:             db 'LdrGetProcedureAddress', 0
    
    ; Version banner
    str_banner:         db '[ANAKARA v6.0] Native Binary Core Initialized', 13, 10, 0
    str_heartbeat:      db '[ANAKARA v6.0] Heartbeat OK', 13, 10, 0
    str_cycle_start:    db '[ANAKARA v6.0] Cycle #', 0
    str_no_tasks:       db '[ANAKARA v6.0] No tasks', 13, 10, 0
    str_crlf:           db 13, 10, 0

section .data readwrite align=16
    ; Resolved syscall addresses (filled at runtime)
    pNtCreateFile:          dq 0
    pNtReadFile:            dq 0
    pNtWriteFile:           dq 0
    pNtClose:               dq 0
    pNtAllocVM:             dq 0
    pNtProtectVM:           dq 0
    pNtQuerySysTime:        dq 0
    pNtCreateEvent:         dq 0
    pNtWaitSingleObj:       dq 0
    pLdrLoadDll:            dq 0
    pLdrGetProcAddr:        dq 0
    
    ; ws2_32 handles
    hWs2_32:                dq 0
    pWSASocketW:            dq 0
    pWSAConnect:            dq 0
    pWSASend:               dq 0
    pWSARecv:               dq 0
    
    ; Runtime state
    cycle_counter:          dd 0
    last_heartbeat_tick:    dq 0
    morph_region_base:      dq 0
    pattern_count:          dd 0
    is_service_mode:        db 0
    
    ; Stdout handle
    hStdOut:                dq 0

section .bss align=16
    ; Buffers
    task_buffer:            resb MAX_PAYLOAD + HEADER_SIZE + INTEGRITY_SIZE
    hash_buffer:            resb 32
    log_line_buffer:        resb 1024
    temp_path_buffer:       resb 512
    wsadata:                resb 400        ; WSADATA struct
    
    ; UNICODE_STRING temps
    unicode_buf:            resb 512

section .morph progbits alloc exec write align=4096
    ; Self-modifying code region (256KB)
    ; Patterns JIT-compiled here at runtime
    resb MORPH_REGION_SZ

section .text code align=16

; ═══════════════════════════════════════════════════
; ENTRY POINT
; ═══════════════════════════════════════════════════
global anakara_main
anakara_main:
    ; Save non-volatile registers
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    push r14
    push r15
    sub rsp, 40             ; Shadow space + alignment
    
    ; Check for --service or --test flag
    mov r12, rcx            ; argc
    mov r13, rdx            ; argv
    
    ; Get stdout handle
    mov ecx, 0xFFFFFFF5     ; STD_OUTPUT_HANDLE
    call GetStdHandle_wrap
    mov [hStdOut], rax
    
    ; Print banner
    lea rcx, [str_banner]
    call PrintString
    
    ; ── RESOLVE SYSCALLS ──
    call ResolveSyscalls
    test eax, eax
    jnz .syscall_fail
    
    ; ── ALLOCATE MORPH REGION ──
    call InitMorphRegion
    test eax, eax
    jnz .morph_fail
    
    ; ── INIT WINSOCK ──
    call InitWinsock
    
    ; ── MAIN LOOP ──
.main_loop:
    ; Increment cycle counter
    inc dword [cycle_counter]
    
    ; Print cycle number
    lea rcx, [str_cycle_start]
    call PrintString
    
    ; TODO: Convert cycle_counter to decimal string and print
    
    ; ── HEARTBEAT CHECK ──
    call CheckHeartbeat
    
    ; ── POLL CHANNELS (Priority Order) ──
    ; P1: ntfy.sh
    call PollNtfy
    test eax, eax
    jnz .task_found
    
    ; P2: CF KV
    call PollCfKv
    test eax, eax
    jnz .task_found
    
    ; P3: GitHub Blackboard
    call PollGitHub
    test eax, eax
    jnz .task_found
    
    ; No tasks found
    lea rcx, [str_no_tasks]
    call PrintString
    
    ; Sleep for POLL_MS
    mov ecx, POLL_MS
    call Sleep_wrap
    jmp .main_loop

.task_found:
    ; EAX = number of tasks found
    ; Parse and execute each task
    call ProcessTasks
    
    mov ecx, POLL_MS
    call Sleep_wrap
    jmp .main_loop

.syscall_fail:
    ; Fatal: cannot resolve syscalls
    mov ecx, 1
    call ExitProcess_wrap
    jmp .exit

.morph_fail:
    ; Fatal: cannot allocate morph region
    mov ecx, 2
    call ExitProcess_wrap

.exit:
    add rsp, 40
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

; ═══════════════════════════════════════════════════
; SYSCALL RESOLUTION VIA PEB WALK
; ═══════════════════════════════════════════════════
ResolveSyscalls:
    ; Walk PEB → LDR → ntdll.dll export table
    ; Resolve all required NT API addresses
    
    ; Get PEB via GS:[0x60]
    mov rax, gs:[0x60]      ; PEB
    mov rax, [rax + 0x18]   ; PEB->Ldr (PEB_LDR_DATA)
    mov rsi, [rax + 0x20]   ; InMemoryOrderModuleList head
    mov rdi, rsi            ; Save head for loop termination
    
.find_ntdll:
    mov rsi, [rsi]          ; Next entry
    cmp rsi, rdi
    je .resolve_fail        ; Wrapped around, ntdll not found
    
    ; Get module name (UNICODE_STRING at offset +0x38 in LDR_DATA_TABLE_ENTRY)
    mov rax, [rsi + 0x38]   ; FullDllName.Buffer
    test rax, rax
    jz .find_ntdll
    
    ; Compare first chars: "ntdll" (case-insensitive check)
    movzx ecx, word [rax]
    cmp cl, 'n'
    jne .find_ntdll
    movzx ecx, word [rax+2]
    cmp cl, 't'
    jne .find_ntdll
    
    ; Found ntdll! Get base address
    mov rbx, [rsi + 0x20]   ; DllBase
    
    ; Resolve each API
    lea rcx, [str_NtCreateFile]
    mov rdx, rbx
    call ResolveExport
    mov [pNtCreateFile], rax
    
    lea rcx, [str_NtReadFile]
    mov rdx, rbx
    call ResolveExport
    mov [pNtReadFile], rax
    
    lea rcx, [str_NtWriteFile]
    mov rdx, rbx
    call ResolveExport
    mov [pNtWriteFile], rax
    
    lea rcx, [str_NtClose]
    mov rdx, rbx
    call ResolveExport
    mov [pNtClose], rax
    
    lea rcx, [str_NtAllocVM]
    mov rdx, rbx
    call ResolveExport
    mov [pNtAllocVM], rax
    
    lea rcx, [str_NtProtectVM]
    mov rdx, rbx
    call ResolveExport
    mov [pNtProtectVM], rax
    
    lea rcx, [str_NtQuerySysTime]
    mov rdx, rbx
    call ResolveExport
    mov [pNtQuerySysTime], rax
    
    lea rcx, [str_NtCreateEvent]
    mov rdx, rbx
    call ResolveExport
    mov [pNtCreateEvent], rax
    
    lea rcx, [str_NtWaitSingleObj]
    mov rdx, rbx
    call ResolveExport
    mov [pNtWaitSingleObj], rax
    
    xor eax, eax            ; Success
    ret

.resolve_fail:
    mov eax, 1              ; Failure
    ret

; ── EXPORT RESOLVER ──
; Input: RCX = function name (ASCII), RDX = module base
; Output: RAX = function address (0 if not found)
ResolveExport:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    
    mov r12, rcx            ; Function name
    mov r13, rdx            ; Module base
    
    ; Parse PE export directory
    mov eax, [r13 + 0x3C]   ; e_lfanew (PE header offset)
    add rax, r13
    mov eax, [rax + 0x88]   ; Export Directory RVA
    test eax, eax
    jz .re_not_found
    
    mov rsi, r13
    add rsi, rax            ; Export directory absolute
    
    mov edi, [rsi + 0x18]   ; NumberOfNames
    mov ebx, [rsi + 0x20]   ; AddressOfNames RVA
    add rbx, r13            ; Absolute
    
    mov r8d, [rsi + 0x24]   ; AddressOfNameOrdinals RVA
    add r8, r13
    
    mov r9d, [rsi + 0x1C]   ; AddressOfFunctions RVA
    add r9, r13
    
    ; Linear search through export names
    xor ecx, ecx            ; Index
.re_search:
    cmp ecx, edi
    jge .re_not_found
    
    movsxd rax, ecx
    mov eax, [rbx + rax*4]  ; Name RVA
    add rax, r13            ; Absolute name pointer
    
    ; String compare
    mov rsi, rax
    mov rdi, r12
.re_cmp:
    movzx al, byte [rsi]
    movzx dl, byte [rdi]
    cmp al, dl
    jne .re_next
    test al, al
    jz .re_found            ; Both null = match
    inc rsi
    inc rdi
    jmp .re_cmp
    
.re_next:
    inc ecx
    jmp .re_search
    
.re_found:
    ; Get ordinal
    movzx eax, word [r8 + rcx*2]
    ; Get function RVA
    mov eax, [r9 + rax*4]
    add rax, r13            ; Absolute address
    jmp .re_done
    
.re_not_found:
    xor eax, eax
    
.re_done:
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

; ═══════════════════════════════════════════════════
; MORPH REGION INITIALIZATION
; ═══════════════════════════════════════════════════
InitMorphRegion:
    ; Allocate RWX memory for self-modifying code
    ; Uses VirtualAlloc via direct syscall
    
    mov rcx, 0              ; Current process
    lea rdx, [morph_region_base]
    mov r8, 0               ; ZeroBits
    mov r9, MORPH_REGION_SZ ; Size
    mov qword [rsp+32], 0x1000  ; MEM_COMMIT
    mov qword [rsp+40], 0x40    ; PAGE_EXECUTE_READWRITE
    
    ; Call NtAllocateVirtualMemory
    mov rax, [pNtAllocVM]
    test rax, rax
    jz .imr_fail
    call rax
    
    test eax, eax
    jnz .imr_fail
    
    mov rax, [morph_region_base]
    test rax, rax
    jz .imr_fail
    
    xor eax, eax
    ret
    
.imr_fail:
    mov eax, 1
    ret

; ═══════════════════════════════════════════════════
; HEARTBEAT CHECK
; ═══════════════════════════════════════════════════
CheckHeartbeat:
    ; Check if HEARTBEAT_MS elapsed since last beat
    ; If yes, push heartbeat to GitHub
    
    mov rax, [pNtQuerySysTime]
    test rax, rax
    jz .hb_skip
    
    lea rcx, [last_heartbeat_tick]
    call rax                ; Get current time (100ns intervals)
    
    ; Compare with last heartbeat + interval
    mov rax, [last_heartbeat_tick]
    mov rcx, HEARTBEAT_MS
    imul rcx, 10000         ; Convert ms to 100ns units
    add rax, rcx
    
    lea r8, [last_heartbeat_tick]
    mov r9, [r8]
    cmp rax, r9
    jg .hb_skip             ; Not time yet
    
    ; Time to heartbeat!
    lea rcx, [str_heartbeat]
    call PrintString
    
    ; Update timestamp
    mov rax, [pNtQuerySysTime]
    lea rcx, [last_heartbeat_tick]
    call rax
    
    ; TODO: Push heartbeat to GitHub via HTTP
    
.hb_skip:
    ret

; ═══════════════════════════════════════════════════
; CHANNEL POLLING STUBS (To be expanded)
; ═══════════════════════════════════════════════════
PollNtfy:
    ; TODO: HTTP GET ntfy.sh/umbra-anakara-cmd/json?poll=1
    xor eax, eax
    ret

PollCfKv:
    ; TODO: HTTP GET CF KV keys with prefix anakara_task_
    xor eax, eax
    ret

PollGitHub:
    ; TODO: HTTP GET anakara_tasks.json from GitHub
    xor eax, eax
    ret

ProcessTasks:
    ; TODO: Parse ANKR binary protocol + dispatch to handlers
    xor eax, eax
    ret

; ═══════════════════════════════════════════════════
; UTILITY FUNCTIONS
; ═══════════════════════════════════════════════════
PrintString:
    ; RCX = null-terminated string pointer
    ; Calculate length
    mov rsi, rcx
    xor ecx, ecx
.ps_len:
    cmp byte [rsi + rcx], 0
    je .ps_write
    inc ecx
    jmp .ps_len
.ps_write:
    ; WriteConsoleA(hStdOut, buffer, length, &written, NULL)
    ; Simplified: use WriteFile
    mov r10, [hStdOut]
    ; TODO: Call NtWriteFile or WriteFile
    ret

InitWinsock:
    ; WSAStartup(0x0202, &wsadata)
    ; TODO: Load ws2_32.dll and call WSAStartup
    ret

; ── KERNEL32 WRAPPERS (Minimal, for bootstrap only) ──
GetStdHandle_wrap:
    ; Import via IAT or dynamic load
    ; For now, stub
    mov rax, -11            ; Placeholder
    ret

Sleep_wrap:
    ; ECX = milliseconds
    ; Call NtDelayExecution or kernel32.Sleep
    ret

ExitProcess_wrap:
    ; ECX = exit code
    mov eax, 0x2C           ; NtTerminateProcess syscall number (varies!)
    ; Better: resolve dynamically
    ret
