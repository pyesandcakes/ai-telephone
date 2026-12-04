"""Exhibition feedback bridge with an explicit optional appearance-reference policy."""
import time
from app import DEFAULTS, now
from models import LocalModels, VISION_INSTRUCTION
from .archive import archive_frame, write_json
from .appearance import reference_strength, validate_mode, POLICY

class Bridge:
    def __init__(self, config, adapter=None):
        self.config = config
        if adapter is not None:
            self.adapter = adapter
        else:
            from .inference_lock import local_models
            self.adapter = local_models()

    def run(self, job, stop, publish):
        work = self.config.work / job['id']
        archive = self.config.archive / job['id']
        settings = {**DEFAULTS, 'limit': job['iterations']}
        if self.config.buffered:
            settings['interval'] = 0
        manifest = {**job, 'settings': settings, 'vision_instruction': VISION_INSTRUCTION,
                    'provenance': 'Local model inference', 'format': 'exhibition-archive-v1',
                    'replay_compatible': False, 'cloud_sync': 'not verified'}
        if hasattr(self.adapter, 'remote_metadata'):
            self.adapter.job_id = job['id']
            manifest['environment'] = self.adapter.remote_metadata()
            manifest['provenance'] = 'Private remote home-worker inference'
        elif isinstance(self.adapter, LocalModels):
            from prepare import environment
            manifest['environment'] = environment()
        else:
            manifest['provenance'] = 'Injected test adapter; no verified local inference'
        mode=validate_mode(job.get('appearance_mode','text-only'))
        if mode=='slow-drift' and not callable(getattr(self.adapter,'generate_reference',None)):
            raise ValueError('Slow drift needs the updated PC reference-image adapter')
        manifest['generation_policy']={'appearance_mode':mode,'version':POLICY if mode=='slow-drift' else 'text-only-v1'}
        write_json(archive / 'manifest.json',manifest)
        reference_png=None
        prompt = ''
        for iteration in range(1, job['iterations'] + 1):
            if stop.is_set():
                break
            started = time.monotonic()
            seed = (settings['seed'] + iteration - 1) % (2**31)
            pending = work / 'pending.png'
            if iteration == 1:
                raw = (work / 'input.png').read_bytes()
                if mode=='slow-drift':reference_png=raw
                generation={'method':'upload'}
            else:
                strength=reference_strength(mode,iteration)
                if strength is not None:
                    self.adapter.generate_reference(prompt,pending,settings,seed,work/'worker.log',reference_png,strength)
                else:
                    reference_png=None
                    self.adapter.generate(prompt, pending, settings, seed, work / 'worker.log')
                generation=dict(getattr(self.adapter,'last_generation_options',None) or {'method':'text-to-image','steps':settings.get('steps',1)})
                raw = pending.read_bytes()
            generated=time.monotonic()
            if stop.is_set():
                break
            if getattr(self.adapter,'remote_archive_enabled',False):
                self.adapter.frame_context={'job':{k:job[k] for k in ('id','submitted','consent','consent_source','consent_time','iterations','upload_bytes') if k in job},
                                            'iteration':iteration,'input':prompt,'source':'upload' if iteration == 1 else 'generated',
                                            'seconds_before_vision':round(time.monotonic()-started,3)}
            caption = self.adapter.describe(raw, settings, seed)
            described=time.monotonic()
            record = {'iteration': iteration, 'time': now(), 'seed': seed,
                      'source': 'upload' if iteration == 1 else 'generated',
                      'appearance_mode':mode, 'generation':generation,
                      'timings':{'generation_seconds':round(generated-started,4) if iteration>1 else 0.0,
                                 'vision_seconds':round(described-generated,4)},
                      'input': prompt, 'caption': caption,
                      'inference_sha256': __import__('hashlib').sha256(raw).hexdigest(),
                      'vision_options': getattr(self.adapter, 'last_vision_options', None),
                      'vision_metrics':getattr(self.adapter,'last_vision_metrics',None), 'seconds': round(time.monotonic()-started, 3)}
            receipt = getattr(self.adapter,'last_archive_receipt',None)
            if receipt:
                record = {**receipt,'mac_roundtrip_seconds':round(time.monotonic()-started,3)}
            # Durable recovery source before attempting the configurable archive drive.
            from .archive import atomic
            atomic(work / f'{iteration:06d}.png', raw)
            write_json(work / f'{iteration:06d}.json', record)
            if receipt:
                write_json(archive / f'{iteration:06d}.json',record)
            else:
                archive_frame(self.config, archive, raw, record)
                from .research import export
                export(self.config)
            record.setdefault('timings',{})['storage_and_export_seconds']=round(time.monotonic()-described,4)
            record['timings']['total_before_display_seconds']=round(time.monotonic()-started,4)
            # Keep archive completion markers intact; these post-write timings live in local job metadata.
            publish(raw, record)
            pending.unlink(missing_ok=True)
            prompt = caption
            if iteration < job['iterations']:
                stop.wait(settings['interval'])
        manifest.update(status='stopped' if stop.is_set() else 'completed', ended=now())
        write_json(archive / 'manifest.json', manifest)
        return manifest['status']
