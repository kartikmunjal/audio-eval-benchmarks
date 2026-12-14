"""Check that Qwen3-TTS output depends only on text and seed (Amendment 7 platform check, not a result).

Synthesizes the 5 smoke dev items twice with the primary seed, the second pass in reverse
order, then compares audio sha256 and the transcripts from all seven recognizers. Piper is
run twice on one item for the record (it has no seed option). Set SFBENCH_DETERMINISTIC=1
to request deterministic torch kernels. Writes a plain-text report under results/raw/.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from sfbench.git_guard import ensure_clean_git_tree
from sfbench.items.schema import read_jsonl
from sfbench.phase1 import PRIMARY_SEED, decode_cap, piper_binary, runtime_line, source_commit
from sfbench.systems.local import PiperTTS, WhisperSmallRecognizer
from sfbench.systems.phase1a import B100WhisperRecognizer, MoonshineRecognizer, Qwen3TTSTTS

from phase1a_smoke import select_items  # noqa: E402

OUT_DIR = ROOT / "results" / "raw" / "determinism"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="default")
    args = parser.parse_args()
    ensure_clean_git_tree(root=ROOT)
    deterministic = os.environ.get("SFBENCH_DETERMINISTIC") == "1"
    if deterministic:
        os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    items = select_items()
    audio_dir = ROOT / "cache" / "phase1a-determinism" / args.label
    shutil.rmtree(audio_dir, ignore_errors=True)
    audio_dir.mkdir(parents=True)

    lines = [
        f"Determinism check: label={args.label}; SFBENCH_DETERMINISTIC={'1' if deterministic else '0'}",
        f"Git commit: {source_commit(ROOT)}",
        f"Runtime: {runtime_line()}",
        f"Seed: {PRIMARY_SEED}; items: {', '.join(i.id for i in items)}",
        "Run 1 in item order, run 2 in reverse item order; RNGs are reset to the seed before each item.",
        "",
    ]
    qwen = Qwen3TTSTTS()
    qwen.load()
    hashes: dict[tuple[int, str], str] = {}
    paths: dict[tuple[int, str], Path] = {}
    for run, order in ((1, items), (2, list(reversed(items)))):
        for item in order:
            start = time.perf_counter()
            generated = Path(qwen.synthesize(item.written, "default", seed=PRIMARY_SEED))
            seconds = time.perf_counter() - start
            destination = audio_dir / f"run{run}-{item.id}.wav"
            shutil.copyfile(generated, destination)
            generated.unlink(missing_ok=True)
            hashes[(run, item.id)] = sha256(destination)
            paths[(run, item.id)] = destination
            print(f"SYNTH run{run} {item.id} {seconds:.2f}s sha256={hashes[(run, item.id)]}", flush=True)
    del qwen
    gc.collect()
    try:
        import torch
        torch.cuda.empty_cache()
    except ImportError:
        pass

    # Piper twice on one item, for the record.
    piper = PiperTTS(binary=piper_binary(ROOT))
    piper_hashes = []
    for run in (1, 2):
        generated = Path(piper.synthesize(items[0].written, "default"))
        piper_hashes.append(sha256(generated))
        generated.unlink(missing_ok=True)

    recognizers = [("whisper-small", WhisperSmallRecognizer)]
    recognizers += [(f"whisper-b100-seed-{s}", lambda s=s: B100WhisperRecognizer(s)) for s in (11, 22, 33, 44, 55)]
    recognizers.append(("moonshine-base", MoonshineRecognizer))
    transcripts: dict[tuple[str, int, str], str] = {}
    for name, factory in recognizers:
        recognizer = factory()
        for run in (1, 2):
            for item in items:
                transcripts[(name, run, item.id)] = recognizer.transcribe(
                    paths[(run, item.id)], max_new_tokens=decode_cap(item.written))
        print(f"ASR done {name}", flush=True)
        del recognizer
        gc.collect()
        try:
            import torch
            torch.cuda.empty_cache()
        except ImportError:
            pass

    audio_equal = [item.id for item in items if hashes[(1, item.id)] == hashes[(2, item.id)]]
    lines.append("Qwen3-TTS audio sha256, run 1 vs run 2:")
    for item in items:
        same = hashes[(1, item.id)] == hashes[(2, item.id)]
        lines.append(f"  {item.id}: {'MATCH' if same else 'DIFFER'} {hashes[(1, item.id)][:16]} {hashes[(2, item.id)][:16]}")
    lines.append(f"Audio identical for {len(audio_equal)} of {len(items)} items.")
    lines.append("")
    lines.append("Transcripts, run 1 vs run 2 (seven recognizers):")
    differ = 0
    total = 0
    for name, _ in recognizers:
        for item in items:
            total += 1
            a, b = transcripts[(name, 1, item.id)], transcripts[(name, 2, item.id)]
            if a != b:
                differ += 1
                lines.append(f"  DIFFER {name} {item.id}: {a!r} vs {b!r}")
    lines.append(f"Transcripts identical for {total - differ} of {total} recognizer x item pairs.")
    lines.append("")
    lines.append(f"Piper, same text synthesized twice: {'MATCH' if piper_hashes[0] == piper_hashes[1] else 'DIFFER'} "
                 f"({piper_hashes[0][:16]} vs {piper_hashes[1][:16]})")
    text = "\n".join(lines) + "\n"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"determinism_{args.label}.txt").write_text(text, encoding="utf-8")
    print("\n" + text, flush=True)
    return 0 if len(audio_equal) == len(items) and differ == 0 else 3


if __name__ == "__main__":
    raise SystemExit(main())
