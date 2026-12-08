# AI Telephone Exhibition Mode

SUNMI collection: confirmed uploads now end with a persistent barcode ticket (tap it for QR fallback). The
operator scans it on the Android terminal, the visitor selects a generated image,
and the PC renders the exact receipt preview for native SUNMI printing. Collection
uses committed local archives and works after playback cleanup. See
[SUNMI setup and recovery](../sunmi-terminal/README.md) and
[collection validation](COLLECTION-VALIDATION.md). The existing PC inference and
Mac display responsibilities remain unchanged.

> Current demo-day architecture: the Windows PC hosts the uploader, session manager, inference and OneDrive archive. The Mac is a standard-library display/button client with a verified playback cache. Start with [home/README.md](home/README.md) for migration and setup. The local and per-image remote modes below remain compatibility paths; the PC-host mode is activated with `--configure-host`.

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
2. **Exhibition uploader only** — upload gateway and automatic intake queue only. No Ollama startup, model setup, model downloads or AI inference. The current visitor’s photo waits for option 3.
3. **Both** — uploader plus exhibition AI generation. When a home worker is configured, generation and vision run there; the Mac only uploads, caches, displays and archives. Without a worker configured, the existing local model path remains available.

In local mode, options 2 and 3 remember the selected OneDrive archive folder in private launcher preferences outside the repository. The folder picker appears only on first setup, when the saved folder is unavailable, or when reconfiguring. `EXHIBITION_ARCHIVE` overrides the saved choice for that launch. Option 2 reuses an existing Python environment or prepares a small uploader environment with Pillow and HEIC decoding only. Option 3 uses the existing AI setup to prepare any missing model dependencies/weights, then starts the chosen apps. Option 3 serializes model calls across both apps so they cannot perform inference simultaneously; each keeps its own feedback loop and storage. Press Ctrl+C in the launcher terminal to stop both safely. If either app exits, the other is stopped too. The uploader's visitor interface remains only the circles and Choose Photo button.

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

The upload page shows only animated circles and the Choose Photo button, with a native photo picker, preview and real transfer progress. After the server confirms receipt, the photo tile lifts and flies upward, followed by a small checkmark; failed transfers never show the success animation. Reduced-motion mode uses a short fade. If the browser cannot preview the image format, a generic photo tile flies up instead. Status messages remain available to screen readers. Physical consent is collected by the organizer before exhibition entry; the upload records that external workflow, not an online agreement or a verified signature. The physical signature and its timestamp remain in the organizer’s external records. No account or app. Valid photos are accepted automatically, with no approval step. One visitor reserves the installation until the turn ends. In upload-only mode, the photo stays queued without inference; switch to option 3 to generate the sequence. Uploaded pixels stay in the local work folder until interpretation, so upload-only does not yet create compressed research frames in OneDrive. JPEG, PNG and WebP work with Pillow; HEIC/HEIF require pillow-heif. Without the decoder, visitors receive a conversion suggestion. No client-side downscaling or lossy re-encoding is applied. Limits: 30 MiB, 40 million decoded pixels, 12 outstanding submissions. Large unsupported files get an explicit error rather than silent quality degradation.

Open the printed private link on the Mac at port 8781. Inspect the current visitor, pause submissions and queue processing, change the next approvals' iteration count, stop the active turn, reject waiting photos, reset the current display, retry failed runs with no completed frames, recover interrupted archives and clean stopped runs. Retry retains the submission ID and original pixels, and is refused when frames have already been committed to avoid repeating research output. Default: 6 total interpreted frames, including the uploaded photo. Stopping waits for the current model call; a completed interpretation can still be archived and published. No model call is forcibly killed.

The dashboard controls the turn; Open exhibition display opens a separate clean big-screen page. Space (or a keyboard-style physical button) reveals the next cached image. Both pages are private. It is intentionally loopback-only; this module does not add unauthenticated LAN display access.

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

In remote mode, the archive is on the home PC; in local mode it is in the selected Mac folder. The archive contains:

- Per anonymous run: `manifest.json`, numbered WebP and JSON pairs; recovery metadata if interrupted.
- Rebuildable `master_dataset.csv`, `interpretations.jsonl`, `prompts.txt`, `events.jsonl` and `session.json`, refreshed after each frame.
- Full prompts/captions, actual per-frame vision options (including context length), timestamps, consent workflow wording/version/source (physical signature time is recorded externally), operator moderation time, settings, seeds, model revision, local package/Ollama/model versions, durations, source/compressed sizes and separate inference/archive SHA-256 hashes.

CSV text cells beginning with formula characters are escaped; JSON retains exact text. Events are a derived frame archival ledger, not proof of cloud synchronization. No participant identity is collected. Rejected photos are deleted locally and never sent to vision; their local consent/status record remains.

In buffered exhibition mode, work PNGs are kept through playback and removed when the session ends, only after verifying every committed inference and archived WebP hash. Background generation never replaces the currently revealed image. Stopped runs retain their originals until the operator chooses cleanup. Model/compression/archive failures retain work files and the current session until an operator ends or recovers it. Recovery archives committed frames without repeating inference. If no completed frame exists, recovery records the interruption but cleanup refuses to discard the input. Preserve that input for investigation; do not manually delete files while the app is running.

The compact exhibition archive is explicitly **not an original-app replay archive**. Original `runs/` manifests, PNGs, completion markers, hashes and replay behavior remain unchanged. Lossy WebP cannot reproduce original inference bytes; use lossless mode for normalized pixel fidelity, and preserve local sources separately if exact file-byte reproducibility is needed.

The archive-owning computer's OneDrive desktop client handles cloud synchronization (home PC in remote mode, Mac in local mode). A verified local write is not confirmed cloud upload. Use an existing local folder, keep it available offline, ensure free disk space, check the OneDrive app for sync errors, and verify files from another device before deleting a research copy. No Microsoft API credentials are used.

## Tests and demo-day checks

```sh
python -m unittest -v exhibition.tests.test_exhibition exhibition.tests.test_start exhibition.tests.test_settings exhibition.tests.test_vision exhibition.tests.test_buffered_remote exhibition.tests.test_home_archive exhibition.tests.test_pc_host test_app test_launch test_capture
bash -n Start-AI-Telephone.command
node --check exhibition/web/upload.js
node --check exhibition/web/dashboard.js
```

See `VALIDATION.md` here for actual execution results and remaining live checks. Before demo day, test iPhone/Android NFC and QR, HEIC, actual public upload on mobile data, moderation on the external display, disk pressure, disconnect/reconnect, OneDrive cloud sync and recovery after forced quit. Use test photos with no personal information.

Large-photo troubleshooting: exhibition vision begins with the original 2048-token context. If Ollama explicitly reports that the photo requires more, it retries once at the smallest power-of-two context covering the reported input plus output budget, capped at 32768 tokens. It does not reduce photo dimensions. Other failures are reported with the model error rather than repeatedly retried. The standalone original application retains its existing vision settings.


## Automatic intake, cache-ahead generation and button reveals

The active exhibition runtime accepts valid photos automatically; there is no Approve/Reject step. The first accepted upload reserves the installation. Further uploads are refused until generation and playback end or the operator explicitly ends the visitor turn.

Generation starts immediately in option 3 and fills a local cache without artificial holds. The original is shown after interpretation; generated frames stay hidden until a reveal press. Space in the clean exhibition display or Reveal next image in the dashboard advances exactly one available frame. Presses do not trigger inference, held/repeated presses are debounced and an empty buffer does not accumulate pending presses. The final image is held eight seconds before releasing the session. A physical button is not wired yet; the keyboard trigger is the current prototype.

The Windows RTX 3060 worker and authenticated HTTPS client are implemented. In remote mode the PC also owns post-inference WebP/research archival and its OneDrive desktop client performs cloud uploads. Its archive folder is selected and remembered on Windows; the Mac uses only local playback/metadata caches outside OneDrive. Setup, network limits, startup behavior and unverified deployment steps are in [home/README.md](home/README.md). To save its private connection credentials locally, run `bash Start-AI-Telephone.command --configure-worker`. No home endpoint or credentials are configured yet; do not assume generation is already remote.


### Upload handoff and visitor turns (December 2 update)

Opening the upload page does not reserve anything. After a visitor chooses a photo,
the phone claims one short-lived upload reservation. Competing phones wait before
sending their image. An abandoned reservation expires after three minutes; the
operator can also use **End turn · Next visitor** to release a stuck reservation.
The server allows up to two minutes to receive an image body.

The progress bar stops at 95% while the server validates and saves the photo.
Only a confirmed receipt triggers the upward animation. A lost acknowledgement
is reconciled using a random upload identity; retries and browser reloads recover
the same receipt instead of creating another job. Only a hash of this capability
is stored in the job metadata. No extra inference or image changes are introduced.

The phone stays with its own turn until that turn closes, then returns to Choose
Photo. Errors appear visibly; other phones show Please wait while the turn is held.
The operator page has three main controls: **Next image** reveals a prepared frame,
**End turn** safely ends the visitor session, and **Pause intake** blocks new uploads
while already accepted automatic turns continue preparing. Screen setup, images per
turn, technical status, history and recovery are under expandable sections.

To update a previously extracted Windows installation, stop its running exhibition
launcher, replace the source files with the new Windows ZIP, then start the launcher
again. Keep existing settings, model environments, and archive data. Settings are
stored outside the extracted source tree; no folder or tunnel reconfiguration is
needed just to apply this update. Do not copy the Mac's private token files to a
public folder. Actual Windows GPU and simultaneous-phone testing through Cloudflare
still need to be done on the installed host.

### Early photo reference (PC host)

The operator can choose **Slow drift** or **Text only** in Settings and history.
The PC remembers the choice for future visitors; changing it does not change an
active turn. New PC installations default to Slow drift. Existing jobs without
a recorded mode retain the original text-only behavior. `--appearance-mode` on
the PC host explicitly selects and saves either `slow-drift` or `text-only`.

Slow drift uses the original upload as a gentle visual reference for the first
three generated frames (frames 2–4 including the original as frame 1). SD-Turbo
image-to-image uses four requested steps with strengths 0.35, 0.50 and 0.75
respectively (one, two and three effective denoising steps). Every prompt still
comes from the preceding image's description. Later images use text-to-image.
This may retain appearance longer, but does not guarantee face identity.

The reference is a separate 512×512 RGB copy, fitted with padding without cropping
or stretching. Full-resolution source pixels and the original vision input are
unchanged. The image-to-image pipeline shares existing SD-Turbo components and
downloads no additional weights. GPU offloading between image and vision stages
is retained. Manifest policy, per-frame method/strength/reference hashes and CSV
columns distinguish this experiment from text-only runs. The Mac forwards the
choice to the PC and does not run inference. Restart updated PC/Mac processes
to load these changes.

### Performance and browser playback

PC image generation uses native PyTorch 2 attention rather than forcing attention
slicing. Model weights still leave CUDA before vision inference to protect 12 GB
cards. Only that intentional CPU-storage operation silences the incompatible-
dtype warning; inference remains CUDA-only and failures are still reported.

Long captions are encoded in consecutive CLIP windows (75 content tokens plus
special tokens per 77-token window), then their embeddings are concatenated for
SD-Turbo. The entire caption remains in the research record and conditions the
image. This changes conditioning for formerly truncated captions; the policy,
token count and window count are recorded as `clip-windows-v1`. Vision wording,
original pixels, seeds and model checkpoint remain unchanged.

Operator Settings and history shows timings for the last prepared frame: total
generation, vision, durable storage/export and total before display preparation.
Generation records also contain load, CUDA transfer, conditioning/denoising,
decode/save and offload durations. Ollama-reported load/evaluation metrics are
retained when available. Image-generation peak GPU allocation measures PyTorch
only, not total board usage or Ollama. Timing is diagnostic, not an ETA.

Private image/combined browser pages preload and decode up to six current/upcoming
images, with an estimated 128 MiB decoded-image budget. This temporary cache is
cleared when the visitor changes or the page closes. It needs no persistent
browser storage. Fetching never reveals a frame; the PC still confirms a reveal
before it is displayed. The local Mac client exposes the same authenticated cache
API from its verified disk cache. Text-only pages do not download images.

Photos retain their aspect ratio without cropping. Combined pages use columns
for portraits/squares and a stacked layout for wide photos or tall screens.
Captions fit their available region by reducing type size; unusually long text
on a tiny viewport retains a scrolling fallback instead of being clipped.

The launcher retries a timed-out PyTorch import once with a longer limit and
then stops without reinstalling. Actual import failures print the underlying
error, and a failed repair cannot loop into repeated reinstallations in the same
startup. For performance comparisons, run the same photos after warm-up and
compare generation, vision and storage separately on the Windows PC. No RTX
3060 speed gain is claimed from the Mac validation.

## Wireless physical button

The classic ESP32 Bluetooth LE keyboard firmware is a separate project under
[../hardware/ai-telephone-button](../hardware/ai-telephone-button/README.md). Default switch wiring is
GPIO27 to GND; it sends Space with 25 ms debounce and a 650 ms cooldown. Pair it
with the display Mac and keep the local exhibition page focused. No Wi-Fi setup
or app changes are required. The root radar sketch is unchanged.

## Exhibition typography

Open **Typography** on the operator page. Choose a font, adjust its preview, then
click **Save typography**. Saving updates the operator, visitor and image/text
screens automatically (usually within three seconds; the Mac must be connected
to the PC to receive changes). Unsaved slider changes affect only the preview.
**Reset preview** restores the last saved choice.

Adobe web project `iks5fbc` starts with Gridlite PE Variable: BACK 1, ELSH 3,
RECT 1, wght 900. Gridlite exposes Background, Shape (1–4), Rectangle and Weight.
**Refresh Adobe project** discovers faces published to that same web project.
Custom axes are read from the font's OpenType metadata, not guessed from its CSS
weight declaration. Regular fonts expose their available style choices instead.
Text scale (0.5–2), line height (0.8–2.5) and letter spacing (-0.1–0.5 em) also
have preview controls. Long display captions still shrink to fit their frame.

**Add a font to the PC library** accepts TTF, OTF and WOFF up to 12 MB each,
including variable fonts. WOFF2 and font collections are unsupported: use the
individual TTF/OTF source instead. Each uploaded face becomes a named picker
option; uploading the same file twice reuses its existing option. The library
holds up to 32 uploaded faces. Upload fonts licensed for web use.

The authenticated operator upload travels to the PC even when opened on the Mac.
Settings/catalog are saved in `<PC work folder>/typography/typography.json`;
font binaries use content-addressed filenames below its `fonts/` directory.
They survive restarts and are outside the repository and visitor archive. Back
up this directory to preserve the library. Uploaded fonts are served to visitor
and display browsers as normal webfont assets. The Mac verifies/caches them for
offline playback; changing settings or adding files requires a PC connection.

Adobe continues to host its own font binaries. Refreshing the catalog inspects
metadata in memory; no Adobe binaries are saved or self-hosted. Adobe fonts need
network access for their first browser load; uploaded fonts need no Adobe
connection. The existing content policy remains restricted to self and Adobe's
required CSS/font hosts. Display captions refit after stylesheet or font loading.
