"""Asynchronous local HTTP protocol; no Home Assistant dependencies."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import json
import re
import secrets

import aiohttp
from yarl import URL


class MatrixError(Exception):
    """Unreachable matrix, invalid response or unconfirmed command."""


@dataclass(frozen=True)
class MatrixState:
    mac: str
    model: str
    routes: tuple[int, ...]


def normalize_host(value: str) -> str:
    """Accept only an HTTP(S) origin, never a path or credentials."""
    value = value.strip()
    if not value:
        raise ValueError("Enter a hostname or IP address")
    if "://" not in value:
        value = "http://" + value
    try:
        url = URL(value)
        if (url.scheme not in ("http", "https") or not url.host
                or url.user is not None or url.password is not None
                or url.path not in ("", "/") or url.query_string or url.fragment
                or any(c.isspace() for c in url.host)):
            raise ValueError
        return str(url.origin())
    except (ValueError, TypeError, UnicodeError) as exc:
        raise ValueError("Enter an HTTP(S) origin without a path or login") from exc


def parse_state(raw: str, state_index: int = 0) -> MatrixState:
    """Decode complete JSONP, treating SWP values as configurable 0/1 based."""
    if state_index not in (0, 1):
        raise ValueError("State index must be 0 or 1")
    match = re.fullmatch(r"\s*settingsCallback\s*\((.*)\)\s*;?\s*", raw.lstrip("\ufeff"), re.DOTALL)
    if not match:
        raise MatrixError("Expected complete settingsCallback JSONP")
    try:
        data = json.loads(match.group(1))
        if not isinstance(data, dict):
            raise ValueError
        mac = re.sub(r"[:-]", "", str(data["mac"])).lower()
        if not re.fullmatch(r"[0-9a-f]{12}", mac):
            raise ValueError
        raw_routes = [data[f"SWP{i}Data"] for i in range(1, 9)]
        if any(not re.fullmatch(r"[0-8]", str(x)) for x in raw_routes):
            raise ValueError
        routes = tuple(int(x) - state_index + 1 for x in raw_routes)
        if any(not 1 <= x <= 8 for x in routes):
            raise ValueError
        return MatrixState(mac, str(data.get("MID") or "8×8 HDMI Matrix"), routes)
    except (ValueError, KeyError, TypeError) as exc:
        raise MatrixError("Invalid or incomplete matrix state; check SWP indexing and all eight fields") from exc


def parse_routing(routing: str) -> tuple[int, ...]:
    """Validate an eight-digit routing string in physical output order."""
    if not isinstance(routing, str) or not re.fullmatch(r"[1-8]{8}", routing):
        raise ValueError("Routing must contain exactly eight digits from 1 to 8")
    return tuple(int(x) for x in routing)


def nonce() -> str:
    """Match browser cache-buster shape without reusing the sample."""
    return f"0.{secrets.randbelow(10**17):017d}"


def command_paths(routing: str, mixed_bulk: bool = False) -> list[str]:
    """Use PORTAll for uniform routing; mixed mode requires explicit opt-in."""
    routes = parse_routing(routing)
    if len(set(routes)) == 1 or mixed_bulk:
        return [f"/@PORTAll={routing}.{nonce()}"]
    return [f"/@PORT{i}={source}.{nonce()}" for i, source in enumerate(routes, 1)]


class MatrixClient:
    """Serialize HTTP transactions against a small embedded web server."""

    def __init__(self, session: aiohttp.ClientSession, host: str,
                 state_index: int = 0, mixed_bulk: bool = False):
        self.session = session
        self.origin = normalize_host(host)
        self.state_index = state_index
        self.mixed_bulk = mixed_bulk
        self._lock = asyncio.Lock()
        self._timeout = aiohttp.ClientTimeout(total=5)

    async def _get(self, path: str, *, read_state: bool = False) -> str:
        try:
            async with self.session.get(
                URL(self.origin + path, encoded=True),
                timeout=self._timeout,
                allow_redirects=False,
                headers={"Cache-Control": "no-cache", "Referer": self.origin + "/"},
            ) as response:
                if not 200 <= response.status < 300:
                    raise MatrixError(f"Matrix HTTP status {response.status}")
                if read_state:
                    return await response.text(errors="replace")
                await response.read()
                return ""
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise MatrixError(f"Matrix HTTP request failed: {type(exc).__name__}") from exc

    async def _state(self) -> MatrixState:
        return parse_state(await self._get("/HDMI_8X8.js", read_state=True), self.state_index)

    async def get_state(self) -> MatrixState:
        async with self._lock:
            return await self._state()

    async def _verify(self, expected: dict[int, int]) -> MatrixState:
        # Retry reads only; never automatically resend a write.
        last = None
        for delay in (0.25, 0.5, 1.0):
            await asyncio.sleep(delay)
            last = await self._state()
            if all(last.routes[output - 1] == source for output, source in expected.items()):
                return last
        raise MatrixError(f"Command not confirmed by state readback: {last.routes if last else 'unknown'}; check indexing or protocol")

    async def set_input(self, output: int, source: int) -> MatrixState:
        if type(output) is not int or type(source) is not int or not (1 <= output <= 8 and 1 <= source <= 8):
            raise ValueError("Output and input must be integers 1–8")
        async with self._lock:
            await self._get(f"/@PORT{output}={source}.{nonce()}")
            return await self._verify({output: source})

    async def route_all(self, routing: str) -> MatrixState:
        routes = parse_routing(routing)
        async with self._lock:
            for path in command_paths(routing, self.mixed_bulk):
                await self._get(path)
            return await self._verify(dict(enumerate(routes, 1)))
