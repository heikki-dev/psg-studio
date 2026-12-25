"""Build the pinned native helper (GCC or Clang on PC, Zig cross optional)."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
HERE=Path(__file__).resolve().parent
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--cc",help="C compiler executable")
    parser.add_argument("--windows",action="store_true",help="Cross-build x64 Windows via Zig")
    args=parser.parse_args()
    output=HERE/"bin"/("psg_native.exe" if args.windows or os.name=="nt" else "psg_native")
    output.parent.mkdir(exist_ok=True)
    if args.windows:
        cc=[args.cc or "zig","cc","-target","x86_64-windows-gnu","-s"]
    else:
        compiler=args.cc or os.environ.get("CC") or shutil.which("gcc") or shutil.which("clang")
        if not compiler: raise SystemExit("Install GCC or Clang, or use the supplied Windows binary.")
        cc=[compiler]
    subprocess.run(cc+["-O2","-o",str(output),"native.c","vendor/ayumi/ayumi.c",
                       "vendor/pt3player/pt3player.c","-lm"],cwd=HERE,check=True)
    print(output)
if __name__=="__main__": main()
