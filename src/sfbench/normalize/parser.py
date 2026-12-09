"""Category-aware parsing for speech-recognition transcripts."""

from __future__ import annotations

import re
import unicodedata

from sfbench.items.schema import Item

_SMALL = {
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}
_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
    "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11,
    "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
    "twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50,
    "sixtieth": 60, "seventieth": 70, "eightieth": 80, "ninetieth": 90,
    "hundredth": 100, "thousandth": 1000,
}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 1_000_000,
           "billion": 1_000_000_000, "trillion": 1_000_000_000_000}
_MONTHS = {name.casefold(): index for index, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), start=1)}
_MONTHS.update({name[:3]: value for name, value in tuple(_MONTHS.items())})
_CURRENCY_CODES = {
    "cad": ("CAD", {"canadian", "c$"}),
    "aud": ("AUD", {"australian", "a$"}),
    "usd": ("USD", {"dollar", "dollars", "buck", "bucks", "cent", "cents", "$"}),
    "eur": ("EUR", {"euro", "euros", "cent", "cents", "€"}),
    "gbp": ("GBP", {"pound", "pounds", "penny", "pence", "sterling", "£"}),
    "inr": ("INR", {"rupee", "rupees", "paisa", "paise", "₹"}),
    "chf": ("CHF", {"chf", "franc", "francs", "rappen"}),
    "jpy": ("JPY", {"yen", "¥"}),
}
_WORD_ACRONYMS = {
    "nassa": "NASA", "naytoh": "NATO", "younesskoh": "UNESCO", "ohpeck": "OPEC",
    "aids": "AIDS", "layzer": "LASER", "raydar": "RADAR", "skoobuh": "SCUBA",
    "sohnar": "SONAR", "capchuh": "CAPTCHA", "pin": "PIN", "mime": "MIME",
    "sawlt": "SALT", "tayzer": "TASER", "gif": "GIF", "jaypeg": "JPEG",
    "younihsef": "UNICEF", "ayarp": "AARP", "sarz": "SARS", "merz": "MERS",
}


def _tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text).casefold()
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.replace("'", " ")
    normalized = re.sub(r"(?<=\d)[,](?=\d)", "", normalized)
    return re.findall(r"[a-z]+|\d+(?:[.,]\d+)*|[+-]", normalized)


def entity_key(text: str) -> str:
    """Case- and punctuation-insensitive key for names and terms."""
    normalized = unicodedata.normalize("NFKD", text).casefold()
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return "".join(ch for ch in normalized if ch.isalnum())


def _integer_from_tokens(tokens: list[str]) -> int | None:
    total = 0
    current = 0
    saw_number = False
    for token in tokens:
        if token in {"and", "a", "an", "the", "oh"}:
            if token == "oh":
                current += 0
                saw_number = True
            continue
        if token in _ORDINALS:
            current += _ORDINALS[token]
            saw_number = True
        elif token in _SMALL:
            current += _SMALL[token]
            saw_number = True
        elif token in _TENS:
            current += _TENS[token]
            saw_number = True
        elif token in _SCALES:
            scale = _SCALES[token]
            if scale == 100:
                current = max(1, current) * 100
            else:
                total += max(1, current) * scale
                current = 0
            saw_number = True
        elif re.fullmatch(r"\d+(?:st|nd|rd|th)?", token):
            current += int(re.sub(r"(?:st|nd|rd|th)$", "", token))
            saw_number = True
        elif token.isdigit():
            current += int(token)
            saw_number = True
    return total + current if saw_number else None


def _decimal_digits(tokens: list[str]) -> str | None:
    digits: list[str] = []
    for token in tokens:
        if token in {"and", "point", "decimal"}:
            continue
        if token in _SMALL and _SMALL[token] < 10:
            digits.append(str(_SMALL[token]))
        elif token in _TENS:
            digits.append(f"{_TENS[token]:02d}")
        elif token in _ORDINALS and _ORDINALS[token] < 10:
            digits.append(str(_ORDINALS[token]))
        elif token.isdigit():
            digits.append(token)
        else:
            return None
    return "".join(digits) or None


def _number_value(text: str) -> str | None:
    direct_decimal = re.search(r"(?<!\w)(\d[\d,]*\.\d+)(?!\w)", text)
    if direct_decimal:
        return direct_decimal.group(1).replace(",", "")
    tokens = _tokens(text)
    if "point" in tokens or "decimal" in tokens:
        separator = "point" if "point" in tokens else "decimal"
        split_at = tokens.index(separator)
        whole = _integer_from_tokens(tokens[:split_at])
        fraction = _decimal_digits(tokens[split_at + 1:])
        if whole is not None and fraction:
            return f"{whole}.{fraction}"
    value = _integer_from_tokens(tokens)
    return str(value) if value is not None else None


def _year_from_tokens(tokens: list[str]) -> int | None:
    for token in tokens:
        if re.fullmatch(r"(?:19|20|21)\d{2}", token):
            return int(token)
    tokens = [token for token in tokens if token not in {"and", "the", "of"}]
    if tokens[:1] == ["two"] and len(tokens) > 1 and tokens[1] == "thousand":
        tail = _integer_from_tokens(tokens[2:]) or 0
        return 2000 + tail
    if tokens[:1] == ["twenty"] and len(tokens) > 1:
        tail = _integer_from_tokens(tokens[1:])
        if tail is not None:
            return 2000 + tail
    if tokens[:1] == ["nineteen"] and len(tokens) > 1:
        tail = _integer_from_tokens(tokens[1:])
        if tail is not None:
            return 1900 + tail
    value = _integer_from_tokens(tokens)
    return value if value and 1000 <= value <= 2999 else None


def _ordinal_from_tokens(tokens: list[str]) -> int | None:
    for index, token in enumerate(tokens):
        if token in _ORDINALS:
            return _ORDINALS[token]
        if token in _TENS and index + 1 < len(tokens) and tokens[index + 1] in _ORDINALS:
            unit = _ORDINALS[tokens[index + 1]]
            if 1 <= unit <= 9:
                return _TENS[token] + unit
    return None


def _date_value(text: str, item: Item) -> str | None:
    iso = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text)
    if iso:
        return f"{int(iso.group(1)):04d}-{int(iso.group(2)):02d}-{int(iso.group(3)):02d}"
    numeric = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if numeric:
        first, second, year = map(int, numeric.groups())
        context = item.written.casefold()
        month, day = (second, first) if "uk report" in context else (first, second)
        return f"{year:04d}-{month:02d}-{day:02d}"

    tokens = _tokens(text)
    month_position = next((i for i, token in enumerate(tokens) if token in _MONTHS), None)
    if month_position is None:
        # A time may be written as digits or spoken with "oh" for a zero.
        time_match = re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", text, re.I)
        if time_match:
            hour, minute = int(time_match.group(1)), int(time_match.group(2))
            suffix = (time_match.group(3) or "").casefold()
            if suffix == "pm" and hour != 12:
                hour += 12
            if suffix == "am" and hour == 12:
                hour = 0
            return f"{hour:02d}:{minute:02d}"
        if "am" in tokens or "pm" in tokens or "oh" in tokens or "oclock" in tokens:
            suffix = "pm" if "pm" in tokens else "am" if "am" in tokens else ""
            suffix_pos = tokens.index(suffix) if suffix else len(tokens)
            before = tokens[:suffix_pos]
            if "oh" in before:
                split = before.index("oh")
                hour = _integer_from_tokens(before[:split])
                minute = _integer_from_tokens(before[split + 1:]) or 0
            elif "oclock" in before:
                hour = _integer_from_tokens(before[:before.index("oclock")])
                minute = 0
            else:
                hour = _integer_from_tokens(before)
                minute = 0
            if hour is not None:
                if suffix == "pm" and hour != 12:
                    hour += 12
                if suffix == "am" and hour == 12:
                    hour = 0
                return f"{hour:02d}:{minute:02d}"
        if "oh" in tokens:
            split = tokens.index("oh")
            hour = _integer_from_tokens(tokens[:split])
            minute = _integer_from_tokens(tokens[split + 1:])
            if hour is not None and minute is not None:
                return f"{hour:02d}:{minute:02d}"
        return None

    month = _MONTHS[tokens[month_position]]
    after = tokens[month_position + 1:]
    before = tokens[:month_position]
    day = _ordinal_from_tokens(after)
    if day is None:
        day = next((int(token) for token in after if token.isdigit() and 1 <= int(token) <= 31), None)
    if day is None:
        day = _ordinal_from_tokens(before)
    consumed_day_tokens: set[int] = set()
    for index, token in enumerate(after):
        if token in _ORDINALS:
            consumed_day_tokens.add(index)
            if index > 0 and after[index - 1] in _TENS and _ORDINALS[token] < 10:
                consumed_day_tokens.add(index - 1)
            break
        if token.isdigit() and int(token) == day:
            consumed_day_tokens.add(index)
            break
    year_tokens = [token for index, token in enumerate(after) if index not in consumed_day_tokens]
    year = _year_from_tokens(year_tokens)
    if year is None:
        year = _year_from_tokens(before)
    if day is None or year is None:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def _currency_value(text: str) -> str | None:
    folded = unicodedata.normalize("NFKD", text).casefold()
    code = None
    for key, (candidate, markers) in _CURRENCY_CODES.items():
        if key in folded or any(marker.casefold() in folded for marker in markers):
            code = candidate
            break
    if code is None:
        return None

    numeric = re.search(r"(?<!\w)(\d[\d.,]*)(?!\w)", text)
    if numeric:
        raw = numeric.group(1)
        if "." in raw and "," in raw:
            decimal_sep = "." if raw.rfind(".") > raw.rfind(",") else ","
            whole, fraction = raw.rsplit(decimal_sep, 1)
            major = int(re.sub(r"\D", "", whole))
            minor = int((re.sub(r"\D", "", fraction) + "00")[:2])
        elif "," in raw and len(raw.rsplit(",", 1)[1]) == 2:
            whole, fraction = raw.rsplit(",", 1)
            major = int(re.sub(r"\D", "", whole))
            minor = int(fraction)
        elif "." in raw and len(raw.rsplit(".", 1)[1]) <= 2:
            whole, fraction = raw.rsplit(".", 1)
            major = int(re.sub(r"\D", "", whole))
            minor = int((fraction + "00")[:2])
        else:
            major = int(re.sub(r"\D", "", raw))
            minor = 0
        return str(major) + (f" {code}" if code == "JPY" else f".{minor:02d} {code}")

    tokens = _tokens(text)
    major_markers = {"dollar", "dollars", "euro", "euros", "pound", "pounds", "rupee", "rupees", "franc", "francs", "yen"}
    minor_markers = {"cent", "cents", "penny", "pence", "paisa", "paise", "rappen"}
    major_pos = next((i for i, token in enumerate(tokens) if token in major_markers), None)
    minor_pos = next((i for i, token in enumerate(tokens) if token in minor_markers), None)
    if major_pos is None:
        return None
    major = _integer_from_tokens(tokens[:major_pos])
    minor = _integer_from_tokens(tokens[major_pos + 1:minor_pos] if minor_pos is not None else []) or 0
    if major is None:
        return None
    return str(major) + (f" {code}" if code == "JPY" else f".{minor:02d} {code}")


def _spoken_digits(tokens: list[str]) -> str:
    digits: list[str] = []
    for token in tokens:
        if token.isdigit():
            digits.append(token)
        elif token in _SMALL and _SMALL[token] < 10:
            digits.append(str(_SMALL[token]))
    return "".join(digits)


def _phone_value(text: str) -> str | None:
    ext_match = re.search(r"\b(?:ext\.?|extension)\s*(.*)$", text, re.I)
    base = text[:ext_match.start()] if ext_match else text
    extension = None
    if ext_match:
        ext_text = ext_match.group(1)
        ext_num = re.search(r"\d+", ext_text)
        extension = int(ext_num.group()) if ext_num else _integer_from_tokens(_tokens(ext_text))

    if re.search(r"\+\s*\d", base):
        plus_match = re.search(r"\+\s*([\d\s().-]+)", base)
        digits = re.sub(r"\D", "", plus_match.group(1)) if plus_match else ""
        if digits:
            result = "+" + digits
            return result + (f" ext {extension}" if extension is not None else "")
    tokens = _tokens(base)
    plus = "plus" in tokens
    digits = _spoken_digits(tokens)
    if digits:
        result = ("+" if plus else "") + digits
        return result + (f" ext {extension}" if extension is not None else "")
    return None


def _identifier_value(text: str, item: Item) -> str | None:
    target = item.target_span
    if target.lstrip().startswith("+") or re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", target):
        return _phone_value(text)
    if re.search(r"\d", target) and re.search(r"[A-Za-z]", target):
        direct = re.sub(r"[^A-Za-z0-9]", "", text).upper()
        target_compact = re.sub(r"[^A-Za-z0-9]", "", target).upper()
        if direct == target_compact:
            return re.sub(r"[^A-Za-z0-9]", "", item.value).upper()
        parts = [part.strip() for part in text.split(",")]
        if len(parts) >= 4:
            prefix = "".join(re.findall(r"\b[A-Za-z]\b", parts[0])).upper()
            numeric = _number_value(parts[1])
            middle = "".join(re.findall(r"\b[A-Za-z]\b", parts[2])).upper()
            ending = _number_value(parts[3])
            if prefix and numeric is not None and middle and ending is not None:
                return f"{prefix}{numeric}{middle}{ending}"
        return None

    if re.search(r"\d", target):
        return _phone_value(text)

    # Acronym normalization is generic: collapse spelled letters or use a
    # pronunciation alias, then return the acronym's written canonical form.
    words = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).casefold())
    alias = _WORD_ACRONYMS.get(words)
    target_key = entity_key(target).upper()
    if alias == target_key or words.upper() == target_key:
        return item.value
    letters = "".join(token.upper() for token in _tokens(text) if len(token) == 1 and token.isalpha())
    if letters == target_key:
        return item.value
    return None


def normalize_transcript(transcript: str, item: Item) -> str | None:
    """Parse an ASR transcript into the item's canonical machine value."""
    if not transcript.strip():
        return None
    if item.category in {"names", "domain_terms"}:
        return entity_key(transcript)
    if item.category == "numbers":
        return _number_value(transcript)
    if item.category == "dates_times":
        return _date_value(transcript, item)
    if item.category == "currency":
        return _currency_value(transcript)
    if item.category == "phone_id_acronym":
        return _identifier_value(transcript, item)
    return None


def score_transcript(transcript: str, item: Item) -> bool:
    """Return exact value match or normalized entity match for one item."""
    parsed = normalize_transcript(transcript, item)
    if item.category in {"names", "domain_terms"}:
        forms = [*item.accepted_spoken, item.written, item.target_span]
        return parsed is not None and parsed in {entity_key(form) for form in forms}
    return parsed == item.value
