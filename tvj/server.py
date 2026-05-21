"""HTTP server — receives Telegram webhook updates."""

import hashlib
import hmac
import json
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler

from . import config
from .webhook import handle_update

logger = logging.getLogger("tvj.server")


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        # Verify webhook secret if configured
        if config.TELEGRAM_WEBHOOK_SECRET:
            secret = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
            if not hmac.compare_digest(secret, config.TELEGRAM_WEBHOOK_SECRET):
                self.send_error(403, "Forbidden")
                return

        # Read body
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        try:
            update = json.loads(body)
        except json.JSONDecodeError:
            self.send_error(400, "Invalid JSON")
            return

        # Process update
        result = handle_update(update)
        logger.info(f"Update result: {result}")

        # Always respond 200 to Telegram (it retries on non-200)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())

    def do_GET(self):
        """Health check."""
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"status": "ok", "service": "tvj"}).encode())

    def log_message(self, format, *args):
        logger.info(f"{self.address_string()} - {format % args}")


def run_server():
    """Start the webhook server."""
    server = HTTPServer((config.HOST, config.PORT), WebhookHandler)
    logger.info(f"TVJ server listening on {config.HOST}:{config.PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        server.shutdown()
