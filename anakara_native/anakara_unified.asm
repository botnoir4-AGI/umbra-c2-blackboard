; ANAKARA v6.0 Unified Native Binary v2 - FIXED
; nasm -f win64 anakara_unified.asm -o anakara_core.obj
; GoLink.exe /entry anakara_main /console /o anakara_core.exe anakara_core.obj

bits 64
default rel

ANKR_MAGIC      equ 0x414E4B52
HEADER_SIZE     equ 12
INTEGRITY_SIZE  equ 32
MAX_PAYLOAD     equ 65536
HEARTBEAT_MS    equ 30000
POLL_MS         equ 5000
MORPH_SZ        equ 262144
PAT_ESZ         equ 128
MAX_PATS        equ 256
ANTI_ESZ        equ 32
MAX_ANTI        equ 100

section .rdata readonly align=16
    s_banner:   db 'ANAKARA v6.0 Native Core OK',13,10,0
    s_hb:       db 'ANAKARA v6.0 Heartbeat',13,10,0
    s_notask:   db 'ANAKARA v6.0 Idle',13,10,0
    s_AllocVM:  db 'NtAllocateVirtualMemory',0
    s_QryTime:  db 'NtQuerySystemTime',0

    align 16
    sha_k:
        dd 0x428a2f98
        dd 0x71374491
        dd 0xb5c0fbcf
        dd 0xe9b5dba5
        dd 0x3956c25b
        dd 0x59f111f1
        dd 0x923f82a4
        dd 0xab1c5ed5
        dd 0xd807aa98
        dd 0x12835b01
        dd 0x243185be
        dd 0x550c7dc3
        dd 0x72be5d74
        dd 0x80deb1fe
        dd 0x9bdc06a7
        dd 0xc19bf174
        dd 0xe49b69c1
        dd 0xefbe4786
        dd 0x0fc19dc6
        dd 0x240ca1cc
        dd 0x2de92c6f
        dd 0x4a7484aa
        dd 0x5cb0a9dc
        dd 0x76f988da
        dd 0x983e5152
        dd 0xa831c66d
        dd 0xb00327c8
        dd 0xbf597fc7
        dd 0xc6e00bf3
        dd 0xd5a79147
        dd 0x06ca6351
        dd 0x14292967
        dd 0x27b70a85
        dd 0x2e1b2138
        dd 0x4d2c6dfc
        dd 0x53380d13
        dd 0x650a7354
        dd 0x766a0abb
        dd 0x81c2c92e
        dd 0x92722c85
        dd 0xa2bfe8a1
        dd 0xa81a664b
        dd 0xc24b8b70
        dd 0xc76c51a3
        dd 0xd192e819
        dd 0xd6990624
        dd 0xf40e3585
        dd 0x106aa070
        dd 0x19a4c116
        dd 0x1e376c08
        dd 0x2748774c
        dd 0x34b0bcb5
        dd 0x391c0cb3
        dd 0x4ed8aa4a
        dd 0x5b9cca4f
        dd 0x682e6ff3
        dd 0x748f82ee
        dd 0x78a5636f
        dd 0x84c87814
        dd 0x8cc70208
        dd 0x90befffa
        dd 0xa4506ceb
        dd 0xbef9a3f7
        dd 0xc67178f2

    sha_h0:
        dd 0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a
        dd 0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19

section .data readwrite align=16
    pAllocVM:   dq 0
    pQryTime:   dq 0
    hStd:       dq 0
    cyc_cnt:    dd 0
    last_hb:    dq 0
    morph_ptr:  dq 0
    pat_cnt:    dd 0
    nxt_pat:    dd 1
    anti_cnt:   dd 0
    pat_lib:    times PAT_ESZ * MAX_PATS db 0
    anti_reg:   times ANTI_ESZ * MAX_ANTI db 0

section .bss align=16
    tsk_buf:    resb MAX_PAYLOAD + HEADER_SIZE + INTEGRITY_SIZE
    hsh_buf:    resb 32
    morph_mem:  resb MORPH_SZ

section .text code align=16

global anakara_main
anakara_main:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    sub rsp, 40
    lea rcx, [s_banner]
    call Prn
    call Resolv
    test eax, eax
    jnz .die
    ; Morph region is now in .bss (no runtime alloc needed for bootstrap)
    lea rax, [morph_mem]
    mov [morph_ptr], rax
.lp:
    inc dword [cyc_cnt]
    call ChkHB
    lea rcx, [s_notask]
    call Prn
    mov ecx, POLL_MS
    call Slp
    jmp .lp
.die:
    add rsp, 40
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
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
    cmp cl, 'n'
    jne .fn
    movzx ecx, word [rax+2]
    cmp cl, 't'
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

; === EXPORT TABLE RESOLVER ===
; RCX=func_name(ASCII), RDX=module_base -> RAX=address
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
    movzx al, byte [rsi]
    movzx dl, byte [rdi]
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

; === EVOLUTION ENGINE ===
EvoRun:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    mov r12d, [pat_cnt]
    xor r13d, r13d
    xor ebx, ebx
.evs:
    cmp ebx, r12d
    jge .evd
    mov eax, ebx
    imul eax, PAT_ESZ
    lea rsi, [pat_lib]
    add rsi, rax
    mov ecx, [rsi+4]
    mov edx, [rsi+8]
    mov r8d, [rsi+12]
    cmp r8d, 3
    jl .evk
    test edx, edx
    jnz .evk
    inc r13d
    jmp .evr
.evk:
    inc ebx
    jmp .evs
.evr:
    mov eax, ebx
    imul eax, PAT_ESZ
    lea rsi, [pat_lib]
    add rsi, rax
    lea rdi, [rsi+PAT_ESZ]
    mov ecx, r12d
    sub ecx, ebx
    dec ecx
    jle .evrm
    imul ecx, PAT_ESZ
    rep movsb
.evrm:
    dec dword [pat_cnt]
    dec r12d
    jmp .evs
.evd:
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    xor eax, eax
    ret

; === STUBS (expandable) ===
Prn:
    ret
Slp:
    ret

; END ANAKARA v6.0 UNIFIED v2
