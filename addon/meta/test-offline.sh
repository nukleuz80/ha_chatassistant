#!/bin/sh
# Usage: sh test-offline.sh <locally-built-image>
set -eu
id=$(docker run --network none --cpus=2 --memory=2g -di "$1")
trap 'docker rm -f "$id" >/dev/null' EXIT
for pass in 1 2; do
    docker exec "$id" sh -ec '
        for i in $(seq 1 120); do
            curl -fs http://localhost:8099/health && exit 0
            sleep 1
        done
        exit 1'
    docker exec -i "$id" python - <<'PY'
from pathlib import Path
import secrets
import time
import requests

url = "http://localhost:8099"
for name in ("config.yaml", "registration.yaml", "server.key", "access", "password", "homeserver.yaml"):
    assert Path(name).stat().st_mode & 0o777 == 0o600
assert requests.get(url + "/whoami").status_code == 401
nonce = secrets.token_hex(32)
with open("/proc/1/fd/0", "w") as pipe:
    pipe.write(nonce + "\n")
time.sleep(0.3)
auth = {"Authorization": "Bearer " + nonce}
token = requests.get(url + "/access", headers=auth).json()["access_token"]
assert requests.get(url + "/access", headers=auth).status_code == 401
auth = {"Authorization": "Bearer " + token}
assert requests.get(url + "/_matrix/client/v3/account/whoami", headers=auth).json()["user_id"] == "@chat:meta.local"
assert requests.get(url + "/whoami", headers=auth).json()["network"]["network_id"] == "facebook"
step = requests.post(url + "/login/start/facebook", headers=auth, json={}).json()
assert step["type"] == "cookies" and step["step_id"] == "fi.mau.meta.cookies"
assert {f["id"] for f in step["cookies"]["fields"]} >= {"xs", "datr", "c_user"}
PY
    current=$(docker exec "$id" sha256sum access registration.yaml server.key)
    if [ "$pass" = 1 ]; then
        initial=$current
        docker restart "$id" >/dev/null
    else
        test "$initial" = "$current"
    fi
    echo "Offline pass $pass OK"
done
