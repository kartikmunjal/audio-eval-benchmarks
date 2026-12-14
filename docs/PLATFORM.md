# Phase 1 platform

This is the single phase 1 platform for spoken-form-bench, per PREREG Amendment 7, item 3 ("All phase 1 synthesis and recognition runs on one CUDA GPU machine, recorded with its GPU model, driver, CUDA and package versions. Nothing is mixed across machines."). Every value below was produced by a command run on this machine on 2026-12-14. Nothing is estimated or recalled.

Code state: branch `phase1-gpu-setup`, loader commits `fd12a32` and `8c0b494` on top of main commit `24752b6`.

## Hardware and OS

| Item | Value | Command |
|---|---|---|
| GPU | NVIDIA GeForce RTX 3070 | `nvidia-smi --query-gpu=name,memory.total,driver_version,compute_cap --format=csv` |
| VRAM | 8192 MiB | same |
| NVIDIA driver | 610.88 (WDDM) | same |
| Driver CUDA version | 13.3 (CUDA UMD Version in `nvidia-smi`) | `nvidia-smi` |
| Compute capability | 8.6 | `nvidia-smi --query-gpu=compute_cap` |
| CUDA runtime used by torch | 13.0 (`torch.version.cuda`) | `python -c "import torch; print(torch.version.cuda)"` |
| cuDNN | 92400 (`torch.backends.cudnn.version()`) | same |
| OS | Microsoft Windows 11 Education 10.0.26300, build 26300 | `Get-CimInstance Win32_OperatingSystem` |
| WSL | WSL2 is the default version but no distribution is installed, so this platform is native Windows | `wsl --status`, `wsl -l -v` |
| CPU | Intel(R) Core(TM) i7-10700K CPU @ 3.80GHz | `Get-CimInstance Win32_Processor` |
| RAM | 31.9 GiB | `Get-CimInstance Win32_ComputerSystem` |

## Python environment

- Python 3.14.5 (tags/v3.14.5:5607950, May 10 2026, MSC v.1944 64 bit), the version the phase 1a sanity gate used on the development machine (docs/MODELS.md). `uv.lock` only requires `>=3.11`.
- uv 0.13.15.
- Environment: `C:\sfb\.venv`, created with `uv venv --python 3.14`.
- Install: torch from the PyTorch cu130 index with `uv pip install --index-url https://download.pytorch.org/whl/cu130 "torch==2.14.0"`, then `uv pip install numpy piper-tts==1.9.0 soundfile transformers==4.57.3 peft==0.17.1 qwen-tts==0.1.1 pytest pyarrow wordfreq==3.1.1 huggingface_hub requests -e .`. `uv sync` was not used because `pyproject.toml` pins `torch==2.14.0+cpu` from the CPU index.
- `torch.cuda.is_available()` is `True`; `torch.cuda.get_device_name(0)` is `NVIDIA GeForce RTX 3070`.
- Version differences from `pyproject.toml`: transformers is 4.57.3, not 5.27.0, because `qwen-tts 0.1.1` declares `transformers==4.57.3` (as recorded in docs/MODELS.md). `torchaudio` was installed by `qwen-tts` as `2.11.1`, a CPU wheel that does not match torch `2.14.0+cu130`; no `sfbench` code imports torchaudio and the smoke run did not fail on it. No torchaudio 2.14.0 build exists on the cu130 index.
- `sox` the command line program is not installed; the `qwen-tts` import prints "SoX could not be found!" and synthesis still ran.
- `flash-attn` is not installed; Qwen3-TTS runs with the manual PyTorch attention.
- Windows git needs `core.autocrlf=false` in this clone. With `autocrlf=true` a tracked text file that docs/MODELS.md hashes (`data/reference/libritts-r-1089-transcript.txt`) is checked out with CRLF and fails its sha256.

### Installed packages (`uv pip freeze`)

```
accelerate==1.12.0
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
audioop-lts==0.2.2
brotli==1.2.1
certifi==2026.11.20
cffi==2.1.1
charset-normalizer==3.5.3
click==8.5.1
cloudpickle==3.1.3
colorama==0.4.6
decorator==5.3.2
einops==0.8.2
fastapi==0.168.0
filelock==4.2.4
flatbuffers==26.12.11
fsspec==2026.9.0
ftfy==6.3.1
gradio==6.17.3
gradio-client==2.5.0
groovy==0.1.2
h11==0.16.0
hf-gradio==0.4.1
httpcore==1.0.9
httpx==0.29.0
huggingface-hub==0.36.2
idna==3.22
iniconfig==2.3.1
jinja2==3.1.6
joblib==1.6.0
langcodes==3.5.1
lazy-loader==0.6
librosa==1.0.1
llvmlite==0.50.0
locate==1.1.1
markdown-it-py==4.3.0
markupsafe==3.0.3
mdurl==0.1.2
mpmath==1.3.0
msgpack==1.2.4
narwhals==2.31.0
networkx==3.7
numba==0.68.1
numpy==2.5.5
onnxruntime==1.32.0
opentelemetry-api==1.46.1
orjson==3.13.0
packaging==26.4
pandas==3.1.2
pathvalidate==3.3.1
peft==0.17.1
pillow==12.3.0
piper-tts==1.9.0
platformdirs==4.14.10
pluggy==1.7.0
pooch==1.9.0
protobuf==7.37.0
psutil==7.2.2
pyarrow==26.0.1
pycparser==3.12
pydantic==2.14.4
pydantic-core==2.50.5
pydub==0.25.1
pygments==2.21.0
pytest==9.2.0
python-dateutil==4.0.0
python-multipart==0.0.34
pytz==2026.6
pyyaml==6.0.4
qwen-tts==0.1.1
regex==2026.12.10
requests==2.34.2
rich==15.0.0
safehttpx==0.1.7
safetensors==0.8.0
scikit-learn==1.10.0
scipy==1.18.1
semantic-version==2.10.0
setuptools==78.1.0
-e file:///C:/sfb
shellingham==1.5.4
soundfile==0.14.0
sox==1.5.0
soxr==1.2.0
starlette==1.10.0
sympy==1.14.0
threadpoolctl==3.8.0
tokenizers==0.22.2
tomlkit==0.14.0
torch==2.14.0+cu130
torchaudio==2.11.1
tqdm==4.70.1
transformers==4.57.3
typer==0.29.3
typing-extensions==4.16.0
typing-inspection==0.4.5
tzdata==2026.6
urllib3==2.8.0
uvicorn==0.57.0
wcwidth==0.9.6
wordfreq==3.1.1
```

## Model file checks

All 66 `models/` and `data/reference/` rows of docs/MODELS.md were hashed after download with an independent script and matched: `rows 66 verified 66 bad [] missing []`. The 53 URL-sourced files were fetched at their pinned revisions with resumable downloads; none failed or needed a refetch. The ten B100 adapter files and the manifest were copied from `C:\s2r\repo\checkpoints\synth2real\armB\n100_seed<n>\adapter\` and the development export, and match docs/MODELS.md and `MANIFEST.json`. The Amendment 5 reference clip and transcript were taken from the pinned LibriTTS-R revision and match their listed hashes. The two Qwen2.5 GGUF rows (Amendment 2 rater) are not under `models/`, have no source URL in docs/MODELS.md, and were not fetched.

## GPU smoke run

Command: `.venv\Scripts\python.exe -I scripts\phase1a_smoke.py` on a clean tree at commit `8c0b494`. Exit code 0, no blocked items. The 5 dev items go through Piper and Qwen3-TTS (CosyVoice2 is excluded by Amendment 7 and is not in the script) and then through seven recognizers: whisper-small, five B100 adapters, and moonshine-base. All recognizers and Qwen3-TTS ran on `cuda` in float32. Piper is not a torch model: the installed ONNX runtime package is `onnxruntime` 1.32.0 (not a GPU build), so Piper synthesis is not GPU-timed here.

Synthesis seconds per item:

| item | piper | qwen3-tts |
|---|---|---|
| names-0002 | 0.897 | 11.712 |
| domain_terms-0002 | 0.955 | 8.589 |
| numbers-0001 | 0.969 | 16.034 |
| dates_times-0003 | 0.943 | 14.060 |
| currency-0002 | 0.981 | 17.840 |

Mean seconds per call and load seconds, as measured by the smoke script:

| stage | system | calls | mean s | load s |
|---|---|---|---|---|
| TTS | piper | 5 | 0.949 | 0.00 |
| TTS | qwen3-tts | 5 | 13.647 | 7.00 |
| ASR | whisper-small | 10 | 0.358 | 2.85 |
| ASR | whisper-b100-seed-11 | 10 | 0.365 | 1.71 |
| ASR | whisper-b100-seed-22 | 10 | 0.368 | 1.52 |
| ASR | whisper-b100-seed-33 | 10 | 0.362 | 1.53 |
| ASR | whisper-b100-seed-44 | 10 | 0.356 | 1.52 |
| ASR | whisper-b100-seed-55 | 10 | 0.369 | 1.52 |
| ASR | moonshine-base | 10 | 0.251 | 0.37 |

Pre-run estimate (extrapolated from the five-item smoke run above, before Stage B; the measured times are in the next section). Computed from those means (all systems, one load each, recognition of every clip from every TTS):

```
dev 240 items x 3 samples: 14024 s = 3.90 h
test 360 items x 1 sample: 7021 s = 1.95 h
```

Assumptions: 240 dev items with three samples per item for both TTS systems, and 360 test items with one sample. The script's own "CPU hours" line (1.30 for dev at one sample) is the same measurement with a single sample and a misleading label. Piper output is deterministic, so synthesising it three times is an upper bound. Qwen3-TTS accounts for most of the time and its per-item time varied from 8.6 s to 17.8 s across five items in this run and from 10.2 s to 27.6 s in an earlier run, so these totals rest on only five items per TTS and should be read as rough.

## Stage B dev run: measured times

Source: results/raw/phase1_dev/events.jsonl and results/phase1/dev_audio_manifest.jsonl (hashes, durations and timings only, no audio; sha256 c3a73e72cd7e331d76d0673e586342e9fbb772f204bafade120fe0ab59cd65fd, the same file the dev report cites). Run on commit `560d3ec`, started 2026-12-14T15:31:51Z and ended 2026-12-14T21:01:45Z. Wall time from run_start to run_end was 19792 s (5.50 h). The sum of per-phase seconds (model loads excluded) was 19754 s (5.49 h).

| phase | clips | seconds | hours |
|---|---|---|---|
| synth-piper | 720 | 699 | 0.19 |
| synth-qwen3-tts | 720 | 15663 | 4.35 |
| asr-whisper-small | 1405 | 526 | 0.15 |
| asr-whisper-b100-seed-11 | 1405 | 502 | 0.14 |
| asr-whisper-b100-seed-22 | 1405 | 501 | 0.14 |
| asr-whisper-b100-seed-33 | 1405 | 503 | 0.14 |
| asr-whisper-b100-seed-44 | 1405 | 503 | 0.14 |
| asr-whisper-b100-seed-55 | 1405 | 506 | 0.14 |
| asr-moonshine-base | 1405 | 351 | 0.10 |

Recognition covers 1405 clips per recognizer because 35 Qwen3-TTS clips were over the babble limit and were not decoded.

Per-clip synthesis seconds, from the manifest:

| system | clips | mean | median | min | max |
|---|---|---|---|---|---|
| piper | 720 | 0.959 | 0.953 | 0.872 | 1.200 |
| qwen3-tts | 720 | 21.742 | 13.357 | 6.286 | 3044.433 |

Against the pre-run estimate, the dev total was 5.50 h wall versus the 3.90 h estimate. Piper and recognition matched the estimate. The difference is Qwen3-TTS: the smoke estimate used a mean of 13.647 s per item (720 clips would be 9826 s), and the measured median is 13.357 s, but the measured sum is 15654 s. Two clips account for most of the excess: currency-0017 sample 1 took 2316.0 s and currency-0052 sample 2 took 3044.4 s, and each produced 655.28 s of audio against babble limits of 6.8 s and 7.0 s. Both were flagged as babble and not decoded. Without those two clips the mean is 14.337 s over 718 clips. The 35 babble clips in total had a mean synthesis time of 179.2 s. Piper was run three times per item although the estimate assumed it was deterministic; it is not (see the seeding section), and its three samples are independent draws.

The test split estimate (360 items, one sample) has not been rerun. At the measured Qwen3-TTS mean it would be higher than the 1.95 h in the pre-run estimate, and a runaway clip can add up to about 0.85 h each.

## Test suite

`pytest -q`: 61 passed.

## GPU-specific changes to the loaders

- `src/sfbench/systems/phase1a.py`: B100 recognizers, Moonshine and Qwen3-TTS select `cuda` when available (`SFBENCH_DEVICE` overrides). float32 is kept. Version strings now record the device used.
- `scripts/phase1a_smoke.py`: finds `piper.exe` under `.venv\Scripts` on Windows.
- `src/sfbench/systems/local.py`: Piper input is piped as UTF-8. On Windows the default code page turned the euro sign into a byte that Piper rejected (dev item currency-0002).

## Seeding and determinism (checked 2026-12-14)

`Qwen3TTSTTS.synthesize` resets Python, NumPy and Torch (CPU and every CUDA device) seeds to the item's seed immediately before each item. The primary seed is 20261213 and the extra dev samples use 20261214 and 20261215. dtype stays float32.

Check: `scripts/phase1a_determinism.py` synthesizes the 5 smoke dev items twice with seed 20261213, the second pass in reverse item order, then decodes all clips with the seven recognizers. It was run in two separate processes on a clean tree at commit 58e77fb.

| item | run 1 vs run 2 (same process, run 2 in reverse order) | sha256 prefix, process A | sha256 prefix, process B |
|---|---|---|---|
| names-0002 | MATCH | 91876a16e27e39a5 | 91876a16e27e39a5 |
| domain_terms-0002 | MATCH | 030fb76f54450cfe | 030fb76f54450cfe |
| numbers-0001 | MATCH | 9704b409dc1bb0c9 | 9704b409dc1bb0c9 |
| dates_times-0003 | MATCH | 37084a225aebfa33 | 37084a225aebfa33 |
| currency-0002 | MATCH | 710bfc2a05d58d08 | 710bfc2a05d58d08 |

- Process A: audio identical for 5 of 5 items, and 35 of 35 recognizer x item transcripts identical between run 1 and run 2.
- Process B: audio identical for the same count in its own run 1 vs run 2 (35 of 35 transcripts identical).
- The five sha256 prefixes are the same in process A and process B: yes.
- Result: with default torch settings, Qwen3-TTS output on this platform depends only on the text and seed, not on run order or process. The deterministic-kernel option (`SFBENCH_DETERMINISTIC=1`, which calls `torch.use_deterministic_algorithms` and sets the cuDNN deterministic flags) exists in the loader but was not needed and was not exercised.
- Piper cannot be seeded: its CLI has no seed option and the same text synthesized twice gave different audio in both processes (process A: DIFFER, c930e511b903f118 vs de6b0020686fce3f; process B: DIFFER, ea449405ea8ce7fd vs e75249027eae2fed; sha256 prefixes). Piper has no seed option, so its run-to-run variation is measured only through the three-sample check on the dev split: its three dev samples are independent unseeded draws, and its output is not reproducible from a seed. Piper hashes in the stage B manifest identify the exact audio that was scored.

## Operating notes for this machine

- The first clone was made while `core.autocrlf` was `true`, so 99 tracked files were CRLF on disk although git reported a clean tree. File hashes such as the sanity gate fingerprint then differed from the CPU machine (`990c9f26...` instead of `3f18af9f...`). The clone now has `core.autocrlf=false` and every tracked file was re-checked out; the fingerprint matches the CPU gate. The one remaining CRLF file, `TERMS.md.txt`, is stored with CRLF in the repository itself.
- Processes started from an SSH session on Windows are killed when the session ends. Long runs were started with `Invoke-CimMethod -ClassName Win32_Process -MethodName Create` so they survive. A `cmd` line of the form `set PYTHONUTF8=1 && ...` leaves a trailing space in the value and makes every child Python process (including Piper) fail; quote it as `set "PYTHONUTF8=1"&& ...`.
- PowerShell `Out-File` and `Tee-Object` write UTF-16 by default; read logs accordingly.

## Status

This machine is the single phase 1 platform per Amendment 7. The smoke run checks the platform only. Its outputs are not results and were not applied anywhere.
