# Phase 1a TTS sanity gate notes

## CosyVoice2 integration workarounds

The pinned source checkout is `vendor/CosyVoice` at
`06becc8476ae40d1cb9afe8143e7311e650a301c`. The integration currently has
these compatibility accommodations:

| Accommodation | Reason | Difference from upstream |
| --- | --- | --- |
| Add the pinned CosyVoice checkout and its `third_party/Matcha-TTS` directory to `sys.path`. | The checkout is vendored locally rather than installed as a system package. | The upstream `example.py` adds only `third_party/Matcha-TTS`; its run assumes the checkout is the working directory. |
| Supply an import-only `pyworld` module if unavailable. | CosyVoice's config imports a training dataset module that imports `pyworld`, which is not used by the inference path and has no compatible wheel in this Python environment. | Upstream expects the real `pyworld` package. The stub intentionally provides no functions. |
| Replace CosyVoice `load_wav` with SoundFile plus SciPy `resample_poly`, returning mono float32 Torch tensors. | The installed CPU torchaudio version cannot use the upstream loader without TorchCodec; SoX is also absent. | Upstream uses its torchaudio-based loader/resampler. The patch keeps upstream requested sample rates (16 kHz for speech tokens/speaker embedding, 24 kHz for speech features) but changes decoding, mono conversion, and resampling implementation. |
| Hide optional `wetext` during frontend initialization. | Constructing its normalizer attempted to retrieve unpinned ModelScope assets. | Upstream uses TTSFRD if installed; otherwise it uses WeText when available. When neither initializes, upstream falls back to its built-in English number spelling and paragraph splitting. This integration forces that fallback and therefore omits WeText normalization. |
| Keep JIT, TensorRT, vLLM, and fp16 disabled. | The integration is CPU float32. | The public zero-shot example uses `AutoModel` defaults; those optional accelerators are not used by the example call itself. |

## Official zero-shot example and this attempt

At the pinned checkout, `vendor/CosyVoice/example.py`'s CosyVoice2 example
constructs `AutoModel(model_dir='pretrained_models/CosyVoice2-0.5B')` and calls:

```python
cosyvoice.inference_zero_shot(
    '收到好友从远方寄来的生日礼物，那份意外的惊喜与深深的祝福让我心中充满了甜蜜的快乐，笑容如花儿般绽放。',
    '希望你以后能够做的比我还好呦。',
    './asset/zero_shot_prompt.wav',
)
```

It passes the prompt transcript as a string and the prompt audio as a WAV path;
the frontend decodes that path, derives speaker embedding and speech features,
and resamples it to the model's expected rates. The example saves each
`tts_speech` tensor with `cosyvoice.sample_rate` (24,000 Hz for this checkpoint).
`text_frontend` defaults to `True`: upstream normalizes the prompt without
splitting, normalizes and splits target text, uses TTSFRD if available, else
WeText if available, and otherwise applies built-in English number spelling
and paragraph splitting. A comment directly above the official CosyVoice2
example says to pass `text_frontend=False` to reproduce the model project's
published demo behavior.

One documented fix attempt was made for this gate: use the official `AutoModel`
factory, call `inference_zero_shot` with the Amendment 5 speaker-1089 prompt
transcript and unchanged reference WAV path, save at `sample_rate`, and pass
`text_frontend=False` as the upstream example's published-demo recommendation.
The reference clip and model revision remain unchanged. CPU loader and missing
`pyworld` accommodations above remain necessary in this environment. The gate
report records whether this attempt clears the preregistered threshold.

CosyVoice2-0.5B could not be run correctly in our CPU environment after one documented fix attempt (all 20 sanity-gate clips ran to the length limit with repetitive output, consistent with an integration failure: patched audio loader, stubbed pyworld, no text normalizer). Per PREREG Amendment 7 it is excluded and not benchmarked. This is not a measurement of the model's quality.

## Gate text

`data/sanity/harvard_lists_1_2.txt` records the 20 sentences in source order.
The source identifies them as Appendix C, “1965 Revised List of Phonetically
Balanced Sentences (Harvard Sentences),” in IEEE Recommended Practice for
Speech Quality Measurements (1969). The transcription source is the Columbia
University Harvard Sentences page cited in that file.
