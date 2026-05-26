import asyncio
import logging
from contextlib import suppress
from fastapi import FastAPI

from app.routers.routes import router
from app.core.middlewares import setup_middlewares
from app.services.site_data_scheduler import start_site_data_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

app = FastAPI(
    title="Chatbot API",
)

setup_middlewares(app)
app.include_router(router)


@app.on_event("startup")
async def startup():
    app.state.site_data_scheduler_task = start_site_data_scheduler()


@app.on_event("shutdown")
async def shutdown():
    task = getattr(app.state, "site_data_scheduler_task", None)
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
