"""Windows bootstrap for the home CUDA worker; uses the existing setup workflow."""
import subprocess
import sys
from pathlib import Path

def main():
    root=Path(__file__).resolve().parent.parent
    code=subprocess.call([sys.executable,str(root/'launch.py'),'--mode','setup'],cwd=root)
    if code:return code
    from launch import choose_environment
    return subprocess.call([str(choose_environment(check=True)),'-m','exhibition.home_worker',*sys.argv[1:]],cwd=root)

if __name__=='__main__':raise SystemExit(main())
