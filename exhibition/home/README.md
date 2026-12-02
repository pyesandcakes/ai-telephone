# PC-hosted exhibition, lightweight Mac display station

The Windows PC now owns the public uploader, session queue, visitor lock, background generation, hidden image buffer, research logs and OneDrive archive. The Mac runs only a small local display/button client: no uploader server, cloudflared connector, Ollama, Torch, Pillow or inference setup is started in this mode.

This mode is implemented and tested with simulated models over loopback. The real Windows/CUDA installation, Cloudflare route migration, TU/e connectivity, HDMI hardware and physical button still need live setup/testing. No DNS, Access policies, Windows services or existing connectors have been changed by this implementation.

## Target layout

| Address | Route on the Windows PC | Access |
| --- | --- | --- |
| `telephone.brulab.eu` | `http://127.0.0.1:8780` | NFC/QR invitation and signed visitor cookie; upload interface only |
| `telephone-control.brulab.eu` | `http://127.0.0.1:8781` | Cloudflare Access email sign-in for operators / Service Auth for the Mac, plus the PC control key |

Both routes can use **one tunnel connected from Windows**, such as the existing `artificeupload`. The Mac makes outgoing HTTPS requests to the protected control hostname. Do not run that same tunnel on both computers: replicas do not assign hostnames to different machines. The existing public NFC/QR URL stays unchanged.

The former standalone worker API on port 8790 and per-image Mac orchestration are legacy compatibility paths. They are not started by the new PC launcher. The original AI Telephone application remains available separately and is unchanged.

## 1. Prepare and start the Windows PC

1. Extract the latest Windows package, keeping the complete `AI-Telephone` folder together. Do not copy the Mac virtual environment.
2. Install Python 3.11 or 3.12 and Ollama if missing; keep the NVIDIA driver CUDA-compatible. First setup downloads missing dependencies and model weights.
3. Run `exhibition\home\Start-Exhibition-PC.cmd`. The older `Start-Home-Worker.cmd` entry point also now starts the full host.
4. On first start, choose an existing local OneDrive archive folder on Windows. The choice is remembered in `%LOCALAPPDATA%\AI-Telephone-Worker\preferences.json`. Keep the OneDrive desktop client signed into the intended account. Active inference files stay in AppData, outside OneDrive.
5. Confirm CUDA identifies the RTX 3060. The supplied PC is a Ryzen 5 9600X, 32 GB RAM, RTX 3060 12 GB system; the host checks the real GPU/VRAM. No performance guarantee has yet been measured on it.
6. The private control key is `%LOCALAPPDATA%\AI-Telephone-Worker\worker.key`. Keep it private; it is not the Cloudflare tunnel token. Existing worker keys are reused.

The host uses pinned SD-Turbo, Qwen2.5-VL and the existing feedback/seed logic. Image weights are cached in host RAM between CUDA calls, then moved off the GPU before vision; vision unloads after each description. This is a conservative 12-GB memory strategy. Benchmark actual first-frame, sequence and buffer-lead times before changing model residency.

To change the PC archive folder:

```bat
exhibition\home\Start-Exhibition-PC.cmd --change-archive
```

`--archive "C:\absolute\OneDrive\folder"` supplies a folder explicitly; `--lossless` enables lossless archival for that launch. Defaults remain WebP quality 92 and a 2048-pixel uploaded archival longest edge. Full-resolution normalized PNGs are interpreted before archival/display compression.

## 2. Move the single Cloudflare connector to Windows

First finish/end any active turn. Stop the old Mac exhibition process and its `artificeupload` connector, including a separately installed Mac cloudflared service if one exists. The new Mac display launcher will not start cloudflared, but it does not stop independently running old connectors automatically. Preserve old Mac research archives/work files.

In Cloudflare:

1. Reuse the `artificeupload` tunnel, now connected only from the Windows PC. Its public `telephone.brulab.eu` route still points to `http://127.0.0.1:8780`, now on Windows.
2. Create a self-hosted Access application for `telephone-control.brulab.eu` **before publishing that private route**.
3. Add two separate policies to this Access application:
   - **Allow**: Include only your exact operator email address(es), using your identity provider or email one-time PIN. This lets you open the private operator page from a browser.
   - **Service Auth**: Include only a dedicated Access service token for the Mac display client. Save its Client ID and Secret privately on the Mac. This lets automatic display requests connect without an interactive login.
   Do not add an Everyone or Bypass policy. Both policies are needed: email sign-in is for people; the service token is for the Mac application.
4. Add the private hostname route on the same PC-side tunnel to `http://127.0.0.1:8781`. This creates/changes DNS and must be done manually with authorization. If a previous worker hostname was set up, retire or repoint it deliberately rather than leaving ambiguous routes.
5. Install cloudflared on Windows using the tunnel dashboard instructions. Do not publish Ollama, the old port 8790, arbitrary PC files, or a LAN-wide administrative listener.

To have the PC host start its own connector, run once from Command Prompt:

```bat
exhibition\home\Start-Exhibition-PC.cmd --configure-tunnel
```

Paste only the existing `artificeupload` tunnel token at the hidden prompt. It is saved in the PC's user-local `cloudflare.token` file, outside Git/OneDrive, then used automatically on later starts. Alternatively run a configured Windows cloudflared service and leave the application's connector-token file absent. Choose one owner to avoid unnecessary duplicate connectors. The host stops only a connector it started.

For automatic start after signing into Windows, put a shortcut to `Start-Exhibition-PC.cmd` in `Win+R` → `shell:startup`. Leave the PC awake, connected and signed into that Windows account during the event. Startup-after-login is not an unattended boot/login service; no startup shortcut/service was installed by this work.

Official references:

- [Cloudflare tunnel routing](https://developers.cloudflare.com/tunnel/concepts/routing/)
- [Tunnel replicas](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/tunnel-useful-terms/)
- [Access service tokens and Service Auth](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)

### Open the operator dashboard through Cloudflare

After the Access application and private tunnel route are configured, open
`https://telephone-control.brulab.eu` from any authorized operator browser. Complete
Cloudflare Access sign-in, then enter the PC control key from
`%LOCALAPPDATA%\AI-Telephone-Worker\worker.key` in **Unlock controls**. This additional
key is remembered only for that browser tab's session; it is not the tunnel token
or an Access service token. Screen windows opened from this dashboard use the same
private hostname and require Access too. Do not post/share the control key or a
control link containing it. The public upload hostname cannot serve these controls.

This setup works over the existing tunnel; no second connector or VPN is needed.
Create Access protection first, then publish the `8781` route. Keep the listener
bound to `127.0.0.1`; do not open router/firewall ports. The application still
requires its own control key even if Access policies are accidentally misconfigured.
A browser session expiring during operation requires a page reload and another
Access sign-in. The Mac's dedicated service credential remains separate.

The Mac HDMI/button station should continue using its local cached display pages
for immediate/offline playback. The tunnel-hosted dashboard is an additional way
to operate and check the installation remotely, including from a phone. Browser
screens opened directly on the PC control hostname need live connectivity.

Official reference: [Cloudflare self-hosted applications and Allow policies](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/).

### Visitor NFC / QR invitation

The updated PC host enables an upload-only invitation gate automatically. On its
first run it saves a private invitation key and the full NFC URL under AppData:

```text
%LOCALAPPDATA%\AI-Telephone-Worker\nfc-url.txt
```

Open this file locally and write its **complete URL** to the NFC tag and QR code.
Its format is `https://telephone.brulab.eu/#invite=<random-upload-invitation>`.
The placeholder is not a working token. Keep the actual link private. The bare
hostname shows a locked landing page and cannot access upload, health, receipt or
claim APIs without an invitation session. On a tap, JavaScript exchanges the
fragment for a four-hour signed, HttpOnly visitor cookie and removes the fragment
from the address bar. The fragment is not sent in URL requests/referrers. The clean
Choose Photo/rings page then appears automatically, without an account or approval.
The visitor cookie never authenticates the operator API. A visitor returning within
four hours can use the bare URL again from the same browser.

The invitation is reused across restarts. Stop the host and restart with the
following command to replace it and invalidate both the old link and old cookies:

```bat
exhibition\home\Start-Exhibition-PC.cmd --rotate-invite
```

Then rewrite the NFC tag and QR code using the new file contents. Anyone who copies
the invitation can use it until replaced; a shared NFC link does not prove physical
presence. Existing exclusive-turn reservations still block overlapping uploads.
The PC launcher prints only the invitation file's location, not the secret itself.
Keep this file and upload-invite.key outside Git, shared archives and screenshots.

This is **application invitation access**, separate from Cloudflare Access. Standard
Access service tokens require request headers, which an NFC browser URL does not
supply. Do not put an Access service token or the operator key in the NFC tag. Keep
the upload hostname routed through the tunnel without an Access login challenge;
putting a Service Auth/email policy in front of this page would prevent its NFC
exchange from running. The operator hostname remains protected by Cloudflare Access.
If literal Access enforcement is also required for the upload origin, that needs a
separate Worker invitation gateway plus an Access-protected origin; that additional
Cloudflare deployment is not included or configured here.

Reference: [Cloudflare service-token authentication headers](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/).

## 3. Pair the Mac once

In the Mac repository:

```sh
bash Start-AI-Telephone.command --configure-host
```

Enter:

- Private PC control origin: `https://telephone-control.brulab.eu`.
- The PC's `worker.key` contents.
- The Access service token Client ID and Client Secret.

Input is hidden for credentials. The profile is saved privately on the Mac; no secret is placed in Git, OneDrive, URLs or browser JavaScript. HTTPS and certificate checks remain enabled; redirects are refused. `--configure-worker` is a compatibility alias that now creates this PC-host profile as well.

Once paired, the existing three-option launcher behaves as follows:

1. **Standalone AI Telephone on this Mac:** original local application, for legacy experiments.
2. **Open PC upload website:** opens the PC-hosted visitor page; no Mac service/models/tunnel start.
3. **Exhibition screens and button — connect to PC:** starts only the lightweight local Mac display/button station. The paired menu explicitly states that AI, uploads, archival and the tunnel stay on the PC.

Option 3 does not install or import image/model packages. It only needs the supported Python interpreter already used by the launcher. Before pairing, legacy local/remote-worker profiles retain their earlier behavior; pairing explicitly activates PC-host mode. The PC must already be running. Re-pair with the new private control origin if an older per-image worker profile was configured.

## 4. Connect HDMI screens and the button

In the Mac operator page, choose **Open image screen**, **Open text screen** or **Open combined display**. Move the windows to their HDMI screens and make them full-screen using normal macOS browser controls. All windows follow the same local playback position.

Focus one display window. Space reveals the next cached image; a future keyboard-style physical button can emit that same key. Held/repeated presses are debounced and an empty cache never accumulates presses. Physical button hardware is not wired or tested yet. End visitor turn and other operator controls remain on the laptop, separate from the public screens.

Photos are accepted automatically. The PC reserves one visitor, interprets the original and computes the sequence ahead without artificial inter-frame holds. The original appears first; generated frames stay hidden until presses. The default six frames are the original plus five transformations. New uploads stay blocked through generation/playback. After the last reveal is confirmed, the PC holds the final image for eight seconds and releases the turn. Use End visitor turn if someone leaves early; inactivity auto-release is not implemented.

## 5. Cache, network loss and research records

The PC creates small, metadata-free display WebPs only after vision processing, separately from canonical inference pixels and archival choices. The Mac downloads them directly through the protected control API, verifies their hashes and caches one active session locally. This reads the PC's local display copy, not OneDrive cloud sync. No normalized originals or generation/vision requests travel through the Mac in this mode.

A press advances the Mac display immediately from its cache, then synchronizes the session ID and expected frame number to the PC. A dropped acknowledgement cannot advance twice. Button events are persisted locally before the reveal response and survive a Mac-client restart. If offline, cached frames remain playable; no new frames can arrive. The PC keeps the turn reserved until acknowledgements return or an operator explicitly ends it. Stale events cannot advance/end a different visitor. Locally retained stale events remain available for investigation.

The Mac retains only display images, local UI state and a small press outbox under `~/Library/Application Support/AI-Telephone-DisplayCache`. Completed old session caches are removed after the PC confirms the session change. It starts no cloudflared, public upload server, OneDrive archive writes, Ollama or model setup. The only local HTTP listener is loopback-only for display/control browser windows; private home credentials stay in Python rather than the browser.

The PC owns inference hashes, generation parameters, seeds, captions, timestamps, archive hashes and synchronized button events. Successful archive verification precedes source cleanup. PC work/display caches are removed only after a normal verified session end; interrupted/error work is retained. The original app's run/replay/hash semantics are untouched.

Keep the OneDrive archive available locally on the PC. If the same archive syncs to your Mac, make it online-only or exclude it there to avoid redundant downloads. Local verified writes are not proof that OneDrive finished uploading to the cloud.

## 6. Live tests still needed

1. Check public upload on mobile data and verify the private control hostname rejects unauthenticated access.
2. Pair and launch the Mac on the actual TU/e network. This is ordinary authenticated HTTPS, not WireGuard/VPN, and must be permitted by that network. If blocked, use an approved connection; policy bypass is not implemented.
3. Upload a test photo. Confirm GPU activity and archives on Windows, automatic intake, cached image/text display on the Mac and no Mac Ollama/cloudflared process started by this mode.
4. Press through a whole turn; confirm another phone stays blocked, the screens stay synchronized and the next turn opens after the final hold.
5. Disconnect the Mac network after frames are cached. Reveal cached frames, reconnect and check that each frame is acknowledged once and button logs arrive on the PC.
6. Verify real OneDrive cloud copies and benchmark actual RTX 3060 sequence/buffer performance. Your home internet speed does not guarantee university latency or instant generation if the cache empties.

The actual Windows/CUDA, Cloudflare migration, university network, HDMI and physical-button tests remain manual. The supplied package contains source and launchers, not model weights or credentials.

### Private connection troubleshooting

The updated client identifies itself as `AI-Telephone-Exhibition/1.0`, rather than the default Python library client. This avoids the documented Cloudflare error 1010 browser-signature rejection while retaining Access authentication. Restart an already running Mac client after this update.

- **PC control key rejected:** Access reached the application, but its bearer key is wrong. Stop the Mac client, re-run `bash Start-AI-Telephone.command --configure-host`, paste the contents of the running PC host's `worker.key` (not the filename, invitation or Cloudflare token), then start option 3 again. Use the actual work/key location printed by the Windows host, normally `%LOCALAPPDATA%\AI-Telephone-Worker\worker.key`.
- **Cloudflare Access rejected:** verify the service-token Client ID and Secret match the specific token authorized by the application's saved Service Auth policy.
- **Hostname does not resolve:** confirm the private published route exists; a newly added hostname may remain negatively cached by the local resolver for a while.


### Phone image compatibility

The updated uploader accepts JPEG, MPO/multi-picture JPEG, HEIC/HEIF (with the bundled
optional decoder), PNG and WebP, up to 30 MB and 64 million pixels. This includes
48-megapixel phone photos. A multi-picture JPEG uses the primary visible photo;
auxiliary images/gain maps are not treated as visitor submissions. Orientation is
applied and metadata is stripped when creating the canonical RGB PNG. The original
accepted dimensions are preserved for inference; display/archive compression still
happens after interpretation. Format and resolution failures now have separate
messages. Research job metadata records the decoded source format and dimensions
and the normalized dimensions, without the visitor's filename.

This upload validation runs on the PC. Applying this patch only to the Mac cannot
change phone acceptance: update the Windows source files and restart its existing
host after the active turn finishes. Keep the existing AppData preferences, keys,
NFC invitation, model environment and OneDrive archive. No DNS/Access change is
required for this compatibility update.

### Preparation percentage and HDMI full screen

The operator dashboard shows the percentage of completed, prepared images in the
current sequence. Three ready out of six is 50%; this includes the original photo's
interpretation and does not estimate progress inside an unfinished model call. On
the Mac the PC's completion count is kept separate from the number downloaded into
the local playback cache. Offline progress is marked as the last reported value;
Space still waits for the next image to be verified and cached.

Each image/text/combined page now has a **Full screen** button. Move its window onto
the intended HDMI screen, then click Full screen or press **F**. Press **Esc** to
leave, or use F/the exit button. Full screen must be activated separately in each
window through a user gesture. Controls and cursor hide after 3.5 seconds of idle
time; mouse movement brings them back. Space continues revealing images without
bringing up the toolbar. If the browser denies the Fullscreen API, the page asks
you to use the browser's own full-screen menu. The embedded preview browser may
not support it; use the normal browser for HDMI.

Restart the Mac display client (launcher option 3) and reload its pages after this
update so the new script route is available. For the Cloudflare operator/display
pages, update the Windows source and restart the PC host as well. Existing keys,
NFC URL, model environment and archives remain unchanged.
