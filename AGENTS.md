# Working rules

- Never call commercial APIs, including Deepgram, ElevenLabs, or Edge-TTS, unless the task explicitly says to. Read keys only from environment variables. Never write a key into a file.
- Never edit an item whose `reviewed` field is true. Never edit thresholds in `PREREG.md`. Never read `data/heldout/` in development or analysis code. Only a final evaluation command may read it.
- Every results file records the item-set fingerprint, git commit, system names and versions, seed, and timestamp.
- Do not implement paired bootstrap or slice evaluation here. Those come from an external evaluator package that will be wired in later. `src/sfbench/stats/__init__.py` defines the interface only and raises `NotImplementedError`.
- Run `pytest -q` before finishing any task. End every task with a short report stating what changed, what needs human review, and anything uncertain.
