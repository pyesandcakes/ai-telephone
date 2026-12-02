# Windows RTX 3060 home worker

Status: worker/client implementation and protocol tests are complete. No software has been installed on the actual home PC, no home tunnel or Access policy has been created, and no RTX 3060 performance claim has been measured. The supplied PC specification is Windows 10 Pro, Ryzen 5 9600X, 32 GB RAM and RTX 3060 12 GB. The worker reports actual CUDA GPU and VRAM at startup.

## Architecture

Phone → existing public `telephone.brulab.eu` uploader → Mac work storage → private authenticated HTTPS inference worker on the home PC → full-resolution PNGs and captions cached on the Mac → button-controlled reveal. After each vision interpretation, the home PC independently writes the WebP/research archive into its selected local OneDrive folder; its OneDrive client uploads it over the home connection.

The Mac controls the sequence and sends generation/vision requests over normal HTTPS. The PC owns the research archive. The Mac retains only temporary playback PNGs and a small local metadata cache outside OneDrive; interaction logs are sent back to the PC. Both SD-Turbo and Qwen run on the Windows PC. OneDrive is never the real-time transport. The original model IDs, pinned SD-Turbo revision, seeds, steps, fixed vision instruction and pixel-only vision boundary are preserved. Remote CUDA pixels can differ from MPS results; research metadata records the actual worker environment. The original app's existing run files and replay behavior are untouched.

WireGuard is not used for this path. This is a narrowly scoped HTTPS application, not a VPN tunnel. Confirm that TU/e permits the endpoint. If the university network blocks it, use an approved network or the existing local inference mode; this implementation does not bypass network restrictions. Neither 10-Gbit home internet nor the GPU model guarantees university-network latency or per-frame speed. Benchmark the complete sequence on the real hardware before demo day.

## 1. Prepare the Windows PC

1. Extract the fresh Windows package, keeping its entire `AI-Telephone` folder together. Alternatively copy/checkout this feature branch's source. Do not copy the Mac virtual environment.
2. Install Python 3.11 or 3.12 and Ollama if absent, using the original repository setup instructions. Keep the NVIDIA driver CUDA-compatible. Model setup can download several GB and needs free local disk space.
3. Run `exhibition/home/Start-Home-Worker.cmd`. It uses the original setup workflow, selects the prepared environment and starts the home worker.
4. On first start, select an existing local OneDrive archive folder on the Windows PC, for example `OneDrive - TU Eindhoven\AI-Telephone-Archive\Demo-Day`. Sign into the intended OneDrive account in its desktop app first. The folder choice is saved under `%LOCALAPPDATA%\AI-Telephone-Worker\preferences.json` and reused automatically. Keep active inference/result-cache files in the default AppData work folder outside OneDrive.
5. Confirm the console reports a CUDA GPU and listens on `127.0.0.1:8790`. A CPU-only Torch environment is rejected instead of silently running slowly.
6. The worker creates `%LOCALAPPDATA%\AI-Telephone-Worker\worker.key` and its result cache in that user-local folder. Keep the key private. The worker accepts only authenticated `/health`, `/generate` and `/describe`, never arbitrary file or shell access. Ollama stays on localhost.

To change the remembered PC archive folder, stop the worker and run `exhibition\home\Start-Home-Worker.cmd --change-archive` from Command Prompt. `--archive "C:\absolute\OneDrive\folder"` supplies a folder explicitly; `--lossless` enables lossless WebP for that launch. Default archival quality remains 92 and uploaded archival longest edge 2048; neither changes the PNG input to vision.

For automatic start after signing into Windows, place a shortcut to `Start-Home-Worker.cmd` in the user's Startup folder (`Win+R`, `shell:startup`). Keep the PC powered, awake, connected and signed into the Windows account for the event. Startup-after-login is not an unattended boot/login service. No scheduled task or startup shortcut has been installed by this work.

## 2. Configure a protected home endpoint

Prepare a **separate home tunnel**, for example `artifice-home-engine`, connected from the Windows PC. Do not repoint the Mac's existing `artificeupload` tunnel or its visitor route.

Before publishing the worker hostname:

1. In Cloudflare Zero Trust, create a self-hosted Access application for a chosen hostname such as `telephone-engine.brulab.eu`.
2. Create a dedicated service token for this Mac. Save its Client ID and Client Secret privately.
3. Add a **Service Auth** policy that includes only that service token. Do not add an Everyone/Bypass policy. A browser-login policy alone will redirect the automated client and be rejected.
4. In the new home tunnel, publish that hostname to `http://127.0.0.1:8790` on Windows. The dashboard route creates DNS; this must be authorized and done manually. Do not publish port 11434, the original app controller, or a LAN-wide worker listener.
5. Connect/install the Windows cloudflared connector using the tunnel's dashboard instructions. If installed as a Windows service, the connector can run automatically. The application worker must still be running in the Windows user session.

The app's worker key is an additional authentication layer. Only the Mac should possess the Access service credentials and worker key. Public upload visitors never receive them. The worker URL must use valid HTTPS; redirects and non-loopback plain HTTP are refused by the client.

Official references:

- [Cloudflare dashboard tunnel setup](https://developers.cloudflare.com/tunnel/get-started/)
- [Cloudflare Access service tokens and Service Auth](https://developers.cloudflare.com/cloudflare-one/access-controls/service-credentials/service-tokens/)
- [Access policy actions](https://developers.cloudflare.com/cloudflare-one/access-controls/policies/)

## 3. Configure the Mac once

Run from the repository:

```sh
bash Start-AI-Telephone.command --configure-worker
```

Enter the worker HTTPS origin, worker key, Access Client ID and Access Client Secret. Credential input is hidden. These are stored in the private local launcher folder, not Git or OneDrive. Do not paste credentials into chat or put them in the URL.

After configuration, option **3** uses the home worker and skips all local model setup and Ollama. In remote mode the dedicated exhibition pipeline is the AI Telephone experience; it opens the exhibition dashboard, not a second local-model experiment controller. Option **2** remains upload/queue only, and option **1** remains the original local application.

The PC remembers its archive folder, while the existing Mac upload tunnel still starts automatically. Once remote mode is configured, the Mac no longer asks for a OneDrive folder or writes research images to its OneDrive folder. No worker credentials were configured on this Mac yet, so option 3 currently retains its local fallback until this setup is done. To deliberately return to local mode later, remove only the `worker_config` preference from the local launcher settings while the app is stopped; do not delete research data.

## 4. Visitor flow

No photo approval step: accepting a valid upload reserves the turn immediately. Generation starts in the background in option 3. The first interpreted image is the uploaded original and appears on the display. Subsequent completed frames are cached, hidden, and archived continuously on the PC; there is no artificial inter-iteration hold.

Open **Open exhibition display** from the private dashboard, move it to the big screen and focus it. **Space** requests one reveal; a keyboard-style physical button can later send the same key. Hardware wiring has not been installed or tested. Extra/held presses are ignored, and presses with no cached next image do not queue up. The display says it is preparing the next memory while the buffer is empty.

The default six frames are the original plus five generated transformations. After the last reveal, the image stays for eight seconds, then the turn releases. The operator can end a turn sooner. New uploads are blocked by the backend throughout generation and playback, including old browser tabs. If a visitor leaves early, the operator uses End visitor turn; an inactivity timer is not implemented.

On an inference/network error, already buffered frames remain available and originals remain retained. The session does not silently transfer to a different visitor. End visitor turn releases an errored session without deleting its diagnostic input. Retry refuses already committed frames; recover completed records instead. Restarting restores the active session and the last revealed image. If the remote worker is unavailable during restart, option 2 can still open the saved local display/cache without starting models; use End visitor turn manually after viewing it.

## Performance, recovery and storage limits

The image-to-description-to-image chain is sequential. Generation cannot compute every iteration concurrently without changing the experiment. Cache-ahead hides latency when the visitor is slower than the producer; an empty buffer still requires waiting. Measure time to first generated frame, whole-sequence time and the minimum/typical buffer lead on the actual university connection.

The worker keeps SD-Turbo weights in host RAM between calls, moves them to CUDA for generation, then returns them to CPU RAM before Qwen. Qwen uses the existing unload-after-description behavior. This avoids deliberately holding both models on a 12-GB GPU at once, at the cost of transfers; it is a conservative implementation, not a measured fastest configuration. More aggressive residency should be considered only after measuring VRAM and speed on the real PC.

All responses carry a checksum; the Mac verifies it before using the bytes. Request IDs include the session, operation, settings/seed and content. Successful requests are cached on the home PC, so a dropped response can be requested again without repeating committed inference. Network and selected relay failures retry once with the same ID. Results are not automatically deleted from the home cache: after the event, verify the Mac/OneDrive archives before manually clearing an inactive worker's cache. Low home disk space refuses new work while retaining previous results.

The relay client caps a request at 90 MiB to stay within a conservative HTTPS relay budget. It does not silently resize an oversized normalized photo; it reports the limit and retains the original locally. The public mobile upload limit remains 30 MiB compressed and 40 million decoded pixels. A JPEG below that upload size can expand above the relay limit when normalized to PNG. Very large scientific inputs may require a chunked transport extension; it is not implemented here.

Research logs distinguish generation, archive and button-reveal times. The button never alters the generation prompt/seed. Images shown on the installation always come from the current reserved session, and unrevealed cached frames are not available through public routes.

## Validation still required at home

Run the worker on the RTX 3060, verify actual CUDA/VRAM, configure Access/DNS, confirm the home connector is healthy, and test the saved worker from the Mac on the real TU/e network. Complete a whole six-frame session; confirm button pacing, network interruption recovery, a second phone being blocked, and final OneDrive cloud synchronization from the PC. Test the physical button after its hardware is chosen. No home-PC installation, live Access authentication, university-network test, real CUDA benchmark or physical-button test has been performed by this implementation.

## PC-side archive and Mac cache

The worker compresses only after successful vision interpretation and verifies atomic writes before issuing an archival receipt. It writes the numbered WebP/JSON pairs, manifest, CSV, full-text exports and derived event ledger on the PC. Button-reveal/end-session logs return to that same archive over the authenticated HTTPS API. The Mac verifies PC archive hashes again before normal playback-cache cleanup. If offline playback ends while the PC is unreachable, the Mac retains its cache and queues interaction logs for later synchronization.

Keep the archive available locally on the PC while the event runs. If that OneDrive folder is also synced to the Mac, make it online-only there (remove the earlier Always Keep on This Device setting) or exclude it from the Mac's chosen sync folders, so OneDrive does not download the full research archive at university. The application does not change either computer's OneDrive settings automatically. Local verified archive writes are not confirmation that OneDrive finished uploading to the cloud.

This change moves archival ownership; it does not yet move the public upload server onto the PC. The single-tunnel/public-uploader-on-PC layout discussed in chat remains a separate architecture change. The supplied implementation continues to use the Mac uploader plus an authenticated home worker endpoint.
