# Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This glossary defines the terms shared by the Mega-DOS specifications.

## Language

Use binary units (KiB, MiB, GiB) for memory and other sizes outside disk capacity. Use decimal units (KB, MB, GB) for disk capacity.

### Programs and authority

**DOS**

The whole base operating system of Mega-DOS, from the microkernel through the **Executive** to the command interpreter and everyday tools. Its aim is to give the user a working personal computer with as little machinery as the task requires.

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

**Sponsoring job**

The **job** responsible for the resources used on its behalf by the **Executive**. Sponsorship confers no **grant** or scheduling privilege.

**Executive**

The collection of system services that run in user space as part of the **core**. Each service has its own **grants**.

**Executive job**

The system **job** in which the **Executive** services share one **memory guarantee**. Each service runs in a separate **process**.

**Process**

A program instance with a private address space inside a **job**. Its **threads** share that address space. A process is the smallest unit the system can forcibly terminate.

**Thread**

An independently scheduled execution path in a **process**. A thread may cooperate with cancellation and exit normally.

**Notification**

An authorized [wake-up indication](docs/specs/13-kernel-and-ports.md#notifications-and-signals) that a source needs attention. Several arrivals can share one indication. The source retains the work.

**Signal**

A request or event with a meaning assigned by the **Executive** or runtime. A **process** can handle one cooperatively.

**Deadline**

An absolute instant on a specified clock. A [timed wait](docs/specs/13-kernel-and-ports.md#waiting-and-time) uses a monotonic clock.

**Service worker**

A **thread** that receives calls or retirement notices for a service. Unexpected loss of a worker ends the service **process**.

**Priority ceiling**

The highest scheduling priority a **thread** may use under its current authority, including any priority inherited from a caller.

**Interactive priority**

The temporary preference Mega-DOS gives work that answers user input, including work performed for it by a service.

**Soft real-time priority**

Scheduling preference for work with a time by which its result is useful, such as refilling an audio buffer or composing a display frame. A missed deadline degrades the experience.

**Capability**

Authority to perform specific operations on a resource. A resource name alone carries no authority.

**Grant**

An assignment of a **capability** to a recipient with a scope, rights and lifetime. A service grant also carries an immutable **interface view**.

**Handle**

A name a **process** uses for one of its live **grants**. Another process can use the same name for a different grant.

**Launch record**

The arguments, initial **handles** and **job** guarantees presented to a new **process**.

**Startup recipe**

The description of a selected startup component’s permitted resources, device bindings and initial connections. The component receives its **grants** at launch.

**Namespace**

A set of names and **bindings** through which objects can be addressed. Each **job** captures its own view at launch, except for name tables it explicitly shares live.

**Name table**

A collection of **bindings** used to construct a **namespace**. An explicitly shared live table exposes later changes to participating **jobs**.

**Binding**

An association between a name and an **object** or a view of one in a **namespace**. Use of the target requires a live **grant**.

**Object manager**

The service that manages the **Executive**’s **namespace** and constructs named views for **jobs** and their **processes**. Each service manages the contents of the objects it owns.

**Service endpoint**

A destination for calls to a particular instance of a service. A **grant** determines which operations a caller can request there.

**Shared target**

The [kernel binding](docs/specs/04-execution-abi.md#shared-targets) between one **service endpoint** instance and the service’s opaque ID for a live object. Different **grants** can refer to the same target with different rights or **interface views**. After the last reference ends, the kernel reuses the target record to notify the service.

**Delegation**

An expressly permitted **grant** derived from another grant. Each step can narrow the **interface view**, reduce rights or shorten the lifetime. None can increase.

**Built-in DOS interpreter**

The shell supplied with **DOS**. Its protected copy remains available if a chosen shell or desktop fails, and each invocation runs as an ordinary user **process**.

**Machine monitor**

The microkernel’s own developer interface for examining and changing the running machine. Its authority extends to the whole machine, while ordinary **inspection** is read-only and limited by the caller’s **grant**.

**Stage 0 monitor**

The **machine monitor** in its first role as the interactive console for **Stage 0**, available before the first **process** exists.

**Developer console**

The console whose possession authorizes control of the **machine monitor** while it is armed. An ordinary **grant** to a console **stream** carries only the allowed byte operations.

**Monitor-entry grant**

A **grant** that allows its holder to request entry to an armed **machine monitor**. The operator retains command authority at the **developer console**.

**Monitor buffer**

A named, bounded region of volatile memory that the **machine monitor** owns independently of the **processes** using it. A program can receive a **stream** backed by the buffer.

**run**

The **machine monitor** operation that starts a program in an isolated **process** under microkernel supervision.

**BREAK**

A serial line condition that requests entry to the **machine monitor** on an enabled **developer console**. Every byte value, including zero, remains available to a **stream**.

**cont**

The **machine monitor** operation that resumes an interrupted execution context when the microkernel can safely restore it.

**abort**

The **machine monitor** operation that terminates a suspended test started with **run**. Its **monitor buffers** survive termination.

**place**

The **machine monitor** operation that lays out an image in memory for inspection or execution without starting it.

**go**

The developer’s [unconditional surrender of the machine](docs/specs/07-microkernel-and-hal.md#placing-and-starting-a-replacement) to a selected image or entry point. Submitting the command ends any promise of recovery, including during preparation.

### Memory

**Launch minimum**

The **job**’s guaranteed resident capacity in RAM. If it uses less, all its ordinary pages stay resident.

**Preferred maximum**

The amount of committed capacity a **job** would like at launch.

**Approved maximum**

The negotiated commitment for ordinary allocations across all processes in the **job**, including the **launch minimum**.

**Memory guarantee**

The **job**’s [resident minimum and committed maximum](docs/specs/01-jobs-and-memory.md#j5--admission-and-ordinary-allocation). RAM and reserved swap back the full commitment, including unused capacity. Without swap, the entire approved maximum must fit in RAM.

**Page pin**

A requirement to keep a page resident in physical memory for a particular use. A pin alone does not preserve the virtual mapping through which a **process** accesses the page.

**Reply page**

The private writable page containing a caller’s inline reply bytes, incoming **grant** entries or both for a synchronous call.

**Reserved swap**

Space in the **VM dataset** set aside exclusively for paging. It can back a **job**’s commitment once storage and the paging path are operational. It cannot satisfy the **launch minimum**.

**Protected temporary allocation**

Extra capacity above a **job**’s guarantee, reserved for the lifetime of one operation once granted.

**Purgeable allocation**

Storage explicitly designated for reconstructible data. Its contents may be discarded while no user is protecting them.

### Objects and types

**Object**

An individually identifiable resource exposed by the **Executive**. The responsible service defines its lifetime and the operations it supports.

**Interface**

A set of related operations with defined behavior that an **object** offers to callers. The caller’s **grant** determines which of those operations it may use. An interface is a [first-class type](docs/specs/10-executive-and-dos.md#interfaces-as-types) in the **IDL**.

**Interface definition language (IDL)**

The language used to describe [Executive service interfaces](docs/specs/10-executive-and-dos.md#interface-definition-language) independently of the languages used by clients and services. An interface compiler generates the code that sends and receives calls.

**Interface view**

The set of **interfaces** and versions a service **grant** exposes for discovery and invocation. A caller can invoke an operation only through a visible interface version and with the required rights.

**Inspection**

A read-only **interface** supported by every exposed **object**. The owning service reports only facts visible through the caller’s **grant**. The DOS command [`info`](docs/specs/10-executive-and-dos.md#inspection-and-info) uses this interface.

**Open**

An **object** representing one use of a resource. For a file, independent opens have independent cursors and sharing agreements. Delegating a **handle** to an open shares that open’s cursor.

**Transaction**

An **object** representing a set of changes whose publication or abandonment can be decided together. Its scope and publication rights depend on the service.

**Publication owner**

The sole holder of the nondelegable **grant** to the **transaction** for an atomic writable **open**. Sharing the open shares its cursor and leaves the choice to publish or abandon the draft with the owner.

**Directory enumerator**

An **object** that keeps a caller’s position while listing a directory view.

**Namespace view**

An **object** exposing a selected set of **bindings** from the Executive namespace. A view can include captured and explicitly live name tables.

**Dataset**

An independently administered collection of objects in a filesystem. Its administrative parent, locations in a **namespace** and [snapshot ancestry](docs/specs/11-datasets.md#three-relationships) can differ. Earlier drafts called a rooted dataset a *subvolume*.

**Snapshot**

A [read-only view](docs/specs/08-disk-and-recovery.md#snapshot-boundary) of one eligible **dataset** at a point in time. A replica preserves the snapshot’s identity.

**Writable clone**

An independently writable branch starting from a **snapshot**. The source and the clone can share unchanged storage.

**Bookmark**

A movable name for a **snapshot**. Several bookmarks may refer to the same snapshot.

**Mountpoint**

A location in a **namespace** at which a **dataset** is presented. Resolving the location requires current authority.

**RAM volume**

A volatile filesystem, conventionally bound as `RAM:`, whose contents stay resident. Published files can outlive their creators.

**VM dataset**

The [dedicated dataset for paging](docs/specs/08-disk-and-recovery.md#vm-dataset). Its **reserved swap** survives reboot. The pager treats all slots as empty on a new boot.

**Filesystem object**

An **object** stored in a filesystem. It has an **object ID** within that filesystem and can have **properties**, **streams** and named children.

**Object ID**

The identity of a stored **filesystem object** within its filesystem, stable across renames and edits. A particular snapshot or live tree determines which state of the object is visible.

**Object revision**

The number of a published state of a **filesystem object** within one tree history. An older revision can cease to be available while its number remains in a reader’s hands.

**Pinned revision**

A published state held for an **open**, including the data and metadata needed to read it. Knowing the **object revision** alone gives no such hold.

**Atomic save**

Publication of a complete new **object revision** that preserves the **object ID**. Readers see a complete old or new state.

**Durability**

The guarantee that a published state survives loss of power under the backing store’s contract. An **atomic save** on a **RAM volume** provides complete visibility without durability.

**Save ID**

The identity of one attempt to publish an **atomic save** within a filesystem. A caller can use it to ask about the outcome with the appropriate authority.

**Save receipt**

Durable evidence that a particular **save ID** published a particular **object revision**. The filesystem retains this evidence for a bounded history of saves.

**Access mode**

The operations requested when creating an **open**. A delegated **grant** on that open may permit fewer operations.

**Sharing mode**

The kinds of access an open permits other opens of the same **filesystem object** to request while it remains active.

**File lock**

The **access mode** and **sharing mode** enforced for an open **filesystem object** in a particular tree. All names for the object observe the same lock.

**Document ID**

An optional persistent identity for a document that can travel between filesystems. An alias can use it to find the document after its local **object ID** changes.

**Directory entry**

A name in a parent **filesystem object** that refers to a stored child by its **object ID**. More than one entry can name the same object.

**Property**

A typed value describing an **object**. The value may be stored, computed or supplied by a live service.

**Access method**

A format-specific module that presents a typed **stream** as **properties**, **virtual streams** or child **objects**. Each access method defines which operations it supports, including any edits.

**Projected property**

A **property** derived from a **stream** by an **access method**. Its value comes from the stream even when the system keeps a cached copy.

**Stream**

The common byte I/O primitive of the **machine monitor** and **DOS**, a stream supplies or accepts a sequence of bytes. When the **Executive** exposes a stream as an **object**, its **interfaces** and the caller’s **grant** determine whether the caller can read, write, seek or replay those bytes.

**Stream reference**

A program’s local means of using a **stream** through a **grant**. Local aliases can share an **open** and its position.

**Standard role**

One of three optional [launch bindings](docs/specs/12-streams-and-pipes.md#standard-roles) for input (`i`), output (`o`) or diagnostics (`e`).

**Virtual Network Terminal (VNT)**

The switchable [text presentation](docs/specs/12-streams-and-pipes.md#presentation) a library supplies by default on **standard roles**.

**Pipe**

A bounded, one-way [stream](docs/specs/12-streams-and-pipes.md#live-pipes) that lets writers and readers work concurrently. Writers can have to wait for readers to make room.

**Virtual stream**

A **stream** whose bytes an **access method** supplies from another **stream**. An embedded thumbnail is one example.

**Main stream**

The default **stream** opened when no stream name is supplied. An object can have other streams without a main stream.

**Plain file**

A **filesystem object** with a **main stream**, no other streams and no children. An empty file has a main stream of length zero.

**Directory**

A **filesystem object** that holds children and has no **main stream**. An empty directory has no children yet.

**Directory view**

An **interface** for listing and opening the children of an **object**. An **access method** can provide a directory view of a ZIP archive while its **main stream** still holds the archive bytes.

**Uniform type identifier (UTI)**

A stable name for the type of an **object** or **stream**. A type can conform to several more general types.

**Type registry**

The system-wide catalog of known **UTIs**, their conformance relationships and the software that handles them.

**Serialization service**

The system service that flattens a native **filesystem object** into a portable byte stream and reconstructs objects from supported representations.

### Storage allocation

**Slab**

A contiguous region of filesystem blocks used to guide placement and combine nearby transfers.

**Volume Parameter Block (VPB)**

A summary of a native volume’s identity, geometry and placement for disk utilities. The first and last blocks each hold a copy. Optional fields describe write preferences and the last checkpoint recorded at clean close. Only the checkpoint rings can lead a native reader to the current tree.

**Checkpoint ring**

A set of deterministically located banks that take turns storing successive checkpoint copies. Native readers enter the filesystem through these rings.

**Allocation group**

A region of a partition containing adjacent **slabs** managed together for local space accounting. The partition retains allocation authority.

**Allocation region**

A contiguous set of **allocation groups** managed together within a partition.

**Allocation node**

The largest unit of placement within a partition. It contains adjacent **allocation regions** and can belong wholly to one file when free of other claims.

**Scrub**

A background check of stored contents and their replicas against the versions the filesystem expects. Where a verified copy survives, a scrub can repair a damaged replica.

**Emergency minimum**

The capacity protected from ordinary use so publication, recovery and reclamation can finish safely.

### Machine and installation

**Reference machine**

The target on which Mega-DOS must demonstrate an interactive workstation and complete offline self-hosting within a fixed physical memory budget. [02 M2](docs/specs/02-reference-machine.md#m2--x86-64-reference-configuration) defines the current machine. [P1](docs/specs/02-reference-machine.md#p1--two-workloads-to-demonstrate) permits **reserved swap** after storage startup and requires a comparison run with swap disabled.

**Bootstrap system**

The development system that grows from **Stage 0** into **Stage 1**. Bootstrapping is complete when **Stage 1** takes over as the continuing development system.

**Self-hosting**

The ability to reproduce a specified set of software from source on Mega-DOS using tools that are themselves part of that set. The set is the native toolchain at **Stage 0** and the **base system** at **Stage 1**.

**Stage 0**

The one-time **bootstrap system** on which the native toolchain first achieves **self-hosting**. It provides just enough of Mega-DOS to test the machine and build its successors.

**Stage 1**

The first **DOS** workstation built from **Stage 0** and capable of **self-hosting** the entire **base system**. It is the starting point for all further development.

**Bootstrap core**

The smallest part of the operating system needed to bring up the first isolated services. It remains resident as the microkernel.

**Machine port**

The [CPU, board and firmware support](docs/specs/13-kernel-and-ports.md#what-a-port-owns) needed to run Mega-DOS on one hardware configuration.

**Hardware abstraction layer (HAL)**

The machine-specific part of the **bootstrap core** that controls privileged processor operations and hardware protection.

**Base system**

The **DOS** components and native tools that **Stage 1** must reproduce, including required imports and ordinary user programs.

**Core**

The privileged machinery of Mega-DOS and the Executive services. This includes the **HAL**, any nanokernel or hypervisor, and the microkernel. The Executive remains in user space. The **immutable core** separately defines which release software the distribution protects.

**Restricted C**

The C23 profile used for the HAL and microkernel. It prohibits recursion and favors straightforward preprocessing. [06](docs/specs/06-base-languages.md) separately defines which outputs require a static stack proof.

**Objective-C23**

The Mega-DOS name for Objective-C with C23 as its base language. The **Executive** can use it alongside C23.

**Automatic reference counting (ARC)**

The ownership model for local **Objective-C23** instances in the **Executive**. The compiler arranges retains and releases. Strong references keep an instance alive. The service must avoid or break strong cycles. A local reference count does not determine the lifetime or rights of other holders of an **object**.

**Installation**

One installed instance of Mega-DOS with an identity, a chosen **distribution** and a release or developer status.

**Distribution**

The publisher selected for an **installation**. It authenticates new releases and recovery software and decides what it offers and supports. The [owner controls installed software](docs/adr/0005-owner-control-of-installed-software.md).

**Security advisory**

A warning about a risk and the actions the owner can take. An advisory carries no authority to change installed software or its use.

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

The small, stable record of the accepted **boot pair**, any pending pair and the status of a **trial**.

**Release manifest**

The **distribution**’s authenticated description of a release, its components and the combinations permitted on each machine.

**Handoff directory**

The loader’s description of the selected boot target, memory in use and startup components for the microkernel.

**Trial**

The one permitted startup attempt for a candidate update. Confirming the **system snapshot** establishes that the immutable core starts. Accepting the **boot pair** also requires working machine state.

**Startup epoch**

An installation’s record of a successful startup with an accepted **boot pair**. A completed snapshot set for that epoch can support local recovery.

**Rollback**

Selection of a retained, previously accepted **boot pair**, automatically after a failed trial or at the owner's request.

**Recovery**

An independently verified, stateless environment for repairing an **installation**, rescuing data or installing a minimal system from its own files.
