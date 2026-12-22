#!/usr/bin/env python3
import http.client
import json
import os
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

ROOT = Path(__file__).parent
INTERFACE = os.environ.get('MONITOR_INTERFACE', 'eth0')
TARGETS = (
    ('TaraTech', 3100, '/'),
    ('IHC Core', 3101, '/api/health'),
    ('IHC Drive Thru', 3102, '/healthz'),
)
FILES = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/status.js': ('status.js', 'text/javascript; charset=utf-8'),
}
network_history = deque(maxlen=120)
services = []
snapshot = {}


def cpu_times():
    counters = [int(x) for x in Path('/proc/stat').read_text().splitlines()[0].split()[1:9]]
    return sum(counters), counters[3] + counters[4]


def net_counters():
    stats = Path('/sys/class/net') / INTERFACE / 'statistics'
    return tuple(int((stats / name).read_text()) for name in ('rx_bytes', 'tx_bytes'))


def collect_metrics():
    global snapshot
    previous_total, previous_idle = cpu_times()
    previous_rx, previous_tx = net_counters()
    previous_at = time.monotonic()
    while True:
        time.sleep(5)
        try:
            total, idle = cpu_times()
            rx, tx = net_counters()
            now = time.monotonic()
            elapsed = now - previous_at
            rx_rate = max(0, rx - previous_rx) * 8 / elapsed
            tx_rate = max(0, tx - previous_tx) * 8 / elapsed
            cpu = 100 * (1 - (idle - previous_idle) / max(1, total - previous_total))
            previous_total, previous_idle = total, idle
            previous_rx, previous_tx, previous_at = rx, tx, now

            memory = {row.split(':', 1)[0]: int(row.split()[1]) * 1024
                      for row in Path('/proc/meminfo').read_text().splitlines()}
            disk = os.statvfs('/')
            disk_used = (disk.f_blocks - disk.f_bfree) * disk.f_frsize
            disk_available = disk.f_bavail * disk.f_frsize
            network_history.append([round(rx_rate), round(tx_rate)])
            snapshot = {
                'time': datetime.now(timezone.utc).isoformat(),
                'uptime': int(float(Path('/proc/uptime').read_text().split()[0])),
                'cpu': round(max(0, min(100, cpu)), 1),
                'cores': os.cpu_count(),
                'load': [round(value, 2) for value in os.getloadavg()],
                'ram_used': memory['MemTotal'] - memory['MemAvailable'],
                'ram_total': memory['MemTotal'],
                'swap_used': memory['SwapTotal'] - memory['SwapFree'],
                'swap_total': memory['SwapTotal'],
                'disk_used': disk_used,
                'disk_available': disk_available,
                'disk_total': disk.f_blocks * disk.f_frsize,
                'disk_percent': round(100 * disk_used / (disk_used + disk_available), 1),
                'interface': INTERFACE,
                'rx': round(rx_rate),
                'tx': round(tx_rate),
                'rx_bytes': rx,
                'tx_bytes': tx,
                'history': list(network_history),
            }
        except (OSError, ValueError) as error:
            print(f'Metrics collection failed: {error}', flush=True)


def probe(target):
    name, port, path = target
    started = time.monotonic()
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=4)
    status = None
    try:
        conn.request('GET', path, headers={'User-Agent': 'HerlambangMonitor/1.0'})
        status = conn.getresponse().status
    except (OSError, http.client.HTTPException):
        pass
    finally:
        conn.close()
    return {
        'name': name, 'endpoint': path, 'status': status,
        'online': status is not None and 200 <= status < 300,
        'latency_ms': round((time.monotonic() - started) * 1000) if status is not None else None,
    }


def collect_checks():
    global services
    with ThreadPoolExecutor(max_workers=len(TARGETS)) as pool:
        while True:
            results = list(pool.map(probe, TARGETS))
            checked_at = datetime.now(timezone.utc).isoformat()
            services = [dict(result, checked_at=checked_at) for result in results]
            time.sleep(25)


class StatusHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(6)
        super().setup()

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond(head_only=True)

    def respond(self, head_only=False):
        path = urlsplit(self.path).path
        if path == '/api/status':
            body = json.dumps(dict(snapshot, services=services)).encode()
            status = 200 if snapshot else 503
            content_type = 'application/json; charset=utf-8'
        elif path in FILES:
            filename, content_type = FILES[path]
            body = (ROOT / filename).read_bytes()
            status = 200
        else:
            self.send_error(404)
            return
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Robots-Tag', 'noindex, nofollow')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == '__main__':
    Thread(target=collect_metrics, daemon=True).start()
    Thread(target=collect_checks, daemon=True).start()
    bind_address = os.environ.get('MONITOR_BIND', '127.0.0.1')
    ThreadingHTTPServer((bind_address, 3113), StatusHandler).serve_forever()
