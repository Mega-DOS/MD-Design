# Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This glossary defines the terms shared by the Mega-DOS specifications.

## Language

Use binary units (KiB, MiB, GiB) for memory and other sizes outside disk capacity. Use decimal units (KB, MB, GB) for disk capacity.

### Programs and authority

**Program unit**

One linked body of code with its own data, resources and loading requirements. Its native form is a **filesystem object** with typed **streams** described by a **unit manifest**. Its single-stream representation is PE32+.

**Unit manifest**

The description of a **program unit** that identifies its constituent **streams** and how they form a loadable image.

**Application**

A **filesystem object** that brings together one or more **program units**, shared resources and other child objects as a single installable whole. Its portable representation is a ZIP package.

**Application manifest**

The description of an **application** that identifies its entry points, components, dependencies and permitted variants.

**Job**

A unit of work with a shared **memory guarantee** and a lifetime that bounds delegated authority. A build can span several **processes** in one job.

**Process**

A program instance with a private address space inside a **job**. Its **threads** share that address space.

**Thread**

An independently scheduled execution path in a **process**.

**Priority ceiling**

The highest scheduling priority a **thread** may use under its current authority, including any priority inherited from a caller.

**Interactive priority**

The temporary preference Mega-DOS gives work that answers user input, including work performed for it by a service.

**Soft real-time priority**

Scheduling preference for work with a time by which its result is useful, such as refilling an audio buffer or composing a display frame. A missed deadline degrades the experience.

**Capability**

Authority to perform specific operations on a resource. A resource name alone carries no authority.

**Grant**

An assignment of a **capability** to a recipient with a scope, rights and lifetime.

**Handle**

A name a **process** uses for one of its live **grants**. Another process can use the same name for a different grant.

**Launch record**

The arguments, initial **handles** and **job** guarantees presented to a new **process**.

**Startup recipe**

The description of a selected startup component’s permitted resources, device bindings and initial connections. The component receives its **grants** at launch.

**Service endpoint**

A destination for calls to a particular instance of a service. A **grant** determines which operations a caller can request there.

**Delegation**

An expressly permitted **grant** derived from another grant. Each step can narrow the rights or shorten the lifetime. Neither can increase.

**Machine monitor**

A developer facility with unrestricted access to the running system. Ordinary read-only inspection is a separate service.

### Memory

**Launch minimum**

The least guaranteed capacity a **job** needs to start.

**Preferred maximum**

The upper end of the range a **job** requests at launch.

**Approved maximum**

The **job**’s guaranteed capacity for ordinary allocations, including its **launch minimum**. This is its **memory guarantee**.

**Memory guarantee**

A commitment of physical capacity to a **job** up to its **approved maximum**, including the portion it has yet to use.

**Protected temporary allocation**

Extra capacity above a **job**’s guarantee, reserved for the lifetime of one operation once granted.

**Purgeable allocation**

Storage explicitly designated for reconstructible data. Its contents may be discarded while no user is protecting them.

### Filesystem objects and types

**Filesystem object**

An item with its own identity and properties. It can contain **streams** and child objects at the same time.

**Property**

A typed attribute of a **filesystem object**.

**Stream**

An independently accessible sequence of bytes belonging to a **filesystem object**.

**Main stream**

The default **stream** opened when no stream name is supplied. An object can have other streams without a main stream.

**Plain file**

A **filesystem object** with a **main stream**, no other streams and no children. An empty file has a main stream of length zero.

**Directory**

A **filesystem object** that holds children and has no **main stream**. An empty directory has no children yet.

**Uniform type identifier (UTI)**

A stable name for the type of a **filesystem object** or **stream**. A type can conform to several more general types.

**Type registry**

The system-wide catalog of known **UTIs**, their conformance relationships and the software that handles them.

**Serialization service**

The system service that flattens a native **filesystem object** into a portable byte stream and reconstructs objects from supported representations.

### Machine and installation

**Reference machine**

The AArch64 target on which Mega-DOS must demonstrate an interactive workstation and complete offline self-hosting within 16 MiB of physical RAM (16,777,216 bytes), without swap.

**Bootstrap**

The process of reproducing the minimal system and the tools needed to build it, starting at disk bootloader entry.

**Bootstrap core**

The smallest part of the operating system needed to bring up the first isolated services. It remains resident as the microkernel.

**Hardware abstraction layer (HAL)**

The machine-specific part of the **bootstrap core** that controls privileged processor operations and hardware protection.

**Base system**

The operating system together with the native tools required for the **bootstrap**, including any imported components.

**Restricted C**

Standard C23 with the explicit restrictions that apply to the **base system**. The native tools enforce those restrictions when building it.

**Installation**

One installed instance of Mega-DOS with an identity, a chosen **distribution** and a release or developer status.

**Distribution**

The publisher selected for an **installation**, with authority over its **immutable core** and recovery policy.

**Immutable core**

The protected release software required for startup, basic operation, security, updates and recovery, including essential user-space components.

**Developer installation**

An **installation** permanently designated for modifying the core. A fresh installation on the same machine has a different identity.

**System snapshot**

A read-only version of the installed system software.

**State checkpoint**

A recoverable version of machine-wide state compatible with a **system snapshot**. Personal files and preferences have a separate history.

**Boot pair**

A **system snapshot** and the compatible **state checkpoint** selected together for startup.

**Boot record**

The small, stable record of the confirmed **boot pair**, any pending pair and the status of a **trial**.

**Release manifest**

The **distribution**’s authenticated description of a release, its components and the combinations permitted on each machine.

**Handoff directory**

The loader’s description of the selected boot target, memory in use and startup components for the microkernel.

**Trial**

The first unconfirmed startup of a proposed system and state pair. Confirmation requires a usable base system.

**Rollback**

Automatic selection of a previously confirmed and still permitted **system snapshot** and matching **state checkpoint**.

**Recovery**

An independently verified environment for repairing an **installation** when no permitted working release remains.
