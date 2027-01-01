"""Fresh original PSG compositions, 2027-01-02.

Every event is a single hardware tone/noise voice; no hidden backing tracks.
Steps are sixteenths; per-tick curves run on the 50 Hz software envelope.
"""
from project import Project, Clip, Note


def instrument(volume, pitch=None, *, loop=None, pitch_loop=None, noise=None, tone=True):
    data = {"tone":tone,"noise":noise is not None,"noise_period":noise or 1,
            "decay":0,"sustain":15,"volume_curve":volume}
    if pitch is not None:
        data["period_curve"]=pitch
    if loop is not None:
        data["volume_loop_start"]=loop
    if pitch_loop is not None:
        data["period_loop_start"]=pitch_loop
    return data


def arrangement(title, bpm, sounds, sections, lanes, titles, swing=50):
    p=Project(title=title,bpm=bpm,swing=swing,bars=sum(n for _,n in sections),
              loop_start=0,loop_end=sum(n for _,n in sections),instruments=sounds)
    start=0
    for name,length in sections:
        for ch,bars in enumerate(lanes):
            notes=[Note(i*16+s,d,pitch,patch,vol)
                   for i,events in enumerate(bars[start:start+length])
                   for s,d,pitch,patch,vol in events]
            p.add_clip(Clip(ch,start,length,f"{name} / {titles[ch]}",notes))
        start+=length
    return p.validate()


def voice_phrase(row,patch,level=13):
    return [(s,d,p,patch,max(1,level-(i%3==2))) for i,(s,d,p) in enumerate(row)]


def voltage_bloom():
    """Euphoric 160 BPM hard dance: big tonal kick, reverse bass, singing hook.

    F# minor. The staccato F#–A–C# ascent catches on the high E,
    then a longer downward answer. Quarter-note kick + rising bass
    share A; B is the hook, C alternates percussion and a tonal reply.
    """
    sections=[("Ignition",4),("First drop",8),("Air break",4),("Final drop",8)]
    sounds={
        "Kick: Voltage":instrument([15,15,14,13,11,9,6,3,0],
                                   [-1480,-1120,-640,-270,0,180,180,180]),
        "Reverse bass":instrument([3,5,8,11,13,14,13,10,5,0],[-45,-25,0]),
        "Lead: Voltage":instrument([15,15,13,12,12,13,12,11,12,12],
                                  [-10,-5,0,0,2,0,-2,0],loop=4,pitch_loop=4),
        "Glass reply":instrument([14,11,8,6,5,4,3,2,0],[-3,0]),
        "Riser":instrument([4,5,7,9,10,11,12,13,14,15],[-12,-8,-4,0]),
        "Hat: Short":instrument([13,9,5,1,0],noise=2,tone=False),
        "Clap: Voltage":instrument([15,7,12,8,4,1,0],noise=9,tone=False),
        "Break bass":instrument([11,12,12,11,10,10],[-35,0]),
    }
    # F#m–D–A–E | F#m–D–A–E | Bm–D–E–C#7;
    # contrast D–A–Bm–C#7 | reprise
    roots=[42,38,45,40,42,38,45,40,47,38,40,37,
           38,45,47,37,42,38,45,40,47,38,40,37]
    q=[(0,2,78),(3,2,81),(6,2,85),(8,3,88),(12,2,85),(14,2,81)]
    a=[(0,4,78),(4,2,76),(7,1,78),(8,5,81),(14,2,76)]
    lift=[(0,2,76),(3,2,81),(6,2,83),(8,3,85),(12,2,83),(14,2,81)]
    turn=[(0,5,80),(6,2,83),(8,4,80),(13,2,76)]
    q2=[(0,2,78),(3,2,81),(6,2,85),(8,3,90),(12,2,88),(14,2,85)]
    m=[
        [(0,3,73),(4,3,78),(8,4,81),(14,2,85)],
        [(0,5,81),(8,3,78),(12,2,76)],
        [(0,3,76),(4,3,81),(8,4,83),(14,2,85)],
        [(0,6,80),(8,3,83),(12,3,76)],
        q,a,lift,turn,
        [(0,2,83),(3,2,86),(6,2,90),(8,3,93),(12,2,90),(14,2,86)],
        [(0,4,85),(4,2,81),(7,1,78),(8,5,81),(14,2,78)],
        [(0,2,80),(3,2,83),(6,2,88),(8,4,86),(13,3,83)],
        [(0,4,85),(4,2,89),(7,1,85),(8,4,83),(12,3,77)],
        # Wide space: no regular kick, two sustained replies to the hook.
        [(0,6,78),(7,1,76),(8,6,81)],
        [(0,6,85),(7,1,83),(8,6,81)],
        [(0,4,78),(5,3,83),(9,7,86)],
        [(0,4,85),(4,3,83),(8,3,80),(12,4,77)],
        q2,a,lift,turn,
        [(0,2,83),(3,2,86),(6,2,90),(8,3,93),(12,2,90),(14,2,86)],
        [(0,4,85),(4,2,81),(7,1,78),(8,5,81),(14,2,78)],
        [(0,2,80),(3,2,83),(6,2,88),(8,3,92),(12,2,90),(14,2,88)],
        [(0,4,85),(4,2,89),(7,1,85),(8,5,80),(14,2,73)],
    ]
    harmony=[69,66,73,71,69,66,73,71,74,69,71,68,
             66,73,74,68,69,66,73,71,74,69,71,68]
    low=[]; lead=[]; top=[]
    for i,(root,h) in enumerate(zip(roots,harmony)):
        lead_row=voice_phrase(m[i],"Lead: Voltage",14 if i>=4 and not 12<=i<16 else 12)
        if i==15:
            s,d,pitch,_,_=lead_row[-1]
            lead_row[-1]=(s,d,pitch,"Riser",14)
        lead.append(lead_row)
        if i<2:
            low.append([(0,2,36,"Kick: Voltage",15),(2,2,root,"Reverse bass",14),
                        (8,2,36,"Kick: Voltage",15),(10,2,root,"Reverse bass",13)])
            top.append([(4,3,h,"Glass reply",10),(12,1,60,"Clap: Voltage",11),
                        (14,2,h+7,"Glass reply",9)])
        elif 12<=i<16:
            if i==15:
                low.append([(0,4,root,"Break bass",12),(4,2,36,"Kick: Voltage",12),
                            (8,2,36,"Kick: Voltage",14),(12,2,36,"Kick: Voltage",15),
                            (14,2,root,"Reverse bass",14)])
                top.append([(0,4,h,"Glass reply",10),(6,2,60,"Clap: Voltage",9),
                            (10,2,60,"Hat: Short",10),(12,1,60,"Clap: Voltage",12),
                            (14,2,60,"Hat: Short",12)])
            else:
                low.append([(0,8,root,"Break bass",12),(8,7,root+12,"Break bass",10)])
                top.append([(0,6,h,"Glass reply",11),(8,6,h+7,"Glass reply",10)])
        else:
            row=[]
            for beat in range(4):
                s=beat*4
                # Pitched tail follows the chord, not a second bass voice.
                pitch=root+(12 if beat==3 and i in (7,11,19,23) else 0)
                row.extend([(s,2,36,"Kick: Voltage",15),(s+2,2,pitch,"Reverse bass",14)])
            low.append(row)
            # Single noise voice; C makes harmonic stabs between hats/claps.
            top.append([(0,1,60,"Hat: Short",8),(2,2,h,"Glass reply",11),
                        (4,1,60,"Clap: Voltage",12),(6,1,60,"Hat: Short",9),
                        (8,1,60,"Hat: Short",8),(10,2,h+7,"Glass reply",10),
                        (12,1,60,"Clap: Voltage",12),(14,1,60,"Hat: Short",9),
                        (15,1,h+12,"Glass reply",8)] if i%4==3 else
                       [(0,1,60,"Hat: Short",8),(2,2,h,"Glass reply",10),
                        (4,1,60,"Clap: Voltage",12),(6,2,60,"Hat: Short",9),
                        (8,1,60,"Hat: Short",8),(10,2,h+7,"Glass reply",10),
                        (12,1,60,"Clap: Voltage",12),(14,2,60,"Hat: Short",9)])
    return arrangement("Voltage Bloom",160,sounds,sections,[low,lead,top],
                       ("Pitch kick & reverse bass","Euphoric hook","Clap, hats & harmonic replies"))


def servo_riot():
    """Dark rawstyle / industrial hard dance. A terse C-minor tritone hook.

    Pitched kick punches alternate with a gritty pulsed tail; off-grid
    accents in the second drop are deliberate kick edits, not extra voices.
    The middle interlude uses a half-time siren against exposed bass.
    """
    sections=[("Lock in",4),("Raw drop",8),("Siren break",4),("Kick switch",8)]
    sounds={
        "Kick: Servo":instrument([15,12,15,14,13,12,10,7,3,0],
                                 [-1540,-1240,-710,-300,0,85,85,85]),
        "Kick: Metal":instrument([15,15,13,15,11,7,3,0],
                                 [-1540,-1000,-490,-160,80,360,360]),
        "Gated tail":instrument([15,13,13,11,13,12,10],[-80,30,-15,0]),
        "Servo rasp":instrument([15,12,13,10,13,11,10,12],
                                 [-20,9,-11,0,9,-9,4,-4],loop=3,pitch_loop=4),
        "Clean warning":instrument([14,12,11,11,10,10],[-5,0]),
        "Siren":instrument([10,11,12,13,13,12,11,11],
                           [-24,-12,0,5,10,5,0,-5,-10],loop=3,pitch_loop=3),
        "Metal click":instrument([15,8,2,0],noise=3,tone=False),
        "Steel snare":instrument([15,10,14,8,5,2,0],noise=12,tone=False),
        "Low stab":instrument([14,12,8,4,0],[-8,0]),
        "Sub drone":instrument([13,12,11,12,11,10],[-30,0]),
    }
    # C minor with the Db/Gb pressure notes; Ab and G7 provide release.
    roots=[36,36,32,31,36,37,32,31,36,36,41,31,
           36,32,41,31,36,37,32,31,36,36,41,31]
    q=[(0,2,72),(3,1,72),(4,2,78),(7,1,75),(8,3,73),(12,3,72)]
    a=[(0,2,73),(3,1,73),(4,2,80),(7,1,78),(8,3,75),(12,2,73),(15,1,72)]
    c=[(0,3,75),(4,1,75),(6,2,72),(9,2,68),(12,3,70)]
    t=[(0,3,71),(4,1,74),(6,2,77),(9,2,74),(12,3,67)]
    qlow=[(0,2,60),(3,1,60),(4,2,66),(7,1,63),(8,3,61),(12,3,60)]
    riff=[
        qlow, [(0,2,60),(3,1,60),(4,2,66),(7,1,63),(8,4,61),(13,2,60)],
        [(0,4,68),(5,2,63),(8,3,66),(12,3,63)],
        [(0,2,67),(3,1,67),(4,2,71),(7,1,74),(8,3,77),(12,3,71)],
        q,a,c,t,
        q,[(0,2,72),(3,1,72),(4,2,81),(7,1,78),(8,3,76),(12,3,75)],
        [(0,3,77),(4,1,77),(6,2,75),(9,2,72),(12,3,68)],
        [(0,3,79),(4,1,77),(6,2,74),(9,2,71),(12,2,67),(14,2,71)],
        # In the break, the tritone stretches to a siren; answer is clearer.
        [(0,6,66),(8,6,63),(15,1,61)],
        [(0,6,68),(8,4,72),(13,3,75)],
        [(0,7,77),(8,5,72),(14,2,68)],
        [(0,4,71),(4,3,74),(8,3,77),(12,2,79),(14,2,71)],
        q,a,c,t,
        [(0,2,72),(3,1,72),(4,2,78),(7,1,75),(8,3,85),(12,3,84)],
        [(0,2,84),(3,1,82),(4,2,81),(7,1,78),(8,3,76),(12,3,75)],
        [(0,3,77),(4,1,77),(6,2,80),(9,2,75),(12,3,72)],
        [(0,3,71),(4,1,74),(6,2,77),(9,2,74),(12,2,67),(14,2,71)]
    ]
    harmony=[60,60,56,59,60,61,56,59,60,60,65,59,
             60,56,65,59,60,61,56,59,60,60,65,59]
    lows=[];leads=[];tops=[]
    for i,(r,h) in enumerate(zip(roots,harmony)):
        patch="Clean warning" if i<2 else "Siren" if 12<=i<15 else "Servo rasp"
        leads.append(voice_phrase(riff[i],patch,14 if 4<=i<12 or i>=16 else 12))
        if i<2:
            lows.append([(0,3,36,"Kick: Servo",15),(3,3,r,"Gated tail",12),
                         (8,3,36,"Kick: Servo",15),(11,3,r,"Gated tail",12)])
            tops.append([(2,1,60,"Metal click",9),(4,2,h,"Low stab",11),
                         (8,1,60,"Steel snare",12),(12,2,h+6,"Low stab",10)])
            continue
        if 12<=i<15:
            lows.append([(0,8,r,"Sub drone",13),(8,7,r,"Sub drone",11)])
            tops.append([(2,2,h,"Low stab",11),(8,2,60,"Steel snare",12),
                         (12,2,h+7,"Low stab",10)])
            continue
        if i==15:
            lows.append([(0,3,r,"Sub drone",12),(4,2,36,"Kick: Servo",12),
                         (8,2,36,"Kick: Servo",14),(12,2,36,"Kick: Metal",15),
                         (14,2,36,"Kick: Metal",15)])
            tops.append([(4,1,60,"Steel snare",11),(8,1,60,"Steel snare",12),
                         (10,1,60,"Metal click",10),(12,1,60,"Steel snare",12),
                         (14,1,60,"Steel snare",12),(15,1,60,"Metal click",10)])
            continue
        # The second drop alternates four-on-floor and syncopated kick
        # groupings (3+3+2+4+4 or 4+4+3+2+3) for a raw, gated groove.
        starts=(0,4,8,12)
        if i in (7,11,16,18,20,22):
            starts=(0,3,6,8,12)
        if i in (17,19,21,23):
            starts=(0,4,8,11,13)
        low=[]
        for j,(s,end) in enumerate(zip(starts,(*starts[1:],16))):
            gap=end-s
            length=min(2,gap)
            kick="Kick: Metal" if i>=16 and (j==2 or j==len(starts)-1) else "Kick: Servo"
            low.append((s,length,36,kick,15))
            if gap>length:
                pitch=r+12 if (j==len(starts)-1 and i in (7,11,19,23)) else r
                low.append((s+length,gap-length,pitch,"Gated tail",14))
        lows.append(low)
        # One noise source, more sparse than the Voltage Bloom hats; two
        # chromatic jabs act as the distorted lead's low-register answer.
        tops.append([(0,1,60,"Metal click",9),(2,2,h,"Low stab",11),
                     (4,1,60,"Steel snare",13),(6,1,60,"Metal click",9),
                     (8,1,60,"Metal click",8),(10,2,h+6 if i%2==0 else h+7,"Low stab",11),
                     (12,1,60,"Steel snare",13),(14,1,60,"Metal click",10),
                     (15,1,h+12,"Low stab",10)] if i>=16 else
                    [(0,1,60,"Metal click",9),(3,1,h,"Low stab",11),
                     (4,1,60,"Steel snare",13),(7,1,60,"Metal click",9),
                     (8,1,60,"Metal click",8),(10,2,h+7,"Low stab",10),
                     (12,1,60,"Steel snare",13),(14,1,60,"Metal click",10)])
    return arrangement("Servo Riot",174,sounds,sections,[lows,leads,tops],
                       ("Gated kick & bass tail","Siren & raw hook","Metal percussion & stabs"))
