"""Korrekturfaktor für das Wärmeregister (Reg 74–90) – aus dem Betrieb ermittelt (#27).

Das Register misst keine Wärme: An einer HP200M7-F9 zählt es im Betrieb rund 2,0 kWh
je Verdichterstunde, unabhängig von der Speichertemperatur; tatsächlich sind es
≈ 1,1–1,3 kW (Messung: ``docs/register-map.md``). Der Faktor rechnet darauf herunter.

Messprinzip: In einem Lauf OHNE Zapfung und ohne Heizstab geht die gesamte Wärme in den
Speicher. Dann gilt

    Faktor = (Volumen · c · Temperaturanstieg/h + Speicherverlust) / Registeranstieg/h

Beide Anstiege werden von Flanke zu Flanke gemessen (Zeitpunkt des Wertwechsels), damit
die groben Auflösungen (1 K, 1 kWh) nicht als Fehler eingehen.

Bewusst ohne HA-Abhängigkeit – ``tests/test_heat_factor.py`` spielt echte Verläufe ab.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

WATER_KWH_PER_L_K = 1.163e-3
# Speicherverlust, an zwei zapffreien Tagen gemessen (HP200M7-F9: 1,7–1,9 W/K). Der
# Umgebungsfühler taugt im Lauf nicht als Bezug (Ansaugluft kühlt ab) -> fester Wert.
LOSS_W_PER_K = 1.8
LOSS_AMBIENT_C = 19.0

# Eine Zapfung schiebt kaltes Wasser unten ein: Fühler driften auseinander bzw. fallen.
MAX_SPREAD_K = 2
MAX_GAP_S = 300          # Lücke im Polling (Modbus-Aussetzer): Flankenzeit unbekannt
MIN_RISE_K = 4           # je Fühler, zwischen erster und letzter Flanke
MIN_REGISTER_KWH = 2     # zwischen erster und letzter Registerflanke
FACTOR_MIN, FACTOR_MAX = 0.2, 1.2   # außerhalb: Messfehler, verwerfen

MIN_SAMPLES = 3          # vorher gilt der eingestellte Faktor
KEEP_SAMPLES = 20


class _Edges:
    """Erste und letzte Aufwärtsflanke eines ganzzahligen Messwerts."""

    def __init__(self, value: float) -> None:
        self.value = value
        self.first: tuple[datetime, float] | None = None
        self.last: tuple[datetime, float] | None = None

    def update(self, now: datetime, value: float) -> bool:
        """False, wenn der Wert gefallen ist (Zapfung bzw. Zähler-Reset)."""
        if value < self.value:
            return False
        if value > self.value:
            self.value = value
            self.last = (now, value)
            if self.first is None:
                self.first = self.last
        return True

    @property
    def rise(self) -> float:
        return self.last[1] - self.first[1] if self.first else 0.0

    @property
    def per_hour(self) -> float:
        seconds = (self.last[0] - self.first[0]).total_seconds() if self.first else 0.0
        return self.rise / seconds * 3600 if seconds > 0 else 0.0


class HeatFactorLearner:
    """Bekommt jeden Poll und liefert am Ende eines sauberen Laufs eine Messung."""

    def __init__(self) -> None:
        self._reset()

    def _reset(self) -> None:
        self._last_poll: datetime | None = None
        self._top: _Edges | None = None
        self._bottom: _Edges | None = None
        self._register: _Edges | None = None

    def update(
        self,
        now: datetime,
        *,
        running: bool,
        heater: bool,
        top: float | None,
        bottom: float | None,
        register_kwh: float | None,
        volume_l: float | None,
    ) -> dict[str, Any] | None:
        """Messung (dict), sobald ein auswertbarer Abschnitt endet, sonst None."""
        if (
            not running or heater or not volume_l
            or None in (top, bottom, register_kwh)
        ):
            return self._finish(now, volume_l)
        if abs(top - bottom) > MAX_SPREAD_K:
            self._reset()   # Zapfung (oder unten noch kalt): nicht auswertbar
            return None

        gap = self._last_poll and (now - self._last_poll).total_seconds() > MAX_GAP_S
        if self._top is None or gap:
            result = self._finish(now, volume_l)
            self._start(now, top, bottom, register_kwh)
            return result

        self._last_poll = now
        # Alle drei auswerten (kein Kurzschluss), damit die Flanken zueinander passen.
        rising = [
            self._top.update(now, top),
            self._bottom.update(now, bottom),
            self._register.update(now, register_kwh),
        ]
        if all(rising):
            return None
        # Zapfung mitten im Lauf: der Abschnitt ist verfälscht, auch rückwirkend
        # (das kalte Wasser erreicht den unteren Fühler verzögert) -> verwerfen.
        self._start(now, top, bottom, register_kwh)
        return None

    def _start(self, now: datetime, top: float, bottom: float, register_kwh: float) -> None:
        self._last_poll = now
        self._top = _Edges(top)
        self._bottom = _Edges(bottom)
        self._register = _Edges(register_kwh)

    def _finish(self, now: datetime, volume_l: float | None) -> dict[str, Any] | None:
        top, bottom, register = self._top, self._bottom, self._register
        self._reset()
        if top is None or not volume_l:
            return None
        if min(top.rise, bottom.rise) < MIN_RISE_K or register.rise < MIN_REGISTER_KWH:
            return None
        if not register.per_hour:   # Systemuhr zurückgestellt
            return None
        mean_temp = (top.first[1] + top.last[1]) / 2
        stored_kw = volume_l * WATER_KWH_PER_L_K * (top.per_hour + bottom.per_hour) / 2
        loss_kw = LOSS_W_PER_K * max(mean_temp - LOSS_AMBIENT_C, 0.0) / 1000
        factor = (stored_kw + loss_kw) / register.per_hour
        if not FACTOR_MIN <= factor <= FACTOR_MAX:
            return None
        return {
            "time": now.isoformat(timespec="minutes"),
            "factor": round(factor, 3),
            "heat_kw": round(stored_kw + loss_kw, 2),
            "from": top.first[1],
            "to": top.last[1],
            "volume": volume_l,
        }


def learned_factor(
    samples: Iterable[dict[str, Any]], volume_l: float | None
) -> float | None:
    """Nach Temperaturhub gewichteter Median; None, solange es zu wenige Messungen sind.

    Gewichtet, weil eine unbemerkte kleine Zapfung einen kurzen Lauf stark, einen
    langen kaum verfälscht. Messungen zu einem anderen Speichervolumen (Modell in den
    Optionen geändert) zählen nicht.
    """
    values = sorted(
        (s["factor"], s["to"] - s["from"]) for s in samples if s["volume"] == volume_l
    )
    if len(values) < MIN_SAMPLES:
        return None
    half = sum(weight for _, weight in values) / 2
    reached = 0.0
    for factor, weight in values:
        reached += weight
        if reached >= half:
            return round(factor, 2)
    return None
