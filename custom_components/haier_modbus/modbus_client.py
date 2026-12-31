"""Modbus-Client je Verbindungsart (TCP-Konverter oder serieller RTU-Adapter, #16).

Bewusst ohne HA-Abhängigkeiten, damit Coordinator und Config-Flow (Verbindungstest)
denselben Aufbau nutzen.
"""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Mapping
from typing import Any

from pymodbus.client import AsyncModbusSerialClient, AsyncModbusTcpClient

from .const import (
    CONF_BAUDRATE,
    CONF_CONNECTION_TYPE,
    CONF_HOST,
    CONF_PORT,
    CONF_SERIAL_PORT,
    CONNECTION_SERIAL,
    DEFAULT_BAUDRATE,
    DEFAULT_CONNECTION_TYPE,
    DEFAULT_PORT,
    SERIAL_BYTESIZE,
    SERIAL_PARITY,
    SERIAL_STOPBITS,
)


def connection_settings(options: Mapping[str, Any], data: Mapping[str, Any]) -> dict[str, Any]:
    """Verbindungsdaten: Options haben Vorrang (im GUI änderbar), sonst Setup-Daten."""

    def cur(key: str, default: Any = None) -> Any:
        return options.get(key, data.get(key, default))

    return {
        CONF_CONNECTION_TYPE: cur(CONF_CONNECTION_TYPE, DEFAULT_CONNECTION_TYPE),
        CONF_HOST: cur(CONF_HOST, ""),
        CONF_PORT: cur(CONF_PORT, DEFAULT_PORT),
        CONF_SERIAL_PORT: cur(CONF_SERIAL_PORT, ""),
        CONF_BAUDRATE: cur(CONF_BAUDRATE, DEFAULT_BAUDRATE),
    }


def is_serial(settings: Mapping[str, Any]) -> bool:
    return settings.get(CONF_CONNECTION_TYPE) == CONNECTION_SERIAL


def describe(settings: Mapping[str, Any]) -> str:
    """Kurzbeschreibung des Ziels für Log-/Fehlermeldungen."""
    if is_serial(settings):
        return f"seriell {settings[CONF_SERIAL_PORT]} ({settings[CONF_BAUDRATE]} 8N1)"
    return f"{settings[CONF_HOST]}:{settings[CONF_PORT]}"


def is_serial_url(port: str) -> bool:
    """URL statt Gerätepfad, z. B. ``esphome-hass://…`` (ESPHome Serial Proxy, #42)."""
    return "://" in port


def _create_serial_url_client(serialx, url: str, baudrate: int, timeout: float, retries: int):
    """RTU über einen serialx-Transport; pyserial kennt die ESPHome-Adressen nicht.

    Der TCP-Client mit RTU-Framer dient nur als Hülle: Anders als der Serial-Client
    verlangt er kein pyserial, das in Home Assistant zeitweise fehlt. Ersetzt wird
    allein der Verbindungsaufbau (``ctx.call_create``, pymodbus 3.8 bis 3.17 geprüft).
    """
    from pymodbus import FramerType   # fehlt in pymodbus 3.6

    client = AsyncModbusTcpClient(url, framer=FramerType.RTU, timeout=timeout, retries=retries)

    async def connect():
        try:
            return await serialx.create_serial_connection(
                asyncio.get_running_loop(),
                client.ctx.handle_new_connection,
                url=url,
                baudrate=baudrate,
                byte_size=SERIAL_BYTESIZE,
                parity=SERIAL_PARITY,
                stopbits=SERIAL_STOPBITS,
            )
        except OSError:
            raise
        except Exception as err:
            # ESPHome noch nicht geladen, Port unbekannt …: pymodbus behandelt nur
            # OSError als „nicht verbunden“ und versucht es dann weiter.
            raise ConnectionError(f"{type(err).__name__}: {err}") from err

    client.ctx.call_create = connect
    return client


def create_client(settings: Mapping[str, Any], timeout: float = 3, retries: int = 1):
    """pymodbus-Client passend zur Verbindungsart bauen.

    Seriell: RTU-Framer ist der pymodbus-Standard des Serial-Clients (3.6 bis
    3.16 geprüft); benötigt ``pyserial``, das Home Assistant selbst mitbringt
    (hassfest verbietet es deshalb im Manifest). URLs laufen über ``serialx``, das
    Home Assistant ab 2026.5 mitbringt; ohne serialx bleibt es beim bisherigen Weg.
    """
    if is_serial(settings):
        port, baudrate = settings[CONF_SERIAL_PORT], int(settings[CONF_BAUDRATE])
        if is_serial_url(port):
            try:
                import serialx
            except ImportError:
                pass
            else:
                return _create_serial_url_client(serialx, port, baudrate, timeout, retries)
        return AsyncModbusSerialClient(
            port,
            baudrate=baudrate,
            bytesize=SERIAL_BYTESIZE,
            parity=SERIAL_PARITY,
            stopbits=SERIAL_STOPBITS,
            timeout=timeout,
            retries=retries,
        )
    return AsyncModbusTcpClient(
        settings[CONF_HOST], port=int(settings[CONF_PORT]), timeout=timeout, retries=retries
    )


def unit_kwargs(method, unit: int) -> dict[str, int]:
    """Slave-Adresse unter dem Namen, den diese pymodbus-Version erwartet.

    pymodbus hat ``slave=`` in ``device_id=`` umbenannt. Ältere Versionen (z. B.
    3.6.x) nehmen ein unbekanntes ``device_id=`` stillschweigend in ``**kwargs``
    auf und senden dann mit Adresse 0 (Broadcast) – ein ``TypeError`` als
    Erkennung greift dort nicht. Am seriellen RTU-Bus antwortet ein Gerät auf
    Broadcast-Lesezugriffe nie. Daher den Namen aus der Signatur ableiten.
    """
    try:
        params = inspect.signature(method).parameters
    except (TypeError, ValueError):
        params = {}
    if "device_id" in params:
        return {"device_id": unit}
    if "slave" in params:
        return {"slave": unit}
    return {"device_id": unit}
