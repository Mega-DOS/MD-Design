# The owner controls installed software

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**Accepted.** Once software is installed, the owner decides whether to keep using it. The distribution may warn of danger, end support, stop offering the software and offer a fix. Under no circumstances may the distribution break, disable, remove or invalidate an installed copy.

## Why

A personal computer must keep working for its owner even when the publisher considers continued use dangerous. The owner may depend on the only version that works with a particular device or document. The publisher cannot know what losing that capability would cost. The owner decides which risk to take.

## Consequences

- A security advisory is information. Even a confirmed compromise gives the publisher no emergency override. No forced update, expiry, mandatory acknowledgement or online check may stand between the owner and continued use.
- This applies equally to applications, components, drivers, the running system, retained installations and both recovery images. The owner can return to a retained working version after upgrading. Updates, rollback and removal follow the owner's choices. An advisory cannot change boot selection, remove functionality or trigger cleanup.
- A signing authority can lose the right to authorize **new** software. Keep the evidence for the exact software already installed. A later policy cannot withdraw that evidence or make the owner obtain permission again.
- Continue checking that the bytes are the ones installed. A changed executable cannot inherit the original's identity. An advisory about the original leaves those bytes and their use entirely in the owner's hands.

See [03 Installation trust](../specs/03-installation-trust.md#t3--publisher-authority-and-verified-rotation) and [05 Boot policy](../specs/05-boot-policy.md#b3--decide-which-bytes-may-execute).
