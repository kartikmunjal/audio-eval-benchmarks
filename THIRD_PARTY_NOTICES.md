# Third-party notices

This file records third-party material used to construct, validate, or run the
benchmark. Model weights and audio are not distributed by this repository.

## Wikipedia

Natural-split sentences come from the English Wikipedia `20231101.en` dump,
pinned at `b04c8d1ceb2f5cd4588862100d08de323dccfbaa`. The source text is available
under CC BY-SA 3.0 and the GNU Free Documentation License (GFDL). Credit the
Wikipedia contributors, retain the applicable license notice, and indicate
changes. Each natural item retains `article_title` and `revision_id`; the
corresponding source revision is:

`https://en.wikipedia.org/w/index.php?title=<URL-ENCODED_ARTICLE_TITLE>&oldid=<REVISION_ID>`

Sources: https://huggingface.co/datasets/wikimedia/wikipedia/tree/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/20231101.en
and https://foundation.wikimedia.org/wiki/Terms_of_Use

## WikiText-103

Scorer-v2 development and gate cases use WikiText-103 at revision
`b08601e04326c79dfdd32d625aee71d232d685c3`. The pinned dataset card has an
internal license discrepancy: its metadata header records CC BY-SA 3.0 and
GFDL, while its prose licensing section links CC BY-SA 4.0. This project
records both and applies the conservative attribution and share-alike duties.

Source: https://huggingface.co/datasets/Salesforce/wikitext/blob/b08601e04326c79dfdd32d625aee71d232d685c3/README.md

Citation:

Stephen Merity, Caiming Xiong, James Bradbury, and Richard Socher. “Pointer
Sentinel Mixture Models.” arXiv:1609.07843, 2016.

## LibriTTS-R reference clip

Qwen3-TTS used LibriTTS-R test-clean clip `1089_134686_000002_000001.wav`, the
first filename-sorted utterance from speaker 1089 whose duration is between 5
and 10 seconds. LibriTTS-R is licensed CC BY 4.0. The clip is not committed.

Source: https://openslr.org/141/

Citation:

Yuma Koizumi, Heiga Zen, Shigeki Karita, Yifan Ding, Kohei Yatabe, Nobuyuki
Morioka, Michiel Bacchiani, Yu Zhang, Wei Han, and Ankur Bapna. “LibriTTS-R: A
Restored Multi-Speaker Text-to-Speech Corpus.” Interspeech 2023.

## WikiPron and Wiktionary

WikiPron software is licensed Apache-2.0. Pronunciation data extracted through
WikiPron comes from Wiktionary and remains subject to Wiktionary’s CC BY-SA
terms. Credit Wiktionary contributors and WikiPron, retain the applicable
license, and indicate transformations. The pinned WikiPron commit is
`d282e848a211ea31cfd730f0ced8bc8cdab9e83d`.

Sources: https://github.com/CUNY-CL/wikipron/tree/d282e848a211ea31cfd730f0ced8bc8cdab9e83d
and https://www.wiktionary.org/

## CMU Pronouncing Dictionary

CMUdict is pinned at commit `74790861f652b15e4ac49015a90074ad62a27690`.
Its BSD-2-Clause-style notice follows verbatim:

> Copyright (C) 1993-2015 Carnegie Mellon University. All rights reserved.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice,
> this list of conditions and the following disclaimer. The contents of this
> file are deemed to be source code.
>
> 2. Redistributions in binary form must reproduce the above copyright
> notice, this list of conditions and the following disclaimer in the
> documentation and/or other materials provided with the distribution.
>
> This work was supported in part by funding from the Defense Advanced
> Research Projects Agency, the Office of Naval Research and the National
> Science Foundation of the United States of America, and by member companies
> of the Carnegie Mellon Sphinx Speech Consortium. We acknowledge the
> contributions of many volunteers to the expansion and improvement of this
> dictionary.
>
> THIS SOFTWARE IS PROVIDED BY CARNEGIE MELLON UNIVERSITY ``AS IS'' AND ANY
> EXPRESSED OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED
> WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
> DISCLAIMED. IN NO EVENT SHALL CARNEGIE MELLON UNIVERSITY NOR ITS EMPLOYEES
> BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
> CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
> SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
> INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
> CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
> ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
> POSSIBILITY OF SUCH DAMAGE.

Source: https://github.com/cmusphinx/cmudict/blob/74790861f652b15e4ac49015a90074ad62a27690/LICENSE

## Models

- Piper `en_US-lessac-medium`: the `rhasspy/piper-voices` repository labels
  the weights MIT, but the voice model card points to the Lessac Blizzard 2013
  research-only source-data agreement. This repository does not package or
  redistribute the voice. Users must fetch it from the model card and assess
  the source-data terms. Sources:
  https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/lessac/medium/MODEL_CARD
  and https://www.cstr.ed.ac.uk/projects/blizzard/2013/lessac_blizzard2013/license.html
- Qwen3-TTS-12Hz-0.6B-Base, revision
  `5d83992436eae1d760afd27aff78a71d676296fc`: Apache-2.0.
  Source: https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base
- OpenAI Whisper-small, revision
  `97ff8e2b962f6284bb3254c54a7bb6c03379f54f`: Apache-2.0.
  Source: https://huggingface.co/openai/whisper-small
- Moonshine base, revision `7a73d8d55ac0ba2ef3ae761593f6784b51f96dcf`:
  MIT. Source: https://huggingface.co/moonshine-ai/moonshine-base
- The B100 Whisper adapters are derived from Apache-2.0 Whisper-small. Their
  originating project’s code is MIT and its model artifacts retain upstream
  licenses. Source: https://github.com/kartikmunjal/whisper-domain-adaptation

The full pinned model inventory and hashes are in `docs/MODELS.md`.
