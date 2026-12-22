# Start with C23 and justify each restriction

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

Target the full C23 standard. Base-system code may use any standard feature unless [06 Base languages](../specs/06-base-languages.md) records a specific restriction. Keep the bootstrap compiler simple, guard against common mistakes at hostile interfaces and measure the cost of both the compiler and the code it generates on the 16 MiB workstation.

An allowlist would make us settle hundreds of language decisions before we have a working compiler. It would also turn an early implementation gap into a reason to rewrite otherwise suitable C. Even a feature that costs compiler space can reduce the memory needed to compile the system. For example, a union can shrink every token in a parser’s working set.

The bootstrap core stays resident as the microkernel. Count the code and runtime helpers it actually needs against its footprint. Measure the compiler separately while it runs alongside the rest of the workstation.

## When to restrict C

Identify a serious failure mode or a measured resource cost. Try a narrower remedy at the offending interface. If the problem persists, document the affected use, why the restriction helps, how the native tools enforce it and a test showing what remains legal. Count the cost of the checker and any replacement code.

For example, a service may wait for requests forever. An authorized caller can still submit two records that refer to each other. Bound the traversal of that request, reject the cycle and keep the service available. Ordinary C loops remain useful in both places.

## Consequences

Keep the existing rules for recursion, dispatch and bounded allocation. Apply them to the base system, including the compiler’s own sources. A compiler can implement a construct that its own build forbids. A feature missing from an early compiler remains implementation work unless a restriction is independently justified.

Use the [coding guides](../../research/restricted-c-guides.md) to identify risks worth investigating. Mega-DOS is a consumer operating system. Safety-of-life certification is outside our scope.
