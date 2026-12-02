from dataclasses import dataclass, field
from pathlib import Path

@dataclass
class Config:
    work: Path
    archive: Path
    queue_limit: int = 12
    max_bytes: int = 30 * 1024 * 1024
    max_pixels: int = 64_000_000
    iterations: int = 6
    quality: int = 92
    lossless: bool = False
    upload_edge: int = 2048
    min_free_bytes: int = 512 * 1024 * 1024
    display_host: bool = False
    auto_accept: bool = False
    buffered: bool = False
    exclusive_session: bool = False
    invite_key: str | None = field(default=None, repr=False)
    public_url: str = 'https://telephone.brulab.eu'
    appearance_mode: str = 'text-only'

    def __post_init__(self):
        self.work = Path(self.work).expanduser().resolve()
        self.archive = Path(self.archive).expanduser().resolve()
        if self.work == self.archive or self.work in self.archive.parents or self.archive in self.work.parents:
            raise ValueError('Work and archive folders must be separate')
        from .appearance import validate_mode
        validate_mode(self.appearance_mode)
        if not (1 <= self.iterations <= 100 and 1 <= self.queue_limit <= 100 and 1 <= self.quality <= 100 and self.upload_edge >= 0):
            raise ValueError('Invalid exhibition limits')
