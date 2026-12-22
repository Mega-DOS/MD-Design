# MD-Design

Design documentation for Mega-DOS.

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
