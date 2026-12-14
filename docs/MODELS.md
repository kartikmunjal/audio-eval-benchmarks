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

## Amendment 5 open Phase 1a systems

The Amendment 7 sanity gate excludes CosyVoice2 after one documented CPU
integration fix attempt. It is retained in this inventory for provenance but is
disabled in the Phase 1a TTS configuration:

CosyVoice2-0.5B could not be run correctly in our CPU environment after one documented fix attempt (all 20 sanity-gate clips ran to the length limit with repetitive output, consistent with an integration failure: patched audio loader, stubbed pyworld, no text normalizer). Per PREREG Amendment 7 it is excluded and not benchmarked. This is not a measurement of the model's quality.

The Qwen3-TTS checkpoint is `Qwen/Qwen3-TTS-12Hz-0.6B-Base`, source
`https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base`, revision
`5d83992436eae1d760afd27aff78a71d676296fc`, Apache-2.0. Its voice cloning
reference is the first filename-sorted LibriTTS-R test-clean utterance from
speaker 1089 in the 5–10 second range. The clip transcript is stored alongside
it; the dataset is CC BY 4.0. The audio stays local and is not committed.

CosyVoice2 uses `FunAudioLLM/CosyVoice2-0.5B`, source
`https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B`, revision
`eec1ae6c79877dbd9379285cf8789c9e0879293d`, Apache-2.0. Its inference code is
`https://github.com/FunAudioLLM/CosyVoice` at revision
`06becc8476ae40d1cb9afe8143e7311e650a301c` (Apache-2.0); its Matcha-TTS
submodule is pinned by that checkout (MIT).

Moonshine uses `UsefulSensors/moonshine-base`, source
`https://huggingface.co/UsefulSensors/moonshine-base`, revision
`7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf`, MIT. Moonshine and Qwen3-TTS are
loaded locally and run on CPU in float32. CosyVoice2 remains in the model
inventory solely for provenance and is disabled from Phase 1a. Inference
versions here are PyTorch
`2.11.0+cpu`, Transformers `4.57.3`, PEFT `0.17.1`, Qwen TTS `0.1.1`, and
CosyVoice source at the commit above. Piper uses `piper-tts 1.9.0`; Moonshine
uses the same pinned Transformers runtime. The optional CosyVoice WeText
frontend is disabled because its initializer fetches an unpinned ModelScope
normalizer; the bundled English number normalization is used. The CosyVoice
loader supplies an import-only `pyworld` compatibility stub for an upstream
training dataset module imported by the model config; the inference path does
not call that module. The model and reference audio loaders verify each listed
file against this table before use.

### Qwen3-TTS model files

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `models/qwen3-tts/README.md` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/README.md | `5d83992436eae1d760afd27aff78a71d676296fc` | `181187b6057906bd960bc7f938d0b7a16652509776a0d52c4885b4ae5ccda0ea` |
| `models/qwen3-tts/config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `2e714c787c8edb98b05432685cddb634add2de4d4e645f653d68251ef72ba011` |
| `models/qwen3-tts/generation_config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/generation_config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `f1b90b4513f3b34c62851049e2492d7b4c5940daf1276f89c82b8ef04127f3aa` |
| `models/qwen3-tts/merges.txt` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/merges.txt | `5d83992436eae1d760afd27aff78a71d676296fc` | `599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3` |
| `models/qwen3-tts/model.safetensors` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/model.safetensors | `5d83992436eae1d760afd27aff78a71d676296fc` | `180b3b10eb1c9f1b4db7806d5475bae3071c0243c299d49926bab1da3b6946f6` |
| `models/qwen3-tts/preprocessor_config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/preprocessor_config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `efdde1022ea9d76928bf7a9cd53139138f5ba2e466e837f08f6105ab1af1c119` |
| `models/qwen3-tts/speech_tokenizer/config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/speech_tokenizer/config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `ee65bb901c876664ab8707c487157aa1a6ee57c65969b28fb5ec9dc211e68167` |
| `models/qwen3-tts/speech_tokenizer/configuration.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/speech_tokenizer/configuration.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `6bc26d64eb5024b4d1dab5a52371958b429256d6c9d59787f1f5294a54e0cebd` |
| `models/qwen3-tts/speech_tokenizer/model.safetensors` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/speech_tokenizer/model.safetensors | `5d83992436eae1d760afd27aff78a71d676296fc` | `836b7b357f5ea43e889936a3709af68dfe3751881acefe4ecf0dbd30ba571258` |
| `models/qwen3-tts/speech_tokenizer/preprocessor_config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/speech_tokenizer/preprocessor_config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `fcb3805e597e786d4067706e602f6688524640f8d3396790e2e09b5942fcbdfb` |
| `models/qwen3-tts/tokenizer_config.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/tokenizer_config.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `dc3c31c3bdaedd5016382bb3cbe07323026775ad51f5a4fb564505992ae4a670` |
| `models/qwen3-tts/vocab.json` | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base/resolve/5d83992436eae1d760afd27aff78a71d676296fc/vocab.json | `5d83992436eae1d760afd27aff78a71d676296fc` | `ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910` |

### CosyVoice2 model files

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `models/cosyvoice2/CosyVoice-BlankEN/config.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/config.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `168aa1bd401abc3bc262ba15ba4e499627a8b4e006e9d050b47c22de20660185` |
| `models/cosyvoice2/CosyVoice-BlankEN/generation_config.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/generation_config.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `e558847a8b4402616f1273797b015104dc266fe4b520056fca88823ba8f8ebe6` |
| `models/cosyvoice2/CosyVoice-BlankEN/merges.txt` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/merges.txt | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `ac8ff86a72bee70828fbc1119bc4398c6f3a9a6e490d7b0dbe917be025478bd0` |
| `models/cosyvoice2/CosyVoice-BlankEN/model.safetensors` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/model.safetensors | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `130282af0dfa9fe5840737cc49a0d339d06075f83c5a315c3372c9a0740d0b96` |
| `models/cosyvoice2/CosyVoice-BlankEN/tokenizer_config.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/tokenizer_config.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `482bd979881423375ca5414e4e0d94cd7c5349dbb17fffd46b4d36d71e62a1bc` |
| `models/cosyvoice2/CosyVoice-BlankEN/vocab.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/CosyVoice-BlankEN/vocab.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910` |
| `models/cosyvoice2/campplus.onnx` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/campplus.onnx | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `a6ac6a63997761ae2997373e2ee1c47040854b4b759ea41ec48e4e42df0f4d73` |
| `models/cosyvoice2/config.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/config.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a` |
| `models/cosyvoice2/configuration.json` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/configuration.json | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `c502b6328c67638b401df8dd05de89e9e8d1cff9cd0ada10dfbdbe13556c20de` |
| `models/cosyvoice2/cosyvoice2.yaml` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/cosyvoice2.yaml | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `0af2c0d010c477187c39f3e8fd5f1ae2e4e6f90ad03ba37c10ed6c6a87b05959` |
| `models/cosyvoice2/flow.decoder.estimator.fp32.onnx` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/flow.decoder.estimator.fp32.onnx | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `cd54e4281701e6630730da64502d77b7e8b6e5c057cca65128bffb50f85cbf98` |
| `models/cosyvoice2/flow.pt` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/flow.pt | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `ff4c2f867674411e0a08cee702996df13fa67c1cd864c06108da88d16d088541` |
| `models/cosyvoice2/hift.pt` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/hift.pt | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `3386cc880324d4e98e05987b99107f49e40ed925b8ecc87c1f4939432d429879` |
| `models/cosyvoice2/llm.pt` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/llm.pt | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `b144ef55b51ce8cfb79a73c90dbba0bdaba4e451c0ebcfab20f769264f84a608` |
| `models/cosyvoice2/speech_tokenizer_v2.batch.onnx` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/speech_tokenizer_v2.batch.onnx | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `5b45a98572ed21e3a3ebf50201f3020567f7db40e9a57509b790b2982f5c07b7` |
| `models/cosyvoice2/speech_tokenizer_v2.onnx` | https://huggingface.co/FunAudioLLM/CosyVoice2-0.5B/resolve/eec1ae6c79877dbd9379285cf8789c9e0879293d/speech_tokenizer_v2.onnx | `eec1ae6c79877dbd9379285cf8789c9e0879293d` | `d43342aa12163a80bf07bffb94c9de2e120a8df2f9917cd2f642e7f4219c6f71` |

### Moonshine model files

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `models/moonshine-base/README.md` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/README.md | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `9a1effbe460f863c59f37f1023496e3f7297ea03ecda5f94d790e95c2d99f21b` |
| `models/moonshine-base/config.json` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/config.json | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `f2073049d85ebf3d02825a35e6355004d59310568a1098779e4421b01333a2b1` |
| `models/moonshine-base/generation_config.json` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/generation_config.json | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `abf6644989715d3704713bf6e5542b433ddc891583b3a89ce31a7614d124c1aa` |
| `models/moonshine-base/model.safetensors` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/model.safetensors | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `e020c79d0a979a7ec099f718ff1cd2f19e92aead230d69654bca5975a8e1b862` |
| `models/moonshine-base/preprocessor_config.json` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/preprocessor_config.json | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `99272fe8ccfab114b68b478681ea47ee3a1ce62bb788cb92dd6e4f69fb1f1da2` |
| `models/moonshine-base/tokenizer.json` | https://huggingface.co/UsefulSensors/moonshine-base/resolve/7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf/tokenizer.json | `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf` | `6579793438bc4fbafffacf699169ff53e3769c5a0a0f5e71cdee8853e8130deb` |

### B100 adapter files

The five adapter pairs were supplied in `models/whisper-adapters/b100/b100_adapters.zip`.
Their adapter bundle manifest is checked against each copied file. The bundle
does not state a separate adapter license. Training used base snapshot
`973afd24965f72e36ca33b3055d56a652f456b4d`, but the training code did not pin
it; the supplied provenance reports that its weights and tokenizer matched
Whisper-small revision `97ff8e2b962f6284bb3254c54a7bb6c03379f54f`. Training
used Transformers `4.57.6`, PEFT `0.17.1`, CUDA fp16, and
`git_dirty=true`. Inference loads the pinned `97ff8e2b...` base, applies each
adapter with `PeftModel`, merges it, and uses CPU float32 with the versions
recorded above.

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `models/whisper-adapters/b100/MANIFEST.json` | local supplied bundle | `B100 bundle` | `ca3eb7da383c4e92c5a03315857518eee5c982205b7c20615ef059da6459e12c` |
| `models/whisper-adapters/b100/seed_11/adapter_config.json` | local supplied bundle | `seed 11` | `72e49f1b0026e51df14c6558651ec4fc977ede002717364ed528e73ca2b9be61` |
| `models/whisper-adapters/b100/seed_11/adapter_model.safetensors` | local supplied bundle | `seed 11` | `2355b179c0f74c9224231ddd12b60deac3ed01792881ddd9bb4f177d1c1fd742` |
| `models/whisper-adapters/b100/seed_22/adapter_config.json` | local supplied bundle | `seed 22` | `0d97199a14fb67b7b7d232477eb007106eb565f5d67d811ec298da1703c33daf` |
| `models/whisper-adapters/b100/seed_22/adapter_model.safetensors` | local supplied bundle | `seed 22` | `2d5255e06e018afaf4b111ba6156fbdbf9f5ca56a487660d4928ef5052c0f927` |
| `models/whisper-adapters/b100/seed_33/adapter_config.json` | local supplied bundle | `seed 33` | `8e76b6abc3913f7b948895480677f2beb3fa5f4fe2463cc92d4e85a893577f5f` |
| `models/whisper-adapters/b100/seed_33/adapter_model.safetensors` | local supplied bundle | `seed 33` | `01381dbf35327e579cb9c681692f44597bdc6e1439c0b35b110fe0adbe8794c1` |
| `models/whisper-adapters/b100/seed_44/adapter_config.json` | local supplied bundle | `seed 44` | `b6d83fdfba98d3b52eb2dec3495657e6b0f21df16ea2c49e74b21f04f2a38e1b` |
| `models/whisper-adapters/b100/seed_44/adapter_model.safetensors` | local supplied bundle | `seed 44` | `9ae4602b5d6d30666f127f46ecebf833ce0996515fbd752a97ef8ea142671d14` |
| `models/whisper-adapters/b100/seed_55/adapter_config.json` | local supplied bundle | `seed 55` | `78dd970c775a2b3e92955014144087884b3950f0ef468b6fbb10fd9829a1d041` |
| `models/whisper-adapters/b100/seed_55/adapter_model.safetensors` | local supplied bundle | `seed 55` | `29b674e7a418cc8b3144489c79c02830d5ab6fabf4efa7945f5bc74886a2d0e5` |

| File | Source URL | Revision | SHA256 |
| --- | --- | --- | --- |
| `data/reference/libritts-r-1089.wav` | https://huggingface.co/datasets/pharaouk/libritts_r/resolve/9725807a9c85b52a5aba775d9c4be780b37d82bd/ (LibriTTS-R test-clean, speaker 1089, `1089_134686_000002_000001.wav`; original corpus https://openslr.org/141/) | `9725807a9c85b52a5aba775d9c4be780b37d82bd` | `5a6192d37d246e42523614dc3ed7999078e17774b44a250f31dbd3624048bbb0` |
| `data/reference/libritts-r-1089-transcript.txt` | https://huggingface.co/datasets/pharaouk/libritts_r/resolve/9725807a9c85b52a5aba775d9c4be780b37d82bd/ (matching row transcript; CC BY 4.0) | `9725807a9c85b52a5aba775d9c4be780b37d82bd` | `25584f42d33f4c3356eb717ae11ecb356b662e887e55b5d09b66726884ae5677` |

### Current CPU inference environment (2026-12-14)

The phase 1a sanity gate ran under Python 3.14 on CPU: PyTorch `2.11.0+cpu`,
TorchAudio `2.11.0+cpu`, Transformers `4.57.3`, PEFT `0.17.1`, Qwen TTS
`0.1.1`, Piper TTS `1.9.0`; CUDA was unavailable. Earlier setup notes recorded
PyTorch `2.14.0+cpu` and Transformers `5.27.0`. Qwen TTS `0.1.1` forced the
Transformers change: its installed package metadata says
`Requires-Dist: transformers==4.57.3`. The TorchAudio CPU binary was paired
with the matching PyTorch `2.11.0+cpu` build; the previous Torch/TorchAudio
combination was incompatible for audio loading. This CPU environment is for
setup and sanity gating; Amendment 7 requires phase 1 synthesis and recognition
to use a single CUDA GPU machine.
