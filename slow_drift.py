"""Optional photo-reference policy for the standalone v0.0.2 application."""
import io

MODES = ("text-only", "slow-drift")
STRENGTHS = {2: .35, 3: .50, 4: .75}


def reference_strength(mode, iteration):
    if mode not in MODES:
        raise ValueError("Choose Original or Slow drift")
    return STRENGTHS.get(iteration) if mode == "slow-drift" else None


def prepare_reference(png):
    from PIL import Image, ImageOps
    # Conditioning copy only: the canonical upload and vision pixels stay intact.
    with Image.open(io.BytesIO(png)) as source:
        image = ImageOps.pad(source.convert("RGB"), (512, 512),
                             method=Image.Resampling.LANCZOS, color=(16,16,16), centering=(.5,.5))
    image.info.clear()
    return image
