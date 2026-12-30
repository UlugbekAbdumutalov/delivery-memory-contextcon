"""Vercel's Python service entrypoint; the existing API keeps its local routes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'apps' / 'api'))
from fastapi import FastAPI
from delivery.api import app as backend, lifespan

app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/api', backend)
