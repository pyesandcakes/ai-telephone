# Slow drift update for AI Telephone v0.0.2

This is a small update to the original standalone **v0.0.2 — Photo upload starts**
application. It adds one optional photo transformation mode. It contains no
exhibition host, Cloudflare configuration, SUNMI application or terminal audio.

## Install on an existing v0.0.2 copy

1. Stop the running application and close its launcher terminal.
2. Extract `AI-Telephone-v0.0.2-Slow-Drift-Update.zip` into a temporary folder.
3. Copy the contents of its `AI-Telephone` folder into your existing `AI-Telephone`
   folder, replacing the included source files. Keep your `runs`, `.venv`, model
   caches and other local files. Back up the existing source files if you want to
   revert. Avoid creating a second nested `AI-Telephone` directory.
4. Start the same Mac or Windows launcher you used before.
5. Choose **Start with → Photo upload**, select a photo, then choose
   **Photo transformations → Slow drift · gentle photo reference**.

The original text-only transformations remain the default. Text-prompt starts,
stop/reset, saved-run replay and display pages retain their previous behavior.
Old runs remain readable. Changing the selector affects the next new run only.

## What the mode does

The uploaded photo is interpreted first. The first three generated images use the
original photo as a gentle visual reference at strengths 0.35, 0.50 and 0.75. Each
prompt still comes from the previous image's description. Later images return to
text-to-image generation. Photo resemblance can last longer, but identity is not
guaranteed.

The conditioning copy is padded to 512 × 512 without cropping or stretching. The
canonical uploaded image and the pixels supplied to vision remain unchanged.
SD-Turbo image-to-image shares the existing checkpoint components and requires
no additional weights or dependency changes. Reference frames use four requested
steps (one, two and three effective denoising steps); later frames use your normal
Image steps setting. Private per-frame records document method, strength and
reference hash. Model memory is released by the existing short-lived worker process.

## Sharing through the existing GitHub release

Attach the small update ZIP as an **additional asset** to the existing `v0.0.2`
release, and add the install instructions above to the release notes. The original
Mac/Windows ZIPs remain the base installation. Friends with v0.0.2 need only this
update ZIP; new users install the original platform ZIP, then this update.
No merge into `main`, SUNMI branch merge, new release tag or model download is
required for distributing this supplemental asset.

## Validation and source

Based directly on tag `v0.0.2`, commit `25f5c0f`. Source branch:
`feature/v002-slow-drift`. Original application/launcher regression tests and five
focused Slow drift tests passed (42 Python tests total). The browser harness
checks photo mode submission and the unchanged text-start flow.

The actual SD-Turbo worker also passed an offline Mac MPS smoke with cached
pinned weights, Diffusers 0.35.1 and Torch 2.8.0, producing finite RGB 512 × 512
output from authored demo input at strength 0.35. The host test interpreter was
Python 3.13; the application's supported setup remains Python 3.11/3.12 unchanged.
Windows CUDA validation is still outstanding. No live exhibition PC was changed.

Run checks from this source checkout:

```sh
python -m unittest test_app test_launch test_slow_drift
node test_slow_drift.cjs
```
