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
_SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100_000,
           "million": 1_000_000, "crore": 10_000_000,
           "billion": 1_000_000_000, "trillion": 1_000_000_000_000}
_MONTHS = {name.casefold(): index for index, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), start=1)}
_MONTHS.update({name[:3]: value for name, value in tuple(_MONTHS.items())})
_CURRENCY_WORDS = (
    ("CAD", ("canadian", "c$")),
    ("AUD", ("australian", "a$")),
    ("EUR", ("euro", "euros", "€")),
    ("USD", ("dollar", "dollars", "buck", "bucks", "$")),
    ("GBP", ("pound", "pounds", "penny", "pence", "sterling", "£")),
    ("INR", ("rupee", "rupees", "paisa", "paise", "₹")),
    ("CHF", ("chf", "swiss franc", "francs", "rappen")),
    ("JPY", ("yen", "¥")),
)


def _tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text).casefold()
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.replace("'", " ")
    normalized = re.sub(r"(?<=\d)[,](?=\d)", "", normalized)
    return re.findall(r"[a-z]+|\d+(?:st|nd|rd|th)?|\d+(?:[.,]\d+)*", normalized)


def entity_key(text: str) -> str:
    """Case- and punctuation-insensitive key for names and terms."""
    normalized = text.casefold().translate(str.maketrans({"ø": "o", "ł": "l", "æ": "ae", "ß": "ss", "đ": "d"}))
    normalized = unicodedata.normalize("NFKD", normalized)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return "".join(ch for ch in normalized if ch.isalnum())


def _entity_tokens(text: str) -> list[str]:
    """Split entity text at token boundaries using entity_key's transliteration."""
    normalized = text.casefold().translate(str.maketrans({"ø": "o", "ł": "l", "æ": "ae", "ß": "ss", "đ": "d"}))
    normalized = unicodedata.normalize("NFKD", normalized)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", normalized)


def _currency_tokens(text: str) -> list[str]:
    """Keep currency prefixes and numeric punctuation together in candidate spans."""
    token_pattern = r"(?:US\$|A\$|C\$|CHF|CAD|AUD|EUR|USD|GBP|INR|JPY|[€$£₹¥])|[A-Za-z]+(?:['’][A-Za-z]+)*|\d[\d.,]*|&"
    tokens = re.findall(token_pattern, text, flags=re.I)
    return [token.rstrip(".,") if token[:1].isdigit() else token for token in tokens]


def _currency_values_in_transcript(transcript: str) -> list[str]:
    """Extract candidate currency values after dropping carrier fillers and punctuation."""
    tokens = _currency_tokens(transcript)
    if not tokens:
        return []
    fillers = {"the", "invoice", "amount", "is", "um", "uh", "please", "total", "as", "agreed"}
    tokens = [token for token in tokens if token.casefold() not in fillers]
    values: list[str] = []
    # Search every token-bounded span; this includes compact written amounts
    # and expanded spoken major/minor-unit forms.
    for width in range(1, len(tokens) + 1):
        for start in range(len(tokens) - width + 1):
            candidate = " ".join(tokens[start:start + width])
            parsed = _currency_value(candidate)
            if parsed is not None and parsed not in values:
                values.append(parsed)
    return values


def _currency_matches(parsed: str | None, expected: str) -> bool:
    from decimal import Decimal, InvalidOperation
    left = re.fullmatch(r"([\d.,]+)\s+([A-Z]{3})", parsed or "", re.I)
    right = re.fullmatch(r"([\d.,]+)\s+([A-Z]{3})", expected, re.I)
    if not left or not right or left.group(2).upper() != right.group(2).upper():
        return False
    try:
        return Decimal(left.group(1).replace(",", "")) == Decimal(right.group(1).replace(",", ""))
    except InvalidOperation:
        return False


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
    scaled_decimal = re.search(r"(?<!\w)(\d[\d,]*(?:\.\d+)?)\s+(thousand|million|billion|trillion)\b", text, re.I)
    if scaled_decimal and "." in scaled_decimal.group(1):
        from decimal import Decimal
        factor = _SCALES[scaled_decimal.group(2).casefold()]
        value = Decimal(scaled_decimal.group(1).replace(",", "")) * factor
        return format(value.quantize(Decimal(1)), "f")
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
            if index > 0 and tokens[index - 1] in _TENS and 1 <= _ORDINALS[token] <= 9:
                return _TENS[tokens[index - 1]] + _ORDINALS[token]
            return _ORDINALS[token]
    return None


def _clock_value(text: str) -> str | None:
    compact = re.fullmatch(r"\s*(\d{3,4})\s*", text)
    if compact:
        digits = compact.group(1).zfill(4)
        hour, minute, suffix = int(digits[:2]), int(digits[2:]), ""
    else:
        direct = re.search(r"\b(\d{1,2}):(\d{2})\s*(a\s*\.?\s*m\.?|p\s*\.?\s*m\.?)?\b", text, re.I)
        if direct:
            hour, minute = int(direct.group(1)), int(direct.group(2))
            suffix = re.sub(r"[.\s]", "", (direct.group(3) or "").casefold())
        else:
            tokens = _tokens(text)
            suffix = ""
            if len(tokens) >= 2 and tokens[-2:] in (["a", "m"], ["p", "m"]):
                suffix = "am" if tokens[-2] == "a" else "pm"
                tokens = tokens[:-2]
            elif tokens and tokens[-1] in {"am", "pm"}:
                suffix = tokens.pop()
            tokens = [token for token in tokens if token not in {"at", "about", "around", "hours", "hour"}]
            if not tokens:
                return None

            if "quarter" in tokens and ("past" in tokens or "to" in tokens):
                relation = "past" if "past" in tokens else "to"
                relation_index = tokens.index(relation)
                spoken_hour = _integer_from_tokens(tokens[relation_index + 1:])
                if spoken_hour is None:
                    return None
                if relation == "past":
                    hour, minute = spoken_hour, 15
                else:
                    hour, minute = spoken_hour - 1, 45
            elif "half" in tokens and "past" in tokens:
                relation_index = tokens.index("past")
                hour = _integer_from_tokens(tokens[relation_index + 1:])
                minute = 30
                if hour is None:
                    return None
            else:
                if tokens[0] == "midnight":
                    hour_tokens = ["zero"]
                    minute_tokens = tokens[1:] or ["zero"]
                elif tokens[0] == "noon":
                    hour_tokens = ["twelve"]
                    minute_tokens = tokens[1:] or ["zero"]
                else:
                    hour_tokens = tokens
                    minute_tokens = []

                if minute_tokens:
                    hour = _integer_from_tokens(hour_tokens)
                    minute = _integer_from_tokens(minute_tokens)
                elif tokens[-1] == "hundred":
                    hour = _integer_from_tokens(tokens[:-1])
                    minute = 0
                elif len(tokens) >= 2 and tokens[-2:] == ["o", "clock"]:
                    hour = _integer_from_tokens(tokens[:-2])
                    minute = 0
                else:
                    digit_words = all(
                        token == "oh" or (token in _SMALL and _SMALL[token] < 10)
                        or (token.isdigit() and len(token) == 1)
                        for token in tokens
                    )
                    if digit_words and 3 <= len(tokens) <= 4:
                        digits = "".join(str(_SMALL.get(token, int(token) if token.isdigit() else 0)) for token in tokens)
                        digits = digits.zfill(4)
                        hour, minute = int(digits[:2]), int(digits[2:])
                    else:
                        if (len(tokens) >= 3 and tokens[-2] in _TENS and
                                tokens[-1] in _SMALL and 1 <= _SMALL[tokens[-1]] <= 9):
                            minute = _TENS[tokens[-2]] + _SMALL[tokens[-1]]
                            hour = _integer_from_tokens(tokens[:-2])
                        elif (len(tokens) >= 3 and tokens[-2] in _SMALL and tokens[-1] in _SMALL
                              and _SMALL[tokens[-2]] < 10 and _SMALL[tokens[-1]] < 10):
                            hour = _integer_from_tokens(tokens[:-2])
                            minute = int(f"{_SMALL[tokens[-2]]}{_SMALL[tokens[-1]]}")
                        elif len(tokens) >= 2:
                            hour = _integer_from_tokens(tokens[:-1])
                            minute = _integer_from_tokens(tokens[-1:])
                        else:
                            hour = _integer_from_tokens(tokens)
                            minute = 0
        if hour is None or minute is None:
            return None

    if suffix == "pm" and hour != 12:
        hour += 12
    elif suffix == "am" and hour == 12:
        hour = 0
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        return None
    return f"{hour:02d}:{minute:02d}"


def _date_value(text: str, item: Item) -> str | None:
    iso = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text)
    if iso:
        return f"{int(iso.group(1)):04d}-{int(iso.group(2)):02d}-{int(iso.group(3)):02d}"
    numeric = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if numeric:
        first, second, year = map(int, numeric.groups())
        if first <= 12 and second <= 12 and first != second:
            return None
        if first > 12:
            day, month = first, second
        else:
            month, day = first, second
        if not 1 <= month <= 12 or not 1 <= day <= 31:
            return None
        return f"{year:04d}-{month:02d}-{day:02d}"

    tokens = _tokens(text)
    month_position = next((i for i, token in enumerate(tokens) if token in _MONTHS), None)
    if month_position is None:
        return _clock_value(text)

    month = _MONTHS[tokens[month_position]]
    after = tokens[month_position + 1:]
    before = tokens[:month_position]
    day = _ordinal_from_tokens(after)
    if day is None:
        day = _ordinal_from_tokens(before)
    if day is None:
        day = next((int(re.sub(r"(?:st|nd|rd|th)$", "", token)) for token in after
                    if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?", token)
                    and 1 <= int(re.sub(r"(?:st|nd|rd|th)$", "", token)) <= 31), None)
    if day is None:
        day = next((int(re.sub(r"(?:st|nd|rd|th)$", "", token)) for token in before
                    if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)?", token)
                    and 1 <= int(re.sub(r"(?:st|nd|rd|th)$", "", token)) <= 31), None)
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
        if re.fullmatch(r"\d{1,2}(?:st|nd|rd|th)", token) and int(re.sub(r"(?:st|nd|rd|th)$", "", token)) == day:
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
    for candidate, markers in _CURRENCY_WORDS:
        code_match = re.search(rf"\b{candidate.casefold()}\b", folded)
        if code_match or any(marker.casefold() in folded for marker in markers):
            code = candidate
            break
    if code is None:
        return None

    tokens = _tokens(text)
    major_markers = {"dollar", "dollars", "euro", "euros", "pound", "pounds", "rupee", "rupees", "franc", "francs", "yen"}
    minor_markers = {"cent", "cents", "penny", "pence", "paisa", "paise", "rappen"}
    major_pos = next((i for i, token in enumerate(tokens) if token in major_markers), None)
    minor_pos = next((i for i, token in enumerate(tokens) if token in minor_markers), None)
    numeric_values = re.findall(r"(?<!\w)\d[\d.,]*(?!\w)", text)
    has_single_decimal_amount = len(numeric_values) == 1 and bool(re.search(r"[.,]\d{1,2}$", numeric_values[0]))
    if major_pos is not None and not has_single_decimal_amount:
        major = _integer_from_tokens(tokens[:major_pos])
        minor = _integer_from_tokens(tokens[major_pos + 1:minor_pos] if minor_pos is not None else []) or 0
        if major is not None:
            return str(major) + (f" {code}" if code == "JPY" else f".{minor:02d} {code}")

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

    return None


def _spoken_digits(tokens: list[str]) -> str:
    digits: list[str] = []
    for token in tokens:
        if token.isdigit():
            digits.append(token)
        elif token in _SMALL and _SMALL[token] < 10:
            digits.append(str(_SMALL[token]))
    return "".join(digits)


def _extension_number(text: str) -> int | None:
    direct = re.search(r"\d+", text)
    if direct:
        return int(direct.group())
    tokens = _tokens(text)
    digit_sequence = all(token == "oh" or (token in _SMALL and _SMALL[token] < 10) for token in tokens)
    if digit_sequence and len(tokens) > 1:
        return int(_spoken_digits(tokens))
    return _integer_from_tokens(tokens)


def _phone_value(text: str) -> str | None:
    ext_match = re.search(r"\b(?:extension|ext\.?)\s*(.*)$", text, re.I)
    base = text[:ext_match.start()] if ext_match else text
    extension = None
    if ext_match:
        ext_text = ext_match.group(1)
        extension = _extension_number(ext_text)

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


def _identifier_number(text: str, width: int) -> str | None:
    tokens = _tokens(text)
    digit_word = lambda token: token == "oh" or (token in _SMALL and _SMALL[token] < 10)
    if tokens and all(digit_word(token) or (token.isdigit() and len(token) == 1) for token in tokens):
        digits = _spoken_digits(tokens)
        return digits.zfill(width) if digits else None

    if tokens and (tokens[0] in _TENS or (tokens[0] in _SMALL and _SMALL[tokens[0]] >= 10)):
        leading = _TENS.get(tokens[0], _SMALL.get(tokens[0]))
        tail = tokens[1:]
        if tail and all(digit_word(token) or (token.isdigit() and len(token) == 1) for token in tail):
            suffix = _spoken_digits(tail)
        else:
            tail_value = _integer_from_tokens(tail)
            suffix = str(tail_value) if tail_value is not None else ""
        prefix = str(leading)
        if suffix and len(prefix) < width and len(prefix) + len(suffix) <= width:
            return prefix + suffix.zfill(width - len(prefix))

    value = _number_value(text)
    return value.zfill(width) if value is not None and value.isdigit() and len(value) <= width else value


def _identifier_value(text: str, item: Item) -> str | None:
    target = item.target_span
    if target.lstrip().startswith("+") or re.search(r"\(\d{3}\)\s*\d{3}-\d{4}", target):
        return _phone_value(text)
    if re.search(r"\d", target) and re.search(r"[A-Za-z]", target):
        direct = re.sub(r"[^A-Za-z0-9]", "", text).upper()
        target_compact = re.sub(r"[^A-Za-z0-9]", "", target).upper()
        if direct == target_compact:
            return re.sub(r"[^A-Za-z0-9]", "", item.value).upper()
        target_parts = re.findall(r"[A-Za-z]+|\d+", target)
        widths = [len(part) if part.isdigit() else None for part in target_parts]
        number_words = set(_SMALL) | set(_TENS) | set(_SCALES) | set(_ORDINALS) | {"and", "a", "an", "oh"}
        blocks: list[tuple[str, list[str]]] = []
        for token in _tokens(text):
            if (len(token) == 1 and token.isalpha() and token not in number_words):
                if not blocks or blocks[-1][0] != "letters":
                    blocks.append(("letters", []))
                blocks[-1][1].append(token)
            elif token in number_words or token.isdigit():
                if not blocks or blocks[-1][0] != "number":
                    blocks.append(("number", []))
                blocks[-1][1].append(token)
        if blocks:
            output: list[str] = []
            part_index = 0
            for kind, block_tokens in blocks:
                if part_index >= len(target_parts):
                    output = []
                    break
                expected_kind = "letters" if target_parts[part_index].isalpha() else "number"
                if kind != expected_kind:
                    output = []
                    break
                if kind == "letters":
                    value = "".join(block_tokens).upper()
                    part_index += 1
                else:
                    width = widths[part_index] or 0
                    parsed_number = _identifier_number(" ".join(block_tokens), width)
                    if parsed_number is None:
                        output = []
                        break
                    value = parsed_number
                    part_index += 1
                output.append(value)
            if output and part_index == len(target_parts):
                parsed_code = "".join(output)
                if parsed_code == target_compact:
                    return re.sub(r"[^A-Za-z0-9]", "", item.value).upper()
        parts = [part.strip() for part in text.split(",")]
        if len(parts) >= 4:
            prefix = "".join(re.findall(r"\b[A-Za-z]\b", parts[0])).upper()
            numeric_match = re.search(r"[- ](\d+)[- ]", target)
            width = len(numeric_match.group(1)) if numeric_match else 0
            numeric = _identifier_number(parts[1], width) if width else _number_value(parts[1])
            middle = "".join(re.findall(r"\b[A-Za-z]\b", parts[2])).upper()
            ending = _number_value(parts[3])
            if prefix and numeric is not None and middle and ending is not None:
                return f"{prefix}{numeric}{middle}{ending}"
        return None

    if re.search(r"\d", target):
        return _phone_value(text)

    # Acronyms use their written code, not accepted pronunciation aliases.
    target_key = entity_key(target).upper()
    letters = "".join(token.upper() for token in _tokens(text) if len(token) == 1 and token.isalpha())
    compact = re.sub(r"[^A-Za-z0-9&]", "", re.sub(r"\band\b", "&", text, flags=re.I)).upper()
    target_compact = re.sub(r"[^A-Za-z0-9&]", "", re.sub(r"\band\b", "&", target, flags=re.I)).upper()
    if letters == target_key or compact == target_compact:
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


def _phone_equal(left: str, right: str) -> bool:
    """Compare phone digits and require extensions to match exactly."""
    def parts(value: str) -> tuple[str, str | None]:
        match = re.fullmatch(r"\s*\+?(\d+)\s*(?:ext\s*(\d+))?\s*", value, re.I)
        return (match.group(1), match.group(2)) if match else ("", None)

    left_digits, left_ext = parts(left)
    right_digits, right_ext = parts(right)
    if not left_digits or left_ext != right_ext:
        return False
    if left_digits == right_digits:
        return True
    return ((len(left_digits) == 11 and left_digits.startswith("1") and left_digits[1:] == right_digits)
            or (len(right_digits) == 11 and right_digits.startswith("1") and right_digits[1:] == left_digits))


def score_transcript(transcript: str, item: Item) -> bool:
    """Return exact value match or normalized entity match for one item."""
    parsed = normalize_transcript(transcript, item)
    if item.category in {"names", "domain_terms"}:
        target = entity_key(item.target_span)
        tokens = _entity_tokens(transcript)
        if not tokens:
            return False
        for width in range(1, len(tokens) + 1):
            for start in range(len(tokens) - width + 1):
                if entity_key(" ".join(tokens[start:start + width])) == target:
                    return True
        return False
    if item.category == "numbers":
        if re.search(r"(?:st|nd|rd|th)$", item.target_span.strip(), re.I):
            if not re.search(r"\d+(?:st|nd|rd|th)\b|\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|twentieth|thirtieth|fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth)\b", transcript, re.I):
                return False
        from decimal import Decimal, InvalidOperation
        try:
            return parsed is not None and Decimal(parsed.replace(",", "")) == Decimal(item.value.replace(",", ""))
        except InvalidOperation:
            return False
    if item.category == "currency":
        return (_currency_matches(parsed, item.value)
                or any(_currency_matches(candidate, item.value)
                       for candidate in _currency_values_in_transcript(transcript)))
    if item.category == "dates_times" and parsed is not None:
        if ":" in item.value and re.search(r"\b(?:am|pm)\b", item.target_span, re.I):
            if not re.search(r"\b(?:am|pm|a\s*\.?\s*m\.?|p\s*\.?\s*m\.?)\b", transcript, re.I):
                return False
        return parsed == item.value
    if item.category == "phone_id_acronym" and parsed is not None:
        if " ext " in item.value.casefold():
            return _phone_equal(parsed, item.value)
        if item.target_span.lstrip().startswith("+"):
            return _phone_equal(parsed, item.value)
        normalized_code = lambda value: re.sub(r"[^A-Z0-9&]", "", re.sub(r"\band\b", "&", value, flags=re.I).upper())
        return normalized_code(parsed) == normalized_code(item.value)
    return parsed == item.value
