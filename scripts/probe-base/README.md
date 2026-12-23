# Inspection without Foundation

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This experiment checks [06 C2](../../docs/specs/06-base-languages.md#clang-source-compatibility) and [10 E1](../../docs/specs/10-executive-and-dos.md#objective-c-base-library). One [C header](Report.h) describes a buffer of fields. A [C23 caller](client.c) asks for a report. An [Objective-C provider](provider.m) sends a class message to a local root class implementing a protocol. The provider returns one or two fields depending on the simulated grant. The caller also checks denial, insufficient capacity and a null buffer.

## Results

On arm64 macOS with Apple Clang 21.0.0, the executable passed. Its direct dynamic dependencies were the Objective-C runtime and `libSystem`. Compiling to objects first lets the final link name the runtime explicitly. The source sees only the local header. Neither translation unit imports Foundation.

Both files also compiled as freestanding AArch64 objects. The provider references message dispatch, module registration and metadata boundaries for the selected GNUstep runtime ABI. This is a code generation check. Mega-DOS remains free to use its own ABI.

The example dispatches a class method with ARC enabled. It creates no instances. It tests neither allocation and destruction nor actual grants, IPC, a Mega-DOS link or the 16 MiB workstation. The native compiler comparison remains open.

## Reproduce on macOS with Xcode

Run both commands from this directory. The first builds and executes the host check. Inspect the direct dependencies printed by `otool`.

```sh
set -eu
out=$(mktemp -d)
clang -std=c23 -nostdinc -pedantic-errors -Wall -Wextra -Werror -c client.c -o "$out/client.o"
clang -std=c23 -nostdinc -fobjc-arc -Wall -Wextra -Werror -c provider.m -o "$out/provider.o"
clang "$out/client.o" "$out/provider.o" -lobjc -o "$out/check"
otool -L "$out/check"
"$out/check"
echo 'Inspection passed'
```

The second compiles both sources for the reference processor and lists the provider’s unresolved symbols.

```sh
set -eu
out=$(mktemp -d)
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -nostdinc -std=c23 -pedantic-errors -Wall -Wextra -Werror -Oz -c client.c -o "$out/client.o"
clang --target=aarch64-none-elf -mcpu=cortex-a53 -ffreestanding -nostdinc -std=c23 -fobjc-runtime=gnustep-2.0 -fobjc-arc -Wall -Wextra -Werror -Oz -c provider.m -o "$out/provider.o"
xcrun llvm-nm -u "$out/provider.o"
```

## Where language mode matters

Clang accepts `typedef int id;` in C23 and diagnoses a conflict with the built-in object type in Objective-C mode. Keep the C compiler mode available for existing C sources. Test shared headers in both modes.

Ordinary class messages work here without an Apple class library. Clang’s [literal expressions](https://clang.llvm.org/docs/ObjectiveCLiterals.html) make more specific assumptions. In separate Objective-C tests with no headers, `@42` and `@[]` required declarations of `NSNumber` and `NSArray`, respectively.
