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


## Follow-up — barcode default and live PC, 8 December

The barcode was retested at Bruno's request. Code 128 was enabled, its length
range was 1–80, and broadcast output was already enabled. No decoder configuration
was reset. A 12-digit diagnostic barcode read successfully using SUNMI's own test
screen and the physical side trigger. A wider full 40-digit collection token with
expanded quiet zones then read successfully too; Bruno confirmed both results.

The app was updated to use the hardware scan engine by default, with a fifteen-
second trigger window. QR remains accessible through the native SUNMI camera
module. The visitor page now renders the full Code 128 token locally, using the
numeric ticket value already returned by the existing API; it requires no new
server route or shorter token. Tapping the ticket switches between barcode and
QR, and the format preference survives reload. No additional visible page copy is
introduced. An independent ZXing decoder verified the exact browser encoder,
including leading-zero and maximum-value session IDs. All eleven collection
cases passed on Python 3.11/Pillow 11.3, and the six browser suites passed again.
Android build/lint passed after selecting the hardware default.

The PC was updated in a separate Windows chat, retaining a newer local vision
recovery fix and a Windows HTTP error-response fix. The Mac development branch
and initial full ZIP do not contain those Windows-only fixes. Apply the small
barcode-default visitor-page patch to that installation rather than replacing
its server/model files from the original full package.

Live acceptance completed: the new collection credential authenticated through
Cloudflare; the SUNMI loaded the latest completed PC session's images, Bruno
selected/previewed/printed a real receipt and confirmed it matched, and the app
recorded no unconfirmed print afterward. Finally, a physical full-length barcode
scan in the AI Telephone app reopened the same live PC gallery, confirmed by
Bruno. No new AI inference was needed for these retrieval tests. Live visitor-page
barcode-default deployment and a new phone upload still require the web patch
on the Windows installation; they are not inferred from the live terminal test.
