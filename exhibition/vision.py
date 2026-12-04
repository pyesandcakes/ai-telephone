"""Full-resolution exhibition vision with bounded, explicit context growth."""
import json
import re
import urllib.error
import urllib.request
from models import LocalModels, OLLAMA, vision_payload

MAX_CONTEXT = 32768


class ExhibitionModels(LocalModels):
    def describe(self, png_bytes, settings, seed):
        payload = vision_payload(png_bytes, settings['vision_model'], seed)
        self.last_vision_options = None
        self.last_vision_metrics = None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for attempt in range(2):
            request = urllib.request.Request(OLLAMA + '/api/chat', json.dumps(payload).encode(),
                                             {'Content-Type': 'application/json'})
            try:
                with opener.open(request, timeout=300) as response:
                    result = json.load(response)
            except urllib.error.HTTPError as exc:
                detail = exc.read(8192).decode('utf-8', errors='replace')
                exc.close()
                match = re.search(r'request\s*\((\d+) tokens\).*exceeds.*context size\s*\((\d+) tokens\)', detail, re.I | re.S)
                if exc.code == 400 and match and attempt == 0:
                    required = int(match[1]) + payload['options']['num_predict'] + 64
                    context = 1 << (required - 1).bit_length()
                    if context > MAX_CONTEXT:
                        raise ValueError(f'Photo needs more than the exhibition context limit ({MAX_CONTEXT} tokens); original retained') from exc
                    if context > payload['options']['num_ctx']:
                        payload['options']['num_ctx'] = context
                        continue
                try:
                    detail = json.loads(detail).get('error', detail)
                except (ValueError, AttributeError):
                    pass
                raise ValueError(f'Vision model rejected the request (HTTP {exc.code}): {str(detail)[:500]}') from exc
            caption = result.get('message', {}).get('content', '').strip()
            if not caption or len(caption) > 4000:
                raise ValueError('Vision model returned an empty or overlong description')
            self.last_vision_options = dict(payload['options'])
            self.last_vision_metrics = {key: result[key] for key in ('total_duration','load_duration','prompt_eval_duration','eval_duration','prompt_eval_count','eval_count') if isinstance(result.get(key), (int,float))}
            self.last_vision_metrics['attempts'] = attempt+1
            return caption
        raise ValueError('Vision context retry exhausted; original retained')
