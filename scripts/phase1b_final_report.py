"""Generate Phase 1b held-out reports, Amendment 16 sensitivity, and RESULTS_1B."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript
from sfbench.normalize.scorer_v2 import score_v2

TTS=('piper','qwen3-tts','elevenlabs'); LOCAL=('whisper-small','whisper-b100-seed-11','whisper-b100-seed-22','whisper-b100-seed-33','whisper-b100-seed-44','whisper-b100-seed-55','moonshine-base'); RECS=LOCAL+('scribe-v3',)
FAMS={'whisper':LOCAL[:6],'moonshine':('moonshine-base',),'scribe':('scribe-v3',)}
PRIMARY=('names','domain_terms','numbers','dates_times','currency'); BOOT=10000; BSEED=20261209
def load(p): return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rate(n,d): return f'{100*n/d:.1f}% ({n}/{d})' if d else 'n/a'
def rewrite(text):
    out=text
    # amount + currency + subunit; keep currency and move subunit into decimal part
    out=re.sub(r'(?i)\b([0-9][0-9,]*(?:\.[0-9]+)?)\s+([A-Z]{3}|dollars?|euros?|pounds?|francs?|rupees?|yen|yuan|pesos?)\s+and\s+([0-9]{1,2})\s+(?:cents?|pence|paise|centimes)\b',lambda m:f"{m.group(1).split('.')[0]}.{int(m.group(3)):02d} {m.group(2)}",out)
    out=re.sub(r'(?i)\b(\d{3,4})\s*(a\.?m\.?|p\.?m\.?)\b',lambda m:f"{int(m.group(1))//100}:{int(m.group(1))%100:02d} {m.group(2)}",out)
    out=re.sub(r'(?i)(?<=\d)\s+dash\s+(?=\d)',' ',out)
    return out
def h1(bycat,table):
    rng=np.random.default_rng(BSEED); cats=list(PRIMARY)
    arr={c:np.array([sum(not table[(t,i.id,r)] for t in TTS for r in RECS) for i in bycat[c]]) for c in cats}
    totals=np.array([arr[c].sum() for c in cats],float); order=sorted(range(5),key=lambda k:(-totals[k],cats[k])); share=totals[order[:2]].sum()/totals.sum()
    boots=np.zeros((BOOT,5))
    for k,c in enumerate(cats): boots[:,k]=arr[c][rng.integers(0,len(arr[c]),size=(BOOT,len(arr[c])))].sum(axis=1)
    bs=np.sort(boots,axis=1)[:,-2:].sum(axis=1)/boots.sum(axis=1); lo,hi=np.percentile(bs,[2.5,97.5]); p=float(np.mean(bs<=.5)); verdict='PASS' if share>.5 and p<.05 else 'FAIL'
    return f"H1 {verdict}: worst={cats[order[0]]},{cats[order[1]]}; share={share:.4f} ({int(totals[order[:2]].sum())}/{int(totals.sum())}); 95% CI [{lo:.4f},{hi:.4f}]; one-sided p={p:.4f}; failures="+';'.join(f'{c}:{int(totals[k])}' for k,c in enumerate(cats))
def process(split,raw):
    item_path=ROOT/('data/heldout/test.jsonl' if split=='test' else 'data/heldout/natural_final.jsonl'); items=sorted(read_jsonl(item_path),key=lambda x:x.id); byid={i.id:i for i in items}; cats=sorted({i.category for i in items}); bycat={c:[i for i in items if i.category==c] for c in cats}
    om=load(ROOT/f'results/raw/phase1_{split}/audio_manifest.jsonl'); nm=load(Path(raw)/'audio_manifest.jsonl'); orr=load(ROOT/f'results/raw/phase1_{split}/recognitions.jsonl'); nr=load(Path(raw)/'recognitions.jsonl')
    clips={(x['tts'],x['item_id']):x for x in om+nm}; recs={(x['tts'],x['item_id'],x['recognizer']):x for x in orr+nr}
    problems=[]
    for t in TTS:
      for i in items:
       c=clips.get((t,i.id));
       if c is None: problems.append('clip'); continue
       if c.get('error') is None and not c.get('babble'):
        for r in RECS:
         if (t,i.id,r) not in recs: problems.append('decode')
    if problems: raise ValueError(f'{split} incomplete: {Counter(problems)}')
    def table(scorer,rew=False):
      z={}
      for t in TTS:
       for i in items:
        c=clips[t,i.id]
        for r in RECS:
         if c.get('error') is not None or c.get('babble'): z[t,i.id,r]=False
         else:
          x=recs[t,i.id,r]; text=x['transcript'] if x.get('error') is None else ''
          z[t,i.id,r]=bool(scorer(text,i)) or (rew and bool(scorer(rewrite(text),i)))
      return z
    v1=table(score_transcript); v2=table(score_v2); s1=table(score_transcript,True); s2=table(score_v2,True)
    def fampass(tab,t,i,f):
      vals=[tab[t,i.id,r] for r in FAMS[f]]; return sum(vals)>len(vals)/2
    def attr(tab,t,i,fams=tuple(FAMS)):
      fail=[not fampass(tab,t,i,f) for f in fams]; return 'clean' if not any(fail) else ('tts' if all(fail) else 'recognizer')
    affected={}
    for name,base,sens in (('v1',v1,s1),('v2',v2,s2)):
      affected[name]=Counter((t,r) for t in TTS for i in items for r in RECS if not base[t,i.id,r] and sens[t,i.id,r])
    api_errors=sum(x.get('error') is not None for x in nm+nr); retries=sum(int(x.get('retries') or 0) for x in nm+nr); eleven_min=sum(x['duration'] for x in nm if x.get('duration') is not None)/60
    skeys=[k for k in recs if k[2]=='scribe-v3']; smin=sum(clips[k[:2]]['duration'] for k in skeys)/60; chars=sum(len(i.written) for i in items); cost=chars/1000*.08+smin/60*.20
    L=[]; w=L.append; w(f'Phase 1b {split} report (Amendments 15 and 16)'); w(f'Summary: {len(items)} items; 3 TTS x 8 recognizers; v1 primary, v2 secondary; run once at fda048c; no post-split changes.'); w(f'Items sha256 {sha(item_path)}; raw manifest {sha(Path(raw)/"audio_manifest.jsonl")}; raw recognitions {sha(Path(raw)/"recognitions.jsonl")}.'); w(f'Run counts: ElevenLabs clips {len(nm)}; stored Phase 1b recognitions {len(nr)}; API errors {api_errors}; retries {retries}; ElevenLabs audio {eleven_min:.3f} min; Scribe {smin:.3f} min/{len(skeys)} clips; dollars used ${cost:.4f}.'); w('phone_id_acronym is reported but excluded from primary H1. Lost ordinal suffixes remain failures. Attribution uses family rules only; audio is not listened to.'); w('')
    w('## 1. v1 primary pass rates by TTS x recognizer x category')
    for t in TTS:
     for c in cats: w(f"  {t}|{c}: "+' | '.join(f'{r} {rate(sum(v1[t,i.id,r] for i in bycat[c]),len(bycat[c]))}' for r in RECS))
    w(''); w('## 2. Three-family attribution (v1 primary)')
    for t in TTS:
     for c in cats: z=Counter(attr(v1,t,i) for i in bycat[c]); w(f"  {t}|{c}: TTS {z['tts']}; recognizer {z['recognizer']}; clean {z['clean']}")
    w('## 3. Two-family attribution, comparable to phase 1')
    for t in TTS:
     z=Counter(attr(v1,t,i,('whisper','moonshine')) for i in items); w(f"  {t}: TTS {z['tts']}; recognizer {z['recognizer']}; clean {z['clean']}")
    w(''); w('## 4. Babble, API errors and retries')
    for t in TTS: w(f"  {t}: babble {sum(bool(clips[t,i.id].get('babble')) for i in items)}/{len(items)}; synthesis errors {sum(clips[t,i.id].get('error') is not None for i in items)}")
    w(f'  API errors {api_errors}; retries {retries}.')
    w(''); w('## 5. H1')
    hlines={'v1_primary':h1(bycat,v1),'v2_secondary':h1(bycat,v2),'v1_amendment16':h1(bycat,s1),'v2_amendment16':h1(bycat,s2)}
    for k,x in hlines.items(): w(f'  {k}: {x}')
    w(''); w('## 6. v2 secondary overall pair pass rates')
    for t in TTS:
     for r in RECS: w(f'  {t}|{r}: {rate(sum(v2[t,i.id,r] for i in items),len(items))}')
    w(''); w('## 7. Amendment 16 exploratory transcript-rewrite sensitivity')
    for name in ('v1','v2'):
     w(f'### {name} newly passing decodes')
     for t in TTS:
      for r in RECS: w(f'  {t}|{r}: {affected[name][t,r]}')
     w('  affected by TTS: '+ '; '.join(f'{t} {sum(n for (tt,_),n in affected[name].items() if tt==t)}' for t in TTS))
    w(''); w('## 8. Limitations')
    w('One commercial TTS voice and one commercial recognizer; Eleven v4 nondeterminism; test/natural run once; scorer v1 known false fails; v2 secondary; Amendment 16 is exploratory and derived from the non-blind, non-human dev audit; audio deleted after complete decoding, so no listening check; phone_id_acronym excluded from primary conclusions; family membership, not listening, determines attribution.')
    deletion={'test':(360,25105399),'natural':(309,51764020)}[split]
    w(f'Deletion record: after completeness passed, {deletion[0]} ElevenLabs {split} files ({deletion[1]:,} bytes) under `C:\\sfb\\cache\\phase1b_{split}\\audio` were deleted on 2026-12-16 (America/Denver); the target path no longer existed afterward.')
    Path(ROOT/f'results/phase1b/{split}_report.txt').write_text('\n'.join(L)+'\n',encoding='utf-8',newline='\n')
    return {'split':split,'items':len(items),'clips':len(nm),'recognitions':len(nr),'errors':api_errors,'retries':retries,'eleven_minutes':eleven_min,'scribe_minutes':smin,'cost':cost,'h1':hlines,'affected':{k:{f'{t}|{r}':v for (t,r),v in c.items()} for k,c in affected.items()},'lines':L,'clips_map':clips}
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--test-raw',required=True); ap.add_argument('--natural-raw',required=True); a=ap.parse_args(); out=[process('test',a.test_raw),process('natural',a.natural_raw)]
    sens=['Amendment 16 sensitivity','Transcript-only rewrites; exploratory; primary scorers frozen.']
    for x in out:
      sens += ['',f"## {x['split']}"]+[f"{k}: {v}" for k,v in x['h1'].items()]
      for scorer,counts in x['affected'].items(): sens.append(f"{scorer} affected: "+'; '.join(f'{k}={v}' for k,v in sorted(counts.items())))
    (ROOT/'results/phase1b/amendment16_sensitivity.txt').write_text('\n'.join(sens)+'\n',encoding='utf-8',newline='\n')
    D=['# Phase 1b results','',f"Phase 1b added ElevenLabs eleven_v4 (Roger) and Scribe v3. Both held-out splits ran once with v1 primary and v2 secondary. Test: {out[0]['h1']['v1_primary']}. Natural: {out[1]['h1']['v1_primary']}.",'','## Summary']
    for x in out: D += [f"### {x['split']}",f"- Run: {x['items']} items, {x['clips']} ElevenLabs clips, {x['recognitions']} new recognitions, {x['errors']} API errors, {x['retries']} retries, ${x['cost']:.4f}.",f"- v1 primary: {x['h1']['v1_primary']}",f"- v2 secondary: {x['h1']['v2_secondary']}",f"- Amendment 16 v1: {x['h1']['v1_amendment16']}",f"- Amendment 16 v2: {x['h1']['v2_amendment16']}",'']
    D += ['## Attribution','Three-family attribution is in each split report. Each report also gives Whisper+Moonshine-only attribution labelled “two-family, comparable to phase 1”.','','## Limitations','The limitations in Amendment 16 apply: transcript rewrites are exploratory and dev-derived; v1 remains primary and frozen; v2 remains secondary and frozen; a lost ordinal suffix fails; no listening adjudication was possible after audio deletion. One ElevenLabs voice and model limits generalization. phone_id_acronym is not part of primary H1.']
    (ROOT/'docs/RESULTS_1B.md').write_text('\n'.join(D)+'\n',encoding='utf-8',newline='\n'); print(json.dumps([{k:v for k,v in x.items() if k not in ('lines','clips_map')} for x in out],indent=2))
if __name__=='__main__': main()
