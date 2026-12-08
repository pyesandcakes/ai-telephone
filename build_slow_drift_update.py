"""Build the small source-only Slow drift add-on for the original v0.0.2 ZIPs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

BASE = Path(__file__).resolve().parent
FILES = ('app.py','models.py','image_worker.py','slow_drift.py','web/app.js',
         'web/control.html','build_downloads.py','SLOW-DRIFT-UPDATE.md')


def build(output):
    output = Path(output)
    output.mkdir(parents=True,exist_ok=True)
    commit = subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE,text=True).strip()
    base = subprocess.check_output(['git','rev-parse','v0.0.2^{}'],cwd=BASE,text=True).strip()
    subprocess.run(['git','merge-base','--is-ancestor',base,commit],cwd=BASE,check=True)
    files = {name:(BASE/name).read_bytes() for name in FILES}
    manifest = {'base_tag':'v0.0.2','base_commit':base,'source_commit':commit,
                'files':{name:hashlib.sha256(data).hexdigest() for name,data in files.items()},
                'validation':'42 Python tests, photo/text UI harness, offline Mac MPS SD-Turbo smoke; Windows CUDA untested'}
    path = output/'AI-Telephone-v0.0.2-Slow-Drift-Update.zip'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr('AI-Telephone/'+name,data)
        z.writestr('AI-Telephone/SLOW-DRIFT-MANIFEST.json',json.dumps(manifest,indent=2)+'\n')
    (output/'SHA256SUMS').write_text(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name+'\n')
    return path


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=BASE/'updates/v0.0.2')
    print(build(parser.parse_args().output))
