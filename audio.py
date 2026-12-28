"""Playback adapter and reproducible export of a supplied register timeline."""
from hashlib import sha256
from pathlib import Path
import gzip
import io
import json
import re
import tempfile
import wave
from timeline import raw_dump, native_call, encode, RATE
from project import write_json

SAMPLE_RATE=44100
SAMPLES_PER_TICK=SAMPLE_RATE//RATE

def render(timeline, periods=2):
    """Render existing user material with a continuous chip state."""
    with tempfile.TemporaryDirectory() as d:
        src=Path(d)/"input.regs"; dest=Path(d)/"output.wav"
        frames=timeline.repeat(periods)
        src.write_bytes(raw_dump(frames))
        native_call("render",src,dest)
        with wave.open(str(dest),"rb") as f:
            if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())!=(1,2,SAMPLE_RATE,len(frames)*SAMPLES_PER_TICK):
                raise ValueError("Invalid native render length")
            return f.readframes(f.getnframes())

def pcm_wav(dest, pcm):
    with wave.open(dest,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm)

class Transport:
    """Pre-rendered buffer; audio callback, never Tk timing, clocks playback."""
    def __init__(self):
        self.stream=None; self.pcm=b""; self.position=0; self.loop_start=0
        self.loop=False; self.done=True; self.raw_preview=False

    def prepare(self,timeline,loop):
        self.stop()
        self.pcm=render(timeline,2 if loop else 1)
        self.position=0
        # First pass includes cold intro. Repeated portion is the second
        # traversal, with AY counters/filter already in running state.
        self.loop_start=(len(timeline.frames))*SAMPLES_PER_TICK*2
        self.loop=loop; self.done=False
        self.timeline=timeline

    def pull(self,count):
        """Return exactly count bytes. Testable without an audio device."""
        chunks=[]; remaining=count
        while remaining:
            n=min(remaining,len(self.pcm)-self.position)
            chunks.append(self.pcm[self.position:self.position+n])
            self.position+=n; remaining-=n
            if self.position==len(self.pcm):
                if self.loop and self.loop_start<len(self.pcm):
                    self.position=self.loop_start
                else:
                    chunks.append(bytes(remaining)); self.done=True; break
        return b"".join(chunks)

    def start(self,timeline,loop):
        self.prepare(timeline,loop)
        self._start_stream(SAMPLE_RATE)

    def start_pcm(self, pcm, sample_rate=SAMPLE_RATE):
        """One-shot mono PCM16 comparison, using the same output transport.

        No timeline, loop or PSG synthesis is implied by a source recording.
        Stop releases private PCM immediately rather than retaining it in
        the application's ordinary transport cache.
        """
        self.stop()
        if not pcm or len(pcm) % 2 or not 8000 <= sample_rate <= 96000:
            raise ValueError("Invalid comparison PCM")
        self.raw_preview=True
        self.pcm=pcm; self.position=0; self.loop_start=0
        self.loop=False; self.done=False
        if hasattr(self,"timeline"): del self.timeline
        self._start_stream(sample_rate)

    def _start_stream(self, sample_rate):
        try:
            import sounddevice as sd
        except ImportError as e:
            self.stop()
            raise ValueError("Install requirements.txt (sounddevice) for PC playback.") from e
        def callback(outdata,frames,time,status):
            outdata[:]=self.pull(frames*2)
            if self.done: raise sd.CallbackStop
        try:
            self.stream=sd.RawOutputStream(samplerate=sample_rate,channels=1,
                                           dtype="int16",blocksize=sample_rate//RATE,callback=callback)
            self.stream.start()
        except Exception:
            self.stop()
            raise

    def tick(self):
        if not hasattr(self,"timeline"): return 0
        tick=self.position//(SAMPLES_PER_TICK*2)
        t=self.timeline
        return min(tick,len(t.frames)) if tick<len(t.frames) else t.intro+(tick-len(t.frames))%t.loop_ticks

    def stop(self):
        if self.stream is not None:
            self.stream.abort(); self.stream.close(); self.stream=None
        self.done=True
        if self.raw_preview:
            self.pcm=b""; self.position=0; self.raw_preview=False

def export_project(directory,timeline,source_data,basename=None):
    """Export a bundle, without modifying installed game assets or playlist."""
    directory=Path(directory)
    name=basename or re.sub(r"[^a-z0-9]+","_",timeline.title.lower()).strip("_") or "track"
    if not re.fullmatch(r"[a-z][a-z0-9_]*",name): name="track_"+name
    if not re.fullmatch(r"[a-z][a-z0-9_]*",name): raise ValueError("Invalid export name")
    data=encode(timeline)
    # Derive the exact exported loop from the running, second traversal.
    pcm=render(timeline,2)
    loop=pcm[len(timeline.frames)*SAMPLES_PER_TICK*2:]
    if len(loop)!=timeline.loop_ticks*SAMPLES_PER_TICK*2:
        raise ValueError("PCM does not match loop")
    directory.mkdir(parents=True,exist_ok=True)
    filenames=[name+s for s in (".psgproj.json",".lvgm","_lvgm.h",".lvgm.json",".wav.gz")]
    if any((directory/f).exists() for f in filenames):
        raise ValueError("Export would overwrite existing files; choose a fresh folder.")
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        tmp=Path(tmp)
        source=tmp/filenames[0]
        write_json(source,source_data)
        (tmp/filenames[1]).write_bytes(data)
        symbol="g_"+''.join(word.capitalize() for word in name.split('_'))+"LVGM"
        header="// Generated by PSG Studio; do not edit.\n"+f"const u8 {symbol}[] = {{\n"
        header+="".join("    "+", ".join(f"0x{x:02X}" for x in data[i:i+16])+",\n" for i in range(0,len(data),16))+"};\n"
        (tmp/filenames[2]).write_bytes(header.encode("utf-8"))
        with (tmp/filenames[4]).open("wb") as f:
            with gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as zipped:
                wav=io.BytesIO(); pcm_wav(wav,loop); zipped.write(wav.getvalue())
        meta={"source_type":"psg_studio","source_file":source.name,
              "source_sha256":sha256(source.read_bytes()).hexdigest(),
              "lvgm_sha256":sha256(data).hexdigest(),
              "wav_gz_sha256":sha256((tmp/filenames[4]).read_bytes()).hexdigest(),
              "c_symbol":symbol,"intro_ticks":timeline.intro,"loop_ticks":timeline.loop_ticks,
              "sample_rate":SAMPLE_RATE}
        write_json(tmp/filenames[3],meta)
        for file in filenames: (tmp/file).replace(directory/file)
    return name,len(data)
