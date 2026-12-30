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
        self.assertEqual(self.regs(s), (60, AUTO))   # oben 52 °C: startet ohne Starthilfe
        self.assertEqual(s.pv.status["state"], "visit")
        s.run("23:00")
        self.assertNotIn(65, self.setpoints(s))
        self.assertEqual((s.visit.status["state"], self.regs(s)), ("ready", (60, AUTO)))
        self.assertEqual(len(s.runs), 1)
        self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)
        s.run("17:59", 30)
        self.assertGreater(s.water, 54.5)
        s.run("18:05", 30)
        self.assertEqual(self.regs(s), (50, ECO))
        self.assertFalse(s.opts[C.CONF_VISIT_ENABLED])
        self.assertEqual(s.visit.status["state"], "off")
        self.assertIn(s.pv.status["state"], ("base", "goal_open"))
        self.assertFalse(s.pv.status["manual_hold"])

    def test_heizt_nachts_nach_dem_duschen_obwohl_oben_warm(self):
        s = Sim(top=63, bottom=61, draws=[("22:00", 12)], **guests()).run("21:59")
        self.assertEqual(s.runs, [])
        s.run("22:10")
        # Tank oben ist noch warm: Mit Sollwert 60 bliebe das Gerät aus (5 K, s. Gerätegrenzen).
        self.assertGreater(s.top, 55)
        self.assertEqual(self.regs(s), (65, AUTO))
        self.assertTrue(s.on)
        self.assertEqual(s.visit.status["state"], "heating")
        s.run("06:00", 29)
        self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)
        self.assertEqual(self.setpoints(s), [60, 65, 60])   # bis zum Ziel nicht gewechselt
        self.assertEqual(self.regs(s), (60, AUTO))

    def test_starthilfe_nur_wenn_oben_zu_warm(self):
        for top, bottom, want in ((55, 51, 60), (56.5, 51, 65), (50, 46, 60), (58, 40, 65)):
            with self.subTest(top=top):
                s = Sim(top=top, bottom=bottom, start="11:59", **guests()).run("12:10")
                self.assertEqual((s.reg[C.REG_SET_TEMP], s.on), (want, True))
                s.run("23:30")
                self.assertEqual((len(s.runs), self.regs(s)), (1, (60, AUTO)))
                self.assertTrue(60 <= s.runs[0]["water"] < 61.5, s.runs)

    def test_verdichter_faellt_mitten_im_aufheizen_aus(self):
        """Oben inzwischen zu warm für einen Neustart mit 60 °C: Starthilfe übernimmt."""
        s = Sim(top=54, bottom=40, start="11:59", **guests()).run("15:00")
        self.assertEqual((s.on, s.reg[C.REG_SET_TEMP]), (True, 60))
        s.top, s.bottom = 57, 53
        s.on = False
        s.run("15:10")
        self.assertEqual((s.on, s.reg[C.REG_SET_TEMP]), (True, 65))
        s.run("23:00")
        self.assertEqual(self.regs(s), (60, AUTO))
        self.assertGreaterEqual(s.runs[-1]["water"], 60)

    def test_laufender_pv_zyklus_wird_nicht_abgesenkt(self):
        s = Sim(top=52, bottom=50, surplus=2000, soc=100, start="10:00", **guests()).run("11:59")
        self.assertEqual((s.on, s.reg[C.REG_SET_TEMP]), (True, 65))
        n = len(self.setpoints(s))
        s.run("23:00")
        self.assertEqual((len(s.runs), self.setpoints(s)[n:]), (1, [60]))

    def test_besuchstemperatur_65(self):
        s = Sim(**guests(**{C.CONF_VISIT_TEMP: 65})).run("23:00")
        self.assertGreaterEqual(s.runs[0]["water"], 65)
        self.assertEqual(self.regs(s), (65, AUTO))

    def test_ueber_65_wird_geklemmt(self):
        s = Sim(**guests(**{C.CONF_VISIT_TEMP: 75})).run("23:00")
        self.assertEqual(max(v for _, r, v in s.writes if r == C.REG_SET_TEMP), 65)

    def test_nie_unter_normal(self):
        s = Sim(top=54, bottom=54, **guests(**{C.CONF_VISIT_TEMP: 45, C.CONF_PV_TEMP_BASE: 55}))
        s.run("13:00")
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
        self.assertEqual((s.runs, self.regs(s)), ([], (60, AUTO)))
        s.opts[C.CONF_VISIT_TEMP] = 63
        s.run("12:40")
        self.assertTrue(s.on)

    def test_kein_takten_am_ziel(self):
        s = Sim(top=59.9, bottom=59.9, start="11:55", **guests()).run("20:00")
        self.assertEqual(s.runs, [])

    def test_ohne_pv_alter_stand_kommt_zurueck(self):
        s = Sim(top=54, bottom=54, **OFF, **guests(end="20:00", end_day=28))
        s.reg.update({C.REG_SET_TEMP: 53, C.REG_MODE: AUTO})
        s.run("19:59")
        self.assertEqual(self.regs(s), (60, AUTO))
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
        s.run("23:50")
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
        self.assertEqual((s.visit.active, self.regs(s)), (True, (60, AUTO)))

    def test_legionellen_lauf_ueber_das_ende(self):
        s = Sim(top=60, bottom=58, start="11:50",
                **guests(end="13:00", end_day=28)).run("12:30")
        s.opts[C.CONF_LEGIONELLA_ENABLED] = True
        s.run("12:35")
        self.assertEqual((s.leg.active, s.visit.status["state"]), (True, "paused"))
        s.run("23:00")
        self.assertEqual((self.regs(s), s.leg.active, s.visit.active), ((50, ECO), False, False))


class _Heizstab(unittest.TestCase):
    def boost(self, s):
        return [(t, bool(v & C.BIT_BOOST)) for t, r, v in s.writes if r == C.REG_FUNCTION]

    def calls(self, s):
        return [c.args[:3] for c in s.hass.services.async_call.await_args_list]

    def big_draw(self, **options):
        s = Sim(top=60, bottom=60, **guests(**options)).run("13:00")
        s.top, s.bottom = 39.5, 20.0
        return s


class Heizstab(_Heizstab):
    """Hilfe ab der Notfall-Schwelle (Sim: Tank oben ≤ 40 °C) bis 5 K darüber."""

    def test_hilft_bis_notfall_plus_5(self):
        s = self.big_draw().run("13:02")
        self.assertEqual(s.visit.status["state"], "heater")
        s.run("23:00")
        self.assertEqual([on for _, on in self.boost(s)], [True, False])
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)
        texts = [c[2]["message"] for c in self.calls(s)]
        self.assertEqual(len(texts), 2)
        self.assertIn("bis 45 °C", texts[0])
        self.assertIn("45 °C", texts[1])

    def test_ueber_der_schwelle_nie(self):
        s = Sim(top=60, bottom=60, draws=[("13:00", 15)], **guests()).run("23:00")
        self.assertEqual((self.boost(s), self.calls(s)), ([], []))

    def test_abgeschaltet(self):
        s = self.big_draw(**{C.CONF_VISIT_HEATER: False}).run("23:00")
        self.assertEqual((self.boost(s), self.calls(s)), ([], []))
        self.assertGreaterEqual(s.water, 59)

    def test_waehrend_der_hilfe_abgeschaltet(self):
        s = self.big_draw().run("13:05")
        s.opts[C.CONF_VISIT_HEATER] = False
        s.run("13:06")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)

    def test_neustart_raeumt_das_bit(self):
        s = self.big_draw().run("13:05")
        s.restart()
        s.run("23:00")
        self.assertEqual(s.reg[C.REG_FUNCTION], 1)
        self.assertEqual(len(self.calls(s)), 2)

    def test_boost_von_hand_bleibt(self):
        s = Sim(top=60, bottom=60, **guests())
        s.reg[C.REG_FUNCTION] = 1 | C.BIT_BOOST
        s.run("13:00")
        s.top, s.bottom = 39.5, 20.0
        s.run("23:00")
        self.assertEqual((self.boost(s), self.calls(s)), ([], []))

    def test_pv_boost_wird_abgeloest(self):
        s = Sim(top=52, bottom=50, surplus=4000, soc=100, start="11:30",
                **guests(**{C.CONF_PV_ESCALATION: C.PV_ESC_BOOST})).run("11:59")
        self.assertTrue(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)
        s.run("12:05")
        self.assertFalse(s.reg[C.REG_FUNCTION] & C.BIT_BOOST)

    def test_hohe_notfall_schwelle_laesst_ihn_nicht_an(self):
        s = Sim(top=58, bottom=57, **guests(**{C.CONF_EMERGENCY_CRITICAL: 70})).run("20:00")
        self.assertEqual(self.boost(s), [])

    def test_notheizung_uebergibt(self):
        """ELEC-Notheizung läuft schon: WP übernimmt, Heizstab nur bis Schwelle + 5 K."""
        s = Sim(top=39, bottom=25, start="11:30", eco_start=False,
                **OFF, **guests(end="22:00", end_day=28,
                                **{C.CONF_EMERGENCY_MODE: C.EMERGENCY_MODE_ELEC})).run("11:59")
        self.assertEqual(s.reg[C.REG_MODE], ELEC)
        s.run("12:02")
        self.assertEqual((s.reg[C.REG_MODE], s.em.active), (AUTO, False))
        s.run("22:10")
        self.assertEqual((s.reg[C.REG_SET_TEMP], s.reg[C.REG_MODE]), (50, ECO))
        self.assertEqual([on for _, on in self.boost(s)], [True, False])


class Meldung(_Heizstab):
    """Ziele der Nachricht."""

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
