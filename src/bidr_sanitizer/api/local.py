"""Launch the built review client and API on one loopback origin."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import secrets
import socket
from threading import Thread
import webbrowser

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from bidr_sanitizer.api import WebAPISettings, create_app


HOST = "127.0.0.1"
REVIEW_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
}


def create_local_app(web_dist: Path, *, settings: WebAPISettings) -> FastAPI:
    index = web_dist / "index.html"
    assets = web_dist / "assets"
    if not index.is_file() or not any(asset.is_file() for asset in assets.glob("*.js")):
        raise FileNotFoundError(
            "Built review client is missing. Run npm --prefix web run build "
            "from the repository root or specify a build with --web-dist."
        )

    app = create_app(settings=settings)

    @app.get("/", include_in_schema=False)
    def review_page() -> FileResponse:
        return FileResponse(index, media_type="text/html", headers=REVIEW_HEADERS)

    @app.get("/runtime-config.js", include_in_schema=False)
    def runtime_config(request: Request) -> Response:
        # Browser fetch metadata keeps other origins from loading the token as a script.
        if (
            request.headers.get("sec-fetch-site") != "same-origin"
            or request.headers.get("sec-fetch-dest") != "script"
        ):
            raise HTTPException(status_code=403, detail="Launch configuration is private.")

        configuration = json.dumps({"apiToken": settings.api_token})
        return Response(
            f"window.__BIDR_RUNTIME__ = {configuration};\n",
            media_type="application/javascript",
            headers=REVIEW_HEADERS,
        )

    app.mount("/assets", StaticFiles(directory=assets))
    return app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-dist", type=Path, default=Path("web/dist"))
    parser.add_argument("--no-browser", action="store_true", help="Print the review URL only.")
    args = parser.parse_args(argv)

    import uvicorn

    with socket.create_server((HOST, 0)) as listener:
        origin = f"http://{HOST}:{listener.getsockname()[1]}"
        settings = WebAPISettings(
            api_token=secrets.token_urlsafe(32),
            allowed_hosts=(HOST,),
            allowed_origins=(origin,),
        )
        try:
            app = create_local_app(args.web_dist, settings=settings)
        except FileNotFoundError as error:
            parser.error(str(error))

        server = uvicorn.Server(
            uvicorn.Config(app, access_log=False, log_level="warning", proxy_headers=False)
        )
        print(f"BIDR review is available at {origin}/. Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            Thread(target=webbrowser.open, args=(f"{origin}/",), daemon=True).start()
        server.run(sockets=[listener])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
