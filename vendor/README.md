# Native sources

- Ayumi: Peter Sovietov, MIT, upstream
  https://github.com/true-grue/ayumi at
  `07c08b4874c359169e4a028edf73f046d8b763e2`. Unmodified ayumi.c/.h.
- Volutar PT3 player: MIT, upstream
  https://github.com/Volutar/pt3player at
  `aaa5c321466d955b8a96509216a2e5cbc860d7b3`.
  Only pt3player.c/.h and license. Small documented instrumentation exposes
  order-list wrap count; the decoder's musical behavior is unchanged.
- native.c restricts import to normal three-channel modules, normalizes
  legacy zero-padded title fields, invokes the decoder in a separate
  process with a timeout, and renders register data using the Ayumi chip.
  Open only your own/trusted PT3 files; upstream is not a hardened validator.
- The shipped Windows helper is built with Zig 0.15.2:
  `python build_native.py --windows --cc zig` (cross compile on Linux).
  Or compile directly with GCC/Clang: `python build_native.py`.
  The Windows PE was cross-compiled; Windows execution has not been tested.

No external song assets accompany either library. See the upstream LICENSE
files in their respective directories.
