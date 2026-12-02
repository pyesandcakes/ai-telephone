"""Serialize real model calls when both desktop apps are launched together."""
import fcntl
import os
from contextlib import contextmanager
from pathlib import Path
from models import LocalModels
from .vision import ExhibitionModels


@contextmanager
def exclusive(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


class CoordinatedModels(LocalModels):
    def generate(self, *args, **kwargs):
        with exclusive(os.environ['EXHIBITION_INFERENCE_LOCK']):
            return super().generate(*args, **kwargs)

    def describe(self, *args, **kwargs):
        with exclusive(os.environ['EXHIBITION_INFERENCE_LOCK']):
            return super().describe(*args, **kwargs)


class CoordinatedExhibitionModels(CoordinatedModels, ExhibitionModels):
    pass


def local_models():
    return CoordinatedExhibitionModels() if os.environ.get('EXHIBITION_INFERENCE_LOCK') else ExhibitionModels()
