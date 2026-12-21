import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

stage = Path(sys.argv[1])
config = dict(line.split('=', 1) for line in (stage / 'credentials.env').read_text().splitlines())
base = 'http://127.0.0.1:8090'
token = ''


def api(path, data=None):
    headers = {}
    if token:
        headers['Authorization'] = token
    if data is not None:
        headers['Content-Type'] = 'application/json'
    request = Request(base + path, headers=headers, data=json.dumps(data).encode() if data is not None else None)
    try:
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    except HTTPError as error:
        body = json.load(error)
        issues = {key: item.get('code') for key, item in body.get('data', {}).items() if isinstance(item, dict)}
        raise SystemExit(f'{path} rejected: HTTP {error.code}, fields={issues}') from None


auth = api('/api/collections/users/auth-with-password', {
    'identity': config['MONITOR_EMAIL'],
    'password': config['BESZEL_PASSWORD'],
})
token = auth['token']
user = auth['record']['id']
key_payload = api('/api/beszel/getkey')
key = key_payload['key'].strip()
if not key.startswith('ssh-ed25519 ') or any(c in key for c in '\r\n"'):
    raise SystemExit('Unexpected Beszel agent key format')

route = '/api/collections/systems/records'
target = [record for record in api(route)['items'] if record['host'] == '127.0.0.1' and str(record['port']) == '45876']
if not target:
    record = api(route, {'name': 'VPS Herlambang', 'host': '127.0.0.1', 'port': '45876', 'users': [user]})
    print('Registered Beszel system:', record['id'])
else:
    print('Found Beszel system:', target[0]['id'])

destination = stage / 'compose.env'
os.umask(0o077)
destination.write_text('BESZEL_AGENT_KEY="' + key + '"\n')
