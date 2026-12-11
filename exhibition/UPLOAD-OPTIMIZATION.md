# Photo uploads and final viewing window

Phone uploads use a single optimized photo, not a second background original transfer. The browser caps the longest edge at 2048 pixels and encodes JPEG at quality 0.92, preserving proportions and decoded EXIF orientation. It never upscales. Photos already within 2048 pixels and 750 KiB pass through unchanged. Converted files are used only when smaller than the selected file. Transparent pixels are composited on white.

The preview shows the actual outgoing copy. The PC validates and durably accepts that copy through the existing upload endpoint before the success animation and collection ticket appear. The optimized image becomes the input to analysis and the archived source; full-resolution phone originals are not uploaded separately. Existing archive encoding remains unchanged. No backend inference settings, model pixel policies, fonts or scanner settings change.

Unsupported browser decoders (including HEIC on some devices), encoder failures and conversion timeouts fall back to uploading the selected original through the existing workflow. Browser preparation happens before claiming a turn so it does not consume the upload reservation. No added dependency or network service is required. Actual upload and analysis speed depends on photo content, device, connectivity and PC model state.

After generation completes and every frame has been revealed, the display keeps the final image full-size briefly, then prepares a responsive gallery of every image from original to final. Images remain uncropped and fade in sequentially (650 ms fades, 180 ms stagger). Reduced-motion preferences show the grid immediately. Thumbnails are generated locally from authenticated cached frames, one decoded image at a time; the gallery has a 64 MiB thumbnail pixel budget and does not change archive originals.

Only after the final fade finishes does an authenticated, session-guarded display acknowledgement start the PC's persisted 45-second deadline. Duplicate acknowledgements from multiple displays or reconnects do not extend it. No countdown appears on the exhibition, phone or SUNMI screens: only the operator dashboard displays it. The PC ends the turn through the normal archive/cleanup path at expiry (checked every half second), without requiring an operator browser. Manual End turn remains available immediately. Waiting for the gallery and the active deadline survive a host restart. Single-frame sessions use the same flow.

The PC must receive this update as well as the Mac display client. An older PC does not advertise gallery support, so the new Mac deliberately retains the old playback behavior until the host is updated. If no exhibition display opens or the gallery cannot load, the automatic countdown waits; the operator can still end the turn manually. This prevents a loading failure from consuming the final viewing window.

## Validation

- `node exhibition/tests/test_upload_optimization.cjs`: dimensions, portrait, no upscale, compact bypass, encoder/decoder failure, fallback and resource release.
- `node exhibition/tests/test_upload_animation.cjs`: server-confirmed success, contention, lost acknowledgements and retained barcode/QR tickets.
- `node exhibition/tests/test_dashboard.cjs`: private countdown visibility, controls and idle reset.
- Python suites `test_auto_end`, `test_upload_sessions`, `test_pc_host`: 33 checks passed, including gallery acknowledgement, 45-second timer boundary, manual end, restart, archive retention and PC/display-client integration.
- Actual Chromium JPEG/EXIF check on an authored 4032×3024 test chart: 3,120,337 bytes became 373,162 bytes at oriented 1536×2048. Corner color/orientation checks passed. This is a synthetic size example, not a quality guarantee or live PC speed benchmark.

Apply the small update patch to the live PC and local Mac display-client installation, preserving their local fixes and saved typography. Restart the host/client when idle and refresh the phone/operator pages. The live PC and an actual phone upload still need final confirmation after deployment.

## Closing-gallery browser validation

Actual Chromium checks with six authored synthetic frames passed: last full-size frame, original-to-final grid order, landscape 3×2 and portrait 2×3 layout, last-tile opacity fully visible before host countdown, gallery on the text screen, and duplicate display acknowledgements preserving the existing deadline. Node display checks cover no acknowledgement before animation completion and gallery cleanup between visitors.
