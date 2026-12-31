"""Besuchsmodus (``visit.py``) mit der Simulation aus ``test_tagesziel``."""

import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_tagesziel import C, Sim, visit  # noqa: E402

AUTO, ECO, ELEC = C.MODE_AUTO, C.MODE_ECO, C.MODE_ELEC
OFF = {C.CONF_PV_MODE: C.PV_MODE_OFF}


def guests(start="12:00", end="18:00", start_day=28, end_day=30, **options):
    return {C.CONF_VISIT_ENABLED: True,
            C.CONF_VISIT_START: Sim._at(start, start_day).isoformat(),
            C.CONF_VISIT_END: Sim._at(end, end_day).isoformat(), **options}


class Halten(unittest.TestCase):
    def regs(self, s):
        return s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]

    def setpoints(self, s):
        return [v for _, r, v in s.writes if r == C.REG_SET_TEMP]

    def test_ganzer_besuch_und_zurueck_auf_normal(self):
        s = Sim(**guests()).run("11:59")
        self.assertEqual((s.visit.status["state"], s.writes), ("planned", []))
        s.run("12:10")
        self.assertEqual(self.regs(s), (60, AUTO))
        self.assertEqual(s.pv.status["state"], "visit")
        s.run("23:00")
        self.assertNotIn(65, self.setpoints(s))
        self.assertEqual((s.visit.status["state"], self.regs(s)), ("ready", (50, ECO)))
        self.assertEqual(len(s.runs), 1)
        self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)
        s.run("17:59", 30)
        s.run("18:05", 30)
        self.assertEqual(self.regs(s), (50, ECO))
        self.assertFalse(s.opts[C.CONF_VISIT_ENABLED])
        self.assertEqual(s.visit.status["state"], "off")
        self.assertIn(s.pv.status["state"], ("base", "goal_open"))
        self.assertFalse(s.pv.status["manual_hold"])

    def visit_day(self, day=29, by_mean=False, **options):
        """Zweiter Besuchstag nach der ersten Ladung, Abkühlung wie gemessen (0,3 K/h)."""
        s = Sim(top=61, bottom=61, start="11:59", auto_by_mean=by_mean, **guests(**options))
        s.extra_k = 0.2
        s.run("00:00", day)
        self.assertEqual((s.runs, self.regs(s)), ([], (50, ECO)))
        return s

    def draw(self, s, *draws, day=29):
        s.draws = [(s._at(at, day), k) for at, k in draws]
        return s

    def start(self, run):
        return run["start"].strftime("%d. %H:%M")

    def test_tag_wie_am_31_12(self):
        """Vier Duschen von 9 bis 12 Uhr: früh kein Lauf mehr, nur die Ladung mittags."""
        for by_mean in (True, False):
            with self.subTest(by_mean=by_mean):
                s = self.draw(self.visit_day(by_mean=by_mean), ("08:57", 0.5), ("09:33", 0.5), ("11:57", 8))
                s.run("10:30", 29)
                self.assertEqual((s.runs, self.regs(s)), ([], (50, ECO)))
                s.run("09:00", 30)
                self.assertEqual(len(s.runs), 1)
                self.assertTrue("29. 11:00" <= self.start(s.runs[0]) <= "29. 12:15", s.runs)
                self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)
                self.assertEqual((set(self.setpoints(s)), self.regs(s)), ({50, 60}, (50, ECO)))

    def test_taegliche_ladung_ohne_zapfen(self):
        """Nur durch Abkühlen: rechtzeitig zur Frist um 15 Uhr, jeden Tag höchstens einmal."""
        s = self.visit_day().run("17:00", 30)
        self.assertEqual([r["start"].day for r in s.runs], [29, 30])
        for run in s.runs:
            self.assertTrue("11:30" <= run["start"].strftime("%H:%M") <= "14:00", s.runs)
            self.assertLessEqual(run["end"].strftime("%H:%M"), "15:30")

    def test_laedt_frueher_mit_sonne(self):
        s = self.draw(self.visit_day(), ("08:00", 4))
        s.surplus = lambda h: 1000 if 10.5 <= h < 11.5 else 0
        s.charge = s.surplus   # Akku lädt gleichzeitig: zählt trotzdem
        s.run("18:00", 29)
        self.assertEqual(len(s.runs), 1)
        self.assertTrue("29. 10:35" <= self.start(s.runs[0]) <= "29. 10:45", s.runs)
        self.assertGreaterEqual(s.runs[0]["water"], 60)   # läuft ohne Sonne zu Ende

    def test_kurze_sonne_startet_nicht(self):
        s = self.draw(self.visit_day(), ("08:00", 1.5))
        s.surplus = lambda h: 1000 if 10.5 <= h < 10.55 else 0
        s.run("11:00", 29)
        self.assertEqual(s.runs, [])

    def test_vor_10_uhr_startet_auch_sonne_nicht(self):
        s = self.draw(self.visit_day(), ("08:00", 4))
        s.surplus = lambda h: 1000
        s.run("09:59", 29)
        self.assertEqual(s.runs, [])

    def test_nachheizen_ab_45_grad_auch_nachts(self):
        for by_mean in (True, False):
            with self.subTest(by_mean=by_mean):
                s = self.draw(self.visit_day(by_mean=by_mean), ("01:00", 9), ("02:00", 6))
                s.run("01:55", 29)
                self.assertGreater(s.water, 45.9)
                self.assertEqual((s.runs, s.visit.status["state"]), ([], "ready"))
                s.run("02:10", 29)
                self.assertEqual((s.on, self.regs(s), s.visit.status["state"]),
                                 (True, (60, AUTO), "heating"))
                s.run("09:59", 29)
                self.assertEqual(len(s.runs), 1)
                self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)
                # Vor 10 Uhr zählt die Ladung nicht: Nach dem Duschen wird mittags geladen.
                self.draw(s, ("10:30", 8)).run("18:00", 29)
                self.assertEqual(len(s.runs), 2)

    def test_nach_der_ladung_am_selben_tag_erst_ab_45(self):
        s = self.draw(self.visit_day(), ("09:00", 4), ("17:00", 9), ("19:00", 6))
        s.run("18:59", 29)
        self.assertEqual((len(s.runs), s.on), (1, False))
        self.assertLess(s.water, 53)
        s.run("19:10", 29)
        self.assertEqual((len(s.runs), s.on), (2, True))

    def test_abends_leer_geduscht_ohne_ladung_am_tag(self):
        """Mittags noch warm genug: Abends wartet die Ladung bis morgen, außer bei 45 °C."""
        s = self.visit_day()
        s.top = s.bottom = 60
        s.extra_k = 0
        self.draw(s, ("19:00", 6), ("21:00", 10)).run("20:59", 29)
        self.assertLess(s.water, 55)
        self.assertEqual((s.runs, self.regs(s)), ([], (50, ECO)))
        s.run("21:10", 29)
        self.assertEqual((self.regs(s), s.visit.status["state"]), ((60, AUTO), "heating"))

    def test_abkuehlen_am_abend_startet_nichts(self):
        s = self.visit_day()
        s.top = s.bottom = 61.5   # unterschreitet 55 °C erst nach dem Startfenster (18 Uhr)
        s.run("09:59", 30)
        self.assertLess(s.water, 55)
        self.assertEqual((s.runs, self.regs(s)), ([], (50, ECO)))
        s.run("18:00", 30)
        self.assertEqual([r["start"].day for r in s.runs], [30])

    def test_oben_noch_warm(self):
        """Ungeklärt, welcher Fühler in AUTO zählt: Der Sollwert bleibt 60, nie 65."""
        for by_mean in (True, False):
            with self.subTest(by_mean=by_mean):
                s = Sim(top=58.6, bottom=44.2, start="11:59", auto_by_mean=by_mean,
                        **guests()).run("12:10")
                self.assertEqual((self.setpoints(s), s.on), ([60], by_mean))
                self.assertEqual(s.visit.status["state"], "heating" if by_mean else "waiting")

    def test_neustart_nach_der_ladung_laedt_nicht_noch_einmal(self):
        s = self.draw(self.visit_day(), ("09:00", 4), ("16:30", 6)).run("16:25", 29)
        self.assertEqual(len(s.runs), 1)
        s.restart()
        s.run("23:59", 29)
        self.assertEqual(len(s.runs), 1)

    def test_update_mitten_im_lauf_mit_65(self):
        """Stand von 2.8.2/2.8.3 im Speicher, Sollwert noch auf der alten Starthilfe."""
        s = Sim(top=54, bottom=48, start="11:59", **guests()).run("13:00")
        s.reg[C.REG_SET_TEMP] = 65
        for data in s.stores.values():
            data.pop("charged", None)
        s.restart()
        s.run("23:00")
        self.assertEqual((len(s.runs), self.regs(s)), (1, (50, ECO)))
        self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)

    def test_laufender_pv_zyklus_geht_auf_besuchstemperatur(self):
        s = Sim(top=57, bottom=54, surplus=2000, soc=100, start="11:30", **guests()).run("11:59")
        self.assertEqual((s.on, s.reg[C.REG_SET_TEMP]), (True, 65))
        self.assertGreater(s.water, 56)   # näher am Ziel, als eine neue Ladung verlangt
        s.run("12:01")
        self.assertEqual((s.on, self.regs(s)), (True, (60, AUTO)))
        s.run("23:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 60)

    def test_besuchstemperatur_65(self):
        s = Sim(**guests(**{C.CONF_VISIT_TEMP: 65})).run("23:00")
        self.assertGreaterEqual(s.runs[0]["water"], 65)
        self.assertEqual(self.regs(s), (50, ECO))

    def test_ueber_65_wird_geklemmt(self):
        s = Sim(**guests(**{C.CONF_VISIT_TEMP: 75})).run("23:00")
        self.assertEqual(max(v for _, r, v in s.writes if r == C.REG_SET_TEMP), 65)

    def test_nie_unter_normal(self):
        s = Sim(top=49, bottom=49, start="11:59", **guests(**{C.CONF_VISIT_TEMP: 45, C.CONF_PV_TEMP_BASE: 55}))
        s.run("12:10")
        self.assertEqual(self.regs(s), (55, AUTO))

    def test_untergrenze_der_einstellung(self):
        o = {C.CONF_VISIT_TEMP: 48, C.CONF_PV_TEMP_BASE: 52}
        for mode, want in ((C.PV_MODE_COORDINATOR, (52, 52)), (C.PV_MODE_EXECUTOR, (52, 52)),
                           (C.PV_MODE_OFF, (C.VISIT_TEMP_MIN, 48))):
            o[C.CONF_PV_MODE] = mode
            self.assertEqual((visit.temp_min(o), visit.temp(o)), want)
        o.update({C.CONF_PV_MODE: C.PV_MODE_COORDINATOR, C.CONF_PV_TEMP_BASE: 40})
        self.assertEqual(visit.temp_min(o), C.VISIT_TEMP_MIN)   # Normal darunter: feste Grenze
        self.assertEqual((visit.temp_min({}), visit.temp({})), (C.VISIT_TEMP_MIN, 60))

    def test_temperatur_im_besuch_erhoeht(self):
        s = Sim(top=60.5, bottom=60.5, **guests()).run("12:30")
        self.assertEqual((s.runs, self.regs(s)), ([], (50, ECO)))
        s.opts[C.CONF_VISIT_TEMP] = 65   # heute schon geladen, aber nicht so hoch
        s.run("13:30")
        self.assertTrue(s.on)
        s.run("23:00")
        self.assertEqual((len(s.runs), self.regs(s)), (1, (50, ECO)))

    def test_kein_takten_am_ziel(self):
        s = Sim(top=59.9, bottom=59.9, start="11:55", **guests()).run("20:00")
        self.assertEqual(s.runs, [])

    def test_ohne_pv_alter_stand_kommt_zurueck(self):
        s = Sim(top=54, bottom=54, **OFF, **guests(end="20:00", end_day=28))
        s.reg.update({C.REG_SET_TEMP: 53, C.REG_MODE: AUTO})
        s.run("12:10")
        self.assertEqual(self.regs(s), (60, AUTO))
        s.run("19:59")
        self.assertEqual(self.regs(s), (53, AUTO))   # zwischen den Ladungen wie vorher
        s.run("20:05")
        self.assertEqual(self.regs(s), (53, AUTO))
        self.assertFalse(s.visit.active)

    def test_start_mitten_im_pv_zyklus(self):
        """Der Sollwert 65 der Erhöht-Stufe darf nach dem Besuch nicht stehen bleiben."""
        s = Sim(top=52, bottom=50, surplus=2000, soc=100, start="10:00",
                **guests(end="20:00", end_day=28)).run("11:59")
        self.assertEqual(self.regs(s), (65, AUTO))
        s.surplus = lambda h: 0
        s.run("20:10")
        self.assertEqual(self.regs(s), (50, ECO))

    def test_nach_dem_besuch_regelt_pv_weiter(self):
        s = Sim(top=60, bottom=60, soc=100, **guests(end="09:00", end_day=29)).run("09:30", 29)
        s.bottom = s.top = 44
        s.surplus = lambda h: 2000
        s.run("12:00", 29)
        self.assertEqual(self.regs(s), (65, AUTO))
        self.assertIn(s.pv.status["state"], ("normal", "goal_heat"))

    def test_ende_mitten_im_aufheizen(self):
        """Unter Normal wird erst bis Normal geheizt, dann freigegeben."""
        s = Sim(top=44, bottom=36, start="11:55", **guests(end="13:00", end_day=28)).run("13:30")
        self.assertTrue(s.on)
        self.assertEqual(s.visit.status["state"], "ending")
        s.run("20:00")
        self.assertEqual(len(s.runs), 1)
        self.assertTrue(50 <= s.runs[0]["water"] < 51.5, s.runs)
        self.assertEqual(self.regs(s), (50, ECO))

    def test_ausschalten_im_besuch(self):
        s = Sim(top=58, bottom=57, **guests()).run("13:00")
        s.opts.update(visit.turn_off(s.opts, s.now))
        s.run("13:05")
        self.assertEqual((self.regs(s), s.visit.active), ((50, ECO), False))

    def test_neustart_im_besuch(self):
        s = Sim(**guests()).run("13:00")
        s.restart()
        s.run("23:00")
        self.assertEqual(len(s.runs), 1)
        self.assertGreaterEqual(s.runs[0]["water"], 60)
        s.restart()
        s.run("18:05", 30)
        self.assertEqual(self.regs(s), (50, ECO))

    def test_ha_war_beim_ende_aus(self):
        s = Sim(top=60, bottom=60, **OFF, **guests(end="14:00", end_day=28)).run("13:00")
        s.restart()
        s.now = s._at("20:00")
        s.run("20:05")
        self.assertEqual((self.regs(s), s.visit.active), ((50, ECO), False))
        self.assertFalse(s.opts[C.CONF_VISIT_ENABLED])

    def test_ganz_verpasst(self):
        s = Sim(start="20:00", **OFF, **guests(end="14:00", end_day=28)).run("20:05")
        self.assertEqual((s.writes, s.opts[C.CONF_VISIT_ENABLED]), ([], False))

    def test_schreibfehler(self):
        s = Sim(**guests(end="20:00", end_day=28)).run("11:59")
        s.fail_writes = 5
        s.run("12:10")
        self.assertEqual(self.regs(s), (60, AUTO))
        s.run("19:59")
        s.fail_writes = 5
        s.run("20:10")
        self.assertEqual((self.regs(s), s.visit.active), ((50, ECO), False))

    def test_schreibfehler_am_ende_ohne_pv(self):
        """Ohne PV-Regelung schreibt sonst niemand den alten Sollwert zurück."""
        s = Sim(top=60, bottom=60, **OFF, **guests(end="14:00", end_day=28)).run("13:59")
        s.fail_writes = 3
        s.run("14:05")
        self.assertEqual((self.regs(s), s.visit.active), ((50, ECO), False))

    def test_notheizung_auto_schaltet_nicht_dazwischen(self):
        s = Sim(top=39, bottom=25, start="11:30", eco_start=False, **OFF,
                **guests(end="23:59", end_day=28)).run("11:59")
        self.assertTrue(s.em.active)
        n = len(s.writes)
        while s.water < 57:
            s.run((s.now + timedelta(minutes=30)).strftime("%H:%M"))
        self.assertNotIn(ECO, [v for _, r, v in s.writes[n:] if r == C.REG_MODE])
        s.run("00:05", 29)
        self.assertEqual(self.regs(s), (50, ECO))

    def test_legionellen_lauf_im_besuch(self):
        s = Sim(top=60, bottom=48, start="11:00",
                **guests(**{C.CONF_LEGIONELLA_ENABLED: True})).run("11:30")
        self.assertTrue(s.leg.active)
        s.run("12:10")
        self.assertFalse(s.visit.active)   # wartet, bis der Lauf fertig ist
        s.run("23:00")
        self.assertFalse(s.leg.active)
        self.assertEqual((s.visit.active, self.regs(s)), (True, (50, ECO)))

    def test_legionellen_lauf_ueber_das_ende(self):
        s = Sim(top=60, bottom=58, start="11:50",
                **guests(end="13:00", end_day=28)).run("12:30")
        s.opts[C.CONF_LEGIONELLA_ENABLED] = True
        s.run("12:35")
        self.assertEqual((s.leg.active, s.visit.status["state"]), (True, "paused"))
        s.run("23:00")
        self.assertEqual((self.regs(s), s.leg.active, s.visit.active), ((50, ECO), False, False))


class _Heizstab(unittest.TestCase):
    ON = {C.CONF_VISIT_HEATER: True}

    def boost(self, s):
        return [(t, bool(v & C.BIT_BOOST)) for t, r, v in s.writes if r == C.REG_FUNCTION]

    def calls(self, s):
        return [c.args[:3] for c in s.hass.services.async_call.await_args_list]

    def texts(self, s):
        return [c[2]["message"] for c in self.calls(s)]

    def big_draw(self, surplus=0, **options):
        s = Sim(top=60, bottom=60, soc=100, surplus=surplus, **guests(**options)).run("13:00")
        s.top, s.bottom = 39.5, 20.0
        return s


def sunny(sim, start=13, end=16, watts=2500):
    """Einspeisung: Sonne von ``start`` bis ``end``, abzüglich des laufenden Heizstabs."""
    sim.surplus = lambda h: (watts if start <= h < end else 0) - (
        1500 if sim.reg[C.REG_FUNCTION] & C.BIT_BOOST else 0)
    return sim


class Heizstab(_Heizstab):
    """Automatisch nur mit PV-Überschuss (v2.8.0), sonst nur von Hand."""

    def test_ohne_ueberschuss_nie(self):
        for heater in (True, False):
            s = self.big_draw(**{C.CONF_VISIT_HEATER: heater}).run("23:00")
            self.assertEqual(self.boost(s), [])
            self.assertGreaterEqual(s.water, 59)

    def test_im_besuch_mit_ueberschuss(self):
        s = sunny(self.big_draw(**self.ON)).run("13:30")
        self.assertEqual(self.boost(s)[0][1], True)
        self.assertEqual((s.visit.status["state"], s.pv.status["heater"]), ("heater", True))
        s.run("23:00")
        self.assertEqual([on for _, on in self.boost(s)], [True, False])   # kein Takten
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)

    def test_vorgabe_aus(self):
        s = sunny(self.big_draw()).run("23:00")
        self.assertEqual(self.boost(s), [])

    def test_boost_eskalation_gilt_auch_im_besuch(self):
        s = sunny(self.big_draw(**{C.CONF_PV_ESCALATION: C.PV_ESC_BOOST})).run("14:00")
        self.assertEqual([on for _, on in self.boost(s)], [True])

    def test_aus_sobald_der_ueberschuss_weg_ist(self):
        s = sunny(self.big_draw(**self.ON), end=14).run("13:59")
        self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
        s.run("14:02")
        self.assertFalse(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
        self.assertTrue(s.on)   # die WP heizt weiter

    def test_aus_am_ziel_und_nicht_zum_warmhalten(self):
        s = sunny(self.big_draw(**self.ON), end=24).run("23:00")
        self.assertEqual([on for _, on in self.boost(s)], [True, False])
        self.assertTrue(60 <= s.runs[-1]["water"] < 61.5, s.runs)

    def test_knapper_ueberschuss_reicht_nicht(self):
        s = sunny(self.big_draw(**self.ON), watts=1500).run("16:00")
        self.assertEqual(self.boost(s), [])

    def test_hausakku_hat_vorrang(self):
        s = sunny(self.big_draw(**self.ON))
        s.soc, s.charge = (lambda h: 50), (lambda h: 2000)
        s.run("16:00")
        self.assertEqual(self.boost(s), [])

    def test_vorrang_sperre_und_sensor_weg(self):
        for broken in ("lock", "sensor"):
            with self.subTest(broken):
                s = sunny(self.big_draw(**self.ON)).run("13:30")
                self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
                if broken == "lock":
                    s.opts[C.CONF_PV_PRIORITY_LOCK] = "lock"
                    old = s.hass.states.get
                    on = type("S", (), {"state": "on", "attributes": {}})()
                    s.hass.states.get = lambda e: on if e == "lock" else old(e)
                else:
                    s.surplus = lambda h: None
                s.run("13:32")
                self.assertFalse(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_sperre_mit_gemessener_heizstab_leistung(self):
        """0 W + gemessene 1900 W lägen über der Schwelle: Die Sperre muss trotzdem greifen."""
        s = self.big_draw(**self.ON, **{C.CONF_PV_POWER_ENTITY: "p", C.CONF_PV_PRIORITY_LOCK: "l"})
        old, state = s.hass.states.get, lambda v: type("S", (), {"state": v, "attributes": {}})()
        locked = []
        s.hass.states.get = lambda e: (
            state("on" if locked else "off") if e == "l"
            else state("2300" if s.reg[C.REG_FUNCTION] & C.BIT_BOOST else "400") if e == "p"
            else old(e))
        sunny(s).run("13:30")
        self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
        locked.append(1)
        s.run("13:32")
        self.assertFalse(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_auch_ohne_laufende_wp(self):
        s = self.big_draw(**self.ON)
        s.compressor = False
        sunny(s).run("13:30")
        self.assertEqual((s.on, bool(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)), (False, True))

    def test_abgeschaltet_waehrend_er_laeuft(self):
        s = sunny(self.big_draw(**self.ON)).run("13:30")
        s.opts[C.CONF_VISIT_HEATER] = False
        s.run("13:31")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)

    def test_neustart_raeumt_das_bit(self):
        s = sunny(self.big_draw(**self.ON), end=14).run("13:30")
        s.restart()
        s.surplus = lambda h: 0
        s.run("13:31")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)

    def test_besuch_endet_mit_heizstab(self):
        s = sunny(self.big_draw(**self.ON)).run("13:30")
        s.opts.update(visit.turn_off(s.opts, s.now))
        s.run("13:32")
        self.assertEqual((s.visit.status["state"], s.reg[C.REG_FUNCTION]), ("ending", 1))

    def test_boost_von_hand_bleibt(self):
        """Mit und ohne Überschuss, auch bei stehender WP: Der Nutzer entscheidet."""
        for sun in (False, True):
            s = Sim(top=60, bottom=60, soc=100, **guests(**self.ON))
            s.reg[C.REG_FUNCTION] = 1 | C.BIT_BOOST
            s.run("13:00")
            s.top, s.bottom = 39.5, 20.0
            if sun:
                s.surplus = lambda h: 3000 if h < 15 else 0
            s.run("18:05", 30)
            self.assertEqual(self.boost(s), [])
            self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_update_von_2_6_raeumt_die_alte_hilfe(self):
        s = self.big_draw().run("13:05")
        s.reg[C.REG_FUNCTION] = 1 | C.BIT_BOOST
        key = next(k for k in s.stores if "visit" in k)
        s.stores[key] = {**s.stores[key], "heater_owned": True}
        s.restart()
        s.run("13:06")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)
        s.reg[C.REG_FUNCTION] = 1 | C.BIT_BOOST   # danach gilt: von Hand bleibt
        s.restart()
        s.run("13:10")
        self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_notheizung_uebergibt(self):
        """ELEC-Notheizung läuft schon: Im Besuch übernimmt die WP, der Heizstab bleibt aus."""
        s = Sim(top=39, bottom=25, start="11:30", eco_start=False,
                **OFF, **guests(end="22:00", end_day=28,
                                **{C.CONF_EMERGENCY_MODE: C.EMERGENCY_MODE_ELEC})).run("11:59")
        self.assertEqual(s.reg[C.REG_MODE], ELEC)
        s.run("12:02")
        self.assertEqual((s.reg[C.REG_MODE], s.em.active), (AUTO, False))
        s.run("22:10")
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, ECO))
        self.assertEqual(self.boost(s), [])


class Notheizung(_Heizstab):
    """Heizstab bei Überschuss während der Notheizung, ohne Besuch."""

    def emergency(self, **options):
        return Sim(top=39, bottom=25, soc=100, start="18:30", eco_start=False,
                   **{C.CONF_PV_GOAL_ENABLED: False, **options})

    def test_mit_ueberschuss(self):
        s = sunny(self.emergency(**self.ON), start=18, end=21).run("19:00")
        self.assertTrue(s.em.active)
        self.assertEqual((s.pv.status["state"], [on for _, on in self.boost(s)]), ("boost", [True]))
        s.run("23:50")
        self.assertFalse(s.em.active)
        self.assertEqual([on for _, on in self.boost(s)], [True, False])
        self.assertEqual((s.reg[C.REG_FUNCTION], s.reg[C.REG_MODE]), (1, ECO))

    def test_ohne_schalter_ohne_ueberschuss_oder_in_elec(self):
        for options, sun in (({}, True), (self.ON, False),
                             ({**self.ON, C.CONF_EMERGENCY_MODE: C.EMERGENCY_MODE_ELEC}, True)):
            s = self.emergency(**options)
            if sun:
                sunny(s, start=18, end=21)
            s.run("20:00")
            self.assertTrue(s.em.active)
            self.assertEqual(self.boost(s), [])

    def test_ohne_ueberschuss_geht_ein_laufender_heizstab_aus(self):
        s = sunny(Sim(top=52, bottom=50, soc=100, start="10:00", eco_start=False,
                      **{C.CONF_PV_ESCALATION: C.PV_ESC_BOOST}), start=10, end=12).run("11:30")
        self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
        s.top, s.bottom = 38, 20
        s.reg[C.REG_MODE] = ECO
        s.run("11:32")
        self.assertTrue(s.em.active)
        s.run("12:02")
        self.assertEqual((s.em.active, s.reg[C.REG_FUNCTION]), (True, 1))

    def test_ausserhalb_bleibt_er_aus(self):
        """Der Schalter gilt nur für Besuch und Notheizung, nicht für normale PV-Tage."""
        s = Sim(top=52, bottom=50, surplus=4000, soc=100, **self.ON).run("20:00")
        self.assertEqual((len(s.runs) > 0, self.boost(s)), (True, []))


class Meldung(_Heizstab):
    """Knappes Warmwasser im Besuch: eine Nachricht, danach Entwarnung."""

    def test_knapp_und_wieder_warm(self):
        s = self.big_draw().run("23:00")
        texts = self.texts(s)
        self.assertEqual(len(texts), 2)
        self.assertIn("39 °C", texts[0])
        self.assertIn("schalte Boost", texts[0])
        self.assertIn("wieder 45 °C", texts[1])
        self.assertNotIn("Boost", texts[1])

    def test_boost_von_hand_eingeschaltet(self):
        s = self.big_draw().run("13:05")
        s.reg[C.REG_FUNCTION] = 1 | C.BIT_BOOST
        s.run("23:00")
        self.assertIn("noch eingeschaltet", self.texts(s)[1])

    def test_pv_heizstab_ist_nicht_von_hand(self):
        s = sunny(self.big_draw(**self.ON), end=24).run("23:00")
        self.assertNotIn("Boost", self.texts(s)[1])

    def test_normale_entnahme_meldet_nicht(self):
        s = Sim(top=60, bottom=60, draws=[("13:00", 15)], **guests()).run("23:00")
        self.assertEqual(self.calls(s), [])

    def test_hohe_schwelle_meldet_nicht_am_ziel(self):
        s = Sim(top=58, bottom=57, **guests(**{C.CONF_EMERGENCY_CRITICAL: 70})).run("20:00")
        self.assertEqual(self.calls(s), [])

    def test_neustart_meldet_nicht_doppelt(self):
        s = self.big_draw().run("13:05")
        s.restart()
        s.run("23:00")
        self.assertEqual(len(self.calls(s)), 2)

    def test_telefon_dienst(self):
        s = self.big_draw(**{C.CONF_VISIT_NOTIFY: ["notify.mobile_app_handy", "notify.andere"]})
        s.hass.services.has_service = lambda d, n: True
        s.run("13:01")
        (d1, n1, p1), (_, n2, p2) = self.calls(s)
        self.assertEqual((d1, n1, n2), ("notify", "mobile_app_handy", "andere"))
        self.assertIn("39 °C", p1["message"])
        self.assertEqual(p1["data"]["priority"], "high")
        self.assertNotIn("data", p2)

    def test_telefon_entitaet(self):
        s = self.big_draw(**{C.CONF_VISIT_NOTIFY: ["notify.handy"]})
        old = s.hass.states.get
        s.hass.states.get = lambda e: object() if e == "notify.handy" else old(e)
        s.run("13:01")
        self.assertEqual(self.calls(s)[0][1], "send_message")
        self.assertEqual(self.calls(s)[0][2]["entity_id"], "notify.handy")

    def test_ziel_fehlt_oder_leer(self):
        for targets in ([], None, ["notify.weg"]):
            s = self.big_draw(**{C.CONF_VISIT_NOTIFY: targets})
            s.hass.services.has_service = lambda d, n: False
            s.run("13:01")
            self.assertEqual(self.calls(s)[0][:2], ("persistent_notification", "create"))

    def test_fehler_haelt_regelung_nicht_auf(self):
        s = self.big_draw()
        s.hass.services.async_call.side_effect = RuntimeError("kaputt")
        s.run("23:00")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)
        self.assertGreaterEqual(s.water, 59)


class Zeitraum(unittest.TestCase):
    NOW = datetime(2026, 12, 28, 9)

    def at(self, days):
        return (self.NOW + timedelta(days=days)).isoformat()

    def opts(self, start=None, end=None, enabled=False, days=3):
        return {C.CONF_VISIT_START: start, C.CONF_VISIT_END: end,
                C.CONF_VISIT_ENABLED: enabled, C.CONF_VISIT_DAYS: days}

    def span(self, changes):
        return changes[C.CONF_VISIT_START], changes[C.CONF_VISIT_END]

    def test_einschalten(self):
        on = lambda *a: self.span(visit.turn_on(self.opts(*a), self.NOW))
        self.assertEqual(on(), (self.at(0), self.at(3)))                       # nächste 3 Tage
        self.assertEqual(on(self.at(-9), self.at(-5)), (self.at(0), self.at(3)))   # alter Besuch
        self.assertEqual(on(self.at(2), self.at(4)), (self.at(2), self.at(4)))     # geplant
        self.assertEqual(on(self.at(2), None), (self.at(2), self.at(5)))
        self.assertEqual(on(None, self.at(1)), (self.at(0), self.at(1)))       # ab jetzt bis
        with self.assertRaises(visit.VisitPeriodError):
            on(self.at(2), self.at(1))

    def test_ausschalten(self):
        o = self.opts(self.at(-1), self.at(2), True)
        o.update(visit.turn_off(o, self.NOW))
        self.assertEqual(self.span(visit.turn_on(o, self.NOW)), (self.at(0), self.at(3)))
        o = self.opts(self.at(1), self.at(2), True)
        self.assertEqual(visit.turn_off(o, self.NOW), {C.CONF_VISIT_ENABLED: False})

    def test_beginn_schiebt_ende(self):
        o = self.opts(self.at(-9), self.at(-5))
        self.assertEqual(self.span(visit.set_start(o, self.NOW + timedelta(days=1))),
                         (self.at(1), self.at(4)))
        o = self.opts(self.at(1), self.at(9))
        self.assertNotIn(C.CONF_VISIT_END, visit.set_start(o, self.NOW + timedelta(days=2)))

    def test_ende(self):
        o = self.opts(self.at(1), self.at(4), True)
        for day, key in ((0.5, "visit_end_before_start"), (-3, "visit_end_before_start")):
            with self.assertRaises(visit.VisitPeriodError) as err:
                visit.set_end(o, self.NOW + timedelta(days=day), self.NOW)
            self.assertEqual(err.exception.key, key)
        o = self.opts(self.at(-2), self.at(4), True)
        with self.assertRaises(visit.VisitPeriodError) as err:
            visit.set_end(o, self.NOW - timedelta(days=1), self.NOW)
        self.assertEqual(err.exception.key, "visit_end_past")

    def test_tage(self):
        end = lambda o, d: visit.set_days(o, d, self.NOW).get(C.CONF_VISIT_END)
        self.assertEqual(end(self.opts(self.at(-1), self.at(2), True), 5.0), self.at(4))
        self.assertEqual(end(self.opts(self.at(1), self.at(4)), 2), self.at(3))
        self.assertIsNone(end(self.opts(self.at(-9), self.at(-5)), 2))


if __name__ == "__main__":
    unittest.main()
