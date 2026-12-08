# PC integration and deployment boundaries

The SUNMI is an operator terminal. The Windows PC owns inference, session state,
archive access and receipt rendering. Android scans the visitor's collection
barcode, retrieves generated frames, previews the exact receipt, and prints it
through the native SUNMI service. All changes to the scanner's own beep remain
outside the app's custom sound layer.

## Source map

| Component | Canonical source |
| --- | --- |
| Native Android bridge, scanner, pairing, printer | [MainActivity.kt](../app/src/main/java/eu/brulab/telephone/MainActivity.kt) |
| Native local audio and playback policy | [SonicIdentity.kt](../app/src/main/java/eu/brulab/telephone/SonicIdentity.kt), [PlaybackGate.java](../app/src/main/java/eu/brulab/telephone/PlaybackGate.java) |
| Bundled terminal gallery and preview UI | [index.html](../app/src/main/assets/index.html) |
| Original audio, provenance, regeneration | [audio](../audio/README.md), [generator](../tools/generate_sounds.py) |
| Collection, archive image validation, print state | [collection.py](../../exhibition/collection.py) |
| Private collection API | [server.py](../../exhibition/server.py) |
| Receipt typography, content and paged bitmap layout | [receipt.py](../../exhibition/receipt.py) |
| Visitor upload ticket | [upload.js](../../exhibition/web/upload.js) |
| Collection and receipt tests | [test_collection.py](../../exhibition/tests/test_collection.py), [test_receipt.py](../../exhibition/tests/test_receipt.py) |
| Terminal behavior harness | [test_terminal_selection.cjs](../../exhibition/tests/test_terminal_selection.cjs) |

The existing protected PC origin exposes `POST /api/collection` with a separate
collection-only key and the existing Cloudflare Access credentials. Operations:
`resolve`, `image`, `preview`, `print-bitmap`, `state`. Receipt selection supports
legacy `iteration` and multi-image `iterations`; `resolve.multi_select` advertises
support. A barcode contains the existing random 128-bit session ID in 40 decimal
digits. QR is an alternative encoding of the same ticket.

The PC stores immutable PNG pages and hashes with print metadata. Android verifies
all pages before sending one buffered receipt transaction, then reports its state.
Missing/error callbacks remain uncertain; retries never happen automatically.
The completion sound is native-only and follows `onPrintResult(0)`; details and
hardware-tested limitations are in the [audio guide](../audio/README.md).

## Existing exhibition PC

The running Windows installation has newer local vision/GPU recovery and Windows
HTTP error-response fixes that were applied separately on that machine. They are
not represented by this Mac checkout. Compare and preserve those local changes
when updating the PC. This branch is not a replacement image of that Windows host.
Keep its model caches, environment, keys, tunnel configuration and archives.

Android-only updates (including audio) require no backend change. The collection,
receipt, and upload sources linked above are already tracked in the repository.
A PC update should merge those relevant source changes and run its existing tests;
do not replace unrelated vision/server changes with an old full installer ZIP.

For deployment, follow [terminal setup](../README.md) and the existing
[PC exhibition guide](../../exhibition/README.md). Private pairing values are
entered on the device and stored through Android Keystore encryption; no live
credentials or live collection barcode are included in these GitHub artifacts.
