# Mega-DOS

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

This glossary defines the terms shared by the Mega-DOS specifications.

## Language

Use binary units (KiB, MiB, GiB) for memory and other sizes outside disk capacity. Use decimal units (KB, MB, GB) for disk capacity.

### Programs and authority

**Job**

A unit of work with a shared **memory guarantee** and a lifetime that bounds delegated authority. A build can span several **processes** in one job.

**Process**

A program instance with a private address space inside a **job**. Its **threads** share that address space.

**Thread**

An independently scheduled execution path in a **process**.

**Capability**

Authority to perform specific operations on a resource. A resource name alone carries no authority.

**Grant**

An assignment of a **capability** to a recipient with a scope, rights and lifetime.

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

### Machine and installation

**Reference machine**

The AArch64 target on which Mega-DOS must demonstrate an interactive workstation and complete offline self-hosting within 16 MiB of physical RAM (16,777,216 bytes), without swap.

**Bootstrap**

The process of reproducing the minimal system and the tools needed to build it, starting at disk bootloader entry.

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

**Boot record**

The small, stable record of the confirmed **system snapshot** and **state checkpoint**, any pending pair and the status of a **trial**.

**Trial**

The first unconfirmed startup of a proposed system and state pair. Confirmation requires a usable base system.

**Rollback**

Automatic selection of a previously confirmed and still permitted **system snapshot** and matching **state checkpoint**.

**Recovery**

An independently verified environment for repairing an **installation** when no permitted working release remains.
