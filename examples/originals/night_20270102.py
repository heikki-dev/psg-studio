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
