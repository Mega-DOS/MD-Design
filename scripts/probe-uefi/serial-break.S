// Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
// QEMU Q35 diagnostic only. Known devices, fixed routing, trusted code,
// no guest OS or DMA takeover. Never run this image on physical hardware.
#include "q35-entry.inc"

    // Reuse the obsolete EFI memory map for the fourth GiB's page directory.
    // Identity map the I/O APIC and local APIC supervisor-only and uncached.
    lea 0xd000(%r12), %rdi
    xor %eax, %eax
    mov $512, %ecx
    rep stosq
    mov $0xfec0009b, %eax
    mov %rax, 0xd000+502*8(%r12)
    add $0x200000, %eax
    mov %rax, 0xd000+503*8(%r12)
    lea 0xd003(%r12), %rax
    mov %rax, 0x1018(%r12)
    mov %r12, %cr3

    gate 0x44, serial, 0x8e00
    gate 0xff, spurious, 0x8e00
    movw $4095, 0x8110(%r12)
    lea 0x9000(%r12), %rax
    mov %rax, 0x8112(%r12)
    lidt 0x8110(%r12)

    mov $0xff, %al                    // mask both legacy PICs
    outb %al, $0x21
    outb %al, $0xa1
    mov $0xfee00000, %edi             // firmware left xAPIC enabled
    movl $0x10000, 0x320(%rdi)        // mask local timer
    movl $0x10000, 0x350(%rdi)
    movl $0x10000, 0x360(%rdi)
    movl $0x1ff, 0xf0(%rdi)
    movl $0, 0x80(%rdi)
    mov $0xfec00000, %esi
    movl $0x19, (%rsi)                // GSI 4 to APIC ID 0, vector 0x44
    movl $0, 16(%rsi)
    movl $0x18, (%rsi)
    movl $0x44, 16(%rsi)

    mov $0x3fb, %edx
    mov $3, %al                       // 8N1, DLAB clear
    outb %al, %dx
    mov $0x3f9, %edx
    xor %eax, %eax
    outb %al, %dx
    inc %edx
    mov $7, %al                       // reset FIFOs, receive trigger 1
    outb %al, %dx
    mov $0x3fc, %edx
    mov $0xb, %al                     // OUT2, RTS, DTR
    outb %al, %dx
    mov $0x3fd, %edx
    inb %dx, %al
    mov $0x3f9, %edx
    mov $5, %al                       // receiver line status and data ready
    outb %al, %dx

    lea greeting(%rip), %rsi
1:  lodsb
    test %al, %al
    jz enter
    call put
    jmp 1b

enter:
    xor %r15d, %r15d                  // only the interrupted loop advances this
    xor %r14d, %r14d
    xor %r13d, %r13d                  // extra vectors with no pending UART cause
    xor %r11d, %r11d                  // preceding LSR
    pushq $0x43                       // ring 3 data selector
    pushq $0x40002000
    pushq $0x202                      // IF set, IOPL 0
    pushq $0x3b                       // ring 3 code selector
    lea spin(%rip), %rax
    and $4095, %eax
    add $0x40000000, %eax
    push %rax
    iretq

spin:
    inc %r15
    jmp spin

serial:
    // Only the trusted two-instruction loop runs. Inspect status before
    // reading data or polling TX. A pending vector can outlive its cause.
    cmpw $0x3b, 8(%rsp)
    jne stop
    mov $0x3fa, %edx
    inb %dx, %al
    test $1, %al
    jnz empty
    mov %al, %r8b                     // IIR
    mov $0x3fd, %edx
    inb %dx, %al
    mov %al, %r9b                     // LSR
    mov $0x3f8, %edx
    inb %dx, %al
    mov %al, %r10b                    // RBR
    movl $0, 0xb0(%rdi)               // local APIC EOI
    // Two IRQs can arrive back-to-back. Require progress only across
    // the deliberate pauses just before and after each BREAK.
    mov %r9b, %al
    or %r11b, %al
    test $0x10, %al
    jz 1f
    cmp %r14, %r15
    je stop
1:  mov %r15, %r14
    mov %r9b, %r11b
    mov %r8b, %al
    call put
    mov %r9b, %al
    call put
    mov %r10b, %al
    call put
    mov %r13b, %al
    call put
    xor %r13d, %r13d
spurious:
    iretq
empty:
    inc %r13d
    movl $0, 0xb0(%rdi)
    iretq

put:
    mov %al, %cl
    mov $0x3fd, %edx
1:  inb %dx, %al
    test $32, %al
    jz 1b
    mov $0x3f8, %edx
    mov %cl, %al
    outb %al, %dx
    ret
stop:
    cli
    hlt
    jmp stop
greeting:
    .asciz "\r\nMD-BREAK\r\n"
    q35_gdt
