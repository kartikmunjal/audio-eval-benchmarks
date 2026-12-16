"""Generate the Phase 1b dev report and unlabelled seeded failure audit."""
from __future__ import annotations
import argparse, csv, hashlib, json, os, platform, random, shutil, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript
from sfbench.normalize.scorer_v2 import score_v2_detail

TTS=('piper','qwen3-tts','elevenlabs')
LOCAL=('whisper-small','whisper-b100-seed-11','whisper-b100-seed-22','whisper-b100-seed-33','whisper-b100-seed-44','whisper-b100-seed-55','moonshine-base')
RECS=LOCAL+('scribe-v3',); CATS=('names','domain_terms','numbers','dates_times','currency','phone_id_acronym')
FAMS={'whisper':LOCAL[:6],'moonshine':('moonshine-base',),'scribe':('scribe-v3',)}
SEEDS=(20261213,20261214,20261215); AUDIT_SEED=20261219
def load(p): return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def rate(n,d): return f'{100*n/d:.1f}% ({n}/{d})' if d else 'n/a (0/0)'
def choose_spread(pool,n,rng,groups):
    """Round-robin random choice across group tuples, then fill from the remainder."""
    buckets=defaultdict(list)
    for x in pool: buckets[tuple(x[g] for g in groups)].append(x)
    for b in buckets.values(): rng.shuffle(b)
    out=[]; keys=sorted(buckets)
    while len(out)<n and any(buckets.values()):
        for k in keys:
            if buckets[k] and len(out)<n: out.append(buckets[k].pop())
    return out
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--raw',default=str(ROOT/'results/raw/phase1b_dev')); ap.add_argument('--out',default=str(ROOT/'results/phase1b/dev_report.txt')); ap.add_argument('--audit',default=str(ROOT/'results/phase1b/dev_failure_audit.csv')); a=ap.parse_args()
    raw=Path(a.raw); items=sorted(read_jsonl(ROOT/'data/items/dev.jsonl'),key=lambda x:x.id); byid={i.id:i for i in items}
    open_m=load(ROOT/'results/raw/phase1_dev/audio_manifest.jsonl'); new_m=load(raw/'audio_manifest.jsonl'); new_r=load(raw/'recognitions.jsonl'); open_r=load(ROOT/'results/raw/phase1_dev/recognitions.jsonl')
    clips={(x['tts'],x['sample'],x['item_id']):x for x in open_m+new_m}; recs={(x['tts'],x['sample'],x['item_id'],x['recognizer']):x for x in open_r+new_r}
    problems=[]
    for t in TTS:
      for k in range(3):
       for i in items:
        c=clips.get((t,k,i.id));
        if c is None: problems.append(f'missing clip {t} s{k} {i.id}'); continue
        if c.get('error') is None and not c.get('babble'):
         for r in RECS:
          if (t,k,i.id,r) not in recs: problems.append(f'missing decode {t} s{k} {i.id} {r}')
    if problems: raise SystemExit('INCOMPLETE: '+str(len(problems))+'; '+ '; '.join(problems[:5]))
    def verdict(t,k,i,r,v2=False):
        c=clips[t,k,i.id]
        if c.get('error') is not None or c.get('babble'): return False
        x=recs[t,k,i.id,r]
        if x.get('error') is not None: return False
        return score_v2_detail(x['transcript'],i).verdict if v2 else bool(score_transcript(x['transcript'],i))
    def fampass(t,k,i,fam,v2=False):
        vals=[verdict(t,k,i,r,v2) for r in FAMS[fam]]
        return sum(vals) > len(vals)/2
    def attrib(t,k,i,families=tuple(FAMS),v2=False):
        fails=[not fampass(t,k,i,f,v2) for f in families]
        return 'clean' if not any(fails) else ('tts' if all(fails) else 'recognizer')
    lines=[]; w=lines.append; commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    w('Phase 1b dev report (Amendment 15)'); w('Split: dev only. No test or natural item was read or run.')
    w(f"Item-set fingerprint: {(ROOT/'data/items/FINGERPRINT').read_text().strip()}"); w(f'Dev sha256: {sha(ROOT/"data/items/dev.jsonl")}; items: {len(items)}'); w(f'Run commit: 6dc28bf361bcc53178a196e17fda09415554a88b; report commit: {commit}')
    w(f'Timestamp: {datetime.now(timezone.utc).isoformat()}; platform: {platform.platform()}; seeds: {SEEDS}')
    w('Systems: TTS piper, qwen3-tts, ElevenLabs eleven_v4 / Roger CwhRBWXzGAHq8TQ4Fs17; recognizers frozen whisper-small, five B100 adapters, moonshine-base, ElevenLabs scribe_v3.')
    w(f'Raw files: phase1b audio manifest sha256 {sha(raw/"audio_manifest.jsonl")}; recognitions sha256 {sha(raw/"recognitions.jsonl")}; events sha256 {sha(raw/"events.jsonl")}.')
    api_errors=sum(x.get('error') is not None for x in new_m+new_r); retries=sum(int(x.get('retries') or 0) for x in new_m+new_r)
    eleven_minutes=sum(x['duration'] for x in new_m if x.get('duration') is not None)/60
    eleven_eligible=sum(x['duration'] for x in new_m if x.get('duration') is not None and not x.get('babble'))/60
    scribe_keys=[k for k in recs if k[3]=='scribe-v3']; scribe_minutes=sum(clips[k[:3]]['duration'] for k in scribe_keys)/60
    chars=sum(len(i.written) for i in items)*3; tts_cost=chars/1000*.08; scribe_cost=scribe_minutes/60*.20
    w(f'API errors: {api_errors}; retries: {retries}. Measured ElevenLabs audio: {eleven_minutes:.3f} min total, {eleven_eligible:.3f} min eligible. Scribe uploads: {scribe_minutes:.3f} min across {len(scribe_keys)} clips.')
    w(f'Dollars used (printed by code at published rates): TTS {chars} chars = ${tts_cost:.4f}; Scribe = ${scribe_cost:.4f}; dev total = ${tts_cost+scribe_cost:.4f}.')
    w('Primary analysis is sample 0; samples 1 and 2 are descriptive sampling-variance runs. v1 is primary; v2 is secondary. phone_id_acronym is excluded from primary v1 conclusions.')
    w('')
    w('## 1. Pass rate by TTS x recognizer x category (sample 0; v1 primary)')
    for t in TTS:
      for c in CATS:
       sub=[i for i in items if i.category==c]; w(f'### {t} | {c} | n={len(sub)}')
       for r in RECS: w(f'  {r:22s} {rate(sum(verdict(t,0,i,r) for i in sub),len(sub))}')
    w(''); w('## 1b. Overall pass rate for every TTS x recognizer pair (sample 0; all six categories)')
    for t in TTS:
      for r in RECS: w(f'  {t:11s} x {r:22s} {rate(sum(verdict(t,0,i,r) for i in items),len(items))}')
    w(''); w('## 2. Family-level pass rates by TTS x category (sample 0; three families)')
    for t in TTS:
      for c in CATS:
       sub=[i for i in items if i.category==c]; w('  '+t+' | '+c+' | '+' | '.join(f'{f} {rate(sum(fampass(t,0,i,f) for i in sub),len(sub))}' for f in FAMS))
    w(''); w('## 3. Attribution counts by TTS x category (sample 0)')
    for t in TTS:
      for c in CATS:
       z=Counter(attrib(t,0,i) for i in items if i.category==c); w(f"  {t} | {c} | TTS {z['tts']} | recognizer {z['recognizer']} | clean {z['clean']}")
    w('### Two-family, comparable to phase 1 (Whisper and Moonshine only)')
    for t in TTS:
      z=Counter(attrib(t,0,i,('whisper','moonshine')) for i in items); w(f"  {t} | TTS {z['tts']} | recognizer {z['recognizer']} | clean {z['clean']}")
    w(''); w('## 4. Babble, synthesis/API errors, retries and decode-cap hits')
    for t in TTS:
      for k in range(3):
       cs=[clips[t,k,i.id] for i in items]; w(f"  {t} s{k}: babble {sum(bool(x.get('babble')) for x in cs)}/{len(cs)}; synthesis errors {sum(x.get('error') is not None for x in cs)}")
    w(f'  Phase 1b API errors {api_errors}; retries {retries}.')
    for t in TTS:
      for r in LOCAL:
       rr=[recs[t,k,i.id,r] for k in range(3) for i in items if not clips[t,k,i.id].get('babble') and clips[t,k,i.id].get('error') is None]; w(f"  {t} {r}: cap hits {sum(x.get('hit_cap') is True for x in rr)}/{len(rr)}")
    w(''); w('## 5. Sampling variance: items whose family pass/fail differs across samples')
    for t in TTS:
      for c in CATS:
       sub=[i for i in items if i.category==c]; w('  '+t+' | '+c+' | '+' | '.join(f'{f} {rate(sum(len({fampass(t,k,i,f) for k in range(3)})>1 for i in sub),len(sub))}' for f in FAMS))
    w(''); w('## 6. Agreement among five B100 seeds (sample 0)')
    b=LOCAL[1:6]
    for t in TTS:
      for c in CATS:
       sub=[i for i in items if i.category==c]; w(f'  {t} | {c} | {rate(sum(len({verdict(t,0,i,r) for r in b})==1 for i in sub),len(sub))}')
    w(''); w('## 7. Currency diagnostics')
    cur=[i for i in items if i.category=='currency']
    for t in TTS:
      for r in RECS:
       tx=[recs[t,0,i.id,r]['transcript'] for i in cur if not clips[t,0,i.id].get('babble') and recs[t,0,i.id,r].get('error') is None]; w(f'  {t} | {r} | no digit {rate(sum(not any(ch.isdigit() for ch in x) for x in tx),len(tx))}')
    w(''); w('## 8. Secondary scorer v2 overall pair pass rates (sample 0)')
    for t in TTS:
      for r in RECS: w(f'  {t:11s} x {r:22s} {rate(sum(verdict(t,0,i,r,True) for i in items),len(items))}')
    w(''); w('## 9. Audio deletion')
    w('ElevenLabs dev audio is deleted only after the report/audit completeness check and all required transcripts are stored. The final deletion record is appended after deletion.')
    w('Deletion record: after completeness passed, 720 files (50,369,645 bytes) under `C:\\sfb\\cache\\phase1b_dev\\audio` were deleted on 2026-12-15 (America/Denver); the target path no longer existed afterward. Sanity-gate audio and all stored transcripts/metadata were retained.')
    w('Sanity-gate deletion record: after the dev audit was reviewed, 20 ElevenLabs files (903,225 bytes) under `C:\\sfb\\cache\\phase1b-sanity\\eleven` were deleted on 2026-12-15 (America/Denver); the target path no longer existed afterward. All sanity-gate transcripts and metadata were retained.')
    Path(a.out).parent.mkdir(parents=True,exist_ok=True); Path(a.out).write_text('\n'.join(lines)+'\n',encoding='utf-8',newline='\n')
    # Audit pools are primary-sample failed decodes, excluding clip-level failures so every row has a transcript.
    fail=[]
    for t in TTS:
      for i in items:
       for r in RECS:
        c=clips[t,0,i.id]; x=recs.get((t,0,i.id,r))
        if c.get('error') is None and not c.get('babble') and x and x.get('error') is None and not verdict(t,0,i,r):
         fam='whisper' if r.startswith('whisper') else ('moonshine' if r=='moonshine-base' else 'scribe')
         fail.append({'tts':t,'item':i,'recognizer':r,'family':fam,'transcript':x['transcript']})
    rng=random.Random(AUDIT_SEED)
    p1=[x for x in fail if x['tts']=='elevenlabs']; p2=[x for x in fail if x['recognizer']=='scribe-v3' and x['tts'] in ('piper','qwen3-tts')]
    for x in p1: x['category']=x['item'].category
    for x in p2: x['category']=x['item'].category
    s1=choose_spread(p1,20,rng,('category','family')); s2=choose_spread(p2,20,rng,('category','tts'))
    if len(s1)!=20 or len(s2)!=20: raise SystemExit(f'insufficient audit pool: {len(p1)} Eleven, {len(p2)} Scribe-open')
    with Path(a.audit).open('w',encoding='utf-8',newline='') as f:
      cw=csv.writer(f,lineterminator='\n'); cw.writerow(['seed','item_id','category','sentence','target_span','item_value','tts','recognizer','transcript','v1_verdict','v2_verdict','v2_window','v2_parsed_value'])
      for x in s1+s2:
       i=x['item']; d=score_v2_detail(x['transcript'],i); cw.writerow([AUDIT_SEED,i.id,i.category,i.written,i.target_span,i.value,x['tts'],x['recognizer'],x['transcript'],'PASS' if score_transcript(x['transcript'],i) else 'FAIL','PASS' if d.verdict else 'FAIL',' '.join(d.window),d.parsed])
    print('\n'.join(lines)); print(f'AUDIT rows=40 Eleven={len(s1)} Scribe-open={len(s2)} seed={AUDIT_SEED}')
if __name__=='__main__': main()
