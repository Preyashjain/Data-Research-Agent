from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.chat_routes import chat_router
from ai.llm import get_model
from core.config import settings
from observability import init_langfuse

app = FastAPI(title=settings.APP_NAME, version="1.0.0")
# On your own computer the UI and the backend have different ports. Deployed, they share one address and need no CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_methods=["*"],
    allow_headers=["*"],
)

init_langfuse()
get_model(settings.DEFAULT_MODEL)  # an unknown model name stops the server here, not at the first question

app.include_router(chat_router)
