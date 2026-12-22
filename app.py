"""Spelling Bee Helper - standalone app.

Run it with:   streamlit run app.py

This file is the page itself. The rules live in game.py, puzzle making in trie.py,
and everything about how it looks in theme.py.
"""

from html import escape
from urllib.parse import urlparse

import streamlit as st

from corrections import loadCorrections, saveCorrections
from definitions import isOffensive, loadDefinitions
from dictionary import loadDictionary
from difficulty import trainDifficulty
from game import STREAK_BONUS, STREAK_LENGTH, GameSaving
from hintgrid import OCR_AVAILABLE, applyGrid, checkParse, inferCenter, parseHintGrid
from theme import (
    BEE_SIDE, CLAY, CSS, DIFF_COLOR, DIFF_NAME, MOSS, hiveSVG, progressHTML, rareSlip, sealsHTML, wordChips,
)
from trie import buildTrie, levelByDifficulty, pangramsLeft

st.set_page_config(page_title="Spelling Bee Helper", page_icon="🐝", layout="wide")


def html(markup):
    st.markdown(markup, unsafe_allow_html=True)


html(CSS)

# ----------------------------------------------------------------------
# Heavy setup - cached so it happens once, not on every click
# ----------------------------------------------------------------------


@st.cache_resource(show_spinner="Loading the dictionary...")
def getDictionary():
    return loadDictionary()


@st.cache_resource(show_spinner="Building the trie...")
def getTrie(_words, wordCount):
    return buildTrie(_words)


@st.cache_resource(show_spinner="Training the difficulty model...")
def getDifficulty(_words, wordCount):
    return trainDifficulty(_words)


@st.cache_resource(show_spinner=False)
def getDefinitions():
    return loadDefinitions()


myDict, myPangrams = getDictionary()
wholeTrie = getTrie(myDict, len(myDict))
difficulty, metrics = getDifficulty(myDict, len(myDict))
definitions = getDefinitions()


# ----------------------------------------------------------------------
# State
# ----------------------------------------------------------------------

LEVEL_NOTES = {
    "easy": "everyday words",
    "medium": "a few surprises",
    "hard": "plenty of odd ones",
    "very hard": "nothing left out",
}


def runsLocally():
    host = urlparse(st.context.url or "").hostname
    return host in ("localhost", "127.0.0.1", "::1")


def correct(word, counts):
    """Remember what the player says NYT does with a word."""
    add, remove = ("accepted", "blacklist") if counts else ("blacklist", "accepted")
    if word not in st.session_state[add]:
        st.session_state[add].append(word)
    if word in st.session_state[remove]:
        st.session_state[remove].remove(word)
    rememberCorrections()


def rememberCorrections():
    if runsLocally():
        saveCorrections(st.session_state.blacklist, st.session_state.accepted)


def startNYTGame(solutions, letters, center):
    """Build an NYT game with the player's corrections applied.

    Once you have confirmed NYT does or does not count a word, you should not have
    to say so again the next time those letters turn up.
    """
    known = {w for w in st.session_state.accepted if set(w) <= set(letters) and center in w}
    game = GameSaving(set(solutions) | known, letters, center, difficulty)
    game.confirmed = known
    for word in st.session_state.blacklist:
        if word in game.solutions:
            game.solutions.discard(word)
            game.notCounted.add(word)
            game.swaps[word] = None
    return game


def startRound(game, source):
    """source is "nyt", or the name of the level we generated."""
    st.session_state.game = game
    st.session_state.source = source
    st.session_state.verdict = ""
    st.session_state.verdictGood = False
    st.session_state.setAsideGuess = None
    st.session_state.bucket = None
    st.session_state.nyt = None
    st.session_state.gridReport = None
    st.session_state.seenAwards = set()


def forgetScreenshot():
    for key in ("parsed", "centerRanking", "center_pick"):
        st.session_state.pop(key, None)


def newRandomGame(level="medium"):
    while True:
        letters, center, solutions, tooRare = levelByDifficulty(
            wholeTrie, myPangrams, difficulty.familiarity, level
        )
        solutions = {w for w in solutions if not isOffensive(definitions, w)}
        tooRare = {w for w in tooRare if not isOffensive(definitions, w)}
        if pangramsLeft(solutions):
            break
    forgetScreenshot()
    startRound(GameSaving(solutions, letters, center, difficulty, tooRare), level)


def newNYTGame(rawLetters, rawCenter):
    typed = rawLetters.strip().lower()
    letters = set(typed)
    center = rawCenter.strip().lower()
    if not (typed.isascii() and typed.isalpha()) or len(letters) != 7 or center not in letters:
        return "Enter exactly 7 different letters, and a centre letter that is one of them."
    solutions = wholeTrie.search(letters, center)
    if not solutions:
        return "No words in the dictionary use those letters."
    forgetScreenshot()
    startRound(startNYTGame(solutions, letters, center), "nyt")
    return None


st.session_state.setdefault("bucketStyle", "two")
if "blacklist" not in st.session_state:
    st.session_state.blacklist, st.session_state.accepted = loadCorrections() if runsLocally() else ([], [])
if "game" not in st.session_state:
    newRandomGame()

game = st.session_state.game
isNYT = st.session_state.source == "nyt"


def takeGuess():
    """Runs as a callback, before the page redraws.

    That way the score above the form is already right on the first draw, and a
    fast typist's next guess cannot interrupt the redraw and lose this one.
    """
    game = st.session_state.game
    word = st.session_state.guess.strip().lower()
    if not word:
        return
    before = len(game.wordsFound)
    drops = game.honeyDrops
    verdict = game.userGuess(word)
    found = len(game.wordsFound) > before
    if found:
        verdict = f"{'Pangram' if len(set(word)) == 7 else 'Found'}: {word}"
        if game.honeyDrops > drops:
            verdict += f". {game.streak} in a row without a hint, +{STREAK_BONUS} honey drops!"
    st.session_state.verdict = verdict
    st.session_state.verdictGood = found or game.honeyDrops > drops
    # the right letters, but not on our list: NYT may still have taken it
    fits = (
        word.isascii() and word.isalpha() and len(word) >= 4
        and set(word) <= game.letters and game.center in word and word not in game.solutions
    )
    st.session_state.setAsideGuess = word if st.session_state.source == "nyt" and fits else None


def maskedWord(word, mode, prefixLen):
    """What the player is allowed to see of a word in this bucket.

    NYT's two-letter list tells you the first two letters and nothing else -
    crucially not the length - so in that mode the tail is a single ellipsis
    rather than a row of blanks you could count. The letter-and-length grid
    does tell you the length, so that mode shows real blanks.

    Length also becomes fair game once a hint has actually revealed a position
    beyond the prefix, or scrambled the whole word.
    """
    tracker = game.alreadyHints.get(word, {})
    shown = set(tracker.get("shown", []))

    revealed = set(range(prefixLen)) | shown
    lengthKnown = mode == "len" or tracker.get("scrambled") or any(p >= prefixLen for p in shown)

    if not lengthKnown:
        head = " ".join(word[i].upper() for i in range(prefixLen))
        return f"{head} \u00b7\u00b7\u00b7"

    return " ".join(word[i].upper() if i in revealed else "_" for i in range(len(word)))


def readableGaps(gaps):
    """Turn the leftover quota into lines a person can actually read.

    applyGrid has already paired the two tallies where it could, so most gaps
    arrive as a prefix and a length together. Render those as the blanks they
    describe: AN _ _ _ _ says more than "1 more starting AN".
    """
    lines = []
    for gap in gaps:
        prefix = gap["prefix"].upper()
        length = gap["length"]
        count = gap["count"]
        many = "" if count == 1 else f"{count} words: "

        if length:
            blanks = " ".join(list(prefix) + ["_"] * (length - len(prefix)))
            lines.append(f"{many}{blanks}  ({length} letters)")
        else:
            lines.append(f"{many}{' '.join(list(prefix))} \u00b7\u00b7\u00b7  (length unknown)")
    return lines


# ----------------------------------------------------------------------
# Reading an NYT hint page from a screenshot. Offered in the sidebar as a way
# to load a puzzle, and beside the hints once an NYT puzzle is open.
# ----------------------------------------------------------------------


def screenshotReader():
    if not OCR_AVAILABLE:
        html(
            '<div class="note"><b>Screenshot upload is switched off here.</b> It needs a free program called '
            "Tesseract to read the picture. Everything else works without it.</div>"
        )
        with st.expander("How to turn on screenshot upload"):
            st.markdown(
                "1. Install Tesseract.\n"
                "   - Mac: `brew install tesseract`\n"
                "   - Linux: `sudo apt install tesseract-ocr`\n"
                "   - Windows: [download the installer](https://github.com/UB-Mannheim/tesseract/wiki)\n"
                "2. Run `pip install pytesseract pillow`.\n"
                "3. Stop the app and start it again. The upload box appears here."
            )
        return

    shot = st.file_uploader("Screenshot of NYT's hint page", type=["png", "jpg", "jpeg"])
    if shot is not None and st.button("Read this screenshot", key="read_shot", use_container_width=True):
        forgetScreenshot()
        try:
            parsed = parseHintGrid(shot)
        except Exception as err:
            parsed = None
            st.error(f"Could not read that image: {err}")

        if parsed:
            if len(parsed["letters"]) != 7:
                st.error(
                    f"Read {len(parsed['letters'])} letters "
                    f"({''.join(sorted(parsed['letters'])).upper()}), expected 7. "
                    "Try a tighter crop or a larger screenshot."
                )
            elif not parsed["twoLetters"]:
                st.error("Found no two-letter list in that image.")
            else:
                st.session_state.parsed = parsed
                st.session_state.centerRanking = inferCenter(wholeTrie, parsed["letters"], parsed["twoLetters"])

    parsed = st.session_state.get("parsed")
    ranking = st.session_state.get("centerRanking")
    if not parsed or not ranking:
        return

    def seen(value):
        return "?" if value is None else value

    html(
        f'<div class="note">Read <b>{" ".join(sorted(parsed["letters"])).upper()}</b> &middot; '
        f'{seen(parsed["words"])} words &middot; {seen(parsed["points"])} points &middot; '
        f'{len(parsed["twoLetters"])} two-letter buckets &middot; {len(parsed["gridCounts"])} grid cells</div>'
    )
    warnings = checkParse(parsed)
    for warning in warnings:
        st.warning(warning)

    best, bestScore, _ = ranking[0]
    scores = {c: s for c, s, _ in ranking}
    centerPick = st.radio(
        "Centre letter",
        [c for c, _, _ in ranking],
        horizontal=True,
        format_func=lambda c: f"{c.upper()} ({scores[c]:.2f})",
        key="center_pick",
        help="OCR cannot see which letter is bold, so each one is solved and scored against "
        "NYT's two-letter counts. The best match is picked for you.",
    )
    if bestScore - ranking[1][1] <= 0.1:
        html(f'<div class="note">{best.upper()} is a close call. Check the bold letter yourself.</div>')

    useGrid = st.checkbox(
        "Also use the letter-by-length grid",
        value=not warnings,  # a misread grid would throw out good words
        help="Both tallies are held open at once, so a common word the length grid rules out will not be kept. "
        "Off by default when the grid does not add up.",
    )

    if st.button("Load this puzzle and match it", use_container_width=True):
        letters = parsed["letters"]
        solutions = wholeTrie.search(letters, centerPick)
        # matching the puzzle already open keeps the words found so far
        if isNYT and game.letters == letters and game.center == centerPick:
            fresh = game
            fresh.reopen(set(solutions) | game.confirmed)
            announced = st.session_state.seenAwards
        else:
            fresh = startNYTGame(solutions, letters, centerPick)
            announced = set()
        startRound(fresh, "nyt")
        st.session_state.seenAwards = announced
        st.session_state.gridReport = applyGrid(
            fresh, parsed["twoLetters"], parsed["gridCounts"] if useGrid else None
        )
        st.session_state.gridReport["before"] = len(solutions)
        st.rerun()


# ----------------------------------------------------------------------
# Sidebar - puzzle setup
# ----------------------------------------------------------------------

with st.sidebar:
    html('<div class="heading">A fresh hive</div><div class="note">How hard should it be?</div>')
    for level, note in LEVEL_NOTES.items():
        if st.button(f"**{level.capitalize()}** · {note}", key=f"level_{level}", use_container_width=True):
            newRandomGame(level)
            st.rerun()

    html('<div class="rule"></div><div class="heading">Today\'s NYT puzzle</div>')
    with st.form("nyt_form"):
        nytLetters = st.text_input("Seven letters", key="nyt_letters", placeholder="albumen")
        nytCenter = st.text_input("Centre letter", key="nyt_center", placeholder="a", max_chars=1)
        if st.form_submit_button("Load", use_container_width=True):
            problem = newNYTGame(nytLetters, nytCenter)
            if problem:
                st.error(problem)
            else:
                st.rerun()
    if not isNYT:
        with st.expander("Or load it from a screenshot"):
            screenshotReader()


# ----------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------

sourceName = "NYT puzzle" if isNYT else f"{st.session_state.source} hive"
html(
    f'<div class="masthead"><img src="{BEE_SIDE}" alt="A bumblebee">'
    f'<div class="title">Spelling Bee<br>Helper<em><i>{sourceName}</i></em></div></div>'
)

with st.popover("How it works"):
    st.markdown(
        f"""
**What this is.** A companion for the New York Times Spelling Bee, for people who play it
religiously. Seven letters, a centre letter every answer must use, words of four letters or more.

**Hints sized to the word.** A logistic-regression model rates every remaining answer common,
middling or obscure. Common words get a loose letter, never the centre one. Middling ones get a
letter and where it goes. Obscure ones get the whole word, scrambled.

**Honey drops.** Every {STREAK_LENGTH} words in a row without a hint earns {STREAK_BONUS} drops. On
easier levels, a real word we left out for being too rare earns 1. Drops never touch your score,
so your rank still matches NYT's.

**Matching NYT's list.** NYT does not use one fixed dictionary. Load their puzzle, give it a
screenshot of their hint page, and it works out which of our candidates they meant.
"""
    )

left, right = st.columns([1, 1.3], gap="large")

# ----------------------------------------------------------------------
# Left: progress, the hive, guessing
# ----------------------------------------------------------------------

with left:
    html(progressHTML(game))
    html(hiveSVG(game.letters, game.center))

    with st.form("guess_form", clear_on_submit=True):
        st.text_input("Your word", key="guess", placeholder="type a word", label_visibility="collapsed")
        st.form_submit_button("Enter", use_container_width=True, on_click=takeGuess)

    if st.session_state.verdict:
        color = MOSS if st.session_state.verdictGood else CLAY
        html(f'<div class="verdict" style="color:{color}">{escape(st.session_state.verdict)}</div>')
    setAside = st.session_state.setAsideGuess
    if setAside and st.button(f"NYT did take “{setAside}”", key="accept_set_aside"):
        game.acceptWord(setAside)
        correct(setAside, counts=True)
        st.session_state.verdict = f"Found: {setAside}"
        st.session_state.verdictGood = True
        st.session_state.setAsideGuess = None
        st.rerun()

    if game.rareLeft():
        html(rareSlip(len(game.wordsLeft())))

    html(
        '<div class="tallies">'
        f"<div><b>{game.hintsUsed}</b>hint{'' if game.hintsUsed == 1 else 's'} used</div>"
        f"<div><b>{game.streak}</b>in a row, no hint</div>"
        f"<div><b>{game.honeyDrops}</b>honey drop{'' if game.honeyDrops == 1 else 's'}</div>"
        "</div>"
    )

    remaining = len(pangramsLeft(game.wordsLeft()))
    if remaining:
        html(f'<div class="note">{remaining} pangram{"" if remaining == 1 else "s"} still out there.</div>')

    if game.wordsFound or game.bonusFound:
        html('<div class="heading" style="margin-top:.6rem">Found</div>')
        html(wordChips(game.wordsFound, game.bonusFound, definitions))

    # NYT's answer list is only in question when it is NYT's puzzle
    if isNYT and game.wordsFound:
        with st.expander("NYT would not take one of these?"):
            html(
                '<div class="note">Mark it, and the best set-aside word from the same bucket takes its place.</div>'
            )
            with st.container(horizontal=True):
                for word in sorted(game.wordsFound):
                    if st.button(f"✕ {word}", key=f"reject_{word}"):
                        swap = game.rejectWord(word)
                        correct(word, counts=False)
                        st.session_state.verdict = swap["msg"]
                        st.session_state.verdictGood = False
                        st.rerun()

    if isNYT and (st.session_state.blacklist or st.session_state.accepted):
        with st.expander("Your corrections"):
            kept = "They are saved on this computer." if runsLocally() else "They last until you close this page."
            html(f'<div class="note">These apply to every NYT puzzle you load. {kept}</div>')
            if st.session_state.accepted:
                html('<div class="note"><b>NYT counts:</b> ' + ", ".join(st.session_state.accepted) + "</div>")
            if st.session_state.blacklist:
                dead = "".join(f'<span class="dead">{w}</span>' for w in st.session_state.blacklist)
                html(f'<div class="note"><b>NYT does not count:</b> {dead}</div>')
            if st.button("Clear my corrections", key="clear_corrections"):
                st.session_state.blacklist = []
                st.session_state.accepted = []
                rememberCorrections()
                game.clearRejected()
                game.clearConfirmed(myDict)
                st.rerun()


# ----------------------------------------------------------------------
# Right: hints, awards, NYT reconciliation
# ----------------------------------------------------------------------


def hintPanel():
    prefixLenCounts, twoLetterCounts = game.roadmap()
    html('<div class="heading">Hints</div>')

    if not game.wordsLeft():
        html('<div class="note">Nothing left to hint at. Every word is found.</div>')
        return

    styleCols = st.columns(2)
    for col, style, label in (
        (styleCols[0], "two", "First two letters"),
        (styleCols[1], "len", "First letter + length"),
    ):
        active = "_active" if st.session_state.bucketStyle == style else ""
        if col.button(label, key=f"style_{style}{active}", use_container_width=True):
            st.session_state.bucketStyle = style
            st.session_state.bucket = None
            st.rerun()

    if st.session_state.bucketStyle == "two":
        items = [(f"{p.upper()} · {c}", ("two", p)) for p, c in sorted(twoLetterCounts.items())]
    else:
        items = [(f"{l.upper()}{n} · {c}", ("len", l, n)) for (l, n), c in sorted(prefixLenCounts.items())]

    with st.container(horizontal=True, gap="small"):
        for label, key in items:
            active = st.session_state.bucket == key
            name = "bucket_active" if active else "bucket_" + "_".join(map(str, key))
            if st.button(label, key=name):
                st.session_state.bucket = key
                st.rerun()

    hintType = st.selectbox(
        "Hint strength",
        ["autoDiff", "randLetter", "letterAndPos", "scrambled"],
        format_func=lambda h: {
            "autoDiff": "Auto (model picks by difficulty)",
            "randLetter": "Small: a letter, no position",
            "letterAndPos": "Medium: a letter and its position",
            "scrambled": "Big: the whole word, scrambled",
        }[h],
    )
    html(
        '<div class="legend">'
        + "".join(f'<span class="dot" style="background:{DIFF_COLOR[d]}"></span>{DIFF_NAME[d]}' for d in range(3))
        + "</div>"
    )

    bucket = st.session_state.bucket
    if bucket is None:
        html('<div class="note">Pick a group above to see its words.</div>')
        return

    prefix = bucket[1]
    words = sorted(
        w for w in game.wordsLeft() if w.startswith(prefix) and (bucket[0] == "two" or len(w) == bucket[2])
    )
    if not words:
        html('<div class="note">Nothing left in that group.</div>')

    for i, word in enumerate(words):
        diff = int(game.difficulty.predictDifficulty(word))
        c1, c2, c3 = st.columns([2.2, 1, 2.6])
        with c1:
            html(
                f'<div class="blanks"><span class="dot" style="background:{DIFF_COLOR[diff]}"></span>'
                f"{maskedWord(word, bucket[0], len(prefix))}</div>"
            )
        # keyed by row: a key with the word in it would put the answer in the page source
        if c2.button("Hint", key=f"hint_row_{i}", use_container_width=True):
            # the prefix is already on screen, so don't spend a hint on it
            game.applyPrefixReveal(word, prefix)
            spent = game.hintsUsed
            message = game.whichHint(word, hintType)
            if game.hintsUsed == spent:
                st.toast(message)
            else:
                st.rerun()
        with c3:
            html(f'<div class="hintmsg">{game.hintSummary(word) or DIFF_NAME[diff]}</div>')


def nytPanel():
    html(
        '<div class="heading">Match NYT\'s list</div>'
        '<div class="note">NYT does not use one fixed dictionary, so their counts and ours can disagree. '
        "Give this a screenshot of their hint page, or check a single group by hand. If they take a word we "
        "do not have, type it in anyway and you can add it.</div>"
    )
    screenshotReader()

    report = st.session_state.gridReport
    if report:
        html(
            f'<div class="verdict" style="color:{MOSS}">Trimmed {report["before"]} candidates down to '
            f'{len(report["kept"])}, against NYT\'s {report["target"]}.</div>'
        )
        if report["gaps"]:
            bullets = "".join(f"<li>{line}</li>" for line in readableGaps(report["gaps"]))
            html(f'<div class="note">Answers NYT counted that we do not have:<ul>{bullets}</ul></div>')
        else:
            html('<div class="note">Every group filled exactly.</div>')

    html('<div class="heading" style="font-size:1.25rem">Check one group by hand</div>')
    with st.form("compare_form"):
        n1, n2, n3 = st.columns(3)
        nytPrefix = n1.text_input("Starts with", key="cmp_prefix", placeholder="al", max_chars=2)
        nytLength = n2.number_input(
            "Length", min_value=4, max_value=20, step=1, key="cmp_len", help="Only used with a single letter"
        )
        nytCount = n3.number_input("NYT count", min_value=0, max_value=80, step=1, key="cmp_count")
        check = st.form_submit_button("Check", use_container_width=True)
    if check:
        p = nytPrefix.strip().lower()
        if p and set(p) <= game.letters:
            if len(p) == 1:
                st.session_state.nyt = game.getPrefixLen(p, int(nytLength), int(nytCount))
            else:
                st.session_state.nyt = game.twoLetsGiven(p, int(nytCount))
        else:
            st.session_state.nyt = {
                "status": "error",
                "msg": "Type one or two of this puzzle's letters.",
                "kept": [],
                "forLater": [],
            }
        st.rerun()

    result = st.session_state.nyt
    if result:
        html(
            f'<div class="verdict" style="color:{MOSS if result["status"] == "equal" else CLAY}">{result["msg"]}</div>'
        )
        # naming words the player has not found would give the answers away
        hidden = len([w for w in result["kept"] if w not in game.wordsFound])
        if result["status"] == "extra":
            html(f'<div class="note">{len(result["forLater"])} set aside, {hidden} still to find.</div>')


with right:
    with st.container(key="hint_card"):
        hintPanel()

    awards = game.awards()
    html('<div class="heading" style="margin-top:.8rem">Awards</div>')
    html(sealsHTML(awards))

    # announced here, on a run that finishes, so the message is not lost to a redraw
    for award in awards:
        if award["earned"] and award["key"] not in st.session_state.seenAwards:
            st.session_state.seenAwards.add(award["key"])
            st.toast(f"**{award['name']}** earned", icon="🐝")

    if isNYT:
        html('<div class="rule" style="margin-top:1.4rem"></div>')
        nytPanel()


html(
    '<div class="rule" style="margin-top:2rem"></div><div class="note"><b>Not the official game.</b> '
    "This is an independent fan project, not affiliated with or endorsed by The New York Times. Our word list "
    "comes from a public dictionary, so it will not always agree with theirs. When it does not, NYT is right: "
    "on an NYT puzzle you can add words they accept and remove words they reject.</div>"
)
