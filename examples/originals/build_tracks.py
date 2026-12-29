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


def jazz():
    # 24-bar lounge miniature: Dm9/G13/Cmaj7/A7, bridge to F major,
    # then the hook returns with a fresh answer and G dominant pickup.
    sections = [("Window seat", 8), ("Across the yard", 8), ("Last round", 8)]
    p, inst = compose("After Hours Window", 112, 58, sections,
                      {"bass":"bass_upright", "reed":"lead_mellow_reed",
                       "brass":"lead_muted_brass", "comp":"keys_jazz_comp",
                       "brush":"drum_brush", "rim":"drum_rim_click"})
    bass = [
        (38,45,48,49),(43,47,45,41),(36,40,43,47),(45,49,43,37),
        (38,41,45,48),(43,47,50,45),(36,43,47,48),(45,43,40,41),
        (41,45,48,52),(46,50,53,51),(40,43,47,48),(45,49,52,43),
        (38,45,48,46),(43,41,47,49),(36,40,43,45),(45,43,40,37),
        (38,45,48,49),(43,47,45,41),(36,40,43,47),(45,49,52,37),
        (38,41,45,48),(43,47,50,45),(36,40,43,47),(45,43,40,37),
    ]
    # Each phrase is independently authored; no imported tune. Short rests
    # and contrasting descending answers make the opening motif memorable.
    melody = [
        [(0,3,69),(3,1,72),(4,5,76),(11,3,74)],
        [(0,3,71),(3,1,74),(4,3,77),(8,3,76),(12,3,74)],
        [(0,6,72),(8,3,67),(11,1,69),(12,3,71)],
        [(0,6,73),(8,3,69),(11,1,67),(12,3,64)],
        [(0,3,69),(3,1,72),(4,5,76),(11,3,77)],
        [(0,3,74),(3,1,71),(4,5,69),(12,3,65)],
        [(0,8,64),(9,2,67),(12,3,71)],
        [(0,3,73),(4,4,76),(12,3,72)],
        [(0,7,69),(8,3,72),(12,3,76)],
        [(0,3,77),(3,1,74),(4,4,70),(11,3,69)],
        [(0,3,67),(3,1,71),(4,5,74),(12,3,76)],
        [(0,7,73),(8,3,76),(12,3,79)],
        [(0,3,77),(3,1,76),(4,3,72),(8,3,69),(12,3,65)],
        [(0,5,71),(8,3,74),(12,3,77)],
        [(0,8,76),(9,2,74),(12,3,71)],
        [(0,3,69),(4,5,67),(12,3,64)],
        [(0,3,69),(3,1,72),(4,5,76),(11,3,74)],
        [(0,3,71),(3,1,74),(4,3,77),(8,3,76),(12,3,74)],
        [(0,6,72),(8,3,67),(11,1,69),(12,3,71)],
        [(0,3,73),(4,3,76),(8,5,79),(14,2,76)],
        [(0,3,77),(3,1,76),(4,5,72),(11,3,69)],
        [(0,3,71),(4,3,65),(8,5,74),(14,2,71)],
        [(0,8,72),(9,2,67),(12,3,64)],
        [(0,5,73),(8,3,67),(12,2,64)],
    ]
    comp = [60,65,64,67,65,59,64,67,64,62,62,67,
            60,65,64,67,60,65,64,67,65,59,64,67]
    for start,(name,length) in zip((0,8,16),sections):
        third=[]
        for i in range(start,start+length):
            # One lane alternates dry harmony stabs and drums, never overlaps.
            if i in (3,7,11,15,19,23):
                third.append([(2,2,comp[i],"comp",9),(7,1,72,"rim",6),
                              (10,2,comp[i]+(3 if i%2 else 4),"comp",8)])
            else:
                third.append([(3,1,comp[i],"comp",9),(6,2,60,"brush",8),
                              (11,1,comp[i],"comp",8),(14,2,60,"brush",7)])
        add_section(p,inst,name,start,[
            [walking(row) for row in bass[start:start+length]],
            [phrase(melody[i],"brass" if start==8 else "reed") for i in range(start,start+length)],
            third])
    return p


def blues():
    # Two distinct 12-bar choruses in G. The blue Db and Bb answer the
    # tonic's major third; a slower shuffle with empty spaces and backbeats.
    sections=[("Call", 4),("Answer",4),("Turnaround",4),
              ("Second chorus",4),("High reply",4),("Back to the door",4)]
    p,inst=compose("Cellblock Shuffle", 94, 60, sections,
                   {"bass":"bass_picked","bend":"lead_blues_bend",
                    "brass":"lead_muted_brass","rim":"drum_rim_click",
                    "brush":"drum_brush"})
    roots = [43,48,43,43,48,48,43,43,50,48,43,50]*2
    melody=[
        [(0,3,67),(3,1,70),(4,3,72),(8,3,73),(11,1,72),(12,3,67)],
        [(0,3,70),(4,5,67),(12,3,65)],
        [(0,3,67),(4,3,74),(8,5,70)],
        [(0,5,71),(8,3,67),(12,2,65)],
        [(0,3,72),(3,1,75),(4,5,79),(12,3,77)],
        [(0,3,75),(4,5,72),(12,3,70)],
        [(0,3,67),(3,1,70),(4,5,72),(12,3,74)],
        [(0,6,71),(12,3,67)],
        [(0,3,74),(3,1,77),(4,5,81),(12,3,77)],
        [(0,3,75),(4,3,72),(8,5,70)],
        [(0,3,67),(4,3,70),(8,3,71),(12,3,74)],
        [(0,3,72),(4,3,69),(8,3,66),(12,2,62)],
        [(0,3,67),(3,1,70),(4,3,72),(8,3,73),(11,1,72),(12,3,76)],
        [(0,3,75),(4,5,72),(12,3,70)],
        [(0,3,74),(3,1,77),(4,5,79),(12,3,77)],
        [(0,6,74),(9,2,71),(12,3,67)],
        [(0,3,72),(4,3,75),(8,3,79),(12,3,82)],
        [(0,3,81),(4,3,79),(8,3,75),(12,3,72)],
        [(0,3,70),(3,1,71),(4,5,74),(12,3,77)],
        [(0,6,79),(12,3,74)],
        [(0,3,81),(3,1,77),(4,5,74),(12,3,72)],
        [(0,3,75),(4,3,72),(8,5,70)],
        [(0,3,67),(3,1,70),(4,3,72),(8,5,71)],
        [(0,3,69),(4,3,66),(8,3,62),(12,2,65)],
    ]
    for start in range(0,24,4):
        name,_=sections[start//4]
        bass=[]; drum=[]
        for i in range(start,start+4):
            r=roots[i]
            # Dotted-eighth / short pickup boogie with a varied turnaround.
            if i%12==11:
                bass.append([(0,3,r,"bass",12),(4,3,r-4,"bass",11),
                             (8,3,r-7,"bass",12),(12,2,r-8,"bass",10)])
            else:
                bass.append([(0,3,r,"bass",13),(3,1,r+7,"bass",10),
                             (4,3,r+9,"bass",12),(8,3,r+7,"bass",12),
                             (11,1,r+9,"bass",10),(12,3,r+10,"bass",11)])
            drum.append([(0,2,60,"brush",6),(4,1,72,"rim",11),
                         (8,2,60,"brush",7),(12,1,72,"rim",10),
                         (15,1,72,"rim",5)] if i%4==3 else
                        [(0,2,60,"brush",6),(4,1,72,"rim",11),
                         (8,2,60,"brush",7),(12,1,72,"rim",10)])
        add_section(p,inst,name,start,[bass,
            [phrase(melody[i],"brass" if start==16 else "bend",14) for i in range(start,start+4)],
            drum])
    return p


def swing_dance():
    # Upbeat F-major dance-band miniature. A four-bar stop-time opening,
    # an eight-bar refrain, a four-bar horn break, then a varied refrain.
    sections = [("Station call", 4), ("Platform hop", 8),
                ("Horn break", 4), ("Last train", 8)]
    p, inst = compose("Last Train Hop", 144, 56, sections,
                      {"bass":"bass_upright", "horn":"lead_muted_brass",
                       "reed":"lead_mellow_reed", "comp":"keys_jazz_comp",
                       "rim":"drum_rim_click", "brush":"drum_brush"})
    # F6 / D7 / Gm7 / C7; the refrain uses a chromatic turnaround.
    bass = [
        (41,48,50,45),(38,45,48,42),(43,50,53,46),(36,43,46,40),
        (41,45,48,49),(38,42,45,46),(43,46,50,53),(36,40,43,46),
        (41,48,45,44),(45,49,52,49),(38,41,43,47),(36,40,43,40),
        (46,53,57,51),(47,50,53,56),(48,55,57,56),(36,43,46,40),
        (41,45,48,49),(38,42,45,46),(43,46,50,53),(36,40,43,46),
        (41,48,45,44),(45,49,52,49),(38,41,43,47),(36,40,43,40),
    ]
    # Horns and reeds answer one another: the riff jumps a sixth,
    # with a short downward reply and syncopated empty beats.
    lead = [
        [(0,2,65),(3,2,74),(7,3,72),(12,2,69)],
        [(0,3,66),(6,2,69),(10,4,72)],
        [(0,2,67),(3,2,75),(7,3,74),(12,2,70)],
        [(0,2,72),(4,2,70),(8,3,67),(13,2,64)],
        [(0,2,65),(3,2,74),(6,2,72),(10,4,69)],
        [(0,2,66),(3,2,69),(6,2,72),(10,3,75),(14,2,74)],
        [(0,2,70),(3,2,67),(6,2,70),(11,3,74)],
        [(0,3,72),(6,2,70),(9,2,67),(12,3,64)],
        [(0,2,65),(3,2,74),(6,2,72),(10,4,69)],
        [(0,2,73),(3,2,76),(6,2,75),(10,3,73),(14,2,69)],
        [(0,4,77),(6,2,76),(9,2,74),(12,3,71)],
        [(0,2,70),(3,2,67),(6,3,64),(12,2,72)],
        [(0,5,74),(7,2,77),(10,4,81)],
        [(0,3,80),(4,2,77),(8,2,74),(12,2,71)],
        [(0,4,72),(6,2,77),(9,2,76),(12,2,72)],
        [(0,3,70),(6,2,67),(9,2,64),(12,3,60)],
        [(0,2,65),(3,2,74),(6,2,72),(10,4,69)],
        [(0,2,66),(3,2,69),(6,2,72),(10,3,75),(14,2,74)],
        [(0,2,70),(3,2,67),(6,2,70),(11,3,74)],
        [(0,3,72),(6,2,70),(9,2,67),(12,3,64)],
        [(0,2,77),(3,2,74),(6,2,72),(10,4,69)],
        [(0,2,73),(3,2,76),(6,2,79),(10,3,76),(14,2,73)],
        [(0,4,74),(6,2,77),(9,2,76),(12,3,71)],
        [(0,2,70),(3,2,67),(6,3,64),(12,2,64)],
    ]
    # The third voice is a second horn/comp, briefly shared with percussion.
    # Do not try to play a three-note chord plus bass on a three-voice PSG.
    harmony = [
        (57,69,65),(57,66,69),(58,67,65),(55,64,58),
        (57,65,65),(57,66,69),(58,62,65),(55,64,58),
        (57,65,65),(57,64,67),(65,60,67),(55,64,58),
        (62,65,69),(62,65,68),(60,65,69),(55,64,58),
        (57,65,65),(57,66,69),(58,62,65),(55,64,58),
        (69,66,65),(64,67,73),(65,62,67),(55,64,58)
    ]
    start = 0
    for name,length in sections:
        bass_lane=[]; melody_lane=[]; comp_lane=[]
        for i in range(start,start+length):
            r = bass[i]
            if i<4 or 12<=i<16:
                bass_lane.append([(0,3,r[0],"bass",13),(8,3,r[1],"bass",12),
                                  (14,2,r[3],"bass",10)])
            else:
                bass_lane.append(walking(r,volume=12))
            melody_lane.append(phrase(lead[i], "reed" if 12<=i<16 else "horn",14))
            a,b,c=harmony[i]
            if i<4 or 12<=i<16 or i==23:
                comp_lane.append([(0,2,a,"comp",11),(4,1,72,"rim",7),
                                  (7,2,b,"horn",10),(12,2,c,"comp",10)])
            else:
                comp_lane.append([(0,2,a,"comp",10),(4,1,72,"rim",8),
                                  (7,2,b,"comp",9),(12,1,60,"brush",8),
                                  (14,2,c,"comp",9)])
        add_section(p,inst,name,start,[bass_lane,melody_lane,comp_lane])
        start += length
    return p


def curfew():
    # Dungeon groove; one strong minor-key hook, a brighter reply,
    # then the bass and original hook return. No reference-song notes.
    sections=[("Lock click",4),("Curfew hook",8),("Yard lights",4),("Escape reprise",8)]
    p,inst=compose("Keys After Curfew",104,56,sections,
                   {"bass":"bass_deep","bounce":"bass_bounce",
                    "lead":"lead_arcade_sparkle","organ":"skank_organ",
                    "echo":"pluck_crisp","kick":"drum_tone_kick",
                    "hat":"drum_open_hat","rim":"drum_rim_click"})
    # Em C G D, then a short Am C Bm B7 release/return.
    roots=[40,36,43,38,40,36,43,38,40,36,43,47,
           45,36,47,47,40,36,43,38,40,36,43,47]
    melody=[
        [(3,2,64),(7,2,67),(11,3,71)],
        [(2,3,69),(8,3,67),(12,2,64)],
        [(3,2,62),(7,2,67),(11,3,71)],
        [(1,3,69),(8,3,66),(12,2,62)],
        [(0,3,64),(4,2,67),(7,3,71),(12,3,69)],
        [(0,4,67),(6,2,64),(10,4,60)],
        [(0,3,62),(4,2,67),(7,3,71),(12,3,74)],
        [(0,4,69),(6,2,66),(10,3,64),(14,2,62)],
        [(0,3,64),(4,2,67),(7,3,71),(12,3,76)],
        [(0,4,72),(6,2,71),(10,4,67)],
        [(0,3,74),(4,2,71),(7,3,67),(12,3,69)],
        [(0,4,66),(6,2,63),(10,3,66),(14,2,71)],
        [(0,5,72),(7,2,76),(12,3,74)],
        [(0,4,72),(6,2,67),(10,4,64)],
        [(0,5,71),(7,2,74),(12,3,78)],
        [(0,4,75),(6,2,72),(10,3,71),(14,2,66)],
        [(0,3,64),(4,2,67),(7,3,71),(12,3,69)],
        [(0,4,67),(6,2,64),(10,4,60)],
        [(0,3,62),(4,2,67),(7,3,71),(12,3,74)],
        [(0,4,69),(6,2,66),(10,3,64),(14,2,62)],
        [(0,3,64),(4,2,67),(7,3,71),(12,3,76)],
        [(0,4,72),(6,2,71),(10,4,67)],
        [(0,3,74),(4,2,71),(7,3,67),(12,3,69)],
        [(0,4,66),(6,2,63),(10,3,66),(14,2,63)],
    ]
    start=0
    for name,length in sections:
        bass=[]; lead=[]; third=[]
        for i in range(start,start+length):
            r=roots[i]
            bass.append([(0,5,r,"bass",14),(6,2,r+7,"bounce",11),
                         (9,3,r,"bass",13),(13,3,r+12,"bounce",10)])
            lead.append(phrase(melody[i],"organ" if 12<=i<16 else "lead",13))
            # Echo is an original one-note answer in a free percussion slot.
            answer = melody[i][0][2]-12
            if i%4==3:
                third.append([(0,2,36,"kick",12),(4,1,72,"rim",10),
                              (7,2,answer,"echo",8),(12,1,72,"rim",10),
                              (15,1,60,"hat",8)])
            else:
                third.append([(0,2,36,"kick",12),(4,1,72,"rim",10),
                              (8,2,36,"kick",10),(12,1,72,"rim",10),
                              (15,1,60,"hat",8)])
        add_section(p,inst,name,start,[bass,lead,third])
        start+=length
    return p


def skyline():
    # A bright, fast melodic cartridge-era theme with distinct B-minor
    # bridge, short counter-voice arpeggios and a D-major hook.
    sections=[("First ascent",8),("Night crossing",8),("Sunrise return",8)]
    p,inst=compose("Pixel Skylines",132,50,sections,
                   {"bass":"bass_picked","lead":"lead_vibrato",
                    "bright":"lead_arcade_sparkle","arp":"pluck_crisp",
                    "rim":"drum_rim_click","hat":"drum_open_hat"})
    chords=[
        (38,62,66,69),(45,64,69,73),(47,62,66,71),(43,62,67,71),
        (38,62,66,69),(45,64,69,73),(43,62,67,71),(45,64,69,73),
        (47,62,66,71),(43,62,67,71),(38,62,66,69),(45,64,69,73),
        (47,62,66,71),(40,64,67,71),(43,62,67,71),(45,64,69,73),
        (38,62,66,69),(45,64,69,73),(47,62,66,71),(43,62,67,71),
        (38,62,66,69),(45,64,69,73),(43,62,67,71),(45,64,69,73)]
    melody=[
        [(0,2,74),(2,2,78),(4,4,81),(9,2,79),(12,4,76)],
        [(0,4,73),(5,2,76),(8,4,81),(13,3,76)],
        [(0,2,74),(2,2,78),(4,4,83),(9,2,81),(12,4,78)],
        [(0,4,79),(6,2,76),(8,4,74),(13,3,71)],
        [(0,2,74),(2,2,78),(4,4,81),(9,2,83),(12,4,86)],
        [(0,4,85),(6,2,81),(8,4,76),(13,3,73)],
        [(0,2,74),(2,2,79),(4,4,83),(9,2,81),(12,4,79)],
        [(0,4,76),(6,2,73),(8,4,69),(13,2,73)],
        [(0,6,71),(8,2,74),(10,2,78),(12,4,81)],
        [(0,4,79),(6,2,78),(8,4,74),(13,3,71)],
        [(0,6,69),(8,2,74),(10,2,78),(12,4,76)],
        [(0,4,73),(6,2,76),(8,4,81),(13,3,78)],
        [(0,2,71),(2,2,74),(4,4,78),(8,2,81),(10,2,78),(12,4,74)],
        [(0,4,76),(6,2,79),(8,4,83),(13,3,79)],
        [(0,2,74),(2,2,79),(4,4,83),(9,2,81),(12,4,79)],
        [(0,4,76),(6,2,73),(8,4,69),(13,2,73)],
        [(0,2,74),(2,2,78),(4,4,81),(9,2,79),(12,4,76)],
        [(0,4,73),(5,2,76),(8,4,81),(13,3,76)],
        [(0,2,74),(2,2,78),(4,4,83),(9,2,81),(12,4,78)],
        [(0,4,79),(6,2,76),(8,4,74),(13,3,71)],
        [(0,2,74),(2,2,78),(4,4,81),(9,2,83),(12,4,86)],
        [(0,4,85),(6,2,81),(8,4,76),(13,3,73)],
        [(0,2,74),(2,2,79),(4,4,83),(9,2,81),(12,4,79)],
        [(0,4,76),(6,2,73),(8,4,69),(13,2,73)],
    ]
    start=0
    for name,length in sections:
        bass=[];lead=[];third=[]
        for i in range(start,start+length):
            root,a,b,c=chords[i]
            bass.append([(0,2,root,"bass",13),(4,2,root+7,"bass",11),
                         (8,2,root,"bass",13),(12,2,root+12,"bass",11)])
            lead.append(phrase(melody[i],"lead" if 8<=i<16 else "bright",13))
            # Arpeggiated countervoice shares C with two short noise hits.
            if i%4==3:
                third.append([(0,2,a,"arp",10),(2,2,b,"arp",9),(4,1,72,"rim",10),
                              (6,2,c,"arp",9),(8,2,b,"arp",10),(10,2,a,"arp",9),
                              (12,1,72,"rim",10),(14,1,60,"hat",7)])
            else:
                third.append([(0,2,a,"arp",10),(2,2,b,"arp",9),(4,1,72,"rim",10),
                              (6,2,c,"arp",9),(8,2,a,"arp",10),(10,2,b,"arp",9),
                              (12,1,72,"rim",10),(14,2,c,"arp",9)])
        add_section(p,inst,name,start,[bass,lead,third])
        start+=length
    return p


def dream_piece(title, bpm, sections, bass, lower, upper):
    """Sparse two-hand score: exact owner's Organ on all three PSG voices.

    Each bass row is one (pitch, duration in sixteenth steps) or None for
    a continuation. Right-hand rows are independently timed single notes;
    lower and upper may overlap as a two-note chord. No drums or arpeggio
    pretending to be extra hardware. The original held-tail curve is kept.
    """
    p,inst=compose(title,bpm,50,sections,{"organ":"organ_xyz"})
    start=0
    for name,length in sections:
        end=start+length
        bass_lane=[[] if row is None else [(0,row[1],row[0],"organ",12)]
                   for row in bass[start:end]]
        lower_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in lower[start:end]]
        upper_lane=[[(s,n,pitch,"organ",vol) for s,n,pitch,vol in row]
                    for row in upper[start:end]]
        add_section(p,inst,name,start,[bass_lane,lower_lane,upper_lane],
                    lane_titles=("Left hand","Right hand lower","Right hand melody"))
        start=end
    return p


def moon():
    # A quiet D-minor nocturne. The melody waits for the lower harmony,
    # then often hangs over it. The bridge opens to relative major and
    # returns through a restrained A-dominant cadence.
    sections=[("Moonlight",4),("First reflection",4),("Open sky",4),("Return",4)]
    bass=[(38,16),(34,16),(43,16),(45,16),
          (38,16),(36,16),(34,16),(45,16),
          (41,16),(40,16),(43,16),(45,16),
          (38,16),(34,16),(43,16),(45,16)]
    lower=[
        [(1,15,65,10)],[(0,16,65,10)],[(1,15,58,11)],[(2,14,61,10)],
        [(0,16,65,10)],[(1,15,64,10)],[(1,15,62,10)],[(1,15,61,11)],
        [(0,16,65,10)],[(2,14,67,10)],[(0,16,58,10)],[(2,14,61,11)],
        [(1,15,65,10)],[(0,16,65,10)],[(1,15,58,10)],[(0,16,61,10)],
    ]
    upper=[
        [(4,8,69,14),(12,4,76,11)],
        [(2,9,77,13),(12,4,74,12)],
        [(4,10,72,13)],
        [(3,6,71,12),(9,6,69,13)],
        [(2,10,69,14),(12,4,74,12)],
        [(4,8,67,13),(12,4,64,11)],
        [(2,12,69,13)],
        [(4,8,64,13),(12,3,69,12)],
        [(3,13,72,14)],
        [(4,8,74,13),(12,4,71,11)],
        [(3,7,70,13),(11,5,69,12)],
        [(4,7,76,14),(12,3,73,11)],
        [(4,8,69,14),(12,4,76,11)],
        [(2,9,77,13),(12,4,74,12)],
        [(4,10,70,13)],
        [(3,8,69,13),(12,3,64,11)],
    ]
    return dream_piece("Moon Through Bars",58,sections,bass,lower,upper)


def morning():
    # E-major with a C-sharp minor turn; gentler major-seventh and
    # suspended colors, answered by descending right-hand notes.
    sections=[("Blue light",4),("Breathing",4),("Clouds part",4),("Still morning",4)]
    bass=[(40,16),(39,16),(37,16),(33,16),
          (42,16),(44,16),(45,16),(47,16),
          (37,16),(35,16),(33,16),(42,16),
          (40,16),(39,16),(33,16),(35,16)]
    lower=[
        [(0,16,56,11)],[(2,14,59,10)],[(1,15,56,10)],[(0,16,61,10)],
        [(1,15,57,11)],[(2,14,59,10)],[(1,15,61,10)],[(0,16,57,10)],
        [(0,16,56,10)],[(2,14,59,10)],[(0,16,57,10)],[(2,14,57,11)],
        [(0,16,56,11)],[(2,14,59,10)],[(1,15,61,10)],[(0,16,63,10)]
    ]
    upper=[
        [(3,8,71,13),(12,4,76,12)],
        [(4,8,78,13),(12,4,76,11)],
        [(3,10,73,13)],
        [(2,8,71,13),(11,5,69,12)],
        [(0,10,73,14),(12,4,76,11)],
        [(4,8,75,13),(12,4,71,12)],
        [(2,12,76,14)],
        [(4,7,78,13),(12,3,75,11)],
        [(2,8,80,14),(11,5,76,12)],
        [(4,8,78,13),(12,4,75,11)],
        [(2,10,76,14)],
        [(4,8,73,13),(12,4,69,12)],
        [(3,8,71,13),(12,4,76,12)],
        [(4,8,78,13),(12,4,76,11)],
        [(2,10,73,13)],
        [(4,7,71,13),(12,3,66,11)],
    ]
    return dream_piece("Quiet Blue Morning",66,sections,bass,lower,upper)


def weightless():
    # A Dorian meditation. Bass notes last two bars, and the sparse
    # right hand drifts in and out above the soft held Organ tail.
    sections=[("Suspended",4),("Drifting",4),("Far light",4),("Weightless return",4)]
    bass=[(45,32),None,(38,32),None,
          (45,32),None,(43,32),None,
          (40,32),None,(38,32),None,
          (45,32),None,(40,32),None]
    lower=[
        [(2,30,60,10)],[],[(1,31,66,10)],[],
        [(1,31,55,10)],[],[(3,29,59,10)],[],
        [(2,30,59,10)],[],[(1,31,66,10)],[],
        [(2,30,60,10)],[],[(1,31,59,10)],[]
    ]
    upper=[
        [(6,18,64,13)],
        [(12,4,69,12)],
        [(5,16,69,13)],
        [(8,6,71,12)],
        [(6,14,72,14)],
        [(6,8,69,12)],
        [(4,20,74,13)],
        [(12,4,71,12)],
        [(3,23,67,13)],
        [(12,4,64,11)],
        [(4,16,69,13)],
        [(8,8,66,12)],
        [(6,18,64,13)],
        [(12,4,69,12)],
        [(5,15,67,13)],
        [(6,9,64,11)],
    ]
    return dream_piece("Weightless Corridor",54,sections,bass,lower,upper)


TRACKS = {
    "after_hours_window": (jazz, "Jazz / lounge", "Original 24-bar lounge melody, walking bass, reed and brass bridge, sparse brush & comp."),
    "cellblock_shuffle": (blues, "Blues / shuffle", "Original two-chorus 12-bar G blues, boogie bass, bent-note lead and rim backbeat."),
    "last_train_hop": (swing_dance, "Swing / dance band", "Original upbeat F-major horn riff, two-beat and walking bass, syncopated comp and stop-time break."),
    "keys_after_curfew": (curfew, "8-bit gameplay / dub pulse", "Original minor-key hook, resonant bass pulse, sparse PSG drums and organ bridge."),
    "pixel_skylines": (skyline, "Classic chiptune / adventure", "Original bright melodic adventure theme with arpeggiated countervoice and B-minor bridge."),
    "moon_through_bars": (moon, "Dream organ / nocturne", "Original D-minor nocturne, sustained bass and sparse overlapping right-hand notes; exact supplied Organ_xyz."),
    "quiet_blue_morning": (morning, "Dream organ / warm", "Original E-major and C-sharp minor reflection with slow two-hand chord movement; exact supplied Organ_xyz."),
    "weightless_corridor": (weightless, "Dream organ / ambient", "Original A-Dorian meditation, two-bar bass pedal and drifting right-hand melody; exact supplied Organ_xyz."),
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
