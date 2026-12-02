"""Private launcher preferences; token material never enters the repository."""
import getpass
import json
import os
import tempfile
from pathlib import Path


def directory():
    return Path.home() / 'Library/Application Support/AI-Telephone-Exhibition/launcher'


def load():
    path = directory() / 'settings.json'
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
        if not isinstance(data, dict):
            raise ValueError()
        return data
    except (OSError, ValueError):
        raise RuntimeError('Launcher preferences could not be read; check the local launcher settings folder') from None


def private_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path.parent, 0o700)
    fd, temp = tempfile.mkstemp(prefix='.', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.chmod(temp, 0o600)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def update(**values):
    data = {**load(), **values}
    private_write(directory() / 'settings.json', json.dumps(data, indent=2).encode())


def tunnel_arguments(force=False):
    config = os.environ.get('EXHIBITION_TUNNEL_CONFIG')
    token_file = os.environ.get('EXHIBITION_TUNNEL_TOKEN_FILE')
    if config and token_file:
        raise RuntimeError('Choose either a tunnel config or a tunnel token file, not both')
    if config:
        return ['--tunnel-config', config]
    if token_file:
        if not Path(token_file).expanduser().is_file():
            raise RuntimeError('The selected Cloudflare token file is missing')
        return ['--tunnel-token-file', str(Path(token_file).expanduser().resolve())]
    data = load()
    saved = data.get('tunnel_token_file')
    if not force:
        if saved and Path(saved).is_file():
            return ['--tunnel-token-file', saved]
        if data.get('tunnel_mode') == 'external':
            print('Cloudflare is managed separately; the launcher will not start another connector.', flush=True)
            return []
    print('One-time Cloudflare setup: copy the TOKEN for artificeupload from its Cloudflare dashboard.', flush=True)
    print('Paste only the token below, not the installation command. Input is hidden and stored locally.', flush=True)
    prompt = 'Tunnel token (Return keeps the saved token): ' if saved and Path(saved).is_file() else 'Tunnel token (Return uses a separately running tunnel): '
    try:
        token = getpass.getpass(prompt).strip()
    except EOFError:
        raise RuntimeError('Tunnel setup needs an interactive terminal; run the main Mac launcher') from None
    if not token:
        if saved and Path(saved).is_file():
            return ['--tunnel-token-file', saved]
        update(tunnel_mode='external', tunnel_token_file=None)
        print('Using a separately running Cloudflare connector. Automatic startup is not configured.', flush=True)
        return []
    if len(token) < 32 or any(ch.isspace() for ch in token):
        raise RuntimeError('Paste only the full tunnel token, without a command or spaces')
    path = directory() / 'cloudflare.token'
    private_write(path, token.encode())
    update(tunnel_mode='managed', tunnel_token_file=str(path))
    print('Cloudflare token saved locally. Future uploader launches will start the tunnel automatically.', flush=True)
    return ['--tunnel-token-file', str(path)]
