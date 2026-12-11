# SUNMI collection terminal

This Android application is an operator-led collection terminal for the PC-hosted
exhibition. Processing, sessions, archival and receipt rendering stay on Windows.
It uses the native SUNMI printer library and scanner service, not RawBT.

## Repository map

| Area | Contents |
| --- | --- |
| [app/](app/) | Android source, bundled UI and APK-ready `res/raw` sounds |
| [audio/](audio/) | Original WAVs, sound-design notes, manifest and hardware validation |
| [tools/](tools/) | Deterministic sound generator and dependency-free checks |
| [docs/](docs/PC-INTEGRATION.md) | PC integration map and [receipt reference](docs/receipt/README.md) |
| [test-fixtures/](test-fixtures/) | Synthetic barcode/QR scanner fixtures |
| [releases/](releases/) | Versioned, tested APK with checksum and validation report |

Current installed APK: [0.4.0](releases/0.4.0/AI-Telephone-SUNMI-0.4.0.apk).
The PC-side collection API and receipt renderer remain in `exhibition/`; the
[integration map](docs/PC-INTEGRATION.md) identifies their exact source files.

## Visitor and operator flow

After a confirmed upload, the existing send animation/checkmark fades into a
barcode ticket and “Redeem your token at the end.” The barcode contains the
existing random 128-bit receipt ID encoded as exactly 40 decimal digits. It does
not encode images or personal information. No second token database is required.
The default ticket is Code 128 subset C with expanded quiet zones and the full
128-bit token. Tap the ticket to switch to QR and tap again to return; the chosen
format survives reloads. No extra visible instruction or button is added.
Rotate a narrow phone to landscape if more barcode width is needed.

The accepted receipt and downloaded barcode are saved in browser local storage.
Closing the installation turn does not remove them. A reload/tab reopen can
restore the ticket once the upload page is available. The website itself is not
an offline application: loading the page still needs connectivity and a valid
visitor invitation cookie, or another NFC tap after that cookie expires. Browser
storage clearing/private browsing can remove the ticket. A screenshot is a
practical backup. The page retains the latest accepted ticket on that browser.

An operator scans the ticket, lets the visitor select a generated image, previews
the exact printable bitmap, and presses Print. The app returns to scanning after
confirmed completion. The original photograph is retained in the archive but is
not offered as a generated interpretation in the terminal gallery. Committed
frames can be collected even after normal turn/cache cleanup and host restart.

## Update the PC

1. Finish/end the active turn and stop the PC exhibition host.
2. Update the source from this complete Windows package. Preserve the existing
   Python/model environment, AppData preferences/keys/invitation, and archive.
   Do not copy a Mac virtual environment onto Windows.
3. Start `exhibition\home\Start-Exhibition-PC.cmd` normally. The existing public
   and private tunnel routes do not need to change.
4. The host prints the location of its new collection-only key:
   `%LOCALAPPDATA%\AI-Telephone-Worker\collection\terminal.key` by default.
   This is separate from `worker.key`, the upload invitation and tunnel token.

The standard package builder includes the backend and web changes automatically.
SUNMI source/build instructions are supplied separately in this directory.

## Pair the SUNMI

Install the provided APK, open AI Telephone, choose **Operator → Connection
settings**, and enter:

- Origin: `https://telephone-control.brulab.eu`.
- Collection terminal key: contents of the new PC file above.
- Cloudflare Access service-token Client ID and Secret authorized by the existing
  control application's Service Auth policy. Prefer a dedicated SUNMI service
  token so it can be revoked independently of the Mac display client.

Do not enter the PC control key, invitation or tunnel token in these fields.
Credentials stay in native code and are encrypted with an Android Keystore key;
they are never supplied to the WebView, logged, or included in backups.
Certificate verification is enabled and redirects are refused. No certificate
or Cloudflare security bypass is implemented.

**Scan code** triggers the native 1D engine for up to fifteen seconds. The scanner's
hardware key/broadcast and numeric keyboard output are also supported. The full
collection barcode was physically read in SUNMI's test screen and in this app,
where it reopened the real PC image gallery. The wider bars and expanded quiet
zones were important to this test. Use **Operator → Camera scan** for QR fallback;
this invokes SUNMI OS's existing native scanning module rather than another app.
The phone can show QR by tapping its ticket once.

Scanner output must contain the complete 40-digit code; disable custom prefixes
or suffixes that alter the data. Use Enter code for manual recovery. Decoder limits
on the tested device were 1–80 characters and Code 128/broadcast output were
already enabled; those settings were inspected, not reset.

## Printing and recovery

The PC verifies the archived WebP hash, reads its original prompts/captions and
renders a 384-pixel monochrome PNG. The preview and print use identical stored
PNG bytes, verified by SHA-256 on the terminal. Printer images are sent in
256-row sections through SUNMI's buffered transaction API. Each section must
report both command acceptance and physical transaction completion before the
next section is submitted, keeping long receipts below the printer task-queue
limit. Only the final completed section triggers the completion chime. Rejected
commands, errors and timeouts preserve the pending receipt as uncertain, with no
automatic retry.

Every new receipt starts with the original uploaded image exactly once, followed
by the selected generated images in chronological order. The PC enforces this
even when only generated images were selected on the SUNMI. The receipt includes
the initial interpretation and each selected generation's actual input prompt. Text is deterministically shortened at 320 characters; full text
remains in the research archive. No new AI call is made for collection.

Small JSON print records/PNGs live under the PC work folder's `collection/prints`,
outside OneDrive research data. The states are preview, printing, printed, failed
or uncertain. The backend refuses a second start of the same print job. This is
an audit/recovery record, not an automatic print queue.

Before sending anything to the printer, the app verifies paper/printer readiness,
marks the job started on the PC, and saves local recovery state. Missing callbacks,
lost network acknowledgements or app restarts never automatically reprint.
Inspect the paper, then use **Paper checked** if a warning is present. To make an
intentional reprint, scan/select again and create a new preview. A receipt can
print physically even if its final network acknowledgement is lost.

Collection is independent of the current visitor lock: collecting an older
ticket never ends, advances or reserves a different installation session.
Unavailable/offline-only OneDrive files produce a storage error; keep the local
archive available offline on the PC.

## Appearance and fonts

The bundled UI uses the website's dark palette, circles and rounded controls,
with conservative HTML/CSS/JavaScript tested on WebView 62. Android 7's old WebView
does not reliably support the site's current variable font. The initial version
uses a system sans-serif fallback and does not fetch remote UI fonts or scripts.
To use a licensed local receipt font, place a TrueType file at
`<PC work>\collection\receipt-font.ttf`; otherwise the bundled DejaVu Sans Mono receipt fonts
are used. A matching static UI font can be bundled as a later visual refinement.

## Build

Use JDK 17, Android SDK Platform 36 and the checked-in Gradle wrapper:

```sh
cd sunmi-terminal
./gradlew :app:assembleDebug :app:lintDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```

The APK supports Android API 25 and newer. Kotlin 2.2.21, Android Gradle Plugin
8.13.2, Gradle 8.13 and SUNMI printer library 1.0.18 are pinned. The SUNMI library
version was chosen from its official sample and tested against this device's
printer service 4.1.2. No Flutter/React Native/Compose dependency is included.

Debug builds permit plain HTTP only to literal `127.0.0.1`, for `adb reverse`
tests against a synthetic local server. Other origins require HTTPS; release
builds contain no cleartext exception. The distributed development APK is signed
with the development machine's debug key; retain a stable signing key for future
updates on this device. This is a sideloaded exhibition app, not a Play release.

Official integration references:

- https://github.com/shangmisunmi/SunmiPrinterDemo
- https://www.sunmi.com/en/v2-pro/
- https://file.cdn.sunmi.com/SUNMIDOCS/SUNMI-Scanning-SDK.pdf
- https://sunmi-ota.oss-cn-hangzhou.aliyuncs.com/DOC/resource/re_cn/%E6%89%AB%E7%A0%81%E5%A4%B4/L2%20userguide_EN0731.pdf

## Supermarket receipt layout

The PC renderer now uses a centered DEBRIS / AI TELEPHONE header, the fixed
location `Atlas demo day artifice squad`, `GROUP 4 / CBL3`, local date/time without a printed UTC offset, a
receipt number and session reference, aligned item rows, dashed dividers and
TOTAL 1 PRINT. The selected image, initial interpretation and selected generation
prompt remain. A collection barcode, thank-you line and final “Come back again” footer complete the receipt.

The timestamp is captured when the preview is created and persisted with the
print job, so printing never changes an approved preview. Existing preview PNGs
remain immutable; make a fresh preview to see the new format. The clock comes
from the Windows PC's local timezone. Monospace fonts and their redistribution
license are bundled, so the layout does not depend on Windows font installation.
Apply the small receipt update to the current PC source, preserving its newer
vision and HTTP fixes. No Android APK or model update is required.

## Sonic identity

Three original local PCM WAVs play through Android SoundPool. Open **Operator →
Sound settings** for the app-only toggle, volume and previews. The scanner beep
is untouched. [Sound design, regeneration, event policy and printer callback
limitations](audio/README.md) are documented alongside the original assets.
No new dependency, permission, backend or internet requirement is introduced.

## Operator utility

**Operator → Session history & paper** opens the discreet last-five-session list
and short/hold blank paper feed. History opens the existing gallery and creates
a fresh preview for a deliberate reprint. Read the [operation and stop guarantees](docs/OPERATOR-UTILITY.md)
and apply the [small PC history patch](pc-updates/operator-utility/APPLY.txt) while
preserving the live Windows host’s local fixes.

## Long-print queue fix (0.4.1)

The previous app submitted every bitmap strip in a single transaction with null
per-command callbacks. Long raster receipts could exceed the service task queue
and silently omit rejected strips while the final transaction still reported
success. Version 0.4.1 serializes bounded 256-row sections and checks each bitmap
and final paper-feed command. Receipt layout, preview bytes, barcode scanning,
selection, audio assets and saved pairing are unchanged. Partial output is never
replayed automatically. No PC update is required for this APK fix.

SUNMI documents a 10 MB task queue and separate command/physical-result callbacks:
[official printer documentation](https://cdn.sunmi.com/public/generalfile/mgt-document/841c6680d673447ba9c5d9b1e1131d01.pdf),
pages 24–25. The observed hardware cause still requires a before/after long-print
check; callback success alone cannot establish that every physical dot is correct.
