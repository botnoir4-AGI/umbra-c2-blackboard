; ANAKARA v6.2 - Service Wrapper Fixed
; Entry: main -> StartServiceCtrlDispatcher -> ServiceMain
; nasm -f win64 anakara_unified.asm -o anakara_core.obj
; GoLink.exe /entry main /console /o anakara_core.exe anakara_core.obj kernel32.dll ntdll.dll advapi32.dll

bits 64
default rel

extern GetStdHandle
extern WriteConsoleA
extern StartServiceCtrlDispatcherW
extern RegisterServiceCtrlHandlerW
extern SetServiceStatus

HEARTBEAT_MS    equ 30000
POLL_MS         equ 5000
MORPH_SZ        equ 262144
PAT_ESZ         equ 128
MAX_PATS        equ 256
ANTI_ESZ        equ 32
MAX_ANTI        equ 100

STD_OUTPUT_HANDLE equ -11
SERVICE_WIN32_OWN_PROCESS equ 0x10
SERVICE_ACCEPT_STOP equ 0x1
SERVICE_RUNNING equ 0x4
SERVICE_STOPPED equ 0x1
SERVICE_START_PENDING equ 0x2

section .rdata readonly align=16
    s_banner:   db '[ANAKARA v6.2] Native Core ALIVE',13,10,0
    s_hb:       db '[ANAKARA v6.2] Heartbeat OK',13,10,0
    s_idle:     db '[ANAKARA v6.2] Idle',13,10,0
    s_svc_start: db '[ANAKARA v6.2] Service starting...',13,10,0
    s_svc_run:  db '[ANAKARA v6.2] Service RUNNING',13,10,0
    s_svc_stop: db '[ANAKARA v6.2] Service stopping...',13,10,0
    s_svcname:  dw 'A','N','A','K','A','R','A',0
    s_AllocVM:  db 'NtAllocateVirtualMemory',0
    s_QryTime:  db 'NtQuerySystemTime',0
    s_Delay:    db 'NtDelayExecution',0

section .data readwrite align=16
    pAllocVM:   dq 0
    pQryTime:   dq 0
    pDelay:     dq 0
    hStdOut:    dq 0
    cyc_cnt:    dd 0
    last_hb:    dq 0
    morph_ptr:  dq 0
    pat_cnt:    dd 0
    nxt_pat:    dd 1
    anti_cnt:   dd 0
    svc_handle: dq 0
    stop_flag:  dd 0
    pat_lib:    times PAT_ESZ * MAX_PATS db 0
    anti_reg:   times ANTI_ESZ * MAX_ANTI db 0

section .bss align=16
    hsh_buf:    resb 32
    morph_mem:  resb MORPH_SZ
    ; SERVICE_STATUS: 28 bytes
    ; [0] dwServiceType [4] dwCurrentState [8] dwControlsAccepted
    ; [12] dwWin32ExitCode [16] dwServiceSpecificExitCode
    ; [20] dwCheckPoint [24] dwWaitHint
    svc_stat:   resb 28
    ; SERVICE_TABLE_ENTRY: 16 bytes (ptr name + ptr proc)
    svc_table:  resb 32

section .text code align=16

; === MAIN ENTRY POINT ===
global main
main:
    push rbx
    push rsi
    push rdi
    sub rsp, 40

    ; Get stdout
    mov ecx, STD_OUTPUT_HANDLE
    call GetStdHandle
    mov [hStdOut], rax

    lea rcx, [s_banner]
    call Prn
    lea rcx, [s_svc_start]
    call Prn

    ; Build SERVICE_TABLE_ENTRY array
    ; Entry 0: {serviceName, ServiceMain}
    lea rax, [s_svcname]
    lea rcx, [svc_table]
    mov [rcx], rax
    lea rax, [ServiceMain]
    mov [rcx+8], rax
    ; Entry 1: {NULL, NULL} terminator
    mov qword [rcx+16], 0
    mov qword [rcx+24], 0

    ; Call StartServiceCtrlDispatcherW
    lea rcx, [svc_table]
    call StartServiceCtrlDispatcherW

    ; If we get here, dispatcher returned (service stopped or error)
    add rsp, 40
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
    sub rsp, 40

    ; === EARLY STATUS REPORT (before heavy init) ===
    lea rcx, [svc_stat]
    mov dword [rcx], SERVICE_WIN32_OWN_PROCESS
    mov dword [rcx+4], SERVICE_START_PENDING
    mov dword [rcx+8], SERVICE_ACCEPT_STOP
    mov dword [rcx+12], 0
    mov dword [rcx+16], 0
    mov dword [rcx+20], 1
    mov dword [rcx+24], 10000

    ; Register control handler FIRST
    lea rcx, [s_svcname]
    lea rdx, [SvcCtrlHandler]
    call RegisterServiceCtrlHandlerW
    mov [svc_handle], rax

    ; Report START_PENDING immediately
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    ; === HEAVY INIT (after status reported) ===
    call Resolv
    lea rax, [morph_mem]
    mov [morph_ptr], rax


    ; Resolve NT syscalls
    call Resolv

    ; Setup morph region
    lea rax, [morph_mem]
    mov [morph_ptr], rax

    ; Report START_PENDING
    lea rcx, [svc_stat]
    mov dword [rcx], SERVICE_WIN32_OWN_PROCESS
    mov dword [rcx+4], SERVICE_START_PENDING
    mov dword [rcx+8], SERVICE_ACCEPT_STOP
    mov dword [rcx+12], 0
    mov dword [rcx+16], 0
    mov dword [rcx+20], 1
    mov dword [rcx+24], 5000

    ; Register control handler
    lea rcx, [s_svcname]
    lea rdx, [SvcCtrlHandler]
    call RegisterServiceCtrlHandlerW
    mov [svc_handle], rax

    ; Report START_PENDING with handle
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    ; Report RUNNING
    lea rcx, [svc_stat]
    mov dword [rcx+4], SERVICE_RUNNING
    mov dword [rcx+20], 0
    mov dword [rcx+24], 0
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    lea rcx, [s_svc_run]
    call Prn

    ; === MAIN SERVICE LOOP ===
.lp:
    cmp dword [stop_flag], 0
    jne .shutdown
    inc dword [cyc_cnt]
    call ChkHB
    lea rcx, [s_idle]
    call Prn
    mov ecx, POLL_MS
    call Slp
    jmp .lp

.shutdown:
    lea rcx, [s_svc_stop]
    call Prn
    lea rcx, [svc_stat]
    mov dword [rcx+4], SERVICE_STOPPED
    mov rcx, [svc_handle]
    lea rdx, [svc_stat]
    call SetServiceStatus

    add rsp, 40
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

; === SERVICE CONTROL HANDLER ===
SvcCtrlHandler:
    cmp ecx, 1
    je .stop_req
    ret
.stop_req:
    mov dword [stop_flag], 1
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
    lea rcx, [s_Delay]
    mov rdx, rbx
    call RExp
    mov [pDelay], rax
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
    call Prn
    mov rax, [pQryTime]
    lea rcx, [last_hb]
    call rax
.hs:
    ret

; === REAL PRINT (WriteConsoleA) ===
Prn:
    push rsi
    push rdi
    push rbx
    mov rsi, rcx
    xor edi, edi
.pl:
    cmp byte [rsi+rdi], 0
    je .pw
    inc edi
    jmp .pl
.pw:
    test edi, edi
    jz .pd
    mov rcx, [hStdOut]
    test rcx, rcx
    jz .pd
    cmp rcx, -1
    je .pd
    mov rdx, rsi
    mov r8d, edi
    lea r9, [rsp]
    mov qword [rsp+32], 0
    call WriteConsoleA
.pd:
    pop rbx
    pop rdi
    pop rsi
    ret

; === REAL SLEEP (NtDelayExecution) ===
Slp:
    mov rax, [pDelay]
    test rax, rax
    jz .sd
    movsxd rcx, ecx
    imul rcx, -10000
    mov [rsp-16], rcx
    lea rdx, [rsp-16]
    xor ecx, ecx
    call rax
.sd:
    ret

; END ANAKARA v6.2
