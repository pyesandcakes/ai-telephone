import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from PIL import Image
from exhibition.receipt import render_receipt, LOCATION, GROUP
from exhibition.tests.test_exhibition import photo
from exhibition.tests import test_collection as collection_tests


class ReceiptLayoutTests(unittest.TestCase):
    def test_long_content_stays_within_the_terminal_bitmap_limit(self):
        png=render_receipt(photo((512,512)), 'Long paragraph. '*80, 'X'*400, 6,
                           issued_at=datetime(2026,12,8,17,29,24,tzinfo=timezone(timedelta(hours=1))),
                           receipt_number='ABCDEF123456',session_label='FEED0123',
                           collection_code='0'*39+'1')
        with Image.open(io.BytesIO(png)) as image:
            self.assertEqual(image.width,384)
            self.assertEqual(image.mode,'1')
            self.assertLessEqual(image.height,2400)
            self.assertGreater(image.height,500)

    def test_ambiguous_time_and_invalid_barcodes_are_rejected(self):
        with self.assertRaises(ValueError):
            render_receipt(photo(),'Initial','Prompt',2,issued_at=datetime(2026,12,8))
        for code in ('1234','x'*40,'１'*40):
            with self.assertRaises(ValueError):
                render_receipt(photo(),'Initial','Prompt',2,collection_code=code)

    def test_receipt_barcode_retains_the_collection_token(self):
        try:import zxingcpp
        except ImportError:self.skipTest('Optional independent barcode decoder not installed')
        code=str(2**128-1).zfill(40)
        png=render_receipt(photo(),'Initial interpretation','Selected prompt',2,collection_code=code)
        with Image.open(io.BytesIO(png)) as image:
            result=zxingcpp.read_barcode(image.crop((0,image.height-150,image.width,image.height)))
        self.assertIsNotNone(result)
        self.assertEqual(result.text,code)


class ReceiptMetadataTests(unittest.TestCase):
    setUp = collection_tests.CollectionTests.setUp
    tearDown = collection_tests.CollectionTests.tearDown
    def test_receipt_time_location_and_number_are_persisted_with_the_exact_preview(self):
        result=self.collection.preview(self.code,2)
        record=json.loads((self.collection.root/'prints'/f"{result['job']}.json").read_text())
        self.assertEqual(record['receipt_location'],LOCATION)
        self.assertEqual(record['receipt_group'],GROUP)
        self.assertEqual(GROUP,'Group 4 / CBL3')
        self.assertEqual(LOCATION,'Atlas demo day artifice squad')
        self.assertEqual(record['receipt_number'],result['job'][:12].upper())
        local=datetime.fromisoformat(record['receipt_issued'])
        created=datetime.fromisoformat(record['created'])
        self.assertIsNotNone(local.utcoffset())
        self.assertEqual(local,created)
        self.assertEqual(self.collection.print_bitmap(self.code,result['job'])['png'],result['png'])

if __name__=='__main__':unittest.main()

class MultipleReceiptTests(unittest.TestCase):
    setUp = collection_tests.CollectionTests.setUp
    tearDown = collection_tests.CollectionTests.tearDown

    def test_multiple_selection_is_sorted_and_exact_pages_are_reused(self):
        import base64
        from exhibition.receipt import render_receipt_pages
        result = self.collection.preview(self.code,[3,2])
        record = json.loads((self.collection.root/'prints'/f"{result['job']}.json").read_text())
        self.assertEqual(record['iterations'],[1,2,3])
        self.assertEqual(result['pages'],self.collection.print_bitmap(self.code,result['job'])['pages'])
        pages = render_receipt_pages([{'image':photo((512,512)),'prompt':'Prompt '+str(i),'iteration':i} for i in range(2,12)],'Initial')
        self.assertGreater(len(pages),1)
        for page in pages:
            with Image.open(io.BytesIO(page)) as image:
                self.assertEqual(image.width,384)
                self.assertLessEqual(image.height,2400)
        path=self.collection.root/'prints'/f"{result['job']}.png"
        path.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.collection.print_bitmap(self.code,result['job'])

    def test_original_is_first_even_when_only_a_generation_is_selected(self):
        from unittest.mock import patch
        from exhibition.receipt import render_receipt_pages
        with patch('exhibition.collection.render_receipt_pages', wraps=render_receipt_pages) as render:
            result=self.collection.preview(self.code,3)
        items=render.call_args.args[0]
        self.assertEqual([item['iteration'] for item in items],[1,3])
        self.assertEqual(items[0]['image'],self.collection.frame(self.code,1)[2])
        self.assertEqual(items[1]['image'],self.collection.frame(self.code,3)[2])
        record=json.loads((self.collection.root/'prints'/f"{result['job']}.json").read_text())
        self.assertEqual(record['iterations'],[1,3])

    def test_original_is_not_duplicated_when_selected_explicitly(self):
        for selection, expected in (([3,1,2],[1,2,3]),([1],[1])):
            result=self.collection.preview(self.code,selection)
            record=json.loads((self.collection.root/'prints'/f"{result['job']}.json").read_text())
            self.assertEqual(record['iterations'],expected)

    def test_invalid_multiple_selections_do_not_create_jobs(self):
        for values in ([],[2,2],[True],[2,'3'],[0],[101],[2,99]):
            with self.assertRaises(ValueError):self.collection.preview(self.code,values)
        self.assertEqual(list((self.collection.root/'prints').glob('*.json')),[])
