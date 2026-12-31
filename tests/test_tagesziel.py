"""Simulation der echten Regelung (``pv.py``/``emergency.py``) ohne Home Assistant.

HA-Module sind gestubbt, das Gerät ist ein einfaches Zwei-Zonen-Modell mit dem
gemessenen Verhalten (Dez. 2026, s. docs/geraete-grenzen.md): ECO startet ab 10 Uhr bei
oben ≤ Soll − 5 K, AUTO zu jeder Zeit und nach 3,5 min, Zurückschalten auf ECO stoppt den Lauf.

Aufruf: ``python -m unittest discover tests``
"""

import asyncio
import importlib
import importlib.util
import sys
import types
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

SRC = Path(__file__).resolve().parent.parent / "custom_components" / "haier_modbus"


class _Stub(types.ModuleType):
    __path__ = []

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return MagicMock()


_STUBBED = {"homeassistant", "voluptuous"}
if importlib.util.find_spec("pymodbus") is None:   # sonst echt, für test_modbus_client
    _STUBBED.add("pymodbus")


class _Finder:
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in _STUBBED:
            return importlib.util.spec_from_loader(name, self)
        return None

    def create_module(self, spec):
        return _Stub(spec.name)

    def exec_module(self, module):
        pass


sys.meta_path.insert(0, _Finder())
_dt = importlib.import_module("homeassistant.util.dt")
_dt.parse_date = date.fromisoformat
_dt.parse_datetime = datetime.fromisoformat
_dt.as_local = lambda value: value
_pkg = types.ModuleType("haier_sim")
_pkg.__path__ = [str(SRC)]
sys.modules["haier_sim"] = _pkg
pv = importlib.import_module("haier_sim.pv")
emergency = importlib.import_module("haier_sim.emergency")
legionella = importlib.import_module("haier_sim.legionella")
visit = importlib.import_module("haier_sim.visit")
C = importlib.import_module("haier_sim.const")


class _State:
    def __init__(self, value, unit):
        self.state = str(value)
        self.attributes = {"unit_of_measurement": unit}


class Sim:
    """Ein Tag (oder mehrere) mit echter Regelung und Gerätemodell, Poll alle 30 s."""

    def __init__(self, top=52.0, bottom=36.0, surplus=0, charge=0, soc=90, start="09:00",
                 draws=(), eco_start=True, compressor=True, auto_by_mean=False, **options):
        self.opts = {
            C.CONF_PV_MODE: C.PV_MODE_COORDINATOR,
            C.CONF_PV_SENSOR: "s", C.CONF_PV_BATTERY_SENSOR: "b",
            C.CONF_PV_BATTERY_SOC_SENSOR: "soc", C.CONF_PV_BATTERY_SOC_LIMIT: 95,
            C.CONF_PV_COLDSTART: 350, C.CONF_PV_COLDSTART_DELTA: 5,
            C.CONF_PV_GOAL_ENABLED: True, C.CONF_EMERGENCY_ENABLED: True,
            C.CONF_EMERGENCY_RECOVER: 50,
            C.CONF_EMERGENCY_SENSOR: C.EMERGENCY_SENSOR_TOP, C.CONF_EMERGENCY_CRITICAL: 40,
        }
        self.opts.update(options)
        fn = lambda v: v if callable(v) else (lambda h: v)
        self.surplus, self.charge, self.soc = fn(surplus), fn(charge), fn(soc)
        self.top, self.bottom = top, bottom
        self.draws = [(self._at(t), k) for t, k in draws]
        self.eco_start, self.compressor = eco_start, compressor
        self.auto_by_mean = auto_by_mean   # AUTO startet nach Reg 7 statt Tank oben (ungeklärt)
        self.now = self._at(start)
        self.on, self._want_since, self.last_mode = False, None, C.MODE_ECO
        self.reg = {C.REG_SET_TEMP: 50, C.REG_MODE: C.MODE_ECO, C.REG_FUNCTION: 1}
        self.fail_writes = 0
        self.runs, self.writes, self.states_seen = [], [], []
        self.stores = {}
        self.co = MagicMock()
        self.co.entry.options = self.opts
        self.co.entry.entry_id = "x"
        self.co.write_value = self._write
        self.co.set_options = self.opts.update
        self.hass = MagicMock()
        self.hass.states.get = self._state
        self.hass.config.language = "de"
        self.hass.services.async_call = AsyncMock()
        self.extra_k = 0.0   # laufende Entnahme in K/h
        self.restart()

    @staticmethod
    def _at(text, day=28):
        h, m = map(int, text.split(":"))
        return datetime(2026, 12, day, h, m)

    def _state(self, eid):
        h = self.now.hour + self.now.minute / 60
        known = {"s": (self.surplus, "W"), "b": (self.charge, "W"), "soc": (self.soc, "%")}
        if eid not in known:
            return None
        fn, unit = known[eid]
        value = fn(h)
        return _State("unavailable" if value is None else value, unit)

    async def _write(self, reg, value):
        if self.fail_writes:
            self.fail_writes -= 1
            return False
        self.reg[reg] = value
        self.writes.append((self.now.strftime("%H:%M"), reg, value))
        return True

    def restart(self):
        """HA-Neustart: neue Controller, nur der Store bleibt."""
        stores = self.stores

        class Store:
            def __init__(self, hass, version, key):
                self.key = key

            async def async_load(self):
                return stores.get(self.key)

            async def async_save(self, data):
                stores[self.key] = dict(data)

        self.pv = pv.PvController(self.hass, Store)
        self.em = emergency.EmergencyController(self.hass, Store)
        self.leg = legionella.LegionellaController(self.hass, Store)
        self.visit = visit.VisitController(self.hass, Store)
        self.co.pv, self.co.emergency = self.pv, self.em
        self.co.legionella, self.co.visit = self.leg, self.visit

    @property
    def water(self):
        return (self.top + self.bottom) / 2

    def _device(self):
        """Verdichter: Startbedingung muss 3,5 min anliegen, dann läuft er an."""
        mode, setp = self.reg[C.REG_MODE], self.reg[C.REG_SET_TEMP]
        h = self.now.hour
        if self.on:
            if (int(self.water) >= setp
                    or (mode == C.MODE_ECO and self.last_mode == C.MODE_AUTO)):
                self.on = False
                self.runs[-1]["end"], self.runs[-1]["water"] = self.now, self.water
        else:
            sensed = self.water if self.auto_by_mean and mode == C.MODE_AUTO else self.top
            want = int(sensed) <= setp - 5 and (
                mode == C.MODE_AUTO or (self.eco_start and 10 <= h < 18))
            if not want or not self.compressor:
                self._want_since = None
            elif self._want_since is None:
                self._want_since = self.now
            elif (self.now - self._want_since).total_seconds() >= 210:
                self.on, self._want_since = True, None
                self.runs.append({"start": self.now, "mode": mode, "end": None, "water": None})
        self.last_mode = mode

    def _heat(self, minutes):
        k = 3.0 * minutes / 60 if self.on else -0.1 * minutes / 60
        if self.on and self.reg[C.REG_FUNCTION] & C.BIT_BOOST:
            k += 6.0 * minutes / 60   # Heizstab 1500 W an rund 200 l
        k -= self.extra_k * minutes / 60
        if self.on and k > 0 and self.bottom < self.top:
            self.bottom += 2 * k
        else:
            self.top += k
            self.bottom += k
        for i, (t, kelvin) in enumerate(self.draws):
            if self.now >= t:
                self.top -= 0.4 * kelvin
                self.bottom -= 1.6 * kelvin
                del self.draws[i]
                break

    def run(self, until, day=28):
        end = self._at(until, day)

        async def go():
            while self.now < end:
                self._device()
                self.reg.update({
                    C.REG_WATER_TEMP: int(self.water), C.REG_TANK_TOP: int(self.top),
                    C.REG_TANK_BOTTOM: int(self.bottom),
                    C.REG_STATUS: C.STATUS_HEATPUMP if self.on else 0,
                })
                regs = dict(self.reg)
                await self.leg.async_evaluate(self.co, regs, self.now)
                await self.visit.async_evaluate(self.co, regs, self.now)
                await self.pv.async_evaluate(self.co, regs, self.now)
                await self.em.async_evaluate(self.co, regs)
                state = self.pv.status["state"]
                if not self.states_seen or self.states_seen[-1] != state:
                    self.states_seen.append(state)
                self._heat(0.5)
                self.now += timedelta(seconds=30)

        asyncio.run(go())
        return self


class Tagesziel(unittest.TestCase):
    def assertTime(self, moment, lo, hi):
        self.assertTrue(lo <= moment.strftime("%H:%M") <= hi, moment)

    def test_01_akku_laedt_pv_start_ohne_abbruch(self):
        """28.12.: Überschuss steckt im Akku, bricht mittags weg."""
        pv_w = lambda h: 1000 if 10 <= h < 11 else 0
        s = Sim(surplus=pv_w, charge=pv_w, soc=88).run("17:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "10:05", "10:15")
        self.assertGreaterEqual(s.runs[0]["water"], 50)
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))

    def test_02_selbststart_erfuellt_ziel(self):
        s = Sim(top=44, bottom=42).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertEqual(s.runs[0]["mode"], C.MODE_ECO)
        self.assertTime(s.runs[0]["start"], "10:00", "10:05")
        self.assertEqual(s.writes, [])
        self.assertTrue(s.pv.status["goal_reached"])

    def test_03_oben_warm_unten_kalt_start_zur_frist(self):
        s = Sim(top=52, bottom=36).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "12:15", "12:45")
        self.assertTime(s.runs[0]["end"], "14:00", "15:10")
        self.assertGreaterEqual(s.runs[0]["water"], 50)
        self.assertIn("goal_open", s.states_seen)
        self.assertIn("goal_heat", s.states_seen)

    def test_04_selbststart_angehoben_pv_faellt_weg(self):
        s = Sim(top=44, bottom=42, soc=100, surplus=lambda h: 800 if h < 11 else 0).run("17:00")
        self.assertIn(65, [v for _, r, v in s.writes if r == C.REG_SET_TEMP])
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)

    def test_05_nach_ziel_akku_vorrang(self):
        s = Sim(surplus=1500, charge=1500, soc=88).run("16:00")
        self.assertLess(s.runs[0]["water"], 51.5)

    def test_06_nach_ziel_voller_akku_weiter(self):
        s = Sim(surplus=1500, charge=0, soc=100).run("17:30")
        self.assertGreater(s.water, 60)

    def test_07_neustart_mitten_im_lauf(self):
        s = Sim().run("13:15")
        self.assertTrue(s.on)
        s.restart()
        s.run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)

    def test_08_neustart_nach_ziel_kein_zweiter_start(self):
        s = Sim(top=44, bottom=42).run("13:30")
        s.restart()
        s.bottom -= 8   # Entnahme, oben bleibt warm
        s.run("17:59")
        self.assertEqual(len(s.runs), 1)

    def test_09_pv_sensor_fehlt(self):
        s = Sim(surplus=None, charge=None, soc=None).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)

    def test_10_eingriff_von_hand(self):
        s = Sim().run("11:00")
        s.reg[C.REG_SET_TEMP] = 47
        s.run("18:00")
        self.assertEqual(s.reg[C.REG_SET_TEMP], 47)
        self.assertEqual(s.runs, [])
        self.assertEqual(s.pv.status["state"], "manual")

    def test_11_eingriff_waehrend_lauf(self):
        s = Sim().run("13:15")
        s.reg[C.REG_SET_TEMP] = 55
        s.run("14:00")
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (55, C.MODE_AUTO))

    def test_12_vorrang_sperre_nur_pv(self):
        s = Sim(surplus=1500, charge=0, soc=100, **{C.CONF_PV_PRIORITY_LOCK: "lock"})
        old = s.hass.states.get
        s.hass.states.get = lambda e: _State("on", None) if e == "lock" else old(e)
        s.run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "12:15", "12:45")

    def test_13_kurze_entprellung(self):
        s = Sim(**{C.CONF_PV_DEBOUNCE: 1}).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)

    def test_14_schreibfehler_wird_wiederholt(self):
        s = Sim().run("12:00")
        s.fail_writes = 3
        s.run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertEqual(s.pv.status["starts_today"], 1)

    def test_15_frist_vor_morgenzeit(self):
        s = Sim(**{C.CONF_PV_GOAL_DEADLINE: "08:00"}).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "10:00", "10:06")

    def test_16_verdichter_laeuft_nicht_an(self):
        s = Sim(compressor=False).run("14:00")
        ups = [t for t, r, v in s.writes if r == C.REG_SET_TEMP and v == 65]
        self.assertGreaterEqual(len(ups), 2)
        for a, b in zip(ups, ups[1:]):
            self.assertGreaterEqual((s._at(b) - s._at(a)).total_seconds(), 38 * 60)

    def test_17_wassertemperatur_fehlt(self):
        s = Sim()
        s.now = s._at("14:30")
        data = {C.REG_SET_TEMP: 50, C.REG_MODE: C.MODE_ECO, C.REG_FUNCTION: 1, C.REG_STATUS: 0}
        asyncio.run(s.pv.async_evaluate(s.co, data, s.now))
        self.assertEqual(s.writes, [])

    def test_18_knapp_unter_ziel_kein_start(self):
        s = Sim(top=49.9, bottom=49.9, eco_start=False).run("18:00")
        self.assertEqual(s.runs, [])

    def test_19_nach_der_frist_eingeschaltet(self):
        s = Sim(start="16:00").run("19:30")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "16:00", "16:06")

    def test_20_zu_spaet_eingeschaltet(self):
        s = Sim(top=52, bottom=40, start="18:30", eco_start=False).run("22:00")
        self.assertEqual(s.runs, [])
        # Seit v2.8.2: bei 6 K unter dem Ziel wird auch ein verpasstes Ziel noch nachgeholt.
        s = Sim(top=52, bottom=36, start="18:30", eco_start=False).run("22:00")
        self.assertEqual(len(s.runs), 1)

    def test_21_akku_grenze_flattert_nicht(self):
        soc = lambda h: 95 if int(h * 60) % 2 else 94
        s = Sim(top=55, bottom=55, surplus=1500, charge=1500, soc=soc).run("12:00")
        self.assertIn(65, [v for _, r, v in s.writes])
        self.assertEqual(len(s.runs), 1)

    def test_22_funktion_aus_wie_bisher(self):
        s = Sim(**{C.CONF_PV_GOAL_ENABLED: False}).run("18:00")
        self.assertEqual((s.runs, s.writes), ([], []))
        self.assertNotIn("goal_open", s.states_seen)

    def test_23_funktion_aus_aber_abbruchschutz(self):
        pv_w = lambda h: 1000 if 10 <= h < 11 else 0
        s = Sim(surplus=pv_w, soc=100, **{C.CONF_PV_GOAL_ENABLED: False}).run("17:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)

    def _starts(self, s):
        return [(t, v) for t, r, v in s.writes if r == C.REG_SET_TEMP]

    def test_25_oben_kuehl_startet_direkt_mit_normal(self):
        """v2.8.1: oben ≤ 45 °C, Selbststart bleibt aus -> 50/AUTO reicht, nie 65."""
        s = Sim(top=45, bottom=36, eco_start=False).run("18:00")
        self.assertEqual(self._starts(s), [])
        self.assertEqual([r["mode"] for r in s.runs], [C.MODE_AUTO])
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))
        self.assertTrue(s.pv.status["goal_reached"])

    def test_26_oben_ein_grad_waermer_braucht_starthilfe(self):
        s = Sim(top=46.9, bottom=36, eco_start=False).run("18:00")
        auto = [t for t, r, v in s.writes if r == C.REG_MODE and v == C.MODE_AUTO][0]
        self.assertEqual(self._starts(s)[0], (auto, 65))   # sofort, nicht erst nach Leerlauf
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)

    def test_27_direkter_start_mit_ueberschuss_wird_angehoben(self):
        s = Sim(top=45, bottom=36, surplus=1500, soc=100, start="10:00", eco_start=False).run("18:00")
        self.assertEqual(s.pv.status["starts_today"], 1)
        self.assertEqual(self._starts(s)[0][1], 65)
        self.assertGreater(self._starts(s)[0][0], s.runs[0]["start"].strftime("%H:%M"))
        self.assertGreater(s.water, 60)

    def test_28_direkter_start_laeuft_leer_dann_starthilfe(self):
        s = Sim(top=45, bottom=36, eco_start=False, compressor=False).run("14:30")
        first = [t for t, r, v in s.writes if r == C.REG_MODE and v == C.MODE_AUTO][0]
        ups = self._starts(s)
        self.assertEqual(ups[0][1], 65)
        wait = (s._at(ups[0][0]) - s._at(first)).total_seconds()
        self.assertTrue(600 <= wait <= 660, wait)      # sofort nach dem Leerlauf-Schutz
        again = [t for t, v in ups if v == 65][1]      # danach wieder mit Wartezeit
        self.assertGreaterEqual((s._at(again) - s._at(ups[0][0])).total_seconds(), 38 * 60)

    def test_28b_leerlauf_ohne_erhoeht_stufe_wartet(self):
        s = Sim(top=45, bottom=36, eco_start=False, compressor=False,
                **{C.CONF_PV_TEMP_NORMAL: 50}).run("15:00")
        autos = [t for t, r, v in s.writes if r == C.REG_MODE and v == C.MODE_AUTO]
        self.assertGreaterEqual(len(autos), 2)
        for a, b in zip(autos, autos[1:]):
            self.assertGreaterEqual((s._at(b) - s._at(a)).total_seconds(), 38 * 60)

    def test_29_neustart_und_abschalten_im_direkten_lauf(self):
        s = Sim(top=45, bottom=36, eco_start=False).run("13:30")
        self.assertTrue(s.on)
        s.restart()
        s.run("13:40")
        self.assertEqual((s.on, s.reg[C.REG_MODE]), (True, C.MODE_AUTO))
        s.opts[C.CONF_PV_MODE] = C.PV_MODE_OFF
        s.run("13:45")
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))

    def test_30_tank_oben_fehlt_nimmt_starthilfe(self):
        s = Sim(top=45, bottom=36)
        s.now = s._at("14:30")
        data = {C.REG_SET_TEMP: 50, C.REG_MODE: C.MODE_ECO, C.REG_FUNCTION: 1, C.REG_STATUS: 0,
                C.REG_WATER_TEMP: 40}
        asyncio.run(s.pv.async_evaluate(s.co, data, s.now))
        self.assertEqual(s.reg[C.REG_SET_TEMP], 65)

    # --- Nachheizen nach erreichtem Ziel (v2.8.2) ---
    # Oben bleibt über 45 °C, das Gerät startet also nicht von selbst.
    COOL = dict(top=52, bottom=50)

    def test_31_abends_abgekuehlt_heizt_einmal_nach(self):
        s = Sim(draws=[("19:00", 7)], **self.COOL).run("23:59")
        self.assertEqual(len(s.runs), 1)
        self.assertTime(s.runs[0]["start"], "19:03", "19:12")
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))
        self.assertTrue(s.pv.status["goal_reached"])
        self.assertFalse(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_32_ein_grad_zu_warm_heizt_nicht(self):
        s = Sim(draws=[("19:00", 4.5)], **self.COOL).run("23:59")
        self.assertEqual((int(s.water) >= 45, s.runs), (True, []))
        s = Sim(draws=[("19:00", 5.3)], **self.COOL).run("19:30")   # knapp unter 45,0 °C
        self.assertEqual(len(s.runs), 1)

    def test_33_hoechstens_einmal_am_tag(self):
        s = Sim(draws=[("16:00", 7), ("21:30", 7)], **self.COOL).run("23:59")
        self.assertEqual(len(s.runs), 1)

    def test_34_naechster_tag_wieder_moeglich(self):
        s = Sim(draws=[("19:00", 7)], **self.COOL).run("23:59").run("18:30", 29)
        s.draws = [(s._at("19:00", 29), 7)]
        s.run("19:30", 29)
        self.assertEqual(s.runs[0]["start"].day, 28)
        self.assertGreater(s.runs[-1]["start"], s._at("19:00", 29))   # nach dem Tageslauf

    def test_35_vor_der_frist_wartet_auf_sonne(self):
        late = Sim(draws=[("11:00", 7)], **self.COOL).run("18:00")
        self.assertEqual(len(late.runs), 1)
        self.assertGreater(late.runs[0]["start"].strftime("%H:%M"), "12:00")
        sun = Sim(draws=[("11:00", 7)], surplus=lambda h: 600 if h > 11.2 else 0, soc=100,
                  **{C.CONF_PV_COLDSTART_DELTA: 30}, **self.COOL).run("12:00")
        self.assertTime(sun.runs[0]["start"], "11:15", "11:30")
        self.assertEqual(sun.pv.status["goal_reason"], "pv")

    def test_36_lauf_ueber_mitternacht(self):
        s = Sim(draws=[("23:50", 7)], **self.COOL).run("23:59").run("09:00", 29)
        self.assertEqual(len(s.runs), 1)
        self.assertEqual(s.runs[0]["end"].day, 29)
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))

    def test_37_nach_mitternacht_kein_start(self):
        s = Sim(**self.COOL).run("23:59")
        s.draws = [(s._at("00:30", 29), 7)]
        s.run("09:30", 29)
        self.assertEqual(s.runs, [])

    def test_38_neustart_kein_zweites_nachheizen(self):
        s = Sim(draws=[("16:00", 7)], **self.COOL).run("16:30")
        self.assertTrue(s.on)
        self.assertEqual(s.pv.status["goal_reason"], "reserve")
        s.restart()
        s.run("20:00")
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)
        s.restart()
        s.draws = [(s._at("21:00"), 7)]
        s.run("23:59")
        self.assertEqual(len(s.runs), 1)

    def test_39_ohne_tagesziel_wie_bisher(self):
        s = Sim(draws=[("19:00", 7)], **{C.CONF_PV_GOAL_ENABLED: False}, **self.COOL).run("23:59")
        self.assertEqual((s.runs, s.writes), ([], []))

    def test_40_eingriff_von_hand_bleibt(self):
        s = Sim(draws=[("19:00", 7)], **self.COOL).run("18:00")
        s.reg[C.REG_SET_TEMP] = 47
        s.run("23:59")
        self.assertEqual((s.runs, s.reg[C.REG_SET_TEMP]), ([], 47))

    def test_issue_41_wetter_wird_schlechter(self):
        """#41: Normal 50, Erhöht 54, Überschuss fällt bei 48 °C weg -> Lauf ging aus."""
        s = Sim(top=44, bottom=43, soc=100, surplus=lambda h: 1000 if h < 10.5 else 0,
                **{C.CONF_PV_GOAL_ENABLED: False, C.CONF_PV_TEMP_NORMAL: 54}).run("16:00")
        self.assertIn(54, [v for _, r, v in s.writes if r == C.REG_SET_TEMP])
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, C.MODE_ECO))

    def test_24_erhoeht_nicht_ueber_normal(self):
        """Verdrehte Werte: ohne höheren Sollwert startet das Gerät erst bei oben ≤ 45 °C."""
        s = Sim(top=45.5, bottom=42, eco_start=False,
                **{C.CONF_PV_TEMP_NORMAL: 50}).run("18:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)
        self.assertEqual(s.reg[C.REG_MODE], C.MODE_ECO)


class AkkuVorrang(unittest.TestCase):
    """v2.3.1: Vorrang nur bei PV-Ladung und nur über der Normal-Zieltemperatur."""

    OFF = {C.CONF_PV_GOAL_ENABLED: False}

    def test_netzladung_ohne_pv_kein_vorrang(self):
        """28.12.: Notstrom-Reserve lädt nach Sonnenuntergang mit 3,4 kW aus dem Netz."""
        s = Sim(top=55, bottom=55, surplus=0, charge=3400, soc=88, start="16:15", **self.OFF)
        s.run("18:00")
        self.assertEqual(s.states_seen, ["base"])
        self.assertEqual(s.runs, [])

    def test_netzladung_nimmt_pv_nicht_weg(self):
        s = Sim(top=55, bottom=55, surplus=800, charge=3500, soc=88, **self.OFF).run("12:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreater(s.water, 57)

    def test_netzladung_kein_heizstab(self):
        s = Sim(top=55, bottom=55, surplus=2500, charge=3500, soc=88,
                **{**self.OFF, C.CONF_PV_ESCALATION: C.PV_ESC_BOOST}).run("12:00")
        self.assertEqual(len(s.runs), 1)
        self.assertNotIn("boost", s.states_seen)

    def test_pv_ladung_ueber_normal_hat_vorrang(self):
        s = Sim(top=55, bottom=55, surplus=1500, charge=1500, soc=88, **self.OFF).run("12:00")
        self.assertEqual(s.runs, [])
        self.assertEqual(s.pv.status["state"], "priority_battery")

    def test_pv_ladung_unter_normal_ohne_vorrang(self):
        s = Sim(surplus=1000, charge=1000, soc=88, **self.OFF).run("16:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)

    def test_kein_start_fuer_ein_grad(self):
        s = Sim(top=49.9, bottom=49.9, surplus=1500, charge=1500, soc=88, eco_start=False,
                **self.OFF).run("12:00")
        self.assertEqual(s.runs, [])

    def test_grosser_akku_wandlungsverlust_ist_keine_netzladung(self):
        s = Sim(top=55, bottom=55, surplus=9500, charge=10000, soc=88, **self.OFF).run("12:00")
        self.assertEqual(s.runs, [])

    def test_neustart_im_lauf_unter_normal(self):
        """Neustart bei 48 °C: Der Lauf darf nicht am Akku-Vorrang abbrechen."""
        s = Sim(surplus=1000, charge=1000, soc=88, **self.OFF)
        s.run("10:00")
        while s.water < 48:
            s.run((s.now + timedelta(minutes=1)).strftime("%H:%M"))
        self.assertTrue(s.on)
        s.restart()
        s.run("16:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.water, 50)

    def test_messspitzen_sind_keine_netzladung(self):
        """Akku- und PV-Sensor melden versetzt: Spitzen dürfen den Lauf nicht verlängern."""
        spike = lambda h: 2500 if int(h * 120) % 6 == 0 else 1500
        s = Sim(surplus=1500, charge=spike, soc=88).run("16:00")
        self.assertLess(s.runs[0]["water"], 51.5)

    def test_akku_sensor_fehlt(self):
        kalt = Sim(surplus=1000, charge=None, soc=88, **self.OFF).run("12:00")
        self.assertEqual(len(kalt.runs), 1)
        warm = Sim(top=55, bottom=55, surplus=1000, charge=None, soc=88, **self.OFF).run("12:00")
        self.assertEqual(warm.runs, [])
        self.assertEqual(warm.pv.status["state"], "priority_sensor")

    def test_grund_schon_waehrend_des_anlaufs(self):
        s = Sim(start="16:00").run("16:02")
        self.assertFalse(s.on)
        self.assertEqual(s.pv.status["goal_reason"], "deadline")


class Notheizung(unittest.TestCase):
    def test_oben_warm_loest_nicht_aus(self):
        s = Sim(top=44, bottom=33, start="05:00").run("09:30")
        self.assertEqual(s.runs, [])

    def test_oben_an_schwelle_bis_sollwert(self):
        s = Sim(top=40.5, bottom=30, start="05:00").run("12:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 50)
        self.assertEqual(s.reg[C.REG_MODE], C.MODE_ECO)

    def test_vorgabe_wassertemperatur(self):
        s = Sim(top=44, bottom=32, start="05:00",
                **{C.CONF_EMERGENCY_SENSOR: C.EMERGENCY_SENSOR_WATER,
                   C.CONF_EMERGENCY_CRITICAL: 38}).run("06:00")
        self.assertEqual(len(s.runs), 1)

    def test_oben_fehlt_nimmt_wasser(self):
        s = Sim()
        data = {C.REG_SET_TEMP: 50, C.REG_MODE: C.MODE_ECO, C.REG_WATER_TEMP: 39}
        asyncio.run(s.em.async_evaluate(s.co, data))
        self.assertTrue(s.em.active)


if __name__ == "__main__":
    unittest.main()
