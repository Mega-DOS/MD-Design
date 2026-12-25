# Keep bytes, presentation and publication separate

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** Use a [stream reference](../specs/12-streams-and-pipes.md#standard-roles) for byte operations. A tool can work from a monitor buffer before a filesystem exists. Later it can use an open or a pipe with the same operations. A filesystem object can have many streams, children and properties. Descriptors and buffered C I/O are library choices.

Give standard roles a switchable text presentation. This makes prompts and ordinary text useful while keeping binary transfers exact. It costs binary tools an explicit raw choice. A named role supplies neither ambient authority nor a guarantee that a destination survives.

Keep [outcomes per destination](../specs/12-streams-and-pipes.md#independent-results). Losing a replaceable log must be visible. It cannot by itself invalidate a good object. Conversely a useful diagnostic log can survive an unsuccessful compile. The launcher must track both outcomes and the exit status. Only the publication owner can decide to replace the previous object.
