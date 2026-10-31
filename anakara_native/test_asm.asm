bits 64
default rel

; Test problematic instructions
section .text
test_func:
    mov rax, gs:[0x60]
    mov rax, [rax+0x18]
    mov rsi, [rax+0x20]
    mov rdi, rsi
.loop:
    mov rsi, [rsi]
    cmp rsi, rdi
    je .fail
    mov rax, [rsi+0x38]
    test rax, rax
    jz .loop
    ; These are the problematic lines:
    movzx ecx, word [rax]
    cmp cl, 'n'
    jne .loop
    movzx ecx, word [rax+2]
    cmp cl, 't'
    jne .loop
    xor eax, eax
    ret
.fail:
    mov eax, 1
    ret
