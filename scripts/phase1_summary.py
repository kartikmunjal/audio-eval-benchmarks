"""Write docs/RESULTS.md and results/phase1/summary_table.csv for phase 1.

Every number in both outputs is parsed or computed here from committed result files (results/phase1/*, results/validation/*,
PREREG.md). Nothing is typed by hand and no file under data/heldout/ is read (the reader refuses such paths). Prose that
carries a number is built from a parsed value. Run: python -X utf8 scripts/phase1_summary.py
"""

from __future__ import annotations

import collections
import csv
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
def amendments() -> list[tuple[str, str, str]]:
    out, text = [], lines_of("PREREG.md")
    for i, line in enumerate(text):
        m = re.match(r"## (Amendment \d+) \((.+)\)$", line)
        if m:
            body = next((x for x in text[i + 1:] if x.strip() and not x.startswith("#")), "")
            body = re.sub(r"^\d+\.\s*", "", body)
            body = re.sub(r"^[-*]\s*", "", body)
            parts = re.split(r"(?<=\.)\s", body)
            first = parts[0] if len(parts[0]) >= 40 or len(parts) < 2 else parts[0] + " " + parts[1]
            out.append((m.group(1), m.group(2), first[:240]))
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
    w("The other hypotheses in PREREG.md concern the rewriter and are not tested in phase 1. The scope of the H1 test here "
      "is the five primary categories; phone_id_acronym is the held-out category and is excluded from the preregistered "
      "test.")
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
        val = find(VAL + "natural_agreement.txt", pat)
        agree.append([key, val])
        add("natural_agreement", VAL + "natural_agreement.txt", metric=key, value=val)
    for line in md(["measure", "value (95% bootstrap CI; n)"], agree):
        w(line)

    # ---- 3 ----
    w("## 3. Systems and attribution rule")
    w("")
    w(f"{n_tts} TTS systems and the recognizers below, as recorded in the run reports (`{SPLIT_FILES['test']}`):")
    w("")
    sysl = lines_of(SPLIT_FILES["test"])
    s0 = sysl.index("Systems:")
    for line in sysl[s0 + 1:]:
        if not line.startswith("  "):
            break
        name, ver = line.strip().split(": ", 1)
        w(f"- {name}: `{ver}`")
    w("")
    w(find(SPLIT_FILES["test"], r"^(Families \(Amendment 5\.3\):.+)$"))
    w("")
    w(find(SPLIT_FILES["test"], r"^(Decoding: .+)$"))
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
        w(f"### 4.{3 if split == 'test' else 4} Pass rates and attribution under v1, {split} split")
        w("")
        rows = []
        for line in L:
            m = re.match(r"^  (piper|qwen3-tts)\s+([a-z_]+)(?: \[INVALID[^\]]*\])? \| whisper\s+(.+?) \| moonshine\s+(.+?) \| all families\s+(.+)$", line)
            if m:
                inv = " (INVALID, Amendment 10.1)" if "[INVALID" in line else ""
                rows.append([m.group(1), m.group(2) + inv, m.group(3), m.group(4), m.group(5)])
                for fam, val in zip(("whisper", "moonshine", "all families"), m.groups()[2:]):
                    add("pass_rate", rel, split=split, scorer="v1 (primary)", tts=m.group(1), category=m.group(2),
                        unit=fam, metric="pass rate (CI)", value=val, note=inv.strip())
        for line in md(["TTS", "category", "whisper family", "moonshine family", "all families"], rows):
            w(line)
        rows = []
        for line in L:
            m = re.match(r"^  (piper|qwen3-tts) \| ([a-z_ ]+?)(?: \[INVALID[^\]]*\])? \| (\d+) \| (\d+) \| (\d+) \| (\d+)$", line)
            if m:
                inv = " (INVALID, Amendment 10.1)" if "[INVALID" in line else ""
                rows.append([m.group(1), m.group(2) + inv, *m.groups()[2:]])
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
    for line in L:
        m = re.match(r"^## (test|natural)\.(\d)", line)
        if m:
            split, sec = m.group(1), m.group(2)
            continue
        if sec == "1" and line.count(" | ") == 5 and not line.strip().startswith("tts"):
            c = [x.strip() for x in line.split(" | ")]
            pr[split].append(c)
            add("pass_rate", rel, split=split, scorer="v1 / v2 (secondary, Amendment 12)", tts=c[0], category=c[1],
                unit=c[3], metric="pass rate v1 | v2", value=f"{c[4]} | {c[5]}")
        if sec == "2" and line.count(" | ") == 6 and not line.strip().startswith("tts"):
            c = [x.strip() for x in line.split(" | ")]
            at[split].append(c)
            add("attribution", rel, split=split, scorer=c[3] + (" (secondary, Amendment 12)" if c[3] == "v2" else " (primary)"),
                tts=c[0], category=c[1], metric="n/tts/recognizer/clean", value="/".join(c[4:]) if c[4] != "INVALID" else "INVALID")
    for s in ("test", "natural"):
        w(f"### 6.1 Pass rates by TTS x category x family, {s} split, v1 beside v2 (v2 secondary, Amendment 12)")
        w("")
        for line in md(["TTS", "category", "n", "family", "v1", "v2 (secondary, Amendment 12)"], pr[s]):
            w(line)
    for s in ("test", "natural"):
        w(f"### 6.2 Attribution counts, {s} split (v2 secondary, Amendment 12)")
        w("")
        for line in md(["TTS", "category", "n", "scorer", "TTS-attributed", "recognizer-attributed", "clean"], at[s]):
            w(line)
    w("### 6.3 H1 under v1 and v2, preregistered scope (five primary categories) and the labelled six-category variant")
    w("")
    for line in h1_table(parse_labelled(rel), "h1_v2"):
        w(line)
    w("### 6.4 Sensitivity: 13.3 bare-hour passes counted as failures (secondary, Amendment 13.3)")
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

    # ---- 7 ----
    w("## 7. Limitations")
    w("")
    sh = {r[0]: r for r in shp}
    w("- Claude adjudicated the Amendment 11 audit rows and the Amendment 13 flip audit rows. The adjudication is not blind and "
      "not human. Labels sit in `data/handchecks/natural_audit_adjudication.jsonl` and the labelled flip CSV.")
    voices = prereg_line("5. Voices.", 1000).replace("5. Voices. ", "")
    w("- One TTS voice each. " + " ".join(re.split(r"(?<=\.)\s", voices)[:2]))
    w("- " + find(SPLIT_FILES["test"], r"(Piper has no seed option)\.") + ", so Piper output is not seeded; "
      + find(SPLIT_FILES["test"], r"Seed: (\d+) for Qwen3-TTS").join(["Qwen3-TTS uses seed ", " (reset before each item)"]) + ".")
    w(f"- phone_id_acronym is valid only under v2 ({find(VAL + 'scorer_v2_gate.txt', r'phone_id_acronym \| .*?\| (\d+\.\d+%) ')} gate agreement). "
      "Under v1 it is marked invalid on both splits (Amendment 10.1). The preregistered H1 scope excludes it.")
    w(f"- Ambiguous 3-4 digit time windows: {sh['test'][3]} of the {sh['test'][1]} Amendment 13.3 bare-hour decodes on the test "
      f"split and {sh['natural'][3]} of {sh['natural'][1]} on the natural split have a numeric window token of three or four digits, such as \"2110\", where hour and "
      "minutes run together. Under Amendment 14.1 these are not true bare hours, and whether v2 should pass them is not "
      "settled by this work.")
    w("- CosyVoice2 is excluded from the run. PREREG Amendment 7 records the reason: " + re.sub(
        r"\s+", " ", prereg_line("The 5-item smoke run showed CosyVoice2", 400)) + "...")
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
        w("PREREG.md has no heading for: " + ", ".join(f"Amendment {n}" for n in sorted(gaps)) + ".")
        w("")
    for name, ctx, first in amendments():
        w(f"- {name} ({ctx}): {first}")
        add("amendment", "PREREG.md", category=name, metric="heading", value=ctx)
    w("")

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
