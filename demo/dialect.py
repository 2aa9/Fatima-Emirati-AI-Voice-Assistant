"""Emirati dialect layer for LLM answers.

Small local models drift into Modern Standard Arabic (فصحى) and masculine
grammar. This module:
  1. emiratize(): rewrites common MSA words/phrases into Emirati dialect,
     whole words only (e.g. "لا أستطيع" -> "ما أقدر", "الآن" -> "الحين").
  2. msa_score(): counts MSA markers that survive, so the caller can retry
     the model once when an answer is still too formal.

It only swaps well-known equivalents; it never adds meaning.
NOTE FOR REVIEW: a native Emirati speaker should check this list.
"""
import re

# (MSA phrase, Emirati replacement). Longer phrases first so they win.
# Spelling of alef / ta marbuta / ya in the left column doesn't matter.
_REWRITES = [
    ("يا يمّه", "يمّه"), ("يايمه", "يمّه"), ("يا يمه", "يمّه"), ("يايمّه", "يمّه"),
    # Fatima calls the user يمّه, not romantic pet names (seen live: "يا حياتي").
    ("يا حياتي", "يمّه"),
    ("يا حبيبتي", "يمّه"),
    ("يا قلبي", "يمّه"),
    ("يا عمري", "يمّه"),
    ("حبيبتي", "يمّه"),
    ("خليكي", "خليج"),
    ("أعتذر لكنني", "سمحي لي، بس أنا"),
    ("عذراً لكنني", "سمحي لي، بس أنا"),
    ("لا أستطيع", "ما أقدر"),
    ("لا يمكنني", "ما أقدر"),
    ("لا أقدر", "ما أقدر"),
    ("لست متأكدة", "مب متأكدة"),
    ("لست متأكد", "مب متأكدة"),
    ("كيف حالك", "شحالج"),
    ("كيف حالكِ", "شحالج"),
    ("هل تريدين", "تبين"),
    ("هل تريد", "تبين"),
    ("ماذا تريدين", "شو تبين"),
    ("ماذا تريد", "شو تبين"),
    ("أي شيء", "أي شي"),
    ("على ما يرام", "زين"),
    ("أعتذر", "سمحي لي"),
    ("عذراً", "سمحي لي"),
    ("عذرا", "سمحي لي"),
    ("آسفة", "سمحي لي"),
    ("لكنني", "بس أنا"),
    ("ولكن", "بس"),
    ("لكن", "بس"),
    ("يمكنني", "أقدر"),
    ("أستطيع", "أقدر"),
    ("يمكنكِ", "تقدرين"),
    ("يمكنك", "تقدرين"),
    ("تستطيعين", "تقدرين"),
    ("الآن", "الحين"),
    ("ماذا", "شو"),
    ("لماذا", "ليش"),
    ("كثيراً", "وايد"),
    ("كثيرا", "وايد"),
    ("جداً", "وايد"),
    ("جدا", "وايد"),
    ("هكذا", "جذي"),
    ("هذه", "هذي"),
    ("تريدين", "تبين"),
    ("تريد", "تبين"),
    ("أريد", "أبا"),
    ("نعم", "هيه"),
    ("معكِ", "وياج"),
    ("معك", "وياج"),
    ("لكِ", "لج"),
    ("لك", "لج"),
    ("عندكِ", "عندج"),
    ("عندك", "عندج"),
    ("إليكِ", "لج"),
    ("إليك", "لج"),
    ("شيء", "شي"),
    ("حسناً", "زين"),
    ("حسنا", "زين"),
    ("جيد", "زين"),
    ("ليس", "مب"),
    ("ليست", "مب"),
    ("لست", "مب"),
    ("الذي", "اللي"),
    ("التي", "اللي"),
    ("الذين", "اللي"),
    ("أيضاً", "بعد"),
    ("أيضا", "بعد"),
    ("فقط", "بس"),
    ("أنتِ", "إنتي"),
    ("أنت", "إنتي"),
    ("انتي", "إنتي"),
    ("مرحباً", "هلا"),
    ("مرحبا", "هلا"),
    ("هنا", "هني"),
    ("الطعام", "الأكل"),
    ("العشاء", "العشا"),
    ("الغداء", "الغدا"),
    ("تحب", "تحبين"),
    ("أساعدك", "أساعدج"),
    ("دعيني", "خليني"),
    ("دعني", "خليني"),
    ("كيفك", "شحالج"),
    ("رايك", "رايج"),
    ("عيالك", "عيالج"),
    ("بيتك", "بيتج"),
    ("صحتك", "صحتج"),
    ("ولدك", "ولدج"),
    ("بنتك", "بنتج"),
    ("تقدر", "تقدرين"),
    ("تبي", "تبين"),
    ("بتحب", "تحبين"),
]
# Words that are dropped entirely in Emirati speech ("هل تبين" -> "تبين").
_DROP = ["هل", "سوف"]

# Markers of formal Arabic still left after rewriting.
_MSA_MARKERS = [
    "سوف", "هل", "لا يمكن", "إذا كنت", "إذا كنتِ", "يجب", "ينبغي", "لذلك",
    "حيث", "إن", "قد", "لم", "لن", "ذلك", "تلك", "بالطبع", "بالتأكيد",
    "مساعدتك", "أساعدك", "سؤالك", "تتردد", "تترددي",
]
# Markers that this is real Emirati (used only for reporting / comparison).
EMIRATI_MARKERS = [
    "الحين", "وايد", "شو", "ليش", "جذي", "هيه", "مب", "أبا", "أبغي", "تبين",
    "وياج", "عندج", "زين", "بس", "اللي", "شي", "هني", "يمه", "يمّه", "سمحي",
    "شحالج", "عسب", "خلاص", "إنتي", "منج", "لج", "حق", "بعد",
]


def _pattern(phrase: str) -> str:
    """Regex for a phrase that tolerates alef / ta marbuta / ya spelling."""
    out = []
    for ch in phrase:
        if ch in "اأإآ":
            out.append("[اأإآ]")
        elif ch in "ةه":
            out.append("[ةه]")
        elif ch in "يى":
            out.append("[يى]")
        elif ch == " ":
            out.append(r"\s+")
        else:
            out.append(re.escape(ch))
    # whole word, optional و / ف prefix kept in group 1
    return r"(?<!\w)([وف]?)" + "".join(out) + r"(?!\w)"


_COMPILED = [(re.compile(_pattern(src)), dst) for src, dst in _REWRITES]
_DROP_RE = [re.compile(r"(?<!\w)" + _pattern(w)[len(r"(?<!\w)([وف]?)"):] + r"\s+") for w in _DROP]
_MSA_RE = [re.compile(_pattern(w)) for w in _MSA_MARKERS]
_EMI_RE = [re.compile(_pattern(w)) for w in EMIRATI_MARKERS]


_EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿️‍⭐⬆↔-↪]"
)


def _dedupe(text: str) -> str:
    """'ما أقدر أقدر أتصل' -> 'ما أقدر أتصل' (the model sometimes stutters)."""
    out = []
    for w in text.split(" "):
        if out and w == out[-1]:
            continue
        out.append(w)
    return " ".join(out)


def emiratize(text: str) -> str:
    if not text:
        return text
    text = _EMOJI.sub("", text)  # emojis can't be spoken
    for rx in _DROP_RE:
        text = rx.sub("", text)
    for rx, dst in _COMPILED:
        text = rx.sub(lambda m, d=dst: m.group(1) + d, text)
    return _dedupe(re.sub(r"\s{2,}", " ", text).strip())


def msa_score(text: str) -> int:
    """How many formal-Arabic markers are in the text (0 = none)."""
    return sum(len(rx.findall(text)) for rx in _MSA_RE)


def emirati_score(text: str) -> int:
    return sum(len(rx.findall(text)) for rx in _EMI_RE)
