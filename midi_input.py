"""Optional MIDI input boundary. No Tk, audio, project, or device-specific code.

Mido/RtMidi is imported only when a real backend is requested. Its callback
puts timestamped messages in a bounded queue; the owning thread consumes
them. Each open creates a fresh queue so an old callback cannot pollute a
new connection.
"""
from dataclasses import dataclass
from queue import Empty, Full, Queue
from threading import Lock
from time import monotonic_ns


class MidiUnavailable(RuntimeError):
    """Missing MIDI package or an unavailable OS MIDI service."""


def real_backend():
    try:
        import mido
        import rtmidi  # Ensure the native dependency loads now.
    except (ImportError, OSError) as exc:
        raise MidiUnavailable("Install requirements-midi.txt: " + str(exc)) from exc
    return mido.Backend("mido.backends.rtmidi")


@dataclass(frozen=True)
class MidiEvent:
    received_ns: int
    message: object

    @property
    def kind(self):
        # MIDI explicitly defines note-on velocity zero as note-off.
        if self.message.type == "note_on" and self.message.velocity == 0:
            return "note_off"
        return self.message.type


def input_names(backend):
    try:
        return tuple(backend.get_input_names())
    except Exception as exc:
        raise MidiUnavailable("Can't enumerate MIDI inputs: " + str(exc)) from exc


class _Mailbox:
    def __init__(self, capacity):
        self.queue = Queue(maxsize=capacity)
        self.lock = Lock()
        self.dropped = 0

    def receive(self, message):
        event = MidiEvent(monotonic_ns(), message)
        try:
            self.queue.put_nowait(event)
        except Full:
            with self.lock:
                self.dropped += 1


class MidiInput:
    def __init__(self, backend=None, capacity=4096):
        if capacity < 1:
            raise ValueError("MIDI queue capacity must be positive")
        self.backend = backend if backend is not None else real_backend()
        self.capacity = capacity
        self._mailbox = _Mailbox(capacity)
        self._port = None
        self.port_name = None

    def names(self):
        return input_names(self.backend)

    @property
    def connected(self):
        return self._port is not None

    @property
    def dropped(self):
        with self._mailbox.lock:
            return self._mailbox.dropped

    def open(self, name):
        if self.connected:
            self.close()
        mailbox = _Mailbox(self.capacity)
        try:
            port = self.backend.open_input(name, callback=mailbox.receive)
        except Exception as exc:
            raise MidiUnavailable("Can't open MIDI input " + repr(name) + ": " + str(exc)) from exc
        self._mailbox, self._port, self.port_name = mailbox, port, name

    def drain(self):
        """Return queued events without blocking; call from the owning thread."""
        mailbox = self._mailbox
        events = []
        # Limit the work per poll even if incoming data is continuous.
        for _ in range(self.capacity):
            try:
                events.append(mailbox.queue.get_nowait())
            except Empty:
                break
        return events

    def close(self):
        port = self._port
        self._port, self.port_name = None, None
        if port is not None:
            port.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
