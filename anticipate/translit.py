"""Indic scripts -> Latin letters, standard library only.

Devanagari, Bengali, Gurmukhi, Gujarati, Tamil, Telugu and Kannada share one Unicode layout
(inherited from ISCII): the same letter sits at the same offset inside each 128-code-point block.
So one offset table romanises all seven scripts. Output is the loose spelling people type on phones
("kala", "safed", "karuppu", "kappu"), which the language packs then read.

    >>> romanise("काला")
    'kala'
"""
BLOCKS = {0x0900: "north", 0x0980: "north", 0x0A00: "north", 0x0A80: "north",
          0x0B80: "south", 0x0C00: "south", 0x0C80: "south"}

VOWELS = {0x05: "a", 0x06: "a", 0x07: "i", 0x08: "i", 0x09: "u", 0x0A: "u", 0x0B: "ri", 0x0D: "e",
          0x0E: "e", 0x0F: "e", 0x10: "ai", 0x11: "o", 0x12: "o", 0x13: "o", 0x14: "au"}
CONSONANTS = {0x15: "k", 0x16: "kh", 0x17: "g", 0x18: "gh", 0x19: "n", 0x1A: "ch", 0x1B: "chh", 0x1C: "j",
              0x1D: "jh", 0x1E: "n", 0x1F: "t", 0x20: "th", 0x21: "d", 0x22: "dh", 0x23: "n", 0x24: "t",
              0x25: "th", 0x26: "d", 0x27: "dh", 0x28: "n", 0x29: "n", 0x2A: "p", 0x2B: "ph", 0x2C: "b",
              0x2D: "bh", 0x2E: "m", 0x2F: "y", 0x30: "r", 0x31: "r", 0x32: "l", 0x33: "l", 0x34: "zh",
              0x35: "v", 0x36: "sh", 0x37: "sh", 0x38: "s", 0x39: "h",
              # precomposed nukta letters (Devanagari 0958-095F, Bengali 09DC-09DF, Gurmukhi 0A59-0A5E)
              0x58: "q", 0x59: "kh", 0x5A: "g", 0x5B: "z", 0x5C: "r", 0x5D: "rh", 0x5E: "f", 0x5F: "y"}
MATRAS = {0x3E: "a", 0x3F: "i", 0x40: "i", 0x41: "u", 0x42: "u", 0x43: "ri", 0x45: "e", 0x46: "e", 0x47: "e",
          0x48: "ai", 0x49: "o", 0x4A: "o", 0x4B: "o", 0x4C: "au"}
NUKTA_MAP = {"k": "q", "kh": "kh", "g": "g", "j": "z", "d": "r", "dh": "rh", "ph": "f", "y": "y"}
VIRAMA, NUKTA = 0x4D, 0x3C
NASAL = {0x01, 0x02, 0x70}                    # candrabindu, anusvara, Gurmukhi tippi
SKIP = {0x03, 0x71, 0x3D}                     # visarga, Gurmukhi addak, avagraha


def _block(ch):
    cp = ord(ch)
    base = cp & ~0x7F
    return (base, cp - base) if base in BLOCKS else (None, None)


def has_indic(text):
    return any(_block(c)[0] is not None for c in text)


def romanise(word):
    out = []
    pending_a = False                          # consonant waiting for its inherent vowel
    region = "north"
    chars = list(word)
    i = 0
    while i < len(chars):
        base, off = _block(chars[i])
        if base is None:
            if pending_a:
                out.append("a")
                pending_a = False
            out.append(chars[i])
            i += 1
            continue
        region = BLOCKS[base]
        if 0x66 <= off <= 0x6F:                # native digits
            if pending_a:
                out.append("a")
                pending_a = False
            out.append(str(off - 0x66))
        elif off in CONSONANTS:
            if pending_a:
                out.append("a")
            c = CONSONANTS[off]
            if i + 1 < len(chars) and _block(chars[i + 1])[1] == NUKTA:
                c = NUKTA_MAP.get(c, c)
                i += 1
            out.append(c)
            pending_a = True
        elif off in MATRAS:
            out.append(MATRAS[off])
            pending_a = False
        elif off == VIRAMA:
            pending_a = False
        elif off in VOWELS:
            if pending_a:
                out.append("a")
                pending_a = False
            out.append(VOWELS[off])
        elif off in NASAL:
            if pending_a:
                out.append("a")
                pending_a = False
            out.append("n")
        elif off in SKIP or off == NUKTA:
            pass
        i += 1
    if pending_a and region == "south":
        out.append("a")                        # southern words keep the final vowel ("pacha")
    # northern schwa deletion: the final inherent "a" is silent ("chappal", "safed", "tak")
    return "".join(out)


def romanise_text(text):
    return " ".join(romanise(w) if has_indic(w) else w for w in text.split(" "))


if __name__ == "__main__":
    for w in ["काला", "सफ़ेद", "चप्पल", "कुर्ता", "घड़ी", "पंद्रह", "हज़ार", "जूते", "ਕਾਲੇ", "ਚਾਹੀਦੇ", "ਤੱਕ",
              "મને", "જોઈએ", "સુધી", "কালো", "সাদা", "চাই", "கருப்பு", "வெள்ளை", "నలుపు", "ఎరుపు", "ಕಪ್ಪು",
              "ಬಿಳಿ", "साइज़", "९"]:
        print(w, "->", romanise(w))
