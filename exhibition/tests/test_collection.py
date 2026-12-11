import base64
import io
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from PIL import Image, ImageDraw
from exhibition.collection import Collection, barcode_svg, ticket_svg, ticket_code, receipt_id
from exhibition.config import Config
from exhibition.queue_manager import Manager
from exhibition.server import BoundedServer, handler_for
from exhibition.tests.test_exhibition import FakeModels, photo
from exhibition.archive import digest


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();root=Path(self.temp.name)
        config=Config(root/'work',root/'archive',iterations=3,min_free_bytes=0,
                      auto_accept=True,buffered=True,exclusive_session=True,display_host=True)
        self.manager=Manager(config,FakeModels())
        self.manager.submit(photo(),'physical-pre-entry')
        self.jid=self.manager.session_id;self.code=ticket_code(self.jid)
        self.manager.tick();self.manager.end_session()
        self.collection=Collection(self.manager)
        self.servers=[]
    def tearDown(self):
        for server,thread in self.servers:
            server.shutdown();server.server_close();thread.join()
        self.temp.cleanup()
    def server(self,private):
        self.manager.collection=self.collection
        server=BoundedServer(('127.0.0.1',0),handler_for(self.manager,private))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();self.servers.append((server,thread))
        return 'http://127.0.0.1:'+str(server.server_port)
    def request(self,url,data=None,key=None):
        headers={'Authorization':'Bearer '+key} if key else {}
        req=urllib.request.Request(url,json.dumps(data).encode() if data is not None else None,headers)
        try:
            with urllib.request.urlopen(req,timeout=3) as r:return r.status,r.read()
        except urllib.error.HTTPError as r:return r.code,r.read()
    def test_collection_survives_normal_cleanup_and_restart(self):
        work=self.manager.config.work/self.jid
        self.assertFalse(list(work.glob('*.png')))
        self.assertFalse(list(work.glob('*.display.webp')))
        restored=Manager(self.manager.config,processing_enabled=False)
        collection=Collection(restored)
        self.assertEqual(collection.key,self.collection.key)
        self.assertEqual(collection.resolve(self.code)['frames'][1]['prompt'],'Description 1')
        self.assertEqual(collection.resolve(self.code)['initial'],'Description 1')
        self.assertEqual(collection.resolve(self.code)['frames'][1]['caption'],'Description 2')
        self.assertTrue(collection.resolve(self.code)['closed'])
        self.assertEqual(len(collection.frame(self.code,2)[2])>0,True)
    def test_exact_preview_and_single_print_attempt(self):
        preview=self.collection.preview(self.code,2)
        bitmap=base64.b64decode(preview['png'])
        with Image.open(io.BytesIO(bitmap)) as image:
            self.assertEqual(image.width,384);self.assertLessEqual(image.height,2400)
            self.assertEqual(image.mode,'1')
        self.assertEqual(digest(b''.join(base64.b64decode(page['png']) for page in preview['pages'])),preview['sha256'])
        self.assertEqual(self.collection.print_bitmap(self.code,preview['job'])['png'],preview['png'])
        self.collection.print_state(self.code,preview['job'],'printing')
        with self.assertRaises(ValueError):self.collection.print_state(self.code,preview['job'],'printing')
        self.collection.print_state(self.code,preview['job'],'printed')
        self.assertTrue(self.collection.print_state(self.code,preview['job'],'printed')['already_applied'])
        with self.assertRaises(ValueError):self.collection.print_state(self.code,preview['job'],'failed')
    def test_wrong_ticket_or_corrupt_archive_never_prints(self):
        for code in ('../etc/passwd','9'*40,'123',None):
            with self.assertRaises(ValueError):self.collection.resolve(code)
        for iteration in (True,0,'2',101):
            with self.assertRaises(ValueError):self.collection.frame(self.code,iteration)
        (self.manager.config.archive/self.jid/'000002.webp').write_bytes(b'corrupt')
        with self.assertRaises(ValueError):self.collection.preview(self.code,2)
    def test_another_ticket_cannot_read_or_complete_print(self):
        preview=self.collection.preview(self.code,2)
        other=self.manager.submit(photo(),'physical-pre-entry');code=ticket_code(other)
        with self.assertRaises(ValueError):self.collection.print_bitmap(code,preview['job'])
        with self.assertRaises(ValueError):self.collection.print_state(code,preview['job'],'printing')
    def test_terminal_credential_has_no_operator_access(self):
        url=self.server(True)
        code,raw=self.request(url+'/api/collection',{'operation':'resolve','ticket':self.code},self.collection.key)
        self.assertEqual(code,200);self.assertEqual(len(json.loads(raw)['frames']),3)
        self.assertEqual(self.request(url+'/api/dashboard',key=self.collection.key)[0],401)
        self.assertEqual(self.request(url+'/api/action',{'action':'pause','value':True},self.collection.key)[0],403)
        for key in (None,self.manager.token,'wrong'):
            self.assertEqual(self.request(url+'/api/collection',{'operation':'resolve','ticket':self.code},key)[0],403)
    def test_public_port_never_exposes_collection_or_prints(self):
        url=self.server(False)
        self.assertEqual(self.request(url+'/api/collection',{'operation':'resolve','ticket':self.code},self.collection.key)[0],404)
        self.assertEqual(self.request(url+'/ticket/'+self.jid+'.svg')[0],200)
        self.manager.config.invite_key='private-invitation'
        self.assertEqual(self.request(url+'/ticket/'+self.jid+'.svg')[0],401)
    def test_api_preview_is_identical_to_downloaded_print(self):
        url=self.server(True)+'/api/collection'
        def call(data):
            status,raw=self.request(url,{'ticket':self.code,**data},self.collection.key)
            self.assertEqual(status,200);return json.loads(raw)
        preview=call({'operation':'preview','iteration':3})
        self.assertEqual(call({'operation':'print-bitmap','job':preview['job']})['png'],preview['png'])
        call({'operation':'state','job':preview['job'],'state':'printing'})
        call({'operation':'state','job':preview['job'],'state':'uncertain'})
    def test_numeric_ticket_preserves_full_random_id(self):
        for receipt in ('0'*32,'f'*32,self.jid,'0'*31+'1'):
            self.assertEqual(receipt_id(ticket_code(receipt)),receipt)
    def test_barcode_decodes_independently(self):
        try:import zxingcpp
        except ImportError:self.skipTest('Optional independent barcode decoder not installed')
        for receipt in ('0'*32,'f'*32,self.jid):
            root=ET.fromstring(barcode_svg(receipt));width=int(root.attrib['viewBox'].split()[2])
            image=Image.new('RGB',(width*2,220),'white');draw=ImageDraw.Draw(image)
            for rect in root.findall('.//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect'):
                x,y,w,h=[int(rect.attrib[k])*2 for k in ('x','y','width','height')]
                draw.rectangle((x,y,x+w-1,y+h-1),fill='black')
            result=zxingcpp.read_barcode(image)
            self.assertIsNotNone(result);self.assertEqual(result.text,ticket_code(receipt))

    def test_phone_qr_ticket_decodes_independently(self):
        try:import zxingcpp
        except ImportError:self.skipTest('Optional independent barcode decoder not installed')
        for receipt in ('0'*32,'f'*32,self.jid):
            root=ET.fromstring(ticket_svg(receipt));_,_,w,h=map(int,root.attrib['viewBox'].split())
            image=Image.new('RGB',(w*8,h*8),'white');draw=ImageDraw.Draw(image)
            for rect in root.findall('.//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect'):
                x,y,width,height=[int(rect.attrib[k])*8 for k in ('x','y','width','height')]
                draw.rectangle((x,y,x+width-1,y+height-1),fill='black')
            result=zxingcpp.read_barcode(image)
            self.assertIsNotNone(result);self.assertEqual(result.text,ticket_code(receipt))

    def test_browser_barcode_decodes_independently(self):
        import shutil
        import subprocess
        try:import zxingcpp
        except ImportError:self.skipTest('Optional independent barcode decoder not installed')
        if not shutil.which('node'):self.skipTest('Optional Node browser harness not installed')
        source=Path(__file__).parents[1]/'web'/'upload.js'
        script="""const fs=require('fs'),vm=require('vm');const s=fs.readFileSync(process.argv[1],'utf8');const a=s.indexOf('function linearTicket(code)'),b=s.indexOf('function renderTicket()',a);const c={encodeURIComponent};vm.createContext(c);vm.runInContext(s.slice(a,b),c);process.stdout.write(decodeURIComponent(c.linearTicket(process.argv[2]).split(',').slice(1).join(',')));"""
        for receipt in ('0'*32,'f'*32,self.jid):
            code=ticket_code(receipt)
            svg=subprocess.run(['node','-e',script,str(source),code],check=True,capture_output=True,text=True).stdout
            root=ET.fromstring(svg);_,_,w,h=map(int,root.attrib['viewBox'].split())
            image=Image.new('RGB',(w*4,h*4),'white');draw=ImageDraw.Draw(image)
            for rect in root.findall('.//{http://www.w3.org/2000/svg}g/{http://www.w3.org/2000/svg}rect'):
                x,y,width,height=[int(rect.attrib[k])*4 for k in ('x','y','width','height')]
                draw.rectangle((x,y,x+width-1,y+height-1),fill='black')
            result=zxingcpp.read_barcode(image)
            self.assertIsNotNone(result);self.assertEqual(result.text,code)

if __name__=='__main__':unittest.main()
