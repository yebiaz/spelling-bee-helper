"""Everything about how the app looks: the stylesheet and the drawn pieces.

Colours, fonts and the light base live in .streamlit/config.toml. The bees and the
honeycomb are drawings in static/, and Streamlit serves that folder at app/static.
"""

import math
from html import escape

from definitions import define, lookupURL
from game import RANKS

INK = "#2A2118"
INK_SOFT = "#6A573C"
PAPER_LIGHT = "#FBF4E2"
HONEY = "#E5A52E"
AMBER = "#B86F12"
WAX = "#8A4B1F"
EDGE = "#CDB98E"
MOSS = "#55692F"
CLAY = "#9A3B22"

DIFF_COLOR = {0: MOSS, 1: "#C98514", 2: CLAY}
DIFF_NAME = {0: "common", 1: "middling", 2: "obscure"}

BEE_TOP = "app/static/bee-top.png"
BEE_SIDE = "app/static/bee-side.png"

CSS = f"""
<style>
.stApp, .stApp * {{ font-variant-numeric: lining-nums; }}
.stApp {{
    background:
        radial-gradient(60rem 34rem at 8% 96%, rgba(214,150,44,.20), transparent 62%),
        radial-gradient(38rem 26rem at 62% 42%, rgba(255,250,232,.75), transparent 70%),
        #F2E6CB;
}}
/* the comb hangs in the top corner of the page and scrolls away with it */
[data-testid="stMain"] {{
    background:
        url("app/static/bee-top.png") no-repeat right min(250px, 21vw) top min(150px, 13vw) / min(92px, 9vw) local,
        url("app/static/comb.png") no-repeat right -10px top -14px / min(440px, 38vw) local;
}}
@media (max-width: 760px) {{
    [data-testid="stMain"] {{ background: url("app/static/comb.png") no-repeat right -10px top -14px / 38vw local; }}
}}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 3.2rem; max-width: 1240px; }}

/* ---------- masthead ---------- */
.masthead {{ display: flex; align-items: center; gap: 1.2rem; margin-bottom: .6rem; }}
.masthead img {{ width: clamp(92px, 12vw, 158px); flex: none; animation: hover-bee 5s ease-in-out infinite; }}
.masthead .title {{
    font-family: 'IM Fell English', Georgia, serif; font-size: clamp(2.6rem, 5.6vw, 4.6rem);
    line-height: .95; letter-spacing: -.015em; color: {INK};
}}
.masthead .title em {{ display: block; font-size: .5em; color: {AMBER}; margin-top: .25em; }}
@keyframes hover-bee {{ 50% {{ transform: translateY(-7px) rotate(-2.5deg); }} }}
@media (prefers-reduced-motion: reduce) {{ .masthead img {{ animation: none; }} }}

/* ---------- type ---------- */
.heading {{ font-family: 'IM Fell English', serif; font-size: 1.6rem; line-height: 1.2; color: {INK}; }}
.note {{ color: {INK_SOFT}; font-size: .98rem; line-height: 1.45; }}
.note b {{ color: {INK}; }}
.rule {{ border-bottom: 1px solid {EDGE}; margin: .7rem 0; }}

/* ---------- progress ---------- */
.rankline {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; }}
.rank {{ font-family: 'IM Fell English', serif; font-size: 2.3rem; line-height: 1.1; color: {INK}; }}
.track {{
    position: relative; height: 16px; margin: 1.35rem 14px .75rem 0; border-radius: 9px;
    background: {PAPER_LIGHT}; border: 1.5px solid {WAX};
}}
.track .honey {{
    height: 100%; border-radius: 7px;
    background: linear-gradient(#F8CC62, {HONEY} 45%, #C87F18);
}}
.track .tick {{ position: absolute; top: 3px; bottom: 3px; width: 1.5px; background: {WAX}; opacity: .45; }}
.track img {{ position: absolute; top: 50%; width: 46px; transform: translate(-50%, -54%) rotate(90deg); }}

.hive {{ max-width: 350px; margin: 0 auto; }}
.hive svg {{ display: block; width: 100%; }}

/* ---------- tallies ---------- */
.tallies {{ display: flex; gap: 1.4rem; flex-wrap: wrap; margin: .3rem 0; }}
.tallies div {{ color: {INK_SOFT}; font-size: .95rem; line-height: 1.2; }}
.tallies b {{ display: block; font-weight: 600; font-size: 1.6rem; color: {INK}; }}

.verdict {{ font-family: 'IM Fell English', serif; font-size: 1.3rem; line-height: 1.3; }}

/* ---------- the "only rare words left" slip ---------- */
.slip {{
    display: flex; align-items: center; gap: .9rem; padding: .7rem 1.1rem .7rem .8rem;
    background: {PAPER_LIGHT}; border: 1px solid {EDGE}; border-radius: 3px;
    box-shadow: 0 2px 5px rgba(74,48,16,.16); transform: rotate(-.7deg);
}}
.slip img {{ width: 58px; flex: none; }}
.slip .hand {{ font-family: 'La Belle Aurore', cursive; font-size: 1.65rem; line-height: 1.15; color: {WAX}; }}

/* ---------- found words and their definitions ---------- */
.words {{ display: flex; flex-wrap: wrap; gap: 6px; position: relative; }}
.word {{ position: static; }}
.word > a {{
    display: inline-block; padding: 1px 11px 2px; border-radius: 14px; text-decoration: none !important;
    background: {PAPER_LIGHT}; border: 1px solid {EDGE}; color: {INK} !important; cursor: help;
}}
.word > a:hover, .word > a:focus-visible {{ border-color: {AMBER}; background: #FFF9E9; }}
.word.pangram > a {{ background: {HONEY}; border-color: {AMBER}; font-weight: 600; }}
.word.bonus > a {{ border-style: dashed; font-style: italic; }}
/* as wide as the whole list so it never runs off the screen, but just under its own word */
.word .meaning {{
    display: block; position: absolute; left: 0; right: 0; margin-top: 6px; z-index: 50;
    padding: .65rem .95rem .75rem; border-radius: 6px; pointer-events: none;
    background: {INK}; color: #F9EBC8; line-height: 1.4; font-size: 1rem;
    box-shadow: 0 5px 16px rgba(42,33,24,.35); visibility: hidden; opacity: 0; transition: opacity .12s;
}}
.word .meaning b {{ display: block; font-family: 'IM Fell English', serif; font-weight: 400; font-size: 1.25rem; color: #F6C65A; }}
.word > a:hover + .meaning, .word > a:focus-visible + .meaning {{ visibility: visible; opacity: 1; }}
[data-testid="stMarkdownContainer"]:has(.words), .stMarkdown:has(.words) {{ overflow: visible; }}
[data-testid="stElementContainer"]:has(.word > a:hover), [data-testid="stElementContainer"]:has(.word > a:focus-visible) {{ position: relative; z-index: 60; }}
.dead {{ color: {INK_SOFT}; text-decoration: line-through; margin-right: .8rem; }}

/* ---------- award seals ---------- */
.seals {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem .6rem; margin-top: .4rem; }}
.seal {{ text-align: center; line-height: 1.2; }}
.seal svg {{ width: 74px; height: 74px; display: block; margin: 0 auto .3rem; }}
.seal .name {{ font-family: 'IM Fell English', serif; font-size: 1.12rem; color: {INK}; }}
.seal .how {{ font-size: .86rem; color: {INK_SOFT}; }}
.seal.waiting .name {{ color: {INK_SOFT}; }}
.seal.absent {{ opacity: .72; }}
@media (max-width: 640px) {{ .seals {{ grid-template-columns: repeat(2, 1fr); }} }}

/* ---------- hints ---------- */
.legend {{ color: {INK_SOFT}; font-size: .95rem; }}
.dot {{ display: inline-block; width: .68em; height: .68em; border-radius: 50%; margin-right: .35em; }}
.legend .dot:not(:first-child) {{ margin-left: 1.1em; }}
.blanks {{ font-size: 1.15rem; letter-spacing: .05em; color: {INK}; padding-top: .3rem; white-space: nowrap; }}
.hintmsg {{ color: {INK_SOFT}; padding-top: .42rem; line-height: 1.3; }}

/* ---------- notices: paper and honey instead of Streamlit's blue, yellow and red ---------- */
[data-testid="stAlertContainer"] {{
    background: #F9E3AE !important; border: 1px solid {EDGE}; color: {INK} !important;
}}
[data-testid="stAlertContainer"] * {{ color: {INK} !important; }}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {{
    background: #F3D5C0 !important; border-color: {CLAY};
}}
.stApp code {{ background: #F3E3BC; color: {WAX}; }}

/* ---------- screenshot drop area ---------- */
[data-testid="stFileUploaderDropzone"] {{
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: .5rem;
    min-height: 9.5rem; height: auto; padding: 1.2rem 1rem; text-align: center;
    background: {PAPER_LIGHT}; border: 2.5px dashed {AMBER}; border-radius: 12px;
}}
[data-testid="stFileUploaderDropzone"]:hover {{ background: #FCE9B8; }}
[data-testid="stFileUploaderDropzone"]::before {{
    content: "Drop your screenshot here"; font-family: 'IM Fell English', serif; font-size: 1.4rem;
    line-height: 1.2; color: {INK};
}}
/* once a picture is in, the box shrinks back to show it */
[data-testid="stFileUploaderDropzone"]:has([data-testid="stFileChips"]) {{ min-height: 0; }}
[data-testid="stFileUploaderDropzone"]:has([data-testid="stFileChips"])::before {{ content: "Screenshot added"; }}
[data-testid="stFileUploaderDropzone"] button {{ background: {HONEY}; border-color: {AMBER}; color: {INK}; }}

/* notices on paper instead of Streamlit's blue, yellow and red */
[data-testid="stAlertContainer"] {{
    background: {PAPER_LIGHT} !important; color: {INK} !important;
    border: 1px solid {EDGE}; border-left: 5px solid {HONEY};
}}
[data-testid="stAlertContainer"] * {{ color: {INK} !important; }}
[data-testid="stExpander"] a {{ color: {AMBER} !important; }}
[data-testid="stExpander"] code {{ background: #F6E3B4; color: {INK}; }}

/* ---------- controls ---------- */
.stButton button, .stFormSubmitButton button, [data-testid="stPopover"] button {{
    background: {PAPER_LIGHT}; border: 1px solid {EDGE}; color: {INK};
}}
.stButton button:hover, .stFormSubmitButton button:hover, [data-testid="stPopover"] button:hover {{
    background: #F8DC97; border-color: {AMBER}; color: {INK};
}}
.stFormSubmitButton button, .st-key-read_shot button,
.st-key-style_two_active button, .st-key-style_len_active button, .st-key-bucket_active button {{
    background: {HONEY}; border-color: {AMBER}; color: {INK};
}}
[data-testid="InputInstructions"] {{ display: none; }}  /* it sat on top of the typed word */
[data-testid="stForm"] {{ border: none; padding: 0; }}
[data-testid="stForm"] input {{ text-align: center; font-size: 1.3rem; }}
.st-key-hint_card {{
    background: rgba(251,244,226,.93); border: 1px solid {EDGE}; border-radius: 12px;
    padding: 1.2rem 1.35rem 1.4rem; box-shadow: 0 2px 9px rgba(74,48,16,.12);
}}
.st-key-hint_card .stButton button {{ background: #FFFBF0; }}
.st-key-hint_card .stButton button:hover {{ background: #F8DC97; }}
.st-key-hint_card [class*="_active"] button {{ background: {HONEY} !important; }}
</style>
"""


def _hexPoints(x, y, r):
    return " ".join(
        f"{x + r * math.cos(math.radians(60 * k)):.1f},{y + r * math.sin(math.radians(60 * k)):.1f}"
        for k in range(6)
    )


def hiveSVG(letters, center):
    """Seven comb cells: dark honey in the middle, pale wax around it."""
    R = 46
    d = math.sqrt(3) * R + 3
    cx, cy = 140, 134
    spots = [
        (cx + d * math.cos(math.radians(30 + 60 * i)), cy + d * math.sin(math.radians(30 + 60 * i)), l)
        for i, l in enumerate(sorted(l for l in letters if l != center))
    ]
    cells = []
    for x, y, letter in spots + [(cx, cy, center)]:
        middle = letter == center
        cells.append(
            f'<polygon points="{_hexPoints(x, y, R)}" fill="{"#F3C04B" if middle else "#F7E0A6"}" '
            f'stroke="{WAX}" stroke-width="1.6" stroke-linejoin="round"/>'
            f'<polygon points="{_hexPoints(x, y, R - 6)}" fill="url(#{"honeyCell" if middle else "waxCell"})" '
            f'stroke="#B9802F" stroke-width="1"/>'
            f'<path d="M{x - 31:.1f} {y - 7:.1f}L{x - 18:.1f} {y - 29:.1f}H{x - 5:.1f}" fill="none" '
            f'stroke="#FFF8E2" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>'
            f'<text x="{x:.1f}" y="{y + 12:.1f}" text-anchor="middle" '
            f"font-family=\"'IM Fell English', Georgia, serif\" font-size=\"37\" fill=\"{INK}\">{letter.upper()}</text>"
        )
    label = f"Centre letter {center.upper()}, outer letters " + ", ".join(s[2].upper() for s in spots)
    return (
        f'<div class="hive"><svg viewBox="0 0 280 268" role="img" aria-label="{label}"><defs>'
        '<radialGradient id="honeyCell" cx=".4" cy=".3" r=".85"><stop offset="0" stop-color="#F9CB5C"/>'
        '<stop offset="1" stop-color="#D58D1D"/></radialGradient>'
        '<radialGradient id="waxCell" cx=".4" cy=".3" r=".9"><stop offset="0" stop-color="#FFF9E8"/>'
        '<stop offset="1" stop-color="#F6DFA9"/></radialGradient></defs>'
        f'{"".join(cells)}</svg></div>'
    )


def progressHTML(game):
    """The rank, and a bee walking a honey-filled track towards the next one."""
    score, best = game.totalScore(), game.maxPossScore()
    rank = game.ranking()
    ahead = [(name, share) for name, share in RANKS if game.pointsFor(share) > score]
    if rank == "Queen Bee" or not ahead:
        nextUp = "Every word found"
    else:
        name, share = ahead[0]
        gap = game.pointsFor(share) - score
        nextUp = f"{gap} point{'' if gap == 1 else 's'} to {name}"
    percent = min(game.percent(), 100)
    ticks = "".join(f'<span class="tick" style="left:{share * 100:.0f}%"></span>' for _, share in RANKS[1:-1])
    return (
        f'<div class="rankline"><span class="rank">{rank}</span><span class="note">{nextUp}</span></div>'
        f'<div class="track"><div class="honey" style="width:{percent:.1f}%"></div>{ticks}'
        f'<img src="{BEE_TOP}" alt="" style="left:{percent:.1f}%"></div>'
        f'<div class="note"><b>{score}</b> of {best} points &nbsp;·&nbsp; '
        f"<b>{len(game.wordsFound)}</b> of {len(game.solutions)} words</div>"
    )


def wordChips(words, bonus, definitions):
    """Found words. Hover, or tab to one, for its definition; click for the full entry."""
    chips = []
    for word in sorted(words) + sorted(bonus):
        kind = "bonus" if word in bonus else ("pangram" if len(set(word)) == 7 else "")
        chips.append(
            f'<span class="word {kind}"><a href="{lookupURL(word)}" target="_blank" rel="noopener">{word}</a>'
            f'<span class="meaning" role="tooltip"><b>{word}</b>{escape(define(definitions, word))}</span></span>'
        )
    return f'<div class="words">{"".join(chips)}</div>'


def _crown(c):
    return f'<path d="M32 60L29 38L41 48L50 33L59 48L71 38L68 60Z" fill="{c}"/><path d="M33 66H67" stroke="{c}" stroke-width="4"/>'


def _glyph(key, c):
    """The picture pressed into each seal."""
    if key == "pangram":
        return f'<polygon points="{_hexPoints(50, 50, 21)}" fill="none" stroke="{c}" stroke-width="5"/>'
    if key == "perfect":
        return (
            f'<polygon points="{_hexPoints(50, 50, 22)}" fill="none" stroke="{c}" stroke-width="4"/>'
            f'<polygon points="{_hexPoints(50, 50, 11)}" fill="{c}"/>'
        )
    if key == "bingo":
        ring = [(50 + 17 * math.cos(math.radians(30 + 60 * k)), 50 + 17 * math.sin(math.radians(30 + 60 * k))) for k in range(6)]
        return "".join(f'<polygon points="{_hexPoints(x, y, 8)}" fill="{c}"/>' for x, y in ring + [(50, 50)])
    if key == "genius":  # a mortarboard
        return (
            f'<path d="M50 34L76 46L50 58L24 46Z" fill="{c}"/><path d="M36 55V64C44 70 56 70 64 64V55L50 62Z" fill="{c}"/>'
            f'<path d="M72 48V63" stroke="{c}" stroke-width="3" stroke-linecap="round"/>'
        )
    if key == "longWords":
        return f"<text x=\"50\" y=\"62\" text-anchor=\"middle\" font-family=\"'IM Fell English', serif\" font-size=\"36\" fill=\"{c}\">5+</text>"
    if key == "noHints":  # a bulb, struck out
        return (
            f'<path d="M50 29a14 14 0 0 0-8 25.500V60h16v-5.500a14 14 0 0 0-8-25.500Z" fill="{c}"/>'
            f'<path d="M44 66H56" stroke="{c}" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M29 70L71 30" stroke="{c}" stroke-width="4.500" stroke-linecap="round"/>'
        )
    if key == "queen":
        return _crown(c)
    return f'<g transform="translate(0 -5)">{_crown(c)}</g>' + "".join(
        f'<circle cx="{x}" cy="71" r="3.200" fill="{c}"/>' for x in (38, 50, 62)
    )


def _blob():
    """An uneven circle, the way wax spreads under a stamp."""
    points = []
    for k in range(48):
        a = 2 * math.pi * k / 48
        r = 44 + 2.2 * math.sin(3 * a + 1) + 1.5 * math.sin(5 * a) + 0.8 * math.sin(9 * a + 2)
        points.append(f"{50 + r * math.cos(a):.1f} {50 + r * math.sin(a):.1f}")
    return "M" + "L".join(points) + "Z"


def sealsHTML(awards):
    out = []
    for award in awards:
        if award["earned"]:
            state = "earned"
            art = (
                f'<path d="{_blob()}" fill="url(#wax)" stroke="#6B3510" stroke-width="1.200" stroke-linejoin="round"/>'
                '<circle cx="50" cy="50" r="33" fill="#A65F22" stroke="#7A3F14" stroke-width="2"/>'
                '<path d="M22 37A33 33 0 0 1 50 18" fill="none" stroke="#F0BE7C" stroke-width="2.200" stroke-linecap="round" opacity=".8"/>'
                f'<g transform="translate(0 1.500)">{_glyph(award["key"], "#6B3510")}</g>{_glyph(award["key"], "#F5CD8B")}'
            )
        else:
            state = "waiting" if award["possible"] else "absent"
            art = (
                f'<circle cx="50" cy="50" r="42" fill="none" stroke="#A98C5B" stroke-width="1.500" stroke-dasharray="4 4"/>'
                f'{_glyph(award["key"], "#CDB98E")}'
            )
        how = award["how"] if award["possible"] else "Not possible in this hive"
        out.append(
            f'<div class="seal {state}"><svg viewBox="0 0 100 100" aria-hidden="true"><defs>'
            '<radialGradient id="wax" cx=".35" cy=".3" r=".85"><stop offset="0" stop-color="#C98039"/>'
            f'<stop offset="1" stop-color="#84451A"/></radialGradient></defs>{art}</svg>'
            f'<div class="name">{award["name"]}</div><div class="how">{"Earned" if award["earned"] else how}</div></div>'
        )
    return f'<div class="seals">{"".join(out)}</div>'


def rareSlip(count):
    words = "1 word" if count == 1 else f"{count} words"
    return (
        f'<div class="slip"><img src="{BEE_SIDE}" alt=""><div><div class="hand">Only rare words left</div>'
        f'<div class="note">{words} to go, none of them everyday. No shame in a hint.</div></div></div>'
    )
