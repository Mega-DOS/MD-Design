#!/usr/bin/env python3
"""Generate the Mega-DOS SVG identity assets."""
from pathlib import Path
import sys

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)

cyan = "#00e7e5"
pink = "#ff008e"
peach = "#ffab72"
plum = "#1b0823"

mark = f"""
  <g id="mark">
    <path fill="{cyan}" d="M0 15Q0 0 15 0H57L100 49 143 0H177L200 23V140H0Z"/>
    <path fill="{plum}" d="M151 12H174L185 23V53H151Z"/>
    <path fill="{peach}" d="M156 19H161V34H156ZM164 19H169V34H164ZM172 24H177V34H172Z"/>
    <circle fill="{peach}" cx="100" cy="100" r="43"/>
    <path fill="{pink}" d="M0 125H18V119H34V112H51V104H70V110H130V104H149V112H166V119H182V125H200V140H127V132L100 163 73 132V140H0Z"/>
    <path fill="{pink}" d="M0 168H72V180H0ZM128 168H200V180H128ZM0 188H72V200H0ZM128 188H200V200H128Z"/>
  </g>"""

# Original geometric letterforms. The paths use even-odd fill for counters.
glyphs = {
    "M": (90, "M0 108V0H22L45 36 68 0H90V108H66V42L45 74 24 42V108Z"),
    "e": (70, "M0 45Q0 22 23 22H47Q70 22 70 45V71H23V82Q23 88 31 88H68V108H23Q0 108 0 85ZM23 52H47V45Q47 41 41 41H30Q23 41 23 47Z"),
    "g": (70, "M0 45Q0 22 23 22H70V99Q70 121 47 121H5V101H43Q47 101 47 95V91H23Q0 91 0 70ZM23 46V67Q23 72 30 72H47V41H30Q23 41 23 46Z"),
    "a": (70, "M4 22H47Q70 22 70 45V108H23Q0 108 0 87V78Q0 59 23 59H47V45Q47 41 41 41H4ZM23 81V86Q23 90 29 90H47V76H29Q23 76 23 81Z"),
    "-": (30, "M0 58H30V76H0Z"),
    "D": (86, "M0 0H49Q86 0 86 36V72Q86 108 49 108H0ZM25 23V85H47Q61 85 61 70V38Q61 23 47 23Z"),
    "O": (86, "M25 0H61Q86 0 86 25V83Q86 108 61 108H25Q0 108 0 83V25Q0 0 25 0ZM25 26V82Q25 85 30 85H56Q61 85 61 82V26Q61 23 56 23H30Q25 23 25 26Z"),
    "S": (80, "M24 0H80V23H30Q24 23 24 29V35Q24 41 30 41H56Q80 41 80 65V84Q80 108 56 108H0V85H50Q56 85 56 79V71Q56 64 50 64H24Q0 64 0 40V24Q0 0 24 0Z"),
}
letters = []
x = 246
for ch in "Mega-DOS":
    width, path = glyphs[ch]
    color = pink if ch == "-" else cyan
    letters.append(f'<path fill="{color}" fill-rule="evenodd" transform="translate({x} 44)" d="{path}"/>')
    x += width + (14 if ch in "a-" else 8)
right = x - 8
width = right + 12

def svg(viewbox, title, desc, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" role="img" aria-labelledby="title desc">
  <title id="title">{title}</title>
  <desc id="desc">{desc}</desc>
{body}
</svg>
'''

(out / "mega-dos-mark.svg").write_text(svg(
    "0 0 224 224", "Mega-DOS mark", "A cyan floppy-disk M with a sunset and an SD-card inset.",
    f'<g transform="translate(12 12)">{mark}</g>'))
(out / "mega-dos-avatar.svg").write_text(svg(
    "0 0 224 224", "Mega-DOS avatar", "The Mega-DOS mark on a dark plum background.",
    f'<path fill="{plum}" d="M0 0H224V224H0Z"/><g transform="translate(12 12)">{mark}</g>'))
word = "\n".join(letters)
(out / "mega-dos-logo.svg").write_text(svg(
    f"0 0 {width} 224", "Mega-DOS", "The Mega-DOS sunset disk mark and geometric wordmark.",
    f'<g transform="translate(12 12)">{mark}</g>\n  <g id="wordmark">{word}</g>\n  <path fill="{pink}" d="M246 180H{right}V192H246Z"/>'))
print(f"Generated three SVGs in {out}; wordmark viewBox {width} × 224")
