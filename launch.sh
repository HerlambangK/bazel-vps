#!/usr/bin/env bash
set -euo pipefail
umask 077
stage=$1
app=/opt/apps/herlambang-monitor
config=/etc/herlambang-monitor
dc=(sudo -n docker compose --project-name herlambang-monitor --file "$app/compose.yaml")

sudo -n install -d -m 0755 "$app"
sudo -n install -d -m 0700 "$config" /var/lib/herlambang-monitor /var/lib/herlambang-monitor/hub /var/lib/herlambang-monitor/agent
for file in status.py index.html status.js compose.yaml; do
  sudo -n install -m 0644 "$stage/$file" "$app/$file"
done
sudo -n install -m 0644 "$stage/herlambang-monitor.service" /etc/systemd/system/herlambang-monitor.service
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now herlambang-monitor.service
sudo -n systemctl restart herlambang-monitor.service

"${dc[@]}" --env-file "$stage/credentials.env" up -d --pull never hub
ready=0
for attempt in {1..14}; do
  if curl -fsS --max-time 3 http://127.0.0.1:8090/api/health >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done
if [ "$ready" -ne 1 ]; then
  "${dc[@]}" --env-file "$stage/credentials.env" ps
  sudo -n ss -H -lnt 'sport = :8090'
  exit 1
fi
python3 "$stage/bootstrap.py" "$stage"
sudo -n install -m 0600 "$stage/compose.env" "$config/compose.env"
"${dc[@]}" --env-file "$config/compose.env" up -d --pull never
printf '\n[monitor listeners]\n'
sudo -n ss -H -lnt 'sport = :3113 or sport = :8090 or sport = :45876'
printf '\n[monitor status]\n'
sudo -n systemctl is-active herlambang-monitor.service
"${dc[@]}" --env-file "$config/compose.env" ps
curl --fail --silent --show-error --retry 5 --retry-delay 1 --max-time 4 http://127.0.0.1:3113/api/status | python3 -c 'import json,sys
d=json.load(sys.stdin); assert d["interface"] == "eth0" and d["cores"] > 0
print("Snapshot:", d["time"], "CPU:", d["cpu"], "RX/TX bps:", d["rx"], d["tx"])
print("Services:", ", ".join("{}={}".format(s["name"], s["status"]) for s in d["services"]))'
