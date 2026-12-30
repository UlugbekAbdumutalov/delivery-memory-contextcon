import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / '.env', override=False)
DATABASE_URL = os.getenv('DELIVERY_DATABASE_URL') or os.getenv('DATABASE_URL', 'postgresql+psycopg://postgres@127.0.0.1:55437/delivery_memory')
if DATABASE_URL.startswith(('postgres://', 'postgresql://')):
    DATABASE_URL = 'postgresql+psycopg://' + DATABASE_URL.split('://',1)[1]
STORAGE = Path(os.getenv('STORAGE_PATH', str(ROOT / '.data' / 'objects')))
if not STORAGE.is_absolute():
    STORAGE = ROOT / STORAGE
DEMO = os.getenv('DEMO_MODE', 'true').lower() == 'true'
CONTEXT_MODE = os.getenv('CONTEXT_MODE', 'fixture')
AGENT_MODE = os.getenv('AGENT_MODE', 'fixture')
SESSION_SECRET = os.getenv('SESSION_SECRET', '')
TIMEZONE = os.getenv('TIMEZONE', 'Asia/Qatar')
CURRENCY = os.getenv('CURRENCY', 'QAR')
HOSTED_DEMO = os.getenv('HOSTED_DEMO', 'false').lower() == 'true'
PUBLIC_ORIGIN = os.getenv('PUBLIC_ORIGIN', '').rstrip('/')
DEPLOYMENT_HOST = os.getenv('VERCEL_URL', '')
MAX_SANDBOXES = int(os.getenv('MAX_SANDBOXES', '100'))

def trusted_hosts():
    from urllib.parse import urlparse
    return ['localhost', '127.0.0.1', 'testserver', 'api'] + ([urlparse(PUBLIC_ORIGIN).hostname, DEPLOYMENT_HOST] if HOSTED_DEMO else [])

def allowed_origins():
    return ['http://localhost:3000', 'http://127.0.0.1:3000', 'http://localhost:8000', 'http://127.0.0.1:8000'] + ([PUBLIC_ORIGIN, 'https://' + DEPLOYMENT_HOST] if HOSTED_DEMO and DEPLOYMENT_HOST else [PUBLIC_ORIGIN] if HOSTED_DEMO else [])

def validate_startup():
    from zoneinfo import ZoneInfo
    ZoneInfo(TIMEZONE)
    if os.getenv('VERCEL') and not HOSTED_DEMO:
        raise RuntimeError('Vercel requires the isolated HOSTED_DEMO mode; the local role selector cannot be exposed.')
    if len(CURRENCY)!=3 or not CURRENCY.isalpha():
        raise RuntimeError('CURRENCY must be a three-letter code.')
    if not DEMO:
        raise RuntimeError('Public deployment is disabled: integrate production identity before setting DEMO_MODE=false.')
    if len(SESSION_SECRET) < 32:
        raise RuntimeError('Set SESSION_SECRET to at least 32 random characters in .env.')
    if CONTEXT_MODE not in ('fixture', 'live', 'unavailable'):
        raise RuntimeError('Invalid CONTEXT_MODE')
    if AGENT_MODE not in ('fixture', 'live', 'unavailable'):
        raise RuntimeError('Invalid AGENT_MODE')
    if HOSTED_DEMO:
        from urllib.parse import urlparse
        parsed = urlparse(PUBLIC_ORIGIN)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.path or parsed.query or parsed.fragment:
            raise RuntimeError('Hosted demo requires an exact HTTPS PUBLIC_ORIGIN.')
        if CONTEXT_MODE != 'fixture' or AGENT_MODE != 'fixture':
            raise RuntimeError('The anonymous hosted sandbox supports fixtures only; provider calls are disabled.')
        if not 1 <= MAX_SANDBOXES <= 500:
            raise RuntimeError('MAX_SANDBOXES must be between 1 and 500.')
