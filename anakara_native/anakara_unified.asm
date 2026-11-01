; ANAKARA v6.5 - Event Log Debug + Robust Service Init
; GoLink.exe /entry main /console /o anakara_core.exe anakara_core.obj kernel32.dll ntdll.dll advapi32.dll

bits 64
default rel

extern GetStdHandle
extern WriteConsoleA
extern CreateFileA
extern WriteFile
extern CloseHandle
extern StartServiceCtrlDispatcherW
extern RegisterServiceCtrlHandlerW
extern SetServiceStatus
extern RegisterEventSourceA
extern ReportEventA
extern DeregisterEventSource
extern Sleep

HEARTBEAT_MS    equ 30000
POLL_MS         equ 5000
MORPH_SZ        equ 262144
PAT_ESZ         equ 128
MAX_PATS        equ 256

STD_OUTPUT_HANDLE equ -11
INVALID_HANDLE    equ -1
SERVICE_WIN32_OWN_PROCESS equ 0x10
SERVICE_ACCEPT_STOP equ 0x1
SERVICE_RUNNING equ 0x4
SERVICE_STOPPED equ 0x1
SERVICE_START_PENDING equ 0x2
FILE_APPEND_DATA equ 0x4
OPEN_ALWAYS equ 0x4
FILE_SHARE_READ equ 0x1
EVENTLOG_INFORMATION_TYPE equ 0x4

section .rdata readonly align=16
    s_banner:   db '[ANAKARA v6.5] Native Core ALIVE',13,10,0
    s_hb:       db '[ANAKARA v6.5] Heartbeat OK',13,10,0
    s_idle:     db '[ANAKARA v6.5] Idle',13,10,0
    s_svc_run:  db '[ANAKARA v6.5] Service RUNNING',13,10,0
    s_svc_stop: db '[ANAKARA v6.5] Service STOPPED',13,10,0
    s_log_path: db 'C:\UMBRA_CORE\ANAKARA\logs.bin',0
    s_evt_src:  db 'ANAKARA',0
    ; Debug event strings
    s_d1:       db 'ANAKARA v6.5: main() entered',0
    s_d2:       db 'ANAKARA v6.5: Log file opened',0
    s_d3:       db 'ANAKARA v6.5: Dispatcher calling...',0
    s_d4:       db 'ANAKARA v6.5: ServiceMain entered',0
    s_d5:       db 'ANAKARA v6.5: Handler registered',0
    s_d6:       db 'ANAKARA v6.5: START_PENDING reported',0
    s_d7:       db 'ANAKARA v6.5: Resolv complete',0
    s_d8:       db 'ANAKARA v6.5: RUNNING reported',0
    s_d9:       db 'ANAKARA v6.5: Entering main loop',0
    s_svcname:  dw 'A','N','A','K','A','R','A',0
    s_AllocVM:  db 'NtAllocateVirtualMemory',0
    s_QryTime:  db 'NtQuerySystemTime',0

section .data readwrite align=16
    pAllocVM:   dq 0
    pQryTime:   dq 0
    hStdOut:    dq 0
    hLogFile:   dq 0
    hEventLog:  dq 0
    is_service: dd 0
    cyc_cnt:    dd 0
    last_hb:    dq 0
    morph_ptr:  dq 0
    pat_cnt:    dd 0
    nxt_pat:    dd 1
    anti_cnt:   dd 0
    svc_handle: dq 0
    stop_flag:  dd 0
    pat_lib:    times PAT_ESZ * MAX_PATS db 0

section .bss align=16
    hsh_buf:    resb 32
    morph_mem:  resb MORPH_SZ
    svc_stat:   resb 28
    svc_table:  resb 32
    bw:         resb 8

section .text code align=16

; === MAIN ENTRY POINT ===
global main
main:
    push rbx
    push rsi
    push rdi
    sub rsp, 56

    ; Open Event Log FIRST (always works)
    lea rcx, [s_evt_src]
    call RegisterEventSourceA
    mov [hEventLog], rax

    ; Debug: main entered
    lea rcx, [s_d1]
    call EvtLog

    ; Open log file
    lea rcx, [s_log_path]
    mov edx, FILE_APPEND_DATA
    mov r8d, FILE_SHARE_READ
    xor r9d, r9d
    mov qword [rsp+32], 0
    mov dword [rsp+40], OPEN_ALWAYS
    mov dword [rsp+48], 0
    mov qword [rsp+56], 0
    call CreateFileA
    mov [hLogFile], rax

    lea rcx, [s_d2]
    call EvtLog

    ; Try console
    mov ecx, STD_OUTPUT_HANDLE
    call GetStdHandle
    mov [hStdOut], rax

    lea rcx, [s_banner]
    call LogMsg

    ; Build SERVICE_TABLE_ENTRY
    lea rax, [s_svcname]
    lea rcx, [svc_table]
    mov [rcx], rax
    lea rax, [ServiceMain]
    mov [rcx+8], rax
    mov qword [rcx+16], 0
    mov qword [rcx+24], 0

    lea rcx, [s_d3]
    call EvtLog

    ; Try service dispatcher
    lea rcx, [svc_table]
    call StartServiceCtrlDispatcherW
    test eax, eax
    jnz .svc_ok

    ; Console mode fallback
    mov dword [is_service], 0
    call Resolv
    lea rax, [morph_mem]
    mov [morph_ptr], rax
.clp:
    inc dword [cyc_cnt]
    call ChkHB
    lea rcx, [s_idle]
    call LogMsg
    mov ecx, POLL_MS
    call Slp
    jmp .clp

.svc_ok:
    add rsp, 56
    pop rdi
    pop rsi
    pop rbx
    xor eax, eax
    ret

; === SERVICE MAIN ===
ServiceMain:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    sub rsp, 56

    mov dword [is_service], 1

    lea rcx, [s_d4]
    call EvtLog

    ; EARLY STATUS
    lea rcx, [svc_stat]
    mov dword [rcx], SERVICE_WIN32_OWN_PROCESS
    mov dword [rcx+4], SERVICE_START_PENDING
    mov dword [rcx+8], SERVICE_ACCEPT_STOP
    mov dword [rcx+12], 0
    mov dword [rcx+16], 0
    mov dword [rcx+20], 1
    mov dword [rcx+24], 10000

    lea rcx, [s_svcname]
    lea rdx, [SvcCtrlHandler]
    call RegisterServiceCtrlHandlerW
    mov [svc_handle], rax

    lea rcx, [s_d5]
    call EvtLog

    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    lea rcx, [s_d6]
    call EvtLog

    ; HEAVY INIT
    call Resolv
    lea rax, [morph_mem]
    mov [morph_ptr], rax

    lea rcx, [s_d7]
    call EvtLog

    ; REPORT RUNNING
    lea rcx, [svc_stat]
    mov dword [rcx+4], SERVICE_RUNNING
    mov dword [rcx+20], 0
    mov dword [rcx+24], 0
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    lea rcx, [s_d8]
    call EvtLog

    lea rcx, [s_svc_run]
    call LogMsg

    lea rcx, [s_d9]
    call EvtLog

.lp:
    cmp dword [stop_flag], 0
    jne .shutdown
    inc dword [cyc_cnt]
    call ChkHB
    lea rcx, [s_idle]
    call LogMsg
    mov ecx, POLL_MS
    call Slp
    jmp .lp

.shutdown:
    lea rcx, [s_svc_stop]
    call LogMsg
    lea rcx, [svc_stat]
    mov dword [rcx+4], SERVICE_STOPPED
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus
    add rsp, 56
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

SvcCtrlHandler:
    cmp ecx, 1
    je .stop_req
    ret
.stop_req:
    mov dword [stop_flag], 1
    ret

; === EVENT LOG WRITER ===
EvtLog:
    push rsi
    push rdi
    mov rsi, rcx
    mov rcx, [hEventLog]
    test rcx, rcx
    jz .el_done
    xor edx, edx
    mov r8d, 1000
    mov r9d, EVENTLOG_INFORMATION_TYPE
    mov qword [rsp+32], 0
    mov qword [rsp+40], 1
    mov qword [rsp+48], 0
    mov rdx, rsi
    mov qword [rsp+56], 0
    call ReportEventA
.el_done:
    pop rdi
    pop rsi
    ret

; === LOG MESSAGE (file + optional console) ===
LogMsg:
    push rsi
    push rdi
    push rbx
    mov rsi, rcx
    xor edi, edi
.lm_len:
    cmp byte [rsi+rdi], 0
    je .lm_write
    inc edi
    jmp .lm_len
.lm_write:
    test edi, edi
    jz .lm_done
    mov rcx, [hLogFile]
    cmp rcx, INVALID_HANDLE
    je .lm_con
    test rcx, rcx
    jz .lm_con
    mov rdx, rsi
    mov r8d, edi
    lea r9, [bw]
    mov qword [rsp+32], 0
    call WriteFile
.lm_con:
    mov rcx, [hStdOut]
    test rcx, rcx
    jz .lm_done
    cmp rcx, INVALID_HANDLE
    je .lm_done
    mov rdx, rsi
    mov r8d, edi
    lea r9, [bw]
    mov qword [rsp+32], 0
    call WriteConsoleA
.lm_done:
    pop rbx
    pop rdi
    pop rsi
    ret

; === PEB WALK SYSCALL RESOLUTION ===
Resolv:
    push rbx
    push rsi
    push rdi
    mov rax, gs:[0x60]
    mov rax, [rax+0x18]
    mov rsi, [rax+0x20]
    mov rdi, rsi
.fn:
    mov rsi, [rsi]
    cmp rsi, rdi
    je .rf
    mov rax, [rsi+0x38]
    test rax, rax
    jz .fn
    movzx ecx, word [rax]
    cmp cl, 0x6e
    jne .fn
    movzx ecx, word [rax+2]
    cmp cl, 0x74
    jne .fn
    mov rbx, [rsi+0x20]
    lea rcx, [s_AllocVM]
    mov rdx, rbx
    call RExp
    mov [pAllocVM], rax
    lea rcx, [s_QryTime]
    mov rdx, rbx
    call RExp
    mov [pQryTime], rax
    xor eax, eax
    pop rdi
    pop rsi
    pop rbx
    ret
.rf:
    mov eax, 1
    pop rdi
    pop rsi
    pop rbx
    ret

; === EXPORT RESOLVER ===
RExp:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    mov r12, rcx
    mov r13, rdx
    mov eax, [r13+0x3C]
    add rax, r13
    mov eax, [rax+0x88]
    test eax, eax
    jz .enf
    mov rsi, r13
    add rsi, rax
    mov edi, [rsi+0x18]
    mov ebx, [rsi+0x20]
    add rbx, r13
    mov r8d, [rsi+0x24]
    add r8, r13
    mov r9d, [rsi+0x1C]
    add r9, r13
    xor ecx, ecx
.es:
    cmp ecx, edi
    jge .enf
    movsxd rax, ecx
    mov eax, [rbx+rax*4]
    add rax, r13
    mov rsi, rax
    mov rdi, r12
.ec:
    movzx eax, byte [rsi]
    movzx edx, byte [rdi]
    cmp al, dl
    jne .en
    test al, al
    jz .ef
    inc rsi
    inc rdi
    jmp .ec
.en:
    inc ecx
    jmp .es
.ef:
    movzx eax, word [r8+rcx*2]
    mov eax, [r9+rax*4]
    add rax, r13
    jmp .ed
.enf:
    xor eax, eax
.ed:
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

; === HEARTBEAT CHECK ===
ChkHB:
    mov rax, [pQryTime]
    test rax, rax
    jz .hs
    lea rcx, [last_hb]
    call rax
    mov rax, [last_hb]
    mov rcx, HEARTBEAT_MS
    imul rcx, 10000
    add rax, rcx
    cmp rax, [last_hb]
    jg .hs
    lea rcx, [s_hb]
    call LogMsg
    mov rax, [pQryTime]
    lea rcx, [last_hb]
    call rax
.hs:
    ret

; === SLEEP via kernel32.Sleep (safe, no NT syscall issues) ===
Slp:
    call Sleep
    ret

; END ANAKARA v6.5
