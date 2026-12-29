"""Build a tiny MSX1-compatible ROM with user-selected tracks or a diagnostic tone; compare actual PSG
registers every physical VBlank on PAL and NTSC, MSX1 and MSX2. Requires MSXgl 1.6.0/openMSX.
The harness is independent of the production game and writes only temp files.
"""
import argparse
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from timeline import ROOT, Timeline, import_lvgm, import_pt3, encode, compile_project
from starter import midi_starter
from recording import Take, PolyTake
from project import Project, Clip, Note, PRESETS

C_TEMPLATE=r"""
#include "msxgl.h"
#include "system.h"
#include "psg.h"
#include "vgm/lvgm_player.h"
#include "songs.h"
volatile u8 g_StudioTrack;
volatile u8 g_StudioDecode;
volatile u8 g_StudioEnvelope;
volatile u8 g_StudioDone;
void Studio_Probe() { __asm__("nop"); }
void main() {
    LVGM_Initialize();
    PSG_Initialize();
    g_StudioDone=0;
    for (g_StudioTrack=0;g_StudioTrack<sizeof(lengths)/sizeof(lengths[0]);g_StudioTrack++) {
        u16 ticks=0;
        u8 skip=Sys_Is50Hz()?0:6;
        // Each stream has an independent cold PSG state. BIOS startup shape
        // differs across machine profiles; never count initialization as a
        // music envelope retrigger.
        for(u8 r=0;r<14;r++) PSG_SetRegister(r,0);
        __asm__("di");
        PSG_Apply();
        __asm__("ei");
        LVGM_Play(songs[g_StudioTrack],TRUE);
        while(ticks<lengths[g_StudioTrack]) {
            Halt();
            g_StudioDecode=1;
            g_StudioEnvelope=0;
            if(skip && --skip==0) { skip=6; g_StudioDecode=0; }
            if(g_StudioDecode) {
                LVGM_Decode();
                g_StudioEnvelope=(!(g_PSG_Regs[PSG_INTERN_IDX][13]&0x80));
                PSG_Apply();
                ++ticks;
            }
            Studio_Probe();
        }
    }
    g_StudioDone=1;
    Studio_Probe();
    for(;;) Halt();
}
"""
TCL=r"""
set renderer none
set throttle off
set sound_driver null
set fd [open out/studio_test.map r]; set syms [read $fd]; close $fd
proc sym {name} {
    if {![regexp [format {([0-9A-F]{8}) +_%s } $name] $::syms -> val]} {error "missing $name"}
    scan $val %x n
    return $n
}
foreach n {StudioTrack StudioDecode StudioEnvelope StudioDone} {set addr($n) [sym g_$n]}
set fp [open trace.txt w]
set seen 0
proc probe {} {
    if {[debug read memory $::addr(StudioDone)]} {
        if {[info exists ::fp]} {close $::fp; unset ::fp; puts "PASS $::seen frames"}
        exit 0
        return
    }
    set data [list [debug read memory $::addr(StudioTrack)] [debug read memory $::addr(StudioDecode)] [debug read memory $::addr(StudioEnvelope)]]
    set masks {255 15 255 15 255 15 31 63 31 31 31 255 255 15}
    for {set k 0} {$k<14} {incr k} {lappend data [expr {[debug read {PSG regs} $k] & [lindex $masks $k]}]}
    puts $::fp [join $data ","]
    incr ::seen
}
debug set_bp [sym Studio_Probe] {} {probe; debug cont}
after realtime 60 {puts stderr "timeout"; exit 1}
"""
CONFIG='''
ProjName = "studio_test";
ProjModules = ["main"];
LibModules = ["system", "bios", "psg", "vgm/lvgm_player"];
Machine = "1";
Target = "ROM_32K";
CheckVersion = true;
DoRun = false;
CompileOpt = "--opt-code-speed";
'''
def configure(sdk, override, target):
    """Use the pinned SDK template with only internal PSG/lVGM enabled."""
    if override is not None:
        shutil.copyfile(override,target)
        return
    config=(sdk/"projects/template/msxgl_config.h").read_text(encoding="utf-8")
    values={"PSG_DEVICE":"PSG_DEVICE_INTERN","PSG_ACCESS":"PSG_INDIRECT",
            "LVGM_USE_PSG":"TRUE","LVGM_USE_REPLAY":"TRUE",
            **{name:"FALSE" for name in ("LVGM_USE_MSXMUSIC","LVGM_USE_MSXAUDIO",
                "LVGM_USE_SCC","LVGM_USE_SCCI","LVGM_USE_PSG2","LVGM_USE_OPL4",
                "LVGM_USE_OPNA","LVGM_USE_NOTIFY","LVGM_USE_PAUSE")}}
    for key,value in values.items():
        config,count=re.subn(r"(?m)^(#define\s+"+key+r"\s+)\S+",
                             lambda match:match.group(1)+value,config)
        if count!=1:
            raise ValueError(f"MSXgl template missing {key}; use v1.6.0")
    target.write_text(config,encoding="utf-8")


def diagnostic_timelines():
    # Simulate one editable recorded key, with the original diagnostic backing.
    p=midi_starter()
    take=Take(p,p.clips[1],"Organ")
    for tick in range(take.ticks):
        active=(60,10,tick==0) if tick<take.grid[4] else None
        take.capture(tick,active)
    p,_=take.candidate(p)
    # Isolated hardware envelope register exercise, not a melody. Includes
    # a repeated same-shape trigger, long wait and cold/steady loop state.
    frames=[]
    for i in range(32):
        r=[0]*14
        r[0]=100; r[7]=62; r[8]=16; r[11]=48; r[13]=9
        frames.append((int(i in (0,16)),tuple(r)))
    # Isolated held test pitches with software curve hold/loop and silent
    # ticks. This makes the independent SDK player verify the new compiler,
    # including low/high tone-period bytes and shared-noise writes.
    shaped=Project(title="Software curve diagnostic",bpm=120,bars=1,loop_end=1)
    shaped.instruments["Curve"]={**PRESETS["Noise drum"],"volume_curve":[15,9,0,6],
        "volume_loop_start":1,"period_offset":17,"period_curve":[90,-30,10],"period_loop_start":1}
    shaped.add_clip(Clip(0,0,notes=[Note(0,12,60,"Curve",13)]))
    shaped.add_clip(Clip(1,0,notes=[Note(4,8,48,"Tone",8)]))
    swung=Project(title="Fractional swing diagnostic",bpm=112.5,swing=56.25,
                  bars=3,loop_start=1,loop_end=3)
    swung.add_clip(Clip(0,0,bars=3,notes=[Note(15,2,60,"Tone",12),
                       Note(23,1,60,"Tone",8),Note(34,2,60,"Tone",10)]))
    poly=Project(title="Polyphonic capture diagnostic",bpm=65,bars=1,loop_end=1)
    clip=poly.add_clip(Clip(0,0))
    chord=PolyTake(poly,clip,"Tone",3)
    for i in range(chord.ticks):
        chord.capture(i,((21,11,i==0),(60,10,i==0),(108,9,i==0))
                      if i<chord.grid[4] else (None,None,None))
    poly,_=chord.candidate(poly)
    return [compile_project(p),Timeline(frames,0,"Envelope diagnostic").validate(),
            compile_project(shaped),compile_project(swung),compile_project(poly)]


def new_sound_streams():
    """Exercise actual finite and ambient exports and a fresh isolated-note WAV fit.

    No sample or effect fixture is fetched or saved to the repository.
    The emitted lVGM bytes come from the normal user-facing export path.
    Expected registers come from the shared compiler, before decoding.
    """
    from instrument_library import discover_presets, filter_presets
    from game_sfx import compile_effect, export_effect
    from test_wav_analysis import diagnostic_piano, write_pcm
    from wav_analysis import analyze_wav
    from wav_fit import fit_note

    timelines=[]; streams=[]
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder)
        entries,errors=discover_presets(folder/"unused")
        if errors:
            raise ValueError(f"Preset discovery errors: {errors}")
        effects=filter_presets(entries,"Game SFX")
        for entry in effects:
            expected=compile_effect(entry).timeline
            exported=export_effect(folder,entry)
            data=(exported/(exported.name+".lvgm")).read_bytes()
            # Do not use decoded exported bytes as the expected stream.
            timelines.append(expected);streams.append(data)
        # One original synthetic C4 test note, not a sampled instrument or song.
        path=folder/"diagnostic.wav"
        write_pcm(path,diagnostic_piano,seconds=3,rate=44100)
        fitted=fit_note(analyze_wav(path,60))
        single=fitted.timeline(2)
        single.title="WAV fit single note"
        # Verify the same editable preset on all real channels: a held
        # three-note diagnostic, without any extra sample or virtual voice.
        chord=Project(title="WAV fit three held notes",bpm=150,bars=2,loop_end=2,
                      instruments={fitted.preset.name:fitted.preset.instrument})
        for ch,pitch in enumerate((48,60,67)):
            chord.add_clip(Clip(ch,0,bars=2,notes=[
                Note(0,28,pitch,fitted.preset.name,15)]))
        for timeline in (single,compile_project(chord)):
            timelines.append(timeline);streams.append(encode(timeline))
    return timelines,streams


def inputs(paths,bundled,new_sounds=False):
    timelines=diagnostic_timelines()
    streams=[encode(t) for t in timelines]
    if bundled:
        folder=ROOT/"examples/prisoner"
        for name in ("below_the_surface.pt3","echoes_in_the_deep.pt3"):
            timeline=import_pt3(folder/name)
            timelines.append(timeline); streams.append(encode(timeline))
        editable=compile_project(Project.from_data(json.loads(
            (folder/"below_the_surface.editable.psgproj.json").read_text(encoding="utf-8"))))
        timelines.append(editable);streams.append(encode(editable))
        paths=[folder/"below_the_surface.lvgm",*paths]
    for path in paths:
        timeline=import_lvgm(path)
        timelines.extend((timeline,timeline))
        streams.extend((encode(timeline),path.read_bytes()))
    if new_sounds:
        extra_t,extra_s=new_sound_streams()
        timelines.extend(extra_t);streams.extend(extra_s)
    if sum(map(len,streams))>24576 or len(streams)>32:
        raise ValueError("Too many streams for this 32 KB test ROM; run smaller groups")
    return timelines,streams


def original_stream_batches():
    """Test shipped originals against their editable score, not a decoded stream.

    Bound both ROM payload and emulated work so the default test-ROM and
    per-machine timeout remain useful. Add the normal diagnostics to each
    batch. A larger future track gets its own ROM rather than being dropped.
    """
    from library import ORIGINAL_TRACKS
    diagnostics=diagnostic_timelines()
    diagnostic_streams=[encode(t) for t in diagnostics]
    max_payload=24576
    max_ticks=30000
    ts,streams=list(diagnostics),list(diagnostic_streams)
    if not ORIGINAL_TRACKS:
        raise ValueError("No original projects registered")
    for _,path in ORIGINAL_TRACKS:
        timeline=compile_project(Project.from_data(json.loads(path.read_text(encoding="utf-8"))))
        stream=path.with_name(path.name.replace(".psgproj.json",".lvgm")).read_bytes()
        if encode(timeline)!=stream:
            raise ValueError(f"{path.name}: generated lVGM does not match editable score")
        if (sum(map(len,streams))+len(stream)>max_payload or len(streams)>=32
                or sum(len(t.repeat(2)) for t in ts)+len(timeline.repeat(2))>max_ticks):
            if len(ts)>len(diagnostics):
                yield ts,streams
            ts,streams=list(diagnostics),list(diagnostic_streams)
        if sum(map(len,streams))+len(stream)>max_payload:
            raise ValueError(f"{path.name}: exceeds test ROM capacity")
        ts.append(timeline);streams.append(stream)
    if len(ts)>len(diagnostics):
        yield ts,streams


def piano_diagnostic_timelines():
    """Test-only combined note editing and a completed free take, no song data."""
    from piano_roll import edit_piano_note
    from free_take import FreeTake
    from poly_voice import PolyVoice

    p = Project(bpm=112.5, swing=56.25, bars=2, loop_end=2)
    for pitch in (48, 60, 67):
        p,_,_ = edit_piano_note(p, step=0, length=8, pitch=pitch,
                                 instrument="Organ", volume=12)
    p, ci, ni = edit_piano_note(p, step=12, length=8, pitch=64,
                                 instrument="Organ", volume=10)
    p,_,_ = edit_piano_note(p, p.clips[ci], p.clips[ci].notes[ni],
                            step=14, pitch=65)
    t1 = compile_project(p)
    t1.title = "Unified piano diagnostic"

    blank = Project(bpm=120)
    take = FreeTake(blank, "Tone")
    voice = PolyVoice(3)
    voice.configure(0, blank.instruments["Tone"], 15)
    for tick in range(120):
        if tick == 10:
            voice.note_on(48, 100); voice.note_on(60, 110); voice.note_on(64, 90)
        if tick == 20:
            voice.sustain(True); voice.note_off(60); voice.note_off(64)
        if tick == 35:
            voice.sustain(False); voice.note_off(48)
        if tick == 50:
            voice.note_on(65, 110)
        if tick == 85:
            voice.note_off(65)
        take.capture(tick, voice.capture_state())
        voice.frame()
    take.finish()
    t2 = compile_project(take.prepare(blank).project)
    t2.title = "Free piano take diagnostic"
    return [t1, t2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk",type=Path,default=ROOT.parent/"MSXgl-1.6.0")
    parser.add_argument("--openmsx",default="openmsx")
    parser.add_argument("--config", type=Path, help="Override the generated internal-PSG MSXgl config")
    parser.add_argument("--bundled",action="store_true",help="Include the owner-approved bundled original tracks")
    parser.add_argument("--originals",action="store_true",
                        help="Verify every bundled editable genre track against its shipped stream")
    parser.add_argument("--piano",action="store_true",
                        help="Include synthetic combined piano and free-take diagnostics")
    parser.add_argument("--new-sounds",action="store_true",
                        help="Include actual game SFX exports and isolated WAV-fitted diagnostics")
    parser.add_argument("tracks", nargs="*", type=Path, help="Optional trusted local lVGM files")
    args=parser.parse_args()
    sdk=args.sdk.resolve()
    node=sdk/"tools/build/Node/node.exe" if os.name=="nt" else "node"
    if args.originals:
        if args.bundled or args.tracks or args.piano:
            parser.error("--originals is a separate suite from --bundled, --piano or explicit tracks")
        for i,(ts,streams) in enumerate(original_stream_batches(),1):
            print(f"Original library batch {i}: {len(ts)} streams including diagnostics",flush=True)
            run_batch(args,sdk,node,ts,streams)
        if args.new_sounds:
            print("Sound effects and WAV-fit diagnostics",flush=True)
            run_batch(args,sdk,node,*inputs([],False,True))
    else:
        ts,streams=inputs(args.tracks,args.bundled,args.new_sounds)
        if args.piano:
            extra=piano_diagnostic_timelines()
            ts.extend(extra)
            streams.extend(encode(t) for t in extra)
        if sum(map(len,streams))>24576 or len(streams)>32:
            parser.error("Too many streams for this 32 KB test ROM")
        run_batch(args,sdk,node,ts,streams)


def run_batch(args,sdk,node,ts,streams):
    expected=[t.repeat(2) for t in ts]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); (d/"main.c").write_text(C_TEMPLATE); (d/"project_config.js").write_text(CONFIG)
        configure(sdk,args.config,d/"msxgl_config.h")
        text=""
        for index,data in enumerate(streams):
            text+=f"const u8 Song{index}[] = {{"+",".join(str(x) for x in data)+"};\n"
        text+="const u8* const songs[]={"+",".join(f"Song{i}" for i in range(len(ts)))+"};\n"
        text+="const u16 lengths[]={"+",".join(str(len(e)) for e in expected)+"};\n"
        (d/"songs.h").write_text(text)
        (d/"check.tcl").write_text(TCL)
        subprocess.run([str(node),str(sdk/"engine/script/js/build.js")],cwd=d,check=True)
        for machine,hz in (("C-BIOS_MSX1",60),("C-BIOS_MSX1_EU",50),
                           ("C-BIOS_MSX2",60),("C-BIOS_MSX2_EU",50)):
            subprocess.run([args.openmsx,"-machine",machine,"-cart","out/studio_test.rom",
                            "-script","check.tcl"],cwd=d,check=True,timeout=100)
            counters=[0]*len(ts); physical=[0]*len(ts)
            previous=[None]*len(ts)
            for line in (d/"trace.txt").read_text().splitlines():
                ch,decoded,trigger,*regs=map(int,line.split(","))
                physical[ch]+=1
                want=not(hz==60 and physical[ch]%6==0)
                assert decoded==int(want),(machine,ch,physical[ch],"cadence")
                if decoded:
                    frame=expected[ch][counters[ch]]; counters[ch]+=1
                    assert (trigger,tuple(regs))==frame,(machine,ch,counters[ch],frame,(trigger,regs))
                    previous[ch]=tuple(regs)
                else:
                    assert trigger==0 and tuple(regs)==previous[ch],(machine,ch,"held frame")
            assert counters==list(map(len,expected)),counters
            print(f"PASS {machine} {hz} Hz: decoded {sum(counters)} ticks, physical {sum(physical)} frames, {len(ts)} streams x 2 loops",flush=True)
if __name__=="__main__": main()
