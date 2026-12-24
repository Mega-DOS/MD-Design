# Apply extra checks according to the program being built

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This decision amends the scope of [ADR 0002](0002-restricted-c.md). A compiler that can build the microkernel can use a recursive parser. Requiring it to pass the microkernel’s own recursion check would force us to redesign a working parser before measuring whether its stack is a problem.

## Three separate decisions

- [02 P1](../specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) defines what must be rebuilt offline. It includes the compiler and all other required tools.
- [03 T4](../specs/03-installation-trust.md#t4--scope-of-trust) defines what the distribution protects. A protected copy of a command can still use ordinary C.
- [06 C1](../specs/06-base-languages.md#c1--what-the-bootstrap-must-build) defines the language and proof requirements for each output. An Executive service runs in user space and still belongs to the core.

## Consequences

**Executive scope amended by [ADR 0004](0004-executive-languages.md).** Privileged code requires the strictest checks. Only Executive services explicitly designated critical require the stack proof. Other critical user programs may also opt in. The native tools enforce the selected rules in both offline generations.

For ordinary userland, require evidence from a representative workload before imposing a coding restriction to save memory. Measure the whole [reference workstation](0006-first-reference-machine.md) under P1, including the comparison with swap disabled. A shortfall confined to the comparison does not justify a language restriction. For example, if nested declarations exhaust a compiler thread’s stack, test a nesting limit or change that parser before considering a broader prohibition. Keep ordinary protection, resource accounting, input validation and safe failure independent of this choice.
