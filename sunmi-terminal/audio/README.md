# DEBRIS sonic identity

Original, deterministic synthesized audio. No third-party recordings or samples.
The canonical WAVs live here and identical copies ship in `app/src/main/res/raw/`.
The generator and asset tests use only Python's standard library.

| Cue | Duration | Voice |
| --- | --- | --- |
| Session retrieved | 224 ms | Two ascending 740 / 988 Hz rounded pulse tones |
| Image selected | 44 ms | Dry, damped 1180 / 2065 Hz mechanical resonance with seeded noise |
| Printing complete | 516 ms | 740 / 988 / 880 Hz rise and settled final tone |

All WAVs are mono, 44.1 kHz, signed 16-bit PCM. Tones share restrained odd harmonics,
slight oscillator drift, fast rounded attacks, and short releases. No reverb,
sub-bass, major-triad fanfare or sampled notification sound. The useful energy is
in the midrange for the terminal's small speaker. Peaks retain at least 5.6 dB
headroom. The click is quieter than the confirmation tones. See `manifest.json`
for exact levels, durations and hashes.

Regenerate and check from the repository root:

```sh
python3 sunmi-terminal/tools/generate_sounds.py
python3 sunmi-terminal/tools/test_sounds.py
node exhibition/tests/test_terminal_selection.cjs
```

To adjust pitch, duration, envelope or gain, edit `tools/generate_sounds.py` and
regenerate. Keep `SonicIdentity.Cue.duration` in sync if durations change; it is
used for the overlap guard. All originals and bundled copies are versioned.

## Native integration

`SonicIdentity` uses `SoundPool.Builder` (API 21), max one stream and
`USAGE_ASSISTANCE_SONIFICATION` / `CONTENT_TYPE_SONIFICATION`. It preloads all
three samples and waits for `OnLoadCompleteListener` before allowing playback.
Default app volume is 65%, enabled. **Operator → Sound settings** provides an
independent app toggle, volume slider and three explicit preview buttons. Values
are saved immediately in the existing terminal preferences; no pairing fields
are changed. Android's system sonification volume still applies. No system
volume, scanner settings, scanner beeper, routing or audio focus are changed.

- Session cue: after successful session resolution with generated choices, once
  for the active lookup. No cue on scanner decode, invalid/failed/empty lookup,
  or stale response after cancellation. A barcode decode beep can still sound
  independently while network retrieval is in progress.
- Selection cue: on adding a different image, with the most recently sounded
  image tracked. Deselecting or reselecting that same image is silent. Multi-select
  is preserved. Preview requests and blocked taps do not sound.
- Complete cue: native-only, after transaction `onPrintResult(0)` wins the
  existing atomic settlement guard. No sound from Print, animation estimates,
  `onRunResult`, nonzero results, exceptions or timeout. JS cannot request this cue.

`PlaybackGate` deduplicates event identifiers with bounded history and prevents
concurrent cues. Completion has highest priority, session next, click lowest. A
higher-priority cue can stop a lower one. Equal/lower priority events during an
active cue are dropped, not queued. Pause stops playback; background, unloaded,
muted and zero-volume cues are dropped without late replay. Destroy releases the
SoundPool. Original scanner beeps are outside this SoundPool and unaffected.

## Printer completion guarantees and limits

Inspected integration: V2_PRO, Android 7.1.2/API 25, SUNMI printer service 4.1.2,
printerlibrary 1.0.18. We use `enterPrinterBuffer(true)`, all bitmap strips and final
paper feed, then `exitPrinterBufferWithCallback(true, ...)` for the whole receipt.

SUNMI distinguishes `onRunResult` (command execution, not printed paper) from
`onPrintResult` (transaction print result including paper output; 0 success, 1
failure). The service callback is the strongest completion signal this API offers.
It is not optical verification of content, contrast, paper legibility, tear-off,
or handoff. Firmware, binder disconnects, process death and missing callbacks can
still leave an uncertain physical outcome. The app preserves its existing pending
record, timeout and no-automatic-retry behavior, and never synthesizes success from
printer-ready status, elapsed time or an animation.

A service-reported successful physical print can chime even if the subsequent PC
state acknowledgement fails: those are separate facts. The existing recovery
warning remains in that situation. Conversely, an app that is paused/backgrounded,
muted or killed at completion will not sound; it does not replay a delayed chime.

References checked for this implementation:

- [SUNMI Printer Developer Docs, transaction printing and callbacks](https://file.cdn.sunmi.com/SUNMIDOCS/SunmiPrinter-Developer-Docs-1-1.pdf#page=23)
- [SUNMI callback distinction](https://file.cdn.sunmi.com/SUNMIDOCS/SunmiPrinter-Developer-Docs-1-1.pdf#page=34)
- [Android SoundPool](https://developer.android.com/reference/android/media/SoundPool)
- [SoundPool.Builder, available since API 21](https://developer.android.com/reference/android/media/SoundPool.Builder)
