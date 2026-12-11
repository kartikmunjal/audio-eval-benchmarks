"""Written-form labels for Wikipedia natural-split examples.

This module deliberately does not import or call the transcript normalizer. It
parses only the literal target span in an article sentence.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import re

MONTHS = {
    name.casefold(): index for index, name in enumerate(
        ("January", "February", "March", "April", "May", "June", "July", "August",
         "September", "October", "November", "December"), start=1
    )
}
MONTH_PATTERN = "|".join(MONTHS)
CURRENCY_SYMBOLS = {"$": "USD", "US$": "USD", "C$": "CAD", "A$": "AUD",
                    "£": "GBP", "€": "EUR", "¥": "JPY", "₹": "INR"}
PHONE_RE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-][2-9]\d{2}[ .-]\d{4}(?!\w)")
ID_RE = re.compile(r"\b[A-Z]{1,6}[- ]?\d{2,8}(?:-[A-Z0-9]{1,6})?\b")
ACRONYM_RE = re.compile(r"\b[A-Z]{2,6}\b")
CURRENCY_RE = re.compile(
    r"(?<!\w)(?:(?:US\$|[$£€¥₹])\s*\d[\d,]*(?:\.\d{1,2})?|"
    r"(?:C\$|A\$)\s*\d[\d,]*(?:\.\d{1,2})?|"
    r"\d[\d,]*(?:\.\d{1,2})?\s*(?:USD|EUR|GBP|JPY|INR|CAD|AUD)|"
    r"(?:USD|EUR|GBP|JPY|INR|CAD|AUD)\s*\d[\d,]*(?:\.\d{1,2})?)(?!\w)", re.I
)
DATE_RE = re.compile(
    rf"\b(?:({MONTH_PATTERN})\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}}|"
    rf"\d{{1,2}}\s+({MONTH_PATTERN})\s+\d{{4}}|"
    r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|"
    r"(?:[01]?\d|2[0-3]):[0-5]\d\s*(?:a\.?m\.?|p\.?m\.?)?)\b", re.I
)
NUMBER_RE = re.compile(r"(?<![\w/])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:st|nd|rd|th)?(?!\w)", re.I)


def sentence_texts(text: str) -> list[str]:
    """Split cleaned article text into conservative sentence candidates."""
    normalized = re.sub(r"\s+", " ", text).strip()
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", normalized) if part.strip()]


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w]+(?:['’][\w]+)*\b", text, flags=re.UNICODE))


def _number_words(value: int) -> str:
    small = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
             "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
             "seventeen", "eighteen", "nineteen")
    tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
    if value < 20:
        return small[value]
    if value < 100:
        return tens[value // 10] + ("-" + small[value % 10] if value % 10 else "")
    if value < 1000:
        return small[value // 100] + " hundred" + (" " + _number_words(value % 100) if value % 100 else "")
    for scale, name in ((10**9, "billion"), (10**6, "million"), (1000, "thousand")):
        if value >= scale:
            quotient, remainder = divmod(value, scale)
            return _number_words(quotient) + " " + name + (" " + _number_words(remainder) if remainder else "")
    raise ValueError("number is out of supported range")


def _number_spoken(raw: str) -> str:
    cleaned = re.sub(r"(?i)(st|nd|rd|th)$", "", raw.replace(",", ""))
    if "." in cleaned:
        integer, fraction = cleaned.split(".", 1)
        return _number_words(int(integer)) + " point " + " ".join(_number_words(int(char)) for char in fraction)
    return _number_words(int(cleaned))


def _date_value(raw: str) -> tuple[str, str] | None:
    value = raw.strip().rstrip(",")
    try:
        parsed = date.fromisoformat(value)
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    except ValueError:
        pass
    match = re.fullmatch(rf"({MONTH_PATTERN})\s+(\d{{1,2}})(?:st|nd|rd|th)?[,]?\s+(\d{{4}})", value, re.I)
    if match:
        month, day, year = match.groups()
        parsed = date(int(year), MONTHS[month.casefold()], int(day))
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    match = re.fullmatch(rf"(\d{{1,2}})\s+({MONTH_PATTERN})\s+(\d{{4}})", value, re.I)
    if match:
        day, month, year = match.groups()
        parsed = date(int(year), MONTHS[month.casefold()], int(day))
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if match:
        month, day, year = map(int, match.groups())
        parsed = date(year, month, day)
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    match = re.fullmatch(r"((?:[01]?\d|2[0-3]):[0-5]\d)\s*(a\.?m\.?|p\.?m\.?)?", value, re.I)
    if match:
        clock, meridiem = match.groups()
        hour, minute = map(int, clock.split(":"))
        suffix = (" am" if meridiem.casefold().startswith("a") else " pm") if meridiem else ""
        return f"{hour:02d}:{minute:02d}{suffix.upper()}", _number_words(hour) + (" oh " if minute < 10 else " ") + _number_words(minute) + suffix
    return None


def parse_natural_target(category: str, target: str) -> tuple[str, list[str]] | None:
    """Return canonical written value and speech forms for a literal span."""
    if category == "numbers":
        raw = target.strip()
        numeric = re.sub(r"(?i)(st|nd|rd|th)$", "", raw.replace(",", ""))
        try:
            value = format(Decimal(numeric).normalize(), "f")
        except InvalidOperation:
            return None
        if "." not in value:
            value = value.removesuffix(".0")
        return value, [_number_spoken(raw)]
    if category == "dates_times":
        parsed = _date_value(target)
        return (parsed[0], [parsed[1]]) if parsed else None
    if category == "currency":
        raw = target.strip()
        symbol = next((symbol for symbol in sorted(CURRENCY_SYMBOLS, key=len, reverse=True)
                       if raw.upper().startswith(symbol.upper())), None)
        if symbol:
            code = CURRENCY_SYMBOLS[symbol]
            amount_text = raw[len(symbol):].strip()
        else:
            match = re.fullmatch(r"([\d,]+(?:\.\d{1,2})?)\s*([A-Z]{3})|([A-Z]{3})\s*([\d,]+(?:\.\d{1,2})?)", raw, re.I)
            if not match:
                return None
            amount_text, code = (match.group(1), match.group(2)) if match.group(1) else (match.group(4), match.group(3))
            code = code.upper()
        try:
            amount = Decimal(amount_text.replace(",", ""))
        except InvalidOperation:
            return None
        amount_string = format(amount, ".2f" if amount.as_tuple().exponent < 0 else "f")
        unit = {"USD": "dollars", "EUR": "euros", "GBP": "pounds", "JPY": "yen",
                "INR": "rupees", "CAD": "Canadian dollars", "AUD": "Australian dollars"}.get(code, code)
        major = int(amount)
        spoken = _number_words(major) + " " + unit
        minor = int((amount - major) * 100)
        if minor:
            spoken += " and " + _number_words(minor) + " cents"
        return f"{amount_string} {code}", [spoken]
    if category == "phone_id_acronym":
        compact = re.sub(r"[^A-Za-z0-9]", "", target).upper()
        if not compact:
            return None
        letter_names = {"A":"ay", "B":"bee", "C":"see", "D":"dee", "E":"ee", "F":"eff", "G":"gee",
                        "H":"aitch", "I":"eye", "J":"jay", "K":"kay", "L":"ell", "M":"em", "N":"en",
                        "O":"oh", "P":"pee", "Q":"cue", "R":"ar", "S":"ess", "T":"tee", "U":"you",
                        "V":"vee", "W":"double you", "X":"ex", "Y":"why", "Z":"zee"}
        spoken = " ".join(letter_names[char] if char.isalpha() else _number_words(int(char)) for char in compact)
        return compact, [spoken]
    return None


def numeric_targets(sentence: str) -> dict[str, list[str]]:
    """Find unambiguous spans in four numeric-like categories."""
    result: dict[str, list[str]] = {key: [] for key in ("numbers", "dates_times", "currency", "phone_id_acronym")}
    occupied: list[tuple[int, int]] = []
    for pattern in (PHONE_RE, ID_RE, CURRENCY_RE, DATE_RE):
        for match in pattern.finditer(sentence):
            if any(match.start() < end and start < match.end() for start, end in occupied):
                continue
            if pattern is PHONE_RE or pattern is ID_RE:
                category = "phone_id_acronym"
            elif pattern is CURRENCY_RE:
                category = "currency"
            else:
                category = "dates_times"
            result[category].append(match.group())
            occupied.append(match.span())
    for match in ACRONYM_RE.finditer(sentence):
        if not any(match.start() < end and start < match.end() for start, end in occupied):
            result["phone_id_acronym"].append(match.group())
            occupied.append(match.span())
    for match in NUMBER_RE.finditer(sentence):
        if not any(match.start() < end and start < match.end() for start, end in occupied):
            result["numbers"].append(match.group())
            occupied.append(match.span())
    return result
