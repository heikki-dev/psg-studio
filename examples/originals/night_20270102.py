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


def neon_pinball():
    """192 BPM, bright major-key happy-hardcore, like a pinball rally.

    Two answered fragments form the hook. A's very short kick leaves
    room for a skipping bass; B and C trade a high and low call.
    A broken-beat relay and a half-time singalong vary the pulse.
    """
    sections=[("Launch",4),("Fast rally",8),("Broken relay",4),
              ("Singalong",4),("Last rally",4)]
    sounds={
        "Kick: Pinball":instrument([15,15,12,10,7,4,0],
                                   [-1480,-940,-440,0,180,180]),
        "Bounce: Pinball":instrument([15,13,11,9,7,4,0],[-100,-30,0]),
        "Glint":instrument([15,11,15,12,11,13,11,12],
                           [-6,0,3,-2,0,2,0,-1],loop=3,pitch_loop=4),
        "Soft sing":instrument([14,14,12,12,11,11,12,11],[-3,0,1,0,-1,0],
                               loop=3,pitch_loop=2),
        "Spark echo":instrument([15,11,7,4,0],[-5,0]),
        "Lift bass":instrument([13,12,11,10,10],[-35,0]),
        "Tick hat":instrument([13,7,3,0],noise=2,tone=False),
        "Pop snare":instrument([15,9,14,7,3,0],noise=7,tone=False),
    }
    # A–F#m–D–E | A–F#m–D–E | Bm–C#m–D–E;
    # bridge F#m–D–A–E, A–Bm–D–E. Resolve on returning A.
    roots=[45,42,38,40,45,42,38,40,47,49,38,40,
           42,38,45,40,45,47,38,40,45,42,38,40]
    # The rhythmic motif is 2+3+3+2+2+4, with a bright A–C#–E leap
    # and spaces in the first half of each bar for the answering voice.
    q=[(0,2,81),(2,2,85),(5,2,88),(8,2,83),(10,2,85),(12,3,81)]
    a=[(0,2,78),(2,2,80),(5,2,81),(8,2,85),(10,2,83),(12,3,76)]
    d=[(0,2,78),(2,2,81),(5,2,86),(8,2,85),(10,2,81),(12,3,78)]
    e=[(0,3,80),(4,2,83),(7,1,85),(8,2,83),(10,2,80),(12,3,76)]
    melody=[
        # Introduce the hook at once, with a lower shared-register answer.
        q,a,d,e,
        q,a,d,e,
        [(0,2,83),(2,2,86),(5,2,90),(8,2,85),(10,2,86),(12,3,83)],
        [(0,2,80),(2,2,85),(5,2,88),(8,2,86),(10,2,85),(12,3,80)],
        [(0,2,81),(2,2,86),(5,2,90),(8,2,88),(10,2,86),(12,3,81)],
        [(0,3,83),(4,2,88),(7,1,85),(8,2,83),(10,2,80),(12,3,76)],
        # Broken relay: deliberately sparse call, C speaks in the gaps.
        [(0,2,78),(3,2,81),(8,2,85),(11,2,81)],
        [(0,2,78),(3,2,81),(8,2,86),(11,2,85)],
        [(0,2,81),(3,2,85),(8,2,88),(11,2,85)],
        [(0,2,80),(3,2,83),(8,2,85),(11,2,80)],
        # Singalong: longer notes, contained tessitura, a real contrast.
        [(0,6,81),(7,1,83),(8,6,85),(14,2,81)],
        [(0,6,83),(7,1,85),(8,6,86),(14,2,83)],
        [(0,6,81),(7,1,83),(8,6,90),(14,2,86)],
        [(0,4,88),(4,3,85),(8,3,83),(12,3,80)],
        q,a,
        [(0,2,78),(2,2,81),(5,2,90),(8,2,88),(10,2,86),(12,3,81)],
        [(0,3,80),(4,2,83),(7,1,85),(8,2,88),(10,2,85),(12,2,83),(14,2,80)],
    ]
    reply=[69,66,74,71,69,66,74,71,71,73,74,71,
           66,74,69,71,69,71,74,71,69,66,74,71]
    lo=[];hi=[];rh=[]
    thirds=[4,3,4,3,4,3,4,3,3,3,4,3,3,4,4,3,4,3,4,3,4,3,4,3]
    for i,(r,h,third) in enumerate(zip(roots,reply,thirds)):
        hi.append(voice_phrase(melody[i],"Soft sing" if 16<=i<20 else "Glint",
                               12 if 16<=i<20 else 14))
        if i<4:
            # From the opening, quarter-pulse movement, but less busy.
            lo.append([(0,2,36,"Kick: Pinball",14),(2,2,r,"Bounce: Pinball",13),
                       (6,2,r+7,"Bounce: Pinball",12),(8,2,36,"Kick: Pinball",14),
                       (10,2,r,"Bounce: Pinball",13),(14,2,r+12,"Bounce: Pinball",12)])
            rh.append([(4,2,h,"Spark echo",11),(7,1,60,"Tick hat",9),
                       (12,1,60,"Pop snare",11),(14,2,h+third,"Spark echo",10)])
        elif 12<=i<16:
            lo.append([(0,2,36,"Kick: Pinball",15),(2,2,r,"Bounce: Pinball",14),
                       (4,2,r+7,"Bounce: Pinball",12),(6,2,36,"Kick: Pinball",15),
                       (8,2,r,"Bounce: Pinball",13),(10,2,36,"Kick: Pinball",15),
                       (12,2,r+12,"Bounce: Pinball",14),(15,1,r,"Bounce: Pinball",12)])
            rh.append([(2,1,60,"Tick hat",10),(5,2,h+7,"Spark echo",12),
                       (7,1,60,"Pop snare",11),(10,1,60,"Tick hat",10),
                       (13,2,h+third,"Spark echo",12),(15,1,60,"Pop snare",12)])
        elif 16<=i<20:
            lo.append([(0,6,r,"Lift bass",12),(6,2,36,"Kick: Pinball",13),
                       (8,6,r+7,"Lift bass",12),(14,2,36,"Kick: Pinball",14)])
            rh.append([(0,6,h+7,"Soft sing",10),(6,1,60,"Tick hat",8),
                       (8,4,h+third,"Soft sing",10),(12,1,60,"Pop snare",10),
                       (14,2,h+7,"Spark echo",10)])
        else:
            low=[]
            for beat in range(4):
                s=beat*4
                pitch=r+((7 if beat==1 else 12) if (beat in (1,3) and i%2==1) else 0)
                low.extend([(s,2,36,"Kick: Pinball",15),
                            (s+2,1,pitch,"Bounce: Pinball",14)])
                # A tiny bass skip, occasionally to the fifth approaching
                # the next kick. No continuous pitch glide through gaps.
                if beat in (1,3):
                    low.append((s+3,1,r+7,"Bounce: Pinball",11))
            lo.append(low)
            rh.append([(1,1,60,"Tick hat",9),(3,1,h,"Spark echo",11),
                       (4,1,60,"Pop snare",12),(7,1,h+7,"Spark echo",11),
                       (9,1,60,"Tick hat",9),(11,1,h+third,"Spark echo",11),
                       (12,1,60,"Pop snare",12),(14,2,h+7,"Spark echo",11)])
    return arrangement("Neon Pinball",192,sounds,sections,[lo,hi,rh],
                       ("Bouncy kick & bass","High chip hook","Relay replies & percussion"))


def fractal_relay():
    """Five-bar harmonic phrases, five-step bass orbit, split-register hook.

    D Dorian with a suspended dominant at the seam. The bass orbit is
    continuous across the 4/4 bar lines (80 steps = sixteen pulses);
    melodic B/C fragments converse while the accent travels. In the
    aperture, two independently tuned square waves create audible
    beating; no simulated fourth voice or post-processing.
    """
    sections=[("Seed signal",5),("Orbit",5),("Aperture",5),("Reassembly",5)]
    sounds={
        "Orbit pulse":instrument([15,12,10,8,7,5,4,0],[-60,-20,0]),
        "Orbit accent":instrument([15,15,12,10,8,7,5,0],[-135,-50,0]),
        "Gravity":instrument([9,11,13,13,12,11,10],[14,6,0]),
        "Prism":instrument([6,10,14,15,13,12,10,9,8,7,6,4,0],
                           [12,7,2,0,-2,0]),
        "Relay":instrument([15,12,10,8,6,4,2,0],[-4,0]),
        "Tidal wire":instrument([5,7,9,10,12,12,11,10,9,8,9,10],
                                [0,2,4,6,4,2,0,-2,-4,-2],loop=6,pitch_loop=2),
        "Beating twin":instrument([5,8,10,11,10,9,8,9,10,9],
                                  [5],loop=5),
        "Carbon tick":instrument([12,7,3,0],noise=3,tone=False),
        "Data burst":instrument([9,14,8,3,0],noise=17,tone=False),
    }
    # Repeated five-bar arc rather than a conventional four-bar progression.
    roots=[38,43,41,45,38, 38,43,41,45,38, 47,45,41,43,45, 38,43,41,45,45]
    # B opens the D–F–A question, C answers with the raised sixth B.
    q=[(0,3,74),(4,2,77),(7,3,81),(13,2,76)]
    g=[(0,3,74),(4,2,79),(7,3,83),(13,2,81)]
    f=[(0,3,72),(4,2,77),(7,3,81),(13,2,79)]
    a=[(0,3,76),(4,2,79),(7,3,84),(13,2,79)]
    end=[(0,4,77),(6,2,76),(8,7,74)]
    melody=[q,g,f,a,end, q,g,f,a,end,
            [(0,10,78),(12,4,76)],
            [(0,8,76),(10,6,79)],
            [(0,9,77),(10,6,72)],
            [(0,8,79),(10,6,74)],
            [(0,6,76),(7,4,79),(12,4,81)],
            q,g,[(0,3,77),(4,2,81),(7,3,84),(13,2,83)],
            [(0,3,76),(4,2,79),(7,3,88),(13,2,84)],
            [(0,4,83),(5,3,81),(9,3,79),(13,3,76)]]
    replies=[(83,79),(81,76),(79,76),(83,77),(81,76)]
    low=[]; lead=[]; third=[]
    for i,r in enumerate(roots):
        if 10<=i<15:
            low.append([(0,14,r,"Gravity",12),(14,2,r+7,"Orbit pulse",10)])
            lead.append(voice_phrase(melody[i],"Tidal wire",13))
            # Same note close to B's frequency, with controlled detuning.
            # The 5-period difference at MIDI 72–81 gives a few Hz beating.
            third.append([(0,melody[i][0][1],melody[i][0][2],"Beating twin",11),
                          (melody[i][0][1],1,60,"Carbon tick",8),
                          (14,2,60,"Data burst",8)])
            continue
        row=[]
        for s in range(16):
            pos=(i%5)*16+s
            if pos%5==0:
                pulse=pos//5
                patch="Orbit accent" if pulse%7==0 else "Orbit pulse"
                pitch=r+(7 if pulse%4==2 else 12 if pulse%4==3 else 0)
                # Full duration crosses a bar line where appropriate;
                # no pulse crosses the five-bar phrase boundary.
                # First orbit is heard as a bare signal; the second
                # brings the accents forward without resetting the phase.
                level=(11 if pulse%7==0 else 9) if i<5 else (14 if pulse%7==0 else 12)
                row.append((s,3,pitch,patch,level))
        low.append(row)
        if i<5 and i%5!=4:
            # Hand the middle melodic note to C on the first statement.
            lead.append(voice_phrase([e for e in melody[i] if e[0]!=7],"Prism",13))
        else:
            row=voice_phrase(melody[i],"Prism",13)
            if i==19:
                row[-1]=(13,3,76,"Gravity",12)
            lead.append(row)
        h,k=replies[i%5]
        if i%5==4:
            third.append([(3,2,h,"Relay",11),(7,1,60,"Carbon tick",9),
                          (11,3,k,"Relay",12),(15,1,60,"Data burst",9)])
        elif i<5:
            third.append([(3,1,60,"Carbon tick",8),(7,3,melody[i][2][2],"Relay",14),
                          (10,3,h,"Relay",10),(15,1,60,"Data burst",7)])
        else:
            # First reply between the question fragments; second answer
            # carries through the otherwise empty step 10–12 gap.
            third.append([(3,1,60,"Carbon tick",8),(6,1,k,"Relay",10),
                          (10,3,h,"Relay",12),(15,1,60,"Data burst",9)])
    return arrangement("Fractal Relay",120,sounds,sections,[low,lead,third],
                       ("Five-step bass orbit","Prism signal","Relay & detuned twin"))


def memory_of_rain():
    """Atmospheric post-AI miniature: a distant signal learns to sing.

    B minor / D major, with Lydian G-major color. A deliberately long
    pedal, a question with a staggered delayed answer, and little
    particles of tone/noise form a sparse electronic landscape.
    The melodic line turns from short encrypted fragments into
    sustained, almost vocal notes. All the echoes are actual notes.
    """
    sections=[("Cold boot",4),("First memory",4),("Sky opens",4),("Last transmission",4)]
    sounds={
        "Breathing floor":instrument([3,5,7,9,10,11,12,12,11,10,9,10,11,12],
                                     [18,9,4,0],loop=6),
        "Soft gravity":instrument([9,11,12,12,11,10,9,8,7,6,6]),
        "Human signal":instrument([2,4,6,9,12,14,15,14,13,12,12,11,12,13],
                                  [18,12,6,3,0,-1,0,1,0],loop=8,pitch_loop=4),
        "Signal fragment":instrument([15,12,10,8,6,5,4,3,2,1,0],
                                     [-12,-6,-2,0]),
        "Delayed memory":instrument([10,8,6,5,4,3,2,1,0],[5,2,0]),
        "Rain particle":instrument([12,10,7,4,1,0],
                                   [-35,-12,6,22,32],noise=6,tone=True),
        "Rain air":instrument([2,4,6,5,4,3,2,1,0],noise=24,tone=False),
        "Open sky":instrument([1,3,5,7,9,11,12,13,12,11,10,11],
                              [4,2,0,-1,0],loop=7,pitch_loop=2),
    }
    # Bm(add9), Gmaj7(#11), D/A, A/E, reprise with a darker ending.
    roots=[47,43,45,40,47,43,45,40,40,42,38,43,47,43,45,42]
    q=[(1,5,71),(7,2,73),(10,6,78)]
    a=[(0,6,76),(7,2,74),(10,5,69)]
    r=[(1,5,74),(7,2,76),(10,6,81)]
    t=[(0,4,78),(5,5,76),(11,4,73)]
    melody=[
        # Distant incomplete statements: the final note passes to C.
        [(1,3,71),(7,2,73)],
        [(0,3,76),(7,2,74)],
        [(1,3,74),(7,2,76)],
        [(0,3,78),(5,2,76)],
        q,a,r,t,
        # Longer breaths: two voices really overlap as open intervals.
        [(0,8,79),(9,6,76)],
        [(0,6,78),(7,3,76),(11,5,73)],
        [(0,8,81),(9,6,78)],
        [(0,7,83),(8,4,81),(13,3,76)],
        q,a,[(1,5,74),(7,2,76),(10,6,83)],
        [(0,5,81),(6,3,78),(10,6,70)],
    ]
    reply=[(78,73),(69,74),(81,76),(73,76)]
    lo=[];hi=[];rh=[]
    for i,root in enumerate(roots):
        if i<4:
            lo.append([(0,14,root,"Breathing floor",11)])
            hi.append(voice_phrase(melody[i],"Signal fragment",13))
            h,k=reply[i]
            rh.append([(4,2,k,"Delayed memory",10),
                       (9,1,85,"Rain particle",9),(10,3,h,"Signal fragment",12),
                       (13,2,h,"Delayed memory",8),(15,1,60,"Rain air",8)])
        elif 8<=i<12:
            lo.append([(0,8,root,"Soft gravity",12),(8,8,root+7,"Breathing floor",11)])
            hi.append(voice_phrase(melody[i],"Human signal",14))
            # Slow lower counter-line in contrary motion, not unison detuning.
            inner=[(67,71),(66,69),(66,69),(71,67)][i-8]
            rh.append([(0,7,inner[0],"Open sky",12),(7,1,60,"Rain air",9),
                       (8,6,inner[1],"Open sky",11),(14,2,84,"Rain particle",9)])
        else:
            lo.append([(0,12,root,"Breathing floor",12),
                       (12,4,root+7,"Soft gravity",10)])
            hi.append(voice_phrase(melody[i],"Human signal",14))
            # One musical memory decays at each of two staggered times.
            # The new response appears underneath notes 2/3 of the call.
            note=melody[i][0][2]
            rh.append([(4,2,note,"Delayed memory",10),
                       (8,2,note-12,"Delayed memory",8),
                       (11,1,84+(i%3),"Rain particle",10),
                       (13,2,reply[i%4][1],"Delayed memory",10),
                       (15,1,60,"Rain air",8)])
    return arrangement("Memory of Rain",90,sounds,sections,[lo,hi,rh],
                       ("Breathing low pedal","Recovering melody","Scattered memories"))


def six_green_lights():
    """Original puzzle-boss tension, built around a nine-beat circuit.

    100 BPM gives a 600 ms beat, matching the conceptual rate of
    Prisoner's AI lamp animation. Each nine-beat phrase has five
    searching beats, a two-beat harmonic opening and two beats of
    tightening tension. This is an audition, not a game timing cue.
    The two 9-bar sections each contain four complete circuit phrases.
    """
    sections=[("Search circuit",9),("Pressure circuit",9)]
    sounds={
        "Core pulse":instrument([15,12,10,9,7,5,4,0],[-100,-30,0]),
        "Core accent":instrument([15,15,12,10,9,7,5,3,0],[-220,-80,-20,0]),
        "Low magnetic hold":instrument([10,12,13,12,11,10,10],[12,0]),
        "Signal cold":instrument([15,15,12,11,10,9,8,7,6,6],[-7,-2,0]),
        "Signal open":instrument([3,5,8,12,14,14,12,12,11,11],
                                 [5,2,0,-1,0]),
        "Signal urgent":instrument([15,12,14,12,11,10,11,10],
                                   [-9,-3,0,1,0,-1,0]),
        "Counter tone":instrument([12,10,8,6,5,3,1,0],[-4,0]),
        "Open chord":instrument([4,7,10,12,12,11,10,10],[0,2,0]),
        "Relay click":instrument([13,8,3,0],noise=3,tone=False),
        "Breaker hiss":instrument([10,13,8,5,2,0],noise=15,tone=False),
    }
    # The 9-beat phrase is not forced into 4/4: beat 5 opens the
    # A-major window after a tense E-minor/F cluster; B7 closes it.
    roots=[40,40,36,36,41,45,45,47,47]
    # Original E–G–F–Bb–A question, C#–E release and D#–F# turn.
    questions=[
        [(0,3,64),(4,2,67),(8,3,65),(12,2,70),(16,3,69)],
        [(0,3,64),(4,2,67),(8,3,65),(12,2,70),(16,3,69)],
        [(0,4,64),(6,2,67),(9,3,65),(13,3,70),(17,3,69)],
        [(0,3,67),(4,2,72),(8,3,71),(12,2,70),(16,3,65)],
        [(0,3,64),(4,2,67),(8,3,65),(12,2,70),(16,3,69)],
        [(0,3,76),(4,2,79),(8,3,77),(12,2,82),(16,3,81)],
        [(0,4,64),(6,2,67),(9,3,65),(13,3,70),(17,3,69)],
        [(0,3,76),(4,2,79),(8,3,77),(12,2,82),(16,3,81)],
    ]
    open_notes=[[(20,4,73),(24,4,76)],[(20,8,73)],
                [(20,4,69),(24,4,73)],[(20,4,73),(24,4,79)],
                [(20,4,73),(24,4,76)],[(20,4,85),(24,4,76)],
                [(20,8,76)],[(20,4,73),(24,4,81)]]
    turns=[[(28,3,75),(32,4,78)],[(28,3,78),(32,4,75)],
           [(28,2,71),(31,2,75),(33,3,78)],[(28,3,75),(32,4,71)],
           [(28,3,75),(32,4,78)],[(28,3,78),(32,4,75)],
           [(28,2,71),(31,2,75),(33,3,78)],[(28,3,78),(32,4,75)]]
    lanes=[[[] for _ in range(18)] for _ in range(3)]

    def add(ch,absolute,length,pitch,patch,level):
        bar,step=divmod(absolute,16)
        lanes[ch][bar].append((step,length,pitch,patch,level))

    for cycle in range(8):
        start=cycle*36
        # The second section raises the register and inserts a second
        # bass pickup in the search beats, without making a wall of noise.
        for beat,root in enumerate(roots):
            pos=start+4*beat
            if beat in (5,6):
                add(0,pos,4,root,"Low magnetic hold",12)
            else:
                accent=beat in (0,4,7)
                add(0,pos,2,root,"Core accent" if accent else "Core pulse",14 if accent else 12)
                if cycle>=4 and beat in (1,3,8):
                    add(0,pos+2,1,root+12,"Core pulse",10)
                elif beat in (2,8):
                    add(0,pos+3,1,root+7,"Core pulse",10)
            # Tiny clock ticks leave air for room/game sound effects.
            if beat in (0,1,2,3,4,7,8):
                add(2,pos,1,60,"Relay click",10 if beat in (0,4,7) else 7)
                if beat in (1,3,8):
                    pitch=[55,59,57][(beat//2)%3] if cycle<4 else [67,71,69][(beat//2)%3]
                    add(2,pos+2,1,pitch,"Counter tone",11)
                if beat in (4,7):
                    add(2,pos+2,2,60,"Breaker hiss",10)
            else:
                pitch=69 if beat==5 else 73
                if cycle in (1,2,6):
                    pitch=76 if beat==5 else 69
                add(2,pos,4,pitch,"Open chord",10)
        for s,d,pitch in questions[cycle]:
            add(1,start+s,d,pitch,
                "Signal urgent" if cycle in (4,5,7) else "Signal cold",13)
        for s,d,pitch in open_notes[cycle]:
            add(1,start+s,d,pitch,"Signal open",13)
        for s,d,pitch in turns[cycle]:
            add(1,start+s,d,pitch,"Signal cold",13)
    for lane in lanes:
        for bar in lane:
            bar.sort()
    return arrangement("Six Green Lights",100,sounds,sections,lanes,
                       ("Nine-beat core pulse","Search and release motif","Clock and green harmony"))


def the_last_lock():
    """Final-boss gallop: 6/8 with a broad, memorable heroic minor hook.

    A 12-sixteenth miniature measure supplies two dotted-quarter
    pulses; four such measures fit three Studio 4/4 bars. The
    action is driven by horse-like bass accents, not a hardstyle
    kick. G harmonic minor with a relative-major bridge and a
    decisive dominant pickup. No borrowed tune.
    """
    sections=[("Last gate",6),("Rising alarm",6),("Against the machine",6),("Break the lock",6)]
    sounds={
        "Gallop root":instrument([15,12,10,9,7,5,4,0],[-45,-15,0]),
        "Gallop light":instrument([13,11,8,6,3,1,0],[-14,0]),
        "Firm pedal":instrument([12,13,12,11,10,10],[-16,0]),
        "Gate horn":instrument([14,15,13,12,11,11,11],[-8,-3,0]),
        "Bristle horn":instrument([15,15,14,12,13,11,12,11],
                                   [-14,-6,0,1,0,-1,0]),
        "Long cry":instrument([6,9,12,14,15,14,13,12,11,11],
                                [7,3,0,-1,0]),
        "Reply trumpet":instrument([13,12,9,6,3,0],[-5,0]),
        "Chord glint":instrument([11,12,11,9,8,7,6,6]),
        "Gate drum":instrument([15,12,8,5,2,0],noise=16,tone=False),
        "Steel hat":instrument([11,7,3,0],noise=4,tone=False),
    }
    # Gm–Eb–Cm–D7; Gm–Eb–Bb–D7. B raises the tension with Cm
    # and F# diminished colors. Bridge opens into relative-major Bb.
    roots=[43,39,48,38,43,39,46,38,
           43,39,48,38,48,39,42,38,
           46,41,43,39,48,39,46,38,
           43,39,48,38,43,39,46,38]
    harmonies=[67,67,67,66,67,67,65,66,
               67,67,67,66,67,67,69,66,
               65,69,70,67,67,67,65,66,
               67,67,67,66,67,67,65,66]
    q=[(0,3,67),(3,2,74),(5,1,72),(6,3,70),(9,3,74)]
    a=[(0,3,75),(3,2,72),(5,1,70),(6,4,67),(10,2,69)]
    r=[(0,3,72),(3,2,75),(5,1,79),(6,3,77),(9,3,75)]
    t=[(0,3,69),(3,2,74),(5,1,78),(6,3,76),(9,3,74)]
    q_high=[(0,3,79),(3,2,86),(5,1,84),(6,3,82),(9,3,86)]
    melody=[
        q,a,r,t, q,a,
        [(0,3,70),(3,2,74),(5,1,77),(6,3,75),(9,3,74)],
        [(0,3,69),(3,2,74),(5,1,78),(6,3,81),(9,3,78)],
        q,a,r,t,
        [(0,3,72),(3,2,75),(5,1,79),(6,3,84),(9,3,82)],
        [(0,3,82),(3,2,79),(5,1,77),(6,3,75),(9,3,79)],
        [(0,3,78),(3,2,81),(5,1,84),(6,3,82),(9,3,81)],
        [(0,3,78),(3,2,74),(5,1,76),(6,3,78),(9,3,74)],
        # A broader melody against sustained bass; the relative
        # major feels like a moment of defiance, not victory yet.
        [(0,6,77),(6,4,74),(10,2,72)],
        [(0,6,72),(6,4,69),(10,2,72)],
        [(0,5,74),(5,1,75),(6,6,79)],
        [(0,6,82),(6,4,79),(10,2,75)],
        [(0,6,84),(6,4,79),(10,2,77)],
        [(0,6,75),(6,4,79),(10,2,82)],
        [(0,6,86),(6,3,84),(9,3,82)],
        [(0,3,81),(3,3,78),(6,3,76),(9,3,78)],
        q,a,r,t, q_high,
        [(0,3,87),(3,2,84),(5,1,82),(6,4,79),(10,2,81)],
        [(0,3,82),(3,2,86),(5,1,89),(6,3,87),(9,3,86)],
        [(0,3,81),(3,2,86),(5,1,90),(6,3,86),(9,3,78)],
    ]
    lanes=[[[] for _ in range(24)] for _ in range(3)]

    def add(ch,pos,length,pitch,patch,level):
        bar,step=divmod(pos,16)
        lanes[ch][bar].append((step,length,pitch,patch,level))

    for i,(root,h) in enumerate(zip(roots,harmonies)):
        start=i*12
        if 16<=i<24:
            add(0,start,6,root,"Firm pedal",12)
            add(0,start+6,6,root+7,"Firm pedal",11)
            add(2,start,5,h,"Chord glint",10)
            add(2,start+5,1,60,"Steel hat",8)
            add(2,start+6,4,h+7,"Chord glint",11)
            add(2,start+10,1,60,"Gate drum",10)
            add(2,start+11,1,60,"Steel hat",8)
        else:
            # Accents at steps 0 and 6; root/fifth/octave make the
            # 6/8 bass roll perceptible even at a very low volume.
            bass=[root,root,root+7,root,root+12,root+7]
            if 8<=i<16 or i>=24:
                bass=[root,root+7,root+12,root,root+7,root+12]
            if i%4==3:
                bass[-1]=root+12
            for j,pitch in enumerate(bass):
                main=j in (0,3)
                add(0,start+2*j,2 if main else 1,pitch,
                    "Gallop root" if main else "Gallop light",14 if main else 11)
            add(2,start,1,60,"Gate drum",11)
            add(2,start+2,2,h,"Reply trumpet",11)
            add(2,start+5,1,60,"Steel hat",9)
            add(2,start+6,1,60,"Gate drum",13)
            add(2,start+8,2,h+7 if i%4!=3 else h+3,"Reply trumpet",10)
            add(2,start+11,1,60,"Steel hat",9)
        for s,d,pitch in melody[i]:
            patch="Long cry" if 16<=i<24 else "Bristle horn" if i>=24 or 8<=i<16 else "Gate horn"
            add(1,start+s,d,pitch,patch,14 if s in (0,6) else 13)
    for lane in lanes:
        for bar in lane:
            bar.sort()
    return arrangement("The Last Lock",160,sounds,sections,lanes,
                       ("Six-eight gallop","Heroic horn","Answer and steel drums"))
