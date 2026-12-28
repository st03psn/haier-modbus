"""Wärmekorrektur (#27): Faktor aus echten Verläufen, Anwendung auf COP und Zähler."""

import asyncio
import importlib
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import test_tagesziel as sim  # registriert die HA-Stubs und das Paket ``haier_sim``

C = sim.C
hf = importlib.import_module("haier_sim.heat_factor")
energy = importlib.import_module("haier_sim.energy")


class _Base:
    """Ersatz für DataUpdateCoordinator (ein MagicMock taugt nicht als Basisklasse)."""

    def __class_getitem__(cls, item):
        return cls


importlib.import_module("homeassistant.helpers.update_coordinator").DataUpdateCoordinator = _Base
coordinator = importlib.import_module("haier_sim.coordinator")

T0 = datetime(2026, 12, 1, 18, 0)

# Echter Lauf ohne Zapfung (HP200M7-F9, Wasserzähler stand): Minute, neuer Wert.
TOP = [(0, 49), (18.1, 50), (31.2, 51), (41.7, 52), (54.2, 53), (65.7, 54), (77.7, 55),
       (86.7, 56), (93.8, 57), (102.3, 58), (114.8, 59), (135.8, 60), (150.3, 61),
       (163.8, 62), (178.3, 63), (192.8, 64), (206.3, 65)]
BOTTOM = [(0, 49), (22.1, 50), (33.7, 51), (46.2, 52), (58.7, 53), (70.2, 54), (82.2, 55),
          (93.8, 56), (95.8, 57), (106.3, 58), (118.8, 59), (139.8, 60), (154.8, 61),
          (167.8, 62), (182.3, 63), (196.8, 64), (210.3, 65)]
REGISTER = [(0, 1099), (8.1, 1100), (38.2, 1101), (68.2, 1102), (98.8, 1103), (128.8, 1104),
            (158.8, 1105), (188.8, 1106), (208.7, 1107)]
END = 211


def at(series, minute):
    return [value for start, value in series if start <= minute][-1]


def replay_all(learner, *, volume=194, bottom=BOTTOM, heater=False, skip=()):
    """Lauf im 30-s-Takt abspielen; liefert alle Messungen."""
    results = []
    for step in range((END + 2) * 2):
        minute = step / 2
        if any(a <= minute < b for a, b in skip):
            continue
        results.append(learner.update(
            T0 + timedelta(minutes=minute), running=minute < END, heater=heater,
            top=at(TOP, minute), bottom=at(bottom, minute),
            register_kwh=at(REGISTER, minute), volume_l=volume,
        ))
    return [r for r in results if r]


def replay(learner, **kwargs):
    """Wie ``replay_all``, erwartet höchstens eine Messung."""
    results = replay_all(learner, **kwargs)
    assert len(results) <= 1, results
    return results[0] if results else None


def sample(factor, rise=10, volume=194):
    return {"factor": factor, "from": 50, "to": 50 + rise, "volume": volume}


class Learner(unittest.TestCase):
    def test_echter_lauf(self):
        m = replay(hf.HeatFactorLearner())
        self.assertAlmostEqual(m["factor"], 0.55, delta=0.03)
        self.assertAlmostEqual(m["heat_kw"], 1.15, delta=0.05)

    def test_zapfung_im_lauf_verworfen(self):
        # Unten fällt spät im Lauf: der Rest ist zu kurz, der Anfang zählt nicht.
        bottom = [p for p in BOTTOM if p[0] < 170] + [(170, 61), (190, 62), (205, 63)]
        self.assertIsNone(replay(hf.HeatFactorLearner(), bottom=bottom))

    def test_grosse_zapfung_auf_einen_schlag_verworfen(self):
        # Unten fällt sofort um mehr als die erlaubte Fühler-Differenz.
        bottom = [p for p in BOTTOM if p[0] < 170] + [(170, 40)]
        self.assertIsNone(replay(hf.HeatFactorLearner(), bottom=bottom))

    def test_kalter_speicher_unten_zaehlt_nicht(self):
        cold = [(m, v - 6) for m, v in BOTTOM]
        self.assertIsNone(replay(hf.HeatFactorLearner(), bottom=cold))

    def test_heizstab_und_unbekanntes_volumen(self):
        self.assertIsNone(replay(hf.HeatFactorLearner(), heater=True))
        self.assertIsNone(replay(hf.HeatFactorLearner(), volume=None))

    def test_modbus_luecke_trennt_den_lauf(self):
        # Zwei getrennte Messungen statt einer über die Lücke hinweg. Kurze Abschnitte
        # streuen stärker (1-kWh-Sprünge) – deshalb die Gewichtung nach Temperaturhub.
        parts = replay_all(hf.HeatFactorLearner(), skip=[(100, 110)])
        self.assertEqual(len(parts), 2)
        for m in parts:
            self.assertAlmostEqual(m["factor"], 0.55, delta=0.15)
            self.assertLess(m["to"] - m["from"], 9)

    def test_jahreswechsel_register_springt_zurueck(self):
        learner = hf.HeatFactorLearner()
        for i, reg in enumerate((1107, 1108, 1109, 0, 1)):
            r = learner.update(T0 + timedelta(minutes=i), running=True, heater=False,
                               top=50 + i, bottom=50 + i, register_kwh=reg, volume_l=194)
            self.assertIsNone(r)

    def test_gewichteter_median(self):
        self.assertIsNone(hf.learned_factor([sample(0.5), sample(0.6)], 194))
        # Drei kurze, durch Zapfung gedrückte Läufe überstimmen zwei lange nicht.
        runs = [sample(0.45, 4), sample(0.46, 4), sample(0.47, 4), sample(0.55, 15), sample(0.56, 15)]
        self.assertEqual(hf.learned_factor(runs, 194), 0.55)
        self.assertIsNone(hf.learned_factor(runs, 250))   # anderes Modell


class Energy(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 10, 12, 0)
        energy.dt_util.now = lambda: self.now
        self.e = energy.EnergyAccumulator(MagicMock(), "x", MagicMock())
        self.e._data = {**energy._empty(), "month_key": "2026-12", "year_key": "2026",
                        "prev_heat": 1100.0, "prev_elec": 500.0,
                        "month_heat": 100.0, "month_elec": 25.0,
                        "year_heat": 1100.0, "year_elec": 260.0, "total_heat": 1100.0,
                        "history_month": {"2026-11": {"heat": 184, "elec": 40.0, "cop": 4.6}}}
        self.e.register_factor, self.e.heat_from_register = 0.6, True

    def test_cop_auch_rueckwirkend(self):
        self.assertEqual(self.e.cop("month"), 2.4)
        self.assertEqual(self.e.heat("month"), 60.0)
        self.assertEqual(self.e.month_history()["2026-11"], {"heat": 110.4, "elec": 40.0, "cop": 2.76})
        # Archiv bleibt roh, mehrfaches Auslesen korrigiert nicht doppelt.
        self.assertEqual(self.e.month_history()["2026-11"]["cop"], 2.76)

    def test_gesamtzaehler_springt_nicht(self):
        self.e.update(1110.0, 505.0)
        self.assertEqual(self.e.value("total_heat"), 1106.0)
        self.assertEqual(self.e.value("month_heat"), 110.0)
        self.e.register_factor = 0.5   # neuer Faktor: Stand bleibt, nie rückwärts
        self.e.update(1110.0, 505.0)
        self.assertEqual(self.e.value("total_heat"), 1106.0)

    def test_externer_zaehler_unveraendert(self):
        self.e.heat_from_register = False
        self.assertEqual(self.e.cop("month"), 4.0)
        self.assertEqual(self.e.month_history()["2026-11"]["cop"], 4.6)
        self.e.update(1110.0, 505.0)
        self.assertEqual(self.e.value("total_heat"), 1110.0)

    def test_archiv_merkt_sich_die_quelle(self):
        self.now = datetime(2027, 1, 1, 0, 1)
        self.e.update(1100.0, 500.0)
        self.assertEqual(self.e.previous_year_cop(), 2.54)
        self.e.heat_from_register = False   # später externer Zähler: Altjahr bleibt korrigiert
        self.assertEqual(self.e.previous_year_cop(), 2.54)
        self.assertEqual(self.e.month_history()["2026-12"]["cop"], 2.4)
        self.assertNotIn("register", self.e.history()["2026"])


class Wiring(unittest.TestCase):
    """Coordinator: Poll -> Messung -> wirksamer Faktor."""

    def setUp(self):
        self.now = T0
        energy.dt_util.now = lambda: self.now
        energy.dt_util.utcnow = lambda: self.now
        self.co = object.__new__(coordinator.HaierModbusCoordinator)
        self.co.hass = MagicMock()
        self.co.entry = MagicMock(options={}, data={C.CONF_MODEL: "hp200m7_f9"})
        self.co.energy = energy.EnergyAccumulator(MagicMock(), "x", MagicMock())
        self.co.energy._data = energy._empty()
        self.co._heat_learner = hf.HeatFactorLearner()
        self.co._heat_learn_failed = False
        self.co._last_save = datetime(2100, 1, 1)

    def run_days(self, days):
        async def go():
            for day in range(days):
                for step in range((END + 2) * 2):
                    minute = step / 2
                    self.now = T0 + timedelta(days=day, minutes=minute)
                    await self.co._accumulate_energy({
                        C.REG_STATUS: C.STATUS_HEATPUMP if minute < END else 0,
                        C.REG_TANK_TOP: at(TOP, minute), C.REG_TANK_BOTTOM: at(BOTTOM, minute),
                        C.REG_HEAT_YEAR: at(REGISTER, minute) + 8 * day,
                    })
        asyncio.run(go())

    def test_ab_drei_messungen_ermittelt(self):
        self.run_days(2)
        self.assertEqual(self.co.energy.heat_factor, C.DEFAULT_COP_HEAT_FACTOR)
        self.run_days(1)
        self.assertEqual(len(self.co.energy.factor_samples()), 3)
        self.assertAlmostEqual(self.co.energy.heat_factor, 0.55, delta=0.03)

    def test_ermittlung_abgeschaltet(self):
        self.co.entry.options = {C.CONF_COP_HEAT_FACTOR_AUTO: False, C.CONF_COP_HEAT_FACTOR: 0.7}
        self.run_days(3)
        self.assertEqual(self.co.energy.heat_factor, 0.7)

    def test_fehler_in_der_ermittlung_stoppt_den_poll_nicht(self):
        # Danach laufen im selben Poll PV-Regelung und Notheizung.
        self.co._heat_learner = MagicMock()
        self.co._heat_learner.update.side_effect = ValueError("kaputt")
        with self.assertLogs(coordinator._LOGGER, "ERROR") as log:
            self.run_days(1)
        self.assertEqual(len(log.records), 1)   # nicht je Poll
        self.assertEqual(self.co.energy.heat_factor, C.DEFAULT_COP_HEAT_FACTOR)

    def test_misst_in_utc(self):
        # Ortszeit springt bei der Zeitumstellung um eine Stunde.
        self.co._heat_learner = MagicMock()
        self.co._heat_learner.update.return_value = None
        utc = datetime(2027, 3, 28, 1, 0)
        energy.dt_util.utcnow = lambda: utc
        self.co._learn_heat_factor({}, 1.0)
        self.assertEqual(self.co._heat_learner.update.call_args.args[0], utc)

    def test_modell_ohne_volumen(self):
        self.co.entry.options = {C.CONF_MODEL: "other"}
        self.run_days(3)
        self.assertEqual(self.co.energy.factor_samples(), [])
        self.assertEqual(self.co.energy.heat_factor, C.DEFAULT_COP_HEAT_FACTOR)


if __name__ == "__main__":
    unittest.main()
