"""Build a tiny MSX1-compatible ROM with user-selected tracks or a diagnostic tone; compare actual PSG
registers every physical VBlank on PAL and NTSC, MSX1 and MSX2. Requires MSXgl 1.6.0/openMSX.
The harness is independent of the production game and writes only temp files.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from timeline import ROOT, import_lvgm, encode
from project import Project, Clip, Note
from timeline import compile_project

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
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk",type=Path,default=ROOT.parent/"MSXgl-1.6.0")
    parser.add_argument("--openmsx",default="openmsx")
    parser.add_argument("--config", type=Path, required=True, help="MSXgl config with indirect internal PSG and lVGM enabled")
    parser.add_argument("tracks", nargs="*", type=Path, help="Optional trusted local lVGM files")
    args=parser.parse_args()
    sdk=args.sdk.resolve()
    node=sdk/"tools/build/Node/node.exe" if os.name=="nt" else "node"
    if args.tracks:
        ts=[import_lvgm(path) for path in args.tracks]
        streams=[encode(t) for t in ts]+[p.read_bytes() for p in args.tracks]
        ts=ts+ts
    else:
        p=Project(bpm=120,bars=1,loop_end=1)
        p.add_clip(Clip(0,0,notes=[Note(0,4,69)]))
        ts=[compile_project(p)]
        streams=[encode(ts[0])]
    expected=[t.repeat(2) for t in ts]
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); (d/"main.c").write_text(C_TEMPLATE); (d/"project_config.js").write_text(CONFIG)
        shutil.copyfile(args.config,d/"msxgl_config.h")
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
            print(f"PASS {machine} {hz} Hz: decoded {sum(counters)} ticks, physical {sum(physical)} frames, {len(ts)} streams x 2 loops")
if __name__=="__main__": main()
