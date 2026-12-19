"""Production-capable server launcher for WarmWindow 2.0 (local & Render)."""
from __future__ import annotations

import uvicorn

from app.config import settings
from app.main import app, get_store


def main() -> None:
    store = get_store()
    print(
        f"WarmWindow 2.0 listening on http://{settings.host}:{settings.port} "
        f"| storage={store.mode_label}",
        flush=True,
    )
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info" if settings.app_env == "production" else "info",
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
