"""Transcript normalization: wake-phrase matching, word-level keyword matching,
and common Emirati ASR fixes."""
import re
import unicodedata

# ---------------------------------------------------------------------------
# WAKE PHRASES -- the one place to change them.
# Every spelling here is treated as the same wake phrase. To switch to
# "يا فاطمة" later, add "يا فاطمة" and "يافاطمة" to this list.
# ---------------------------------------------------------------------------
# Chosen by the family on 2026-11-11 (was "بخيتة" before).
WAKE_NAME = "فهيمة"
WAKE_PHRASES = [
    "يا فهيمة",
    "يا فهيمه",
    "يا فهيما",
    "يافهيمة",
    "يافهيمه",
    "يافهيما",
]

# The assistant's own name. Saying it gets the greeting reply.
ASSISTANT_NAME = "فاطمة"

# Common ASR mistakes -> intended Emirati form. Applied to whole words only.
TRANSCRIPT_FIXES = {
    "شخبارتش": "شخبارج",
    "شخبارك": "شخبارج",
    "وياك": "وياج",
    "عندك": "عندج",
}

# Prefixes that can be glued to the front of an Arabic word
# (و and, ف so, ب with, ل for, ك like, ال the, and combinations).
_PREFIXES = ["", "و", "ف", "ب", "ل", "ك", "ال", "وال", "فال", "بال", "كال", "لل", "ول", "وب", "فب"]

_ARABIC_DIACRITICS = re.compile("[ً-ٰٟۖ-ۭ]")
_NON_WORD = re.compile(r"[^\w\s]", re.UNICODE)


def _basic_normalize(text: str) -> str:
    """Lowercase, strip diacritics/tatweel, unify alef / ta marbuta / ya forms,
    collapse whitespace. Used on BOTH user text and keyword lists."""
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text.strip().lower())
    text = re.sub("[إأآٱ]", "ا", text)  # unify alef forms
    text = _ARABIC_DIACRITICS.sub("", text)  # harakat, shadda, sukun...
    text = text.replace("ـ", "")  # tatweel/kashida
    text = text.replace("ة", "ه")  # ta marbuta -> ha (فهيمة == فهيمه)
    text = text.replace("ى", "ي")  # alef maqsura -> ya
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text: str) -> list[str]:
    """Normalized words, punctuation removed."""
    return _NON_WORD.sub(" ", _basic_normalize(text)).split()


def _word_matches(token: str, keyword_word: str) -> bool:
    """True if token is keyword_word, optionally with a glued-on prefix."""
    return any(token == p + keyword_word for p in _PREFIXES)


def contains_phrase(tokens: list[str], phrase: str) -> bool:
    """Word-boundary phrase match. 'سورة' matches 'سورة' / 'والسورة' but a
    keyword never matches in the MIDDLE of another word (e.g. 'وحيد' does
    not match 'توحيد'). Only the first word of a phrase may carry a prefix."""
    kw = tokenize(phrase)
    if not kw:
        return False
    n = len(kw)
    for i in range(len(tokens) - n + 1):
        if _word_matches(tokens[i], kw[0]) and all(
            tokens[i + j] == kw[j] for j in range(1, n)
        ):
            return True
    return False


def contains_any(text_or_tokens, phrases: list[str]) -> bool:
    tokens = text_or_tokens if isinstance(text_or_tokens, list) else tokenize(text_or_tokens)
    return any(contains_phrase(tokens, p) for p in phrases)


def normalize_transcript(text: str) -> str:
    """Light cleanup + known Emirati ASR-mistake fixes (whole words only).
    Keeps original wording otherwise -- this is NOT a translator."""
    if not text:
        return text
    cleaned = text.strip()
    for wrong, right in TRANSCRIPT_FIXES.items():
        cleaned = re.sub(rf"(?<!\w){re.escape(wrong)}(?!\w)", right, cleaned)
    return cleaned


_WAKE_JOINED = {"".join(tokenize(p)) for p in WAKE_PHRASES}

# Letters local Whisper commonly confuses (seen on this Mac with the earlier
# name: ط for ت, ح for خ). Used ONLY for wake matching.
_WAKE_LETTER_FIX = str.maketrans({"ط": "ت", "ح": "خ"})
# How Whisper writes the vocative "يا" when it mishears it.
_VOCATIVE_FORMS = ("يا", "يه", "يو")
# Seen on this Mac: Whisper glues the vocative on as a single letter ("يفهيمة").
_GLUED_VOCATIVES = ("يا", "يه", "يو", "ي")
# Real words within one letter of the name that must never wake her.
_NOT_THE_NAME = {"بيته"}
# How Whisper writes "فهيمة" when people say it fast (measured 2026-11-13 on
# 4 EchoNova voices: the final ة is dropped and the ي swallowed, so it comes
# out "يا فهم" / "يا فهيم"). Accepted ONLY right after a separate "يا" or a
# glued "يا/يه/يو" -- never after a lone glued "ي" ("يفهم" = he understands).
# Accepted risk: "يا فهيم" ("you clever one", sarcastic) may wake her; she
# then just says "هيه يمّه" and listens.
_HEARD_AS_NAME = {"فهم", "فهما", "فهمي", "فهيم", "فهيما", "فهيمي"}
_GLUED_I_NAME = {"فهيم", "فهيما", "فهيمي"}  # "يفهيم" is not a real word


def _wake_fold(token: str) -> str:
    token = token.translate(_WAKE_LETTER_FIX)
    if token.endswith("ا") and len(token) > 3:
        token = token[:-1] + "ه"  # فهيما -> فهيمه
    return token


def contains_wake_phrase(text: str) -> bool:
    """True if the transcript contains the wake phrase or a known spelling,
    whether ASR wrote it as one word or two."""
    if not text:
        return False
    tokens = tokenize(text)
    if contains_any(tokens, WAKE_PHRASES):
        return True
    folded = [_wake_fold(t) for t in tokens]
    names = {_wake_fold(tokenize(p)[-1]) for p in WAKE_PHRASES if len(tokenize(p)) == 2}

    def is_name(word: str) -> bool:
        # Within ONE letter of the name (Whisper often swaps one letter of a
        # name). Only ever checked right after "يا", so a
        # one-letter tolerance doesn't make ordinary words trigger.
        return (len(word) >= 4 and word not in _NOT_THE_NAME
                and any(_within_one_edit(word, n) for n in names))

    for i, tok in enumerate(folded):
        nxt = folded[i + 1] if i + 1 < len(folded) else ""
        # "يا فهيمة" as two words ("هيا" = Whisper's way of hearing a long "يا")
        if tok in _VOCATIVE_FORMS + ("هيا",) and nxt and is_name(nxt):
            return True
        if tok in _VOCATIVE_FORMS and nxt in _HEARD_AS_NAME:
            return True
        # "يافهيمة" as one word
        for v in _GLUED_VOCATIVES:
            if not tok.startswith(v):
                continue
            rest = tok[len(v):]
            if v == "ي":
                # A single glued "ي" is also how ordinary verbs start ("يفهم",
                # "يفهمه" = he understands). Only the name itself counts here.
                if rest in names or rest in _GLUED_I_NAME:
                    return True
            elif is_name(rest) or rest in _HEARD_AS_NAME:
                return True
    return _matches_personal(folded)


# ---------------------------------------------------------------------------
# Personal wake profile: how Whisper hears YOUR "يا فهيمة" (learned by
# `python main.py train-wake`, saved in recordings/wake_profile.json, local only).
# ---------------------------------------------------------------------------
_PERSONAL: list[str] = []  # learned "bodies": what comes after يا, e.g. "بخي"

# Never learn these: common words/phrases that would cause false wake-ups.
_PERSONAL_STOPWORDS = [
    "نعم", "يا", "هلا", "اهلا", "مرحبا", "شكرا", "الله", "يا الله", "يا رب", "يا ربي",
    "يا حبيبتي", "يا حبيبي", "يا بنتي", "يا بنيتي", "يا اخي", "يا اختي", "يا خالتي",
    "يا عمي", "يا امي", "يا يمه", "يا بوي", "يا سلام", "يا ولدي", "يا بيتي", "يا شيخ",
]
MIN_BODY_LEN = 3


def personal_key(text: str) -> str:
    """The learned/compared form of a transcript: letters glued together, with
    the leading vocative (يا / يه / يو / ي) and a leading ا removed.
    "يا أبخي" -> "بخي". Matching on this is EXACT, so "يا أخي" ("خي") never
    matches a learned "بخي"."""
    joined = "".join(_wake_fold(t) for t in tokenize(text))
    for v in ("يا", "يه", "يو", "ي"):
        if joined.startswith(v) and len(joined) - len(v) >= MIN_BODY_LEN:
            joined = joined[len(v):]
            break
    if joined.startswith("ا") and len(joined) - 1 >= MIN_BODY_LEN:
        joined = joined[1:]
    return joined


_STOP_KEYS = {personal_key(w) for w in _PERSONAL_STOPWORDS}


def acceptable_personal(key: str) -> bool:
    return MIN_BODY_LEN <= len(key) <= 16 and key not in _STOP_KEYS


def set_personal_phrases(keys) -> None:
    _PERSONAL[:] = [k for k in keys if acceptable_personal(k)]


def load_personal_profile(path) -> int:
    """Loads learned spellings from the profile file. Returns how many."""
    import json
    try:
        data = json.loads(open(path, encoding="utf-8").read())
        set_personal_phrases(data.get("spellings", []))
    except (OSError, ValueError):
        set_personal_phrases([])
    return len(_PERSONAL)


def _matches_personal(folded: list[str]) -> bool:
    """A learned body must appear EXACTLY, right after a vocative (يا) or with
    the vocative glued on -- e.g. "يا أبخي", "يأبخي", "ياابخي"."""
    if not _PERSONAL:
        return False
    learned = set(_PERSONAL)
    for i, tok in enumerate(folded):
        candidates = []
        if tok in _VOCATIVE_FORMS and i + 1 < len(folded):
            candidates.append("يا" + "".join(folded[i + 1:i + 3]))  # name may be split
            candidates.append("يا" + folded[i + 1])
        for v in ("يا", "يه", "يو"):  # never a single glued "ي" (see above)
            if tok.startswith(v) and len(tok) > len(v):
                candidates.append(tok)
        if any(personal_key(c) in learned for c in candidates):
            return True
    return False


def _within_one_edit(a: str, b: str) -> bool:
    """True if a and b differ by at most one inserted, deleted or changed letter."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    for i in range(len(b)):
        if a == b[:i] + b[i + 1:]:
            return True
    return False


def mentions_fatima_by_name(text: str) -> bool:
    """True if the user says 'فاطمة' (or 'يا فاطمة') as a word."""
    return contains_any(text or "", [ASSISTANT_NAME])


_NAME_WORDS = (
    {w for p in WAKE_PHRASES for w in tokenize(p)}
    | set(tokenize(ASSISTANT_NAME))
    | _WAKE_JOINED
    | {"يا", "يافاطمه"}
)


def strip_wake_and_name(text: str) -> str:
    """Removes the wake phrase / name words and returns what's left.
    Used to tell 'just calling her' apart from a real request."""
    return " ".join(t for t in tokenize(text) if t not in _NAME_WORDS)
