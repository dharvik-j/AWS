"""AWS Lambda entry point for a Lambda Function URL (payload format 2.0)."""

from __future__ import annotations

import base64
import json
import logging

from app.api.http import Request
from app.api.routes import router

logging.getLogger().setLevel(logging.INFO)


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    raw = event.get("body") or ""
    body = base64.b64decode(raw) if event.get("isBase64Encoded") else raw.encode("utf-8")
    req = Request(
        method=http.get("method", "GET").upper(),
        path=event.get("rawPath", "/"),
        query=event.get("queryStringParameters") or {},
        headers={k.lower(): v for k, v in (event.get("headers") or {}).items()},
        body=body,
        source_ip=http.get("sourceIp", "0.0.0.0"),
        request_id=getattr(context, "aws_request_id", None) or event.get("requestContext", {}).get("requestId", "local"),
    )
    resp = router.dispatch(req)
    return {"statusCode": resp.status, "headers": resp.headers, "body": json.dumps(resp.body, separators=(",", ":"))}
