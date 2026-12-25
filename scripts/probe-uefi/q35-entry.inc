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

// Emit this table after the diagnostic to preserve the original code layout.
.macro q35_gdt
descriptors:
    .quad 0
    .quad 0x00af9a000000ffff, 0x00cf92000000ffff
    .quad 0x00afba000000ffff, 0x00cfb2000000ffff
    .quad 0x00afda000000ffff, 0x00cfd2000000ffff
    .quad 0x00affa000000ffff, 0x00cff2000000ffff
.endm
