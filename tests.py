"""Tests carried over from the notebook, plus a few extras.

Run with:   python tests.py
"""

import random

from dictionary import loadDictionary
from definitions import define, loadDefinitions
from difficulty import trainDifficulty
from difficulty import wordFreq as wordFreqOf
from game import GameSaving
from hintgrid import applyGrid
from trie import LEVELS, buildTrie, level, levelByDifficulty, pangramsLeft


def testTrieMini():
    trie = buildTrie(["album", "albumen", "lean", "lane", "blame"])
    results = trie.search(set("albumen"), "a")
    assert results == {"album", "albumen", "lean", "lane", "blame"}, results
    print("mini trie ok:", sorted(results))


def testTrieWhole(wholeTrie):
    results = wholeTrie.search(set("albumen"), "a")
    assert "albumen" in results and "album" in results
    assert all("a" in w for w in results)
    print("whole-dictionary trie ok:", len(results), "words from ALBUMEN")


def testLevel(wholeTrie, myPangrams):
    letters, center, solutions = level(wholeTrie, myPangrams)
    assert 20 <= len(solutions) <= 50
    assert center in letters and len(letters) == 7
    assert pangramsLeft(solutions), "a generated level should contain its pangram"
    print("level ok:", sorted(letters), "center", center, "->", len(solutions), "solutions")


def testGuessing(difficulty):
    letters = {"b", "n", "a", "l", "u", "e", "m"}
    solutions = {"album", "albumen", "lean", "lane", "blame"}
    game = GameSaving(solutions, letters, "a", difficulty)

    assert game.userGuess("abc123") == "Must have just letters"
    assert game.userGuess("abc") == "Too short"
    assert game.userGuess("lull") == "Must include a"
    assert game.userGuess("album") == "Congrats, found!"
    assert game.userGuess("album") == "Already found!"
    assert "album" not in game.wordsLeft()
    print("guess validation ok")


def testHints(difficulty):
    letters = {"b", "n", "a", "l", "u", "e", "m"}
    solutions = {"album", "albumen", "lean", "lane", "blame"}
    game = GameSaving(solutions, letters, "a", difficulty)

    assert game.revealedSoFar("albumen") == "_ _ _ _ _ _ _"
    # small hint gives a letter but not a position, so no blank should fill in
    game.whichHint("albumen", "randLetter")
    assert game.revealedSoFar("albumen") == "_ _ _ _ _ _ _"
    # medium hint does place a letter
    game.whichHint("albumen", "letterAndPos")
    assert game.revealedSoFar("albumen").count("_") == 6
    scrambled = game.whichHint("albumen", "scrambled")
    assert sorted(scrambled.split()[-1]) == sorted("albumen")
    # asking again shows the same scramble and is not charged for
    spent = game.hintsUsed
    assert game.whichHint("albumen", "scrambled") == scrambled
    assert game.hintsUsed == spent == 3
    print("hints ok:", game.revealedSoFar("albumen"))


def testRandomLetterNeverCentre(difficulty):
    for _ in range(200):
        game = GameSaving({"banana", "albumen"}, set("albumen"), "a", difficulty)
        for word in ("banana", "albumen"):
            while True:
                hint = game.whichHint(word, "randLetter")
                if not hint.startswith("Random letter"):
                    break
                assert hint[-1] != "a", hint
        assert game.hintsUsed == 3 + 6, "a hint with nothing to give should be free"
        # a loose letter can still be placed by a bigger hint
        assert game.whichHint("albumen", "letterAndPos").startswith("Letter ")
    # a scramble must never be the answer itself
    assert all(game.scramble("noon") != "noon" for _ in range(200))
    print("random letter hint never gives the centre letter")


def testStreakAndAwards(difficulty):
    def earned(game):
        return {a["key"] for a in game.awards() if a["earned"]}

    letters = set("albumen")
    words = {"album", "albumen", "blame", "lean", "lane", "unable", "enable", "label", "manual"}
    words = {w for w in words if len(w) >= 4 and set(w) <= letters and "a" in w}
    game = GameSaving(words, letters, "a", difficulty)
    assert game.ranking() == "Beginner" and not earned(game)

    order = sorted(words, key=lambda w: (len(w) == 4, w))
    for word in order[:5]:
        game.userGuess(word)
    assert game.streak == 5 and game.honeyDrops == 5
    total = sum(game.scoreSpecWord(w) for w in game.wordsFound)
    assert game.totalScore() == total, "honey drops must stay out of the score"

    game.whichHint(order[5], "letterAndPos")
    assert game.streak == 0 and game.bestStreak == 5

    clean = GameSaving(words, letters, "a", difficulty)
    for word in order:
        clean.userGuess(word)
        clean.awards()
    assert clean.ranking() == "Queen Bee"
    assert {"pangram", "perfect", "genius", "longWords", "noHints", "queen", "wildQueen"} <= earned(clean)

    # a hint used before Genius costs the no-hint awards, one used after does not
    hinted = GameSaving(words, letters, "a", difficulty)
    hinted.whichHint("album", "scrambled")
    for word in order:
        hinted.userGuess(word)
    assert not {"noHints", "wildQueen"} & earned(hinted) and "queen" in earned(hinted)

    # bingo is about first letters, not pangrams
    starts = {"album", "lean", "bean", "unable", "male", "enable", "name"}
    bingo = GameSaving(starts, letters, "a", difficulty)
    assert bingo.isBingo() and "bingo" not in earned(bingo)
    bingo.wordsFound = set(starts)
    assert "bingo" in earned(bingo)
    assert not GameSaving(starts - {"unable"}, letters, "a", difficulty).isBingo()
    print("streak, honey drops and awards ok")


def testLevelSpread(wholeTrie, myPangrams, difficulty):
    averages = []
    for name in LEVELS:
        rounds = [levelByDifficulty(wholeTrie, myPangrams, difficulty.familiarity, name) for _ in range(4)]
        for letters, center, solutions, tooRare in rounds:
            low, high = LEVELS[name]["count"]
            assert low <= len(solutions) <= high and pangramsLeft(solutions)
            assert not solutions & tooRare
            assert solutions | tooRare == wholeTrie.search(letters, center)
        averages.append(sum(sum(map(difficulty.familiarity, r[2])) / len(r[2]) for r in rounds) / 4)
    assert all(a - b > 0.4 for a, b in zip(averages, averages[1:])), averages
    print("levels get steadily harder:", [round(a, 2) for a in averages])


def testCountsIncludeFound(difficulty):
    """NYT's counts cover the whole puzzle, so finding a word must not break them."""
    game = GameSaving({"album", "albumen", "alum"}, set("albumen"), "a", difficulty)
    game.userGuess("alum")
    assert game.twoLetsGiven("al", 3)["status"] == "equal"
    assert "alum" in game.twoLetsGiven("al", 1)["kept"], "a found word is never set aside"

    game = GameSaving({"album", "albumen", "alum"}, set("albumen"), "a", difficulty)
    game.userGuess("albumen")
    report = applyGrid(game, {"al": 2})
    assert "albumen" in report["kept"] and len(game.solutions) == 2 and not report["gaps"]

    # NYT took a word we set aside: it comes in, the bucket stays the same size
    aside = game.filteredOut[0]
    assert "Set aside" in game.userGuess(aside)
    game.acceptWord(aside)
    assert aside in game.wordsFound and len(game.solutions) == 2

    # clearing the not-counted list undoes the swap
    game = GameSaving({"album", "alum", "lean"}, set("albumen"), "a", difficulty)
    game.twoLetsGiven("al", 1)
    before = set(game.solutions)
    game.rejectWord(next(w for w in before if w.startswith("al")))
    assert game.solutions != before
    game.clearRejected()
    assert game.solutions == before and not game.notCounted
    print("nyt counts include found words, and rejections can be undone")


def testCorrections(difficulty):
    import os
    import tempfile

    from corrections import loadCorrections, saveCorrections

    game = GameSaving({"album", "lean"}, set("albumen"), "a", difficulty)
    game.acceptWord("nambe")  # not on our list, NYT took it
    assert "nambe" in game.wordsFound and len(game.solutions) == 3
    report = applyGrid(game, {"na": 1, "al": 1})
    assert {"nambe", "album"} == set(report["kept"])

    game = GameSaving({"album", "lean"}, set("albumen"), "a", difficulty)
    game.rejectWord("lean")
    game.acceptWord("lean")  # changed their mind
    assert "lean" in game.wordsFound and not game.notCounted
    game.acceptWord("nambe")
    game.clearConfirmed({"album", "lean"})
    assert game.solutions == {"album", "lean"} and game.wordsFound == {"lean"}

    path = os.path.join(tempfile.mkdtemp(), "c.json")
    assert loadCorrections(path) == ([], [])
    saveCorrections(["lean"], ["nambe"], path)
    assert loadCorrections(path) == (["lean"], ["nambe"])
    with open(path, "w") as f:
        f.write("{broken")
    assert loadCorrections(path) == ([], [])
    print("corrections ok: added, removed, saved")


def testDefinitions(myDict):
    definitions = loadDefinitions()
    common = ["lean", "album", "swore", "went", "baking"]
    assert all(define(definitions, w).startswith("(") for w in common)
    assert "look it up" in define(definitions, "zzzz")
    assert set(definitions) <= myDict
    print("definitions ok:", f"{len(definitions) / len(myDict):.0%} of the word list")


def testNYTCompare(difficulty):
    letters = set("albumen")
    game = GameSaving({"album", "albumen", "lean", "lane", "blame"}, letters, "a", difficulty)

    missing = game.getPrefixLen("a", 5, 2)  # we only have one 5-letter A word
    assert missing["status"] == "missing"

    exact = game.twoLetsGiven("al", 2)
    assert exact["status"] == "equal"

    extra = GameSaving({"album", "albumen", "alum", "alumna"}, letters, "a", difficulty)
    trimmed = extra.twoLetsGiven("al", 3)
    assert trimmed["status"] == "extra"
    assert len(trimmed["kept"]) == 3
    assert len(extra.solutions) == 3
    assert extra.restoreFromForLater().startswith("Restored word:")
    assert len(extra.solutions) == 4
    print("nyt reconciliation ok:", trimmed["kept"], "set aside", trimmed["forLater"])


def testScoring(difficulty):
    letters = set("albumen")
    game = GameSaving({"album", "albumen", "lean", "lane", "blame"}, letters, "a", difficulty)
    game.wordsFound = {"album", "lean"}
    assert game.scoreSpecWord("lean") == 1  # 4 letters -> 1 point
    assert game.scoreSpecWord("albumen") == 14  # 7 letters + pangram bonus
    assert game.totalScore() == 6
    print("scoring ok:", game.totalScore(), "/", game.maxPossScore(), "->", game.ranking())


def testRare(difficulty):
    letters = set("bibelot")
    rare = GameSaving({"bibelot", "oppugn", "biennia"}, letters, "b", difficulty)
    assert rare.rareLeft() is True
    mixed = GameSaving({"album", "bibelot"}, set("albumet"), "a", difficulty)
    assert mixed.rareLeft() is False
    print("rare-words-left check ok")


def testLabels(difficulty):
    """The old rule needed 8+ letters to call anything hard, which mislabelled
    short obscure words like HALCYON. Frequency now leads."""
    assert difficulty.logLabels("halcyon") == 2, "HALCYON is a hard word"
    assert difficulty.logLabels("only") == 0
    assert difficulty.logLabels("bibelot") == 2
    assert difficulty.logLabels("llano") == 2
    assert difficulty.logLabels("loan") == 0

    # a familiar stem should lift a rare form, but only so far
    assert difficulty.stemFreq("loony") > 0, "LOONY should find LOON"
    assert difficulty.stemFreq("chancy") > 0, "CHANCY should find CHANCE"
    assert difficulty.stemFreq("tommyrot") == 0, "-ROT is not a suffix"
    assert difficulty.familiarity("loony") > wordFreqOf("loony")
    assert difficulty.logLabels("chancy") != 0, "a common stem should not make CHANCY common"
    print("difficulty labels ok: halcyon obscure, loony lifted by loon, tommyrot not by tommy")


def testRejectAndReplace(difficulty):
    letters = set("albumen")
    game = GameSaving({"album", "albumen", "alum", "alumna"}, letters, "a", difficulty)
    game.twoLetsGiven("al", 3)  # trims one into filteredOut
    assert game.filteredOut

    kept = sorted(game.solutions)
    swap = game.rejectWord(kept[0])
    assert swap["removed"] == kept[0]
    assert swap["promoted"] is not None, "should have pulled a replacement in"
    assert swap["promoted"] in game.solutions
    assert kept[0] not in game.solutions
    assert kept[0] in game.notCounted
    assert len(game.solutions) == 3, "the bucket count should stay right"

    # a rejected word never comes back
    again = game.rejectWord(kept[0])
    assert again["promoted"] is None and "not in the current answer set" in again["msg"]
    print("reject and replace ok:", swap["msg"])


def testBlacklist(difficulty):
    letters = set("albumen")
    game = GameSaving({"album", "albumen", "lean"}, letters, "a", difficulty)
    game.twoLetsGiven("al", 1)  # push one into filteredOut so there is a replacement
    kept = [w for w in game.solutions if w.startswith("al")][0]
    game.rejectWord(kept)
    assert kept in game.notCounted
    assert game.userGuess(kept) == "You marked this one as not counted by NYT."
    print("blacklist ok:", kept, "cannot be found again")


def testHintGridParse(wholeTrie, difficulty):
    """Only runs if Tesseract and a sample screenshot are available."""
    import os

    from hintgrid import OCR_AVAILABLE, applyGrid, checkParse, inferCenter, parseHintGrid

    sample = "sample_hint_grid.png"
    if not OCR_AVAILABLE or not os.path.exists(sample):
        print("hint grid OCR: skipped (no tesseract or no sample_hint_grid.png)")
        return

    parsed = parseHintGrid(sample)
    assert len(parsed["letters"]) == 7, parsed["letters"]
    assert parsed["words"], "should have read a word count"
    assert parsed["twoLetters"], "should have read a two-letter list"
    assert sum(parsed["gridCounts"].values()) == parsed["words"], "grid should add to the word count"
    assert not checkParse(parsed), checkParse(parsed)

    ranking = inferCenter(wholeTrie, parsed["letters"], parsed["twoLetters"])
    center = ranking[0][0]
    assert ranking[0][1] > ranking[1][1], "the best centre should actually win"

    game = GameSaving(wholeTrie.search(parsed["letters"], center), parsed["letters"], center, difficulty)
    before = len(game.solutions)
    report = applyGrid(game, parsed["twoLetters"], parsed["gridCounts"])
    assert len(report["kept"]) <= parsed["words"], "should never keep more than NYT counted"
    assert len(game.solutions) == len(report["kept"])
    assert game.filteredOut, "dropped words should stay recoverable"
    print(
        f"hint grid OCR ok: {sorted(parsed['letters'])} centre {center}, "
        f"{before} -> {len(report['kept'])} of {parsed['words']}"
    )


if __name__ == "__main__":
    random.seed(0)
    myDict, myPangrams = loadDictionary()
    print(f"loaded {len(myDict)} words, {len(myPangrams)} pangrams")
    assert "tommyrot" in myDict, "rare word check"

    wholeTrie = buildTrie(myDict)
    difficulty, metrics = trainDifficulty(myDict)
    print("difficulty model: mean cv %.3f, test %.3f" % (metrics["meanCrossVal"], metrics["testAccuracy"]))
    assert metrics["testAccuracy"] > 0.8

    testTrieMini()
    testTrieWhole(wholeTrie)
    testLevel(wholeTrie, myPangrams)
    testGuessing(difficulty)
    testHints(difficulty)
    testRandomLetterNeverCentre(difficulty)
    testStreakAndAwards(difficulty)
    testLevelSpread(wholeTrie, myPangrams, difficulty)
    testCountsIncludeFound(difficulty)
    testCorrections(difficulty)
    testDefinitions(myDict)
    testNYTCompare(difficulty)
    testScoring(difficulty)
    testRare(difficulty)
    testLabels(difficulty)
    testRejectAndReplace(difficulty)
    testBlacklist(difficulty)
    testHintGridParse(wholeTrie, difficulty)
    print("\nall tests passed")
