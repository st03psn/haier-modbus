"""Serielle Ports mit URL (ESPHome Serial Proxy, #42): echter pymodbus-Client über serialx.

Das Gerät ist ein RTU-Slave hinter einem lokalen Socket. ``socket://`` läuft in serialx
durch denselben Aufbau wie ``esphome-hass://``, das Home Assistant erst zur Laufzeit anmeldet.

Braucht ``pip install pymodbus serialx``, sonst werden die Tests übersprungen.
"""

import asyncio
import importlib
import struct
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import serialx
    from pymodbus.client import AsyncModbusTcpClient  # noqa: F401
except ImportError as err:
    raise unittest.SkipTest(f"nicht installiert: {err}") from err

_pkg = types.ModuleType("haier_client")
_pkg.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "haier_modbus")]
sys.modules["haier_client"] = _pkg
mc = importlib.import_module("haier_client.modbus_client")
C = importlib.import_module("haier_client.const")

PROXY = "esphome-hass://esphome/abc?port_name=USB+Serial+Port"


def _crc(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return struct.pack("<H", crc)


class Device:
    """Slave 1 mit FC 0x03/0x10; antwortet wie über WLAN in Häppchen."""

    def __init__(self):
        self.regs = {i: 100 + i for i in range(200)}
        self.writers = []

    async def __aenter__(self):
        self.server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.url = "socket://127.0.0.1:%d" % self.server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_exc):
        self.server.close()
        for writer in self.writers:
            writer.close()

    async def _serve(self, reader, writer):
        self.writers.append(writer)
        try:
            while True:
                frame = await reader.readexactly(8)
                if frame[1] == 0x10:
                    frame += await reader.readexactly(1 + frame[6])
                assert _crc(frame[:-2]) == frame[-2:]
                addr, count = struct.unpack(">HH", frame[2:6])
                if frame[1] == 0x10:
                    for i in range(count):
                        self.regs[addr + i] = int.from_bytes(frame[7 + 2 * i:9 + 2 * i], "big")
                    reply = frame[:6]
                else:
                    reply = bytes([1, 3, 2 * count]) + b"".join(
                        struct.pack(">H", self.regs[addr + i]) for i in range(count))
                reply += _crc(reply)
                for i in range(0, len(reply), 20):
                    writer.write(reply[i:i + 20])
                    await writer.drain()
                    await asyncio.sleep(0.002)
        except (asyncio.IncompleteReadError, ConnectionError):
            pass


def _client(port, **kwargs):
    return mc.create_client(mc.connection_settings({}, {
        C.CONF_CONNECTION_TYPE: C.CONNECTION_SERIAL, C.CONF_SERIAL_PORT: port,
    }), **kwargs)


class SerialUrl(unittest.IsolatedAsyncioTestCase):
    async def test_lesen_schreiben_wiederverbinden(self):
        async with Device() as device:
            client = _client(device.url)
            self.addCleanup(client.close)
            await client.connect()
            self.assertTrue(client.connected)
            unit = mc.unit_kwargs(client.read_holding_registers, 1)

            block = await client.read_holding_registers(1, count=90, **unit)
            self.assertEqual(block.registers, [100 + i for i in range(1, 91)])
            self.assertFalse((await client.write_registers(6, [55], **unit)).isError())
            self.assertEqual(device.regs[6], 55)

            # So trennt der Coordinator nach einem Lesefehler.
            client.close()
            self.assertFalse(client.connected)
            await client.connect()
            reply = await client.read_holding_registers(6, count=1, **unit)
            self.assertEqual(reply.registers, [55])

    async def test_baudrate_und_url_kommen_an(self):
        with patch.object(serialx, "create_serial_connection", side_effect=OSError) as create:
            client = _client(PROXY)
            self.addCleanup(client.close)
            self.assertFalse(await client.connect())
        self.assertEqual(create.call_args.kwargs["url"], PROXY)
        self.assertEqual(create.call_args.kwargs["baudrate"], 9600)

    async def test_proxy_nicht_bereit_ist_verbindungsfehler(self):
        # serialx-Fehler sind kein OSError; pymodbus bräche sonst sein Wiederverbinden ab.
        client = _client(PROXY)   # Schema hier nicht angemeldet
        self.addCleanup(client.close)
        self.assertFalse(await client.connect())
        self.assertFalse(client.connected)

    async def test_lokaler_port_und_altes_ha_ohne_serialx(self):
        for port, modules in (("/dev/ttyUSB0", {}), (PROXY, {"serialx": None})):
            with (
                self.subTest(port=port),
                patch.dict(sys.modules, modules),
                patch.object(mc, "AsyncModbusSerialClient") as pyserial_client,
            ):
                self.assertIs(_client(port), pyserial_client.return_value)
                self.assertEqual(pyserial_client.call_args.args, (port,))


if __name__ == "__main__":
    unittest.main()
