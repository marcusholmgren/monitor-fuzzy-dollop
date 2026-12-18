import uvicorn

from monitor_fuzzy_dollop.core.config import settings


def main() -> None:
    """Console entry point: `monitor-fuzzy-dollop` serves the API with uvicorn."""
    uvicorn.run("monitor_fuzzy_dollop.main:app", host=settings.host, port=settings.port)
