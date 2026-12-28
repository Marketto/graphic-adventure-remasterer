"""Pronunciation across word boundaries, for speech models that read plain text only.

A sentence is not a row of isolated words: in Italian some words lengthen the first consonant of the
next one ("più grande" -> "più ggrande"), as French liaison sounds a mute final. Models that get this
wrong sound foreign even when each word is right. The rules are data, one table per language; the
text on screen never changes, only what is sent to the voice."""
import re

# Standard Italian: stressed monosyllables, stressed finals and a few two-syllable words.
_IT = set("""a e è o ma se che chi da fa fra tra ha ho do dà va sta sto so su sù giù già può più qui qua là lì
né sé tu te me re tre blu gru no sì ciò fu ché dì""".split())
RULES = {"it": {
    "triggers": _IT,
    "stressed_end": "àèéìòóù",
    # never lengthened: s + consonant, z, gn, gl(i), sc(i/e), ps, x; they are long already or cannot be;
    # qu + vowel written double was misread by the model tried (28/12/2026)
    "blocked": r"(?:qu|s[^aeiouàèéìòù]|z|gn|gli|ps|pn|x|j|w|y|h)",
    "consonant": r"[bcdfglmnpqrstv]"}}


def join_words(text, lang="it", skip=()):
    """(text with the lengthened consonants written double, [(word, next word)]). Punctuation stops the rule;
    names and foreign words go in `skip`, compared without case"""
    if lang not in RULES:
        raise ValueError(f"lingua senza regole di frase: {lang} (ci sono: {', '.join(sorted(RULES))})")
    r, skip, found = RULES[lang], {s.lower() for s in skip}, []

    def one(m):
        a, gap, b = m.group(1), m.group(2), m.group(3)
        low, nxt = a.lower().replace("’", "'"), b.lower()
        strong = low in r["triggers"] or (len(low) > 1 and low[-1] in r["stressed_end"])
        if not strong or nxt in skip or re.match(r["blocked"], nxt) or not re.match(r["consonant"], nxt):
            return a + gap
        if len(nxt) > 1 and nxt[0] == nxt[1]:
            return a + gap
        if not b[0].islower():
            return a + gap      # a doubled capital would be read as an initial
        found.append((a, b))
        return a + gap + b[0]
    out = re.sub(r"(?<![\w'’])([\w]+(?:'(?!\w))?)( +)(?=([\w]+))", one, text)
    return out, found
