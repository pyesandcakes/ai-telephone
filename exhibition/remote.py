"""Private HTTPS inference client; the public upload gateway never proxies these calls."""
import argparse
import getpass
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse
from . import settings


class RemoteHTTPError(ValueError):
    def __init__(self,code,detail):
        self.code=code
        super().__init__(f'Worker HTTP {code}: {detail}')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Worker redirected the request. Check the Cloudflare Access service-auth policy.')


class RemoteModels:
    def __init__(self, path):
        data=json.loads(Path(path).read_text())
        parsed=urlparse(data['url'])
        if parsed.scheme!='https' and not (parsed.scheme=='http' and parsed.hostname in ('127.0.0.1','localhost')):
            raise ValueError('Remote inference requires HTTPS (HTTP is allowed only on loopback for tests)')
        if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ('','/'):
            raise ValueError('Worker URL must be a plain origin without credentials or a path')
        self.url=data['url'].rstrip('/')
        self.headers={'Authorization':'Bearer '+data['worker_token'],
                      'User-Agent':'AI-Telephone-Exhibition/1.0', 'Accept':'application/json'}
        if data.get('access_id') and data.get('access_secret'):
            self.headers.update({'CF-Access-Client-Id':data['access_id'],'CF-Access-Client-Secret':data['access_secret']})
        if parsed.scheme=='https' and not data.get('access_secret'):
            raise ValueError('Configure the private worker Cloudflare Access service token')
        self.opener=urllib.request.build_opener(NoRedirect())
        self.last_vision_options=None
        self.job_id=''
        self.remote_archive_enabled=False
        self.last_archive_receipt=None

    def request(self, route, body=None, kind='application/json', timeout=900):
        if body is not None and len(body)>90*1024*1024:
            raise ValueError('Full-resolution image exceeds the private relay limit; original retained locally')
        headers={**self.headers,'Content-Type':kind}
        if body is not None:
            headers['X-Request-ID']=hashlib.sha256(self.job_id.encode()+route.encode()+self.headers.get('X-Vision-Settings','').encode()+body).hexdigest()
        for attempt in range(2):
            try:
                request=urllib.request.Request(self.url+route,data=body,headers=headers)
                with self.opener.open(request,timeout=timeout) as response:
                    raw=response.read(128*1024*1024+1)
                    if len(raw)>128*1024*1024:raise ValueError('Worker response exceeds limit')
                    checksum=response.headers.get('X-Content-SHA256')
                    if not checksum:raise ValueError('Unexpected worker response; check the protected service route')
                    if hashlib.sha256(raw).hexdigest()!=checksum:raise ValueError('Worker response checksum mismatch')
                    return raw
            except urllib.error.HTTPError as error:
                detail=error.read(4096).decode(errors='replace');error.close()
                if error.code in (502,504,524) and attempt==0:
                    time.sleep(.5)
                    continue
                if error.code in (401,403):
                    if error.headers.get('X-Content-SHA256'):
                        raise ValueError('PC control key rejected. Run --configure-host with the contents of the running PC host worker.key file.') from None
                    if 'error code: 1010' in detail:
                        raise ValueError('Cloudflare browser-integrity check blocked the client. Restart the updated AI Telephone client.') from None
                    raise ValueError('Cloudflare Access rejected the service credentials. Check the Client ID, Client Secret and Service Auth policy.') from None
                try:detail=json.loads(detail).get('error',detail)
                except ValueError:pass
                raise RemoteHTTPError(error.code,str(detail)[:400]) from None
            except (urllib.error.URLError,TimeoutError,ConnectionError):
                if attempt:raise RuntimeError('Home worker connection failed; buffered frames are retained') from None
                time.sleep(.5)

    def remote_metadata(self):
        data=json.loads(self.request('/health',timeout=15))
        self.remote_archive_enabled=bool(data.get('archive_configured'))
        self.archive_path=data.get('archive_path')
        return data

    def generate(self,prompt,destination,settings,seed,log_path):
        data=json.dumps({'prompt':prompt,'settings':settings,'seed':seed}).encode()
        raw=self.request('/generate',data)
        from .archive import atomic
        atomic(destination,raw)

    def describe(self,png_bytes,settings,seed):
        # Image bytes and a fixed settings header only; generation prompt/history never reach vision.
        import base64
        data={'settings':settings,'seed':seed}
        if self.remote_archive_enabled:
            data['frame_context']=self.frame_context
        options=base64.b64encode(json.dumps(data).encode()).decode()
        self.headers['X-Vision-Settings']=options
        try:
            result=json.loads(self.request('/describe',png_bytes,'image/png'))
        finally:
            self.headers.pop('X-Vision-Settings',None)
        self.last_vision_options=result['vision_options']
        self.last_archive_receipt=result.get('archive_receipt')
        if self.remote_archive_enabled and not self.last_archive_receipt:
            raise ValueError('Home worker did not confirm an archival write; source retained')
        return result['caption']

    def verify_archive(self,job_id,iteration):
        data=json.dumps({'job_id':job_id,'iteration':iteration}).encode()
        return json.loads(self.request('/verify-archive',data))

    def record_interactions(self,job_id,raw,status):
        data=json.dumps({'job_id':job_id,'events':raw.decode(),'status':status}).encode()
        return json.loads(self.request('/interactions',data))


def configure():
    url=input('Private home PC control HTTPS URL: ').strip().rstrip('/')
    data={'mode':'pc-host','url':url,'worker_token':getpass.getpass('PC control key from worker.key (hidden): ').strip(),
          'access_id':getpass.getpass('Cloudflare Access client ID (hidden): ').strip(),
          'access_secret':getpass.getpass('Cloudflare Access client secret (hidden): ').strip()}
    if not all(data.values()):raise ValueError('All private worker fields are required')
    path=settings.directory()/'worker.json'
    # Validate without making a network request or persisting invalid configuration.
    parsed=urlparse(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.path not in ('','/') or parsed.username or parsed.query or parsed.fragment:
        raise ValueError('Use the private worker HTTPS origin only')
    settings.private_write(path,json.dumps(data).encode())
    settings.update(worker_config=str(path))
    print('Private worker settings saved locally. Option 3 will start the lightweight Mac display client. The uploader and AI now run on the PC.')

if __name__=='__main__':
    try:configure()
    except (OSError,ValueError) as error:raise SystemExit(str(error)) from None
