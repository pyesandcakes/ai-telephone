"""Persistent PC typography and bounded OpenType metadata parsing (no model dependencies)."""
import hashlib
import json
import math
import re
import struct
import threading
import urllib.request
from urllib.parse import urlparse
import zlib
from pathlib import Path
from .settings import private_write

MAX_FONT = 12 * 1024 * 1024
KIT = 'https://use.typekit.net/iks5fbc.css'
GRID = {'id':'adobe-gridlite-pe-variable','family':'gridlite-pe-variable','label':'Gridlite PE Variable · Adobe','source':'adobe','styles':[{'weight':900,'style':'normal'}], 'axes':[{'tag':tag,'name':name,'min':lo,'max':hi,'default':default} for tag,name,lo,hi,default in [('BACK','Background',1,900,1),('ELSH','Shape',1,4,3),('RECT','Rectangle',1,900,1),('wght','Weight',1,900,900)]]}
DEFAULT = {'font':GRID['id'],'axes':{'BACK':1,'ELSH':3,'RECT':1,'wght':900},'weight':900,'style':'normal','scale':1,'lineHeight':1.45,'letterSpacing':0}

def font_metadata(raw):
    """Read name/fvar tables from a single TTF, OTF or WOFF, with bounded inflation."""
    if len(raw)<28 or len(raw)>MAX_FONT:raise ValueError('Choose a font file up to 12 MB.')
    tables={};total=0
    try:
        magic=raw[:4]
        if magic==b'wOFF':
            count=struct.unpack_from('>H',raw,12)[0]
            if not 1<=count<=256:raise ValueError()
            for i in range(count):
                tag,offset,compressed,size,_=struct.unpack_from('>4sIIII',raw,44+20*i)
                total+=size
                if total>MAX_FONT or offset+compressed>len(raw):raise ValueError()
                data=raw[offset:offset+compressed]
                if compressed<size:
                    obj=zlib.decompressobj();data=obj.decompress(data,size+1)
                    if len(data)!=size or not obj.eof:raise ValueError()
                if len(data)!=size:raise ValueError()
                tables[tag]=data
            ext='woff'
        elif magic in (b'\x00\x01\x00\x00',b'OTTO',b'true'):
            count=struct.unpack_from('>H',raw,4)[0]
            if not 1<=count<=256:raise ValueError()
            for i in range(count):
                tag,_,offset,size=struct.unpack_from('>4sIII',raw,12+16*i)
                if size>MAX_FONT or offset+size>len(raw):raise ValueError()
                tables[tag]=raw[offset:offset+size]
            ext='otf' if magic==b'OTTO' else 'ttf'
        else:raise ValueError()
        if not all(t in tables for t in (b'name',b'head',b'cmap',b'maxp')) or len(tables[b'head'])<54 or len(tables[b'maxp'])<6 or len(tables[b'cmap'])<4:raise ValueError()
        if not (b'CFF ' in tables or b'CFF2' in tables or (b'glyf' in tables and b'loca' in tables)):raise ValueError()
        names={};data=tables[b'name'];_,count,start=struct.unpack_from('>HHH',data)
        if count>4096:raise ValueError()
        for i in range(count):
            platform,encoding,language,nid,length,offset=struct.unpack_from('>6H',data,6+12*i)
            if start+offset+length>len(data):raise ValueError()
            text=data[start+offset:start+offset+length].decode('utf-16-be' if platform in (0,3) else 'mac_roman',errors='replace')
            if text and (nid not in names or language==0x409):names[nid]=text[:160]
        axes=[]
        if b'fvar' in tables:
            data=tables[b'fvar'];offset,_,count,size=struct.unpack_from('>4H',data,4)
            if count>64 or size<20:raise ValueError()
            for i in range(count):
                tag,lo,default,hi,flags,nid=struct.unpack_from('>4siiiHH',data,offset+i*size)
                tag=tag.decode('ascii')
                if not re.fullmatch('[A-Za-z0-9 ]{4}',tag) or not lo<=default<=hi:raise ValueError()
                axes.append({'tag':tag,'name':names.get(nid,tag),'min':lo/65536,'max':hi/65536,'default':default/65536})
        weight=struct.unpack_from('>H',tables[b'OS/2'],4)[0] if len(tables.get(b'OS/2',b''))>=6 else 400
        italic=bool(struct.unpack_from('>H',tables[b'head'],44)[0]&2)
        return {'label':names.get(16,names.get(1,'Uploaded font'))+' · '+names.get(17,names.get(2,'Regular')),'axes':axes,'styles':[{'weight':max(1,min(1000,weight)),'style':'italic' if italic else 'normal'}]},ext
    except (ValueError,struct.error,UnicodeError,zlib.error,IndexError):
        raise ValueError('Invalid or unsupported font. Upload a TTF, OTF or WOFF file (export WOFF2 as TTF/OTF first).') from None

class Typography:
    def __init__(self,root):
        self.root=Path(root);self.lock=threading.RLock()
        file=self.root/'typography.json'
        self.data=json.loads(file.read_text()) if file.exists() else {'fonts':[GRID],'settings':dict(DEFAULT),'revision':0}
    def snapshot(self):
        with self.lock:return json.loads(json.dumps(self.data))
    def persist(self):private_write(self.root/'typography.json',json.dumps(self.data).encode())
    def asset(self,name):
        if not re.fullmatch(r'[a-f0-9]{64}\.(ttf|otf|woff)',name):raise ValueError('Invalid font asset')
        return (self.root/'fonts'/name).read_bytes()
    def upload(self,raw):
        meta,ext=font_metadata(raw);digest=hashlib.sha256(raw).hexdigest();fid='upload-'+digest
        with self.lock:
            if not any(f['id']==fid for f in self.data['fonts']):
                if len([f for f in self.data['fonts'] if f['source']=='upload'])>=32:raise ValueError('The font library is full (32 uploaded fonts).')
                name=digest+'.'+ext;private_write(self.root/'fonts'/name,raw)
                self.data['fonts'].append({**meta,'id':fid,'family':'telephone-'+digest,'source':'upload','file':name})
                self.data['revision']+=1;self.persist()
            return self.snapshot()
    def save(self,value):
        with self.lock:
            font=next((f for f in self.data['fonts'] if f['id']==value.get('font')),None)
            if not font:raise ValueError('Choose a saved font')
            def number(v,lo,hi):
                if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Typography value outside its supported range')
                return v
            axes=value.get('axes',{})
            if not isinstance(axes,dict) or set(axes)-{a['tag'] for a in font['axes']}:raise ValueError('Unknown font axis')
            style=next((s for s in font['styles'] if s['weight']==value.get('weight') and s['style']==value.get('style')),None)
            if not style:raise ValueError('Choose a supported font style')
            settings={'font':font['id'],'axes':{a['tag']:number(axes.get(a['tag'],a['default']),a['min'],a['max']) for a in font['axes']},**style,'scale':number(value.get('scale',1),.5,2),'lineHeight':number(value.get('lineHeight',1.45),.8,2.5),'letterSpacing':number(value.get('letterSpacing',0),-.1,.5)}
            self.data['settings']=settings;self.data['revision']+=1;self.persist();return self.snapshot()
    def refresh_adobe(self):
        request=urllib.request.Request(KIT,headers={'User-Agent':'AI-Telephone/1.0'})
        with urllib.request.urlopen(request,timeout=10) as response:raw=response.read(256*1024+1)
        if len(raw)>256*1024:raise ValueError('Adobe stylesheet exceeds limit')
        fonts={};inspected=set()
        for block in re.findall(r'@font-face\s*\{([^}]+)\}',raw.decode()):
            match=re.search(r'font-family:\s*[\"\']([a-zA-Z0-9_-]+)[\"\']',block)
            if not match:continue
            family=match[1]
            if family=='gridlite-pe-variable':fonts[family]=GRID;continue
            weight=re.search(r'font-weight:\s*(\d+)(?:\s+(\d+))?',block);style=re.search(r'font-style:\s*(normal|italic|oblique)',block)
            if not weight:continue
            lo=int(weight[1]);hi=int(weight[2] or lo)
            font=fonts.setdefault(family,{'id':'adobe-'+family,'family':family,'label':family+' · Adobe','source':'adobe','styles':[],'axes':[]})
            font['styles'].append({'weight':lo,'style':style[1] if style else 'normal'})
            if family not in inspected:
                # Adobe CSS does not list custom axes. Inspect WOFF
                # metadata in memory to discover every custom axis; never store
                # or serve Adobe font binaries from our host.
                match=re.search(r'url\([\"\']?(https://use\.typekit\.net/[^)\"\']+)[\"\']?\)\s*format\([\"\']woff[\"\']\)',block)
                if not match:raise ValueError('Adobe font has no readable WOFF metadata: '+family)
                url=match[1]
                class AdobeOnly(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self,request,fp,code,msg,headers,newurl):
                        parsed=urlparse(newurl)
                        if parsed.scheme!='https' or parsed.hostname!='use.typekit.net':raise ValueError('Unexpected Adobe font redirect')
                        return super().redirect_request(request,fp,code,msg,headers,newurl)
                opener=urllib.request.build_opener(AdobeOnly())
                with opener.open(url,timeout=15) as response:binary=response.read(MAX_FONT+1)
                metadata,_=font_metadata(binary)
                font['axes']=metadata['axes'];inspected.add(family)
        if not fonts:raise ValueError('No fonts found in Adobe web project')
        with self.lock:
            # Keep saved faces if Adobe is temporarily changed; existing selections remain valid.
            byid={f['id']:f for f in self.data['fonts']};byid.update({f['id']:f for f in fonts.values()})
            self.data['fonts']=list(byid.values());self.data['revision']+=1;self.persist();return self.snapshot()
    def css(self):return stylesheet(self.snapshot())

def stylesheet(data):
    settings=data['settings'];font=next(f for f in data['fonts'] if f['id']==settings['font'])
    faces=''.join('@font-face{font-family:"'+f['family']+'";src:url("/fonts/'+f['file']+'");font-weight:1 1000;font-style:'+f['styles'][0]['style']+';font-display:swap;}' for f in data['fonts'] if f['source']=='upload')
    axes=','.join('"'+tag+'" '+str(value) for tag,value in settings['axes'].items()) or 'normal'
    return (faces+':root{--interface-font:"'+font['family']+'",sans-serif;--type-scale:'+str(settings['scale'])+';--type-line:'+str(settings['lineHeight'])+';font-family:var(--interface-font);font-weight:'+str(settings['weight'])+';font-style:'+settings['style']+';font-variation-settings:'+axes+';letter-spacing:'+str(settings['letterSpacing'])+'em;}body{font-size:calc(17px * var(--type-scale));line-height:var(--type-line);}p{line-height:var(--type-line);}h1{font-size:calc(43px * var(--type-scale));}button{font-size:calc(14px * var(--type-scale));}button,input,select,textarea{font-family:inherit;font-variation-settings:inherit;font-style:inherit;} .exhibition-screen #interpretation{line-height:var(--type-line);letter-spacing:inherit;font-size:clamp(calc(18px * var(--type-scale)),calc(2.1vw * var(--type-scale)),calc(38px * var(--type-scale)));}.text-screen .exhibition-screen #interpretation{line-height:var(--type-line);font-size:clamp(calc(24px * var(--type-scale)),calc(4vw * var(--type-scale)),calc(70px * var(--type-scale)));}').encode()
