"""Trie + puzzle generation.

Ported straight from the notebook. The only addition is `buildTrie`, which is
just the loop that used to sit at the bottom of the cell.
"""

import random


class TrieNode:
    def __init__(self):
        self.children = {}  # concept from geeks for geeks
        self.isEndOfWord = False


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word):
        node = self.root
        for l in word:
            if l not in node.children:  # if path not alr there, then add node
                node.children[l] = TrieNode()
            node = node.children[l]  # next one is to check the next node

        node.isEndOfWord = True  # still accounts for a case where theres a word within words

    def search(self, letters, center):  # depending on len of n
        solutions = set()

        def dfs(node, wordsoFar):  # depth first search!

            # like base case, if full word
            if node.isEndOfWord:
                if center in wordsoFar:
                    solutions.add(wordsoFar)

            # only the children that have letters, also keep going incase word after full word
            for letter, child in node.children.items():  # check all children / diverging paths
                if letter in letters:  # valid next path
                    dfs(child, wordsoFar + letter)  # keep searching deeper

        dfs(self.root, "")  # start at beginning

        return solutions


def buildTrie(words):
    trie = Trie()
    for word in words:
        trie.insert(word)
    return trie


# method for making level
# make pangrams first (ones where exactly 7 and randomly choose from that, better than searching)
# NYT puzzles usually land somewhere around 20-50 answers, so that is the default
# window now. The notebook used 10-30, which was a smaller range for testing.
def level(trie, pangrams, minSolutions=20, maxSolutions=50):
    pangramList = list(pangrams)
    while True:  # keep going until find a valid one and return
        pangram = random.choice(pangramList)
        letters = set(pangram)
        possCen = list(letters)
        random.shuffle(possCen)

        for center in possCen:  # check all the centers since solutions change with them
            possSolus = trie.search(letters, center)
            # this accounts for letter combos that would have too many/little sols
            if minSolutions <= len(possSolus) <= maxSolutions:
                return letters, center, possSolus


# Picking a level to suit how hard the player wants it.
#
# enable1 is full of words nobody knows, so answer count alone never made an easy
# puzzle: 4 in 10 "easy" answers were still obscure. Each level now also sets:
#
#   floor    the least familiar word it will ask for. Rarer words are left out of the
#            answers, the way NYT's editor leaves them out. None asks for everything.
#   pangram  the range the headline pangram's familiarity has to land in
#   aim      the average familiarity to steer for, out of the attempts made
LEVELS = {
    "easy": {"count": (12, 25), "floor": 3.1, "pangram": (3.4, 9), "aim": 4.4},
    "medium": {"count": (20, 40), "floor": 2.3, "pangram": (2.7, 9), "aim": 3.4},
    "hard": {"count": (30, 55), "floor": 1.2, "pangram": (1.8, 3.6), "aim": 2.5},
    "very hard": {"count": (40, 80), "floor": None, "pangram": (-1, 2.4), "aim": 1.2},
}


def levelByDifficulty(trie, pangrams, familiarity, difficulty="medium", attempts=12):
    """Generate several candidate levels and keep the one closest to the level's aim.

    Returns (letters, center, solutions, tooRare), where tooRare holds the real words
    this level chose not to ask for, so the game can still recognise them.
    """
    rules = LEVELS[difficulty]
    minSolutions, maxSolutions = rules["count"]
    lowest, highest = rules["pangram"]
    pangramList = list(pangrams)

    best = None
    bestMiss = None
    found = 0
    while found < attempts:
        pangram = random.choice(pangramList)
        if not lowest <= familiarity(pangram) <= highest:
            continue
        # an S fills a hard puzzle with free plurals, which NYT avoids too
        if difficulty in ("hard", "very hard") and "s" in pangram:
            continue
        letters = set(pangram)
        centers = list(letters)
        random.shuffle(centers)

        for center in centers:
            everything = trie.search(letters, center)
            if len(everything) < minSolutions:
                continue
            scores = {word: familiarity(word) for word in everything}
            floor = rules["floor"]
            solutions = {w for w in everything if floor is None or scores[w] >= floor}
            if not minSolutions <= len(solutions) <= maxSolutions:
                continue

            found += 1
            average = sum(scores[w] for w in solutions) / len(solutions)
            miss = abs(average - rules["aim"])
            if bestMiss is None or miss < bestMiss:
                best = (letters, center, solutions, everything - solutions)
                bestMiss = miss
            break  # one centre per pangram, so the attempts stay varied

    return best


# method for finding the pangrams
def pangramsLeft(solutions):
    found = []
    for word in solutions:  # i mean o n
        if len(set(word)) == 7:
            found.append(word)
    return found
