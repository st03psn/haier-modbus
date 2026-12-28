"""Kalender-ausgerichtete Energie-/COP-Akkumulation (utility_meter-Logik intern).

Löst das Problem unterschiedlicher Reset-Fenster von Strom- und Wärmeregister:
Beide Größen werden in HA-kontrollierte Monats- und Jahres-Eimer akkumuliert,
die gemeinsam zum Kalenderwechsel zurücksetzen. Quell-Resets (ein Register
springt zwischendurch auf 0) werden – wie bei ``utility_meter`` – über positive
Deltas abgefangen, sodass Zähler/Wärmemenge nicht mehr auseinanderlaufen.

Zusätzlich werden monotone Gesamt-Totale geführt; diese eignen sich als
``total_increasing``-Energiesensoren fürs Energie-Dashboard (Verbrauchs-/
Erzeugungskurven mit automatischer Tages-/Monats-/Jahres-Aufschlüsselung).
"""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
import homeassistant.util.dt as dt_util

from .const import DOMAIN
from .heat_factor import KEEP_SAMPLES

STORE_VERSION = 1
# Erhöhen, um bestehende Installationen einmalig neu zu seeden (Logikwechsel).
SEED_VERSION = 6

# Ein Rückschritt der Quelle gilt erst als echter Zähler-Reset, wenn der Wert
# deutlich (> 10 %) eingebrochen ist – wie HA es intern für ``total_increasing``
# handhabt. Kleinere Rückschritte (Rundung, Wiederkehr aus „unavailable",
# Mess-Jitter) sind KEIN Reset und dürfen nicht den vollen Absolutwert als
# Verbrauch einschleusen.
_RESET_FACTOR = 0.9


def _delta(prev: float | None, cur: float | None) -> float:
    """Positives Delta zweier kumulativer Messwerte.

    Quell-Reset (Register springt gegen 0) -> ``cur`` als neuer Verbrauch, wie
    bei ``utility_meter``. Ein *kleiner* Rückschritt ist dagegen nur Jitter
    (z. B. eine gerundete Wiederkehr aus ``unavailable``: 547.315837 -> 547.315)
    und wird als 0 verworfen – sonst würde der gesamte Zählerstand fälschlich
    als Verbrauch eingerechnet und COP/Energie verfälscht.
    """
    if prev is None or cur is None:
        return 0.0
    if cur < prev:
        if cur < prev * _RESET_FACTOR:  # echter Reset (Einbruch > 10 %)
            return max(cur, 0.0)
        return 0.0  # bloßes Zittern -> keine (negative) Bewegung zählen
    return cur - prev


def state_float(hass: HomeAssistant, entity_id: str | None) -> float | None:
    """Zustand einer Entität als float, sonst None."""
    if not entity_id:
        return None
    state = hass.states.get(entity_id)
    if state is None or state.state in ("unknown", "unavailable", "", None):
        return None
    try:
        return float(state.state)
    except (ValueError, TypeError):
        return None


def _empty() -> dict:
    return {
        "prev_heat": None,
        "prev_elec": None,
        "total_heat": 0.0,
        "total_elec": 0.0,
        "totals_seeded_heat": False,
        "totals_seeded_elec": False,
        "month_key": None,
        "year_key": None,
        "month_heat": 0.0,
        "month_elec": 0.0,
        "year_heat": 0.0,
        "year_elec": 0.0,
        "seeded": False,
        "seed_ref": None,
        "started_at": None,   # ISO-Datum der ersten Akkumulation ("seit …")
        "history": {},
        "history_month": {},
        "factor_samples": [],
    }


async def consumption_since(
    hass: HomeAssistant, stat_ids: list[str], start, end
) -> float | None:
    """Verbrauch/Erzeugung im Fenster [start, end] aus der Langzeitstatistik.

    Eine Quelle (oder Summe mehrerer), reset-bereinigt über die ``sum``.
    Für den „COP seit Bezugsdatum" – kein Alignment nötig, fester Start.
    """
    ids = [s for s in stat_ids if s]
    if not ids:
        return None
    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.statistics import (
            statistics_during_period,
        )

        stats = await get_instance(hass).async_add_executor_job(
            statistics_during_period,
            hass,
            start,
            end,
            set(ids),
            "hour",
            None,
            {"sum"},
        )
    except Exception:  # noqa: BLE001
        return None

    total = 0.0
    for sid in ids:
        rows = stats.get(sid)
        if not rows:
            return None
        first = rows[0].get("sum")
        last = rows[-1].get("sum")
        if first is None or last is None:
            return None
        total += last - first
    return total


class EnergyAccumulator:
    """Akkumuliert Wärme/Strom in Monats-, Jahres- und Gesamt-Eimer."""

    def __init__(self, hass: HomeAssistant, entry_id: str, store_factory=Store) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._store_factory = store_factory
        self._store: Store | None = None       # lazy (T2): kein HA-Storage-Stub im Ctor nötig
        self._data: dict | None = None
        self._dirty = False
        # #27: Wärme aus dem Geräteregister wird ROH gespeichert und erst beim Auslesen
        # korrigiert – so gilt ein genauerer Faktor auch rückwirkend für Monat und Jahr.
        # Einzige Ausnahme ist ``total_heat`` (total_increasing), s. ``update``.
        self.register_factor: float = 1.0
        self.heat_from_register: bool = False

    @property
    def heat_factor(self) -> float:
        """Faktor für die aktuelle Quelle; ein externer Wärmezähler misst echt."""
        return self.register_factor if self.heat_from_register else 1.0

    @property
    def loaded(self) -> bool:
        return self._data is not None

    @property
    def needs_seed(self) -> bool:
        """True, solange die Monats-/Jahres-Eimer (für die aktuelle Logik) ungeseedet sind."""
        return (self._data or {}).get("seed_version") != SEED_VERSION

    @property
    def seed_ref(self) -> str | None:
        """Signatur des zuletzt verwendeten Bezugsdatums (für Re-Seed bei Änderung)."""
        return (self._data or {}).get("seed_ref")

    def _ensure_store(self) -> Store:
        if self._store is None:
            self._store = self._store_factory(
                self._hass, STORE_VERSION, f"{DOMAIN}.{self._entry_id}.energy"
            )
        return self._store

    async def async_load(self) -> None:
        self._data = await self._ensure_store().async_load() or _empty()

    def _roll(self, now) -> None:
        d = self._data
        mkey = now.strftime("%Y-%m")
        ykey = now.strftime("%Y")
        if d["month_key"] != mkey:
            # Abgeschlossenen Monat archivieren (vor dem Reset), max. 36 behalten.
            if d["month_key"] is not None and d["month_heat"] > 0 and d["month_elec"] > 0:
                hm = d.setdefault("history_month", {})
                hm[d["month_key"]] = {
                    "heat": round(d["month_heat"], 3),
                    "elec": round(d["month_elec"], 3),
                    "cop": round(d["month_heat"] / d["month_elec"], 2),
                    "register": self.heat_from_register,
                }
                for old in sorted(hm)[:-36]:
                    del hm[old]
            d["month_key"] = mkey
            d["month_heat"] = 0.0
            d["month_elec"] = 0.0
        if d["year_key"] != ykey:
            # Abgeschlossenes Jahr archivieren (vor dem Reset), sofern sinnvoll.
            if d["year_key"] is not None and d["year_heat"] > 0 and d["year_elec"] > 0:
                d.setdefault("history", {})[d["year_key"]] = {
                    "heat": round(d["year_heat"], 3),
                    "elec": round(d["year_elec"], 3),
                    "cop": round(d["year_heat"] / d["year_elec"], 2),
                    "register": self.heat_from_register,
                }
            d["year_key"] = ykey
            d["year_heat"] = 0.0
            d["year_elec"] = 0.0

    def update(self, heat: float | None, elec: float | None) -> None:
        if self._data is None:
            self._data = _empty()
        d = self._data
        now = dt_util.now()
        self._roll(now)
        # Startdatum einmalig festhalten ("seit Inbetriebnahme").
        if not d.get("started_at"):
            d["started_at"] = now.isoformat()
        # Totale starten bei 0 und wachsen rein über positive Deltas – kein
        # Baseline-Seed (das erzeugte sonst einen einmaligen Statistik-Sprung).
        if heat is not None:
            dh = _delta(d["prev_heat"], heat)
            d["prev_heat"] = heat
            d["month_heat"] += dh
            d["year_heat"] += dh
            # Nur der Zuwachs wird korrigiert: den Stand selbst umzurechnen sähe für den
            # Recorder wie ein Zähler-Reset aus.
            d["total_heat"] += dh * self.heat_factor
        if elec is not None:
            de = _delta(d["prev_elec"], elec)
            d["prev_elec"] = elec
            d["month_elec"] += de
            d["year_elec"] += de
            d["total_elec"] += de
        self._dirty = True

    async def async_seed(
        self,
        month_heat: float,
        month_elec: float,
        year_heat: float,
        year_elec: float,
        total_heat: float,
        total_elec: float,
        seed_ref: str | None = None,
    ) -> bool:
        """Monats-/Jahres-/Gesamt-Eimer mit vorberechneten Werten vorbefüllen.

        Ob (re-)geseedet wird, entscheidet der Aufrufer (Versions- bzw.
        Bezugsdatum-Wechsel). ``seed_ref`` ist die Signatur des verwendeten
        Bezugsdatums und wird gespeichert, damit eine spätere Änderung erkannt
        und neu geseedet werden kann. Danach übernimmt die Delta-Akkumulation.

        Die Gesamt-Totale werden nur beim ALLERERSTEN Seed gesetzt (#3). Sie sind
        als ``total_increasing`` angemeldet; ein erneutes Überschreiben bei einem
        Re-Seed (neue ``SEED_VERSION`` oder geändertes COP-Bezugsdatum) ließ sie
        springen – ein Rückgang gilt dem Recorder als Zähler-Reset, ein Anstieg als
        Verbrauch. Beides erzeugt einen einmaligen Ausreißer in der Langzeitstatistik.
        """
        if self._data is None:
            await self.async_load()

        now = dt_util.now()
        d = self._data
        d["month_key"] = now.strftime("%Y-%m")
        d["year_key"] = now.strftime("%Y")
        d["month_heat"], d["month_elec"] = max(month_heat, 0.0), max(month_elec, 0.0)
        d["year_heat"], d["year_elec"] = max(year_heat, 0.0), max(year_elec, 0.0)
        # Gesamt-Werte = „seit erstem Wärmewert" (vergleichbar mit der Wärme),
        # nicht der Lebenswert der Quelle. prev zurücksetzen -> sauberes
        # Re-Baselining; der erste Folgezyklus zählt mit Delta 0 weiter.
        # Als bereits geseedet gilt auch ein Bestand, der vor Einführung der
        # Merker schon Totale > 0 aufgebaut hat.
        if not (d.get("totals_seeded_heat") or d.get("total_heat", 0.0) > 0):
            d["total_heat"] = max(total_heat, 0.0)
        if not (d.get("totals_seeded_elec") or d.get("total_elec", 0.0) > 0):
            d["total_elec"] = max(total_elec, 0.0)
        d["totals_seeded_heat"] = True
        d["totals_seeded_elec"] = True
        d["prev_heat"] = None
        d["prev_elec"] = None
        d["seeded"] = True
        d["seed_version"] = SEED_VERSION
        d["seed_ref"] = seed_ref
        self._dirty = True
        await self.async_save()
        return True

    async def async_save(self) -> None:
        if self._data is not None and self._dirty:
            await self._ensure_store().async_save(self._data)
            self._dirty = False

    # --- Zugriff für Sensoren -------------------------------------------------
    def _g(self, key: str) -> float:
        return (self._data or {}).get(key, 0.0)

    def value(self, key: str) -> float:
        """Akkumulierter kWh-Wert, z. B. 'total_heat', 'month_elec', 'year_heat'."""
        return round(self._g(key), 3)

    def started_at(self) -> str | None:
        """ISO-Datum, seit dem akkumuliert wird ('seit Inbetriebnahme')."""
        return (self._data or {}).get("started_at")

    def cop(self, period: str) -> float | None:
        """period: 'month' | 'year' (JAZ). None bei unplausiblen Werten."""
        h = self._g(f"{period}_heat") * self.heat_factor
        e = self._g(f"{period}_elec")
        if not h or not e:
            return None
        ratio = h / e
        # Sanity: physikalisch unmögliche COP (Seeding-/Daten-Edgecases) ausblenden.
        if ratio <= 0 or ratio > 20:
            return None
        return round(ratio, 2)

    def heat(self, period: str) -> float:
        """Erzeugte Wärme (kWh) in 'month' | 'year', korrigiert."""
        return round(self._g(f"{period}_heat") * self.heat_factor, 3)

    def add_factor_sample(self, sample: dict) -> None:
        if self._data is None:
            return
        samples = [*self.factor_samples(), sample]
        self._data["factor_samples"] = samples[-KEEP_SAMPLES:]
        self._dirty = True

    def factor_samples(self) -> list[dict]:
        return list((self._data or {}).get("factor_samples") or [])

    def _corrected(self, archive: dict) -> dict:
        """Archivierte Perioden mit korrigierter Wärme.

        Einträge vor v2.4.0 tragen keine Herkunft – für sie gilt die aktuelle Quelle.
        """
        out = {}
        for key, rec in archive.items():
            rec = dict(rec)
            if rec.pop("register", self.heat_from_register) and rec.get("elec"):
                rec["heat"] = round(rec["heat"] * self.register_factor, 3)
                rec["cop"] = round(rec["heat"] / rec["elec"], 2)
            out[key] = rec
        return out

    def history(self) -> dict:
        """Abgeschlossene Jahre: {'2026': {'heat','elec','cop'}, ...}."""
        return self._corrected((self._data or {}).get("history", {}))

    def month_history(self) -> dict:
        """Abgeschlossene Monate: {'2026-06': {'heat','elec','cop'}, ...}."""
        return self._corrected((self._data or {}).get("history_month", {}))

    def previous_year_cop(self) -> float | None:
        """JAZ des zuletzt abgeschlossenen Jahres."""
        hist = self.history()
        if not hist:
            return None
        return hist[max(hist)].get("cop")  # max key = jüngstes Jahr (YYYY)
