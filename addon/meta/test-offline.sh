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
    if [ "$pass" = 2 ]; then
        test "$initial" = "$(docker exec "$id" sha256sum access registration.yaml server.key)"
    fi
    docker exec -i "$id" python - <<'PY'
from pathlib import Path
import secrets
import time
from urllib.parse import quote

import requests
import yaml

url = "http://localhost:8099"
assert yaml.safe_load(Path("config.yaml").read_text())["bridge"]["split_portals"]
for name in ("config.yaml", "registration.yaml", "server.key", "access", "password", "homeserver.yaml"):
    assert Path(name).stat().st_mode & 0o777 == 0o600
assert requests.get(url + "/whoami").status_code == 401
assert requests.post(url + "/health").status_code == 401


def pair():
    nonce = secrets.token_hex(32)
    with open("/proc/1/fd/0", "w") as pipe:
        pipe.write(nonce + "\n")
    time.sleep(0.3)
    challenge = {"Authorization": "Bearer " + nonce}
    assert requests.post(url + "/access", headers=challenge).status_code == 401
    token = requests.get(url + "/access", headers=challenge).json()["access_token"]
    assert requests.get(url + "/access", headers=challenge).status_code == 401
    return {"Authorization": "Bearer " + token}


auth = pair()
assert requests.get(url + "/_matrix/client/v3/account/whoami", headers=auth).json()["user_id"] == "@chat:meta.local"
assert requests.post(url + "/_matrix/client/v3/register", headers=auth).status_code == 404
assert requests.post(url + "/_matrix/client/v3/logout", headers=auth).status_code == 404
assert requests.get(url + "/login/start/facebook", headers=auth).status_code == 404
assert requests.post(url + "/logout/other", headers=auth).status_code == 404
assert requests.post(url + "/login/step/test/other/cookies", headers=auth).status_code == 404
assert "next_batch" in requests.get(url + "/_matrix/client/v3/sync", headers=auth).json()
# Exercise the exact Matrix proxy routes without creating a remote login.
local = "http://127.0.0.1:8008/_matrix/client/v3"
room = requests.post(local + "/createRoom", headers=auth, json={
    "creation_content": {"m.federate": False},
}).json()["room_id"]
base = url + "/_matrix/client/v3/rooms/" + quote(room, safe="")
event = requests.put(base + "/send/m.room.message/test", headers=auth,
                     json={"msgtype": "m.text", "body": "test"}).json()["event_id"]
history = requests.get(base + "/messages", headers=auth, params={"dir": "b"}).json()
assert history["chunk"][0]["event_id"] == event
assert requests.post(base + "/read_markers", headers=auth, json={"m.read": event}).ok
assert requests.get(url + "/_matrix/client/v1/media/config", headers=auth).json()["m.upload.size"] > 0
media = requests.post(url + "/_matrix/media/v3/upload", data=b"test",
                      headers={**auth, "Content-Type": "image/png"}).json()["content_uri"]
download = url + "/_matrix/client/v1/media/download/" + media.removeprefix("mxc://")
assert requests.get(download, headers=auth).content == b"test"
assert requests.get(url + "/whoami", headers=auth).json()["network"]["network_id"] == "facebook"
step = requests.post(url + "/login/start/facebook", headers=auth, json={}).json()
assert step["type"] == "cookies" and step["step_id"] == "fi.mau.meta.cookies"
assert {f["id"] for f in step["cookies"]["fields"]} == {"xs", "datr", "c_user"}
assert requests.post(url + "/logout/all", headers=auth, json={}).ok
for endpoint in (url + "/whoami", base + "/messages", local + "/account/whoami"):
    assert requests.get(endpoint, headers=auth).status_code == 401
fresh = pair()
assert fresh != auth
assert requests.get(url + "/whoami", headers=auth).status_code == 401
assert requests.get(url + "/whoami", headers=fresh).ok
assert requests.get(base + "/messages", headers=fresh, params={"dir": "b"}).ok
PY
    if [ "$pass" = 1 ]; then
        initial=$(docker exec "$id" sha256sum access registration.yaml server.key)
        docker restart "$id" >/dev/null
    fi
    echo "Offline pass $pass OK"
done
