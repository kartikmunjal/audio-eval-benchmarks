# Local model inventory

Inference loaders verify every model file against this inventory before loading
or invoking a model. SHA-256 values are for the exact files in the local model
directories. Whisper is pinned to revision
`97ff8e2b962f6284bb3254c54a7bb6c03379f54f`.
The phoneme recognizer is `facebook/wav2vec2-lv-60-espeak-cv-ft`, pinned to
revision `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` (Apache-2.0).

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `models/piper/en_US-lessac-medium.onnx` | https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx | `v1.0.0` | `5efe09e69902187827af646e1a6e9d269dee769f9877d17b16b1b46eeaaf019f` |
| `models/piper/en_US-lessac-medium.onnx.json` | https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json | `v1.0.0` | `efe19c417bed055f2d69908248c6ba650fa135bc868b0e6abb3da181dab690a0` |
| `models/whisper-small/added_tokens.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/added_tokens.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `9715fd2243b6f06a5858b5e32950d2853f73dd5bc201aafcf76f5082a2d8acd1` |
| `models/whisper-small/config.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/config.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `e6a2b489da1b5aed65a8eb8d1e7466fa867ad5643a8bc138ba708bd56b2875c4` |
| `models/whisper-small/generation_config.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/generation_config.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `71565b8ef50d0bf7a1193ed4bbed195b94e70c18894d81bba2f1233dcec3ab53` |
| `models/whisper-small/merges.txt` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/merges.txt | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `2df2990a395e35e8dfbc7511e08c12d56018d8d04691e0133e5d63b21e154dc6` |
| `models/whisper-small/model.safetensors` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/model.safetensors | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `1d7734884874f1a1513ed9aa760a4f8e97aaa02fd6d93a3a85d27b2ae9ca596b` |
| `models/whisper-small/normalizer.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/normalizer.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `bf1c507dc8724ca9cf9903640dacfb69dae2f00edee4f21ceba106a7392f26dd` |
| `models/whisper-small/preprocessor_config.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/preprocessor_config.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `9b5cd03a36fbb8a627c64d98a5b5b126ead95a77720723944487311f0110b666` |
| `models/whisper-small/special_tokens_map.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/special_tokens_map.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `e67ae3a0aaa99abcd9f187138e12db1f65c16a14761c50ef10eef2c174a7a691` |
| `models/whisper-small/tokenizer.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/tokenizer.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `27fc476bfe7f17299480be2273fc0608e4d5a99aba2ab5dec5374b4482d1a566` |
| `models/whisper-small/tokenizer_config.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/tokenizer_config.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `2a4c4281cf9f51ac6ccc406fdc711a087afe6530f671fa7b80953edc498275ce` |
| `models/whisper-small/vocab.json` | https://huggingface.co/openai/whisper-small/resolve/97ff8e2b962f6284bb3254c54a7bb6c03379f54f/vocab.json | `97ff8e2b962f6284bb3254c54a7bb6c03379f54f` | `8f680bba319e01a653d2e8a5dbc17a9157179e0576e6ce74ce0c06356c6e24f9` |
| `models/phoneme-wav2vec2/config.json` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/config.json | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `4609fb49b7e1d28aecb2840da1926c40bd915bc6f1120a940afacf7159bbfb13` |
| `models/phoneme-wav2vec2/preprocessor_config.json` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/preprocessor_config.json | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `a2254a5b58f72cd4de3632f8eee64f3f098b7c1402128d2f419e7d00ae13e335` |
| `models/phoneme-wav2vec2/pytorch_model.bin` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/pytorch_model.bin | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `3173bde9e9ce490fa0f989e413c42f25bc1820c020adc1e6b9b87025b3cfcc5e` |
| `models/phoneme-wav2vec2/special_tokens_map.json` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/special_tokens_map.json | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `bb7068de1150661a10b55f9e4b12a0e77af8bf91f5e45e1b58afaf1d0e17f675` |
| `models/phoneme-wav2vec2/tokenizer_config.json` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/tokenizer_config.json | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `1273ec458332cc55226ec596904bae811420755ace7e5d69462b61c4f480b457` |
| `models/phoneme-wav2vec2/vocab.json` | https://huggingface.co/facebook/wav2vec2-lv-60-espeak-cv-ft/resolve/ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4/vocab.json | `ae45363bf3413b374fecd9dc8bc1df0e24c3b7f4` | `d732ab2456c0c017930001dc9af0b41b3b93d25b2eb9740bf9d925508d7d87d0` |

The Amendment 2 natural-label rater is pinned to
`Qwen/Qwen2.5-7B-Instruct-GGUF` revision
`bb5d59e06d9551d752d08b292a50eb208b07ab1f`, quantization `Q4_K_M`. The
upstream LFS SHA-256 and exact split filenames are:

| Exact file | Size (bytes) | SHA256 |
|---|---:|---|
| `qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf` | 3,993,201,344 | `dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db` |
| `qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf` | 689,872,288 | `539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a` |

These checksums were read from Hugging Face file metadata at the pinned
revision. The model files are stored locally under `models/qwen/` and are not
committed; the rater records their local file hashes in its result metadata.

The local CPU inference runtime for the Amendment 2 rater is llama.cpp tag
`b12939`. Archive: `vendor/llama.cpp/llama-b12939-bin-ubuntu-x64.tar.gz`,
SHA-256 `eebe8be35ecdb31d4c34ee1c80bcc3e8b197c5373874a37818e170d60679cdd6`.
The extracted server executable is
`vendor/llama.cpp/llama-b12939/llama-server`, SHA-256
`4ef9692fff41516d4ff02d884bc6fbd80896f188d20ac3fb92cb6349d25b024a`.
The archive hash has not been checked against a publisher signature or
publisher checksum. The server and archive are local execution assets and are
not committed.
