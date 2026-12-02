# AI Telephone Exhibition Mode

An isolated uploader and optional inference runtime using the original vision instruction, pinned image revision and seed progression. Exhibition vision increases its context window only after an explicit context-overflow rejection, without resizing or re-encoding inference pixels; the actual vision options are recorded per frame. No changes to the original app, controller, replay, model adapters or run files. Start the original app with its original launcher as before.

## Start on Mac

Use Python 3.11 or 3.12 and the original model environment. In this checkout, prepare it once:

```sh
python3.11 launch.py --mode setup
```

This original setup command installs dependencies and downloads missing models. Then install optional iPhone HEIC decoding and QR generation into that environment:

```sh
.runtime/darwin-arm64/bin/python -m pip install -r exhibition/requirements-optional.txt
```

Use `.runtime/darwin-x86_64/bin/python` on Intel, or `.venv-mac/bin/python` for the older environment. Do not copy virtual environments between checkouts.

Double-click the existing `Start-AI-Telephone.command`. It offers:

1. **AI Telephone only** — the original application.
2. **Exhibition uploader only** — upload gateway and moderation queue only. No Ollama startup, model setup, model downloads or AI inference. Approved photos wait for option 3.
3. **Both** — original AI Telephone controls plus the exhibition uploader/dashboard and exhibition AI processing.

Options 2 and 3 remember the selected OneDrive archive folder in private launcher preferences outside the repository. The folder picker appears only on first setup, when the saved folder is unavailable, or when reconfiguring. `EXHIBITION_ARCHIVE` overrides the saved choice for that launch. Option 2 reuses an existing Python environment or prepares a small uploader environment with Pillow and HEIC decoding only. Option 3 uses the existing AI setup to prepare any missing model dependencies/weights, then starts the chosen apps. Option 3 serializes model calls across both apps so they cannot perform inference simultaneously; each keeps its own feedback loop and storage. Press Ctrl+C in the launcher terminal to stop both safely. If either app exits, the other is stopped too. The uploader's visitor interface remains only the circles and Choose Photo button.

For a dashboard-managed tunnel such as `artificeupload`, the launcher remembers a private token-file path and starts the connector automatically with options 2 or 3. First-time setup accepts the token using hidden terminal input; if already configured, no token prompt appears. Set `EXHIBITION_TUNNEL_TOKEN_FILE` to override the token file for one launch. For locally managed tunnels, `EXHIBITION_TUNNEL_CONFIG` can point to an existing YAML configuration instead. No login, tunnel creation or DNS changes happen automatically. Explicit command-line arguments to `Start-AI-Telephone.command` still go to the original launcher, preserving the existing demo/testing shortcuts.

Choose an existing local OneDrive archive folder on first setup; subsequent launches reuse it. Keep work storage outside OneDrive; default: `~/Library/Application Support/AI-Telephone-Exhibition`. Only the AI options use the original model setup workflow, which can download missing dependencies/models and starts Ollama if needed. The direct `python -m exhibition.launch` command starts a loopback Ollama service if needed, stops only the service it started, and requires models to be prepared already. Already running Ollama is left running.

Launcher preferences live under `~/Library/Application Support/AI-Telephone-Exhibition/launcher/`. The directory is mode 700; `settings.json` and `cloudflare.token` are mode 600. Tokens are stored as a private local file, not in Git, OneDrive, command-line arguments or settings JSON. The credential is not encrypted by the app. The launcher stops only the connector it starts; independently installed Cloudflare services/connectors remain running. It never authenticates the account, creates a tunnel, rotates a token, changes routes or modifies DNS on launch.

To change the remembered folder or token:

```sh
bash Start-AI-Telephone.command --configure-exhibition
```

In the folder picker choose the new folder; at the hidden token prompt, Return keeps an existing token. If no token is configured, Return records that Cloudflare is managed separately and skips automatic connector startup. Reconfiguration can later switch that choice. Ordinary first-time setup requires a terminal so hidden token entry is available.

For explicit configuration, export `EXHIBITION_ARCHIVE` or launch with the prepared environment:

```sh
python -m exhibition.launch --upload-only --archive "/absolute/path/to/OneDrive/AI-Telephone-Archive/Demo-Day"
python -m exhibition.launch --archive "/absolute/path/to/archive" --check
python -m exhibition.launch --archive "/absolute/path/to/archive" --lossless
```

`--check` does not start Ollama or download models. The normal launcher opens the authenticated operator link. Do not share that link. Ctrl+C shuts down the gateway and tunnel, then waits for in-flight model work. A forced quit may require recovery on the next launch.

## Visitor experience and operator controls

Program NFC tags with `https://telephone.brulab.eu`. The QR fallback must encode exactly the same URL. After installing optional requirements, use the supplied `telephone-qr.png`, or generate it locally:

```sh
python -m exhibition.signage --output /absolute/path/to/telephone-qr.png
```

The upload page shows only animated circles and the Choose Photo button, with a native photo picker, preview and real transfer progress. After the server confirms receipt, the photo tile lifts and flies upward, followed by a small checkmark; failed transfers never show the success animation. Reduced-motion mode uses a short fade. If the browser cannot preview the image format, a generic photo tile flies up instead. Status messages remain available to screen readers. Physical consent is collected by the organizer before exhibition entry; the upload records that external workflow, not an online agreement or a verified signature. The physical signature and its timestamp remain in the organizer’s external records. No account or app. Photos always await operator approval before inference or display. In upload-only mode, approval queues a photo but never starts inference; switch to option 3 to process the saved queue. Uploaded pixels stay in the local work folder until interpretation, so upload-only does not yet create compressed research frames in OneDrive. JPEG, PNG and WebP work with Pillow; HEIC/HEIF require pillow-heif. Without the decoder, visitors receive a conversion suggestion. No client-side downscaling or lossy re-encoding is applied. Limits: 30 MiB, 40 million decoded pixels, 12 outstanding submissions. Large unsupported files get an explicit error rather than silent quality degradation.

Open the printed private link on the Mac at port 8781. Preview photos privately, approve/reject, pause submissions and queue processing, change the next approvals' iteration count, stop the active turn, reject waiting photos, reset the current display, retry failed runs with no completed frames, recover interrupted archives and clean stopped runs. Retry retains the submission ID and original pixels, and is refused when frames have already been committed to avoid repeating research output. Default: 6 total interpreted frames, including the uploaded photo. Stopping waits for the current model call; a completed interpretation can still be archived and published. No model call is forcibly killed.

The dashboard shows the live image and interpretation and can serve as the installation display on the host's external monitor. It is intentionally loopback-only; this module does not add unauthenticated LAN display access.

## Public isolation and Cloudflare

| Socket | Purpose | Tunnel exposure |
| --- | --- | --- |
| 127.0.0.1:8780 | Static upload assets, `/upload`, `/status/<random-receipt>`, `/health` | Only this socket |
| 127.0.0.1:8781 | Private moderation, dashboard and interpreted image | Never |
| Original app / Ollama | Existing controller and inference | Never |

Public routes are an exact allowlist with no filesystem passthrough or administrative proxy. Public receipt lookup exposes only a coarse status. Request byte limits, decoded pixel limits, 15-second read timeout, eight concurrent handlers per socket, queue bounds and a 30-upload/minute per-peer budget protect the origin. Forwarded client IP headers are deliberately ignored. All Cloudflare requests normally share loopback: the origin budget therefore applies to the whole exhibition. Add per-visitor rate controls at Cloudflare if needed; do not make those headers trusted on an unprotected listener. Uploaded filenames and raw request IPs are not retained.

`brulab.eu` is already managed by Cloudflare. No credentials were accessed and no DNS changes were performed. Use the [official named tunnel setup guide](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/local-management/create-local-tunnel/). These are manual setup steps, not commands run by this implementation:

```sh
brew install cloudflared
cloudflared tunnel login
cloudflared tunnel create ai-telephone-exhibition
```

Copy `exhibition/tunnel/config.example.yml` outside the repository. Replace the tunnel UUID and absolute credential path. Keep the sole hostname `telephone.brulab.eu`, origin `http://127.0.0.1:8780`, and final 404 rule. Do not point the tunnel at the dashboard, original controller or Ollama. Do not commit credentials.

Only after authorizing the DNS change, run:

```sh
cloudflared tunnel route dns ai-telephone-exhibition telephone.brulab.eu
cloudflared tunnel --config /absolute/path/to/exhibition-tunnel.yml ingress validate
cloudflared tunnel --config /absolute/path/to/exhibition-tunnel.yml run ai-telephone-exhibition
```

For dashboard-managed tunnels, keep the published application route in Cloudflare pointed only at `http://127.0.0.1:8780`; a local YAML file is unnecessary. The primary Mac launcher uses the saved token file automatically. The direct runtime also accepts `--tunnel-token-file /absolute/path/to/token-file`. Never pass both token-file and YAML options.

For a locally managed tunnel, the direct runtime can manage the preconfigured tunnel process:

```sh
python -m exhibition.launch --archive "/absolute/path/to/archive" --tunnel-config /absolute/path/to/exhibition-tunnel.yml
```

This flag starts only an already configured tunnel; it does not authenticate, create tunnels, or modify DNS. A stopped tunnel is reported in the terminal. The dashboard's accepting status is local readiness, not proof of public reachability. Verify the real public URL on mobile data and confirm `/api/dashboard`, `/api/admin`, `/api/chat`, `/frame.png` and saved-run paths do not expose anything. The domain root remains unused by this setup.

## Image quality, archives and research

Uploads are decoded, oriented and converted to RGB PNG at original dimensions, with EXIF/GPS and other image metadata removed. RGB normalization follows the original adapter contract; HDR/colour-profile exact reproduction is not promised. Inference receives these PNG bytes. Only after vision returns is the frame archived to WebP. Generated dimensions are preserved. Defaults: quality 92, uploaded archive longest edge 2048. `--quality`, `--upload-edge` (0 disables resize), `--lossless`, `--queue-limit` and `--iterations` are configurable. Lossless mode also disables uploaded archival resizing and preserves normalized RGB pixels.

Each completed frame is first saved in local work storage, then compressed into a temporary file beside its destination, fsynced, readback-hashed and atomically renamed. The archived per-frame JSON is the completion marker. Interrupted partial files are not treated as committed. A subsequent recovery overwrites the same frame paths idempotently; it never feeds archived pixels back into inference or automatically restarts a run.

The archive contains:

- Per anonymous run: `manifest.json`, numbered WebP and JSON pairs; recovery metadata if interrupted.
- Rebuildable `master_dataset.csv`, `interpretations.jsonl`, `prompts.txt`, `events.jsonl` and `session.json`, refreshed after each frame.
- Full prompts/captions, actual per-frame vision options (including context length), timestamps, consent workflow wording/version/source (physical signature time is recorded externally), operator moderation time, settings, seeds, model revision, local package/Ollama/model versions, durations, source/compressed sizes and separate inference/archive SHA-256 hashes.

CSV text cells beginning with formula characters are escaped; JSON retains exact text. Events are a derived frame archival ledger, not proof of cloud synchronization. No participant identity is collected. Rejected photos are deleted locally and never sent to vision; their local consent/status record remains.

Successful completed runs automatically remove owned work PNGs only after verifying every committed inference hash and archived WebP hash. Stopped runs retain their originals until the operator chooses cleanup. Model/compression/archive failures retain work files and block automatic queue capacity reuse for that failed item. Recovery archives committed frames without repeating inference. If no completed frame exists, recovery records the interruption but cleanup refuses to discard the input. Preserve that input for investigation; do not manually delete files while the app is running.

The compact exhibition archive is explicitly **not an original-app replay archive**. Original `runs/` manifests, PNGs, completion markers, hashes and replay behavior remain unchanged. Lossy WebP cannot reproduce original inference bytes; use lossless mode for normalized pixel fidelity, and preserve local sources separately if exact file-byte reproducibility is needed.

OneDrive's desktop client handles cloud synchronization. A verified local write is not confirmed cloud upload. Use an existing local folder, keep it available offline, ensure free disk space, check the OneDrive app for sync errors, and verify files from another device before deleting a research copy. No Microsoft API credentials are used.

## Tests and demo-day checks

```sh
python -m unittest -v exhibition.tests.test_exhibition exhibition.tests.test_start exhibition.tests.test_settings exhibition.tests.test_vision test_app test_launch test_capture
bash -n Start-AI-Telephone.command
node --check exhibition/web/upload.js
node --check exhibition/web/dashboard.js
```

See `VALIDATION.md` here for actual execution results and remaining live checks. Before demo day, test iPhone/Android NFC and QR, HEIC, actual public upload on mobile data, moderation on the external display, disk pressure, disconnect/reconnect, OneDrive cloud sync and recovery after forced quit. Use test photos with no personal information.

Large-photo troubleshooting: exhibition vision begins with the original 2048-token context. If Ollama explicitly reports that the photo requires more, it retries once at the smallest power-of-two context covering the reported input plus output budget, capped at 32768 tokens. It does not reduce photo dimensions. Other failures are reported with the model error rather than repeatedly retried. The standalone original application retains its existing vision settings.

## Proposed button-driven demo-day flow (not implemented yet)

The upload send-off animation is implemented. The following session-lock and physical-button design is a proposal; the current AI worker still runs its configured iterations automatically. Button hardware has not been selected. Prototype the input using a single keyboard trigger first, then map a USB button or microcontroller to that same action.

1. **Open for a visitor.** Physical consent is handled at entry. The installation indicates it is ready, the physical button is unarmed, and the phone page accepts a photo.
2. **Photo received and reserved.** The first valid accepted upload atomically reserves the session. It receives the send-off animation. Further uploads are refused while the reservation is active, including attempts from already-open browser pages. Do not retain a hidden queue of strangers' photos. The phone's existing photo action is disabled while occupied, with screen-reader status; the big installation screen explains that a turn is in progress.
3. **Private approval.** The operator sees the photo on the laptop dashboard and approves or rejects it. Rejection releases the session. Approval is separate from the physical consent record and is never a visitor-facing step.
4. **Prepare the original.** After approval, show the original on the installation and interpret it once locally. Archive it only after that interpretation. Arm/light the button when the first transformation is ready to be requested.
5. **One press, one transformation.** Each accepted press generates the next image from the preceding description, interprets that generated image, archives the completed frame and reveals the result. Disable the trigger immediately during processing. Ignore held-button repeats and additional presses; never accumulate presses into a backlog. Use real processing activity for the screen animation and a clear ready light when another press is possible.
6. **Finish and release.** Start with five transformations plus the original (six frames total). The operator can end a turn sooner. A configurable inactivity timeout should apply only when waiting for input, not during inference. On completion, leave the final image visible briefly, then release the upload reservation and reset for the next person.

Only one active session may own the installation. Refreshing a phone page, losing its connection or opening another tab must not release that ownership. An interrupted or errored turn remains operator-controlled until recovery or an explicit end-session action; do not silently give it to the next upload. The operator needs always-available Pause intake, Approve, Reject, End turn, Recover and Reset controls.

During the event, option 3 is the intended AI-plus-uploader mode. Option 2 remains useful for testing upload/network behavior without running AI. This proposed visitor workflow should use the dedicated exhibition pipeline and display; starting an independent experiment from the original controller during a visitor's turn would create a second session and should be avoided or blocked in demo-day mode. Neither that interlock nor physical-button stepping is currently implemented.

Research records for the future button mode should include session ownership, upload/approval times, each accepted or ignored press and its reason, ready/busy durations, frame linkage, and the ending reason. Record this as interaction data without collecting a participant identity. OneDrive continues receiving only post-inference archived frames through its desktop client.
