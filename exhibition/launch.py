"""Run with python -m exhibition.launch --archive /path/to/OneDrive/archive."""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import threading
import time
from contextlib import contextmanager
import webbrowser
from pathlib import Path
from .config import Config
from .queue_manager import Manager
from .server import BoundedServer, handler_for


@contextmanager
def model_service(config, check=False):
    from prepare import local_json, ollama_executable, prepare
    child = None
    try:
        if not check:
            try:
                local_json('/api/version')
            except (OSError, ValueError):
                executable = ollama_executable()
                if not executable:
                    raise RuntimeError('Install Ollama and prepare the original model environment first.')
                with (config.work / 'ollama.log').open('ab') as log:
                    child = subprocess.Popen([executable, 'serve'], stdout=log, stderr=log,
                                             env={**os.environ, 'OLLAMA_HOST': '127.0.0.1:11434'})
                for attempt in range(60):
                    try:
                        local_json('/api/version', timeout=1)
                        break
                    except (OSError, ValueError):
                        if child.poll() is not None:
                            raise RuntimeError('Ollama stopped; inspect the work folder ollama.log')
                        time.sleep(.5)
                else:
                    raise RuntimeError('Ollama did not become ready in 30 seconds')
        prepare(check=True)
        yield
    finally:
        if child:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, default=os.environ.get('EXHIBITION_ARCHIVE'))
    parser.add_argument('--work', type=Path, default=Path.home() / 'Library/Application Support/AI-Telephone-Exhibition')
    parser.add_argument('--upload-only', action='store_true', help='Receive and moderate uploads without starting models or inference')
    parser.add_argument('--lossless', action='store_true')
    parser.add_argument('--iterations', type=int, default=6)
    parser.add_argument('--quality', type=int, default=92)
    parser.add_argument('--upload-edge', type=int, default=2048)
    parser.add_argument('--queue-limit', type=int, default=12)
    parser.add_argument('--tunnel-config', type=Path)
    parser.add_argument('--check', action='store_true', help='Check existing local models without downloading')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    if not args.archive:
        parser.error('Choose an archive folder using --archive or EXHIBITION_ARCHIVE. Use a local OneDrive folder, outside the repository.')
    config = Config(args.work, args.archive, iterations=args.iterations, quality=args.quality,
                    lossless=args.lossless, upload_edge=args.upload_edge, queue_limit=args.queue_limit)
    config.work.mkdir(parents=True, exist_ok=True)
    with (config.work / 'runtime.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('An exhibition already uses this work folder')
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            print('HEIC decoder unavailable. Visitors can use JPEG, PNG or WebP.', flush=True)
        if args.upload_only:
            if args.check:
                print('Uploader configuration is ready; AI processing is off.')
            else:
                serve(config, args)
            return
        with model_service(config, args.check):
            if args.check:
                print('Exhibition configuration and local models are ready.')
                return
            serve(config, args)


def serve(config, args):
    manager = Manager(config, processing_enabled=not args.upload_only)
    public = BoundedServer(('127.0.0.1', 8780), handler_for(manager))
    try:
        private = BoundedServer(('127.0.0.1', 8781), handler_for(manager, True))
    except Exception:
        public.server_close()
        raise
    tunnel = None
    worker = None if args.upload_only else threading.Thread(target=manager.worker, daemon=True)
    threads = [threading.Thread(target=s.serve_forever, daemon=True) for s in (public, private)]
    try:
        for thread in threads:
            thread.start()
        if worker:
            worker.start()
        else:
            print('UPLOAD ONLY — no Ollama or AI inference. Approved photos wait for option 3.', flush=True)
        if args.tunnel_config:
            # Explicit opt-in; never logs in, creates a tunnel, or changes DNS.
            tunnel = subprocess.Popen(['cloudflared', 'tunnel', '--config', str(args.tunnel_config.resolve()), 'run'])
        url = f'http://127.0.0.1:8781/#token={manager.token}'
        print(f'Operator: {url}\nUpload gateway: http://127.0.0.1:8780\nPublic target: {config.public_url}\nOneDrive cloud synchronization is not verified.', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        done = threading.Event()
        signal.signal(signal.SIGTERM, lambda *_: done.set())
        signal.signal(signal.SIGINT, lambda *_: done.set())
        while not done.wait(1):
            if tunnel and tunnel.poll() is not None:
                print('Tunnel stopped. Public uploads are offline. Local work is retained.', flush=True)
                tunnel = None
    finally:
        manager.paused = True
        manager.shutdown.set()
        manager.stop.set()
        if tunnel:
            tunnel.terminate()
            try:
                tunnel.wait(timeout=10)
            except subprocess.TimeoutExpired:
                tunnel.kill()
                tunnel.wait()
        for server in (public, private):
            server.shutdown()
            server.server_close()
        if worker:
            print('Waiting for in-flight local inference to finish safely…', flush=True)
            worker.join(timeout=1220)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit('Exhibition could not start: '+str(exc)) from None
