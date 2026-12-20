#!/usr/bin/env python3

"""
Servicio interno minimalista para validar defensa en profundidad en app-priv-01.
Escucha únicamente en 127.0.0.1:8080 (accesible vía túnel SSH -L desde bastion-gw).
Lee configuración inmutable (+i) y escribe estado en volumen LVM dedicado.
"""
import configparser
import http.server
import json
import os
import signal
import sys
from datetime import datetime, timezone

CONFIG_PATH = "/srv/app-data/config/app.conf"
STATUS_PATH = "/srv/app-data/runtime/status.json"


def load_config():
    cfg = configparser.ConfigParser()
    if not cfg.read(CONFIG_PATH):
        raise RuntimeError(f"No se pudo leer configuración en {CONFIG_PATH}")
    return (
        cfg.get("server", "bind", fallback="127.0.0.1"),
        cfg.getint("server", "port", fallback=8080),
        cfg.get("server", "env", fallback="hardened-lab"),
    )


class OpsHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            payload = {
                "status": "ok",
                "service": "ops-api",
                "uid": os.getuid(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            with open(STATUS_PATH, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404, "Not Found")

    def log_message(self, fmt, *args):
        # Emite a stdout para captura estructurada por systemd-journald
        sys.stdout.write(f"[ops-api] {self.address_string()} - {fmt % args}\n")
        sys.stdout.flush()


def main():
    bind, port, env_name = load_config()
    server = http.server.HTTPServer((bind, port), OpsHandler)

    def handle_sigterm(_signum, _frame):
        sys.stdout.write("[ops-api] SIGTERM recibido: cierre limpio.\n")
        sys.stdout.flush()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sigterm)
    sys.stdout.write(f"[ops-api] Iniciando ({env_name}) en {bind}:{port} como UID={os.getuid()}\n")
    sys.stdout.flush()
    server.serve_forever()


if __name__ == "__main__":
    main()

