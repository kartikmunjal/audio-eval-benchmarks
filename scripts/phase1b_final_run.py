"""Run one frozen Phase 1b held-out split; use only on norgate after preregistration."""
from __future__ import annotations
import argparse, json, os, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'scripts')); sys.path.insert(0,str(ROOT/'src'))
import phase1b_dev_run as d
from sfbench.items.schema import read_jsonl
def run(split):
    d.DEV=ROOT/('data/heldout/test.jsonl' if split=='test' else 'data/heldout/natural_final.jsonl'); d.RAW=ROOT/f'results/raw/phase1b_{split}'; d.CACHE=ROOT/f'cache/phase1b_{split}'; d.MANIFEST=d.RAW/'audio_manifest.jsonl'; d.RECS=d.RAW/'recognitions.jsonl'; d.EVENTS=d.RAW/'events.jsonl'
    key=os.environ.get('ELEVENLABS_API_KEY')
    if not key: raise RuntimeError('ELEVENLABS_API_KEY missing')
    selected=sorted(read_jsonl(d.DEV),key=lambda x:x.id); d.append(d.EVENTS,{'event':'run_start','utc':d.now(),'commit':'fda048c1824801beb80fbd00f948404b42700414','split':split,'items':len(selected),'item_sha256':d.sha(d.DEV),'seed':d.SAMPLE_SEEDS[0]})
    d.synth(selected,True,key); d.local_asr(selected,True)
    done=d.key_set(d.RECS,'rec'); manifests=d.rows(ROOT/f'results/raw/phase1_{split}/audio_manifest.jsonl')+d.rows(d.MANIFEST); pending=[r for r in manifests if r['sample']==0 and r.get('error') is None and not r.get('babble') and (r['tts'],0,r['item_id'],'scribe-v3') not in done]; pending.sort(key=lambda r:(r['tts'],r['item_id']))
    for n,r in enumerate(pending,1):
        row={'tts':r['tts'],'sample':0,'item_id':r['item_id'],'recognizer':'scribe-v3','utc':d.now()}; start=time.perf_counter()
        try: text,h,retries=d.scribe_request(ROOT/r['path'],r['item_id'],key); row.update(transcript=text,hit_cap=None,generated_len=None,asr_seconds=time.perf_counter()-start,retries=retries,request_id=h.get('request-id'),error=None)
        except Exception as e: row.update(transcript=None,hit_cap=None,generated_len=None,asr_seconds=time.perf_counter()-start,retries=locals().get('retries',0),error=f'{type(e).__name__}: {e}')
        d.append(d.RECS,row)
        if n%50==0 or n==len(pending) or row['error']: print(f"{split} SCRIBE {n}/{len(pending)} {r['tts']} {r['item_id']} {'ERROR '+row['error'] if row['error'] else 'ok'}",flush=True)
    audio=d.rows(d.MANIFEST); rec=d.rows(d.RECS); errors=[x for x in audio+rec if x.get('error')]; d.append(d.EVENTS,{'event':'run_end','utc':d.now(),'split':split,'audio_rows':len(audio),'recognition_rows':len(rec),'errors':len(errors)}); print(json.dumps({'split':split,'items':len(selected),'audio_rows':len(audio),'recognition_rows':len(rec),'errors':len(errors)})); return 1 if errors else 0
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('split',choices=('test','natural')); a=p.parse_args(); raise SystemExit(run(a.split))
