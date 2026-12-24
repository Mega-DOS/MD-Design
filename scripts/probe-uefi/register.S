// Test fixture for disposable x64 OVMF variables only.
// Mega-DOS contributors and OpenAI Codex. MIT, see scripts/LICENSE.
.text
.macro require_absent name
    leaq \name(%rip), %rcx
    leaq .Lglobal(%rip), %rdx
    xorl %r8d, %r8d
    movq $0, 48(%rsp)
    leaq 48(%rsp), %r9
    movq $0, 32(%rsp)
    callq *72(%rbx)                 // GetVariable
    movabsq $0x800000000000000e, %rdx
    cmpq %rdx, %rax                // EFI_NOT_FOUND
    jne .Lfail
.endm

.macro set_variable name, data, end
    leaq \name(%rip), %rcx
    leaq .Lglobal(%rip), %rdx
    movl $7, %r8d                  // NV | BS | RT
    movl $(\end-\data), %r9d
    leaq \data(%rip), %rax
    movq %rax, 32(%rsp)
    callq *88(%rbx)                // SetVariable
    testq %rax, %rax
    jne .Lfail
.endm

.globl start
start:
    // EFI_SYSTEM_TABLE.RuntimeServices. Shadow space, fifth argument and locals.
    movq 88(%rdx), %rbx
    subq $600, %rsp
    require_absent .Lnumber
#ifdef BOOT_NEXT
    require_absent .Ltrial
    require_absent .Lnext
#endif
    // Read up to 256 existing entries, keeping their relative order.
    leaq .Lorder(%rip), %rcx
    leaq .Lglobal(%rip), %rdx
    xorl %r8d, %r8d
    movq $512, 48(%rsp)
    leaq 48(%rsp), %r9
    leaq 66(%rsp), %rax
    movq %rax, 32(%rsp)
    callq *72(%rbx)
    testq %rax, %rax
    jne .Lfail
    set_variable .Lnumber, .Lentry, .Lend
    leaq .Lorder(%rip), %rcx
    leaq .Lglobal(%rip), %rdx
    movl $7, %r8d
    movq 48(%rsp), %r9
    addq $2, %r9
    movw $0x4d44, 64(%rsp)
    leaq 64(%rsp), %rax
    movq %rax, 32(%rsp)
    callq *88(%rbx)
    testq %rax, %rax
    jne .Lfail
#ifdef BOOT_NEXT
    // The extra option is deliberately absent from BootOrder.
    set_variable .Ltrial, .Lcandidate, .Ldone
    set_variable .Lnext, .Lid, .Lafter_id
#endif
    movl $2, %ecx                 // EfiResetShutdown
    xorl %edx, %edx
    xorl %r8d, %r8d
    xorl %r9d, %r9d
    callq *104(%rbx)
.Lfail:
    pause
    jmp .Lfail
.p2align 3
.Lglobal:
    .quad 0x11d293ca8be4df61, 0x8c2b0398e0000daa
.Lnumber:
    .short 'B','o','o','t','4','D','4','4',0
.Lorder:
    .short 'B','o','o','t','O','r','d','e','r',0
.macro partition
    .byte 4,1
    .short 42
    .long 1
    .quad 2048,131072
    .long 0x621face0
    .short 0xe982,0x46fa
    .byte 0x86,0x95,0x06,0xb3,0x2c,0x27,0x8c,0x5d
    .byte 2,2
.endm
.Lentry:
    .long 1                       // LOAD_OPTION_ACTIVE
    .short .Lend-.Lhd
    .short 'M','e','g','a','-','D','O','S',0
.Lhd:
    partition
.Lfile:
    .byte 4,4
    .short .Lstop-.Lfile
    .short 92,'E','F','I',92,'M','E','G','A','D','O','S',92
    .short 'L','O','A','D','E','R','.','E','F','I',0
.Lstop:
    .byte 0x7f,0xff,4,0
.Lend:
#ifdef BOOT_NEXT
.Ltrial:
    .short 'B','o','o','t','4','D','4','5',0
.Lnext:
    .short 'B','o','o','t','N','e','x','t',0
.Lid:
    .short 0x4d45
.Lafter_id:
.Lcandidate:
    .long 1
    .short .Ldone-.Ldisk
    .short 'M','e','g','a','-','D','O','S',' ','T','e','s','t',0
.Ldisk:
    partition
    .byte 4,4
    .short .Llast-.Lpath+4
.Lpath:
    .short 92,'E','F','I',92,'M','E','G','A','D','O','S',92,'T','E','S','T',92
    .short 'L','O','A','D','E','R','.','E','F','I',0
.Llast:
    .byte 0x7f,0xff,4,0
.Ldone:
#endif
