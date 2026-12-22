"""Unit and live loopback HTTP tests, no Home Assistant installation required."""
import asyncio
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

from aiohttp import ClientSession, web

# Load the standalone protocol module without importing HA's integration init.
path = Path(__file__).parents[1] / "custom_components/hdmi_matrix/api.py"
spec = importlib.util.spec_from_file_location("matrix_api", path)
api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = api
spec.loader.exec_module(api)


def payload(routes, base=0):
    return "settingsCallback(" + json.dumps({
        "mac": "02:00:00:00:00:01",
        "MID": "8*8HDMI2.0Matrix",
        **{f"SWP{i}Data": str(v - 1 + base) for i, v in enumerate(routes, 1)},
    }) + ");"


class ProtocolTests(unittest.TestCase):
    def test_zero_based(self):
        state = api.parse_state(payload(range(1, 9)))
        self.assertEqual(state.routes, tuple(range(1, 9)))
        self.assertEqual(state.mac, "020000000001")

    def test_one_based(self):
        self.assertEqual(api.parse_state(payload(range(1, 9), 1), 1).routes, tuple(range(1, 9)))

    def test_truncated_and_invalid(self):
        for raw in (payload([1]*8)[:-20], payload([1]*7), payload([9]*8),
                    'settingsCallback([]);', '<html>bad</html>', payload([1]*8)+'alert(1)'):
            with self.subTest(raw=raw), self.assertRaises(api.MatrixError):
                api.parse_state(raw)

    def test_wrong_index(self):
        with self.assertRaises(api.MatrixError):
            api.parse_state(payload([1]*8), 1)

    def test_host(self):
        self.assertEqual(api.normalize_host("matrix.local"), "http://matrix.local")
        self.assertEqual(api.normalize_host("http://192.0.2.10:80/"), "http://192.0.2.10")
        for value in ("", "ftp://matrix.local", "http://a:b@matrix.local", "http://matrix.local/foo", "http://matrix.local/?x=1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                api.normalize_host(value)

    def test_routing_validation(self):
        for route in ("123", "12345670", "12345679", "12345678\n", 12345678):
            with self.subTest(route=route), self.assertRaises(ValueError):
                api.parse_routing(route)

    def test_command_paths(self):
        self.assertRegex(api.command_paths("11111111")[0], r"^/@PORTAll=11111111\.0\.\d{17}$")
        paths = api.command_paths("12345678")
        self.assertEqual(len(paths), 8)
        for i, path in enumerate(paths, 1):
            self.assertRegex(path, rf"^/@PORT{i}={i}\.0\.\d{{17}}$")
        self.assertRegex(api.command_paths("12345678", True)[0], r"^/@PORTAll=12345678\.0\.\d{17}$")


class HTTPTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.routes = [1] * 8
        self.commands = []
        self.fail = False
        self.ignore_writes = False
        self.bad_state = False

        async def handle(request):
            if request.path == "/HDMI_8X8.js":
                return web.Response(text="incomplete" if self.bad_state else payload(self.routes))
            if self.fail:
                return web.Response(status=503)
            match = re.fullmatch(r"/@PORT(All|[1-8])=([1-8]+)\.0\.\d{17}", request.path)
            if not match:
                return web.Response(status=400)
            port, value = match.groups()
            self.commands.append((port, value))
            if not self.ignore_writes:
                if port == "All":
                    self.routes = list(map(int, value))
                else:
                    self.routes[int(port)-1] = int(value)
            return web.Response(text="OK")

        app = web.Application()
        app.router.add_get("/{path:.*}", handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        port = self.runner.addresses[0][1]
        self.session = ClientSession()
        self.origin = f"http://127.0.0.1:{port}"
        self.client = api.MatrixClient(self.session, self.origin)

    async def asyncTearDown(self):
        await self.session.close()
        await self.runner.cleanup()

    async def test_read(self):
        self.assertEqual((await self.client.get_state()).routes, (1,)*8)

    async def test_single(self):
        state = await self.client.set_input(8, 7)
        self.assertEqual(state.routes, (1,)*7+(7,))
        self.assertEqual(self.commands, [("8", "7")])

    async def test_uniform_bulk(self):
        state = await self.client.route_all("22222222")
        self.assertEqual(state.routes, (2,)*8)
        self.assertEqual(self.commands, [("All", "22222222")])

    async def test_mixed_fallback(self):
        self.assertEqual((await self.client.route_all("12345678")).routes, tuple(range(1,9)))
        self.assertEqual(self.commands, [(str(i), str(i)) for i in range(1,9)])

    async def test_mixed_opt_in(self):
        client = api.MatrixClient(self.session, self.origin, mixed_bulk=True)
        self.assertEqual((await client.route_all("87654321")).routes, tuple(range(8,0,-1)))
        self.assertEqual(self.commands, [("All", "87654321")])

    async def test_bad_write(self):
        self.fail = True
        with self.assertRaisesRegex(api.MatrixError, "503"):
            await self.client.set_input(1, 2)

    async def test_unconfirmed_write_no_retry(self):
        self.ignore_writes = True
        with self.assertRaisesRegex(api.MatrixError, "not confirmed"):
            await self.client.set_input(1, 2)
        self.assertEqual(self.commands, [("1", "2")])

    async def test_invalid_state(self):
        self.bad_state = True
        with self.assertRaises(api.MatrixError):
            await self.client.get_state()

    async def test_invalid_ports(self):
        with self.assertRaises(ValueError):
            await self.client.set_input(0, 1)
        self.assertEqual(self.commands, [])

    async def test_serialized_operations(self):
        await asyncio.gather(
            self.client.route_all("12345678"),
            self.client.set_input(8, 1),
        )
        self.assertEqual(self.commands, [(str(i), str(i)) for i in range(1,9)]+[("8", "1")])


if __name__ == "__main__":
    unittest.main()
