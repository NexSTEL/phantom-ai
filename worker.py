"""Cloudflare Python Worker entry point; no ASGI/FastAPI dependency."""
import json
from urllib.parse import urlparse

from workers import Response, WorkerEntrypoint

from app import dispatch


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            parsed = urlparse(request.url)
            if request.method != "GET":
                return Response(json.dumps({"error": "Method not allowed"}), status=405,
                                headers={"content-type": "application/json"})
            payload, status = await dispatch(parsed.path, parsed.query)
            return Response(json.dumps(payload, separators=(",", ":"), ensure_ascii=False),
                            status=status, headers={"content-type": "application/json; charset=utf-8"})
        except Exception as exc:
            payload = {"system": "PHANTOM AI", "status": "error", "message": type(exc).__name__}
            return Response(json.dumps(payload), status=500,
                            headers={"content-type": "application/json; charset=utf-8"})
