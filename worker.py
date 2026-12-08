"""PHANTOM AI Cloudflare Worker entry point."""
import json
from urllib.parse import urlparse
from workers import Response, WorkerEntrypoint
from app import dispatch
from hunter import configure_kv

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            configure_kv(self.env.PHANTOM_CACHE, getattr(self.env, "DEXPAPRIKA_API_KEY", None))
            parsed = urlparse(request.url)
            if request.method != "GET":
                return Response("Method not allowed", status=405,
                                headers={"content-type":"text/plain; charset=utf-8"})
            payload, status, content_type = await dispatch(parsed.path, parsed.query)
            if content_type == "text/html; charset=utf-8":
                body = payload
            else:
                body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
            return Response(body, status=status, headers={"content-type":content_type,
                            "cache-control":"no-store"})
        except Exception as exc:
            body = json.dumps({"system":"PHANTOM AI","status":"error",
                               "message":type(exc).__name__})
            return Response(body, status=500,
                            headers={"content-type":"application/json; charset=utf-8"})
