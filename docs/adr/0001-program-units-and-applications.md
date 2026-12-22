# Serialize program units as PE32+ and applications as ZIP

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

A program unit has a native manifest and typed streams for its code, data, relocations and resources. Flattening a unit produces a single PE32+ stream. This lets the system load native streams directly and lets a small standalone tool travel as one file.

An application can contain several units, plug-ins, frameworks and shared resources. Flattening the application produces a ZIP package whose manifest preserves the object hierarchy and relationships. Making the whole application one executable would force the executable loader to understand packaging decisions such as language selection.

The object selected for export determines the format, even for an application with just one unit. [04 Execution ABI](../specs/04-execution-abi.md) defines the COFF `.OBJ` and static `.LIB` inputs used to build a PE32+ `.EXE`.

## Bootstrap scope

The minimal system understands executable units and text files. Basic properties are optional. A source file needs only its main stream. A command can ship as one PE32+ file with its own resources. The build tools can write and read those forms directly.

## Later work

The serialization service can extend the same model to other native object types. A proposed first test exports one program unit and then its enclosing application. Import the PE32+ stream and compare the unit’s loadable contents and resources. Import the ZIP package and check that the units still share the same application resources. Neither operation transfers the original installation’s grants.
