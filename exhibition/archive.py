"""Verified atomic local writes. OneDrive cloud sync is deliberately not claimed."""
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path
from PIL import Image, ImageOps


def digest(data):
    return hashlib.sha256(data).hexdigest()


def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.', suffix='.partial', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if digest(Path(name).read_bytes()) != digest(data):
            raise OSError('Archive verification failed')
        os.replace(name, path)
        sync_directory(path.parent)
        if digest(path.read_bytes()) != digest(data):
            raise OSError('Archive readback failed')
    finally:
        Path(name).unlink(missing_ok=True)


def sync_directory(path):
    # Windows does not support POSIX directory handles through os.open.
    # File flush/fsync, atomic replace and post-replace readback remain required on both.
    if os.name == 'nt':
        return
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def write_json(path, data):
    atomic(path, json.dumps(data, ensure_ascii=False, indent=2).encode())


def archive_frame(config, folder, raw, record):
    # Called only after describe() returns. Archival pixels never enter inference.
    with Image.open(io.BytesIO(raw)) as im:
        im = ImageOps.exif_transpose(im).convert('RGB')
        im.info.clear()
        if record['source'] == 'upload' and config.upload_edge and not config.lossless:
            im.thumbnail((config.upload_edge, config.upload_edge))
        size = im.size
        output = io.BytesIO()
        im.save(output, 'WEBP', quality=config.quality, lossless=config.lossless, method=6)
    data = output.getvalue()
    name = f"{record['iteration']:06d}.webp"
    atomic(folder / name, data)
    with Image.open(folder / name) as check:
        check.load()
        if check.size != size:
            raise OSError('Archive dimensions mismatch')
    result = {**record, 'inference_sha256': digest(raw), 'inference_bytes': len(raw),
              'archive_sha256': digest(data), 'archive_bytes': len(data), 'archive_image': name,
              'archive_dimensions': size, 'lossless': config.lossless, 'quality': config.quality}
    write_json(folder / f"{record['iteration']:06d}.json", result)
    return result
