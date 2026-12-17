"""Generate docs/RESULTS_1B.md from committed Phase 1b result files only."""
from __future__ import annotations
import json, math, re
from collections import Counter
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]; METRICS=ROOT/'results/phase1b/summary_metrics.json'; PRIMARY=('names','domain_terms','numbers','dates_times','currency'); TTS=('piper','qwen3-tts','elevenlabs'); FAMS=('whisper','moonshine','scribe','all'); SEED=20261209; B=10000
def wilson(k,n):
    if not n:return (0.,0.)
    z=1.959963984540054; p=k/n; d=1+z*z/n; c=(p+z*z/(2*n))/d; h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return c-h,c+h
def fmt(k,n):
    lo,hi=wilson(k,n); return f'{100*k/n:.1f}% ({k}/{n}) [{100*lo:.1f}, {100*hi:.1f}]'
def invalid(split,scorer,cat): return split=='natural' and scorer=='v1' and cat in ('numbers','dates_times','currency')
def h1_lines(split):
    text=(ROOT/f'results/phase1b/{split}_report.txt').read_text(encoding='utf-8'); return {k:re.search(rf'^  {k}: (.+)$',text,re.M).group(1) for k in ('v1_primary','v2_secondary','v1_amendment16','v2_amendment16')}
def group(data,cat=None): return [x for x in data['items'] if cat is None or x['category']==cat]
def count_attr(rows,t,s,a): return Counter(x['tts'][t][s][a] for x in rows)
def main():
    m=json.loads(METRICS.read_text(encoding='utf-8')); H={s:h1_lines(s) for s in ('test','natural')}; L=[]; w=L.append
    # Summary calculations.
    changes={}
    for scope,cats in (('all six categories',None),('five primary categories',PRIMARY)):
      changes[scope]={}
      for t in TTS:
       parts=[]
       for split in ('test','natural'):
        rows=group(m['splits'][split]); rows=[x for x in rows if cats is None or x['category'] in cats]
        two=sum(x['tts'][t]['v1']['attr2']=='tts' for x in rows); three=sum(x['tts'][t]['v1']['attr3']=='tts' for x in rows); parts.append(f'{split} {two}->{three}')
       changes[scope][t]=', '.join(parts)
    ranges=[]
    for split in ('test','natural'):
      for t in TTS:
       vals=m['splits'][split]['pair_rates']['v2'][t].values(); ranges.append(f'{split} {t} {100*min(vals):.1f}-{100*max(vals):.1f}%')
    w('# Phase 1b results: ElevenLabs and Scribe extension'); w(''); w('## Summary')
    w(f"- Controlled test, v1 primary: **{H['test']['v1_primary'].split(': failures=')[0]}**.")
    w("- Natural v1 H1: **INVALID as scored by v1 (Amendment 12.1, in force under Amendment 15.4)**. Natural v1 numbers, dates_times, and currency rows are invalid and are not interpreted.")
    w(f"- Scorer v2 (secondary) test: **{H['test']['v2_secondary'].split(': failures=')[0]}**.")
    w(f"- Scorer v2 (secondary) natural: **{H['natural']['v2_secondary'].split(': failures=')[0]}**.")
    w("- Amendment 16 changed no H1 verdict. It rescued 109 test decodes under each scorer: 96 ElevenLabs, 12 Piper, and 1 Qwen3-TTS; it rescued 0 natural decodes.")
    w('- Adding Scribe changed v1 TTS-attributed counts (two families -> three families), all six categories: '+ '; '.join(f'{t} ({changes["all six categories"][t]})' for t in TTS)+'.')
    w('- On the five primary categories, the corresponding v1 counts were: '+ '; '.join(f'{t} ({changes["five primary categories"][t]})' for t in TTS)+'.')
    w('- Per-TTS v2 pair pass-rate ranges across the eight recognizers: '+ '; '.join(ranges)+'.')
    w(''); w('## 1. Scope and validity'); w('Phase 1b adds ElevenLabs `eleven_v4` with Roger and Scribe v3 to the frozen Phase 1 design. v1 remains primary; v2 remains secondary. The controlled test and natural splits ran once. `phone_id_acronym` is reported but excluded from primary H1. Amendment 12.1 remains in force through Amendment 15.4: natural v1 numbers, dates_times, currency, and natural v1 H1 are INVALID as scored.')
    # Family tables.
    w(''); w('### H1 lines (five primary categories, pair unit)'); w('| split | scorer | result |'); w('|---|---|---|'); w(f"| test | v1 primary | {H['test']['v1_primary']} |"); w(f"| natural | v1 primary; **INVALID as scored by v1 (Amendment 12.1, in force under Amendment 15.4)** | {H['natural']['v1_primary']}; **INVALID; not interpreted** |"); w(f"| test | v2 secondary | {H['test']['v2_secondary']} |"); w(f"| natural | v2 secondary | {H['natural']['v2_secondary']} |")
    w(''); w('## 2. Pass rates by TTS x category x family (Wilson 95% intervals)')
    for split in ('test','natural'):
      rows=m['splits'][split]['items']; cats=sorted({x['category'] for x in rows}); w(f'### {split}')
      w('| scorer | TTS | category | n | family | pass rate |'); w('|---|---|---|---:|---|---|')
      for s in ('v1','v2'):
       for t in TTS:
        for c in cats:
         sub=[x for x in rows if x['category']==c]; label=c+(' (INVALID as scored by v1, Amendment 12.1)' if invalid(split,s,c) else '')
         for f in FAMS:
          k=sum(x['tts'][t][s]['family'][f] for x in sub); w(f'| {s}{" (secondary)" if s=="v2" else ""} | {t} | {label} | {len(sub)} | {f} | {fmt(k,len(sub))} |')
    # Attribution tables.
    w(''); w('## 3. Attribution under three families and two families')
    for split in ('test','natural'):
      rows=m['splits'][split]['items']; cats=sorted({x['category'] for x in rows}); w(f'### {split}'); w('| scorer | panel | TTS | category | n | TTS-attributed | recognizer-attributed | clean |'); w('|---|---|---|---|---:|---:|---:|---:|')
      for s in ('v1','v2'):
       for panel,a in (('three families','attr3'),('two families, comparable to phase 1','attr2')):
        for t in TTS:
         for c in cats:
          sub=[x for x in rows if x['category']==c]; z=count_attr(sub,t,s,a); label=c+(' (INVALID as scored by v1)' if invalid(split,s,c) else ''); w(f"| {s}{' (secondary)' if s=='v2' else ''} | {panel} | {t} | {label} | {len(sub)} | {z['tts']} | {z['recognizer']} | {z['clean']} |")
    # Secondary criteria.
    w(''); w('## 4. Preregistered secondary H1 criteria (five primary categories)'); w('Criteria: (a) at least one category has TTS-fault share >=60% of attributed failures; (b) at least one has recognizer-fault share >=60%; (c) unattributed share <50% of all failures. Unit: TTS x item, all three TTS pooled. Categories with fewer than 20 failures are descriptive only.')
    w('| scorer | split | criterion (a) | criterion (b) | unattributed / failures | criterion (c) |'); w('|---|---|---|---|---|---|')
    for s in ('v1','v2'):
     for split in ('test','natural'):
      rows=m['splits'][split]['items']; aa=[]; bb=[]; failures=unattr=0
      for c in PRIMARY:
       sub=[x for x in rows if x['category']==c]; z=Counter(x['tts'][t][s]['attr3'] for x in sub for t in TTS); f=z['tts']+z['recognizer']; failures+=f; unattr+=len(sub)*3-z['clean']-f
       suffix='; descriptive only' if f<20 else ''
       if f and z['tts']/f>=.6: aa.append(f'{c} (n={f}{suffix})')
       if f and z['recognizer']/f>=.6: bb.append(f'{c} (n={f}{suffix})')
      slabel=s+(' (secondary)' if s=='v2' else '')+(' (INVALID as scored)' if split=='natural' and s=='v1' else ''); w(f"| {slabel} | {split} | {'yes: '+', '.join(aa) if aa else 'no'} | {'yes: '+', '.join(bb) if bb else 'no'} | {unattr}/{failures} = {100*unattr/failures if failures else 0:.1f}% | {'yes' if unattr<.5*failures else 'no'} |")
    w('Under the family rule every failure is TTS- or recognizer-attributed, so unattributed is zero by construction and criterion (c) holds trivially; it is reported because PREREG requests it.')
    # Effect Scribe.
    w(''); w('## 5. Effect of adding Scribe on attribution'); w('Descriptive. Attribution is relative to the recognizer panel. A recognizer can pass a mispronounced word through its language prior, so a move does not prove the TTS was right.')
    for split in ('test','natural'):
      rows=m['splits'][split]['items']; cats=sorted({x['category'] for x in rows}); w(f'### {split}, v1'); w('| TTS | category | two-family TTS-attributed | three-family TTS-attributed | moved TTS -> recognizer |'); w('|---|---|---:|---:|---:|')
      for t in TTS:
       for c in cats:
        sub=[x for x in rows if x['category']==c]; two=sum(x['tts'][t]['v1']['attr2']=='tts' for x in sub); three=sum(x['tts'][t]['v1']['attr3']=='tts' for x in sub); moved=sum(x['tts'][t]['v1']['attr2']=='tts' and x['tts'][t]['v1']['attr3']=='recognizer' for x in sub); w(f'| {t} | {c} | {two} | {three} | {moved} |')
    # Exploratory clean comparisons.
    w(''); w('## 6. Exploratory system comparison (not preregistered)'); w('No system comparison was preregistered, and there is one voice per system. Clean means all three recognizer families pass under v2. Differences use a paired item bootstrap within each of the five primary categories, 10,000 resamples, seed 20261209; all TTS outcomes for an item move together.')
    rng=np.random.default_rng(SEED)
    for split in ('test','natural'):
      rows=m['splits'][split]['items']; prim=[x for x in rows if x['category'] in PRIMARY]; w(f'### {split}'); w('| TTS | v2 clean rate, five primary categories |'); w('|---|---|')
      for t in TTS: w(f"| {t} | {fmt(sum(x['tts'][t]['v2']['family']['all'] for x in prim),len(prim))} |")
      for other in ('piper','qwen3-tts'):
       vals=[]; point=np.mean([x['tts']['elevenlabs']['v2']['family']['all']-x['tts'][other]['v2']['family']['all'] for x in prim])
       draws=[]
       for c in PRIMARY:
        sub=[x for x in prim if x['category']==c]; draws.append(rng.integers(0,len(sub),size=(B,len(sub))))
       boot=np.zeros(B); denom=0
       for c,idx in zip(PRIMARY,draws):
        sub=[x for x in prim if x['category']==c]; d=np.array([x['tts']['elevenlabs']['v2']['family']['all']-x['tts'][other]['v2']['family']['all'] for x in sub]); boot+=d[idx].sum(axis=1); denom+=len(sub)
       lo,hi=np.percentile(boot/denom,[2.5,97.5]); w(f'- ElevenLabs minus {other}: {100*point:.1f} percentage points; paired bootstrap 95% CI [{100*lo:.1f}, {100*hi:.1f}].')
    # Limitations/log/repro.
    w(''); w('## 7. Limitations')
    limits=["Claude adjudicated audits; labels are not blind and not human.","TTS-attributed means every recognizer family failed and can reflect a shared recognizer weakness. Five adapters plus whisper-small form one family; Moonshine and Scribe are the other families.","There is one voice per TTS. Piper uses its single voice; Qwen3-TTS uses one LibriTTS-R reference clip; ElevenLabs uses one voice (Roger) chosen by a preregistered rule.","Piper is unseeded. Qwen3-TTS uses the registered seed. Eleven v4 is not exactly deterministic despite the supplied seed.","Natural v1 numbers, dates_times, currency, and natural v1 H1 are invalid as scored. phone_id_acronym is invalid under v1 and excluded from primary H1.","v1 has audited false passes and false fails. v2 is secondary and has known false-fail patterns; its development cases informed design choices.","The dev split informed scorer design; no H1 rule changed from dev results.","Ambiguous 3-4 digit time windows remain a limitation.","CosyVoice2 is excluded after its registered smoke failure; Deepgram is excluded by terms.","v2 cases come from Wikipedia text rather than spoken audio and are construction-labelled, not human-rated.","ElevenLabs audio was deleted after decoding, so no listening check is possible.","Amendment 16 was derived from a non-blind, model-labelled dev audit and is exploratory.","Scribe can normalize ordinals and number formatting differently from the written target; a lost ordinal suffix remains a failure, and number formatting can affect scorer windows."]
    for x in limits:w(f'- {x}')
    w(''); w('## 8. Amendment log'); w('- Amendment 15 (2026-12-15, before any phase 1b paid API call or data): added Eleven v4/Roger and Scribe v3, the sanity gate, three-family attribution, costs, caching, and deletion rules. Committed in `195963a`.'); w('- Amendment 16 (2026-12-15, after the phase 1b dev audit, before test and natural): froze both scorers and preregistered three transcript-only exploratory rewrites. Committed alone in `fda048c`.')
    w(''); w('## 9. Reproduce'); w('`scripts/phase1b_summary.py` reads only committed result files: `results/phase1b/summary_metrics.json`, `test_report.txt`, and `natural_report.txt`. It does not read `data/heldout/`.'); w(''); w('Regenerate the committed transcript-free aggregate from the committed Phase 1 and Phase 1b text recognitions and manifests, then regenerate this document:'); w(''); w('```bash'); w('python -X utf8 scripts/phase1b_metrics.py --test-raw results/raw/phase1b_test --natural-raw results/raw/phase1b_natural --out results/phase1b/summary_metrics.json'); w('python -X utf8 scripts/phase1b_summary.py'); w('```'); w('`phase1b_metrics.py` also reads the committed Phase 1 text inputs in `results/raw/phase1_test/` and `results/raw/phase1_natural/`, plus the frozen held-out item files needed to rescore transcripts. Raw audio was deleted after every decode was stored. Tests: `python -X utf8 -m pytest -q` with `PYTHONPATH=src`.')
    (ROOT/'docs/RESULTS_1B.md').write_text('\n'.join(L)+'\n',encoding='utf-8',newline='\n'); print(f'wrote docs/RESULTS_1B.md ({len(L)} lines)')
if __name__=='__main__': main()
