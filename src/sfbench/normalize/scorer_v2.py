"""Scorer v2 (sfbench scorer 2.0.0), defined by PREREG Amendment 12.3.

v1 (sfbench.normalize.parser.score_transcript) is unchanged and stays the primary scorer of the phase 1 study.
v2 scores the stored transcripts as a secondary analysis. Method, in the order of Amendment 12.3:

(a) normalize reference sentence and transcript to tokens: lowercase; punctuation removed except inside numbers
    (decimal point, colon, slash); spoken numbers, ordinals and year forms converted to digits;
(b) align the two token sequences by minimum edit distance;
(c) the window is the span of transcript tokens that lies between the transcript tokens aligned to the reference
    tokens just before and just after target_span; if no value parses from the window it is widened by one token on
    each side, at most twice; an empty window fails;
(d) only the window is parsed, with the v1 category parser, and compared with the item value under the v1 equality
    rules plus the corrections of 12.3(d). Names and domain_terms keep the Amendment 9 rule (v1 as is).

Reading choices that 12.3 leaves open are marked "CHOICE" below so a reviewer can find them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import re
import unicodedata

from sfbench.items.schema import Item
from sfbench.normalize import parser as v1

SCORER_VERSION = "2.0.0"
SCORER_NAME = "sfbench scorer"

_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
          "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
          "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
         "ninety": 90}
_SCALES = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12}
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
             "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
             "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
             "twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50, "sixtieth": 60, "seventieth": 70,
             "eightieth": 80, "ninetieth": 90}
_NUMBER_WORDS = set(_UNITS) | set(_TENS) | set(_SCALES) | set(_ORDINALS) | {"hundred"}
_TOKEN_RE = re.compile(
    r"us\$|c\$|a\$|[$€£₹¥]|%|"
    r"\d+(?:[.:/]\d+)*(?:st|nd|rd|th)?(?![a-z0-9])|[a-z0-9]+")
_SCALE_WORDS = set(_SCALES)
_ORDINAL_SUFFIX = re.compile(r"^(\d+)(?:st|nd|rd|th)$")
_ALL_NUMERIC_DATE = re.compile(r"^\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}$")
_NUMBER_TOKEN = re.compile(r"^\d+(?:\.\d+)?$")
_MERIDIEM = {"am", "pm"}


def _suffix(number: int) -> str:
    if 10 <= number % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")


# ---------------------------------------------------------------- (a) tokens ---------------------------------

def _raw_tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = text.replace("'", "").replace("’", "")
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)  # thousands separators inside numbers
    out = []
    for token in _TOKEN_RE.findall(text):
        if token == "%":
            token = "percent"
        glued = re.fullmatch(r"(\d+(?:[.:]\d+)?)(am|pm)", token)
        if glued:
            out.extend(glued.groups())
        else:
            out.append(token)
    merged: list[str] = []
    for token in out:  # "p", "m" (from "p.m.") become "pm"
        if token == "m" and merged and merged[-1] in {"a", "p"}:
            merged[-1] = merged[-1] + "m"
        else:
            merged.append(token)
    return merged


@dataclass
class _Phrase:
    value: int
    ordinal: bool = False
    padded: bool = False  # "oh five" -> "05"
    groups_only: bool = False  # built from teen/tens words only (year-pairing candidate)
    trailing_scale: str | None = None  # "five" + "million" kept as "5" "million"
    mantissa: int = 0


def _parse_run(words: list[str]) -> list["_Phrase | str"]:
    """Split a run of number words into cardinal/ordinal phrases and parse each. A word that cannot be part of
    a number here (a scale word with no number before it, a stray 'and') is kept as a literal token."""
    phrases: list[_Phrase | str] = []
    i = 0
    while i < len(words):
        word = words[i]
        if word == "oh":
            if i + 1 < len(words) and words[i + 1] in _UNITS and 1 <= _UNITS[words[i + 1]] <= 9:
                phrases.append(_Phrase(_UNITS[words[i + 1]], padded=True, groups_only=True))
                i += 2
                continue
            phrases.append(word)
            i += 1
            continue
        total = current = 0
        last = None
        ordinal = False
        used_scale = used_hundred = False
        only_small = True
        j = i
        while j < len(words):
            w = words[j]
            if w == "and":
                if last in {"hundred", "scale"} and j + 1 < len(words) and words[j + 1] in _NUMBER_WORDS:
                    j += 1
                    continue
                break
            if w in _UNITS:
                value = _UNITS[w]
                if value == 0:
                    if last is not None:
                        break
                    current, last = 0, "unit"
                elif value < 10:
                    if last not in {None, "tens", "hundred", "scale"}:
                        break
                    current += value
                    last = "unit"
                else:
                    if last not in {None, "hundred", "scale"}:
                        break
                    current += value
                    last = "teen"
            elif w in _TENS:
                if last not in {None, "hundred", "scale"}:
                    break
                current += _TENS[w]
                last = "tens"
            elif w == "hundred":
                if last not in {"unit", "teen"} or current == 0:
                    if last is None:
                        current, last, used_hundred, only_small = 100, "hundred", True, False
                        j += 1
                        continue
                    break
                current *= 100
                last, used_hundred, only_small = "hundred", True, False
            elif w in _SCALES:
                if last not in {"unit", "teen", "tens", "hundred"} or current == 0:
                    break
                total += current * _SCALES[w]
                current = 0
                last, used_scale, only_small = "scale", True, False
            elif w in _ORDINALS:
                value = _ORDINALS[w]
                if last == "tens" and value < 10:
                    current += value
                elif last in {None, "hundred", "scale"}:
                    current += value
                else:
                    break
                last, ordinal = "ord", True
                j += 1
                break
            else:
                break
            j += 1
        if j == i:  # nothing consumed: keep the word as it is
            phrases.append(word)
            i += 1
            continue
        phrase = _Phrase(total + current, ordinal=ordinal,
                         groups_only=only_small and not ordinal and not used_scale and not used_hundred)
        consumed = words[i:j]
        # CHOICE: "<1..999> <scale>" stays as digits plus the scale word ("five million" -> "5", "million") so that a
        # reference written "5 million" lines up token for token; any other scale phrase is merged to one number.
        if (consumed and consumed[-1] in _SCALE_WORDS and not ordinal and last == "scale"
                and sum(1 for w in consumed if w in _SCALE_WORDS) == 1 and total + current == total
                and total % _SCALES[consumed[-1]] == 0):
            phrase.trailing_scale = consumed[-1]
            phrase.mantissa = total // _SCALES[consumed[-1]]
        phrases.append(phrase)
        i = j
    return phrases


def _phrases_to_tokens(phrases: list["_Phrase | str"], next_token: str | None) -> list[str]:
    out: list[str] = []
    k = 0
    while k < len(phrases):
        p = phrases[k]
        if isinstance(p, str):
            out.append(p)
            k += 1
            continue
        nxt = phrases[k + 1] if k + 1 < len(phrases) else None
        if isinstance(nxt, str):
            nxt = None
        # year forms: "eighteen forty four" -> 1844, "nineteen oh five" -> 1905, "twenty twenty" -> 2020
        if (nxt is not None and p.groups_only and not p.padded and 10 <= p.value <= 29 and nxt.groups_only
                and (nxt.padded or 10 <= nxt.value <= 99) and next_token not in _MERIDIEM):
            out.append(f"{p.value}{nxt.value:02d}")
            k += 2
            continue
        if p.padded:
            out.append(f"{p.value:02d}")
        elif p.trailing_scale:
            out.extend([str(p.mantissa), p.trailing_scale])
        elif p.ordinal:
            out.append(f"{p.value}{_suffix(p.value)}")
        else:
            out.append(str(p.value))
        k += 1
    return out


def _convert_spoken(tokens: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        starts_run = token in _NUMBER_WORDS or (token == "oh" and i + 1 < len(tokens) and tokens[i + 1] in _UNITS)
        if not starts_run:
            out.append(token)
            i += 1
            continue
        j = i
        run: list[str] = []
        while j < len(tokens):
            t = tokens[j]
            if t in _NUMBER_WORDS or t == "oh":
                run.append(t)
                j += 1
            elif (t == "and" and run and run[-1] in {"hundred", "thousand", "million", "billion", "trillion"}
                  and j + 1 < len(tokens) and tokens[j + 1] in _NUMBER_WORDS):
                run.append(t)
                j += 1
            else:
                break
        out.extend(_phrases_to_tokens(_parse_run(run), tokens[j] if j < len(tokens) else None))
        i = j
    # "three point one four" -> "3.14"
    merged: list[str] = []
    i = 0
    while i < len(out):
        if (out[i] == "point" and merged and _NUMBER_TOKEN.match(merged[-1]) and "." not in merged[-1]
                and i + 1 < len(out) and re.fullmatch(r"\d", out[i + 1])):
            digits = ""
            i += 1
            while i < len(out) and re.fullmatch(r"\d", out[i]):
                digits += out[i]
                i += 1
            merged[-1] = merged[-1] + "." + digits
            continue
        merged.append(out[i])
        i += 1
    return merged


def tokenize(text: str) -> list[str]:
    """Amendment 12.3(a): lowercase tokens, punctuation dropped, spoken numbers as digits."""
    return _convert_spoken(_raw_tokens(text))


# ---------------------------------------------------------------- (b) alignment -----------------------------

def align(reference: list[str], hypothesis: list[str]) -> list[tuple[int | None, int | None]]:
    """Minimum edit distance alignment (substitution, insertion, deletion all cost 1).

    Ties prefer a diagonal step, then a deletion of a reference token, then an insertion of a transcript token."""
    n, m = len(reference), len(hypothesis)
    cost = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        cost[i][0] = i
    for j in range(1, m + 1):
        cost[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            diag = cost[i - 1][j - 1] + (0 if reference[i - 1] == hypothesis[j - 1] else 1)
            cost[i][j] = min(diag, cost[i - 1][j] + 1, cost[i][j - 1] + 1)
    pairs: list[tuple[int | None, int | None]] = []
    i, j = n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and cost[i][j] == cost[i - 1][j - 1] + (0 if reference[i - 1] == hypothesis[j - 1] else 1):
            pairs.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i > 0 and cost[i][j] == cost[i - 1][j] + 1:
            pairs.append((i - 1, None))
            i -= 1
        else:
            pairs.append((None, j - 1))
            j -= 1
    pairs.reverse()
    return pairs


# ---------------------------------------------------------------- (c) window --------------------------------

def _merge_scales(tokens: list[str]) -> list[str]:
    """Currency only: "5 million" and "700 thousand" become one number token, so a written 5,000,000 lines up."""
    out: list[str] = []
    i = 0
    while i < len(tokens):
        if _NUMBER_TOKEN.match(tokens[i]) and i + 1 < len(tokens) and tokens[i + 1] in _SCALE_WORDS:
            value = Decimal(tokens[i]) * _SCALES[tokens[i + 1]]
            out.append(str(int(value)) if value == value.to_integral_value() else str(value))
            i += 2
            continue
        out.append(tokens[i])
        i += 1
    return out


def _tokens_for(text: str, item: Item) -> list[str]:
    tokens = tokenize(text)
    return _merge_scales(tokens) if item.category == "currency" else tokens


def _reference_tokens(item: Item) -> tuple[list[str], int, int]:
    start = item.written.find(item.target_span)
    before, target, after = item.written[:start], item.target_span, item.written[start + len(item.target_span):]
    head, mid, tail = _tokens_for(before, item), _tokens_for(target, item), _tokens_for(after, item)
    return head + mid + tail, len(head), len(head) + len(mid)


def window_bounds(pairs: list[tuple[int | None, int | None]], ref_start: int, ref_end: int, hyp_len: int) -> tuple[int, int]:
    """Transcript span between the transcript tokens aligned to the reference tokens before and after the target."""
    left = -1
    right = hyp_len
    for i, j in pairs:
        if i is not None and j is not None and i < ref_start:
            left = j
        if i is not None and j is not None and i >= ref_end:
            right = j
            break
    return left + 1, right


# ---------------------------------------------------------------- (d) category parsing -----------------------

def _time_of(value: str) -> str | None:
    """Canonical HH:MM (24 hour) of an item value such as '13:30', '01:30 PM' or '09:00 AM'."""
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*(AM|PM)?\s*", value, re.I)
    if not match:
        return None
    hour, minute, meridiem = int(match.group(1)), int(match.group(2)), (match.group(3) or "").upper()
    if meridiem == "PM" and hour != 12:
        hour += 12
    elif meridiem == "AM" and hour == 12:
        hour = 0
    return f"{hour:02d}:{minute:02d}" if hour < 24 and minute < 60 else None


def _numeric_values(window: list[str]) -> list[Decimal] | None:
    """Numbers in the window, a scale word after a number multiplying it. None when there is no number."""
    values: list[Decimal] = []
    i = 0
    while i < len(window):
        token = window[i]
        ordinal = _ORDINAL_SUFFIX.match(token)
        if ordinal or _NUMBER_TOKEN.match(token):
            value = Decimal(ordinal.group(1) if ordinal else token)
            if i + 1 < len(window) and window[i + 1] in _SCALE_WORDS:
                value *= _SCALES[window[i + 1]]
                i += 1
            values.append(value)
        i += 1
    return values or None


@dataclass
class Detail:
    verdict: bool
    reason: str
    window: list[str] = field(default_factory=list)
    widened: int = 0
    parsed: str | None = None


def _compare(item: Item, window: list[str]) -> tuple[str, bool | None, str | None]:
    """Parse the window; return (status, verdict, parsed). status 'none' means nothing parsed (widen)."""
    category = item.category
    if category == "numbers":
        values = _numeric_values(window)
        if values is None:
            return "none", None, None
        if len({v for v in values}) > 1:
            return "ambiguous", False, ", ".join(str(v) for v in values)
        if re.search(r"(?:st|nd|rd|th)$", item.target_span.strip(), re.I) and not any(
                _ORDINAL_SUFFIX.match(t) for t in window):
            return "ok", False, f"{values[0]} (ordinal form required)"
        try:
            return "ok", values[0] == Decimal(item.value.replace(",", "")), str(values[0])
        except InvalidOperation:
            return "ok", False, str(values[0])
    if category == "dates_times":
        tokens = list(window)
        for k, token in enumerate(tokens):  # "1.30 pm" -> "1:30 pm"
            if re.fullmatch(r"\d{1,2}\.\d{2}", token) and k + 1 < len(tokens) and tokens[k + 1] in _MERIDIEM:
                tokens[k] = token.replace(".", ":")
        text = " ".join(tokens)
        expected_time = _time_of(item.value)
        if _ALL_NUMERIC_DATE.match(item.target_span.strip()):
            expected_fields = [int(x) for x in re.findall(r"\d+", item.target_span)]
            fields = [int(x) for x in re.findall(r"\d+", " ".join(window))]
            if fields[:len(expected_fields)] == expected_fields and len(fields) == len(expected_fields):
                return "ok", True, "numeric fields " + "/".join(map(str, fields))
        parsed = v1.normalize_transcript(text, item)
        if parsed is None:
            return "none", None, None
        if expected_time is not None:
            if re.search(r"\b(?:am|pm)\b", item.target_span, re.I) and not any(t in _MERIDIEM for t in tokens):
                return "ok", False, f"{parsed} (am/pm required)"
            return "ok", _time_of(parsed) == expected_time, parsed
        return "ok", parsed == item.value, parsed
    if category == "currency":
        text = " ".join("rupees" if t == "rs" else t for t in window)
        parsed = v1.normalize_transcript(text, item)
        candidates = [parsed] + v1._currency_values_in_transcript(text)
        if parsed is None and not any(candidates[1:]):
            return "none", None, None
        ok = any(v1._currency_matches(c, item.value) for c in candidates if c)
        return "ok", ok, parsed
    if category == "phone_id_acronym":
        text = " ".join(window)
        parsed = v1.normalize_transcript(text, item)
        if parsed is None:
            return "none", None, None
        if " ext " in item.value.casefold() or item.target_span.lstrip().startswith("+"):
            return "ok", v1._phone_equal(parsed, item.value), parsed
        code = lambda value: re.sub(r"[^A-Z0-9&]", "", re.sub(r"\band\b", "&", value, flags=re.I).upper())
        return "ok", code(parsed) == code(item.value), parsed
    return "none", None, None


def score_v2_detail(transcript: str, item: Item) -> Detail:
    if item.category in {"names", "domain_terms"}:
        ok = bool(v1.score_transcript(transcript, item))
        return Detail(ok, "names/domain_terms: Amendment 9 rule (v1)")
    if not transcript or not transcript.strip():
        return Detail(False, "empty transcript")
    reference, ref_start, ref_end = _reference_tokens(item)
    if ref_end <= ref_start:
        return Detail(False, "target_span has no tokens")
    hypothesis = _tokens_for(transcript, item)
    pairs = align(reference, hypothesis)
    start, end = window_bounds(pairs, ref_start, ref_end, len(hypothesis))
    window = hypothesis[start:end]
    if not window:
        return Detail(False, "empty window", window)
    for widened in range(3):
        lo, hi = max(0, start - widened), min(len(hypothesis), end + widened)
        current = hypothesis[lo:hi]
        status, verdict, parsed = _compare(item, current)
        if status == "none":
            continue
        return Detail(bool(verdict), "parsed value matches" if verdict else "parsed value differs", current,
                      widened, parsed)
    return Detail(False, "no value parsed from the window after widening", window, 2)


def score_v2(transcript: str, item: Item) -> bool:
    """True when the target value is present in the transcript window under Amendment 12.3."""
    return score_v2_detail(transcript, item).verdict
