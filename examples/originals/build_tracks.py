"""Reproducible, original three-voice PSG compositions for Studio.

Run from any directory. --check compares generated files without writing.
The editable project includes a snapshot of every instrument used.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from instrument_library import load_preset
from project import Project, Clip, Note
from timeline import compile_project, encode


def preset(name):
    return load_preset(HERE.parent / "instruments" / (name + ".psginst.json"))


def compose(title, bpm, swing, sections, sounds):
    """Allocate one monophonic lane per hardware channel in each section."""
    entries = {key: preset(filename) for key, filename in sounds.items()}
    bars = sum(n for _, n in sections)
    project = Project(title=title, bpm=bpm, swing=swing, bars=bars,
                      loop_start=0, loop_end=bars,
                      instruments={e.name: e.instrument for e in entries.values()})
    return project, {key: e.name for key, e in entries.items()}


def add_section(project, instruments, name, start, lanes,
                lane_titles=("Bass", "Lead", "Comp & percussion")):
    """A lane is a list of bars; each event is (step, length, MIDI, patch, level)."""
    length = len(lanes[0])
    for channel, bars in enumerate(lanes):
        if len(bars) != length:
            raise ValueError("Mismatched section lengths")
        notes = [Note(i*16+s, n, p, instruments[patch], v)
                 for i, events in enumerate(bars) for s, n, p, patch, v in events]
        project.add_clip(Clip(channel, start, length,
                              name + " / " + lane_titles[channel],
                              notes))


def phrase(events, patch, level=13):
    return [(s, n, p, patch, level if i == 0 else level-1)
            for i, (s,n,p) in enumerate(events)]


def walking(pitches, patch="bass", volume=12):
    return [(i*4, 4, p, patch, volume if i % 2 == 0 else volume-1)
            for i,p in enumerate(pitches)]


def dream_piece(title, bpm, sections, bass, lower, upper,
                sound="organ_xyz", swing=50, bass_volume=12):
    """Sparse two-hand score: one saved keys preset on all three voices.

    Each bass row is one (pitch, duration in sixteenth steps) or None for
    a continuation. Right-hand rows are independently timed single notes;
    lower and upper may overlap as a two-note chord. No drums or arpeggio
    pretending to be extra hardware. The preset curve is kept unchanged.
    """
    p,inst=compose(title,bpm,swing,sections,{"organ":sound})
    start=0
    for name,length in sections:
        end=start+length
        bass_lane=[[] if row is None else [(0,row[1],row[0],"organ",bass_volume)]
                   for row in bass[start:end]]
        lower_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in lower[start:end]]
        upper_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in upper[start:end]]
        add_section(p,inst,name,start,[bass_lane,lower_lane,upper_lane],
                    lane_titles=("Left hand","Right hand lower","Right hand melody"))
        start=end
    return p


def pixel_escape():
    """A compact, deliberately plain square-wave arcade loop.

    Original four-bar question/answer, repeated with a changed cadence;
    the bridge rises into F major before the A7 turnaround. One pitch
    at a time per lane; no pitch modulation or virtual chord voices.
    """
    sections = [("Hook",4),("Hook variation",4),("Open sky",4),("Return",4)]
    p, inst = compose("Pixel Escape", 132, 50, sections,
                      {"rim":"drum_rim_click","reply":"pluck_crisp"})
    # Flat, simple square timbres; the gentle attack step is just to
    # keep the bass and melody distinct, not an elaborate sound effect.
    for key, name, curve in (("lead","Arcade beeper",[15,15,13,13]),
                             ("bass","Arcade pulse",[15,13,12])):
        p.instruments[name] = {"tone":True,"noise":False,"noise_period":1,
                               "decay":0,"sustain":15,"volume_curve":curve}
        inst[key] = name
    # Dm, Bb, C, A7 | Dm, Bb, C, A7 | F, C, Gm, A7 | Dm, Bb, C, A7
    # Sixteenth-note offsets. The 0–4–7–8 syncopation is the identity.
    question = [(0,3,69),(4,2,74),(7,1,72),(8,3,69),(12,2,65),(15,1,67)]
    answer   = [(0,3,70),(4,2,77),(7,1,74),(8,2,72),(10,2,70),(12,3,69)]
    echo     = [(0,3,67),(4,2,72),(7,1,70),(8,3,67),(12,2,64),(15,1,67)]
    turn     = [(0,3,69),(4,2,73),(7,1,76),(8,2,74),(10,2,73),(12,3,69)]
    melody = [
        question, answer, echo, turn,
        question, answer,
        [(0,3,67),(4,2,72),(7,1,76),(8,3,77),(12,2,76),(15,1,74)],
        [(0,3,73),(4,3,69),(8,3,76),(12,3,73)],
        # Bridge: longer singing notes, the same offbeat pickup.
        [(0,6,77),(7,1,76),(8,4,74),(12,3,72)],
        [(0,6,76),(7,1,74),(8,4,72),(12,2,67)],
        [(0,3,70),(4,2,74),(7,1,72),(8,4,70),(12,3,67)],
        [(0,3,69),(4,3,73),(8,3,76),(12,3,73)],
        question, answer, echo,
        # Step through A7 towards the returning A4 / D5 question.
        [(0,3,69),(4,2,76),(7,1,74),(8,3,73),(12,2,76),(15,1,73)],
    ]
    roots = [38,46,48,45,38,46,48,45,41,48,43,45,38,46,48,45]
    # Short root/fifth pulses leave air around the lead and aid game SFX.
    bass = [[(0,3,r,"bass",12),(4,3,r,"bass",11),
             (8,2,r+7,"bass",12),(11,1,r+12,"bass",10),
             (12,3,r,"bass",11),(15,1,roots[(i+1)%16],"bass",10)]
            for i,r in enumerate(roots)]
    # Third lane is mostly a two-note offbeat tonal answer and a dry
    # backbeat. Avoid a wall of continuous arpeggio or noise.
    thirds = [65,62,64,61,65,62,64,61,69,64,70,61,65,62,64,61]
    fifths = [69,65,67,64,69,65,67,64,72,67,74,64,69,65,67,64]
    comp = []
    for i,(third,fifth) in enumerate(zip(thirds,fifths)):
        events = [(2,2,third,"reply",10),(4,1,72,"rim",10),
                  (10,2,fifth,"reply",10),(12,1,72,"rim",10)]
        if i in (3,7,11,15):
            events += [(14,1,third,"reply",9)]
        comp.append(events)
    start=0
    for name,length in sections:
        end=start+length
        add_section(p,inst,name,start,[bass[start:end],
                    [phrase(row,"lead",13) for row in melody[start:end]],
                    comp[start:end]],lane_titles=("Pulse bass","Beeper hook","Reply & clicks"))
        start=end
    return p


def window_above_the_yard():
    """Warm, lyrical E-major melody; the left hand holds a single root."""
    sections=[("Question",4),("Lift",4),("Answer",4)]
    # Eadd9 | C#m7 | Amaj7 | Bsus-B; F#m7 | G#m7 | A | B; reprise.
    bass=[(n,16) for n in (52,49,45,47,54,56,45,47,52,49,45,47)]
    Q=[(0,4,71,13),(6,2,68,12),(8,4,66,12),(13,3,64,11)]
    A=[(0,4,64,12),(6,2,68,12),(8,5,71,13),(14,2,68,11)]
    H=[(0,3,73,13),(4,3,71,12),(8,6,69,12),(14,2,64,11)]
    T=[(0,6,66,12),(7,1,68,11),(8,4,66,12),(13,3,63,11)]
    melody=[Q,A,H,T,
        [(0,4,69,13),(4,6,76,13),(11,3,73,12),(14,2,71,11)],
        [(0,4,75,13),(6,2,73,12),(8,4,71,12),(14,2,68,11)],
        [(0,4,73,13),(4,4,76,12),(8,6,81,13)],
        [(0,4,78,13),(6,2,76,12),(8,4,71,12),(13,3,63,11)],
        Q,A,
        [(0,3,73,13),(4,3,71,12),(8,4,69,12),(13,3,76,13)],
        [(0,4,78,13),(6,2,76,12),(8,4,75,12),(13,3,66,11)]]
    lower=[
        [(0,12,56,10)],[(0,12,59,10)],[(0,8,68,10),(8,6,64,10)],
        [(0,8,64,10),(8,7,59,10)],
        [(0,10,64,10),(11,4,66,10)],[(0,11,66,10)],
        [(0,8,69,10),(8,6,76,10)],[(0,7,66,10),(8,7,63,10)],
        [(0,12,56,10)],[(0,12,59,10)],[(0,8,68,10),(8,7,64,10)],
        [(0,8,66,10),(8,8,63,10)]]
    return dream_piece("Window Above the Yard",92,sections,bass,lower,melody,
                       sound="piano_warm_long",bass_volume=12)


def lantern_drift():
    """Modal, lightly swung answer phrases on the exact supplied Organ."""
    sections=[("Lantern",4),("Blue lift",4),("Return",4)]
    # D Dorian: Dm-G-C, with A7 cadences. Fmaj7-Em7 bridge.
    bass=[(n,16) for n in (50,43,48,45,41,52,43,45,50,43,48,45)]
    Q=[(2,3,65,13),(6,3,69,13),(10,4,71,12),(14,2,69,11)]
    A=[(0,4,67,13),(6,3,71,12),(10,4,74,13),(14,2,71,11)]
    C=[(2,3,67,12),(6,3,76,13),(10,4,72,12),(14,2,71,11)]
    T=[(0,6,69,13),(8,3,64,12),(12,4,61,11)]
    melody=[Q,A,C,T,
        [(0,6,72,13),(7,3,76,12),(12,4,77,13)],
        [(0,6,76,13),(7,3,74,12),(12,4,71,12)],
        [(2,3,74,13),(6,3,71,12),(10,4,69,12),(14,2,67,11)],
        T,Q,A,
        [(2,3,67,12),(6,3,76,13),(10,4,79,13),(14,2,76,11)],
        [(0,6,73,13),(8,3,69,12),(12,4,64,11)]]
    lower=[
        [(0,9,57,11),(10,5,62,10)],[(0,8,59,11),(10,4,67,10)],
        [(0,8,64,11),(10,5,67,10)],[(0,7,61,11),(8,8,55,10)],
        [(0,10,69,10),(12,4,64,10)],[(0,10,67,10),(12,4,62,10)],
        [(0,8,59,11),(10,5,62,10)],[(0,7,61,11),(8,8,55,10)],
        [(0,9,57,11),(10,5,62,10)],[(0,8,59,11),(10,4,67,10)],
        [(0,8,64,11),(10,5,72,10)],[(0,8,55,11),(8,8,61,10)]]
    return dream_piece("Lantern Drift",84,sections,bass,lower,melody,
                       sound="organ_xyz",swing=57,bass_volume=13)


def glass_stair():
    """Brighter F-major two-hand piano with a 3+3+2 eighth-note pulse."""
    sections=[("Step up",4),("Float",4),("Step home",4)]
    # Four bass anchors, contrasting Am-Gm-Bb-C bridge, then return.
    bass=[(n,16) for n in (41,50,46,48,45,43,46,48,41,50,46,48)]
    Q=[(0,5,72,13),(6,5,69,12),(12,3,67,11)]
    A=[(0,5,69,12),(6,5,72,13),(12,3,74,13)]
    B=[(0,5,77,13),(6,5,74,12),(12,3,72,11)]
    T=[(0,5,71,12),(6,5,67,12),(12,3,72,13)]
    melody=[Q,A,B,T,
        [(0,5,76,13),(6,5,72,12),(12,3,69,11)],
        [(0,5,70,12),(6,3,74,13),(10,2,72,12),(12,3,70,11)],
        [(0,5,74,12),(6,5,77,13),(12,3,81,13)],
        [(0,5,79,13),(6,5,76,12),(12,3,74,11)],
        Q,A,B,
        [(0,5,76,13),(6,5,74,12),(12,3,71,11)]]
    lower=[
        [(0,5,65,10),(6,5,60,10)],[(0,5,65,10),(12,3,65,10)],
        [(0,5,70,10),(6,5,65,10)],[(0,5,64,10),(12,3,67,10)],
        [(0,5,69,10),(6,5,64,10)],[(0,5,62,10),(12,3,67,10)],
        [(0,5,65,10),(6,5,70,10),(12,3,74,10)],
        [(0,5,72,10),(6,5,67,10)],
        [(0,5,65,10),(6,5,60,10)],[(0,5,65,10),(12,3,65,10)],
        [(0,5,70,10),(6,5,65,10)],[(0,5,67,10),(12,4,62,10)]]
    return dream_piece("Glass Stair",104,sections,bass,lower,melody,
                       sound="piano_bright",bass_volume=12)


def boss_piece(title, bpm, swing, sections, sounds, bass, melody, rhythm):
    """Three editable lanes; channel C time-shares percussion and answers."""
    p, inst=compose(title,bpm,swing,sections,sounds)
    start=0
    for name,length in sections:
        end=start+length
        add_section(p,inst,name,start,[bass[start:end],melody[start:end],rhythm[start:end]],
                    lane_titles=("Threat bass","Boss motif","Rhythm & replies"))
        start=end
    return p


def iron_warden():
    """Crushing mechanical march in E with Phrygian and tritone tension."""
    sections=[("Heavy steps",4),("Alarm lift",4),("Heavy steps return",4)]
    roots=[40,41,40,47,48,41,39,47,40,41,40,47]
    # The repeated march rhythm is the boss's weight; roots and chromatic
    # pickups change beneath the motif rather than adding speed.
    bass=[[(0,3,r,"bass",14),(4,2,r,"bass",12),(7,1,r+12,"bass",11),
           (8,3,r,"bass",14),(12,2,r,"bass",12),
           (15,1,roots[(i+1)%12],"bass",11)] for i,r in enumerate(roots)]
    Q=[(0,3,64),(4,3,70),(8,2,65),(11,4,64)]
    A=[(0,3,65),(4,3,72),(8,2,70),(11,4,67)]
    E=[(0,3,64),(4,3,67),(8,2,65),(11,4,64)]
    T=[(0,3,66),(4,3,71),(8,2,69),(11,4,63)]
    melody=[Q,A,E,T,
        [(0,6,72),(7,1,67),(8,3,75),(12,3,74)],
        [(0,6,73),(7,1,65),(8,3,72),(12,3,68)],
        [(0,3,63),(4,3,69),(8,2,70),(11,4,63)],
        [(0,3,66),(4,3,75),(8,2,72),(11,4,71)],
        Q,A,
        [(0,3,64),(4,3,70),(8,2,77),(11,4,76)],
        [(0,3,71),(4,3,66),(8,2,65),(11,4,63)]]
    depth=[52,53,52,54,55,53,51,54,52,53,52,54]
    rhythm=[[(0,2,r,"kick",12),(4,1,72,"rim",11),
             (6,2,h,"comp",11),(8,2,r,"kick",13),
             (12,1,72,"rim",11),(14,2,h+6,"comp",10)]
            for r,h in zip(roots,depth)]
    return boss_piece("Iron Warden",108,50,sections,
        {"bass":"bass_deep","lead":"lead_muted_brass","kick":"drum_tone_kick",
         "rim":"drum_rim_click","comp":"keys_jazz_comp"},
        bass,[phrase(row,"lead",14) for row in melody],rhythm)


def red_alarm():
    """Fast B-minor chase, angular eight-note question and shorter answer."""
    sections=[("Pursuit",4),("Pursuit variation",4),("Narrow escape",4),("Return",4)]
    roots=[47,43,40,42,47,43,45,42,50,43,40,42,47,43,40,42]
    bass=[[(0,2,r,"bass",13),(3,1,r,"bass",10),(4,2,r+7,"bass",12),
           (7,1,r+12,"bass",11),(8,2,r,"bass",13),(11,1,r,"bass",10),
           (12,2,r+7,"bass",12),(15,1,roots[(i+1)%16],"bass",11)]
          for i,r in enumerate(roots)]
    Q=[(0,2,78),(2,1,71),(4,2,73),(6,2,74),(8,2,78),(11,1,76),(12,2,74),(14,2,73)]
    A=[(0,3,74),(4,2,71),(7,1,69),(8,3,74),(12,3,71)]
    E=[(0,2,76),(2,1,67),(4,2,71),(6,2,73),(8,2,76),(11,1,74),(12,2,71),(14,2,69)]
    T=[(0,3,73),(4,2,78),(7,1,76),(8,3,75),(12,3,70)]
    melody=[Q,A,E,T,Q,A,
        [(0,2,76),(2,1,69),(4,2,73),(6,2,76),(8,2,81),(11,1,79),(12,2,76),(14,2,73)],
        [(0,3,78),(4,2,73),(7,1,76),(8,3,70),(12,3,73)],
        [(0,4,81),(4,2,78),(7,1,76),(8,4,74),(12,3,73)],
        [(0,4,79),(4,2,76),(7,1,74),(8,4,71),(12,3,74)],
        [(0,2,76),(2,1,71),(4,2,67),(6,2,71),(8,2,79),(11,1,76),(12,2,74),(14,2,71)],
        [(0,3,78),(4,2,73),(7,1,76),(8,3,70),(12,3,78)],
        Q,A,E,
        [(0,2,73),(2,1,70),(4,2,78),(6,1,76),(8,2,75),(11,1,73),(12,2,70),(15,1,73)]]
    hooks=[62,62,64,61,62,62,64,61,66,62,64,61,62,62,64,61]
    rhythm=[]
    for i,h in enumerate(hooks):
        row=[(0,1,72,"hat",8),(2,2,h,"comp",10),(4,1,72,"rim",11),
             (6,1,72,"hat",8),(8,1,72,"hat",9),(10,2,h+7,"comp",10),
             (12,1,72,"rim",11),(14,1,72,"hat",8)]
        if i%4==3:
            row.append((15,1,h+12,"comp",10))
        rhythm.append(row)
    return boss_piece("Red Alarm",156,50,sections,
        {"bass":"bass_bounce","lead":"lead_arcade_sparkle","hat":"drum_open_hat",
         "rim":"drum_rim_click","comp":"pluck_crisp"},
        bass,[phrase(row,"lead",14) for row in melody],rhythm)


def pressure_chamber():
    """Half-time tense dub groove with sparse melodic calls and organ replies."""
    sections=[("Pressure",4),("Warning",4),("Pressure return",4)]
    # Am-Dm-F-E7 | Bdim-C-Dm-E7 | Am-Dm-F-E7
    roots=[45,38,41,40,47,48,38,40,45,38,41,40]
    fifths=[52,45,48,47,53,55,45,47,52,45,48,47]
    approach=[43,41,43,44,50,46,41,44,43,41,43,44]
    bass=[]
    for i,(r,f,a) in enumerate(zip(roots,fifths,approach)):
        if i%4==3:
            bass.append([(0,5,r,"bass",14),(7,2,f,"bass",12),(11,3,a,"bass",12),
                         (15,1,roots[(i+1)%12],"bass",11)])
        else:
            bass.append([(0,5,r,"bass",14),(7,2,f,"bass",12),(10,2,a,"bass",11),
                         (13,2,r,"bass",12)])
    Q=[(2,3,64),(6,2,72),(9,3,70),(13,2,69)]
    A=[(0,6,65),(9,2,69),(13,2,67)]
    F=[(2,4,69),(8,3,72),(13,2,65)]
    T=[(0,6,68),(9,2,71),(13,2,64)]
    melody=[Q,A,F,T,
        [(0,4,71),(6,2,65),(9,3,62),(13,2,65)],
        [(0,5,67),(7,2,72),(11,4,76)],
        [(2,3,74),(6,2,69),(9,3,65),(13,2,69)],
        [(0,6,68),(9,2,77),(13,2,76)],
        Q,A,
        [(2,4,69),(8,3,77),(13,2,76)],
        [(0,6,71),(9,2,68),(13,2,64)]]
    thirds=[60,65,57,56,62,64,65,56,60,65,57,56]
    upper=[64,69,60,62,65,67,69,62,64,69,60,62]
    rhythm=[]
    for i,(l,h) in enumerate(zip(thirds,upper)):
        # The organ skanks stay on the offbeats; one noise hit in each
        # half bar, room left for weapon/game sound effects.
        row=[(2,2,l,"organ",11),(4,1,72,"rim",9),(6,2,h,"organ",10),
             (10,2,l,"organ",11),(12,1,72,"rim",10),(14,2,h,"organ",10)]
        if i%4==3:
            row=[(2,2,l,"organ",11),(6,2,h,"organ",10),
                 (10,2,l,"organ",11),(12,1,72,"rim",10),(14,2,h,"organ",10)]
        rhythm.append(row)
    return boss_piece("Pressure Chamber",96,55,sections,
        {"bass":"bass_deep","lead":"lead_blues_bend","organ":"skank_organ",
         "rim":"drum_rim_click"},bass,[phrase(row,"lead",13) for row in melody],rhythm)


from examples.originals.night_20270102 import voltage_bloom, servo_riot, neon_pinball, fractal_relay, memory_of_rain, six_green_lights, the_last_lock


# Current audition projects; owner approval is required before game use. Retired compositions
# remain in Git history, not in the active builder.
TRACKS = {
    "pixel_escape": (pixel_escape, "Arcade / simple beeper",
                     "Quick original D minor arcade hook, pulse bass and sparse PSG clicks. Four-bar call/response, brief major bridge, return."),
    "window_above_the_yard": (window_above_the_yard, "Dream piano / lyrical",
                              "Warm E-major question and answer with long left-hand notes, open ninths and a lifting bridge."),
    "lantern_drift": (lantern_drift, "Dream keys / modal swing",
                      "D-dorian, lightly swung; exact supplied Organ preset, modal color and a dominant turnaround."),
    "glass_stair": (glass_stair, "Dream piano / rhythmic",
                    "Bright F-major piano with a gentle 3+3+2 pulse and ascending answers."),
    "iron_warden": (iron_warden, "Boss / mechanical march",
                     "Heavy E-centered march with a tritone call, chromatic answer and steel percussion."),
    "red_alarm": (red_alarm, "Boss / angular pursuit",
                  "Urgent B-minor chase with syncopated short notes, a rising bridge and compact turnaround."),
    "pressure_chamber": (pressure_chamber, "Boss / tense dub",
                         "Slow-burning A-minor original bass groove, blue-note calls, offbeat organ and sparse percussion."),
    "voltage_bloom": (voltage_bloom, "Hardstyle / euphoric",
                      "160 BPM F-sharp minor hard dance: deep pitch-swept kick, reverse bass, bright high hook, airy break and final drop."),
    "servo_riot": (servo_riot, "Hardstyle / industrial rawstyle",
                   "174 BPM C-minor rawstyle: tritone call, pitched kick switch-ups, gritty gated bass, half-time siren break and a syncopated second drop."),
    "neon_pinball": (neon_pinball, "Hard dance / happy hardcore",
                     "192 BPM A-major pinball energy: bright hook, skipping kick/bass, two-voice reply relay, half-time singalong and fast reprise."),
    "fractal_relay": (fractal_relay, "Futuristic / rhythmic phase relay", "120 BPM D-Dorian five-bar phrases, five-step bass orbit with seven-pulse accent, channel-traded hook and detuned square-wave aperture."),
    "memory_of_rain": (memory_of_rain, "Futuristic / organic signal ambient", "90 BPM B minor to D major: long breathing pedal, scattered tone/noise particles, echo fragments recovering a sustained human melody."),
    "six_green_lights": (six_green_lights, "Boss / AI puzzle tension", "100 BPM E-minor nine-beat circuit, search motif and two-beat major opening; inspired by the AI data-center puzzle timing, not a synchronized game cue."),
    "the_last_lock": (the_last_lock, "Boss / heroic six-eight gallop", "G harmonic minor, 160 BPM grid with a 106.7 BPM dotted pulse, broad minor hook, galloping ostinato and relative-major bridge."),
}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2)+"\n").encode("utf-8")


def generated(slug):
    builder, style, description = TRACKS[slug]
    project = builder().validate()
    timeline = compile_project(project)
    binary = encode(timeline)
    if len(binary) > 8173:
        raise ValueError(f"{slug} exceeds one 8 KiB music bank")
    src = json_bytes(project.json_data())
    meta = {"title":project.title, "style":style, "description":description,
            "source_type":"psg_studio_original", "provenance":"Original composition created for PSG Studio; no imported recording or melody.",
            "source_file":slug+".psgproj.json", "source_sha256":sha256(src).hexdigest(),
            "lvgm_sha256":sha256(binary).hexdigest(), "bpm":project.bpm,
            "intro_ticks":timeline.intro, "loop_ticks":timeline.loop_ticks,
            "bytes":len(binary), "sample_rate":44100}
    return {slug+".psgproj.json":src,slug+".lvgm":binary,slug+".lvgm.json":json_bytes(meta)},meta


def checked_bytes(path):
    """JSON source hashes are canonical LF even in a Windows CRLF checkout."""
    raw=Path(path).read_bytes()
    return raw.replace(b"\r\n",b"\n") if Path(path).suffix==".json" else raw


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("tracks", nargs="*", choices=None, metavar="SLUG")
    args=parser.parse_args()
    for slug in args.tracks or TRACKS:
        files,meta=generated(slug)
        for name,data in files.items():
            dest=HERE/name
            if args.check:
                if not dest.is_file() or checked_bytes(dest)!=data:
                    raise SystemExit(f"Out of date: {name}")
            else:
                dest.write_bytes(data)
        print(f"{meta['title']}: {meta['loop_ticks']/50:.2f} s, {meta['bytes']} B")


if __name__=="__main__":
    main()
