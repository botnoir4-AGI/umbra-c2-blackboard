; ============================================================
; ANAKARA v6.0 Part 2/3: Task Parser + Command Handlers + SHA256
; Append to anakara_core.asm after Part 1/3
; ============================================================

; ═══════════════════════════════════════════════════
; SHA-256 IMPLEMENTATION (Pure x86-64, No Library)
; ═══════════════════════════════════════════════════
; Input:  RCX = data pointer, RDX = length in bytes
; Output: RSI = hash output buffer (32 bytes)
; Clobbers: RAX, RBX, RCX, RDX, R8-R15, XMM0-XMM7

section .rdata
    ; SHA-256 round constants (first 32 bits of fractional parts of cube roots of first 64 primes)
    align 16
    sha256_k:
        dd 0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5
        dd 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5
        dd 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3
        dd 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174
        dd 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc
        dd 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da
        dd 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7
        dd 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967
        dd 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13
        dd 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85
        dd 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3
        dd 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070
        dd 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5
        dd 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3
        dd 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208
        dd 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
    
    ; Initial hash values (first 32 bits of fractional parts of square roots of first 8 primes)
    sha256_h0:
        dd 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a
        dd 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19

section .text

; ── SHA256 COMPUTE ──
; RCX = input data, RDX = byte length, R8 = output buffer (32B)
SHA256_Compute:
    push rbx
    push rsi
    push rdi
    push r12
    push r13
    push r14
    push r15
    sub rsp, 128            ; Workspace for W[64]
    
    mov r12, rcx            ; Data pointer
    mov r13, rdx            ; Length
    mov r14, r8             ; Output buffer
    
    ; Initialize H[0..7] from constants
    lea rsi, [sha256_h0]
    lea rdi, [rsp + 64]     ; H workspace at rsp+64
    movaps xmm0, [rsi]
    movaps [rdi], xmm0
    movaps xmm1, [rsi + 16]
    movaps [rdi + 16], xmm1
    
    ; Process each 64-byte block
    xor r15d, r15d          ; Block counter
.sha_block_loop:
    mov eax, r15d
    shl eax, 6              ; Block offset = block_num * 64
    cmp eax, r13d
    jge .sha_padding
    
    ; Load 16 words (big-endian to little-endian conversion)
    lea rsi, [r12 + rax]
    lea rdi, [rsp]          ; W[0..15] at rsp
    xor ecx, ecx
.sha_load_words:
    mov edx, [rsi + rcx*4]
    bswap edx               ; Big-endian → Little-endian
    mov [rdi + rcx*4], edx
    inc ecx
    cmp ecx, 16
    jl .sha_load_words
    
    ; Extend W[16..63]
    mov ecx, 16
.sha_extend:
    ; W[i] = sigma1(W[i-2]) + W[i-7] + sigma0(W[i-15]) + W[i-16]
    mov eax, [rsp + (ecx-2)*4]
    mov ebx, eax
    shr ebx, 10
    mov r8d, eax
    ror r8d, 17
    mov r9d, eax
    ror r9d, 19
    xor r8d, r9d
    xor r8d, ebx            ; sigma1
    
    mov eax, [rsp + (ecx-7)*4]
    add r8d, eax
    
    mov eax, [rsp + (ecx-15)*4]
    mov ebx, eax
    shr ebx, 3
    mov r9d, eax
    ror r9d, 7
    mov r10d, eax
    ror r10d, 18
    xor r9d, r10d
    xor r9d, ebx            ; sigma0
    add r8d, r9d
    
    mov eax, [rsp + (ecx-16)*4]
    add r8d, eax
    
    mov [rsp + ecx*4], r8d
    inc ecx
    cmp ecx, 64
    jl .sha_extend
    
    jmp .sha_rounds

.sha_padding:
    ; TODO: Implement PKCS#7 padding for final block
    ; For now, skip if not aligned (prototype limitation)
    jmp .sha_finalize

.sha_rounds:
    ; 64 compression rounds
    ; Working variables a-h loaded from H
    lea rsi, [rsp + 64]     ; H workspace
    mov eax, [rsi]          ; a
    mov ebx, [rsi + 4]      ; b
    mov ecx, [rsi + 8]      ; c
    mov edx, [rsi + 12]     ; d
    mov r8d, [rsi + 16]     ; e
    mov r9d, [rsi + 20]     ; f
    mov r10d, [rsi + 24]    ; g
    mov r11d, [rsi + 28]    ; h
    
    xor edi, edi            ; Round counter
.sha_round_loop:
    ; T1 = h + Sigma1(e) + Ch(e,f,g) + K[i] + W[i]
    mov esi, r8d
    ror esi, 6
    mov ebp, r8d
    ror ebp, 11
    xor esi, ebp
    mov ebp, r8d
    ror ebp, 25
    xor esi, ebp            ; Sigma1(e)
    
    mov ebp, r8d
    and ebp, r9d
    mov r15d, r8d
    not r15d
    and r15d, r10d
    or ebp, r15d            ; Ch(e,f,g)
    
    lea r15, [sha256_k]
    add esi, ebp
    add esi, [r15 + rdi*4]  ; K[i]
    add esi, [rsp + rdi*4]  ; W[i]
    add esi, r11d           ; + h = T1
    
    ; T2 = Sigma0(a) + Maj(a,b,c)
    mov ebp, eax
    ror ebp, 2
    mov r15d, eax
    ror r15d, 13
    xor ebp, r15d
    mov r15d, eax
    ror r15d, 22
    xor ebp, r15d           ; Sigma0(a)
    
    mov r15d, eax
    and r15d, ebx
    mov r13d, eax
    and r13d, ecx
    or r15d, r13d
    mov r13d, ebx
    and r13d, ecx
    or r15d, r13d           ; Maj(a,b,c)
    add ebp, r15d           ; T2
    
    ; Update working variables
    mov r11d, r10d          ; h = g
    mov r10d, r9d           ; g = f
    mov r9d, r8d            ; f = e
    mov r8d, edx
    add r8d, esi            ; e = d + T1
    mov edx, ecx            ; d = c
    mov ecx, ebx            ; c = b
    mov ebx, eax            ; b = a
    mov eax, esi
    add eax, ebp            ; a = T1 + T2
    
    inc edi
    cmp edi, 64
    jl .sha_round_loop
    
    ; Add compressed chunk to current hash value
    lea rsi, [rsp + 64]
    add [rsi], eax
    add [rsi + 4], ebx
    add [rsi + 8], ecx
    add [rsi + 12], edx
    add [rsi + 16], r8d
    add [rsi + 20], r9d
    add [rsi + 24], r10d
    add [rsi + 28], r11d
    
    inc r15d
    jmp .sha_block_loop

.sha_finalize:
    ; Copy final hash to output (big-endian)
    lea rsi, [rsp + 64]
    mov edi, 0
.sha_output:
    mov eax, [rsi + rdi*4]
    bswap eax
    mov [r14 + rdi*4], eax
    inc edi
    cmp edi, 8
    jl .sha_output
    
    add rsp, 128
    pop r15
    pop r14
    pop r13
    pop r12
    pop rdi
    pop rsi
    pop rbx
    ret

; ═══════════════════════════════════════════════════
; TASK PARSER (ANKR Binary Protocol)
; ═══════════════════════════════════════════════════
; Input:  RCX = raw task bytes, RDX = total length
; Output: EAX = 0 success, 1 error
;         Parsed fields stored in global struct

section .data
    parsed_task_id:     dd 0
    parsed_priority:    db 0
    parsed_cmd_type:    db 0
    parsed_payload_len: dw 0
    parsed_payload_ptr: dq 0

section .text

ParseTask:
    push rsi
    push rdi
    
    mov rsi, rcx            ; Raw data
    mov rdi, rdx            ; Length
    
    ; Minimum size check: HEADER(12) + INTEGRITY(32) = 44
    cmp rdi, HEADER_SIZE + INTEGRITY_SIZE
    jl .pt_fail
    
    ; Verify magic
    mov eax, [rsi]
    cmp eax, ANKR_MAGIC
    jne .pt_fail
    
    ; Extract header fields
    mov eax, [rsi + 4]
    mov [parsed_task_id], eax
    
    movzx eax, byte [rsi + 8]
    mov [parsed_priority], al
    
    movzx eax, byte [rsi + 9]
    mov [parsed_cmd_type], al
    
    movzx eax, word [rsi + 10]
    mov [parsed_payload_len], ax
    
    ; Verify total length matches
    movzx ecx, word [rsi + 10]
    add ecx, HEADER_SIZE + INTEGRITY_SIZE
    cmp edi, ecx
    jl .pt_fail
    
    ; Set payload pointer
    lea rax, [rsi + HEADER_SIZE]
    mov [parsed_payload_ptr], rax
    
    ; Verify SHA256 integrity
    lea r8, [hash_buffer]
    mov rcx, rsi
    movzx rdx, word [rsi + 10]
    add rdx, HEADER_SIZE
    call SHA256_Compute
    
    ; Compare computed hash with embedded hash
    lea rsi, [hash_buffer]
    movzx rdi, word [parsed_payload_len]
    add rdi, HEADER_SIZE
    mov rcx, [parsed_payload_ptr]
    add rcx, rdi            ; Points to embedded hash
    mov edx, 32
    xor eax, eax
.pt_cmp_hash:
    movzx r8d, byte [rsi + rax]
    movzx r9d, byte [rcx + rax]
    cmp r8d, r9d
    jne .pt_fail
    inc eax
    cmp eax, 32
    jl .pt_cmp_hash
    
    ; Success
    xor eax, eax
    pop rdi
    pop rsi
    ret

.pt_fail:
    mov eax, 1
    pop rdi
    pop rsi
    ret

; ═══════════════════════════════════════════════════
; COMMAND DISPATCHER
; ═══════════════════════════════════════════════════
DispatchCommand:
    ; Read parsed cmd_type and jump to handler
    movzx eax, byte [parsed_cmd_type]
    
    cmp al, CMD_HEARTBEAT
    je .cmd_heartbeat
    cmp al, CMD_FILE_READ
    je .cmd_file_read
    cmp al, CMD_FILE_WRITE
    je .cmd_file_write
    cmp al, CMD_FILE_LIST
    je .cmd_file_list
    cmp al, CMD_MORPH_STORE
    je .cmd_morph_store
    cmp al, CMD_MORPH_LOAD
    je .cmd_morph_load
    cmp al, CMD_MORPH_LIST
    je .cmd_morph_list
    cmp al, CMD_EVO_RUN
    je .cmd_evo_run
    cmp al, CMD_EVO_STATUS
    je .cmd_evo_status
    
    ; Unknown command
    mov eax, -1
    ret

.cmd_heartbeat:
    call HandleHeartbeat
    ret
.cmd_file_read:
    call HandleFileRead
    ret
.cmd_file_write:
    call HandleFileWrite
    ret
.cmd_file_list:
    call HandleFileList
    ret
.cmd_morph_store:
    call HandleMorphStore
    ret
.cmd_morph_load:
    call HandleMorphLoad
    ret
.cmd_morph_list:
    call HandleMorphList
    ret
.cmd_evo_run:
    call HandleEvolutionRun
    ret
.cmd_evo_status:
    call HandleEvolutionStatus
    ret

; ═══════════════════════════════════════════════════
; COMMAND HANDLERS
; ═══════════════════════════════════════════════════

HandleHeartbeat:
    ; Push heartbeat to GitHub + update timestamp
    lea rcx, [str_heartbeat]
    call PrintString
    
    mov rax, [pNtQuerySysTime]
    lea rcx, [last_heartbeat_tick]
    call rax
    
    ; TODO: HTTP POST to GitHub heartbeat file
    xor eax, eax
    ret

HandleFileRead:
    ; Payload: path(null-term)
    ; Open file via NtCreateFile, read via NtReadFile
    mov rcx, [parsed_payload_ptr]
    ; TODO: Convert ASCII path to UNICODE_STRING
    ; TODO: NtCreateFile + NtReadFile + base64 encode result
    xor eax, eax
    ret

HandleFileWrite:
    ; Payload: path(null-term) + data
    mov rcx, [parsed_payload_ptr]
    ; TODO: Parse path, validate within ADIR, write via NtWriteFile
    xor eax, eax
    ret

HandleFileList:
    ; Payload: dir_path(null-term)
    ; TODO: NtQueryDirectoryFile enumeration
    xor eax, eax
    ret

HandleMorphStore:
    ; Payload: name(null-term) + code_bytes
    ; Store pattern in binary pattern library
    mov rcx, [parsed_payload_ptr]
    movzx edx, word [parsed_payload_len]
    ; TODO: Parse name, compute hash, store in pattern array
    xor eax, eax
    ret

HandleMorphLoad:
    ; Payload: pattern_id (4 bytes uint32)
    mov rcx, [parsed_payload_ptr]
    mov eax, [rcx]          ; pattern_id
    ; TODO: Lookup pattern by ID, verify hash, JIT to morph region, execute
    xor eax, eax
    ret

HandleMorphList:
    ; Return summary of all stored patterns
    ; TODO: Iterate pattern array, build JSON response
    xor eax, eax
    ret

HandleEvolutionRun:
    ; Apply all 5 evolution rules to pattern library
    ; TODO: Iterate patterns, apply toxic/low_rate/stale/promote/emergency rules
    xor eax, eax
    ret

HandleEvolutionStatus:
    ; Return evolution metrics
    ; TODO: Count patterns, anti-patterns, compute overall success rate
    xor eax, eax
    ret
