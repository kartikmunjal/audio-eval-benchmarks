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
SCALE_PATTERN = r"(?:thousand|million|billion|m|bn)"
CURRENCY_AMOUNT_PATTERN = r"\d[\d,]*(?:\.\d{1,2})?"
ISO_CURRENCY_PATTERN = r"(?:USD|EUR|GBP|JPY|INR|CAD|AUD)"
PHONE_RE = re.compile(r"(?<![\w-])(?:\+?1[ .-]?)?\(?[2-9]\d{2}\)?[ .-][2-9]\d{2}[ .-]\d{4}(?![\w-])")
ID_RE = re.compile(r"(?<![\w-])[A-Z]{1,6}(?:-\d{2,8}| \d{2,8})(?:-[A-Z0-9]{1,6})?(?![\w-])")
ACRONYM_RE = re.compile(r"(?<![\w-])[A-Z]{2,6}(?![\w-])")
RAW_ACRONYM_RE = re.compile(r"\b[A-Z]{2,6}\b")
CURRENCY_RE = re.compile(
    rf"(?<!\w)(?:(?:US\$|C\$|A\$|[$£€¥₹])\s*{CURRENCY_AMOUNT_PATTERN}"
    rf"(?:\s*{SCALE_PATTERN})?|{ISO_CURRENCY_PATTERN}\s*{CURRENCY_AMOUNT_PATTERN}"
    rf"(?:\s*{SCALE_PATTERN})?|{CURRENCY_AMOUNT_PATTERN}(?:\s*{SCALE_PATTERN})?"
    rf"\s*{ISO_CURRENCY_PATTERN})(?!\w)", re.I
)
DATE_RE = re.compile(
    rf"\b(?:({MONTH_PATTERN})\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}}|"
    rf"\d{{1,2}}\s+({MONTH_PATTERN})\s+\d{{4}}|"
    r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|"
    r"(?:[01]?\d|2[0-3]):[0-5]\d\s*(?:a\.?m\.?|p\.?m\.?)?)\b", re.I
)
NUMBER_RE = re.compile(r"(?<![\w/])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:st|nd|rd|th)?(?!\w)", re.I)
DATE_FRAGMENT_RE = re.compile(
    rf"(?<!\w)(?:({MONTH_PATTERN})\s+\d{{1,4}}(?:st|nd|rd|th)?|"
    rf"\d{{1,2}}\s+({MONTH_PATTERN}))(?!\w)", re.I
)
PRE_DECIMAL_CURRENCY_RE = re.compile(r"(?<!\w)(?:US\$|C\$|A\$|[$£€¥₹])\s*\d[\d,]*\s+\d+\s*[sdpc]\b", re.I)
ROMAN_NUMERAL_RE = re.compile(r"(?i)^(?=.+)(?:M{0,4}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3}))$")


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


def _roman_numeral(token: str) -> bool:
    return len(token) > 1 and ROMAN_NUMERAL_RE.fullmatch(token) is not None


def _year_number(raw: str) -> bool:
    cleaned = re.sub(r"(?i)(st|nd|rd|th)$", "", raw.replace(",", ""))
    return cleaned.isdigit() and len(cleaned) == 4 and 1000 <= int(cleaned) <= 2099


def _model_or_product_number(sentence: str, start: int) -> bool:
    prefix = sentence[:start]
    previous = re.search(r"([A-Za-z][A-Za-z0-9'’.-]*)\s*$", prefix)
    if not previous:
        return False
    token = previous.group(1)
    # Sentence-initial function words do not turn the following number into a
    # product identifier; proper names and camel-case products do.
    before_token = prefix[:previous.start(1)].strip(" \t\"'([{:;")
    sentence_initial = not before_token
    if sentence_initial and token.casefold() in {"the", "a", "an", "in", "on", "at", "by", "from", "to", "for"}:
        return False
    return any(char.isupper() for char in token[1:]) or token[0].isupper()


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
        try:
            parsed = date(int(year), MONTHS[month.casefold()], int(day))
        except ValueError:
            return None
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    match = re.fullmatch(rf"(\d{{1,2}})\s+({MONTH_PATTERN})\s+(\d{{4}})", value, re.I)
    if match:
        day, month, year = match.groups()
        try:
            parsed = date(int(year), MONTHS[month.casefold()], int(day))
        except ValueError:
            return None
        return parsed.isoformat(), f"{parsed.strftime('%B')} {_number_words(parsed.day)} {_number_words(parsed.year)}"
    match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", value)
    if match:
        month, day, year = map(int, match.groups())
        try:
            parsed = date(year, month, day)
        except ValueError:
            return None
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
            match = re.fullmatch(rf"({CURRENCY_AMOUNT_PATTERN})(?:\s*({SCALE_PATTERN}))?\s*({ISO_CURRENCY_PATTERN})|"
                                 rf"({ISO_CURRENCY_PATTERN})\s*({CURRENCY_AMOUNT_PATTERN})(?:\s*({SCALE_PATTERN}))?", raw, re.I)
            if not match:
                return None
            if match.group(1):
                amount_text, scale, code = match.group(1), match.group(2), match.group(3)
            else:
                code, amount_text, scale = match.group(4), match.group(5), match.group(6)
            code = code.upper()
        if symbol:
            scale_match = re.search(rf"\s*({SCALE_PATTERN})$", amount_text, re.I)
            scale = scale_match.group(1) if scale_match else None
            if scale_match:
                amount_text = amount_text[:scale_match.start()].strip()
        try:
            amount = Decimal(amount_text.replace(",", ""))
        except InvalidOperation:
            return None
        factor = {"thousand": Decimal(10**3), "million": Decimal(10**6), "m": Decimal(10**6),
                  "billion": Decimal(10**9), "bn": Decimal(10**9)}.get(scale.casefold(), Decimal(1)) if scale else Decimal(1)
        amount *= factor
        amount_string = (format(amount.normalize(), "f") if scale else
                         format(amount, ".2f" if amount.as_tuple().exponent < 0 else "f"))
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
    """Find spans that pass Amendment 6 date, product, and acronym rules."""
    return numeric_targets_with_stats(sentence)[0]


def numeric_targets_with_stats(sentence: str) -> tuple[dict[str, list[str]], dict[str, dict[str, int]]]:
    """Return retained spans plus per-category raw/exclusion counts for the funnel."""
    result: dict[str, list[str]] = {key: [] for key in ("numbers", "dates_times", "currency", "phone_id_acronym")}
    stats = {key: {"raw": 0, "excluded": 0} for key in result}
    occupied: list[tuple[int, int]] = []
    date_fragments = [match.span() for match in DATE_FRAGMENT_RE.finditer(sentence)]
    predecimal = [match.span() for match in PRE_DECIMAL_CURRENCY_RE.finditer(sentence)]
    occupied.extend(predecimal)
    for pattern in (PHONE_RE, ID_RE, CURRENCY_RE, DATE_RE):
        category = ("phone_id_acronym" if pattern in (PHONE_RE, ID_RE) else
                    "currency" if pattern is CURRENCY_RE else "dates_times")
        for match in pattern.finditer(sentence):
            stats[category]["raw"] += 1
            if pattern is CURRENCY_RE and any(match.start() < end and start < match.end() for start, end in predecimal):
                stats[category]["excluded"] += 1
                continue
            if any(match.start() < end and start < match.end() for start, end in occupied):
                stats[category]["excluded"] += 1
                continue
            result[category].append(match.group())
            occupied.append(match.span())
    for match in RAW_ACRONYM_RE.finditer(sentence):
        stats["phone_id_acronym"]["raw"] += 1
        if not ACRONYM_RE.fullmatch(sentence[match.start():match.end()]) or (
                match.start() > 0 and sentence[match.start() - 1] == "-") or (
                match.end() < len(sentence) and sentence[match.end()] == "-"):
            stats["phone_id_acronym"]["excluded"] += 1
            continue
        if _roman_numeral(match.group()) or any(match.start() < end and start < match.end() for start, end in occupied):
            stats["phone_id_acronym"]["excluded"] += 1
            continue
        result["phone_id_acronym"].append(match.group())
        occupied.append(match.span())
    for match in NUMBER_RE.finditer(sentence):
        stats["numbers"]["raw"] += 1
        in_date_fragment = any(match.start() < end and start < match.end() for start, end in date_fragments)
        in_predecimal = any(match.start() < end and start < match.end() for start, end in predecimal)
        if (_year_number(match.group()) or in_date_fragment or in_predecimal or
                _model_or_product_number(sentence, match.start())):
            stats["numbers"]["excluded"] += 1
            continue
        if not any(match.start() < end and start < match.end() for start, end in occupied):
            result["numbers"].append(match.group())
            occupied.append(match.span())
        else:
            stats["numbers"]["excluded"] += 1
    return result, stats
