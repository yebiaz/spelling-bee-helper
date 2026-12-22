"""The game state: guessing, hints, NYT reconciliation, scoring.

Ported from the notebook with one behaviour fix, marked FIX below: the old
hint tracker used a single "positions" list for two different jobs, so an
easy-mode "Random Letter: e" hint (which never tells you *where* the letter
goes) still filled in a blank in the revealed pattern. The tracker now keeps
"positions" (letters already spent, so hints don't repeat themselves) separate
from "shown" (positions the player actually knows), and revealedSoFar reads
only from "shown".
"""

import random

from difficulty import wordFreq

# NYT's own ladder: the share of the puzzle's points each rank needs
RANKS = [
    ("Beginner", 0),
    ("Good Start", 0.02),
    ("Moving Up", 0.05),
    ("Good", 0.08),
    ("Solid", 0.15),
    ("Nice", 0.25),
    ("Great", 0.40),
    ("Amazing", 0.50),
    ("Genius", 0.70),
    ("Queen Bee", 1.0),
]

# finding this many words in a row without a hint earns this many honey drops
STREAK_LENGTH = 5
STREAK_BONUS = 5


class GameSaving:  # all one class since all use solutions or letters, dont have to keep reusing

    def __init__(self, solutions, letters, center, difficulty, tooRare=()):
        self.solutions = set(solutions)
        self.letters = set(letters)
        self.center = center
        self.wordsFound = set()
        self.alreadyHints = {}
        self.difficulty = difficulty
        self.filteredOut = []  # set aside during reconciliation, most likely first
        self.notCounted = set()  # words the player reported NYT does not count
        self.confirmed = set()  # words the player reported NYT does count
        self.swaps = {}  # rejected word -> the word promoted in its place (or None)

        # hint bookkeeping. Honey drops are a bonus kept apart from the score, so the
        # score and rank still line up with what NYT would show.
        self.hintsUsed = 0
        self.streak = 0  # words found since the last hint
        self.bestStreak = 0
        self.honeyDrops = 0
        self.tooRare = set(tooRare)  # real words this level chose not to ask for
        self.bonusFound = set()  # ones of those the player found anyway
        self.streakCounted = set()  # so a word cannot feed the streak twice
        self.milestones = set()  # awards that depend on how you got there, kept once earned

    # user inputting and checking
    def userGuess(self, wordInput):
        word = wordInput.strip().lower()

        error = self.isValid(word)
        if error is not None:
            return error
        if word in self.wordsFound:
            return "Already found!"
        if word in self.notCounted:
            return "You marked this one as not counted by NYT."

        found = self.puzzleSpecValid(word)
        return found

    # if input is valid
    def isValid(self, word):
        if not isinstance(word, str):
            return "Must be a string of letters"
        if not word.isalpha():
            return "Must have just letters"
        if len(word) < 4:
            return "Too short"
        if len(set(word)) > 7:
            return "Must be made up of maximum 7 unique letters"
        return None

    # if word works for puzzle
    def puzzleSpecValid(self, word):
        if self.center not in word:
            return f"Must include {self.center}"
        nonValidLetters = set(word) - self.letters
        if len(nonValidLetters) > 0:
            return f"Must use {''.join(sorted(self.letters))}"
        if word in self.solutions:
            self.wordsFound.add(word)
            self.growStreak(word)
            return "Congrats, found!"
        if word in self.bonusFound:
            return "Already found!"
        if word in self.tooRare:
            self.bonusFound.add(word)
            self.honeyDrops += 1
            return "A real word, but too rare for this hive. Have a honey drop!"
        if word in self.filteredOut:
            return "Set aside as a word NYT probably does not count"
        return "Not a valid word"

    def growStreak(self, word):
        if word in self.streakCounted:
            return
        self.streakCounted.add(word)
        self.streak += 1
        self.bestStreak = max(self.bestStreak, self.streak)
        if self.streak % STREAK_LENGTH == 0:
            self.honeyDrops += STREAK_BONUS

    def reopen(self, solutions):
        """Start reconciliation over on the same puzzle, keeping what was found."""
        self.solutions = (set(solutions) - self.notCounted) | self.wordsFound
        self.filteredOut = []
        self.swaps = {word: None for word in self.swaps}

    def acceptWord(self, word):
        """The player says NYT took a word we were not counting, so count it.

        If reconciliation had set it aside, the least likely unfound word from the
        same bucket steps out, which keeps the bucket count in step with NYT. If it
        was rejected earlier, that rejection is undone. Otherwise it is simply new.
        """
        self.confirmed.add(word)
        if word in self.filteredOut:
            rivals = [w for w in self.wordsLeft() if w[:2] == word[:2] and w not in self.confirmed]
            # prefer giving up a word of the same length, so the length grid stays right too
            rivals = [w for w in rivals if len(w) == len(word)] or rivals
            if rivals:
                out = min(rivals, key=self.likelihood)
                self.solutions.discard(out)
                self.filteredOut.append(out)
            self.filteredOut.remove(word)
        standIn = self.swaps.pop(word, None)
        if standIn in self.solutions and standIn not in self.wordsFound:
            self.solutions.discard(standIn)
            self.filteredOut.append(standIn)
        self.notCounted.discard(word)
        self.solutions.add(word)
        self.wordsFound.add(word)
        self.growStreak(word)

    def wordsLeft(self):
        return self.solutions - self.wordsFound

    def rareLeft(self):
        left = self.wordsLeft()
        if len(left) == 0:
            return False

        for word in left:
            if wordFreq(word) > 2.25:
                return False
        return True  # "Only rare words left!"

    # NYT COMPARING - nyt gives two types of hints

    # first they give prefix (first letter) & len of words and the num of them fitting these conditions
    def getPrefixLen(self, first, length, num):
        first = first.lower()
        fitLeft = []

        # every answer in the bucket, found ones too: NYT's count is for the whole puzzle
        for word in self.solutions:
            if word.startswith(first) == False or length != len(word):
                continue
            fitLeft.append(word)

        return self.nytCompare(fitLeft, num)

    # prefixTwo: the number of words that have _ _ letters
    def twoLetsGiven(self, firstTwo, num):
        fitLeft = []
        firstTwo = firstTwo.lower()

        for word in self.solutions:
            if word.startswith(firstTwo) == False:
                continue
            fitLeft.append(word)

        return self.nytCompare(fitLeft, num)

    # need to compare with NYT's hints just in case we have different answers since NYT doesn't use one singular dict
    def nytCompare(self, fitLeft, num):
        if len(fitLeft) < num:  # user error or dictionary lacking
            return {
                "status": "missing",
                "msg": f"We are {num - len(fitLeft)} short of NYT here. Recheck their count, or it is a word our "
                       "dictionary does not have.",
                "kept": fitLeft,
                "forLater": [],
            }
        elif len(fitLeft) > num:  # need to highlight most likely of our solutions
            kept, forLater = self.filterCommon(fitLeft, num)
            for word in forLater:
                self.solutions.discard(word)
                self.filteredOut.append(word)

            return {
                "status": "extra",
                "msg": f"We had {len(fitLeft)-num} more than NYT, so the least likely are set aside.",
                "kept": kept,
                "forLater": forLater,
            }
        else:
            return {
                "status": "equal",
                "msg": "Matches NYT exactly",
                "kept": fitLeft,
                "forLater": [],
            }  # same as nyt

    def likelihood(self, word):
        """How likely NYT is to have counted this word.

        Raw corpus frequency was the old answer, but it undersells regular
        forms of common words: LOONY is rare as a string and obvious as an
        answer. familiarity() folds in the stem, so use it when the difficulty
        model is available.
        """
        if word in self.confirmed:
            return 99  # the player has seen NYT take it
        if self.difficulty is not None and hasattr(self.difficulty, "familiarity"):
            return self.difficulty.familiarity(word)
        return wordFreq(word)

    # method for most common, save extra just in case it actually is that
    def filterCommon(self, fitWords, num):
        # first approach was dictionary but this was shorter as a list of tuples
        WandF = []
        for word in fitWords:
            # a word already found is staying, whatever its frequency
            WandF.append((word in self.wordsFound, self.likelihood(word), word))
        WandF.sort(reverse=True)  # easier if rev

        onlyWords = []
        for word in WandF:
            onlyWords.append(word[2])

        keep = onlyWords[0:num]
        forLater = onlyWords[num:]

        return keep, forLater

    # in case none of the ones kept worked
    def restoreFromForLater(self):
        if not self.filteredOut:
            return "No alternatives."
        word = self.filteredOut.pop(0)  # most likely one
        self.solutions.add(word)
        return f"Restored word: {word}"

    def rejectWord(self, word):
        """The player says NYT did not count this word. Swap in the next best.

        Reconciliation has to guess which of our candidates NYT kept, and it
        will sometimes guess wrong. Rather than throw the losers away, they sit
        in filteredOut in likelihood order. When a kept word turns out to be
        wrong, the best set-aside word from the same bucket takes its place, so
        the bucket count stays right and the player gets a real second guess.

        Only words from the same bucket are eligible. Promoting an unrelated
        word would put the bucket counts back out of step with NYT, which is
        the whole thing reconciliation was trying to fix.
        """
        word = word.strip().lower()
        if word not in self.solutions:
            return {"removed": None, "promoted": None, "msg": f"{word} is not in the current answer set."}

        self.solutions.discard(word)
        self.wordsFound.discard(word)
        self.confirmed.discard(word)
        self.notCounted.add(word)

        pools = [
            [w for w in self.filteredOut if w[:2] == word[:2]],
            [w for w in self.filteredOut if w[0] == word[0] and len(w) == len(word)],
        ]
        for pool in pools:
            candidates = [w for w in pool if w not in self.notCounted]
            if not candidates:
                continue
            replacement = max(candidates, key=self.likelihood)
            self.filteredOut.remove(replacement)
            self.solutions.add(replacement)
            self.swaps[word] = replacement
            return {
                "removed": word,
                "promoted": replacement,
                "msg": f"Dropped {word}, brought in {replacement} instead.",
            }

        self.swaps[word] = None
        return {
            "removed": word,
            "promoted": None,
            "msg": f"Dropped {word}. Nothing set aside fits that bucket, so it is one short now.",
        }

    def clearRejected(self):
        """Undo every rejection, putting stand-in words back where they came from."""
        for word, standIn in reversed(list(self.swaps.items())):
            # a stand-in the player has since found has proved itself, so it stays
            if standIn in self.solutions and standIn not in self.wordsFound:
                self.solutions.discard(standIn)
                self.filteredOut.append(standIn)
            self.solutions.add(word)
        self.swaps = {}
        self.notCounted = set()

    def clearConfirmed(self, dictionary):
        """Forget words only the player vouched for. Ones we know anyway stay."""
        self.solutions -= self.confirmed - set(dictionary)
        self.wordsFound &= self.solutions
        self.confirmed = set()

    ## LOGISTIC REGRESSION to leverage for hinting
    def initHint(self, word):
        if word not in self.alreadyHints:
            # "letters" = positions given as a loose letter, "shown" = positions the
            # player can place, "free" = positions a bucket heading gave away
            self.alreadyHints[word] = {"letters": [], "shown": [], "free": [], "scrambled": None}

    def looseLetters(self, word):
        """Positions a "random letter" hint may still use.

        Never the centre letter: every answer contains it, so being told it is
        there is not a hint at all.
        """
        tracker = self.alreadyHints[word]
        spent = set(tracker["letters"]) | set(tracker["shown"]) | set(tracker["free"])
        return [i for i in range(len(word)) if i not in spent and word[i] != self.center]

    def unplaced(self, word):
        """Positions a "letter and position" hint may still use. A letter given
        loosely still counts, because where it goes is new information."""
        tracker = self.alreadyHints[word]
        known = set(tracker["shown"]) | set(tracker["free"])
        return [i for i in range(len(word)) if i not in known]

    def whichHint(self, word, hintType="autoDiff"):  # IMPORTANT DESIGN CHOICE
        self.initHint(word)
        tracker = self.alreadyHints[word]

        auto = hintType == "autoDiff"
        if auto:
            level = self.difficulty.predictDifficulty(word)
            hintType = ["randLetter", "letterAndPos", "scrambled"][level]
            # auto steps up a size when the smaller hint has nothing left to give
            if hintType == "randLetter" and not self.looseLetters(word):
                hintType = "letterAndPos"
            elif hintType == "scrambled" and tracker["scrambled"]:
                hintType = "letterAndPos"

        if hintType == "randLetter":  # small
            options = self.looseLetters(word)
            if not options:
                return "No loose letters left. Try a bigger hint."
            pos = random.choice(options)
            tracker["letters"].append(pos)
            self.spendHint()
            return f"Random letter: {word[pos]}"

        if hintType == "letterAndPos":  # med
            options = self.unplaced(word)
            if not options:
                return "All letters have already been revealed!"
            pos = random.choice(options)
            tracker["shown"].append(pos)  # this one the player can place
            self.spendHint()
            return f"Letter {pos + 1} is: {word[pos]}"

        # big. Asking again shows the same scramble, and does not cost another hint
        if not tracker["scrambled"]:
            tracker["scrambled"] = self.scramble(word)
            self.spendHint()
        return f"Scrambled: {tracker['scrambled']}"

    def spendHint(self):
        self.hintsUsed += 1
        self.streak = 0

    def scramble(self, word):
        letters = list(word)
        while "".join(letters) == word:  # a shuffle can land back on the answer
            random.shuffle(letters)
        return "".join(letters)

    def hintSummary(self, word):
        """Everything hinted about a word so far, so a new hint never hides an old one."""
        tracker = self.alreadyHints.get(word)
        if not tracker:
            return ""
        parts = []
        loose = [word[i].upper() for i in tracker["letters"] if i not in tracker["shown"]]
        if loose:
            parts.append("has " + ", ".join(loose))
        if tracker["shown"]:
            parts.append(", ".join(f"{word[i].upper()} is letter {i + 1}" for i in sorted(tracker["shown"])))
        if tracker["scrambled"]:
            parts.append("scrambled: " + tracker["scrambled"].upper())
        return " · ".join(parts)

    # the letters a bucket gives away for free are spent, so hints never waste
    # themselves re-revealing them.
    #
    # They are deliberately NOT added to "shown". "shown" is what the player has
    # permanently earned; a bucket prefix is only true while you are looking at
    # that bucket. Marking it shown leaked across buckets: after opening AN, the
    # A-of-4-letters bucket displayed A N _ _ instead of A _ _ _. The view layer
    # adds the current bucket's prefix on top of "shown" instead.
    def applyPrefixReveal(self, word, prefix):
        self.initHint(word)

        for i in range(len(prefix)):
            if i not in self.alreadyHints[word]["free"]:
                self.alreadyHints[word]["free"].append(i)

    def bucketDisplay(self, word, prefixLen=0, showLength=True):
        """How a word looks inside a bucket.

        showLength=False hides the word's length entirely, which matters for the
        two-letter list: NYT tells you how many answers start with AN, not how
        long they are, and a row of blanks would give that away for free.
        """
        shown = set(range(prefixLen))
        if word in self.alreadyHints:
            shown |= set(self.alreadyHints[word]["shown"])

        if not showLength:
            revealed = [word[i].upper() for i in sorted(shown) if i < prefixLen]
            return " ".join(revealed) + " ..."

        return " ".join(word[i].upper() if i in shown else "_" for i in range(len(word)))

    def revealedSoFar(self, word):
        if word not in self.alreadyHints:
            return " ".join(["_"] * len(word))
        else:
            display = []
            for i in range(len(word)):
                if i in self.alreadyHints[word]["shown"]:
                    display.append(word[i].upper())
                else:
                    display.append("_")
            return " ".join(display)

    def roadmap(self):  # of all hints
        prefixLenCounting = {}
        twoLetterCounting = {}
        for word in self.wordsLeft():
            # one letter maps
            letter = (word[0], len(word))
            prefixLenCounting[letter] = prefixLenCounting.get(letter, 0) + 1

            # two letters prefixing
            letters2 = word[0:2]
            twoLetterCounting[letters2] = twoLetterCounting.get(letters2, 0) + 1

        return prefixLenCounting, twoLetterCounting

    # nyt scoring and ranks
    def scoreSpecWord(self, word):
        if len(word) == 4:
            points = 1
        else:
            points = len(word)
            if len(set(word)) == 7:
                points += 7  # extra if pangram
        return points

    def totalScore(self):
        totalScore = 0
        for word in self.wordsFound:
            totalScore += self.scoreSpecWord(word)
        return totalScore

    def maxPossScore(self):
        max = 0
        for word in self.solutions:
            max += self.scoreSpecWord(word)
        return max

    def percent(self):
        maxScore = self.maxPossScore()
        if maxScore == 0:
            return 0
        return (self.totalScore() / maxScore) * 100

    def pointsFor(self, share):
        return round(self.maxPossScore() * share)

    def ranking(self):
        if self.solutions and not self.wordsLeft():
            return "Queen Bee"
        score = self.totalScore()
        rank = "Beginner"
        for name, share in RANKS[1:-1]:  # Queen Bee is every word, handled above
            if score > 0 and score >= self.pointsFor(share):
                rank = name
        return rank

    # ------------------------------------------------------------------
    # awards
    # ------------------------------------------------------------------

    def isBingo(self):
        """A bingo puzzle has an answer starting with every one of the 7 letters."""
        return {w[0] for w in self.solutions} == self.letters

    def awards(self):
        """Every award, whether it is earned, and whether this puzzle offers it."""
        rank = self.ranking()
        queen = rank == "Queen Bee"
        genius = queen or rank == "Genius"

        # these two depend on how you reached Genius, so a hint or a short word
        # afterwards does not take them away
        if genius and not any(len(w) == 4 for w in self.wordsFound):
            self.milestones.add("longWords")
        if genius and self.hintsUsed == 0:
            self.milestones.add("noHints")
        if queen and self.hintsUsed == 0:
            self.milestones.add("wildQueen")

        pangrams = {w for w in self.solutions if len(set(w)) == 7}
        perfect = {w for w in pangrams if len(w) == 7}
        starts = {w[0] for w in self.wordsFound}

        rows = [
            ("pangram", "Pangram", "Find a word that uses all seven letters",
             bool(pangrams & self.wordsFound), bool(pangrams)),
            ("perfect", "Perfect Pangram", "Find a pangram that uses each letter exactly once",
             bool(perfect & self.wordsFound), bool(perfect)),
            ("bingo", "Bingo", "Find a word starting with each of the seven letters",
             self.isBingo() and starts == self.letters, self.isBingo()),
            ("genius", "Genius", "Reach 70% of the points", genius, True),
            ("longWords", "No Small Words", "Reach Genius without a single 4-letter word",
             "longWords" in self.milestones, True),
            ("noHints", "No Hints", "Reach Genius without using a hint",
             "noHints" in self.milestones, True),
            ("queen", "Queen Bee", "Find every word", queen, True),
            ("wildQueen", "Wild Queen", "Find every word without using a hint",
             "wildQueen" in self.milestones, True),
        ]
        return [
            {"key": k, "name": n, "how": h, "earned": e, "possible": p} for k, n, h, e, p in rows
        ]
