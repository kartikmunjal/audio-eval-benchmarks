"""Final natural-split rater evaluation: prepare blind packet, rate, then score."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.items.natural_labels import parse_natural_target
from sfbench.git_guard import ensure_clean_git_tree

DATA = ROOT / "data/heldout/natural.jsonl"
HANDCHECKS = ROOT / "data/handchecks"
PACKET = HANDCHECKS / "natural_rater_packet.jsonl"
ID_MAP = HANDCHECKS / "natural_rater_id_map.jsonl"
PARSER = HANDCHECKS / "natural_rater_parser.jsonl"
QWEN = HANDCHECKS / "natural_rater_qwen_rebuild.jsonl"
CLAUDE = HANDCHECKS / "natural_rater_claude.jsonl"
PROMPT = HANDCHECKS / "natural_qwen_rater_prompt.txt"
ADJUDICATION = HANDCHECKS / "natural_adjudication.jsonl"
AGREEMENT_REPORT = ROOT / "results/validation/natural_agreement.txt"
CATEGORIES = ("numbers", "dates_times", "currency", "phone_id_acronym", "names", "domain_terms")
SEED = 20261209
PACKET_SEED = 20261212
MODEL_REPO = "Qwen/Qwen2.5-7B-Instruct-GGUF"
MODEL_REVISION = "bb5d59e06d9551d752d08b292a50eb208b07ab1f"
MODEL_DIR = ROOT / "models/qwen"
MODEL_FILES = (
    "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
    "qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf",
)
MODEL_SHA256 = (
    "dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db",
    "539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a",
)
LLAMA_DIR = ROOT / "vendor/llama.cpp/llama-b12939"
LLAMA_SERVER = LLAMA_DIR / "llama-server"
LLAMA_ARCHIVE = ROOT / "vendor/llama.cpp/llama-b12939-bin-ubuntu-x64.tar.gz"
LLAMA_TAG = "b12939"
LLAMA_ARCHIVE_SHA256 = "eebe8be35ecdb31d4c34ee1c80bcc3e8b197c5373874a37818e170d60679cdd6"
LLAMA_SERVER_SHA256 = "4ef9692fff41516d4ff02d884bc6fbd80896f188d20ac3fb92cb6349d25b024a"
BACKEND = "CPU"
THREADS = 8
CONTEXT_SIZE = 2048
PORT = 18081
TEMPERATURE = 0.0
MAX_TOKENS = 64
SERVER_LOG = Path("/tmp/natural-qwen-llama-server.log")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def commit() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout.strip()


def metadata(path: Path, system: str, version: str, seed: int = SEED) -> dict:
    return {"_meta": True, "item_set_fingerprint": fingerprint(DATA), "git_commit": commit(),
            "systems": [{"name": system, "version": version}], "seed": seed,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "result_file": str(path.relative_to(ROOT))}


def prepare() -> None:
    # This is the final-evaluation entry point and the only code in this script
    # that opens the held-out natural split.
    rows = read_jsonl(DATA)
    packet, parser_rows, id_map = [], [], []
    import random
    rng = random.Random(PACKET_SEED)
    opaque_ids = set()
    for row in rows:
        opaque_id = f"{rng.getrandbits(32):08x}"
        while opaque_id in opaque_ids:
            opaque_id = f"{rng.getrandbits(32):08x}"
        opaque_ids.add(opaque_id)
        packet.append({"id": opaque_id, "sentence": row["written"], "span": row["target_span"]})
        id_map.append({"id": opaque_id, "item_id": row["id"], "category": row["category"]})
        category = row["category"]
        if category in {"names", "domain_terms"}:
            value = row["value"]
        else:
            parsed = parse_natural_target(category, row["target_span"])
            value = parsed[0] if parsed else None
        parser_rows.append({"item_id": opaque_id, "category": category, "value": value,
                            "usable": bool(value is not None)})
    rng.shuffle(packet)
    HANDCHECKS.mkdir(parents=True, exist_ok=True)
    PACKET.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in packet), encoding="utf-8")
    ID_MAP.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in id_map), encoding="utf-8")
    PARSER.write_text(json.dumps(metadata(PARSER, "sfbench natural written-form parser", "project code")) + "\n" +
                      "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in parser_rows), encoding="utf-8")
    print(f"Blind packet rows: {len(packet)}")
    for category in CATEGORIES:
        print(f"Blind packet rows in category {category}: "
              f"{sum(row['category'] == category for row in parser_rows)}")
    print(f"Parser rater rows: {len(parser_rows)}")
    print(f"Claude ratings path: {CLAUDE.relative_to(ROOT)} (prepare does not write to this file)")


def normalize_value(category: str, value: object) -> str | None:
    if value is None:
        return None
    value = " ".join(str(value).strip().split())
    if category == "not_a_target":
        return None
    if category == "numbers":
        value = value.replace(",", "")
        value = re.sub(r"(?i)(st|nd|rd|th)$", "", value)
        try:
            from decimal import Decimal
            return format(Decimal(value).normalize(), "f").removesuffix(".0")
        except Exception:
            return value
    if category == "dates_times":
        return value.upper()
    if category == "currency":
        match = re.fullmatch(r"([\d,]+(?:\.\d+)?)\s+([A-Za-z]{3})", value)
        if match:
            from decimal import Decimal
            return f"{format(Decimal(match.group(1).replace(',', '')).normalize(), 'f')} {match.group(2).upper()}"
        return value.upper()
    if category == "phone_id_acronym":
        return re.sub(r"[^A-Za-z0-9]", "", value).upper()
    if category in {"names", "domain_terms"}:
        return value
    return value


def _http_json(method: str, url: str, payload: dict | None = None, timeout: float = 30) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = Request(url, data=body, method=method,
                      headers={"Content-Type": "application/json"} if body is not None else {})
    with urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _write_qwen_header(header: dict, rows: list[dict]) -> None:
    temporary = QWEN.with_suffix(".jsonl.tmp")
    with temporary.open("w", encoding="utf-8") as stream:
        stream.write(json.dumps(header, ensure_ascii=False) + "\n")
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(temporary, QWEN)


def _parse_qwen_reply(item_id: str, raw_reply: str) -> dict:
    try:
        answer = json.loads(raw_reply)
        category = answer.get("category")
        if category not in (*CATEGORIES, "not_a_target"):
            raise ValueError("invalid category")
        if not isinstance(answer.get("usable"), bool):
            raise ValueError("usable must be a boolean")
        value = normalize_value(category, answer.get("value"))
        if category == "not_a_target":
            if answer.get("value") is not None:
                raise ValueError("not_a_target value must be null")
            value = None
        elif value is None:
            raise ValueError("target category requires a normalized value")
        return {"item_id": item_id, "category": category, "value": value,
                "usable": answer["usable"], "parse_error": False}
    except (ValueError, TypeError, json.JSONDecodeError, AttributeError):
        return {"item_id": item_id, "category": "parse_error", "value": None,
                "usable": False, "parse_error": True, "raw_reply": raw_reply}


def run_qwen() -> None:
    packet = read_jsonl(PACKET)
    if not packet or len(packet) > 360:
        raise SystemExit(f"Expected between 1 and 360 rows in the frozen packet; found {len(packet)}")
    model_paths = [MODEL_DIR / name for name in MODEL_FILES]
    hashes = {}
    for path, expected in zip(model_paths, MODEL_SHA256):
        if not path.is_file():
            raise SystemExit(f"Missing local Qwen model file: {path}")
        actual = fingerprint(path)
        if actual != expected:
            raise SystemExit(f"SHA-256 mismatch for {path.name}: {actual}")
        hashes[path.name] = actual
    if not LLAMA_SERVER.is_file() or fingerprint(LLAMA_SERVER) != LLAMA_SERVER_SHA256:
        raise SystemExit("llama-server binary missing or SHA-256 differs from docs/MODELS.md")
    archive_hash = fingerprint(LLAMA_ARCHIVE)
    if archive_hash != LLAMA_ARCHIVE_SHA256:
        raise SystemExit(f"llama.cpp archive SHA-256 mismatch: {archive_hash}")

    prompt_text = PROMPT.read_text(encoding="utf-8")
    prompt_hash = fingerprint(PROMPT)
    item_ids = [item["id"] for item in packet]
    rows: list[dict] = []
    header = None
    if QWEN.exists() and QWEN.stat().st_size:
        existing = read_jsonl(QWEN)
        if not existing or not existing[0].get("_meta"):
            raise SystemExit("Existing Qwen output has no valid run metadata; refusing to overwrite it")
        header = existing[0]
        rows = existing[1:]
        expected_ids = set(item_ids)
        if len({row.get("item_id") for row in rows}) != len(rows) or not {
                row.get("item_id") for row in rows}.issubset(expected_ids):
            raise SystemExit("Existing Qwen output contains duplicate or unexpected item ids")
        if header.get("prompt_sha256") != prompt_hash or header.get("model_files") != hashes:
            raise SystemExit("Prompt or model differs from the interrupted Qwen run")
        if header.get("end_timestamp"):
            raise SystemExit("Qwen output is already complete")
    else:
        header = metadata(QWEN, MODEL_REPO, f"revision:{MODEL_REVISION};quantization:Q4_K_M")
        header.update({
            "model_files": hashes, "qwen_revision": MODEL_REVISION,
            "llama_cpp_tag": LLAMA_TAG, "llama_archive": LLAMA_ARCHIVE.name,
            "llama_archive_sha256": archive_hash,
            "llama_server_binary_sha256": LLAMA_SERVER_SHA256,
            "backend": BACKEND, "threads": THREADS, "context_size": CONTEXT_SIZE,
            "seed": SEED, "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
            "prompt_file": str(PROMPT.relative_to(ROOT)), "prompt_sha256": prompt_hash,
            "start_timestamp": datetime.now(timezone.utc).isoformat(),
            "end_timestamp": None, "total_run_seconds": None,
        })
        QWEN.parent.mkdir(parents=True, exist_ok=True)
        _write_qwen_header(header, rows)

    done = {row["item_id"] for row in rows}
    missing = [item for item in packet if item["id"] not in done]
    print(f"Resuming Qwen rater: {len(rows)}/{len(packet)} already written; {len(missing)} remain", flush=True)
    if not missing:
        started = datetime.fromisoformat(header["start_timestamp"])
        header["end_timestamp"] = datetime.now(timezone.utc).isoformat()
        header["total_run_seconds"] = (datetime.fromisoformat(header["end_timestamp"]) - started).total_seconds()
        _write_qwen_header(header, rows)
        _print_qwen_counts(rows, header["total_run_seconds"])
        return

    command = [str(LLAMA_SERVER), "--model", str(model_paths[0]),
               "--host", "127.0.0.1", "--port", str(PORT),
               "--ctx-size", str(CONTEXT_SIZE), "--threads", str(THREADS),
               "--seed", str(SEED), "--n-gpu-layers", "0", "--parallel", "1", "--jinja"]
    environment = os.environ.copy()
    prior_library_path = environment.get("LD_LIBRARY_PATH", "")
    environment["LD_LIBRARY_PATH"] = str(LLAMA_DIR) + (":" + prior_library_path if prior_library_path else "")
    SERVER_LOG.parent.mkdir(parents=True, exist_ok=True)
    server = None
    with SERVER_LOG.open("ab") as server_log:
        try:
            server = subprocess.Popen(command, cwd=ROOT, env=environment,
                                      stdout=server_log, stderr=subprocess.STDOUT)
            base_url = f"http://127.0.0.1:{PORT}"
            health_url = base_url + "/v1/health"
            ready = False
            health_deadline = time.monotonic() + 900
            while time.monotonic() < health_deadline:
                if server.poll() is not None:
                    raise RuntimeError(f"llama-server exited with status {server.returncode}; see {SERVER_LOG}")
                try:
                    health = _http_json("GET", health_url, timeout=3)
                    if health.get("status") == "ok":
                        ready = True
                        break
                except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError):
                    pass
                time.sleep(1)
            if not ready:
                raise TimeoutError(f"llama-server did not report ready at {health_url}; see {SERVER_LOG}")
            # The extracted release has no separate API manual. Verify the
            # running server's own model route before sending chat requests.
            models = _http_json("GET", base_url + "/v1/models")
            model_id = models["data"][0]["id"]
            version = (f"repo:{MODEL_REPO};revision:{MODEL_REVISION};quantization:Q4_K_M;"
                       f"llama.cpp:{LLAMA_TAG};server_sha256:{LLAMA_SERVER_SHA256}")
            header["systems"] = [{"name": MODEL_REPO, "version": version}]
            header["llama_model_id"] = model_id
            _write_qwen_header(header, rows)

            with QWEN.open("a", encoding="utf-8") as output:
                for item in missing:
                    prompt = prompt_text.format(sentence=item["sentence"], span=item["span"])
                    payload = {
                        "model": model_id,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": TEMPERATURE, "seed": SEED,
                        "max_tokens": MAX_TOKENS,
                    }
                    response = _http_json("POST", base_url + "/v1/chat/completions",
                                          payload=payload, timeout=3600)
                    raw_reply = response["choices"][0]["message"]["content"]
                    result = _parse_qwen_reply(item["id"], raw_reply)
                    output.write(json.dumps(result, ensure_ascii=False) + "\n")
                    output.flush()
                    os.fsync(output.fileno())
                    rows.append(result)
                    print(f"Qwen rated {len(rows)}/{len(packet)}: {item['id']}; "
                          f"category={result['category']}; usable={result['usable']}; "
                          f"parse_error={result['parse_error']}", flush=True)
            header["end_timestamp"] = datetime.now(timezone.utc).isoformat()
            started = datetime.fromisoformat(header["start_timestamp"])
            header["total_run_seconds"] = (datetime.fromisoformat(header["end_timestamp"]) - started).total_seconds()
            _write_qwen_header(header, rows)
            _print_qwen_counts(rows, header["total_run_seconds"])
        finally:
            if server is not None and server.poll() is None:
                server.terminate()
                try:
                    server.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()


def _print_qwen_counts(rows: list[dict], runtime: float) -> None:
    print(f"Rows written: {len(rows)}")
    for category in (*CATEGORIES, "not_a_target", "parse_error"):
        print(f"Rows in category {category}: {sum(row['category'] == category for row in rows)}")
    print(f"Usable true: {sum(row.get('usable') is True for row in rows)}")
    print(f"Usable false: {sum(row.get('usable') is False for row in rows)}")
    print(f"Parse errors: {sum(row.get('parse_error') is True for row in rows)}")
    print(f"Total run time seconds: {runtime:.3f}")


def cohens_kappa(a: list[str], b: list[str]) -> float:
    if not a:
        return float("nan")
    labels = sorted(set(a) | set(b))
    observed = sum(x == y for x, y in zip(a, b)) / len(a)
    expected = sum((a.count(label) / len(a)) * (b.count(label) / len(b)) for label in labels)
    return (observed - expected) / (1 - expected) if expected < 1 else float("nan")


def fleiss_kappa(triples: list[list[str]]) -> float:
    if not triples:
        return float("nan")
    labels = sorted({label for row in triples for label in row})
    n, raters = len(triples), len(triples[0])
    proportions = {label: sum(row.count(label) for row in triples) / (n * raters) for label in labels}
    observed = sum((sum(count * count for count in
                        [row.count(label) for label in labels]) - raters) /
                   (raters * (raters - 1)) for row in triples) / n
    expected = sum(value * value for value in proportions.values())
    return (observed - expected) / (1 - expected) if expected < 1 else float("nan")


def bootstrap_ci(values: list[float], statistic, seed: int = SEED) -> tuple[float, float]:
    import random
    if not values:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    samples = []
    for _ in range(10_000):
        sample = [values[rng.randrange(len(values))] for _ in values]
        result = statistic(sample)
        if math.isfinite(result):
            samples.append(result)
    samples.sort()
    if not samples:
        return float("nan"), float("nan")
    return samples[int(.025 * (len(samples) - 1))], samples[int(.975 * (len(samples) - 1))]


def value_is_valid(category: str, value: object) -> bool:
    """Check a rater value against the committed prompt's format rules."""
    if category == "not_a_target":
        return value is None
    if not isinstance(value, str) or not value or value.strip() != value:
        return False
    if category == "numbers":
        return re.fullmatch(r"-?\d+(?:\.\d+)?", value) is not None
    if category == "dates_times":
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            try:
                date.fromisoformat(value)
                return True
            except ValueError:
                return False
        return re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?: (?:AM|PM))?", value) is not None
    if category == "currency":
        return re.fullmatch(r"\d+(?:\.\d+)? [A-Z]{3}", value) is not None
    if category == "phone_id_acronym":
        return re.fullmatch(r"[A-Z0-9]+", value) is not None
    if category in {"names", "domain_terms"}:
        return True
    return False


def _print_stat(label: str, items: list[dict], statistic, report: list[str]) -> None:
    point = statistic(items)
    lo, hi = bootstrap_ci(items, statistic)
    line = f"{label}: {point:.6f} (95% bootstrap CI {lo:.6f}, {hi:.6f}; n={len(items)})"
    print(line)
    report.append(line)


def _rater_key_rows(rows: list[dict], id_field: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        opaque_id = row.get(id_field)
        if not isinstance(opaque_id, str) or opaque_id in result:
            raise SystemExit(f"Rater file has a missing or duplicate {id_field}.")
        result[opaque_id] = dict(row)
    return result


def _value_pair_included(left: dict, right: dict) -> bool:
    left_invalid = left["invalid_value"] or left["parse_error"]
    right_invalid = right["invalid_value"] or right["parse_error"]
    return ((left["category"] == right["category"] and left["usable"] and right["usable"])
            or left_invalid or right_invalid)


def _value_pair_agrees(left: dict, right: dict) -> bool:
    return (left["category"] == right["category"] and
            not left["invalid_value"] and not right["invalid_value"] and
            not left["parse_error"] and not right["parse_error"] and
            left["usable"] and right["usable"] and left["value"] == right["value"])


def _value_triple_included(triple: list[dict]) -> bool:
    has_invalid = any(r["invalid_value"] or r["parse_error"] for r in triple)
    same_category = len({r["category"] for r in triple}) == 1
    all_usable = all(r["usable"] for r in triple)
    return (same_category and all_usable) or has_invalid


def _value_triple_agrees(triple: list[dict]) -> bool:
    return (len({r["category"] for r in triple}) == 1 and
            all(not r["invalid_value"] and not r["parse_error"] and r["usable"] for r in triple) and
            len({r["value"] for r in triple}) == 1)


def score() -> None:
    files = (PARSER, QWEN, CLAUDE)
    if not all(path.is_file() and path.stat().st_size for path in files):
        raise SystemExit("Claude ratings are not in place yet; agreement statistics were not computed.")
    all_raters = [read_jsonl(path) for path in files]
    parsed = [rows[1:] if rows and rows[0].get("_meta") else rows for rows in all_raters]
    maps = [
        _rater_key_rows(parsed[0], "item_id"),
        _rater_key_rows(parsed[1], "item_id"),
        _rater_key_rows(parsed[2], "id"),
    ]
    id_map_rows = read_jsonl(ID_MAP)
    opaque_to_source = {row["id"]: row for row in id_map_rows}
    if len(opaque_to_source) != len(id_map_rows):
        raise SystemExit("The opaque ID mapping contains duplicate ids.")
    opaque_ids = list(opaque_to_source)
    ids = set(opaque_ids)
    if any(set(mapping) != ids for mapping in maps):
        raise SystemExit("Rater outputs must contain the same item ids.")
    packet_rows = read_jsonl(PACKET)
    packet = {row["id"]: row for row in packet_rows}
    if len(packet) != len(packet_rows) or set(packet) != ids:
        raise SystemExit("The packet and opaque ID mapping do not contain identical ids.")

    records = []
    invalid_counts = [0, 0, 0]
    parse_error_counts = [0, 0, 0]
    for opaque_id in opaque_ids:
        source = opaque_to_source[opaque_id]
        triple = []
        for index, rater_map in enumerate(maps):
            row = rater_map[opaque_id]
            category = row.get("category")
            if not isinstance(category, str):
                raise SystemExit(f"Rater row {opaque_id} has no category string.")
            if not isinstance(row.get("usable"), bool):
                raise SystemExit(f"Rater row {opaque_id} has no boolean usable field.")
            parse_error = bool(row.get("parse_error", False) or category == "parse_error")
            invalid_value = False if parse_error else not value_is_valid(category, row.get("value"))
            if parse_error:
                parse_error_counts[index] += 1
            elif invalid_value:
                invalid_counts[index] += 1
            normalized = row.get("value") if invalid_value or parse_error else normalize_value(category, row.get("value"))
            triple.append({
                "category": category, "value": normalized, "usable": row["usable"],
                "invalid_value": invalid_value, "parse_error": parse_error,
            })
        records.append({
            "opaque_id": opaque_id, "item_id": source["item_id"],
            "natural_category": source["category"],
            "sentence": packet[opaque_id]["sentence"], "span": packet[opaque_id]["span"],
            "raters": triple,
        })

    report: list[str] = []
    def emit(line: str) -> None:
        print(line)
        report.append(line)

    emit("Three-rater category and value agreement (10,000 item bootstrap resamples; seed 20261209)")
    rater_names = ("parser", "Qwen", "Claude")
    for name, invalid_count, parse_count in zip(rater_names, invalid_counts, parse_error_counts):
        emit(f"{name} invalid values: {invalid_count}; parse errors: {parse_count}")
    claude_invalid = [
        (record["opaque_id"], record["raters"][2]["value"])
        for record in records if record["raters"][2]["invalid_value"]
    ]
    emit("Claude invalid ids and values: " + json.dumps(claude_invalid, ensure_ascii=False))
    emit("Invalid values and parse errors count as value disagreements; parse errors remain category labels.")

    pairs = ((0, 1, "parser / Qwen"), (0, 2, "parser / Claude"), (1, 2, "Qwen / Claude"))
    emit("[pooled]")
    for left, right, pair_name in pairs:
        _print_stat(f"Cohen kappa {pair_name}", records,
                    lambda rs, l=left, r=right: cohens_kappa(
                        [record["raters"][l]["category"] for record in rs],
                        [record["raters"][r]["category"] for record in rs]), report)
    _print_stat("Fleiss kappa", records,
                lambda rs: fleiss_kappa([[rater["category"] for rater in record["raters"]]
                                         for record in rs]), report)
    for left, right, pair_name in pairs:
        eligible = [record for record in records if _value_pair_included(
            record["raters"][left], record["raters"][right])]
        _print_stat(f"Pooled exact value agreement {pair_name}", eligible,
                    lambda rs, l=left, r=right: sum(
                        _value_pair_agrees(record["raters"][l], record["raters"][r])
                        for record in rs) / len(rs) if rs else float("nan"), report)
    eligible_all = [record for record in records if _value_triple_included(record["raters"])]
    _print_stat("Pooled three-way exact value agreement", eligible_all,
                lambda rs: sum(_value_triple_agrees(record["raters"]) for record in rs) / len(rs)
                if rs else float("nan"), report)

    confusion_labels = (*CATEGORIES, "not_a_target", "parse_error")
    emit("Three-way pairwise category confusion matrices (rows=left rater; columns=right rater):")
    for left, right, pair_name in pairs:
        matrix = [[sum(record["raters"][left]["category"] == row_label and
                       record["raters"][right]["category"] == column_label
                       for record in records)
                   for column_label in confusion_labels]
                  for row_label in confusion_labels]
        emit(f"[{pair_name}]")
        emit("| left \\ right | " + " | ".join(confusion_labels) + " |")
        emit("|---|" + "---:|" * len(confusion_labels))
        for label, counts in zip(confusion_labels, matrix):
            emit("| " + label + " | " + " | ".join(str(count) for count in counts) + " |")

    emit("Per-parser-category agreement share (bootstrap CI over items):")
    for category in CATEGORIES:
        subset = [record for record in records if record["raters"][0]["category"] == category]
        emit(f"[parser label={category}; n={len(subset)}]")
        for rater_index, rater_name in ((1, "Qwen"), (2, "Claude")):
            _print_stat(f"{rater_name} matches parser category", subset,
                        lambda rs, idx=rater_index: sum(
                            record["raters"][idx]["category"] == record["raters"][0]["category"]
                            for record in rs) / len(rs) if rs else float("nan"), report)
    emit("Per-category kappa is undefined when one rater's label is constant; pooled kappas are reported above.")

    accepted, adjudication = [], []
    for record in records:
        raters = record["raters"]
        unanimous = (len({r["category"] for r in raters}) == 1 and
                     len({r["value"] for r in raters}) == 1 and
                     all(r["usable"] is True and not r["invalid_value"] and not r["parse_error"]
                         for r in raters))
        (accepted if unanimous else adjudication).append(record)
    versions = []
    for name, rows in zip(rater_names, all_raters):
        if rows and rows[0].get("_meta"):
            versions.extend(rows[0].get("systems", []))
        else:
            versions.append({"name": name, "version": "user-supplied fresh-chat ratings; model version not recorded"})
    adjudication_meta = metadata(ADJUDICATION, "natural three-rater adjudication", "agreement script")
    adjudication_meta["systems"] = versions
    ADJUDICATION.write_text(json.dumps(adjudication_meta) + "\n" +
                            "".join(json.dumps({
                                "item_id": record["item_id"],
                                "sentence": record["sentence"],
                                "span": record["span"],
                                "parser": record["raters"][0],
                                "qwen": record["raters"][1],
                                "claude": record["raters"][2],
                            }, ensure_ascii=False) + "\n"
                                     for record in adjudication), encoding="utf-8")
    emit("Acceptance by natural category:")
    for category in CATEGORIES:
        category_records = [record for record in records if record["natural_category"] == category]
        accepted_count = sum(record in accepted for record in category_records)
        queued_count = sum(record in adjudication for record in category_records)
        emit(f"{category}: accepted={accepted_count}; queued={queued_count}")
    emit(f"Accepted by unanimous rule: {len(accepted)}")
    emit(f"Sent to author adjudication: {len(adjudication)}")

    report_meta = {
        "item_set_fingerprint": fingerprint(DATA),
        "git_commit": commit(),
        "systems": versions,
        "seed": SEED,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    report_lines = [
        "Provenance:",
        f"item_set_fingerprint: {report_meta['item_set_fingerprint']}",
        f"git_commit: {report_meta['git_commit']}",
        f"systems: {json.dumps(report_meta['systems'], ensure_ascii=False)}",
        f"seed: {report_meta['seed']}",
        f"timestamp: {report_meta['timestamp']}",
        "",
        *report,
    ]
    AGREEMENT_REPORT.parent.mkdir(parents=True, exist_ok=True)
    AGREEMENT_REPORT.write_text("\n".join(report_lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_clean_git_tree(root=ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare", help="final evaluation command: prepare blind packet and parser baseline")
    sub.add_parser("run-qwen", help="rate packet with the pinned local Qwen GGUF and llama-server")
    sub.add_parser("score", help="score agreement after all three rater files exist")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
    elif args.command == "run-qwen":
        run_qwen()
    else:
        score()


if __name__ == "__main__":
    main()
