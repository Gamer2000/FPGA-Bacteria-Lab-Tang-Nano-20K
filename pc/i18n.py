"""Read-only locale for the current process. The UART/CSV wire format is not localized.

Changing the language restarts the UI while disconnected, so module-level labels
are initialized consistently. Russian source strings are the fallback.
"""
import json
import os
from pathlib import Path

LANGUAGES = {'ru': 'Русский', 'en': 'English'}
ENV_KEY = 'FPGA_BACTERIA_LANG'
PREFERENCE = Path.home() / '.fpga_bacteria_lab' / 'language.json'


def load_language(path=PREFERENCE, environ=None):
    env = os.environ if environ is None else environ
    override = env.get(ENV_KEY)
    if override in LANGUAGES:
        return override
    try:
        code = json.loads(path.read_text(encoding='utf-8')).get('language')
        if code in LANGUAGES:
            return code
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    return 'ru'


def save_language(code, path=PREFERENCE):
    if code not in LANGUAGES:
        raise ValueError('Unsupported locale')
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps({'language': code})+'\n', encoding='utf-8')
    temporary.replace(path)


LANGUAGE = load_language()


def load_catalog(code):
    if code == 'ru':
        return {}
    if code not in LANGUAGES:
        raise ValueError('Unsupported locale')
    return json.loads((Path(__file__).parent / 'locales' / (code+'.json')).read_text(encoding='utf-8'))


CATALOG = load_catalog(LANGUAGE)


def tr(source):
    return CATALOG.get(source, source)
