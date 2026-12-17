"""Build transcript-free Phase 1b aggregate inputs for the public summary."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'src'))
from sfbench.items.schema import read_jsonl
from sfbench.normalize.parser import score_transcript
from sfbench.normalize.scorer_v2 import score_v2
TTS=('piper','qwen3-tts','elevenlabs'); RECS=('whisper-small','whisper-b100-seed-11','whisper-b100-seed-22','whisper-b100-seed-33','whisper-b100-seed-44','whisper-b100-seed-55','moonshine-base','scribe-v3'); FAMS={'whisper':RECS[:6],'moonshine':('moonshine-base',),'scribe':('scribe-v3',)}
def load(p): return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def split_metrics(split,raw):
    ip=ROOT/('data/heldout/test.jsonl' if split=='test' else 'data/heldout/natural_final.jsonl'); items=sorted(read_jsonl(ip),key=lambda x:x.id)
    clips={(x['tts'],x['item_id']):x for x in load(ROOT/f'results/raw/phase1_{split}/audio_manifest.jsonl')+load(Path(raw)/'audio_manifest.jsonl')}; recs={(x['tts'],x['item_id'],x['recognizer']):x for x in load(ROOT/f'results/raw/phase1_{split}/recognitions.jsonl')+load(Path(raw)/'recognitions.jsonl')}
    out={'items':[],'pair_rates':{}}
    for i in items:
      row={'id':i.id,'category':i.category,'tts':{}}
      for t in TTS:
       c=clips[t,i.id]; td={}
       for sname,scorer in (('v1',score_transcript),('v2',score_v2)):
        pair={r:(False if c.get('error') is not None or c.get('babble') else bool(scorer(recs[t,i.id,r]['transcript'],i))) for r in RECS}
        fam={f:sum(pair[r] for r in rs)>len(rs)/2 for f,rs in FAMS.items()}; fam['all']=all(fam.values()); two=[not fam['whisper'],not fam['moonshine']]; three=two+[not fam['scribe']]
        td[sname]={'pair':pair,'family':fam,'attr2':'clean' if not any(two) else ('tts' if all(two) else 'recognizer'),'attr3':'clean' if not any(three) else ('tts' if all(three) else 'recognizer')}
       row['tts'][t]=td
      out['items'].append(row)
    for s in ('v1','v2'):
     out['pair_rates'][s]={t:{r:sum(x['tts'][t][s]['pair'][r] for x in out['items'])/len(items) for r in RECS} for t in TTS}
    return out
def main():
    p=argparse.ArgumentParser(); p.add_argument('--test-raw',required=True); p.add_argument('--natural-raw',required=True); p.add_argument('--out',default=str(ROOT/'results/phase1b/summary_metrics.json')); a=p.parse_args(); data={'schema':1,'tts':list(TTS),'recognizers':list(RECS),'families':{k:list(v) for k,v in FAMS.items()},'splits':{'test':split_metrics('test',a.test_raw),'natural':split_metrics('natural',a.natural_raw)}}; Path(a.out).write_text(json.dumps(data,separators=(',',':'))+'\n',encoding='utf-8',newline='\n'); print(Path(a.out),Path(a.out).stat().st_size)
if __name__=='__main__': main()
