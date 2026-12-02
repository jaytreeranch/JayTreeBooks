"""Transcribe only the six verified public Vivian previews into a private review folder.

Requires a dedicated faster-whisper==1.2.1 CPU environment, locally cached tiny.en
model, and ffmpeg on PATH. Dry validation by default; never publishes text.
"""
import argparse
import datetime as dt
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUGS = {"second-draft", "the-hollow-year", "the-correction", "the-absconding",
         "the-hollow-bell", "the-hollow-bell-novella"}

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def validate_inputs(root, manifest):
    records = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if not isinstance(records,list) or len(records)!=6 or {r["slug"] for r in records}!=SLUGS:
        raise ValueError("Exactly six known public Vivian samples required")
    for r in records:
        expected = "audio/narrator-previews/" + r["slug"] + "/vivian-arlow.mp3"
        p = root / expected
        if r["path"].replace("\\","/")!=expected or not p.is_file():
            raise ValueError("Unexpected audio source")
        if not re.fullmatch(r"[0-9a-f]{64}",r["sha256"]) or sha256(p)!=r["sha256"]:
            raise ValueError("Public audio hash mismatch: "+r["slug"])
        if not math.isfinite(r["duration_seconds"]) or not 0<r["duration_seconds"]<=600:
            raise ValueError("Expected a short public sample")
    return records

def validate_draft(d, item):
    if d.get("status")!="private_unreviewed_draft" or d.get("slug")!=item["slug"] or d.get("audio_sha256")!=item["sha256"]:
        raise ValueError("Draft identity mismatch")
    duration=d["duration"]
    if not math.isfinite(duration) or abs(duration-item["duration_seconds"])>.1:
        raise ValueError("Draft duration mismatch")
    segments=d.get("segments",[])
    if not segments:
        raise ValueError("Empty transcript")
    last=0
    for s in segments:
        start,end=s["start"],s["end"]
        if not all(math.isfinite(v) for v in (start,end)) or start<0 or end<start or end>duration+.5 or start<last-.5 or not s["text"].strip():
            raise ValueError("Invalid segment")
        last=end
    return {"slug":item["slug"],"segments":len(segments),"duration":duration}

def private_folder(root, output):
    root,output=root.resolve(),output.resolve()
    if output==root or root in output.parents or not output.is_dir():
        raise ValueError("An existing private output directory outside the repository is required")
    return output

def transcribe(model, path, item):
    import numpy as np
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-f","f32le","-ac","1","-ar","16000","-"],timeout=120)
    audio=np.frombuffer(raw,dtype=np.float32)
    segments,info=model.transcribe(audio,language="en",beam_size=3,word_timestamps=True,vad_filter=False)
    rows=[{"start":round(s.start,3),"end":round(s.end,3),"text":s.text.strip(),"avg_logprob":s.avg_logprob,
           "words":[{"start":w.start,"end":w.end,"word":w.word,"probability":w.probability} for w in (s.words or [])]} for s in segments]
    record={"status":"private_unreviewed_draft","slug":item["slug"],"audio_sha256":item["sha256"],
            "model":"faster-whisper tiny.en CPU int8; FFmpeg PCM input","duration":info.duration,
            "segments":rows,"captured_utc":dt.datetime.now(dt.timezone.utc).isoformat()}
    validate_draft(record,item)
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--private-output",type=Path,required=True)
    p.add_argument("--date",required=True,help="YYYYMMDD receipt date")
    p.add_argument("--model-cache",type=Path)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--verify-drafts",action="store_true")
    args=p.parse_args()
    dt.datetime.strptime(args.date,"%Y%m%d")
    output=private_folder(ROOT,args.private_output)
    items=validate_inputs(ROOT,args.manifest)
    model=None
    for item in sorted(items,key=lambda r:r["duration_seconds"]):
        dest=output/("vivian-"+item["slug"]+"-asr-draft-"+args.date+".json")
        if not dest.exists() and args.apply:
            if model is None:
                if not args.model_cache or not args.model_cache.is_dir():
                    raise ValueError("Existing locally cached model required; no automatic download")
                from faster_whisper import WhisperModel
                model=WhisperModel("tiny.en",device="cpu",compute_type="int8",cpu_threads=4,num_workers=1,
                                   download_root=str(args.model_cache),local_files_only=True)
            record=transcribe(model,ROOT/item["path"],item)
            with dest.open("x",encoding="utf-8") as f:
                json.dump(record,f,indent=2,ensure_ascii=False)
        if args.verify_drafts or args.apply:
            record=json.loads(dest.read_text(encoding="utf-8"))
            print(json.dumps({**validate_draft(record,item),"sha256":sha256(dest)}))
        else:
            print(json.dumps({"slug":item["slug"],"audio_sha256":item["sha256"],"status":"validated_input_only"}))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
