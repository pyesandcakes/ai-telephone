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

## Automatic intake, buffered reveals and Windows home worker

The active exhibition launcher now enables automatic intake with no manual photo approval. The first accepted upload reserves the installation across generation and playback, and stale phone tabs are blocked by the same backend check. Generation runs ahead without the previous inter-frame hold. Only the original becomes visible automatically; generated frames stay in the local cache until a Reveal/Space press. Presses do not call models, duplicate presses are debounced and an empty buffer never queues presses. The final image holds for eight seconds before releasing the turn. Interrupted/error sessions retain work and ownership until explicit recovery/end. Session state and last revealed image are restored on restart. The operator has End visitor turn rather than an approval requirement. Physical button hardware remains undecided; Space is the tested prototype trigger.

Added the loopback Windows CUDA worker, bootstrap/launcher, Mac authenticated HTTPS client and one-time `--configure-worker` setup. A configured remote option 3 skips Mac model setup/Ollama and uses the dedicated exhibition pipeline/display, with both generation and vision on the worker. Option 2 remains no-inference. The original standalone application remains unchanged. Worker responses are checksummed; successful operation results are cached by session/content/settings for retry without repeated committed inference. Credentials are not sent on redirects. The GPU path preserves the pinned model/settings/seed logic and holds SD weights in CPU RAM between CUDA calls to avoid deliberately co-resident SD/Qwen GPU memory on a 12-GB RTX 3060. Actual CUDA behavior/performance was not tested here.

Final full-suite run: 105 tests in 15.365 seconds, 104 passed and one optional HEIC test skipped. New end-to-end loopback protocol tests use injected fake models, not the RTX 3060. They verify automatic intake, exclusive ownership, hidden prefetched frames, button-only reveals without inference, debounce, cache-aware final release/cleanup, session restore, error retention, request idempotency, seed-sensitive cache IDs, worker auth/route allowlists, rejection of non-loopback HTTP/redirects, and public isolation of home/display APIs. After adding strict response checksum presence checks, the targeted protocol suite was rerun successfully. Existing app, replay/hash, launcher and capture suites passed. JavaScript and shell syntax, upload animation harness and whitespace checks passed.

Browser verification against a temporary private fake-model display showed Description 1 initially; a single Space press changed it to Description 2 while the precomputed later frame stayed hidden. The temporary browser and server were closed afterward. The final display scales the image to the exhibition screen; no physical button or real participant photo was used for this check.

A Windows package was built at `/private/tmp/ai-telephone-home-worker/AI-Telephone-Windows.zip`, including the home launcher and setup guide, excluding credentials/model weights/caches. No deployment to the actual home PC, home tunnel, new DNS route or Access service-auth application was performed. No remote worker credentials are configured on the Mac yet. The required setup and limitations are documented in `home/README.md`. The HTTPS endpoint must be permitted by the university network; network-policy bypass was not implemented. Until worker setup is completed, option 3 retains its existing local path. No instant-generation or 10-Gbit throughput claims have been established. Large normalized PNGs above the explicit 90-MiB relay limit are refused without resizing; home result-cache retention is manual after archive verification.

## Home-PC OneDrive archival ownership

Remote inference now archives each frame on the home PC immediately after successful vision processing, using WebP quality 92 by default and optional lossless mode. The Windows worker asks for a local OneDrive archive folder once and remembers it in its AppData preferences; `--change-archive` reopens the selector. The PC writes frame manifests, hashes, research exports and button/session logs. The PC's OneDrive desktop client owns cloud upload. The Mac uses a local playback/metadata cache outside OneDrive and skips the Mac folder picker when remote settings are saved. Interaction logs are sent to the PC, or retained locally as pending if ending cached playback offline.

The Mac receives an archival receipt and verifies the PC archive again before normal source-cache cleanup. Verification is fresh rather than served from the inference result cache, so later corruption is detected. Archive writes occur only after a successful interpretation, and committed frames are reused without repeated vision even if RPC metadata changes. The worker's health response identifies its configured archive path; remote launch refuses a worker with no PC archive configured. Local standalone/local-inference modes retain their existing archival behavior.

Atomic writes were corrected for Windows: file flush/fsync, same-directory replace and readback hashing remain, while POSIX-only directory handles are skipped on Windows. The Windows branch was unit-tested, not executed on an actual Windows filesystem.

Actual final suite: 111 tests in 18.447 seconds, 110 passed and one optional HEIC test skipped. Six new tests exercise PC-only WebP/data exports, no Mac WebP archive, research interaction return to the PC, cache cleanup after remote verification, corruption blocking cleanup after an earlier successful check, failed-vision retention, archival idempotency, remembered PC folder and the Windows directory-sync branch. An initial new-path test failure exposed an undefined frame-source variable and was corrected before this successful run. Upload animation, JavaScript/shell syntax and diff checks also passed. The Windows package was rebuilt with the updated worker and guide and checked to exclude credentials/preferences.

No real Windows folder-picker, Windows OneDrive account/cloud-sync, RTX inference or university-to-home test has been performed. The user must install/start the updated worker and select the PC's local OneDrive folder. If the same archive is pinned for offline availability on the Mac, change it to online-only or exclude it there to avoid redundant downloads. The public uploader still runs on the Mac; moving it to the PC for the separately discussed single-tunnel design is not part of this archive change.

## Full PC host and lightweight Mac display station

The new Windows `pc_host` owns the public uploader, session manager, exclusive visitor lock, local CUDA/vision pipeline, hidden cache, research events and OneDrive archive. `Start-Exhibition-PC.cmd` is the primary Windows launcher; the older home-worker entry point now starts the same full host via the updated bootstrap. The host can remember/start a PC-side tunnel token, or use a separately managed Windows cloudflared service. Its public port is 8780; its private authenticated control port is 8781. No standalone image/model API is started in this mode. A cross-platform instance lock protects the host profile; the Windows-specific lock branch still needs a real Windows test.

The Mac is now a standard-library display/button client after `--configure-host` pairing creates a `pc-host` profile. Option 3 starts no uploader, cloudflared, image dependency setup, Torch, Ollama or inference. Option 2 opens the PC-hosted visitor page. Option 1 preserves the original standalone app. Legacy profiles remain compatible until explicitly re-paired. Host credentials remain in Python/local private preferences and are not given to browser JavaScript.

The PC creates small display WebPs only after vision, independently of canonical inference pixels/archival choices. The Mac verifies their hashes and caches one active visitor session. A button advances the local cache immediately and persists a frame-numbered event outbox; authenticated acknowledgements update PC state later. Expected frame numbers/session IDs make retries idempotent and prevent stale End commands from ending a different visitor. Cached offline playback and the pending press queue survive restart. The PC holds session ownership until synchronization or explicit operator intervention. Separate image/text/combined local display pages share the same position; BroadcastChannel refreshes other windows immediately, with polling as fallback. Space remains the prototype physical-button input.

Final full-suite run: 121 tests in 27.891 seconds, 120 passed and one optional HEIC test skipped. New PC-host/client tests use fake models and real loopback HTTP servers. They cover PC-owned generation/archival, Mac download/reveal only, offline outbox/restart/replay exactly once, stale End safety, public/private cache/control isolation, empty-buffer behavior, corruption blocking reveal, no local client uploader route, and a fresh Python process importing the display client without PIL/Torch/Diffusers/prepare/app/queue_manager. Launcher tests verify no folder picker, tunnel setup or image/model environment setup runs for the paired Mac thin client.

Browser verification against temporary fake PC/client servers opened separate image and text pages. Text initially showed Description 1; pressing Space in the image page changed the text page to Description 2. Temporary tabs and servers were closed. This was not a physical HDMI, USB-button, CUDA or university-network test. Shell/JavaScript syntax, animation harness and whitespace checks passed. Original app/model/replay tests remain passing; original app.py/models.py/image_worker.py are unchanged.

The Windows package was rebuilt with the new host/client, launchers and migration guide, excluding credentials/model weights/caches. Actual migration is not complete: no Windows deployment, new Access application/policy, DNS route change, connector move, HDMI hardware test or real RTX performance test was performed. The Mac's existing connector must be stopped before the same tunnel token is run on Windows. The private control hostname must point to Windows port 8781 and be Access Service Auth protected. Only then should the Mac be paired with `--configure-host`. Both applications and the single-tunnel setup are documented in home/README.md. Existing Mac data/services were left intact.

## Upload handoff and private operator dashboard — 2026-12-02

Code inspection identified misleading completion feedback (XHR byte progress reaches 100 before acceptance), invisible upload errors leaving the full bar visible, concurrent phones starting full transfers before visitor ownership is assigned, a 15-second server body deadline, and successful phones not following turn closure. No live Cloudflare trace or original failed request was captured, so these explain reproducible code paths rather than proving the cause of every reported incident.

Phones now claim a three-minute, capability-bound reservation after selecting a photo. Other phones are rejected before body transfer. Only the identity hash is retained in committed job metadata. Lost acknowledgements and reloads reconcile to the same persisted receipt; no automatic duplicate inference occurs. Expired/released reservations cannot commit a late photo. Body reception allows two minutes. Image decoding no longer holds the manager lock, and archive directory scans no longer hold that lock. Byte progress is capped at 95 until confirmation, failures are visible and reset the bar, and the upward animation still requires a confirmed receipt. Turn closure returns the phone to Choose Photo. Operator End can release an abandoned reservation. Pausing intake does not stall an already accepted automatic turn.

The operator dashboard now presents Next image, End turn and one Pause/Resume toggle. Screen choices and configuration/history are expandable. A browser without an application token can enter the PC control key once per tab session, after Cloudflare Access login. Remote browser reveal/end requests use the session-bound display-action API; the Mac follows the PC reveal position. Access identity headers alone never replace application authentication. The guide now specifies both an email Allow policy for people and a separate Service Auth policy for the Mac on telephone-control.brulab.eu, routed to Windows loopback port 8781 through the existing tunnel.

Final regression run: 131 Python tests passed in 33.699 seconds. This includes nine new real-HTTP upload/session tests and an additional private operator/Mac synchronization test; simulated models are used for host tests. JavaScript upload tests passed for claim contention, 95%-until-confirmation, visible error reset, lost-ack reconciliation, closed-turn reset, reload and reduced motion. A separate dashboard harness passed browser unlocking, authenticated requests, simplified controls, and a session-bound remote reveal. JavaScript/Python syntax and git whitespace checks passed. Original application/model/replay code is unchanged.

The Windows and Mac source packages were rebuilt under downloads/. Live Windows/CUDA installation, two physical phones through Cloudflare, Access email/service-token policies, actual DNS/private route publication, OneDrive cloud synchronization and HDMI/button hardware remain manual checks. No DNS, Cloudflare policies, running user host, tunnel connector or archive data were changed by this patch. Stop the old host before replacing source files and restarting the updated launcher; keep private AppData settings and existing archives.

## NFC invitation access — 2026-12-02

The PC launcher now creates/reuses an upload-only invitation under its private AppData work directory, writes the full NFC/QR URL to nfc-url.txt, and logs only that file's location. --rotate-invite replaces the key and invalidates existing visitor cookies. Config representation omits the invitation key. The public gate uses a fragment-based invitation exchange, removes the fragment from the address, then issues a four-hour signed HttpOnly, SameSite=Strict cookie (Secure for the public hostname; literal-loopback HTTP is supported for local testing). The uninvited root serves a locked landing page; upload, claim, health and receipt routes reject unauthenticated callers. Operator authentication is independent and still requires the PC control key behind the planned Access application. No invitation is included in source packages or research metadata.

This implements the requested no-account NFC entry as an application gate, not a Cloudflare Access URL-token feature. Official Access service-token authentication requires headers. The guide explicitly says not to add a standard Access login/Service Auth challenge to the upload frontend, because that would block the invitation exchange before it can run. Literal Access enforcement on an upload origin would require an additional Worker gateway/protected-origin deployment, which was not created. Operator Access setup remains separate. A shared NFC link is copyable and is not proof of physical presence.

Full Python regression suite: 135 tests passed in 35.251 seconds. New real-HTTP checks cover locked root/API/upload routes, valid invitation/cookie upload, wrong invitation, forged/expired/rotated cookies, visitor-cookie rejection on the operator API, and invitation-file persistence/replacement. JavaScript invitation harness passed fragment exchange, address cleanup, automatic entry, bare-URL lock and invalid-link behavior; existing upload and operator harnesses also passed. Syntax/whitespace and rebuilt source package checks passed. Actual Windows/browser NFC tap, public TLS cookies, DNS/Access policies and Cloudflare live connectivity remain to be tested. The currently running older Windows installation is not updated automatically.

## Live private-route diagnosis — 2026-12-02

After the operator route was published, public DNS resolved it while the Mac system resolver still returned a negative lookup. A diagnostic-only resolver override used the public A record for this hostname in one Python process, preserving the original HTTPS hostname, certificate verification and Access headers. No system DNS settings were changed.

The default Python user agent received Cloudflare HTTP 403/error 1010. The private client now sends the honest application identifier AI-Telephone-Exhibition/1.0 and an application/json Accept header, following Cloudflare's documented guidance. With that identifier, unauthenticated requests redirected to authentication; the saved service credentials reached the PC application, which returned HTTP 401 JSON with the application's response checksum. This establishes that the saved Access service credential passed the edge but the application's PC control key was rejected. The user must re-pair with the actual running Windows host worker.key contents and restart the Mac client. Successful authenticated host/buffer retrieval is still pending that correction.

The client now distinguishes application control-key rejection, Cloudflare Access credential rejection and error 1010. All 19 targeted PC-host/remote-client tests passed in 16.534 seconds, including the application identifier and each error category. Source packages were rebuilt. Reference: https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/error-1010/

## Paired Mac launcher labels — 2026-12-02

The menu now reads the existing profile before showing its choices. In PC-host mode it explicitly lists standalone local AI as option 1, opening the PC upload website as option 2, and connecting exhibition screens/button to the PC as option 3, with a statement that AI/uploads/archive/tunnel remain on the PC. Unpaired/local mode retains its original three choices. Launch dispatch is unchanged: the existing PC-host branch starts only exhibition.display_client for option 3. All 15 launcher tests passed in 0.303 seconds, including the no-model/no-tunnel/no-archive-picker PC profile checks. Manual noninteractive selection with the user's paired profile printed the correct display-only menu. Packages rebuilt; an already-open menu needs restarting to show the new wording.

## Phone photo format and resolution compatibility — 2026-12-02

A screenshot reported the former combined "Unsupported image or too many pixels" error. The original rejected photo was not attached, so its exact decoded type/resolution is unconfirmed. A valid two-image JPEG/MPO fixture reproduced that exact rejection at only 32x24 pixels: the allowlist rejected Pillow's MPO classification. The patch accepts the primary visible MPO image without using auxiliary gain-map images as separate submissions, preserves canonical orientation/RGB normalization and strips metadata. The bounded default is now 64 million pixels (30 MB encoded upload limit unchanged), allowing typical 48 MP phone photos. The legacy private PNG relay limit is aligned at 64 MP. Format rejection, resolution rejection and decompression-safety rejection have distinct messages. No source resizing was introduced before inference. Job metadata now records decoded upload format, source dimensions and normalized dimensions. Original app/model/replay code is unchanged.

The stale "Ending this turn…" action notice now clears when the refreshed dashboard has no active visitor. This is separate from network health and queue ownership; it does not change session dispatch.

Full suite: 140 Python tests passed in 37.668 seconds. Coverage includes an actual MPO primary frame with orientation/private EXIF, byte-for-byte normalized visible pixels, an actual 8064x6048 JPEG accepted without resizing, separate format/resolution rejection, and real HTTP MPO intake with source metadata. Existing HEIC, pixel/storage/byte limits, concurrent reservations, archive/hash/recovery, remote/private access, offline display, launcher and original application regressions passed. All three JavaScript harnesses and syntax/whitespace checks passed. Mac and Windows ZIPs rebuilt and checked against the changed sources; no credentials/cache/model environments included.

The currently running Windows host has not been replaced by this Mac-side patch. Update its source and restart the existing host after the current turn finishes, retaining AppData settings/keys/NFC URL/model environment/archives. No DNS/Access modification is required. Actual retry of the user's original failed phone photo remains a live Windows check. A screenshot/smaller ordinary JPEG is a temporary test input, not a reconstruction of the original upload.

## Operator progress and HDMI full-screen controls — 2026-12-02

Added a current-turn preparation meter using completed ready frames divided by the
turn's snapshotted iteration count, including the original interpretation. It is
completion-based, not a time estimate or per-diffusion-step percentage. The thin
client now preserves the PC ready count separately from downloaded cache frames;
reveal availability still depends on the verified local cache. Disconnected state
labels the percentage as last reported. Tests cover 100%, 3/6=50%, a Mac with only
one of three prepared frames downloaded, and hiding the meter without an active
visitor. The existing PC dashboard payload already supplies the necessary counts.

All image/text/combined routes include a native Fullscreen API control with F to
toggle, Esc/native-change synchronization, WebKit compatibility, rejected/API-
unavailable fallback text, idle toolbar/cursor hiding and unchanged Space reveal.
Fullscreen layout constrains image/caption regions to the viewport. The full-screen
script is allowed on private PC and local Mac display routes, not the public gateway.
No inference settings, canonical pixels, replay/hash logic, queue or archive behavior
changed. The full-screen action requires a gesture in each display window.

Full Python regression suite: 141 tests passed in 38.309 seconds. Dashboard,
fullscreen, invitation and upload JavaScript harnesses passed. The fullscreen
harness covers native/WebKit entry and exit, browser Esc state changes, held F and
modifier handling, idle controls, Space preservation and unsupported/rejected API
fallbacks. Syntax and whitespace checks passed.

An isolated fake host preview visibly showed Preparation 50% / 3 of 6 in the browser.
Image-only, text-only and combined pages exposed the full-screen control with their
correct content. The embedded browser denied native full screen and displayed the
intended fallback; native physical HDMI/browser full-screen entry remains a manual
check. Test tabs and the isolated preview server were closed. The user's live host,
visitor session, credentials and Cloudflare setup were not altered.

Source packages were built separately under /private/tmp/ai-telephone-progress,
leaving the user's existing deletion of downloads/AI-Telephone-Windows.zip and
unrelated .DS_Store change untouched. Applying source files and restarting the
running Mac/PC instances is still needed for those processes to load this update.


## Early photo reference — 2026-12-02

Added the requested selectable Slow drift mode to the PC host and operator UI.
Frames 2–4 use the original upload as an image-to-image reference at strengths
0.35/0.50/0.75 with four requested steps (1/2/3 effective steps). Each prompt
continues to use the previous frame's description, and later frames return to
text-to-image. The mode is saved for future turns and snapshotted per job; old
jobs without a mode remain text-only. Unsupported adapters fail explicitly.
The operator Space shortcut ignores the new selector while it has focus.

The conditioning image is a separate padded 512×512 RGB copy. Original input,
vision input, original application modules, seed progression and canonical hashes
are unchanged. Manifest/records/CSV record the policy, method, strengths and
reference/conditioning hashes. The image-to-image pipeline shares checkpoint
components; CUDA cleanup and conservative offloading remain in place.

150 Python tests passed in 39.051 seconds, including nine new appearance tests
covering the exact schedule, feedback prompts, source preservation, persistence,
old-job compatibility, component reuse, CUDA cleanup and invalid strengths. All
four JavaScript harnesses passed. An actual pinned SD-Turbo/Diffusers 0.35.1
image-to-image smoke on Mac MPS produced finite 512×512 output and confirmed
shared UNet/VAE object identity. It used synthetic input, not a face quality test.
Its 17.64-second load/inference total is not an RTX 3060 benchmark. Actual Windows
CUDA timing and likeness remain manual checks after deployment. No live visitor
session or tunnel was changed. Packages are built under /private/tmp/ai-telephone-
slow-drift; existing unrelated repository changes are preserved.


## Reliability, timings and browser cache — 2026-12-04

Full Python regression suite: 156 tests passed in 38.754 seconds. Focused tests
cover exact long-caption token coverage/masks, native short-caption behavior,
Ollama timing preservation, slow-import retry without installation and failed-
repair stopping with the original error. Existing inference/canonical pixels,
photo-reference schedule, seeded feedback, archive and remote receipts remain
covered. Model original modules app.py/models.py/image_worker.py are unchanged.
The original launcher alone gains clearer diagnostics and bounded repair.

Dashboard, display cache, fullscreen, invitation and upload JavaScript harnesses
passed. Display tests verify prefetch before a press, decode before DOM insertion,
reuse of the decoded next image without a second fetch, authentication, session
cleanup, a six-image bound and no image fetch on the text-only page. HTTP tests
verify authenticated private Mac buffer/cache access, stale session rejection,
public/upload separation and that prefetch does not reveal frames.

Actual cached pinned SD-Turbo on Mac MPS accepted a 108-token caption through
two CLIP windows in both text-to-image and photo-reference modes; both outputs
were finite. The loaded UNet used AttnProcessor2_0. This is a compatibility smoke,
not an RTX 3060 speed or face-likeness benchmark. No new weights were downloaded.
The first restricted execution could not access MPS; rerunning with permitted
GPU access succeeded.

Safari visibly displayed the combined portrait layout with the full long caption
fitting alongside the photo. The embedded browser could not reach the isolated
loopback preview; Safari could. Native fullscreen entry was unavailable and showed
the supported fallback. A manual synthetic-fixture reveal initially failed because
the preview lacked durable source frames; the HTTP/browser harnesses use complete
fixtures and passed. Actual physical HDMI and Windows GPU timing remain manual
checks after applying the update. No live PC, visitor session, tunnel or credentials
were changed.


## Classic ESP32 BLE button — 2026-12-05

Added a standalone PlatformIO project under hardware/ble-button without modifying
the root platformio.ini or src/main.cpp radar sketch. Espressif32 6.12.0 selects
Arduino-ESP32 2.0.17 and its built-in BLE library; no third-party keyboard library
is needed. The device advertises as AI Telephone Button, uses bonded encrypted
HID keyboard reports, and requests a 15–30 ms connection interval (host-controlled).
Default dry-contact switch wiring: GPIO27 to GND with INPUT_PULLUP. Status LED is
disabled until a suitable output is explicitly configured. Battery level is not
measured. No Wi-Fi credentials, application tokens or model changes are involved.

Native C++ state tests passed for 25 ms debounce, one 35 ms key pulse, no held
repeat, 650 ms spam/cooldown discard, disconnected presses, reconnect-held, boot-
held and unsigned millis rollover. A successful ESP32 release build used 39,132
bytes static RAM and 1,132,185 bytes flash. The final HID-info flags use 0x02
(normally connectable without claiming remote wake); the final rebuild also passed. No hardware upload was performed.
Physical pairing, automatic Mac reconnection, bank runtime/range, and end-to-end
latency remain hardware checks. HID notification subscription is not proof of
browser focus, prepared-frame availability or display success. Existing application
Space handling/650 ms lockout is unchanged.


## Separate hardware project location — 2026-12-05

Moved the button into top-level hardware/ai-telephone-button at the user's request.
It owns its platformio.ini, src/, include/, tests/ and wiring/pairing README. The
repository-root LD2450 radar files remain unchanged. A clean PlatformIO build from
the new folder passed in 8.00 seconds, using 39,132 static RAM bytes and 1,132,185
flash bytes. The native press-state tests passed again. Project download packaging
includes the standalone hardware source while excluding .pio build caches.
