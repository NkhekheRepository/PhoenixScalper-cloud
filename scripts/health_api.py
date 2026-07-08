#!/usr/bin/env python3
"""
Health check API server for PhoenixScalper.

Provides a lightweight HTTP endpoint that returns strategy health,
metrics, and risk status. Designed for Docker health checks and
external monitoring.

Usage:
    python scripts/health_api.py --port 8080
"""
import argparse
import json
import logging
import sys
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("health_api")


class HealthHandler(BaseHTTPRequestHandler):
    status_data = {
        "status": "starting",
        "version": "3.0",
        "timestamp": datetime.now().isoformat(),
        "uptime_seconds": 0,
    }

    def do_GET(self):
        if self.path == "/health":
            self._json_response(200, HealthHandler.status_data)
        elif self.path == "/health/live":
            self._json_response(200, {"status": "alive"})
        elif self.path == "/health/ready":
            s = HealthHandler.status_data.get("status", "unknown")
            code = 200 if s not in ("starting", "error") else 503
            self._json_response(code, {"status": s})
        elif self.path == "/":
            self._json_response(200, {
                "service": "PhoenixScalper Health API",
                "endpoints": ["/health", "/health/live", "/health/ready", "/metrics"],
            })
        else:
            self._json_response(404, {"error": "not_found"})

    def _json_response(self, code: int, data: dict):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2, default=str).encode())

    def log_message(self, format, *args):
        logger.info(f"{self.client_address[0]} - {format % args}")


def main():
    parser = argparse.ArgumentParser(description="PhoenixScalper Health API")
    parser.add_argument("--port", type=int, default=8080, help="Listen port")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address")
    args = parser.parse_args()

    server = HTTPServer((args.host, args.port), HealthHandler)
    HealthHandler.status_data["status"] = "running"
    HealthHandler.status_data["started_at"] = datetime.now().isoformat()
    logger.info(f"Health API listening on {args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down")
        server.server_close()


if __name__ == "__main__":
    main()
