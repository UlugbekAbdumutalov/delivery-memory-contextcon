import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / '.env', override=False)
DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg://postgres@127.0.0.1:55437/delivery_memory')
STORAGE = Path(os.getenv('STORAGE_PATH', str(ROOT / '.data' / 'objects')))
if not STORAGE.is_absolute():
    STORAGE = ROOT / STORAGE
DEMO = os.getenv('DEMO_MODE', 'true').lower() == 'true'
CONTEXT_MODE = os.getenv('CONTEXT_MODE', 'fixture')
AGENT_MODE = os.getenv('AGENT_MODE', 'fixture')
SESSION_SECRET = os.getenv('SESSION_SECRET', '')
TIMEZONE = os.getenv('TIMEZONE', 'Asia/Qatar')
CURRENCY = os.getenv('CURRENCY', 'QAR')

def validate_startup():
    from zoneinfo import ZoneInfo
    ZoneInfo(TIMEZONE)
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
