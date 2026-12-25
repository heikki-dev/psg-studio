"""Verify an exported bundle against its editable JSON without a sound device."""
import argparse
import gzip
import json
import wave
from hashlib import sha256
from pathlib import Path
from project import Project
from timeline import Timeline,compile_project,import_lvgm,codec
from audio import SAMPLE_RATE
def verify(recipe):
    recipe=Path(recipe)
    meta=json.loads(recipe.read_text(encoding="utf-8"))
    if meta["source_type"]!="psg_studio": raise ValueError("Not a Studio export")
    basename=recipe.name[:-len(".lvgm.json")]
    files=[recipe.parent/meta["source_file"],recipe.with_name(basename+".lvgm"),
           recipe.with_name(basename+".wav.gz")]
    for path,key in zip(files,("source_sha256","lvgm_sha256","wav_gz_sha256")):
        raw=path.read_bytes()
        if key=="source_sha256": raw=raw.replace(b"\r\n",b"\n")
        if sha256(raw).hexdigest()!=meta[key]: raise ValueError(f"Stale {path.name}")
    source=json.loads(files[0].read_text(encoding="utf-8"))
    original=(Timeline.from_data(source) if source["kind"]=="registers"
              else compile_project(Project.from_data(source)))
    encoded=import_lvgm(files[1])
    if original.frames!=encoded.frames or original.intro!=encoded.intro:
        raise ValueError("Register timeline mismatch")
    with gzip.open(files[2],"rb") as f, wave.open(f,"rb") as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes())!=(SAMPLE_RATE,1,2,original.loop_ticks*SAMPLE_RATE//50):
            raise ValueError("Wrong PCM loop size")
    # Verify the generated C header represents the exact same bytes.
    import re
    header=recipe.with_name(basename+"_lvgm.h").read_text()
    if bytes(int(x,16) for x in re.findall(r"0x([0-9a-fA-F]{2})\b",header))!=files[1].read_bytes():
        raise ValueError("Generated C header does not match lVGM")
    print(f"PASS {basename}: {original.intro} intro, {original.loop_ticks} loop ticks, {files[1].stat().st_size} B")
    return original
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("recipe",type=Path)
    verify(parser.parse_args().recipe)
