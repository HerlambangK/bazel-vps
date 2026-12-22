#!/usr/bin/python3
"""Deploy the monitor route while preserving the shared Caddy configuration."""
import fcntl
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

config = Path("/opt/apps/taratech/Caddyfile")
site = "monitor.herlambang.site"
docker = ["/usr/bin/docker"]
proxy = "taratech-proxy"
permitted_line = re.compile(
    r'monitor\.herlambang\.site \{|\}|'
    r'header X-Robots-Tag "noindex, nofollow"|header X-Monitor-Revision [0-9a-f]{40}|'
    r'@beszelAdmin path /_ /_/\* /api/collections/_superusers /api/collections/_superusers/\*|'
    r'@legacyBeszel path_regexp legacyBeszel \^/beszel\(/\.\+\)\$|redir @legacyBeszel \{re\.legacyBeszel\.1\} 308|respond 404|redir /beszel/? / 308|redir /status/ /status 308|'
    r'handle(?: /status| @statusAssets| @beszelAdmin)? \{|rewrite \* /|'
    r'@statusAssets path /status\.js /api/status|reverse_proxy 127\.0\.0\.1:3113|'
    r'request_body \{|max_size 10MB|reverse_proxy 127\.0\.0\.1:8090 \{|'
    r'transport http \{|read_timeout 360s'
)
payload = sys.stdin.buffer.read(8193)
if len(payload) > 8192:
    sys.exit("Route exceeds 8 KiB")
route = payload.decode("ascii").strip()
lines = [line.strip() for line in route.splitlines() if line.strip()]
if not lines or lines[0] != site + " {" or any(not permitted_line.fullmatch(line) for line in lines):
    sys.exit("Unexpected Caddy route directives")
depth = 0
for index, line in enumerate(lines):
    depth += line.endswith("{") - (line == "}")
    if depth <= 0 and (depth != 0 or index != len(lines) - 1):
        sys.exit("Expected a single site block")
if depth or len(re.findall(r"(?m)^\s*header X-Monitor-Revision [a-f0-9]{40}$", route)) != 1:
    sys.exit("Expected a complete site block and one revision")

with open("/run/lock/beszel-route-deploy.lock", "w") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    previous = config.read_text()
    updated, matches = re.subn(r"(?m)^monitor\.herlambang\.site \{\n[\s\S]*?^\}", lambda _: route, previous)
    if matches != 1:
        sys.exit("Expected exactly one existing monitor site block")
    validate = docker + ["exec", "-i", proxy, "caddy", "validate", "--config", "/dev/stdin", "--adapter", "caddyfile"]
    subprocess.run(validate, input=updated.encode(), check=True)
    with tempfile.NamedTemporaryFile(prefix="Caddyfile.before-beszel.", dir="/opt/apps/taratech", delete=False) as backup:
        backup.write(previous.encode())
    reload_proxy = docker + ["kill", "--signal=USR1", proxy]
    revision = next(line.rsplit(" ", 1)[-1] for line in lines if line.startswith("header X-Monitor-Revision "))
    origin_probe = [
        "/usr/bin/curl", "--insecure", "--silent", "--show-error", "--max-time", "4",
        "--resolve", f"{site}:443:127.0.0.1", "--dump-header", "-", "--output", "/dev/null",
        f"https://{site}/",
    ]
    compose = Path("/opt/apps/herlambang-monitor/compose.yaml")
    old_compose = compose.read_text()
    old_url = f"APP_URL: https://{site}/beszel"
    new_url = f"APP_URL: https://{site}"
    updated_compose, url_count = re.subn(
        rf"(?m)^([ \t]*){re.escape(old_url)}$", lambda match: match[1] + new_url, old_compose,
    )
    if url_count != 1 and not re.search(rf"(?m)^[ \t]*{re.escape(new_url)}$", old_compose):
        sys.exit("Unexpected Beszel APP_URL")
    hub_command = docker + [
        "compose", "--project-name", "herlambang-monitor",
        "--file", str(compose), "--env-file", "/etc/herlambang-monitor/compose.env",
        "up", "-d", "--no-deps", "--pull", "never", "hub",
    ]
    hub_changed = False
    try:
        config.write_text(updated)
        subprocess.run(reload_proxy, check=True)
        for _ in range(12):
            probe = subprocess.run(origin_probe, capture_output=True, text=True)
            if probe.returncode == 0 and f"x-monitor-revision: {revision}" in probe.stdout.lower().splitlines():
                break
            time.sleep(1)
        else:
            raise RuntimeError("Caddy origin did not serve the new revision")
        if updated_compose != old_compose:
            hub_changed = True
            compose.write_text(updated_compose)
            subprocess.run(hub_command, check=True)
            health = [
                "/usr/bin/curl", "--fail", "--silent", "--retry", "12", "--retry-all-errors",
                "--retry-delay", "1", "--max-time", "3", "http://127.0.0.1:8090/api/health",
            ]
            subprocess.run(health, stdout=subprocess.DEVNULL, check=True)
        for path, expected in (("/", "200"), ("/status", "200"), ("/api/status", "200"), ("/beszel/", "308"), ("/beszel/containers", "308"), ("/_/", "404")):
            status = subprocess.check_output(
                origin_probe[:8] + ["--output", "/dev/null", "--write-out", "%{http_code}", f"https://{site}{path}"],
                text=True,
            )
            if status.splitlines()[-1] != expected:
                raise RuntimeError(f"Unexpected origin status for {path}: {status.splitlines()[-1]}")
    except BaseException:
        if hub_changed:
            compose.write_text(old_compose)
            subprocess.run(hub_command, check=False)
        config.write_text(previous)
        subprocess.run(reload_proxy, check=False)
        raise
    print(f"Monitor route deployed. Backup: {backup.name}")
