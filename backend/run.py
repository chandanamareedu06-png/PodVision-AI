"""Application entry point for local development and Gunicorn (Render) deployment."""

from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

from app import create_app  # noqa: E402

# Exposed at module level for production WSGI servers: `gunicorn run:app`
app = create_app()

if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5000"))
    debug = app.config.get("DEBUG", False)
    app.run(host=host, port=port, debug=debug)
