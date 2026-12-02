"""Auditable, optional visual-reference policy for the exhibition feedback loop."""
import hashlib
import io
import json
from .archive import write_json

MODES = ('text-only', 'slow-drift')
REFERENCE_STRENGTHS = {2: .35, 3: .50, 4: .75}
POLICY = 'appearance-reference-v1'


def validate_mode(value):
    if value not in MODES:
        raise ValueError('Appearance mode must be text-only or slow-drift')
    return value


def load_mode(work, requested=None):
    if requested is not None:
        return validate_mode(requested)
    path = work / 'operator-settings.json'
    if path.exists():
        data = json.loads(path.read_text())
        return validate_mode(data.get('appearance_mode', 'slow-drift'))
    return 'slow-drift'


def save_mode(work, value):
    value = validate_mode(value)
    path = work / 'operator-settings.json'
    data = json.loads(path.read_text()) if path.exists() else {}
    write_json(path, {**data, 'appearance_mode': value})


def reference_strength(mode, iteration):
    validate_mode(mode)
    return REFERENCE_STRENGTHS.get(iteration) if mode == 'slow-drift' else None


def prepare_reference(png):
    # This is a separate conditioning copy. Canonical inference input is never resized.
    from PIL import Image, ImageOps
    with Image.open(io.BytesIO(png)) as source:
        image = ImageOps.pad(source.convert('RGB'), (512, 512), method=Image.Resampling.LANCZOS,
                             color=(16, 16, 16), centering=(.5, .5))
    image.info.clear()
    output = io.BytesIO(); image.save(output, 'PNG')
    return image, {'reference_source': 'original_upload',
                   'reference_sha256': hashlib.sha256(png).hexdigest(),
                   'conditioning_sha256': hashlib.sha256(output.getvalue()).hexdigest(),
                   'conditioning_dimensions': [512, 512], 'conditioning_fit': 'contain-pad'}
