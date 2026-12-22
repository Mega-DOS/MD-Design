# MD-Design

Design documentation for Mega-DOS.

## Draft specifications

The first three specifications describe the same machine from different perspectives. They can be reviewed in parallel. See the [glossary](GLOSSARY.md) for shared terms.

| Draft | Question it answers | Informs |
| --- | --- | --- |
| [01 · Jobs and memory](docs/specs/01-jobs-and-memory.md) | What must a build be able to allocate, share and revoke? | 04 Execution ABI |
| [02 · Reference machine](docs/specs/02-reference-machine.md) | What must fit and what must the hardware enforce? | 04 Execution ABI and 05 Boot policy |
| [03 · Installation trust](docs/specs/03-installation-trust.md) | Which software may this installation boot, update and recover? | 05 Boot policy |

The acceptance cases describe work to verify. Implementation results belong with the corresponding [MD-Design issues](https://github.com/Mega-DOS/MD-Design/issues). Specification numbers identify documents independently of issue numbers.

## License and attribution

OpenAI Codex co-authored the draft specifications, glossary, [C research notes](research/restricted-c-guides.md), [agent instructions](AGENTS.md) and [GitHub issue workflow](docs/agents/issue-tracker.md).

Original design documentation and artwork are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). See [LICENSE.txt](LICENSE.txt).

Suggested attribution: “Mega-DOS design materials by Mega-DOS contributors,” with a link to [this repository](https://github.com/Mega-DOS/MD-Design) and the license. Indicate changes when sharing adaptations.

Third-party materials retain their own licenses and attribution notices.

## Logo artwork

The canonical artwork is the [horizontal logo](assets/mega-dos-logo.svg) and [square mark](assets/mega-dos-mark.svg). The [avatar SVG](assets/mega-dos-avatar.svg) adds a plum background. The [512 px PNG](assets/mega-dos-avatar.png) is for GitHub's profile picture upload.

The bars use identical dimensions and shared horizontal alignment. The SD-card inset is part of the mark. Earlier raster explorations are in [assets/concepts](assets/concepts).

Original artwork is offered under CC BY 4.0 to the extent rights exist. Credit Mega-DOS contributors, link to this repository and the license, and indicate changes when sharing adaptations.

## Regenerating assets

Run `python3 scripts/build-logos.py assets` to regenerate the SVGs. On macOS, run `swift scripts/render-svg.swift assets/mega-dos-avatar.svg assets/mega-dos-avatar.png 512 512` to regenerate the GitHub avatar.

The generator and renderer are available under the [MIT License](scripts/LICENSE).
