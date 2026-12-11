import io
import hashlib
import json
import secrets
import shutil
import threading
import time
import re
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
        self.session_id = None
        self.last_press = 0
        self.upload_lease = None
        self.upload_lock = threading.Lock()
        self.bridge = Bridge(config, adapter) if processing_enabled else None
        for p in config.work.glob('*/job.json'):
            job = json.loads(p.read_text())
            if job['status'] == 'processing':
                job['status'] = 'interrupted'
                write_json(p, job)
            if config.auto_accept and job['status'] == 'pending':
                job.update(status='queued', intake='automatic')
                write_json(p, job)
            self.jobs[job['id']] = job
        if config.exclusive_session:
            candidates = [j for j in self.jobs.values() if not j.get('session_closed') and
                          (j['status'] in ACTIVE or (j['status'] == 'completed' and j.get('session_managed')))]
            if candidates:
                self.session_id = max(candidates, key=lambda j:j['submitted'])['id']
                self.restore_display()

    def save(self, job):
        write_json(self.config.work / job['id'] / 'job.json', job)

    def upload_identity(self, key):
        if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{64}', key):
            raise ValueError('Invalid upload identity. Refresh this page.')
        return hashlib.sha256(key.encode()).hexdigest()

    def upload_receipt(self, key):
        identity = self.upload_identity(key)
        return next((j['id'] for j in self.jobs.values() if j.get('upload_key_hash') == identity), None)

    def live_lease(self):
        if self.upload_lease and self.upload_lease['expires'] <= time.monotonic():
            self.upload_lease = None
        return self.upload_lease

    def claim_upload(self, key):
        with self.lock:
            receipt = self.upload_receipt(key)
            if receipt:
                return {'receipt': receipt}
            identity = self.upload_identity(key)
            lease = self.live_lease()
            if lease and lease['identity'] == identity:
                return {'reserved': True}
            if not self.accepting():
                raise ValueError('Someone is using the installation. Please wait for the next turn.')
            self.upload_lease = {'identity': identity, 'expires': time.monotonic()+180}
            return {'reserved': True}

    def release_upload(self, key):
        with self.lock:
            if isinstance(key, str) and re.fullmatch('[a-f0-9]{64}', key) and self.upload_lease and self.upload_lease['identity'] == self.upload_identity(key):
                self.upload_lease = None

    def check_upload(self, key=None):
        # Called before reading a body, so losing phones do not transfer their photo.
        with self.lock:
            if key:
                receipt = self.upload_receipt(key)
                if receipt:
                    return receipt
            lease = self.live_lease()
            if lease:
                if not key or lease['identity'] != self.upload_identity(key):
                    raise ValueError('Someone is uploading. Please wait for the next turn.')
            elif not self.accepting():
                raise ValueError('Someone is using the installation, or uploads are paused.')
            elif key:
                raise ValueError('Upload reservation expired. Please choose your photo again.')
            return None

    def submit(self, raw, consent, key=None):
        # Serialise decoding without blocking health checks or operator controls.
        with self.upload_lock:
            with self.lock:
                if consent != 'physical-pre-entry':
                    raise ValueError('Physical pre-entry consent workflow is required')
                existing = self.check_upload(key)
                if existing:
                    return existing
                key_hash = self.upload_identity(key) if key else None
            if len(raw) > self.config.max_bytes or not raw:
                raise ValueError('Choose a photo up to 30 MB')
            if shutil.disk_usage(self.config.work).free < self.config.min_free_bytes + self.config.max_pixels*8:
                raise ValueError('Installation storage is low; please ask the operator')
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter('error', Image.DecompressionBombWarning)
                    with Image.open(io.BytesIO(raw)) as im:
                        source_format = im.format
                        if source_format not in ('JPEG', 'MPO', 'PNG', 'WEBP', 'HEIF', 'HEIC'):
                            raise ValueError(f'This photo format ({source_format or "unknown"}) is unsupported. Choose JPEG, HEIC, PNG or WebP.')
                        # Pillow identifies some multi-picture JPEGs as MPO. Use its primary
                        # visible image, never an auxiliary HDR gain map or another frame.
                        if source_format == 'MPO':
                            im.seek(0)
                        source_size = im.size
                        if im.width * im.height > self.config.max_pixels:
                            raise ValueError(f'This photo is {im.width*im.height/1_000_000:.1f} MP. The limit is {self.config.max_pixels/1_000_000:g} MP; choose a smaller photo.')
                        im.load()
                        im = ImageOps.exif_transpose(im).convert('RGB')
                        im.info.clear()
                        output = io.BytesIO()
                        im.save(output, 'PNG')
            except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
                raise ValueError(f'This photo is too large to decode safely. Choose a photo up to {self.config.max_pixels/1_000_000:g} MP.') from exc
            except (OSError, UnidentifiedImageError) as exc:
                raise ValueError('Cannot decode this photo. Try JPEG, PNG or WebP; HEIC needs the optional decoder.') from exc
            with self.lock:
                self.check_upload(key)
                jid = secrets.token_hex(16)
                job = {'id': jid, 'submitted': now(), 'consent': CONSENT, 'consent_source': 'physical-pre-entry', 'consent_time': None,
                       'status': 'queued' if self.config.auto_accept else 'pending',
                       'intake': 'automatic' if self.config.auto_accept else 'operator',
                       'session_managed': self.config.exclusive_session, 'revealed': 0, 'ready_frames': 0, 'iterations': self.config.iterations, 'upload_bytes': len(raw),
                       'upload_format': source_format, 'upload_width': source_size[0], 'upload_height': source_size[1],
                       'normalized_width': im.width, 'normalized_height': im.height, 'appearance_mode': self.config.appearance_mode}
                if key_hash:
                    job['upload_key_hash'] = key_hash
                atomic(self.config.work / jid / 'input.png', output.getvalue())
                self.save(job)
                self.jobs[jid] = job
                if self.config.exclusive_session:
                    self.session_id = jid
                self.upload_lease = None
                return jid

    def action(self, action, jid=None, value=None):
        with self.lock:
            if action == 'reveal':
                return self.reveal()
            if action == 'end':
                return self.end_session()
            if action == 'pause':
                self.paused = bool(value)
                return
            if action == 'clear':
                for item in list(self.jobs.values()):
                    if item['status'] in ('pending', 'queued'):
                        self.action('reject', item['id'])
                return
            if action == 'appearance':
                from .appearance import validate_mode, save_mode
                validate_mode(value)
                if value=='slow-drift' and not (self.bridge and callable(getattr(self.bridge.adapter,'generate_reference',None))):
                    raise ValueError('Slow drift requires the updated PC host; current inference adapter is text-only')
                if self.config.display_host:save_mode(self.config.work,value)
                self.config.appearance_mode=value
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
                if self.config.exclusive_session and self.session_id not in (None, jid):
                    raise ValueError('Another visitor owns the installation')
                folder = self.config.work / jid
                if list(folder.glob('[0-9]'*6 + '.json')) or list((self.config.archive / jid).glob('[0-9]'*6 + '.json')):
                    raise ValueError('This run has completed frames; use recovery to avoid repeating inference')
                if not (folder / 'input.png').is_file():
                    raise ValueError('Original input is unavailable')
                job.update(status='queued', retry_requested=now())
                if self.config.exclusive_session:
                    self.session_id = jid
                    job.pop('session_closed', None)
                job.pop('error', None)
            elif action == 'recover' and job['status'] in ('error', 'interrupted'):
                # Never repeat inference automatically. Recover completed frames only.
                folder = self.config.work / jid
                for p in sorted(folder.glob('[0-9]'*6 + '.json')):
                    record = json.loads(p.read_text())
                    if self.bridge and getattr(self.bridge.adapter,'remote_archive_enabled',False):
                        receipt=self.bridge.adapter.verify_archive(jid,record['iteration'])
                        write_json(self.config.archive / jid / p.name,receipt)
                    else:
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
                    if self.bridge and getattr(self.bridge.adapter,'remote_archive_enabled',False):
                        remote=self.bridge.adapter.verify_archive(jid,archived['iteration'])
                        archive_ok=remote['archive_sha256']==archived['archive_sha256'] and remote['inference_sha256']==archived['inference_sha256']
                    else:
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

    def accepting(self):
        return (not self.paused and not self.live_lease() and not (self.config.exclusive_session and self.session_id)
                and sum(j['status'] in ACTIVE and not j.get('session_closed') for j in self.jobs.values()) < self.config.queue_limit)

    def restore_display(self):
        if not self.session_id:
            return
        job = self.jobs[self.session_id]
        index = job.get('revealed', 0)
        folder = self.config.work / job['id']
        if index and (folder / f'{index:06d}.png').is_file():
            record = json.loads((folder / f'{index:06d}.json').read_text())
            self.frame = ((folder / f'{index:06d}.png').read_bytes(), record)

    def interaction(self, job, event, **fields):
        path = self.config.work / job['id'] / 'interaction.jsonl'
        with path.open('a', encoding='utf-8') as file:
            file.write(json.dumps({'time': now(), 'event': event, **fields})+'\n')
            file.flush()
        if job.get('archive_on_home'):
            job['interactions_pending']=True
            self.save(job)
        if self.bridge and getattr(self.bridge.adapter,'remote_archive_enabled',False):
            self.bridge.adapter.record_interactions(job['id'],path.read_bytes(),job['status'])
            job['interactions_pending']=False
            self.save(job)
        else:
            atomic(self.config.archive / job['id'] / 'interaction.jsonl', path.read_bytes())

    def publish_for(self, job, raw, record):
        with self.lock:
            if self.config.display_host:
                image=Image.open(io.BytesIO(raw)).convert('RGB')
                image.thumbnail((2048,2048));image.info.clear()
                output=io.BytesIO();image.save(output,'WEBP',quality=92,method=4)
                data=output.getvalue()
                from .archive import digest
                folder=self.config.work/job['id']
                atomic(folder/f"{record['iteration']:06d}.display.webp",data)
                write_json(folder/f"{record['iteration']:06d}.display.json",{k:record[k] for k in ('iteration','caption','time','source')})
                meta=json.loads((folder/f"{record['iteration']:06d}.display.json").read_text())
                meta.update(display_sha256=digest(data),display_bytes=len(data),display_dimensions=image.size)
                write_json(folder/f"{record['iteration']:06d}.display.json",meta)
            if record.get('timings'):
                job['performance']={'iteration':record['iteration'],'timings':record['timings'],
                                    'generation':record.get('generation',{}),'vision_metrics':record.get('vision_metrics')}
            job['ready_frames'] = record['iteration']
            if record.get('archive_location')=='home_pc':
                job['archive_on_home']=True
            if not self.config.buffered:
                self.frame = (raw, record)
            elif record['iteration'] == 1:
                self.frame = (raw, record)
                job['revealed'] = 1
            self.save(job)

    def reveal(self):
        if not self.session_id:
            return {'advanced': False, 'reason': 'no_session'}
        job = self.jobs[self.session_id]
        if time.monotonic() - self.last_press < .65:
            return {'advanced': False, 'reason': 'debounced'}
        self.last_press = time.monotonic()
        index = job.get('revealed', 0) + 1
        if index <= 1 or index > job.get('ready_frames', 0):
            self.interaction(job, 'press_ignored', reason='buffering')
            return {'advanced': False, 'reason': 'buffering'}
        folder = self.config.work / job['id']
        record = json.loads((folder / f'{index:06d}.json').read_text())
        raw = (folder / f'{index:06d}.png').read_bytes()
        self.frame = (raw, record)
        job.update(revealed=index, last_reveal=now(), reveal_clock=time.time())
        self.arm_auto_end(job)
        self.save(job)
        self.interaction(job, 'frame_revealed', iteration=index)
        return {'advanced': True, 'iteration': index}

    def acknowledge_display(self, data):
        jid=data.get('session')
        if not isinstance(jid,str) or not re.fullmatch('[a-f0-9]{32}',jid):
            raise ValueError('Invalid display session')
        index=data.get('iteration')
        if self.session_id != jid:
            job=self.jobs.get(jid)
            if job and job.get('session_closed') and isinstance(index,int) and index<=job.get('revealed',0):
                return {'accepted':True,'already_applied':True}
            raise ValueError('Stale display session')
        job=self.jobs[jid]
        if isinstance(index,bool) or not isinstance(index,int) or index<2:
            raise ValueError('Invalid display iteration')
        if index<=job.get('revealed',0):
            return {'accepted':True,'already_applied':True}
        if index != job.get('revealed',0)+1 or index>job.get('ready_frames',0):
            raise ValueError('Display must reveal the next completed frame')
        # The authenticated display has already debounced the physical press. Replays use an
        # expected frame number so a dropped acknowledgement never advances twice.
        self.last_press=0
        result=self.reveal()
        if not result.get('advanced'):
            raise ValueError('Display frame is not ready')
        self.interaction(job,'display_confirmed',iteration=index,client_time=str(data.get('client_time',''))[:100],event_id=str(data.get('event_id',''))[:100])
        return {'accepted':True,'iteration':index}

    def arm_auto_end(self, job):
        # Wait for the display to finish presenting the closing gallery.
        if (job['status'] == 'completed' and job.get('ready_frames', 0) > 0
                and job.get('revealed', 0) >= job['ready_frames']
                and not job.get('session_closed') and not job.get('recap_finished_at')):
            if not job.get('recap_pending') or 'auto_end_at' in job:
                job.pop('auto_end_at', None)  # Migrate an older ten-second deadline.
                job['recap_pending'] = True
                self.save(job)

    def complete_recap(self, jid):
        if not isinstance(jid, str) or jid != self.session_id:
            raise ValueError('Stale display session')
        job = self.jobs[jid]
        self.arm_auto_end(job)
        if job.get('recap_finished_at'):
            return {'accepted': True, 'already_applied': True}
        if not job.get('recap_pending'):
            raise ValueError('The full sequence has not been revealed')
        job.update(recap_pending=False, recap_finished_at=now(), auto_end_at=time.time()+45)
        self.save(job)
        self.interaction(job, 'recap_presented')
        return {'accepted': True}

    def end_session(self):
        if not self.session_id:
            self.upload_lease = None
            return {'ended': True}
        job = self.jobs[self.session_id]
        if job['status'] == 'processing':
            job['close_requested'] = True
            self.stop.set()
            self.save(job)
            return {'ended': False, 'reason': 'stopping'}
        if job['status'] in ('completed', 'stopped', 'recovered') and job.get('ready_frames',0) and not (job.get('archive_on_home') and not (self.bridge and getattr(self.bridge.adapter,'remote_archive_enabled',False))):
            self.action('cleanup', job['id'])
        if job['status'] in ('queued','pending'):
            job['status'] = 'cancelled'
        job['session_closed'] = now()
        self.save(job)
        self.interaction(job, 'session_ended', status=job['status'])
        if self.config.display_host and job.get('cleaned'):
            for pattern in ('*.display.webp','*.display.json'):
                for file in (self.config.work/job['id']).glob(pattern):file.unlink(missing_ok=True)
        self.session_id = None
        self.last_press = 0
        self.frame = None
        return {'ended': True}

    def publish(self, raw, record):
        with self.lock:
            self.frame = (raw, record)

    def tick(self):
        if self.bridge and getattr(self.bridge.adapter,'remote_archive_enabled',False):
            for previous in list(self.jobs.values()):
                if previous.get('interactions_pending'):
                    path=self.config.work/previous['id']/'interaction.jsonl'
                    self.bridge.adapter.record_interactions(previous['id'],path.read_bytes(),previous['status'])
                    previous['interactions_pending']=False
                    self.save(previous)
        with self.lock:
            if self.session_id:
                active = self.jobs[self.session_id]
                self.arm_auto_end(active)
                if active.get('close_requested') or (active.get('auto_end_at') is not None and time.time() >= active['auto_end_at']):
                    self.end_session()
        if not self.processing_enabled:
            return
        with self.lock:
            job = self.jobs.get(self.session_id) if self.config.exclusive_session else next((j for j in self.jobs.values() if j['status'] == 'queued'), None)
            if not job or job['status'] != 'queued' or (self.paused and not self.config.auto_accept):
                return
            job['status'] = 'processing'
            self.stop.clear()
            self.save(job)
        try:
            status = self.bridge.run(job, self.stop, lambda raw, record:self.publish_for(job, raw, record))
            with self.lock:
                job['status'] = status
                if job['id'] == self.session_id:self.arm_auto_end(job)
                self.save(job)
                if status == 'completed' and not self.config.buffered:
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
