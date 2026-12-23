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
