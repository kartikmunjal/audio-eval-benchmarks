"""Sample naturally occurring written forms from the pinned English Wikipedia dump."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import itertools
import io
import json
import random
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sfbench.items.natural_labels import (numeric_targets, numeric_targets_with_stats,
                                           parse_natural_target, sentence_texts, word_count)
from sfbench.items.pronunciations import fold_token, item_tokens
from sfbench.items.schema import Item, write_jsonl

ROOT = Path(__file__).resolve().parents[1]
WIKIPRON_DIR = ROOT / "data/external/wikipron"
OUTPUT = ROOT / "data/heldout/natural.jsonl"
REVISION_CACHE = ROOT / "data/external/wikipedia-natural-revisions.json"
DATASET = "wikimedia/wikipedia"
CONFIG = "20231101.en"
REVISION = "b04c8d1ceb2f5cd4588862100d08de323dccfbaa"
SEED = 20261209
SAMPLE_ROW_GROUPS = 100
EXTRACTOR_VERSION = "6.0.0"
REVISION_CUTOFF = "2023-11-01T00:00:00Z"
DOMAIN_MAX_ZIPF = 3.5
DOMAIN_WORDLIST = "large"
DOMAIN_FREQUENCY_SOURCE = "wordfreq 3.1.1 English large wordlist"

DOMAIN_TERMS = {
    "myocardial infarction", "hypertension", "cardiomyopathy", "leukemia", "lymphoma",
    "chemotherapy", "radiotherapy", "antibiotic", "antidepressant", "osteoporosis",
    "pneumonia", "tuberculosis", "diabetes mellitus", "multiple sclerosis", "Parkinson's disease",
    "Alzheimer's disease", "ultrasound", "biopsy", "pathology", "oncology", "neurology",
    "nephrology", "dialysis", "stroke", "epilepsy", "anemia", "asthma", "bronchitis",
    "cirrhosis", "hepatitis", "melanoma", "carcinoma", "metastasis", "vaccine", "immunotherapy",
    "analgesic", "anesthesia", "anticoagulant", "dementia", "infection", "inflammation",
    "syndrome", "prognosis", "diagnosis", "treatment", "clinical trial", "placebo", "gene therapy",
    "transplant", "cardiology", "plaintiff", "defendant", "litigation", "jurisdiction", "statute",
    "ordinance", "tort", "contract", "negligence", "jurisprudence", "prosecution", "indictment",
    "probation", "parole", "appeal", "warrant", "subpoena", "affidavit", "testimony", "deposition",
    "injunction", "bankruptcy", "copyright", "trademark", "patent", "habeas corpus", "due process",
    "civil law", "common law", "criminal law", "precedent", "attorney", "solicitor", "barrister",
    "arbitration", "mediation", "settlement", "judgment", "verdict", "conviction", "acquittal",
    "felony", "misdemeanor", "constitutional law", "mortgage", "derivative", "bond", "equity",
    "shareholder", "dividend", "securities", "hedge fund", "mutual fund", "investment", "capital",
    "liquidity", "inflation", "deflation", "recession", "interest rate", "yield", "portfolio", "asset",
    "liability", "credit", "leverage", "arbitrage", "commodity", "exchange rate", "market capitalization",
    "profit", "revenue", "earnings", "debt", "loan", "financial statement", "accounting", "audit",
    "taxation", "monetary policy", "stock market", "insurance", "premium", "pension", "annuity",
}

MEDICAL_TERMS = {
    "myocardial infarction", "hypertension", "cardiomyopathy", "leukemia", "lymphoma",
    "chemotherapy", "radiotherapy", "antibiotic", "antidepressant", "osteoporosis",
    "pneumonia", "tuberculosis", "diabetes mellitus", "multiple sclerosis", "parkinson's disease",
    "alzheimer's disease", "ultrasound", "biopsy", "pathology", "oncology", "neurology",
    "nephrology", "dialysis", "stroke", "epilepsy", "anemia", "asthma", "bronchitis",
    "cirrhosis", "hepatitis", "melanoma", "carcinoma", "metastasis", "vaccine", "immunotherapy",
    "analgesic", "anesthesia", "anticoagulant", "dementia", "infection", "inflammation", "syndrome",
    "prognosis", "diagnosis", "treatment", "clinical trial", "placebo", "gene therapy", "transplant",
    "cardiology",
}
LEGAL_TERMS = {
    "plaintiff", "defendant", "litigation", "jurisdiction", "statute", "ordinance", "tort", "contract",
    "negligence", "jurisprudence", "prosecution", "indictment", "probation", "parole", "appeal", "warrant",
    "subpoena", "affidavit", "testimony", "deposition", "injunction", "bankruptcy", "copyright", "trademark",
    "patent", "habeas corpus", "due process", "civil law", "common law", "criminal law", "precedent",
    "attorney", "solicitor", "barrister", "arbitration", "mediation", "settlement", "judgment", "verdict",
    "conviction", "acquittal", "felony", "misdemeanor", "constitutional law",
}
FINANCE_TERMS = DOMAIN_TERMS - MEDICAL_TERMS - LEGAL_TERMS
DOMAIN_CONTEXT_CUES = {
    "medical": re.compile(r"\b(?:patient|medical|clinical|diagnos\w*|physician|hospital|symptom\w*|therapy|therapeutic|disease|tumou?r|surgery|medication|patholog\w*|oncolog\w*|blood|cancer|treatment|drug|health)\b", re.I),
    "legal": re.compile(r"\b(?:court|judge|legal|lawyer|attorney|statute|litigation|lawsuit|plaintiff|defendant|prosecut\w*|jurisdiction|trial|sentence|indict\w*|counsel|law)\b", re.I),
    "finance": re.compile(r"\b(?:financial|finance|invest\w*|stock|market|share\w*|revenue|yield|bank|accounting|capital|asset|liabilit\w*|loan|credit|debt|tax|monetary|portfolio|securit\w*|economic)\b", re.I),
}
INTRINSIC_TECHNICAL_TERMS = {
    "myocardial infarction", "cardiomyopathy", "multiple sclerosis", "parkinson's disease",
    "alzheimer's disease", "clinical trial", "habeas corpus", "due process", "constitutional law",
    "market capitalization", "monetary policy", "financial statement",
}

PERSON_CUES = re.compile(
    r"\b(?:is|was|became|has been)\s+(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}"
    r"(?:actor|actress|singer|singer-songwriter|musician|politician|writer|author|composer|director|professor|scientist|"
    r"athlete|footballer|basketball player|baseball player|tennis player|hockey player|volleyball player|"
    r"rugby player|painter|poet|historian|lawyer|judge|businessperson|entrepreneur|"
    r"journalist|filmmaker|scholar|physician|novelist|artist|architect|engineer|activist|economist|"
    r"mathematician|senator|mayor|monarch|king|queen|president|minister|prime minister|member of parliament|"
    r"nobleman|noblewoman|cardinal|bishop|priest|rapper|comedian|model|explorer|inventor|playwright|"
    r"football manager|cricketer|racing driver|boxer|wrestler|coach|philosopher|astrologer|barrister|murderer)\b", re.I,
)
COMPANY_CUES = re.compile(
    r"\b(?:is|was|became|has been)\s+(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}"
    r"(?:company|corporation|firm|manufacturer|retailer|bank|airline|publisher|record label|"
    r"subsidiary|conglomerate|brand|business|commercial enterprise|software company|shipbuilding company|"
    r"financial services company|services company|investment company|film production company|insurance company|"
    r"security company|corporate group|public company|private company|holding company|multinational corporation)\b", re.I,
)
CAPITAL_TOKEN = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*(?:-[^\W\d_]+(?:['’][^\W\d_]+)*)*", re.UNICODE)


def _json(url: str) -> dict:
    request = Request(url, headers={"User-Agent": "spoken-form-bench/0.1 (https://github.com/kartikmunjal; natural split research)"})
    for attempt in range(9):
        try:
            with urlopen(request, timeout=90) as response:
                payload = json.load(response)
                api_error = payload.get("error")
                if api_error:
                    code = api_error.get("code", "")
                    if code in {"ratelimited", "maxlag", "readonly", "internal_api_error_DBQueryError"}:
                        if attempt == 8:
                            raise RuntimeError(f"Wikimedia API remained rate-limited: {api_error.get('info', code)}")
                        time.sleep(min(15 * (attempt + 1), 120))
                        continue
                    raise ValueError(f"Wikimedia API error {code}: {api_error.get('info', '')}")
                return payload
        except HTTPError as exc:
            if attempt == 8:
                raise
            retry_after = exc.headers.get("Retry-After")
            delay = int(retry_after) if retry_after and retry_after.isdigit() else min(15 * (attempt + 1), 120)
            time.sleep(delay)
        except (OSError, URLError):
            if attempt == 8:
                raise
            time.sleep(min(2 ** attempt, 20))
    raise RuntimeError("unreachable HTTP retry loop")


def _verify_revision() -> None:
    current = _json(f"https://huggingface.co/api/datasets/wikimedia/wikipedia/revision/{REVISION}")
    if current.get("sha") != REVISION:
        raise ValueError(f"HF dataset revision did not resolve to pinned revision {REVISION}")
    main = _json("https://huggingface.co/api/datasets/wikimedia/wikipedia/revision/main")
    if main.get("sha") != REVISION:
        raise ValueError(f"HF dataset main moved from recorded revision {REVISION} to {main.get('sha')}")


class _RangeFile(io.RawIOBase):
    """Small seekable HTTP byte-range reader for pinned remote parquet shards."""

    def __init__(self, url: str, block_size: int = 1024 * 1024):
        self.url = url
        self.block_size = block_size
        self.position = 0
        self.block_start = -1
        self.block = b""
        request = Request(url, method="HEAD", headers={"User-Agent": "spoken-form-bench/0.1"})
        with urlopen(request, timeout=60) as response:
            self.size = int(response.headers["Content-Length"])

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.position

    def seek(self, offset: int, whence: int = 0) -> int:
        self.position = offset if whence == 0 else self.position + offset if whence == 1 else self.size + offset
        return self.position

    def _load_block(self, start: int) -> None:
        end = min(self.size - 1, start + self.block_size - 1)
        for attempt in range(8):
            try:
                request = Request(self.url, headers={"Range": f"bytes={start}-{end}",
                                                       "User-Agent": "spoken-form-bench/0.1"})
                with urlopen(request, timeout=60) as response:
                    data = response.read()
                if len(data) != end - start + 1:
                    raise OSError(f"short HTTP range ({len(data)} bytes; expected {end - start + 1})")
                self.block_start, self.block = start, data
                return
            except (OSError, URLError, HTTPError):
                if attempt == 7:
                    raise
                time.sleep(min(attempt + 1, 5))

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            size = self.size - self.position
        size = min(size, max(0, self.size - self.position))
        output = bytearray()
        while size:
            start = (self.position // self.block_size) * self.block_size
            if start != self.block_start:
                self._load_block(start)
            offset = self.position - self.block_start
            count = min(size, len(self.block) - offset)
            output.extend(self.block[offset:offset + count])
            self.position += count
            size -= count
        return bytes(output)


def _shard_url(index: int) -> str:
    return (f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/"
            f"{CONFIG}/train-{index:05d}-of-00041.parquet")


def _sampled_articles(groups: int = SAMPLE_ROW_GROUPS, seed: int = SEED) -> list[dict]:
    try:
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise RuntimeError("Install the wikipedia-data extra to read the pinned Wikipedia parquet shards") from exc
    def metadata(index: int):
        source = _RangeFile(_shard_url(index))
        file = parquet.ParquetFile(source)
        groups_with_rows = [(row_group, file.metadata.row_group(row_group).num_rows)
                            for row_group in range(file.metadata.num_row_groups)]
        return index, groups_with_rows, file.metadata.num_rows

    shard_groups: list[tuple[int, int]] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        metadata_rows = list(pool.map(metadata, range(41)))
    total_rows = sum(count for _index, _groups, count in metadata_rows)
    if total_rows != 6_407_814:
        raise ValueError(f"pinned shard row count changed: {total_rows}")
    for index, groups_with_rows, _count in metadata_rows:
        shard_groups.extend((index, row_group) for row_group, _rows in groups_with_rows)
    chosen = random.Random(seed).sample(shard_groups, min(groups, len(shard_groups)))

    def read_group(selection: tuple[int, int]) -> list[dict]:
        shard, row_group = selection
        source = _RangeFile(_shard_url(shard))
        file = parquet.ParquetFile(source)
        table = file.read_row_group(row_group, columns=["id", "title", "text"])
        return table.to_pylist()

    rows: list[dict] = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for records in pool.map(read_group, chosen):
            rows.extend(records)
    print(f"Read {len(rows)} sampled Wikipedia article rows from {len(chosen)} parquet row groups", flush=True)
    rows.sort(key=lambda row: int(row["id"]))
    return rows


def _load_wikipron() -> dict[str, list[str]]:
    paths = [WIKIPRON_DIR / "eng_latn_us_broad.tsv", WIKIPRON_DIR / "eng_latn_uk_broad.tsv"]
    entries: dict[str, dict[str, None]] = {}
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"missing pinned WikiPron source file {path}; run scripts/fetch_wikipron.py")
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                word, separator, ipa = line.rstrip("\r\n").partition("\t")
                key = fold_token(word) if separator else ""
                if key:
                    entries.setdefault(key, {})[ipa] = None
    return {word: list(variants) for word, variants in entries.items()}


def _full_ipa(target: str, lexicon: dict[str, list[str]]) -> list[str] | None:
    tokens = item_tokens(target)
    variants = [lexicon.get(fold_token(token), []) for token in tokens]
    if not tokens or any(not values for values in variants):
        return None
    return [" ".join(choice) for choice in itertools.islice(itertools.product(*(values[:3] for values in variants)), 5)]


def _full_person_name(title: str, text: str) -> str | None:
    lead = sentence_texts(text)[:1]
    clean_title = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
    name_tokens = CAPITAL_TOKEN.findall(clean_title)
    if not lead or len(name_tokens) < 2:
        return None
    opening = lead[0]
    if not re.match(r"^" + re.escape(clean_title) + r"(?!\w)", opening, re.I):
        return None
    if COMPANY_CUES.search(opening):
        return None
    return clean_title if PERSON_CUES.search(opening) else None


def _title_span(title: str, sentence: str) -> str | None:
    title = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
    if not title or not re.search(r"[A-Za-z]", title):
        return None
    match = re.search(r"(?<!\w)" + re.escape(title) + r"(?!\w)", sentence, re.I)
    return match.group() if match else None


def _wordfreq_zipf(term: str) -> float:
    try:
        from wordfreq import zipf_frequency
    except ImportError as exc:
        raise RuntimeError("Install the wikipedia-data extra with pinned wordfreq to apply the Amendment 6 frequency screen") from exc
    return float(zipf_frequency(term, "en", wordlist=DOMAIN_WORDLIST))


def _domain_term_eligible(term: str, sentence: str, frequency_fn=_wordfreq_zipf) -> bool:
    zipf = frequency_fn(term)
    if zipf <= 0 or zipf > DOMAIN_MAX_ZIPF:
        return False
    folded = term.casefold()
    if folded in INTRINSIC_TECHNICAL_TERMS:
        return True
    family = "medical" if folded in MEDICAL_TERMS else "legal" if folded in LEGAL_TERMS else "finance"
    context = re.sub(re.escape(term), " ", sentence, count=1, flags=re.I)
    return bool(DOMAIN_CONTEXT_CUES[family].search(context))


def _domain_pattern(lexicon: dict[str, list[str]], frequency_fn=_wordfreq_zipf,
                    apply_frequency: bool = True, require_pronunciation: bool = True) -> re.Pattern[str]:
    terms = [term for term in DOMAIN_TERMS if (not require_pronunciation or _full_ipa(term, lexicon)) and
             (not apply_frequency or 0 < frequency_fn(term) <= DOMAIN_MAX_ZIPF)]
    terms.sort(key=lambda value: (-len(value.split()), -len(value), value.casefold()))
    if not terms:
        return re.compile(r"(?!)")
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(term) for term in terms) + r")(?!\w)", re.I)


def _term_spans(sentence: str, pattern: re.Pattern[str]) -> list[str]:
    return [match.group() for match in pattern.finditer(sentence)]


def _dedupe_entity_candidates(candidates: dict[str, list[tuple]]) -> tuple[dict[str, list[tuple]], dict[str, int]]:
    """Keep at most one person, technical term, or identifier/acronym per split."""
    unique = {category: [] for category in candidates}
    excluded = {category: 0 for category in candidates}
    seen: set[str] = set()
    for category in ("names", "domain_terms", "phone_id_acronym", "numbers", "dates_times", "currency"):
        for row in candidates[category]:
            article, _sentence, target, _accepted = row
            if category == "names":
                entity = re.sub(r"[^a-z0-9]+", "", re.sub(r"\s*\([^)]*\)\s*$", "", article["title"], flags=re.I).casefold())
                key = "person:" + entity
            elif category == "domain_terms":
                key = "term:" + fold_token(target)
            elif category == "phone_id_acronym":
                identifier = re.sub(r"[^A-Za-z0-9]", "", target).upper()
                key = "acronym:" + identifier
            else:
                key = ""
            if key and key in seen:
                excluded[category] += 1
                continue
            if key:
                seen.add(key)
            unique[category].append(row)
    return unique, excluded


def _article_revision_ids(titles: list[str]) -> dict[str, str]:
    cache = {"revision": REVISION, "cutoff": REVISION_CUTOFF, "revisions": {}}
    if REVISION_CACHE.is_file():
        cached = json.loads(REVISION_CACHE.read_text(encoding="utf-8"))
        if cached.get("revision") == REVISION and cached.get("cutoff") == REVISION_CUTOFF:
            cache = cached
    found: dict[str, str] = dict(cache["revisions"])

    def historical(title: str) -> tuple[str, str | None]:
        params = urlencode({
            "action": "query", "prop": "revisions", "titles": title,
            "rvprop": "ids", "rvstart": REVISION_CUTOFF, "rvdir": "older", "rvlimit": 1,
            "maxlag": 5, "format": "json", "formatversion": 2,
        })
        response = _json("https://en.wikipedia.org/w/api.php?" + params)
        page = next(iter(response.get("query", {}).get("pages", [])), {})
        revisions = page.get("revisions", [])
        if revisions:
            time.sleep(1)
            return title.casefold(), str(revisions[0]["revid"])
        redirects = response.get("query", {}).get("normalized", []) + response.get("query", {}).get("redirects", [])
        if redirects:
            return historical(redirects[0]["to"])
        return title.casefold(), None

    pending = [title for title in dict.fromkeys(titles) if title.casefold() not in found]
    with ThreadPoolExecutor(max_workers=1) as pool:
        futures = {pool.submit(historical, title): title for title in pending}
        for index, future in enumerate(as_completed(futures), start=1):
            title, revid = future.result()
            if revid:
                found[title] = revid
                cache["revisions"] = found
                REVISION_CACHE.parent.mkdir(parents=True, exist_ok=True)
                REVISION_CACHE.write_text(json.dumps(cache, sort_keys=True), encoding="utf-8")
            if index % 25 == 0 or index == len(futures):
                print(f"Resolved pre-dump revisions for {index}/{len(futures)} uncached candidate articles", flush=True)
    return found


def build(groups: int = SAMPLE_ROW_GROUPS, seed: int = SEED,
          excluded_targets: set[str] | None = None) -> tuple[list[Item], dict[str, int], list[str]]:
    _verify_revision()
    lexicon = _load_wikipron()
    categories = ("numbers", "dates_times", "currency", "phone_id_acronym", "names", "domain_terms")
    cache_path = ROOT / f"data/external/wikipedia-natural-candidates-amendment6-g{groups}-s{seed}.json"
    frequency_fn = _wordfreq_zipf
    if cache_path.is_file():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if cached.get("revision") != REVISION or cached.get("extractor_version") != EXTRACTOR_VERSION:
            raise ValueError("Amendment 6 candidate cache does not match the pinned source or builder rules")
        candidates = {category: [({"id": row["article_id"], "title": row["article_title"]},
                                  row["sentence"], row["target"], row["accepted_spoken"])
                       for row in cached["candidates"][category]] for category in categories}
        funnel = cached["funnel"]
        unlabeled = {category: set(cached["unlabeled"].get(category, [])) for category in categories}
        sentences_scanned = cached["sentences_scanned"]
        print(f"Reusing Amendment 6 candidates from {cache_path.relative_to(ROOT)}", flush=True)
    else:
        candidates = None

    if candidates is None:
        articles = _sampled_articles(groups, seed)
        domain_pattern = _domain_pattern(lexicon, apply_frequency=False, require_pronunciation=False)
        frequencies = {term.casefold(): frequency_fn(term) for term in DOMAIN_TERMS}
        candidates = {category: [] for category in categories}
        seen: set[tuple[str, str, str, str]] = set()
        unlabeled = {category: set() for category in categories}
        funnel = {category: {"raw": 0, "rule_excluded": 0, "unlabelable": 0}
                  for category in categories}
        sentences_scanned = 0
        randomizer = random.Random(seed + 1)
        randomizer.shuffle(articles)

        for article_index, article in enumerate(articles, start=1):
            title, text = article["title"], article["text"]
            person_name = _full_person_name(title, text)
            clean_title = re.sub(r"\s*\([^)]*\)\s*$", "", title).strip()
            for sentence in sentence_texts(text):
                sentences_scanned += 1
                words = word_count(sentence)
                if not 8 <= words <= 40:
                    continue
                spans_by_category, target_stats = numeric_targets_with_stats(sentence)
                for category in ("numbers", "dates_times", "currency", "phone_id_acronym"):
                    funnel[category]["raw"] += target_stats[category]["raw"]
                    funnel[category]["rule_excluded"] += target_stats[category]["excluded"]
                for category, spans in spans_by_category.items():
                    for target in spans:
                        parsed = parse_natural_target(category, target)
                        if not parsed:
                            unlabeled[category].add(target)
                            funnel[category]["unlabelable"] += 1
                            continue
                        key = (category, str(article["id"]), sentence, target)
                        if key not in seen:
                            candidates[category].append((article, sentence, target, parsed[1]))
                            seen.add(key)
                name_target = _title_span(clean_title, sentence)
                if name_target:
                    funnel["names"]["raw"] += 1
                    if person_name is None or name_target.casefold() != person_name.casefold():
                        funnel["names"]["rule_excluded"] += 1
                    else:
                        ipa = _full_ipa(person_name, lexicon)
                        if not ipa:
                            funnel["names"]["unlabelable"] += 1
                            unlabeled["names"].add(person_name)
                        else:
                            key = ("names", str(article["id"]), sentence, person_name)
                            if key not in seen:
                                candidates["names"].append((article, sentence, name_target, ipa))
                                seen.add(key)
                for domain_match in domain_pattern.finditer(sentence):
                    target = domain_match.group()
                    funnel["domain_terms"]["raw"] += 1
                    zipf = frequencies[target.casefold()]
                    if zipf <= 0 or zipf > DOMAIN_MAX_ZIPF:
                        funnel["domain_terms"]["rule_excluded"] += 1
                        continue
                    if not _domain_term_eligible(target, sentence, frequency_fn):
                        funnel["domain_terms"]["rule_excluded"] += 1
                        continue
                    ipa = _full_ipa(target, lexicon)
                    if not ipa:
                        funnel["domain_terms"]["unlabelable"] += 1
                        unlabeled["domain_terms"].add(target)
                        continue
                    key = ("domain_terms", str(article["id"]), sentence, target)
                    if key not in seen:
                        candidates["domain_terms"].append((article, sentence, target, ipa))
                        seen.add(key)
            if article_index % 5000 == 0:
                print(f"Scanned {article_index}/{len(articles)} sampled articles; sentences={sentences_scanned}", flush=True)
        cached = {
            "revision": REVISION,
            "extractor_version": EXTRACTOR_VERSION,
            "sentences_scanned": sentences_scanned,
            "funnel": funnel,
            "candidates": {category: [
                {"article_id": row[0]["id"], "article_title": row[0]["title"],
                 "sentence": row[1], "target": row[2], "accepted_spoken": row[3]}
                for row in candidates[category]] for category in categories},
            "unlabeled": {category: sorted(spans) for category, spans in unlabeled.items()},
        }
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cached, ensure_ascii=False), encoding="utf-8")

    candidates, duplicate_counts = _dedupe_entity_candidates(candidates)
    randomizer = random.Random(seed + 1)
    excluded = {target.casefold() for target in (excluded_targets or set())}
    for category in categories:
        candidates[category] = [row for row in candidates[category] if row[2].casefold() not in excluded]
        randomizer.shuffle(candidates[category])
    selected: dict[str, list[tuple[dict, str, str, list[str]]]] = {}
    revision_screen: dict[str, dict[str, int]] = {}
    revisions: dict[str, str] = {}
    for category in categories:
        available = candidates[category]
        valid: list[tuple[dict, str, str, list[str]]] = []
        cursor = 0
        while cursor < len(available) and len(valid) < 60:
            stop = min(len(available), cursor + max(20, (60 - len(valid)) + 10))
            batch = available[cursor:stop]
            batch_titles = list(dict.fromkeys(row[0]["title"] for row in batch))
            revisions.update(_article_revision_ids(batch_titles))
            valid.extend(row for row in batch if row[0]["title"].casefold() in revisions)
            cursor = stop
        selected[category] = valid[:60]
        checked = min(cursor, len(available))
        revision_screen[category] = {
            "checked": checked,
            "valid": len(valid),
            "missing": checked - len(valid),
            "unexamined": len(available) - checked,
        }

    shortfalls = {category: len(rows) for category, rows in selected.items() if len(rows) < 60}

    items: list[Item] = []
    counters = {category: 0 for category in categories}
    for category in categories:
        for article, sentence, target, accepted in selected[category]:
            revision_id = revisions.get(article["title"].casefold())
            if not revision_id:
                raise ValueError(f"no pre-dump Wikipedia revision found for article {article['title']!r}")
            counters[category] += 1
            if category == "names":
                parsed = (target, accepted)
            elif category == "domain_terms":
                parsed = (target, accepted)
            else:
                parsed = parse_natural_target(category, target)
                if not parsed:
                    unlabeled[category].add(target)
                    continue
            items.append(Item(
                id=f"natural-{category}-{counters[category]:04d}", category=category, written=sentence,
                target_span=target, value=parsed[0], accepted_spoken=parsed[1], split="natural",
                source="wikipedia", reviewed=False, article_title=article["title"], revision_id=revision_id,
            ))
    counts = {category: sum(item.category == category for item in items) for category in categories}
    write_jsonl(items, OUTPUT)

    print(f"Sentences scanned: {sentences_scanned}")
    print(f"Domain frequency source: {DOMAIN_FREQUENCY_SOURCE}; wordlist={DOMAIN_WORDLIST}; maximum Zipf={DOMAIN_MAX_ZIPF}")
    print("Sequential funnel per category: raw candidates -> rule-eligible -> parser-labelable -> unique pool -> revision-screened -> sampled")
    for category in categories:
        raw = funnel[category]["raw"]
        rule_excluded = funnel[category]["rule_excluded"]
        after_rules = max(0, raw - rule_excluded)
        unlabelable = funnel[category]["unlabelable"]
        parser_labeled = max(0, after_rules - unlabelable)
        duplicates = duplicate_counts[category]
        after_unique = max(0, parser_labeled - duplicates)
        revision = revision_screen[category]
        sampled = counts[category]
        print(f"{category}: raw {raw}; rules excluded {rule_excluded}; rule-eligible {after_rules}; "
              f"parser-unlabelable {unlabelable}; parser-labelable {parser_labeled}; "
              f"duplicate entities/terms/acronyms {duplicates}; unique pool {after_unique}; "
              f"revision checked {revision['checked']}; no pre-cutoff revision {revision['missing']}; "
              f"revision-valid in checked pool {revision['valid']}; "
              f"not checked after 60-item quota {revision['unexamined']}; sampled {sampled}")
    print(f"Wrote {len(items)} natural items to {OUTPUT.relative_to(ROOT)} (seed={seed})")
    for category in categories:
        print(f"Final {category}: {counts[category]}/60")
    print(f"Shortfalls (no rule relaxed): {json.dumps(shortfalls, sort_keys=True)}")
    return items, counts, sorted({f"{category}: {span}" for category, spans in unlabeled.items() for span in spans})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", type=int, default=SAMPLE_ROW_GROUPS,
                        help="number of uniformly sampled parquet row groups from the full English dump")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--exclude-target", action="append", default=[],
                        help="written spans identified as overlapping controlled items; may be repeated")
    args = parser.parse_args()
    result, counts, unlabeled = build(args.groups, args.seed, set(args.exclude_target))
    print(f"Wrote {len(result)} natural items to {OUTPUT.relative_to(ROOT)} (seed={args.seed})")
    for category, count in counts.items():
        print(f"{category}: {count}")
    print(f"Unlabeled spans dropped by written-form parser: {len(unlabeled)}")
    for span in unlabeled:
        print(f"DROP {span}")
