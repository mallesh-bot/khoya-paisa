"""Name matching. Pure code: no AI and no network. See PRD section 8.1."""
import re
from difflib import SequenceMatcher
from itertools import permutations

HONORIFICS = {"MR", "MRS", "MS", "MISS", "SHRI", "SRI", "SMT", "KUM", "KUMARI", "DR", "LATE", "MASTER", "PROF"}
SHORT_FORMS = {"MOHD": "MOHAMMED", "MD": "MOHAMMED", "MOHAMED": "MOHAMMED", "MOHAMMAD": "MOHAMMED", "MUHAMMAD": "MOHAMMED", "MUHAMMED": "MOHAMMED"}
SOUNDS = [("KSH", "X"), ("CHH", "C"), ("CH", "C"), ("SH", "S"), ("TH", "T"), ("DH", "D"), ("BH", "B"), ("GH", "G"),
          ("KH", "K"), ("PH", "F"), ("JH", "J"), ("CK", "K"), ("W", "V"), ("Z", "J"), ("Y", "I"), ("Q", "K"),
          ("OU", "U"), ("OO", "U"), ("EE", "I"), ("AA", "A")]


def tokens(name):
    name = re.split(r"\b(?:S/O|D/O|W/O|C/O)\b", name.upper())[0]
    words = re.sub(r"[^A-Z ]", " ", name).split()
    return [SHORT_FORMS.get(w, w) for w in words if w not in HONORIFICS]


def sound_key(word):
    for a, b in SOUNDS:
        word = word.replace(a, b)
    word = re.sub(r"(.)\1+", r"\1", word)
    word = re.sub(r"(?<=.{2})[AUEIH]+$", "", word)
    return re.sub(r"M$", "N", word)


def compare_words(a, b):
    if a == b:
        return 0, "EXACT"
    if len(a) == 1 or len(b) == 1:
        return (2, "INITIAL") if a[0] == b[0] else (9, "DIFFERENT_WORD")
    ka, kb = sound_key(a), sound_key(b)
    if ka == kb:
        return 1, "SPELLING"
    bones = [re.sub(r"[AEIOU]", "", k) for k in (ka, kb)]
    close = SequenceMatcher(None, ka, kb).ratio() >= 0.8 and min(len(a), len(b)) >= 4
    if close or (bones[0] == bones[1] and len(bones[0]) >= 3):
        return 3, "UNCLEAR"
    return 9, "DIFFERENT_WORD"


def compare_names(x, y):
    a, b = tokens(x), tokens(y)
    if not a or not b or max(len(a), len(b)) > 6:
        return "UNSURE", ["UNREADABLE"]
    if a == b:
        return "MATCH", []
    if "".join(a) == "".join(b):
        return "MINOR", ["SPACING"]
    if sorted(a) == sorted(b):
        return "MINOR", ["ORDER"]
    if len(a) != len(b) and sound_key("".join(a)) == sound_key("".join(b)):
        return "MINOR", ["SPACING", "SPELLING"]
    short, long = (a, b) if len(a) <= len(b) else (b, a)
    best = min(permutations(range(len(long)), len(short)),
               key=lambda p: (sum(compare_words(short[i], long[j])[0] for i, j in enumerate(p)), list(p) != sorted(p), p))
    kinds = [compare_words(short[i], long[j])[1] for i, j in enumerate(best)]
    reasons = sorted(set(kinds) - {"EXACT"})
    if list(best) != sorted(best):
        reasons.append("ORDER")
    full_words = sum(k in ("EXACT", "SPELLING") and len(short[i]) > 1 for i, k in enumerate(kinds))
    extra = [w for j, w in enumerate(long) if j not in best]
    if "DIFFERENT_WORD" in kinds:
        return ("MAJOR" if full_words else "DIFFERENT"), reasons
    if "UNCLEAR" in kinds:
        return "UNSURE", reasons
    if full_words == 0:
        return "UNSURE", reasons + ["ONLY_INITIALS"]
    if any(len(w) > 1 for w in extra):
        return "UNSURE", reasons + ["WORD_MISSING"]
    return "MINOR", reasons + (["INITIAL_MISSING"] if extra else [])
