"""Prompt coverage, telemetry, and conservative startup repair regression checks."""
import io
import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
import torch
import launch
from exhibition.prompt_encoding import prompt_arguments
from exhibition.vision import ExhibitionModels

class Tokenizer:
    model_max_length=7;pad_token_id=0
    def __init__(self):self.seen=[]
    def __call__(self,prompt,**kwargs):
        self.seen.append(kwargs);return SimpleNamespace(input_ids=list(range(10,10+len(prompt.split()))))
    def num_special_tokens_to_add(self,**kwargs):return 2
    def build_inputs_with_special_tokens(self,ids):return [1]+ids+[2]

class Encoder:
    config=SimpleNamespace(use_attention_mask=True)
    def __call__(self,ids,attention_mask=None):
        self.ids=ids;self.mask=attention_mask
        return (ids.unsqueeze(-1).float(),)

class PromptTests(unittest.TestCase):
    def test_long_caption_keeps_every_content_token_in_order_with_masks(self):
        pipe=SimpleNamespace(tokenizer=Tokenizer(),text_encoder=Encoder())
        args,meta=prompt_arguments(pipe,'one two three four five six seven eight nine ten eleven twelve','cpu')
        self.assertNotIn('prompt',args);self.assertEqual(args['prompt_embeds'].shape,(1,21,1))
        self.assertEqual(meta['windows'],3);self.assertEqual(meta['content_tokens'],12)
        content=[n for row in pipe.text_encoder.ids.tolist() for n in row if n>=10]
        self.assertEqual(content,list(range(10,22)))
        self.assertEqual(pipe.text_encoder.mask[-1].tolist(),[1,1,1,1,0,0,0])
        self.assertTrue(all(call['truncation'] is False for call in pipe.tokenizer.seen))
    def test_short_caption_preserves_native_encoding_path(self):
        pipe=SimpleNamespace(tokenizer=Tokenizer(),text_encoder=Mock())
        args,meta=prompt_arguments(pipe,'one two three four five','cpu')
        self.assertEqual(args,{'prompt':'one two three four five'});self.assertEqual(meta['windows'],1)
        pipe.text_encoder.assert_not_called()
    def test_vision_server_timings_are_recorded_without_modifying_pixels(self):
        result={'message':{'content':'A photo.'},'load_duration':123,'eval_count':15,'prompt_eval_duration':456}
        opener=Mock();opener.open.return_value=io.BytesIO(json.dumps(result).encode())
        adapter=ExhibitionModels()
        with patch('exhibition.vision.urllib.request.build_opener',return_value=opener):
            adapter.describe(b'original PNG',{'vision_model':'qwen2.5vl:3b'},42)
        self.assertEqual(adapter.last_vision_metrics,{'load_duration':123,'eval_count':15,'prompt_eval_duration':456,'attempts':1})

class StartupTests(unittest.TestCase):
    def test_cold_import_timeout_gets_one_longer_probe_and_no_reinstall(self):
        with patch('launch.required_packages',return_value={'torch':'2.8.0'}),patch('importlib.metadata.version',return_value='2.8.0+cu126'),patch('launch.run') as install,patch('launch.subprocess.run',side_effect=[subprocess.TimeoutExpired('torch',60),SimpleNamespace(stdout='{"cuda":"12.6"}')]) as probe:
            launch.ensure_packages(backend='cu126')
        install.assert_not_called();self.assertEqual([call.kwargs['timeout'] for call in probe.call_args_list],[60,180])
    def test_two_import_timeouts_stop_without_reinstalling(self):
        with patch('launch.required_packages',return_value={'torch':'2.8.0'}),patch('importlib.metadata.version',return_value='2.8.0'),patch('launch.run') as install,patch('launch.subprocess.run',side_effect=subprocess.TimeoutExpired('torch',60)):
            with self.assertRaisesRegex(RuntimeError,'No packages were reinstalled'):launch.ensure_packages(backend='cu126')
        install.assert_not_called()
    def test_failed_repair_stops_and_surfaces_the_original_error(self):
        failure=subprocess.CalledProcessError(1,'torch',stderr='DLL load failed: example.dll')
        with patch('launch.required_packages',return_value={'torch':'2.8.0'}),patch('importlib.metadata.version',return_value='2.8.0'),patch('launch.run') as install,patch('launch.subprocess.run',side_effect=failure),patch.dict('os.environ',{'AI_TELEPHONE_TORCH_REPAIR':'1'}),patch('sys.stdout',new_callable=io.StringIO) as output:
            with self.assertRaisesRegex(RuntimeError,'after repair'):launch.ensure_packages(backend='cu126')
            self.assertIn('DLL load failed: example.dll',output.getvalue())
        install.assert_not_called()

if __name__=='__main__':unittest.main()
