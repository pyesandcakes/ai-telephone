import io
import json
import secrets
import shutil
import threading
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError
from app import now
from .archive import atomic, write_json, archive_frame
from .bridge import Bridge

CONSENT = 'v2: Physical consent collected before exhibition entry; recorded externally by the organizer.'
ACTIVE = {'pending', 'queued', 'processing', 'interrupted', 'error'}

class Manager:
    def __init__(self, config, adapter=None, processing_enabled=True):
        self.config = config
        self.processing_enabled = processing_enabled
        config.work.mkdir(parents=True, exist_ok=True)
        config.archive.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.shutdown = threading.Event()
        self.paused = False
        self.token = secrets.token_urlsafe(32)
        self.jobs = {}
        self.frame = None
        self.runtime_error = None
        self.bridge = Bridge(config, adapter) if processing_enabled else None
        for p in config.work.glob('*/job.json'):
            job = json.loads(p.read_text())
            if job['status'] == 'processing':
                job['status'] = 'interrupted'
                write_json(p, job)
            self.jobs[job['id']] = job

    def save(self, job):
        write_json(self.config.work / job['id'] / 'job.json', job)

    def submit(self, raw, consent):
        with self.lock:
            if consent != 'physical-pre-entry':
                raise ValueError('Physical pre-entry consent workflow is required')
            if self.paused or sum(j['status'] in ACTIVE for j in self.jobs.values()) >= self.config.queue_limit:
                raise ValueError('Submissions are paused or the queue is full. Please try later.')
            if len(raw) > self.config.max_bytes or not raw:
                raise ValueError('Choose a photo up to 30 MB')
            if shutil.disk_usage(self.config.work).free < self.config.min_free_bytes + self.config.max_pixels*8:
                raise ValueError('Installation storage is low; please ask the operator')
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter('error', Image.DecompressionBombWarning)
                    with Image.open(io.BytesIO(raw)) as im:
                        if im.format not in ('JPEG', 'PNG', 'WEBP', 'HEIF', 'HEIC') or im.width * im.height > self.config.max_pixels:
                            raise ValueError('Unsupported image or too many pixels')
                        im.load()
                        im = ImageOps.exif_transpose(im).convert('RGB')
                        im.info.clear()
                        output = io.BytesIO()
                        im.save(output, 'PNG')
            except (OSError, UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
                raise ValueError('Cannot decode this photo. Try JPEG, PNG or WebP; HEIC needs the optional decoder.') from exc
            jid = secrets.token_hex(16)
            job = {'id': jid, 'submitted': now(), 'consent': CONSENT, 'consent_source': 'physical-pre-entry', 'consent_time': None,
                   'status': 'pending', 'iterations': self.config.iterations, 'upload_bytes': len(raw)}
            atomic(self.config.work / jid / 'input.png', output.getvalue())
            self.save(job)
            self.jobs[jid] = job
            return jid

    def action(self, action, jid=None, value=None):
        with self.lock:
            if action == 'pause':
                self.paused = bool(value)
                return
            if action == 'clear':
                for item in list(self.jobs.values()):
                    if item['status'] in ('pending', 'queued'):
                        self.action('reject', item['id'])
                return
            if action == 'iterations':
                if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
                    raise ValueError('Iterations must be 1–100')
                self.config.iterations = value
                return
            if action == 'skip':
                self.stop.set()
                return
            if action == 'reset':
                self.frame = None
                return
            job = self.jobs.get(jid)
            if not job:
                raise ValueError('Unknown submission')
            if action == 'approve' and job['status'] == 'pending':
                job.update(status='queued', moderated=now(), iterations=self.config.iterations)
            elif action == 'reject' and job['status'] in ('pending', 'queued'):
                job.update(status='rejected', moderated=now())
                self.save(job)
                (self.config.work / jid / 'input.png').unlink(missing_ok=True)
            elif action == 'retry' and job['status'] in ('error', 'interrupted'):
                folder = self.config.work / jid
                if list(folder.glob('[0-9]'*6 + '.json')) or list((self.config.archive / jid).glob('[0-9]'*6 + '.json')):
                    raise ValueError('This run has completed frames; use recovery to avoid repeating inference')
                if not (folder / 'input.png').is_file():
                    raise ValueError('Original input is unavailable')
                job.update(status='queued', retry_requested=now())
                job.pop('error', None)
            elif action == 'recover' and job['status'] in ('error', 'interrupted'):
                # Never repeat inference automatically. Recover completed frames only.
                folder = self.config.work / jid
                for p in sorted(folder.glob('[0-9]'*6 + '.json')):
                    record = json.loads(p.read_text())
                    archive_frame(self.config, self.config.archive / jid,
                                  p.with_suffix('.png').read_bytes(), record)
                write_json(self.config.archive / jid / 'recovery.json', {'time': now(), 'status': 'interrupted', 'job': job})
                from .research import export
                export(self.config)
                job['status'] = 'recovered'
                manifest_path = self.config.archive / jid / 'manifest.json'
                manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
                write_json(manifest_path, {**manifest, **job, 'format': 'exhibition-archive-v1', 'replay_compatible': False, 'stop_reason': 'interrupted; recovered completed frames only'})
            elif action == 'cleanup' and job['status'] in ('completed', 'stopped', 'recovered'):
                # Re-verify every inference record and archive hash before deleting only owned pixels.
                from .archive import digest
                folder = self.config.work / jid
                for p in folder.glob('[0-9]'*6 + '.json'):
                    archived = json.loads((self.config.archive / jid / p.name).read_text())
                    source = p.with_suffix('.png')
                    if source.exists():
                        source_ok = digest(source.read_bytes()) == archived['inference_sha256']
                    else:
                        source_ok = bool(job.get('cleanup_started'))
                    archive_ok = digest((self.config.archive / jid / archived['archive_image']).read_bytes()) == archived['archive_sha256']
                    if not source_ok or not archive_ok:
                        raise ValueError('Archive verification failed; retaining originals')
                if not list(folder.glob('[0-9]'*6 + '.json')):
                    raise ValueError('No completed frames; retaining input')
                job['cleanup_started'] = now()
                self.save(job)
                for p in folder.glob('*.png'):
                    p.unlink()
                job['cleaned'] = now()
            else:
                raise ValueError('Action not allowed in this state')
            self.save(job)

    def publish(self, raw, record):
        with self.lock:
            self.frame = (raw, record)

    def tick(self):
        if not self.processing_enabled:
            return
        with self.lock:
            job = next((j for j in self.jobs.values() if j['status'] == 'queued'), None)
            if not job or self.paused:
                return
            job['status'] = 'processing'
            self.stop.clear()
            self.save(job)
        try:
            status = self.bridge.run(job, self.stop, self.publish)
            with self.lock:
                job['status'] = status
                self.save(job)
                if status == 'completed':
                    self.action('cleanup', job['id'])
        except Exception as exc:
            with self.lock:
                job.update(status='error', error=f'{type(exc).__name__}: {exc}')
        finally:
            with self.lock:
                self.save(job)

    def worker(self):
        while not self.shutdown.is_set():
            try:
                self.tick()
            except Exception as exc:
                with self.lock:
                    self.paused = True
                    self.runtime_error = f'{type(exc).__name__}: {exc}'
            self.shutdown.wait(.5)
