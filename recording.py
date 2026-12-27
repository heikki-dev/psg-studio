"""One-pass monophonic takes, captured on the 50 Hz audio transport clock.

No project mutation until the user applies a complete, validated take.
"""
from bisect import bisect_left
from copy import deepcopy
from project import Note, STEPS
from timeline import compile_region


class Take:
    def __init__(self, project, clip, instrument, count_in=False):
        if not any(c is clip for c in project.clips):
            raise ValueError("Select an editable clip on the recording channel")
        if instrument not in project.instruments:
            raise ValueError("Select a saved instrument")
        self.before = project.json_data()
        self.index = next(i for i,c in enumerate(project.clips) if c is clip)
        self.channel = clip.channel
        self.instrument = instrument
        grid=project.grid()
        origin=grid[clip.bar*STEPS]
        self.grid=[tick-origin for tick in grid[clip.bar*STEPS:(clip.bar+clip.bars)*STEPS+1]]
        self.ticks = self.grid[-1]
        self.count_in = self.ticks if count_in else 0
        self.samples = []
        self.failure = None

    @property
    def complete(self):
        return len(self.samples)==self.ticks and self.failure is None

    def capture(self, frame_index, active, underflow=False):
        """One successfully submitted frame; active=(pitch,volume,retrigger)."""
        if underflow:
            self.failure = "Audio underrun during take; retry"
        if frame_index < self.count_in:
            return
        if frame_index-self.count_in != len(self.samples):
            self.failure = "Recording clock discontinuity"
            return
        if len(self.samples)<self.ticks:
            self.samples.append(active)

    def nearest(self, tick):
        i = bisect_left(self.grid,tick)
        if i==0:
            return 0
        if i==len(self.grid):
            return i-1
        # Tie goes to the later grid line.
        return i-1 if tick-self.grid[i-1]<self.grid[i]-tick else i

    def notes(self):
        if not self.complete:
            raise ValueError(self.failure or "Incomplete take; try again")
        spans=[]
        start=0
        active=None
        for tick, sample in enumerate(self.samples+[None]):
            key=sample[:2] if sample and sample[1] else None
            if key!=active or (key is not None and sample[2]):
                if active is not None:
                    spans.append((start,tick,*active))
                start,active=tick,key
        result=[]
        for start,end,pitch,volume in spans:
            first=min(len(self.grid)-2,self.nearest(start))
            last=max(first+1,self.nearest(end))
            if result and result[-1].step+result[-1].length>first:
                prev=result[-1]
                if prev.step==first:
                    result.pop()
                else:
                    prev.length=first-prev.step
            result.append(Note(first,last-first,pitch,self.instrument,volume))
        return result

    def candidate(self, project):
        if project.json_data()!=self.before:
            raise ValueError("Project changed during take; record again")
        notes=self.notes()
        if not notes:
            raise ValueError("Empty take; existing notes kept")
        candidate=deepcopy(project)
        clip=candidate.clips[self.index]
        clip.notes=notes
        candidate.validate()
        # Validate the same shared-noise constraints as playback/export;
        # never silently change the completed backing channels.
        compile_region(candidate,clip.bar,clip.bar+clip.bars)
        return candidate, self.index


class PolyTake:
    """Atomic capture of A+B or A+B+C over one explicitly chosen clip range.

    Missing exactly aligned clips are created in a private candidate only.
    Partial overlaps are rejected; unreserved channels and other bars stay
    untouched. Each lane uses the same quantizer as a monophonic take.
    """
    polyphonic=True

    def __init__(self,project,clip,instrument,voices,count_in=False):
        if voices not in (2,3) or not any(c is clip for c in project.clips):
            raise ValueError("Select a clip range for two or three solo PSG voices")
        from project import Clip
        self.channels=tuple(range(voices))
        self.before=project.json_data()
        self.first_bar=clip.bar
        self.end_bar=clip.bar+clip.bars
        self.absolute_grid=project.grid()
        self.start_tick=self.absolute_grid[clip.bar*STEPS]
        self.instrument=instrument
        self.working=deepcopy(project)
        self.lanes=[]
        for ch in self.channels:
            overlapping=[c for c in self.working.clips if c.channel==ch and
                         c.bar<self.end_bar and c.bar+c.bars>self.first_bar]
            if overlapping:
                target=overlapping[0]
                if len(overlapping)!=1 or target.bar!=clip.bar or target.bars!=clip.bars:
                    raise ValueError("Polyphonic capture requires aligned clips or empty space on PSG "+"ABC"[ch])
            else:
                target=self.working.add_clip(Clip(ch,clip.bar,clip.bars,name="Poly "+"ABC"[ch]))
            self.lanes.append(Take(self.working,target,instrument,count_in))
        self.grid=self.lanes[0].grid
        self.ticks=self.lanes[0].ticks
        self.count_in=self.lanes[0].count_in
        self.failure=None
        self.index=self.lanes[clip.channel if clip.channel in self.channels else 0].index

    @property
    def complete(self):
        return self.failure is None and all(t.complete for t in self.lanes)

    def capture(self,frame_index,active,underflow=False):
        if self.failure:
            return
        if not isinstance(active,(list,tuple)) or len(active)!=3:
            self.failure="Invalid polyphonic frame observation"
            return
        for ch,take in zip(self.channels,self.lanes):
            take.capture(frame_index,active[ch],underflow)
            if take.failure:
                self.failure=take.failure

    def notes(self):
        if not self.complete:
            raise ValueError(self.failure or "Incomplete polyphonic take; try again")
        return [note for take in self.lanes for note in take.notes()]

    def candidate(self,project):
        if project.json_data()!=self.before:
            raise ValueError("Project changed during take; record again")
        if not self.notes():
            raise ValueError("Empty take; existing notes kept")
        candidate=deepcopy(self.working)
        for take in self.lanes:
            candidate.clips[take.index].notes=take.notes()
        candidate.validate()
        compile_region(candidate,self.first_bar,self.end_bar)
        return candidate,self.index
