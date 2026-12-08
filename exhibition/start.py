"""Three-choice desktop launcher. Standard library only until setup is complete."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def choose():
    from . import settings
    import json
    config = settings.load().get('worker_config')
    paired = config and json.loads(Path(config).read_text()).get('mode') == 'pc-host'
    if paired:
        print("\nAI Telephone — paired with home PC\n"
              "\n  1. Standalone AI Telephone on this Mac"
              "\n  2. Open PC upload website"
              "\n  3. Exhibition screens and button — connect to PC\n"
              "\nOption 3 runs the Mac display client only. AI, uploads, archive and tunnel stay on the PC.\n", flush=True)
    else:
        print("\nAI Telephone — local mode\n\n  1. AI Telephone only\n  2. Exhibition uploader only\n  3. Both\n", flush=True)
    while True:
        try:
            selection = input('Choose 1, 2 or 3: ').strip()
        except EOFError:
            return None
        if selection in ('1', '2', '3'):
            return selection
        print('Please enter 1, 2 or 3.', flush=True)


def archive_folder(force=False):
    from . import settings
    existing = os.environ.get('EXHIBITION_ARCHIVE')
    if existing and not force:
        return existing
    saved = settings.load().get('archive')
    if not force and saved and Path(saved).is_dir():
        print('Archive: ' + saved, flush=True)
        return saved
    result = subprocess.run(['/usr/bin/osascript', '-e',
        'POSIX path of (choose folder with prompt "Choose the local OneDrive exhibition archive folder")'],
        capture_output=True, text=True)
    if result.returncode:
        return None
    selected = result.stdout.strip()
    if not selected:
        return None
    folder = Path(selected).expanduser().resolve()
    if not folder.is_dir():
        raise RuntimeError('Please choose an existing local archive folder')
    settings.update(archive=str(folder))
    return str(folder)


def supervise(commands, env):
    children = []
    requested_stop = False
    def stop(*_):
        nonlocal requested_stop
        requested_stop = True
    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    result = 0
    try:
        for command in commands:
            children.append(subprocess.Popen(command, cwd=BASE, env=env, start_new_session=True))
        print('Running. Press Ctrl+C here to stop the selected apps safely.', flush=True)
        while not requested_stop:
            for child in children:
                code = child.poll()
                if code is not None:
                    result = code
                    requested_stop = True
                    if code:
                        print('An app stopped with an error. Stopping the other selected app.', flush=True)
                    break
            if not requested_stop:
                time.sleep(.25)
    finally:
        print('Stopping selected apps; waiting for any model call to finish…', flush=True)
        for child in children:
            if child.poll() is None:
                try:
                    child.send_signal(signal.SIGINT)
                except ProcessLookupError:
                    pass
        # Do not forcibly kill model work or an archival write.
        for child in children:
            child.wait()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    return result


def uploader_python():
    """Use a ready interpreter, installing only the uploader's image dependencies."""
    from launch import choose_environment, environment_python, run as setup_run
    try:
        python = choose_environment(check=True)
    except RuntimeError:
        folder = BASE / '.runtime' / 'exhibition-uploader'
        python = environment_python(folder)
        if not python.is_file():
            setup_run([sys.executable, '-m', 'venv', folder])
    ready = subprocess.run([str(python), '-c', 'from PIL import Image; import pillow_heif, qrcode'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if ready.returncode:
        setup_run([str(python), '-m', 'pip', 'install', '-r', BASE / 'exhibition/requirements-upload.txt'])
    return str(python)


def run(selection):
    if selection == '1':
        return subprocess.call([sys.executable, str(BASE / 'launch.py')], cwd=BASE)
    from . import settings
    worker_config = settings.load().get('worker_config')
    if worker_config:
        import json
        profile=json.loads(Path(worker_config).read_text())
        if profile.get('mode')=='pc-host':
            if selection=='2':
                import webbrowser
                webbrowser.open(profile.get('public_url','https://telephone.brulab.eu'))
                print('Uploader is hosted on the PC. No Mac server or models were started.',flush=True)
                return 0
            return subprocess.call([sys.executable,'-m','exhibition.display_client','--config',worker_config],cwd=BASE)
    archive = str(Path.home() / 'Library/Application Support/AI-Telephone-DisplayMetadata') if worker_config else archive_folder()
    if not archive:
        print('Archive folder selection cancelled. Nothing was started.', flush=True)
        return 0
    from .settings import tunnel_arguments
    tunnel = tunnel_arguments()
    worker_config = worker_config if selection == '3' else None
    if selection == '2' or worker_config:
        python = uploader_python()
    else:
        # Only AI modes prepare model dependencies and start Ollama.
        result = subprocess.call([sys.executable, str(BASE / 'launch.py'), '--mode', 'setup'], cwd=BASE)
        if result:
            return result
        from launch import choose_environment
        python = str(choose_environment(check=True))
    env = {**os.environ, 'EXHIBITION_ARCHIVE': archive}
    exhibition = [python, '-m', 'exhibition.launch']
    if selection == '2':
        exhibition.append('--upload-only')
    if worker_config:
        exhibition += ['--worker-config', worker_config]
    exhibition += tunnel
    commands = [exhibition]
    if selection == '3' and not worker_config:
        lock = Path.home() / 'Library/Application Support/AI-Telephone-Exhibition/inference.lock'
        env['EXHIBITION_INFERENCE_LOCK'] = str(lock)
        commands.insert(0, [python, '-m', 'exhibition.start', '--original-child'])
    return supervise(commands, env)


def main():
    if sys.argv[1:] == ['--configure']:
        from .settings import tunnel_arguments
        if archive_folder(force=True):
            tunnel_arguments(force=True)
        return 0
    if sys.argv[1:] == ['--original-child']:
        import app
        from .inference_lock import CoordinatedModels
        app.LocalModels = CoordinatedModels
        sys.argv = ['app.py', '--demo', '--open-browser']
        app.main()
        return 0
    selection = choose()
    return run(selection) if selection else 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit('Could not launch: ' + str(exc)) from None
