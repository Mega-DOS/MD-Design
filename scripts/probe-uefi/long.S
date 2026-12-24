// Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
// QEMU x86-64 legacy BIOS boot sector. No disk writes.
.code16
.text
start:
    cli
    xorw %ax,%ax
    movw %ax,%ds
    movw %ax,%es
    cld
    movw $0x1000,%di
    movw $6144,%cx
    rep stosw
    movl $0x2003,0x1000
    movl $0x3003,0x2000
    movl $0x0083,0x3000
    movl %cr4,%eax
    orl $0x20,%eax
    movl %eax,%cr4
    movl $0x1000,%eax
    movl %eax,%cr3
    movl $0xc0000080,%ecx
    rdmsr
    orl $0x100,%eax
    wrmsr
    lgdt 0x7c90
    movl %cr0,%eax
    orl $0x80000001,%eax
    movl %eax,%cr0
    ljmp $8,$0x7ca0
.org 0x80
    .quad 0,0x00af9a000000ffff
    .word 15
    .long 0x7c80
.org 0xa0
.code64
    movabs $0x0a0d3436444d,%r8
    movw $0x3f8,%dx
1:
    movq %r8,%rax
    outb %al,%dx
    shrq $8,%r8
    jnz 1b
    hlt
.org 510
    .word 0xaa55
