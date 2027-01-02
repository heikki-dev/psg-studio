"""Render original auditions with six seconds beyond the loop seam.

WAV is exact native PSG output; optional MP3 is for convenient listening.
This script never changes the editable scores or generated game assets.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from build_tracks import TRACKS, generated
from timeline import compile_project, RATE
from audio import render, pcm_wav, SAMPLES_PER_TICK


def preview_pcm(timeline, extra_seconds=6):
    extra_ticks = extra_seconds * RATE
    # Keep the native chip running across the seam; do not concatenate
    # independently rendered takes or add a fade.
    periods = 1 + (extra_ticks + timeline.loop_ticks - 1) // timeline.loop_ticks
    count = (len(timeline.frames) + extra_ticks) * SAMPLES_PER_TICK * 2
    return render(timeline, periods)[:count]


def export_previews(destination, mp3=False, tracks=None, include_projects=False):
    # Validate selection before touching the destination. Explicit order
    # determines the listening order; the default keeps the old behavior.
    slugs = list(TRACKS) if tracks is None else list(tracks)
    if not slugs:
        raise ValueError("Select at least one original track")
    if len(set(slugs)) != len(slugs):
        raise ValueError("Duplicate track selection")
    for slug in slugs:
        if slug not in TRACKS:
            raise ValueError(f"Unknown original track: {slug}")
    destination = Path(destination)
    ffmpeg = shutil.which("ffmpeg") if mp3 else None
    if mp3 and not ffmpeg:
        raise RuntimeError("MP3 export requires ffmpeg on PATH; use WAV otherwise.")
    destination.mkdir(parents=True, exist_ok=False)
    if include_projects:
        (destination / "projects").mkdir()
    lines = ["# PSG Studio original auditions", "",
             "Three hardware PSG voices at 50 Hz, rendered by Studio's native AY engine.",
             "Each recording contains one full loop plus six seconds of its next pass.",
             "The loop seam is at the indicated time. No added fade, gain or effects.", "",
             "| Track | Style | BPM | Loop seam | ROM bytes |", "| --- | --- | ---: | ---: | ---: |"]
    for index, slug in enumerate(slugs, 1):
        builder, style, _ = TRACKS[slug]
        files, meta = generated(slug)
        if include_projects:
            for name, data in files.items():
                (destination / "projects" / name).write_bytes(data)
        project = builder().validate()
        timeline = compile_project(project)
        filename = f"{index:02d}_{slug}"
        with tempfile.TemporaryDirectory() as temp:
            wav = Path(temp) / (filename + ".wav") if mp3 else destination / (filename + ".wav")
            pcm_wav(str(wav), preview_pcm(timeline))
            if mp3:
                subprocess.run([ffmpeg, "-v", "error", "-n", "-i", str(wav),
                                "-codec:a", "libmp3lame", "-b:a", "128k",
                                str(destination / (filename + ".mp3"))], check=True)
        lines.append(f"| {index:02d} {project.title} | {style} | {project.bpm} | "
                     f"{len(timeline.frames)/RATE:.2f} s | {meta['bytes']} |")
    if include_projects:
        lines += ["", "Open any projects/*.psgproj.json in PSG Studio to edit.",
                  "The companion lVGM and metadata are generated from the same score.",
                  "The checked-in originals are not modified."]
    (destination / "README.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New output directory")
    parser.add_argument("--mp3", action="store_true", help="Encode MP3 with ffmpeg")
    parser.add_argument("--track", action="append", choices=list(TRACKS),
                        help="Select an original slug (repeat to select several, in order)")
    parser.add_argument("--include-projects", action="store_true",
                        help="Include editable scores, lVGM and metadata in projects/")
    args = parser.parse_args()
    export_previews(args.destination, args.mp3, args.track, args.include_projects)


if __name__ == "__main__":
    main()
