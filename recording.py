"""One-pass monophonic takes, captured on the 50 Hz audio transport clock.

No project mutation until the user applies a complete, validated take.
"""
from bisect import bisect_left
from copy import deepcopy
from project import Note, STEPS
from timeline import compile_region, step_tick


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
        origin = step_tick(clip.bar*STEPS, project.bpm)
        self.grid = [step_tick(clip.bar*STEPS+s, project.bpm)-origin
                     for s in range(clip.bars*STEPS+1)]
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
