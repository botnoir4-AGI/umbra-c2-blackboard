; ANAKARA v6.6 - Minimal Service Shell
; Purpose: Prove service wrapper works in isolation
; GoLink.exe /entry main /console /o anakara_core.exe anakara_core.obj kernel32.dll advapi32.dll

bits 64
default rel

extern StartServiceCtrlDispatcherW
extern RegisterServiceCtrlHandlerW
extern SetServiceStatus
extern RegisterEventSourceA
extern ReportEventA
extern DeregisterEventSource
extern Sleep

SERVICE_WIN32_OWN_PROCESS equ 0x10
SERVICE_ACCEPT_STOP equ 0x1
SERVICE_RUNNING equ 0x4
SERVICE_STOPPED equ 0x1
SERVICE_START_PENDING equ 0x2
EVENTLOG_INFORMATION_TYPE equ 0x4

section .rdata readonly align=16
    s_src:      db 'ANAKARA',0
    s_svcname:  dw 'A','N','A','K','A','R','A',0
    s_d1:       db 'v6.6: main entered',0
    s_d2:       db 'v6.6: EventSource registered',0
    s_d3:       db 'v6.6: Dispatcher calling',0
    s_d4:       db 'v6.6: ServiceMain entered',0
    s_d5:       db 'v6.6: Handler registered',0
    s_d6:       db 'v6.6: START_PENDING sent',0
    s_d7:       db 'v6.6: RUNNING sent',0
    s_d8:       db 'v6.6: Loop started',0
    s_d9:       db 'v6.6: Stopping',0

section .data readwrite align=16
    hEvt:       dq 0
    svc_h:      dq 0
    stop_f:     dd 0

section .bss align=16
    ss:         resb 28
    st:         resb 32

section .text code align=16

global main
main:
    sub rsp, 40

    ; Register event source IMMEDIATELY
    lea rcx, [s_src]
    call RegisterEventSourceA
    mov [hEvt], rax

    lea rcx, [s_d1]
    call EL

    lea rcx, [s_d2]
    call EL

    ; Build service table
    lea rax, [s_svcname]
    mov [st], rax
    lea rax, [SvcMain]
    mov [st+8], rax
    mov qword [st+16], 0
    mov qword [st+24], 0

    lea rcx, [s_d3]
    call EL

    lea rcx, [st]
    call StartServiceCtrlDispatcherW

    ; If dispatcher returns, we are done
    add rsp, 40
    xor eax, eax
    ret

SvcMain:
    sub rsp, 40

    lea rcx, [s_d4]
    call EL

    ; Set START_PENDING
    lea rcx, [ss]
    mov dword [rcx], SERVICE_WIN32_OWN_PROCESS
    mov dword [rcx+4], SERVICE_START_PENDING
    mov dword [rcx+8], SERVICE_ACCEPT_STOP
    mov dword [rcx+12], 0
    mov dword [rcx+16], 0
    mov dword [rcx+20], 1
    mov dword [rcx+24], 5000

    ; Register handler
    lea rcx, [s_svcname]
    lea rdx, [CtrlH]
    call RegisterServiceCtrlHandlerW
    mov [svc_h], rax

    lea rcx, [s_d5]
    call EL

    ; Report START_PENDING
    mov rcx, [svc_h]
    lea rdx, [ss]
    call SetServiceStatus

    lea rcx, [s_d6]
    call EL

    ; Report RUNNING
    lea rcx, [ss]
    mov dword [rcx+4], SERVICE_RUNNING
    mov dword [rcx+20], 0
    mov dword [rcx+24], 0
    mov rcx, [svc_h]
    lea rdx, [ss]
    call SetServiceStatus

    lea rcx, [s_d7]
    call EL

    lea rcx, [s_d8]
    call EL

    ; Simple loop
.lp:
    cmp dword [stop_f], 0
    jne .stop
    mov ecx, 5000
    call Sleep
    jmp .lp

.stop:
    lea rcx, [s_d9]
    call EL
    lea rcx, [ss]
    mov dword [rcx+4], SERVICE_STOPPED
    mov rcx, [svc_h]
    lea rdx, [ss]
    call SetServiceStatus
    add rsp, 40
    ret

CtrlH:
    cmp ecx, 1
    je .sr
    ret
.sr:
    mov dword [stop_f], 1
    ret

; Event Log writer
EL:
    push rsi
    sub rsp, 48
    mov rsi, rcx
    mov rcx, [hEvt]
    test rcx, rcx
    jz .eld
    xor edx, edx
    mov r8d, 1
    mov r9d, EVENTLOG_INFORMATION_TYPE
    mov qword [rsp+32], 0
    mov qword [rsp+40], 1
    mov qword [rsp+48], 0
    mov rdx, rsi
    mov qword [rsp+56], 0
    call ReportEventA
.eld:
    add rsp, 48
    pop rsi
    ret

; END v6.6
