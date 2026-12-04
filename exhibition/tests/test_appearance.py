import contextlib
import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from PIL import Image
from app import DEFAULTS
from exhibition.appearance import load_mode, save_mode, prepare_reference, reference_strength
from exhibition.config import Config
from exhibition.home_worker import HomeModels
from exhibition.queue_manager import Manager
from exhibition.tests.test_exhibition import FakeModels, photo


class ReferenceModels(FakeModels):
    def __init__(self):
        super().__init__();self.references=[];self.last_generation_options=None
    def generate(self,prompt,destination,settings,seed,log_path):
        super().generate(prompt,destination,settings,seed,log_path)
        self.last_generation_options={'method':'text-to-image','steps':settings['steps']}
    def generate_reference(self,prompt,destination,settings,seed,log_path,reference_png,strength):
        self.references.append((reference_png,strength,seed))
        self.generate(prompt,destination,settings,seed,log_path)
        _,metadata=prepare_reference(reference_png)
        self.last_generation_options={'method':'image-to-image','steps':4,'strength':strength,**metadata}


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.config=Config(self.root/'work',self.root/'archive',iterations=6,min_free_bytes=0,
                           auto_accept=True,buffered=True,exclusive_session=True,display_host=True,appearance_mode='slow-drift')
        self.adapter=ReferenceModels();self.manager=Manager(self.config,self.adapter)
    def tearDown(self):self.temp.cleanup()
    def submit(self):return self.manager.submit(photo((80,120)),'physical-pre-entry')
    def test_first_three_transformations_use_same_original_then_text_loop(self):
        jid=self.submit();source=(self.config.work/jid/'input.png').read_bytes();self.manager.tick()
        job=self.manager.jobs[jid];self.assertEqual(job['status'],'completed',job.get('error'))
        self.assertEqual([x[1] for x in self.adapter.references],[.35,.5,.75])
        self.assertEqual([x[2] for x in self.adapter.references],[43,44,45])
        self.assertTrue(all(x[0]==source for x in self.adapter.references),'must anchor to original, not a drifted generated image')
        self.assertEqual([p[1] for p in self.adapter.prompts],[43,44,45,46,47])
        self.assertEqual([p[0] for p in self.adapter.prompts],['Description '+str(i) for i in range(1,6)])
        records=[json.loads((self.config.archive/jid/f'{i:06d}.json').read_text()) for i in range(1,7)]
        self.assertEqual([r['generation']['method'] for r in records],['upload','image-to-image','image-to-image','image-to-image','text-to-image','text-to-image'])
        for record in records[1:4]:
            self.assertEqual(record['generation']['reference_sha256'],hashlib.sha256(source).hexdigest())
            self.assertEqual(record['generation']['conditioning_dimensions'],[512,512])
            self.assertEqual(record['appearance_mode'],'slow-drift')
        manifest=json.loads((self.config.archive/jid/'manifest.json').read_text())
        self.assertEqual(manifest['generation_policy']['version'],'appearance-reference-v1')
        with (self.config.archive/'master_dataset.csv').open() as file:rows=list(csv.DictReader(file))
        self.assertEqual(rows[1]['reference_strength'],'0.35')
        self.assertEqual(rows[1]['generation_method'],'image-to-image')
        self.assertEqual((self.config.work/jid/'input.png').read_bytes(),source,'reference preparation must not alter canonical input')
    def test_mode_change_is_persisted_and_does_not_change_active_turn(self):
        jid=self.submit();self.manager.action('appearance',value='text-only')
        self.assertEqual(load_mode(self.config.work),'text-only')
        self.assertEqual(self.manager.jobs[jid]['appearance_mode'],'slow-drift')
        self.manager.tick();self.assertEqual(len(self.adapter.references),3)
        self.manager.end_session()
        new=self.submit();self.assertEqual(self.manager.jobs[new]['appearance_mode'],'text-only')
        self.manager.tick();self.assertEqual(len(self.adapter.references),3)
    def test_old_jobs_missing_mode_stay_text_only(self):
        jid=self.submit();del self.manager.jobs[jid]['appearance_mode'];self.manager.tick()
        self.assertEqual(self.manager.jobs[jid]['status'],'completed')
        self.assertEqual(self.adapter.references,[])
    def test_no_silent_fallback_for_adapter_without_reference_support(self):
        manager=Manager(self.config,FakeModels())
        with self.assertRaisesRegex(ValueError,'updated PC host'):manager.action('appearance',value='slow-drift')
        jid=manager.submit(photo(),'physical-pre-entry');manager.tick()
        self.assertEqual(manager.jobs[jid]['status'],'error')
        self.assertIn('reference-image adapter',manager.jobs[jid]['error'])
        self.assertTrue((self.config.work/jid/'input.png').is_file())
    def test_saved_policy_defaults_and_validation(self):
        self.assertEqual(load_mode(self.config.work),'slow-drift')
        save_mode(self.config.work,'text-only');self.assertEqual(load_mode(self.config.work),'text-only')
        self.assertEqual(load_mode(self.config.work,'slow-drift'),'slow-drift')
        with self.assertRaises(ValueError):save_mode(self.config.work,'invalid')
        self.assertEqual(load_mode(self.config.work),'text-only')
        self.assertIsNone(reference_strength('text-only',2));self.assertIsNone(reference_strength('slow-drift',5))
    def test_reference_copy_preserves_aspect_ratio_and_records_both_hashes(self):
        raw=photo((80,120));image,metadata=prepare_reference(raw)
        self.assertEqual(image.size,(512,512));self.assertEqual(image.getpixel((0,0)),(16,16,16))
        self.assertEqual(metadata['reference_sha256'],hashlib.sha256(raw).hexdigest())
        self.assertNotEqual(metadata['conditioning_sha256'],metadata['reference_sha256'])
        self.assertEqual(metadata['conditioning_fit'],'contain-pad')
        with Image.open(io.BytesIO(raw)) as original:self.assertEqual(original.size,(80,120))


class Tensor:
    def __truediv__(self,other):return self

class Pipe:
    def __init__(self):
        self.devices=[];self.calls=[];self.fail=False
        class Tokenizer:
            model_max_length=77
            def num_special_tokens_to_add(self,**kwargs):return 2
            def __call__(self,*args,**kwargs):return SimpleNamespace(input_ids=[5])
        self.tokenizer=Tokenizer()
        self.vae=SimpleNamespace(config=SimpleNamespace(scaling_factor=1),decode=lambda *a,**k:(Tensor(),))
        self.image_processor=SimpleNamespace(postprocess=lambda *a,**k:[Image.new('RGB',(512,512),'orange')])
    def enable_attention_slicing(self):pass
    def to(self,device,**kwargs):self.devices.append(device);self.move_options=kwargs;return self
    def __call__(self,**kwargs):
        self.calls.append(kwargs)
        if self.fail:raise RuntimeError('GPU failed')
        return SimpleNamespace(images=Tensor())


class HomeReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.base=Pipe();self.image=Pipe()
        self.text_factory=Mock(return_value=self.base);self.image_factory=Mock(return_value=self.image)
        self.torch=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:True,empty_cache=Mock(),synchronize=Mock(),reset_peak_memory_stats=Mock(),max_memory_allocated=lambda:1234),
          float16='float16',Generator=lambda **k:SimpleNamespace(manual_seed=lambda seed:seed),
          isfinite=lambda value:SimpleNamespace(all=lambda:True),no_grad=contextlib.nullcontext)
        self.diffusers=SimpleNamespace(AutoPipelineForText2Image=SimpleNamespace(from_pretrained=self.text_factory),
          AutoPipelineForImage2Image=SimpleNamespace(from_pipe=self.image_factory))
        self.modules=patch.dict(sys.modules,{'torch':self.torch,'diffusers':self.diffusers});self.modules.start();self.addCleanup(self.modules.stop)
        self.adapter=HomeModels()
    def tearDown(self):self.temp.cleanup()
    def generate(self,index,strength=None,raw=None):
        destination=self.root/f'{index}.png'
        if strength is None:self.adapter.generate('description',destination,DEFAULTS,index,self.root/'log')
        else:self.adapter.generate_reference('description',destination,DEFAULTS,index,self.root/'log',raw or photo(),strength)
        return destination
    def test_same_weights_reference_cache_steps_seeds_and_return_to_text(self):
        raw=photo((40,60))
        with patch('exhibition.appearance.prepare_reference',wraps=prepare_reference) as prepare:
            for i,strength in enumerate((.35,.5,.75),2):self.generate(i,strength,raw)
            self.assertEqual(prepare.call_count,1)
        self.generate(5)
        self.text_factory.assert_called_once()
        self.image_factory.assert_called_once_with(self.base)
        self.assertEqual([k['num_inference_steps'] for k in self.image.calls],[4,4,4])
        self.assertTrue(all(k['num_inference_steps']*k['strength']>=1 for k in self.image.calls))
        self.assertEqual([k['generator'] for k in self.image.calls],[2,3,4])
        self.assertEqual(self.base.calls[0]['num_inference_steps'],DEFAULTS['steps'])
        self.assertNotIn('image',self.base.calls[0])
        self.assertEqual(self.adapter.last_generation_options['method'],'text-to-image')
        self.assertEqual(self.base.devices[-1],'cpu')
        self.assertEqual(self.base.move_options,{'silence_dtype_warnings':True})
        self.assertEqual(self.torch.cuda.empty_cache.call_count,4)
    def test_reference_failure_frees_gpu_and_does_not_write_output(self):
        self.image.fail=True
        with self.assertRaisesRegex(RuntimeError,'GPU failed'):self.generate(2,.35)
        self.assertEqual(self.base.devices[-1],'cpu')
        self.assertEqual(self.base.move_options,{'silence_dtype_warnings':True})
        self.torch.cuda.empty_cache.assert_called_once()
        self.assertFalse((self.root/'2.png').exists())
        self.assertIsNone(self.adapter.last_generation_options)
    def test_invalid_strength_never_loads_model(self):
        for strength in (0,.1,True,float('nan'),1.1):
            with self.assertRaises(ValueError):self.generate(2,strength)
        self.text_factory.assert_not_called()
