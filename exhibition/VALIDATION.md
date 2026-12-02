# Exhibition validation — 2 December 2026

## Checkout and scope

Initially implemented and tested in a separate local clone, then copied into the requested original repository at `/Users/Bruno_1/Library/CloudStorage/OneDrive-TUEindhoven/CBL/artifice/midterm/ai-telephone` on branch `feature/exhibition-mode`, based on `25f5c0f` (`Add photo uploads as an initial telephone input`). The destination was clean before copying. No original tracked application files were changed. Nothing was pushed. Only the new `exhibition/` directory and `Start-Exhibition.command` were added. Python caches and temporary test outputs were excluded.

## Automated tests actually run

Final command from the new checkout:

```sh
PYTHONPATH=/private/tmp/ai-telephone-exhibition-test-deps \
'/Users/Bruno_1/Library/CloudStorage/OneDrive-TUEindhoven/CBL/artifice/midterm/ai-telephone/.venv-mac/bin/python' \
-m unittest -q exhibition.tests.test_exhibition test_app test_launch test_capture
```

Result: **65 tests passed in 9.437 seconds**, Python 3.11.12, Pillow 11.3.0. HEIC/QR dependencies were installed into an isolated temporary folder, not into the user's existing environment. Local socket tests required running with loopback networking enabled. The source project's Python environment was reused read-only for execution.

Coverage includes consent, undecodable/pixel/byte limits, disk pressure, bounded concurrent submissions, operator moderation, interrupted HTTP bodies, rate limits, public route allowlist, private bearer authentication, full-size inference inputs, archival-only resizing, generated dimensions, lossless RGB preservation, post-vision compression, prompt feedback, seed progression, EXIF orientation and metadata removal, HEIC decoding, atomic-write failure, archive corruption blocking cleanup, model failures, recovery without repeated inference, interruption state on restart, safe stop, and owned-versus-existing Ollama service lifecycle. Original app replay/hash integrity, controller privacy, launcher and capture suites all pass.

Earlier attempts under system Python 3.13 failed because that environment lacked model/capture test packages and restricted local port binding. Those failures were resolved by using the supported existing Python 3.11 environment with loopback access. Mocked setup tests print download progress text; they did not download model weights.

Additional successful checks: Python compilation, `bash -n Start-Exhibition.command`, and `node --check` for both browser scripts. `git diff --check` passed.

## Real inference actually run

Executed the opt-in `python -m exhibition.tests.smoke_real` using the existing local model environment. A synthetic 800×600 orange image was submitted, approved, described by Qwen2.5-VL 3B, converted into a new 512×512 SD-Turbo image, and described again. The pinned image revision and original adapter implementations were used on MPS. Existing weights were reused, with no download.

Result: completed, two archived WebP/JSON pairs, research exports, final manifest and verified automatic work-PNG cleanup. Approximately 24 seconds from synthetic submission to cleanup. This is a wiring/performance smoke result for this simple image, not a general exhibition throughput estimate.

Temporary output: `/private/var/folders/3b/zh0c6ywn0d75vcjfqcfns3gw0000gn/T/telephone-real-smoke-zu_sx5vt/archive/56e5097ea4fdff01e5bfcba50bb45d56`.

## Browser and QR checks

Opened the real upload page against a temporary loopback server and visually inspected it at a narrow browser viewport. The heading, animated concentric circles, consent text, checkbox and photo action were visible. HTTP upload/status behavior was exercised by automated tests. No physical iPhone/Android NFC tap, camera QR scan or native photo-picker transfer was performed.

Generated `telephone-qr.png` locally using qrcode 8.2 for `https://telephone.brulab.eu`. Physical scan validation remains outstanding. HEIC support was tested using a synthetic HEIF encoding; real iPhone HDR/multiframe compatibility needs a device test.

## Remaining manual setup and live checks

- Prepare the Python model environment in this new checkout, or explicitly run it using a supported existing environment. The Mac launcher searches environments within its own checkout; it does not silently borrow the original checkout's environment.
- Install the optional requirements in the chosen runtime for HEIC decoding and QR regeneration.
- Select the real OneDrive archive folder and keep it available offline. Tests used temporary local archives. Actual OneDrive synchronization, cloud confirmation, institutional retention approval and behavior during File Provider eviction have not been tested.
- Authenticate Cloudflare, create the named tunnel, fill in its UUID/credential path and authorize/create the DNS route for `telephone.brulab.eu`. No Cloudflare credentials were read, no tunnel was created or run, and no DNS was changed.
- Test the public upload and route isolation from mobile data after configuring the tunnel. Configure any Cloudflare edge per-visitor rate controls manually if needed.
- Program NFC tags, print/scan the supplied QR, test real JPEG/HEIC uploads on iPhone and Android, and rehearse operator approval on the external monitor.
- Rehearse interrupted connectivity and forced quit with nonpersonal photos, then recover completed frames. Confirm storage availability and real cloud copies before the exhibition.

The exhibition dashboard is loopback-only and separate from the original controller. Existing display pages remain untouched; exhibition images appear in the private dashboard, which can be shown on an external host monitor. Public tunnel reachability and OneDrive cloud synchronization are not inferred from local readiness.

## Interface revision — physical pre-entry consent

Removed all visible copy, branding and the consent checkbox from the visitor page. The idle interface contains only animated circles and the Choose Photo button. Screen-reader status remains available; visual upload progress, preview and circle state colours remain. Upload metadata now records the organizer's physical pre-entry consent workflow with a null digital consent timestamp, rather than claiming an online agreement. Existing historical records are unchanged.

Validation: JavaScript syntax and diff whitespace checks passed; four targeted tests passed for consent workflow/image validation, full-resolution inference and cleanup, HTTP upload/status, and interrupted uploads. Browser accessibility inspection exposed only the Choose Photo button; screenshot inspection confirmed the circles and button. The local browser preview uses a test adapter without an inference worker.


## Repository placement

The full module, latest minimal visitor interface, tests, documentation, QR image and tunnel template are now in the original repository under `exhibition/`, with `Start-Exhibition.command` at its root. The existing `.venv-mac` can be reused by this launcher. Optional HEIC/QR packages still require installation in the runtime if desired. All existing application files remain unchanged.

Validation after copying into the original repository: `.venv-mac/bin/python -m unittest -q exhibition.tests.test_exhibition test_app test_launch test_capture` completed in 9.402 seconds: 65 tests run, 64 passed and 1 skipped (optional HEIC decoder absent from that environment). HEIC had already passed with the isolated decoder during the earlier full run. All 23 transferred files were checked against the implementation copy; only these destination-placement notes differ. The original app/model/controller/test files have no changes against HEAD. Launcher shell syntax passed.

## Unified Mac launcher

`Start-AI-Telephone.command` is now the primary launcher with three choices: original AI Telephone only, exhibition uploader only, or both. The separate `Start-Exhibition.command` shortcut was removed. Existing command-line arguments and demo/testing shortcuts retain their original route through `launch.py`. Uploader-only means the existing full exhibition pipeline, including its private dashboard and sequential inference worker. Both mode opens the original controller as well; the two apps retain separate feedback loops and storage and serialize model calls using a shared local file lock. The launcher stops the other selected app if either app exits, and forwards Ctrl+C for graceful shutdown.

The original setup workflow prepares any missing packages/models before uploader/both startup. The archive folder can be selected in the Mac folder picker or supplied through `EXHIBITION_ARCHIVE`; `EXHIBITION_TUNNEL_CONFIG` optionally points to an already configured tunnel. No Cloudflare login or DNS changes are automated. Existing Ollama behavior from the original setup is preserved.

Actual checks: the full suite including nine initial launcher tests ran 74 tests in 10.294 seconds: 73 passed, one optional HEIC test skipped. After adding Mac package coverage, all ten launcher tests passed in 0.276 seconds. Tests cover all choices, invalid input, archive cancellation, setup failure, child startup failure, peer failure shutdown, model call exclusion and lock release, the actual shell entrypoint/menu, and a generated temporary ZIP containing the menu modules with executable launcher permissions and no Python caches. Shell syntax and diff whitespace checks passed. Both production apps were not launched together interactively as part of this change; process supervision paths were exercised using test children/mocks. Existing distribution ZIPs were not rebuilt or replaced.

## Corrected upload-only mode and large-photo vision

Option 2 now runs `exhibition.launch --upload-only`, skips the original AI setup entirely, constructs no model adapter, starts no inference worker, and does not start or check Ollama. Only Pillow/HEIC image dependencies are prepared if needed. Operator-approved photos remain queued across restarts and are processed when option 3 is selected. The dashboard identifies upload-only mode explicitly. Existing submissions were not modified during this fix.

The reported HTTP 400 was traced to the local Ollama log: an uploaded 1206×2144 photo required 3390 input tokens, exceeding the original 2048-token context. Exhibition vision now retries only explicit context-overflow rejections, with identical PNG bytes and the same instruction/seed, at a bounded larger context (maximum 32768). Successful per-frame vision options are recorded. Original standalone model code and replay/hash behavior are unchanged. An operator Retry action is available only for failed/interrupted jobs with no completed frame records, preventing duplicate committed research frames.

Actual checks: the full suite ran 84 tests in 10.180 seconds: 83 passed and one optional HEIC test skipped. One additional uploader-dependency regression test passed separately. Tests verify the option-2 setup path never calls model setup, uploader-only main never enters model_service, no adapter is constructed, approval stays queued until AI mode, first-frame retry keeps identity/input, retry rejects previously committed frames, context growth is bounded and retains identical pixels, unrelated HTTP errors are not retried, and the coordinated adapter uses the exhibition context fix. Shell syntax, JavaScript syntax and diff whitespace checks passed.

A real local inference smoke test with a synthetic 1206×2144 photo completed successfully after increasing context to 4096. Its archive record contains the actual context options; archival and verified cleanup succeeded. Temporary archive: `/private/var/folders/3b/zh0c6ywn0d75vcjfqcfns3gw0000gn/T/telephone-context-smoke-j8gk599j/archive/d29f0aec337b6e327f48a9c929358e49`. The user's failed photo/job was retained unchanged, and the currently running old uploader process was not stopped or replaced. Restart the launcher to load these changes.


## Photo send-off animation and demo-day interaction proposal

The visitor's photo tile now flies upward only after an HTTP 201 acknowledgement from the gateway, then reveals a checkmark within the circles. Transfer progress reaching 100% alone does not trigger success. Failed uploads remain retryable. Reduced-motion users receive a short fade, and image formats not previewable by the browser use a generic photo tile. No additional visitor-facing text was added.

Actual checks: `node --check exhibition/web/upload.js`, `node exhibition/tests/test_upload_animation.cjs`, and `git diff --check` passed. The dependency-free client harness exercises confirmed receipt, transport progress before acknowledgement, server rejection, retry availability, reduced-motion completion, preview fallback and object URL cleanup. This change did not rerun AI inference or physical-phone animation tests. The session lock and physical-button flow in README are a design proposal, not implemented behavior.

## Remembered archive folder and automatic dashboard-managed tunnel

The main Mac launcher now remembers the selected archive folder and reuses it on options 2 and 3. Missing/unavailable folders trigger the picker again. `--configure-exhibition` opens the folder/token setup again without adding another menu option. Environment overrides remain available. Dashboard-managed tunnels use a private token file passed through `cloudflared tunnel run --token-file`; locally managed YAML configurations are also supported, mutually exclusively. A missing token/config or missing executable fails before starting servers or inference. Only the launched connector is stopped at shutdown.

Private settings and token storage are under `~/Library/Application Support/AI-Telephone-Exhibition/launcher/`, outside Git and OneDrive. Directory permissions are 700 and file permissions are 600. Raw tokens are absent from preference JSON and process command-line arguments. Initial interactive setup uses hidden input; a blank input can explicitly select a separately managed connector. The credential file is local plaintext protected by filesystem permissions, not app-encrypted.

On this Mac, the previously selected OneDrive archive was saved. The existing authenticated Cloudflare login successfully retrieved the existing token for artificeupload (UUID `15731cd6-dfa2-46e2-a303-db328d45c65f`), and the token was stored privately without displaying it. No tunnel was created, no token rotated, and no DNS or routes modified. A temporary connector started through the same token-file command authenticated successfully (a registered connection was observed), then was stopped. Existing connectors were left running. This verifies connector authentication; no new public photo was submitted during this check and it is not proof of OneDrive cloud synchronization.

Actual checks: the full suite ran 95 tests in 10.266 seconds, with 94 passing and one optional HEIC test skipped. Coverage includes folder persistence without repeated picking, unavailable folders, cancelled reconfiguration, private token permissions, token reuse without repeated prompting, separate-service choice, malformed preference handling, environment overrides, filenames with spaces, absence of raw tokens from process arguments, missing-token failure and all earlier app/launcher/exhibition tests. Initial test-only macOS symlink path expectations were corrected before the successful run. Upload animation checks, launcher shell syntax and whitespace validation also passed.
