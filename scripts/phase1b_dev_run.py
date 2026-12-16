"""Run the preregistered Phase 1b dev additions with durable API caches."""
from __future__ import annotations

import argparse, gc, hashlib, json, os, re, shutil, sys, time, urllib.error, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sfbench.items.schema import read_jsonl
from sfbench.phase1 import SAMPLE_SEEDS, B100_MEMBERS, babble_limit_seconds, decode_cap, is_babble, tokens
from sfbench.systems.local import WhisperSmallRecognizer
from sfbench.systems.phase1a import B100WhisperRecognizer, MoonshineRecognizer

DEV = ROOT / "data/items/dev.jsonl"
RAW = ROOT / "results/raw/phase1b_dev"
CACHE = ROOT / "cache/phase1b_dev"
MANIFEST = RAW / "audio_manifest.jsonl"
RECS = RAW / "recognitions.jsonl"
EVENTS = RAW / "events.jsonl"
VOICE = "CwhRBWXzGAHq8TQ4Fs17"
TTS_MODEL = "eleven_v4"

def now(): return datetime.now(timezone.utc).isoformat()
def append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"); f.flush(); os.fsync(f.fileno())
def rows(path):
    if not path.exists(): return []
    out=[]
    for line in path.read_text(encoding="utf-8").splitlines():
        try: out.append(json.loads(line))
        except json.JSONDecodeError: pass
    return out
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def api(req, label):
    retries=0
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=240) as r: return r.read(), dict(r.headers), retries
        except urllib.error.HTTPError as e:
            body=e.read().decode("utf-8","replace")[:1000]; retry=e.code==429 or e.code>=500
            if not retry or attempt==2: raise RuntimeError(f"{label}: HTTP {e.code}: {body}") from None
        except (TimeoutError, urllib.error.URLError) as e:
            if attempt==2: raise RuntimeError(f"{label}: {type(e).__name__}: {e}") from None
        retries += 1; time.sleep(2 ** (attempt+1))
def items(smoke):
    all_items=sorted(read_jsonl(DEV), key=lambda x:x.id)
    if not smoke: return all_items
    cats=("names","domain_terms","numbers","dates_times","currency")
    return [next(i for i in all_items if i.category==c) for c in cats]
def key_set(path, kind):
    out=set()
    for r in rows(path):
        if r.get("error") is None:
            out.add((r["tts"],r["sample"],r["item_id"]) if kind=="audio" else (r["tts"],r["sample"],r["item_id"],r["recognizer"]))
    return out
def synth(selected, smoke, key):
    import soundfile as sf
    done=key_set(MANIFEST,"audio")
    samples=(0,) if smoke else range(3)
    for k in samples:
      for n,item in enumerate(selected,1):
        q=("elevenlabs",k,item.id)
        if q in done: continue
        dest=CACHE/"audio"/f"s{k}"/f"{item.id}.mp3"; dest.parent.mkdir(parents=True,exist_ok=True)
        body=json.dumps({"text":item.written,"model_id":TTS_MODEL,"seed":SAMPLE_SEEDS[k],
             "voice_settings":{"stability":.5,"similarity_boost":.75}}).encode()
        req=urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}",data=body,
             headers={"xi-api-key":key,"Content-Type":"application/json","Accept":"audio/mpeg"},method="POST")
        row={"tts":"elevenlabs","sample":k,"item_id":item.id,"category":item.category,"seed":SAMPLE_SEEDS[k],"utc":now()}
        start=time.perf_counter()
        try:
            data,h,retries=api(req,f"TTS {item.id} s{k}"); tmp=dest.with_suffix(".tmp"); tmp.write_bytes(data); tmp.replace(dest)
            info=sf.info(dest); duration=info.frames/info.samplerate
            row.update(path=dest.relative_to(ROOT).as_posix(),sha256=sha(dest),duration=duration,
                       limit=babble_limit_seconds(item.written),babble=is_babble(duration,item.written),
                       synth_seconds=time.perf_counter()-start,retries=retries,request_id=h.get("request-id"),error=None)
        except Exception as e:
            dest.unlink(missing_ok=True); row.update(path=None,sha256=None,duration=None,limit=babble_limit_seconds(item.written),
                babble=None,synth_seconds=time.perf_counter()-start,retries=locals().get("retries",0),error=f"{type(e).__name__}: {e}")
        append(MANIFEST,row)
        print(f"TTS s{k} {n}/{len(selected)} {item.id} {'ERROR '+row['error'] if row['error'] else 'ok'}",flush=True)
        if row["error"]: raise RuntimeError(row["error"])
def local_asr(selected, smoke):
    byid={i.id:i for i in read_jsonl(DEV)}; clips={(r["sample"],r["item_id"]):r for r in rows(MANIFEST) if r.get("error") is None}
    done=key_set(RECS,"rec"); samples=(0,) if smoke else range(3)
    factories=[("whisper-small",WhisperSmallRecognizer)]+[(f"whisper-b100-seed-{s}",lambda s=s:B100WhisperRecognizer(s)) for s in (11,22,33,44,55)]+[("moonshine-base",MoonshineRecognizer)]
    for name,factory in factories:
        pending=[(k,i) for k in samples for i in selected if (k,i.id) in clips and not clips[k,i.id]["babble"] and ("elevenlabs",k,i.id,name) not in done]
        if not pending: continue
        inst=factory(); start=time.perf_counter(); inst.load() if hasattr(inst,"load") else inst._load()
        append(EVENTS,{"event":"recognizer_loaded","utc":now(),"recognizer":name,"version":str(inst.version),"load_seconds":time.perf_counter()-start})
        for n,(k,item) in enumerate(pending,1):
            row={"tts":"elevenlabs","sample":k,"item_id":item.id,"recognizer":name,"utc":now(),"retries":0}
            start=time.perf_counter()
            try:
                text=inst.transcribe(ROOT/clips[k,item.id]["path"],max_new_tokens=decode_cap(item.written)); d=getattr(inst,"last_decode",{}) or {}
                row.update(transcript=text,hit_cap=d.get("hit_cap"),generated_len=d.get("generated_len"),asr_seconds=time.perf_counter()-start,error=None)
            except Exception as e: row.update(transcript=None,hit_cap=None,generated_len=None,asr_seconds=time.perf_counter()-start,error=f"{type(e).__name__}: {e}")
            append(RECS,row)
            if n%100==0 or n==len(pending) or row["error"]: print(f"ASR {name} {n}/{len(pending)} {'ERROR '+row['error'] if row['error'] else 'ok'}",flush=True)
        del inst; gc.collect()
        try:
            import torch
            if torch.cuda.is_available(): torch.cuda.empty_cache()
        except ImportError: pass
def scribe_request(audio,item_id,key):
    boundary="----sfbench"+uuid.uuid4().hex; parts=[]
    for n,v in {"model_id":"scribe_v3","language_code":"eng","diarize":"false","tag_audio_events":"false"}.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'.encode())
    parts += [f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{audio.name}"\r\nContent-Type: audio/{"mpeg" if audio.suffix==".mp3" else "wav"}\r\n\r\n'.encode(),audio.read_bytes(),b"\r\n",f"--{boundary}--\r\n".encode()]
    req=urllib.request.Request("https://api.elevenlabs.io/v1/speech-to-text",data=b"".join(parts),headers={"xi-api-key":key,"Content-Type":f"multipart/form-data; boundary={boundary}"},method="POST")
    raw,h,retries=api(req,f"Scribe {item_id}"); return json.loads(raw)["text"],h,retries
def scribe(selected,smoke,key):
    done=key_set(RECS,"rec"); samples=(0,) if smoke else range(3); wanted={i.id for i in selected}
    manifests=[]
    for path in (ROOT/"results/raw/phase1_dev/audio_manifest.jsonl",MANIFEST): manifests += rows(path)
    pending=[]
    for r in manifests:
        if r["item_id"] in wanted and r["sample"] in samples and r.get("error") is None and not r.get("babble") and (r["tts"],r["sample"],r["item_id"],"scribe-v3") not in done:
            pending.append(r)
    pending.sort(key=lambda r:(r["tts"],r["sample"],r["item_id"]))
    for n,r in enumerate(pending,1):
        row={"tts":r["tts"],"sample":r["sample"],"item_id":r["item_id"],"recognizer":"scribe-v3","utc":now()}; start=time.perf_counter()
        try:
            text,h,retries=scribe_request(ROOT/r["path"],r["item_id"],key); row.update(transcript=text,hit_cap=None,generated_len=None,
                 asr_seconds=time.perf_counter()-start,retries=retries,request_id=h.get("request-id"),error=None)
        except Exception as e: row.update(transcript=None,hit_cap=None,generated_len=None,asr_seconds=time.perf_counter()-start,retries=locals().get("retries",0),error=f"{type(e).__name__}: {e}")
        append(RECS,row)
        if n%50==0 or n==len(pending) or row["error"]: print(f"SCRIBE {n}/{len(pending)} {r['tts']} s{r['sample']} {r['item_id']} {'ERROR '+row['error'] if row['error'] else 'ok'}",flush=True)
def main():
    p=argparse.ArgumentParser(); p.add_argument("--smoke",action="store_true"); a=p.parse_args()
    key=os.environ.get("ELEVENLABS_API_KEY");
    if not key: raise SystemExit("ELEVENLABS_API_KEY missing")
    selected=items(a.smoke); append(EVENTS,{"event":"run_start","utc":now(),"commit":os.popen(f'git -C "{ROOT}" rev-parse HEAD').read().strip(),"smoke":a.smoke,"items":len(selected),"dev_sha256":sha(DEV),"seeds":list(SAMPLE_SEEDS)})
    synth(selected,a.smoke,key); local_asr(selected,a.smoke); scribe(selected,a.smoke,key)
    scope={i.id for i in selected}; samples=(0,) if a.smoke else range(3)
    aud=[r for r in rows(MANIFEST) if r["item_id"] in scope and r["sample"] in samples]
    rec=[r for r in rows(RECS) if r["item_id"] in scope and r["sample"] in samples]
    errors=[r for r in aud+rec if r.get("error")]
    append(EVENTS,{"event":"run_end","utc":now(),"smoke":a.smoke,"errors":len(errors)})
    print(json.dumps({"smoke":a.smoke,"audio_rows":len(aud),"recognition_rows":len(rec),"errors":len(errors)}),flush=True)
    return 1 if errors else 0
if __name__=="__main__": raise SystemExit(main())
