"""Opt-in real inference smoke test. Never changes the original application's runs."""
import argparse
import io
import json
import tempfile
from pathlib import Path
from PIL import Image
from app import DEFAULTS
from exhibition.config import Config
from exhibition.launch import model_service
from exhibition.queue_manager import Manager


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path)
    args=parser.parse_args()
    root=args.root or Path(tempfile.mkdtemp(prefix='telephone-real-smoke-'))
    config=Config(root/'work',root/'archive',iterations=2)
    config.work.mkdir(parents=True,exist_ok=True)
    DEFAULTS['interval']=0
    with model_service(config):
        manager=Manager(config)
        out=io.BytesIO()
        Image.new('RGB',(800,600),'#b25f31').save(out,'PNG')
        jid=manager.submit(out.getvalue(),'physical-pre-entry')
        manager.action('approve',jid)
        manager.tick()
        job=manager.jobs[jid]
        print(json.dumps({'root':str(root), 'job':job},indent=2))
        if job['status']!='completed':
            raise SystemExit(1)
        assert len(list((config.archive/jid).glob('*.webp')))==2
        assert not list((config.work/jid).glob('*.png'))

if __name__=='__main__':main()
