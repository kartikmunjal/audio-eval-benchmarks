"""Deterministic candidate generation for the phase 0 item set."""

from __future__ import annotations

from datetime import date, timedelta
import random
import re

from .schema import Item

DEFAULT_SEED = 20261209
RULE_CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym")
ALL_CATEGORIES = ("names", "domain_terms", *RULE_CATEGORIES)
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def _under_thousand(number: int) -> str:
    ones = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    teens = ("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
    tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
    if number < 10:
        return ones[number]
    if number < 20:
        return teens[number - 10]
    if number < 100:
        return tens[number // 10] + (f"-{ones[number % 10]}" if number % 10 else "")
    rest = number % 100
    return ones[number // 100] + " hundred" + (f" {_under_thousand(rest)}" if rest else "")


def number_words(number: int) -> str:
    """Spell a non-negative integer up to 999,999,999,999."""
    if number < 0 or number > 999_999_999_999:
        raise ValueError("number is outside the supported range")
    if number < 1000:
        return _under_thousand(number)
    parts: list[str] = []
    for scale, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1000, "thousand")):
        group, number = divmod(number, scale)
        if group:
            parts.append(f"{_under_thousand(group)} {name}")
    if number:
        parts.append(_under_thousand(number))
    return " ".join(parts)


def _ordinal_words(number: int) -> str:
    special = {
        1: "first", 2: "second", 3: "third", 5: "fifth", 8: "eighth", 9: "ninth",
        10: "tenth", 11: "eleventh", 12: "twelfth", 13: "thirteenth", 14: "fourteenth",
        15: "fifteenth", 16: "sixteenth", 17: "seventeenth", 18: "eighteenth", 19: "nineteenth",
        20: "twentieth", 30: "thirtieth", 40: "fortieth", 50: "fiftieth",
        60: "sixtieth", 70: "seventieth", 80: "eightieth", 90: "ninetieth",
    }
    if number in special:
        return special[number]
    if number < 20:
        return number_words(number) + "th"
    if number < 100:
        tens, ones = divmod(number, 10)
        return number_words(tens * 10) + ("-" + _ordinal_words(ones) if ones else "ieth")
    hundreds, rest = divmod(number, 100)
    prefix = number_words(hundreds) + " hundred"
    return prefix + (" " + _ordinal_words(rest) if rest else "th")


def _digits_words(digits: str) -> str:
    names = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    return " ".join(names[int(digit)] for digit in digits)


def _item(category: str, number: int, target: str, value: str, spoken: list[str], source: str = "rule", lead: str | None = None) -> Item:
    carrier = lead or {
        "names": "Please say the name",
        "domain_terms": "The glossary entry is",
        "numbers": "For the quantity field, enter",
        "dates_times": "The logged date or time was",
        "currency": "The invoice amount is",
        "phone_id_acronym": "Read the identifier",
    }[category]
    written = f"{carrier} {target}."
    return Item(
        id=f"{category}-{number:04d}",
        category=category,
        written=written,
        target_span=target,
        value=value,
        accepted_spoken=spoken,
        split=None,
        source=source,
        reviewed=False,
    )


def _number_candidates(rng: random.Random) -> list[Item]:
    items: list[Item] = []
    index = 1
    cardinals = rng.sample(range(101, 999_999), 24)
    for number in cardinals:
        target = f"{number:,}"
        items.append(_item("numbers", index, target, str(number), [number_words(number)]))
        index += 1

    ordinals = rng.sample(range(1, 1000), 24)
    for number in ordinals:
        suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
        target = f"{number}{suffix}"
        items.append(_item("numbers", index, target, str(number), [_ordinal_words(number)]))
        index += 1

    decimal_tails = ("00", "50", "05", "250", "500", "750", "10", "01")
    decimals = rng.sample(range(1, 50_000), 24)
    for offset, integer in enumerate(decimals):
        tail = decimal_tails[offset % len(decimal_tails)]
        target = f"{integer:,}.{tail}"
        value = f"{integer}.{tail}"
        spoken = f"{number_words(integer)} point {_digits_words(tail)}"
        items.append(_item("numbers", index, target, value, [spoken]))
        index += 1

    million_values = rng.sample(range(1_002_000, 999_999_999, 1000), 24)
    for number in million_values:
        target = f"{number:,}"
        items.append(_item("numbers", index, target, str(number), [number_words(number)]))
        index += 1

    billion_values = rng.sample(range(1_000_000_000, 99_999_999_999, 1_000_000), 24)
    for number in billion_values:
        target = f"{number:,}"
        items.append(_item("numbers", index, target, str(number), [number_words(number)]))
        index += 1
    return items


def _date_spoken(value: date) -> list[str]:
    month = _MONTHS[value.month - 1]
    year = value.year
    if year >= 2000:
        year_spoken = "two thousand" + (" " + number_words(year - 2000) if year != 2000 else "")
    else:
        year_spoken = number_words(year)
    return [f"{month} {_ordinal_words(value.day)}, {year_spoken}"]


def _date_candidates(rng: random.Random) -> list[Item]:
    items: list[Item] = []
    start = date(2020, 1, 1)
    pool = [start + timedelta(days=offset) for offset in range(0, 15 * 365)]
    calendar_dates = rng.sample(pool, 55)
    index = 1
    for value in calendar_dates[:30]:
        target = f"{_MONTHS[value.month - 1]} {value.day}, {value.year}"
        items.append(_item("dates_times", index, target, value.isoformat(), _date_spoken(value)))
        index += 1
    for value in calendar_dates[30:40]:
        target = value.isoformat()
        items.append(_item("dates_times", index, target, value.isoformat(), _date_spoken(value)))
        index += 1

    ambiguous = [(d.month, d.day, d.year) for d in calendar_dates[40:] if d.month != d.day and d.month <= 12 and d.day <= 12][:15]
    if len(ambiguous) < 15:
        candidates = [(month, day, year) for year in range(2020, 2035) for month in range(1, 13)
                      for day in range(1, 13) if month != day and (month, day, year) not in ambiguous]
        ambiguous.extend(rng.sample(candidates, 15 - len(ambiguous)))
    for month, day, year in ambiguous:
        target = f"{month:02d}/{day:02d}/{year}"
        us_date = date(year, month, day)
        uk_date = date(year, day, month)
        items.append(_item("dates_times", index, target, us_date.isoformat(), _date_spoken(us_date), lead="The US report date is"))
        index += 1
        items.append(_item("dates_times", index, target, uk_date.isoformat(), _date_spoken(uk_date), lead="The UK report date is"))
        index += 1

    times = rng.sample([(hour, minute) for hour in range(24) for minute in (0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55)], 50)
    for hour, minute in times[:25]:
        shown_hour = hour % 12 or 12
        suffix = "AM" if hour < 12 else "PM"
        target = f"{shown_hour}:{minute:02d} {suffix}"
        spoken_hour = number_words(shown_hour)
        spoken_minute = "o'clock" if minute == 0 else ("oh " + number_words(minute) if minute < 10 else number_words(minute))
        items.append(_item("dates_times", index, target, f"{hour:02d}:{minute:02d}", [f"{spoken_hour} {spoken_minute} {suffix.lower()}"]))
        index += 1
    for hour, minute in times[25:]:
        target = f"{hour:02d}:{minute:02d}"
        spoken_time = f"{number_words(hour)} hundred" if minute == 0 else (
            f"{number_words(hour)} " + ("oh " + number_words(minute) if minute < 10 else number_words(minute))
        )
        items.append(_item("dates_times", index, target, target, [spoken_time]))
        index += 1
    return items


_CURRENCIES = {
    "USD": ("$", "dollar", "dollars", "cent", "cents"),
    "EUR": ("€", "euro", "euros", "cent", "cents"),
    "GBP": ("£", "pound", "pounds", "penny", "pence"),
    "CAD": ("C$", "Canadian dollar", "Canadian dollars", "cent", "cents"),
    "AUD": ("A$", "Australian dollar", "Australian dollars", "cent", "cents"),
    "INR": ("₹", "rupee", "rupees", "paisa", "paise"),
    "CHF": ("CHF ", "Swiss franc", "Swiss francs", "rappen", "rappen"),
    "JPY": ("¥", "yen", "yen", "", ""),
}


def _currency_candidates(rng: random.Random) -> list[Item]:
    items: list[Item] = []
    for index in range(1, 121):
        code = tuple(_CURRENCIES)[(index - 1) % len(_CURRENCIES)]
        symbol, major_singular, major_plural, minor_singular, minor_plural = _CURRENCIES[code]
        major = rng.randint(1, 999_999)
        if code == "JPY":
            target = f"{symbol}{major:,}"
            value = f"{major} JPY"
            spoken = f"{number_words(major)} yen"
        else:
            minor = rng.choice((0, 1, 5, 10, 25, 50, 75, 99))
            value = f"{major}.{minor:02d} {code}"
            if code == "INR":
                formatted = f"{major // 1000},{major % 1000:03d}" if major >= 1000 else str(major)
                target = f"{symbol}{formatted}.{minor:02d}"
            elif code == "EUR":
                target = f"{symbol}{major:,},{minor:02d}"
            else:
                target = f"{symbol}{major:,}.{minor:02d}"
            major_word = major_singular if major == 1 else major_plural
            minor_word = minor_singular if minor == 1 else minor_plural
            spoken = f"{number_words(major)} {major_word}"
            if minor:
                spoken += f" and {number_words(minor)} {minor_word}"
            items.append(_item("currency", index, target, value, [spoken]))
            continue
        items.append(_item("currency", index, target, value, [spoken]))
    return items


_ACRONYMS_AS_WORDS = ("NASA", "NATO", "UNESCO", "OPEC", "AIDS", "LASER", "RADAR", "SCUBA", "SONAR", "CAPTCHA", "PIN", "MIME", "SALT", "TASER", "GIF", "JPEG", "UNICEF", "AARP", "SARS", "MERS")
_ACRONYMS_AS_LETTERS = ("FBI", "CIA", "MRI", "DNA", "IRS", "CPU", "USB", "CEO", "API", "PDF", "ATM", "GPS", "NPR", "IPO", "APR", "LLC", "PhD", "R&D", "PTO", "DMV")


def _phone_id_acronym_candidates(rng: random.Random) -> list[Item]:
    items: list[Item] = []
    index = 1
    area_codes = rng.sample((303, 212, 415, 617, 206, 312, 404, 512, 718, 503), k=10)
    for number in range(40):
        area = area_codes[number % len(area_codes)]
        tail = 1000 + number
        digits = f"+1{area}555{tail:04d}"
        target = f"+1 ({area}) 555-{tail:04d}"
        extension = 200 + number if number % 2 == 0 else None
        canonical = digits + (f" ext {extension}" if extension is not None else "")
        spoken = f"plus one, {_digits_words(str(area))}, five five five, {_digits_words(f'{tail:04d}')}"
        if extension is not None:
            spoken += f", extension {number_words(extension)}"
            target += f" ext. {extension}"
        items.append(_item("phone_id_acronym", index, target, canonical, [spoken]))
        index += 1

    prefixes = ("AB", "QX", "MR", "ZT", "LK", "NV", "PX", "GD", "TR", "WK")
    for number in range(40):
        prefix = prefixes[number % len(prefixes)]
        suffix = chr(ord("A") + (number % 26))
        digits = 1400 + number
        ending = 1 + (number % 9)
        target = f"{prefix}-{digits}-{suffix}{ending}"
        value = re.sub(r"[^A-Za-z0-9]", "", target).upper()
        spoken = f"{' '.join(prefix)}, {number_words(digits)}, {suffix}, {number_words(ending)}"
        items.append(_item("phone_id_acronym", index, target, value, [spoken]))
        index += 1

    pronounceable = {
        "NASA": "nassa", "NATO": "nay-toh", "UNESCO": "you-ness-koh", "OPEC": "oh-peck", "AIDS": "aids",
        "LASER": "lay-zer", "RADAR": "ray-dar", "SCUBA": "skoo-buh", "SONAR": "soh-nar", "CAPTCHA": "cap-chuh",
        "PIN": "pin", "MIME": "mime", "SALT": "sawlt", "TASER": "tay-zer", "GIF": "gif", "JPEG": "jay-peg",
        "UNICEF": "you-nih-sef", "AARP": "ay-arp", "SARS": "sarz", "MERS": "merz",
    }
    for acronym in _ACRONYMS_AS_WORDS:
        spoken = pronounceable[acronym]
        items.append(_item("phone_id_acronym", index, acronym, acronym, [spoken], lead="The acronym in the note is"))
        index += 1
    for acronym in _ACRONYMS_AS_LETTERS:
        spoken = " ".join(letter.lower() for letter in acronym if letter.isalpha())
        items.append(_item("phone_id_acronym", index, acronym, acronym.upper(), [spoken], lead="Spell out the acronym"))
        index += 1
    return items


_PERSON_GIVEN = (
    "Aisling", "Aoife", "Caoimhe", "Niamh", "Siobhan", "Saoirse", "Xochitl", "Joaquin", "Nguyen", "Thuy",
    "Søren", "Björn", "Łukasz", "Michał", "Zbigniew", "Iñaki", "Aitor", "María", "José", "Róisín",
    "Chimamanda", "Ngozi", "Kwame", "Thabo", "Zanele", "Priyanka", "Sanjay", "Aarav", "Mei", "Xiaoming",
)
_PERSON_FAMILY = (
    "O'Shaughnessy", "Dvořák", "Kwiatkowski", "Nguyễn", "Oluwole", "Mbeki", "Cholmondeley", "Featherstonehaugh", "Wojciechowski", "García",
    "Müller", "Hernández", "Dubois", "Papadopoulos", "Szczęsny", "Yamamoto", "O'Connell", "Kowalczyk", "Mbatha", "Desai",
    "Schwarzenegger", "Tchaikovsky", "Fitzgerald", "Rachmaninoff", "Khabibulin", "Qureshi", "Srinivasan", "Björk", "Ndlovu", "Castañeda",
)
_COMPANIES = (
    "Xiaomi", "Huawei", "ASML", "Aesop", "Bvlgari", "Hyundai", "Škoda", "NVIDIA", "Søstrene Grene", "L'Occitane",
    "Hermès", "Häagen-Dazs", "Zoho", "Xero", "Atlassian", "GitLab", "Capgemini", "Accenture", "PwC", "Deloitte",
    "Kering", "A.P. Møller", "Moët Hennessy", "Stellantis", "AstraZeneca", "Novo Nordisk", "Sanofi", "Boehringer Ingelheim", "Kärcher", "Miele",
    "Fjällräven", "Klarna", "Adyen", "N26", "Wise", "Revolut", "Stripe", "Datadog", "Figma", "Canva",
    "OpenAI", "Anthropic", "Mistral AI", "Cohere", "ByteDance", "Tencent", "NetEase", "Baillie Gifford", "Schroders", "BlackRock",
    "JPMorganChase", "Goldman Sachs", "Berkshire Hathaway", "LVMH", "Kering Eyewear", "A.P.C.", "On Running", "Allbirds", "Rivian", "Lucid Motors",
)


def _name_candidates() -> list[Item]:
    items: list[Item] = []
    for index in range(60):
        group = index // 30
        given = _PERSON_GIVEN[(index + group * 5) % len(_PERSON_GIVEN)]
        family = _PERSON_FAMILY[(index * 7 + group * 11) % len(_PERSON_FAMILY)]
        target = f"{given} {family}"
        items.append(_item("names", index + 1, target, target, [target], source="drafted", lead="The person's name is"))
    for index, target in enumerate(_COMPANIES, start=61):
        items.append(_item("names", index, target, target, [target], source="drafted", lead="The company name is"))
    return items


_DOMAIN_TERMS: tuple[tuple[str, str], ...] = (
    ("acetaminophen", "uh-see-tuh-MIN-uh-fen"), ("quetiapine", "kweh-TYE-uh-peen"), ("clopidogrel", "kloh-PID-oh-grel"), ("hydroxychloroquine", "hy-DROK-see-klor-oh-kween"),
    ("dexamethasone", "dek-suh-METH-uh-sohn"), ("levothyroxine", "lee-voh-thy-ROK-seen"), ("apixaban", "uh-PIX-uh-ban"), ("empagliflozin", "em-puh-glif-LOH-zin"),
    ("semaglutide", "sem-uh-GLOO-tide"), ("tirzepatide", "tir-ZEP-uh-tide"), ("omalizumab", "oh-muh-LIZ-oo-mab"), ("ustekinumab", "yoos-teh-KIN-yoo-mab"),
    ("azithromycin", "ay-zith-roh-MY-sin"), ("ceftriaxone", "sef-try-AK-sohn"), ("pneumonoultramicroscopicsilicovolcanoconiosis", "new-muh-noh-ul-truh-my-kroh-SKOP-ik-sil-ih-koh-vol-kay-noh-koh-nee-OH-sis"),
    ("otorhinolaryngology", "oh-toh-rye-noh-lair-in-GOL-uh-jee"), ("sphygmomanometer", "sfig-moh-muh-NOM-uh-ter"), ("pharmacokinetics", "far-muh-koh-kih-NET-iks"),
    ("angiotensinogen", "an-jee-oh-ten-SIN-oh-jen"), ("myocardial infarction", "my-oh-KAR-dee-ul in-FARK-shun"), ("glomerulonephritis", "gloh-MER-yoo-loh-nuh-FRY-tis"),
    ("rhabdomyolysis", "rab-doh-my-OL-uh-sis"), ("achalasia", "ak-uh-LAY-zhuh"), ("erythropoietin", "uh-RITH-roh-POY-uh-tin"), ("bradyarrhythmia", "bray-dee-uh-RITH-mee-uh"),
    ("cholecystectomy", "koh-luh-sis-TEK-tuh-mee"), ("esophagogastroduodenoscopy", "ih-sof-uh-goh-gas-troh-doo-uh-DEN-uh-skuh-pee"), ("phosphatidylethanolamine", "fos-fuh-TY-dil-eth-uh-NOL-uh-meen"),
    ("doxycycline", "dok-see-SY-kleen"), ("lamotrigine", "luh-MOH-truh-jeen"), ("buprenorphine", "byoo-pruh-NOR-feen"), ("duloxetine", "doo-LOK-suh-teen"),
    ("res judicata", "rayz joo-di-KAH-tuh"), ("voir dire", "vwahr deer"), ("habeas corpus", "HAY-bee-us KOR-pus"), ("certiorari", "sur-shee-oh-RAIR-eye"),
    ("amicus curiae", "uh-MEE-kus KYOO-ree-eye"), ("mens rea", "menz RAY-uh"), ("stare decisis", "stair dee-SYE-sis"), ("nolo contendere", "NOH-loh kon-TEN-deh-ray"),
    ("ex parte", "eks PAR-tay"), ("ultra vires", "UL-truh VY-reez"), ("force majeure", "fors mah-ZHUR"), ("subpoena duces tecum", "suh-PEE-nuh DOO-seez TEE-kum"),
    ("writ of certiorari", "rit of sur-shee-oh-RAIR-eye"), ("de minimis", "day MIN-ih-mis"), ("sui generis", "soo-eye JEN-uh-ris"), ("pro hac vice", "proh hak VEE-chay"),
    ("inter alia", "IN-ter AY-lee-uh"), ("per curiam", "per KYUR-ee-um"), ("quantum meruit", "KWON-tum MEH-roo-it"), ("caveat emptor", "KAH-vee-at EMP-tor"),
    ("estoppel", "ih-STOP-ul"), ("indemnification", "in-dem-nuh-fih-KAY-shun"), ("fiduciary duty", "fih-DOO-shee-air-ee DOO-tee"), ("jurisdiction", "joor-is-DIK-shun"),
    ("collateral estoppel", "kuh-LAT-uh-rul ih-STOP-ul"), ("promissory estoppel", "PROM-ih-sor-ee ih-STOP-ul"), ("res ipsa loquitur", "rayz IP-suh LOK-wih-ter"), ("lis pendens", "lees PEN-denz"),
    ("EBITDA", "EE-bit-dah"), ("SOFR", "SOH-fur"), ("CAGR", "KAG-er"), ("contango", "kon-TANG-goh"),
    ("backwardation", "bak-wer-DAY-shun"), ("securitization", "sih-kyur-uh-tih-ZAY-shun"), ("amortization", "uh-mor-tuh-ZAY-shun"), ("accretion", "uh-KREE-shun"),
    ("convexity", "kon-VEK-suh-tee"), ("duration risk", "doo-RAY-shun risk"), ("basis point", "BAY-sis point"), ("yield curve inversion", "yeeld kurv in-VER-zhun"),
    ("LIBOR", "LY-bor"), ("SOFR swap spread", "SOH-fur swap spred"), ("preferred stock", "prih-FERD stok"), ("convertible debenture", "kun-VER-tuh-bul dih-BEN-chur"),
    ("goodwill impairment", "good-wil im-PAIR-ment"), ("deferred tax asset", "dih-FERD taks AS-et"), ("diluted earnings per share", "dye-LOO-tid ER-ningz per shair"), ("free cash flow", "free kash floh"),
    ("net present value", "net PREZ-ent VAL-yoo"), ("weighted average cost of capital", "WAY-tid AV-er-ij kost of KAP-ih-tul"), ("enterprise value", "EN-ter-prize VAL-yoo"), ("price-to-book ratio", "price tuh book RAY-shee-oh"),
    ("short squeeze", "short skweez"), ("wash sale", "wosh sayl"), ("dark pool", "dark pool"), ("carry trade", "KAIR-ee trayd"),
    ("capital call", "KAP-ih-tul kawl"), ("clawback provision", "KLAW-bak pruh-VIZH-un"), ("liquidity coverage ratio", "lih-KWID-ih-tee KUV-er-ij RAY-shee-oh"), ("repo haircut", "REE-poh HAIR-kut"),
    ("hydroxyurea", "hy-DROK-see-yoo-REE-uh"), ("leukocytosis", "loo-koh-sy-TOH-sis"), ("onychomycosis", "on-ih-koh-my-KOH-sis"), ("pseudohypoparathyroidism", "soo-doh-hy-poh-pair-uh-THY-royd-iz-um"),
    ("sacroiliac joint", "say-kroh-IL-ee-ak joint"), ("tachyphylaxis", "tak-ee-fih-LAK-sis"), ("undulant fever", "UN-juh-lunt FEE-ver"), ("xanthochromia", "zan-thoh-KROH-mee-uh"),
    ("zygomatic arch", "zy-goh-MAT-ik arch"), ("myeloproliferative neoplasm", "my-EL-oh-proh-LIF-er-uh-tiv NEE-oh-plaz-um"),
    ("habeas corpus ad subjiciendum", "HAY-bee-us KOR-pus ad sub-jih-see-EN-dum"), ("ex post facto", "eks pohst FAK-toh"), ("in camera", "in KAM-er-uh"), ("in forma pauperis", "in FOR-muh PAW-per-is"),
    ("pacta sunt servanda", "PAK-tuh soont ser-VAN-duh"), ("ratio decidendi", "RAY-shee-oh day-sih-DEN-dye"), ("obiter dictum", "OB-ih-ter DIK-tum"), ("pari passu", "PAR-ee PAS-oo"),
    ("contra proferentem", "KON-truh proh-fer-EN-tum"), ("ipso facto", "IP-soh FAK-toh"), ("de novo review", "day NOH-voh review"), ("forum non conveniens", "FOR-um non kon-VEE-nee-enz"),
    ("material adverse effect", "muh-TEER-ee-ul ad-VERS ih-FEKT"), ("respondeat superior", "res-pon-DEE-at soo-PEER-ee-or"), ("per stirpes", "per STUR-peez"), ("in pari delicto", "in PAR-ee dih-LIK-toh"),
    ("negative convexity", "NEG-uh-tiv kon-VEK-suh-tee"), ("overcollateralization", "oh-ver-kuh-LAT-er-uh-zay-shun"), ("mark-to-market", "mark tuh MAR-kit"), ("net interest margin", "net IN-ter-est MAR-jin"),
    ("duration matching", "doo-RAY-shun MATCH-ing"), ("cross-currency basis", "kros KUR-en-see BAY-sis"), ("credit default swap", "KRED-it dih-FAWLT swap"), ("liability-driven investing", "ly-uh-BIL-ih-tee DRIV-en in-VES-ting"),
)


def _domain_candidates() -> list[Item]:
    items: list[Item] = []
    for index, (target, spoken) in enumerate(_DOMAIN_TERMS, start=1):
        items.append(_item("domain_terms", index, target, target.casefold(), [spoken], source="drafted"))
    return items


def generate_rule_candidates(category: str, seed: int = DEFAULT_SEED) -> list[Item]:
    """Generate one rule-based category deterministically from a fixed seed."""
    rng = random.Random(seed)
    generators = {
        "numbers": _number_candidates,
        "dates_times": _date_candidates,
        "currency": _currency_candidates,
        "phone_id_acronym": _phone_id_acronym_candidates,
    }
    try:
        items = generators[category](rng)
    except KeyError as exc:
        raise ValueError(f"{category!r} is not a rule-generated category") from exc
    _assert_unique_written(items)
    return items


def _assert_unique_written(items: list[Item]) -> None:
    seen: set[str] = set()
    for item in items:
        if item.written in seen:
            raise ValueError(f"duplicate written string: {item.written}")
        seen.add(item.written)


def generate_candidates(seed: int = DEFAULT_SEED) -> list[Item]:
    """Return all phase 0 candidates in stable category order."""
    items = _name_candidates() + _domain_candidates()
    for offset, category in enumerate(RULE_CATEGORIES):
        items.extend(generate_rule_candidates(category, seed + offset))
    _assert_unique_written(items)
    return items
