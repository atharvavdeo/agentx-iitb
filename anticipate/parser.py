"""Incremental slot parser.

Re-reads the whole prefix on every word (requests are short, so this is cheap and keeps
corrections trivial: the last mention of a slot wins). Returns slot values, the word index
where each slot was last set, open correction cues, and whether the prefix ends in the middle
of a phrase that could still change a slot ("pending").
"""
import difflib
import re
from dataclasses import dataclass, field

from lexicon import (CATEGORY_PHRASES, COLOUR_PHRASES, LETTER_SIZE_PHRASES, UNITS, SCALES, FRACTIONS,
                     MODIFIERS, WEAK_NUMBERS, PRICE_CUES_BEFORE, PRICE_CUES_AFTER, SIZE_CUES_BEFORE,
                     SIZE_CUES_AFTER, CORRECTION_CUES, TAIL_TRIGGERS)

SLOTS = ("category", "colour", "size", "brand")
NEGATORS = {"not", "except", "without", "avoid", "but"}
TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "bees", "tees",
        "chalis", "pachaas"}
NUMERIC_SIZES = {"6", "7", "8", "9", "10", "11", "28", "30", "32", "34", "36"}
DIGIT_RE = re.compile(r"^(?:₹|rs\.?|inr)?(\d+(?:,\d{3})*(?:\.\d+)?)(k)?$")


_HEDGE_BASES = {"grey", "gray", "pink", "blu", "blue", "green", "red", "brown", "yellow", "black", "white",
                "beige", "maroon", "golden", "silver", "olive", "navy", "tan"}


def norm_word(w):
    """Lowercase, drop surrounding punctuation and apostrophes; keep internal hyphens."""
    w = w.lower().replace("’", "'")
    core = w.strip(" \t\"'`()[]{}!?.,;:")
    core = core.replace("'", "")
    # hedged forms: "khaki-ish", "kicks-style", "navy-coloured", "sporty-type" -> the base word
    for suf in ("-ish", "-style", "-type", "-coloured", "-colored", "-color", "-colour", "-wala", "-wali"):
        if core.endswith(suf) and len(core) > len(suf) + 2:
            return core[: -len(suf)]
    if core.endswith("ish") and core[:-3] in _HEDGE_BASES:
        return core[:-3]                       # "greyish", "pinkish", "bluish"
    return core


def trailing_punct(w):
    m = re.search(r"[.,!?;:]+$", w)
    return m.group(0) if m else ""


def _phrase_table(table):
    out = []
    for value, phrases in table.items():
        for p in phrases:
            out.append((tuple(p.split()), value))
            if " " in p:                       # "navy blue" also as "navy-blue"
                out.append(((p.replace(" ", "-"),), value))
    out.sort(key=lambda t: -len(t[0]))
    return out


class Lexicon:
    def __init__(self, brands):
        cats = {}
        for value, phrases in CATEGORY_PHRASES.items():
            forms = set(phrases)
            for p in phrases:                  # add the other number: "sneaker" <-> "sneakers"
                forms.add(p[:-1] if p.endswith("s") and not p.endswith("ss") else p + "s")
            cats[value] = sorted(forms)
        self.cat = _phrase_table(cats)
        self.col = _phrase_table(COLOUR_PHRASES)
        self.size = _phrase_table({v: [k for k, vv in LETTER_SIZE_PHRASES.items() if vv == v]
                                   for v in set(LETTER_SIZE_PHRASES.values()) if v})
        self.brand = sorted(((tuple(b.lower().split()), b) for b in brands), key=lambda t: -len(t[0]))
        self.tables = [("brand", self.brand), ("category", self.cat), ("colour", self.col), ("size", self.size)]
        self.tails = TAIL_TRIGGERS
        self.known_words = {w for _, table in self.tables for phrase, _ in table for w in phrase}
        self.known_words |= set(UNITS) | set(SCALES) | {"please", "thanks", "looking", "chahiye", "wedding",
                                                       "office", "brother", "sister", "flashy", "rupees"}
        self._fuzzy_cache = {}
        self.cues = CORRECTION_CUES
        # every proper prefix of a multi-word phrase -> slot
        self.prefixes = {}
        for slot, table in self.tables:
            for phrase, _ in table:
                for i in range(1, len(phrase)):
                    self.prefixes.setdefault(phrase[:i], set()).add(slot)


    def fuzzy_brand(self, word):
        if word not in self._fuzzy_cache:
            names = {p[0]: v for p, v in self.brand if len(p[0]) >= 5}
            hit = difflib.get_close_matches(word, list(names), n=1, cutoff=0.8)
            self._fuzzy_cache[word] = names[hit[0]] if hit else None
        return self._fuzzy_cache[word]


@dataclass
class Parse:
    slots: dict = field(default_factory=lambda: {s: None for s in SLOTS})
    set_at: dict = field(default_factory=dict)          # slot -> word index (1-based) of last set
    max_price: int = None
    price_at: int = None
    cues: list = field(default_factory=list)            # word indices (1-based) where a correction cue ends
    connectors: list = field(default_factory=list)      # "and", "also", "aur", "oh"
    pending: set = field(default_factory=set)           # slots that the last word(s) may still change
    tail_at: int = None                                 # word index where a closing phrase started
    last_content: int = 0                               # last word that set a slot/price/cue
    periods: list = field(default_factory=list)         # word indices ending with "."
    n: int = 0


def _match_at(toks, i, table):
    for phrase, value in table:
        L = len(phrase)
        if tuple(toks[i:i + L]) == phrase:
            return L, value
    return 0, None


def _number_token(t):
    """Value of a single token if it is numeric-ish: digits, '1.1k', '2k'."""
    m = DIGIT_RE.match(t)
    if m:
        v = float(m.group(1).replace(",", ""))
        if m.group(2):
            v *= 1000
        return v
    return None


def _read_number(toks, i, puncts=None):
    """Read a number span starting at i. Returns (length, value) or (0, None)."""
    j, total, cur, frac_mod, seen = i, 0.0, 0.0, 0.0, False
    has_scale = False
    digit_seen = False
    while j < len(toks):
        if j > i and puncts and puncts[j - 1]:
            break                      # "4000, das number": a comma ends the number
        t = toks[j]
        if digit_seen and t not in SCALES and t != "k":
            break                      # "4000 das": digits then a word-number are two numbers
        dv = _number_token(t)
        if dv is not None:
            if seen and cur and dv >= 1000:   # "two 2000"? treat as new number
                break
            cur += dv
            seen = digit_seen = True
            j += 1
            continue
        if t == "k" and seen:
            cur = (cur or 1) * 1000
            total += cur
            cur = 0
            has_scale = True
            j += 1
            continue
        if t in MODIFIERS:
            frac_mod += MODIFIERS[t]
            j += 1
            continue
        if t in FRACTIONS:
            cur += FRACTIONS[t]
            seen = True
            j += 1
            continue
        if t in UNITS:
            if t in WEAK_NUMBERS and not (j + 1 < len(toks) and toks[j + 1] in SCALES) and not seen:
                break
            cur += UNITS[t] + frac_mod
            frac_mod = 0
            seen = True
            j += 1
            continue
        if t in SCALES and (seen or frac_mod):
            s = SCALES[t]
            cur = (cur or 1) * s if s == 100 else cur
            if s >= 1000:
                total += (cur or 1) * s
                cur = 0
            has_scale = True
            j += 1
            continue
        if t == "and" and seen and j + 2 < len(toks) and toks[j + 1] == "a" and toks[j + 2] in ("half", "quarter"):
            cur += 0.5 if toks[j + 2] == "half" else 0.25
            j += 3
            continue
        if t == "and" and seen and has_scale and j + 1 < len(toks) and (toks[j + 1] in UNITS or toks[j + 1] in MODIFIERS):
            j += 1
            continue
        break
    if not seen:
        return 0, None
    # strip a dangling "and"
    while j > i and toks[j - 1] == "and":
        j -= 1
    return j - i, total + cur


def parse(words, lex, size_values_for=None):
    """Parse a prefix (list of raw words)."""
    toks = [norm_word(w) for w in words]
    puncts = [trailing_punct(w) for w in words]
    n = len(toks)
    P = Parse(n=n)
    P.periods = [k + 1 for k, p in enumerate(puncts) if "." in p and k + 1 < n + 1]
    i = 0
    last_number_end = None
    while i < n:
        t = toks[i]
        if not t:
            i += 1
            continue
        # correction cues
        for cue in lex.cues:
            if tuple(toks[i:i + len(cue)]) == cue:
                if cue == ("not",) and i + 1 < n and toks[i + 1] in ("more", "above", "over", "exceeding"):
                    break
                if cue == ("no",) and i + 1 < n and toks[i + 1] in ("more",):
                    break
                P.cues.append(i + len(cue))
                P.last_content = max(P.last_content, i + len(cue))
                break
        if t in ("and", "also", "aur", "plus", "additionally", "btw") or (t == "oh" and i + 1 < n and toks[i + 1] == "and") \
                or (t == "by" and i + 2 < n and toks[i + 1] == "the" and toks[i + 2] == "way"):
            P.connectors.append(i + 1)
        if P.cues and P.cues[-1] > i:
            P.tail_at = None
        # closing phrases (only once something has been asked for); tail_at = word that confirms it
        if P.tail_at is None and P.set_at:
            for tail in lex.tails:
                if tuple(toks[i:i + len(tail)]) == tail:
                    P.tail_at = i + len(tail)
                    break
        # slot phrases
        matched = False
        for slot, table in lex.tables:
            L, value = _match_at(toks, i, table)
            if not L:
                continue
            if slot == "category" and toks[i] in ("lower", "lowers") and i + 1 < n and toks[i + 1] == "than":
                continue
            prev = toks[i - 1] if i > 0 else ""
            if slot == "category" and toks[i] in ("cap", "caps") and prev in ("price", "budget", "spending"):
                continue                       # "price cap 1200" is not a hat
            if prev in NEGATORS and not puncts[i - 1]:
                i += L                         # "navy cap, not red": skip the negated value
                matched = True
                break
            if slot == "size":
                # single letters only count as sizes when standing alone, not as words like "a"
                pass
            cur = P.slots[slot]
            if isinstance(value, tuple) and cur is not None and not isinstance(cur, tuple) and cur in value:
                value = cur                    # "kicks-style shoes": a vague word keeps the specific one
            P.slots[slot] = value
            P.set_at[slot] = i + L
            P.last_content = max(P.last_content, i + L)
            P.tail_at = None            # anything asked for after a 'tail' means it was not one
            i += L
            matched = True
            break
        if matched:
            continue
        # brand typos ("Pacivo", "Zentrial"): close match on longer unknown words
        if len(t) >= 5 and t.isalpha() and t not in lex.known_words:
            b = lex.fuzzy_brand(t)
            if b:
                P.slots["brand"] = b
                P.set_at["brand"] = i + 1
                P.last_content = max(P.last_content, i + 1)
                P.tail_at = None
                i += 1
                continue
        # numbers
        L, val = _read_number(toks, i, puncts)
        if L:
            before = toks[i - 1] if i > 0 else ""
            before2 = toks[i - 2] if i > 1 else ""
            after = toks[i + L] if i + L < n else ""
            raw = " ".join(toks[i:i + L])
            is_digit_k = bool(re.search(r"\dk$", raw)) or any(c in words[i] for c in "₹") or before in ("rs", "inr")
            ival = int(round(val))
            size_str = str(ival) if float(ival) == val else None
            size_cued = before in SIZE_CUES_BEFORE or after in SIZE_CUES_AFTER or before2 == "size"
            price_cued = before in PRICE_CUES_BEFORE or after in PRICE_CUES_AFTER or is_digit_k
            if size_str in NUMERIC_SIZES and (size_cued or (not price_cued and val < 100)):
                P.slots["size"] = size_str
                P.set_at["size"] = i + L
            elif val >= 100 or price_cued:
                P.max_price = ival
                P.price_at = i + L
            P.last_content = max(P.last_content, i + L)
            last_number_end = i + L
            P.tail_at = None
            i += L
            continue
        i += 1

    # pending: does the end of the prefix leave a slot open?
    if n:
        last = toks[-1]
        for k in (2, 1):
            if n >= k and tuple(toks[n - k:]) in lex.prefixes:
                P.pending |= lex.prefixes[tuple(toks[n - k:])]
                break
        if last in SIZE_CUES_BEFORE:
            P.pending.add("size")
        if last_number_end == n:
            # a number at the end may still grow ("eight" -> "eight hundred") or be relabelled
            # ("28" -> "28 waist"); only an explicit size cue right before it settles it
            before = toks[n - 2] if n >= 2 else ""
            if before not in SIZE_CUES_BEFORE or last in TENS:
                P.pending.add("size")          # "waist thirty" may become "waist thirty six"
        if last in ("extra", "double", "xx", "x"):
            P.pending.add("size")
        last_set = max(P.set_at.values()) if P.set_at else 0
        if P.cues and P.cues[-1] > last_set:
            P.pending |= set(SLOTS)        # "no wait ..." opened and nothing has replaced it yet
    return P


def tail_started(P):
    return P.tail_at is not None
