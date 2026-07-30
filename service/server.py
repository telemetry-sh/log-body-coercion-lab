#!/usr/bin/env python3
"""Dependency-free HTTP service for the Log Body Coercion Lab."""

from __future__ import annotations

import json
import mimetypes
import os
import shutil
import subprocess
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
MODEL = ROOT / "model" / "coercion.nu"
ASSETS = {
    "/": "index.html",
    "/index.html": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}
LIMITS = {
    "logsPerMinute": (100, 1_000_000, 20_000),
    "structuredPercent": (0, 100, 65),
    "fieldsPerEvent": (1, 100, 12),
}
MODES = {"stringify", "preserve", "parse"}


def _integer(query: dict[str, list[str]], name: str) -> int:
    lower, upper, default = LIMITS[name]
    try:
        value = int(query.get(name, [str(default)])[0])
    except (TypeError, ValueError):
        value = default
    return max(lower, min(upper, value))


def parameters(query: dict[str, list[str]]) -> dict[str, int | str]:
    mode = query.get("mode", ["stringify"])[0]
    if mode not in MODES:
        mode = "stringify"
    return {
        "logsPerMinute": _integer(query, "logsPerMinute"),
        "structuredPercent": _integer(query, "structuredPercent"),
        "fieldsPerEvent": _integer(query, "fieldsPerEvent"),
        "mode": mode,
    }


def run_model(params: dict[str, int | str]) -> dict:
    nu = os.environ.get("NU_BIN") or shutil.which("nu")
    if not nu:
        raise RuntimeError("Nushell is required; set NU_BIN or install nu")
    command = [
        nu,
        str(MODEL),
        "--logs-per-minute",
        str(params["logsPerMinute"]),
        "--structured-percent",
        str(params["structuredPercent"]),
        "--fields-per-event",
        str(params["fieldsPerEvent"]),
        "--mode",
        str(params["mode"]),
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
        timeout=8,
    )
    return json.loads(result.stdout)


def telemetry_payload(model: dict) -> dict:
    scenario = model["scenario"]
    summary = model["summary"]
    trace_id = "4f1c2a90d6844cf6a7d8a25bd2f20b41"
    span_id = "a61f94e47b3012ca"
    mode = scenario["mode"]
    body = (
        model["specimen"]["stringified"]
        if mode == "stringify"
        else model["specimen"]["structured"]
    )
    return {
        "resource": {
            "service.name": "checkout",
            "service.version": f"coercion-{scenario['structured_percent']}",
            "deployment.environment.name": "lab",
        },
        "log": {
            "time_unix_nano": "1785441600000000000",
            "observed_time_unix_nano": "1785441600003000000",
            "severity_text": "INFO",
            "severity_number": 9,
            "trace_id": trace_id,
            "span_id": span_id,
            "event_name": "order.paid",
            "body": body,
            "attributes": {
                "lab.mode": mode,
                "lab.body.type": summary["body_type_after_pipeline"],
            },
        },
        "metric_points": model["signals"],
        "trace": {
            "trace_id": trace_id,
            "span_id": span_id,
            "name": "POST /checkout",
            "duration_ms": 84,
            "attributes": {
                "order.id": "ord_7M4",
                "log.body.type": summary["body_type_after_pipeline"],
                "log.nested_queryable": summary["query_misses_per_minute"] == 0,
            },
        },
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "body-shape-lab"
    sys_version = ""

    def _headers(self, status: int, content_type: str, length: int) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; "
            "base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()

    def _json(self, value: object, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(value, separators=(",", ":")).encode()
        self._headers(status, "application/json; charset=utf-8", len(body))
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        parsed = urlparse(self.path)
        if parsed.path == "/healthz":
            self._json({"status": "ok", "model": "nushell"})
            return
        if parsed.path in {"/api/simulate", "/api/telemetry"}:
            try:
                model = run_model(parameters(parse_qs(parsed.query)))
            except (RuntimeError, subprocess.SubprocessError, json.JSONDecodeError) as error:
                self._json(
                    {"error": "model unavailable", "detail": str(error)},
                    HTTPStatus.SERVICE_UNAVAILABLE,
                )
                return
            self._json(model if parsed.path.endswith("simulate") else telemetry_payload(model))
            return
        asset = ASSETS.get(parsed.path)
        if not asset:
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
            return
        body = (PUBLIC / asset).read_bytes()
        content_type = mimetypes.guess_type(asset)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type += "; charset=utf-8"
        self._headers(HTTPStatus.OK, content_type, len(body))
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        if os.environ.get("QUIET") != "1":
            super().log_message(format, *args)


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"log body coercion lab listening on http://{host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
