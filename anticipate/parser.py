"""Incremental slot parser.

Re-reads the whole prefix on every word (requests are short, so this is cheap and keeps
corrections trivial: the last mention of a slot wins). Returns slot values, the word index
where each slot was last set, open correction cues, and whether the prefix ends in the middle
of a phrase that could still change a slot ("pending").
"""
import difflib
import json
import os
import re
from pathlib import Path
from dataclasses import dataclass, field

from lexicon import (CATEGORY_PHRASES, COLOUR_PHRASES, LETTER_SIZE_PHRASES, UNITS, SCALES, FRACTIONS,
                     MODIFIERS, WEAK_NUMBERS, PRICE_CUES_BEFORE, PRICE_CUES_AFTER, SIZE_CUES_BEFORE,
                     SIZE_CUES_AFTER, CORRECTION_CUES, TAIL_TRIGGERS,
                     LATE_CUES, NATIVE_NUMBER_WORDS, BASE_WORDS)
from translit import has_indic, romanise
from langpacks import PACKS, REGIONAL_MARKERS

SLOTS = ("category", "colour", "size", "brand")
NEGATORS = {"not", "except", "without", "avoid", "but"}
UNIT_WORDS = {"inch", "inches", "inchs", "inche", "inchh", "inc", "cms", "centimetre", "centimetres",
              "centimeter", "centimeters", "gig", "gigs", "gbs", "gigabyte", "gigabytes", "megabyte", "kgs", "kilo",
              "kilos", "kilogram", "kilograms", "gm", "gms", "ltr", "ltrs", "lts", "litr", "mah", "mha", "volt",
              "volts", "v", "w", "lumens", "dpi", "rpm", "inch.", "cm", "mm", "gb", "tb", "mb", "mah", "kg", "kgs", "grams", "gram", "litre",
              "litres", "liter", "ml", "watt", "watts", "hz", "megapixel", "mp", "pack", "pcs", "pieces", "years",
              "year", "months", "month", "days", "day", "hours", "hrs", "percent", "feet", "ft", "metre",
              "meter", "meters"}
TENS = {"twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "bees", "tees",
        "chalis", "pachaas"}
NUMERIC_SIZES = {"6", "7", "8", "9", "10", "11", "28", "30", "32", "34", "36"}
DIGIT_RE = re.compile(r"^(?:₹|rs\.?|inr)?(\d+(?:,\d{3})*(?:\.\d+)?)(k)?$")


STOP = set("""a an the and or but if of to in on at by for from with without is are was were be am i me my
we you your he she it its they them this that these those what which who how when where why can could would
should will shall do does did have has had get got want need like looking show find give buy any some one
two three not no yes please thanks thank hi hey hello ok okay so very too also just only more most less than
under over below above within up upto around about size colour color brand price budget rupees rs max
something thing things item items stuff good nice new best cheap cheaper there here then now shade shades
tone tones fit style look wear stock keep nothing flashy office party gym gift wedding brother sister dad mom
week today tomorrow pair piece shoes shoe colour colours other same plain simple light dark bright
shows showing showed wants wanted needs needed looks looked find finds searching search sell sells selling
available stock order ordered deliver delivery ship shipping fast quick soon urgent urgently asap gift gifts
wear wearing wore buy buying bought kind kinds type types sort model models version brand brands make makes
made show us please kindly pls plz thx ty yeah yes yep nope okay alright right left also too either neither
much many more less few lot lots bit little big small large medium extra double single first second last next
time times day days week weeks month months year years everyday daily casual formal party office college school
work home travel trip running jogging walking gym sports sport training trek hiking beach summer winter rain
mine yours ours their theirs his hers him her them these those such than then that this what which while with
within without into onto upon over under about above below between from have having has had would could should
might must shall will just only even still yet already again ever never always often maybe perhaps really very
quite rather pretty enough cost costs costing price prices priced rupee rupees money cash budget value deal
cheap cheaper cheapest expensive costly premium quality good better best nice great cool awesome love like
something anything nothing everything someone anyone thanks thank hello hey hi dear sir madam bhai bro dude
wife husband son daughter mom mother father dad papa mummy kid kids boy boys girl girls friend friends cousin
uncle aunty aunt baby family brother sister grandma grandpa nephew niece colleague boss
jaldi paas wale wala wali yaar bola bolo bhaiya bhai didi dost abhi kal aaj bas sirf thoda zara accha acha
theek thik hona hoga chalega milega milegi dena dedo lena chahiye chahie chaiye kitna kitne kaun kaunsa
""".split())


def phon(w):
    """Loose sound-alike key: kaala/kala/kaale -> 'kal', chahiye/chaiye -> 'chaiy', pandhra/pandhara."""
    w = w.lower()
    for a, b in (("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"), ("w", "v"), ("z", "j"),
                 ("q", "k"), ("ph", "f")):
        w = w.replace(a, b)
    out = []
    for ch in w:
        if ch == "h" and out and out[-1] in "bdgkt":
            continue                           # bh->b, dh->d, kh->k, th->t (spelling varies)
        if out and ch == out[-1]:
            continue                           # doubled letters
        out.append(ch)
    w = "".join(out)
    if len(w) > 3 and w[-1] in "aeiou":
        w = w[:-1]                             # inflected endings: kala/kali/kale/kalo
    return w


_HEDGE_BASES = {"grey", "gray", "pink", "blu", "blue", "green", "red", "brown", "yellow", "black", "white",
                "beige", "maroon", "golden", "silver", "olive", "navy", "tan"}


def norm_word(w):
    """Lowercase, drop surrounding punctuation and apostrophes; keep internal hyphens."""
    w = w.lower().replace("’", "'")
    if has_indic(w):
        w = romanise(w)                        # "काला" -> "kala", "ಕಪ್ಪು" -> "kappu"
    core = w.strip(" \t\"'`()[]{}!?.,;:~")
    core = core.replace("'", "")
    # hedged forms: "khaki-ish", "kicks-style", "navy-coloured", "sporty-type" -> the base word
    for suf in ("-ish", "-style", "-type", "-coloured", "-colored", "-color", "-colour", "-wala", "-wali"):
        if core.endswith(suf) and len(core) >= len(suf) + 2:
            return core[: -len(suf)]
    if core.endswith("ish") and core[:-3] in _HEDGE_BASES:
        return core[:-3]                       # "greyish", "pinkish", "bluish"
    return core


_NORM, _INDIC = {}, {}


def _norm_cached(w):
    r = _NORM.get(w)
    if r is None:
        r = _NORM[w] = norm_word(w)
    return r


def _indic_cached(w):
    r = _INDIC.get(w)
    if r is None:
        r = _INDIC[w] = has_indic(w)
    return r


def trailing_punct(w):
    m = re.search(r"[.,!?;:]+$", w)
    return m.group(0) if m else ""


def _deletes(w, maxd):
    out, frontier = {w}, {w}
    for _ in range(maxd):
        frontier = {f[:i] + f[i + 1:] for f in frontier for i in range(len(f))}
        out |= frontier
    return out


def _dl(a, b):
    """Damerau-Levenshtein distance (adjacent swaps count as one edit)."""
    d = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(len(a) + 1):
        d[i][0] = i
    for j in range(len(b) + 1):
        d[0][j] = j
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            cost = a[i - 1] != b[j - 1]
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[-1][-1]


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
                other = p[:-1] if p.endswith("s") and not p.endswith("ss") else p + "s"
                if other not in STOP:              # never turn "can"/"top" style words into products
                    forms.add(other)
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
        self.cue_index, self.late_index, self.tail_index = {}, {}, {}
        for src, dst in ((CORRECTION_CUES, self.cue_index), (LATE_CUES, self.late_index),
                         (TAIL_TRIGGERS, self.tail_index)):
            for c in src:                      # keeps the longest-first order of the source lists
                dst.setdefault(c[0], []).append(tuple(c))
        self._tok_cache = {}
        # every proper prefix of a multi-word phrase -> slot
        self.prefixes = {}
        for slot, table in self.tables:
            for phrase, _ in table:
                for i in range(1, len(phrase)):
                    self.prefixes.setdefault(phrase[:i], set()).add(slot)
        self.known_words |= set(UNITS) | set(SCALES) | {w for c in CORRECTION_CUES for w in c} \
            | {w for c in LATE_CUES for w in c} | {w for t in TAIL_TRIGGERS for w in t} \
            | PRICE_CUES_BEFORE | PRICE_CUES_AFTER | SIZE_CUES_BEFORE | SIZE_CUES_AFTER | STOP \
            | set(MODIFIERS) | set(FRACTIONS)
        vocab = {p[0] for _, table in self.tables for p, _ in table if len(p) == 1}
        vocab |= set(UNITS) | set(SCALES) | {c[0] for c in CORRECTION_CUES if len(c) == 1}
        index = {}
        for w in vocab:
            if len(w) < 3 or not w.isalpha():
                continue
            k = phon(w)
            index.setdefault(k, set()).add(w)
        self.pack_words = set()
        for pk in PACKS.values():
            for group in ("colours", "categories"):
                for ws in pk[group].values():
                    self.pack_words |= {w for x in ws for w in x.split()}
            self.pack_words |= set(pk["numbers"]) | {w for c in pk["correction"] + pk["late"] for w in c.split()}
        self.pack_words -= STOP | BASE_WORDS
        # several sound-alike words with one meaning: pick the same one every run (set order varies with the hash
        # seed). Prefer a word used inside longer phrases ("blue" so that "navy blue" still forms), then the longest.
        in_phrase = {x for _, table in self.tables for p, _ in table if len(p) > 1 for x in p}
        self.canon_index = {k: min(v, key=lambda x: (x not in in_phrase, -len(x), x)) for k, v in index.items()
                            if len(v) == 1 or len({self._slot_of(x) for x in v}) == 1}
        self.known_words |= set(REGIONAL_MARKERS)
        self._build_corrector()
        for _, table in self.tables:           # build the first-word phrase indexes now, not on word one
            _match_at(["warmup"], 0, table)
        self.variants = {}
        self.blocked = set()
        vpath = Path(__file__).with_name("variants.json")
        self.word_codes = {}
        if vpath.exists() and os.environ.get("AGENT_VARIANTS", "1") != "0":
            try:
                vdata = json.loads(vpath.read_text(encoding="utf-8"))
                self.variants = vdata["forms"]
                self.blocked = set(vdata.get("blocked", []))
                self.word_codes = json.loads(Path(__file__).with_name("codes.json").read_text(encoding="utf-8"))["words"]
            except (OSError, ValueError, KeyError):
                self.variants, self.blocked, self.word_codes = {}, set(), {}   # index unusable: rules only

    # ------------------------------------------------------------------ typo correction
    def _build_corrector(self):
        """SymSpell-style index: every word reachable by deleting up to 2 letters -> vocabulary words."""
        vocab = {p[0] for _, table in self.tables for p, _ in table if len(p) == 1}
        vocab |= set(UNITS) | set(SCALES) | set(UNIT_WORDS) | {w for c in CORRECTION_CUES for w in c if len(c) == 1}
        vocab |= {w for t in TAIL_TRIGGERS for w in t} | PRICE_CUES_BEFORE | SIZE_CUES_BEFORE | SIZE_CUES_AFTER
        vocab |= {"size", "under", "below", "within", "budget", "thousand", "hundred"}
        self.vocab = {w for w in vocab if w.isalpha() and len(w) >= 3}
        self.dels = {}
        for w in self.vocab:
            for d in _deletes(w, 2 if len(w) >= 7 else 1):
                self.dels.setdefault(d, set()).add(w)
        self._fix_cache = {}

    def fix(self, t):
        """Closest vocabulary word for a misspelt token, or None (also None when ambiguous)."""
        if len(t) > 30:
            return None
        if t in self._fix_cache:
            return self._fix_cache[t]
        best = None
        if len(t) >= 4 and t.isalpha() and t not in self.known_words and t not in STOP \
                and t not in getattr(self, "blocked", ()):
            maxd = 2 if len(t) >= 8 else 1
            cands = set()
            for d in _deletes(t, maxd):
                cands |= self.dels.get(d, set())
            scored = sorted((_dl(t, c), c) for c in cands if abs(len(c) - len(t)) <= maxd)
            # people rarely miss the first letter: "jaldi" is not "haldi", "wale" is not "kale"
            scored = [(d, c) for d, c in scored if d <= maxd and len(c) >= 4
                      and (c[0] == t[0] or (len(t) > 1 and c[:2] == t[1::-1]))]
            if len(t) <= 4:                    # very short words: only a missing letter or a swap
                scored = [(d, c) for d, c in scored if len(c) > len(t) or sorted(c) == sorted(t)]
            if scored:
                top = [c for d, c in scored if d == scored[0][0]]
                meanings = {self._slot_of(c) for c in top}
                if len(meanings) == 1:
                    best = top[0]
        self._fix_cache[t] = best
        return best

    def split(self, t):
        """'loomsynavy' -> ['loomsy', 'navy'], 'showme' -> ['show', 'me']; None if no clean split."""
        if len(t) < 6 or len(t) > 30 or not t.isalpha() or t in self.known_words or t in getattr(self, "blocked", ()):
            return None
        ok = lambda s: s in self.known_words or s in STOP
        best = None
        for k in range(2, len(t) - 1):
            a, b = t[:k], t[k:]
            fa = a if ok(a) else (self.fix(a) if len(a) >= 5 else None)   # short halves must be exact
            fb = b if ok(b) else (self.fix(b) if len(b) >= 5 else None)
            if fa and fb and (len(a) >= 3 or a in STOP) and (len(b) >= 3 or b in STOP):
                cost = (a != fa) + (b != fb)
                if best is None or cost < best[0]:
                    best = (cost, [fa, fb])
        return best[1] if best else None

    def tokens_for(self, w, code_mixed):
        """One raw word -> one or more clean tokens (memoised)."""
        key = (w, code_mixed)
        hit = self._tok_cache.get(key)
        if hit is None:
            hit = self._tokens_for(w, code_mixed)
            if len(self._tok_cache) < 200000:
                self._tok_cache[key] = hit
        return hit

    def _tokens_for(self, w, code_mixed):
        t = norm_word(w)
        if len(t) > 30:
            return [t]                         # no real word is this long: skip the costly corrections
        m = re.fullmatch(r"(₹?\d+(?:[.,]\d+)?)(inch|inches|in|cm|mm|gb|tb|mb|mah|kg|kgs|g|gm|l|ltr|ml|w|hz|\"|'')", t)
        if m:                                  # glued spec: "6inch", "128gb", '6"'
            unit = "inch" if m.group(2) in ('"', "''", "in") else m.group(2)
            return [m.group(1), unit]
        m = re.fullmatch(r"(uk|size|waist)(\d{1,2})", t)
        if m:                                  # "uk7", "size9"
            return [m.group(1), m.group(2)]
        if code_mixed:
            t = self.canon(t)
        if t in self.known_words or t in STOP or not t.replace("-", "").isalpha():
            return [t]
        v = self.lookup_variant(t)
        if v:
            return v
        if len(t) < 4:
            return [t]
        f = self.fix(t)
        if f:
            return [f]
        s = self.split(t)
        return s if s else [t]

    def lookup_variant(self, t):
        """Offline variant index: typed form -> canonical word(s); None if unknown or ambiguous."""
        entries = self.variants.get(t)
        if not entries:
            return None
        best = entries[0][1]
        top = [w for w, c in entries if c <= best + 0.05]
        meanings = {tuple(self.word_codes.get(w.split("+")[0], [])) or (w,) for w in top}
        if len(meanings) > 1:
            return None                        # e.g. a form that is equally black or blue: don't guess
        return top[0].split("+")

    def _slot_of(self, w):
        for slot, table in self.tables:
            for p, v in table:
                if p == (w,):
                    return (slot, v)
        if w in UNITS or w in SCALES:
            return ("num", UNITS.get(w, SCALES.get(w)))
        return ("word", w)

    def canon(self, t):
        """Map an unknown spelling to a known word that sounds the same, else return it unchanged."""
        if len(t) < 4 or not t.isalpha() or t in self.known_words:
            return t
        return self.canon_index.get(phon(t), t)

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
    code_mixed: bool = False


_FIRST = {}                                    # id(table) -> {first token: [(phrase, value), ...] longest first}


def _match_at(toks, i, table):
    idx = _FIRST.get(id(table))
    if idx is None:
        idx = {}
        for phrase, value in table:
            idx.setdefault(phrase[0], []).append((phrase, value))
        _FIRST[id(table)] = idx
    for phrase, value in idx.get(toks[i], ()):
        L = len(phrase)
        if L == 1 or tuple(toks[i:i + L]) == phrase:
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
    first = [_norm_cached(w) for w in words]
    code_mixed = any(_indic_cached(w) for w in words) or any(t in REGIONAL_MARKERS or t in lex.pack_words for t in first)
    toks, widx, raw, puncts = [], [], [], []
    for j, w in enumerate(words, 1):
        parts = lex.tokens_for(w, code_mixed)
        for k, part in enumerate(parts):
            toks.append(part)
            widx.append(j)
            raw.append(w)
            puncts.append(trailing_punct(w) if k == len(parts) - 1 else "")
    words = raw                                # aligned with toks from here on
    n = len(toks)
    P = Parse(n=len(first))
    P.code_mixed = code_mixed
    P.periods = sorted({widx[k] for k, pu in enumerate(puncts) if "." in pu})
    i = 0
    last_number_end = None
    while i < n:
        t = toks[i]
        if not t:
            i += 1
            continue
        # correction cues
        for cue in lex.cue_index.get(t, ()):
            if tuple(toks[i:i + len(cue)]) == cue:
                if cue == ("not",) and i + 1 < n and toks[i + 1] in ("more", "above", "over", "exceeding"):
                    break
                if cue == ("no",) and i + 1 < n and toks[i + 1] in ("more",):
                    break
                P.cues.append(i + len(cue))
                P.last_content = max(P.last_content, i + len(cue))
                break
        if len(P.set_at) >= 2:
            for cue in lex.late_index.get(t, ()):
                if tuple(toks[i:i + len(cue)]) == cue:
                    P.connectors.append(i + len(cue))
                    break
        if P.cues and P.cues[-1] > i:
            P.tail_at = None
        # closing phrases (only once something has been asked for); tail_at = word that confirms it
        if P.tail_at is None and P.set_at:
            for tail in lex.tail_index.get(t, ()):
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
            if slot == "colour" and L == 1 and i + 1 < n and toks[i + 1] in SCALES:
                continue                       # Marathi "pandhra she" is 1500, not white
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
            waist_inch = after in ("inch", "inches") and str(int(val)) in {"28", "30", "32", "34", "36"}
            if not waist_inch and (after in UNIT_WORDS or (after and re.fullmatch(r"(gb|tb|mb|mah|cm|mm|kg|g|ml|hz)", after))):
                P.last_content = max(P.last_content, i + L)
                i += L
                continue                       # "6 inch", "128 GB": a spec, not a size or a price
            native = any(x in NATIVE_NUMBER_WORDS for x in toks[i:i + L])
            if native and not size_cued and val < 100:
                pass                           # "padi" alone may be part of "padihenu" (1500): ignore
            elif size_str in NUMERIC_SIZES and (size_cued or (not price_cued and val < 100)):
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
    # token positions -> word positions (a glued word like "loomsynavy" became two tokens)
    w_of = lambda e: widx[e - 1] if e else 0
    P.set_at = {k: w_of(v) for k, v in P.set_at.items()}
    P.cues = [w_of(c) for c in P.cues]
    P.connectors = [w_of(c) for c in P.connectors]
    P.tail_at = w_of(P.tail_at) if P.tail_at else None
    P.last_content = w_of(P.last_content)
    P.price_at = w_of(P.price_at) if P.price_at else None
    return P


def tail_started(P):
    return P.tail_at is not None
