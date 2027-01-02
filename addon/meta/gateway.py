from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import time

import aiohttp
from aiohttp import web
import yaml

HS = "http://127.0.0.1:8008"
AS = "http://127.0.0.1:29319"
USER = "@chat:meta.local"
BRIDGE = "mautrix-meta"
logging.getLogger("aiohttp.server").disabled = True


def save(name: str, data: object) -> None:
    temp = Path(name + ".new")
    temp.write_text(json.dumps(data))
    temp.replace(name)


HOMESERVER_RATE_LIMITS: dict[str, object] = {
    "rc_message": {"per_second": 100, "burst_count": 1000},
    "rc_joins": {
        "local": {"per_second": 100, "burst_count": 1000},
        "remote": {"per_second": 100, "burst_count": 1000},
    },
    "rc_login": {
        "address": {"per_second": 100, "burst_count": 1000},
        "account": {"per_second": 100, "burst_count": 1000},
    },
}


def _merge_limits(current: object, limits: dict[str, object]) -> dict[str, object]:
    """Update only the leaves managed by the bridge."""
    result = dict(current) if isinstance(current, dict) else {}
    for key, value in limits.items():
        result[key] = (
            _merge_limits(result.get(key), value) if isinstance(value, dict) else value
        )
    return result


def configure() -> None:
    """Generate the registration before starting Synapse. Retry interrupted setup."""
    homeserver = Path("homeserver.yaml")
    if homeserver.exists():
        current = yaml.safe_load(homeserver.read_text())
        if isinstance(current, dict):
            updated = _merge_limits(current, HOMESERVER_RATE_LIMITS)
            if updated != current:
                save("homeserver.yaml", updated)
        return
    subprocess.run(
        [BRIDGE, "-e", "-c", "example.yaml"], check=True, capture_output=True
    )
    config = yaml.safe_load(Path("example.yaml").read_text())
    config["homeserver"].update(address=HS, domain="meta.local")
    config["database"].update(type="sqlite3-fk-wal", uri="file:bridge.db")
    config["appservice"].update(address=AS, public_address=AS, hostname="127.0.0.1")
    config["appservice"]["bot"]["avatar"] = ""
    config["bridge"].update(
        permissions={USER: "user"}, personal_filtering_spaces=False, split_portals=True
    )
    config["matrix"]["federate_rooms"] = False
    config["backfill"]["enabled"] = True
    config["double_puppet"].update(servers={}, secrets={})
    config["provisioning"]["allow_matrix_auth"] = False
    config["logging"] = {"min_level": "error", "writers": [{"type": "stdout"}]}
    Path("config.yaml").write_text(yaml.safe_dump(config))
    subprocess.run([BRIDGE, "-g"], check=True, capture_output=True)
    save(
        "homeserver.yaml",
        {
            "server_name": "meta.local",
            "report_stats": False,
            "enable_registration": False,
            "federation_domain_whitelist": [],
            "trusted_key_servers": [],
            "listeners": [
                {
                    "port": 8008,
                    "type": "http",
                    "bind_addresses": ["127.0.0.1"],
                    "resources": [{"names": ["client"]}],
                }
            ],
            "database": {
                "name": "sqlite3",
                "args": {"database": "/data/homeserver.db"},
            },
            "app_service_config_files": ["/data/registration.yaml"],
            "registration_shared_secret": secrets.token_hex(32),
            "macaroon_secret_key": secrets.token_hex(32),
            "signing_key_path": "/data/server.key",
            "media_store_path": "/data/media",
            "caches": {"global_factor": 0.1},
            **HOMESERVER_RATE_LIMITS,
        },
    )


def credentials() -> tuple[str, str, str]:
    """Load private files on a worker thread."""
    if not Path("password").exists():
        save("password", secrets.token_hex(32))
    return (
        json.loads(Path("access").read_text()) if Path("access").exists() else "",
        json.loads(Path("password").read_text()),
        json.loads(Path("homeserver.yaml").read_text())["registration_shared_secret"],
    )


async def account(client: aiohttp.ClientSession) -> str:
    """Register one ordinary local user. Recover after an interrupted first login."""
    token, password, secret = await asyncio.to_thread(credentials)
    if token:
        return token
    url = HS + "/_synapse/admin/v1/register"
    async with client.get(url) as response:
        nonce = (await response.json())["nonce"]
    data = f"{nonce}\x00chat\x00{password}\x00notadmin"
    mac = hmac.new(secret.encode(), data.encode(), hashlib.sha1).hexdigest()
    async with client.post(
        url,
        json={
            "nonce": nonce,
            "username": "chat",
            "password": password,
            "admin": False,
            "mac": mac,
        },
    ) as response:
        if response.status != 400:
            response.raise_for_status()
    async with client.post(
        HS + "/_matrix/client/v3/login",
        json={
            "type": "m.login.password",
            "identifier": {"type": "m.id.user", "user": "chat"},
            "password": password,
            "device_id": "CHAT",
        },
    ) as response:
        response.raise_for_status()
        token = str((await response.json())["access_token"])
    await asyncio.to_thread(save, "access", token)
    return token


async def ready(client: aiohttp.ClientSession, url: str) -> None:
    for _ in range(120):
        try:
            async with client.get(url) as response:
                if response.status == 200:
                    return
        except aiohttp.ClientError:
            pass
        await asyncio.sleep(1)
    raise TimeoutError


# The gateway never exposes account management, registration, federation,
# general appservice access or the provisioning secret.
MATRIX_ROUTES = {
    "GET": re.compile(
        r"/_matrix/(?:client/v3/(?:sync|account/whoami|profile/[^/]+/avatar_url|"
        r"rooms/[^/]+/(?:messages|context/[^/]+|event/[^/]+|state/m.room.encryption))|"
        r"(?:client/v1/media|media/v3)/(?:config|download/[^/]+/[^/]+))"
    ),
    "POST": re.compile(
        r"/_matrix/(?:client/v3/(?:join/[^/]+|rooms/[^/]+/read_markers)|media/v3/upload)"
    ),
    "PUT": re.compile(r"/_matrix/client/v3/rooms/[^/]+/send/m.room.message/[^/]+"),
}


async def serve(client: aiohttp.ClientSession) -> None:
    await ready(client, HS + "/health")
    token = await account(client)
    await ready(client, AS + "/_matrix/mau/ready")
    config = await asyncio.to_thread(Path("config.yaml").read_text)
    secret = (await asyncio.to_thread(yaml.safe_load, config))["provisioning"][
        "shared_secret"
    ]
    code = ""
    deadline = 0.0

    def pair() -> None:
        nonlocal code, deadline
        line = sys.stdin.readline()
        if not line:
            asyncio.get_running_loop().remove_reader(sys.stdin)
        elif re.fullmatch("[0-9a-f]{64}", line.strip()):
            code = line.strip()
            deadline = time.monotonic() + 30

    asyncio.get_running_loop().add_reader(sys.stdin, pair)
    provisioning = asyncio.Lock()

    async def handle(request: web.Request) -> web.Response:
        # Serialize pairing and login changes, never the long-running sync.
        if request.path == "/access" or (
            request.method == "POST" and not request.path.startswith("/_matrix/")
        ):
            async with provisioning:
                return await proxy(request)
        return await proxy(request)

    async def proxy(request: web.Request) -> web.Response:
        nonlocal code, token
        path = request.path
        if path == "/health" and request.method == "GET":
            for endpoint in (HS + "/health", AS + "/_matrix/mau/ready"):
                async with client.get(
                    endpoint, timeout=aiohttp.ClientTimeout(total=3)
                ) as response:
                    if response.status != 200:
                        raise web.HTTPServiceUnavailable()
            return web.Response()
        auth = request.headers.get("Authorization", "").encode()
        if (
            request.method == "GET"
            and path == "/access"
            and code
            and time.monotonic() < deadline
            and secrets.compare_digest(auth, f"Bearer {code}".encode())
        ):
            code = ""
            if not token:
                token = await account(client)
            return web.json_response({"access_token": token, "user_id": USER})
        if not token or not secrets.compare_digest(auth, f"Bearer {token}".encode()):
            raise web.HTTPUnauthorized()
        authorized = token
        if (request.method == "GET" and path == "/whoami") or (
            request.method == "POST"
            and (
                path in ("/login/start/facebook", "/logout/all")
                or re.fullmatch(
                    r"/login/step/[\w-]+/fi\.mau\.meta\.cookies/cookies", path
                )
            )
        ):
            url = AS + "/_matrix/provision/v3" + path + "?user_id=" + USER
            key = secret
        elif (
            (routes := MATRIX_ROUTES.get(request.method))
            and routes.fullmatch(request.rel_url.raw_path)
            and not {".", ".."}.intersection(path.split("/"))
        ):
            url = HS + request.raw_path
            key = token
        else:
            raise web.HTTPNotFound()
        headers = {
            "Authorization": f"Bearer {key}",
            "Content-Type": request.content_type,
        }
        try:
            body = await request.read()
            if authorized != token:
                raise web.HTTPUnauthorized()
            async with client.request(
                request.method,
                url,
                data=body,
                headers=headers,
                allow_redirects=False,
            ) as response:
                payload = await response.read()
                if authorized != token:
                    raise web.HTTPUnauthorized()
                if path == "/logout/all" and 200 <= response.status < 300:
                    # Invalidate the gateway immediately and across restarts.
                    # Recreate the local device only on a fresh pairing.
                    token = code = ""
                    await asyncio.to_thread(save, "access", "")
                    async with client.post(
                        HS + "/_matrix/client/v3/logout",
                        headers={"Authorization": f"Bearer {authorized}"},
                        json={},
                    ) as logout:
                        logout.raise_for_status()
                return web.Response(
                    status=response.status,
                    body=payload,
                    content_type=response.content_type,
                )
        except (aiohttp.ClientError, TimeoutError) as err:
            print(f"Local service failed ({type(err).__name__})")
            raise web.HTTPBadGateway from None

    app = web.Application(client_max_size=25 * 1024**2)
    app.router.add_route("*", "/{path:.*}", handle)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        await web.TCPSite(runner, "0.0.0.0", 8099).start()
        print("Messenger bridge ready")
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    await asyncio.to_thread(configure)
    stop = asyncio.Event()
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stop.set)
    children = []
    try:
        for command in (["synapse_homeserver", "-c", "homeserver.yaml"], [BRIDGE]):
            children.append(
                await asyncio.create_subprocess_exec(
                    *command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            )
        async with aiohttp.ClientSession() as client:
            tasks: list[asyncio.Task[object]] = [
                asyncio.create_task(child.wait()) for child in children
            ]
            tasks.extend(
                [asyncio.create_task(stop.wait()), asyncio.create_task(serve(client))]
            )
            done, pending = await asyncio.wait(
                tasks, return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            for task in done:
                task.result()
            if not stop.is_set():
                raise RuntimeError("Service stopped")
    finally:
        for child in children:
            if child.returncode is None:
                child.terminate()
        for child in children:
            await child.wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (
        OSError,
        ValueError,
        RuntimeError,
        subprocess.SubprocessError,
        aiohttp.ClientError,
        yaml.YAMLError,
    ) as error:
        sys.exit(f"Messenger bridge failed ({type(error).__name__})")
