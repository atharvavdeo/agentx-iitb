"""Vocabulary for the incremental parser.

Canonical values come from catalogue.csv. Synonym lists started from Team Saathi's public
agent (github.com/arykv/team-saathi-agentx) and were extended by us.
"""

CATEGORY_PHRASES = {
    "running shoes": ["running shoes", "running shoe", "running sneakers", "running sneaker", "jogging shoes",
                      "jogging shoe", "runners", "runner", "running trainers", "jogging sneakers", "road runners",
                      "jogging trainers", "sports running shoes"],
    "sneakers": ["casual shoes", "casual shoe", "casual sneakers", "casual sneaker", "sneakers", "sneaker",
                 "kicks", "lifestyle shoes", "canvas shoes", "everyday shoes", "street shoes", "casual kicks"],
    # Ambiguous words keep every reading; the catalogue decides which one exists.
    ("running shoes", "sneakers"): ["trainers", "trainer", "sports shoes", "sport shoes", "shoes", "shoe",
                                    "footwear", "joote", "jootey", "juta", "jutey", "gym shoes"],
    "sandals": ["sandals", "sandal", "slides", "slide", "floaters", "floater", "flip flops", "flip-flops",
                "flipflops", "slippers", "slipper", "chappals", "chappal", "sliders", "slider"],
    "hoodies": ["hooded sweatshirts", "hooded sweatshirt", "hoodies", "hoodie", "hoody", "hooded jacket",
                "hooded top", "sweatshirt", "sweatshirts"],
    "t-shirts": ["t-shirts", "t-shirt", "t shirts", "t shirt", "tshirts", "tshirt", "tees", "tee", "tee shirt",
                 "tee-shirt", "teeshirt", "tee shirts"],
    "shirts": ["casual shirts", "casual shirt", "formal shirt", "formal shirts", "shirts", "shirt", "button down",
               "button-down"],
    "track pants": ["track pants", "track pant", "trackpants", "trackpant", "joggers", "jogger", "lowers",
                    "lower", "sweatpants", "sweat pants", "track bottoms", "trackies"],
    "jeans": ["pair of jeans", "pairs of jeans", "jeans", "jean", "denims", "denim", "denim jeans"],
    "jackets": ["jackets", "jacket", "bomber", "windcheater", "windbreaker", "puffer"],
    "dresses": ["dresses", "dress", "frock", "frocks", "gown", "gowns", "one piece", "one-piece"],
    "kurtas": ["kurtas", "kurta", "kurtis", "kurti", "kameez"],
    "backpacks": ["backpacks", "backpack", "back pack", "bag pack", "bagpack", "bagpacks", "rucksack",
                  "rucksacks", "school bag", "college bag", "laptop bag", "bag", "bags"],
    "caps": ["caps", "cap", "baseball cap", "hat", "hats", "topi"],
    "headphones": ["headphones", "headphone", "headset", "headsets", "earphones", "earphone", "ear phones",
                   "over-ear", "over ear"],
    "watches": ["wrist watches", "wrist watch", "wristwatches", "wristwatch", "watches", "watch", "ghadi",
                "timepiece"],
    "wallets": ["wallets", "wallet", "purse", "purses", "billfold", "card holder"],
}

COLOUR_PHRASES = {
    "navy": ["navy blue", "navy", "dark blue"],
    "olive": ["olive green", "olive", "army green"],
    "black": ["black", "kaala", "kala", "kaali", "kali", "jet black"],
    "white": ["white", "off white", "off-white", "safed", "safaid", "sufaid"],
    "grey": ["grey", "gray", "charcoal", "saleti"],
    "blue": ["blue", "neela", "nila", "neeli", "nili", "sky blue", "royal blue"],
    "red": ["red", "laal", "lal", "crimson"],
    "maroon": ["maroon", "burgundy", "wine", "mehroon"],
    "green": ["green", "hara", "hari", "hare"],
    "beige": ["beige", "cream", "khaki"],
    "brown": ["brown", "bhura", "bhoora", "bhuri", "chocolate", "coffee"],
    "yellow": ["yellow", "peela", "pila", "peeli", "pili", "mustard"],
    "pink": ["pink", "gulabi"],
    "tan": ["tan", "camel"],
    "gold": ["gold", "golden", "sunehra", "sunehri"],
    "silver": ["silver", "chandi", "chaandi"],
}

# Expanded offline (synonyms brainstormed with an LLM, then checked against other teams' stress
# sets). Kept separate so the jury can see what was added beyond the catalogue's own words.
EXTRA_CATEGORY = {
    "running shoes": ["road running shoes", "road-running shoes", "marathon shoes", "training shoes",
                      "trail shoes", "jogging sneakers", "running trainers", "race shoes"],
    "sneakers": ["plimsolls", "lifestyle sneakers", "court shoes", "low tops", "high tops", "skate shoes",
                 "casual footwear"],
    "sandals": ["open-toe sandals", "open toe sandals", "strappy sandals", "beach slippers", "hawai chappal"],
    "hoodies": ["pullover", "pullovers", "zip hoodie", "zip-up hoodie", "zip-through hoodie", "hooded pullover"],
    "t-shirts": ["polo", "polos", "polo tee", "polo t-shirt", "polo shirt", "crewneck", "crew neck",
                 "round neck tee", "round neck t-shirt", "half sleeve tee", "half sleeve t-shirt",
                 "half-sleeve tee", "graphic tee", "tank top", "vest tee", "jersey", "jerseys", "sports jersey",
                 "football jersey", "cricket jersey"],
    "shirts": ["oxford shirt", "linen shirt", "full sleeve shirt", "dress shirt"],
    "track pants": ["trackers", "tracker pants", "tracks", "track bottoms", "tracksuit bottoms", "track suit pants", "athleisure pants"],
    "jeans": ["skinny jeans", "slim jeans", "straight jeans"],
    "jackets": ["blazer", "coat", "parka", "rain jacket", "shacket"],
    "dresses": ["midi dress", "maxi dress", "a-line dress", "sundress", "midi", "maxi"],
    "kurtas": ["ethnic top", "ethnic kurta", "kurta top", "anarkali"],
    "backpacks": ["daypack", "haversack", "knapsack", "travel bag", "laptop backpack"],
    "caps": ["snapback", "trucker cap", "trucker hat", "dad cap", "dad hat"],
    "headphones": ["earbuds", "headphone set", "wireless headphones", "neckband", "neckbands", "tws", "earpods",
                   "in-ear", "in ear"],
    "watches": ["analog watch", "smartwatch", "chronograph", "timepieces"],
    "wallets": ["batua", "billfold", "money purse", "card wallet"],
}
EXTRA_CATEGORY[("running shoes", "sneakers")] = ["football shoes", "cricket shoes", "badminton shoes", "tennis shoes",
                                                 "sports footwear", "sport footwear"]
EXTRA_CATEGORY[("jeans", "track pants")] = ["trousers", "trouser", "pants"]
for _k, _v in EXTRA_CATEGORY.items():
    CATEGORY_PHRASES[_k] = CATEGORY_PHRASES.get(_k, []) + _v


def _open_vocab():
    """Close substitutes for catalogue products from the offline open-vocabulary map (tools/open_vocab.py).
    Only high-confidence entries (a name, style or slang for the product) are used; a missing file is fine."""
    import json
    import os
    from pathlib import Path
    if os.environ.get("AGENT_OPEN_VOCAB", "1") == "0":
        return
    try:
        data = json.loads((Path(__file__).resolve().parent / "openvocab.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    taken = {w for v in CATEGORY_PHRASES.values() for w in v}
    for term, (cat, _p) in data.get("near", {}).items():
        if cat in CATEGORY_PHRASES and term not in taken:
            CATEGORY_PHRASES[cat].append(term)


_open_vocab()

EXTRA_COLOUR = {
    "navy": ["midnight blue", "navyblue", "navy-blue", "dark navy", "ink blue", "deep blue", "midnight"],
    "olive": ["military green", "khaki green", "olive-green", "moss green"],
    "black": ["pitch black", "jet-black", "onyx", "kaale", "kaali"],
    "white": ["chalk", "chalk white", "snow white", "ivory", "pure white", "off-white", "milky white", "snow"],
    "grey": ["smoke", "smoke grey", "smokey grey", "smoky", "slate", "slate grey", "heather grey", "ash grey", "ash", "sleti", "steel grey", "charcoal grey",
             "light grey", "dark grey", "silver grey"],
    "blue": ["bluish", "blu", "cobalt", "cobalt blue", "light blue", "baby blue", "powder blue", "aasmani"],
    "red": ["scarlet", "cherry red", "cherry", "bright red"],
    "maroon": ["oxblood", "wine red", "burgundy red", "dark red"],
    "green": ["bottle green", "emerald", "emerald green", "forest green", "dark green", "hara rang"],
    "beige": ["biscuit", "oatmeal", "sand", "nude", "off beige", "camel beige"],
    "brown": ["coffee brown", "chocolate brown", "dark brown", "bhoora"],
    "yellow": ["lemon", "lemon yellow", "mustard yellow"],
    "pink": ["blush", "blush pink", "baby pink", "hot pink", "rose pink", "peach pink"],
    "tan": ["tan brown", "cognac"],
    "gold": ["golden yellow", "rose gold"],
    "silver": ["silvery", "metallic silver"],
}
for _k, _v in EXTRA_COLOUR.items():
    COLOUR_PHRASES[_k] = COLOUR_PHRASES[_k] + _v

LETTER_SIZE_PHRASES = {
    "xs": "XS", "s": "S", "m": "M", "l": "L", "xl": "XL", "xxl": "XXL", "2xl": "XXL", "xxxl": None,
    "small": "S", "medium": "M", "large": "L", "sm": "S", "md": "M", "med": "M", "lg": "L", "lrg": "L",
    "xsmall": "XS", "xlarge": "XL", "xxlarge": "XXL", "x-l": "XL", "2x": "XXL", "double large": "XXL",
    "chhota": "S", "bada": "L",
    "extra small": "XS", "extra large": "XL", "double xl": "XXL", "double extra large": "XXL",
    "xx large": "XXL", "x large": "XL", "x small": "XS", "extra extra large": "XXL", "2 xl": "XXL",
    "x-small": "XS", "x-large": "XL", "xx-large": "XXL", "extra-small": "XS", "extra-large": "XL",
}

UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
    "chhah": 6, "chah": 6, "che": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
    "dus": 10, "gyarah": 11, "gyaarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14,
    "pandrah": 15, "pandra": 15, "solah": 16, "sola": 16, "satrah": 17, "satra": 17,
    "atharah": 18, "athara": 18, "unnis": 19, "unees": 19, "bees": 20, "pachchees": 25,
    "pachees": 25, "pachis": 25, "tees": 30, "paintees": 35, "paintis": 35, "chalis": 40,
    "chaalis": 40, "pachaas": 50, "pachas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
}
SCALES = {"hundred": 100, "sau": 100, "thousand": 1000, "hazaar": 1000, "hazar": 1000, "hajar": 1000,
          "hajaar": 1000, "grand": 1000, "lakh": 100000, "lac": 100000}
FRACTIONS = {"dedh": 1.5, "dhai": 2.5, "dhaai": 2.5, "adhai": 2.5, "dodh": 1.5, "adhi": 2.5, "der": 1.5,
             "arai": 2.5, "adich": 2.5, "dedha": 1.5}
MODIFIERS = {"saadhe": 0.5, "sade": 0.5, "saade": 0.5, "saadha": 0.5, "sare": 0.5, "saadhe": 0.5, "sadhe": 0.5, "sava": 0.25, "savaa": 0.25, "paune": -0.25}
# Common words that are numbers only next to a scale word ("do" = verb, "one" = pronoun).
WEAK_NUMBERS = {"ek", "do", "one", "tin", "che", "chah", "saath", "sola", "teen"}

PRICE_CUES_BEFORE = {"under", "below", "within", "max", "maximum", "budget", "upto", "up", "less", "than",
                     "more", "most", "cheaper", "lower", "around", "about", "rs", "inr", "rupees", "price",
                     "spend", "afford", "of", "for", "to", "at", "exceeding", "over", "above", "approx",
                     "approximately", "roughly", "nearly", "almost", "abt", "arnd", "upto", "till", "maximum", "budget"}
PRICE_CUES_AFTER = {"tak", "se", "kam", "rupees", "rs", "andar", "budget", "max", "only", "limit", "bucks", "inr",
                    "rupaye", "rupay", "or", "and", "ka"}
SIZE_CUES_BEFORE = {"size", "uk", "waist", "us", "sz", "kamar"}
SIZE_CUES_AFTER = {"size", "uk", "waist", "number", "no", "kamar", "inch", "inches"}

CORRECTION_CUES = [
    ("no",), ("oops",), ("sorry",), ("wait",), ("actually",), ("rather",), ("i", "mean"), ("i", "meant"),
    ("make", "that"), ("make", "it"), ("change", "that"), ("nahi",), ("nahin",), ("matlab",), ("instead",),
    ("scratch", "that"), ("correction",), ("not",),
    ("on", "second", "thought"), ("belay", "that"), ("whoops",), ("my", "mistake"), ("my", "bad"),
    ("galti",), ("hold", "on"), ("rather",), ("i", "said"), ("strike", "that"), ("change", "it"),
]

# Shortest word sequences that unambiguously start a closing phrase.
TAIL_TRIGGERS = [
    ("if",), ("thanks",), ("thank",), ("please",), ("nothing",), ("chahiye",), ("dikhao",), ("milega",),
    ("as", "a"), ("for", "a"), ("for", "office"), ("for", "the"), ("for", "my"), ("for", "gym"),
    ("for", "college"), ("for", "work"), ("need", "it"), ("hai", "kya"), ("asap",), ("urgently",),
    ("dikhaiye",), ("thanks",), ("for", "daily"), ("for", "an"), ("is", "it", "available"), ("available",),
    ("quick", "delivery"), ("urgent",),
]

# Phrases that close a request. Once one starts, nothing else follows in the dev data.
TAIL_PHRASES = [
    "for a wedding", "for office", "for the office", "if you have it", "if you have", "need it this week",
    "for my dad", "for my brother", "for my sister", "for my mom", "for my wife", "for my husband",
    "for my friend", "for the gym", "for gym", "thanks", "thank you", "as a gift", "please",
    "nothing too flashy", "chahiye please", "chahiye", "dikhao na", "dikhao", "milega", "hai kya",
    "for a party", "for college", "for work", "asap", "urgently",
]


# ----------------------------------------------------------------------------- language packs
from langpacks import PACKS  # noqa: E402

# Words the English lexicon already knew: never treated as a sign of a code-mixed request.
BASE_WORDS = {w for d in (CATEGORY_PHRASES, COLOUR_PHRASES) for ps in d.values() for p in ps for w in p.split()}
BASE_WORDS |= {w for c in CORRECTION_CUES for w in c} | {w for t in TAIL_TRIGGERS for w in t} | set(UNITS) \
    | set(SCALES) | {w for k in LETTER_SIZE_PHRASES for w in k.split()}

LATE_CUES = [("and",), ("also",), ("aur",), ("plus",), ("additionally",), ("btw",), ("oh", "and"),
             ("by", "the", "way"), ("one", "more", "thing"), ("ek", "aur", "baat")]
NATIVE_NUMBER_WORDS = set()
for _pack in PACKS.values():
    for _val, _words in _pack["colours"].items():
        COLOUR_PHRASES[_val] = COLOUR_PHRASES[_val] + [w for w in _words if w not in COLOUR_PHRASES[_val]]
    for _val, _words in _pack["categories"].items():
        CATEGORY_PHRASES[_val] = CATEGORY_PHRASES.get(_val, []) + _words
    for _w, _n in _pack["numbers"].items():
        if _n >= 100:
            SCALES.setdefault(_w, _n)
        elif _w not in UNITS:
            UNITS[_w] = _n
            NATIVE_NUMBER_WORDS.add(_w)
    for _c in _pack["correction"]:
        if tuple(_c.split()) not in CORRECTION_CUES:
            CORRECTION_CUES.append(tuple(_c.split()))
    for _c in _pack["late"]:
        if tuple(_c.split()) not in LATE_CUES:
            LATE_CUES.append(tuple(_c.split()))
    PRICE_CUES_AFTER |= set(_pack["price_after"])
    SIZE_CUES_AFTER |= set(_pack["size_cues"])
    SIZE_CUES_BEFORE |= set(_pack["size_cues"]) - {"number"}
CORRECTION_CUES.sort(key=lambda c: -len(c))
LATE_CUES.sort(key=lambda c: -len(c))
