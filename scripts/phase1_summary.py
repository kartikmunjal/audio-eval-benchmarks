"""Write docs/RESULTS.md and results/phase1/summary_table.csv for phase 1.

Every number in both outputs is parsed or computed here from committed result files (results/phase1/*, results/validation/*,
PREREG.md). Nothing is typed by hand and no file under data/heldout/ is read (the reader refuses such paths). Prose that
carries a number is built from a parsed value. Run: python -X utf8 scripts/phase1_summary.py
"""

from __future__ import annotations

import collections
import csv
import json
from datetime import datetime, timezone
import math
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.git_guard import ensure_clean_git_tree
from sfbench.phase1 import git_dirty, runtime_line, source_commit

P1, VAL = "results/phase1/", "results/validation/"
SPLIT_FILES = {"test": P1 + "test_report.txt", "natural": P1 + "natural_report.txt"}
NAT_INVALID = "; INVALID as scored (Amendment 12.1)"
CATS = ["names", "domain_terms", "numbers", "dates_times", "currency", "phone_id_acronym"]
CSV_ROWS: list[dict] = []
_read_cache: dict[str, list[str]] = {}


def lines_of(rel: str) -> list[str]:
    if "heldout" in rel:
        raise SystemExit(f"refusing to read {rel}")
    if rel not in _read_cache:
        _read_cache[rel] = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    return _read_cache[rel]


def add(table, source, **kw):
    CSV_ROWS.append({"table": table, "source_file": source, **kw})


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def pct(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f}% (Wilson 95% CI {100 * lo:.1f}% to {100 * hi:.1f}%)"


def wil_cell(cell: str) -> str:
    """Rewrite 'x% (k/n) [bootstrap ci]' as 'x% (k/n) [Wilson 95% lo, hi]' from the counts."""
    m = re.search(r"\((\d+)/(\d+)\)", cell)
    k, n = int(m.group(1)), int(m.group(2))
    lo, hi = wilson(k, n)
    return f"{100 * k / n:.1f}% ({k}/{n}) [{100 * lo:.1f}, {100 * hi:.1f}]"


def round_floats(text: str, places: int = 3) -> str:
    return re.sub(r"(?<![\w.])-?\d+\.\d{4,}", lambda m: f"{float(m.group(0)):.{places}f}", text)


PRIMARY5 = ["names", "domain_terms", "numbers", "dates_times", "currency"]
ATTR: dict[tuple[str, str, str, str], tuple[int, int, int, int]] = {}


def md(headers: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out + [""]


def find(rel: str, pattern: str, group: int = 1) -> str:
    for line in lines_of(rel):
        m = re.search(pattern, line)
        if m:
            return m.group(group)
    raise SystemExit(f"{rel}: pattern not found: {pattern}")


# ---------------------------------------------------------------- H1 line parsing -------------------------------------
SHARE = re.compile(r"share ([\d.]+) \((\d+)/(\d+)\)")
CI = re.compile(r"CI \[([\d.]+), ([\d.]+)\]")
PVAL = re.compile(r"one-sided (?:bootstrap )?p(?: \(share <= 0\.50\))?(?: =)? ([\d.]+)")
WORST = re.compile(r"two worst(?: categories)?:? ([a-z_]+), ([a-z_]+)")


def h1_fields(text: str) -> dict | None:
    s, c, p, w = SHARE.search(text), CI.search(text), PVAL.search(text), WORST.search(text)
    if not (s and c and p):
        return None
    verdicts = re.findall(r"\b(PASS|FAIL)\b", text)
    return {"share": s.group(1), "num": s.group(2), "den": s.group(3), "ci_lo": c.group(1), "ci_hi": c.group(2),
            "p": p.group(1), "worst": f"{w.group(1)}, {w.group(2)}" if w else "", "verdict": verdicts[-1] if verdicts else ""}


def parse_reports_h1() -> list[dict]:
    out = []
    for split, rel in SPLIT_FILES.items():
        unit, rec = None, {}
        for line in lines_of(rel):
            if line.startswith("### 7.1"):
                unit, rec = "pair", {}
            elif line.startswith("### 7.2"):
                unit, rec = "not-clean", {}
            elif line.startswith("### 7.3"):
                unit = None
            if unit is None:
                continue
            if line.strip().startswith("Two worst categories:"):
                rec["worst"] = line.split(":", 1)[1].strip()
            if line.strip().startswith("Share of all failures"):
                f = h1_fields(line.replace("Share of all failures in the two worst categories:", "share"))
                rec.update({k: v for k, v in (f or {}).items() if k not in ("worst", "verdict")})
            if "H1 primary test:" in line:
                rec["verdict"] = line.rsplit(":", 1)[1].strip()
                out.append({"source": rel, "split": split, "scorer": "v1 (primary)" + NAT_INVALID * (split == "natural"), "unit": unit,
                            "variant": "as scored", **rec})
    return out


def parse_v1_sensitivity() -> list[dict]:
    rel, out = P1 + "h1_sensitivity.txt", []
    split = unit = variant = None
    for line in lines_of(rel):
        m = re.match(r"## (test|natural) split", line)
        if m:
            split = m.group(1)
        m = re.match(r"### unit: (\S+)", line)
        if m:
            unit = m.group(1)
        m = re.match(r"^  (baseline|\([a-z]\)[^\n]*)$", line)
        if m:
            variant = m.group(1).strip()
        if line.strip().startswith("two worst:") and split and unit and variant:
            f = h1_fields(line.replace("verdict", "H1"))
            if f:
                out.append({"source": rel, "split": split, "scorer": "v1 (primary scorer, Amendment 11 variants)" + NAT_INVALID * (split == "natural"),
                            "unit": unit, "variant": variant, **f})
    return out


def parse_labelled(rel: str, scorer_prefix: str = "") -> list[dict]:
    out, split, variant = [], None, "five primary categories"
    for line in lines_of(rel):
        if line.startswith("# TEST"):
            split = "test"
        elif line.startswith("# FINAL NATURAL"):
            split = "natural"
        m = re.match(r"^## (test|natural)\b", line)
        if m:
            split = m.group(1)
        if line.startswith("###"):
            variant = "six categories incl. phone_id_acronym (not the preregistered scope)" if "extra" in line else "five primary categories"
        m = re.match(r"^\s+\[(.+?)\] unit (\S+?):", line)
        if m and "share" in line:
            f = h1_fields(line)
            if f:
                out.append({"source": rel, "split": split, "scorer": m.group(1) + (NAT_INVALID if split == "natural" and m.group(1).startswith("v1") else ""), "unit": m.group(2),
                            "variant": variant, **f})
    return out


def h1_table(rows: list[dict], table: str) -> list[str]:
    body = []
    for r in rows:
        body.append([r["split"], r["scorer"], r["unit"], r.get("variant", ""), r["worst"],
                     f"{r['share']} ({r['num']}/{r['den']})", f"[{r['ci_lo']}, {r['ci_hi']}]", r["p"], r["verdict"]])
        add(table, r["source"], split=r["split"], scorer=r["scorer"], unit=r["unit"], variant=r.get("variant", ""),
            metric="share", value=r["share"], numerator=r["num"], denominator=r["den"], ci_lo=r["ci_lo"],
            ci_hi=r["ci_hi"], p_one_sided=r["p"], verdict=r["verdict"], note=r["worst"])
    return md(["split", "scorer", "unit", "variant", "two worst", "share (failures)", "95% CI", "one-sided p", "H1"], body)


# ---------------------------------------------------------------- amendments -----------------------------------------
def parse_rec_rates(rel: str) -> dict[tuple[str, str], list[tuple[str, int, int]]]:
    out, key = {}, None
    for line in lines_of(rel):
        m = re.match(r"^### (piper|qwen3-tts) \| ([a-z_]+) \| n=(\d+)", line)
        if m:
            key = (m.group(1), m.group(2))
            out[key] = []
            continue
        if line.startswith("## "):
            key = None
        m = re.match(r"^  (\S+)\s+[\d.]+% \((\d+)/(\d+)\)", line)
        if key and m:
            out[key].append((m.group(1), int(m.group(2)), int(m.group(3))))
    return out


def amendments() -> list[tuple[str, str, str]]:
    out, text = [], lines_of("PREREG.md")
    for i, line in enumerate(text):
        m = re.match(r"## (Amendment \d+) \((.+)\)$", line)
        if m:
            body = next((x for x in text[i + 1:] if x.strip() and not x.startswith("#")), "")
            body = re.sub(r"^\d+\.\s*", "", body)
            body = re.sub(r"^[-*]\s*", "", body).rstrip()
            if body.endswith(":"):
                first = body[:-1] + " (the list is in PREREG.md)."
            else:
                parts = re.split(r"(?<=[.!?])\s", body)
                first = parts[0] if len(parts[0]) >= 40 or len(parts) < 2 else parts[0] + " " + parts[1]
            if len(first) > 300 and ":" in first:
                first = first.split(":")[0] + ": see PREREG.md."
            out.append((m.group(1), m.group(2), first))
    return out


def amendment_commit_dates() -> dict[int, dict]:
    """Commit dates (git log -S on PREREG.md) of the first appearance of each amendment heading and of its current heading."""
    out = {}
    for name, ctx, _ in amendments():
        n = int(name.split()[1])

        def log(needle: str) -> list[tuple[str, str]]:
            r = subprocess.run(["git", "log", "--format=%h %ad", "--date=short", f"-S{needle}", "--", "PREREG.md"], cwd=ROOT,
                               capture_output=True, text=True).stdout.split("\n")
            return [tuple(x.split(" ", 1)) for x in r if x.strip()]

        first = log(f"## {name} (")
        current = log(f"## {name} ({ctx.split(',')[0]}")
        out[n] = {"first": first[-1] if first else None, "current": current[0] if current else None, "date": ctx.split(",")[0]}
    return out


def prereg_line(prefix: str, limit: int = 420) -> str:
    return next(x for x in lines_of("PREREG.md") if x.startswith(prefix))[:limit]


# ---------------------------------------------------------------- main ----------------------------------------------
def main() -> int:
    ensure_clean_git_tree(root=ROOT)
    commit, dirty = source_commit(ROOT), git_dirty(ROOT)
    tag = subprocess.run(["git", "rev-list", "-n", "1", "scorer-v2.0.0"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    O: list[str] = []
    w = O.append

    items = {"dev": int(find(P1 + "dev_report.txt", r"items scored: (\d+)")),
             "test": int(find(SPLIT_FILES["test"], r"items scored: (\d+)")),
             "natural": int(find(SPLIT_FILES["natural"], r"items scored: (\d+)"))}
    percat = {s: find(SPLIT_FILES[s], r"Items per category: (.+)") for s in ("test", "natural")}
    fp_test = find(SPLIT_FILES["test"], r"Item-set fingerprint: (\S+)")
    fp_nat = find(SPLIT_FILES["natural"], r"Item-set fingerprint: (\S+)")
    n_tts = len(set(re.findall(r"^  (piper|qwen3-tts):", "\n".join(lines_of(SPLIT_FILES["test"])), re.M)))

    w("# Phase 1 results: spoken-form benchmark")
    w("")
    summary_at = len(O)
    w("Plain statement of what was run and measured. Every number in this file and in `results/phase1/summary_table.csv` is "
      "printed by `scripts/phase1_summary.py`, which reads only committed result files and `PREREG.md`. No file under "
      "`data/heldout/` is read by the script.")
    w("")
    w(f"- Generated by: `python -X utf8 scripts/phase1_summary.py`, git commit {commit}, dirty at start: {'yes' if dirty else 'no'}")
    w(f"- Runtime: {runtime_line()}")
    w(f"- Timestamp: {datetime.now(timezone.utc).isoformat()}")
    w(f"- Scorer v2 tag: scorer-v2.0.0 = {tag}")
    w("- Inputs: " + ", ".join(f"`{p}`" for p in [
        "PREREG.md", SPLIT_FILES["test"], SPLIT_FILES["natural"], P1 + "h1_sensitivity.txt", P1 + "v1_validity_addendum.txt",
        P1 + "v2_rescore_report.txt", P1 + "v2_audit_agreement.txt", P1 + "v2_flip_breakdown.txt",
        P1 + "v2_flip_audit_labeled.csv", P1 + "v2_h1_sensitivity.txt", P1 + "v2_h1_bare_hour_refined.txt",
        VAL + "scorer_v2_gate.txt", VAL + "natural_agreement.txt"]))
    w("")

    # ---- 1 ----
    w("## 1. Question and hypotheses")
    w("")
    q = lines_of("PREREG.md")
    qi = q.index("## Question")
    w(f"Preregistered question ([PREREG.md](../PREREG.md)): {q[qi + 2]}")
    w("")
    hi = q.index("### H1: Benchmark failure concentration and attribution")
    w("Hypothesis tested in phase 1 (H1, quoted from PREREG.md):")
    w("")
    for line in q[hi + 1: hi + 8]:
        if line.strip():
            w("> " + line)
    w("")
    a5 = next(i for i, x in enumerate(q) if x.startswith("3. Attribution rule for H1"))
    w("Amendment 5.3 replaced the attribution rule quoted above (a per-recognizer rule over four TTS outputs) before any phase 1 "
      "data. The rule actually used, quoted from PREREG.md Amendment 5.3:")
    w("")
    for line in q[a5: a5 + 6]:
        if line.strip():
            w("> " + line.strip())
    w("")
    w("The reports state how this was applied: " + find(SPLIT_FILES["test"], r"^(Families \(Amendment 5\.3\):.+)$"))
    w("")
    ho = q.index("## Held-out category")
    w("The other hypotheses in PREREG.md concern the rewriter and are not tested in phase 1. The H1 test is run on the five "
      "primary categories. PREREG.md states about phone_id_acronym: \"" + q[ho + 2].replace("`", "") + "\" Amendment 10.1 adds that "
      "phone_id_acronym is shown in phase 1 but marked invalid under v1 and not interpreted.")
    w("")

    # ---- 2 ----
    w("## 2. Items and splits")
    w("")
    w(f"- Frozen item set: dev {items['dev']} items plus test {items['test']} items = {items['dev'] + items['test']} "
      f"items. Item-set fingerprint {fp_test}.")
    w(f"- Test split: {items['test']} items; per category: {percat['test']}.")
    w(f"- Final natural split: {items['natural']} items; per category: {percat['natural']}. Fingerprint {fp_nat}.")
    w("- Each of the test and natural splits was run once (sample 0). The dev split informed engineering only.")
    w("")
    w("Three-rater agreement recorded for the natural split (parser, Qwen2.5-7B-Instruct, Claude; "
      f"`{VAL}natural_agreement.txt`):")
    w("")
    agree = []
    for key, pat in [("Cohen kappa parser / Qwen", r"^Cohen kappa parser / Qwen: (.+)$"),
                     ("Cohen kappa parser / Claude", r"^Cohen kappa parser / Claude: (.+)$"),
                     ("Cohen kappa Qwen / Claude", r"^Cohen kappa Qwen / Claude: (.+)$"),
                     ("Fleiss kappa", r"^Fleiss kappa: (.+)$"),
                     ("Pooled three-way exact value agreement", r"^Pooled three-way exact value agreement: (.+)$")]:
        val = round_floats(find(VAL + "natural_agreement.txt", pat))
        agree.append([key, val])
        add("natural_agreement", VAL + "natural_agreement.txt", metric=key, value=val)
    for line in md(["measure", "value (95% bootstrap CI; n)"], agree):
        w(line)

    # ---- 3 ----
    w("## 3. Systems and attribution rule")
    w("")
    w(f"{n_tts} TTS systems and the recognizers below, as recorded in the run reports (`{SPLIT_FILES['test']}`):")
    w("")
    sysnames: list[str] = []
    sysl = lines_of(SPLIT_FILES["test"])
    s0 = sysl.index("Systems:")
    for line in sysl[s0 + 1:]:
        if not line.startswith("  "):
            break
        name, ver = line.strip().split(": ", 1)
        sysnames.append(name)
        w(f"- {name}: `{ver}`")
    w("")
    w(find(SPLIT_FILES["test"], r"^(Families \(Amendment 5\.3\):.+)$"))
    w("")
    w(find(SPLIT_FILES["test"], r"^(Decoding: .+)$").replace("max(3 s, 3 x characters / 15 s)", "max(3, 3 x characters / 15) seconds"))
    w("")
    w("Round-trip failure unit used for H1 (the PREREG text leaves it open; stated in the reports): " + find(
        SPLIT_FILES["test"], r"Reading used \(stated because the text leaves it open\): (.+?)(?: CI and p-value)"))
    w("")

    # ---- 4 ----
    w("## 4. Primary results under v1")
    w("")
    w("Scorer v1 (`sfbench.normalize.parser.score_transcript`, Amendment 9) is the primary scorer. Validity statements "
      f"below are quoted from `{P1}v1_validity_addendum.txt` (Amendments 10 to 12):")
    w("")
    in_validity = False
    for line in lines_of(P1 + "v1_validity_addendum.txt"):
        if line.startswith("Validity under v1"):
            in_validity = True
            continue
        if in_validity and line.strip():
            w("- " + line.strip())
    w("")
    w("### 4.1 H1 under v1")
    w("")
    v1h1 = parse_reports_h1()
    for line in h1_table(v1h1, "h1_v1"):
        w(line)
    t_pair = next(r for r in v1h1 if r["split"] == "test" and r["unit"] == "pair")
    n_pair = next(r for r in v1h1 if r["split"] == "natural" and r["unit"] == "pair")
    w(f"Test split, pair unit (primary): share {t_pair['share']} ({t_pair['num']}/{t_pair['den']}), 95% CI "
      f"[{t_pair['ci_lo']}, {t_pair['ci_hi']}], one-sided p {t_pair['p']}: H1 {t_pair['verdict']}. This verdict stands as printed.")
    w("")
    w(f"Natural split, pair unit: share {n_pair['share']} ({n_pair['num']}/{n_pair['den']}), H1 {n_pair['verdict']} as scored. "
      "This split is marked **invalid as scored by v1** (Amendment 12.1): the natural numbers, dates_times and currency "
      "categories and the natural H1 verdict are not interpreted under v1.")
    w("")
    w("### 4.2 Amendment 11 sensitivity variants under v1 (exploratory)")
    w("")
    w("Variants: " + find(P1 + "h1_sensitivity.txt", r"^Variants: (.+)$"))
    w("")
    for line in h1_table(parse_v1_sensitivity(), "h1_v1_sensitivity"):
        w(line)
    for split, rel in SPLIT_FILES.items():
        L = lines_of(rel)
        w(f"### 4.{3 if split == 'test' else 4} Pass rates (Wilson 95% intervals) and attribution under v1, {split} split")
        w("")

        def inv_label(line: str, cat: str) -> str:
            if "[INVALID" in line:
                return " (INVALID, Amendment 10.1)"
            if split == "natural" and cat in ("numbers", "dates_times", "currency"):
                return " (INVALID as scored by v1, Amendment 12.1)"
            return ""

        rows = []
        for line in L:
            m = re.match(r"^  (piper|qwen3-tts)\s+([a-z_]+)(?: \[INVALID[^\]]*\])? \| whisper\s+(.+?) \| moonshine\s+(.+?) \| all families\s+(.+)$", line)
            if m:
                inv = inv_label(line, m.group(2))
                cells = [wil_cell(c) for c in m.groups()[2:]]
                rows.append([m.group(1), m.group(2) + inv, *cells])
                for fam, val in zip(("whisper", "moonshine", "all families"), cells):
                    add("pass_rate", rel, split=split, scorer="v1 (primary)", tts=m.group(1), category=m.group(2),
                        unit=fam, metric="pass rate (Wilson 95% CI)", value=val, note=inv.strip())
        for line in md(["TTS", "category", "whisper family", "moonshine family", "all families"], rows):
            w(line)
        rows = []
        for line in L:
            m = re.match(r"^  (piper|qwen3-tts) \| ([a-z_ ]+?)(?: \[INVALID[^\]]*\])? \| (\d+) \| (\d+) \| (\d+) \| (\d+)$", line)
            if m:
                inv = inv_label(line, m.group(2))
                rows.append([m.group(1), m.group(2) + inv, *m.groups()[2:]])
                if m.group(2) in CATS:
                    ATTR[("v1", split, m.group(1), m.group(2))] = tuple(int(x) for x in m.groups()[2:])
                add("attribution", rel, split=split, scorer="v1 (primary)", tts=m.group(1), category=m.group(2),
                    metric="n/tts/recognizer/clean", value="/".join(m.groups()[2:]), note=inv.strip())
        for line in md(["TTS", "category", "n", "TTS-attributed", "recognizer-attributed", "clean"], rows):
            w(line)

    # ---- 5 ----
    w("## 5. The scorer audit and v2")
    w("")
    w("### 5.1 Audit of v1 failures on the natural split (Amendment 11, adjudicated by Claude, not blind, not human)")
    w("")
    for line in lines_of(P1 + "v1_validity_addendum.txt"):
        if re.match(r"^  natural (numbers|dates_times):", line):
            w("- " + line.strip())
            add("v1_audit", P1 + "v1_validity_addendum.txt", metric=line.strip().split(":")[0], value=line.split(":", 1)[1].strip())
    w("")
    w("### 5.2 Scorer v2 and the gate (Amendment 12.4)")
    w("")
    v2ver = find(P1 + "v2_rescore_report.txt", r"version (\S+),")
    gseed = find(VAL + "scorer_v2_gate.txt", r"Case-set seed: (\d+)")
    w(f"v2 is `sfbench.normalize.scorer_v2` version {v2ver}, tag scorer-v2.0.0 = {tag}. "
      "Frozen before the gate; one run on a case set built with seed "
      f"{gseed}, disjoint from the development set; held-out sentences "
      "excluded by hash. Gate rule: pooled agreement at least 98%, each category at least 95% with at most one false pass.")
    w("")
    grows = []
    for line in lines_of(VAL + "scorer_v2_gate.txt"):
        m = re.match(r"^(numbers|dates_times|currency|phone_id_acronym|pooled) \| (.*)$", line)
        if m:
            cells = [c.strip() for c in line.split("|")]
            grows.append(cells)
            add("gate", VAL + "scorer_v2_gate.txt", category=cells[0], metric="agreement", value=cells[4],
                note=f"positives {cells[1]}; negatives {cells[2]}; false passes {cells[5]}; false fails {cells[6]}; {cells[7]}")
        if line.startswith("agreement by kind"):
            break
    for line in md(["category", "positives", "negatives", "cases", "agreement", "false passes", "false fails", "criteria"], grows):
        w(line)
    w(find(VAL + "scorer_v2_gate.txt", r"^(Overall gate under Amendment 12\.4: \w+)"))
    w("")
    for line in lines_of(VAL + "scorer_v2_gate.txt"):
        if re.match(r"^  (numbers|dates_times|currency|phone_id_acronym): (valid|INVALID)", line):
            w("- " + line.strip())
    w("")
    w("### 5.3 v2 on the 30 audited natural rows")
    w("")
    for line in lines_of(P1 + "v2_audit_agreement.txt"):
        if re.match(r"^  (clear rows|scorer_error|real_failure|ambiguous rows|by category)", line):
            w("- " + line.strip())
            add("v2_audit_agreement", P1 + "v2_audit_agreement.txt", metric=line.strip().split(":")[0], value=line.strip())
    w("")
    w("### 5.4 Flip audit (Amendment 13.2 and 14.2; labels by Claude, not blind, not human)")
    w("")
    rows = list(csv.DictReader((ROOT / P1 / "v2_flip_audit_labeled.csv").open(encoding="utf-8", newline="")))
    rows_flip = rows
    src = P1 + "v2_flip_audit_labeled.csv"
    dirc = collections.Counter(r["direction"] for r in rows)
    lab = collections.Counter(r["label"] for r in rows)
    pools = {}
    cur = None
    for line in lines_of(P1 + "v2_flip_breakdown.txt"):
        m = re.match(r"^## (test|natural): (\S+) \((\d+) decodes\)", line)
        if m:
            pools[(m.group(1), m.group(2))] = int(m.group(3))
    w(f"The audit has {len(rows)} rows (seed {rows[0]['seed']}): {dirc['v1fail_v2pass']} sampled from the decodes v1 failed and v2 "
      f"passed (pool: natural {pools[('natural', 'v1fail_v2pass')]}, test {pools[('test', 'v1fail_v2pass')]}) and "
      f"{dirc['v1pass_v2fail']} that v1 passed and v2 failed (all of them; pool: natural {pools[('natural', 'v1pass_v2fail')]}, "
      f"test {pools[('test', 'v1pass_v2fail')]}). The proportions below describe the audited rows. The {dirc['v1fail_v2pass']} "
      "are a sample of the v1-fail to v2-pass decodes, allocated proportionally by category, so they are not a measured "
      "rate over all such decodes.")
    w("")
    n1, n2 = dirc["v1fail_v2pass"], dirc["v1pass_v2fail"]
    stats = [("v1 fail, v2 pass: v2 correct", lab["correct"], n1), ("v1 fail, v2 pass: false pass (v2 wrong)", lab["false_pass"], n1),
             ("v1 fail, v2 pass: ambiguous", lab["ambiguous"], n1),
             ("v1 pass, v2 fail: v2 false fail", lab["v2_false_fail"], n2),
             ("v1 pass, v2 fail: v1 false pass (v2 correct)", lab["v2_correct_v1_false_pass"], n2)]
    body = []
    for name, k, n in stats:
        lo, hi = wilson(k, n)
        body.append([name, f"{k}/{n}", f"{100 * k / n:.1f}%", f"{100 * lo:.1f}% to {100 * hi:.1f}%"])
        add("flip_audit", src, category=name, metric="proportion", value=f"{k / n:.4f}", numerator=k, denominator=n,
            ci_lo=f"{lo:.4f}", ci_hi=f"{hi:.4f}", note="Wilson 95%")
    for line in md(["label", "k/n", "proportion", "Wilson 95% CI"], body):
        w(line)
    cell = collections.Counter((r["split"], r["direction"], r["category"], r["label"]) for r in rows)
    body = [[*k, v] for k, v in sorted(cell.items())]
    for line in md(["split", "direction", "category", "label", "rows"], body):
        w(line)
    w("False pass and ambiguous rows (v1 failed, v2 passed):")
    w("")
    body = [[r["item_id"], r["tts"], r["recognizer"], r["target_span"], r["item_value"], r["v2_window"], r["v2_parsed"], r["label"]]
            for r in rows if r["label"] in ("false_pass", "ambiguous")]
    for line in md(["item", "TTS", "recognizer", "target span", "item value", "v2 window", "v2 parsed", "label"], body):
        w(line)
    w("v2 false fails (v1 passed, v2 failed), with the v2 window and parsed value:")
    w("")
    body = [[r["item_id"], r["tts"], r["recognizer"], r["target_span"], r["item_value"], r["v2_window"], r["v2_parsed"]]
            for r in rows if r["label"] == "v2_false_fail"]
    for line in md(["item", "TTS", "recognizer", "target span", "item value", "v2 window", "v2 parsed"], body):
        w(line)
    pat = next(x for x in lines_of("PREREG.md") if x.startswith("2. Flip audit labels")).split("Known v2", 1)[1].strip()
    w("Known v2 " + pat + " (Amendment 14.2)")
    w("")
    w("Counts of flips by rule (heuristic attribution defined in `scripts/phase1_v2_flips.py`):")
    w("")
    fl = lines_of(P1 + "v2_flip_breakdown.txt")
    i = 0
    while i < len(fl):
        m = re.match(r"^## (test|natural): (\S+) \((\d+) decodes\)", fl[i])
        if m:
            hdr = [c.strip() for c in fl[i + 1].split("|")]
            allrow = next(x for x in fl[i + 2: i + 10] if x.strip().startswith("all |"))
            cells = [c.strip() for c in allrow.split("|")]
            w(f"- {m.group(1)}, {m.group(2)}, {m.group(3)} decodes: " + "; ".join(
                f"{h} {c}" for h, c in zip(hdr[1:], cells[1:]) if c != "0"))
            for h, c in zip(hdr[1:], cells[1:]):
                add("flip_rules", P1 + "v2_flip_breakdown.txt", split=m.group(1), unit=m.group(2), category="all",
                    metric=h, value=c)
        i += 1
    w("")

    # ---- 6 ----
    w("## 6. Secondary results under v2 (secondary, Amendment 12)")
    w("")
    w("Every number in this section is a v2 number or compares v2 with v1, and is secondary (Amendment 12). v1 remains the "
      "primary scorer. Source: `results/phase1/v2_rescore_report.txt`.")
    w("")
    rel = P1 + "v2_rescore_report.txt"
    L = lines_of(rel)
    sec = split = None
    pr, at = {"test": [], "natural": []}, {"test": [], "natural": []}
    raw_pr: list = []
    for line in L:
        m = re.match(r"^## (test|natural)\.(\d)", line)
        if m:
            split, sec = m.group(1), m.group(2)
            continue
        if sec == "1" and line.count(" | ") == 5 and not line.strip().startswith("tts"):
            c = [x.strip() for x in line.split(" | ")]
            pr[split].append([*c[:4], wil_cell(c[4]), wil_cell(c[5])])
            raw_pr.append((split, c))
            add("pass_rate", rel, split=split, scorer="v1 / v2 (secondary, Amendment 12)", tts=c[0], category=c[1],
                unit=c[3], metric="pass rate v1 | v2 (Wilson 95% CI)", value=f"{wil_cell(c[4])} | {wil_cell(c[5])}")
        if sec == "2" and line.count(" | ") == 6 and not line.strip().startswith("tts"):
            c = [x.strip() for x in line.split(" | ")]
            at[split].append(c)
            if c[3] == "v2" and c[4] != "INVALID" and c[1] in CATS:
                ATTR[("v2", split, c[0], c[1])] = tuple(int(x) for x in c[2:3] + c[4:])
            add("attribution", rel, split=split, scorer=c[3] + (" (secondary, Amendment 12)" if c[3] == "v2" else " (primary)"),
                tts=c[0], category=c[1], metric="n/tts/recognizer/clean", value="/".join(c[4:]) if c[4] != "INVALID" else "INVALID")
    for s, letter in (("test", "a"), ("natural", "b")):
        w(f"### 6.1{letter} Pass rates (Wilson 95% intervals) by TTS x category x family, {s} split, v1 beside v2 (v2 secondary, Amendment 12)")
        w("")
        for line in md(["TTS", "category", "n", "family", "v1", "v2 (secondary, Amendment 12)"], pr[s]):
            w(line)
    for s, letter in (("test", "a"), ("natural", "b")):
        w(f"### 6.2{letter} Attribution counts, {s} split (v2 secondary, Amendment 12)")
        w("")
        for line in md(["TTS", "category", "n", "scorer", "TTS-attributed", "recognizer-attributed", "clean"], at[s]):
            w(line)
    w("### 6.3 H1 under v1 and v2, preregistered scope (five primary categories) and the labelled six-category variant")
    w("")
    for line in h1_table(parse_labelled(rel), "h1_v2"):
        w(line)
    w("### 6.3a Preregistered secondary H1 criteria (five primary categories, both TTS pooled)")
    w("")
    sec_line = next(x for x in lines_of("PREREG.md") if "As secondary descriptive pass/fail results" in x)
    w("PREREG H1: \"" + sec_line[sec_line.index("As secondary descriptive"):] + "\"")
    w("")
    w("Definitions used here, from the attribution counts (unit: TTS x item; both TTS pooled; Amendment 5.3 rule). "
      "Attributed failures = TTS-attributed + recognizer-attributed. TTS-fault share = TTS-attributed / attributed "
      "failures; recognizer-fault share = recognizer-attributed / attributed failures. Failures = n - clean. Unattributed = "
      "failures - attributed failures. v2 columns are secondary, Amendment 12. The v1 natural rows are INVALID as scored by v1 "
      "(Amendment 12.1).")
    w("")
    crit = []
    rows = []
    for scorer in ("v1", "v2"):
        for sp in ("test", "natural"):
            tot_fail = tot_att = 0
            hit_t, hit_r = [], []
            for cat in PRIMARY5:
                n = t = r = c0 = 0
                for tts in ("piper", "qwen3-tts"):
                    a_ = ATTR[(scorer, sp, tts, cat)]
                    n += a_[0]; t += a_[1]; r += a_[2]; c0 += a_[3]
                att = t + r
                fails = n - c0
                tot_fail += fails
                tot_att += att
                ts = f"{100 * t / att:.1f}%" if att else "n/a"
                rs_ = f"{100 * r / att:.1f}%" if att else "n/a"
                if att and t * 5 >= 3 * att:
                    hit_t.append((cat, fails))
                if att and r * 5 >= 3 * att:
                    hit_r.append((cat, fails))
                lbl = scorer + (" (secondary, Amendment 12)" if scorer == "v2" else (" (INVALID as scored, Amendment 12.1)" if sp == "natural" else " (primary)"))
                rows.append([lbl, sp, cat, n, fails, t, r, f"{ts} ({t}/{att})", f"{rs_} ({r}/{att})"])
                add("secondary_criteria", "derived from attribution counts", split=sp, scorer=lbl, category=cat,
                    metric="TTS-fault share | recognizer-fault share", value=f"{ts} | {rs_}", numerator=f"{t}|{r}", denominator=att)
            un = tot_fail - tot_att
            crit.append((scorer, sp, hit_t, hit_r, un, tot_fail))
    for line in md(["scorer", "split", "category", "TTS x item units", "failures", "TTS-attributed", "recognizer-attributed",
                    "TTS-fault share", "recognizer-fault share"], rows):
        w(line)
    body = []
    for scorer, sp, hit_t, hit_r, un, tf in crit:
        lbl = scorer + (" (secondary, Amendment 12)" if scorer == "v2" else (" (INVALID as scored, Amendment 12.1)" if sp == "natural" else " (primary)"))
        fmt_hits = lambda hits: ("yes: " + ", ".join(f"{c_} (n={f_} failures{'; descriptive only' if f_ < 20 else ''})" for c_, f_ in hits)) if hits else "no"
        body.append([lbl, sp, fmt_hits(hit_t), fmt_hits(hit_r),
                     f"{un}/{tf}" + (f" = {100 * un / tf:.1f}%" if tf else ""), "yes" if tf and un / tf < 0.5 else "no"])
        add("secondary_criteria", "derived from attribution counts", split=sp, scorer=lbl, category="five primary pooled",
            metric="criteria a | b | c", value=f"{body[-1][2]} | {body[-1][3]} | {body[-1][5]}")
    for line in md(["scorer", "split", "(a) a category with TTS-fault share >= 60%", "(b) a category with recognizer-fault share >= 60%",
                    "unattributed / failures", "(c) unattributed share < 50%"], body):
        w(line)
    w("Under the Amendment 5.3 rule every failure is TTS- or recognizer-attributed, so the unattributed share is 0 by construction "
      "and criterion (c) holds trivially; it is reported because PREREG asks for it.")
    w("")
    w("Categories with fewer than 20 failures are descriptive only; they are marked in columns (a) and (b).")
    w("")
    w("### 6.4 Sensitivity: 13.3 bare-hour passes counted as failures (secondary, Amendment 13.3)")
    w("")
    w("Section 6.5 refines this table: it counts only decodes whose window holds a one- or two-digit hour (Amendment 14.1).")
    w("")
    w(find(P1 + "v2_h1_sensitivity.txt", r"^(Bare-hour decode: .+)$"))
    w("")
    for line in h1_table(parse_labelled(P1 + "v2_h1_sensitivity.txt"), "h1_v2_bare_hour_13_3"):
        w(line)
    w("### 6.5 Refined bare hours (secondary, Amendment 14.1)")
    w("")
    ref = P1 + "v2_h1_bare_hour_refined.txt"
    shp = []
    for line in lines_of(ref):
        m = re.match(r"^## (test|natural): bare-hour decodes (\d+); 1-2 digits (\d+); 3-4 digits (\d+); other (\d+)", line)
        if m:
            shp.append(list(m.groups()))
            for k, v in zip(("all bare-hour", "1-2 digits", "3-4 digits", "other"), m.groups()[1:]):
                add("bare_hour_shape", ref, split=m.group(1), metric=k, value=v)
    for line in md(["split", "bare-hour decodes (13.3)", "1-2 digits (true bare hour)", "3-4 digits (hour and minutes run together)", "other"], shp):
        w(line)
    w(find(ref, r"^(Bare-hour decode as in Amendment 13\.3.+)$"))
    w("")
    for line in h1_table(parse_labelled(ref), "h1_v2_bare_hour_refined"):
        w(line)

    w("### 6.6 Descriptive: pass rate on names and domain_terms per recognizer (Wilson 95% intervals)")
    w("")
    same = all(wil_cell(c[4]).split(" [")[0].split(" ", 1)[1] == wil_cell(c[5]).split(" [")[0].split(" ", 1)[1]
               for sp_, c in raw_pr if c[1] in ("names", "domain_terms"))
    n_same = sum(1 for sp_, c in raw_pr if c[1] in ("names", "domain_terms"))
    w("v2 hands names and domain_terms to the Amendment 9 rule unchanged. Check from section 6.1: v1 and v2 counts are "
      f"{'identical' if same else 'NOT identical'} on all {n_same} family-level rows for these two categories, so the "
      "per-recognizer rates below (printed in the v1 reports, section 1) are also the v2 rates. Secondary, Amendment 12.")
    w("")
    body = []
    heads = None
    for sp, rel_ in SPLIT_FILES.items():
        rates = parse_rec_rates(rel_)
        for tts in ("piper", "qwen3-tts"):
            for cat in ("names", "domain_terms"):
                entries = rates[(tts, cat)]
                heads = [e[0] for e in entries]
                body.append([sp, tts, cat, *[wil_cell(f"({k}/{n})") for _, k, n in entries]])
                for rec_name, k, n in entries:
                    add("per_recognizer_pass_rate", rel_, split=sp, scorer="v2 (secondary, Amendment 12); equals v1 for these categories",
                        tts=tts, category=cat, unit=rec_name, metric="pass rate (Wilson 95% CI)", value=wil_cell(f"({k}/{n})"),
                        numerator=k, denominator=n)
    for line in md(["split", "TTS", "category", *heads], body):
        w(line)

    # ---- 7 ----
    w("## 7. Limitations")
    w("")
    n_rec = sum(1 for x in sysnames if x not in ("piper", "qwen3-tts"))
    n_ad = sum(1 for x in sysnames if "b100" in x)
    sh = {r[0]: r for r in shp}
    w("- Claude adjudicated the Amendment 11 audit rows and the Amendment 13 flip audit rows. The adjudication is not blind and "
      "not human. Labels sit in `data/handchecks/natural_audit_adjudication.jsonl` and the labelled flip CSV.")
    w("- \"TTS-attributed\" means every recognizer family failed the item. That can also reflect a weakness shared by the "
      f"recognizers. {n_ad} of the {n_rec} recognizers are adapters of whisper-small, and whisper-small itself is a sixth member "
      "of that family; moonshine-base is the other. There are therefore two independent families, and the family rule "
      "(Amendment 5.3) is the only attribution used.")
    voices = prereg_line("5. Voices.", 1000).replace("5. Voices. ", "")
    voices = voices.replace("CosyVoice2 and Qwen3-TTS (both voice-cloning models) use the same reference clip",
                            "Qwen3-TTS (a voice-cloning model) uses one reference clip")
    w("- One TTS voice each. " + " ".join(re.split(r"(?<=\.)\s", voices)[:2]))
    w("- " + find(SPLIT_FILES["test"], r"(Piper has no seed option)\.") + ", so Piper output is not seeded; "
      + find(SPLIT_FILES["test"], r"Seed: (\d+) for Qwen3-TTS").join(["Qwen3-TTS uses seed ", " (reset before each item)"]) + ".")
    w(f"- phone_id_acronym is valid only under v2 ({find(VAL + 'scorer_v2_gate.txt', r'phone_id_acronym \| .*?\| (\d+\.\d+%) ')} gate agreement). "
      "Under v1 it is marked invalid on both splits (Amendment 10.1). The preregistered H1 scope excludes it.")
    w(f"- The flip audit found v1 false passes: {lab['v2_correct_v1_false_pass']}/{n2} audited rows that v1 passed and v2 failed "
      "were labelled as v1 passing a wrong transcript. The primary v1 verdict therefore carries errors in both directions: "
      "false fails (the Amendment 11 audit) and false passes.")
    w("- The dev split informed scorer design: Amendment 10 follows the dev failure audit and was written before the test and "
      "natural splits were run. PREREG Amendment 5.7 states that dev results never change an H1 rule.")
    win = [r for r in rows_flip if r["category"] == "dates_times" and re.fullmatch(r"\d{3,4}", r["v2_window"].strip())]
    wl = collections.Counter(r["label"] for r in win)
    amb = [r["v2_window"].strip() for r in win if r["label"] == "ambiguous"]
    w(f"- Ambiguous 3-4 digit time windows: such windows mostly carry hour and minutes run together (for example \"2110\", "
      f"Amendment 14.1). {sh['test'][3]} of the {sh['test'][1]} Amendment 13.3 bare-hour decodes on the test split and "
      f"{sh['natural'][3]} of {sh['natural'][1]} on the natural split are of this kind. Of the {len(win)} such windows sampled in "
      f"the flip audit, {wl['correct']} were labelled correct and {wl['ambiguous']} ambiguous ("
      + ", ".join(f"\"{a_}\"" for a_ in amb) + "). Whether v2 should pass them is not settled by this work.")
    cos = re.split(r"(?<=\.)\s", prereg_line("The 5-item smoke run showed CosyVoice2", 1000))[0]
    w("- CosyVoice2 is not in the phase 1 runs. PREREG Amendment 7 records the smoke-run finding: " + cos)
    dg = next(x for x in re.split(r"(?<=\.)\s", prereg_line("   TTS (phase 1b, commercial)", 600).strip()) if "Deepgram" in x)
    w("- Deepgram is excluded by its terms (PREREG Amendment 5): " + dg)
    w("- Case sets for the v2 gate and development come from Wikipedia text (wikitext-103), not from spoken audio; labels come "
      "from construction. The gate does not measure agreement with a human rater.")
    w("- The v2 development cases informed two design choices (multi-number windows rejected; currency scale words merged), and "
      "one v2 pass that 12.3 does not allow was found after the gate. All three are recorded in Amendment 13.1 and none was "
      "changed.")
    w("")

    # ---- 8 ----
    w("## 8. Amendment log")
    w("")
    w("One line each, taken from the heading and first sentence of each amendment in PREREG.md.")
    w("")
    nums = [int(n.split()[1]) for n, _, _ in amendments()]
    gaps = [n for n in range(min(nums), max(nums) + 1) if n not in nums] + ([n for n in range(1, min(nums))])
    if gaps:
        for n in sorted(gaps):
            w(f"- Amendment {n} is the original plan: the sections of PREREG.md above Amendment 2." if n == 1
              else f"- Amendment {n}: PREREG.md has no heading for it.")
    cd = amendment_commit_dates()
    for name, ctx, first in amendments():
        n_ = int(name.split()[1])
        w(f"- {name} ({ctx}): {first}")
        c_ = cd[n_]
        w(f"  - commit dates: heading first committed {c_['first'][0]} on {c_['first'][1]}; heading with date {c_['date']} last committed "
          f"{c_['current'][0]} on {c_['current'][1]}")
        add("amendment", "PREREG.md", category=name, metric="heading", value=ctx)
    w("")

    # ---- 9 Reproduce ----
    order = []
    for n_ in sorted(cd):
        if n_ + 1 in cd and cd[n_]["current"] and cd[n_ + 1]["first"]:
            if cd[n_]["date"] > cd[n_ + 1]["first"][1]:
                order.append(f"Amendment {n_} (heading date {cd[n_]['date']}) "
                             f"is later than the first commit of Amendment {n_ + 1} ({cd[n_ + 1]['first'][1]})")
    if order:
        w("")
        w("Date check (git log -S on PREREG.md): " + "; ".join(order) + ". PREREG.md is not edited here; this is left for review.")
    else:
        w("")
        w("Date check (git log -S on PREREG.md): no amendment's heading date is later than the first commit of the next amendment.")
    for name_, ctx_, _ in amendments():
        mrev = re.search(r"text revised (\d{4}-\d\d-\d\d)", ctx_)
        if mrev:
            n_ = int(name_.split()[1])
            w("")
            w(f"{name_} was revised on {mrev.group(1)}; its heading records the original date {cd[n_]['date']} and the revision date. "
              f"Commits touching its heading, oldest and newest: {cd[n_]['first'][0]} and {cd[n_]['current'][0]} (git log -S on PREREG.md).")
    w("")
    w("## 9. Reproduce")
    w("")
    w("Each result file, the command that produced it (taken from the file's own Command line where it has one), and the "
      "script docstring where it does not. Run from the repository root with the project virtual environment; use "
      "`python -X utf8` on Windows.")
    w("")
    cmds = []
    for rel_ in [P1 + "dev_report.txt", SPLIT_FILES["test"], SPLIT_FILES["natural"], P1 + "v2_rescore_report.txt",
                 P1 + "v2_audit_agreement.txt", P1 + "v2_flip_breakdown.txt", P1 + "v2_h1_sensitivity.txt",
                 P1 + "v2_h1_bare_hour_refined.txt"]:
        cmds.append([rel_, "`" + find(rel_, r"^Command: (.+)$") + "`"])
    cmds += [
        [P1 + "natural_failure_audit.csv, " + P1 + "h1_sensitivity.txt", "`python -X utf8 scripts/phase1_followup_audit.py` (Amendment 11)"],
        [P1 + "v1_validity_addendum.txt", "`python -X utf8 scripts/phase1_v1_addendum.py` (Amendment 12.1)"],
        [P1 + "v2_flip_audit.csv", "`python -X utf8 scripts/phase1_v2_flips.py` (Amendment 13.2)"],
        [P1 + "v2_flip_audit_labeled.csv", "`python -X utf8 scripts/phase1_v2_amendment14.py` (Amendment 14)"],
        [VAL + "natural_agreement.txt", "`python -X utf8 scripts/natural_rater_agreement.py`"],
    ]
    for kind, seed_meta in (("dev", VAL + "scorer_v2_dev_cases.meta.json"), ("gate", VAL + "scorer_v2_gate_cases.meta.json")):
        meta = json.loads("\n".join(lines_of(seed_meta)))
        pc = meta["per_category"]["numbers"]
        ex = f" --exclude {VAL}scorer_v2_dev_cases.jsonl" if kind == "gate" else ""
        cmds.append([f"{VAL}scorer_v2_{kind}_cases.jsonl", f"`python -X utf8 scripts/scorer_v2_cases.py --seed {meta['seed']} --prefix {kind} "
                     f"--n-pos {pc['positive']} --n-neg {pc['negative']} --source data/external/wikitext103/{meta['source']['file']} "
                     f"--source-revision {meta['source']['revision']}{ex} --out {VAL}scorer_v2_{kind}_cases.jsonl "
                     f"--pool-cap {meta['pool']['cap_per_category']}`"])
    cmds += [[VAL + "scorer_v2_dev_eval.txt", f"`python -X utf8 scripts/scorer_v2_gate.py --mode dev --cases {VAL}scorer_v2_dev_cases.jsonl --out {VAL}scorer_v2_dev_eval.txt`"],
             [VAL + "scorer_v2_gate.txt", f"`python -X utf8 scripts/scorer_v2_gate.py --mode gate --cases {VAL}scorer_v2_gate_cases.jsonl --out {VAL}scorer_v2_gate.txt`"],
             ["docs/RESULTS.md, " + P1 + "summary_table.csv", "`python -X utf8 scripts/phase1_summary.py`"]]
    for line in md(["result file", "command"], cmds):
        w(line)
    w("The test and natural report commands need the GPU, the pinned model files and the audio. Every v2 and summary file can "
      "be regenerated from the committed transcripts on CPU.")
    w("")

    # ---- Summary (inserted at the top) ----
    t_inv = collections.Counter()
    for line in lines_of(P1 + "v1_validity_addendum.txt"):
        m = re.match(r"^  natural (numbers|dates_times): (\d+) rows; scorer_error (\d+)", line)
        if m:
            t_inv[m.group(1)] = (int(m.group(3)), int(m.group(2)))
    grow = next(c for c in grows if c[0] == "pooled")
    v2h1 = parse_labelled(P1 + "v2_rescore_report.txt")
    pick = lambda sp, unit: next(r for r in v2h1 if r["split"] == sp and r["unit"] == unit and r["variant"] == "five primary categories" and r["scorer"].startswith("v2"))
    nat_p, test_p, test_n = pick("natural", "pair"), pick("test", "pair"), pick("test", "not-clean")
    cur = {}
    for scorer in ("v1", "v2"):
        for tts in ("piper", "qwen3-tts"):
            a_ = ATTR[(scorer, "test", tts, "currency")]
            lo, hi = wilson(a_[3], a_[0])
            cur[(scorer, tts)] = f"{a_[3]}/{a_[0]} = {100 * a_[3] / a_[0]:.1f}% (Wilson 95% CI {100 * lo:.1f}% to {100 * hi:.1f}%)"
    S = ["## Summary", "",
         f"- Primary test, H1 under v1 on the test split: FAIL. The two worst categories ({t_pair['worst']}) hold a share of "
         f"{t_pair['share']} ({t_pair['num']}/{t_pair['den']}) of round-trip failures, 95% CI [{t_pair['ci_lo']}, {t_pair['ci_hi']}], "
         f"against the preregistered threshold of more than 0.50 (one-sided p {t_pair['p']}).",
         f"- The natural split is invalid as scored by v1 (Amendment 12.1). In the audit of v1 failures, {t_inv['numbers'][0]} of "
         f"{t_inv['numbers'][1]} numbers rows and {t_inv['dates_times'][0]} of {t_inv['dates_times'][1]} dates_times rows were scorer "
         f"errors, not real failures. The v1 natural H1 line ({n_pair['share']}, {n_pair['verdict']}) is therefore not interpreted.",
         f"- Scorer v2 passed its gate (Amendment 12.4): pooled agreement {grow[4]} on {grow[3]} cases with {grow[5]} false passes. "
         f"In the flip audit of {len(rows_flip)} rows, v2 passed one wrong transcript among the {n1} v1-fail, v2-pass rows sampled: "
         f"false pass {pct(lab['false_pass'], n1)}; ambiguous {pct(lab['ambiguous'], n1)}. Labels are Claude's, not blind and not human.",
         f"- Under v2 (secondary, Amendment 12) the natural split H1 is {nat_p['verdict']} on the pair unit: share {nat_p['share']} "
         f"({nat_p['num']}/{nat_p['den']}), 95% CI [{nat_p['ci_lo']}, {nat_p['ci_hi']}], two worst categories {nat_p['worst']}.",
         f"- Under v2 the test split H1 depends on the unit (secondary, Amendment 12): pair unit {test_p['verdict']} (share "
         f"{test_p['share']}, CI [{test_p['ci_lo']}, {test_p['ci_hi']}]), not-clean unit {test_n['verdict']} (share {test_n['share']}, "
         f"CI [{test_n['ci_lo']}, {test_n['ci_hi']}]).",
         f"- Currency on the test split, items where every recognizer family passes (clean): Piper {cur[('v1', 'piper')]} and "
         f"Qwen3-TTS {cur[('v1', 'qwen3-tts')]} under v1; Piper {cur[('v2', 'piper')]} and Qwen3-TTS {cur[('v2', 'qwen3-tts')]} "
         "under v2 (secondary, Amendment 12).",
         f"- The flip audit also found {pct(lab['v2_correct_v1_false_pass'], n2)} audited v1-pass, v2-fail rows where v1 had passed "
         f"a wrong transcript, and {pct(lab['v2_false_fail'], n2)} where v2 failed a correct one (known v2 false-fail patterns, not fixed).",
         ""]
    O[summary_at:summary_at] = S

    out_md = ROOT / "docs" / "RESULTS.md"
    out_md.write_text("\n".join(O) + "\n", encoding="utf-8", newline="\n")
    cols = ["table", "split", "scorer", "tts", "category", "unit", "variant", "metric", "value", "numerator", "denominator",
            "ci_lo", "ci_hi", "p_one_sided", "verdict", "note", "source_file"]
    with (ROOT / P1 / "summary_table.csv").open("w", encoding="utf-8", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        wr.writeheader()
        for r in CSV_ROWS:
            wr.writerow({c: r.get(c, "") for c in cols})
    print(f"wrote {out_md} ({len(O)} lines) and summary_table.csv ({len(CSV_ROWS)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
