"""Short definitions for the found words.

They come from WordNet 3.1, boiled down to one line per word and stored next to
the word list, so hovering is instant and works offline. enable1 has plenty of
words WordNet never heard of; those link out to Wiktionary instead.
"""

import gzip
import json
import os

DEFINITIONS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "definitions.json.gz")


def loadDefinitions(path=DEFINITIONS_PATH):
    if not os.path.exists(path):
        return {}
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def define(definitions, word):
    entry = definitions.get(word)
    if entry is None:
        return "Not in our pocket dictionary. Click to look it up."
    if entry.startswith("~"):  # no entry of its own, but we know the root
        return f"Built from “{entry[1:]}”. Click for the full entry."
    return entry


def lookupURL(word):
    return f"https://en.wiktionary.org/wiki/{word}#English"


def isOffensive(definitions, word):
    """WordNet marks slurs in its own definitions. NYT leaves those out, so do we."""
    entry = definitions.get(word, "")
    if entry.startswith("~"):
        entry = definitions.get(entry[1:], "")
    return any(mark in entry for mark in ("slur", "offensive", "disparag", "obscene term", "derogatory"))
