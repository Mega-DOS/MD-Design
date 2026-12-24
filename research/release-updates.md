# What Fedora and FreeBSD release and update

*Co-authored by Mega-DOS contributors and OpenAI Codex.*

**The software a project tests together can be larger than the update a
machine installs.** Fedora tests release images and also promotes individual
package updates. FreeBSD maintains a release branch for the base system and
can deliver one correction from that branch through two different tools.

## Fedora Linux

At the [Final freeze](https://fedoraproject.org/wiki/Change_deadlines),
Fedora fixes the package set for the release, subject to approved blocker
fixes and freeze exceptions. Each candidate build of the distribution
(a *compose*) gets a [validation event](https://fedoraproject.org/wiki/QA:Release_validation_test_plan).
The plan combines automated tests with manual installation and functional
checks across products and architectures. Other packages approved during
the freeze can appear in the separate `updates` repository on release day.
An installation updated that day can already differ from the release image.

For a traditional RPM installation, [Koji builds the packages and Bodhi
manages publication](https://fedoraproject.org/wiki/Bodhi). Maintainers
can build related packages against one another under a temporary
[Koji side tag](https://fedoraproject.org/wiki/Bodhi/BuildRootOverrides)
and submit the group as one update. [Bodhi](https://bodhi.readthedocs.io/en/stable/user/update_states.html)
checks the target release and upgrade path. The normal route runs through
`updates-testing` to `updates`. [Tester feedback and time in testing](https://bodhi.readthedocs.io/en/stable/user/testing.html)
can each affect eligibility for promotion.

Fedora [reports running openQA](https://fedoraproject.org/wiki/OpenQA) on
every candidate compose. Its separate update tests cover all critical
path updates and selected other packages. They include a subset of release
checks and can build and test fresh installer and live images incorporating
the update. Certain failures block critical path updates unless waived.
Stable status alone therefore cannot tell us which tests ran or passed.

On the machine, [DNF](https://dnf5.readthedocs.io/en/latest/commands/upgrade.8.html)
can upgrade selected packages or all installed packages, resolving dependencies
from enabled repositories. [Fedora Silverblue](https://fedoraproject.org/atomic-desktops/silverblue/)
illustrates another option. [An rpm-ostree upgrade](https://coreos.github.io/rpm-ostree/administrator-handbook/)
prepares a new deployment for the next boot and normally retains the previous
one. Locally layered packages can persist across upgrades.

## FreeBSD

[FreeBSD release engineering](https://docs.freebsd.org/en/articles/freebsd-releng/)
normally takes base system changes through `main` and a testing period before
merging them to a stable branch. Ports have a separate branch and package
build. The [15.0 schedule](https://www.freebsd.org/releases/15.0R/schedule/)
records the creation of `stable/15`, then `releng/15.0`, five beta builds
and four release candidates. Changes to a [frozen release branch](https://www.freebsd.org/releng/)
require approval. The schedule records builds and dates. It gives no test
results for a particular upgrade.

The [FreeBSD Handbook](https://docs.freebsd.org/en/books/handbook/cutting-edge/)
describes traditional installations from archives such as `kernel.txz` and
`base.txz`. On supported releases, `freebsd-update` fetches and installs
binary security and errata patches. A userland fix may require restarting
only the affected programs. Activating a patched kernel requires a reboot.

The [15.0 announcement](https://www.freebsd.org/releases/15.0R/announce/)
offered packaged base systems (*pkgbase*) as a technology preview and made
them the default for VM and public cloud images. It retained support for
distribution sets and `freebsd-update` throughout the 15 branch.

One [syslogd correction](https://www.freebsd.org/security/advisories/FreeBSD-EN-26:14.syslogd.asc)
reached `releng/15.0` at `15.0-RELEASE-p10`. For amd64 and arm64 the notice
specifies `pkg upgrade -r FreeBSD-base` for packaged installations and
`freebsd-update fetch` followed by `freebsd-update install` for distribution
sets. Both paths end with restarting `syslogd`. The [source commit](https://cgit.freebsd.org/src/commit/?id=998de2d14e25)
credits a tester, and the notice records verification that the source patch
applied. Neither documents an end-to-end test of both binary update paths.
