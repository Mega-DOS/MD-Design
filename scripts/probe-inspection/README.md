# One inspection contract, two Swift bindings

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This host experiment exercises part of [10 E1](../../docs/specs/10-executive-and-dos.md#protocols-and-swift-clients). A Swift program fetches a page of fields by calling a C function directly or by wrapping a local Objective-C proxy conforming to `Inspectable`. Both builds implement the same Swift protocol. A failed fetch throws. A successfully delivered page is an immutable [random-access collection](https://github.com/swiftlang/swift/blob/main/stdlib/public/core/RandomAccessCollection.swift) of copied fields.

The [service fixture](Inspection.m) uses the [INFO example](../../docs/specs/10-executive-and-dos.md#inspection-and-info). The first page identifies running job 7. The second gives its 4 MiB resident minimum and 7 MiB committed maximum. The third reports 5 MiB resident and 6 MiB allocated. These are illustrative values.

Fixture grant 1 sees only the first page, grant 2 sees all three and grant 0 has no access. Guessing a page never widens a grant. After revoking grant 2, new requests fail, grant 1 still works and the [client](main.swift) can still traverse previously delivered values in either direction.

The grant numbers and field keys are test inputs. All calls occur in one process. This checks language bindings and error handling only. It exercises no kernel authorization, IPC, service restart or Mega-DOS runtime. The Objective-C build uses Apple’s runtime and Foundation. [Swift’s platform overview](https://www.swift.org/about/) explains why a new port needs its own interoperability work. The C build uses no Objective-C API.

## Reproduce on macOS

Run from this directory. Both builds passed with Apple Clang 21.0.0 and Apple Swift 6.4.4 on arm64. Each prints one success line.

```sh
set -eu
out=$(mktemp -d)
clang -x c -std=c23 -Wall -Wextra -Werror -c Inspection.m -o "$out/c.o"
swiftc -swift-version 6 -warnings-as-errors -I . -module-cache-path "$out/cache-c" \
    main.swift "$out/c.o" -o "$out/c"
"$out/c"
clang -std=c23 -DWITH_OBJC -fobjc-arc -Wall -Wextra -Werror -c Inspection.m -o "$out/objc.o"
swiftc -swift-version 6 -warnings-as-errors -I . -module-cache-path "$out/cache-objc" \
    -D WITH_OBJC -Xcc -DWITH_OBJC main.swift "$out/objc.o" -framework Foundation -o "$out/objc"
"$out/objc"
```

## Interface discovery

The separate [C experiment](discovery.c) compares three ways to discover four optional interfaces on each of 4,096 simulated opens under [10 E1](../../docs/specs/10-executive-and-dos.md#local-interface-discovery). Two processes use a Unix socket pair. Each synchronous exchange carries an 8-byte request and an 8-byte reply, including space for a mask in every variant. The fixture cycles through all 16 combinations and checks every answer and the number of exchanges. After warming up each variant it rotates their order over nine runs.

| Mode | Discovery strategy | Total exchanges including opens | Median elapsed on arm64 macOS |
| --- | --- | --- | --- |
| 0 | One extra request per optional interface | 20,480 | 115.040 ms |
| 1 | One extra request for all four | 8,192 | 47.327 ms |
| 2 | Include the mask in the open reply | 4,096 | 22.861 ms |

This measures the cost of extra synchronous exchanges on one host. It does not count context switches, perform file I/O, transfer grants, measure a network or predict Mega-DOS timings. All modes return the same information. Descriptor storage is a separate design choice. The fixture puts the mask in reply bytes to measure exchange counts. [04 A5](../../docs/specs/04-execution-abi.md#launch-record) carries the view in the protected grant and delivers a copy in the attachment.

Run from this directory with assertions enabled. Each row gives the mode, exchange count and elapsed milliseconds. Sorting the nine rows within each mode puts its median fifth.

```sh
set -eu
out=$(mktemp -d)
clang -std=c23 -O2 -Wall -Wextra -Werror discovery.c -o "$out/discovery"
"$out/discovery" > "$out/results"
LC_ALL=C sort -k1,1n -k3,3n "$out/results"
```

## Grant views

The [C model](views.c) gives two grants to open 91 identical rights and different [interface views](../../docs/specs/10-executive-and-dos.md#local-interface-discovery). A raw seek carrying a copied mask gets `unsupported` through the narrow grant and `denied` through the broader one. Even with the seek right, a hidden seek stays unsupported. Only a visible, permitted seek with valid arguments moves the cursor.

The model checks 4,096 combinations of three optional versions and three rights across a delegation. It also checks both issuance orders, private and unknown operations, filtered pages, revocation, endpoint replacement and a continuation replay through a grant with identical rights and view.

The freestanding compile checks the proposed 24-byte grant, 16-byte attachment and 336-byte receive record. The host supplies identity and liveness separately. These sizes exclude that state. The experiment exercises no kernel, IDL compiler, guest or network transport.

Run from this directory with assertions enabled.

```sh
set -eu
out=$(mktemp -d)
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -std=c23 -Wall -Wextra -Werror -fsyntax-only views.c
clang -std=c23 -O2 -Wall -Wextra -Werror views.c -o "$out/views"
"$out/views"
```
