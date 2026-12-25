"""What Vercel runs, see vercel.json. The backend is under /api there, because the UI has the rest of the address."""

import sys
from pathlib import Path

from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).parent / "app"))

from main import app as backend

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", backend)
