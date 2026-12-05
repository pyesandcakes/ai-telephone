import copy
import json
import math
import struct
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from pathlib import Path
from unittest.mock import patch
from exhibition.typography import Typography, DEFAULT, GRID, font_metadata, MAX_FONT
from exhibition.tests import test_pc_host as pc_fixtures
from exhibition.display_client import handler_for
from exhibition.server import BoundedServer


def font_file(variable=True,woff=False):
    text='Test Variable'.encode('utf-16-be')
    names=struct.pack('>HHH',0,1,18)+struct.pack('>6H',3,1,0x409,1,len(text),0)+text
    tables={b'name':names,b'head':bytes(54),b'cmap':bytes(4),b'maxp':bytes(6),b'glyf':bytes(8),b'loca':bytes(8)}
    if variable:
        tables[b'fvar']=struct.pack('>I6H',0x10000,16,2,2,20,0,0)+b''.join(struct.pack('>4siiiHH',tag,int(lo*65536),int(default*65536),int(hi*65536),0,256+i) for i,(tag,lo,default,hi) in enumerate([(b'wght',100,400,900),(b'ABCD',-.5,.25,1.5)]))
    if woff:
        offset=44+20*len(tables);entries=b'';content=b''
        for tag,data in tables.items():
            compressed=zlib.compress(data);encoded=compressed if len(compressed)<len(data) else data
            entries+=struct.pack('>4sIIII',tag,offset,len(encoded),len(data),0);content+=encoded;offset+=len(encoded)
        return struct.pack('>4sIIHHIHHIIIII',b'wOFF',0x10000,offset,len(tables),0,offset,1,0,0,0,0,0,0)+entries+content
    offset=12+16*len(tables);entries=b'';content=b''
    for tag,data in tables.items():entries+=struct.pack('>4sIII',tag,0,offset,len(data));content+=data;offset+=len(data)
    return struct.pack('>I4H',0x10000,len(tables),0,0,0)+entries+content


class TypographyTests(unittest.TestCase):
    def test_gridlite_shape_includes_all_four_shapes(self):
        self.assertEqual(next(a for a in GRID['axes'] if a['tag']=='ELSH')['max'],4)

    def test_detect_all_axes_regular_style_and_woff(self):
        for woff in (False,True):
            meta,ext=font_metadata(font_file(woff=woff))
            self.assertEqual(ext,'woff' if woff else 'ttf')
            self.assertEqual([a['tag'] for a in meta['axes']],['wght','ABCD'])
            self.assertEqual(meta['axes'][1],{'tag':'ABCD','name':'ABCD','min':-.5,'max':1.5,'default':.25})
        self.assertEqual(font_metadata(font_file(False))[0]['axes'],[])
    def test_reject_invalid_oversized_and_truncated_files(self):
        for raw in (b'not a font',b'wOF2'+bytes(50),font_file()[:70],bytes(MAX_FONT+1)):
            with self.assertRaises(ValueError):font_metadata(raw)
    def test_persistence_validation_duplicate_upload_and_safe_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            library=Typography(folder);data=library.upload(font_file());font=data['fonts'][-1]
            self.assertEqual(library.upload(font_file()),data)
            settings={**DEFAULT,'font':font['id'],'axes':{'wght':700,'ABCD':1.25},'weight':400}
            library.save(settings);restored=Typography(folder)
            self.assertEqual(restored.snapshot()['settings'],settings)
            self.assertIn(b'"ABCD" 1.25',restored.css())
            self.assertEqual(restored.asset(font['file']),font_file())
            for name in ('../typography.json','bad.ttf','a'*64+'.js'):
                with self.assertRaises((ValueError,OSError)):restored.asset(name)
            for bad in ({'axes':{'wght':901}},{'scale':math.nan},{'letterSpacing':5},{'font':'</style>'},{'axes':{'evil':1}},{'style':'normal;url(evil)'},{'lineHeight':True}):
                with self.assertRaises(ValueError):restored.save({**settings,**bad})
            self.assertEqual(restored.snapshot()['settings'],settings)
    def test_refresh_adobe_faces_and_variable_weight(self):
        import io
        css=b'@font-face{font-family:"example";font-weight:100 800;font-style:normal;src:url("https://use.typekit.net/font.woff") format("woff");}@font-face{font-family:"regular";font-weight:400;font-style:italic;src:url("https://use.typekit.net/regular.woff") format("woff");}'
        with tempfile.TemporaryDirectory() as folder,patch('urllib.request.urlopen',return_value=io.BytesIO(css)),patch('urllib.request.OpenerDirector.open',side_effect=[io.BytesIO(font_file(woff=True)),io.BytesIO(font_file(False,woff=True))]):
            fonts=Typography(folder).refresh_adobe()['fonts']
            self.assertEqual(fonts[-2]['axes'][0]['max'],900)
            self.assertEqual(fonts[-2]['axes'][1]['tag'],'ABCD')
            self.assertEqual(fonts[-1]['axes'],[])
            self.assertEqual(fonts[-1]['styles'],[{'weight':400,'style':'italic'}])


class TypographyHTTPTests(unittest.TestCase):
    setUp=pc_fixtures.PCHostTests.setUp
    tearDown=pc_fixtures.PCHostTests.tearDown
    # Reuse setup/teardown without running the inherited playback checks twice.
    def test_private_upload_saved_on_pc_and_synced_to_mac(self):
        server=BoundedServer(('127.0.0.1',0),handler_for(self.cache,'local-token'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base='http://127.0.0.1:'+str(server.server_port)
        def request(origin,path,body=None,key=None):
            req=urllib.request.Request(origin+path,body,{'Authorization':'Bearer '+key} if key else {})
            with urllib.request.urlopen(req) as response:return response.read()
        try:
            for origin in (self.public,self.private,base):
                with self.assertRaises(urllib.error.HTTPError):request(origin,'/api/fonts',font_file())
            data=json.loads(request(base,'/api/fonts',font_file(),'local-token'));font=data['fonts'][-1]
            self.assertEqual(self.host.manager.typography.asset(font['file']),font_file())
            self.assertEqual(self.cache.typography.asset(font['file']),font_file())
            settings={**DEFAULT,'font':font['id'],'axes':{'wght':500,'ABCD':.5},'weight':400}
            request(base,'/api/typography',json.dumps(settings).encode(),'local-token')
            for origin in (self.public,self.private,base):
                self.assertIn(font['family'].encode(),request(origin,'/typography.css'))
                self.assertEqual(request(origin,'/fonts/'+font['file']),font_file())
            self.assertEqual(Typography(self.config.work/'typography').snapshot()['settings'],settings)
            with self.assertRaises(urllib.error.HTTPError) as error:request(self.private,'/api/fonts',b'bad',self.key)
            self.assertEqual(error.exception.code,400)
        finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
