"""Case construction for the scorer v2 development and gate sets (PREREG Amendment 12.4).

Labels come from construction, never from a scorer. Targets and values come from the repo's written-form labeler
(sfbench.items.natural_labels), which does not call any transcript scorer. Verbalization uses num2words.

Positive cases (label "pass"): exact reference; the target verbalized; the whole sentence in ASR-like form
(lowercase, no punctuation, numbers spoken); a version with a non-target value changed.
Negative cases (label "fail"): the target value changed; the target deleted; the target swapped for another
sentence's value of the same category; a wrong value verbalized.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from datetime import date
import hashlib
import random
import re

from num2words import num2words

from sfbench.items.natural_labels import numeric_targets, parse_natural_target

POSITIVE_KINDS = ("exact", "verbalized", "asr_like", "other_changed")
NEGATIVE_KINDS = ("changed", "deleted", "swapped", "wrong_verbalized")
CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym")
NUMBER_IN_TEXT = re.compile(r"(?<![\w/])\d[\d,]*(?:\.\d+)?(?:st|nd|rd|th)?(?!\w)", re.I)
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December")
CURRENCY_UNITS = {"USD": "dollars", "EUR": "euros", "GBP": "pounds", "JPY": "yen", "INR": "rupees",
                  "CAD": "canadian dollars", "AUD": "australian dollars"}


def norm_hash(text: str) -> str:
    """Normalized text hash used for the held-out exclusion check: lowercase, runs of non-alphanumerics to one space."""
    return hashlib.sha256(re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip().encode("utf-8")).hexdigest()


def detokenize_wikitext(text: str) -> str:
    text = text.replace(" @,@ ", ",").replace(" @.@ ", ".").replace(" @-@ ", "-")
    text = re.sub(r" ([,.;:!?%)\]])", r"\1", text)
    text = re.sub(r"([(\[]) ", r"\1", text)
    text = re.sub(r" (n't|'s|'re|'ve|'ll|'d|'m)\b", r"\1", text)
    text = re.sub(r'"\s+([^"]*?)\s+"', r'"\1"', text)
    return re.sub(r"\s+", " ", text).strip()


def _digits_spoken(text: str) -> str:
    return " ".join(num2words(int(ch)) if ch.isdigit() else ch.lower() for ch in text if ch.isalnum())


def words_number(span: str, value: str) -> str:
    ordinal = re.search(r"(?i)(st|nd|rd|th)$", span.strip()) is not None
    amount = Decimal(value)
    if "." in value:
        whole, frac = value.split(".", 1)
        return num2words(int(whole)) + " point " + " ".join(num2words(int(ch)) for ch in frac)
    return num2words(int(amount), to="ordinal" if ordinal else "cardinal")


def words_date(value: str) -> str:
    time = re.fullmatch(r"(\d{2}):(\d{2})(?: (AM|PM))?", value)
    if time:
        hour, minute, meridiem = int(time.group(1)), int(time.group(2)), time.group(3)
        hour_words = num2words(hour)
        minute_words = "" if minute == 0 and meridiem else (("oh " if minute < 10 else "") + num2words(minute))
        tail = f" {meridiem[0].lower()} m" if meridiem else ""
        return f"{hour_words} {minute_words}{tail}".replace("  ", " ").strip()
    parsed = date.fromisoformat(value)
    return f"{MONTHS[parsed.month - 1]} {num2words(parsed.day, to='ordinal')} {num2words(parsed.year, to='year')}"


def words_currency(value: str) -> str:
    amount_text, code = value.split()
    amount = Decimal(amount_text)
    major = int(amount)
    minor = int((amount - major) * 100)
    text = f"{num2words(major)} {CURRENCY_UNITS[code]}"
    return text + (f" and {num2words(minor)} cents" if minor else "")


def verbalize(category: str, span: str, value: str) -> str:
    if category == "numbers":
        return words_number(span, value)
    if category == "dates_times":
        return words_date(value)
    if category == "currency":
        return words_currency(value)
    return _digits_spoken(span)  # phone numbers, ids and acronyms are read character by character


def perturb(category: str, span: str) -> str | None:
    """A span of the same category whose written value differs from the original."""
    def bump(char: str) -> str:
        if char.isdigit():
            return str((int(char) + 1) % 10)
        return chr((ord(char.upper()) - 65 + 1) % 26 + 65) if char.isupper() else chr((ord(char) - 97 + 1) % 26 + 97)

    if category == "dates_times":
        clock = list(re.finditer(r":\d\d", span))
        years = list(re.finditer(r"\d{4}", span))
        spot = (clock[-1].end() - 1) if clock and not years else (years[-1].end() - 1 if years else None)
    elif category == "phone_id_acronym":
        spot = max((m.start() for m in re.finditer(r"[A-Za-z0-9]", span)), default=None)
    else:
        spot = max((m.start() for m in re.finditer(r"\d", span)), default=None)
    if spot is None:
        return None
    changed = span[:spot] + bump(span[spot]) + span[spot + 1:]
    original, new = parse_natural_target(category, span), parse_natural_target(category, changed)
    if original is None or new is None or original[0] == new[0]:
        return None
    return changed


def other_numbers(sentence: str, span: str) -> list[re.Match]:
    start = sentence.find(span)
    return [m for m in NUMBER_IN_TEXT.finditer(sentence) if m.end() <= start or m.start() >= start + len(span)]


def _spoken_digits_text(raw: str) -> str:
    cleaned = raw.replace(",", "")
    ordinal = re.search(r"(?i)(st|nd|rd|th)$", cleaned) is not None
    cleaned = re.sub(r"(?i)(st|nd|rd|th)$", "", cleaned)
    if re.fullmatch(r"(1[0-9]|20)\d\d", cleaned) and not ordinal and "." not in cleaned:
        return num2words(int(cleaned), to="year")
    if "." in cleaned:
        whole, frac = cleaned.split(".", 1)
        return num2words(int(whole)) + " point " + " ".join(num2words(int(ch)) for ch in frac)
    return num2words(int(cleaned), to="ordinal" if ordinal else "cardinal")


def asr_like(sentence: str) -> str:
    """Whole sentence the way a recognizer writes it: lowercase, no punctuation, numbers spoken."""
    targets: list[tuple[int, int, str]] = []
    found = numeric_targets(sentence)
    for category, spans in found.items():
        for span in spans:
            parsed = parse_natural_target(category, span)
            start = sentence.find(span)
            if parsed is not None and start >= 0:
                targets.append((start, start + len(span), verbalize(category, span, parsed[0])))
    targets.sort()
    pieces, cursor = [], 0
    for start, end, words in targets:
        if start < cursor:
            continue
        pieces.append(_digits_only_words(sentence[cursor:start]))
        pieces.append(f" {words} ")
        cursor = end
    pieces.append(_digits_only_words(sentence[cursor:]))
    text = "".join(pieces).casefold()
    text = re.sub(r"[^\w\s]", " ", text.replace("-", " ").replace("–", " "))
    return re.sub(r"\s+", " ", text).strip()


def _digits_only_words(text: str) -> str:
    return NUMBER_IN_TEXT.sub(lambda m: " " + _spoken_digits_text(m.group()) + " ", text)


@dataclass
class Candidate:
    sentence: str
    category: str
    span: str
    value: str
    spoken: str

    @property
    def key(self) -> str:
        return norm_hash(self.sentence)

    def others(self) -> list[re.Match]:
        return other_numbers(self.sentence, self.span)


def candidates_from_sentence(sentence: str) -> list[Candidate]:
    out = []
    found = numeric_targets(sentence)
    for category in CATEGORIES:
        for span in found.get(category, []):
            if sentence.count(span) != 1:
                continue
            parsed = parse_natural_target(category, span)
            if parsed is not None:
                out.append(Candidate(sentence, category, span, parsed[0], parsed[1][0]))
    return out


def _replace(sentence: str, span: str, new: str) -> str:
    start = sentence.find(span)
    return re.sub(r"\s+", " ", sentence[:start] + new + sentence[start + len(span):]).strip()


def build_case(kind: str, cand: Candidate, partner: Candidate | None, rng: random.Random) -> dict | None:
    """One case dict (without id) or None when the candidate cannot support this kind."""
    s, span = cand.sentence, cand.span
    if kind == "exact":
        text = s
    elif kind == "verbalized":
        text = _replace(s, span, verbalize(cand.category, span, cand.value))
    elif kind == "asr_like":
        text = asr_like(s)
    elif kind == "other_changed":
        spots = cand.others()
        if not spots:
            return None
        m = spots[rng.randrange(len(spots))]
        raw = m.group()
        digits = [i for i, ch in enumerate(raw) if ch.isdigit()]
        i = digits[-1]
        changed = raw[:i] + str((int(raw[i]) + 1) % 10) + raw[i + 1:]
        text = asr_like(s[:m.start()] + changed + s[m.end():])
    elif kind == "changed":
        new = perturb(cand.category, span)
        if new is None:
            return None
        text = _replace(s, span, new)
    elif kind == "deleted":
        text = _replace(s, span, "")
    elif kind == "swapped":
        if partner is None or partner.value == cand.value:
            return None
        text = _replace(s, span, partner.span)
    elif kind == "wrong_verbalized":
        new = perturb(cand.category, span)
        parsed = parse_natural_target(cand.category, new) if new else None
        if parsed is None:
            return None
        text = _replace(s, span, verbalize(cand.category, new, parsed[0]))
    else:
        raise ValueError(kind)
    return {"category": cand.category, "written": s, "target_span": span, "value": cand.value,
            "accepted_spoken": [cand.spoken], "transcript": text, "kind": kind,
            "label": "pass" if kind in POSITIVE_KINDS else "fail"}
