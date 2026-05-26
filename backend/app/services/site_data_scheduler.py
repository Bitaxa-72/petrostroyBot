import asyncio
import logging

from app.core.settings import config
from app.services.parser import refresh_site_data, site_data_path

logger = logging.getLogger(__name__)


async def refresh_site_data_forever() -> None:
    interval = max(config.SITE_DATA_REFRESH_INTERVAL_SECONDS, 3600)

    if config.SITE_DATA_REFRESH_ON_STARTUP:
        try:
            await refresh_site_data(site_data_path())
        except Exception:
            logger.exception("Initial site data refresh failed")

    while True:
        await asyncio.sleep(interval)
        try:
            await refresh_site_data(site_data_path())
        except Exception:
            logger.exception("Scheduled site data refresh failed")


def start_site_data_scheduler() -> asyncio.Task:
    logger.info(
        "Starting site data scheduler: every %s seconds, file=%s",
        config.SITE_DATA_REFRESH_INTERVAL_SECONDS,
        site_data_path(),
    )
    return asyncio.create_task(refresh_site_data_forever())
