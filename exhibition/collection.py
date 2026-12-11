"""Collection from committed local archives; no inference or OneDrive API calls."""
import base64
import json
import re
import secrets
import threading
from datetime import datetime, timezone
import qrcode
from app import now
from .archive import digest, write_json, atomic
from .settings import private_write
from .receipt import render_receipt, render_receipt_pages, LOCATION, GROUP

# ISO Code 128 bar/space widths, symbols 0–106. Tickets use numeric subset C.
PATTERNS = ('212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 '
 '221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 '
 '221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 '
 '212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 '
 '231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 '
 '231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 '
 '314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 '
 '112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 '
 '111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 '
 '214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 '
 '114131 311141 411131 211412 211214 211232 2331112').split()


def ticket_code(receipt):
    if not isinstance(receipt, str) or not re.fullmatch('[a-f0-9]{32}', receipt):
        raise ValueError('Invalid ticket')
    return str(int(receipt, 16)).zfill(40)


def receipt_id(code):
    if not isinstance(code, str):
        raise ValueError('Invalid ticket')
    code = re.sub(r'[\s-]', '', code)
    if not re.fullmatch('[0-9]{40}', code) or int(code) >= 2**128:
        raise ValueError('Scan a valid collection ticket')
    return f'{int(code):032x}'


def barcode_svg(receipt):
    code = ticket_code(receipt)
    values = [105] + [int(code[i:i+2]) for i in range(0, 40, 2)]
    values += [(105 + sum(i*v for i, v in enumerate(values[1:], 1))) % 103, 106]
    x, bars = 10, []
    for value in values:
        for i, width in enumerate(PATTERNS[value]):
            width = int(width)
            if i % 2 == 0:
                bars.append(f'<rect x="{x}" y="10" width="{width}" height="75"/>')
            x += width
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {x+10} 110" '
            f'role="img" aria-label="Collection barcode"><rect width="100%" height="100%" '
            f'fill="white"/><g fill="black">{"".join(bars)}</g><text x="{(x+10)/2}" y="102" '
            f'text-anchor="middle" font-family="monospace" font-size="8" fill="black">'
            f'{" ".join(code[i:i+4] for i in range(0,40,4))}</text></svg>').encode()


def ticket_svg(receipt):
    """Phone-friendly QR, verified with the SUNMI OS camera scanner."""
    code = ticket_code(receipt)
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(code)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    size = len(matrix)
    modules = ''.join(f'<rect x="{x}" y="{y}" width="1" height="1"/>'
                      for y,row in enumerate(matrix) for x,dark in enumerate(row) if dark)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size+5}" '
            f'role="img" aria-label="Collection QR ticket" shape-rendering="crispEdges">'
            f'<rect width="100%" height="100%" fill="white"/><g fill="black">{modules}</g>'
            f'<text x="{size/2}" y="{size+1}" text-anchor="middle" font-family="monospace" '
            f'font-size="1.25" fill="black">{code[:20]}</text>'
            f'<text x="{size/2}" y="{size+3}" text-anchor="middle" font-family="monospace" '
            f'font-size="1.25" fill="black">{code[20:]}</text></svg>').encode()


class Collection:
    def __init__(self, manager):
        self.manager = manager
        self.root = manager.config.work / 'collection'
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        key_file = self.root / 'terminal.key'
        if not key_file.exists():
            private_write(key_file, secrets.token_urlsafe(48).encode())
        self.key = key_file.read_text().strip()
        if len(self.key) < 32:
            raise ValueError('Collection terminal key is invalid')

    def job(self, code):
        jid = receipt_id(code)
        with self.manager.lock:
            job = self.manager.jobs.get(jid)
            if not job or job['status'] in ('rejected', 'cancelled'):
                raise ValueError('Ticket not found or turn cancelled')
            return dict(job)

    def records(self, job):
        folder = self.manager.config.archive / job['id']
        return [json.loads(p.read_text()) for p in sorted(folder.glob('[0-9]'*6+'.json'))]

    def frame(self, code, iteration):
        job = self.job(code)
        if isinstance(iteration, bool) or not isinstance(iteration, int) or not 1 <= iteration <= 100:
            raise ValueError('Invalid image selection')
        record = next((r for r in self.records(job) if r['iteration'] == iteration), None)
        if not record:
            raise ValueError('This image is not ready')
        # Build filenames from validated integers, never from request/manifest paths.
        image = (self.manager.config.archive/job['id']/f'{iteration:06d}.webp').read_bytes()
        if digest(image) != record['archive_sha256']:
            raise ValueError('Archive verification failed; ask the operator')
        return job, record, image

    def history(self):
        """Private terminal-only recent sessions; no prompts or public enumeration."""
        with self.manager.lock:
            jobs = [dict(job) for job in self.manager.jobs.values()
                    if isinstance(job.get('id'), str) and re.fullmatch('[a-f0-9]{32}', job['id'])
                    and job.get('status') not in ('rejected', 'cancelled')]
        sessions = []
        for job in sorted(jobs, key=lambda value: (str(value.get('submitted', '')), value['id']), reverse=True):
            try:
                count = sum(1 for record in self.records(job)
                            if record.get('source') == 'generated' and type(record.get('iteration')) is int
                            and 1 <= record['iteration'] <= 100
                            and (self.manager.config.archive/job['id']/f"{record['iteration']:06d}.webp").is_file())
            except (OSError, ValueError, TypeError):
                continue
            if not count:
                continue
            sessions.append({'id': job['id'], 'ticket': ticket_code(job['id']),
                             'submitted': job.get('submitted', ''), 'generated_count': count,
                             'status': job.get('status', ''), 'closed': bool(job.get('session_closed'))})
            if len(sessions) == 5:
                break
        return {'sessions': sessions}

    def resolve(self, code):
        job = self.job(code)
        records = self.records(job)
        return {'multi_select': True, 'status': job['status'], 'closed': bool(job.get('session_closed')),
                'frames': [{'iteration': r['iteration'], 'source': r['source'],
                            'prompt': r['input'], 'caption': r['caption']} for r in records],
                'initial': records[0]['caption'] if records else ''}

    def preview(self, code, iteration):
        iterations = iteration if isinstance(iteration, list) else [iteration]
        if (not iterations or len(iterations)>100 or any(type(i) is not int or not 1<=i<=100 for i in iterations)
                or len(set(iterations)) != len(iterations)):
            raise ValueError('Invalid image selection')
        # Every receipt begins with the original, exactly once, then selected generations.
        iterations = sorted({1, *iterations})
        selected = [self.frame(code, i) for i in iterations]
        job = selected[0][0]
        iteration = iterations[0]
        initial = next((r['caption'] for r in self.records(job) if r['iteration'] == 1), '')
        # Use a locally supplied font when available; network font fetching is never required.
        font = self.root / 'receipt-font.ttf'
        jid = secrets.token_hex(16)
        issued = datetime.now().astimezone()
        number = jid[:12].upper()
        pages = render_receipt_pages([{'image': image, 'prompt': record['input'], 'iteration': record['iteration']}
                                      for _, record, image in selected], initial, font if font.exists() else None,
                                    issued_at=issued, receipt_number=number, session_label=job['id'][:8],
                                    collection_code=ticket_code(job['id']))
        with self.lock:
            for index, bitmap in enumerate(pages):
                atomic(self.root/'prints'/f'{jid}{"" if index==0 else "."+str(index)}.png', bitmap)
            write_json(self.root/'prints'/f'{jid}.json', {'id':jid,'session':job['id'],
                       'iteration':iteration,'iterations':iterations,'created':issued.astimezone(timezone.utc).isoformat(),
                       'receipt_issued':issued.isoformat(),'receipt_location':LOCATION,'receipt_group':GROUP,'receipt_number':number,
                       'pages':[digest(page) for page in pages],
                       'state':'preview','sha256':digest(b''.join(pages))})
        return dict(job=jid, **self.print_bitmap(code,jid))

    def print_state(self, code, job_id, state):
        job = self.job(code)
        if not isinstance(job_id,str) or not re.fullmatch('[a-f0-9]{32}',job_id):
            raise ValueError('Invalid print job')
        if state not in ('printing','printed','failed','uncertain'):
            raise ValueError('Invalid print result')
        with self.lock:
            path = self.root/'prints'/f'{job_id}.json'
            value = json.loads(path.read_text())
            if value['session'] != job['id']:
                raise ValueError('Print job belongs to another ticket')
            if value['state'] == state:
                if state == 'printing':
                    raise ValueError('Print already started; inspect the paper before retrying')
                return {'ok':True, 'already_applied':True}
            allowed = value['state']=='preview' and state=='printing' or value['state']=='printing' and state in ('printed','failed','uncertain')
            if not allowed:
                raise ValueError('Print already attempted; inspect the paper before creating a new preview')
            value.update(state=state, updated=now())
            write_json(path,value)
        return {'ok':True}

    def print_bitmap(self, code, job_id):
        job = self.job(code)
        if not isinstance(job_id,str) or not re.fullmatch('[a-f0-9]{32}',job_id):
            raise ValueError('Invalid print job')
        with self.lock:
            record = json.loads((self.root/'prints'/f'{job_id}.json').read_text())
            if record['session'] != job['id']:
                raise ValueError('Print job belongs to another ticket')
            hashes = record.get('pages', [record['sha256']])
            if not 1 <= len(hashes) <= 100:
                raise ValueError('Invalid receipt pages')
            pages = [(self.root/'prints'/f'{job_id}{"" if i==0 else "."+str(i)}.png').read_bytes() for i in range(len(hashes))]
            if any(digest(page)!=expected for page,expected in zip(pages,hashes)) or digest(b''.join(pages))!=record['sha256']:
                raise ValueError('Receipt verification failed')
            return {'png':base64.b64encode(pages[0]).decode(),
                    'pages':[{'png':base64.b64encode(page).decode(),'sha256':digest(page)} for page in pages],
                    'sha256':record['sha256']}
