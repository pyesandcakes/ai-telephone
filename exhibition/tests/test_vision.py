import base64
import io
import json
import unittest
import urllib.error
from unittest.mock import Mock, patch
from models import vision_payload
from exhibition.vision import ExhibitionModels
from exhibition.inference_lock import CoordinatedExhibitionModels


def response(caption='A photograph.'):
    return io.BytesIO(json.dumps({'message':{'content':caption}}).encode())


def failure(detail, code=400):
    return urllib.error.HTTPError('http://127.0.0.1:11434/api/chat',code,'Bad Request',{},io.BytesIO(json.dumps({'error':detail}).encode()))


class VisionTests(unittest.TestCase):
    def test_context_overflow_retries_same_pixels_and_records_settings(self):
        opener=Mock()
        opener.open.side_effect=[failure('request (3390 tokens) exceeds the available context size (2048 tokens), try increasing it'),response()]
        adapter=ExhibitionModels()
        with patch('exhibition.vision.urllib.request.build_opener',return_value=opener):
            self.assertEqual(adapter.describe(b'original PNG',{'vision_model':'qwen2.5vl:3b'},42),'A photograph.')
        payloads=[json.loads(c.args[0].data) for c in opener.open.call_args_list]
        self.assertEqual([p['options']['num_ctx'] for p in payloads],[2048,4096])
        self.assertEqual(payloads[0]['messages'],payloads[1]['messages'])
        self.assertEqual(base64.b64decode(payloads[1]['messages'][0]['images'][0]),b'original PNG')
        self.assertEqual(adapter.last_vision_options['num_ctx'],4096)
        self.assertEqual(vision_payload(b'x','model',42)['options']['num_ctx'],2048)

    def test_unrelated_error_is_reported_without_retry(self):
        opener=Mock();opener.open.side_effect=failure('invalid image')
        with patch('exhibition.vision.urllib.request.build_opener',return_value=opener):
            with self.assertRaisesRegex(ValueError,'invalid image'):
                ExhibitionModels().describe(b'x',{'vision_model':'qwen2.5vl:3b'},42)
        self.assertEqual(opener.open.call_count,1)

    def test_context_growth_is_bounded(self):
        opener=Mock();opener.open.side_effect=failure('request (60000 tokens) exceeds the available context size (2048 tokens)')
        with patch('exhibition.vision.urllib.request.build_opener',return_value=opener):
            with self.assertRaisesRegex(ValueError,'context limit'):
                ExhibitionModels().describe(b'x',{'vision_model':'qwen2.5vl:3b'},42)
        self.assertEqual(opener.open.call_count,1)

    def test_coordinated_exhibition_adapter_uses_full_resolution_fix(self):
        with patch('exhibition.inference_lock.exclusive') as lock, patch('exhibition.vision.ExhibitionModels.describe',return_value='description') as describe, patch.dict('os.environ',{'EXHIBITION_INFERENCE_LOCK':'/test/lock'}):
            self.assertEqual(CoordinatedExhibitionModels().describe(b'pixels',{},42),'description')
        lock.assert_called_once_with('/test/lock')
        describe.assert_called_once_with(b'pixels',{},42)

if __name__=='__main__':unittest.main()
