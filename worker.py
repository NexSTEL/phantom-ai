"""Cloudflare Python Worker entry point with persistent KV cache."""
import json
from urllib.parse import urlparse

from workers import Response, WorkerEntrypoint

from app import dispatch
from hunter import configure_kv


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            # PHANTOM_CACHE is configured as a Workers KV binding in wrangler.jsonc.
            configure_kv(self.env.PHANTOM_CACHE, getattr(self.env, "DEXPAPRIKA_API_KEY", None))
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
