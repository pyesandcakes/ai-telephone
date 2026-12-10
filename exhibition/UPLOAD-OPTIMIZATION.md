# Photo uploads and final viewing window

Phone uploads use a single optimized photo, not a second background original transfer. The browser caps the longest edge at 2048 pixels and encodes JPEG at quality 0.92, preserving proportions and decoded EXIF orientation. It never upscales. Photos already within 2048 pixels and 750 KiB pass through unchanged. Converted files are used only when smaller than the selected file. Transparent pixels are composited on white.

The preview shows the actual outgoing copy. The PC validates and durably accepts that copy through the existing upload endpoint before the success animation and collection ticket appear. The optimized image becomes the input to analysis and the archived source; full-resolution phone originals are not uploaded separately. Existing archive encoding remains unchanged. No backend inference settings, model pixel policies, fonts or scanner settings change.

Unsupported browser decoders (including HEIC on some devices), encoder failures and conversion timeouts fall back to uploading the selected original through the existing workflow. Browser preparation happens before claiming a turn so it does not consume the upload reservation. No added dependency or network service is required. Actual upload and analysis speed depends on photo content, device, connectivity and PC model state.

After generation completes and every frame has been revealed, the PC persists a ten-second deadline. It ends the turn through the normal archive/cleanup path at expiry (checked every half second), without requiring an operator browser. End turn remains available immediately. The deadline survives a host restart. Single-frame sessions also receive the full ten-second window. Only the authenticated operator dashboard displays the countdown; visitor pages, exhibition screens and SUNMI screens do not display it. The Mac display client accounts for cached dashboard age.

## Validation

- `node exhibition/tests/test_upload_optimization.cjs`: dimensions, portrait, no upscale, compact bypass, encoder/decoder failure, fallback and resource release.
- `node exhibition/tests/test_upload_animation.cjs`: server-confirmed success, contention, lost acknowledgements and retained barcode/QR tickets.
- `node exhibition/tests/test_dashboard.cjs`: private countdown visibility, controls and idle reset.
- Python suites `test_auto_end`, `test_upload_sessions`, `test_pc_host`: 30 checks passed, including timer boundary, manual end, restart, archive retention and PC/display-client integration.
- Actual Chromium JPEG/EXIF check on an authored 4032×3024 test chart: 3,120,337 bytes became 373,162 bytes at oriented 1536×2048. Corner color/orientation checks passed. This is a synthetic size example, not a quality guarantee or live PC speed benchmark.

Apply the small update patch to the live PC and local Mac display-client installation, preserving their local fixes and saved typography. Restart the host/client when idle and refresh the phone/operator pages. The live PC and an actual phone upload still need final confirmation after deployment.
