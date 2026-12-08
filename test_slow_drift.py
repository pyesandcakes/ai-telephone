import base64
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import nullcontext
from PIL import Image

from app import Installation, settings_from
from models import LocalModels
from slow_drift import prepare_reference, reference_strength
from test_app import RecordingModels


class ReferenceModels(RecordingModels):
    def __init__(self):
        super().__init__();self.references=[]
    def generate_reference(self,prompt,destination,settings,seed,log_path,reference_png,strength):
        self.references.append((prompt,reference_png,strength,seed))
        super().generate(prompt,destination,settings,seed,log_path)


class SlowDriftTests(unittest.TestCase):
    def test_schedule_preserves_original_photo_and_feedback(self):
        with tempfile.TemporaryDirectory() as temp:
            adapter=ReferenceModels();app=Installation(temp,demo=True,adapter=adapter)
            photo=(adapter.folder/adapter.sequence['frames'][0]['image']).read_bytes()
            run=app.start({'input_type':'photo','photo':base64.b64encode(photo).decode(),
                           'appearance_mode':'slow-drift','limit':6,'interval':0})
            app.thread.join(5)
            self.assertFalse(app.active());self.assertEqual(app.phase,'completed',app.error)
            folder=Path(temp)/run;original=(folder/'initial.png').read_bytes()
            self.assertEqual(adapter.pixels[0],original)
            self.assertEqual(adapter.inputs,[f'Description {i}' for i in range(1,6)])
            self.assertEqual([r[2] for r in adapter.references],[.35,.50,.75])
            self.assertTrue(all(r[1]==original for r in adapter.references))
            self.assertEqual([r[0] for r in adapter.references],['Description 1','Description 2','Description 3'])
            records=[json.loads(p.read_text()) for p in sorted(folder.glob('[0-9]'*6+'.json'))]
            self.assertEqual([r['generation']['method'] for r in records],['upload']+['image-to-image']*3+['text-to-image']*2)
            self.assertEqual([r['generation']['effective_denoise_steps'] for r in records[1:4]],[1,2,3])
            self.assertEqual(json.loads((folder/'manifest.json').read_text())['settings']['appearance_mode'],'slow-drift')
            self.assertEqual((folder/'000001.png').read_bytes(),original)

    def test_validation_and_original_default(self):
        self.assertEqual(settings_from({})['appearance_mode'],'text-only')
        for mode in ('bad',True,[] ):
            with self.assertRaises(ValueError):settings_from({'appearance_mode':mode})
        self.assertEqual([reference_strength('slow-drift',i) for i in range(1,7)],[None,.35,.5,.75,None,None])
        with tempfile.TemporaryDirectory() as temp:
            adapter=RecordingModels();app=Installation(temp,demo=True,adapter=adapter)
            photo=(adapter.folder/adapter.sequence['frames'][0]['image']).read_bytes()
            for data in ({'prompt':'text','appearance_mode':'slow-drift'},
                         {'input_type':'photo','photo':base64.b64encode(photo).decode(),'appearance_mode':'slow-drift'}):
                with self.assertRaises(ValueError):app.start(data)
            self.assertEqual(app.runs(),[])

    def test_conditioning_preserves_aspect_ratio_and_source_bytes(self):
        output=io.BytesIO();Image.new('RGB',(800,400),'red').save(output,'PNG');raw=output.getvalue()
        conditioned=prepare_reference(raw)
        self.assertEqual(conditioned.size,(512,512));self.assertEqual(conditioned.getpixel((0,0)),(16,16,16))
        self.assertEqual(conditioned.getpixel((256,256)),(255,0,0));self.assertEqual(output.getvalue(),raw)

    def test_adapter_passes_reference_only_to_image_worker(self):
        with tempfile.TemporaryDirectory() as temp,patch('models.subprocess.run') as child:
            LocalModels().generate_reference('next caption',Path(temp)/'out.png',settings_from({}),9,Path(temp)/'log',b'pixels',.5)
            request=json.loads(child.call_args.kwargs['input'])
            self.assertEqual(request['prompt'],'next caption');self.assertEqual(request['steps'],4)
            self.assertEqual(base64.b64decode(request['reference_png']),b'pixels');self.assertEqual(request['strength'],.5)

    def test_worker_reuses_checkpoint_and_keeps_text_generation_unchanged(self):
        import image_worker
        for reference in (False,True):
            calls=[]
            class Tensor:
                def __truediv__(self,value):return self
            class Pipeline:
                def __init__(self):
                    self.vae=SimpleNamespace(config=SimpleNamespace(scaling_factor=1),decode=lambda *a,**k:[Tensor()])
                    self.image_processor=SimpleNamespace(postprocess=lambda *a,**k:[Image.new('RGB',(512,512),'white')])
                def to(self,device):return self
                def enable_attention_slicing(self):pass
                def __call__(self,**kwargs):calls.append(kwargs);return SimpleNamespace(images=Tensor())
            pipe=Pipeline()
            text=SimpleNamespace(from_pretrained=lambda *a,**k:pipe)
            reused=[]
            def from_pipe(value):reused.append(value);return value
            diffusers=SimpleNamespace(AutoPipelineForText2Image=text,AutoPipelineForImage2Image=SimpleNamespace(from_pipe=from_pipe))
            generator=SimpleNamespace(manual_seed=lambda seed:seed)
            torch=SimpleNamespace(backends=SimpleNamespace(mps=SimpleNamespace(is_available=lambda:False)),
                                  cuda=SimpleNamespace(is_available=lambda:False),float16='fp16',float32='fp32',__version__='mock',
                                  Generator=lambda **k:generator,isfinite=lambda value:SimpleNamespace(all=lambda:True),no_grad=nullcontext)
            with tempfile.TemporaryDirectory() as temp,patch.dict('sys.modules',{'torch':torch,'diffusers':diffusers}):
                request={'prompt':'visible description','steps':1,'seed':42,'model':'same-model','revision':'same-revision','destination':str(Path(temp)/'out.png')}
                if reference:
                    image=io.BytesIO();Image.new('RGB',(800,400),'red').save(image,'PNG')
                    request.update(reference_png=base64.b64encode(image.getvalue()).decode(),strength=.35)
                image_worker.generate(request)
                self.assertTrue(Path(request['destination']).is_file())
                self.assertEqual(calls[0]['prompt'],'visible description')
                self.assertEqual(calls[0]['num_inference_steps'],4 if reference else 1)
                self.assertEqual(reused,[pipe] if reference else [])
                if reference:self.assertEqual(calls[0]['image'].size,(512,512));self.assertNotIn('width',calls[0])
                else:self.assertEqual(calls[0]['width'],512);self.assertNotIn('image',calls[0])

if __name__=='__main__':unittest.main()
