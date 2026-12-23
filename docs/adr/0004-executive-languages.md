# Keep privileged C small and admit Objective-C23 in the Executive

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

The HAL and microkernel use restricted C23 and the assembly required by the machine. Keep macros simple and prohibit recursion. Executive services may use full C23 and Objective-C23, our name for Objective-C with C23 as its base language. A service can express an [Executive interface](../specs/10-executive-and-dos.md#proposed-interface-contracts) as a local protocol while clients continue using ordinary grants and messages.

Use automatic reference counting (ARC) for local Objective-C instances in the Executive. The compiler handles strong ownership across replacement, returns and cleanup. This keeps error paths manageable without a tracing collector. Services must break ownership cycles and account for the work and storage of destruction. Releasing a local reference cannot authorize a save or revoke another holder’s grant.

## Consequences

This amends the Executive rules in [ADR 0003](0003-core-and-userland.md). Applying the kernel’s language restrictions to every service made the implementation language depend on membership in the Executive. Keep the requirement to prove stack bounds for privileged code and explicitly designated critical programs, including selected Executive services. A critical service must account for every possible method target and the runtime itself. Include implicit releases and destruction in the proof. Even an acyclic list can cause a recursive sequence of calls. [Experiments with ARC](../../research/objc-runtime.md#how-deep-can-destruction-go) illustrate two ways to keep that sequence iterative.

Software in the Executive remains part of the core. Keep dependencies small, control runtime changes to dispatch and charge the cost of every service to the workstation. The runtime implementation, system library, weak reference and autorelease support, and first critical service roster remain open.

As soon as any required service uses Objective-C23, [both offline builds](../specs/09-native-tools.md#n5--proving-independence) must translate its original source and rebuild the necessary tools and runtime locally. A native translator to C23 is sufficient. This lets us evaluate a small separate translator alongside an integrated front end.
