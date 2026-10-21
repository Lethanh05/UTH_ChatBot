import sys

import uvicorn

from server.config import settings

if __name__ == "__main__":
    # Preserve Vietnamese Portal logs on Windows, including redirected output.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    uvicorn.run("server.app:app", host="0.0.0.0", port=settings.port)
