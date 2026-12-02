"""Rebuildable research exports; per-frame JSON remains the source of truth."""
import csv
import io
import json
from .archive import atomic, write_json
from app import now


def export(config):
    records = []
    events = []
    for path in sorted(config.archive.glob('*/[0-9][0-9][0-9][0-9][0-9][0-9].json')):
        record = json.loads(path.read_text())
        record = {'run_id': path.parent.name, **record}
        records.append(record)
        events.append({'time': record['time'], 'event': 'frame_archived', 'run_id': path.parent.name,
                       'iteration': record['iteration'], 'inference_sha256': record['inference_sha256'],
                       'archive_sha256': record['archive_sha256']})
    output = io.StringIO(newline='')
    columns = ['run_id', 'iteration', 'time', 'seed', 'source', 'input', 'caption', 'seconds',
               'inference_sha256', 'archive_sha256', 'inference_bytes', 'archive_bytes', 'archive_image',
               'appearance_mode','generation_method','reference_strength','reference_sha256','conditioning_sha256']
    writer = csv.DictWriter(output, columns, extrasaction='ignore')
    writer.writeheader()
    # CSV is research data. Text is escaped against spreadsheet formula execution.
    for record in records:
        generation=record.get('generation',{})
        row={**record,'generation_method':generation.get('method',''),'reference_strength':generation.get('strength',''),
             'reference_sha256':generation.get('reference_sha256',''),'conditioning_sha256':generation.get('conditioning_sha256','')}
        writer.writerow({k: "'"+v if isinstance(v,str) and v.startswith(('=', '+', '-', '@')) else v for k,v in row.items()})
    atomic(config.archive / 'master_dataset.csv', output.getvalue().encode())
    atomic(config.archive / 'events.jsonl', ''.join(json.dumps(e)+'\n' for e in events).encode())
    atomic(config.archive / 'interpretations.jsonl', ''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records).encode())
    atomic(config.archive / 'prompts.txt', '\n\n'.join(f"{r['run_id']} / {r['iteration']}\nInput: {r['input']}\nInterpretation: {r['caption']}" for r in records).encode())
    write_json(config.archive / 'session.json', {'updated': now(), 'frames': len(records), 'cloud_sync': 'not verified',
                                               'format': 'exhibition-archive-v1'})
