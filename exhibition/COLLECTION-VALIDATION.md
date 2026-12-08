# SUNMI collection validation — 8 December 2026

## Source and deployment boundary

Implemented in the separate `ai-telephone-sunmi` working copy, local branch
`feature/sunmi-collection`, based on current remote exhibition head `a75eb7f`.
The older project snapshot and synced sources were not edited. No GitHub push,
Windows deployment, production archive write, DNS or Access policy change was
performed. The original model/inference/replay code is unchanged.

## Automated checks

- Final full Python suite: **173 passed in 43.426 seconds**, including ten new
  collection cases. Python 3.13 with isolated test libraries was used; model
  setup/download actions in tests were mocked, not real model downloads.
- All ten final collection cases also passed under **Python 3.11.12 and
  Pillow 11.3.0**, including the independent QR/Code 128 decoder.
- Six existing JavaScript harnesses passed: uploader/ticket retention, invitation,
  dashboard, display cache, fullscreen and typography.
- Android APK builds and Android lint pass. Remaining warnings concern deliberate
  old-device compatibility APIs, synchronous recovery writes, fixed device
  orientation and newer optional dependency versions; no lint errors remain.
- JavaScript syntax, terminal control IDs, Python compilation and Git whitespace
  checks passed. Package source equality and absence of runtime credentials were
  checked.

Collection tests cover retrieval after work/display cleanup and host restart,
initial-versus-selected prompt mapping, archive corruption, malformed tickets and
image selections, cross-ticket print access, public/private route isolation,
collection-key restriction, exact preview/print byte equality, persistent single
print starts, and independent Code 128/QR decoding including leading-zero IDs.

## Actual SUNMI checks

Device: SUNMI V2 Pro, Android 7.1.2/API 25, ARM32, WebView 62, scanner service
2.2.8 and printer service 4.1.2. ADB install and launch succeeded. The real screen
was inspected and its system text scaling/unsupported colour syntax corrected.

The Android app was paired with a temporary USB-forwarded backend containing
synthetic geometric images only. The fixture used the actual manager, archive
cleanup, collection API and receipt renderer, with injected image/vision outputs.
It did not perform AI inference or touch participant data.

- Synthetic scanner broadcast resolved a closed session and loaded its gallery.
- Visitor selection, PC receipt rendering and the on-device preview worked.
- One receipt was physically printed through SUNMI's native buffered printer
  service; the callback and backend record both reported `printed`. Bruno
  confirmed that paper came out and that the image/text were readable.
- The native scanner service bound successfully. The software trigger illuminated
  the scan engine, but its long 1D barcode did not decode from the displayed
  screen. SUNMI's native camera module also failed to read that displayed 1D
  code. This is a result for this test setup, not proof that the engine cannot
  read other screens or printed Code 128 labels.
- The same full session token encoded as a QR **was physically scanned using
  SUNMI OS's native camera SDK**, returned to the Android app and opened the
  correct image gallery. Bruno confirmed the result. QR/camera is therefore the
  shipped default; the phone still shows only one ticket.
- The successful camera path was confirmed in the app's local preference.
- Wi-Fi was connected using credentials supplied by Bruno. The native HTTPS
  diagnostic reached `telephone-control.brulab.eu` and received HTTP 302 with
  certificate checks enabled. This verifies reachability to Cloudflare Access,
  not authenticated access to the upgraded PC collection API.

## Remaining live acceptance

Update/restart the Windows host, retain its existing environment/preferences and
archive, then pair the terminal with the generated collection-only key and an
authorized Cloudflare Access service credential. Perform one real phone upload
through the public invitation URL, confirm checkmark-to-QR transition and ticket
retention after turn closure, scan it, select a real generated image, and print.
This final production path cannot be claimed from the synthetic USB test.

Real Windows/CUDA throughput, OneDrive cloud synchronization and deliberate
physical paper/network-failure exercises were not newly tested here. Restart,
duplicate-print, corruption and authorization behavior were exercised in software.
The current UI uses a system-font fallback on old WebView rather than claiming
support for the site's variable font. See the setup guide for a local receipt font.
