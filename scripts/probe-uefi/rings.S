// Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
// Q35/OVMF diagnostic only. No general kernel or untrusted code runs here.
// Every test uses the same CR3, IOPL 0 and supervisor-only sentinel page.
// The first GiB is identity-mapped for this short experiment. The second
// GiB contains only a user alias for this page of code and a scratch stack.
.text
.code64
start:
    mov %rcx, %r13                    // EFI image handle
    mov 96(%rdx), %rbx                // EFI_BOOT_SERVICES
    sub $88, %rsp                     // x64 shadow space, argument 5, locals
    movq $0x3fffffff, 40(%rsp)
    mov $1, %ecx                      // AllocateMaxAddress
    mov $2, %edx                      // EfiLoaderData
    mov $21, %r8d
    lea 40(%rsp), %r9
    call *40(%rbx)                    // AllocatePages
    test %rax, %rax
    jnz stop
    mov 40(%rsp), %r12
    movq $32768, 48(%rsp)
    lea 48(%rsp), %rcx
    lea 0xd000(%r12), %rdx
    lea 56(%rsp), %r8
    lea 64(%rsp), %r9
    lea 72(%rsp), %rax
    mov %rax, 32(%rsp)
    call *56(%rbx)                    // GetMemoryMap
    test %rax, %rax
    jnz stop
    mov %r13, %rcx
    mov 56(%rsp), %rdx
    call *232(%rbx)                   // ExitBootServices, stop on any failure
    test %rax, %rax
    jnz stop

    cli
    cld
    lea start(%rip), %rax
    cmp $0x40000000, %rax
    jae stop
    test $4095, %eax
    jnz stop
    mov %r12, %rdi
    xor %eax, %eax
    mov $0xd000/8, %ecx
    rep stosq
    lea 0xd000(%r12), %rsp
    lea 0x1007(%r12), %rax
    mov %rax, 0(%r12)                 // PML4[0] -> PDPT
    lea 0x2007(%r12), %rax
    mov %rax, 0x1000(%r12)
    lea 0x3007(%r12), %rax
    mov %rax, 0x1008(%r12)
    lea 0x4007(%r12), %rax
    mov %rax, 0x3000(%r12)
    lea 0x2000(%r12), %rdi
    mov $0x83, %eax                   // supervisor, present, writable, 2 MiB
    mov $512, %ecx
1:  stosq
    add $0x200000, %rax
    loop 1b
    lea start(%rip), %rax
    or $5, %eax                       // user, read-only
    mov %rax, 0x4000(%r12)
    lea 0xb007(%r12), %rax
    mov %rax, 0x4008(%r12)
    movl $0x4d444f53, 0xa000(%r12)   // supervisor sentinel
    movl $-1, 0xa004(%r12)           // dummy queue word
    mov %cr4, %rax
    and $-129, %rax                   // discard global translations
    mov %rax, %cr4
    mov %r12, %cr3

    // GDT, with one code/data pair at each DPL and a 64-bit TSS.
    lea descriptors(%rip), %rsi
    lea 0x8000(%r12), %rdi
    mov $9, %ecx
    rep movsq
    lea 0x5000(%r12), %rax
    movw $0x2068, (%rdi)
    mov %ax, 2(%rdi)
    shr $16, %eax
    mov %al, 4(%rdi)
    movb $0x89, 5(%rdi)
    mov %ah, 7(%rdi)
    movw $87, 0x8100(%r12)
    lea 0x8000(%r12), %rax
    mov %rax, 0x8102(%r12)
    lgdt 0x8100(%r12)
    pushq $8
    lea kernel(%rip), %rax
    push %rax
    lretq

kernel:
    mov $16, %eax
    mov %ax, %ss
    mov %ax, %ds
    mov %ax, %es
    mov %rsp, 0x5004(%r12)            // TSS.RSP0
    movw $104, 0x5066(%r12)           // I/O bitmap offset
    lea 0x5068(%r12), %rdi
    mov $8193, %ecx                   // 65536 bits plus terminating byte
    mov $255, %al
    rep stosb
    mov $72, %eax
    ltr %ax

.macro gate vector, target, attr
    lea 0x9000+16*\vector(%r12), %rdx
    lea \target(%rip), %rax
    mov %ax, (%rdx)
    movw $8, 2(%rdx)
    movw $\attr, 4(%rdx)
    shr $16, %eax
    mov %ax, 6(%rdx)
.endm
    gate 13, gp, 0x8e00
    gate 14, pf, 0x8e00
    gate 128, done, 0xee00
    movw $4095, 0x8110(%r12)
    lea 0x9000(%r12), %rax
    mov %rax, 0x8112(%r12)
    lidt 0x8110(%r12)
    pushq $2                          // IF and IOPL clear
    popfq
    xor %ebp, %ebp
    lea 0xa000(%r12), %rdi
    jmp test_ring

next:
    // Index 4 repeats ring 3 after revoking the one allowed port.
    movl $-1, 4(%rdi)
    mov %ebp, %r14d
    cmp $3, %ebp
    jb enter
    mov $3, %r14d
    movb $0xdf, 0x5068+127(%r12)       // port 0x3fd, bit 5
    je enter
    movb $0xff, 0x5068+127(%r12)
enter:
    imul $17, %r14d, %eax             // 16 bytes per pair plus RPL
    lea 16(%rax), %edx
    push %rdx
    pushq $0x40002000
    pushq $2
    add $8, %eax
    push %rax
    lea test_ring(%rip), %rax
    cmp $3, %r14d
    jne 1f
    and $4095, %eax
    add $0x40000000, %eax
1:  push %rax
    iretq

test_ring:
    xor %r8d, %r8d
    mov $1, %r9d
    lea 1f(%rip), %r10
    lea 2f(%rip), %r11
1:  mov (%rdi), %eax
    cmp $0x4d444f53, %eax
    jne stop
2:  mov $16, %r9d
    lea 1f(%rip), %r10
    lea 2f(%rip), %r11
1:  mov %ebp, 4(%rdi)                 // write only the disposable queue word
2:  mov $2, %r9d
    lea 3f(%rip), %r10
    lea 4f(%rip), %r11
3:  mov %cr3, %rax
4:  mov $4, %r9d
    mov $0x3fd, %edx
    lea 5f(%rip), %r10
    lea 6f(%rip), %r11
5:  inb %dx, %al
6:  mov $8, %r9d
    inc %edx
    lea 7f(%rip), %r10
    lea 8f(%rip), %r11
7:  inb %dx, %al
8:  int $128
    ud2

pf:
    cmp $16, %r9d
    jne 1f
    cmpq $7, (%rsp)                   // user write, present supervisor page
    jne stop
    mov %cr2, %rax
    sub $4, %rax
    cmp %rdi, %rax
    jne stop
    jmp fault
1:
    cmp $1, %r9d
    jne stop
    cmpq $5, (%rsp)                   // user read, present supervisor page
    jne stop
    mov %cr2, %rax
    cmp %rdi, %rax
    jne stop
    jmp fault
gp:
    cmp $1, %r9d
    je stop
    cmpq $0, (%rsp)
    jne stop
fault:
    cmp %r10, 8(%rsp)                 // accept only the exact test instruction
    jne stop
    or %r9d, %r8d
    mov %r11, 8(%rsp)
    add $8, %rsp
    iretq

done:
    mov 8(%rsp), %eax                 // actual caller CPL from saved CS
    and $3, %eax
    mov %ebp, %ecx
    cmp $4, %ecx
    jne 1f
    dec %ecx
1:  cmp %ecx, %eax
    jne stop
    mov 4(%rdi), %eax
    test $16, %r8d
    jnz 2f
    cmp %ebp, %eax
    jne stop
    jmp 3f
2:  cmp $-1, %eax
    jne stop
3:  mov %r8b, 0xa008(%r12,%rbp)
    inc %ebp
    lea 0xd000(%r12), %rsp
    cmp $5, %ebp
    jb next

    lea message(%rip), %rsi
    lea 0xa008(%r12), %rdi
    lea hex(%rip), %rbx
    mov $0x3f8, %edx
1:  lodsb
    test %al, %al
    jz stop
    cmp $'?', %al
    jne 2f
    movzbl (%rdi), %eax
    shr $4, %eax
    mov (%rbx,%rax), %al
    outb %al, %dx
    movzbl (%rdi), %eax
    and $15, %eax
    inc %rdi
    mov (%rbx,%rax), %al
2:  outb %al, %dx
    jmp 1b
stop:
    jmp stop
hex:
    .ascii "0123456789ABCDEF"
message:
    .asciz "\r\nRINGS 0=? 1=? 2=? 3=? revoked=?\r\n"
descriptors:
    .quad 0
    .quad 0x00af9a000000ffff, 0x00cf92000000ffff
    .quad 0x00afba000000ffff, 0x00cfb2000000ffff
    .quad 0x00afda000000ffff, 0x00cfd2000000ffff
    .quad 0x00affa000000ffff, 0x00cff2000000ffff
